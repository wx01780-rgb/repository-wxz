"""Independent scalar reconstruction of actions, timing and objective. No graph tensors."""
from industry import *
from collections import defaultdict

def replay(d,row):
    assert d.digest==row['input_sha']
    tx=d.cfg['network']
    def link(a,b,size):
        if a.device==b.device:return 0.,0.
        t=tx['latency'][a.tier][b.tier]+size/tx['rate'][a.tier][b.tier]
        return t,t*tx['power'][a.tier]
    by_id={};incoming=defaultdict(list);outgoing=set()
    for j in d.jobs:
        for e in j.edges:incoming[e.target].append(e);outgoing.add(e.source)
    energy=defaultdict(float);last=defaultdict(float)
    now=0.;free=defaultdict(list)
    def check(i,at):
        t=d.tasks[i]
        return t.id not in by_id and d.jobs[d.jid[i]].release<=at and all(
             e.source in by_id and by_id[e.source][1]<=at for e in incoming[t.id])
    def valid(q,at):return sum(h>at for h in free[q])<d.cfg['capacity']
    differences=[]
    for i,q,t,s,f,w,ec,et in row['actions']:
        # Earliest instant when ANY legal pair exists; no voluntary idling.
        while not any(check(k,now) and any(valid(u,now) for u in x.compatible) for k,x in enumerate(d.tasks)):
            now=min([j.release for j in d.jobs if j.release>now]+[h for _,h in by_id.values() if h>now])
        x=d.tasks[i];j=d.jobs[d.jid[i]];a=d.cores[q]
        assert abs(now-t)<1e-9 and check(i,now) and valid(q,now) and q in x.compatible
        src=next(c for c in d.cores if c.device==P['profile'][j.kind]['site'])
        packets=[link(d.cores[by_id[e.source][0]],a,e.data_size) for e in incoming[x.id]]
        if not packets:packets=[link(src,a,P['profile'][j.kind]['entry_MB'])]
        arrival=t+max(p[0] for p in packets)
        start=max(arrival,max(free[q],default=0.))
        end=start+x.workload/a.speed
        cpu=a.power*(x.workload/a.speed)
        cost=sum(p[1] for p in packets)
        if x.id not in outgoing:
            delay,ej=link(a,src,P['profile'][j.kind]['reply_MB'])
            last[j.id]=max(last[j.id],end+delay);cost+=ej
        by_id[x.id]=(q,end)
        energy[j.id]+=cpu+cost;free[q].append(end)
        differences.extend([s-start,f-end,w-(start-arrival),ec-cpu,et-cost])
    assert len(by_id)==d.n
    z=d.cfg['objective'];v=0.
    for j,r in zip(d.jobs,row['jobs'],strict=True):
        duration=last[j.id]-j.release
        tardy=max(0.,duration/j.D-1.)
        J=z['wT']*duration/z['T0']+z['wE']*energy[j.id]/z['E0']+z['wD']*j.priority*tardy
        assert r['job']==j.id and r['kind']==j.kind
        differences.extend([duration-r['T'],tardy-r['U'],energy[j.id]-r['E'],J-r['J']])
        v+=J
    differences.extend([row['J']-v/d.m,row['reward']+v,row['end']-max(last.values())])
    err=max(abs(x) for x in differences)
    assert err<1e-7,err
    return err
