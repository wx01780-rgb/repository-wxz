"""Aggregate paired interventions. Point estimates and resampling units are windows."""
from common import *
def f(r,k):return float(r[k])
def rat(a,b):return a/b if b else ''
def avg(x):return math.fsum(x)/len(x) if len(x) else ''
def stats(rs):
    def tot(k):return math.fsum(f(r,k) for r in rs)
    z=dict(branches=len(rs),states=len({r['sid'] for r in rs}))
    for k in ('gain mean_gain deltaJ target_dJ other_dJ arrived_dJ future_dJ source_only_dJ third_dJ net_time net_energy net_penalty '
              'enter exit other_affected direct direct_nodes direct_ready later_blocks path strict suffix_change displaced '
              'other_dqueue other_dready_wait other_dinput other_dcompute other_dreturn ready_dqueue ready_ddispatch '
              'core_legal_xor ready_xor pair_xor other_ready_jobs reassign_share rel_t0 rel_t1 action_t0 action_t1 '
              'critical_switches absorbed_edges join_transmitted dJ_100ms dJ_500ms dJ_1s dJ_2s dJ_end').split():
        z[k]=avg([f(r,k) for r in rs if r[k]!=''])
    for k in 'arrived future direct strict source_only reordered order_only_arrived'.split():
        z['share_'+k]=rat(tot('abs_'+k),tot('abs_other'))
    z['share_future_reordered']=rat(tot('abs_reordered')-tot('abs_order_only_arrived'),tot('abs_other'))
    z['share_penalty']=rat(tot('abs_penalty'),tot('abs_component'))
    for k in 'strict path direct suffix_change strict_harm strict_help'.split():z['n_'+k]=int(tot(k))
    for k in 'core_legal_xor ready_xor other_ready_jobs critical_switches absorbed_edges join_transmitted'.split():
        z['any_'+k]=avg([f(r,k)>0 for r in rs])
    for k in 'negative zero positive small loss benefit'.split():
        z['n_'+k]=sum(k in (r['sign'],r['band']) for r in rs)
        z['rate_'+k]=z['n_'+k]/len(rs)
    a=sorted((abs(f(r,'gain')) for r in rs),reverse=True)
    for n in (1,5):z['top%d'%n]=rat(sum(a[:math.ceil(len(rs)*n/100)]),sum(a))
    z['abs_gain']=avg(a)
    z['opposite_100ms']=avg([f(r,'dJ_100ms')*f(r,'deltaJ')<0 and min(abs(f(r,'dJ_100ms')),abs(f(r,'deltaJ')))>1e-8 for r in rs])
    return z
def scopes(xs):
    for sub in ['all','discovery','internal']:
        for l in ['S0','S1','S2','S3','S23','ALL']:
            yield dict(sample=sub,load=l),[r for r in xs if (sub=='all' or r['sample']==sub) and
                 (l=='ALL' or l==r['load'] or (l=='S23' and r['load'] in ('S2','S3')))]
def mean_ci(t):
    metrics=[k for k in t[0] if k not in ('uid','sample','load','branches','states') and not k.startswith('n_')]
    mat=np.array([[np.nan if r[k]=='' else r[k] for k in metrics] for r in t],float)
    rng=np.random.default_rng(42);B=10000
    freq=np.zeros((B,len(t)))
    for l in sorted({r['load'] for r in t}):
        ids=[i for i,r in enumerate(t) if r['load']==l]
        ind=rng.choice(ids,size=(B,len(ids)),replace=True)
        np.add.at(freq,(np.arange(B)[:,None],ind),1)
    num=freq@np.nan_to_num(mat);den=freq@np.isfinite(mat).astype(float)
    samples=np.divide(num,den,out=np.full_like(num,np.nan),where=den>0)
    for j,k in enumerate(metrics):
        x=mat[:,j];a=x[np.isfinite(x)];b=samples[:,j];b=b[np.isfinite(b)]
        v=np.quantile(a,[.25,.50,.75]).tolist() if len(a) else ['']*3
        ci=np.quantile(b,[.025,.975]).tolist() if len(b) else ['']*2
        yield dict(metric=k,windows=len(a),mean=avg(a),p25=v[0],median=v[1],p75=v[2],lo=ci[0],hi=ci[1],valid_B=len(b))
def main(o):
    x=rows(o/'A4_chain.csv')
    for file in ('A1_resource','A2_dag'):
        for r,s in zip(x,rows(o/(file+'.csv')),strict=True):
            assert r['bid']==s['bid'] and all(r[k]==s[k] for k in r.keys()&s.keys())
            r.update(s)
    ws=[dict(**key(u),**stats(rs)) for u,rs in group(x,'uid').items()]
    table(o/'window_stats.csv',ws)
    ci=[];strata=[];dist=[];cases=[];dead=[]
    for scope,ss in scopes(x):
        ids={r['uid'] for r in ss}
        for row in mean_ci([r for r in ws if r['uid'] in ids]):ci.append(dict(**scope,branches=len(ss),**row))
        for k in 'gain mean_gain other_dJ target_dJ abs_other net_penalty dJ_100ms dJ_500ms dJ_1s dJ_2s'.split():
            y=[f(r,k) for r in ss];q=np.quantile(y,[0,.01,.05,.25,.5,.75,.95,.99,1])
            dist.append(dict(**scope,metric=k,n=len(y),mean=avg(y),**dict(zip('min p01 p05 p25 median p75 p95 p99 max'.split(),q))))
        for k in ('change','sign','band','direct','strict','suffix_change'):
            for val,rs in sorted(group(ss,k).items()):
                a=[stats(zz) for zz in group(rs,'uid').values()]
                res={m:avg([r[m] for r in a if r[m]!='']) for m in a[0] if m not in ('branches','states') and not m.startswith('n_')}
                strata.append(dict(**scope,by=k,value=val,n=len(rs),windows=len(a),**res))
        if scope['sample']=='all' and len(scope['load'])==2:
            for s in ('positive','negative','zero'):
                a=sorted([r for r in ss if r['sign']==s],key=lambda r:(f(r,'gain'),r['bid']))
                for rule,i in [('lower_median',(len(a)-1)//2)]+([] if s=='zero' else [('extreme',-1 if s=='positive' else 0)]):
                    cases.append(dict(rule=rule,n_sign=len(a),**(a[i] if a else dict(**scope,sign=s))))
    for name,rs in zip(['intervals','strata','branch_distribution','cases'],[ci,strata,dist,cases]):table(o/(name+'.csv'),rs)
    data=rows(o/'A3_deadline.csv')
    for scope,sel in scopes(data):
        for role in ('other','target','source','third','all'):
            part=[r for r in sel if role=='all' or r['role']==role or (role=='other' and r['role']!='target')]
            sums=defaultdict(lambda:np.zeros(10));den=defaultdict(float);ids=sorted({r['uid'] for r in sel})
            ns=Counter(r['uid'] for r in x if r['uid'] in ids)
            keys='n affected cT cE cU dJ absT absE absU absJ'.split()
            for r in part:
                u=r['uid'];vec=np.array([f(r,k) for k in keys]);den[u]+=vec[-1]
                for k in ['deadline','arrival','priority','D','kind','cross']:
                    val=r[k] if k!='cross' else '/'.join(r[s] for s in ('arrival','deadline','kind','priority','D'))
                    sums[k,val,u]+=vec
            for k,val in sorted(set((k,v) for k,v,u in sums)):
                mat=np.stack([sums[k,val,u] for u in ids]);rw=(mat/np.array([ns[u] for u in ids])[:,None]).mean(axis=0)
                a=[mat[i,-1]/den[u] for i,u in enumerate(ids) if den[u]>0]
                dead.append(dict(**scope,role=role,by=k,value=val,n_windows=len(ids),valid_den=len(a),share=avg(a),
                   **dict(zip(keys,rw)),**{'sum_'+s:t for s,t in zip(keys,mat.sum(axis=0))}))
    table(o/'deadline_stats.csv',dead)
    log('paired windows',len(ws),'CI',len(ci),'cases',len(cases),'deadline groups',len(dead))
if __name__=='__main__':
    w,o=setup_args();main(o)
