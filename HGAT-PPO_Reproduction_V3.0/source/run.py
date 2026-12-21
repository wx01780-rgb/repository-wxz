"""Single seed, immutable outputs per trial. Run from the V3 directory."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import traceback

import numpy as np
import scipy
import torch
from .corpus import ROOT
from .model import C,Env,Instance
from .features import observe
from .baselines import GRAPH,SEQUENTIAL,RULES,priorities,seqstate,network,rule,relaxation
from .train import deterministic,optimize,sample

RESULTS=ROOT/'results'
CK=ROOT/'checkpoints'
SCANNED=tuple(map(tuple,C['scales']))
DEFAULT=SCANNED[0]


def now():
    return datetime.now().astimezone().isoformat()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf8')


def append(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('a',encoding='utf8') as f:
        f.write(json.dumps(value,allow_nan=False)+'\n')


def git(*args):
    return subprocess.check_output(['git',*args],cwd=ROOT,text=True,encoding='utf8').strip()


def episode(method,d,net=None,training=False,index=0):
    t0=time.perf_counter()
    s=Env(d)
    buf=[]
    rng=np.random.default_rng(np.random.PCG64(42).jumped(index+1))
    cost_bound=lp_seconds=None
    order=None
    seq=method in SEQUENTIAL
    odco=method=='ODCO'
    if seq:
        order=priorities(d,odco)
    if method=='LPGO':
        tick=time.perf_counter()
        order,cost_bound=relaxation(d)
        lp_seconds=time.perf_counter()-tick
    reward=0.
    discount=1.
    discounted=0.
    while not s.done:
        if net is None:
            i,q=rule(s,method,rng,order)
        else:
            z=seqstate(s,order,odco) if seq else observe(s)
            a,lp,v=sample(net,z,training)
            i,q=int(z[-2][a]),int(z[-1][a])
            if odco:
                s.history.setdefault(d.owner[i],[]).append(z[2][a].copy())
        r=s.step(i,q)
        if training:
            buf.append((z,a,lp,v,r))
        reward+=r
        discounted+=discount*r
        discount*=C['gamma']
    score=s.objective()
    sec=time.perf_counter()-t0
    if abs(score['initial']-score['cost']-reward)>1e-7:
        raise ArithmeticError('potential difference')
    if cost_bound is not None and score['cost']+1e-7<cost_bound:
        raise ArithmeticError('LP lower bound')
    return buf,dict(**score,instance=index,input_sha=d.digest,reward=reward,discounted=discounted,
                    seconds=sec,lp_bound=cost_bound,lp_seconds=lp_seconds,actions=[[r[0],r[1]] for r in s.record])


def cases(scale):
    yield f'M{scale[0]}N{scale[1]}',{}
    if scale==DEFAULT:
        for factor in C['data_factors']:
            yield 'data'+str(factor),dict(data=factor)
        for factor in C['cpu_factors']:
            yield 'cpu'+str(factor),dict(cpu=factor)
        for i in range(1,4):
            yield 'topo'+str(i+1),dict(topo=i)


def checkpoint(net,opt,path,ep,updates,meta):
    path.parent.mkdir(exist_ok=True,parents=True)
    torch.save(dict(model=net.state_dict(),adam=opt.state_dict(),episode=ep,updates=updates,
                    rng=torch.get_rng_state(),commit=meta['commit'],config_sha=meta['config_sha'],
                    method=meta['method'],scale=meta['scale']),path)


def validate(net,method,scale):
    return [episode(method,Instance('val',i,scale),net,index=i)[1] for i in range(C['validation'])]


def train(method,scale,tag,meta):
    a2c=method.endswith('A2C')
    net=network(method)
    opt=torch.optim.Adam(net.parameters(),lr=C['lr'])
    path=RESULTS/'training'/tag
    saved=CK/tag
    best=np.inf
    ep=updates=0
    meta.update(parameters=sum(p.numel() for p in net.parameters()),checkpoints=[],validation=[])
    start=time.perf_counter()
    while True:
        if updates%C['interval']==0:
            net.eval()
            records=validate(net,method,scale)
            val=float(np.mean([x['cost'] for x in records]))
            meta['validation'].append([updates,val])
            append(path/'validation.jsonl',dict(updates=updates,episode=ep,mean=val,records=records))
            file=saved/f'update_{updates:04d}.pt'
            checkpoint(net,opt,file,ep,updates,meta)
            meta['checkpoints'].append([str(file.relative_to(ROOT).as_posix()),sha(file)])
            if updates and val<best:
                best=val
                selected=file
                selected_records=records
                meta['selected']=str(file.relative_to(ROOT).as_posix())
                meta['selected_updates']=updates
            print(tag,updates,round(val,4),round(time.perf_counter()-start,2),flush=True)
        if updates==C['updates']:
            break
        t=time.perf_counter()
        net.train()
        buf,row=episode(method,Instance('train',ep,scale),net,True,ep)
        stats=optimize(net,opt,buf,a2c)
        ep+=1
        updates+=stats['updates']
        append(path/'episodes.jsonl',dict(episode=ep,gradient_step=updates,elapsed=time.perf_counter()-t,
                                            **row,**stats))
    meta.update(episodes=ep,updates=updates,train_wall_s=time.perf_counter()-start)
    fresh=network(method)
    fresh.load_state_dict(torch.load(selected,weights_only=True,map_location='cpu')['model'])
    fresh.eval()
    replay=validate(fresh,method,scale)
    if any(x['actions']!=y['actions'] or x['cost']!=y['cost'] for x,y in zip(replay,selected_records)):
        raise AssertionError('checkpoint mismatch')
    meta['replayed']=True
    return fresh


def worker(job):
    method,scale,info=job
    deterministic()
    tag=f'{method}_M{scale[0]}N{scale[1]}'
    meta=dict(info,method=method,scale=scale,start=now(),seed=42,training=f'results/training/{tag}',
              weights=f'checkpoints/{tag}',raw=f'results/raw/{tag}')
    manifest=RESULTS/'runs'/(tag+'.json')
    if manifest.exists():
        raise FileExistsError(tag)
    write(manifest,meta)
    try:
        net=None if method in RULES else train(method,scale,tag,meta)
        metrics={}
        for sc in (SCANNED if method not in SEQUENTIAL else [scale]):
            for name,kw in cases(sc):
                path=RESULTS/'raw'/tag/(name+'.jsonl')
                total=[]
                for k in range(C['test']):
                    d=Instance('test',k,sc,**kw)
                    row=episode(method,d,net,index=k)[1]
                    total.append(row['cost'])
                    append(path,dict(method=method,scenario=name,**row))
                metrics[name]=float(np.mean(total))
        meta.update(end=now(),status='complete',test_cost=metrics)
        print('DONE',tag,len(metrics),flush=True)
    except BaseException:
        meta.update(end=now(),status='failed',failure=traceback.format_exc())
        write(manifest,meta)
        raise
    write(manifest,meta)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--workers',type=int,default=5)
    ap.add_argument('--only',nargs='+')
    args=ap.parse_args()
    branch=git('branch','--show-current')
    if branch!='reproduction/hgat-ppo-v3.0' or git('status','--porcelain'):
        raise RuntimeError('must be on a clean committed reproduction branch')
    if os.environ.get('PYTHONHASHSEED')!='42':
        raise ValueError('set PYTHONHASHSEED=42')
    cmd=[sys.executable,'-m','unittest','discover','-s','tests','-v']
    result=subprocess.run(cmd,capture_output=True,text=True)
    audit=RESULTS/'acceptance'/('tests_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.txt')
    audit.parent.mkdir(parents=True,exist_ok=True)
    audit.write_text(result.stdout+result.stderr,encoding='utf8')
    if result.returncode or 'Ran 15 tests' not in result.stderr:
        raise RuntimeError('acceptance failed: '+str(audit))
    info=dict(commit=git('rev-parse','HEAD'),branch=branch,config='configs/paper.json',
        config_sha=sha(ROOT/'configs/paper.json'),graph_sha=sha(ROOT/'configs/daggen.bits'),
        tests=audit.relative_to(ROOT).as_posix(),command='python -m source.run '+' '.join(sys.argv[1:]),
        python=sys.version,numpy=np.__version__,torch=str(torch.__version__),scipy=scipy.__version__,
        platform=platform.platform(),device='cpu',torch_threads=1,hashseed=os.environ['PYTHONHASHSEED'])
    jobs=[(m,DEFAULT,info) for m in GRAPH]
    jobs+=[(m,s,info) for s in reversed(SCANNED) for m in SEQUENTIAL]
    jobs+=[(m,DEFAULT,info) for m in RULES]
    if args.only:
        jobs=[j for j in jobs if f'{j[0]}_M{j[1][0]}N{j[1][1]}' in args.only]
        if not jobs:
            raise ValueError('invalid trial')
    if any((RESULTS/'runs'/f'{m}_M{s[0]}N{s[1]}.json').exists() for m,s,_ in jobs):
        raise FileExistsError('Existing trial. Use a fresh checkout for independent runs.')
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(worker,jobs))


if __name__=='__main__':
    main()
