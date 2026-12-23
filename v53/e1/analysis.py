"""Outer predictions only. Unit of resampling = one whole window, stratified by load."""
from core import *
from scipy.stats import rankdata
from sklearn.metrics import roc_auc_score
def avg(x):return math.fsum(x)/len(x)
def rho(a,b):
    if len(a)<2 or len(set(a))<2 or len(set(b))<2:return ''
    return float(np.corrcoef(rankdata(a),rankdata(b))[0,1])
def subset(u,group):return group=='ALL' or group==u[:2] or (group=='S23' and u[:2] in ['S2','S3'])
def mean(records,k):return avg([a[k] for a in records])
def bootstrap(u,p):
    # Produce a matching window-count matrix once for all paired contrasts.
    rng=np.random.default_rng(p['bootstrap']['seed']);B=p['bootstrap']['B']
    blocks=[]
    for s in sorted({x[:2] for x in u}):
        n=sum(x[:2]==s for x in u)
        draw=rng.integers(0,n,(B,n));weights=np.zeros((B,n))
        np.add.at(weights,(np.arange(B)[:,None],draw),1.)
        blocks.append(weights)
    w=np.hstack(blocks)/len(u)
    assert u==sorted(u) and np.allclose(w.sum(axis=1),1.)
    return w
def action_decisions(d,fit,res,p):
    states={t['sid']:t for t in rows(d/'states.csv') if t['uid'] in folds()}
    label={t['bid']:t for t in rows(d/'labels.csv') if t['uid'] in folds()}
    cand=grouped(label.values(),'sid');assert len(cand)==840
    actual={bid:-float(z['deltaJ']) for bid,z in label.items()}
    ids={bid:tuple(map(int,z['aid'].split('-'))) for bid,z in label.items()}
    latency={(t['model'],t['group'],int(t['fold'])):float(t['prediction_us']) for t in rows(fit/'fit_log.csv') if t['phase']=='refit'}
    preds=defaultdict(dict)
    for v in rows(fit/'oof.csv'):
        m,g,bid=v['model'],v['group'],v['bid']
        assert v['uid']==label[bid]['uid'] and v['sid']==label[bid]['sid'] and int(v['fold'])==folds()[v['uid']]
        assert bid not in preds[m,g]
        preds[m,g][bid]=(-float(v['pred_delta']),v['gate'])
    assert all(set(h)==set(label) for h in preds.values()) and len(preds)==12
    eps=p['direction_eps'];rng=np.random.default_rng(42)
    ranks=[];choices=[];pred_data=defaultdict(list)
    for sid in sorted(cand):
        st=states[sid];u=st['uid'];k=folds()[u];bs=sorted([t['bid'] for t in cand[sid]],key=ids.get)
        gains=[actual[b] for b in bs];n=int(label[bs[0]]['jobs']);ceil=max(0.,max(gains))
        best=bs[np.argmax(gains)] if ceil>0 else ''
        common=dict(uid=u,sid=sid,load=u[:2],fold=k,ncand=len(bs),jobs=n,base=st['base'],event_weight=float(st['event_weight']))
        def pick(m,g,rule,bid='',score='',gate='',expected=False):
            y=avg(gains) if expected else actual[bid] if bid else 0.
            imp=avg([v>eps for v in gains]) if expected else int(y>eps)
            harm=avg([v< -eps for v in gains]) if expected else int(y< -eps)
            choices.append(dict(**common,model=m,group=g,policy=rule,bid=bid,action='uniform_mean' if expected else label[bid]['aid'] if bid else st['base'],
                predict_gain=score,gate=gate,gain=y,per_job=y/n,improve=imp,harm=harm,regret=ceil-y,swap=int(bool(bid) or expected),bound=ceil))
        pick('reference','G0','EDF')
        pick('reference','G0','random',bs[rng.integers(len(bs))])
        pick('reference','G0','uniform_expectation',expected=True)
        pick('reference','G0','oracle',best)
        for (m,g),h in preds.items():
            v=[h[b][0] for b in bs];gates={h[b][1] for b in bs};assert len(gates)==1
            gate=next(iter(gates));tau=math.inf if gate=='always_EDF' else float(gate)
            order=sorted(bs,key=lambda b:(-h[b][0],ids[b]))
            win=order[0];score=h[win][0]
            pick(m,g,'forced',win,score);pick(m,g,'gated',win if score>tau else '',score,gate)
            for pos,b in enumerate(order,1):
                ranks.append(dict(model=m,group=g,uid=u,sid=sid,fold=k,bid=b,action=label[b]['aid'],
                     rank=pos,pred_gain=h[b][0],gain=actual[b],gain_per_job=actual[b]/n,truth_rank=1+sum(y>actual[b] for y in gains)))
            e=np.asarray(gains)-v
            pred_data[m,g].append(dict(**common,mae=np.abs(e).mean(),mse=(e**2).mean(),mae_job=np.abs(e).mean()/n,
                      mse_job=(e**2).mean()/n**2,spearman=rho(gains,v),positive=sum(y>eps for y in gains),pred=v,true=gains,
                      prediction_us=latency[m,g,k]))
    assert len(ranks)==114372 and len(choices)==23520
    table(res/'ranking.csv',ranks);table(res/'choices.csv',choices)
    srows=[dict(model=m,group=g,**{a:b for a,b in r.items() if a not in ['true','pred']}) for (m,g),z in pred_data.items() for r in z]
    table(res/'state_errors.csv',srows)
    return choices,pred_data
def summarize(out):
    d=out/'data';fit=out/'fit';res=out/'analysis';res.mkdir(exist_ok=True)
    p=validate(d);assert sha(HERE/'protocol.json')==read(fit/'run.json')['protocol_sha']
    choices,pred=action_decisions(d,fit,res,p)
    metrics=[];decision=[];win=[];contrasts=[];effects=[]
    mcols=['gain','per_job','improve','harm','regret','swap','ipw_gain']
    by=defaultdict(list)
    for a in choices:by[a['model'],a['group'],a['policy'],a['uid']].append(a)
    groups=defaultdict(dict)
    for (m,g,rule,u),rs in by.items():
        assert len(rs)==10
        ws=dict(model=m,group=g,policy=rule,uid=u,load=u[:2],fold=folds()[u])
        ws.update({z:mean(rs,z) for z in mcols[:-1]})
        ws['ipw_gain']=np.average([a['gain'] for a in rs],weights=[a['event_weight'] for a in rs])
        win.append(ws);groups[m,g,rule][u]=ws
    table(res/'window_actions.csv',win)
    for agg in p['aggregate']:
        us=sorted(u for u in folds() if subset(u,agg));w=bootstrap(us,p)
        def summary(v):
            b=w@np.asarray(v);lo,hi=np.quantile(b,[.025,.975])
            return (avg(v),float(lo),float(hi))
        for (m,g),rs in pred.items():
            q=[t for t in rs if subset(t['uid'],agg)]
            truth=np.array([x for z in q for x in z['true']]);est=np.array([x for z in q for x in z['pred']])
            weights=np.array([1/z['ncand'] for z in q for x in z['pred']]);lab=truth>p['direction_eps']
            valid=[r['spearman'] for r in q if r['spearman']!='']
            row=dict(scope=agg,model=m,group=g,windows=len(us),states=len(q),candidates=len(truth),positives=int(sum(lab)),
               MAE=mean(q,'mae'),RMSE=math.sqrt(mean(q,'mse')),MAE_job=mean(q,'mae_job'),RMSE_job=math.sqrt(mean(q,'mse_job')),
               AUC=roc_auc_score(lab,est,sample_weight=weights) if len(set(lab))==2 else '',
               Spearman=avg(valid) if valid else '',spearman_states=len(valid),pred_us=mean(q,'prediction_us'))
            metrics.append(row)
        def series(m,g,rule,z):
            return np.array([groups[m,g,rule][u][z] for u in us])
        for m,g,rule in groups:
            r=dict(scope=agg,model=m,group=g,policy=rule,windows=len(us),states=len(us)*10)
            for z in mcols:r[z],r[z+'_lo'],r[z+'_hi']=summary(series(m,g,rule,z))
            decision.append(r)
        for m in p['order']:
            v={g:next(t['MAE'] for t in metrics if t['model']==m and t['group']==g and t['scope']==agg) for g in p['groups']}
            for rule in ['forced','gated']:
                for name,cs in zip(p['comparisons'],[[0,-1,1,0],[0,-1,0,1],[0,0,-1,0,1],[0,-1,0,0,1],[0,0,0,-1,1],[0,1,-1,-1,1]],strict=True):
                    r=dict(scope=agg,model=m,policy=rule,contrast=name)
                    for z in ['gain','per_job','ipw_gain','harm','regret','improve']:
                        diff=sum(c*series(m,'G'+str(i),rule,z) for i,c in enumerate(cs) if c)
                        r[z],r[z+'_lo'],r[z+'_hi']=summary(diff)
                        if z=='gain':
                            r.update(win=int(sum(diff>1e-8)),tie=int(sum(abs(diff)<=1e-8)),loss=int(sum(diff< -1e-8)))
                    contrasts.append(r)
            for name in p['comparisons'][:-1]:
                g,h=name.split('-')
                r=grouped(pred[m,g],'uid');s=grouped(pred[m,h],'uid')
                a=np.array([mean(r[u],'mae') for u in us]);b=np.array([mean(s[u],'mae') for u in us])
                boot=1-(w@a)/(w@b);lo,hi=np.quantile(boot,[.025,.975])
                effects.append(dict(scope=agg,model=m,contrast=name,mae_drop=1-v[g]/v[h],lo=lo,hi=hi))
    for name,rs in [('metrics',metrics),('decision',decision),('paired',contrasts),('mae_changes',effects)]:
        table(res/(name+'.csv'),rs)
    def result(a,k,v,scope='S23'):
        return next(t for t in a if t['scope']==scope and t['model']=='GBDT' and t.get('policy','forced')=='forced' and t[k]==v)
    def con(v,scope='S23'):return result(contrasts,'contrast',v,scope)
    def dec(g,scope='S23'):return result(decision,'group',g,scope)
    def pos(v):return con(v)['gain_lo']>0 and all(con(v,s)['gain']>0 for s in ('S2','S3'))
    criteria=dict(H1=pos('G2-G1'),H2=pos('G3-G1') and pos('G4-G2'),
        joint_gain=dec('G4')['gain_lo']>0 and con('G4-G1')['gain_lo']>0,
        joint_MAE=result(effects,'contrast','G4-G1')['mae_drop']>=p['mae_drop'],
        AUC=all(result(metrics,'group','G4',s)['AUC']>=p['auc_min'] for s in ['S2','S3']),
        low_load=all(min(dec('G4',s)['per_job_lo'],con('G4-G1',s)['per_job_lo'])>=-p['low_tolerance'] for s in ['S0','S1']))
    criteria={k:bool(v) for k,v in criteria.items()}
    save(res/'verdict.json',dict(primary=p['primary'],criteria=criteria,science=all(criteria.values())))
    print('PASS 12 x 9531 OOF, 840 states, bootstrap',p['bootstrap']['B'],criteria)
if __name__=='__main__':summarize(Path(sys.argv[1]))
