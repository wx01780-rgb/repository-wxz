"""Recheck each on-policy window from raw actions with no model dependency."""
from study import *
from test_dual import memory_audit
from concurrent.futures import ProcessPoolExecutor
def replay(pair):
    feature,ep=pair
    p=OUT/'train'/feature
    hist=[r for r in records(p/'history.csv') if int(r['episode'])==ep]
    assert len(hist)==4 and [int(v['epoch']) for v in hist]==[1,2,3,4]
    r=hist[-1];uid='S0_'+str(2000+(ep-1)%12)
    assert r['uid']==uid and r['input_sha']==INDEX[uid]['sha']
    f=p/f'roll_{ep:02}.npz';assert sha(f)==r['trace']
    data=np.load(f);actions=data['assignments'];pos=data['indices'];rewards=data['rewards']
    assert np.isfinite(data['lp']).all() and np.isfinite(data['values']).all()
    s=Environment(input_jobs(uid));advance(s)
    err=0.;busy=miss=mixed=choose=0
    for k,(i,u,q) in enumerate(actions[:,:3].astype(int).tolist()):
        check_legal(s,(i,u,q))
        valid=[j for j,n in enumerate(s.count) if n<2]
        assert int(pos[k])==sorted(s.ready).index((i,u))*len(valid)+valid.index(q)
        same=[j for j in valid if DEV[j]==DEV[q]]
        idle=any(s.tail[j]<=s.t for j in same)
        b=s.tail[q]>s.t
        mixed+=idle and any(s.tail[j]>s.t for j in same)
        busy+=b;choose+=b and idle
        w,ft,en=local_fields(s,i,u,q);miss+=b and idle and w>1e-9
        dr=s.step((i,u,q));assert abs(dr+.2*en)<1e-9
        dr+=advance(s)
        assert float(np.float32(dr))==float(rewards[k])
        err=max(err,abs(dr-rewards[k].item()))
    assert np.array_equal(np.asarray(s.tasks)[:,:10],actions[:,:10])
    summary=cost(s);aud=memory_audit(s,s.results())
    assert abs(summary['J']-float(r['J']))<1e-10
    return dict(feature=feature,episode=ep,uid=uid,cycle=(ep-1)//12+1,**summary,
        audit_error=aud['reward_error'],rounding=err,busy=busy,mixed=mixed,choose=choose,miss=miss,
        unnecessary=miss/len(actions),wait=np.mean(actions[:,7]))
if __name__=='__main__':
    until=int(sys.argv[1])
    with ProcessPoolExecutor(max_workers=int(sys.argv[2])) as pool:
        output=list(pool.map(replay,[(v,ep) for v in ['old','relative'] for ep in range(1,until+1)]))
    table(OUT/'qa'/f'train_replay_{until}.csv',output)
    print(len(output),sum(r['nodes'] for r in output),max(r['reward_error'] for r in output))
