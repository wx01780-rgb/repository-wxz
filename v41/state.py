"""Observation only. No policy, model import, or future event source exposed."""
from engine import DEV,POWER,SPEED,TIER,TX,delay,np
def observe(s):
    t=s.t
    keys=[(i,u) for i in sorted(s.active) for u in range(len(s.jobs[i]['nodes'])) if (i,u) not in s.completed]
    loc={a:k for k,a in enumerate(keys)}
    # Remaining optimistic compute-only critical path and graph edges.
    cp={};edges=np.eye(len(keys),dtype=bool);x=[];pairs=[];ii=[];qq=[]
    for i,u in reversed(keys):
        nodes=s.jobs[i]['nodes']
        children=[k for k in range(u+1,len(nodes)) if any(p==u for p,_ in nodes[k]['pred'])]
        cp[i,u]=nodes[u]['c']+max((cp[i,k] for k in children),default=0.)
        for k in children:edges[loc[i,u],loc[i,k]]=True
    for row,(i,u) in enumerate(keys):
        j=s.jobs[i];v=j['nodes'][u];src=j['src'];D=j['D']
        a=(i,u);scheduled=a in s.scheduled;ready=a in s.ready
        at=s.release_ready.get(a)
        finish=next((z[6] for z in reversed(s.tasks) if z[:2]==a),None) if scheduled else None
        c=v['c'];mb=v['upload']+sum(w for _,w in v['pred']);dl=j['at']+D
        x.append([j['at']/.2,len(v['pred']),int(edges[row].sum())-1,mb,c/.2,c/.2,c/.2,v['out'],1,
           -1 if ready else 1,1 if scheduled else -1,(finish-t)/.2 if scheduled else -1,
           D/.2,dl/.2,at/.2 if at is not None else -1,(t-at)/.2 if ready else -1,
           src,cp[a]/.2,j['p'],v['upload'],v['out'] if u==len(j['nodes'])-1 else 0.,(t-j['at'])/.2])
        if not ready:continue
        packets,dur,proc,ret=s.ready[a]
        for q,d in enumerate(DEV):
            if s.count[q]>=2:continue
            ii.append(row);qq.append(q)
            data=t+dur[d];wait=max(0.,s.tail[q]-data)
            target=data+wait+proc[d]+ret[d]+cp[a]-c
            up=dur[d] if not v['pred'] else 0.
            en=sum(TX[b]*delay(b,d,w) for p,b,w in packets if p>=0)+TX[d]*ret[d]
            pairs.append([proc[d]/.2,proc[d]*POWER[d],up/.2,up*TX[src],data/.2,en,
             max(at,s.tail[q])/.2 if s.tail[q]<=t else -1,(t-at+max(0.,t-s.tail[q]))/.2,wait/.2,
             *[float(j['kind']==k) for k in [1,2,3]],j['p'],(dl-t)/.2,(dl-t-cp[a])/.2,
             (dl-target)/.2,j['p']*max(0.,target-dl)/D])
    y=[[int(TIER[d]==1),int(TIER[d]==2),SPEED[d],POWER[d]/10,TX[d]/10,s.tail[q]/.2,
        (t-s.tail[q])/.2 if s.tail[q]<=t else -1,len(s.ready) if s.count[q]<2 else 0,len(keys)] for q,d in enumerate(DEV)]
    mask=np.zeros((len(keys),34),np.float32)
    mask[ii,qq]=1
    ids=np.asarray(ii,dtype=np.int64);cores=np.asarray(qq,dtype=np.int64)
    inputs=(np.asarray(x,np.float32).reshape(-1,22),np.asarray(y,np.float32),edges,np.ones((34,34),bool),mask,
            np.asarray(pairs,np.float32).reshape(-1,17),ids,cores)
    return dict(inputs=inputs,keys=keys,wait=s.can_wait(),clock=t/.2)
