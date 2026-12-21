"""Independent per-job random streams; changing load does not resample DAGs."""
import random
import json
from functools import lru_cache
from . import config, ROOT
from .resource_model import Edge, Job, Task, Core
from .scheduler_env import Scheduler


def scenario(name='E1'):
    cfg = config()
    cfg.update(json.loads((ROOT/'configs/scenarios.yaml').read_text(encoding='utf8'))[name])
    return cfg


def resources(cfg, seed):
    rng = random.Random(f'resources:{seed}')
    cores = []
    device = 0
    for tier, (count, width, lo, hi, power) in enumerate(cfg['devices']):
        for _ in range(count):
            midpoint = (lo+hi)/2
            speed = (midpoint + cfg['spread']*(rng.uniform(lo,hi)-midpoint))*cfg['speed']
            for _ in range(width):
                cores.append(Core(len(cores), device, tier, speed, power))
            device += 1
    return tuple(cores)


@lru_cache(None)
def choices(n, depths, widths):
    return [(d,w) for d in range(depths[0],depths[1]+1)
            for w in range(widths[0],widths[1]+1) if d+w-1 <= n <= d*w]


def graph(rng, spec, density):
    # A unimodal sequence plus saturating matchings between successive layers
    # covers all vertices by exactly w chains. Thus even antichain width is w.
    n = rng.randint(*spec['n'])
    d,w = rng.choice(choices(n,tuple(spec['d']),tuple(spec['w'])))
    sizes = [w]+[1]*(d-1)
    for _ in range(n-sum(sizes)):
        sizes[rng.choice([i for i,x in enumerate(sizes) if x<w])] += 1
    levels = [w]
    for x in sorted(sizes[1:], reverse=True):
        levels.insert(0 if rng.random()<.5 else len(levels),x)
    layers, offset = [], 0
    for size in levels:
        layers.append(list(range(offset,offset+size)))
        offset += size
    pairs = set()
    for a,b in zip(layers,layers[1:]):
        x,y = rng.sample(a,len(a)),rng.sample(b,len(b))
        for i in range(max(len(x),len(y))):
            pairs.add((x[i%len(x)], y[i%len(y)]))
        for u in a:
            for v in b:
                if rng.random() < density:
                    pairs.add((u,v))
    # Connect parallel lanes into one weakly connected job without changing depth.
    parent = list(range(n))
    def root(i):
        while i != parent[i]:
            i = parent[i]
        return i
    for u,v in sorted(pairs):
        parent[root(v)] = root(u)
    for a,b in zip(layers,layers[1:]):
        for u in a:
            for v in b:
                if root(u) != root(v):
                    pairs.add((u,v))
                    parent[root(v)] = root(u)
    return layers, sorted(pairs)


def paths(tasks, edges, cores):
    """Optimistic remaining critical paths, no contention or link lower bound."""
    succ = {t.id:[] for t in tasks}
    for e in edges:
        succ[e.source].append(e.target)
    cp = {}
    for t in reversed(tasks):
        best = t.workload/max(cores[k].speed for k in t.compatible)
        cp[t.id] = best + max((cp[v] for v in succ[t.id]), default=0.)
    return cp


def make_job(cfg, cores, seed, kind, serial, release, name):
    rng = random.Random(f'dag:{seed}:{kind}:{serial}')
    spec = cfg['types'][kind]
    layers, pairs = graph(rng,spec,cfg['density'])
    # Attribute draws use separate streams for paired structural sensitivity checks.
    rng = random.Random(f'attributes:{seed}:{kind}:{serial}')
    def draw(key):
        lo,hi = spec[key]
        return (lo+hi)/2 + (rng.uniform(lo,hi)-(lo+hi)/2)*cfg['hetero']
    device = rng.choice(sorted({c.device for c in cores if c.tier == 0}))
    local = tuple(c.id for c in cores if c.device == device)
    other = tuple(c.id for c in cores if c.tier)
    tasks = []
    for r,layer in enumerate(layers):
        stages = spec['stages']
        lo = r*len(stages)//len(layers)
        hi = max(lo+1,(r+1)*len(stages)//len(layers))
        stage = '+'.join(stages[lo:hi])
        for i in layer:
            compat = local if rng.random()<cfg['restrict'] else local+other
            tasks.append(Task(f'{name}.{i}',name,cfg['C0']*draw('c'),
                              rng.uniform(*cfg['program']),compat,stage))
    alpha = rng.uniform(*spec['alpha'])
    edges = tuple(Edge(tasks[u].id,tasks[v].id,cfg['B0']*draw('b')) for u,v in pairs)
    deadline = release + cfg['ddl']*alpha*max(paths(tasks,edges,cores).values())
    return Job(name,kind,release,deadline,spec['p'],tuple(tasks),edges)


def generate(seed, cfg=None):
    cfg = config() if cfg is None else cfg
    cores = resources(cfg,seed)
    arrivals = []
    for kind,count in zip(cfg['types'],cfg['mix'],strict=True):
        rng = random.Random(f'arrivals:{seed}:{kind}')
        mode = cfg['types'][kind]['arrival']
        t = 0.
        for k in range(count):
            if mode == 'periodic' or (mode == 'mixed' and k%2 == 0):
                t += (0 if kind=='T1' else rng.random()) if k==0 else 1
            else:
                t += rng.expovariate(1)
            arrivals.append((t*cfg['period'],kind,k))
    # IDs are assigned in release order, never by hidden job count.
    jobs = tuple(make_job(cfg,cores,seed,kind,k,r,f'j{i}')
                 for i,(r,kind,k) in enumerate(sorted(arrivals)))
    return jobs,cores


def instance(seed, cfg=None):
    cfg = config() if cfg is None else cfg
    return Scheduler(*generate(seed,cfg),cfg)
