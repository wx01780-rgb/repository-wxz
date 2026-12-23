"""Nested, window-isolated prediction. Model choice, scaling and gate selection never use the outer test labels."""
from core import *
from concurrent.futures import ProcessPoolExecutor,as_completed
import warnings,platform,scipy,sklearn,threadpoolctl,joblib
from sklearn.linear_model import Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.neural_network import MLPRegressor
from sklearn.preprocessing import StandardScaler

def load_set(d,p):
    f=rows(d/'features.csv');labels=rows(d/'labels.csv')
    spec=read(E0/'schema.json')
    names=[n for group in p['columns'].values() for n in group]
    assert len(names)==len(set(names))==13 and set(names)<=set(spec['columns']) and not set(names)&set(spec['deny'])
    assert list(f[0])==['uid','sid','bid','aid']+spec['columns']
    info=[];xx=[];y=[];w=[]
    fold=folds();sizes=Counter(t['sid'] for t in f)
    for a,b in zip(f,labels,strict=True):
        assert all(a[k]==b[k] for k in ['uid','sid','bid','aid'])
        u=a['uid']
        if u not in fold:continue
        info.append((u,a['sid'],a['bid'],tuple(map(int,a['aid'].split('-'))),fold[u]))
        xx.append([float(a[k]) for k in names]);y.append(float(b['deltaJ']));w.append(1/sizes[a['sid']])
    assert len(xx)==9531 and abs(sum(w)-840)<1e-8 and np.isfinite(xx).all() and np.isfinite(y).all()
    return names,info,np.array(xx),np.array(y),np.array(w)
def make(model,spec,i,seed):
    cfg=dict(spec[model])
    if model=='Ridge':
        cfg['alpha']=cfg['alpha'][i]
        return Ridge(**cfg)
    if model=='GBDT':
        del cfg['estimator'];cfg['max_leaf_nodes']=cfg['max_leaf_nodes'][i]
        return HistGradientBoostingRegressor(**cfg,random_state=seed)
    cfg['hidden_layer_sizes']=tuple(cfg['hidden_layer_sizes'][i])
    return MLPRegressor(**cfg,random_state=seed)
def train(net,x,y,w):
    w=w/np.mean(w)
    sx=StandardScaler().fit(x,sample_weight=w)
    sy=StandardScaler().fit(y[:,None],sample_weight=w)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter('always')
        net.fit(sx.transform(x),sy.transform(y[:,None]).ravel(),sample_weight=w)
    return (sx,sy,net),' | '.join(str(t.message) for t in caught)
def predict(fit,x):
    sx,sy,net=fit
    return sy.inverse_transform(net.predict(sx.transform(x))[:,None]).ravel()
def weights(fit,model,path):
    """Portable arrays, no pickled objects. Numeric histogram thresholds only."""
    sx,sy,net=fit
    obj=dict(xmean=sx.mean_,xscale=sx.scale_,ymean=sy.mean_,yscale=sy.scale_)
    if model=='Ridge':obj.update(coef=net.coef_,intercept=net.intercept_)
    if model=='MLP':
        for j,(a,b) in enumerate(zip(net.coefs_,net.intercepts_)):obj['w'+str(j)]=a;obj['b'+str(j)]=b
    if model=='GBDT':
        obj['bias']=net._baseline_prediction.ravel()
        for j,trees in enumerate(net._predictors):
            nodes=trees[0].nodes
            obj['tree'+str(j)]=np.column_stack([nodes[k] for k in ('is_leaf','feature_idx','num_threshold','left','right','value')])
    np.savez_compressed(path,**obj)
def forward(path,model,x):
    with np.load(path,allow_pickle=False) as a:
        x=(x-a['xmean'])/a['xscale']
        if model=='Ridge':z=x@a['coef']+a['intercept']
        if model=='MLP':
            j=0
            while 'w'+str(j) in a:
                x=x@a['w'+str(j)]+a['b'+str(j)]
                j+=1
                if 'w'+str(j) in a:x=np.maximum(x,0.)
            z=x.ravel()
        if model=='GBDT':
            z=np.full(len(x),a['bias'][0])
            for key in a.files:
                if not key.startswith('tree'):continue
                tree=a[key];idx=np.zeros(len(x),dtype=int)
                for _ in range(len(tree)):
                    live=np.flatnonzero(tree[idx,0]==0)
                    if not len(live):break
                    f=tree[idx[live]]
                    idx[live]=np.where(x[live,f[:,1].astype(int)]<=f[:,2],f[:,3],f[:,4]).astype(int)
                assert np.all(tree[idx,0]==1)
                z+=tree[idx,5]
        return z*a['yscale'][0]+a['ymean'][0]
def top(scores,truth,meta):
    states=defaultdict(list)
    for i,z in enumerate(meta):states[z[1]].append(i)
    ix=[min(v,key=lambda i:(scores[i],meta[i][3])) for v in states.values()]
    return -scores[ix],-truth[ix]
def fit_one(job):
    m,g,k=job;names,info,xx,y,w=DATA;p=SPEC
    cols=[c for b in p['groups'][g] for c in p['columns'][b]]
    x=xx[:,[names.index(c) for c in cols]]
    part=np.array([v[-1] for v in info]);test=part==k;valid=part==(k+1)%6;trainset=~(test|valid)
    seed=42+k
    train_log=[];epochs=[];grid=[];ans=[];selected={}
    def fit(i,stage,mask):
        started=time.perf_counter()
        fit,msg=train(make(m,p,i,seed),x[mask],y[mask],w[mask])
        net=fit[2]
        row=dict(model=m,group=g,fold=k,phase=stage,config=i,seed=seed,n_fit=int(sum(mask)),
           windows_fit=len({info[t][0] for t in np.flatnonzero(mask)}),iterations=getattr(net,'n_iter_',None) or 1,
           train_s=time.perf_counter()-started,warnings=msg,validation_top1='',validation_mae='',selected='',gate='',test_n='',
           prediction_us='',weight_file='',weight_sha='',max_reload_error='')
        train_log.append(row)
        if m=='MLP':
            for t,loss in enumerate(net.loss_curve_,1):
                epochs.append(dict(group=g,fold=k,phase=stage,config=i,epoch=t,loss=loss))
        return fit
    trials=[]
    for i in range(p['trials']):
        f=fit(i,'inner',trainset);pred=predict(f,x[valid])
        pr,gain=top(pred,y[valid],[info[t] for t in np.flatnonzero(valid)])
        assert len(pr)==140
        mae=np.average(abs(pred-y[valid]),weights=w[valid])
        train_log[-1].update(validation_top1=gain.mean(),validation_mae=mae)
        trials.append(((-gain.mean(),mae,i),pr,gain))
    (_,_,i),pr,gain=min(trials,key=lambda t:t[0])
    for a in train_log:a['selected']=int(a['config']==i)
    for val in p['thresholds']:
        tau=math.inf if val=='always_EDF' else val
        grid.append(dict(model=m,group=g,fold=k,config=i,threshold=val,improvement=np.where(pr>tau,gain,0.).mean(),
                        switches=int(sum(pr>tau)),chosen=0))
    choice=max(range(len(grid)),key=lambda j:(grid[j]['improvement'],j))
    grid[choice]['chosen']=1;gate=grid[choice]['threshold']
    f=fit(i,'refit',~test);xt=x[test];pred=predict(f,xt)
    assert np.isfinite(pred).all()
    elapsed=[]
    for _ in range(p['latency_passes']):
        t=time.perf_counter_ns();again=predict(f,xt);elapsed.append(time.perf_counter_ns()-t)
        assert np.array_equal(pred,again)
    cost=float(np.median(elapsed)/1000/len(xt))
    file=MD/f'{m}_{g}_{k}.npz'
    weights(f,m,file)
    err=float(np.max(abs(pred-forward(file,m,xt))))
    assert err<1e-8
    train_log[-1].update(selected=1,gate=gate,test_n=len(xt),prediction_us=cost,weight_file=file.name,
                          weight_sha=sha(file),max_reload_error=err)
    for j,dj in zip(np.flatnonzero(test),pred,strict=True):
        uid,sid,bid,_,fold=info[j]
        ans.append(dict(model=m,group=g,fold=fold,uid=uid,sid=sid,bid=bid,pred_delta=dj,gate=gate))
    return train_log,epochs,grid,ans
def start(d,md,st):
    global SPEC,DATA,MD
    SPEC=st;DATA=load_set(d,st);MD=md
def main(d,out,md):
    p=validate(d);md.mkdir(exist_ok=False,parents=True);out.mkdir(exist_ok=False,parents=True)
    version=dict(python=platform.python_version(),**{a.__name__:a.__version__ for a in (np,scipy,sklearn,joblib,threadpoolctl)})
    assert version==p['versions'],version
    log('START',version,sha(HERE/'protocol.json'))
    tasks=[(m,g,k) for m in p['order'] for g in p['groups'] for k in range(6)]
    record={}
    with ProcessPoolExecutor(6,initializer=start,initargs=(d,md,p)) as pool:
        jobs={pool.submit(fit_one,job):job for job in tasks}
        for future in as_completed(jobs):
            j=jobs[future];rec=future.result();record[j]=rec
            log(*j,'inner 2, refit 1, config',rec[0][-1]['config'],'threshold',rec[0][-1]['gate'],'test',len(rec[3]))
    for i,file in enumerate(['fit_log','mlp_loss','inner_gates','oof']):
        data=[row for j in tasks for row in record[j][i]]
        assert len(data)==[216,5760,576,114372][i]
        table(out/(file+'.csv'),data)
    splits=[]
    for k in range(6):
        for u in U:
            f=folds().get(u,-1)
            role='excluded' if f==-1 else 'outer_test' if f==k else 'inner_valid' if f==(k+1)%6 else 'inner_train'
            splits.append(dict(outer=k,uid=u,role=role,refit=int(role in ('inner_train','inner_valid'))))
    table(out/'splits.csv',splits)
    save(out/'run.json',dict(dependencies=version,protocol_sha=sha(HERE/'protocol.json'),lock=p['data_lock'],
        fits=216,outer=72,models=12,workers=6,env={k:os.getenv(k) for k in ['PYTHONHASHSEED','OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS']}))
    log('PASS validation grid 144, refits 72, portable prediction checks 72')
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
