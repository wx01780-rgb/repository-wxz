"""Replay only E1's observation functions against the locked snapshots. No future labels."""
from common import *
sys.path.insert(0,str(ROOT/'v53/e0'))
from ledger import context
from features import encode,poison,COLUMNS,FORBIDDEN,inspect_sources
def selected(file):
    return [r for r in rows(E/'data'/(file+'.csv')) if r['uid'] in U]
def audit(o):
    assert not set(FORBIDDEN)&set(COLUMNS)
    inspect_sources(o)
    st=group(selected('states'),'uid')
    refs={r['sid']:r for r in selected('baseline_features')}
    alt={r['bid']:r for r in selected('features')}
    manifest=group(rows(o/'sample_manifest.csv'),'sid')
    states=[];checks=[]
    for u in U:
        with gzip.open(E/'data/snapshots'/(u+'.jsonl.gz'),'rb') as fp:
            points={json.loads(l)['step']:l for l in fp}
        for s in st[u]:
            sid=s['sid'];line=points[int(s['step'])]
            assert digest(line)==s['snap_sha']
            snap=json.loads(line);x=context(snap);bad=poison(snap)
            assert all(j['at']<=x['t'] for j in x['jobs'].values())
            acc=[]
            for bid,a0,r in [('BASE',s['base'],refs[sid])]+[(h['bid'],h['alternative'],alt[h['bid']]) for h in manifest[sid]]:
                a=tuple(map(int,a0.split('-')));i,v,q=a
                y,edges,nodes=encode(x,a)
                assert (y,edges,nodes)==encode(bad,a)
                assert (i,v) in x['ready'] and x['count'][q]<2
                assert y['unfinished']==0 and all(j in x['completed'][i] for j,_ in x['jobs'][i]['nodes'][v]['pred'])
                dif=max(check(y[k],float(r[k])) for k in COLUMNS)
                checks.append(dict(**key(u),sid=sid,bid=bid,aid=a0,ready=len(x['ready']),rivals=len(edges),G=y['G'],
                   unfinished=y['unfinished'],poison_invariant=1,max_error=dif,eligible=y['eligible_n']))
                acc.append(y)
            a=acc[1:];g={r['G'] for r in a};var=int(len(g)>1)
            reason='varies' if var else 'no_rivals' if not any(r['rivals'] for r in a) else 'no_overlap' if g=={0} else 'same_positive'
            assert len(a)==int(s['searched'])
            states.append(dict(**key(u),sid=sid,n=len(a),eligible=s['eligible'],coverage=s['coverage'],ready=len(x['ready']),
                   active=len(x['jobs']),G_var=var,G_with_base=int(len(g|{acc[0]['G']})>1),category=reason,
                   G_min=min(g),G_max=max(g),G_zero=sum(r['G']==0 for r in a),nonzero_unfinished=0))
    assert len(checks)==2974 and len(states)==240
    table(o/'visibility_states.csv',states);table(o/'visibility_checks.csv',checks)
    info=[]
    def add(field,unit,source,cost,observable=True,notes=''):
        info.append(dict(field=field,unit=unit,source=source,cost=cost,available='before_action' if observable else 'offline_only',
                  future_truth=int(not observable),eligible_online=int(observable),coverage_n=2974 if observable else 0,denominator=2974,notes=notes))
    for k in COLUMNS:
        c='ledger.context'
        cost='O(1)'
        if k in ['G','rivals']:c='online.resource';cost='O(R*(1+d))'
        if k in 'comm_s proc_s back_s wait_hat_s left_s right_s eft_s energy_hat_J'.split():c='online.demand';cost='O(1+d)'
        if k in 'cp_work cp_fast_s R_hat_s eta_s slack_hat_s unfinished'.split():c='online.project';cost='O(Q*(V+E))'
        if k=='eligible_n':c='features.encode';cost='O(Q)'
        unit='s' if k.endswith('_s') else 'J' if k.endswith('_J') else 'work' if k in ('work','cp_work') else 'work/s' if k=='rate' else 'index or count'
        add(k,unit,c,cost,notes='ready node only' if k=='unfinished' else 'other ready jobs only; counts nodes' if k=='G' else '')
    for args in [('active_jobs','id','ledger.context','O(A)'),('ready_nodes','id','ledger.context','O(R)'),
                 ('reservations','s','known assignment + start/end from dispatch ledger','O(Q)'),
                 ('legal_cores','id','online.legal','O(Q)'),('remaining_DAG','nodes+edges','arrived job descriptor + done','O(V+E)'),
                 ('reservation_difference','s','online.demand for baseline and edit','O(1+d)')]:
        add(*args,notes='computable, not fitted')
    for k in ['realized_wait','completion','other_gain','future_arrivals','actual_suffix','final_penalty','realized_energy','max_parent_after_edit','first_divergence']:
        add(k,'label','paired archives','offline',False,'forbidden as input')
    table(o/'A5_observability.csv',info)
    print('PASS',len(checks),Counter(s['category'] for s in states),sum(s['G_with_base'] for s in states))
if __name__=='__main__':
    w,o=setup_args();audit(o)
