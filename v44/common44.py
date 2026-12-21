"""Path and identity checks for the V4.3 C policy. Import frozen sources without editing them."""
from pathlib import Path
import os,sys
HERE44=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE44.parent/'v43'))
from study import *
from test_dual import select,memory_audit
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
CFG=read(HERE44/'protocol.json')
DST=Path(os.environ.get('STUDY44','HGAT_V44')).resolve()
assert DST!=OUT and not DST.is_relative_to(OUT)
EPS=CFG['eps']
TEST=[f'S{c}_{k}' for c in CFG['scenarios'] for k in range(4000,4024)]
assert len(TEST)==96 and all(INDEX[t]['part']=='test' for t in TEST)
def frozen():
    path=OUT/'train/old';row=read(path/'budget48.json')['primary']
    assert row['episode']==48 and row['seed']==42 and row['updates']==192
    assert sha(path/'ep48.pt')==CFG['weights']==row['sha']
    assert sha(path/'ep48.npy')==CFG['flat']==row['native_sha']
    assert sha(OUT/'native/old.dll')==CFG['dll']
    setup('old')
    return np.load(path/'ep48.npy')
def tracefile(arm,uid):
    return DST/'traces'/arm/uid/'trace.npz'
def checked(arm,uid):
    p=tracefile(arm,uid)
    row=read(p.with_name('audit.json'))
    assert row['trace']==sha(p) and row['input']==INDEX[uid]['sha']
    with np.load(p) as f:return f['actions'].tolist()
def batch(fn,items,workers,desc):
    out=[]
    print(desc,len(items),now(),flush=True)
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for k,part in enumerate(pool.map(fn,items),1):
            out.extend(part)
            if k%12==0 or k==len(items):print(desc,k,len(items),now(),flush=True)
    return out
def record_cost(jobs):
    return {k:math.fsum(r[k] for r in jobs)/len(jobs) for k in ('J','T','E','U','late','cost_T','cost_E','cost_U')}
def audit(s):
    rows=s.results();data=memory_audit(s,rows)
    assert s.terminal and not s.active and not s.events
    assert data['reward_error']<1e-5 and data['scalar_error']<1e-5 and data['occupied_max']<=2
    assert not any(data[k] for k in ['illegal','dependency','overlap','capacity','unfinished','nonfinite'])
    return rows,data
def tag(uid):
    return dict(uid=uid,case=int(uid[1]),index=int(uid[-4:]))
def take(uid,code,n):
    if not n:return None
    return int(np.random.default_rng(np.random.SeedSequence([42,int(uid[1]),int(uid[-4:]),ord(code)])).integers(n))
