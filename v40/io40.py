from industry import *
import csv,datetime,os,subprocess,traceback,platform
def git(*args):return subprocess.check_output(['git',*args],cwd=HERE,text=True,encoding='utf8').strip()
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def now():return datetime.datetime.now().astimezone().isoformat()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def clean(o):
    if isinstance(o,np.generic):return o.item()
    if isinstance(o,np.ndarray):return o.tolist()
    raise TypeError(str(type(o)))
def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,default=clean,allow_nan=False,indent=2)+'\n',encoding='utf8')
def put(p,d):
    with p.open('a',encoding='utf8') as f:f.write(json.dumps(d,ensure_ascii=False,default=clean,allow_nan=False)+'\n')
def lines(p):return [json.loads(s) for s in p.read_text(encoding='utf8').splitlines()]
def csvout(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=[*rows[0],'run_commit','seed'])
        w.writeheader()
        for r in rows:w.writerow(dict(r,run_commit=HEAD,seed=42))
def start(name,fn):
    global HEAD
    import torch
    from source.train import deterministic
    deterministic()
    assert __debug__ and P['seed']==42 and os.environ.get('PYTHONHASHSEED')=='42'
    assert sha(REPO/P['source'])==P['sha']
    assert not git('diff','88c912c','HEAD','--','../environment','../configs','../HGAT-PPO_Reproduction_V3.0','../v31')
    assert not git('status','--porcelain','--untracked-files=no')
    HEAD=git('rev-parse','HEAD')
    out=HERE/'runs'/name
    out.mkdir(parents=True,exist_ok=False)
    meta=dict(commit=HEAD,branch=git('branch','--show-current'),name=name,source='88c912c',seed=42,start=now(),status='running',
      command='python '+' '.join([Path(sys.argv[0]).name]+sys.argv[1:]),protocol=sha(HERE/'protocol.json'),E2=P['sha'],
      torch=str(torch.__version__),python=sys.version,numpy=np.__version__,platform=platform.platform(),threads=torch.get_num_threads())
    save(out/'run.json',meta)
    try:
        r=fn(out,meta)
        save(out/'summary.json',dict(**r,commit=HEAD,seed=42))
        meta.update(status='passed')
        print(name,str(r)[:850],flush=True)
    except BaseException:
        meta.update(status='failed',traceback=traceback.format_exc());raise
    finally:
        meta.update(finish=now(),files={f.relative_to(out).as_posix():sha(f) for f in out.rglob('*') if f.is_file() and f!=out/'run.json'})
        save(out/'run.json',meta)
