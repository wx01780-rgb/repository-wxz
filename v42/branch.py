"""D5: compare recorded E2 with ONE forced assignment; after that use the exact frozen policy."""
from base import *
from test_dual import select,memory_audit
def baseline_path(r):
    js,z=fetch(r)
    row=read(SRC/f"train_{r['seed']}/selected.json")
    assert row['sha']==r['model']
    model_file=SRC/f"train_{r['seed']}"/row['native']
    assert sha(model_file)==row['native_sha']
    w=np.load(model_file)
    acts=z['assign'].tolist()
    seed=int(r['seed']);idx=int(r['index'])
    rng=np.random.default_rng(np.random.SeedSequence([42,seed,idx,5]))
    kinds=np.asarray([j['kind'] for j in js])[z['assign'][:,0]]
    changes=[-1]+[int(rng.choice(np.flatnonzero((kinds==k)&(z['gap']>1e-9)))) for k in (1,2,3)]
    result=[];ctrl=None
    uid=r['uid']
    for chosen in changes:
        sim=Environment(js);advance(sim)
        enc=Encoder(sim);first_gain=0.;txt=[];other_actions=0;divergence=0
        for k,rec in enumerate(acts):
            if k<chosen:
                act=tuple(rec)
            else:
                act,_=select(sim,enc,w,'1')
                if chosen<0 or k==chosen:
                    assert list(act)==rec,(uid,seed,k,rec,act)
                if k==chosen:
                    i,u,q=act
                    opts=options(sim,i,u)
                    ft,a=min(opts)
                    gap=next(t for t,h in opts if h==q)-ft
                    assert gap>1e-9 and abs(gap-z['gap'][k])<1e-9
                    diff=parts(sim,i,u,q)[3]-parts(sim,i,u,a)[3]
                    act=(i,u,a)
                    job=js[i];isexit=u==len(job['nodes'])-1
                    info0=dict(seed=seed,index=idx,step=k,kind=job['kind'],job=i,node=u,stage=job['nodes'][u]['name'],
                         exit=int(isexit),old=q,new=a,gap=gap,energy_gap=diff,available=len(opts),assign_at=sim.t)
                if chosen>=0:txt.append(act)
            sim.step(act)
            enc.update(act)
            if k<chosen:
                enc.times[enc.loc[act[:2]],0]=sim.release_ready[act[:2]]
            advance(sim)
        assert sim.terminal
        jj=sim.results()
        aud=memory_audit(sim,jj)
        if chosen<0:
            ctrl=jj
            assert abs(aud['J']-float(r['J']))<1e-9
        else:
            old=ctrl[i];new=jj[i]
            total=math.fsum(x['J']-y['J'] for x,y in zip(ctrl,jj))
            target=old['J']-new['J']
            if isexit:assert abs(old['T']-new['T']-gap)<1e-9
            suffix=np.asarray(txt,np.int32)
            baseline=z['assign'][chosen:]
            changed=int(np.any(suffix!=baseline,axis=1).sum())
            # Store differing positions to replay all forced branches from their original actions.
            where=np.flatnonzero(np.any(suffix!=baseline,axis=1))
            f=OUT/'branch'/'changes'/f"{idx}_{seed}_{job['kind']}.npz"
            np.savez_compressed(f,offsets=(where+chosen).astype(np.int32),actions=suffix[where])
            result.append(dict(**info0,old_J=old['J'],new_J=new['J'],gain=target,gain_T=old['T']-new['T'],
                gain_E=old['E']-new['E'],gain_U=old['U']-new['U'],gain_late=old['late']-new['late'],
                other=total-target,system=total,window=total/len(js),base_total=math.fsum(x['J'] for x in ctrl),
                new_total=math.fsum(x['J'] for x in jj),affected=changed,other_jobs=sum(abs(x['J']-y['J'])>1e-9 for x,y in zip(ctrl,jj))-int(abs(target)>1e-9),
                reward_error=aud['reward_error'],trace_delta=sha(f),baseline_exact=len(acts)))
    table(OUT/'branch'/'changes'/f'{idx}_{seed}.csv',result)
    return result
if __name__=='__main__':
    d=OUT/'branch';runstamp(d,'start');(d/'changes').mkdir(exist_ok=True)
    assert (OUT/'history/behavior.csv').exists()
    assert read(SRC/'fit_meta.json')['fast']==sha(Path(os.environ['DUAL_LIB']))
    jobs=[x for x in info() if x['case']=='0' and x['arm']=='1']
    allrows=[]
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as pool:
        for i,item in enumerate(pool.map(baseline_path,jobs),1):
            allrows.extend(item)
            if i%12==0:print('windows',i,flush=True)
    assert len(allrows)==216
    table(d/'results.csv',allrows);runstamp(d,'complete')
