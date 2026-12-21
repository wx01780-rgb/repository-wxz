"""Select strictly on the reserved validation windows and verify artifacts (test scores not accessed)."""
from bridge import *
def lock(root):
    p=read(HERE/'protocol.json')
    assert read(root/'fit_meta.json')['protocol']==sha(HERE/'protocol.json')
    assert (root/'selected.csv').exists()
    inputs={r['uid']:r for r in records(root/'inputs.csv') if r['part']!='test'}
    assert len(inputs)==18
    fixed={};labels=[]
    for seed in p['seeds']:
        folder=root/f'train_{seed}'
        curve=records(folder/'curve.csv')
        validation=records(folder/'validation.csv')
        history=records(folder/'history.csv')
        assert len(history)==48 and len(validation)==24
        assert [int(r['episode']) for r in curve]==p['checkpoints']
        for i,r in enumerate(history):
            assert int(r['epoch'])==1+i%4 and int(r['episode'])==1+i//4 and r['uid']=='S0_'+str(2000+i//4)
            assert inputs[r['uid']]['sha']==r['input_sha']
            assert all(np.isfinite(float(r[k])) for k in ('loss','actor','critic','entropy','grad','KL','J'))
        for j,c in enumerate(curve):
            rr=validation[j*6:j*6+6]
            assert [r['uid'] for r in rr]==[f'S0_{i}' for i in range(3000,3006)]
            assert all(r['input_sha']==inputs[r['uid']]['sha'] and r['episode']==c['episode'] for r in rr)
            assert abs(float(c['J'])-np.mean([float(r['J']) for r in rr]))<1e-12
            assert c['sha']==sha(folder/c['model']) and c['native_sha']==sha(folder/c['native'])
        expected=min(curve[1:],key=lambda r:(float(r['J']),int(r['episode'])))
        best=read(folder/'selected.json')
        assert expected['sha']==best['sha'] and int(expected['episode'])==best['episode']
        fixed[str(seed)]=best
        labels.extend(dict(arm=arm,seed=seed,model=f"train_{seed}/"+best['model'],sha=best['sha'],rule=p['arms'][arm]) for arm in ['1','3','4'])
    labels.append(dict(arm='2',seed=0,model='no learned parameters',sha='',rule=p['arms']['2']))
    table(root/'model_index.csv',labels)
    save(root/'lock.json',fixed)
    print('Locked episodes',[(s,r['episode'],r['J']) for s,r in fixed.items()],flush=True)
if __name__=='__main__':lock(Path(sys.argv[1]))
