from files import *
from engine import Environment,TASK_FIELDS,LINK_FIELDS,CLOCK_FIELDS
from independent import audit
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import time,platform,sys,os

def verify_graphs(js,s):
    seen={};entries=0;edges=0;types=Counter();stats=[]
    by={}
    for j in js:
        k=j['kind'];tp=j['tp'];b=j['b'];src=j['src'];nodes=j['nodes']
        assert tp in TEMPLATES and int(tp[1])==k and 0<=src<5 and 0<=j['at']<10
        assert j['D']==C['deadline'][k-1] and j['p']==C['priority'][k-1]
        assert C['branches'][tp][0]<=b<=C['branches'][tp][1]
        assert len(nodes)=={'T1':b+4,'T2P':b+4,'T2S':3,'T3':b+3}[tp]
        key=src,k
        if key in seen:
            seq,t=seen[key];assert j['seq']==seq+1 and j['at']>t
            if k==1:assert abs(j['at']-t-1/(10*C['multipliers'][s]))<1e-12
        else:
            assert j['seq']==0
            if k==1:assert 0<=j['at']<1/(10*C['multipliers'][s])
        seen[key]=(j['seq'],j['at'])
        types[k]+=1
        tally=[0.]*len(nodes);paths=[]
        for u,x in enumerate(nodes):
            stage=x['name'][0]
            a,h,m,n=C['stages']['T'+str(k)][stage]
            assert a/1000<=x['c']<=h/1000 and m/1000<=x['out']<=n/1000
            if not x['pred']:
                lo,hi=C['entry']['T'+str(k)]
                assert lo/1000<=x['upload']<=hi/1000
                entries+=1
            else:assert not x['upload']
            for p,vol in x['pred']:
                assert 0<=p<u and vol>0
                tally[p]+=vol;edges+=1
                if tp=='T2P' and p==1 or tp=='T3' and p==0:assert abs(vol-nodes[p]['out']/b)<1e-13
            paths.append(x['c']/max(SPEED)+max((paths[p] for p,_ in x['pred']),default=0.))
            for key,value in [('work_s',x['c']),('output_MB',x['out']),('entry_MB',x['upload'])]:
                if value:by.setdefault((tp,stage,key),[]).append(value)
        assert all(abs(tally[u]-x['out'])<1e-12 for u,x in enumerate(nodes[:-1])) and tally[-1]==0
        work=sum(x['c'] for x in nodes)
        stats.append(dict(src=src,kind='T'+str(k),tp=tp,seq=j['seq'],release=j['at'],branches=b,work_s=work,
                          input_MB=sum(x['upload'] for x in nodes),output_MB=sum(x['out'] for x in nodes),
                          lower_s=paths[-1],deadline_s=j['D']))
    assert js==sorted(js,key=lambda j:(j['at'],j['src'],j['kind'],j['seq']))
    if len(js)>1:
        assert all(seen[i,1][0]+1==round(100*C['multipliers'][s]) for i in range(5))
    return stats,by

def simulate(folder,js,rule,ident):
    folder.mkdir()
    sim=Environment(js).run(rule)
    table(folder/'tasks.csv.gz',sim.tasks,TASK_FIELDS)
    table(folder/'links.csv.gz',sim.links,LINK_FIELDS)
    table(folder/'clock.csv.gz',sim.clock,CLOCK_FIELDS)
    jobs=sim.results()
    table(folder/'jobs.csv.gz',jobs)
    stats=audit(js,folder,rule,math.fsum(sim.inc))
    assert abs(stats['clear_s']-sim.t)<1e-8 and stats['peak']==sim.peak
    if rule=='D8':
        assert [x[1] for x in sim.tasks]==list(range(len(sim.tasks))) and all(DEV[x[2]]==8 for x in sim.tasks)
    summary=dict(**ident,rule=rule,**stats)
    extra=[[0,0,0,0.,0.,0.,0,0.,0.] for j in js]
    for i,u,q,at,arr,start,end,w,c,e,ns in sim.tasks:
        z=extra[i];z[TIER[DEV[q]]]+=1;z[3]+=end-start;z[4]+=start-at;z[5]+=w;z[6]+=ns;z[7]+=c
    for i,_,_,_,_,_,a,b,_ in sim.links:extra[i][8]+=b-a
    cols=['end_nodes','edge_nodes','cloud_nodes','busy_s','reserved_precompute_s','queue_s','decision_ns','cpu_J','communication_s']
    scores=[dict(**ident,rule=rule,**r,**dict(zip(cols,extra[i]))) for i,r in enumerate(jobs)]
    save(folder/'audit.json',summary)
    return summary,scores
def case(args):
    root,s,ix,force=args
    uid=f'S{s}_{ix:04d}' if not force else f'I_{ix}_{force[0]}_{force[1]}'
    folder=root/uid;folder.mkdir()
    f=folder/'instance.json.gz'
    digest=snapshot(f,s,ix,force)
    ident=dict(uid=uid,scenario=s,index=ix,input_sha=digest)
    js=load(f,digest)
    graph,dists=verify_graphs(js,s)
    table(folder/'generation.csv.gz',[dict(**ident,job=i,**v) for i,v in enumerate(graph)])
    save(folder/'input.json',dict(**ident,repeat_hash_match=True,n=len(js),work=sum(x['work_s'] for x in graph)))
    if force is None:
        rows=[]
        for (tp,stage,key),vals in dists.items():
            rows.append(dict(**ident,tp=tp,stage=stage,measure=key,n=len(vals),lo=min(vals),hi=max(vals),total=sum(vals)))
        table(folder/'distribution.csv',rows)
    for rule in (['D8','EFT'] if force else ['EDF','EFT']):
        summary,outputs=simulate(folder/rule,load(f,digest),rule,ident)
        table(folder/rule/'detail.csv.gz',outputs)
    return uid
def batch(out,group,workers):
    if group=='isolated':pairs=[(out,0,i,(s,tp)) for i in range(1000,1030) for s in range(5) for tp in TEMPLATES]
    elif group=='quick':pairs=[(out,0,0,None)]
    else:pairs=[(out,s,i,None) for s in range(4) for i in range(30)]
    out.mkdir()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for ix,name in enumerate(pool.map(case,pairs),1):
            if ix%(100 if group=='isolated' else 10)==0 or ix==len(pairs):
                print(group,ix,'/',len(pairs),name,flush=True)
