"""Build an isolated V5.1 tree, using only the 24 selected inputs and archived EDF controls."""
from common import *
import subprocess,shutil
def main(w,o,z1,z2):
    assert sha(z1)==P['V51'] and sha(z2)==P['V42']
    assert read(ROOT/'v53/e11a/protocol.json')['sample']==P['windows']
    assert [r['uid'] for r in rows(E/'windows.csv')]==U
    rt=w/'runtime';rt.mkdir(parents=True,exist_ok=False);o.mkdir(parents=True,exist_ok=True)
    assert shutil.disk_usage(w).free>3*2**30
    selected=[];materials=[]
    def record(path,origin,h):materials.append(dict(path=path,origin=origin,sha256=h))
    with zipfile.ZipFile(z1) as z:
        root='HGAT_V51/'
        hashes={s.split('  ',1)[1]:s[:64] for s in z.read(root+'SHA256SUMS.txt').decode('utf-8-sig').splitlines()}
        for r in rows(E/'runtime_hashes.csv'):
            f=r['path']
            if r['origin']!='V5.1' or (f.startswith('results/') and f!='results/baseline_audit.csv'):continue
            if f.startswith(('frozen/inputs/','frozen/G2/')):assert any(u in f for u in U)
            p=rt/f;assert p.resolve().is_relative_to(rt.resolve())
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(root+f))
            assert sha(p)==r['sha256']==hashes[f],f
            if f.endswith('.py') or f=='v41/settings.json':assert sha(ROOT/f)==sha(p)
            record(f,'V5.1',sha(p))
    subprocess.run([sys.executable,str(rt/'v43/restore_specs.py'),str(z2)],check=True)
    for ext in ['xlsx','docx']:
        p,=(rt/'v41/spec').glob('*.'+ext);assert sha(p)==read(rt/'v41/settings.json')[ext+'_sha256']
        record(p.relative_to(rt).as_posix(),'V4.2',sha(p))
    for d in [ROOT/'v53/e0',ROOT/'v53/e1']:
        for p in sorted(d.glob('*')):
            if p.is_file():
                assert p.read_text('utf-8-sig').strip()
                record(p.relative_to(ROOT).as_posix(),'history',sha(p))
    for p in [ROOT/'v53/e11a/protocol.json',E/'windows.csv',E/'runtime_hashes.csv',E/'E1.1-A专项诊断报告.md']:
        assert p.read_text('utf-8-sig').strip();record(p.relative_to(ROOT).as_posix(),'history',sha(p))
    for k in ('protocol.json','policy.py','common.py','prepare.py','tests.py','execute.py','analysis.py'):
        record('v54/p1/'+k,'locked',sha(V/k))
    r=boot(w);a={v['uid']:v for v in rows(rt/'results/baseline_audit.csv') if v['uid'] in U}
    for u in U:
        jobs=r.input_jobs(u)
        for j in jobs:
            nodes=j['nodes'];parents=set()
            for k,v in enumerate(nodes):
                assert all(0<=p<k for p,mb in v['pred'])
                parents.update(p for p,mb in v['pred'])
            assert set(range(len(nodes)))-parents=={len(nodes)-1}
        x,b=r.history(u)
        assert len(jobs)==len(b) and len(x['actions'])==sum(len(j['nodes']) for j in jobs)
        assert r.H[u]['input']==a[u]['input']==next(v['input_sha'] for v in rows(E/'windows.csv') if v['uid']==u)
        for c in C:
            selected.append(dict(**ident(u,c),order=U.index(u)%6+1,jobs=len(jobs),nodes=len(x['actions']),input_sha=a[u]['input'],
                             baseline_trace_sha=r.H[u]['trace'],baseline_jobs_sha=r.H[u]['jobs_sha']))
    assert len(selected)==192 and sum(v['phase']=='pilot' for v in selected)==32
    table(o/'runtime_hashes.csv',materials);table(o/'sample_manifest.csv',selected)
    dump(o/'environment.json',dict(base=P['base'],os=platform.platform(),processor=platform.processor(),logical_cpu=os.cpu_count(),
         python=platform.python_version(),numpy=np.__version__,seed=42,workers=8,hashseed=os.environ.get('PYTHONHASHSEED'),
         single_thread_libraries=True,assertions=__debug__,V51=sha(z1),V42=sha(z2),scenario='historical development only'))
    dump(o/'prelock.json',{n:sha(o/n) for n in ('sample_manifest.csv','runtime_hashes.csv')})
    frozen(w,o);log('prepared',len(U),'windows',len(selected),'policy-window pairs',len(materials),'hashes')
if __name__=='__main__':main(*(Path(v).resolve() for v in sys.argv[1:]))
