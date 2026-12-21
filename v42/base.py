"""V4.2 reads V4.1 inputs, checkpoints and immutable actions only."""
import os,sys,json,math,csv,hashlib,itertools,datetime,subprocess
from pathlib import Path
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from statistics import mean
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
SRC=Path(os.environ.get('DUAL_DATA','HGAT_Dual41')).resolve()
OUT=Path(os.environ.get('RESOURCE_OUT','HGAT_V42')).resolve()
sys.path.insert(0,str(ROOT/'dual'))
os.environ.setdefault('DUAL_LIB',str(SRC/'native'/'fast.dll'))
from bridge import (Environment,advance,delay,sha,read,save,load,table,records,model,weights,Encoder,forward,
                    DEV,TX,TIER,SPEED,POWER,observe)
SEEDS=[42,43,44]
CASES=[1,0,2,3]
ZONE=['End','NX','i9','Cloud']
def zone(q):
    d=DEV[q]
    return 0 if d<5 else 1 if d<8 else 2 if d<=9 else 3
def folder(r):return SRC/'test'/r['arm']/r['seed']/r['uid']
def info():
    return [x for x in records(SRC/'analysis/audit.csv')]
def fetch(r):
    f=folder(r)/'trace.npz'
    assert sha(f)==r['trace']
    js=load(SRC/'inputs'/(r['uid']+'.json.gz'),r['input_sha'])
    with np.load(f) as z:data={k:z[k] for k in z}
    return js,data
def options(s,i,u):
    packets,dur,proc,ret=s.ready[i,u]
    return [(max(s.t+dur[DEV[h]],s.tail[h])+proc[DEV[h]]+ret[DEV[h]],h) for h in range(34) if s.count[h]<2]
def parts(s,i,u,q):
    j=s.jobs[i];d=DEV[q];packets,dur,proc,ret=s.ready[i,u]
    cpu=POWER[d]*proc[d]
    energy=cpu+sum(TX[a]*delay(a,d,mb) for _,a,mb in packets)+TX[d]*ret[d]
    queue=max(0.,s.tail[q]-(s.t+dur[d]))
    return proc[d],dur[d]+ret[d],queue,energy
def runstamp(dest,name):
    dest.mkdir(parents=True,exist_ok=True)
    code={f.name:sha(f) for f in sorted(HERE.glob('*.py'))}
    revision='archive'
    if (ROOT/'.git').exists():
        revision=subprocess.check_output(['git','-C',str(ROOT),'rev-parse','HEAD'],text=True).strip()
    save(dest/(name+'.json'),dict(time=datetime.datetime.now().astimezone().isoformat(),source=revision,python=sys.version,numpy=np.__version__,files=code))
def percent(a,b):return a/b if b else 0.
def correct_weights(seed,ep=12):
    import torch
    f=SRC/f'train_{seed}'
    row=next(r for r in records(f/'curve.csv') if int(r['episode'])==ep)
    assert sha(f/row['model'])==row['sha']
    net=model(int(seed));ck=torch.load(f/row['model'],map_location='cpu',weights_only=True)
    assert ck['episode']==ep and int(ck['seed'])==int(seed)
    net.load_state_dict(ck['model'],strict=True);net.eval()
    assert np.array_equal(weights(net),np.load(f/row['native']))
    return net
def finish_value(j,finish,energy):
    t=finish-j['at']
    return 2*t+.2*energy+.4*j['p']*max(0.,t-j['D'])/j['D']
def uidrow(r):return dict(case=int(r['case']),index=int(r['index']),seed=int(r['seed']),arm=int(r['arm']))
