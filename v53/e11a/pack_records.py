"""Split at window boundaries. Each ZIP includes the complete shared baseline and its paired blocks."""
from common import *
import zipfile
def pack(w,out,d):
    d.mkdir(exist_ok=True,parents=True);index=rows(out/'event_trace_index.csv')
    parts=[];size=0
    for u in sorted(U):
        total=sum(int(q['bytes']) for q in index if q['uid']==u)
        if not parts or size+total>96000000:parts.append([]);size=0
        parts[-1].append(u);size+=total
    manifest=[]
    for k,us in transport_volumes(parts):
        p=d/f'HGAT-PPO_V5.3_E11A_records_{k}.zip'
        with zipfile.ZipFile(p,'x') as z:
            for u in us:
                root=w/'records'/u
                for x in sorted(root.glob('*.json')):
                    if x.name!='prefixes.json':z.write(x,'records/'+u+'/'+x.name,compress_type=zipfile.ZIP_DEFLATED)
                for rec in index:
                    if rec['uid']!=u:continue
                    f=root/rec['block']/(rec['bid']+'.z')
                    blob=f.read_bytes();assert digest(blob)==rec['sha256']
                    z.writestr('records/'+u+'/'+rec['block']+'/'+f.name,blob)
        with zipfile.ZipFile(p) as z:assert z.testzip() is None
        manifest.append(dict(file=p.name,windows=' '.join(us),bytes=p.stat().st_size,sha256=sha(p),url='https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e11a/'+p.name))
        log('PASS',p.name,p.stat().st_size,us)
    table(out/'archive_index.csv',manifest)
def transport_volumes(parts):
    # Split the first (many-window) ZIP after repeated transport timeouts.
    for i,us in enumerate(parts,1):
        if i==1:
            for j,start in enumerate(range(0,len(us),5)):
                yield '01'+chr(97+j),us[start:start+5]
        else:yield f'{i:02d}',us
if __name__=='__main__':pack(*map(Path,sys.argv[1:]))
