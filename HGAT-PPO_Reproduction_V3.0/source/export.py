"""Release utility. Run inside the completed repository with the two V2 backups beside it."""
from pathlib import Path
import argparse
import json
import zipfile
import shutil
import hashlib
import subprocess
import sys
import os
from .seal import BASE,sha

BRANCH='reproduction/hgat-ppo-v3.0'
TAG='industrial-adaptation-v2.0'


def git(cwd,*args):
    return subprocess.check_output(['git',*args],cwd=cwd,encoding='utf8').strip()


def check(bundle,restore,final):
    if restore.exists():
        raise FileExistsError('use a new empty destination for verification')
    git(BASE,'bundle','verify',str(bundle))
    git(BASE,'-c','core.autocrlf=false','clone',str(bundle),str(restore))
    git(restore,'fsck','--full')
    git(restore,'config','core.autocrlf','false')
    expected=git(BASE,'rev-parse','HEAD' if final else TAG+'^{}')
    assert git(restore,'rev-parse','HEAD')==expected
    assert git(restore,'rev-parse',TAG)==git(BASE,'rev-parse',TAG)
    assert git(restore,'rev-parse','refs/remotes/origin/main')==git(BASE,'rev-parse','main')
    assert not git(restore,'status','--porcelain')
    if final:
        assert git(restore,'branch','--show-current')==BRANCH
        assert git(restore,'tag','--list')==git(BASE,'tag','--list')
        assert set(git(restore,'rev-list','--all').splitlines())==set(git(BASE,'rev-list','--all').splitlines())
        for branch in git(BASE,'branch','--format=%(refname:short)').splitlines():
            assert git(restore,'rev-parse','origin/'+branch)==git(BASE,'rev-parse',branch)
        for tag in git(BASE,'tag','--list').splitlines():
            assert git(restore,'rev-parse',tag)==git(BASE,'rev-parse',tag)
        test=subprocess.run([sys.executable,'-m','unittest','discover','-s','tests','-v'],
                    cwd=restore/BASE.name,capture_output=True,text=True,check=True)
        assert 'Ran 15 tests' in test.stderr
        (BASE/'backup_manifest/restore_tests.txt').write_text(test.stderr,encoding='utf8')
    return dict(sha256=sha(bundle),head=expected,commits=int(git(restore,'rev-list','--count','HEAD')),
                branch=git(restore,'branch','--show-current'),tags=git(restore,'tag','--list').splitlines(),
                fsck='pass',clean=True,tests=15 if final else None)


def export(archive,temp,dest):
    if git(BASE,'status','--porcelain') or git(BASE,'branch','--show-current')!=BRANCH:
        raise ValueError('expected clean release branch')
    if dest.exists() or temp.exists():
        raise FileExistsError('use a new package name and new verification path')
    temp.mkdir(parents=True)
    bk=BASE/'git_backup'
    info=BASE/'backup_manifest'
    for p in (bk,info):
        p.mkdir(exist_ok=True)
    for f in ['industrial-adaptation-v2.0.bundle','industrial-adaptation-v2.0.zip']:
        if sha(archive/f)!=json.loads((BASE/'reports/restore_v2.json').read_text())['hashes'][f]:
            raise ValueError('V2 archive mismatch')
        shutil.copyfile(archive/f,bk/f)
    final=bk/'hgat-ppo-reproduction-v3.0.bundle'
    git(BASE,'bundle','create',str(final),'--all')
    logs=git(BASE,'log','--all','--decorate','--date=iso-strict','--format=%H %ad %d%n%s%n%b')
    (bk/'git_history.txt').write_text(logs+'\n',encoding='utf8')
    checks={'v2':check(bk/'industrial-adaptation-v2.0.bundle',temp/'v2',False),
            'v3':check(final,temp/'v3',True)}
    with zipfile.ZipFile(bk/'industrial-adaptation-v2.0.zip') as z:
        assert z.testzip() is None
        assert len(z.namelist())==616
        for n in z.namelist():
            data=z.read(n)
            for folder in ('v2','v3'):
                p=temp/folder/Path(n).relative_to('scheduler')
                assert p.read_bytes()==data,n
        checks['V2_ZIP']=dict(files=616,matches_both_restores=True,sha256=sha(bk/'industrial-adaptation-v2.0.zip'))
    checks['training_commit']=json.loads((BASE/'results/summary/audit.json').read_text())['commit']
    assert checks['training_commit'] in git(temp/'v3','rev-list','HEAD').splitlines()
    (info/'restore.json').write_text(json.dumps(checks,indent=2),encoding='utf8')
    for line in (BASE/'reports/training_SHA256.txt').read_text().splitlines():
        digest,k=line.split('  ',1)
        assert sha(BASE/k)==digest
    files=sorted(p for p in BASE.rglob('*') if p.is_file() and '__pycache__' not in p.parts
                 and p.suffix!='.pyc' and p!=BASE/'SHA256SUMS.txt' and '.venv' not in p.parts)
    manifest=BASE/'SHA256SUMS.txt'
    manifest.write_text(''.join(f'{sha(p)}  {p.relative_to(BASE).as_posix()}\n' for p in files),encoding='utf8')
    with zipfile.ZipFile(dest,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as z:
        for p in files+[manifest]:
            z.write(p,(BASE.name+'/'+p.relative_to(BASE).as_posix()))
    with zipfile.ZipFile(dest) as z:
        assert not z.testzip() and len(z.namelist())==len(files)+1
        for item in z.read(BASE.name+'/SHA256SUMS.txt').decode().splitlines():
            h,n=item.split('  ',1)
            assert hashlib.sha256(z.read(BASE.name+'/'+n)).hexdigest()==h
    digest=sha(dest)
    dest.with_suffix('.zip.sha256').write_text(f'{digest}  {dest.name}\n',encoding='utf8')
    print(checks,len(files)+1,dest.stat().st_size,digest)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for arg in ('archive','temp','dest'):
        parser.add_argument(arg,type=lambda x:Path(x).resolve())
    a=parser.parse_args()
    export(a.archive,a.temp,a.dest)
