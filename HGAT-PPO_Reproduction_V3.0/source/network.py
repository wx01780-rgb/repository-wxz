"""Masked joint actor and critic for equations 38–45."""
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F
from .model import C


def collate(states):
    b=len(states)
    n=max(len(s[0]) for s in states)
    m=max(len(s[1]) for s in states)
    r=max(len(s[5]) for s in states)
    x=np.zeros((b,n,22),np.float32)
    y=np.zeros((b,m,9),np.float32)
    g=np.zeros((b,n,n),bool)
    h=np.zeros((b,m,m),bool)
    mask=np.zeros((b,n,m),np.float32)
    ids=[]
    pairs=[]
    for k,(u,v,t,c,a,p,i,q,_,_) in enumerate(states):
        l,j=len(u),len(v)
        x[k,:l]=u
        y[k,:j]=v
        g[k,:l,:l]=t
        h[k,:j,:j]=c
        mask[k,:l,:j]=a
        ids.append(np.stack([np.full_like(i,k),i,q,np.arange(len(i))]))
        pairs.append(p)
    return (*map(torch.from_numpy,(x,y,g,h,mask,np.concatenate(pairs),np.concatenate(ids,1))),r)


class GraphLayer(nn.Module):
    def __init__(self,inputs,last,core,gcn):
        super().__init__()
        self.gcn=gcn
        self.last=last
        self.core=core
        self.r=C['heads']
        w=C['hidden']
        if gcn:
            self.W=nn.Linear(inputs,w)
        else:
            self.d=w if last else w//self.r
            self.W=nn.Linear(inputs,self.r*self.d,bias=False)
            self.A=nn.Parameter(torch.empty(2,self.r,self.d))
            nn.init.xavier_uniform_(self.A)
            if core:
                self.edge=nn.Linear(22,self.r,bias=False)

    def forward(self,x,adj,ready=None,raw=None):
        b,n,_=x.shape
        if self.gcn:
            norm=adj.sum(-1).clamp_min(1).float().rsqrt()
            return F.elu(((norm[:,:,None]*adj)*norm[:,None,:])@self.W(x))
        h=self.W(x).reshape(b,n,self.r,self.d).transpose(1,2)
        score=(h*self.A[0,:,None]).sum(-1).unsqueeze(-1)+(h*self.A[1,:,None]).sum(-1).unsqueeze(-2)
        if self.core:
            # a_e^T W_e sum h_i is a bias-free linear map for each head.
            weights=self.edge(raw).transpose(1,2)
            value=weights.unsqueeze(-1)*ready[:,None]
            score=score+ready.transpose(1,2)[:,None]@value
        p=F.leaky_relu(score,.2).masked_fill(~adj[:,None],-1e9).softmax(-1)
        z=p@h
        return F.elu(z.mean(1) if self.last else z.transpose(1,2).reshape(b,n,-1))


def pooling(x,adj):
    valid=adj.diagonal(dim1=1,dim2=2).unsqueeze(-1)
    return (x*valid).sum(1)/valid.sum(1).clamp_min(1)


def head(size):
    return nn.Sequential(nn.Linear(size,C['mlp']),nn.Tanh(),nn.Linear(C['mlp'],1))


class Joint(nn.Module):
    batch=staticmethod(collate)
    def __init__(self,gcn=False):
        super().__init__()
        w=C['hidden']
        self.t1=GraphLayer(22,False,False,gcn)
        self.t2=GraphLayer(w,True,False,gcn)
        self.c1=GraphLayer(9+w,False,True,gcn)
        self.c2=GraphLayer(w,True,True,gcn)
        self.actor=head(4*w+8)
        self.critic=head(2*w)

    def forward(self,batch):
        x,y,g,h,mask,p,ids,r=batch
        b,i,q,j=ids
        task=self.t2(self.t1(x,g),g)
        avg=(mask.transpose(1,2)@task)/mask.sum(1).clamp_min(1).unsqueeze(-1)
        core=self.c1(torch.cat((y,avg),-1),h,mask,x)
        core=self.c2(core,h,mask,x)
        glob=torch.cat((pooling(task,g),pooling(core,h)),-1)
        scores=self.actor(torch.cat((task[b,i],core[b,q],p,glob[b]),-1)).flatten()
        logits=x.new_full((len(x),r),-torch.inf)
        logits[b,j]=scores
        return logits,self.critic(glob).flatten()
