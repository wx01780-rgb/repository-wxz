"""Aircraft-assembly computing workloads. No actuation; all parameters are simulation assumptions."""
from pathlib import Path
import sys,hashlib,json
from dataclasses import asdict,replace
import numpy as np
HERE=Path(__file__).resolve().parent
REPO=HERE.parent
for p in (REPO,REPO/'HGAT-PPO_Reproduction_V3.0',REPO/'v31'):sys.path.insert(0,str(p))
from environment.dag_generator import generate,paths,scenario
from environment.resource_model import validate
from environment.reward import score,increment
from source.features import TX,CX,PX
P=json.loads((HERE/'protocol.json').read_text(encoding='utf8'))

def make(case,index):
    c=scenario()
    opts=P['scenarios'][case]
    for k in ('period','mix','restrict','ddl'):
        if k in opts:c[k]=opts[k]
    c['capacity']=opts.get('capacity',2)
    c['network']['rate']=(np.array(c['network']['rate'])*opts.get('rate_factor',1.)).tolist()
    jobs,cores=generate(index,c)
    adjusted=[]
    for j in jobs:
        src=P['profile'][j.kind]['site']
        tasks=[]
        for t in j.tasks:
            remote=any(cores[q].tier for q in t.compatible)
            ok=tuple(q.id for q in cores if q.device==src or (q.tier!=0 and remote))
            tasks.append(replace(t,compatible=ok))
        adjusted.append(replace(j,tasks=tuple(tasks)))
    return Plant(tuple(adjusted),cores,c)

class Plant:
    def __init__(self,jobs,cores,cfg):
        validate(jobs,cores)
        self.jobs=jobs;self.cores=cores;self.cfg=cfg;self.m=len(jobs);self.q=len(cores)
        self.tasks=[t for j in jobs for t in j.tasks]
        self.n=n=len(self.tasks);q=self.q
        self.taskindex=idx={t.id:i for i,t in enumerate(self.tasks)}
        self.jid=jid=np.repeat(np.arange(len(jobs)),[len(j.tasks) for j in jobs])
        self.release=np.array([j.release for j in jobs],float)
        self.rel=self.release[jid]
        self.deadl=np.array([j.deadline for j in jobs])[jid]
        self.D=self.deadl-self.rel
        self.prio=np.array([j.priority for j in jobs])[jid]
        self.cat=cat=np.array([int(j.kind[1])-1 for j in jobs])[jid]
        self.src=src=np.array([P['profile'][j.kind]['site'] for j in jobs])[jid]
        self.dev=dev=np.array([c.device for c in cores]);self.tier=tier=np.array([c.tier for c in cores])
        self.speed=np.array([c.speed for c in cores])
        self.power=np.array([c.power for c in cores])
        self.w=w=np.array([t.workload for t in self.tasks])
        self.ok=np.zeros((n,q),bool)
        for i,t in enumerate(self.tasks):self.ok[i,list(t.compatible)]=True
        self.graph=g=np.zeros((n,n),bool)
        self.cp=np.zeros(n);self.vol=np.zeros((n,n))
        for j in jobs:
            for k,v in paths(j.tasks,j.edges,cores).items():self.cp[idx[k]]=v
            for e in j.edges:
                a,b=idx[e.source],idx[e.target]
                g[a,b]=True;self.vol[a,b]=e.data_size
        self.pred=[np.where(x)[0] for x in g.T]
        self.succ=[np.where(x)[0] for x in g]
        self.entry=~g.any(0);self.exit=~g.any(1)
        self.proc=w[:,None]/self.speed
        self.cpu=self.proc*self.power
        net=cfg['network'];self.txpow=powr=np.array(net['power'],float)
        self.rate=rt=np.array(net['rate'],float)
        self.lat=lat=np.array(net['latency'],float)
        self.ingress=np.array([P['profile'][j.kind]['entry_MB'] for j in jobs])[jid]*self.entry
        self.reply=np.array([P['profile'][j.kind]['reply_MB'] for j in jobs])[jid]*self.exit
        self.upload=np.where(self.entry[:,None]&(src[:,None]!=dev),lat[0,tier]+self.ingress[:,None]/rt[0,tier],0.)
        self.down=np.where(self.exit[:,None]&(src[:,None]!=dev),lat[tier,0]+self.reply[:,None]/rt[tier,0],0.)
        self.fixed_tx=self.upload*powr[0]+self.down*powr[tier]
        self.link_l=np.where(dev[:,None]!=dev,lat[tier[:,None],tier],0.)
        self.link_b=np.where(dev[:,None]!=dev,1./rt[tier[:,None],tier],0.)
        # E2 input channels, in work units, physical seconds and joules. No coordinates presumed.
        dataout=self.vol.max(1)+self.reply
        feat=np.column_stack([self.ingress+self.vol.sum(0),w,w,w,dataout,self.ok[:,tier>0].any(1)])
        rec=feat.copy()
        for i in reversed(range(n)):
            if len(self.succ[i]):rec[i]+=rec[self.succ[i]].mean(0)
        for a in range(self.m):
            sel=jid==a
            den=rec[sel&self.entry].mean(0)
            rec[sel]/=np.where(den==0,1,den)
        self.x0=np.column_stack([self.rel,g.sum(0),g.sum(1),feat,np.zeros((n,3)),np.zeros((n,2)),
                                 np.zeros((n,2)),rec]).astype(np.float32)
        # First two normalized core channels are tier markers, not invented geographic locations.
        self.y0=np.column_stack([500*(tier==1),500*(tier==2),self.speed,self.power/4,powr[tier],
                                 np.zeros((q,4))]).astype(np.float32)
        self.graphloop=g|np.eye(n,dtype=bool)
        self.digest=hashlib.sha256(json.dumps(self.payload(),sort_keys=True).encode()).hexdigest()
    def payload(self):
        return dict(jobs=[asdict(j) for j in self.jobs],cores=[asdict(c) for c in self.cores],
          links=self.cfg['network'],ingress=self.ingress.tolist(),reply=self.reply.tolist(),source=self.src.tolist())

class Online:
    def __init__(self,d):
        self.d=d;self.now=0.;self.free=np.zeros(d.q)
        self.where=np.full(d.n,-1,int);self.finish=np.full(d.n,np.inf)
        self.ready_at=d.rel.copy();self.left=d.graph.sum(0)
        self.response=np.full(d.m,np.inf);self.tail=np.zeros(d.m)
        self.remaining=np.bincount(d.jid).copy()
        self.tx=d.upload.copy();self.joules=d.fixed_tx.copy()
        self.cost=0.;self.rows=[];self.terminal=False
        self.advance()
    def advance(self):
        d=self.d;w=d.cfg['objective']
        while True:
            t=self.now
            active=(d.release<=t)&(self.response>t)
            if (self.response<=t).all():
                self.terminal=True;return
            pending=(self.where<0)&(d.rel<=t)
            running=(self.where>=0)&(self.finish>t)
            self.visible=pending|running
            self.count=np.bincount(self.where[running],minlength=d.q)
            available=self.count<d.cfg['capacity']
            self.ready=pending&(self.left==0)&(self.ready_at<=t)
            self.can=d.ok&self.ready[:,None]&available
            if self.can.any():return
            nxt=min(d.release[d.release>t].min(initial=np.inf),
                    self.finish[running].min(initial=np.inf),self.response[self.response>t].min(initial=np.inf))
            if not np.isfinite(nxt) or nxt<=t:raise RuntimeError('no reachable event')
            self.cost+=increment(w,[d.jobs[a] for a in np.flatnonzero(active)],t,nxt,0.)
            self.now=float(nxt)
    def planned(self,i,q):
        d=self.d
        data=self.now+self.tx[i,q]
        start=np.maximum(data,self.free[q])
        return start,start+d.proc[i,q],start-data
    def step(self,i,q):
        d=self.d
        if self.terminal or not (0<=i<d.n and 0<=q<d.q and self.can[i,q]):raise ValueError('illegal')
        old=self.cost;t=self.now
        a=d.jid[i];s,f,wait=self.planned(i,q)
        assert self.count[q]<d.cfg['capacity'] and s>=self.free[q] and t>=d.rel[i]
        self.finish[i]=self.free[q]=f
        self.where[i]=q
        for j in d.succ[i]:
            dt=d.link_l[q]+d.link_b[q]*d.vol[i,j]
            self.tx[j]=np.maximum(self.tx[j],dt)
            self.joules[j]+=dt*d.txpow[d.tier[q]]
            self.left[j]-=1;self.ready_at[j]=max(f,self.ready_at[j])
        if d.exit[i]:self.tail[a]=max(self.tail[a],f+d.down[i,q])
        self.remaining[a]-=1
        if not self.remaining[a]:self.response[a]=self.tail[a]
        w=d.cfg['objective']
        self.cost+=w['wE']*(d.cpu[i,q]+self.joules[i,q])/w['E0']
        self.rows.append((int(i),int(q),t,float(s),float(f),float(wait),float(d.cpu[i,q]),float(self.joules[i,q])))
        self.advance()
        return float(old-self.cost)
    def observe(self):
        d=self.d;t=self.now
        assert not self.terminal
        ids=np.flatnonzero(self.visible)
        pending=(self.where<0)&(d.rel<=t)
        cores=np.flatnonzero(d.ok[pending].any(0))
        live=d.ok[pending][:,cores].astype(np.float32)
        can=self.can[np.ix_(ids,cores)]
        i,q=np.nonzero(can);u,v=ids[i],cores[q]
        x=d.x0[ids].copy();y=d.y0[cores].copy()
        assigned=self.where[ids]>=0
        x[:,9]=np.where(self.ready[ids],-1,1)
        x[:,10]=np.where(assigned,1,-1)
        x[:,11]=np.where(assigned,self.finish[ids]-t,-1)
        x[:,14]=np.where(self.left[ids]==0,self.ready_at[ids],-1)
        x[:,15]=np.where(self.ready[ids],t-self.ready_at[ids],-1)
        y[:,5]=self.free[cores];y[:,6]=np.where(self.free[cores]<=t,t-self.free[cores],-1)
        y[:,7]=can.sum(0);y[:,8]=d.ok[np.ix_(ids,cores)].sum(0)
        pair_ready=np.maximum(self.ready_at[u],self.free[v])
        _,end,wait=self.planned(u,v)
        pair=np.column_stack([d.proc[u,v],d.cpu[u,v],d.upload[u,v],d.upload[u,v]*d.txpow[0],
                     t+self.tx[u,v],self.joules[u,v]-d.upload[u,v]*d.txpow[0],
                     np.where(pair_ready<=t,pair_ready,-1),t-self.ready_at[u]+np.maximum(0,t-self.free[v])])/PX
        rem=d.deadl[u]-t
        minproc=np.where(d.ok,d.proc,np.inf).min(1)
        target=end+d.down[u,v]+d.cp[u]-minproc[u]
        extra=np.column_stack([np.eye(5)[d.cat[u]],d.prio[u]/2,rem/d.D[u],(rem-d.cp[u])/d.D[u],
                               (d.deadl[u]-target)/d.D[u],d.prio[u]*np.maximum(0,target-d.deadl[u])/d.D[u]])
        p=np.column_stack((pair,wait,extra)).astype(np.float32)
        return x/TX,y/CX,d.graphloop[np.ix_(ids,ids)],live.T@live>0,can.astype(np.float32),p,i,q,u,v
    def result(self):
        assert self.terminal and len(self.rows)==self.d.n
        d=self.d;w=d.cfg['objective']
        energy=np.bincount(d.jid,weights=(d.cpu+self.joules)[np.arange(d.n),self.where])
        jobs=[score(w,j,self.response[a],energy[a]) for a,j in enumerate(d.jobs)]
        assert abs(sum(r['J'] for r in jobs)-self.cost)<1e-7
        return jobs
