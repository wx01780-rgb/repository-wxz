"""Read-only P1 replication from released tables and optionally all four NPZ archives."""
from common import *
from traces import unpack
import io
def keyed(rs,*keys):
    z={tuple(r[k] for k in keys):r for r in rs}
    assert len(z)==len(rs)
    return z
def verify(o,parts=None):
    plan=rows(o/'sample_manifest.csv');ma=rows(o/'trajectory_metrics.csv')
    assert len(plan)==len(ma)==192
    assert [(r['uid'],r['config']) for r in ma]==[(u,c) for u in U for c in C]
    pre=read(o/'prelock.json')
    for k,h in pre.items():assert h==sha(o/k)
    for z in rows(o/'runtime_hashes.csv'):
        if z['origin']=='locked':assert sha(ROOT/z['path'])==z['sha256']
    pilot=rows(o/'pilot_metrics.csv')
    assert len(pilot)==32 and pilot==[r for r in ma if r['phase']=='pilot']
    assert read(o/'pilot_pass.json')['sha']==sha(o/'pilot_metrics.csv')
    assert read(o/'remaining_pass.json')['sha']==sha(o/'trajectory_metrics.csv')
    assert not rows(o/'failure_log.csv')
    assert len(rows(o/'unit_tests.csv'))==24 and len(rows(o/'access_audit.csv'))==6
    assert all(z['result']=='PASS' for z in rows(o/'unit_tests.csv')+rows(o/'access_audit.csv'))
    met=keyed(ma,'uid','config')
    types=keyed(rows(o/'type_metrics.csv'),'uid','config','kind')
    assert len(types)==576
    for r,p in zip(ma,plan,strict=True):
        assert all(r[k]==p[k] for k in ['uid','load','config','nodes','phase','input_sha','task','core_rule','lambda_value'])
        assert r['n']==p['jobs'] and r['legal']==r['drained']=='1' and r['illegal']==r['leaks_detected']=='0'
        assert int(r['peak_capacity'])<=2 and int(r['poison_checks'])==(int(r['nodes'])+255)//256
        if r['config']=='G0':assert r['history_exact']=='1' and r['lambda0_checks']==r['nodes']
        assert max(float(r[k]) for k in ['max_job_error','reward_error','physics_error'])<=1e-8
        check(float(r['total_J']),-float(r['reward']))
    compared=0;maxerr=0.;metrics='J T E U late cost_T cost_E cost_U'.split()
    for l in ['S0','S1','S2','S3']:
        jfile=o/'jobs'/(l+'.csv')
        raw=jfile.read_bytes().splitlines(keepends=True);header=raw[0];idx=1
        records=rows(jfile)
        for u,rr in group(records,'uid').items():
            assert u in U and u[:2]==l
            by=group(rr,'config');assert list(by)==list(C)
            for c,js in by.items():
                m=met[u,c];n=len(js);assert n==int(m['n'])
                assert m['job_sha']==digest(header+b''.join(raw[idx:idx+n]));idx+=n
                compared+=n
                for k,(a,b) in enumerate(zip(js,by['G0'],strict=True)):
                    assert int(a['job'])==k and all(a[v]==b[v] for v in 'D p job src kind tp branches release deadline'.split())
                    rel,D,p,E0=[float(a[v]) for v in ('release','D','p','E')]
                    T=float(a['feedback'])-rel;U0=max(0.,T-D)/D
                    assert int(a['late'])==int(T>D)
                    for col,val in [('deadline',rel+D),('T',T),('U',U0),('cost_T',2*T),('cost_E',.2*E0),('cost_U',.4*p*U0),('J',2*T+.2*E0+.4*p*U0)]:
                        maxerr=max(maxerr,check(val,float(a[col])))
                for kind,g in [('ALL',js),*group(js,'kind').items()]:
                    ref=m if kind=='ALL' else types[u,c,kind]
                    assert int(ref['n'])==len(g)
                    for col in metrics:check(avg(float(a[col]) for a in g),float(ref[col]))
                    check(avg(float(a['p'])*float(a['U']) for a in g),float(ref['weighted_U']))
                    check(math.fsum(float(a['J']) for a in g),float(ref['total_J']))
        assert idx==len(raw)
    assert compared==sum(int(r['n']) for r in ma)
    summary=keyed(rows(o/'summary.csv')+rows(o/'type_summary.csv'),'load','kind','config')
    pairs=keyed(rows(o/'paired.csv'),'uid','kind','config')
    assert len(summary)==128 and len(pairs)==768
    rng=np.random.default_rng(42)
    for l in ['S0','S1','S2','S3']:
        us=[u for u in U if u[:2]==l]
        samples=rng.choice(6,(10000,6),replace=True)
        weights=np.zeros((10000,6))
        np.add.at(weights,(np.arange(10000)[:,None],samples),1./6)
        for kind in ['ALL','T1','T2','T3']:
            for c in C:
                def series(cfg,k):
                    return np.array([float((met[u,cfg] if kind=='ALL' else types[u,cfg,kind])[k]) for u in us])
                ref=summary[l,kind,c]
                for k in metrics:check(avg(series(c,k)),float(ref[k]))
                b=series('G0','J');v=series(c,'J');delta=100*(series(c,'late')-series('G0','late'))
                imp=100*(1-avg(v)/avg(b))
                check(imp,float(ref['improvement_pct']));check(avg(delta),float(ref['late_pp']))
                for i,u in enumerate(us):
                    check(float(pairs[u,kind,c]['improvement_pct']),100*(1-v[i]/b[i]))
                    check(float(pairs[u,kind,c]['late_pp']),delta[i])
                for prefix,z in [('gain',100*(1-(weights@v)/(weights@b))),('late',weights@delta)]:
                    for tail,x in zip(['lo','hi'],np.percentile(z,[2.5,97.5])):check(float(ref[prefix+'_'+tail]),x)
    ranks=[]
    for c in list(C)[1:]:
        gains=[float(summary[l,'ALL',c]['improvement_pct']) for l in ['S0','S1','S2','S3']]
        gaps=[-1-gains[0],-1-gains[1],3-gains[2],3-gains[3]]+[float(summary[l,'ALL',c]['late_pp']) for l in ['S2','S3']]
        ranks.append((sum(g>0 for g in gaps),math.fsum(max(0,g) for g in gaps),-avg(gains[-2:]),int(c.startswith('G3')),C[c][2] or 0,c))
    screen=rows(o/'screening.csv');assert len(screen)==7
    for x,r in zip(sorted(ranks),screen):
        assert x[-1]==r['config'] and x[0]==int(r['failed_n']) and int(r['passed'])==int(x[0]==0)
        check(x[1],float(r['shortfall_points']))
    ntr=0
    if parts:
        trace=keyed(rows(o/'trace_index.csv'),'uid','config')
        assert set(trace)==set(met)
        for a in rows(o/'archive_index.csv'):
            p=parts/a['file'];assert p.stat().st_size==int(a['bytes']) and sha(p)==a['sha256']
            with zipfile.ZipFile(p) as z:
                assert len(z.namelist())==48
                for (u,c),t in trace.items():
                    if t['file']!=p.name:continue
                    ref=met[u,c];blob=z.read(t['member'])
                    assert digest(blob)==ref['trace_sha']==t['sha256']
                    with np.load(io.BytesIO(blob),allow_pickle=False) as src:
                        assert set(src.files)=={'tasks','wait','event','decision_ns'} and all(src[k].dtype.kind in 'if' for k in src)
                    tasks,wait,ns,events,reward=unpack(blob)
                    assert len(tasks)==int(ref['nodes']) and len(wait)==int(ref['waits'])
                    assert stamp(tasks[:,:3])==ref['action_sha'] and stamp(wait)==ref['clock_sha']
                    assert stamp(np.column_stack([tasks,np.zeros(len(tasks))]))==ref['tasks_sha']
                    assert stamp(reward)==ref['reward_sha'];check(-math.fsum(reward),float(ref['total_J']))
                    for k,t0 in quant(ns).items():check(float(ref[k]),t0)
                    ntr+=1
        assert ntr==192
    if (o/'SHA256SUMS.txt').exists():
        for line in (o/'SHA256SUMS.txt').read_text('utf8').splitlines():
            assert sha(ROOT/line[66:])==line[:64],line[66:]
    return dict(execution='PASS',formal=len(ma),pilot_included=len(pilot),windows=len(U),configs=len(C),
      job_rows=compared,dispatches=sum(int(r['nodes']) for r in ma),forced_waits=sum(int(r['waits']) for r in ma),
      equivalent_lambda0=sum(int(r['lambda0_checks']) for r in ma),historical_EDF_exact=24,poison_checks=sum(int(r['poison_checks']) for r in ma),
      leak_detected=0,failed=0,archived_traces_verified=ntr,max_job_check=maxerr,paired_intervals_rechecked=256,
      passed=[r['config'] for r in screen if r['passed']=='1'],top_screen_row=screen[0]['config'],independent_test=False,training=False)
if __name__=='__main__':
    o=Path(sys.argv[1]);ans=verify(o,Path(sys.argv[2]) if len(sys.argv)>2 else None)
    print(json.dumps(ans,ensure_ascii=False))
