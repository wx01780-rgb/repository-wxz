from pathlib import Path
import os,sys,json,math,hashlib,time,platform,struct,zipfile,gzip,csv,traceback
from collections import defaultdict,Counter
import numpy as np
V=Path(__file__).resolve().parent; ROOT=V.parents[1]
E=ROOT/'results/v5.3/e11a'
def read(p):return json.loads(p.read_text('utf-8-sig'))
def dump(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(x):return hashlib.sha256(x).hexdigest()
def log(*a):print(time.strftime('%Y-%m-%dT%H:%M:%S%z'),*a,flush=True)
def rows(p):
    with (gzip.open(p,'rt',encoding='utf-8-sig') if p.suffix=='.gz' else p.open(encoding='utf-8-sig')) as f:
        return list(csv.DictReader(f))
def table(p,x,keys=None):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=keys or list(x[0]),lineterminator='\n')
        w.writeheader();w.writerows(x)
def group(x,k):
    z=defaultdict(list)
    for r in x:z[r[k]].append(r)
    return z
def check(x,y):
    assert math.isfinite(x) and math.isfinite(y) and abs(x-y)<=1e-8+1e-10*max(abs(x),abs(y)),(x,y)
    return abs(x-y)
def avg(seq):
    a=list(seq);return math.fsum(a)/len(a)
def stamp(a):return digest(np.asarray(a,dtype='<f8').tobytes())
def quant(ns):
    x=np.asarray(ns,dtype=float)/1000.
    q=np.quantile(x,[.5,.95,1])
    return dict(p50_us=q[0],p95_us=q[1],max_us=q[2],mean_us=x.mean(),online_s=x.sum()/1e6)
def args():
    w,o=[Path(v).resolve() for v in sys.argv[1:3]]
    return w,o
P=read(V/'protocol.json')
U=[f'S{l}_{j}' for l,ls in enumerate(P['windows']) for j in ls]
C=P['configs']
assert __debug__ and len(set(U))==24 and len(C)==8 and all(4003<=int(u[3:])<=4023 for u in U)
def ident(u,c):
    task,res,lam=C[c]
    return dict(uid=u,load=u[:2],config=c,task=task,core_rule=res,lambda_value=lam if lam is not None else '',phase='pilot' if U.index(u)%6==0 else 'remaining')
def frozen(w,o):
    for r in rows(o/'runtime_hashes.csv'):
        p=(w/'runtime' if r['origin'] in ('V5.1','V4.2') else ROOT)/r['path']
        assert sha(p)==r['sha256'],p.name
    for k,v in read(o/'prelock.json').items():assert sha(o/k)==v,k
def boot(w):
    rt=w/'runtime'
    os.environ['IN51']=str(rt/'frozen');os.environ['OUT51']=str(rt/'results')
    sys.path.insert(0,str(rt/'v51'))
    import run51
    assert run51.Environment.__module__=='engine'
    return run51
