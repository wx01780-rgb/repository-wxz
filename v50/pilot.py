"""Run only the eight predeclared EDF+EFT pilot windows. Stage order is enforced."""
import time,json,platform,hashlib,traceback
from concurrent.futures import ProcessPoolExecutor
from design import *
H={r['uid']:r for r in records(F/'audit.csv') if r['arm']=='G2'}
W=[r for r in records(F/'windows.csv') if r['arm']=='G2']
def digest(a):
    return hashlib.sha256(np.asarray(a,dtype='<f8').tobytes()).hexdigest()
def action(r,prefix=''):
    return tuple(int(r[prefix+x]) for x in ('job','node','core'))
def history(uid):
    t=F/'G2'/uid
    assert sha(t/'trace.npz')==H[uid]['trace'] and sha(t/'jobs.csv.gz')==H[uid]['jobs_sha']
    assert sha(F/'inputs'/(uid+'.json.gz'))==INDEX[uid]['sha']==H[uid]['input']
    with np.load(t/'trace.npz',allow_pickle=False) as f:x=dict(f)
    return x,records(t/'jobs.csv.gz')
def proof(s,uid,bid):
    jj,p=audit(s)
    assert not s.ready and not any(s.count) and len(s.done)==len(s.jobs)
    assert len(s.admitted)==len(s.jobs) and not s.active
    p.update(uid=uid,bid=bid,input=H[uid]['input'],tasks_sha=digest(s.tasks),links_sha=digest(s.links),
             clock_sha=digest(s.clock),reward_sha=digest(s.inc),drained=True)
    return jj,p
def store(bid,s,jj,p):
    z=D/'traces'/(bid+'.npz')
    np.savez_compressed(z,tasks=np.asarray(s.tasks)[:,:10],
        jobs=np.array([[r[k] for k in ('J','T','E','late','U','feedback')] for r in jj]))
    p['archive_sha']=sha(z)
    save(D/'checks'/(bid+'.json'),p)
def base(uid):
    t0=time.perf_counter()
    js=input_jobs(uid)
    assert js==generate(int(uid[1]),int(uid[-4:]))
    x,ref=history(uid)
    samplemap,pop=sample(uid,x,js)
    states=[];cands=[]
    s=Environment(js);advance(s)
    for k,orig in enumerate(x['actions'].tolist()):
        a,info=select(s,None,None,'2')
        assert a==tuple(orig) and s.t==x['time'][k]
        assert tuple(info)==tuple(x[key][k] for key in ['ready','ncore','ntask','non_edf','gap'])
        if k in samplemap:
            state,rows=candidates(uid,k,s,a,samplemap[k])
            states.append(state);cands.extend(rows)
        check_legal(s,a);s.step(a);advance(s)
    jj,p=proof(s,uid,uid)
    assert np.array_equal(np.asarray(s.tasks)[:,6],x['finish']) and np.array_equal(np.asarray(s.tasks)[:,7],x['queue'])
    assert all(str(v)==b[key] for r,b in zip(jj,ref,strict=True) for key,v in r.items())
    assert p['J']==float(H[uid]['J'])
    # Second run through the same injection path, with no intervention.
    other=simulate(js,x,None,None)
    jr,pr=proof(other,uid,uid)
    assert p==pr and jj==jr and s.tasks==other.tasks and s.links==other.links and s.clock==other.clock and s.inc==other.inc
    assert js==input_jobs(uid)
    store(uid,s,jj,p)
    rows=[]
    for kind in range(4):
        sub=[j for j in jj if not kind or j['kind']=='T'+str(kind)]
        r=record_cost(sub)
        old=next(z for z in W if z['uid']==uid and int(z['kind'])==kind)
        assert all(float(old[key])==val for key,val in r.items())
        rows.append(dict(uid=uid,load=uid[:2],kind='T'+str(kind) if kind else 'ALL',jobs=len(sub),
            nodes=old['nodes'],**r,historical_J=old['J'],error=r['J']-float(old['J']),exact_actions=True,
            exact_events=True,input=p['input'],secs=time.perf_counter()-t0))
    return rows,pop,states,cands
def simulate(js,x,state,cand):
    s=Environment(js);advance(s)
    k0=int(state['step']) if state else -1
    for k,orig in enumerate(x['actions'].tolist()):
        if k<k0:
            a=tuple(orig);assert s.t==x['time'][k]
        else:
            a=s.choose('EDF')
            if k==k0:
                assert a==tuple(orig)==action(state,'base_') and s.t==float(state['time'])
                a=action(cand);assert a!=tuple(orig)
                assert all(str(v)==str(cand[key]) for key,v in features(s,a).items())
        check_legal(s,a);s.step(a);advance(s)
    assert s.terminal
    return s
def baseline_plan(w):
    freeze()
    D.mkdir(parents=True,exist_ok=False)
    for f in ['traces','checks','work','failures']:(D/f).mkdir()
    save(D/'protocol.json',P)
    with ProcessPoolExecutor(max_workers=w) as pool:data=list(pool.map(base,U))
    for f,parts in zip(['baseline','population','states','candidates'],zip(*data)):table(D/(f+'.csv'),sum(parts,[]))
    states=records(D/'states.csv');cand=records(D/'candidates.csv')
    smoke=[next(z['sid'] for tier in 'BTR' for z in states if z['uid']==uid and z['stratum']==tier) for uid in U[::2]]
    todo=[z for z in cand if z['bid']]
    assert len(set(r['bid'] for r in todo))==len(todo)<=384 and len(states)==32
    lock={f:sha(D/f) for f in ('protocol.json','baseline.csv','states.csv','population.csv','candidates.csv')}
    save(D/'plan.json',dict(smoke_states=smoke,states=len(states),branches=len(todo),files=lock,
        python=platform.python_version(),numpy=np.__version__,platform=sys.platform,architecture=platform.machine(),
        programs={p.name:sha(p) for p in [HERE/'design.py',HERE/'pilot.py']}))
    print('locked',smoke,len(states),len(todo),len(cand),flush=True)
def branch(item):
    st,c,stage=item;bid=c['bid'];uid=st['uid']
    try:
        t0=time.perf_counter()
        x,ref=history(uid);js=input_jobs(uid)
        t1=time.perf_counter()
        s=simulate(js,x,st,c)
        elapsed=time.perf_counter()-t1
        jj,p=proof(s,uid,bid)
        assert js==input_jobs(uid)
        k=int(st['step']);a=np.asarray(s.tasks)
        assert np.array_equal(a[:k,:3],x['actions'][:k]) and np.array_equal(a[:k,3],x['time'][:k])
        assert np.array_equal(a[:k,6],x['finish'][:k])
        assert tuple(a[k,:3])==action(c)
        store(bid,s,jj,p)
        i=int(c['job']);b=int(st['base_job'])
        gains=[float(r['J'])-z['J'] for r,z in zip(ref,jj,strict=True)]
        assert all(int(r['job'])==j==z['job'] for j,(r,z) in enumerate(zip(ref,jj)))
        total=math.fsum(gains);out=record_cost(jj)
        before={key:math.fsum(float(r[key]) for r in ref)/len(ref) for key in out}
        assert abs(out['J']-p['J'])<EPS and abs(before['J']-out['J']-total/len(jj))<EPS
        desc={key:st[key] for key in ('uid','load','stratum','period','step','time','inclusion','base_job','base_node','base_core','base_kind','eligible','searched')}
        row=dict(**desc,**c,phase=stage,legal=1,prefix_ok=1,restored_steps=len(a)-k-1,input=p['input'],
            changed=int(np.any(a[:,:3]!=x['actions'],axis=1).sum()),jobs=len(jj),affected=sum(abs(g)>EPS for g in gains),
            target_gain=gains[i],source_gain=gains[b],other_gain=math.fsum(gains[:i]+gains[i+1:]),
            target_J0=ref[i]['J'],target_J1=jj[i]['J'],sum_gain=total,deltaJ=before['J']-out['J'],
            sim_s=elapsed,elapsed_s=time.perf_counter()-t0,trace=p['archive_sha'])
        for name in out:
            row['base_'+name]=before[name];row['new_'+name]=out[name]
            row['target_gain_'+name]=float(ref[i][name])-jj[i][name]
        table(D/'work'/(bid+'.csv'),[row])
        return bid
    except Exception:
        (D/'failures'/(bid+'.txt')).write_text(traceback.format_exc(),'utf8')
        raise
def validate(items,w):
    with ProcessPoolExecutor(max_workers=w) as pool:
        for j,bid in enumerate(pool.map(branch,items),1):
            if j%24==0 or j==len(items):print(j,len(items),bid,flush=True)
def run(stage,w):
    freeze();plan=read(D/'plan.json')
    for f,h in plan['files'].items():assert sha(D/f)==h
    for f,h in plan['programs'].items():assert sha(HERE/f)==h
    states={r['sid']:r for r in records(D/'states.csv')}
    todo=[r for r in records(D/'candidates.csv') if r['bid']]
    items=[(states[r['sid']],r,stage) for r in todo if (r['sid'] in plan['smoke_states'])==(stage=='smoke')]
    if stage=='run':
        ok=read(D/'smoke.json')
        assert ok['pass'] and ok['states']==4 and ok['branches']+len(items)==plan['branches']
    assert not (D/(stage+'.json')).exists() and not list((D/'failures').iterdir())
    t=time.perf_counter()
    validate(items,w)
    for st,r,_ in items:
        p=read(D/'checks'/(r['bid']+'.json'))
        assert p['input']==H[st['uid']]['input'] and p['drained'] and p['archive_sha']==sha(D/'traces'/(r['bid']+'.npz'))
    save(D/(stage+'.json'),{'pass':True,'states':len(set(z[0]['sid'] for z in items)),
        'branches':len(items),'workers':w,'wall_s':time.perf_counter()-t})
    if stage=='run':table(D/'branches.csv',[records(D/'work'/(r['bid']+'.csv'))[0] for r in todo])
if __name__=='__main__':
    stage=sys.argv[1];w=int(sys.argv[2])
    if stage=='plan':baseline_plan(w)
    elif stage in ('smoke','run'):run(stage,w)
    else:raise ValueError(stage)
