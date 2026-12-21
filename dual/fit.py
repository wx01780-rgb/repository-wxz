from learn import *
import subprocess,datetime
from concurrent.futures import ProcessPoolExecutor
from workload import generate
PRO=read(HERE/'protocol.json')
def now():return datetime.datetime.now().astimezone().isoformat()
def stage(root):
    root.mkdir(parents=True,exist_ok=True)
    assert sha(next((R/'v41/spec').glob('*.xlsx')))==PRO['params']
    if (R/'.git').exists():
        assert not subprocess.check_output(['git','diff',PRO['frozen'],'--','v41','v31','HGAT-PPO_Reproduction_V3.0'],cwd=R)
        commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True,cwd=R).strip()
    else:commit='source copy'
    dest=root/'inputs';dest.mkdir()
    inputs=[]
    for part in ['train','validation','test']:
        lo,hi=PRO[part]
        for case in ([0] if part!='test' else PRO['scenarios']):
            for idx in range(lo,hi+1):
                uid=f'S{case}_{idx}'
                p=dest/(uid+'.json.gz')
                h=snapshot(p,case,idx)
                inputs.append(dict(uid=uid,part=part,case=case,index=idx,sha=h))
    table(root/'inputs.csv',inputs)
    meta=dict(commit=commit,started=now(),torch=str(torch.__version__),numpy=np.__version__,python=sys.version,
        protocol=sha(HERE/'protocol.json'),fast=sha(Path(os.environ['DUAL_LIB'])),host=os.cpu_count())
    save(root/'fit_meta.json',meta)
def fit(pair):
    root,seed=pair
    inputs=records(root/'inputs.csv')
    def get(x):return load(root/'inputs'/(x['uid']+'.json.gz'),x['sha'])
    out=root/f'train_{seed}';out.mkdir()
    train=[v for v in inputs if v['part']=='train']
    val=[(v,get(v)) for v in inputs if v['part']=='validation']
    net=model(seed);opt=torch.optim.Adam(net.parameters(),lr=PRO['lr'])
    meta=read(root/'fit_meta.json')
    hist=[];curves=[];valraw=[]
    def checkpoint(ep):
        net.eval();p=out/f'ep{ep:02d}.pt'
        torch.save(dict(model=net.state_dict(),adam=opt.state_dict(),rng=torch.get_rng_state(),episode=ep,seed=seed,meta=meta),p)
        fw=out/f'ep{ep:02d}.npy';np.save(fw,weights(net))
        scores=[]
        for v,jobs in val:
            sim,_,_=trajectory(net,jobs,False)
            jj=sim.results()
            J=math.fsum(x['J'] for x in jj)/len(jj)
            assert abs(J*len(jj)+math.fsum(sim.inc))<1e-5
            valraw.append(dict(episode=ep,seed=seed,uid=v['uid'],input_sha=v['sha'],J=J,T=np.mean([x['T'] for x in jj]),late=np.mean([x['late'] for x in jj])))
            scores.append(J)
        curves.append(dict(episode=ep,seed=seed,J=float(np.mean(scores)),model=p.name,sha=sha(p),native=fw.name,native_sha=sha(fw)))
        table(out/'validation.csv',valraw);table(out/'curve.csv',curves)
        print('val',seed,ep,round(curves[-1]['J'],6),now(),flush=True)
    checkpoint(0)
    for ep,v in enumerate(train,1):
        t=time.time()
        net.train()
        s,o,vec=trajectory(net,get(v),True)
        jj=s.results();J=math.fsum(x['J'] for x in jj)/len(jj)
        assert abs(J*len(jj)+math.fsum(s.inc))<1e-5
        actors=time.time()-t
        updates=update(net,opt,o,vec)
        del o
        count=len(s.tasks)
        trace=out/f'roll_{ep:02d}.npz'
        np.savez_compressed(trace,assignments=np.asarray(s.tasks),indices=vec[0].numpy(),lp=vec[1].numpy(),values=vec[2].numpy(),rewards=vec[3].numpy())
        for k,row in enumerate(updates):
            hist.append(dict(seed=seed,episode=ep,uid=v['uid'],input_sha=v['sha'],tasks=count,J=J,epoch=k+1,**row,roll_s=actors,total_s=time.time()-t))
        table(out/'history.csv',hist)
        print('train',seed,ep,count,round(J,5),round(time.time()-t,2),flush=True)
        if ep in PRO['checkpoints']:checkpoint(ep)
    best=min(curves[1:],key=lambda r:(r['J'],r['episode']))
    ck=torch.load(out/best['model'],map_location='cpu',weights_only=True)
    net.load_state_dict(ck['model'],strict=True)
    assert np.array_equal(weights(net),np.load(out/best['native']))
    save(out/'selected.json',best)
    return best
if __name__=='__main__':
    root=Path(sys.argv[1])
    if len(sys.argv)==2:stage(root)
    seeds=PRO['seeds'] if len(sys.argv)==2 else list(map(int,sys.argv[2:]))
    with ProcessPoolExecutor(max_workers=len(seeds)) as pool:
        selected=list(pool.map(fit,[(root,s) for s in seeds]))
    table(root/'selected.csv',selected)
    print('selected',selected,flush=True)
