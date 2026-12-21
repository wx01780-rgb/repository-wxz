"""Portable read-only verification of the V4.3 packages with Python 3.12 stdlib."""
from pathlib import Path
import sys,csv,json,hashlib,math,statistics
if not __debug__:raise RuntimeError('Assertions must be enabled.')
d=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
def read(p):return json.loads((d/p).read_text(encoding='utf-8-sig'))
def rows(n):
    with (d/(n+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def subset(rows,**filters):
    return [x for x in rows if all(x[k]==str(v) for k,v in filters.items())]
def same(a,b):assert abs(float(a)-float(b))<1e-9,(a,b)
if (d/'SHA256SUMS.txt').exists():
    seen=set()
    for line in (d/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        h,name=line.split('  ',1)
        assert name not in seen and (d/name).resolve().is_relative_to(d)
        seen.add(name);assert h==sha(d/name),name
    print('File hashes verified:',len(seen))
meta=read('study.json')
assert meta['seed']==42 and meta['schedule']==list(range(2000,2012))*4
assert meta['tests']==72 and sha(d/'inputs.csv')==meta['inputs']
assert all(float(x['weight_rms'])==0 for x in rows('qa/packed_parity'))
archive={r['uid']:r for r in rows('inputs')}
full=(d/'inputs').is_dir()
assert len(archive)==114
if full:
    for uid,r in archive.items():assert sha(d/'inputs'/(uid+'.json.gz'))==r['sha']
    for f,h in meta['libraries'].items():assert sha(d/'native'/(f+'.dll'))==h
trained={}
for feature in ['old','relative']:
    root='train/'+feature+'/'
    fit=rows(root+'history');vals=rows(root+'validation');curve=rows(root+'curve')
    assert len(fit)==192 and len(vals)==78 and len(curve)==13
    for n,r in enumerate(fit):
        assert int(r['episode'])==n//4+1 and int(r['epoch'])==n%4+1 and r['seed']=='42'
        assert r['uid']==f'S0_{2000+n//4%12}' and r['input_sha']==archive[r['uid']]['sha']
        assert float(r['reward_error'])<1e-5
        if full and n%4==0:assert sha(d/root/f'roll_{n//4+1:02}.npz')==r['trace']
    for i,x in enumerate(curve):
        assert int(x['episode'])==4*i and x['seed']=='42'
        sample=subset(vals,episode=x['episode'])
        assert len(sample)==6 and len(set(y['uid'] for y in sample))==6
        same(statistics.mean(float(y['J']) for y in sample),x['J'])
        trained[feature,4*i]=x['native_sha']
        if full:
            assert x['sha']==sha(d/root/x['model']) and x['native_sha']==sha(d/root/x['native'])
    q=read('qa/'+feature+'_paired.json')
    assert q['observation_bitwise'] and q['four_updates_weight_rms']<1e-5
    stress=rows('qa/'+feature+'_precision')
    assert float(stress[-1]['weight_rms'])<1e-5
    print(feature,'FP32 own-state RMS',stress[3]['weight_rms'],'paired RMS',q['four_updates_weight_rms'])
for v in rows('legacy/curve'):assert trained['old',int(v['episode'])]==v['native_sha']
assert trained['old',0]==trained['relative',0]
qa=rows('qa/train_replay_48')
assert len(qa)==96 and all(float(x['audit_error'])<1e-5 for x in qa)
aud=rows('test/audit');replay=rows('test/replay');windows=rows('test/windows')
assert len(aud)==len(replay)==384 and len(windows)==1536
unique={(r['arm'],r['uid']) for r in aud}
assert len(unique)==384 and unique=={(r['arm'],r['uid']) for r in replay}
assert all(float(x['reward_error'])<1e-5 and float(x['maxcost'])<1e-5 for x in replay)
for r in aud:
    a,u=r['arm'],r['uid']
    assert r['input_sha']==archive[u]['sha'] and archive[u]['part']=='test'
    assert r['model_sha']==trained[tuple(meta['arms'][a])]
    assert int(r['occupied_max'])<=2 and float(r['reward_error'])<1e-5
    assert all(float(r[k])==0 for k in ('illegal','dependency','overlap','capacity','unfinished','nonfinite'))
    if full:
        folder=d/'test'/a/u
        assert sha(folder/'trace.npz')==r['trace'] and sha(folder/'jobs.csv.gz')==r['jobs_sha']
summary=rows('analysis/summary');eff=rows('analysis/effects')
assert len(summary)==64
for r in summary:
    matches=subset(windows,case=r['case'],kind=r['kind'],arm=r['arm'])
    assert len(matches)==24 and len(set(z['index'] for z in matches))==24
    for key in ['J','T','E','late','unnecessary','queue','gap']:
        same(statistics.mean(float(v[key]) for v in matches),r[key])
    for z in matches:
        same(float(z['miss'])/float(z['nodes']),z['unnecessary'])
        assert int(z['mixed_busy'])==int(z['miss'])+int(z['covered'])
        same(float(z['cost_T'])+float(z['cost_E'])+float(z['cost_U']),z['J'])
for c in range(4):
    for k in range(4):
        records=subset(summary,case=c,kind=k)
        for metric in ['J','T','late','E','unnecessary','gap','queue']:
            a,b,p,q=[float(subset(records,arm=x)[0][metric]) for x in 'ABCD']
            effects={'A-B':a-b,'C-D':p-q,'A-C':a-p,'B-D':b-q,'interaction':p-q-a+b,
                     'feature':(a-b+p-q)/2,'budget':(a-p+b-q)/2,'A-D':a-q}
            found=subset(eff,case=c,kind=k,metric=metric)
            assert len(found)==8
            for item in found:same(effects[item['contrast']],item['mean'])
    print('S'+str(c),'A B C D',*[round(float(x['J']),5) for x in subset(summary,case=c,kind=0)])
fixed=rows('analysis/fixed_policy')
opportunity=rows('analysis/opportunity')
pairs=rows('analysis/fixed_pairs')
scale=rows('analysis/readout_scale_audit')
assert len(fixed)==4 and len(opportunity)==16 and len(scale)==32
for arm in 'ABCD':
    states=rows('probe/'+arm+'/states')
    assert len(states)==1152
    policy=subset(fixed,arm=arm)[0]
    for key in ['hit','wait','gap','busy','miss','swap_flip']:
        same(statistics.mean(float(r[key]) for r in states),policy[key])
    n=0
    for key in ['busy_first','idle_first','tie']:
        x=subset(opportunity,arm=arm,stratum=key)[0]
        n+=int(x['n'])
        same(int(x['busy_n'])/int(x['n']),x['busy'])
    assert n==int(subset(opportunity,arm=arm,stratum='all_mixed')[0]['n'])==1008
    for x in subset(pairs,arm=arm):
        same(sum(float(x[k]) for k in ('prefer_first','prefer_second','ties')),1.)
    for x in subset(scale,arm=arm,method='per_column'):
        base=subset(rows('analysis/readout'),arm=arm,layer=x['layer'],target=x['target'])[0]
        assert math.isclose(float(x['r2']),float(base['r2']),rel_tol=1e-8,abs_tol=1e-8)
for label in ['AB','CD']:
    path=rows('paths/'+label)
    assert len(path)==768
    for r in path:same(sum(float(r[k]) for k in ['dispatch','transfer','queue','compute','feedback']),r['T'])
print('OK: 96 training windows, 384 test trajectories, 1152 matched states per arm.', 'Full' if full else 'Review')
