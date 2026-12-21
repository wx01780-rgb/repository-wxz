"""Paired window contrasts, conditioned on three fixed training seeds."""
from bridge import *
from concurrent.futures import ThreadPoolExecutor
from collections import defaultdict
P=read(HERE/'protocol.json')
ARMS=['1','2','3','4'];SEEDS=P['seeds']
KEYS='J T late U P95 E cpu_J tx_J ready_T release_T on_time cost_T cost_E cost_U queue compute gap can_core can_task not_EDF slow terminal edge cloud'.split()
def collect(path):
    audit=read(path/'audit.json')
    assert audit['trace']==sha(path/'trace.npz') and audit['scores']==sha(path/'scores.csv') and audit['jobs_sha']==sha(path/'jobs.csv.gz')
    assert audit['reward_error']<=audit['reward_tol'] and audit['scalar_error']<=1e-8
    assert not any(audit[k] for k in ('illegal','nonfinite','unfinished','dependency','overlap','capacity'))
    rows=records(path/'scores.csv')
    assert len(rows)==4 and all(x['uid']==audit['uid'] and x['input_sha']==audit['input_sha'] for x in rows)
    return audit,rows
def process(root):
    lock=read(root/'lock.json')
    cases=[r for r in records(root/'inputs.csv') if r['part']=='test']
    assert len(cases)==96
    out=root/'analysis';out.mkdir(exist_ok=True)
    files=[];audits=[];allrows=[]
    for v in cases:
        for a in ARMS:
            for seed in ([0] if a=='2' else SEEDS):
                files.append(root/'test'/a/str(seed)/v['uid'])
    with ThreadPoolExecutor(max_workers=10) as pool:
        for x,rows in pool.map(collect,files):
            audits.append(x);allrows+=rows
    assert len(audits)==960
    table(out/'audit.csv',audits);table(out/'windows.csv',allrows)
    d={}
    meta={r['uid']:r['sha'] for r in cases}
    for r in allrows:
        a=r['arm'];s=int(r['seed'])
        assert r['input_sha']==meta[r['uid']]
        assert r['model']==('rule' if a=='2' else lock[str(s)]['sha'])
        assert all(np.isfinite(float(r[k])) for k in KEYS)
        key=(int(r['case']),r['kind'],a,s,int(r['index']))
        assert key not in d
        d[key]=np.array([float(r[k]) for k in KEYS])
    assert len(d)==3840
    agg=[];seeds=[];delta=[];detail=[];effects=[]
    ix=KEYS.index
    bootstrap=np.random.default_rng(42).integers(0,24,(10000,24))
    def vals(v):return {k:float(x) for k,x in zip(KEYS,v)}
    for c in range(4):
        for kind in ('ALL','T1','T2','T3'):
            x={}
            for a in ARMS:
                arr=x[a]=np.array([[d[c,kind,a,s if a!='2' else 0,i] for i in range(4000,4024)] for s in SEEDS])
                block=arr.mean(axis=1)
                agg.append(dict(case=c,kind=kind,arm=a,**vals(block.mean(0)),sd_J=block[:,0].std(ddof=1) if a!='2' else '',
                          min_J=block[:,0].min(),max_J=block[:,0].max()))
                for j,v in enumerate(block):
                    if a!='2' or j==0:seeds.append(dict(case=c,kind=kind,arm=a,seed=SEEDS[j] if a!='2' else 0,**vals(v)))
            for name in P['pairs']:
                a,b=name.split('-')
                dx=x[a]-x[b];dm=dx.mean(0);diff=dm.mean(0)
                boot=dm[:,0][bootstrap].mean(1)
                lo,hi=np.percentile(boot,[2.5,97.5])
                delta.append(dict(case=c,kind=kind,pair=name,**vals(diff),lo=lo,hi=hi,
                       reduction=1-x[b][:,:,0].mean()/x[a][:,:,0].mean(),
                       windows_positive=int((dm[:,0]>1e-10).sum()),windows_negative=int((dm[:,0]<-1e-10).sum()),
                       seeds_positive=int((dx[:,:,0].mean(1)>1e-10).sum()),seeds_negative=int((dx[:,:,0].mean(1)<-1e-10).sum())))
                if kind=='ALL':
                    for j,s in enumerate(SEEDS):
                        for k,ds in enumerate(dx[j]):detail.append(dict(case=c,pair=name,seed=s,index=k+4000,**vals(ds)))
            effects.append(dict(case=c,kind=kind,**vals((x['1']-x['3']-x['4']+x['2']).mean(axis=(0,1)))))
    for key,val in [('metrics',agg),('seeds',seeds),('paired',delta),('differences',detail),('interaction',effects)]:table(out/(key+'.csv'),val)
    models=[];curves=[]
    for seed in SEEDS:
        folder=root/f'train_{seed}'
        h=records(folder/'history.csv');curve=records(folder/'curve.csv')
        v=lock[str(seed)]
        models.append(dict(seed=seed,steps=sum(int(r['tasks']) for r in h[::4]),updates=len(h),initial=curve[0]['J'],
          selected=v['episode'],best=v['J'],final=curve[-1]['J'],max_grad=max(float(r['grad']) for r in h),
          mean_clip=np.mean([float(r['clip']) for r in h]),mean_KL=np.mean([float(r['KL']) for r in h]),
          first_entropy=h[0]['entropy'],last_entropy=h[-1]['entropy']))
        curves+=curve
    table(out/'training.csv',models);table(out/'curves.csv',curves)
    result=dict(episodes=sum(x['updates']//4 for x in models),steps=sum(x['steps'] for x in models),test_windows=len(meta),
         trajectories=len(audits),assigned=sum(x['nodes'] for x in audits),jobs=sum(x['n'] for x in audits),
         max_error=max(x['reward_error'] for x in audits),all_inputs_match=True)
    save(out/'summary.json',result);print(result,flush=True)
if __name__=='__main__':process(Path(sys.argv[1]))
