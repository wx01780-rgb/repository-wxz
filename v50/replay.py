"""Read-only archived decision verification. Rebuild plan separately to avoid touching originals."""
import os,sys,tempfile
from pathlib import Path
if __name__=='__main__':
    d=Path(sys.argv[1]).resolve()
    os.environ['PILOT_INPUT']=str(d.parent/'frozen')
    os.environ['PILOT_DIR']=str(d)
    import pilot,verify
    from review import check
    check(d)
    w=int(sys.argv[2])
    with tempfile.TemporaryDirectory() as tmp:
        fresh=Path(tmp)/'plan'
        os.environ['PILOT_DIR']=str(fresh)
        pilot.D=fresh
        pilot.baseline_plan(w)
        for name in ('states.csv','population.csv','candidates.csv'):
            assert (fresh/name).read_bytes()==(d/name).read_bytes(),name
        assert pilot.read(fresh/'plan.json')['smoke_states']==pilot.read(d/'plan.json')['smoke_states']
        for u in pilot.U:
            with pilot.np.load(fresh/'traces'/(u+'.npz')) as a,pilot.np.load(d/'traces'/(u+'.npz')) as b:
                assert all(pilot.np.array_equal(a[k],b[k]) for k in ('tasks','jobs'))
        pilot.D=d;os.environ['PILOT_DIR']=str(d)
    ss={s['sid']:s for s in pilot.records(d/'states.csv')}
    items=[(dict(uid=u,bid=u),None) for u in pilot.U]+[(v,ss[v['sid']]) for v in pilot.records(d/'branches.csv')]
    expected={r['bid']:r for r in pilot.records(d/'audit.csv')}
    with pilot.ProcessPoolExecutor(max_workers=w) as pool:
        for r in pool.map(verify.check,items):
            assert all(str(v)==expected[r['bid']][k] for k,v in r.items())
    print('PASS sampling, candidate ranks, base, and all',len(items),'trajectories')
