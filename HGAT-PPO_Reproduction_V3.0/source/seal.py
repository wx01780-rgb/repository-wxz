"""Seal the training stage without adding large binary files to Git."""
import hashlib
import json
from pathlib import Path

BASE=Path(__file__).resolve().parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    runs=sorted((BASE/'results/runs').glob('*.json'))
    assert len(runs)==21
    meta=[json.loads(p.read_text(encoding='utf8')) for p in runs]
    commit=meta[0]['commit']
    assert all(m['status']=='complete' and m['commit']==commit and m['seed']==42 for m in meta)
    assert all(m['config_sha']==sha(BASE/'configs/paper.json') for m in meta)
    assert len([m for m in meta if m.get('replayed')])==18
    assert len(list((BASE/'checkpoints').rglob('*.pt')))==198
    tests=list((BASE/'results/raw').rglob('*.jsonl'))
    assert len(tests)==144 and all(len(p.read_bytes().splitlines())==30 for p in tests)
    dirs=['results/raw','results/runs','results/training','results/acceptance','configs','checkpoints']
    files=sorted(p for d in dirs for p in (BASE/d).rglob('*') if p.is_file())
    content=''.join(f'{sha(p)}  {p.relative_to(BASE).as_posix()}\n' for p in files)
    dest=BASE/'reports/training_SHA256.txt'
    if dest.exists() and dest.read_text(encoding='utf8')!=content:
        raise ValueError('sealed artifact changed')
    dest.write_text(content,encoding='utf8')
    print(commit,len(files),sha(dest))


if __name__=='__main__':
    main()
