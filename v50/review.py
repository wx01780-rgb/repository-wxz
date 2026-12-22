"""Verify the public pilot release using Python 3.12 only. Works without weights or a simulator."""
from pathlib import Path
import hashlib,json,sys,math
from stats import analyze,read,render,select
def sha(p):
    with p.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def near(x,y):assert abs(float(x)-float(y))<1e-10,(x,y)
def check(d):
    assert __debug__
    d=d.resolve()
    def metadata(name):return json.loads((d/(name+'.json')).read_text('utf8'))
    for base in (d,d.parent):
        if base!=d and not (base/'v50').is_dir():continue
        m=base/'SHA256SUMS.txt'
        if not m.is_file():continue
        for line in m.read_text('utf-8-sig').splitlines():
            h,fn=line.split('  ',1)
            assert (base/fn).resolve().is_relative_to(base) and sha(base/fn)==h,fn
    here=Path(__file__).resolve().parent
    plan=metadata('plan');qa=metadata('qa');p=metadata('protocol')
    for f,h in plan['files'].items():assert sha(d/f)==h,f
    for f,h in plan['programs'].items():assert sha(here/f)==h,f
    assert sha(d/'protocol.json')==sha(here/'protocol.json')
    for f,h in p['sources'].items():
        if (here.parent/'v41').is_dir():assert sha(here.parent/f)==h,f
    if (d.parent/'frozen').is_dir():
        for f,h in p['frozen'].items():assert sha(d.parent/'frozen'/f)==h,f
    assert qa['passed'] and not sum(qa['errors'].values()) and not qa['failures'] and not qa['holdout_runs']
    assert p['seed']==42 and p['reserve']['intersection']==0 and not p['reserve']['generated']
    assert qa['smoke']['pass'] and qa['smoke']['states']==4 and qa['remaining']['pass']
    assert qa['max_reward_error']<1e-5 and qa['max_cost_check_error']<1e-8 and qa['peak_occupancy']<=2
    hist=read(d,'baseline');pop=read(d,'population');states=read(d,'states')
    cand=read(d,'candidates');b=read(d,'branches');aud=read(d,'audit')
    index={r['bid']:r for r in aud}
    assert len(index)==len(aud)==len(b)+8==qa['trajectories']
    assert len(b)==len(set(r['bid'] for r in b))==qa['branches']==plan['branches']<=384
    assert set(index)==set(p['windows'])|{r['bid'] for r in b}
    assert sum(int(z['nodes']) for z in aud)==qa['checked_assignments']
    assert len(states)==len(set(s['sid'] for s in states))==32
    assert len(plan['smoke_states'])==4 and len({s[:2] for s in plan['smoke_states']})==4
    for r in aud:
        assert r['input']==index[r['uid']]['input'] and r['drained']=='True' and r['replayed']=='1'
        assert not any(int(r[k]) for k in qa['errors'])
        assert int(r['occupied_max'])<=2 and float(r['reward_error'])<1e-5
        near(float(r['reward'])/int(r['n']),-float(r['J']))
        if (d/'traces').is_dir():assert sha(d/'traces'/(r['bid']+'.npz'))==r['archive_sha']
    for u in p['windows']:
        assert int(u[-4:]) in (4000,4001)
        ref=select(hist,uid=u,kind='ALL')[0]
        assert ref['J']==ref['historical_J'] and ref['exact_actions']==ref['exact_events']=='True'
        near(ref['J'],index[u]['J'])
        assert sum(int(r['population']) for r in select(pop,uid=u))==int(ref['nodes'])
        near(sum(int(r['population'])*float(r['inclusion']) for r in select(pop,uid=u)),4)
        assert len(select(states,uid=u))==4
    assert sum(int(r['nodes']) for r in select(hist,kind='ALL'))==qa['matched_actions']
    for s in states:
        sid=s['sid'];n=int(s['ready']);m=int(s['cores'])
        a=select(cand,sid=sid);sub=select(b,sid=sid)
        assert int(s['eligible'])==len(a)==len({(r['job'],r['node'],r['core']) for r in a})
        assert int(s['searched'])==len(sub)==min(12,len(a)) and float(s['inclusion'])>0
        assert any(z['inclusion']==s['inclusion'] and z['population']==s['population'] for z in select(pop,**{k:s[k] for k in ['uid','stratum','period','kind']}))
        for g,count in zip('TRJ',[n-1,m-1,(n-1)*(m-1)]):
            assert int(s['available_'+g])==count==sum(g in z['groups'] for z in a)
            assert int(s['searched_'+g])==sum(g in z['groups'] for z in sub)
        for c in a:
            diff=(s['base_job'],s['base_node'])!=(c['job'],c['node'])
            core=s['base_core']!=c['core']
            assert ('J' in c['groups'])==(core and diff)
            assert ('R' in c['groups'])==(core and not diff)
            if 'T' in c['groups']:
                assert diff and (float(c['finish']),int(c['core']))==min((float(v['finish']),int(v['core'])) for v in a if (v['job'],v['node'])==(c['job'],c['node']))
        for r in sub:
            c=select(a,bid=r['bid'])[0]
            assert all(v==r[k] for k,v in c.items())
            assert r['legal']==r['prefix_ok']=='1' and r['input']==index[r['uid']]['input']
            assert (r['phase']=='smoke')==(sid in plan['smoke_states'])
            assert r['trace']==index[r['bid']]['archive_sha']
            near(r['base_J'],index[s['uid']]['J']);near(r['new_J'],index[r['bid']]['J'])
            near(r['target_gain'],float(r['target_J0'])-float(r['target_J1']))
            near(r['deltaJ'],float(r['base_J'])-float(r['new_J']))
            near(r['deltaJ'],(float(r['target_gain'])+float(r['other_gain']))/int(r['jobs']))
            for pre in ['base_','new_']:
                near(r[pre+'J'],sum(float(r[pre+'cost_'+k]) for k in 'TEU'))
            assert int(r['restored_steps'])==int(index[r['bid']]['nodes'])-int(s['step'])-1
    for name,rr in analyze(d).items():assert (d/(name+'.csv')).read_bytes()==render(rr),name
    print('PASS',len(hist)//4,'windows,',len(states),'states,',len(b),'branches,',len(aud),'audits, 8 derived tables, traces present:',(d/'traces').is_dir())
if __name__=='__main__':check(Path(sys.argv[1]))
