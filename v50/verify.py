"""Replay saved decisions independently of the intervention loop, checking every suffix."""
from pilot import *
def check(item):
    row,state=item;uid=row['uid'];bid=row['bid'];k0=int(row['step']) if state else -1
    path=D/'traces'/(bid+'.npz');prior=read(D/'checks'/(bid+'.json'))
    assert sha(path)==prior['archive_sha']
    with np.load(path,allow_pickle=False) as x:tasks=x['tasks'];jobs=x['jobs']
    with np.load(D/'traces'/(uid+'.npz'),allow_pickle=False) as x:base_tasks=x['tasks'];base_jobs=x['jobs']
    s=Environment(input_jobs(uid));advance(s)
    assert len(tasks)==len(base_tasks) and len(jobs)==len(base_jobs)
    if state:assert np.array_equal(tasks[:k0],base_tasks[:k0]) and row['trace']==prior['archive_sha']
    for k,t in enumerate(tasks):
        a=tuple(map(int,t[:3]));check_legal(s,a)
        recommended,_=select(s,None,None,'2')
        if k==k0:
            assert a==action(row)!=recommended==tuple(base_tasks[k,:3])
            assert s.t==float(state['time']) and len(s.ready)==int(state['ready'])
        else:assert a==recommended
        s.step(a);advance(s)
    jj,p=proof(s,uid,bid)
    assert all(prior[key]==v for key,v in p.items())
    assert np.array_equal(tasks,np.asarray(s.tasks)[:,:10])
    assert np.array_equal(jobs,[[r[x] for x in ['J','T','E','late','U','feedback']] for r in jj])
    if state:
        diff=base_jobs-jobs
        assert abs(math.fsum(diff[:,0])/len(jobs)-float(row['deltaJ']))<1e-12
        for j,key in enumerate(['J','T','E','late','U']):
            assert abs(math.fsum(diff[:,j])/len(jobs)-(float(row['base_'+key])-float(row['new_'+key])))<1e-12
            assert diff[int(row['job']),j]==float(row['target_gain_'+key])
        assert diff[int(row['base_job']),0]==float(row['source_gain'])
    return dict(**prior,replayed=1,restored_steps=len(tasks)-k0-1)
def verify(w):
    freeze();plan=read(D/'plan.json')
    for f,h in plan['files'].items():assert sha(D/f)==h
    assert not list((D/'failures').glob('*'))
    states={r['sid']:r for r in records(D/'states.csv')}
    rows=records(D/'branches.csv')
    assert len(rows)==plan['branches']==len(set(r['bid'] for r in rows))
    items=[(dict(uid=u,bid=u),None) for u in U]+[(r,states[r['sid']]) for r in rows]
    start=time.perf_counter()
    with ProcessPoolExecutor(max_workers=w) as pool:out=list(pool.map(check,items))
    table(D/'audit.csv',out)
    qa=dict(version=P['version'],baseline_windows=len(U),matched_actions=sum(x['nodes'] for x in out[:8]),
      no_intervention_event_replays=8,states=len(states),branches=len(rows),trajectories=len(out),
      checked_assignments=sum(x['nodes'] for x in out),restored_decisions=sum(x['restored_steps'] for x in out[8:]),
      distinct_inputs=len(set(r['input'] for r in out)),peak_occupancy=max(r['occupied_max'] for r in out),
      archive_bytes=sum((D/'traces'/(r['bid']+'.npz')).stat().st_size for r in out),
      max_cost_check_error=max(x['scalar_error'] for x in out),max_reward_error=max(x['reward_error'] for x in out),
      errors={key:sum(x[key] for x in out) for key in ['illegal','dependency','overlap','capacity','unfinished','nonfinite']},
      all_drained=all(r['drained'] for r in out),failures=0,holdout_runs=0,verify_s=time.perf_counter()-start,
      verify_workers=w,smoke=read(D/'smoke.json'),remaining=read(D/'run.json'),
      historical_means={f'S{l}':math.fsum(float(r['J']) for r in W if r['case']==str(l) and r['kind']=='0')/24 for l in range(4)},
      policy='frozen engine.choose(EDF) with EFT, never an HGAT continuation',passed=True)
    save(D/'qa.json',qa);print(qa)
if __name__=='__main__':verify(int(sys.argv[1]))
