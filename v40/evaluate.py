from io40 import *
from agent import *
from audit import replay
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache

METHODS=P['arms']+P['baselines']

@lru_cache(None)
def loadnet(arm):
    if arm in ('EDF','EFT'):return None
    net=Policy(arm)
    if arm in P['arms']:
        selected=read(HERE/'runs/lock/selected.json')[arm]
        path=HERE/'runs'/arm/selected['filename']
        assert sha(path)==selected['sha']
        ck=torch.load(path,weights_only=True,map_location='cpu')
        assert ck['arm']==arm and ck['episode']==selected['episode']
        assert ck['commit']==selected['fit_commit'] and ck['protocol']==sha(HERE/'protocol.json')
        net.load_state_dict(ck['model'],strict=True)
    return net.eval()

def trace_rows(d,r):
    for k,(i,q,t,s,f,w,c,e) in enumerate(r['actions']):
        task=d.tasks[i];j=d.jobs[d.jid[i]]
        yield dict(method=r['method'],step=k+1,job=j.id,kind=j.kind,task=task.id,stage=task.stage,
            src=int(d.src[i]),release=j.release,deadline=j.deadline,device=d.cores[q].device,
            tier=['端','边','云'][d.cores[q].tier],core=q,assign=t,inputs_ready=s-w,start=s,
            finish=f,reply_if_exit=f+d.down[i,q] if d.exit[i] else '',wait=w,cpu_J=c,tx_J=e)

def one(pair):
    case,index=pair
    d=make(case,index)
    results=[]
    for arm in METHODS:
        r,_=play(d,arm,loadnet(arm))
        r['error']=replay(d,r)
        if case=='S6':assert r['queued']==0 and r['busy_candidates']==0
        results.append(r)
    return results

def test(out,meta):
    folder=HERE/'runs/lock'
    lock=read(folder/'run.json')
    assert lock['status']=='passed' and lock['protocol']==meta['protocol']
    assert sha(folder/'selected.json')==lock['files']['selected.json']
    assert not git('status','--porcelain','--','runs/lock')
    first,n=P['split']['test']
    for key in ('train','val'):
        a,b=P['split'][key]
        assert not set(range(a,a+b))&set(range(first,first+n))
    pairs=[(c,k) for c in P['scenarios'] for k in range(first,first+n)]
    scores=[];jobs=[];example=[];inputs=[]
    with ProcessPoolExecutor(max_workers=4,initializer=deterministic) as pool:
        for (case,index),rows in zip(pairs,pool.map(one,pairs),strict=True):
            assert len({r['input_sha'] for r in rows})==1
            assert [r['method'] for r in rows]==METHODS
            ex=case=='S0' and index==first
            if ex:
                d=make(case,index)
                save(out/'S0_first_input.json',dict(capacity=d.cfg['capacity'],**d.payload()))
            inputs.append(dict(case=case,index=index,input_sha=rows[0]['input_sha'],capacity=P['scenarios'][case].get('capacity',2)))
            for r in rows:
                if ex:example.extend(trace_rows(d,r))
                put(out/'traces.jsonl',dict(case=case,index=index,seed=42,commit=meta['commit'],**r))
                scores.append(dict(case=case,index=index,**{k:v for k,v in r.items() if k not in ('actions','jobs')}))
                jobs.extend(dict(case=case,index=index,method=r['method'],**j) for j in r['jobs'])
            if (index-first+1)%12==0:print(case,index-first+1,flush=True)
    assert len(scores)==len(pairs)*len(METHODS)
    csvout(out/'scores.csv',scores)
    csvout(out/'jobs.csv',jobs)
    csvout(out/'S0_first_trace.csv',example)
    csvout(out/'inputs.csv',inputs)
    return dict(inputs=len(inputs),policies=METHODS,trajectories=len(scores),jobs=len(jobs),
         steps=sum(r['tasks'] for r in scores),max_error=max(r['error'] for r in scores),lock=sha(folder/'selected.json'))
if __name__=='__main__':start('test',test)
