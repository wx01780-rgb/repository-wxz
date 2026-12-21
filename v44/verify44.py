"""Replay all saved actions with full physics checks independent of graph scoring."""
from common44 import *
def verify(item):
    code,uid=item
    single=len(code)==1
    d=DST/'branches'/f'{uid}_{code}' if single else tracefile(code,uid).parent
    r=records(d/'outcome.csv')[0] if single else read(d/'audit.json')
    assert sha(d/'trace.npz')==r['trace'] and sha(d/'jobs.csv.gz')==r['jobs_sha']
    with np.load(d/'trace.npz') as z:
        A=z['actions'];T=z['time'];F=z['finish']
    if single:
        k=int(r['step'])
        with np.load(tracefile('G1',uid)) as base:
            assert np.array_equal(base['actions'][:k],A[:k]) and np.array_equal(T[:k+1],base['time'][:k+1])
            assert A[k].tolist()==[int(r['alt_'+j]) for j in ('job','node','core')]
            assert base['actions'][k].tolist()==[int(r['old_'+j]) for j in ('job','node','core')]
            assert sum(np.any(A!=base['actions'],axis=1))==int(r['changed_actions'])
    s=Environment(input_jobs(uid));advance(s)
    for act in A.tolist():
        a=tuple(act);check_legal(s,a)
        if code in ('G2','G3'):
            assert min(s.ready,key=lambda x:(s.jobs[x[0]]['at']+s.jobs[x[0]]['D'],*x))==a[:2]
        if code in ('G2','G4'):
            _,dur,proc,ret=s.ready[a[:2]]
            def ft(h):
                d=DEV[h];return max(s.tail[h],s.t+dur[d])+proc[d]+ret[d]
            assert min((h for h in range(34) if s.count[h]<2),key=ft)==a[2]
        s.step(a);advance(s)
    assert np.array_equal(T,[x[3] for x in s.tasks]) and np.array_equal(F,[x[6] for x in s.tasks])
    jj,proof=audit(s)
    ref=records(d/'jobs.csv.gz')
    assert len(ref)==len(jj)
    err=max(abs(x[k]-float(y[k])) for x,y in zip(jj,ref) for k in ('job','T','E','U','late','J'))
    assert err<EPS and abs(float(r['changed_J' if single else 'J'])-proof['J'])<EPS
    return [dict(**tag(uid),rule=code,nodes=len(A),jobs=len(jj),max_error=err,reward_error=proof['reward_error'],hash=r['trace'])]
if __name__=='__main__':
    part=sys.argv[1];out=DST/'tables'
    refs={r['uid']:r for r in records(OUT/'legacy/audit.csv') if r['arm']=='2'}
    for r in records(out/'audit.csv'):
        if r['arm']=='G2':
            b=refs[r['uid']];assert b['input_sha']==r['input'] and abs(float(r['J'])-float(b['J']))<EPS
    items=[(code,uid) for uid in TEST for code in CFG['arms']] if part=='main' else [(r['code'],r['uid']) for r in records(out/'single.csv')]
    assert part in ('main','single')
    table(out/('replay_'+part+'.csv'),batch(verify,items,int(sys.argv[2]),'audit-'+part))
