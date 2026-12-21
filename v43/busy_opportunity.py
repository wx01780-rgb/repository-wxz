"""Describe opportunities where a currently busy core finishes before every idle one."""
from statistics43 import *
def stratify(arms):
    stats=[];details=[];benchmark=None
    for arm in arms:
        rows=source('probe/'+arm+'/states')
        with np.load(ROOT/'probe'/arm/'representations.npz') as z:
            ix=z['state'];d=z['delay'];busy=z['busy'];Q=z['q']
        if benchmark is None:benchmark=ix,d,busy,Q
        assert all(np.array_equal(x,y) for x,y in zip(benchmark,(ix,d,busy,Q)))
        for i,r in enumerate(rows):
            sl=ix==i;b=busy[sl];gap=d[sl];q=Q[sl]
            sel=q==int(r['top'])
            assert sel.sum()==1
            if not b.any() or b.all():continue
            delta=gap[b].min()-gap[~b].min()
            group='busy_first' if delta< -1e-9 else 'idle_first' if delta>1e-9 else 'tie'
            details.append(dict(arm=arm,index=r['index'],step=r['step'],stratum=group,kind=r['kind'],
                min_busy_minus_idle=delta,busy=int(b[sel][0]),hit=int(r['hit']),gap=float(r['gap']),wait=float(r['wait'])))
        for group in ('busy_first','idle_first','tie','all_mixed'):
            items=[x for x in details if x['arm']==arm and (group=='all_mixed' or x['stratum']==group)]
            if not items:continue
            stats.append(dict(arm=arm,stratum=group,n=len(items),busy_n=int(sum(A(items,'busy'))),
                           **groupmean(items,'min_busy_minus_idle busy hit gap wait')))
    dest.mkdir(exist_ok=True)
    save('opportunity_details',details);save('opportunity',stats)
if __name__=='__main__':
    import sys
    stratify(sys.argv[1] if len(sys.argv)>1 else 'ABCD')
