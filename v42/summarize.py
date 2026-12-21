from base import *
def credit(d):
    import gzip
    with gzip.open(d/'credit.csv.gz','rt',encoding='utf-8-sig') as h:
        a=np.loadtxt(h,skiprows=1,delimiter=',')
    assert a.shape==(187866,16)
    rows=[];control=[]
    for seed in [0,*SEEDS]:
        valid=(a[:,0]==seed) if seed else np.ones(len(a),bool)
        for k in range(4):
            scope=valid&((a[:,5]==k) if k else True)
            for name,y in [('all',scope),('exit',scope&(a[:,13]==1)),('slower_exit',scope&(a[:,13]==1)&(a[:,12]>1e-9)),
                            ('best_exit',scope&(a[:,13]==1)&(a[:,6]>1)&(a[:,7]<=1e-9))]:
                x=a[y];g=x[:,11]
                rows.append(dict(seed=seed,kind=k,scope=name,n=len(x),lag_p50=np.median(x[:,14]),lag_p90=np.percentile(x[:,14],90),
                        coefficient=np.mean(x[:,15]),zero_time=(x[:,9]==0).mean(),mean_adv=g.mean(),positive=(g>0).mean(),
                        elapsed=-x[:,9].mean(),own=x[:,10].mean(),own_share=x[:,10].sum()/(-x[:,9].sum()),
                        gap=x[:,7].mean(),local_J_gap=x[:,12].mean()))
    for seed in SEEDS:
        for episode in range(1,13):
            x=a[(a[:,0]==seed)&(a[:,1]==episode)&(a[:,13]==1)&(a[:,6]>1)]
            for k in range(1,4):
                y=x[x[:,5]==k]
                if len(y)<3:continue
                def corr(aa,bb):
                    if min(np.std(aa),np.std(bb))==0:return 0.
                    return float(np.corrcoef(aa,bb)[0,1])
                control.append(dict(seed=seed,episode=episode,kind=k,n=len(y),
                    local_gap_adv=corr(y[:,12],y[:,11]),local_gap_reward=corr(y[:,12],y[:,8]+y[:,9])))
    table(d/'credit_groups.csv',rows);table(d/'within_training.csv',control)
def counts(x):
    def total(k):return sum(float(r[k]) for r in x)
    n=total('n');m=total('multi');w=total('slow');nx=total('exit');late=total('exit_late')
    return dict(nodes=int(n),multin=int(m),slown=int(w),slow=w/n,multi=m/n,conditional=percent(w,m),
         dominated=total('costlier')/n,dominated_count=int(total('costlier')),dominated_in_slow=percent(total('costlier'),w),
         save_in_slow=percent(total('saver'),w),worse_speed=percent(total('slower_rate'),w),
         same_device_slow=percent(total('same_device_slow'),w),exit_n=int(nx),exit_late=int(late),
         exit_rescue=int(total('exit_rescue')),rescue_share=percent(total('exit_rescue'),late),
         exit_improve=total('exit_improve')/nx if nx else '',exit_hurt=total('exit_hurt')/nx if nx else '',exit_J=total('exit_gain')/nx if nx else '',
         **{k:total(k)/n for k in ['gap','proc','link','queue','energy',*ZONE]})
def overall(d):
    ar=records(d/'per_window.csv')
    rows=[]
    for arm in '1234':
        for c in CASES:
            for seed in ([0,*SEEDS] if arm!='2' else [0]):
                x=[r for r in ar if r['arm']==arm and int(r['case'])==c and (not seed or int(r['seed'])==seed)]
                for kind in range(4):
                    y=[r for r in x if not kind or int(r['kind'])==kind]
                    rows.append(dict(arm=arm,case=c,seed=seed,kind=kind,**counts(y)))
    table(d/'behavior.csv',rows)
    grouping=defaultdict(list)
    for r in records(d/'stage.csv'):grouping[r['case'],r['kind'],r['stage']].append(r)
    table(d/'stages.csv',[dict(case=c,kind=k,stage=s,**counts(x)) for (c,k,s),x in grouping.items()])
    matrix=Counter()
    for r in records(d/'device_matrix.csv'):
        if r['arm']=='1':matrix[(r['case'],r['picked'],r['earliest'],r['slow'])]+=int(r['n'])
    table(d/'direction.csv',[dict(case=c,picked=p,fastest=f,slow=s,n=v) for (c,p,f,s),v in matrix.most_common()])
    # Same-window count and numerical checks with V4.1.
    summary={(x['uid'],x['arm'],x['seed'],x['kind']):x for x in records(SRC/'analysis/windows.csv')}
    for x in ar:
        orig=summary[(f"S{x['case']}_{x['index']}",x['arm'],x['seed'],'T'+x['kind'])]
        assert int(orig['nodes'])==int(x['n'])
        for a,b in [('slow','slow'),('multi','can_core'),('gap','gap')]:
            assert abs(float(x[a])/float(x['n'])-float(orig[b]))<1e-10
    print('historical matching',len(ar),sum(int(r['n']) for r in ar))
if __name__=='__main__':
    d=OUT/'history'
    credit(d)
    if (d/'complete.json').exists():overall(d)
