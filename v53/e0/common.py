"""Frozen runtime bindings. Positional arguments: runtime directory, output directory, evidence directory."""
import sys,os,time,pickle,random,traceback,math,json,hashlib
from concurrent.futures import ProcessPoolExecutor,as_completed
from setup_e0 import Path,sha,table,rows,load,save,HERE,CFG,U,np
RT,OUT,RAW=[Path(t).resolve() for t in sys.argv[1:4]]
lock=load(OUT/'lock.json')
assert sha(HERE/'protocol.json')==lock['protocol'] and sha(OUT/'plan.csv')==lock['plan']
assert sha(OUT/'runtime_hashes.csv')==lock['runtime']
plan=rows(OUT/'plan.csv')
assert [z['uid'] for z in plan]==U and sum(int(z['actions']) for z in plan)==337
assert all(z['part']==CFG['part'][z['uid'][-4:]] for z in plan)
os.environ['IN51']=str(RT/'frozen')
os.environ['OUT51']=str(RAW/'disabled')
sys.path.insert(0,str(RT/'v51'))
import run51 as r
from design import features as frozen_fields
from workload import C,DEV,TIER,SPEED
from state import observe
TOL=CFG['tolerance']
def verify():
    for z in rows(OUT/'runtime_hashes.csv'):assert sha(RT/z['file'])==z['sha256']
    assert all(p.name[:-8] in U for p in (RT/'frozen/inputs').glob('*.json.gz'))
def enc(x):return (json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
def digest(b):return hashlib.sha256(b).hexdigest()
def init():
    random.seed(CFG['seed']);np.random.seed(CFG['seed'])
def rng_hash():return digest(pickle.dumps((random.getstate(),np.random.get_state()),5))
def proof(s,u,b):
    jj,p=r.proof(s,u,b)
    assert not any(p[k] for k in ('illegal','dependency','overlap','capacity','unfinished','nonfinite'))
    assert s.terminal and not s.events and not s.ready and not s.active and not any(s.count)
    assert p['reward_error']<=TOL['reward_abs'] and p['scalar_error']<=TOL['cost_abs']
    assert all(row['job']==i for i,row in enumerate(jj)) and len(jj)==len(s.jobs)
    return jj,p
def same(a,b):
    assert vars(a)==vars(b) and a.results()==b.results()
def run_workers(stage,work):
    verify();RAW.mkdir(exist_ok=True,parents=True)
    print(stage,'start',time.strftime('%Y-%m-%dT%H:%M:%S%z'),flush=True)
    errors=0
    with ProcessPoolExecutor(CFG[stage+'_workers']) as pool:
        fs={pool.submit(work,z):z['uid'] for z in plan}
        for f in as_completed(fs):
            try:print(fs[f],f.result(),flush=True)
            except Exception:
                errors+=1;print('FAILED',fs[f],traceback.format_exc().replace(str(RT.parent.parent),'.').replace(str(HERE),'<e0>').replace(str(Path.home()),'<home>'),flush=True)
    verify()
    print(stage,'end',time.strftime('%Y-%m-%dT%H:%M:%S%z'),'failed windows:',errors,flush=True)
    assert errors==0
