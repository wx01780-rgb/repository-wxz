"""SI physical quantities. Completion timestamps exclude the final feedback hop."""
import hashlib
import numpy as np
from .corpus import CFG as C, ROOT

BANK=np.unpackbits(np.fromfile(ROOT/'configs/daggen.bits',np.uint8)).reshape(-1,16,16).astype(bool)
N=C['nodes']


def rates(xy,power):
    d=np.linalg.norm(xy[:,None]-xy[None,:],axis=-1)
    gain=10**(C['gain_dB']/10)/np.maximum(1,d)**2
    noise=10**((C['noise_dBm']-30)/10)
    return C['Hz']*np.log2(1+power[:,None]*gain/noise)


def validate(g):
    if g.ndim!=2 or g.shape[0]!=g.shape[1] or np.tril(g).any():
        raise ValueError('expected source-to-target DAG in topological order')


class Instance:
    def __init__(self,split,index,scale=(5,5),data=1.,cpu=1.,topo=0):
        m,e=self.scale=tuple(scale)
        start,limit={'train':(0,2000),'val':(2000,5),'test':(2005,30)}[split]
        if not 0<=index<limit or not 0<m<=20 or not 0<=topo<4 or (topo and split!='test'):
            raise ValueError('scenario index outside frozen corpus')
        # Jump-ahead streams. No reseeding by trial or method.
        idx=start+index
        rng=np.random.Generator(np.random.PCG64(C['seed']).jumped(idx+1))
        offset=20*idx if not topo else 40800+600*(topo-1)+20*index
        self.n=n=m*N
        self.m=m
        self.g=np.zeros((n,n),bool)
        for a in range(m):
            self.g[a*N:(a+1)*N,a*N:(a+1)*N]=BANK[offset+a]
        validate(self.g)
        self.owner=np.arange(n)//N
        self.pred=[np.flatnonzero(x).tolist() for x in self.g.T]
        self.succ=[np.flatnonzero(x).tolist() for x in self.g]
        self.exit=~self.g.any(1)
        self.release=np.full(m,float(C['release']))
        self.prog=rng.uniform(*C['program_MB'],n)*data
        self.out=rng.uniform(*C['output_MB'],n)*data
        local=rng.uniform(*C['cycles_G'],(n,1))*1e9*cpu
        self.cycles=local*np.column_stack((np.ones(n),rng.uniform(*C['factors'],(n,2))))
        self.oa=rng.random(n)>=C['local_probability']
        self.dvtype=dv=np.repeat(np.arange(3),[m,e,1])
        self.dev=np.repeat(np.arange(len(dv)),np.array(C['cores'])[dv])
        self.q=len(self.dev)
        self.tier=dv[self.dev]
        side=C['coverage_square_m']
        self.xy=np.vstack([rng.uniform(-side/2,side/2,(m+e,2)),[0.,0.]])
        self.power=10**((np.asarray(C['dBm'])[dv]-30)/10)
        self.rate=rates(self.xy,self.power)
        self.prepare()

    def prepare(self):
        dist=np.linalg.norm(self.xy[self.owner,None]-self.xy[self.dev],axis=-1)
        radius=np.array([0,*C['radii']])[self.tier]
        self.local=self.owner[:,None]==self.dev
        self.valid=self.local|((self.tier>0)&self.oa[:,None]&(dist<=radius))
        freq=np.array(C['GHz'])[self.tier]*1e9
        self.exe=self.cycles[:,self.tier]/freq
        self.ee=self.cycles[:,self.tier]*np.array(C['kappa'])[self.tier]*freq**2
        self.up=np.where(self.local,0,self.prog[:,None]*8e6/self.rate[self.owner[:,None],self.dev])
        self.eu=self.up*self.power[self.owner,None]
        self.down=np.where(self.exit[:,None]&~self.local,
                           self.out[:,None]*8e6/self.rate[self.dev,self.owner[:,None]],0)
        self.ed=self.down*self.power[self.dev]
        self.hop=8e6/self.rate[:,self.dev]
        self.hop[self.dev==np.arange(len(self.xy))[:,None]]=0
        wt,we=C['weights']
        self.best=np.where(self.valid,wt*self.exe+we*self.ee,np.inf).argmin(1)
        self.minimum=self.exe[np.arange(self.n),self.best]
        self.minenergy=self.ee[np.arange(self.n),self.best]
        self.digest=hashlib.sha256(b''.join(a.tobytes() for a in (self.g,self.cycles,self.prog,
                   self.out,self.oa,self.xy,self.dev,self.release,self.valid))).hexdigest()


class Env:
    def __init__(self,d):
        self.d=d
        n,q=d.n,d.q
        self.time=0.
        self.loc=np.full(n,-1,int)
        self.free=np.zeros(q)
        self.ft=np.zeros(n)
        self.start=np.zeros(n)
        self.delay=np.zeros((n,q))
        self.et=np.zeros_like(self.delay)
        self.rt=d.release[d.owner].copy()
        self.left=d.g.sum(0)
        self.assigned=np.zeros(n,bool)
        self.ecpu=np.zeros(n)
        self.ecomm=np.zeros(n)
        self.estimate=d.minimum.copy()
        self.estimate_e=d.minenergy.copy()
        self.fin_est=np.zeros(n)
        self.record=[]
        self.selected=0
        self.history={}
        self.future=np.zeros(n)
        self.part=np.array([self.potential(a) for a in range(d.m)])
        self.initial=float(self.part.sum())
        self.advance()

    def potential(self,a):
        # Equations 30–35. Recompute only the affected vehicle.
        d=self.d
        first=a*N
        ex=self.fin_est
        for i in range(first,first+N):
            if self.assigned[i]:
                ex[i]=self.ft[i]+d.down[i,self.loc[i]]
            else:
                latest=d.release[a]
                for j in d.pred[i]:
                    if ex[j]>latest:
                        latest=ex[j]
                ex[i]=latest+d.minimum[i]
        sl=slice(first,first+N)
        wt,we=C['weights']
        return wt*(ex[sl][d.exit[sl]].max()-d.release[a])+we*self.estimate_e[sl].sum()

    @property
    def done(self):
        return self.selected==self.d.n

    def advance(self):
        # All vehicles are released at t=0 in the paper experiments. No WAIT action.
        pending=(~self.assigned)&(self.left==0)
        if pending.any():
            self.time=max(self.time,float(self.rt[pending].min()))
        elif not self.done:
            raise RuntimeError('deadlock')
        self.ready=pending&(self.rt<=self.time)
        self.ids=np.flatnonzero(self.ready)

    def plan(self,i,q):
        d=self.d
        start=max(self.free[q],self.rt[i]+d.up[i,q],self.delay[i,q])
        finish=start+d.exe[i,q]
        return start,finish,d.ee[i,q],d.eu[i,q]+self.et[i,q]+d.ed[i,q]

    def step(self,i,q):
        d=self.d
        if not (0<=i<d.n and 0<=q<d.q and self.ready[i] and d.valid[i,q]):
            raise ValueError('illegal task-core pair')
        s,f,ec,et=self.plan(i,q)
        if s+1e-10<self.time or s<self.free[q]:
            raise ArithmeticError('invalid earliest start')
        self.record.append((int(i),int(q),self.time,s,f,ec,et))
        self.loc[i]=q
        self.assigned[i]=True
        self.selected+=1
        self.start[i],self.ft[i],self.free[q]=s,f,f
        self.ecpu[i],self.ecomm[i]=ec,et
        self.estimate_e[i]=ec+et
        dev=d.dev[q]
        for j in d.succ[i]:
            transfer=d.hop[dev]*d.out[i]
            self.delay[j]=np.maximum(self.delay[j],f+transfer)
            self.et[j]+=transfer*d.power[dev]
            self.rt[j]=max(self.rt[j],f)
            self.left[j]-=1
        a=d.owner[i]
        prev=self.part[a]
        self.part[a]=self.potential(a)
        self.advance()
        return float(prev-self.part[a])

    def objective(self):
        if not self.done:
            raise ValueError('incomplete')
        d=self.d
        finishes=np.where(d.exit,self.ft+d.down[np.arange(d.n),self.loc],-np.inf)
        flow=finishes.reshape(d.m,N).max(1)-d.release
        energy=float(self.ecpu.sum()+self.ecomm.sum())
        cost=C['weights'][0]*flow.sum()+C['weights'][1]*energy
        if not np.isclose(cost,self.part.sum(),rtol=1e-11):
            raise ArithmeticError('cost/return mismatch')
        return dict(cost=float(cost),delay=float(flow.sum()),cpu_J=float(self.ecpu.sum()),
                    tx_J=float(self.ecomm.sum()),energy=energy,initial=self.initial)
