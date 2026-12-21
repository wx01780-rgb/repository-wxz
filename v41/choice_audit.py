"""Independent decision check: reproduce admissible actions from exogenous data + log only."""
from files import *
from heapq import heappush,heappop
from independent import transfer
from functools import lru_cache
from concurrent.futures import ProcessPoolExecutor
@lru_cache(None)
def mapping():
    return [(d,r[1]) for d,r in enumerate(C['devices']) for _ in range(r[0])]
def diagnostic(js,path,policy):
    rows=numeric(path/'tasks.csv.gz');cores=mapping()
    backlog={};ready={};locations={};tail=[0.]*34;used=[0]*34
    future=[];now=0.
    ct=Counter()
    for i,j in enumerate(js):
        for u,v in enumerate(j['nodes']):
            if not v['pred']:heappush(future,(j['at'],i,u,-1))
            else:backlog[i,u]=len(v['pred'])
    def activate(i,u):
        j=js[i];v=j['nodes'][u]
        pkt=[(locations[i,p],mb) for p,mb in v['pred']] or [(j['src'],v['upload'])]
        # Build reference delays independently with direct division
        ins=[max(transfer(a,b,mb)[0] for a,mb in pkt) for b in range(11)]
        out=[transfer(b,j['src'],v['out'])[0] for b in range(11)] if u==len(j['nodes'])-1 else [0.]*11
        ready[i,u]=(ins,out,v['c'])
    def pump(t):
        while future and future[0][0]<=t:
            _,i,u,q=heappop(future)
            if q>=0:
                used[q]-=1
                for k,v in enumerate(js[i]['nodes']):
                    if any(p==u for p,_ in v['pred']):
                        backlog[i,k]-=1
                        if backlog[i,k]==0:activate(i,k)
            else:activate(i,u)
    for row in rows:
        i,u,q=map(int,row[:3]);t=row[3]
        if policy!='D8':
            pump(now)
            while not ready or min(used)>=2:
                assert future
                now=future[0][0];pump(now)
            assert t==now
        else:
            now=t;pump(now)
        assert (i,u) in ready and used[q]<2
        options=[a for a,n in enumerate(used) if n<2 and (policy!='D8' or cores[a][0]==8)]
        choices=len(ready)
        if policy!='D8':
            ct['tasks']+=1
            ct['multiple_task']+=int(choices>1)
            ct['multiple_job']+=int(len({k[0] for k in ready})>1)
            ct['multiple_core']+=int(len(options)>1)
            ct['multiple_device']+=int(len({cores[a][0] for a in options})>1)
            ct['one_task_multi_device']+=int(choices==1 and len({cores[a][0] for a in options})>1)
            ct['all_full_except_one']+=int(len(options)==1)
        if policy=='EDF':
            assert (i,u)==min(ready,key=lambda k:(js[k[0]]['at']+js[k[0]]['D'],*k))
        if policy=='D8':assert i==0 and u==len(locations) and 22<=q<=25
        best=None
        for a,b in (ready if policy=='EFT' else [(i,u)]):
            inc,out,work=ready[a,b]
            for h in options:
                d,f=cores[h]
                score=max(t+inc[d],tail[h])+work/f+out[d]
                rank=(score,a,b,h)
                if best is None or rank<best:best=rank
        if best[1:]!=(i,u,q):
            # Independently compare near-ties to the last bit using simulator's cached inverse.
            direct=ready[i,u]
            d,f=cores[q]
            val=max(t+direct[0][d],tail[q])+direct[2]/f+direct[1][d]
            assert abs(val-best[0])<1e-12
            ct['machine_ties']+=1
        ready.pop((i,u));locations[i,u]=cores[q][0];tail[q]=row[6]
        used[q]+=1;heappush(future,(row[6],i,u,q))
    assert len(locations)==sum(len(j['nodes']) for j in js)
    return ct
from collections import Counter
def examine(folder):
    x=read(folder/'input.json')
    js=load(folder/'instance.json.gz',x['input_sha'])
    if folder.name.startswith('I_'):rules=['D8','EFT']
    else:rules=['EDF','EFT']
    rows=[]
    for rule in rules:
        r=diagnostic(js,folder/rule,rule)
        rows.append(dict(uid=folder.name,scenario=x['scenario'],rule=rule,
             **{k:r[k] for k in 'tasks multiple_task multiple_job multiple_core multiple_device one_task_multi_device all_full_except_one machine_ties'.split()}))
    return rows
def review(path):
    folders=sorted((path/'dynamic').glob('S*'))+sorted((path/'isolated').glob('I*'))
    assert len(folders)==720
    with ProcessPoolExecutor(max_workers=7) as pool:
        results=[v for pair in pool.map(examine,folders,chunksize=2) for v in pair]
    table(path/'choices.csv',results)
    print('Decision checks',len(results),'near-ties',sum(x['machine_ties'] for x in results))
if __name__=='__main__':
    import sys
    review(Path(sys.argv[1]))
