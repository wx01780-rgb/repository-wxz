"""Post-hoc, separate holdout. No training, checkpoint selection, or new primary hypothesis tests."""
from evaluate import *
from audit import replay
from io40 import *
from agent import *
from concurrent.futures import ProcessPoolExecutor
# Scheduled only after the primary analysis, fixed before any of the extra instances are used.
START,N=640000,24

def hybrid(d,mode):
    net=loadnet('ADAPT')
    s=Online(d);reward=0.;gap=[];counts=[];local=[];dif=[];eligible=0
    while not s.terminal:
        z=s.observe()
        ii,qq=z[-2:]
        _,end,_=s.planned(ii,qq)
        end=end+d.down[ii,qq]
        with torch.no_grad():
            # Use precisely the same float32 tie handling as source.train.sample.
            scores=net(net.batch([z]))[0][0].log_softmax(-1)[:len(ii)].numpy()
        u=scores.argmax()
        h=np.lexsort((qq,ii,end,d.deadl[ii]))[0]
        task=ii[u] if mode[0]=='A' else ii[h]
        subset=np.flatnonzero(ii==task)
        fast=subset[np.lexsort((qq[subset],end[subset]))[0]]
        learned=subset[scores[subset].argmax()]
        j=learned if mode[1]=='A' else fast
        gap.append(float(end[j]-end[fast]))
        counts.append(float(d.tier[qq[j]]==0))
        if (d.tier[qq[subset]]>0).any():
            eligible+=1
            local.append(float(d.tier[qq[j]]==0))
        dif.append(int(ii[u]!=ii[h]))
        reward+=s.step(int(ii[j]),int(qq[j]))
    jobs=s.result()
    row=dict(method=mode,input_sha=d.digest,actions=s.rows,**{k:float(np.mean([x[k] for x in jobs])) for k in ('T','E','J','late')},
       jobs=jobs,end=s.now,reward=reward,terminal=np.mean(counts),gap=np.mean(gap),eligible=eligible,local_eligible=np.mean(local),
       diff_task=np.mean(dif),positive_gap=np.mean(np.array(gap)>1e-9))
    row['error']=replay(d,row)
    return row

def experiment(i):
    d=make('S0',i)
    out=[hybrid(d,s) for s in ('AA','AH','HA','HH')]
    for j,arm in [(0,'ADAPT'),(3,'EDF')]:
        ref,_=play(d,arm,loadnet(arm))
        assert ref['actions']==out[j]['actions']
    return out

def compare(out,meta):
    original=lines(HERE/'runs/test/traces.jsonl')
    assert not any(START<=r['index']<START+N for r in original)
    eq=[]
    for i in range(0,len(original),len(METHODS)):
        x,y=original[i+len(METHODS)-2:i+len(METHODS)]
        assert (x['method'],y['method'])==('EDF','EFT') and x['input_sha']==y['input_sha']
        eq.append(dict(case=x['case'],index=x['index'],same_J=int(abs(x['J']-y['J'])<1e-9),
              same_mapping_and_times=int(sorted(x['actions'])==sorted(y['actions'])),same_sequence=int(x['actions']==y['actions'])))
    csvout(out/'rule_check.csv',eq)
    scores=[]
    with ProcessPoolExecutor(max_workers=4,initializer=deterministic) as pool:
        for i,rows in enumerate(pool.map(experiment,range(START,START+N)),START):
            for r in rows:
                put(out/'traces.jsonl',dict(index=i,seed=42,commit=meta['commit'],**r))
                scores.append(dict(index=i,**{k:v for k,v in r.items() if k not in ('jobs','actions')}))
    csvout(out/'episodes.csv',scores)
    stats=[]
    for mode in ('AA','AH','HA','HH'):
        rr=[r for r in scores if r['method']==mode]
        stats.append(dict(mode=mode,**{k:np.mean([r[k] for r in rr]) for k in
           ('J','T','E','late','terminal','local_eligible','diff_task','gap','positive_gap')}))
    csvout(out/'summary.csv',stats)
    return dict(inputs=N,first=START,trajectories=len(scores),S0_J={s['mode']:s['J'] for s in stats},controls_exact=True,
                max_error=max(r['error'] for r in scores))

if __name__=='__main__':start('split',compare)
