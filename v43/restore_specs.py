"""Restore only the two approved V4.1 originals from a previously downloaded V4.2 archive."""
import sys,json,hashlib,zipfile
from pathlib import Path
if not __debug__:raise RuntimeError('Run without -O')
root=Path(__file__).resolve().parents[1]
expected=json.loads((root/'v41/settings.json').read_text(encoding='utf8'))
target=root/'v41/spec'
def sha(data):return hashlib.sha256(data).hexdigest()
with zipfile.ZipFile(sys.argv[1]) as z:
    files=[]
    for ext in ['xlsx','docx']:
        names=[k for k in z.namelist() if k.startswith('HGAT_V42/v41/spec/') and k.endswith('.'+ext)]
        assert len(names)==1 and z.getinfo(names[0]).file_size<1000000
        b=z.read(names[0]);assert sha(b)==expected[ext+'_sha256']
        files.append((ext,names[0].split('/')[-1],b))
    target.mkdir(exist_ok=True)
    for ext,name,b in files:
        existing=list(target.glob('*.'+ext))
        if existing:
            assert len(existing)==1 and sha(existing[0].read_bytes())==sha(b)
        else:
            with (target/name).open('xb') as h:h.write(b)
        print('Verified',ext,sha(b))
