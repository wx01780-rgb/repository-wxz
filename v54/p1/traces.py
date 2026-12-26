"""Transport complete dispatch/WAIT records. No simulator needed for expansion."""
from common import *
import io
TASKS='job node core dispatch input start finish queue cpu_J tx_J'.split()
def pack(w,o,d):
    d.mkdir(exist_ok=True,parents=True)
    entries=[];traces=[]
    for l in ['S0','S1','S2','S3']:
        f=d/f'HGAT-PPO_V5.4_P1_actions_{l}.zip'
        with zipfile.ZipFile(f,'x') as z:
            for m in rows(o/'trajectory_metrics.csv'):
                if m['load']!=l:continue
                u,c=m['uid'],m['config'];n=u+'/'+c+'.npz'
                blob=(w/'runs'/n[:-4]/'trace.npz').read_bytes()
                assert digest(blob)==m['trace_sha']
                z.writestr(zipfile.ZipInfo(n),blob)
                traces.append(dict(uid=u,config=c,file=f.name,member=n,nodes=m['nodes'],waits=m['waits'],bytes=len(blob),sha256=digest(blob)))
        with zipfile.ZipFile(f) as z:assert len(z.namelist())==48 and z.testzip() is None
        entries.append(dict(load=l,file=f.name,bytes=f.stat().st_size,sha256=sha(f),url='https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.4-p1/'+f.name))
        log('PASS',f.name,f.stat().st_size)
    table(o/'archive_index.csv',entries);table(o/'trace_index.csv',traces)
def unpack(blob):
    with np.load(io.BytesIO(blob),allow_pickle=False) as z:
        a=z['tasks'].T;w=z['wait'].T;ns=z['decision_ns'];ev=z['event']
    assert len(ns)==len(ev)==len(a) and np.all(ns>=0)
    assert np.array_equal(ev,np.arange(len(a))+np.searchsorted(w[:,1],a[:,3],side='right'))
    assert np.all(w[:,1]>w[:,0]) and np.array_equal(w[1:,0],w[:-1,1])
    reward=np.empty(len(w)+len(a));reward[ev]=-.2*(a[:,8]+a[:,9])
    mask=np.ones(len(reward),bool);mask[ev]=False;reward[mask]=w[:,3]
    return a,w,ns,ev,reward
def expand(o,d,u,c,f):
    assert not f.exists() and u in U and c in C
    r,=[r for r in rows(o/'trace_index.csv') if r['uid']==u and r['config']==c]
    with zipfile.ZipFile(d/r['file']) as z:blob=z.read(r['member'])
    assert digest(blob)==r['sha256']
    a,w,ns,ev,reward=unpack(blob);out=[];k=h=0
    for i,v in enumerate(reward):
        row=dict(uid=u,config=c,event=i,reward=v)
        if k<len(ev) and ev[k]==i:
            row.update(action='dispatch',step=k,t=a[k,3],decision_ns=ns[k],**dict(zip(TASKS,a[k])))
            k+=1
        else:
            row.update(action='wait',t=w[h,0],until=w[h,1],active=w[h,2]);h+=1
        out.append(row)
    assert k==len(a) and h==len(w)
    table(f,out,dict.fromkeys(k for r in out for k in r));log('PASS',u,c,len(out))
if __name__=='__main__':
    if sys.argv[1]=='pack':pack(*map(Path,sys.argv[2:]))
    else:
        _,cmd,o,d,u,c,f=sys.argv;assert cmd=='expand'
        expand(Path(o),Path(d),u,c,Path(f))
