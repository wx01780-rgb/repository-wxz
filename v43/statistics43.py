"""Window-paired 2x2 analysis and independent checks on fixed-state readouts."""
import csv,json,os
from pathlib import Path
import numpy as np
ROOT=Path(os.environ.get('STUDY43','HGAT_V43')).resolve()
dest=ROOT/'analysis'
def source(name):
    with (ROOT/(name+'.csv')).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def save(name,rows):
    with (dest/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def A(rows,k):
    return np.array([float(r[k]) if r[k]!='' else np.nan for r in rows])
def subset(rows,**kw):return [r for r in rows if all(str(x)==r[key] for key,x in kw.items())]
def groupmean(rows,fields):return {k:A(rows,k).mean() for k in fields.split()}
def avg(a):return np.nanmean(a) if np.isfinite(a).any() else ''
def percent(num,den):return num/den if den else ''
COEF={'A-B':[1,-1,0,0],'C-D':[0,0,1,-1],'A-C':[1,0,-1,0],'B-D':[0,1,0,-1],
      'feature':[.5,-.5,.5,-.5],'budget':[.5,.5,-.5,-.5],'interaction':[-1,1,1,-1],'A-D':[1,0,0,-1]}
METRICS=('J T T95 E late U cost_T cost_E cost_U busy opportunity same_busy unnecessary conditional_miss '
         'covered_share slow_share queue_rate queue_p95 gap_p95 queue gap proc_gap net_gap queue_gap energy_gap').split()
def allocation(rows):
    assert len(rows)==24 and [int(r['index']) for r in rows]==list(range(4000,4024))
    data={k:int(A(rows,k).sum()) for k in 'jobs nodes mixed mixed_busy miss covered multi slow'.split()}
    return dict(**data,**{k:avg(A(rows,k)) for k in METRICS},
                pooled_miss=data['miss']/data['nodes'],pooled_busy=percent(data['mixed_busy'],data['mixed']),
                pooled_covered=percent(data['covered'],data['mixed_busy']),
                pooled_slow=percent(data['slow'],data['multi']))
def paired():
    rows=source('test/windows');assert len(rows)==1536
    outputs=[];tables=[];diffs=[]
    draws=np.random.default_rng(42).integers(0,24,(10000,24))
    weights=np.zeros((len(draws),24),int)
    np.add.at(weights,(np.arange(len(draws))[:,None],draws),1)
    for case in [0,1,2,3]:
        for kind in range(4):
            y={}
            for arm in 'ABCD':
                y[arm]=sorted(subset(rows,case=case,kind=kind,arm=arm),key=lambda a:int(a['index']))
                outputs.append(dict(case=case,kind=kind,arm=arm,**allocation(y[arm])))
            for ids in zip(*y.values()):
                for k in ('jobs','nodes','uid'):assert len(set(x[k] for x in ids))==1
            block=np.stack([np.column_stack([A(y[a],k) for k in METRICS]) for a in 'ABCD'])
            for code,params in COEF.items():
                coeff=np.asarray(params)
                # Discard a window only when a participating arm has no eligible denominator.
                valid=coeff!=0
                diff=np.einsum('i,ijk->jk',coeff[valid],block[valid])
                for n,x in enumerate(diff):
                    diffs.append(dict(case=case,kind=kind,index=4000+n,contrast=code,**{k:(v if np.isfinite(v) else '') for k,v in zip(METRICS,x)}))
                denom=weights@np.isfinite(diff).astype(float)
                boot=np.divide(weights@np.nan_to_num(diff),denom,out=np.full_like(denom,np.nan),where=denom>0)
                for h,k in enumerate(METRICS):
                    z=diff[:,h];z=z[np.isfinite(z)]
                    if len(z):
                        lo,hi=np.nanpercentile(boot[:,h],[2.5,97.5])
                    else:lo=hi=''
                    tables.append(dict(case=case,kind=kind,contrast=code,metric=k,n=len(z),mean=avg(z),
                        median=np.median(z) if len(z) else '',lo=lo,hi=hi,positive=int(sum(z>1e-9)),negative=int(sum(z< -1e-9))))
    save('summary',outputs);save('effects',tables);save('paired_windows',diffs)
    # Equal-window estimates from the previously frozen study must match exactly.
    for r in outputs:
        if r['arm']!='A' or r['kind']!=0:continue
        orig=subset(source('legacy/seeds'),arm=1,seed=42,kind='ALL',case=r['case'])[0]
        for k in ['J','T','late','E','gap','queue']:
            assert abs(r[k]-float(orig[k]))<1e-9,(r['case'],k,r[k],orig[k])
    assert outputs[0]['miss']==22813 and outputs[0]['nodes']==124562
def center(M,ix):
    cnt=np.bincount(ix)
    start=np.r_[0,cnt.cumsum()[:-1]]
    means=np.add.reduceat(M,start,axis=0)/cnt[:,None]
    return M-means[ix]
def regression(arm,rows):
    output=[]
    with np.load(ROOT/'probe'/arm/'representations.npz') as z:
        ix=z['state'];fit=A(rows,'index')[ix]<4016
        assert np.array_equal(np.bincount(ix),A(rows,'n'))
        V=z['actor'].astype('d');R=z['raw'].astype('d')
        targets=np.column_stack([R[:,2],R[:,3]*10,R[:,5]*.2,V[:,36]*.2,V[:,72]*.2])
        y=center(targets,ix)
        for layer in ['raw','layer1','layer2','pair8','pair9']:
            X=V[:,32:40] if layer=='pair8' else np.column_stack([V[:,32:40],V[:,72]]) if layer=='pair9' else z[layer].astype('d')
            X=center(X,ix);X/=np.maximum(1e-12,X[fit].std(axis=0))
            x=X[fit]
            coef=np.linalg.solve(x.T@x/len(x)+np.eye(x.shape[1])*1e-5,x.T@y[fit]/len(x))
            pred=X[~fit]@coef
            for l,k in enumerate(('speed','power','tail','arrival','wait')):
                t=y[~fit,l];e=t-pred[:,l]
                output.append(dict(arm=arm,layer=layer,target=k,train=len(x),test=len(t),r2=1-(e@e)/(t@t),
                                   mae=abs(e).mean(),null_mae=abs(t).mean()))
    return output
def probes():
    perf=[];layers=[];matches=[];left=None;pairsets=None
    for arm in 'ABCD':
        r=source(f'probe/{arm}/states')
        assert len(r)==1152
        current=[tuple(x[k] for k in ['index','step','job','node','n']) for x in r]
        if left is None:left=current
        assert current==left
        perf.append(dict(arm=arm,states=len(r),**groupmean(r,'hit wait gap busy miss swap_flip swap_gap'),
            max_error=max(A(r,'native_error')),disagreements=int(A(r,'torch_disagree').sum()),regret=max(A(r,'regret'))))
        layers.extend(regression(arm,r))
        pairs=source(f'probe/{arm}/pairs')
        signatures=[tuple(x[k] for k in ['index','step','group','n']) for x in pairs]
        if pairsets is None:pairsets=signatures
        assert signatures==pairsets
        for g in ['mixed','double','cross','covered']:
            x=subset(pairs,group=g)
            if not x:continue
            matches.append(dict(arm=arm,group=g,states=len(x),pairs=int(sum(A(x,'n'))),
              **groupmean(x,'gap raw layer1 layer2 match score abs_score prefer_first prefer_second ties swap_first emb cpu joule wire p6 p7 p8'),
              by_pair=np.average(A(x,'prefer_first'),weights=A(x,'n'))))
    save('fixed_policy',perf);save('readout',layers);save('fixed_pairs',matches)
def progress():
    full=[];late=[];comp=[]
    for f in ('old','relative'):
        x=source(f'monitor/{f}_summary')
        assert len(x)==13
        vals=source(f'train/{f}/validation')
        assert len(vals)==78
        for h in (12,48):
            best=min((a for a in x if 0<int(a['episode'])<=h),key=lambda a:(float(a['J']),int(a['episode'])))
            end=x[h//4]
            go=A(subset(vals,episode=12),'J');last=A(subset(vals,episode=h),'J')
            late.append(dict(feature=f,budget=h,best_ep=best['episode'],best_J=best['J'],end_J=end['J'],
                        wins_from12=int(sum(go-last>1e-9)),losses_from12=int(sum(go-last< -1e-9))))
        for row in x:
            if not row['train_J']:continue
            ep=int(row['episode'])
            for r in subset(vals,episode=ep):
                prior=subset(vals,episode=ep-4,uid=r['uid'])[0]
                comp.append(dict(feature=f,episode=ep,uid=r['uid'],gain=float(prior['J'])-float(r['J'])))
        full.extend(x)
    save('monitor',full);save('validation_endpoints',late);save('validation_change',comp)
if __name__=='__main__':
    dest.mkdir(exist_ok=True)
    paired();progress();probes()
    print('384 trials and 1536 window/type rows. Common draws, 10000 bootstrap replicates.')
