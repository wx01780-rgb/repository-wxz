"""V5.3 E1 utilities. The frozen E0 and V5.1 trees are read-only."""
from pathlib import Path
from collections import defaultdict, Counter
import csv,sys,os,math,hashlib,json,time,random
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
OLD=ROOT/'v53/e0'
E0=ROOT/'results/v5.3/e0'
U=[f'S{s}_{i}' for s in range(4) for i in range(4000,4024)]
assert __debug__
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def digest(b):return hashlib.sha256(b).hexdigest()
def binary(z):return (json.dumps(z,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(',',':'))+'\n').encode()
def read(p):return json.loads(p.read_text('utf-8-sig'))
def save(p,z):p.write_bytes((json.dumps(z,indent=2,ensure_ascii=False,allow_nan=False)+'\n').encode())
def rows(p):
    with p.open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def table(p,data):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0]),lineterminator='\n');w.writeheader();w.writerows(data)
def grouped(data,k):
    g=defaultdict(list)
    for x in data:g[x[k]].append(x)
    return g
def log(*args):print(time.strftime('%Y-%m-%dT%H:%M:%S%z'),*args,flush=True)
def folds():
    plan={}
    for s in range(4):
        order=list(range(4003,4024))
        random.Random(42+s).shuffle(order)
        for j,i in enumerate(order):plan[f'S{s}_{i}']=(j+3*(s%2))%6
    assert set(Counter(plan.values()).values())=={14}
    return plan
def manifest(out):
    files=[f for f in sorted(out.rglob('*')) if f.is_file() and f.name!='input_lock.csv']
    table(out/'input_lock.csv',[dict(path=f.relative_to(out).as_posix(),sha256=sha(f),bytes=f.stat().st_size) for f in files])
def validate(out):
    p=read(HERE/'protocol.json')
    assert sha(out/'input_lock.csv')==p['data_lock']
    for z in rows(out/'input_lock.csv'):assert sha(out/z['path'])==z['sha256'],z
    return p
