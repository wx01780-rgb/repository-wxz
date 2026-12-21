"""Two on-policy trajectories, each trained for four passes of twelve original S0 windows."""
from study import *
from concurrent.futures import ProcessPoolExecutor

def run(variant):
    import torch
    from learn import trajectory,update
    setup(variant);cfg=read(OUT/'study.json')
    assert cfg['seed']==42 and cfg['tests']==72 and sha(OUT/'inputs.csv')==cfg['inputs']
    assert read(OUT/'qa'/f'{variant}_paired.json')['four_updates_weight_rms']<1e-5
    schedule=cfg['schedule']
    assert schedule==list(range(2000,2012))*4
    folder=OUT/'train'/variant;folder.mkdir(exist_ok=True,parents=True)
    curve=[];hist=[];raw=[]
    net=model(42);opt=torch.optim.Adam(net.parameters(),lr=.0002)
    val=[(k,input_jobs(k)) for k in INDEX if INDEX[k]['part']=='validation']
    assert len(val)==6
    startup=dict(started=now(),seed=42,feature=variant,torch=str(torch.__version__),python=sys.version,numpy=np.__version__,
        commit=revision(),protocol=sha(OUT/'study.json'))
    def checkpoint(ep):
        net.eval()
        path=folder/f'ep{ep:02}.pt';native=path.with_suffix('.npy')
        torch.save(dict(model=net.state_dict(),adam=opt.state_dict(),rng=torch.get_rng_state(),episode=ep,
            seed=42,feature=variant,meta=startup),path)
        w=weights(net);np.save(native,w)
        valid=[]
        for uid,js in val:
            sim,_,_=trajectory(net,js,False)
            metrics=cost(sim)
            valid.append(metrics['J'])
            raw.append(dict(feature=variant,episode=ep,uid=uid,sha=INDEX[uid]['sha'],**metrics))
        J=float(np.mean(valid))
        if ep==0 or (variant=='old' and ep<=12):
            assert np.array_equal(w,np.load(OUT/'legacy'/native.name)),(variant,ep,'legacy weights diverged')
        if variant=='old' and ep<=12:
            assert abs(J-cfg_legacy[ep])<1e-10
        curve.append(dict(feature=variant,seed=42,episode=ep,updates=ep*4,J=J,model=path.name,sha=sha(path),
            native=native.name,native_sha=sha(native)))
        table(folder/'validation.csv',raw);table(folder/'curve.csv',curve)
        print(variant,'validation',ep,round(J,7),now(),flush=True)
        if ep in [12,48]:
            pick=min(curve[1:],key=lambda r:(r['J'],r['episode']))
            save(folder/f'budget{ep}.json',dict(primary=curve[-1],best=pick))
    cfg_legacy={int(v['episode']):float(v['J']) for v in records(OUT/'legacy/curve.csv')}
    past=records(OUT/'legacy/history.csv')
    start=0
    if (folder/'curve.csv').exists():
        curve=records(folder/'curve.csv');raw=records(folder/'validation.csv')
        for r in curve:
            for k in ['episode','updates','seed']:r[k]=int(r[k])
            r['J']=float(r['J'])
        start=curve[-1]['episode']
        raw=[r for r in raw if int(r['episode'])<=start]
        assert len(raw)==len(curve)*6
        hist=[r for r in records(folder/'history.csv') if int(r['episode'])<=start] if start else []
        assert len(hist)==start*4
        p=folder/curve[-1]['model']
        assert sha(p)==curve[-1]['sha']
        ck=torch.load(p,map_location='cpu',weights_only=True)
        assert ck['meta']['protocol']==startup['protocol'] and ck['feature']==variant
        net.load_state_dict(ck['model']);opt.load_state_dict(ck['adam']);torch.set_rng_state(ck['rng'])
        startup=ck['meta']
        print('restored',variant,start,flush=True)
    else:
        save(folder/'started.json',startup)
        checkpoint(0)
    for ep in range(start+1,49):
        uid=f'S0_{schedule[ep-1]}'
        begin=time.perf_counter();net.train()
        s,obs,vec=trajectory(net,input_jobs(uid),True)
        metrics=cost(s)
        roll=time.perf_counter()-begin
        stats=update(net,opt,obs,vec);del obs
        assert len(stats)==4
        trace=folder/f'roll_{ep:02}.npz'
        np.savez_compressed(trace,assignments=np.asarray(s.tasks),indices=vec[0].numpy(),lp=vec[1].numpy(),
             values=vec[2].numpy(),rewards=vec[3].numpy())
        h=sha(trace)
        for step,log in enumerate(stats,1):
            if variant=='old' and ep<=12:
                base=past[(ep-1)*4+step-1]
                assert abs(float(base['J'])-metrics['J'])<1e-10 and all(abs(float(base[k])-v)<1e-8 for k,v in log.items()),ep
            hist.append(dict(feature=variant,seed=42,episode=ep,uid=uid,input_sha=INDEX[uid]['sha'],epoch=step,
                 **metrics,**log,trace=h,roll_s=roll,total_s=time.perf_counter()-begin))
        table(folder/'history.csv',hist)
        print(variant,'episode',ep,round(metrics['J'],5),round(hist[-1]['total_s'],2),now(),flush=True)
        if ep%4==0:checkpoint(ep)
    assert len(curve)==13 and len(hist)==192
    save(folder/'complete.json',dict(**startup,completed=now(),actions=sum(int(r['nodes']) for r in hist[::4]),updates=len(hist)))
if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=2) as pool:list(pool.map(run,['old','relative']))
    print('Training complete')
