"""Visible graph tensors. Use only released jobs, their edges and core state."""
import numpy as np
from .dag_generator import paths
from .scheduler_env import WAIT


def initialize(s):
    m = len(s.cores)
    s._base = np.array([[q.speed/8,q.power/20,*[q.tier==i for i in range(3)]] for q in s.cores],np.float32)
    s._known, s._static, s._links, s._cp = set(), {}, {}, {}
    s._speed = np.array([q.speed for q in s.cores])
    s._power = np.array([q.power for q in s.cores])
    s._identity = np.eye(m,dtype=bool)
    net = s.cfg['network']
    tier = np.array([q.tier for q in s.cores])
    dev = np.array([q.device for q in s.cores])
    diff = dev[:,None]!=dev
    s._lat = diff*np.array(net['latency'])[np.ix_(tier,tier)]
    s._inverse = diff/np.array(net['rate'])[np.ix_(tier,tier)]
    s._send = np.array(net['power'])[tier]


def observe(s):
    if not hasattr(s,'_known'):
        initialize(s)
    m, now = len(s.cores),s.now
    for j in s.active.values():
        if j.id in s._known:
            continue
        s._known.add(j.id)
        s._cp.update(paths(j.tasks,j.edges,s.cores))
        for t in j.tasks:
            i = t.id
            comp = np.zeros(m,bool)
            comp[list(t.compatible)] = True
            s._static[i] = (comp, [t.workload/5,t.program_size/10,len(s.pred[i])/8,len(s.succ[i])/8,
                                    sum(e.data_size for e in s.pred[i])/20,
                                    sum(e.data_size for e in s.succ[i])/20,comp.mean(),s._cp[i]/5],
                            [float(j.kind==k) for k in s.cfg['types']])
    ids = tuple(i for i,v in s.status.items() if v!='done')
    idx = {i:k for k,i in enumerate(ids)}
    n = len(ids)
    graph = np.eye(n,dtype=bool)
    x = np.empty((n,22),np.float32)
    comp = np.empty((n,m),bool)
    candidates = np.zeros((n,m),bool)
    free = np.maximum(np.asarray(s.free)-now,0.)
    for k,i in enumerate(ids):
        t = s.tasks[i]
        j = s.active[t.job_id]
        for e in s.succ[i]:
            if e.target in idx:
                graph[k,idx[e.target]] = True
        compatible,base,onehot = s._static[i]
        pending = s.status[i]=='pending'
        ready = s.ready(i)
        remaining = 0 if pending else s.alloc[i].finish-now
        cp = s._cp[i]
        if not pending:
            cp = remaining + max((s._cp[e.target] for e in s.succ[i]),default=0.)
        slack = j.deadline-now-cp
        comp[k] = compatible
        if ready:
            candidates[k] = compatible
            if i not in s._links:
                delay,tx = np.zeros(m),np.zeros(m)
                for e in s.pred[i]:
                    a = s.alloc[e.source].core
                    dt = s._lat[a]+e.data_size*s._inverse[a]
                    delay = np.maximum(delay,dt)
                    tx += s._send[a]*dt
                rt = max((s.alloc[e.source].finish for e in s.pred[i]),default=j.release)
                s._links[i] = delay,tx,rt
        age = (now-s._links[i][2])/5 if ready else 0.
        x[k] = [*base,ready,s.status[i]=='transmitting',s.status[i]=='running',
                remaining/5,(now-j.release)/5,age,*onehot,(j.deadline-now)/5,j.priority/2,slack/5]
    pending_mask = (x[:,9]+x[:,10])==0
    possible = comp & pending_mask[:,None]
    mask = candidates & (free==0)
    shared = possible.astype(np.float32)
    competition = (shared.T@shared>0) | s._identity
    can = candidates.astype(np.float32)
    # Per-core distribution of competing ready jobs by urgency.
    y = np.column_stack((s._base,free/5,possible.sum(0)/32,can.sum(0)/16,
                         can.T@(x[:,-1]<0)/16,can.T@((x[:,-1]>=0)&(x[:,-1]<.2))/16,
                         can.T@(x[:,-1]>=.2)/16,can.T@x[:,-2]/16)).astype(np.float32)
    # Features for ready pairs, including busy cores; only mask=True reaches the policy.
    pair = np.zeros((n,m,9),np.float32)
    pair[:,:,0] = comp
    for k in np.flatnonzero(candidates.any(1)):
        i = ids[k]
        dt,tx,_ = s._links[i]
        cpu = s.tasks[i].workload/s._speed
        elapsed = free+dt+cpu
        pair[k,:,1] = cpu/5
        pair[k,:,2] = dt/5
        pair[k,:,3] = free/5
        pair[k,:,4] = (now+elapsed)/10
        pair[k,:,5] = cpu*s._power/20
        pair[k,:,6] = tx/10
        pair[k,:,7] = (cpu*s._power+tx)/20
        pair[k,:,8] = (min(cpu[list(s.tasks[i].compatible)])-elapsed)/5
    mix = [sum(j.kind==kind for j in s.active.values())/max(1,len(s.active)) for kind in s.cfg['types']]
    busy = sum(a.start<=now for a in s._busy.values())
    global_state = np.array([n/m,len(s._busy)/m,busy/m,now/10,*mix],np.float32)
    return dict(ids=ids,x=x,y=y,graph=graph,competition=competition,candidates=can,
                pair=pair,mask=mask,global_state=global_state,wait=s.legal(WAIT))
