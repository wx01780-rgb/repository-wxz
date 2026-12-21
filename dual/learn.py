"""Packed PyTorch E2. True successor lists replace dense task adjacency.
All chunks accumulate into ONE full-window PPO gradient per epoch."""
from bridge import *
import torch
import torch.nn.functional as F

def minibatches(obs,limit=9000):
    start=nn=rr=0
    for j,(n,r,_) in enumerate(obs):
        if j!=start and (nn+n>limit or j-start>=96 or rr+r>12000):
            yield start,j
            start=j;nn=rr=0
        nn+=n;rr+=r
    if start<len(obs):yield start,len(obs)
def prepare(batch):
    ns,rs,raw=zip(*batch)
    n=sum(ns);b=len(batch);r=sum(rs)
    X=np.empty((n,22),np.float32);Y=np.empty((b,34,9),np.float32)
    G=np.empty((n,6),np.int32);P=np.empty((r,9),np.float32)
    I=np.empty(r,np.int32);Q=np.empty(r,np.int32)
    a=off=0
    for k,z in enumerate(batch):
        x,y,g,p,i,q=decode(z)
        X[a:a+len(x)]=x;Y[k]=y;G[a:a+len(x)]=np.where(g<0,-1,g+a)
        P[off:off+len(i)]=p;I[off:off+len(i)]=i+a;Q[off:off+len(i)]=q
        a+=len(x);off+=len(i)
    live=np.flatnonzero(X[:,9]<0)
    owners=np.repeat(np.arange(b),ns)
    act=np.repeat(np.arange(b),rs)
    col=np.arange(r)-np.repeat(np.cumsum(rs)-rs,rs)
    return [torch.from_numpy(t) for t in (X,Y,G,P,I.astype('int64'),Q.astype('int64'),live,owners,act,col,np.asarray(ns,np.float32))],max(rs)
def tasklayer(layer,x,graph):
    n=len(x);r=layer.r;d=layer.d
    h=layer.W(x).reshape(n,r,d)
    # Singletons have exactly one successor (self), so their attention is one.
    active=torch.where(graph[:,1]>=0)[0]
    g=graph[active].long()
    row=(h[active]*layer.A[0]).sum(-1)
    col=(h*layer.A[1]).sum(-1)
    score=row[:,None,:]+col[g]
    prob=F.leaky_relu(score,.2).masked_fill((g<0)[:,:,None],-1e9).softmax(1)
    z=(h[g]*prob[:,:,:,None]).sum(1)
    h=h.index_copy(0,active,z)
    return F.elu(h.mean(1) if layer.last else h.reshape(n,r*d))
def packed(net,batch):
    (x,y,g,p,i,q,live,owners,act,col,ns),maxr=batch
    b=len(y)
    t=tasklayer(net.t2,tasklayer(net.t1,x,g),g)
    def accumulate(values,idx):return values.new_zeros((b,values.shape[1])).index_add_(0,idx,values)
    seen=owners[live]
    cnt=torch.bincount(seen,minlength=b).to(t.dtype)[:,None]
    av=accumulate(t[live],seen)/cnt
    ready=(y[:,:,7]>0).float()
    h=torch.cat([y,av[:,None,:]*ready[:,:,None]],dim=2)
    mask=ready[:,:,None]*ready[:,None,:]
    def core(layer,x1):
        z=layer.W(x1).reshape(b,34,layer.r,layer.d).transpose(1,2)
        score=(z*layer.A[0,:,None]).sum(-1).unsqueeze(-1)+(z*layer.A[1,:,None]).sum(-1).unsqueeze(-2)
        edge=accumulate(layer.edge(x[live]),seen)
        prob=F.leaky_relu(score+mask[:,None]*edge[:,:,None,None],.2).softmax(-1)
        h=prob@z
        return F.elu(h.mean(1) if layer.last else h.transpose(1,2).reshape(b,34,-1))
    h=core(net.c2,core(net.c1,h))
    glob=torch.cat((accumulate(t,owners)/ns[:,None],h.mean(1)),dim=-1)
    scores=net.actor(torch.cat((t[i],h[act,q],p[:,:8],glob[act],p[:,8:9]),dim=-1)).flatten()
    logits=x.new_full((b,maxr),-torch.inf)
    logits[act,col]=scores
    return logits,net.critic(glob).flatten()

def update(net,opt,obs,vec):
    a,old,v0,r=vec
    td=r+torch.cat([v0[1:],torch.zeros(1)])-v0
    adv=0.;arr=[]
    for d in reversed(td.tolist()):
        adv=d+.98*adv;arr.append(adv)
    gae=torch.tensor(arr[::-1]);adv=(gae-gae.mean())/(gae.std(unbiased=False)+1e-8)
    nc=len(obs);slices=list(minibatches(obs));stats=[]
    for epoch in range(4):
        opt.zero_grad(set_to_none=True)
        totals=np.zeros(6);tail=0.
        # Chunks run backwards for the TD target crossing chunk boundaries.
        for start,end in reversed(slices):
            sl=slice(start,end)
            logits,v=packed(net,prepare(obs[sl]))
            lp=logits.log_softmax(-1)
            ent=-(lp.exp()*lp.masked_fill(~torch.isfinite(lp),0)).sum()/nc
            delta=lp[torch.arange(end-start),a[sl]]-old[sl]
            ratio=delta.exp();clip=ratio.clamp(.8,1.2)
            actor=-torch.minimum(ratio*adv[sl],clip*adv[sl]).sum()/nc
            target=r[sl]+torch.cat((v[1:].detach(),v.new_tensor([tail])))
            tail=float(v[0].detach())
            critic=(v-target).square().sum()/nc
            loss=actor+.5*critic-.01*ent
            loss.backward()
            totals+=np.asarray([actor.item(),critic.item(),ent.item(),loss.item(),((ratio-1)-delta).sum().item()/nc,(ratio!=clip).sum().item()/nc])
        grad=torch.nn.utils.clip_grad_norm_(net.parameters(),float('inf'),error_if_nonfinite=True)
        assert np.isfinite(totals).all()
        opt.step()
        stats.append(dict(zip(('actor','critic','entropy','loss','KL','clip'),totals.tolist()),grad=grad.item()))
    return stats
def trajectory(net,jobs,keep=False):
    w=weights(net);s=Environment(jobs);enc=Encoder(s);advance(s)
    obs=[];acts=[];old=[];v=[];r=[]
    while not s.terminal:
        z=enc.view();out=forward(z,w)
        lp=torch.from_numpy(out[:-1]).log_softmax(-1)
        a=int(torch.multinomial(lp.exp(),1)) if keep else int(lp.argmax())
        act=enc.act(z,a)
        dr=s.step(act);enc.update(act);dr+=advance(s)
        if keep:
            obs.append(z);acts.append(a);old.append(float(lp[a]));v.append(float(out[-1]));r.append(dr)
    return s,obs,(torch.tensor(acts),torch.tensor(old),torch.tensor(v),torch.tensor(r))
