from pathlib import Path
import sys,os,math,json,ctypes as ct,time,hashlib,random
HERE=Path(__file__).resolve().parent
R=HERE.parent
for p in [R/'HGAT-PPO_Reproduction_V3.0',R/'v31',R/'v41']:sys.path.insert(0,str(p))
from workload import C,DEV,SPEED,POWER,TIER,TX,np,sha,load,snapshot,read,save
from engine import Environment,delay
from files import table,records
from state import observe
from functools import lru_cache
@lru_cache(None)
def library():
    lib=ct.CDLL(str(Path(os.environ['DUAL_LIB']).resolve()))
    ptr=ct.c_void_p;I=ct.c_int
    lib.pack.argtypes=[I,ptr,ct.c_double]+[ptr]*8+[I,ptr]
    lib.forward.argtypes=[I,I,ptr,ptr,ptr]
    return lib
def model(seed):
    import torch
    from variants import Variant
    torch.set_num_threads(1);torch.use_deterministic_algorithms(True);torch.manual_seed(seed)
    random.seed(seed);np.random.seed(seed)
    return Variant('E2')
def weights(net):
    blocks=[]
    for m in [net.t1,net.t2,net.c1,net.c2]:
        blocks+=[m.W.weight.T,m.A]
        if m.core:blocks.append(m.edge.weight)
    for m in [net.actor,net.critic]:
        blocks+=[m[0].weight.T,m[0].bias,m[2].weight,m[2].bias]
    return np.concatenate([v.detach().numpy().reshape(-1) for v in blocks])
RES=np.array([[int(TIER[d]==1),int(TIER[d]==2),SPEED[d],POWER[d]/10,TX[d]/10,0,0,0,0,POWER[d]] for d in DEV],np.float32)
def ptr(a):return a.ctypes.data
class Encoder:
    """Compile fixed parts of observation per job. Select only admitted, unfinished nodes."""
    def __init__(self,s):
        self.s=s;self.keys=[];self.loc={};self.active={}
        self.lib=library()
        count=sum(len(j['nodes']) for j in s.jobs)
        assert count<=24000
        self.base=np.zeros((count,22),np.float32)
        self.down=np.full((count,5),-1,np.int32)
        self.release=np.empty(count)
        self.times=np.full((count,2),-1.)
        self.wire=np.zeros((count,34,5))
        for i,j in enumerate(s.jobs):
            nodes=j['nodes'];off=len(self.keys)
            cp=[0]*len(nodes)
            for u in reversed(range(len(nodes))):
                v=nodes[u];c=v['c'];a=j['at'];D=j['D']
                self.release[off+u]=a
                kids=[k for k in range(u+1,len(nodes)) if any(p==u for p,_ in nodes[k]['pred'])]
                cp[u]=c+max((cp[k] for k in kids),default=0.)
                self.down[off+u,:len(kids)]=[off+k for k in kids]
                self.base[off+u]=[a/.2,len(v['pred']),len(kids),v['upload']+sum(w for _,w in v['pred']),c/.2,c/.2,c/.2,v['out'],1,
                      0,0,0,D/.2,(a+D)/.2,0,0,j['src'],cp[u]/.2,j['p'],v['upload'],v['out'] if u==len(nodes)-1 else 0.,0]
                self.loc[i,u]=off+u
            self.keys.extend((i,u) for u in range(len(nodes)))
        self.next=0;self.done=0;self.running={};self.seen=set()
        self.const=[ptr(a) for a in (self.base,self.down,self.times,self.release,self.wire,RES)]
    def view(self):
        s=self.s
        while self.next<len(s.jobs) and self.next in s.admitted:
            i=self.next
            for u in range(len(s.jobs[i]['nodes'])):self.active[self.loc[i,u]]=None
            self.next+=1
        for k in list(self.running):
            if k in s.completed:del self.active[self.running.pop(k)]
        for k in s.ready.keys()-self.seen:
            i,u=k;j=s.jobs[i]
            ix=self.loc[k];self.times[ix,0]=s.release_ready[k]
            packets,dur,proc,ret=s.ready[k]
            w=[]
            for d in range(11):
                up=dur[d] if not j['nodes'][u]['pred'] else 0.
                en=sum(TX[b]*delay(b,d,z) for p,b,z in packets if p>=0)+TX[d]*ret[d]
                w.append((up,up*TX[j['src']],dur[d],en,proc[d]))
            self.wire[ix]=[w[d] for d in DEV]
        self.seen=set(s.ready)
        ids=np.fromiter(self.active,np.int32,len(self.active))
        n=len(ids);r=len(s.ready)*sum(v<2 for v in s.count)
        out=np.empty(n*28+306+r*11,np.float32)
        tail=np.asarray(s.tail);count=np.asarray(s.count,np.int32)
        ret=self.lib.pack(n,ptr(ids),s.t,ptr(tail),ptr(count),*self.const,r,ptr(out))
        assert ret==r and ret>0
        self.ids=ids
        return n,r,out
    def update(self,action):
        i,u,q=action
        ix=self.loc[i,u];self.running[i,u]=ix
        self.times[ix,1]=self.s.tail[q]
    def act(self,obs,a):
        n,r,b=obs
        return (*self.keys[self.ids[int(b[a-2*r])]],int(b[a-r]))
def forward(obs,W):
    n,r,b=obs
    ret=np.empty(r+1,np.float32)
    assert library().forward(n,r,ptr(b),ptr(W),ptr(ret))==len(W)
    return ret
def decode(obs):
    n,r,b=obs
    t=n*28
    return (b[:22*n].reshape(n,22),b[t:t+306].reshape(34,9),b[22*n:t].reshape(n,6).astype(np.int32),
        b[t+306:-2*r].reshape(r,9),b[-2*r:-r].astype(np.int32),b[-r:].astype(np.int32))
def validate_obs(e,z):
    s=e.s
    x,y,adj,h,mask,p,i,q=observe(s)['inputs']
    a,b,g,l,j,r=decode(z)
    for u,v in [(x,a),(y,b),(p[:,:9],l),(i,j),(q,r)]:
        assert np.array_equal(u,v),(u.shape,v.shape,np.max(abs(u-v)))
    graph=np.zeros_like(adj)
    k,d=np.where(g>=0);graph[k,g[k,d]]=True
    assert np.array_equal(adj,graph) and h.all() and int(mask.sum())==len(r)
    return x,y,adj,h,mask,p,i,q,i,q
def advance(s):
    dr=0.
    while not s.terminal and (not s.ready or min(s.count)==2):dr+=s.wait()
    return dr
