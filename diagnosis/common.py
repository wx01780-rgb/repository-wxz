"""Read-only input handling. Each invocation creates its own evidence directory."""
import csv,hashlib,json,os,sys,subprocess,traceback
from datetime import datetime
from pathlib import Path
import numpy as np,torch,scipy
HERE=Path(__file__).resolve().parent
BASE=HERE.parent/'HGAT-PPO_Reproduction_V3.0'
sys.path.insert(0,str(BASE))
from source.model import Env,Instance,C
from source.train import deterministic
from source.network import Joint
TAG='HGAT-PPO_M5N5'
R=BASE/'results'
TRAIN=R/'training'/TAG
meta=json.loads((R/'runs'/(TAG+'.json')).read_text(encoding='utf8'))
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def rows(path):
    return [json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]
def tests(method):
    return rows(R/'raw'/(method+'_M5N5')/'M5N5.jsonl')
def git(*args):
    return subprocess.check_output(['git',*args],cwd=HERE,text=True,encoding='utf8').strip()
def clean(obj):
    if isinstance(obj,np.generic):return obj.item()
    if isinstance(obj,np.ndarray):return obj.tolist()
    raise TypeError(type(obj))
def save(name,data):
    (OUT/(name+'.json')).write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False,default=clean)+'\n',encoding='utf8')
def table(name,data):
    with (OUT/(name+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
        w=csv.DictWriter(f,fieldnames=list(data[0])+['diagnosis_commit','training_commit','seed'])
        w.writeheader()
        for r in data:w.writerow(dict(r,diagnosis_commit=HEAD,training_commit=meta['commit'],seed=42))
def loadnet(step):
    rel=f'checkpoints/{TAG}/update_{step:04d}.pt'
    assert sha(BASE/rel)==dict(meta['checkpoints'])[rel]
    ck=torch.load(BASE/rel,map_location='cpu',weights_only=True)
    assert ck['commit']==meta['commit'] and ck['updates']==step
    net=Joint()
    net.load_state_dict(ck['model'])
    return net.eval()
def run(label,fn):
    global HEAD,OUT
    HEAD=git('rev-parse','HEAD')
    if git('status','--porcelain','--untracked-files=no','--','../HGAT-PPO_Reproduction_V3.0','.') or git('diff','801a359','HEAD','--','../HGAT-PPO_Reproduction_V3.0'):
        raise RuntimeError('Tracked source differs from committed audit inputs')
    assert os.environ.get('PYTHONHASHSEED')=='42' and C['seed']==42
    deterministic()
    OUT=HERE/'evidence'/label
    if OUT.exists():OUT=OUT.with_name(label+'_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
    OUT.mkdir(parents=True,exist_ok=False)
    start=dict(label=label,diagnosis_commit=HEAD,training_commit=meta['commit'],branch=git('branch','--show-current'),
        seed=42,start=datetime.now().astimezone().isoformat(),command='python '+Path(sys.argv[0]).name,
        python=sys.version,numpy=np.__version__,torch=str(torch.__version__),scipy=scipy.__version__,
        threads=torch.get_num_threads(),config_sha=sha(BASE/'configs/paper.json'),graph_sha=sha(BASE/'configs/daggen.bits'),
        scripts={p.name:sha(p) for p in sorted(HERE.glob('*.py'))},updates_performed=0)
    save('run',start)
    try:
        assert meta['config_sha']==start['config_sha'] and meta['graph_sha']==start['graph_sha']
        result=fn()
        save('summary',dict(**result,diagnosis_commit=HEAD,training_commit=meta['commit'],seed=42))
        start['status']='passed'
        print(json.dumps(result,default=clean,ensure_ascii=False)[:3600])
    except BaseException:
        start.update(status='failed',traceback=traceback.format_exc())
        raise
    finally:
        start.update(end=datetime.now().astimezone().isoformat(),outputs={p.name:sha(p) for p in OUT.iterdir() if p.name!='run.json'})
        save('run',start)
