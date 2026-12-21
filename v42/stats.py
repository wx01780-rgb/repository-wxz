"""Window-cluster bootstrap, layer readouts, head decomposition and branch summaries."""
from base import *
from statistics import median
def A(x,k):return np.array([float(r[k]) for r in x])
def group(x,**keys):return [r for r in x if all(str(r[k])==str(v) for k,v in keys.items())]
def agg(x,s):return {k:A(x,k).mean() for k in s.split()}
def cent(A,ids):
    cnt=np.bincount(ids)
    k=np.r_[0,cnt.cumsum()[:-1]]
    return A-np.repeat(np.add.reduceat(A,k,axis=0)/cnt[:,None],cnt,axis=0)
def layers(seed,d,states):
    out=[]
    with np.load(d/'reps.npz') as z:
        ix=z['state'];train=A(states,'index')[ix]<4016
        assert np.array_equal(np.bincount(ix),A(states,'n'))
        V=z['actor'].astype('d');R=z['raw'].astype('d')
        # All targets are within-state deviations, in original physical units.
        y=cent(np.column_stack([R[:,2],R[:,3]*10,R[:,5]*.2,V[:,36]*.2,V[:,72]*.2]),ix)
        for layer in ('raw','layer1','layer2','actor'):
            X=cent(V[:,32:40] if layer=='actor' else z[layer].astype('d'),ix)
            X=X/np.maximum(1e-12,X[train].std(axis=0))
            x=X[train];u=y[train]
            coef=np.linalg.solve(x.T@x/len(x)+np.eye(x.shape[1])*1e-5,x.T@u/len(x))
            pred=X[~train]@coef;t=y[~train]
            for l,k in enumerate(['speed','power','tail','arrival','wait']):
                err=pred[:,l]-t[:,l]
                out.append(dict(seed=seed,layer=layer,target=k,fit=len(x),test=len(t),
                    r2=1-err@err/(t[:,l]@t[:,l]),mae=abs(err).mean(),null_mae=abs(t[:,l]).mean()))
    return out
def boot(x,key):
    blocks=defaultdict(list)
    for r in x:blocks[int(r['index'])].append(float(r[key]))
    assert len(blocks)==24
    s=np.array([sum(blocks[i]) for i in sorted(blocks)])
    n=np.array([len(blocks[i]) for i in sorted(blocks)])
    b=np.random.default_rng(42).integers(0,24,(10000,24))
    l,h=np.percentile(s[b].sum(1)/n[b].sum(1),[2.5,97.5])
    return {key+'_lo':l,key+'_hi':h}
def summarize():
    out=OUT/'analysis';runstamp(out,'start')
    for name in ('probe','branch','cross','history'):assert (OUT/name/'complete.json').is_file()
    def put(n,x):table(out/(n+'.csv'),x)
    lay=[];pairs=[];check=[];score=[];checks=[]
    val=records(SRC/'analysis/curves.csv')
    for s in SEEDS:
        d=OUT/'probe'/str(s)
        states=records(d/'states.csv');lay+=layers(s,d,states)
        p=records(d/'pairs.csv');c=records(d/'checkpoint.csv')
        a=records(d/'score.csv');b=records(OUT/'cross'/f'fields_{s}.csv')
        assert len(states)==1152 and len(c)==4*len(states)
        y=[r for r in a if float(r['gap'])>1e-9]
        assert len(y)==len(b) and np.max(abs(A(y,'clock')-A(b,'p6')-A(b,'p7')))<1e-8
        pairs.append(dict(seed=s,pairs=len(p),states=len(set((r['index'],r['step']) for r in p)),
            **{k:np.median(A(p,k)) for k in 'raw layer1 layer2 wait_s'.split()},
            emb_abs=abs(A(p,'emb')).mean(),wait_abs=abs(A(p,'wait')).mean(),
            early=(A(p,'early')>1e-7).mean(),late=(A(p,'early')< -1e-7).mean(),
            tiny_emb=(abs(A(p,'emb'))<1e-6).mean()))
        checks.append(dict(seed=s,n=len(states),torch_native_max=max(A(states,'maxerr')),
                  torch_argmax_diff=int(sum(1-A(states,'agree'))),torch_regret=max(A(states,'toploss')),
                  split_error=max(A(y,'err')),native_split_diff=max(abs(A(y,'margin')-A(y,'native')))))
        score.append(dict(seed=s,n=len(y),**agg(y,'margin emb cpu joule wire clock wait'),**agg(b,'p6 p7 same6'),
                 pick_busy_fast_free=int((A(b,'pick_busy')*(1-A(b,'fast_busy'))).sum()),
                 pick_free_fast_busy=int(((1-A(b,'pick_busy'))*A(b,'fast_busy')).sum()),
                 clock_largest=(abs(A(b,'p6'))>np.max(np.stack([abs(A(y,k)) for k in 'emb cpu joule wire wait'.split()]+[abs(A(b,'p7'))]),0)).mean(),
                 score_positive=(A(b,'same6')>1e-7).mean()))
        for ep in (0,4,8,12):
            rows=group(c,ep=ep)
            assert len(rows)==1152
            if ep==12:assert np.array_equal(A(rows,'q'),A(rows,'top'))
            check.append(dict(seed=s,ep=ep,n=len(rows),validation=group(val,episode=ep,seed=s)[0]['J'],
                   **agg(rows,'hit delay spread excess wait'),**boot(rows,'hit')))
    for name,rows in zip(['readout','busy','checkpoints','attribution','checks'],[lay,pairs,check,score,checks]):put(name,rows)
    def cross(label):return sum([records(OUT/'cross'/f'{label}_{s}.csv') for s in SEEDS],[])
    X=cross('scores');P=cross('pairs')
    ax=[];ap=[]
    for s in SEEDS:
        for orig in [0,*SEEDS]:
            rows=group(X,model=s,mixed=1)
            if orig:rows=group(rows,seed=orig)
            ax.append(dict(model=s,origin=orig,n=len(rows),**agg(rows,'busy share hit gap'),**boot(rows,'busy')))
        for g in ['mixed','both']:
            z=group(P,model=s,group=g)
            ap.append(dict(model=s,group=g,n=len(z),pairs=int(sum(A(z,'n'))),
              **agg(z,'slow early same6_slow mean p6 p7 wait same6 gap'),**boot(z,'slow'),
              by_pair_slow=np.average(A(z,'slow'),weights=A(z,'n'))))
    put('cross_model',ax);put('matched',ap)
    assert sum(x['pairs'] for x in pairs)==ap[1]['pairs']
    x=records(OUT/'branch/results.csv');rr=[]
    assert len(x)==216
    assert all(abs(float(r['base_total'])-float(r['new_total'])-float(r['system']))<1e-8 for r in x)
    for r in x:
        f=OUT/'branch/changes'/("{index}_{seed}_{kind}.npz".format(**r))
        assert sha(f)==r['trace_delta']
        with np.load(f) as z:
            assert int(z['offsets'][0])==int(r['step']) and len(z['offsets'])==int(r['affected'])
    for kind,seed in [(0,0),(1,0),(2,0),(3,0)]+[(0,s) for s in SEEDS]:
        b=group(x,seed=seed) if seed else group(x,kind=kind) if kind else x
        for k in ['gain','system','window','other','gain_T','gain_E','gain_late']:
            v=A(b,k)
            rr.append(dict(seed=seed,kind=kind,metric=k,n=len(b),mean=v.mean(),median=np.median(v),min=v.min(),max=v.max(),
                          win=int(sum(v>1e-9)),lose=int(sum(v< -1e-9)),**{'lo':boot(b,k)[k+'_lo'],'hi':boot(b,k)[k+'_hi']}))
    put('effects',rr)
    print('all probe checks passed',len(X),len(P),len(x))
    runstamp(out,'complete')
if __name__=='__main__':summarize()
