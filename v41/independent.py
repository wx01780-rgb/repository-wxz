"""Rebuild timeline and costs only from compressed CSV and input. No engine import."""
import math
from collections import defaultdict
from heapq import heappush,heappop
from files import numeric,records,C
def transfer(a,b,mb):
    if a==b:return 0.,0.
    def tier(d):return '0' if d<5 else '1' if d<10 else '2'
    k=''.join(sorted([tier(a),tier(b)]))
    lag,rate=C['links'][k];duration=lag+mb/rate
    return duration,C['devices'][a][3]*duration
def audit(jobs,folder,rule,actual_reward):
    tasks=numeric(folder/'tasks.csv.gz');packets=numeric(folder/'links.csv.gz')
    clock=numeric(folder/'clock.csv.gz');results=records(folder/'jobs.csv.gz')
    cores=[i for i,row in enumerate(C['devices']) for n in range(row[0])]
    free=[[] for _ in cores];totals=[0.]*len(jobs);last={};ends={};place={}
    flows=iter(packets);error=0.;peak=0;events=[]
    def match(x,y):
        nonlocal error
        assert math.isfinite(x) and math.isfinite(y)
        error=max(error,abs(x-y))
        assert abs(x-y)<=1e-8,(x,y)
    def compare(p,a,b,v,start,i,u,r):
        dt,en=transfer(a,b,v)
        assert p[:5]==(i,u,r,a,b)
        for av,ev in zip(p[5:],(v,start,start+dt,en)):match(av,ev)
        return dt,en
    for i,j in enumerate(jobs):events.append((j['at'],1))
    prev=0.;busy=0.;reserved=0.;qwait=0.;max_used=0;communication=0.;by_tier=[0]*3
    for x in tasks:
        assert all(map(math.isfinite,x))
        i,u,q=map(int,x[:3]);assert x[:3]==(i,u,q) and 0<=q<34 and 0<=i<len(jobs)
        j=jobs[i];assert 0<=u<len(j['nodes'])
        node=j['nodes'][u];t=x[3];dev=cores[q]
        assert t>=prev and t>=j['at'] and (i,u) not in ends
        prev=t;queue=free[q]
        while queue and queue[0]<=t:queue.pop(0)
        assert len(queue)<2
        arrival=t;et=0.
        for p,mb in node['pred'] or [(-1,node['upload'])]:
            if p<0:a=j['src']
            else:
                assert (i,p) in ends and ends[i,p]<=t
                a=place[i,p]
            dt,w=compare(next(flows),a,dev,mb,t,i,u,p)
            communication+=dt;et+=w;arrival=max(arrival,t+dt)
        start=max(arrival,queue[-1] if queue else t)
        dur=node['c']/C['devices'][dev][1];end=start+dur
        cpu=C['devices'][dev][2]*dur
        if u==len(j['nodes'])-1:
            dt,w=compare(next(flows),dev,j['src'],node['out'],end,i,-1,u)
            et+=w;communication+=dt;last[i]=end+dt;events.append((last[i],-1))
        for av,ev in zip(x[4:10],(arrival,start,end,start-arrival,cpu,et)):match(av,ev)
        assert not queue or x[5]>=queue[-1]-1e-12
        # Compare times above against independent division. Queue comparisons use logged
        # event stamps to preserve simultaneous completion ties to the final bit.
        queue.append(x[6]);max_used=max(max_used,len(queue))
        ends[i,u]=x[6];place[i,u]=dev;totals[i]+=cpu+et
        by_tier[0 if dev<5 else 1 if dev<10 else 2]+=1
        busy+=dur;reserved+=start-t;qwait+=start-arrival
    assert next(flows,None) is None and len(ends)==sum(len(j['nodes']) for j in jobs)
    assert len(last)==len(results)==len(jobs)
    count=0
    for t,k in sorted(events):count+=k;peak=max(peak,count)
    assert count==0
    required={j['at'] for j in jobs}|set(ends.values())|{float(r['feedback']) for r in results}
    required.discard(0.)
    assert [r[1] for r in clock]==sorted(required)
    now=0.;integral=[]
    for lo,hi,active,dr in clock:
        assert lo==now and hi>lo and 0<=active<=len(jobs) and math.isfinite(dr)
        now=hi;integral.append(dr)
    obj=[];energy=[]
    for i,(j,r) in enumerate(zip(jobs,results,strict=True)):
        assert int(r['job'])==i and j['tp']==r['tp'] and j['src']==int(r['src'])
        T=last[i]-j['at'];E=totals[i];U=max(T/j['D']-1,0.)
        a,b,c=2*T,E/5,.4*j['p']*U;J=a+b+c
        for key,val in dict(T=T,E=E,feedback=last[i],U=U,cost_T=a,cost_E=b,cost_U=c,J=J).items():
            match(float(r[key]),val)
        assert int(r['late'])==int(T>j['D']) or abs(T-j['D'])<1e-12
        obj.append(J);energy.append(E)
    match(now,max(last.values()))
    total=math.fsum(obj);err=abs(total+actual_reward)
    tol=1e-7*max(1,total)
    assert err<=tol and abs(math.fsum(integral)-.2*math.fsum(energy)-actual_reward)<=tol
    return dict(n=len(jobs),nodes=len(tasks),transfers=len(packets),J=total/len(jobs),reward=actual_reward,
        reward_error=err,reward_tol=tol,scalar_error=error,peak=peak,clear_s=now,drain_s=max(0.,now-10),
        occupied_max=max_used,util=busy/(34*now),busy_s=busy,reserved_precompute_s=reserved,
        reservation_fraction=reserved/(34*now),queue_s=qwait,communication_s=communication,
        end_nodes=by_tier[0],edge_nodes=by_tier[1],cloud_nodes=by_tier[2],
        decision_ns_mean=sum(x[-1] for x in tasks)/len(tasks),illegal=0,dependency=0,overlap=0,capacity=0,
        unfinished=0,nonfinite=0)
