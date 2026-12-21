"""Dependency-light physical replay of one or all trials. Uses frozen V4.1; no PyTorch or DLL."""
from test_dual import *
def one_saved(pair):
    root,path=pair
    r=read(path/'audit.json')
    assert r['trace']==sha(path/'trace.npz') and r['jobs_sha']==sha(path/'jobs.csv.gz')
    jobs=load(root/'inputs'/(r['uid']+'.json.gz'),r['input_sha'])
    s=Environment(jobs);advance(s)
    with np.load(path/'trace.npz') as z:
        actions=z['assign'].tolist()
        for i,u,q in actions:
            s.step((i,u,q));advance(s)
        assert s.terminal and len(actions)==r['nodes']
        rows=np.asarray(s.tasks)
        assert np.array_equal(z['time'],rows[:,3]) and np.array_equal(z['finish'],rows[:,6])
        assert np.array_equal(z['ready'],[s.release_ready[i,u] for i,u,q in actions])
    jj=s.results();saved=records(path/'jobs.csv.gz')
    assert len(jj)==len(saved)
    for x,y in zip(jj,saved):
        assert x['job']==int(y['job']) and all(x[k]==float(y[k]) for k in ('J','T','E','late','feedback','U'))
    aud=memory_audit(s,jj)
    assert r['J']==aud['J'] and r['reward']==aud['reward']
    return dict(uid=r['uid'],arm=r['arm'],seed=r['seed'],tasks=r['nodes'],J=r['J'],error=aud['reward_error'])
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path);p.add_argument('--all',action='store_true')
    p.add_argument('--workers',type=int,default=3);p.add_argument('--uid',default='S0_4000')
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--save',type=Path)
    a=p.parse_args();root=a.directory
    if not a.all:
        files=[root/'test'/str(k)/('0' if k==2 else str(a.seed))/a.uid for k in range(1,5)]
        rows=[one_saved((root,f)) for f in files]
        for r in rows:print(r)
    else:
        files=sorted(p.parent for p in (root/'test').glob('*/*/*/audit.json'))
        assert len(files)==960
        with ProcessPoolExecutor(max_workers=a.workers) as pool:
            rows=list(pool.map(one_saved,[(root,f) for f in files]))
        print(len(rows),'replayed',max(r['error'] for r in rows))
    if a.save:table(a.save,rows)
