"""Audit all schedules against a separate scalar implementation of III-C–E."""
from collections import defaultdict
import csv
import hashlib
import json
from math import dist,log2
from statistics import mean,stdev
from pathlib import Path
import numpy as np
from .model import C,Instance,ROOT
from .run import GRAPH,SEQUENTIAL,RULES,DEFAULT,SCANNED,cases,sha

OUT=ROOT/'results'
SUMMARY=OUT/'summary'
METHODS=(*GRAPH,*SEQUENTIAL,'LPGO','ALE','ROE')
SCENARIOS={k:(s,kw) for s in SCANNED for k,kw in cases(s)}
# First column is Table V. Table VII uses different column order and is kept separately.
PAPER={
 'HGAT-PPO':(33.88,.477,[20.75,33.88,33.93,74.69,69.35,167.65,148.97]),
 'HGAT-A2C':(35.32,.477,[20.91,35.32,34.17,76.15,70.16,168.49,150.12]),
 'HGCN-PPO':(35.05,.372,[21.29,35.05,34.83,77.84,70.64,169.34,152.74]),
 'HGCN-A2C':(35.76,.372,[21.47,35.76,35.24,78.53,70.81,170.93,153.36]),
 'VTSPO':(37.95,.061,[23.23,35.76,37.51,80.06,71.29,172.12,154.95]),
 'ODCO':(38.01,.147,[23.01,38.01,36.95,82.34,71.68,172.17,155.28]),
 'LPGO':(42.07,101.45,[25.30,42.07,39.66,89.91,80.14,189.86,171.63]),
 'ALE':(53.32,.005,[34.64,53.32,53.32,111.77,111.77,214.95,214.95]),
 'ROE':(64.15,.002,[35.47,64.15,58.76,171.54,154.92,375.38,390.38])}
SCALE_ORDER=['M3N5','M5N5','M5N7','M10N5','M10N10','M20N5','M20N10']


def load(path):
    return json.loads(path.read_text(encoding='utf8'))


def rows(path):
    with path.open(encoding='utf8') as f:
        for line in f:
            yield json.loads(line)


def save(name,items):
    SUMMARY.mkdir(exist_ok=True,parents=True)
    with (SUMMARY/(name+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(items[0]))
        writer.writeheader()
        writer.writerows(items)


def close(a,b):
    err=abs(a-b)
    if not err<1e-7:
        raise ValueError((a,b))
    return err


def scalar(d,record):
    # No calls to Env, prepare, plan, potential or the model's rate matrix.
    free=[0.]*d.q
    all_ft=[None]*d.n
    cpu=tx=0.
    finish=[0.]*d.m
    freq=[v*1e9 for v in C['GHz']]
    p=[10**((v-30)/10) for v in C['dBm']]
    coords=d.xy.tolist()
    tiers=d.dvtype.tolist()
    pred=[list(np.flatnonzero(d.g[:,i])) for i in range(d.n)]
    def transfer(a,b,mb):
        if a==b:
            return 0.
        length=max(1.,dist(coords[a],coords[b]))
        gain=10**(C['gain_dB']/10)/length**2
        noise=10**((C['noise_dBm']-30)/10)
        return float(mb)*8e6/(C['Hz']*log2(1+p[tiers[a]]*gain/noise))
    assert len(record['actions'])==d.n and record['input_sha']==d.digest
    for i,q in record['actions']:
        assert 0<=i<d.n and 0<=q<d.q and all_ft[i] is None
        owner=int(d.owner[i])
        dst=int(d.dev[q])
        level=tiers[dst]
        if dst!=owner:
            assert level in (1,2) and d.oa[i]
            assert dist(coords[owner],coords[dst])<=C['radii'][level-1]
        ready=float(d.release[owner])
        arrive=ready
        for j in pred[i]:
            assert all_ft[j] is not None
            when,src=all_ft[j]
            ready=max(ready,when)
            dt=transfer(src,dst,d.out[j])
            arrive=max(arrive,when+dt)
            tx+=dt*p[tiers[src]]
        upload=transfer(owner,dst,d.prog[i])
        tx+=upload*p[0]
        start=max(free[q],ready+upload,arrive)
        work=float(d.cycles[i,level])
        cpu+=C['kappa'][level]*freq[level]**2*work
        done=start+work/freq[level]
        free[q]=done
        all_ft[i]=(done,dst)
        if not d.g[i].any():
            reply=transfer(dst,owner,d.out[i])
            tx+=reply*p[level]
            finish[owner]=max(finish[owner],done+reply)
    flow=sum(finish)-sum(d.release)
    cost=C['weights'][0]*flow+C['weights'][1]*(cpu+tx)
    return max(close(record[k],v) for k,v in [('delay',flow),('cpu_J',cpu),('tx_J',tx),
                                              ('energy',cpu+tx),('cost',cost)])


def accounting(r):
    assert np.isfinite(r['seconds']) and r['seconds']>0
    close(r['cost'],r['delay']*C['weights'][0]+(r['cpu_J']+r['tx_J'])*C['weights'][1])
    return close(r['reward'],r['initial']-r['cost'])


def main():
    runs=sorted((OUT/'runs').glob('*.json'))
    assert len(runs)==21,len(runs)
    config=sha(ROOT/'configs/paper.json')
    graph=sha(ROOT/'configs/daggen.bits')
    refs=set()
    fingerprints=defaultdict(set)
    tr,stats,curves,history=[],[],[],[]
    paths={}
    all_rewards=[]
    tests=0
    opt_steps=0
    checkpoints=0
    info=[]
    for path in runs:
        r=load(path)
        assert r['status']=='complete' and r['seed']==42 and r['branch']=='reproduction/hgat-ppo-v3.0'
        assert r['config_sha']==config and r['graph_sha']==graph
        assert (ROOT/r['tests']).read_text(encoding='utf8').strip().endswith('OK')
        refs.add(r['commit'])
        name=r['method']
        info.append(dict(name=path.stem,commit=r['commit'],branch=r['branch'],seed=r['seed'],
                         config=config,graph=graph,start=r['start'],end=r['end'],raw=r['raw'],
                         selected=r.get('selected',''),command=r['command']))
        if name not in RULES:
            assert r['replayed'] and r['updates']==C['updates'] and r['episodes']==(2000 if 'A2C' in name else 500)
            assert len(r['checkpoints'])==11
            for f,h in r['checkpoints']:
                assert sha(ROOT/f)==h
                checkpoints+=1
            logs=ROOT/r['training']
            count=0
            for k,item in enumerate(rows(logs/'episodes.jsonl'),1):
                assert item['episode']==k and item['instance']==k-1
                count+=item['updates']
                assert count==item['gradient_step']
                assert np.isfinite(item['detail']).all()
                all_rewards.append(accounting(item))
                fingerprints['train'].add(item['input_sha'])
                tr.append(dict(run=path.stem,**{a:b for a,b in item.items() if a not in ('actions','detail','input_sha','lp_bound','lp_seconds')}))
            assert count==2000 and k==r['episodes']
            opt_steps+=count
            vals=[]
            for item in rows(logs/'validation.jsonl'):
                assert len(item['records'])==C['validation']
                close(mean(z['cost'] for z in item['records']),item['mean'])
                for z in item['records']:
                    fingerprints['val'].add(z['input_sha'])
                    all_rewards.append(accounting(z))
                vals.append((item['mean'],item['updates']))
                curves.append(dict(run=path.stem,episode=item['episode'],step=item['updates'],
                                   validation_cost=item['mean'],reward=mean(z['reward'] for z in item['records'])))
            assert [a[1] for a in vals]==list(range(0,2001,200))
            assert r['selected_updates']==min(vals[1:])[1]
            history.append(dict(run=path.stem,parameters=r['parameters'],episodes=r['episodes'],updates=count,
                                selected_step=r['selected_updates'],initial=vals[0][0],best=min(vals[1:])[0],
                                final=vals[-1][0],seconds=r['train_wall_s']))
        for f in (ROOT/r['raw']).glob('*.jsonl'):
            assert (name,f.stem) not in paths
            paths[name,f.stem]=f
    assert len(refs)==1 and len(paths)==len(SCENARIOS)*len(METHODS)
    err=0.
    for scenario,(sc,kw) in SCENARIOS.items():
        examples=[Instance('test',i,sc,**kw) for i in range(C['test'])]
        for method in METHODS:
            records=list(rows(paths[method,scenario]))
            assert len(records)==len(examples)
            for k,(d,record) in enumerate(zip(examples,records)):
                assert record['scenario']==scenario and record['method']==method and record['instance']==k
                all_rewards.append(accounting(record))
                fingerprints['test'].add(record['input_sha'])
                err=max(err,scalar(d,record))
                tests+=1
            costs=[r['cost'] for r in records]
            avg=mean(costs)
            sd=stdev(costs)
            half=2.04523*sd/len(costs)**.5
            stats.append(dict(scenario=scenario,method=method,n=len(costs),cost=avg,sd=sd,
                        low95=avg-half,high95=avg+half,**{k:mean(z[k] for z in records)
                         for k in ['delay','cpu_J','tx_J','energy','seconds','reward','discounted']}))
        print('audited',scenario,tests,flush=True)
    for a,b in [('train','test'),('train','val'),('val','test')]:
        assert not fingerprints[a]&fingerprints[b]
    assert len(history)==18 and checkpoints==198 and tests==4320
    save('trials',info)
    save('training',tr)
    save('selection',history)
    save('curves',curves)
    save('metrics',stats)
    detail=[]
    for r in stats:
        name=r['method']
        sc=r['scenario']
        if sc in SCALE_ORDER:
            v=PAPER[name][2][SCALE_ORDER.index(sc)]
            detail.append(dict(table='VII',scenario=sc,method=name,metric='cost',paper=v,measured=r['cost'],
                               percent=100*(r['cost']/v-1)))
        if sc=='M5N5':
            for k,v in zip(['cost','seconds'],PAPER[name][:2]):
                detail.append(dict(table='V',scenario=sc,method=name,metric=k,paper=v,measured=r[k],
                                   percent=100*(r[k]/v-1)))
    save('paper_comparison',detail)
    result=dict(commit=next(iter(refs)),config_sha=config,graph_sha=graph,trained=len(history),
                models_reloaded=len(history),seed=42,episodes=len(tr),updates=opt_steps,checkpoints=checkpoints,
                trials=len(runs),methods=len(METHODS),conditions=len(SCENARIOS),test_schedules=tests,
                max_absolute_replay_error=err,max_potential_error=max(all_rewards),records_checked=len(all_rewards),
                unique_inputs={a:len(b) for a,b in fingerprints.items()},split_overlap=0)
    print(result)
    (SUMMARY/'audit.json').write_text(json.dumps(result,indent=2),encoding='utf8')


if __name__=='__main__':
    main()
