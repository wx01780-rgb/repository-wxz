"""Post hoc accounting on stored trajectories only. Do not rerank or modify actions."""
from study import *
from concurrent.futures import ProcessPoolExecutor
def account(pair):
    arm,uid=pair
    d=OUT/'test'/arm/uid
    audit=read(d/'audit.json')
    assert sha(d/'trace.npz')==audit['trace']
    jobs=records(d/'jobs.csv.gz')
    with np.load(d/'trace.npz') as z:actions=z['I'][:,:3].tolist()
    js=input_jobs(uid);s=Environment(js);advance(s)
    events={};lag=[]
    for i,u,q in actions:
        ready=s.release_ready[i,u];back=s.ready[i,u][3][DEV[q]]
        s.step((i,u,q));x=s.tasks[-1]
        _,_,_,dispatch,arr,start,end,wait,*_=x
        assert abs(start-arr-wait)<1e-9
        events[i,u]=(end,dispatch-ready,arr-dispatch,wait,end-start,back)
        lag.append((js[i]['kind'],dispatch-ready))
        advance(s)
    assert s.terminal
    details=[]
    for i,j in enumerate(js):
        path=[];u=len(j['nodes'])-1
        while True:
            e=events[i,u];path.append(e[1:])
            p=j['nodes'][u]['pred']
            if not p:break
            u=max((v for v,_ in p),key=lambda v:(events[i,v][0],-v))
        pieces=np.sum(path,axis=0)
        T=float(jobs[i]['T'])
        assert abs(sum(pieces)-T)<1e-9 and min(pieces)>-1e-9 and int(jobs[i]['job'])==i
        details.append(dict(job=i,kind=j['kind'],T=T,path_nodes=len(path),
                 **dict(zip(['dispatch','transfer','queue','compute','feedback'],pieces))))
    out=OUT/'paths';table(out/(arm+'_'+uid+'.csv.gz'),details)
    sums=[]
    for hh in range(4):
        x=[r for r in details if not hh or hh==r['kind']]
        waits=[t for k,t in lag if not hh or hh==k]
        sums.append(dict(arm=arm,case=INDEX[uid]['case'],index=INDEX[uid]['index'],kind=hh,jobs=len(x),
            pre_all=np.mean(waits),pre_p95=np.percentile(waits,95),
            **{k:np.mean([r[k] for r in x]) for k in list(x[0])[2:]}))
    return sums
if __name__=='__main__':
    d=OUT/'paths';d.mkdir(exist_ok=True)
    tasks=[(arm,uid) for arm in sys.argv[1] for uid,v in INDEX.items() if v['part']=='test']
    with ProcessPoolExecutor(max_workers=int(sys.argv[2])) as pool:
        rows=[item for window in pool.map(account,tasks) for item in window]
    table(d/(sys.argv[1]+'.csv'),rows)
    print('paths verified',len(tasks),sum(r['jobs'] for r in rows if r['kind']==0))
