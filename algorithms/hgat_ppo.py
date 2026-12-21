"""Dual-graph HGAT actor critic and on-policy clipped PPO (CPU)."""
import math
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from torch.distributions import Categorical

from environment.scheduler_env import WAIT


class Attention(nn.Module):
    def __init__(self, inputs, width, heads, last=False, edge_dim=0):
        super().__init__()
        self.heads, self.last = heads,last
        self.channels = width if last else width//heads
        self.proj = nn.Linear(inputs,heads*self.channels)
        self.a = nn.Parameter(torch.empty(2,heads,self.channels))
        nn.init.xavier_uniform_(self.a)
        self.edge = nn.Linear(edge_dim,heads,bias=False) if edge_dim else None

    def forward(self,x,adj,edge=None):
        b,n,_ = x.shape
        h = self.proj(x).reshape(b,n,self.heads,self.channels).transpose(1,2)
        src = (h*self.a[0,:,None,:]).sum(-1)
        dst = (h*self.a[1,:,None,:]).sum(-1)
        scores = src.unsqueeze(-1)+dst.unsqueeze(-2)
        if self.edge is not None:
            scores = scores+self.edge(edge).permute(0,3,1,2)
        scores = F.leaky_relu(scores,.2).masked_fill(~adj[:,None],-1e9)
        out = scores.softmax(-1)@h
        out = out.mean(1) if self.last else out.transpose(1,2).reshape(b,n,-1)
        return F.elu(out)


def pack(states):
    """Pad only the node dimension. Flatten legal pairs, never pad the pair MLP."""
    b = len(states)
    n = max(len(z['ids']) for z in states)
    m = len(states[0]['y'])
    x = np.zeros((b,n,22),np.float32)
    graph = np.zeros((b,n,n),bool)
    can = np.zeros((b,n,m),np.float32)
    valid = np.zeros((b,n,1),np.float32)
    indices, pairs, counts = [],[],[]
    for k,z in enumerate(states):
        l = len(z['ids'])
        x[k,:l],graph[k,:l,:l],can[k,:l] = z['x'],z['graph'],z['candidates']
        valid[k,:l] = 1
        i,q = np.nonzero(z['mask'])
        counts.append(len(i))
        indices.append(np.stack([np.full_like(i,k),i,q,np.arange(len(i))]))
        pairs.append(z['pair'][i,q])
    def stack(field):
        return torch.from_numpy(np.stack([z[field] for z in states]))
    return (torch.from_numpy(x),stack('y'),torch.from_numpy(graph),stack('competition'),
            torch.from_numpy(can),torch.from_numpy(valid),stack('global_state'),
            torch.from_numpy(np.concatenate(indices,axis=1)),torch.from_numpy(np.concatenate(pairs)),
            torch.tensor(counts),stack('wait'),max(counts)+1)


class HGAT(nn.Module):
    def __init__(self,method,hp):
        super().__init__()
        self.method = method
        h,r = hp['hidden'],hp['heads']
        basic = method=='B0'
        self.nx,self.ny,self.ng = (14,8,4) if basic else (22,12,9)
        self.task1 = Attention(self.nx,h,r)
        self.task2 = Attention(h,h,r,last=True)
        self.core1 = Attention(self.ny+h,h,r,edge_dim=3)
        self.core2 = Attention(h,h,r,last=True,edge_dim=3)
        self.conditional,self.matcher = None,None
        if method in ('B2','B2att'):
            from .type_encoder import TypeEncoder
            self.conditional = TypeEncoder(h,method)
        if method=='B3':
            from .resource_matching import NeedFusion
            self.matcher = NeedFusion()
        gd = h*2+self.ng
        def mlp(d):
            return nn.Sequential(nn.Linear(d,4*h),nn.Tanh(),nn.Linear(4*h,1))
        self.actor = mlp(2*h+gd+9+(self.matcher.width if self.matcher else 0))
        self.critic = mlp(gd)
        self.wait = mlp(gd)
        # Prevent a single WAIT logit winning greedy decoding by chance at initialization.
        nn.init.constant_(self.wait[-1].bias,-1.)

    def forward(self, batch):
        x,y,graph,competition,can,valid,glob,ids,pair,count,wait,size = batch
        k,i,q,a = ids
        t = self.task1(x[:,:,:self.nx],graph)
        if self.conditional is not None:
            t = self.conditional(t,x[:,:,14:19],graph)
        t = self.task2(t,graph)*valid
        shared = can.transpose(1,2)
        msg = (shared@t)/shared.sum(-1,keepdim=True).clamp(min=1)
        # Three edge channels aggregate candidate count, work and critical path.
        edge = torch.stack([shared@can/16,shared@(can*x[:,:,0:1])/8,
                            shared@(can*x[:,:,7:8])/8],-1)
        c = self.core1(torch.cat([y[:,:,:self.ny],msg],-1),competition,edge)
        c = self.core2(c,competition,edge)
        global_emb = torch.cat([t.sum(1)/valid.sum(1).clamp(min=1),c.mean(1),glob[:,:self.ng]],-1)
        embed = [t[k,i],c[k,q],pair,global_emb[k]]
        if self.matcher is not None:
            embed.append(self.matcher(x[k,i],y[k,q],pair))
        logits = x.new_full((len(x),size),-torch.inf)
        logits[k,a] = self.actor(torch.cat(embed,-1)).flatten()
        logits[torch.arange(len(x)),count] = self.wait(global_emb).flatten().masked_fill(~wait,-torch.inf)
        return logits,self.critic(global_emb).flatten()

    @torch.no_grad()
    def choose(self,z,sample):
        logits,v = self(pack([z]))
        logp = logits[0].log_softmax(-1)
        a = int(torch.multinomial(logp.exp(),1)) if sample else int(logp.argmax())
        i,q = np.nonzero(z['mask'])
        action = WAIT if a==len(i) else (z['ids'][i[a]],int(q[a]))
        return action,a,float(logp[a]),float(v[0])


def update(model,opt,buf,hp):
    if hp['gamma']!=1:
        raise ValueError('the accounting protocol requires gamma=1')
    z,a,old,v,reward = zip(*buf)
    old,values,actions = torch.tensor(old),torch.tensor(v),torch.tensor(a)
    adv = torch.zeros(len(z))
    gae,nxt = 0.,0.
    for i in reversed(range(len(z))):
        gae = reward[i]+nxt-v[i]+hp['lambda']*gae
        adv[i],nxt = gae,v[i]
    returns = adv+values
    adv = (adv-adv.mean())/(adv.std(unbiased=False)+1e-7)
    losses = []
    for epoch in range(hp['epochs']):
        for ix in torch.randperm(len(z)).chunk(hp['minibatches']):
            logits,value = model(pack([z[j] for j in ix.tolist()]))
            dist = Categorical(logits=logits)
            ratio = (dist.log_prob(actions[ix])-old[ix]).exp()
            clipped = ratio.clamp(1-hp['clip'],1+hp['clip'])
            policy = -torch.minimum(ratio*adv[ix],clipped*adv[ix]).mean()
            critic = (value-returns[ix]).square().mean()
            entropy = dist.entropy().mean()
            loss = policy + hp['value']*critic - hp['entropy']*entropy
            if not torch.isfinite(loss):
                raise FloatingPointError('nonfinite PPO loss')
            opt.zero_grad(set_to_none=True)
            loss.backward()
            grad = nn.utils.clip_grad_norm_(model.parameters(),hp['grad_norm'],error_if_nonfinite=True)
            opt.step()
            losses.append((loss.item(),policy.item(),critic.item(),entropy.item(),grad.item()))
    return dict(zip(('loss','policy','critic','entropy','grad'),np.mean(losses,axis=0).tolist()),
                updates=len(losses))
