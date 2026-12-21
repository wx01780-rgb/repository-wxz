"""Freeze approved inputs and create one C variant. No change to frozen modules."""
from pathlib import Path
import shutil,hashlib,json,subprocess,sys,csv
ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def stage(src,d):
    assert __debug__ and not (d/'study.json').exists()
    def read(f):return json.loads(f.read_text(encoding='utf-8-sig'))
    for p in ['native','inputs','legacy','qa']:(d/p).mkdir(exist_ok=True,parents=True)
    def cp(a,b):
        if b.exists():assert sha(a)==sha(b)
        else:shutil.copyfile(a,b)
        assert sha(a)==sha(b)
    meta=read(src/'fit_meta.json')
    assert sha(ROOT/'dual/protocol.json')==meta['protocol']
    assert sha(src/'native/fast.dll')==meta['fast']
    cp(src/'native/fast.dll',d/'native/old.dll')
    source=(ROOT/'dual/fast.c').read_text(encoding='utf8')
    old='b[6]=tail[q]<=t?MX(a,tail[q])/.2:-1;'
    new='double delta=tail[q]-t, u=delta<v[2]?delta:v[2]; b[6]=(float)(u/(.2+fabs(u)));'
    assert source.count(old)==1
    (d/'native/relative.c').write_bytes(source.replace(old,new).encode())
    cp(src/'inputs.csv',d/'inputs.csv')
    with (src/'inputs.csv').open(encoding='utf-8-sig') as f:recs=list(csv.DictReader(f))
    assert len(recs)==114
    for r in recs:
        f=src/'inputs'/(r['uid']+'.json.gz')
        assert sha(f)==r['sha']
        cp(f,d/'inputs'/f.name)
    for f in ['history.csv','validation.csv','curve.csv','selected.json','ep00.npy','ep04.npy','ep08.npy','ep12.npy']:
        cp(src/'train_42'/f,d/'legacy'/f)
    cp(src/'fit_meta.json',d/'legacy/fit_meta.json')
    cp(src.parent/'HGAT_V42/probe/42/states.csv',d/'legacy/fixed_states.csv')
    cp(src/'analysis/seeds.csv',d/'legacy/seeds.csv')
    cp(src/'analysis/audit.csv',d/'legacy/audit.csv')
    print('Verified original inputs, models and frozen library',len(recs))
if __name__=='__main__':stage(Path(sys.argv[1]),Path(sys.argv[2]))
