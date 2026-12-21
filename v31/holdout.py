"""Fixed 30 fresh paired inputs, no model selection. Independent replay of time and energy."""
from variants import *
from cases import holdout
from lock import splitfile
from source.run import episode
from source.baselines import rule,relaxation
sys.path.insert(0,str(HERE.parent/'diagnosis'))
from bounds import independent,replay
import concurrent.futures as futures
import multiprocessing as mp
def audit(d,r):
    phys=independent(d)
    _,physical_delta=replay(d,phys,r)
    s=Env(d)
    durations=np.zeros((d.n,6))
    avoid=0;positive=0;queue=0.;affected=0
    tiers=np.zeros(3,int)
    reward=0.
    for i,q in r['actions']:
        assert s.ready[i] and d.valid[i,q]
        start=s.plan(i,q)[0];anchor=max(s.rt[i]+d.up[i,q],s.delay[i,q])
        waiting=start-anchor
        alt_start=max(anchor,s.free[d.dev==d.dev[q]].min())
        avoid+=int(start-alt_start>1e-8);positive+=int(waiting>1e-8)
        queue+=waiting;affected+=start-alt_start
        if d.pred[i]:durations[i]=durations[max(d.pred[i],key=lambda j:s.ft[j])]
        durations[i,0]+=d.exe[i,q];durations[i,1]+=anchor-s.rt[i];durations[i,2+d.tier[q]]+=waiting
        durations[i,5]+=d.down[i,q];tiers[d.tier[q]]+=1
        reward+=s.step(i,q)
        assert abs(sum(durations[i])-s.ft[i]-d.down[i,q])<1e-7
    score=s.objective()
    assert len(r['actions'])==80 and abs(reward+score['cost']-score['initial'])<1e-7
    assert max(abs(score[k]-r[k]) for k in ('cost','delay','energy','cpu_J','tx_J'))<1e-7
    chain=np.zeros(6)
    for a in range(d.m):
        final=np.flatnonzero(d.exit&(d.owner==a))
        j=max(final,key=lambda x:s.ft[x]+d.down[x,s.loc[x]])
        chain+=durations[j]
    assert abs(chain.sum()-r['delay'])<1e-7
    return dict(physical_error=physical_delta,avg_wait=queue/d.n,queued=positive,earlier_available=avoid,
        mean_excess_wait=affected/d.n,local=tiers[0]/d.n,edge=tiers[1]/d.n,cloud=tiers[2]/d.n,
        compute=chain[0],data_wait=chain[1],local_queue=chain[2],edge_queue=chain[3],cloud_queue=chain[4],feedback=chain[5])

def single(code,k,d,net):
    if code in ('ALE','LPGO'):r=episode(code,d,index=k)[1]
    else:r=roll(d,net,tie=(code=='E1'))[1]
    a=audit(d,r)
    metrics=dict(code=code,instance=k,input_sha=d.digest,**{key:r[key] for key in ('cost','delay','energy','cpu_J','tx_J','seconds')},**a)
    assert r.get('instance',k)==k
    return metrics,dict(r,code=code,instance=k)

def subset(start):
    deterministic()
    frozen=read(HERE/'runs/lock/summary.json')
    assert sha(splitfile())==frozen['sha_inputs']
    cases=list(csv.DictReader(splitfile().open(encoding='utf-8-sig')))
    nets={r['code']:load(r['code']) for r in frozen['models']}
    for r in frozen['models']:
        src=HERE/'runs'/('E0' if r['code']=='E1' else r['code'])
        assert sha(src/f"update_{r['step']:04d}.pt")==r['sha']
    for code,model in nets.items():roll(Instance('val',0),model,tie=(code=='E1'))
    codes=[*nets,'ALE','LPGO'];results=[]
    for k in range(start,30,3):
        d=holdout(k)
        assert d.digest==cases[k]['input_sha']
        # Cyclic ordering reduces timing bias, three CPU processes, one torch thread each.
        seq=codes[k%len(codes):]+codes[:k%len(codes)]
        out=[single(c,k,d,nets.get(c)) for c in seq]
        lb=next(v['lp_bound'] for _,v in out if v['code']=='LPGO')
        assert all(v['cost']>=lb-1e-7 for _,v in out)
        for r,v in out:r['lp']=lb
        results.extend(out);print('paired',k,flush=True)
    return results

def main(out,info):
    assert read(HERE/'runs/lock/run.json')['status']=='passed'
    frozen=read(HERE/'runs/lock/summary.json')
    with futures.ProcessPoolExecutor(max_workers=3,mp_context=mp.get_context('spawn')) as pool:
        jobs=[pool.submit(subset,a) for a in range(3)]
        allrows=[]
        for j in futures.as_completed(jobs):
            pairs=j.result()
            for r,v in pairs:append(out/'actions.jsonl',dict(**v,commit=info['commit'],seed=42))
            allrows.extend(r for r,v in pairs)
    allrows.sort(key=lambda r:(r['instance'],r['code']))
    assert len(allrows)==390 and len({(r['instance'],r['code']) for r in allrows})==390
    table(out/'scores.csv',allrows)
    return dict(n=len(allrows),physical_error=max(r['physical_error'] for r in allrows),lock_commit=frozen['commit'],
                validation_choice=frozen['validation_choice'],input_manifest=sha(splitfile()))
if __name__=='__main__':run('holdout',main)
