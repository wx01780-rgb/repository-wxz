"""Decompose response, costs and cycle-level training statistics without new rollouts."""
from statistics43 import *
def breakdown():
    windows=source('test/windows');paths=source('paths/AB')+source('paths/CD')
    summary=[];cycles=[];outcomes=[]
    times=['dispatch','transfer','queue','compute','feedback']
    by_key=lambda r:tuple(r[k] for k in ('arm','case','kind','index'))
    ref={by_key(r):r for r in windows}
    assert len(paths)==len(ref)==1536
    for x in paths:
        old=ref[by_key(x)]
        assert abs(float(old['T'])-float(x['T']))<1e-9
        assert abs(float(x['T'])-sum(float(x[k]) for k in times))<1e-9
    draws=np.random.default_rng(42).integers(0,24,(10000,24))
    for case in range(4):
        for kind in range(4):
            block=[]
            for arm in 'ABCD':
                r=sorted(subset(paths,arm=arm,case=case,kind=kind),key=lambda t:int(t['index']))
                assert len(r)==24
                summary.append(dict(arm=arm,case=case,kind=kind,**groupmean(r,'T path_nodes pre_all pre_p95 '+' '.join(times))))
                block.append(np.array([A(r,k) for k in times]))
            block=np.stack(block)
            for label,cf in COEF.items():
                values=np.einsum('i,ijk->jk',cf,block)
                for k,v in zip(times,values):
                    ci=np.percentile(v[draws].mean(1),[2.5,97.5])
                    outcomes.append(dict(case=case,kind=kind,metric=k,contrast=label,mean=v.mean(),lo=ci[0],hi=ci[1]))
    checks=source('qa/train_replay_48')
    for f in ['old','relative']:
        for cycle in range(1,5):
            r=subset(checks,feature=f,cycle=cycle)
            assert len(r)==12
            cycles.append(dict(feature=f,cycle=cycle,nodes=int(A(r,'nodes').sum()),
                               **groupmean(r,'J T E late wait unnecessary'),reward_max=A(r,'reward_error').max()))
    save('path_means',summary);save('path_effects',outcomes);save('training_cycles',cycles)
    cfg=json.loads((ROOT/'study.json').read_text(encoding='utf-8'))
    exe=dict(training_seed=42,simulation_seed=42,bootstrap_seed=42,arms=cfg['arms'],
        training_inputs=cfg['schedule'],validation_inputs=list(range(3000,3006)),test_inputs=list(range(4000,4024)),
        validation_per_curve=78,primary_endpoints=[12,48],optimizer_steps_per_episode=4,
        test_episodes=384,reference_states=1152,
        accounting='post hoc decomposition on latest-finished predecessor path, ties by lowest node index',
        origin='V4.2 e1d1f41',approval='7dc8497',
        comment='study.json.settings contains the inherited dual protocol. Only seed 42 used here.')
    (dest/'executed.json').write_text(json.dumps(exe,indent=2),encoding='utf8')
if __name__=='__main__':breakdown()
