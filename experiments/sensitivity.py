"""Paired one-factor sweeps. EDF controls the policy, never retrains on tests."""
import csv
from concurrent.futures import ProcessPoolExecutor
from statistics import mean,stdev

from environment import ROOT, config
from experiments.runner import roll,setup,TEST,write


def variant(factor,scale):
    cfg = config()
    if factor=='default':
        return cfg
    if factor in ('C0','B0','period','restrict','density','ddl','speed'):
        cfg[factor] *= scale
    elif factor in ('latency','rate'):
        cfg['network'][factor] = [[v*scale for v in row] for row in cfg['network'][factor]]
    elif factor=='send_power':
        cfg['network']['power'] = [v*scale for v in cfg['network']['power']]
    elif factor=='compute_power':
        for d in cfg['devices']:
            d[4] *= scale
    elif factor=='priority':
        for spec in cfg['types'].values():
            spec['p'] = 1+(spec['p']-1)*scale
    elif factor=='program':
        cfg['program'] = [x*scale for x in cfg['program']]
    elif factor in ('T0','E0'):
        cfg['objective'][factor] *= scale
    else:
        w = cfg['objective']
        w[factor] *= scale
        norm = w['wT']+w['wE']+w['wD']
        for k in ('wT','wE','wD'):
            w[k] /= norm
    return cfg


def run(arg):
    name,factor = arg
    setup(0)
    rows = [roll('edf',i,'E1',cfg=variant(name,factor))[1] for i in TEST]
    return dict(factor=name,scale=factor,rows=rows)


def main():
    factors = ['C0','B0','period','restrict','density','ddl','speed','latency','rate','send_power',
               'compute_power','priority','program','T0','E0','wT','wE','wD']
    grid = [('default',1)]+[(f,k) for f in factors for k in (.5,1.5)]
    with ProcessPoolExecutor(max_workers=3) as pool:
        data = list(pool.map(run,grid))
    write('sensitivity.json',data)
    base = [r['J'] for r in data[0]['rows']]
    with (ROOT/'results/summary/sensitivity.csv').open('w',encoding='utf-8-sig',newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['factor','multiplier','J','delta','half95_paired_instances','mean_T','mean_E','late_rate'])
        for item in data:
            rows = item['rows']
            diff = [r['J']-v for r,v in zip(rows,base)]
            jobs = [j for r in rows for j in r['jobs']]
            writer.writerow([item['factor'],item['scale'],mean(r['J'] for r in rows),mean(diff),
                             2.04523*stdev(diff)/len(diff)**.5,
                             *[mean(j[k] for j in jobs) for k in ('T','E','late')]])
    print(len(data),len(TEST),mean(base))


if __name__=='__main__':
    main()
