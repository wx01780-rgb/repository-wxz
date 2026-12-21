"""Offline verification, no package imports and no model execution. Requires Python 3.12."""
from pathlib import Path
import csv,json,math,statistics as st,hashlib,sys,os
if not __debug__:raise RuntimeError('Run without -O')
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(n):
    with (root/(n+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def rows(n):return load('tables/'+n)
def subset(x,**kw):return [r for r in x if all(str(v)==r[k] for k,v in kw.items())]
def same(x,y):assert abs(float(x)-float(y))<1e-9,(x,y)
def avg(t,k):return st.mean(float(x[k]) for x in t)
manifest=root/'SHA256SUMS.txt'
if manifest.exists():
    seen=set()
    for l in manifest.read_text(encoding='utf8').splitlines():
        h,n=l.split('  ',1)
        assert (root/n).resolve().is_relative_to(root) and n not in seen
        seen.add(n);assert sha(root/n)==h,n
    print('Hashes verified',len(seen),flush=True)
cfg=json.loads((root/'protocol.json').read_text(encoding='utf8'))
assert cfg['episode']==48 and cfg['seed']==42 and len(cfg['arms'])==4
full=(root/'traces').exists()
if full:
    src=root/'frozen'
    if not src.exists():src=Path(os.environ.get('STUDY43',root.parent/'frozen'))
    assert sha(src/'train/old/ep48.pt')==cfg['weights']
    assert sha(src/'train/old/ep48.npy')==cfg['flat']
    assert sha(src/'native/old.dll')==cfg['dll']
w=rows('windows');m=rows('summary');effects=rows('effects')
assert len(w)==1536 and len(m)==64 and len(effects)==2304
audit=rows('audit');single=rows('single')
assert len(audit)==384 and len(single)==339
for part,src in [('main',audit),('single',single)]:
    replay=rows('replay_'+part)
    lookup={(x['uid'],x['rule']):x for x in replay}
    assert len(lookup)==len(replay)==len(src)
    for r in src:
        uid=r['uid'];key=r.get('arm',r.get('code'));v=lookup.pop((uid,key))
        assert r['trace']==v['hash'] and float(v['max_error'])<1e-9 and float(v['reward_error'])<1e-5
        if part=='main':
            d=root/'traces'/key/uid
            assert int(r['occupied_max'])<=2 and float(r['reward_error'])<1e-5
            assert not any(int(r[k]) for k in 'illegal dependency overlap capacity unfinished nonfinite'.split())
            same(r['J'],subset(w,uid=uid,arm=key,kind=0)[0]['J'])
        else:
            d=root/'branches'/(uid+'_'+key)
            same(float(r['target_gain'])+float(r['other_gain']),r['system_gain'])
            same(float(r['system_gain'])/int(v['jobs']),r['window_gain'])
            same(float(r['base_J'])-float(r['changed_J']),r['window_gain'])
            same(r['base_J'],subset(w,uid=uid,arm='G1',kind=0)[0]['J'])
        if full:
            assert sha(d/'trace.npz')==v['hash'] and sha(d/'jobs.csv.gz')==r['jobs_sha']
    assert not lookup
for c in range(4):
    for h in range(4):
        a=subset(w,case=c,kind=h);b=subset(m,case=c,kind=h)
        for arm in cfg['arms']:
            t=sorted(subset(a,arm=arm),key=lambda r:r['index'])
            assert len(t)==24 and [int(r['index']) for r in t]==list(range(4000,4024))
            for k in ['J','T','E','late','U','gap','dispatch','queue']:
                same(avg(t,k),subset(b,arm=arm)[0][k])
        for metric in ['J','late','E','T']:
            x,y,z,u=[float(subset(b,arm=arm)[0][metric]) for arm in ('G1','G2','G3','G4')]
            effects0={'G1-G2':x-y,'G1-G3':x-z,'G1-G4':x-u,'G4-G2':u-y,'G3-G2':z-y,
                'task':(x-z+u-y)/2,'resource':(x-u+z-y)/2,'interaction':x+y-u-z,'task_minus_resource':u-z}
            r=subset(effects,case=c,kind=h,metric=metric)
            assert len(r)==9
            for item in r:same(item['mean'],effects0[item['contrast']])
    print('S'+str(c),'G1 G2 G3 G4',*[round(float(x['J']),5) for x in subset(m,case=c,kind=0)])
    for t in subset(audit,case=c):assert len({x['input'] for x in subset(audit,uid=t['uid'])})==1
b=rows('behavior');summary=rows('choices');probe=rows('graph_states')
assert len(probe)==5705 and len(rows('graph_margins'))==339 and len(b)==384
assert max(float(z['max_error']) for z in probe)<1e-4 and sum(int(z['check']) for z in probe)==96
for x in summary:
    sel=subset(b,case=x['case'],kind=x['kind'])
    for a,k in [('nodes','nodes'),('busy_first','global_busy_first'),('picked_idle','idle_ignored'),('dominated','idle_ignored_dominates'),('deadline_n','jobs_diff_deadline')]:
        same(sum(float(y[k]) for y in sel),x[a])
for r in rows('single_effects'):
    samples=subset(single,case=r['case'],code=r['code'])
    assert len(samples)==int(r['n'])
    same(avg(samples,r['metric']),r['mean'])
for x in rows('cases'):
    seq=load('cases/'+x['example'])
    assert len(seq)==int(subset(audit,arm='G1',uid=x['uid'])[0]['nodes'])
    act=int(x['step']);assert sum(int(r['forced']) for r in seq)==1 and seq[act]['forced']=='1'
    assert all(r['original_'+k]==r['intervention_'+k] for r in seq[:act] for k in ['job','node','core','time','finish'])
    assert all(seq[act]['intervention_'+k]==x['alt_'+k] for k in ['job','node','core'])
print('OK: four arms, 384 paired runs, 339 single steps, 5705 states, six full case pairs.')
