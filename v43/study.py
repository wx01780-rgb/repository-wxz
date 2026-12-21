"""Shared frozen-simulator interface. Each worker uses one feature variant."""
from pathlib import Path
import os,sys,json,csv,math,time,datetime,subprocess,random
from types import FunctionType
HOME=Path(__file__).resolve().parent
ROOT=HOME.parent
sys.path.insert(0,str(ROOT/'dual'))
from bridge import (sha,load,save,read,table,records,np,Environment,Encoder,DEV,TX,SPEED,POWER,
                    delay,advance,model,weights,observe,library,forward,decode)
from workload import generate
import bridge
OUT=Path(os.environ.get('STUDY43','HGAT_V43')).resolve()
SEED=42
ARMS={'A':('old',12),'B':('relative',12),'C':('old',48),'D':('relative',48)}
PRO=read(ROOT/'dual/protocol.json')
INDEX={r['uid']:r for r in records(OUT/'inputs.csv')}
def now():return datetime.datetime.now().astimezone().isoformat()
def setup(feature):
    assert __debug__ and feature in ('old','relative')
    path=OUT/'native'/(feature+'.dll')
    os.environ['DUAL_LIB']=str(path)
    library.cache_clear()
    if (OUT/'study.json').exists():
        assert sha(path)==read(OUT/'study.json')['libraries'][feature]
def input_jobs(uid):
    return load(OUT/'inputs'/(uid+'.json.gz'),INDEX[uid]['sha'])
def relative(s):
    z=observe(s)
    x,y,g,h,mask,p,i,q=z['inputs']
    for row,(a,k) in enumerate(zip(i,q)):
        duration=s.ready[z['keys'][a]][1][DEV[k]]
        u=min(s.tail[k]-s.t,duration)
        p[row,6]=u/(.2+abs(u))
    return z
def observation(s,feature):
    return relative(s) if feature=='relative' else observe(s)
def bind(fn,**names):
    return FunctionType(fn.__code__,dict(fn.__globals__,**names),fn.__name__,fn.__defaults__,fn.__closure__)
def validate(enc,obs,feature):
    data=bind(bridge.validate_obs,observe=relative if feature=='relative' else observe)(enc,obs)
    if feature=='relative':
        p=observe(enc.s)['inputs'][5]
        assert np.array_equal(np.delete(data[5],6,axis=1),np.delete(p,6,axis=1))
    return data
def load_ck(feature,ep):
    import torch
    ck=OUT/'train'/feature
    row=next(r for r in records(ck/'curve.csv') if int(r['episode'])==ep)
    assert sha(ck/row['model'])==row['sha'] and sha(ck/row['native'])==row['native_sha']
    m=model(SEED)
    a=torch.load(ck/row['model'],map_location='cpu',weights_only=True)
    assert a['feature']==feature and a['seed']==42 and a['episode']==ep
    m.load_state_dict(a['model'],strict=True);m.eval()
    assert np.array_equal(weights(m),np.load(ck/row['native']))
    return m
def cost(s):
    jj=s.results();n=len(jj)
    assert s.terminal and len(s.tasks)==sum(len(j['nodes']) for j in s.jobs)
    err=abs(math.fsum(s.inc)+math.fsum(r['J'] for r in jj))
    assert err<1e-5
    return dict(**{k:math.fsum(r[k] for r in jj)/n for k in ('J','T','E','late')},jobs=n,nodes=len(s.tasks),reward_error=err)
def check_legal(s,a):
    i,u,q=a
    assert (i,u) in s.ready and (i,u) not in s.scheduled and 0<=q<len(DEV) and s.count[q]<2
def local_fields(s,i,u,q):
    packets,dur,proc,ret=s.ready[i,u];d=DEV[q]
    w=max(0.,s.tail[q]-(s.t+dur[d]))
    finish=max(s.tail[q],s.t+dur[d])+proc[d]+ret[d]
    energy=proc[d]*POWER[d]+sum(TX[x]*delay(x,d,w0) for _,x,w0 in packets)+TX[d]*ret[d]
    return w,finish,energy
def revision():
    if (ROOT/'.git').exists():return subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    return 'archive'
