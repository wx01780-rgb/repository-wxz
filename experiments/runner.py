"""Fixed splits. Test is evaluated only on checkpoints selected by validation J."""
import argparse
import hashlib
import json
import os
import platform
import random
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import torch

from environment import ROOT, config
from environment.dag_generator import instance, scenario
from environment.scheduler_env import WAIT
from algorithms.hgat_ppo import HGAT, update

RAW = ROOT/'results/raw'
SAVE = ROOT/'checkpoints'
HP = config()['train']
VAL = list(range(210000,210000+HP['validation']))
TEST = list(range(400000,400000+HP['test']))
SCENARIOS = list(json.loads((ROOT/'configs/scenarios.yaml').read_text(encoding='utf8')))


def setup(seed):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    for path in (RAW,SAVE):
        path.mkdir(exist_ok=True,parents=True)


def write(name,data):
    (RAW/name).write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False),encoding='utf8')


def append(name,data):
    with (RAW/name).open('a',encoding='utf8') as f:
        f.write(json.dumps(data,ensure_ascii=False,allow_nan=False)+'\n')


def heuristic(z,method,rng):
    i,q = np.nonzero(z['mask'])
    if not len(i):
        return WAIT
    if method=='random':
        j = rng.randrange(len(i))
    else:
        # Earliest deadline first with minimum predicted finish as tie-break.
        j = np.lexsort((q,i,z['pair'][i,q,4],z['x'][i,19]))[0]
    return (z['ids'][i[j]],int(q[j]))


def roll(net,seed,name,training=False,cfg=None):
    env = instance(seed,scenario(name) if cfg is None else cfg)
    buf, actions = [],[]
    rng = random.Random(seed)
    duration = 0.
    total = 0.
    while not env.done:
        # Collapse deterministic WAIT transitions without losing their rewards.
        if not any(env.ready(i) and any(q not in env._busy for q in t.compatible)
                   for i,t in env.tasks.items()):
            r = env.step(WAIT)
            if buf:
                buf[-1][-1] += r
            elif r:
                raise RuntimeError('unattributed initial reward')
        else:
            start = time.perf_counter()
            z = env.observe()
            if isinstance(net,str):
                act = heuristic(z,net,rng)
                a,lp,v = 0,0.,0.
            else:
                act,a,lp,v = net.choose(z,training)
            duration += time.perf_counter()-start
            r = env.step(act)
            buf.append([z if training else None,a,lp,v,r])
            actions.append(act)
        total += r
    jobs = env.results()
    util = sum(a.finish-a.start for a in env.alloc.values())/(len(env.cores)*env.now)
    row = dict(instance=seed,scenario=name,J=sum(j['J'] for j in jobs)/len(jobs),jobs=jobs,
               steps=env.steps,decisions=len(buf),illegal=0,utilization=util,reward=total,
               decision_ms=duration*1000/len(buf),trace=hashlib.sha256(repr(actions).encode()).hexdigest()[:16])
    if abs(total+len(jobs)*row['J'])>1e-7:
        raise ArithmeticError('terminal reward mismatch')
    return buf,row


def validation(model):
    rows = [roll(model,i,'E1')[1] for i in VAL]
    return dict(mean=float(np.mean([r['J'] for r in rows])),
                scores=[r['J'] for r in rows],traces=[r['trace'] for r in rows])


def load_model(method,seed):
    state = torch.load(SAVE/f'{method}_{seed}.pt',map_location='cpu',weights_only=True)
    model = HGAT(method,state['hp'])
    model.load_state_dict(state['weights'])
    model.eval()
    return model,state


def train(method,seed):
    tag = f'{method}_{seed}'
    model = HGAT(method,HP)
    opt = torch.optim.Adam(model.parameters(),lr=HP['lr'])
    initial = torch.cat([p.detach().flatten() for p in model.parameters()])
    log = dict(method=method,seed=seed,hp=HP,parameters=len(initial),validation=VAL,history=[],checks=[])
    start = time.perf_counter()
    best = float('inf')
    train_time = 0.
    steps = decisions = updates = 0
    for ep in range(HP['episodes']+1):
        if ep:
            name = 'E1'
            if method.startswith('B4'):
                from algorithms.adaptive_training import sample
                name = sample(method,seed,ep,HP['episodes'],log['history'])
            tick = time.perf_counter()
            buf,row = roll(model,1000*seed+ep,name,True)
            stats = update(model,opt,buf,HP)
            train_time += time.perf_counter()-tick
            steps += row['steps']
            decisions += row['decisions']
            updates += stats['updates']
            log['history'].append(dict(episode=ep,**stats,**row))
        if ep in (0,8,HP['episodes']//3,2*HP['episodes']//3,HP['episodes']):
            result = validation(model)
            log['checks'].append(dict(episode=ep,steps=steps,decisions=decisions,**result))
            if ep>0 and result['mean']<best:
                best = result['mean']
                log['selected'] = ep
                torch.save(dict(method=method,seed=seed,hp=HP,episode=ep,weights=model.state_dict(),
                                validation=result),SAVE/f'{tag}.pt')
            print(tag,ep,round(result['mean'],5),'seconds',round(time.perf_counter()-start,1),flush=True)
    torch.save(dict(method=method,seed=seed,hp=HP,episode=ep,weights=model.state_dict(),
                    validation=result),SAVE/f'{tag}_last.pt')
    final = torch.cat([p.detach().flatten() for p in model.parameters()])
    change = float(torch.linalg.vector_norm(final-initial))
    loaded,state = load_model(method,seed)
    verified = validation(loaded)==state['validation']
    if not verified or change<=0:
        raise AssertionError('checkpoint replay or optimizer update failed')
    log.update(train_seconds=train_time,wall_seconds=time.perf_counter()-start,delta_l2=change,
               reload_verified=verified,steps=steps,decisions=decisions,updates=updates)
    write(f'train_{tag}.json',log)


def evaluate(method,seed,names):
    model = method if method in ('edf','random') else load_model(method,seed)[0]
    for name in names:
        path = f'test_{method}_{seed}_{name}.jsonl'
        rows = [dict(method=method,seed=seed,**roll(model,i,name)[1]) for i in TEST]
        (RAW/path).write_text(''.join(json.dumps(r,allow_nan=False)+'\n' for r in rows),encoding='utf8')
        print('test',method,seed,name,round(float(np.mean([r['J'] for r in rows])),5),flush=True)


def worker(args):
    method,seed,stage,names = args
    setup(seed)
    try:
        if stage!='test' and method not in ('edf','random'):
            train(method,seed)
        if stage!='train':
            evaluate(method,seed,names)
    except Exception:
        append(f'errors_{method}_{seed}.jsonl',dict(stage=stage,error=traceback.format_exc()))
        raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--methods',nargs='+',default=['B0'],
                    choices=['B0','B1','B2','B2att','B3','B4u','B4b','B4c','B4h','edf','random'])
    ap.add_argument('--seeds',nargs='+',type=int,default=HP['seeds'])
    ap.add_argument('--stage',choices=['train','test','all'],default='all')
    ap.add_argument('--scenarios',nargs='+',choices=SCENARIOS,default=SCENARIOS)
    ap.add_argument('--workers',type=int,default=3)
    args = ap.parse_args()
    setup(0)
    write('runtime.json',dict(python=sys.version,numpy=np.__version__,torch=str(torch.__version__),
          system=platform.platform(),device='cpu',threads=1,config=config(),scenarios=SCENARIOS,
          validation=VAL,test=TEST))
    tasks = [(m,s,args.stage,args.scenarios) for m in args.methods
             for s in ([0] if m in ('edf','random') else args.seeds)]
    if args.workers==1:
        for job in tasks:
            worker(job)
    else:
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            list(pool.map(worker,tasks))


if __name__=='__main__':
    main()
