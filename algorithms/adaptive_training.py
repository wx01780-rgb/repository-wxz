"""M3. Only training history may influence the sampling distribution."""
import random

POOL = ('E1','E2','E3','E4','E5','E6')


def sample(method,seed,episode,total,history):
    index = episode-1
    block,position = divmod(index,len(POOL))
    rng = random.Random(f'block:{seed}:{block}')
    if method=='B4b':
        return rng.sample(POOL,len(POOL))[position]
    rng = random.Random(f'sample:{seed}:{episode}')
    if method=='B4u':
        return rng.choice(POOL)
    if method=='B4c':
        # Introduce proportion shifts, load and tight deadlines progressively.
        pools = [('E1','E2'),('E1','E2','E3','E6'),POOL]
        return rng.choice(pools[min(2,3*index//total)])
    if method!='B4h':
        raise ValueError(method)
    if not block:
        return POOL[position]
    weights = []
    for name in POOL:
        recent = [r['J'] for r in history if r['scenario']==name][-4:]
        weights.append((sum(recent)/len(recent))**2)
    return rng.choices(POOL,weights)[0] if rng.random()>.2 else rng.choice(POOL)
