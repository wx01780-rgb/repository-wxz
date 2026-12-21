"""Recompute objectives, validate coverage, and summarize with seeds as units."""
import csv
import json
import math
from statistics import mean,stdev
from collections import defaultdict
import numpy as np
from environment import ROOT,config

RAW = ROOT/'results/raw'
OUT = ROOT/'results/summary'
METHODS = ['B0','B1','B2','B2att','B3','B4u','B4b','B4c','B4h','edf','random']
SCENARIOS = list(json.loads((ROOT/'configs/scenarios.yaml').read_text(encoding='utf8')))
SEEDS = config()['train']['seeds']
WEIGHTS = config()['objective']
T95 = {5:2.776445105,30:2.045229642}


def write_csv(name,rows):
    with (OUT/name).open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.DictWriter(f,list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def ci(x):
    avg,sd = mean(x),stdev(x)
    half = T95[len(x)]*sd/math.sqrt(len(x))
    return avg,sd,avg-half,avg+half


def verify_row(row):
    w = WEIGHTS
    total = 0.
    for j in row['jobs']:
        u = max(j['T']/j['D']-1,0)
        assert math.isclose(u,j['U'],abs_tol=1e-9)
        objective = w['wT']*j['T']/w['T0']+w['wD']*j['p']*u+w['wE']*j['E']/w['E0']
        assert math.isclose(j['J'],objective,abs_tol=1e-9)
        total += objective
    assert math.isclose(row['J'],total/len(row['jobs']),abs_tol=1e-9)
    error = abs(total+row['reward'])
    assert error<1e-7 and not row['illegal']
    return error


def summarize():
    runtime = json.loads((RAW/'runtime.json').read_text(encoding='utf8'))
    assert runtime['config']==config()
    tests = runtime['test']
    assert len(tests)==len(set(tests))==30
    assert len(SEEDS)==5
    assert not set(runtime['validation']).intersection(tests)
    assert not list(RAW.glob('errors_*.jsonl')), 'Check failed run logs'
    training,checks,perseed,overall,bytype,comparisons,diagnostics = [],[],[],[],[],[],[]
    counts = defaultdict(int)
    errors = []
    data = {}
    signatures = {}
    for m in METHODS:
        seeds = [0] if m in ('edf','random') else SEEDS
        for s in seeds:
            if not s:
                continue
            run = json.loads((RAW/f'train_{m}_{s}.json').read_text(encoding='utf8'))
            assert run['seed']==s and run['method']==m and run['hp']==runtime['config']['train']
            assert run['validation']==runtime['validation']
            assert run['reload_verified'] and run['delta_l2']>0 and run['updates']==384
            assert len(run['history'])==48
            assert run['selected']==min(run['checks'][1:],key=lambda a:a['mean'])['episode']
            for suffix in ('','_last'):
                assert (ROOT/'checkpoints'/f'{m}_{s}{suffix}.pt').stat().st_size>0
            for r in run['history']:
                assert r['instance']==1000*s+r['episode'] and r['instance'] not in tests+run['validation']
                errors.append(verify_row(r))
                counts['train'] += 1
            for r in run['checks']:
                checks.append(dict(method=m,seed=s,**{k:r[k] for k in ('episode','steps','decisions','mean')}))
            training.append(dict(method=m,seed=s,**{k:run[k] for k in (
                'parameters','steps','decisions','updates','train_seconds','wall_seconds','selected','delta_l2','reload_verified')},
                initial=run['checks'][0]['mean'],selected_J=min(c['mean'] for c in run['checks'][1:]),
                final=run['checks'][-1]['mean']))
            counts['models'] += 1
        for name in SCENARIOS:
            pool = []
            for s in seeds:
                path = RAW/f'test_{m}_{s}_{name}.jsonl'
                rows = [json.loads(line) for line in path.read_text(encoding='utf8').splitlines()]
                assert [r['instance'] for r in rows]==tests
                for r in rows:
                    assert (r['method'],r['seed'],r['scenario'])==(m,s,name)
                    sig = [(j['kind'],j['D'],j['p']) for j in r['jobs']]
                    assert signatures.setdefault((name,r['instance']),sig)==sig
                    errors.append(verify_row(r))
                    counts['test'] += 1
                    counts['jobs'] += len(r['jobs'])
                    counts['decisions'] += r['decisions']
                    counts['steps'] += r['steps']
                    counts['illegal'] += r['illegal']
                js = [j for r in rows for j in r['jobs']]
                pool.extend(js)
                rec = dict(scenario=name,method=m,seed=s,J=mean(r['J'] for r in rows),
                           T=mean(j['T'] for j in js),P95=float(np.percentile([j['T'] for j in js],95)),
                           E=mean(j['E'] for j in js),late=mean(j['late'] for j in js),U=mean(j['U'] for j in js),
                           utilization=mean(r['utilization'] for r in rows),
                           decision_ms=sum(r['decision_ms']*r['decisions'] for r in rows)/sum(r['decisions'] for r in rows),
                           illegal_rate=sum(r['illegal'] for r in rows)/sum(r['steps'] for r in rows))
                perseed.append(rec)
                data[m,s,name] = rec
            for kind in config()['types']:
                subset = [j for j in pool if j['kind']==kind]
                if subset:
                    bytype.append(dict(scenario=name,method=m,kind=kind,n=len(subset),
                                       **{k:mean(j[k] for j in subset) for k in ('T','late','E','J','U')}))
            values = [data[m,s,name]['J'] for s in seeds] if len(seeds)>1 else [r['J'] for r in rows]
            avg,sd,lo,hi = ci(values)
            overall.append(dict(scenario=name,method=m,J=avg,sd=sd,lo=lo,hi=hi,
                unit='training seed' if len(seeds)>1 else 'instance',
                **{k:mean(data[m,s,name][k] for s in seeds) for k in list(rec)[4:]}))
    for m in METHODS[1:-2]:
        control = 'B0' if m=='B1' else 'B1'
        for name in SCENARIOS+['E1-E6']:
            names = SCENARIOS[:6] if name=='E1-E6' else [name]
            changes = [mean(data[m,s,n]['J']-data[control,s,n]['J'] for n in names) for s in SEEDS]
            avg,sd,lo,hi = ci(changes)
            comparisons.append(dict(scenario=name,method=m,control=control,delta=avg,sd=sd,lo=lo,hi=hi,
                                    wins=sum(x<0 for x in changes),**{f'seed_{s}':v for s,v in zip(SEEDS,changes)}))
    for m in ('B0','B1'):
        for seed in SEEDS:
            trace = json.loads((RAW/f'diagnose_{m}_{seed}.json').read_text())
            for action,items in trace.items():
                diagnostics.append(dict(method=m,seed=seed,policy=action,
                    **{k:mean(row[k] for row in items) for k in ('J','wait','forced','T','E','weighted_U')},
                    **{k:sum(row['allocations'][i] for row in items)/sum(sum(r['allocations']) for r in items)
                       for i,k in enumerate(['terminal','edge','cloud'])}))
    for name,rows in [('training',training),('validation',checks),('per_seed',perseed),('metrics',overall),
                      ('by_type',bytype),('paired',comparisons),('diagnose',diagnostics)]:
        write_csv(name+'.csv',rows)
    counts['max_reward_error'] = max(errors)
    counts['instances_per_condition'] = len(tests)
    assert (counts['test'],counts['train'],counts['models'])==(11280,2160,45)
    (OUT/'audit.json').write_text(json.dumps(counts,indent=2),encoding='utf8')
    print(dict(counts))
    for row in overall:
        if row['scenario']=='E1':
            print(row['method'],round(row['J'],5),round(row['sd'],5),round(row['late'],4))
    for r in comparisons:
        if r['scenario']=='E1-E6':
            print(r['method'],*[round(r[k],5) for k in ('delta','lo','hi','wins')])


if __name__=='__main__':
    summarize()
