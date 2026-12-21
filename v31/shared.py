from pathlib import Path
import csv,json,hashlib,os,sys,subprocess,traceback,time,platform
from datetime import datetime
import numpy as np,torch,scipy
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent/'HGAT-PPO_Reproduction_V3.0'
sys.path.insert(0,str(ROOT))
from source.model import C,Env,Instance
from source.network import Joint,collate
from source.train import deterministic, sample, optimize
from source.features import observe
TAG='HGAT-PPO_M5N5'
BASE=ROOT/'checkpoints'/TAG
ORIG=json.loads((ROOT/'results/runs'/f'{TAG}.json').read_text(encoding='utf8'))
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def now():return datetime.now().astimezone().isoformat()
def git(*args):return subprocess.check_output(['git',*args],cwd=HERE,text=True,encoding='utf8').strip()
def jsonable(x):
    if isinstance(x,np.generic):return x.item()
    if isinstance(x,np.ndarray):return x.tolist()
    raise TypeError(str(type(x)))
def save(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=jsonable,allow_nan=False)+'\n',encoding='utf8')
def read(p):return json.loads(p.read_text(encoding='utf8'))
def lines(p):return [json.loads(l) for l in p.read_text(encoding='utf8').splitlines()]
def append(p,r):
    with p.open('a',encoding='utf8') as f:f.write(json.dumps(r,default=jsonable,allow_nan=False)+'\n')
def table(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0])+['git_commit','seed']);w.writeheader()
        for r in rows:w.writerow(dict(r,git_commit=HEAD,seed=42))
def original(step=1800):
    p=BASE/f'update_{step:04d}.pt'
    assert sha(p)==dict(ORIG['checkpoints'])[p.relative_to(ROOT).as_posix()]
    m=Joint()
    m.load_state_dict(torch.load(p,weights_only=True,map_location='cpu')['model'])
    return m.eval()
def run(name,fn):
    global HEAD
    deterministic()
    assert os.environ['PYTHONHASHSEED']=='42' and C['seed']==42 and sha(ROOT/'configs/paper.json')==ORIG['config_sha']
    assert sha(ROOT/'configs/daggen.bits')==ORIG['graph_sha']
    HEAD=git('rev-parse','HEAD')
    assert not git('diff','e35c900','HEAD','--','../HGAT-PPO_Reproduction_V3.0','../diagnosis')
    assert not git('status','--porcelain','--untracked-files=no','--','../HGAT-PPO_Reproduction_V3.0','.')
    out=HERE/'runs'/name
    if out.exists():out=out.with_name(name+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    out.mkdir(parents=True,exist_ok=False)
    info=dict(name=name,commit=HEAD,branch=git('branch','--show-current'),start=now(),seed=42,base_commit=ORIG['commit'],
        command='python '+' '.join([Path(sys.argv[0]).name]+sys.argv[1:]),source={p.name:sha(p) for p in HERE.glob('*.py')},
        config_sha=ORIG['config_sha'],graph_sha=ORIG['graph_sha'],torch=str(torch.__version__),scipy=scipy.__version__,
        python=sys.version,numpy=np.__version__,platform=platform.platform(),threads=torch.get_num_threads(),status='running')
    save(out/'run.json',info)
    try:
        result=fn(out,info)
        save(out/'summary.json',dict(commit=HEAD,seed=42,**result))
        info['status']='passed'
        print(name,json.dumps(result,default=jsonable,ensure_ascii=False)[:2700],flush=True)
    except BaseException:
        info.update(status='failed',error=traceback.format_exc());raise
    finally:
        info.update(end=now(),files={p.relative_to(out).as_posix():sha(p) for p in out.rglob('*') if p.is_file() and p!=out/'run.json'})
        save(out/'run.json',info)
