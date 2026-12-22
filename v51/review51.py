"""Quick audit with Python 3.12 standard library. Does not start the simulator."""
from pathlib import Path
import sys,csv,hashlib,json,math,zlib
from collections import defaultdict
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def read(d,name):
    with (d/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def js(p):return json.loads(p.read_text('utf8'))
def near(a,b):
    assert math.isclose(float(a),float(b),rel_tol=1e-10,abs_tol=1e-10),(a,b)
def bucket(rr,key):return {r[key]:r for r in rr}
def manifest(d):
    for line in (d/'SHA256SUMS.txt').read_text('utf-8-sig').splitlines():
        h,fn=line.split('  ',1)
        assert (d/fn).resolve().is_relative_to(d.resolve()) and sha(d/fn)==h,fn
def check(d):
    assert __debug__
    here=Path(__file__).resolve().parent
    d=d.resolve()
    if (d/'SHA256SUMS.txt').exists():manifest(d)
    if (d.parent/'v51').exists() and (d.parent/'SHA256SUMS.txt').exists():manifest(d.parent)
    p=js(d/'protocol.json');lock=js(d/'plan.json');qa=js(d/'qa.json')
    assert p==js(here/'protocol.json') and lock==js(here/'locked_plan.json')
    assert p['seed']==42 and p['primary']==.01 and p['tolerance']==1e-9
    U=[f'S{l}_{i}' for l in range(4) for i in range(4000,4024)]
    assert U==p['windows'] and p['windows_without_pilot']==[u for u in U if int(u[-4:])>4001]
    for name,h in lock['files'].items():assert sha(d/name)==h,name
    for name,h in lock['programs'].items():assert sha(here/name)==h,name
    for base,files in [(here.parent,p['sources']),(d.parent/'frozen',p['frozen'])]:
        if (base/'v41').exists() or (base/'inputs.csv').exists():
            for f,h in files.items():assert sha(base/f)==h,f
    assert qa['plan_sha']==sha(d/'plan.json') and qa['inputs']==qa['windows']==qa['double_base']==96
    assert not any(qa['errors'].values()) and qa['drained'] and not qa['failures'] and not qa['holdout_runs']
    assert qa['max_occupancy']<=2 and qa['scalar_error']<1e-8 and qa['reward_error']<1e-5
    pop=read(d,'population');base=read(d,'baseline');states=read(d,'states')
    B=bucket([r for r in base if r['kind']=='ALL'],'uid');S=bucket(states,'sid')
    assert list(B)==U and len(base)==384
    assert len(S)==len(states)==lock['states']==qa['states']==960
    assert sum(int(r['nodes']) for r in B.values())==qa['matched_actions']
    for r in base:
        assert r['J']==r['historical_J'] and r['exact_actions']==r['exact_events']=='1'
        near(r['J'],sum(float(r[k]) for k in ['cost_T','cost_U','cost_E']))
    cells=defaultdict(list)
    for z in states:
        cells[z['uid'],z['stratum'],z['kind'],z['period']].append(z)
        near(1/float(z['inclusion']),z['weight'])
    for u in U:
        r=[x for x in pop if x['uid']==u];st=[x for x in states if x['uid']==u]
        assert len(r)==48 and len(st)==10 and sum(int(v['population']) for v in r)==int(B[u]['nodes'])
        for v in r:
            subset=cells[u,v['stratum'],v['kind'],v['period']]
            assert len(subset)==int(v['sampled'])
            assert all(s['inclusion']==v['inclusion'] for s in subset)
            if int(v['population']):near(v['inclusion'],int(v['quota'])/int(v['stratum_N']))
        near(sum(float(s['weight']) for s in st),sum(int(v['population']) for v in r if v['stratum']!='F'))
    group=defaultdict(list);tried={}
    for c in read(d,'candidates'):
        group[c['sid']].append(c)
        if c['bid']:
            assert c['bid'] not in tried
            tried[c['bid']]=c
    assert sum(map(len,group.values()))==lock['eligible']
    for sid,st in S.items():
        a=group[sid];n=int(st['ready']);m=int(st['cores'])
        assert int(st['legal_pairs'])==n*m
        assert len(a)==int(st['eligible'])==len({(r['job'],r['node'],r['core']) for r in a})
        assert min(len(a),12)==int(st['searched'])==sum(bool(c['bid']) for c in a)
        for g,expected in zip('TRJ',[n-1,m-1,(n-1)*(m-1)]):
            assert int(st['available_'+g])==expected==sum(g in c['groups'] for c in a)
            assert int(st['searched_'+g])==sum(g in c['groups'] and bool(c['bid']) for c in a)
        for c in a:
            diff=(c['job'],c['node'])!=(st['base_job'],st['base_node']);core=c['core']!=st['base_core']
            assert ('J' in c['groups'])==(diff and core) and ('R' in c['groups'])==(not diff and core)
            if 'T' in c['groups']:
                top=min((float(z['finish']),int(z['core'])) for z in a if (z['job'],z['node'])==(c['job'],c['node']))
                assert diff and (float(c['finish']),int(c['core']))==top
    del group
    a=read(d,'audit');hist=read(d,'baseline_audit')
    audit=bucket(a,'bid');rows=read(d,'branches');b=bucket(rows,'bid')
    assert set(audit)==set(b)==set(tried) and len(rows)==len(b)==len(a)==qa['branches']==qa['replayed']==lock['branches']<=11520
    assert len(hist)==96 and sum(int(z['nodes']) for z in a+hist)==qa['assignments']
    assert sum(int(z['restored_steps']) for z in a)==qa['restored']
    for v in a+hist:
        assert v['input']==B[v['uid']]['input'] and v['drained']=='True' and int(v['occupied_max'])<=2
        assert all(int(v[k])==0 for k in qa['errors'])
        near(float(v['reward'])/int(v['n']),-float(v['J']))
    selected=defaultdict(list)
    for r in rows:
        u=r['uid'];bid=r['bid'];v=audit[bid]
        assert all(r[k]==x for k,x in tried[bid].items())
        assert r['input']==B[u]['input'] and r['trace']==v['actions_sha'] and r['legal']==r['prefix_ok']=='1'
        assert int(r['restored_steps'])==int(v['nodes'])-int(r['step'])-1
        near(r['new_J'],v['J']);near(r['base_J'],B[u]['J'])
        near(r['deltaJ'],float(r['base_J'])-float(r['new_J']))
        near(r['target_gain'],float(r['target_J0'])-float(r['target_J1']))
        near(r['deltaJ'],(float(r['target_gain'])+float(r['other_gain']))/int(r['jobs']))
        near(r['new_J'],sum(float(r['new_'+k]) for k in ['cost_T','cost_E','cost_U']))
        selected[r['sid']].append(r)
    op=read(d,'opportunities')
    for o in op:
        sub=[r for r in selected[o['sid']] if o['group']=='ALL' or o['group'] in r['groups']]
        x=max(0.,max(float(r['deltaJ']) for r in sub))
        near(x,o['best']);assert int(o['material'])==int(x>.01) and int(o['any'])==int(x>1e-9)
    for z in read(d,'interactions'):
        t,r,j=[b[z[key]] for key in 'TRJ']
        assert t['sid']==r['sid']==j['sid']==z['sid'] and t['core']==t['base_core'] and r['core']==j['core']
        assert (t['job'],t['node'])==(j['job'],j['node'])
        near(z['interaction'],float(j['deltaJ'])-float(t['deltaJ'])-float(r['deltaJ']))
    for s in read(d,'summary'):
        if s['axis'] not in ['ALL','load']:continue
        rr=[o for o in op if o['group']==s['group'] and (s['axis']=='ALL' or s['value']==o['load']) and
            (s['scope']=='all' or int(o['uid'][-4:])>4001)]
        assert len(rr)==int(s['n'])
        w=[float(o['weight']) if s['weighting']=='ipw' else 1. for o in rr]
        mean=lambda k:math.fsum(float(o[k])*v for o,v in zip(rr,w))/math.fsum(w)
        near(mean('material'),s['rate']);near(mean('best'),s['mean_best']);near(mean('searched')/mean('eligible'),s['coverage'])
    for r in read(d,'scores'):
        assert int(r['fold'])==(int(r['uid'][-4:])-4000)%6
        assert r['scope']=='all' or int(r['uid'][-4:])>=4002
    for name in ['intervals','screen_intervals']:
        for r in read(d,name):
            assert float(r['low'])<=float(r['high']) and 0<int(r['valid'])<=5000
    for r in read(d,'catalog'):
        if (d/'traces').exists():
            path=d/'traces'/(r['uid']+'.bin')
            assert sha(path)==r['actions'] and len(zlib.decompress(path.read_bytes()))==int(r['n'])*int(B[r['uid']]['nodes'])*4
    print('PASS',len(U),'windows,',len(S),'states,',len(rows),'branches,',len(op),'group-state outcomes. Traces on disk:',(d/'traces').exists())
if __name__=='__main__':check(Path(sys.argv[1]))
