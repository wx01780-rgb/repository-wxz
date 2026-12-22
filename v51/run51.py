"""Formal single-step diagnostics. Immutable engine and V5.0 candidate routine."""
from pathlib import Path
import os,sys,time,math,hashlib,json,platform,traceback,zlib
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
D=Path(os.environ.get('OUT51','HGAT_V51/results')).resolve()
F=Path(os.environ.get('IN51','HGAT_V51/frozen')).resolve()
os.environ['PILOT_INPUT']=str(F)
os.environ['PILOT_DIR']=str(D)
sys.path.insert(0,str(ROOT/'v50'))
from pilot import (input_jobs,advance,DEV,read,save,table,records,sha,np,Environment,select,
    check_legal,record_cost,generate,INDEX,history,proof,simulate,action,H,W,candidates,stratum)
from workload import SPEED
P=read(HERE/'protocol.json');U=P['windows'];EPS=P['tolerance']
assert __debug__ and P['seed']==42 and U==[f'S{c}_{i}' for c in range(4) for i in range(4000,4024)]
assert set(U)==set(H) and len(P['windows_without_pilot'])==88
assert not D.is_relative_to(F) and not any(5000<=int(r['index'])<=5023 for r in INDEX.values())
def freeze():
    for base,key in [(ROOT,'sources'),(F,'frozen')]:
        for f,h in P[key].items():assert sha(base/f)==h,f
def draw(uid,x,js):
    pools=defaultdict(lambda:defaultdict(list))
    for k,((i,u,q),t,n,m) in enumerate(zip(x['actions'],x['time'],x['ntask'],x['ncore'],strict=True)):
        pools[stratum(n,m)]['T'+str(js[i]['kind']),min(3,int(t/(10/3)))].append(k)
    gen=np.random.default_rng([42,int(uid[1]),int(uid[-4:]),51])
    quota=dict.fromkeys('BTRF',0)
    for _ in range(10):
        for key in 'BTR':
            if sum(quota.values())<10 and quota[key]<sum(map(len,pools[key].values())):quota[key]+=1
    pop=[];chosen={}
    for key in 'BTRF':
        cells=pools[key];a=[];q=quota[key]
        for cell in sorted(cells):a.extend(map(int,gen.permutation(cells[cell])))
        n=len(a);p=q/n if n else 0.
        if n and key!='F':assert 0<p<=1
        start=int(gen.integers(n)) if q else -1
        take={a[(j*n+start)//q] for j in range(q)}
        assert len(take)==q
        for kind,b in [(f'T{t}',z) for t in range(1,4) for z in range(4)]:
            ids=cells.get((kind,b),[]);sub=take.intersection(ids)
            r=dict(uid=uid,load=uid[:2],stratum=key,kind=kind,period=b,population=len(ids),stratum_N=n,
                   quota=q,sampled=len(sub),inclusion=p if ids else 0.,start=start)
            pop.append(r)
            for k in sub:chosen[k]=r
    assert len(chosen)==10
    return chosen,pop
def task_fields(s,job,u):
    j=s.jobs[job];assert job in s.active and (job,u) in s.ready
    cp=[0.]*len(j['nodes'])
    for k in range(len(cp)-1,-1,-1):
        v=j['nodes'][k];cp[k]+=v['c']/max(SPEED)
        for p,_ in v['pred']:cp[p]=max(cp[p],cp[k])
    return dict(priority=j['p'],limit=j['D'],cp=cp[u],cp_slack=j['at']+j['D']-s.t-cp[u],
          ready_age=s.t-s.release_ready[job,u])
def base(uid):
    js=input_jobs(uid);assert js==generate(int(uid[1]),int(uid[-4:]))
    x,ref=history(uid)
    picks,pop=draw(uid,x,js)
    states=[];cand=[]
    s=Environment(js);advance(s)
    for k,orig in enumerate(x['actions'].tolist()):
        a,info=select(s,None,None,'2')
        assert a==tuple(orig) and s.t==x['time'][k]
        assert tuple(info)==tuple(x[key][k] for key in ['ready','ncore','ntask','non_edf','gap'])
        if k in picks:
            st,cs=candidates(uid,k,s,a,picks[k])
            st.update(weight=1/st['inclusion'],ready_jobs=len({i for i,u in s.ready}),
                occupied=sum(s.count),idle=sum(t<=s.t for t in s.tail),
                **{'base_'+key:v for key,v in task_fields(s,*a[:2]).items()})
            for c in cs:c.update(**task_fields(s,c['job'],c['node']))
            states.append(st);cand.extend(cs)
        check_legal(s,a);s.step(a);advance(s)
    jj,p=proof(s,uid,uid);v=np.asarray(s.tasks)
    assert np.array_equal(v[:,6],x['finish']) and np.array_equal(v[:,7],x['queue'])
    assert all(str(v)==b[key] for r,b in zip(jj,ref,strict=True) for key,v in r.items())
    assert p['J']==float(H[uid]['J'])
    other=simulate(js,x,None,None)
    jr,pr=proof(other,uid,uid)
    assert p==pr and jj==jr and s.tasks==other.tasks and s.links==other.links and s.clock==other.clock and s.inc==other.inc
    assert js==input_jobs(uid)
    rows=[]
    for kind in range(4):
        sub=[j for j in jj if not kind or j['kind']=='T'+str(kind)]
        r=record_cost(sub)
        old=next(z for z in W if z['uid']==uid and int(z['kind'])==kind)
        assert all(float(old[key])==val for key,val in r.items())
        rows.append(dict(uid=uid,load=uid[:2],kind='T'+str(kind) if kind else 'ALL',jobs=len(sub),nodes=old['nodes'],
            **r,historical_J=old['J'],error=r['J']-float(old['J']),exact_actions=1,exact_events=1,input=p['input']))
    return rows,pop,states,cand,[p]
def plan(w):
    freeze();D.mkdir(parents=True,exist_ok=False)
    for name in ['traces','windows','failures','verified']:(D/name).mkdir()
    save(D/'protocol.json',P)
    with ProcessPoolExecutor(max_workers=w) as pool:data=list(pool.map(base,U))
    lock={}
    for f,parts in zip(['baseline','population','states','candidates','baseline_audit'],zip(*data)):
        path=D/(f+'.csv');table(path,[r for part in parts for r in part]);lock[path.name]=sha(path)
    st=records(D/'states.csv');cand=records(D/'candidates.csv');bids=[r['bid'] for r in cand if r['bid']]
    assert len(bids)==len(set(bids))<=11520 and len(st)==960
    save(D/'plan.json',dict(files=lock,branches=len(bids),states=len(st),eligible=len(cand),
      python=platform.python_version(),numpy=np.__version__,platform=sys.platform,arch=platform.machine(),
      programs={p.name:sha(p) for p in [HERE/'run51.py',HERE/'protocol.json']}))
    print('Locked',len(st),len(cand),len(bids),flush=True)
def locked():
    freeze();plan=read(D/'plan.json')
    for f,h in plan['files'].items():assert sha(D/f)==h
    for f,h in plan['programs'].items():assert sha(HERE/f)==h
    assert not list((D/'failures').glob('*.txt'))
    states={r['sid']:r for r in records(D/'states.csv')}
    groups={uid:[] for uid in U}
    for r in records(D/'candidates.csv'):
        if r['bid']:
            st=states[r['sid']];groups[st['uid']].append((st,r))
    assert sum(map(len,groups.values()))==plan['branches']<=11520
    return groups
def codes(actions):
    v=np.asarray(actions,dtype=np.uint32)
    assert (v[:,0]<65536).all() and (v[:,1]<256).all() and (v[:,2]<34).all()
    return ((v[:,0]<<16)|(v[:,1]<<8)|v[:,2]).astype('<u4')
def unpack(data):
    return np.column_stack((data>>16,(data>>8)&255,data&255))
def delta_file(uid):
    return D/'traces'/(uid+'.bin')
def decode(uid,x,n):
    raw=zlib.decompress(delta_file(uid).read_bytes())
    a=np.frombuffer(raw,dtype='<u4').reshape(n,len(x['actions']))
    return a^codes(x['actions'])
def evaluate(uid,items):
    x,ref=history(uid);js=input_jobs(uid)
    masks=[];rows=[];aud=[];before={key:math.fsum(float(r[key]) for r in ref)/len(ref) for key in ('J','T','E','U','late','cost_T','cost_E','cost_U')}
    target0=np.array([float(r['J']) for r in ref])
    old=codes(x['actions'])
    for st,c in items:
        t=time.perf_counter();bid=c['bid'];k=int(st['step']);i=int(c['job']);b=int(st['base_job'])
        s=simulate(js,x,st,c);elapsed=time.perf_counter()-t
        jj,p=proof(s,uid,bid);a=np.asarray(s.tasks);z=codes(a[:,:3])
        assert np.array_equal(z[:k],old[:k]) and np.array_equal(a[:k,3],x['time'][:k])
        assert np.array_equal(a[:k,6],x['finish'][:k]) and tuple(a[k,:3])==action(c)
        masks.append(z^old)
        p.update(actions_sha=hashlib.sha256(z.tobytes()).hexdigest(),restored_steps=len(a)-k-1)
        assert all(int(r['job'])==j==v['job'] for j,(r,v) in enumerate(zip(ref,jj,strict=True)))
        gains=target0-np.array([r['J'] for r in jj]);total=math.fsum(gains);out=record_cost(jj)
        assert abs(out['J']-p['J'])<EPS and abs(before['J']-out['J']-total/len(jj))<EPS
        desc={key:st[key] for key in ('uid','load','stratum','period','step','time','inclusion','weight','base_job','base_node','base_core','base_kind','eligible','searched')}
        row=dict(**desc,**c,legal=1,prefix_ok=1,restored_steps=p['restored_steps'],input=p['input'],
            changed=int(np.count_nonzero(z!=old)),jobs=len(jj),affected=int(np.sum(abs(gains)>EPS)),
            target_gain=gains[i],source_gain=gains[b],other_gain=math.fsum(gains[:i])+math.fsum(gains[i+1:]),
            target_J0=ref[i]['J'],target_J1=jj[i]['J'],sum_gain=total,deltaJ=before['J']-out['J'],trace=p['actions_sha'])
        for name in out:
            row['base_'+name]=before[name];row['new_'+name]=out[name]
            row['target_gain_'+name]=float(ref[i][name])-jj[i][name]
        row.update(sim_s=elapsed,elapsed_s=time.perf_counter()-t)
        rows.append(row);aud.append(p)
    assert js==input_jobs(uid)
    path=delta_file(uid);path.write_bytes(zlib.compress(np.asarray(masks,dtype='<u4').tobytes(),6))
    assert np.array_equal(decode(uid,x,len(rows))^old,np.asarray(masks))
    for f,rr in [('branches',rows),('audit',aud)]:table(D/'windows'/(uid+'_'+f+'.csv'),rr)
    done=dict(uid=uid,n=len(rows),actions=sha(path),size=path.stat().st_size,
        **{f:sha(D/'windows'/(uid+'_'+f+'.csv')) for f in ('branches','audit')})
    save(D/'windows'/(uid+'.json'),done)
    return done
def reconstruct(uid,js,seq,st,c):
    s=Environment(js);advance(s)
    k0=int(st['step'])
    for k,a in enumerate(seq):
        a=tuple(a);check_legal(s,a)
        recommended,_=select(s,None,None,'2')
        if k==k0:
            assert a==action(c)!=recommended==action(st,'base_') and s.t==float(st['time'])
        else:assert a==recommended
        s.step(a);advance(s)
    return s
def recheck(uid,items):
    x,ref=history(uid);js=input_jobs(uid);done=read(D/'windows'/(uid+'.json'))
    assert done['n']==len(items) and done['actions']==sha(delta_file(uid))
    seq=decode(uid,x,len(items))
    for f in ('audit','branches'):assert sha(D/'windows'/(uid+'_'+f+'.csv'))==done[f]
    prior=records(D/'windows'/(uid+'_audit.csv'));rows=records(D/'windows'/(uid+'_branches.csv'))
    for (st,c),a,p,r in zip(items,seq,prior,rows,strict=True):
        k=int(st['step']);i=int(c['job']);bid=c['bid']
        assert bid==p['bid']==r['bid'] and hashlib.sha256(a.tobytes()).hexdigest()==p['actions_sha']==r['trace']
        assert np.array_equal(a[:k],codes(x['actions'][:k]))
        s=reconstruct(uid,js,unpack(a).tolist(),st,c)
        jj,proof2=proof(s,uid,bid)
        assert all(p[key]==str(val) for key,val in proof2.items())
        for key in ('J','E','T','late','U','cost_T','cost_E','cost_U'):
            diff=math.fsum(float(o[key])-v[key] for o,v in zip(ref,jj))/len(jj)
            assert abs(float(r['base_'+key])-float(r['new_'+key])-diff)<1e-11
            assert float(ref[i][key])-jj[i][key]==float(r['target_gain_'+key])
        assert abs(float(r['deltaJ'])-math.fsum(float(o['J'])-v['J'] for o,v in zip(ref,jj))/len(jj))<1e-11
    assert js==input_jobs(uid)
    return done
def process(args):
    uid,items,mode=args
    try:
        file=D/'windows'/(uid+'.json');flag=D/'verified'/(uid+'.json')
        if mode=='run' and not file.exists():evaluate(uid,items)
        if mode=='replay' or not flag.exists():
            done=recheck(uid,items)
            if mode=='run':save(flag,done)
        else:done=read(flag)
        return done
    except Exception:
        if mode=='run':(D/'failures'/(uid+'.txt')).write_text(traceback.format_exc(),'utf8')
        raise
def run(mode,w):
    groups=locked();t=time.perf_counter()
    if mode=='run':assert not (D/'qa.json').exists()
    todo=sorted(U,key=lambda u:(-int(u[1]),u))
    with ProcessPoolExecutor(max_workers=w) as pool:
        for n,done in enumerate(pool.map(process,[(u,groups[u],mode) for u in todo]),1):
            if n%4==0:print(mode,n,done['uid'],round(time.perf_counter()-t,1),flush=True)
    if mode=='replay':return
    catalog=[];audit=[];rows=[]
    for uid in U:
        done=read(D/'verified'/(uid+'.json'))
        assert done==read(D/'windows'/(uid+'.json')) and sha(delta_file(uid))==done['actions']
        catalog.append(done)
        for f,acc in [('branches',rows),('audit',audit)]:
            path=D/'windows'/(uid+'_'+f+'.csv');assert sha(path)==done[f];acc.extend(records(path))
    assert len(rows)==len(audit)==read(D/'plan.json')['branches']==len(set(r['bid'] for r in rows))
    for f,rr in [('catalog',catalog),('branches',rows),('audit',audit)]:table(D/(f+'.csv'),rr)
    baseproof=records(D/'baseline_audit.csv');allrows=baseproof+audit
    qa=dict(version='V5.1',plan_sha=sha(D/'plan.json'),windows=96,matched_actions=sum(int(z['nodes']) for z in baseproof),
      double_base=96,states=960,branches=len(rows),trajectories=len(allrows),replayed=len(audit),
      assignments=sum(int(z['nodes']) for z in allrows),restored=sum(int(z['restored_steps']) for z in audit),
      inputs=len({r['input'] for r in allrows}),max_occupancy=max(int(r['occupied_max']) for r in allrows),
      scalar_error=max(float(r['scalar_error']) for r in allrows),reward_error=max(float(r['reward_error']) for r in allrows),
      errors={key:sum(int(x[key]) for x in allrows) for key in ['illegal','dependency','overlap','capacity','unfinished','nonfinite']},
      drained=all(x['drained']=='True' for x in allrows),failures=len(list((D/'failures').glob('*.txt'))),
      holdout_runs=0,workers=w,wall_s=time.perf_counter()-t,trace_bytes=sum(x['size'] for x in catalog))
    assert qa['inputs']==96 and qa['drained'] and not sum(qa['errors'].values()) and not qa['failures']
    save(D/'qa.json',qa);print(qa)
if __name__=='__main__':
    mode=sys.argv[1];w=int(sys.argv[2])
    if mode=='plan':plan(w)
    elif mode in ('run','replay'):run(mode,w)
    else:raise ValueError(mode)
