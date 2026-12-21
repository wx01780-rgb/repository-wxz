"""Prepare an independent, checksummed release without installed dependencies."""
import hashlib
from pathlib import Path
import zipfile
import re
from environment import ROOT


def main():
    candidates = [ROOT/'README.md',ROOT/'requirements.txt']
    for folder in ('algorithms','environment','experiments','tests','configs','reports','checkpoints','results'):
        candidates.extend(p for p in (ROOT/folder).rglob('*')
                          if p.is_file() and '__pycache__' not in p.parts and p.suffix!='.pyc')
    files = {p.relative_to(ROOT).as_posix():p for p in candidates}
    assert 'results/summary/audit.json' in files and 'reports/results.html' in files
    assert '<!-- comparisons -->\n主实验' in files['reports/00_实验报告.md'].read_text(encoding='utf8')
    for p in files.values():
        if p.suffix=='.md':
            for link in re.findall(r'\]\(([^)]+)\)',p.read_text(encoding='utf8')):
                if not link.startswith('https://'):
                    assert (p.parent/link).resolve().relative_to(ROOT).as_posix() in files,link
    manifest = ROOT/'SHA256SUMS.txt'
    manifest.write_text(''.join(f'{hashlib.sha256(files[k].read_bytes()).hexdigest()}  {k}\n'
                                for k in sorted(files)),encoding='utf8')
    files[manifest.name] = manifest
    dest = ROOT.parent/'云边端调度实验_交付.zip'
    with zipfile.ZipFile(dest,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for k in sorted(files):
            z.write(files[k],'scheduler/'+k)
    with zipfile.ZipFile(dest) as z:
        assert z.testzip() is None
        for line in z.read('scheduler/SHA256SUMS.txt').decode('utf8').splitlines():
            digest,k = line.split('  ',1)
            assert hashlib.sha256(z.read('scheduler/'+k)).hexdigest()==digest
    print(dest.name,len(files),dest.stat().st_size,hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__=='__main__':
    main()
