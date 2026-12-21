"""One seed per model; every invocation gets a fresh output directory."""
from variants import *
import multiprocessing as mp
import concurrent.futures as futures
def train(out,info):
    code=info['name']
    old=lines(ROOT/'results/training'/TAG/'episodes.jsonl')
    assert len(old)==500 and info['seed']==42 and C['epochs']==4
    net=Variant(code)
    opt=torch.optim.Adam(net.parameters(),lr=C['lr'])
    best=np.inf;selected=None;curve=[];clock=time.perf_counter();replay_error=0
    for ep in range(501):
        step=4*ep
        if step%200==0:
            net.eval()
            records=[roll(Instance('val',k),net)[1] for k in range(5)]
            cost=np.mean([v['cost'] for v in records])
            curve.append([step,cost])
            append(out/'validation.jsonl',dict(step=step,mean=cost,records=records,seed=42,commit=info['commit']))
            ck=out/f'update_{step:04d}.pt'
            torch.save(dict(code=code,commit=info['commit'],seed=42,episode=ep,step=step,model=net.state_dict(),
                    adam=opt.state_dict(),rng=torch.get_rng_state(),config_sha=info['config_sha']),ck)
            if step and cost<best:best=cost;selected=ck
            print(code,step,round(cost,5),round(time.perf_counter()-clock,2),flush=True)
        if ep==500:break
        net.train()
        d=Instance('train',ep)
        assert d.digest==old[ep]['input_sha']
        buf,r=roll(d,net,True)
        stats=optimize(net,opt,buf)
        assert np.isfinite(stats['detail']).all() and stats['updates']==4
        append(out/'episodes.jsonl',dict(episode=ep+1,step=step+4,seed=42,commit=info['commit'],**r,**stats))
        if code=='E0':
            replay_error=max(replay_error,abs(old[ep]['cost']-r['cost']))
            assert old[ep]['actions']==r['actions'] and replay_error<1e-7
    net.load_state_dict(torch.load(selected,weights_only=True,map_location='cpu')['model'])
    net.eval()
    step=int(selected.stem.split('_')[1])
    saved=next(r for r in lines(out/'validation.jsonl') if r['step']==step)
    for k,expected in enumerate(saved['records']):
        replay=roll(Instance('val',k),net)[1]
        assert replay['actions']==expected['actions'] and replay['cost']==expected['cost']
    return dict(code=code,episode=500,step=2000,parameters=sum(p.numel() for p in net.parameters()),
        validation=curve,best=best,selected=selected.name,selected_sha=sha(selected),selected_step=step,
        E0_replay_max_error=replay_error if code=='E0' else None,wall_s=time.perf_counter()-clock)
def worker(code):
    assert code in MODES
    run(code,train)
if __name__=='__main__':
    codes=sys.argv[1:];assert 0<len(codes)==len(set(codes))<=5
    with futures.ProcessPoolExecutor(max_workers=len(codes),mp_context=mp.get_context('spawn')) as pool:
        jobs=[pool.submit(worker,c) for c in codes]
        for j in futures.as_completed(jobs):j.result()
