"""Compare consecutive checkpoints on the same 288 validation states and tasks."""
from study import *
from collections import defaultdict
def anchors():
    import torch
    from learn import trajectory
    setup('old');net=load_ck('old',0)
    rows=[];d=OUT/'monitor';d.mkdir(exist_ok=True)
    trace=[]
    for uid,v in INDEX.items():
        if v['part']!='validation':continue
        jobs=input_jobs(uid)
        s,_,_=trajectory(net,jobs,False)
        r=Environment(jobs);advance(r)
        candidates=[]
        assignments=np.asarray(s.tasks)[:,:3].astype(np.int32)
        for step,(i,u,q) in enumerate(assignments.tolist()):
            if sum(z<2 for z in r.count)>=2:candidates.append(step)
            r.step((i,u,q));advance(r)
        assert r.terminal
        idx=int(v['index'])
        rng=np.random.default_rng(np.random.SeedSequence([42,idx,43]))
        steps=np.sort(rng.choice(candidates,48,replace=False))
        np.savez_compressed(d/(uid+'.npz'),acts=assignments,steps=steps)
        for step in steps:
            i,u,q=assignments[step]
            rows.append(dict(uid=uid,step=step,job=i,node=u,original=q))
    assert len(rows)==288
    table(d/'anchors.csv',rows)
    print('Validation anchors',len(rows),flush=True)
def readout(feature,through=48):
    setup(feature)
    folder=OUT/'train'/feature;d=OUT/'monitor'
    curve=records(folder/'curve.csv');ws={}
    for row in curve:
        ep=int(row['episode'])
        if ep>through:continue
        f=folder/row['native']
        assert sha(f)==row['native_sha']
        ws[ep]=np.load(f)
    assert sorted(ws)==list(range(0,through+1,4))
    results=[]
    for uid,v in INDEX.items():
        if v['part']!='validation':continue
        s=Environment(input_jobs(uid));advance(s);encoder=Encoder(s)
        with np.load(d/(uid+'.npz')) as z:
            steps=set(z['steps']);acts=z['acts'].tolist()
        for k,(i,u,q) in enumerate(acts):
            if k in steps:
                obs=encoder.view()
                x,y,g,h,m,p,ii,qq,*_=validate(encoder,obs,feature)
                row=encoder.ids.tolist().index(encoder.loc[i,u])
                ix=np.flatnonzero(ii==row);Q=qq[ix]
                fields=np.array([local_fields(s,i,u,j) for j in Q])
                prev=None;old_p=None;first=None;raw=None
                for ep,w in ws.items():
                    logits=forward(obs,w)[:-1];shifted=logits-logits.max()
                    lp=shifted-np.log(np.exp(shifted).sum())
                    top=lp[ix].argmax()
                    scores=logits[ix].astype(float);p0=np.exp(scores-scores.max());p0/=p0.sum()
                    delta=fields[top,1]-fields[:,1].min()
                    same=[j for j in Q if DEV[j]==DEV[Q[top]]]
                    idle=any(s.tail[j]<=s.t for j in same)
                    mixed=idle and any(s.tail[j]>s.t for j in same)
                    b=s.tail[Q[top]]>s.t
                    if ep==0:first=top
                    if ep==12:raw=top
                    results.append(dict(feature=feature,episode=ep,uid=uid,step=k,job=i,node=u,n=len(Q),
                      chosen=Q[top],busy=int(b),mixed=int(mixed),miss=int(idle and b and fields[top,0]>1e-9),
                      wait=fields[top,0],gap=delta,hit=int(delta<=1e-9),margin=scores.max()-np.sort(scores)[-2],
                      flip=int(prev!=top) if prev is not None else 0,from_initial=int(top!=first),
                      from12=int(raw!=top) if raw is not None else '',tv=.5*np.abs(p0-old_p).sum() if prev is not None else 0.,
                      entropy=-np.sum(p0*np.log(np.maximum(p0,1e-100)))))
                    prev=top;old_p=p0
            act=(i,u,q);s.step(act);encoder.update(act)
            if k not in steps:encoder.times[encoder.loc[i,u],0]=s.release_ready[i,u]
            advance(s)
        assert s.terminal
    table(d/(feature+'.csv'),results)
    train=records(folder/'history.csv')
    vals=records(folder/'validation.csv')
    summary=[]
    for ep in ws:
        rows=[r for r in results if r['episode']==ep]
        assert len(rows)==288
        data=np.array([float(r['J']) for r in vals if int(r['episode'])==ep])
        logs=[r for r in train if ep-4<int(r['episode'])<=ep]
        summary.append(dict(feature=feature,episode=ep,updates=ep*4,J=data.mean(),val_sd=data.std(ddof=1),
            **{k:np.mean([r[k] for r in rows]) for k in 'busy mixed miss wait gap hit flip from_initial tv entropy margin'.split()},
            from12=np.mean([r['from12'] for r in rows]) if ep>=12 else '',
            **{'train_'+k:np.mean([float(r[k]) for r in logs]) if logs else '' for k in 'J KL clip entropy grad'.split()}))
    table(d/(feature+'_summary.csv'),summary)
    print(feature,'anchors',len(results),'end',summary[-1]['J'],flush=True)
if __name__=='__main__':
    if sys.argv[1]=='prepare':anchors()
    else:
        for f in ('old','relative'):readout(f,int(sys.argv[1]))
