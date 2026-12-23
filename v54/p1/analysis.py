"""Paired equal-window estimates and the locked P1 gates. No simulator access."""
from common import *
measures='J T E U late weighted_U cost_T cost_E cost_U'.split()
def gates(d,quality):
    result=[]
    for c in list(C)[1:]:
        g=[d[f'S{i}',c]['improvement_pct'] for i in range(4)]
        b=[d[f'S{i}',c]['late_pp'] for i in (2,3)]
        cost=[max(0.,target-v) for target,v in zip([-1.,-1.,3.,3.],g)]
        gaps=cost+[max(0.,v) for v in b]
        fails=[k for k,z in zip('S0_cost S1_cost S2_cost S3_cost S2_late S3_late'.split(),gaps) if z>0]
        if not quality:fails.append('quality')
        result.append(dict(config=c,**{f'S{i}_gain_pct':v for i,v in enumerate(g)},S2_late_pp=b[0],S3_late_pp=b[1],
             mean_high_pct=avg(g[2:]),quality=int(quality),passed=int(not fails),failed=' '.join(fails),failed_n=len(fails),
             shortfall_points=math.fsum(gaps),modules=2 if c.startswith('G3') else 1,lambda_value=C[c][2] or ''))
    result.sort(key=lambda r:(r['failed_n'],r['shortfall_points'],-r['mean_high_pct'],r['modules'],r['lambda_value'] or 0.,r['config']))
    for i,r in enumerate(result):r['rank']=i+1;r['decision']=('recommend_freeze' if r['passed'] else 'nearest_only') if not i else ('pass' if r['passed'] else 'reject')
    return result
def estimates(metrics,kinds):
    rng=np.random.default_rng(42);sums=[];paired=[];intervals=[];contrast=[]
    for l in ['S0','S1','S2','S3']:
        ids=[u for u in U if u[:2]==l];assert len(ids)==6
        draw=rng.integers(6,size=(10000,6))
        for kind in ('ALL','T1','T2','T3'):
            data=metrics if kind=='ALL' else [r for r in kinds if r['kind']==kind]
            z={(r['uid'],r['config']):r for r in data}
            values={c:np.array([[float(z[u,c][m]) for m in measures] for u in ids]) for c in C}
            assert all(np.isfinite(v).all() for v in values.values())
            boot={c:a[draw].mean(axis=1) for c,a in values.items()}
            def bounds(v):return np.quantile(v,[.025,.975]).tolist()
            base=values['G0'];ref=boot['G0']
            for c in C:
                a=values[c];means=a.mean(axis=0);r=boot[c]
                ident=dict(load=l,kind=kind,config=c,windows=len(ids))
                for u,v,x in zip(ids,a,base,strict=True):
                    paired.append(dict(**ident,uid=u,J0=x[0],Jg=v[0],late0=x[4],lateg=v[4],
                      improvement_pct=100*(x[0]-v[0])/x[0],late_pp=100*(v[4]-x[4]),**dict(zip(['delta_'+m for m in measures],v-x))))
                lo,hi=bounds(100*(ref[:,0]-r[:,0])/ref[:,0]);ll,lh=bounds(100*(r[:,4]-ref[:,4]))
                sums.append(dict(**ident,**dict(zip(measures,means)),improvement_pct=100*(base.mean(axis=0)[0]-means[0])/base.mean(axis=0)[0],
                     gain_lo=lo,gain_hi=hi,late_pp=100*(means[4]-base[:,4].mean()),late_lo=ll,late_hi=lh,
                     better_windows=int(sum(a[:,0]<base[:,0])),unchanged_windows=int(sum(a[:,0]==base[:,0]))))
                for j,m in enumerate(measures):
                    # Marginal window mean and within-window change, not pooled jobs.
                    x0,x1=bounds(r[:,j]);y0,y1=bounds(r[:,j]-ref[:,j])
                    intervals.append(dict(**ident,metric=m,mean=means[j],lo=x0,hi=x1,delta=(a[:,j]-base[:,j]).mean(),delta_lo=y0,delta_hi=y1))
            for k in ('025','050','100'):
                c='G3_'+k;b='G2_'+k
                for title,vec in [('G3-G1',values[c]-values['G1']),('G3-G2',values[c]-values[b]),
                     ('interaction',values[c]-values[b]-values['G1']+base)]:
                    for j in [0,4]:
                        x=vec[:,j]*(100 if j==4 else 1);v=x[draw].mean(axis=1)
                        lo,hi=bounds(v);contrast.append(dict(load=l,kind=kind,config=c,comparison=title,
                               metric='late_pp' if j==4 else 'J',mean=x.mean(),lo=lo,hi=hi))
    return sums,paired,intervals,contrast
def evaluate(o):
    metrics=rows(o/'trajectory_metrics.csv');kinds=rows(o/'type_metrics.csv')
    assert len(metrics)==192 and len(kinds)==576
    sums,paired,intervals,contrast=estimates(metrics,kinds)
    summary=[r for r in sums if r['kind']=='ALL']
    quality=all(r['legal']==r['drained']=='1' and r['leaks_detected']=='0' and int(r['poison_checks'])>0 for r in metrics)
    quality=quality and not rows(o/'failure_log.csv') and all(r['result']=='PASS' for r in rows(o/'unit_tests.csv')+rows(o/'access_audit.csv'))
    screen=gates({(r['load'],r['config']):r for r in summary},quality)
    for name,x in [('summary',summary),('type_summary',[r for r in sums if r['kind']!='ALL']),('paired',paired),
                 ('intervals',intervals),('contrasts',contrast),('screening',screen)]:
        table(o/(name+'.csv'),x)
    for r in screen:print(r['config'],r['mean_high_pct'],r['decision'],r['failed'])
def collect(w,o):
    metrics=rows(o/'trajectory_metrics.csv');kinds=[];timing=[];lat={};files=[];lines=defaultdict(list)
    for rr in metrics:
        u,c=rr['uid'],rr['config'];d=w/'runs'/u/c
        r=read(d/'pass.json');kinds.extend(r['types'])
        assert sha(d/'jobs.csv')==rr['job_sha'] and sha(d/'trace.npz')==rr['trace_sha']
        lines[u[:2]].append((d/'jobs.csv').read_bytes())
        with np.load(d/'trace.npz',allow_pickle=False) as z:lat[u,c]=z['decision_ns']
    (o/'jobs').mkdir(exist_ok=True)
    for l,parts in lines.items():
        assert len(set(p.split(b'\n',1)[0] for p in parts))==1
        (o/'jobs'/(l+'.csv')).write_bytes(parts[0]+b''.join(p.split(b'\n',1)[1] for p in parts[1:]))
    for l in ['ALL','S0','S1','S2','S3']:
        for c in C:
            ids=[u for u in U if l=='ALL' or l==u[:2]]
            ns=np.concatenate([lat[u,c] for u in ids])
            timing.append(dict(load=l,config=c,windows=len(ids),dispatches=len(ns),**quant(ns)))
    table(o/'timing.csv',timing);table(o/'type_metrics.csv',kinds)
    evaluate(o)
if __name__=='__main__':collect(*args())
