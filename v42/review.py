"""Read-only integrity checks with the Python standard library."""
import csv,hashlib,sys,math,gzip
from pathlib import Path
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
def rows(n):
    with (root/(n+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
if not __debug__:raise RuntimeError('Please run without -O')
manifest=root/'SHA256SUMS.txt'
if manifest.exists():
    paths=set()
    for line in manifest.read_text(encoding='utf8').splitlines():
        h,name=line.split('  ',1)
        assert name not in paths and (root/name).resolve().is_relative_to(root)
        paths.add(name);assert sha(root/name)==h,name
    print('Verified checksums:',len(paths))
a=rows('history/per_window')
assert len(a)==2880 and sum(int(r['n']) for r in a)==5882120
with gzip.open(root/'history/credit.csv.gz','rt',encoding='utf-8-sig') as f:
    assert sum(1 for _ in f)==187867
w=rows('census/windows')
assert len(w)==576
for r in rows('census/summary'):
    x=[k for k in w if k['case']==r['case'] and k['arm']==r['arm'] and r['seed'] in ('0',k['seed'])]
    for key in ['n','mixed','slow','busy','fast_idle','same_device_idle']:
        assert sum(int(t[key]) for t in x)==int(r[key])
    b=next(l for l in rows('history/behavior') if all(r[k]==l[k] for k in ['case','seed','arm']) and l['kind']=='0')
    assert b['nodes']==r['n'] and b['slown']==r['slow']
    assert abs(float(b['gap'])*int(r['n'])-float(r['gap']))<1e-7
audit=rows('verify/replay');assert len(audit)==216 and sum(int(r['n']) for r in audit)==1121058
assert max(float(r['error']) for r in audit)<1e-8
b=rows('branch/results');assert len(b)==216
for r in b:
    assert sha(root/'branch/changes'/('{index}_{seed}_{kind}.npz'.format(**r)))==r['trace_delta']
    assert abs(float(r['gain'])+float(r['other'])-float(r['system']))<1e-8
for k in ['system','gain','window','other']:
    v=[float(r[k]) for r in b]
    ref=next(r for r in rows('analysis/effects') if r['metric']==k and r['seed']==r['kind']=='0')
    assert sum(q>1e-9 for q in v)==int(ref['win']) and sum(q< -1e-9 for q in v)==int(ref['lose'])
    assert abs(math.fsum(v)/len(v)-float(ref['mean']))<1e-10
scores=[]
for seed in ['42','43','44']:
    c=rows('probe/'+seed+'/checkpoint')
    assert len(c)==4608 and all(r['top']==r['q'] for r in c if r['ep']=='12')
    scores+=rows('cross/scores_'+seed)
assert len(scores)==10368
for m in ['42','43','44']:
    policy=[r for r in scores if r['mixed']=='1' and r['model']==m]
    assert len(policy)==3075
    rate=sum(int(r['busy']) for r in policy)/len(policy)
    stored=next(float(r['busy']) for r in rows('analysis/cross_model') if r['origin']=='0' and r['model']==m)
    assert abs(rate-stored)<1e-12
    print('Model',m,'P(busy | mixed) =',format(rate,'.2%'))
print('OK. 960 archived trajectories, 187866 training steps, 3456 states, 216 branches.')
