"""Matched intervention on greedy decoding. Never used for checkpoint selection."""
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from statistics import mean
from math import isclose
import json

from experiments.runner import HP,RAW,TEST,setup,load_model,write,VAL,SAVE,HGAT
from environment.dag_generator import instance
from environment.scheduler_env import WAIT
import torch


def replay(net,seed,rule):
    s = instance(seed)
    forced, voluntary = 0,0
    while not s.done:
        if not any(s.ready(i) and any(q not in s._busy for q in t.compatible)
                   for i,t in s.tasks.items()):
            act = WAIT
            forced += 1
        else:
            z = s.observe()
            if rule=='no_wait':
                z['wait'] = False
            act = net.choose(z,False)[0]
            if act==WAIT:
                voluntary += 1
            elif rule=='fastest':
                i,q = act
                act = (i,min((k for k in s.tasks[i].compatible if k not in s._busy),
                             key=lambda k:s.plan(i,k).finish))
        s.step(act)
    jobs = s.results()
    counts = Counter(s.cores[a.core].tier for a in s.alloc.values())
    return dict(instance=seed,J=mean(j['J'] for j in jobs),wait=voluntary,forced=forced,
                T=mean(j['T'] for j in jobs),E=mean(j['E'] for j in jobs),
                weighted_U=mean(j['U']*j['p'] for j in jobs),
                allocations=[counts[k] for k in range(3)])


def worker(args):
    method,seed = args
    setup(seed)
    tag = f'{method}_{seed}'
    net,state = load_model(method,seed)
    raw = [json.loads(r) for r in (RAW/f'test_{tag}_E1.jsonl').read_text().splitlines()]
    table = {}
    for rule in ('original','no_wait','fastest'):
        rows = [replay(net,i,rule) for i in TEST]
        if rule=='original':
            assert all(isclose(r['J'],a['J'],abs_tol=1e-9) for r,a in zip(rows,raw,strict=True))
        table[rule] = rows
    # Also inspect the final checkpoint on validation data only.
    last = torch.load(SAVE/f'{tag}_last.pt',map_location='cpu',weights_only=True)
    net.load_state_dict(last['weights'])
    table['last_validation'] = [replay(net,i,'original') for i in VAL]
    assert all(isclose(r['J'],v) for r,v in zip(table['last_validation'],last['validation']['scores']))
    write(f'diagnose_{tag}.json',table)
    return (tag,*[round(mean(r['J'] for r in data),5) for data in table.values()],
            round(mean(r['wait'] for r in table['original']),2),
            round(mean(r['wait'] for r in table['last_validation']),2))


if __name__=='__main__':
    with ProcessPoolExecutor(max_workers=4) as pool:
        print('method_seed original no_wait fastest last_valid wait_count last_valid_wait_count')
        for out in pool.map(worker,[(m,s) for m in ('B0','B1') for s in HP['seeds']]):
            print(*out,flush=True)
