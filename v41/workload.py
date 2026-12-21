"""Only V4.1 v1.0 data. No imports from the archived simulators or policies."""
import hashlib,json,math,gzip
from pathlib import Path
import numpy as np
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n',encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf8'))
C=read(HERE/'settings.json')
assert __debug__ and sha(next((HERE/'spec').glob('*.xlsx')))==C['xlsx_sha256']
TYPES=['T1','T2','T3']
TEMPLATES=['T1','T2P','T2S','T3']
DEV=[dev for dev,x in enumerate(C['devices']) for _ in range(x[0])]
SPEED=[x[1] for x in C['devices']]
POWER=[x[2] for x in C['devices']]
TX=[x[3] for x in C['devices']]
TIER=[0]*5+[1]*5+[2]
CAP=sum(SPEED[d] for d in DEV)
assert len(DEV)==34 and CAP==20.5

def rng(s,index,src,k,stream):
    return np.random.Generator(np.random.PCG64(np.random.SeedSequence([42,s,index,src,k,stream])))
def structure(tp,b):
    if tp=='T1':
        return ['P'+str(i+1) for i in range(b)]+list('AFRD'),[[] for _ in range(b)]+[list(range(b)),[b],[b+1],[b+2]]
    if tp=='T2P':
        return ['P','X']+['G'+str(i+1) for i in range(b)]+['I','Q'],[[],[0]]+[[1] for _ in range(b)]+[list(range(2,b+2)),[b+2]]
    if tp=='T2S':return ['P','S','Q'],[[],[0],[1]]
    assert tp=='T3'
    return ['P']+['A'+str(i+1) for i in range(b)]+['F','Q'],[[]]+[[0] for _ in range(b)]+[list(range(1,b+1)),[b+1]]

def instantiate(tp,b,src,seq,t,streams):
    typ=tp[:2];k=int(typ[1])
    names,pred=structure(tp,b)
    work,vol,entry=streams
    def draw(g,lo,hi):return float(g.uniform(lo,hi))/1000
    nodes=[]
    for i,name in enumerate(names):
        lo,hi,x,y=C['stages'][typ][name[0]]
        nodes.append(dict(name=name,c=draw(work,lo,hi),out=draw(vol,x,y),
                     upload=draw(entry,*C['entry'][typ]) if not pred[i] else 0.,
                     pred=[[p,nodes[p]['out']/(b if (tp=='T2P' and p==1) or (tp=='T3' and p==0) else 1)] for p in pred[i]]))
    return dict(src=src,kind=k,tp=tp,b=b,seq=seq,at=t,D=C['deadline'][k-1],p=C['priority'][k-1],nodes=nodes)
def generate(s,index,force=None):
    jobs=[]
    for src in range(5):
        for k in (1,2,3):
            if force and (force[0]!=src or int(force[1][1])!=k):continue
            flow,tmpl,branches,*others=[rng(s,index,src,k,h) for h in range(6)]
            rate=C['rate'][k-1]*C['multipliers'][s]
            phase=float(flow.uniform(0,1/rate)) if k==1 else 0.
            seq=0;t=0.
            while True:
                if force:t=0.
                elif k==1:t=phase+seq/rate
                else:t+=float(flow.exponential(1/rate))
                if t>=10.:break
                tp=force[1] if force else ('T2P' if tmpl.random()<.75 else 'T2S') if k==2 else 'T'+str(k)
                b=0 if tp=='T2S' else int(branches.integers(3,6) if k==3 else branches.integers(2,5))
                jobs.append(instantiate(tp,b,src,seq,t,others))
                if force:break
                seq+=1
    jobs.sort(key=lambda j:(j['at'],j['src'],j['kind'],j['seq']))
    return jobs

def serialized(s,index,jobs):
    raw=json.dumps(dict(scenario=s,index=index,parameter_sha=C['xlsx_sha256'],jobs=jobs),
            separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()
    return gzip.compress(raw,compresslevel=2,mtime=0)
def snapshot(path,s,index,force=None):
    data=serialized(s,index,generate(s,index,force))
    path.write_bytes(data)
    assert data==serialized(s,index,generate(s,index,force))
    return sha(path)
def load(path,digest):
    data=path.read_bytes()
    assert hashlib.sha256(data).hexdigest()==digest
    x=json.loads(gzip.decompress(data))
    assert x['parameter_sha']==C['xlsx_sha256']
    return x['jobs']
