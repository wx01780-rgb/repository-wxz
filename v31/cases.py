"""Reconstruct default-size V3 graph and attribute inputs from explicit slots."""
from shared import *
from source.model import BANK,N,rates,validate

def case(slot,jump,shift):
    d=Instance.__new__(Instance)
    m,e=d.scale=(5,5)
    d.m=m;d.n=n=m*N
    d.owner=np.arange(n)//N
    d.g=np.zeros((n,n),bool)
    for j in range(m):
        sl=slice(j*N,(j+1)*N)
        d.g[sl,sl]=BANK[20*slot+shift+j]
    validate(d.g)
    d.pred=[np.flatnonzero(x).tolist() for x in d.g.T]
    d.succ=[np.flatnonzero(x).tolist() for x in d.g]
    d.exit=~d.g.any(1)
    d.release=np.full(m,float(C['release']))
    rng=np.random.Generator(np.random.PCG64(42).jumped(jump))
    d.prog=rng.uniform(*C['program_MB'],n);d.out=rng.uniform(*C['output_MB'],n)
    workload=rng.uniform(*C['cycles_G'],(n,1))*1e9
    d.cycles=workload*np.column_stack([np.ones(n),rng.uniform(*C['factors'],(n,2))])
    d.oa=rng.random(n)>=C['local_probability']
    d.dvtype=np.repeat(np.arange(3),[m,e,1])
    d.dev=np.repeat(np.arange(m+e+1),np.asarray(C['cores'])[d.dvtype])
    d.q=len(d.dev);d.tier=d.dvtype[d.dev]
    half=C['coverage_square_m']/2
    d.xy=np.vstack([rng.uniform(-half,half,(m+e,2)),[0.,0.]])
    d.power=10**((np.asarray(C['dBm'])[d.dvtype]-30)/10)
    d.rate=rates(d.xy,d.power);d.prepare()
    return d
def holdout(k):
    assert 0<=k<30
    return case(1900+k,5001+k,15)
def check_split():
    manifests=[read(p) for p in (ROOT/'results/runs').glob('*.json')]
    used=set()
    for rec in manifests:
        for i in range(rec.get('episodes',0)):
            used.update(range(20*i,20*i+rec['scale'][0]))
    used.update(range(2000*20,len(BANK)))
    used_hash={hashlib.sha256(BANK[j].tobytes()).hexdigest() for j in used}
    new=[];hashes=set();old=set()
    for path in (ROOT/'results').glob('raw/*/*.jsonl'):
        for r in lines(path):old.add(r['input_sha'])
    for path in (ROOT/'results').glob('training/*/episodes.jsonl'):
        for r in lines(path):old.add(r['input_sha'])
    for k in range(5):old.add(Instance('val',k).digest)
    for k in range(30):
        d=holdout(k)
        assert case(2005+k,2006+k,0).digest==Instance('test',k).digest
        assert d.digest not in old and d.digest not in hashes
        hashes.add(d.digest)
        first=20*(1900+k)+15
        assert all(i not in used for i in range(first,first+5))
        new.append(dict(instance=k,bank_first=first,bank_last=first+4,jump=5001+k,input_sha=d.digest,
                  graph_sha=hashlib.sha256(d.g.tobytes()).hexdigest(),
                  same_graph_patterns=sum(hashlib.sha256(BANK[j].tobytes()).hexdigest() in used_hash for j in range(first,first+5))))
    return new
