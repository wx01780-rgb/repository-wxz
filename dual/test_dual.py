"""Four matched decision rules. One held-out run of arm 2 is shared by all three seeds."""
from bridge import *
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from types import FunctionType
import independent,datetime
from workload import generate
PRO=read(HERE/'protocol.json')

def memory_audit(s,jj):
    # Use frozen independent.py unmodified with the simulator's raw, unrounded records.
    # Substitute in-memory readers, without mutating the module.
    logs={'tasks.csv.gz':s.tasks,'links.csv.gz':s.links,'clock.csv.gz':s.clock}
    fn=independent.audit
    run=FunctionType(fn.__code__,dict(fn.__globals__,numeric=lambda f:logs[f.name],records=lambda f:jj))
    return run(s.jobs,Path('.'),'dual',math.fsum(s.inc))

def select(s,enc,w,arm):
    n=len(s.ready)
    qs=[q for q in range(34) if s.count[q]<2]
    assert n and qs
    first=min(s.ready,key=lambda k:(s.jobs[k[0]]['at']+s.jobs[k[0]]['D'],*k))
    # Always observe the complete state and all eligible pairs before any learned rank.
    # A forced choice has probability one. It cannot affect the remaining alternative.
    if arm=='2':action=s.choose('EDF')
    else:
        obs=enc.view()
        if (arm=='3' and len(qs)==1) or (arm=='4' and n==1) or n*len(qs)==1:
            action=(*first,qs[0])
        else:
            y=forward(obs,w)[:-1]
            assert np.isfinite(y).all()
            shifted=y-y.max()
            lp=shifted-np.log(np.exp(shifted).sum())
            if arm=='3':
                # All tasks see identical valid cores ordered by core ID. Restrict only the last argmax.
                start=sorted(s.ready).index(first)*len(qs)
                a=start+int(lp[start:start+len(qs)].argmax())
            else:a=int(lp.argmax())
            action=enc.act(obs,a)
    i,u,q=action
    if arm in ('2','3'):assert (i,u)==first
    _,dur,proc,ret=s.ready[i,u]
    def finish(q):
        d=DEV[q]
        return max(s.t+dur[d],s.tail[q])+proc[d]+ret[d]
    fast=min(qs,key=finish)
    if arm=='4':q=fast
    if arm=='2':assert q==fast
    gap=finish(q)-finish(fast)
    return (i,u,q),(s.release_ready[i,u],len(qs),n,int(first!=(i,u)),gap)

def rollout(jobs,arm,w,record=True):
    s=Environment(jobs)
    enc=Encoder(s) if arm!='2' else None
    advance(s);extra=[]
    while not s.terminal:
        action,stats=select(s,enc,w,arm)
        s.step(action)
        if enc:enc.update(action)
        if record:extra.append(stats)
        advance(s)
    return s,extra

def data(s,meta,extra,folder):
    jj=s.results()
    aud=memory_audit(s,jj)
    x=np.array(s.tasks);z=np.array(extra)
    assert len(x)==len(z)
    # Archive ordered decisions. Native timestamps and derived events can be reconstructed exactly.
    np.savez_compressed(folder/'trace.npz',assign=x[:,:3].astype(np.int32),choices=z[:,1:4].astype(np.int32),
            ready=z[:,0],time=x[:,3],finish=x[:,6],gap=z[:,4])
    jid=x[:,0].astype(int)
    kind=np.array([j['kind'] for j in s.jobs])
    releases=np.array([j['at'] for j in s.jobs])
    dl=releases+np.array([j['D'] for j in s.jobs])
    tier=np.array([TIER[d] for d in DEV])[x[:,2].astype(int)]
    task_stats={'ready_T':x[:,6]-z[:,0],'release_T':x[:,6]-releases[jid],
        'on_time':(x[:,6]<=dl[jid]).astype(float),'queue':x[:,7],'compute':x[:,6]-x[:,5],
        'gap':z[:,4],'can_core':z[:,1]>1,'can_task':z[:,2]>1,'not_EDF':z[:,3],
        'slow':z[:,4]>1e-9,'terminal':tier==0,'edge':tier==1,'cloud':tier==2}
    report=[]
    for k in range(4):
        tasks=(kind[jid]==k) if k else np.ones(len(x),bool)
        jobs=np.flatnonzero(kind==k) if k else np.arange(len(jj))
        row=dict(**meta,kind='T'+str(k) if k else 'ALL',jobs=len(jobs),nodes=int(tasks.sum()))
        for col in ('J','T','E','U','late','cost_T','cost_E','cost_U'):
            row[col]=float(np.mean([jj[j][col] for j in jobs]))
        row['P95']=float(np.percentile([jj[j]['T'] for j in jobs],95))
        row['cpu_J']=x[tasks,8].sum()/len(jobs)
        row['tx_J']=x[tasks,9].sum()/len(jobs)
        for col,vals in task_stats.items():row[col]=float(vals[tasks].mean())
        report.append(row)
    assert abs(report[0]['J']-aud['J'])<1e-8
    assert all(np.isfinite(float(row[k])) for row in report for k in ('J','T','U','cpu_J','ready_T','on_time'))
    for i,r in enumerate(jj):r.update(cpu_J=0.)
    for i,e in zip(jid,x[:,8]):jj[i]['cpu_J']+=e
    table(folder/'jobs.csv.gz',jj)
    table(folder/'scores.csv',report)
    save(folder/'audit.json',dict(**meta,**aud,trace=sha(folder/'trace.npz'),scores=sha(folder/'scores.csv'),
        jobs_sha=sha(folder/'jobs.csv.gz')))

@lru_cache(None)
def weight(root,seed):
    folder=root/f'train_{seed}'
    v=read(folder/'selected.json')
    assert v['seed']==seed and sha(folder/v['native'])==v['native_sha'] and sha(folder/v['model'])==v['sha']
    return np.load(folder/v['native']),v['sha']
def one(args):
    root,inp,seed,arm=args
    uid=inp['uid']
    folder=root/'test'/arm/str(seed)/uid
    folder.mkdir(exist_ok=True,parents=True)
    if (folder/'audit.json').exists():
        r=read(folder/'audit.json')
        assert r['input_sha']==inp['sha'] and r['trace']==sha(folder/'trace.npz') and r['scores']==sha(folder/'scores.csv') and r['jobs_sha']==sha(folder/'jobs.csv.gz')
        return uid
    if arm=='2':w,ck=None,'rule'
    else:w,ck=weight(root,seed)
    js=load(root/'inputs'/(uid+'.json.gz'),inp['sha'])
    s,extra=rollout(js,arm,w)
    data(s,dict(uid=uid,case=int(inp['case']),index=int(inp['index']),arm=arm,seed=seed,model=ck,input_sha=inp['sha']),extra,folder)
    return uid
def run(root,workers,mode):
    assert __debug__ and read(root/'fit_meta.json')['protocol']==sha(HERE/'protocol.json')
    assert sha(Path(os.environ['DUAL_LIB']))==read(root/'fit_meta.json')['fast']
    cases=[x for x in records(root/'inputs.csv') if x['part']=='test']
    assert len(cases)==96 and len({r['uid'] for r in cases})==96
    work=[]
    if mode in ('rules','all'):
        work+=[(root,x,0,'2') for x in cases]
    if mode in ('learned','all'):
        assert (root/'lock.json').exists()
        lock=read(root/'lock.json')
        for seed in PRO['seeds']:assert lock[str(seed)]==read(root/f'train_{seed}'/'selected.json')
        work+=[(root,x,seed,arm) for x in sorted(cases,key=lambda x:(-int(x['case']),x['index'])) for seed in PRO['seeds'] for arm in ('1','3','4')]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for idx,uid in enumerate(pool.map(one,work),1):
            if idx%24==0 or idx==len(work):print(mode,idx,'/',len(work),uid,datetime.datetime.now().isoformat(timespec='seconds'),flush=True)
if __name__=='__main__':run(Path(sys.argv[1]),int(sys.argv[2]),sys.argv[3])
