from io40 import *
from agent import *
from audit import replay
from concurrent.futures import ProcessPoolExecutor

def fit(out,meta):
    arm=meta['name']
    net=Policy(arm)
    opt=torch.optim.Adam(net.parameters(),lr=P['lr'])
    first,count=P['split']['train']
    startval,n=P['split']['val']
    data=[make('S0',i) for i in range(startval,startval+n)]
    table=[];curves=[];training=[];raw={}
    def validate(ep):
        net.eval()
        scores=[]
        for k,d in enumerate(data):
            r,_=play(d,arm,net)
            err=replay(d,r)
            scores.append(r['J'])
            put(out/'validation.jsonl',dict(episode=ep,index=startval+k,seed=42,commit=meta['commit'],error=err,**r))
            table.append(dict(episode=ep,index=startval+k,**{k:r[k] for k in ('input_sha','J','E','T','late','weighted_late')}))
            raw[ep,k]=r
        path=out/f'ep{ep:03d}.pt'
        torch.save(dict(model=net.state_dict(),adam=opt.state_dict(),rng=torch.get_rng_state(),arm=arm,seed=42,
                     commit=meta['commit'],episode=ep,protocol=meta['protocol']),path)
        curves.append(dict(arm=arm,episode=ep,mean_J=float(np.mean(scores)),sha=sha(path),filename=path.name))
        print(arm,ep,'validation J',round(curves[-1]['mean_J'],6),flush=True)
    assert count==P['episodes']
    validate(0)
    for ep in range(1,count+1):
        index=first+ep-1
        net.train()
        d=make('S0',index)
        r,buf=play(d,arm,net,train=True)
        err=replay(d,r)
        m=update(net,opt,buf)
        put(out/'episodes.jsonl',dict(episode=ep,index=index,commit=meta['commit'],seed=42,error=err,ppo=m,**r))
        training.append(dict(episode=ep,index=index,**{k:r[k] for k in ('input_sha','J','E','T','late','reward','tasks')},
                             **{k:float(np.mean([x[k] for x in m])) for k in m[0]}))
        if ep in P['validate_at']:validate(ep)
    csvout(out/'training.csv',training)
    csvout(out/'validation.csv',table)
    csvout(out/'curve.csv',curves)
    best=min(curves[1:],key=lambda r:(r['mean_J'],r['episode']))
    chk=torch.load(out/best['filename'],weights_only=True,map_location='cpu')
    net.load_state_dict(chk['model'],strict=True)
    net.eval()
    for k,d in enumerate(data):
        r,_=play(d,arm,net)
        assert r['actions']==raw[best['episode'],k]['actions']
        replay(d,r)
    return dict(selected=best,initial_J=curves[0]['mean_J'],train=count,validation=n,epochs=P['epochs'],reload_verified=True)

def run_arm(arm):
    assert arm in P['arms']
    start(arm,fit)

if __name__=='__main__':
    arms=sys.argv[1:] or P['arms']
    with ProcessPoolExecutor(max_workers=len(arms)) as pool:
        list(pool.map(run_arm,arms))
