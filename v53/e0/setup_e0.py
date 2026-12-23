"""Build a new, isolated execution tree. No edits to frozen code, no parameter bypass."""
from pathlib import Path
import sys,hashlib,json,zipfile,subprocess,platform,csv,io
import numpy as np
HERE=Path(__file__).resolve().parent
CFG=json.loads((HERE/'protocol.json').read_text('utf8'))
U=CFG['uid']
assert __debug__ and U==[f'S{l}_{i}' for l in range(4) for i in (4000,4001,4002)]
def sha(p):
    with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def save(p,x):p.write_bytes((json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode())
def load(p):return json.loads(p.read_text('utf-8-sig'))
def table(p,rows):
    with p.open('w',encoding='utf-8-sig',newline='') as h:
        w=csv.DictWriter(h,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def rows(p):
    with p.open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def setup(archive,review,rt,out):
    assert sha(archive)==CFG['v51'] and sha(review)==CFG['v42']
    rt.mkdir(parents=True,exist_ok=False);out.mkdir(parents=True,exist_ok=True)
    hashes=[]
    with zipfile.ZipFile(archive) as z:
        root='HGAT_V51/'
        listed={s.split('  ',1)[1]:s[:64] for s in z.read(root+'SHA256SUMS.txt').decode('utf-8-sig').splitlines()}
        assert not any(n.startswith('v41/spec/') and n.endswith('.xlsx') for n in listed)
        paths=list(json.loads(z.read(root+'v51/protocol.json'))['sources'])+['v51/protocol.json','v51/run51.py','v51/replay51.py','frozen/audit.csv','frozen/inputs.csv','frozen/windows.csv','results/states.csv','results/branches.csv']
        for u in U:paths.extend([f'frozen/inputs/{u}.json.gz',f'frozen/G2/{u}/jobs.csv.gz',f'frozen/G2/{u}/trace.npz'])
        for path in paths:
            target=rt/path
            assert target.resolve().is_relative_to(rt.resolve())
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(z.read(root+path))
            assert sha(target)==listed[path]
            hashes.append(dict(file=path,bytes=target.stat().st_size,sha256=listed[path],origin='V5.1'))
        save(out/'archive_index.json',{'V5.1':sorted(listed),'V4.2_spec':sorted(n for n in zipfile.ZipFile(review).namelist() if '/v41/spec/' in n)})
    print('V5.1 spec/*.xlsx missing in original. Recovering from SHA-verified V4.2 review into runtime copy.',flush=True)
    subprocess.run([sys.executable,str(rt/'v43/restore_specs.py'),str(review)],check=True)
    settings=load(rt/'v41/settings.json')
    for ext in ['xlsx','docx']:
        f=next((rt/'v41/spec').glob('*.'+ext))
        assert sha(f)==settings[ext+'_sha256']
        hashes.append(dict(file=f.relative_to(rt).as_posix(),bytes=f.stat().st_size,sha256=sha(f),origin='V4.2'))
    table(out/'runtime_hashes.csv',hashes)
    data=rows(rt/'results/states.csv');plan=[]
    for u in U:
        sub=[z for z in data if z['uid']==u and 2<=int(z['legal_pairs'])<=48]
        r=min(sub,key=lambda z:(int(z['ready_jobs'])==1,int(z['step'])))
        plan.append(dict(uid=u,part=CFG['part'][u[-4:]],step=int(r['step']),v51_sid=r['sid'],
                    actions=int(r['legal_pairs']),jobs_ready=int(r['ready_jobs'])))
    table(out/'plan.csv',plan)
    save(out/'lock.json',dict(protocol=sha(HERE/'protocol.json'),plan=sha(out/'plan.csv'),runtime=sha(out/'runtime_hashes.csv'),
        python=platform.python_version(),numpy=np.__version__,os=sys.platform,arch=platform.machine(),assertions=__debug__,holdout_access=0))
    print('Locked',len(plan),'development windows,',sum(z['actions'] for z in plan),'dispatches incl. reference')
if __name__=='__main__':setup(*[Path(z).resolve() for z in sys.argv[1:]])
