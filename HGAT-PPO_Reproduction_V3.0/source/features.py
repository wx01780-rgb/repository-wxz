"""Table II features, before and after fixed scaling. Task graph rows query successors."""
import numpy as np
from .model import N

TX=np.array([10,5,5,10,3,3,3,1,1,1,1,5,500,500,10,10]+[1]*6,np.float32)
CX=np.array([500,500,4,2.5,1,10,10,16,80],np.float32)
PX=np.array([2,50,5,1,10,1,10,10],np.float32)


def static(d):
    # The static tuple order follows III-B. Convert cycles to Gcycles for storage.
    base=np.column_stack([d.prog,d.cycles/1e9,d.out,d.oa])
    future=base.copy()
    for i in range(d.n-1,-1,-1):
        if d.succ[i]:
            future[i]+=future[d.succ[i]].mean(0)
    for k in range(d.m):
        sl=slice(k*N,(k+1)*N)
        denom=future[sl][~d.g[:,sl].any(0)].mean(0)
        future[sl]/=np.where(denom==0,1,denom)
    d.x0=np.column_stack([d.release[d.owner],d.g.sum(0),d.g.sum(1),base,
                          np.zeros((d.n,3)),d.xy[d.owner],np.zeros((d.n,2)),future]).astype(np.float32)
    from .model import C
    d.y0=np.column_stack([d.xy[d.dev],np.array(C['GHz'])[d.tier],np.array(C['kappa'])[d.tier]*1e27,
                          d.power[d.dev],np.zeros((d.q,4))]).astype(np.float32)
    d.adj=d.g|np.eye(d.n,dtype=bool)


def observe(s,normalize=True):
    d,t=s.d,s.time
    if not hasattr(d,'x0'):
        static(d)
    keep=~s.assigned|(s.ft>t)
    ids=np.flatnonzero(keep)
    remain=d.valid[~s.assigned]
    cores=np.flatnonzero(remain.any(0))
    pending=remain[:,cores].astype(np.float32)
    can=(d.valid[np.ix_(ids,cores)]&s.ready[ids,None])
    i,q=np.nonzero(can)
    ii,qq=ids[i],cores[q]
    x=d.x0[ids]
    x[:,9]=np.where(s.ready[ids],-1,1)
    x[:,10]=np.where(s.assigned[ids],1,-1)
    x[:,11]=np.where(s.assigned[ids],s.ft[ids]-t,-1)
    known=(s.left[ids]==0)&(s.rt[ids]<=t)
    x[:,14]=np.where(known,s.rt[ids],-1)
    x[:,15]=np.where(s.ready[ids],t-s.rt[ids],-1)
    y=d.y0[cores]
    y[:,5]=s.free[cores]
    y[:,6]=np.where(s.free[cores]<=t,t-s.free[cores],-1)
    y[:,7]=can.sum(0)
    y[:,8]=d.valid[np.ix_(ids,cores)].sum(0)
    pair_time=np.maximum(s.rt[ii],s.free[qq])
    p=np.column_stack([d.exe[ii,qq],d.ee[ii,qq],d.up[ii,qq],d.eu[ii,qq],
                       s.delay[ii,qq],s.et[ii,qq],np.where(pair_time<=t,pair_time,-1),
                       t-s.rt[ii]+np.maximum(0,t-s.free[qq])]).astype(np.float32)
    if normalize:
        x/=TX
        y/=CX
        p/=PX
    return (x,y,d.adj[np.ix_(ids,ids)],pending.T@pending>0,can.astype(np.float32),
            p,i,q,ii,qq)


def competition(z):
    # Explicit audit path. The network projects before summing to avoid a Q x Q x 22 buffer.
    x,_,_,_,can=z[:5]
    return np.einsum('iq,ir,id->qrd',can,can,x,optimize=True)
