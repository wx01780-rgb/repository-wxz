"""Run each formal pair once. Keep timing out of the historical event digest."""
from common import *
from concurrent.futures import ProcessPoolExecutor,as_completed
import pickle
w,o=args()
def init():
    global r,choose,remember,probe
    r=boot(w)
    from policy import choose,remember
    from tests import probe
def summarize(jobs):
    result={k:avg(row[k] for row in jobs) for k in 'J T E U late cost_T cost_E cost_U'.split()}
    result.update(n=len(jobs),weighted_U=result['cost_U']/.4,total_J=math.fsum(row['J'] for row in jobs))
    check(result['J'],result['cost_T']+result['cost_E']+result['cost_U'])
    return result
def jobrun(u,c):
    cfg=C[c];a0=ident(u,c)
    loc=w/'runs'/u/c;loc.mkdir(parents=True,exist_ok=False)
    dump(loc/'started.json',a0)
    start=time.perf_counter();cpu=time.process_time()
    js=r.input_jobs(u);sig=digest(pickle.dumps(js,5));s=r.Environment(js)
    known={};ns=[];probes=0;zero=0;ways=0;count=0
    r.advance(s)
    while not s.terminal:
        assert s.ready and min(s.count)<2
        t0=time.perf_counter_ns()
        a=choose(s,cfg,known)
        dt=time.perf_counter_ns()-t0
        r.check_legal(s,a)
        if c=='G0':
            assert a==choose(s,('EDF','CA',0.),{})
            zero+=1
        if count%256==0:probes+=probe(s,known,cfg,a)
        if len({i for i,v in s.ready})>1:ways+=1
        s.step(a)
        if cfg[0]=='DS':
            t0=time.perf_counter_ns()
            remember(known,a,s.tasks[-1][6])
            dt+=time.perf_counter_ns()-t0
        ns.append(dt);count+=1
        r.advance(s)
    sim_s=time.perf_counter()-start
    assert s.terminal and not s.events and not s.active and not s.ready and not any(s.count)
    assert len(js)==len(s.done)==len(s.admitted) and count==sum(len(j['nodes']) for j in js)
    assert digest(pickle.dumps(js,5))==sig and js==r.input_jobs(u)
    if cfg[0]=='DS':
        assert len(known)==count and all(known[i,v]==(q,end) for i,v,q,_,_,_,end,*rest in s.tasks)
    jj,proof=r.proof(s,u,c)
    raw=[];err=0.
    for j,x in zip(js,jj,strict=True):
        T=x['feedback']-j['at'];D=j['D'];p=j['p'];U0=max(0.,T-D)/D
        J=2*T+.2*x['E']+.4*p*U0
        err=max(err,check(x['T'],T),check(x['U'],U0),check(J,x['J']),check(x['cost_U'],.4*p*U0))
        assert x['late']==int(T>D)
        raw.append(dict(uid=u,config=c,D=D,p=p,**x))
    metrics=summarize(jj);err_reward=check(metrics['total_J'],-math.fsum(s.inc))
    check(metrics['J'],proof['J']);assert proof['scalar_error']<=1e-8
    m=np.array(s.tasks,dtype='<f8');action_sha=stamp(m[:,:3])
    if c=='G0':
        x,jobs=r.history(u)
        assert np.array_equal(m[:,:3],x['actions']) and np.array_equal(m[:,3],x['time'])
        assert np.array_equal(m[:,6],x['finish']) and np.array_equal(m[:,7],x['queue'])
        assert all(str(v)==b[k] for row,b in zip(jj,jobs,strict=True) for k,v in row.items())
        old=next(z for z in rows(w/'runtime/results/baseline_audit.csv') if z['uid']==u)
        assert all(old[k]==proof[k] for k in ('input','tasks_sha','links_sha','reward_sha','clock_sha'))
        check(metrics['J'],float(old['J']))
    out=dict(**a0,input_sha=proof['input'],**metrics,**quant(ns),nodes=len(ns),waits=len(s.clock),
             multi_job_steps=ways,legal=1,illegal=0,drained=1,peak_capacity=proof['occupied_max'],finish_s=s.t,
             reward=math.fsum(s.inc),reward_error=err_reward,max_job_error=err,physics_error=proof['scalar_error'],
             lambda0_checks=zero,poison_checks=probes,leaks_detected=0,history_exact=1 if c=='G0' else '',
             action_sha=action_sha,sim_s=sim_s,**{k:proof[k] for k in ('tasks_sha','clock_sha','reward_sha','links_sha')})
    table(loc/'jobs.csv',raw)
    kinds=[dict(**a0,kind=k,**summarize(g)) for k,g in sorted(group(jj,'kind').items())]
    assert len(kinds)==3
    # Dispatch and WAIT event positions are reconstructed exactly from inc and monotone clocks.
    fp=loc/'trace.npz'
    wait=np.array(s.clock,dtype='<f8');times=m[:,3]
    pos=np.arange(len(m))+np.searchsorted(wait[:,1],times,side='right')
    rewards=np.array(s.inc,dtype='<f8')
    assert np.array_equal(rewards[pos],-.2*(m[:,8]+m[:,9]))
    assert np.array_equal(np.delete(rewards,pos),wait[:,3])
    np.savez_compressed(fp,tasks=m[:,:10].T,wait=wait.T,decision_ns=np.array(ns,dtype='<i8'),event=pos.astype('<i4'))
    with np.load(fp,allow_pickle=False) as data:
        assert np.array_equal(data['tasks'].T,m[:,:10]) and np.array_equal(data['wait'].T,wait)
        assert np.array_equal(data['decision_ns'],ns) and np.array_equal(data['event'],pos)
    out.update(trace_sha=sha(fp),job_sha=sha(loc/'jobs.csv'),cpu_s=time.process_time()-cpu,elapsed_s=time.perf_counter()-start)
    dump(loc/'pass.json',dict(metrics=out,types=kinds))
    return u,c,count,round(out['elapsed_s'],2)
def failed(pair,e):
    return dict(uid=pair[0],config=pair[1],error=type(e).__name__,where=' '.join(Path(t.filename).name+'#'+str(t.lineno) for t in traceback.extract_tb(e.__traceback__)))
def main():
    phase=sys.argv[3];assert phase in ('pilot','remaining')
    frozen(w,o);assert all(r['result']=='PASS' for r in rows(o/'unit_tests.csv')) and len(rows(o/'unit_tests.csv'))>=22
    pilot=[(u,c) for u in U if U.index(u)%6==0 for c in C]
    if phase=='remaining':
        proof=read(o/'pilot_pass.json')
        assert proof['passed']==32 and proof['sha']==sha(o/'pilot_metrics.csv')
        assert len(list((w/'runs').glob('*/*/started.json')))==32
        for u,c in pilot:
            loc=w/'runs'/u/c;mt=read(loc/'pass.json')['metrics']
            assert mt['trace_sha']==sha(loc/'trace.npz') and mt['job_sha']==sha(loc/'jobs.csv')
    else:assert not (w/'runs').exists()
    # Schedule the largest load first. The predeclared window list and configuration set are unchanged.
    jobs=[(u,c) for u in sorted(U,key=lambda u:-int(u[1])) if (U.index(u)%6==0)==(phase=='pilot') for c in C]
    assert len(jobs)==(32 if phase=='pilot' else 160)
    start=time.perf_counter();log('START',phase,len(jobs));errors=[]
    with ProcessPoolExecutor(8,initializer=init) as pool:
        futures={pool.submit(jobrun,u,c):(u,c) for u,c in jobs}
        for f in as_completed(futures):
            if f.cancelled():continue
            try:log('PASS',*f.result())
            except Exception as e:
                errors.append(failed(futures[f],e));log('ERROR',errors[-1])
                for other in futures:other.cancel()
    table(o/'failure_log.csv',errors,['uid','config','error','where'])
    if errors:raise RuntimeError(errors)
    records=[read(w/'runs'/u/c/'pass.json')['metrics'] for u in U for c in C if phase!='pilot' or (u,c) in pilot]
    assert len(records)==(32 if phase=='pilot' else 192)
    for x in records:
        assert x['legal']==x['drained']==1 and x['leaks_detected']==0 and x['poison_checks']>0
        if x['config']=='G0':assert x['history_exact']==1 and x['nodes']==x['lambda0_checks']
    file=o/('pilot_metrics.csv' if phase=='pilot' else 'trajectory_metrics.csv')
    table(file,records)
    dump(o/(phase+'_pass.json'),dict(passed=len(jobs),total=len(records),sha=sha(file),elapsed_s=time.perf_counter()-start))
    log('PASS',phase,len(jobs),time.perf_counter()-start)
if __name__=='__main__':main()
