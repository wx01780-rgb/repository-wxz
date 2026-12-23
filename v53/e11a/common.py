from pathlib import Path
from collections import defaultdict,Counter
import os,sys,csv,json,math,hashlib,time,gzip,zlib,struct,platform,ctypes
import numpy as np
V=Path(__file__).resolve().parent;ROOT=V.parents[1];E=ROOT/'results/v5.3/e1'
def load(p):return json.loads(p.read_text('utf-8-sig'))
def dump(p,d):p.write_bytes((json.dumps(d,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def rows(f):
    with f.open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def table(f,data,keys=None):
    with f.open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=keys or list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def log(*a):print(time.strftime('%Y-%m-%dT%H:%M:%S%z'),*a,flush=True)
def group(rs,key):
    d=defaultdict(list)
    for r in rs:d[r[key]].append(r)
    return d
P=load(V/'protocol.json')
U={f'S{l}_{j}':k+1 for l,ids in enumerate(P['sample']) for k,j in enumerate(ids)}
assert __debug__ and len(U)==24 and all(4003<=int(u[-4:])<=4023 for u in U)
def equal(a,b):return abs(a-b)<=1e-8+1e-10*max(abs(a),abs(b))
def check(a,b):
    assert equal(a,b),(a,b)
    return abs(a-b)
def split(u):return 'discovery' if U[u]<=3 else 'internal'
def key(u):return dict(uid=u,load=u[:2],sample=split(u))
def act(z):return tuple(int(z[k]) for k in ('job','node','core'))
def label(x):return '-'.join(map(str,x))
def number():
    if os.name=='nt':
        import ctypes as c
        mem=(c.c_ulonglong*8)();mem[0]=c.sizeof(mem)
        if c.windll.kernel32.GlobalMemoryStatusEx(c.byref(mem)):return round(mem[1]/2**30,2)
    return None
def peak():
    if os.name=='nt':
        from ctypes import windll,byref,sizeof,c_size_t
        m=(c_size_t*12)();m[0]=sizeof(m)
        if windll.psapi.GetProcessMemoryInfo(ctypes.c_void_p(-1),byref(m),sizeof(m)):return round(m[1]/2**20,1)
    return None
def setup_args():
    w,o=[Path(s).resolve() for s in sys.argv[1:3]]
    lock=load(o/'lock.json')
    for f,x in lock.items():
        assert sha((V if f.endswith('.json') else o)/f)==x,f
    return w,o
