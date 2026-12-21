"""Paired instance-level analyses. Conditions are fixed before scoring, not chosen by their test rank."""
from shared import *
from scipy.stats import t
def data(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def interval(a):
    a=np.asarray(a,dtype=float);n=len(a);sd=a.std(ddof=1);se=sd/np.sqrt(n);delta=a.mean()
    h=se*t.ppf(.975,n-1)
    p=2*t.sf(abs(delta/se),n-1) if se>0 else (1. if delta==0 else 0.)
    return dict(mean=delta,low=delta-h,high=delta+h,p=p,sd=sd,n=n,wins=int((a<0).sum()),ties=int((a==0).sum()))
def holm(group):
    highest=0.
    for j,r in enumerate(sorted(group,key=lambda x:x['p'])):
        highest=max(highest,min(1.,(len(group)-j)*r['p']))
        r['holm']=highest
def main(out,info):
    root=HERE/'runs'
    lock=read(root/'lock/summary.json')
    s=data(root/'holdout/scores.csv')
    assert len(s)==390 and read(root/'holdout/summary.json')['lock_commit']==lock['commit']
    meta={r['code']:r for r in lock['models']}
    codes=[*meta,'LPGO','ALE']
    sums=[];by={}
    for c in codes:
        g=sorted([r for r in s if r['code']==c],key=lambda r:int(r['instance']))
        assert [int(r['instance']) for r in g]==list(range(30))
        if c==codes[0]:digest=[r['input_sha'] for r in g]
        assert digest==[r['input_sha'] for r in g]
        v=by[c]={k:np.array([float(r[k]) for r in g]) for k in g[0] if k not in ('input_sha','instance','code','git_commit','seed')}
        assert np.allclose(v['cost'],.99*v['delay']+.01*v['energy'])
        assert np.allclose(v['delay'],sum(v[k] for k in ('compute','feedback','data_wait','local_queue','edge_queue','cloud_queue')))
        sums.append(dict(code=c,**{k:v[k].mean() for k in v},cost_sd=v['cost'].std(ddof=1),
            cost_low=interval(v['cost'])['low'],cost_high=interval(v['cost'])['high'],median_ms=1000*np.median(v['seconds']),
            best_step=meta[c]['step'] if c in meta else '',parameters=meta[c]['parameters'] if c in meta else '',
            validation=meta[c]['mean'] if c in meta else ''))
    table(out/'means.csv',sums)
    def compare(a,b):
        x=by[a];y=by[b];z=interval(x['cost']-y['cost'])
        return dict(a=a,b=b,**z,pct=100*z['mean']/y['cost'].mean(),delay_part=.99*(x['delay']-y['delay']).mean(),
                    energy_part=.01*(x['energy']-y['energy']).mean())
    tests=[compare('E25',b) for b in ['E0','E2','E5']];holm(tests)
    table(out/'primary.csv',tests)
    allpairs=[compare(a,b) for a in codes for b in codes if a!=b]
    table(out/'exploratory.csv',allpairs)
    factorial=[];profiles=[]
    for base,extra in [('E0','E2'),('E3','E23'),('E4','E24'),('E5','E25'),('E6','E26')]:
        wait=by[extra]['cost']-by[base]['cost']
        gap0=by['E2']['cost']-by['E0']['cost']
        factorial.append(dict(plain=base,plus_wait=extra,**interval(wait),vs_E2=by[extra]['cost'].mean()-by['E2']['cost'].mean(),
                              interaction=(wait-gap0).mean(),interaction_low=interval(wait-gap0)['low'],interaction_high=interval(wait-gap0)['high']))
        profiles.append(wait)
    holm(factorial)
    table(out/'factorial.csv',factorial)
    joint=np.stack(profiles).mean(0)
    selected=lock['validation_choice']
    primary=by['E25'];baseline=by['E0']
    case_effect=[dict(instance=k,input_sha=digest[k],wait_effect=np.mean(np.stack(profiles)[:,k]),
       **{code:by[code]['cost'][k] for code in codes}) for k in range(30)]
    table(out/'paired_costs.csv',case_effect)
    assert sorted({m['code'] for m in sums})==sorted(codes)
    return dict(primary=tests,average_wait_effect=interval(joint),validation_choice=selected,
        compared_to_base=compare(selected,'E0'),compared_to_LPGO=compare(selected,'LPGO'),
        observed_min=min(sums,key=lambda r:r['cost'])['code'],physical_replay=max(r['physical_error'] for r in sums),
        rankings=[(r['code'],r['cost']) for r in sorted(sums,key=lambda x:x['cost'])])
if __name__=='__main__':run('analysis',main)
