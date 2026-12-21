"""Online, discrete-event simulator, SI seconds, decimal MB and joules."""
from workload import C,DEV,SPEED,POWER,TX,TIER,np,math
from heapq import heapify,heappop,heappush
from time import perf_counter_ns

def channel(a,b):
    if a==b:return (0.,0.)
    x,y=sorted((TIER[a],TIER[b]))
    l,r=C['links'][str(x)+str(y)]
    return l,1/r
CHANNEL=[[channel(a,b) for b in range(11)] for a in range(11)]
def delay(a,b,size):
    x,y=CHANNEL[a][b]
    return x+size*y
ARRIVE,FINISH,BACK=2,0,1
WAIT=None
TASK_FIELDS='job,node,core,assigned,arrival,start,finish,wait,cpu_J,tx_J,decision_ns'.split(',')
LINK_FIELDS='job,node,parent,sender,receiver,MB,send,receive,J'.split(',')
CLOCK_FIELDS='now,next,active,reward'.split(',')

class Environment:
    def __init__(self,jobs):
        self.jobs=jobs
        self.t=0.; self.done={};self.active=set()
        self.ready={}; self.scheduled={}; self.completed=set()
        self.events=[(j['at'],ARRIVE,i,-1) for i,j in enumerate(jobs)]
        heapify(self.events)
        self.tail=[0.]*34;self.count=[0]*34;self.peak=0
        self.energy=[0.]*len(jobs)
        self.tasks=[];self.links=[];self.clock=[]
        self.inc=[];self.release_ready={};self.admitted=set()
        self.expire=[];self.overdue=set();self.slope=0.
        self.process()
    @property
    def terminal(self):return len(self.done)==len(self.jobs)
    def offer(self,i,u):
        j=self.jobs[i];v=j['nodes'][u];a=j['src']
        packets=[(p,DEV[self.scheduled[i,p]],size) for p,size in v['pred']] or [(-1,a,v['upload'])]
        # compute communication by device; only released and ready nodes have candidate data
        dur=[max(delay(src,d,vol) for _,src,vol in packets) for d in range(11)]
        ret=[delay(d,a,v['out']) for d in range(11)] if u==len(j['nodes'])-1 else [0.]*11
        proc=[v['c']/speed for speed in SPEED]
        self.ready[i,u]=(packets,dur,proc,ret)
        self.release_ready[i,u]=self.t
    def process(self):
        while self.events and self.events[0][0]==self.t:
            _,typ,i,u=heappop(self.events)
            j=self.jobs[i]
            if typ==ARRIVE:
                self.active.add(i);self.admitted.add(i)
                heappush(self.expire,(j['at']+j['D'],i))
                for k,v in enumerate(j['nodes']):
                    if not v['pred']:self.offer(i,k)
            elif typ==FINISH:
                self.count[self.scheduled[i,u]]-=1
                self.completed.add((i,u))
                for k in range(u+1,len(j['nodes'])):
                    pred=j['nodes'][k]['pred']
                    if any(p==u for p,_ in pred) and all((i,p) in self.completed for p,_ in pred):self.offer(i,k)
            else:
                self.active.remove(i);self.done[i]=self.t
                if i in self.overdue:
                    self.overdue.remove(i);self.slope-=j['p']/j['D']
                    if not self.overdue:self.slope=0.
        self.peak=max(self.peak,len(self.active))
    def can_wait(self):
        return not self.terminal and (any(self.count) or not self.ready or min(self.count)>=2)
    def wait(self):
        if not self.can_wait():raise ValueError('illegal WAIT')
        if not self.events:raise RuntimeError('unreachable')
        nxt=self.events[0][0]
        if nxt<=self.t or nxt>120:raise RuntimeError(('clock',self.t,nxt))
        # Integrate delay and weighted overrun. Deadlines are internal integration knots only.
        last=self.t;late=0.
        while self.expire and self.expire[0][0]<nxt:
            dl,i=heappop(self.expire)
            if i not in self.active:continue
            late+=(dl-last)*self.slope
            last=dl;j=self.jobs[i];self.slope+=j['p']/j['D'];self.overdue.add(i)
        late+=(nxt-last)*self.slope
        r=-(.4*(nxt-self.t)*len(self.active)/.2+.4*late)
        self.clock.append((self.t,nxt,len(self.active),r))
        self.t=nxt;self.process();self.inc.append(r)
        return r
    def step(self,action,ns=0):
        if action is WAIT:return self.wait()
        i,u,q=action
        if self.terminal or (i,u) not in self.ready or q<0 or q>=34 or self.count[q]>=2:
            raise ValueError(('illegal allocation',action))
        j=self.jobs[i];d=DEV[q];t=self.t
        packets,dur,proc,ret=self.ready.pop((i,u))
        available=t+dur[d];start=max(available,self.tail[q]);finish=start+proc[d]
        ej=0.
        for p,a,mb in packets:
            dt=delay(a,d,mb);w=TX[a]*dt;ej+=w
            self.links.append((i,u,p,a,d,mb,t,t+dt,w))
        if u==len(j['nodes'])-1:
            dt=ret[d];w=TX[d]*dt;ej+=w
            self.links.append((i,-1,u,d,j['src'],j['nodes'][u]['out'],finish,finish+dt,w))
            heappush(self.events,(finish+dt,BACK,i,u))
        cpu=POWER[d]*proc[d];self.energy[i]+=cpu+ej
        self.tasks.append((i,u,q,t,available,start,finish,start-available,cpu,ej,ns))
        self.tail[q]=finish;self.count[q]+=1;self.scheduled[i,u]=q
        heappush(self.events,(finish,FINISH,i,u))
        r=-.2*(cpu+ej);self.inc.append(r)
        return r
    def choose(self,rule):
        if not self.ready:return WAIT
        qs=[q for q,n in enumerate(self.count) if n<2 and (rule!='D8' or DEV[q]==8)]
        if not qs:return WAIT
        if rule=='EDF':
            key=min(self.ready,key=lambda k:(self.jobs[k[0]]['at']+self.jobs[k[0]]['D'],*k))
            pairs=[(key,self.ready[key])]
        elif rule=='D8':
            key=min(self.ready)
            if key[1]!=len(self.scheduled):return WAIT
            pairs=[(key,self.ready[key])]
        else:
            if rule!='EFT':raise ValueError(rule)
            pairs=self.ready.items()
        best=None;t=self.t
        for (i,u),(_,dur,proc,ret) in pairs:
            for q in qs:
                d=DEV[q]
                ft=max(t+dur[d],self.tail[q])+proc[d]+ret[d]
                rank=(ft,i,u,q)
                if best is None or rank<best:best=rank
        return best[1:]
    def run(self,rule):
        assert rule in ('EDF','EFT','D8')
        while not self.terminal:
            t0=perf_counter_ns();a=self.choose(rule)
            self.step(a,perf_counter_ns()-t0)
        assert not self.events and not self.active and not self.ready and not any(self.count)
        return self
    def results(self):
        assert self.terminal
        rows=[]
        for i,j in enumerate(self.jobs):
            T=self.done[i]-j['at'];E=self.energy[i]
            U=max(0.,T-j['D'])/j['D']
            cost=(.4*T/.2,.2*E,.4*j['p']*U)
            rows.append(dict(job=i,src=j['src'],kind='T'+str(j['kind']),tp=j['tp'],branches=j['b'],
              release=j['at'],deadline=j['at']+j['D'],feedback=self.done[i],T=T,E=E,U=U,late=int(U>0),
              J=sum(cost),cost_T=cost[0],cost_E=cost[1],cost_U=cost[2]))
        return rows
