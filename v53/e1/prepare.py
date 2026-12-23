"""Recover the original parameters using the original restore_specs and SHA assertions."""
from core import *
import subprocess,zipfile,platform
def setup(pack,review,rt,out):
    c=read(OLD/'protocol.json')
    assert sha(pack)==c['v51'] and sha(review)==c['v42']
    for z in rows(E0/'evidence_sha256.csv'):assert sha(ROOT/z['path'])==z['sha256']
    assert 'E0通过' in (E0/'E0审查报告.md').read_text('utf8')
    assert 'PASS archived vs rerun' in (E0/'logs/repro.log').read_text('utf8')
    for p in [rt,out]:p.mkdir(parents=True,exist_ok=False)
    files=[]
    with zipfile.ZipFile(pack) as z:
        pre='HGAT_V51/'
        index={s.split('  ',1)[1]:s[:64] for s in z.read(pre+'SHA256SUMS.txt').decode('utf-8-sig').splitlines()}
        proto=json.loads(z.read(pre+'v51/protocol.json'))
        assert proto['windows']==U
        paths=list(proto['sources'])+['v51/protocol.json','v51/run51.py','v51/replay51.py']
        paths+=['frozen/'+n for n in ['audit.csv','windows.csv','inputs.csv']]
        paths+=['results/'+n for n in ['states.csv','candidates.csv','catalog.csv','audit.csv','branches.csv','baseline.csv','qa.json','population.csv','plan.json']]
        for u in U:
            paths.extend([f'frozen/inputs/{u}.json.gz',f'frozen/G2/{u}/jobs.csv.gz',f'frozen/G2/{u}/trace.npz',f'results/traces/{u}.bin'])
        for name in dict.fromkeys(paths):
            p=rt/name
            assert p.resolve().is_relative_to(rt.resolve()) and not any(str(j) in p.name.split('.')[0].split('_') for j in range(5000,5024))
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(pre+name))
            assert sha(p)==index[name]
            files.append(dict(path=name,sha256=sha(p),origin='V5.1'))
    subprocess.run([sys.executable,str(rt/'v43/restore_specs.py'),str(review)],check=True)
    for ext in ('xlsx','docx'):
        p=next((rt/'v41/spec').glob('*.'+ext))
        assert sha(p)==read(rt/'v41/settings.json')[ext+'_sha256']
        files.append(dict(path=p.relative_to(rt).as_posix(),sha256=sha(p),origin='V4.2'))
    table(out/'inputs.csv',files)
    assert set(read(rt/'v50/protocol.json')['windows'])==set(U)-set(proto['windows_without_pilot'])
    e0=set(c['uid']);pilot=set(read(rt/'v50/protocol.json')['windows'])
    assert len(e0)==12 and len(pilot)==8 and pilot<=e0 and set(U)-e0==set(folds())
    parts=[]
    for u in U:
        parts.append(dict(uid=u,load=u[:2],pilot=int(u in pilot),e0=int(u in e0),outer=folds().get(u,-1),
          usage='audit_only' if u in e0 else 'sixfold',reason='V5.0+E0' if u in pilot else 'E0' if u in e0 else ''))
    table(out/'windows.csv',parts)
    save(out/'source.json',dict(V51=c['v51'],V42=c['v42'],E0_manifest=sha(E0/'evidence_sha256.csv'),
         E0_head='d78338258ab61699d29f6501608440550a6d9ef8',V51_base=c['base'],v51_qa=read(rt/'results/qa.json')))
    log('INPUT PASS',len(files),'verified files. 96 development windows, 12 audit-only, 84 in CV.')
if __name__=='__main__':setup(*[Path(t).resolve() for t in sys.argv[1:]])
