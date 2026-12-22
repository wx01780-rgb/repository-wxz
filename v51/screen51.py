"""Out-of-window descriptive frequency tables. No policy fitting or new rollouts."""
from statistics51 import np,LOAD,P,CUT,EPS,groupby,state_cell,action_cell,val,gain,avg,values
def fold(uid):return (int(uid[-4:])-4000)%6
def estimate(rows,source):
    # Outer fold is shared across all branches and all loads at a given window number.
    result={}
    for k in range(6):
        sample=[r for r in rows if fold(r['uid'])!=k]
        for l,part in groupby(sample,lambda r:r['load']).items():
            mass=sum(r['w'] for r in part);prior=sum(r['w']*r['y'] for r in part)/mass
            strength=10*mass/len(part)
            hist={}
            for key,subset in groupby(part,lambda r:r['cell']).items():
                hist[key]=((sum(r['w']*r['y'] for r in subset)+strength*prior)/(sum(r['w'] for r in subset)+strength),len(subset))
            for r in rows:
                if r['load']!=l or fold(r['uid'])!=k:continue
                p,n=hist.get(r['cell'],(prior,0))
                result[r['id']]=dict(source=source,id=r['id'],sid=r['sid'],uid=r['uid'],load=l,fold=k,
                    cell='/'.join(map(str,r['cell'])),support=n,load_prior=prior,score=p,label=int(r['y']),weight=r['w'])
    assert len(rows)==len(result)
    return [result[r['id']] for r in rows]
def auc(y,p,w):
    ix=np.argsort(p,kind='stable');pos=(y*w).sum();neg=((1-y)*w).sum()
    if not pos or not neg:return ''
    credit=0.;prev=0.
    for group in np.split(ix,np.flatnonzero(np.diff(p[ix]))+1):
        a=(w[group]*y[group]).sum();b=(w[group]*(1-y[group])).sum()
        credit+=a*(prev+.5*b);prev+=b
    return credit/(pos*neg)
def screen(scope,states,opp,br,boot):
    ss={s['sid']:s for s in states};oo={r['sid']:r for r in opp if r['group']=='ALL'}
    task=[];act=[]
    for s in states:
        sid=s['sid']
        task.append(dict(id=sid,sid=sid,load=s['load'],uid=s['uid'],w=val(s,'weight'),y=oo[sid]['material'],cell=state_cell(s)))
    for r in br:
        sid=r['sid']
        act.append(dict(id=r['bid'],sid=sid,load=r['load'],uid=r['uid'],w=val(r,'weight'),y=int(gain(r)>CUT),cell=action_cell(r,ss[sid])))
    pa=estimate(task,'state');pb=estimate(act,'action')
    metrics=[];ci=[];proxy=[];scores={r['id']:r['score'] for r in pb}
    for sid,rows in groupby(br,lambda r:r['sid']).items():
        # Exact score ties are averaged, not resolved using realized gains.
        mx=max(scores[r['bid']] for r in rows)
        top=[r for r in rows if scores[r['bid']]==mx]
        gs=[gain(r) for r in top];allg=[gain(r) for r in rows]
        proxy.append(dict(scope=scope,sid=sid,uid=rows[0]['uid'],load=rows[0]['load'],ties=len(top),searched=len(rows),
            weight=val(rows[0],'weight'),top=avg(gs),uniform=avg(allg),difference=avg(gs)-avg(allg),
            top_hit=avg([x>CUT for x in gs]),top_harm=avg([x< -CUT for x in gs]),
            uniform_hit=avg([x>CUT for x in allg]),uniform_harm=avg([x< -CUT for x in allg]),oracle=oo[sid]['best']))
    for load in ['ALL',*LOAD]:
        fil=lambda rr:[x for x in rr if load=='ALL' or x['load']==load]
        if not fil(pa):continue
        for source,pred in [('state',pa),('action',pb)]:
            rows=fil(pred)
            y=values(rows,'label');p=values(rows,'score');b=values(rows,'load_prior');n=values(rows,'support')
            for weighting in ['raw','ipw']:
                w=values(rows,'weight') if weighting=='ipw' else np.ones(len(rows))
                mean=lambda x:w@x/w.sum()
                meta=dict(scope=scope,source=source,load=load,weighting=weighting)
                diff=(y-b)**2-(y-p)**2
                metrics.append(dict(**meta,n=len(rows),windows=len(set(r['uid'] for r in rows)),rate=mean(y),auc=auc(y,p,w),
                  prior_auc=auc(y,b,w),brier=mean((y-p)**2),prior_brier=mean((y-b)**2),brier_gain=mean(diff),unseen=mean(n==0)))
                est,lo,hi,N=boot.ratio([z['uid'] for z in rows],w*diff,w)
                ci.append(dict(**meta,metric='brier_gain',estimate=est,low=lo,high=hi,valid=N))
        rows=fil(proxy)
        for weighting in ['raw','ipw']:
            w=values(rows,'weight') if weighting=='ipw' else np.ones(len(rows))
            for key in ['top','uniform','difference','top_hit','top_harm','uniform_hit','uniform_harm','oracle']:
                est,lo,hi,N=boot.ratio([z['uid'] for z in rows],w*values(rows,key),w)
                ci.append(dict(scope=scope,source='ranking',load=load,weighting=weighting,metric=key,estimate=est,low=lo,high=hi,valid=N))
    return dict(screen=metrics,screen_intervals=ci,ranking=proxy,scores=[dict(scope=scope,**r) for r in pa+pb])
