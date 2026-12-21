"""Acceptance gates for the two training trajectories."""
from study import *
from preflight import job,tests
from test_dual import memory_audit
def check(feature):
    import torch,verify,precision
    setup(feature);out=OUT/'qa'
    # A common old-policy development path holds all states and candidate sets fixed.
    # Keep both own-policy FP32 stress measurements, including any tolerance misses.
    precision.stress(feature)
    precision.diagnostic(feature)
    cases=[];rows=[]
    for off in [-.04,0.,.005,.015,.03]:
        s=Environment([job()]);s.t=6.;s.release_ready[0,0]=6.
        # Fixture for observation packing only. Never executed as a rollout.
        for q in [0,2,22,30]:
            s.tail[q]=s.t+off;s.count[q]=int(off>0)
        s.count[1]=2;s.tail[1]=6.1
        enc=Encoder(s);obs=enc.view();data=validate(enc,obs,feature)
        p,qs=data[5],data[7]
        assert len(qs)==33 and 1 not in qs
        for q in [0,2,22,30]:
            duration=s.ready[0,0][1][DEV[q]]
            idx=qs.tolist().index(q);delta=s.tail[q]-s.t
            W=max(0.,delta-duration);u=delta-W
            old=30. if delta<=0 else -1.
            assert abs(float(p[idx,6])-(old if feature=='old' else u/(.2+abs(u))))<1e-6
            assert abs(float(p[idx,8])*.2-W)<1e-7
            cases.append(dict(feature=feature,offset=off,core=q,arrival=duration,u=u,extra=W,p6=p[idx,6],p8=p[idx,8]))
    net=model(42);w=weights(net)
    assert np.array_equal(w,np.load(OUT/'legacy/ep00.npy'))
    s=Environment(generate(0,1999));e=Encoder(s);advance(s);changed=0;steps=0
    while not s.terminal:
        z=e.view()
        if steps%40==0:
            v=validate(e,z,feature);p=v[5];before=observe(s)['inputs'][5]
            changed+=int((p[:,6]!=before[:,6]).sum())
            rows.append(dict(feature=feature,step=steps,n=len(p),changed=int((p[:,6]!=before[:,6]).sum())))
        act=e.act(z,int(forward(z,w)[:-1].argmax()))
        check_legal(s,act);wait,ft,en=local_fields(s,*act)
        dr=s.step(act)
        assert abs(dr+.2*en)<1e-9 and abs(s.tasks[-1][7]-wait)<1e-9
        e.update(act);advance(s);steps+=1
    aud=memory_audit(s,s.results())
    assert (changed>0)==(feature=='relative')
    table(out/f'{feature}_boundary.csv',cases);table(out/f'{feature}_sample.csv',rows)
    return dict(**cost(s),feature=feature,steps=steps,audit_error=aud['reward_error'],observations=len(rows),changed=changed)
if __name__=='__main__':
    dest=OUT/'qa'
    passed=tests(dest)
    results=[check(f) for f in ('old','relative')]
    assert passed==72
    manifest=dict(seed=42,revision=revision(),approved='7dc8497',time=now(),tests=passed,
        validation=results,base='e1d1f4146b93287a9d40f6ea72ae17e3d3dbf0b3',inputs=sha(OUT/'inputs.csv'),
        schedule=list(range(2000,2012))*4,arms=ARMS,settings=PRO,
        libraries={f:sha(OUT/'native'/(f+'.dll')) for f in ('old','relative')})
    save(OUT/'study.json',manifest);print(results)
