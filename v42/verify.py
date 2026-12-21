"""Verify each saved sparse branch, with the full encoder called even before intervention."""
from base import *
from test_dual import select,memory_audit
def verify(item):
    row,r=item
    js,z=fetch(r)
    idx=int(row['index']);seed=int(row['seed']);k=int(row['step']);kind=int(row['kind'])
    ck=read(SRC/f'train_{seed}/selected.json')
    assert ck['sha']==r['model']
    f=SRC/f'train_{seed}'/ck['native']
    assert sha(f)==ck['native_sha']
    w=np.load(f)
    delta=OUT/'branch/changes'/f'{idx}_{seed}_{kind}.npz'
    assert sha(delta)==row['trace_delta']
    actual=z['assign'].copy()
    with np.load(delta) as a:
        assert (np.diff(a['offsets'])>0).all() and a['offsets'][0]==k
        actual[a['offsets']]=a['actions']
    s=Environment(js);advance(s);e=Encoder(s)
    for t,act in enumerate(actual.tolist()):
        action,_=select(s,e,w,'1')
        if t==k:
            i,u,q=action
            assert tuple(z['assign'][t])==action and q!=act[2]
            assert action[:2]==tuple(act[:2]) and act[2]==min(options(s,i,u))[1]
            assert (i,u,q,act[2])==tuple(int(row[k]) for k in ['job','node','old','new'])
        else:assert action==tuple(act)
        s.step(tuple(act));e.update(tuple(act));advance(s)
    assert s.terminal
    data=s.results();audit=memory_audit(s,data)
    err=max(abs(math.fsum(x['J'] for x in data)-float(row['new_total'])),
            abs(data[i]['J']-float(row['new_J'])),abs(audit['reward_error']))
    assert err<1e-8
    return dict(seed=seed,index=idx,kind=kind,n=len(actual),forced=k,error=err)
if __name__=='__main__':
    d=OUT/'verify';runstamp(d,'start')
    assert sha(Path(os.environ['DUAL_LIB']))==read(SRC/'fit_meta.json')['fast']
    ref={(r['seed'],r['index']):r for r in info() if r['case']=='0' and r['arm']=='1'}
    jobs=[(row,ref[row['seed'],row['index']]) for row in records(OUT/'branch/results.csv')]
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as pool:
        rows=list(pool.map(verify,jobs))
    assert len(rows)==len(set((r['seed'],r['index'],r['kind']) for r in rows))==216
    table(d/'replay.csv',rows);runstamp(d,'complete')
    print(len(rows),sum(r['n'] for r in rows),max(r['error'] for r in rows))
