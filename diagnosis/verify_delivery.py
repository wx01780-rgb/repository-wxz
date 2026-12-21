"""Verify a delivery and fully restore both bundles in new directories. Standard library and Git."""
from pathlib import Path
import hashlib,json,subprocess,sys,zipfile,datetime,os
def sha(data):return hashlib.sha256(data).hexdigest()
def manifest(p):
    return {line[66:]:line[:64] for line in p.read_text(encoding='utf-8-sig').splitlines() if line}
def git(at,*args):
    cmd=['git','-c','core.autocrlf=false','-c','core.longpaths=true','-c','core.quotepath=false',*map(str,args)]
    r=subprocess.run(cmd,cwd=at,capture_output=True)
    if r.returncode:raise RuntimeError((cmd,r.stderr.decode('utf8','replace')))
    return r.stdout.decode('utf8').strip()
def refs(repo):
    return dict(x.split(' ',1) for x in git(repo,'for-each-ref','--format=%(refname) %(objectname)').splitlines())
def history(repo,*heads):
    return sorted(git(repo,'rev-list','--parents',*heads).splitlines())
def restore(root,out,label,expected):
    backup=root/'backup';bundle=backup/(label+'.bundle')
    mirror=out/(label+'.git');tree=out/(label+'_checkout')
    git(out,'clone','--mirror',bundle,mirror)
    git(mirror,'bundle','verify',bundle)
    # A bundle lists the object ID of a symbolic ref. Recreate its symbolic form in the restored mirror only.
    for name,target in expected['symrefs'].items():
        assert git(mirror,'rev-parse',name)==git(mirror,'rev-parse',target)
        git(mirror,'symbolic-ref',name,target)
    assert refs(mirror)==expected['refs']
    assert history(mirror,'--all')==expected['history']
    assert git(mirror,'rev-parse','HEAD')==expected['head']
    assert git(mirror,'rev-parse','HEAD^{tree}')==expected['tree']
    git(mirror,'fsck','--full','--strict')
    git(mirror,'worktree','add','--detach',tree,expected['head'])
    git(tree,'diff','--exit-code',expected['head'],'--')
    original=manifest(backup/'original_V3.sha256')
    count=0
    with zipfile.ZipFile(backup/'original_V3.zip') as z:
        assert len(z.namelist())==len(original) and set(z.namelist())==set(original)
        for name,digest in original.items():
            p=(tree/name).resolve()
            if not p.is_relative_to(tree/'HGAT-PPO_Reproduction_V3.0') or ':' in name:raise ValueError('unexpected archive member')
            raw=z.read(name)
            assert sha(raw)==digest
            if not p.exists():
                p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('xb') as f:f.write(raw)
                count+=1
            assert sha(p.read_bytes())==digest,name
    assert not git(tree,'status','--porcelain')
    results=tree/'HGAT-PPO_Reproduction_V3.0'/'results'
    weights=0;experiments=0;outputs=0;trajectories=0
    for p in (results/'runs').glob('*.json'):
        m=json.loads(p.read_text(encoding='utf8'))
        assert m['seed']==42 and m['status']=='complete'
        assert git(tree,'rev-parse',m['commit'])==m['commit']
        experiments+=1
        for name,value in m.get('checkpoints',[]):
            assert sha((results.parent/name).read_bytes())==value
            weights+=1
    for p in (results/'raw').glob('*/*.jsonl'):
        trajectories+=sum(1 for line in p.read_text(encoding='utf8').splitlines() if line.strip())
    assert (weights,experiments,trajectories)==(198,21,4320)
    runs=[]
    for p in sorted((tree/'diagnosis'/'evidence').glob('*/run.json')):
        r=json.loads(p.read_text(encoding='utf8'))
        assert r['status']=='passed' and r['seed']==42 and r['updates_performed']==0
        git(tree,'merge-base','--is-ancestor',r['diagnosis_commit'],'HEAD')
        for name,v in r['outputs'].items():
            assert sha((p.parent/name).read_bytes())==v
            outputs+=1
        for name,v in r['scripts'].items():
            assert sha((tree/'diagnosis'/name).read_bytes())==v
        runs.append(r['diagnosis_commit'])
    assert len(runs)==(4 if label=='after' else 0)
    return dict(bundle=bundle.name,sha256=sha(bundle.read_bytes()),head=expected['head'],tree=expected['tree'],
                refs=refs(mirror),commits=len(expected['history']),history_parent_graph_match=True,fsck='passed',
                original_files=len(original),supplemented_files=count,weights=weights,run_manifests=experiments,
                trajectories=trajectories,diagnostic_commits=runs,verified_outputs=outputs,clean=True)
def main():
    if not __debug__:raise RuntimeError('Use Python without -O')
    root=Path(sys.argv[1]).resolve();out=Path(sys.argv[2]).resolve()
    if out.is_relative_to(root):raise ValueError('Choose a new verification directory outside the delivery')
    inventory=root/'SHA256SUMS.txt'
    if inventory.exists():
        for name,h in manifest(inventory).items():
            assert sha((root/name).read_bytes())==h,name
    out.mkdir(parents=True,exist_ok=False)
    expected=json.loads((root/'git'/'expected.json').read_text(encoding='utf8'))
    report=dict(time=datetime.datetime.now().astimezone().isoformat(),git=git(out,'--version'))
    for label in ['before','after']:
        report[label]=restore(root,out,label,expected[label])
        print(label,report[label]['head'],'OK')
    (out/'restore.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n',encoding='utf8')
if __name__=='__main__':main()
