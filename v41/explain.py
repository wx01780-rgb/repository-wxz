"""Descriptive analysis of T1 on recorded S0 traces. Never invokes a scheduler."""
from files import *
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict

def decompose(folder):
    info=read(folder/'input.json');js=load(folder/'instance.json.gz',info['input_sha'])
    rows=[]
    for method in ('EDF','EFT'):
        tasks=numeric(folder/method/'tasks.csv.gz')
        scores=records(folder/method/'jobs.csv.gz')
        node={(int(x[0]),int(x[1])):x for x in tasks}
        for i,j in enumerate(js):
            if j['kind']!=1:continue
            b=j['b'];r=scores[i]
            # The last P to finish gates A's readiness. Input transfers begin only after dispatch.
            branch=max(range(b),key=lambda k:node[i,k][6])
            at=j['at'];pending=io=queue=cpu=work=0.
            for u in [branch,b,b+1,b+2,b+3]:
                x=node[i,u];pending+=x[3]-at;io+=x[4]-x[3];queue+=x[5]-x[4];cpu+=x[6]-x[5];at=x[6]
                work+=j['nodes'][u]['c']
            back=float(r['feedback'])-at
            T=float(r['T'])
            assert abs(T-pending-io-queue-cpu-back)<1e-9
            rows.append(dict(uid=folder.name,job=i,rule=method,late=int(r['late']),T=T,pending=pending,
                             input=io,feedback=back,comm=io+back,queue=queue,cpu=cpu,work=work,slower=cpu-work))
    return rows
def analyze(out):
    with ThreadPoolExecutor(max_workers=6) as pool:
        rows=[r for group in pool.map(decompose,sorted((out/'dynamic').glob('S0_*'))) for r in group]
    assert len(rows)==30000
    table(out/'summary/t1_paths.csv.gz',rows)
    summary=[]
    for m in ('EDF','EFT'):
        for a in [0,1]:
            rr=[r for r in rows if r['rule']==m and r['late']==a]
            summary.append(dict(rule=m,late=a,n=len(rr),**{k:sum(r[k] for r in rr)/len(rr) for k in ('T','pending','input','feedback','comm','queue','cpu','work','slower')}))
    table(out/'summary/t1_composition.csv',summary)
if __name__=='__main__':
    import sys
    analyze(Path(sys.argv[1]))
