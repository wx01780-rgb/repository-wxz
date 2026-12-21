from io40 import *
from scipy import stats
from collections import defaultdict

def optimistic(d):
    """Relax capacity, release together at time 0, allow each successor its own best predecessor placement."""
    end=np.full((d.n,d.q),np.inf)
    for i in range(d.n):
        a=d.upload[i].copy()
        for k in d.pred[i]:
            assert k<i
            delays=d.link_l+d.vol[k,i]*d.link_b
            a=np.maximum(a,(end[k,:,None]+delays).min(0))
        end[i]=np.where(d.ok[i],a+d.proc[i],np.inf)
    res=(end+d.down).min(1)
    return {j.id:float(res[(d.jid==a)&d.exit].max()) for a,j in enumerate(d.jobs)}

def collect(out,meta):
    test=HERE/'runs/test'
    cfg=read(test/'run.json')
    assert cfg['status']=='passed' and cfg['protocol']==meta['protocol']
    assert all(sha(test/k)==v for k,v in cfg['files'].items())
    traces=lines(test/'traces.jsonl')
    cases=P['scenarios'];methods=P['arms']+P['baselines']
    grouped=defaultdict(list);bounds={};bl=[];jobs=[];metrics=[];types=[]
    for r in traces:
        c=r['case'];m=r['method'];idx=r['index']
        grouped[c,m].append(r)
        key=c,idx
        if key not in bounds:
            d=make(c,idx)
            assert r['input_sha']==d.digest
            b=bounds[key]=optimistic(d)
            for j in d.jobs:
                bl.append(dict(case=c,index=idx,kind=j.kind,job=j.id,lower_T=b[j.id],D=j.D,
                        impossible=int(b[j.id]>j.D+1e-9)))
        for j in r['jobs']:
            x=bounds[key][j['job']]
            assert j['T']+1e-8>=x
            jobs.append(dict(case=c,method=m,index=idx,lower_T=x,**j))
    for c in cases:
        for m in methods:
            records=grouped[c,m]
            start,n=P['split']['test']
            assert [r['index'] for r in records]==list(range(start,start+n))
            js=[j for r in records for j in r['jobs']]
            def mu(rows,k):return float(np.mean([r[k] for r in rows]))
            def pct(rows,k):return float(np.percentile([r[k] for r in rows],95))
            def total(k):return sum(r[k] for r in records)
            def base(items):
                return dict(N=len(items),J=mu(items,'J'),T=mu(items,'T'),P95=pct(items,'T'),E=mu(items,'E'),
                         late=mu(items,'late'),U=mu(items,'U'),pU=float(np.mean([j['U']*j['p'] for j in items])))
            v=base(js)
            assert abs(v['J']-mu(records,'J'))<1e-9
            allsteps=total('tasks')
            metrics.append(dict(case=c,method=m,**v,high_late=mu([j for j in js if j['p']==2],'late'),
               Tcost=.08*v['T'],Ecost=.0025*v['E'],Dcost=.4*v['pU'],util=mu(records,'util'),
               queued=total('queued')/allsteps,busy=total('busy_candidates')/total('available'),tasks=allsteps,
               **{k:sum(r[k]*r['tasks'] for r in records)/allsteps for k in ['terminal','edge','cloud','wait']},
               cpu_per_job=sum(x[6] for r in records for x in r['actions'])/len(js),
               tx_per_job=sum(x[7] for r in records for x in r['actions'])/len(js),
               runtime_ms_per_step=1000*total('runtime')/allsteps))
            for k in P['profile']:
                sub=[j for j in js if j['kind']==k]
                types.append(dict(case=c,method=m,kind=k,**base(sub),mean_D=mu(sub,'D'),
                         lower_infeasible=mu([r for r in bl if r['case']==c and r['kind']==k],'impossible')))
    paired=[];details=[]
    def vals(c,m):return np.array([r['J'] for r in grouped[c,m]])
    for c in cases:
        for m in methods[1:]:
            a,b=vals(c,'ADAPT'),vals(c,m)
            dx=a-b
            for idx,x,y in zip(range(start,start+n),a,b,strict=True):
                details.append(dict(case=c,index=idx,ref=m,ADAPT=x,reference=y,delta=x-y))
            row=dict(case=c,ref=m,J_adapt=a.mean(),J_ref=b.mean(),delta=dx.mean(),relative=a.mean()/b.mean()-1,
                 wins=int((dx<-1e-10).sum()),ties=int((abs(dx)<=1e-10).sum()),losses=int((dx>1e-10).sum()))
            if c=='S0':
                half=stats.t.ppf(.975,n-1)*stats.sem(dx)
                row.update(low=dx.mean()-half,high=dx.mean()+half,
                    p=float(stats.ttest_rel(a,b).pvalue) if dx.std()>0 else float(dx.mean()==0),holm=0.)
            else:row.update(low='',high='',p='',holm='')
            paired.append(row)
    primary=[x for x in paired if x['case']=='S0']
    prev=0.
    for i,r in enumerate(sorted(primary,key=lambda x:x['p'])):
        prev=r['holm']=max(prev,min(1.,r['p']*(len(primary)-i)))
    for name,rr in [('metrics',metrics),('by_type',types),('paired',paired),('differences',details),('lower_bounds',bl)]:
        csvout(out/(name+'.csv'),rr)
    return dict(trajectories=len(traces),methods=len(methods),cases=len(cases),primary=len(primary),lower_bound_jobs=len(bl),
         S0={r['method']:r['J'] for r in metrics if r['case']=='S0'},test_commit=cfg['commit'])
if __name__=='__main__':start('stats',collect)
