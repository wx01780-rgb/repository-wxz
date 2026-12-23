"""Offline-only H3. Reuse V5.1 evaluation primitive, with an independent restored-state run."""
from common import *
import zlib,struct
def summed(jj,key):return math.fsum(float(a[key]) for a in jj)
def process(z):
    init()
    u=z['uid'];k=int(z['step']);sid=z['v51_sid']
    js=r.input_jobs(u);x,ref=r.history(u)
    old={(r.action(t)):t for t in rows(RT/'results/branches.csv') if t['sid']==sid}
    base=r.simulate(js,x,None,None)
    jb,pb=proof(base,u,u)
    assert all(str(v)==b[f] for j,b in zip(jb,ref,strict=True) for f,v in j.items())
    assert np.array_equal(np.array(base.tasks)[:,:3],x['actions'])
    assert np.array_equal(np.array(base.tasks)[:,3],x['time'])
    j0=summed(ref,'J');n=len(ref);u0=summed(ref,'U')
    s=r.Environment(js);r.advance(s)
    for a in x['actions'][:k].tolist():
        assert tuple(a)==s.choose('EDF')
        s.step(tuple(a));r.advance(s)
    b=s.choose('EDF');assert b==tuple(x['actions'][k]) and s.t==x['time'][k]
    st=dict(step=k,time=s.t,base_job=b[0],base_node=b[1],base_core=b[2])
    eligible=[(*key,q) for key in sorted(s.ready) for q,count in enumerate(s.count) if count<2]
    assert b in eligible and len(eligible)==int(z['actions']) and set(old)<=set(eligible)-{b}
    snapshot=pickle.dumps(s,5) # Private simulator state, never part of an observation.
    prefix=digest(enc([s.tasks,s.clock,s.links,s.inc]))
    arrivals=digest(enc([j['at'] for j in js]))
    path=RAW/(u+'.actions.zlib')
    logs=[]
    with path.open('wb') as h,(RAW/(u+'.attempts.jsonl')).open('wb') as log:
        for a in [b]+[t for t in eligible if t!=b]:
            start=time.perf_counter();aid='-'.join(map(str,a))
            v=dict(uid=u,sid=sid,part=z['part'],step=k,event=len(s.inc),t=s.t,aid=aid,job=a[0],node=a[1],core=a[2],
              reference=int(a==b),input_sha=pb['input'],arrivals_sha=arrivals,prefix_sha=prefix,
              fork_sha=digest(snapshot),jobs=n,J0=j0,status='started',legal=0,drained=0,timeout=0)
            log.write(enc(v));log.flush()
            try:
                r.check_legal(s,b);r.check_legal(s,a);v['legal']=1
                # simulate rejects identity substitutions, so reference follows the non-intervention path.
                y=r.simulate(js,x,None,None) if a==b else r.simulate(js,x,st,frozen_fields(s,a))
                jj,p=proof(y,u,aid)
                assert y.tasks[:k]==s.tasks and y.links[:len(s.links)]==s.links and y.clock[:len(s.clock)]==s.clock
                assert y.inc[:len(s.inc)]==s.inc and y.tasks[k][:4]==(*a,s.t)
                fork=pickle.loads(snapshot)
                assert vars(fork)==vars(s) and fork.choose('EDF')==b
                fork.step(a)
                while not fork.terminal:fork.step(fork.choose('EDF'))
                same(y,fork)
                assert js==fork.jobs==r.input_jobs(u) and y.admitted==set(range(n))
                v['drained']=1
                if a==b:same(y,base)
                j1=summed(jj,'J');j2=summed(fork.results(),'J')
                delta=j1-j0;repeat=j2-j0
                assert j1==j2 and delta==repeat and abs(j1/n-p['J'])<=TOL['cost_abs']
                assert a!=b or abs(delta)<=TOL['cost_abs']
                actions=r.codes(np.asarray(y.tasks)[:,:3])
                ah=digest(actions.tobytes())
                payload=zlib.compress(np.asarray(actions,dtype='<u4').tobytes())
                assert np.array_equal(np.frombuffer(zlib.decompress(payload),dtype='<u4'),actions)
                pos=h.tell();h.write(struct.pack('<I',len(payload)));h.write(payload)
                v.update(J1=j1,J_repeat=j2,deltaJ=delta,deltaJ_repeat=repeat,deltaU=summed(jj,'U')-u0,
                    reward_error=p['reward_error'],scalar_error=p['scalar_error'],suffix_edf=len(y.tasks)-k-1,
                    dispatches=len(y.tasks),waits=len(y.clock),actions_sha=ah,offset=pos,clock_sha=p['clock_sha'],
                    jobs_sha=digest(enc(jj)),rewards_sha=p['reward_sha'],tasks_sha=p['tasks_sha'],links_sha=p['links_sha'],
                    v51_bid='',v51_delta_mean='',converted='',conversion_error='',sum_error='',trace_match='')
                if a in old:
                    rec=old[a];converted=-n*float(rec['deltaJ'])
                    v.update(v51_bid=rec['bid'],v51_delta_mean=rec['deltaJ'],converted=converted,
                        conversion_error=abs(delta-converted),sum_error=abs(delta+float(rec['sum_gain'])),trace_match=int(ah==rec['trace']))
                    assert int(rec['jobs'])==n and rec['input']==v['input_sha'] and v['trace_match']
                    assert max(v['conversion_error'],v['sum_error'])<=TOL['historical_abs']
                v['status']='PASS'
            except Exception as e:
                v.update(status='FAIL',error=type(e).__name__,line=traceback.extract_tb(e.__traceback__)[-1].lineno)
            v['elapsed_s']=time.perf_counter()-start
            if v['elapsed_s']>CFG['timeout_s_per_action']:v.update(status='TIMEOUT',timeout=1)
            logs.append(v);log.write(enc(v));log.flush()
    save(RAW/(u+'.h3.json'),logs)
    failed=[a['aid'] for a in logs if a['status']!='PASS']
    assert not failed,failed
    return dict(pairs=len(logs),matched=len(old),worst_seconds=round(max(a['elapsed_s'] for a in logs),3))
if __name__=='__main__':
    run_workers('h3',process)
    data=[a for u in U for a in load(RAW/(u+'.h3.json'))]
    assert len(set((a['sid'],a['aid']) for a in data))==len(data)==337
    table(OUT/'labels_offline.csv',data)
