"""Table V baselines. See reports/03_对照.md for limits of reconstruction."""
import numpy as np
import torch
from torch import nn
from .model import C,N
from .network import Joint

GRAPH=('HGAT-PPO','HGAT-A2C','HGCN-PPO','HGCN-A2C')
SEQUENTIAL=('VTSPO','ODCO')
RULES=('ALE','ROE','LPGO')


def priorities(d,comm):
    cost=np.where(d.valid,d.exe,0).sum(1)/d.valid.sum(1)
    rank=np.zeros(d.n)
    for i in range(d.n-1,-1,-1):
        transfer=0
        if comm:
            choices=np.unique(d.dev[d.valid[i]])
            if len(choices)>1:
                transfer=np.mean(8e6*d.out[i]/d.rate[np.ix_(choices,choices)][~np.eye(len(choices),dtype=bool)])
        rank[i]=cost[i]+max((rank[j]+transfer for j in d.succ[i]),default=0)
    return rank


def seqstate(s,rank,odco):
    d=s.d
    i=s.ids[rank[s.ids].argmax()]
    u=d.owner[i]
    if not hasattr(d,'seqbase'):
        d.seqbase=np.column_stack((d.cycles/3e9,d.prog/10,d.out,d.oa,d.g.sum(1)/5,d.g.sum(0)/5)).astype(np.float32)
        d.seqcores=[np.flatnonzero(d.valid[j]) for j in range(d.n)]
        d.seqpair=np.stack([d.exe/2,d.ee/50,d.up/4,d.eu,d.down,d.ed],-1).astype(np.float32)
        d.seqpair=np.pad(d.seqpair,((0,0),(0,0),(0,4)))
    ids=d.seqcores[i]
    start=u*N
    x=np.empty((N,10),np.float32)
    x[:,:8]=d.seqbase[start:start+N]
    x[:,8]=s.assigned[start:start+N]
    x[:,9]=s.ft[start:start+N]/10
    p=d.seqpair[i,ids]
    p[:,6]=s.free[ids]/10
    p[:,7]=s.delay[i,ids]/10
    p[:,8]=s.et[i,ids]
    p[:,9]=s.rt[i]/10
    # Each ODCO actor sees only its own 16-node application and action history.
    history=s.history.get(u,[])
    h=np.zeros((N,10),np.float32)
    if history:
        h[:len(history)]=history
    return (x,i-start,p,h,len(history),np.full(len(ids),i),ids)


class SequentialPolicy(nn.Module):
    def __init__(self,odco):
        super().__init__()
        self.odco=odco
        if odco:
            self.cnn=nn.Sequential(nn.Conv1d(10,16,3,padding=1),nn.ELU(),nn.Conv1d(16,16,3,padding=1),nn.ELU())
            self.history=nn.Linear(10,16)
            self.att=nn.MultiheadAttention(16,4,batch_first=True)
            size=16*3+10
        else:
            size=N*10+20
        def fc(dim):
            return nn.Sequential(nn.Linear(dim,64),nn.Tanh(),nn.Linear(64,64),nn.Tanh(),nn.Linear(64,1))
        self.actor=fc(size+10)
        self.critic=fc(size)

    @staticmethod
    def batch(states):
        x,ids,p,h,length,_,_=zip(*states)
        idx=np.repeat(np.arange(len(p)),[len(a) for a in p])
        col=np.concatenate([np.arange(len(a)) for a in p])
        return (*map(torch.from_numpy,(np.stack(x),np.asarray(ids),np.concatenate(p),np.stack(h),
                 np.asarray(length),idx,col)),max(map(len,p)))

    def forward(self,batch):
        x,i,p,h,length,b,j,m=batch
        ids=torch.arange(len(x))
        means=p.new_zeros(len(x),10).index_add(0,b,p)/torch.bincount(b)[:,None]
        if self.odco:
            nodes=self.cnn(x.transpose(1,2)).transpose(1,2)
            q=nodes[ids,i]
            kv=self.history(h)
            mask=torch.arange(N)[None,:]>=length.clamp_min(1)[:,None]
            v=self.att(q[:,None],kv,kv,key_padding_mask=mask,need_weights=False)[0][:,0]
            state=torch.cat([q,nodes.mean(1),v*(length>0)[:,None],means],1)
        else:
            state=torch.cat([x.flatten(1),x[ids,i],means],1)
        logits=x.new_full((len(x),m),-torch.inf)
        logits[b,j]=self.actor(torch.cat([state[b],p],1)).flatten()
        return logits,self.critic(state).flatten()


def network(method):
    if method in GRAPH:
        return Joint(method.startswith('HGCN'))
    if method in SEQUENTIAL:
        return SequentialPolicy(method=='ODCO')
    raise ValueError(method)


def relaxation(d):
    """Continuous placement LP. Equivalent cores aggregated by device for the bound."""
    from scipy.optimize import linprog
    from scipy.sparse import coo_matrix
    n=d.n
    devices,first,count=np.unique(d.dev,return_index=True,return_counts=True)
    allowed=d.valid[:,first]
    # Each variable is a fraction on one allowed device, or an event timestamp.
    ii,jj=np.nonzero(allowed)
    loc=np.full_like(allowed,-1,dtype=int)
    loc[ii,jj]=np.arange(len(ii))
    finish=np.arange(n)+len(ii)
    job=np.arange(d.m)+len(ii)+n
    wt,we=C['weights']
    obj=np.zeros(job[-1]+1)
    obj[job]=wt
    obj[:len(ii)]=we*(d.ee+d.eu+d.ed)[ii,first[jj]]
    eq=coo_matrix((np.ones(len(ii)),(ii,np.arange(len(ii)))),shape=(n,len(obj)))
    rr,cc,values,bb=[],[],[],[]
    def add(pairs,bound=0):
        for k,val in pairs:
            if k>=0 and val:
                rr.append(len(bb)); cc.append(k); values.append(val)
        bb.append(bound)
    for i in range(n):
        dev=np.flatnonzero(allowed[i])
        calc=[(loc[i,j],d.exe[i,first[j]]) for j in dev]
        upload=[(loc[i,j],d.up[i,first[j]]) for j in dev]
        common=calc+upload+[(finish[i],-1)]
        if not d.pred[i]:
            add(common,-d.release[d.owner[i]])
        for a in d.pred[i]:
            add(common+[(finish[a],1)])
            # Convex lower bounds on each predecessor transfer using minimum
            # cost away from a source device and the difference in fractions.
            for j in np.flatnonzero(allowed[a]):
                other=dev[dev!=j]
                if not len(other):
                    continue
                dt=min(d.hop[j,first[other]])*d.out[a]
                add(calc+[(finish[a],1),(finish[i],-1),(loc[a,j],dt),(loc[i,j],-dt)])
        if d.exit[i]:
            add([(finish[i],1),(job[d.owner[i]],-1)]+[(loc[i,j],d.down[i,first[j]]) for j in dev])
    for u in range(d.m):
        for j in devices:
            terms=[(loc[i,j],d.exe[i,first[j]]) for i in range(u*N,(u+1)*N) if allowed[i,j]]
            if terms:
                add(terms+[(job[u],-count[j])],-count[j]*d.release[u])
    mat=coo_matrix((values,(rr,cc)),shape=(len(bb),len(obj)))
    res=linprog(obj,A_ub=mat,b_ub=bb,A_eq=eq,b_eq=np.ones(n),bounds=(0,None),method='highs')
    if not res.success:
        raise RuntimeError(res.message)
    return res.x[finish],float(res.fun-wt*d.release.sum())


def rule(s,method,rng,orders):
    d=s.d
    if method=='LPGO':
        i=s.ids[orders[s.ids].argmin()]
    else:
        i=s.ids[0]
    if method=='ROE':
        return i,int(rng.choice(np.flatnonzero(d.valid[i])))
    ids=np.flatnonzero(d.local[i] if method=='ALE' else d.valid[i])
    if method=='ALE':
        return i,ids[s.free[ids].argmin()]
    wt,we=C['weights']
    finish=np.maximum(np.maximum(s.free[ids],s.rt[i]+d.up[i,ids]),s.delay[i,ids])+d.exe[i,ids]
    score=wt*(finish+d.down[i,ids])+we*(d.ee[i,ids]+d.eu[i,ids]+d.ed[i,ids]+s.et[i,ids])
    return i,ids[score.argmin()]
