"""Budgeted history verification. Exact V5.1 dispatch order is checked against fresh EDF after the one edit."""
from common import *
from archive import matrices,write,read_mats,TYPES
from concurrent.futures import ProcessPoolExecutor,as_completed
import random,pickle,traceback
w,o=setup_args();rt=w/'runtime';store=w/'records'
os.environ['IN51']=str(rt/'frozen');os.environ['OUT51']=str(rt/'results')
sys.path.insert(0,str(rt/'v51'))
import run51 as r
from design import features
from pilot import digest as array_hash
assert r.Environment.__module__=='engine'
def rng():return digest(pickle.dumps((random.getstate(),np.random.get_state()),5))
def pre(s,k,sn,st):
    assert sn['step']==k and sn['event']==len(s.inc) and sn['t']==s.t==float(st['time'])
    assert sn['tail']==s.tail and sn['count']==s.count and sorted(s.active)==sn['active']
    ready=sorted(s.ready);assert ready==list(map(tuple,sn['ready']))
    assert all(s.release_ready[i,v]==t for i,v,t in sn['ready_since'])
    legal=[(i,v,q) for i,v in ready for q,n in enumerate(s.count) if n<2]
    assert list(map(tuple,sn['actions']))==legal and sn['wait']==s.can_wait()
    assert tuple(sn['base'])==s.choose('EDF')==r.action(st,'base_')
    # Keep all simulator-internal future information confined to this equality check.
    return dict(prefix=digest(pickle.dumps([s.tasks,s.links,s.clock,s.inc],5)),
        hidden=digest(pickle.dumps([s.events,s.completed,s.done,s.energy,s.expire,s.overdue,s.slope],5)),
        before_rng=rng(),legal_hash=digest(repr(legal).encode()),legal=len(legal),ready=len(ready),event=len(s.inc))
def run(u):
    random.seed(42);np.random.seed(42);start=time.perf_counter();cpu=time.process_time()
    root=store/u;phase=sys.argv[3];logs=w/'logs';pilot=U[u]==1
    inp=w/'inputs'/(u+'.json')
    assert u in U and sha(inp)==next(x['packet_sha'] for x in rows(o/'windows.csv') if x['uid']==u)
    packet=load(inp);branches=packet['branches']
    x,ref=r.history(u);js=r.input_jobs(u);frozen=r.H[u]['input']
    assert sha(rt/'frozen/inputs'/(u+'.json.gz'))==frozen
    js_sha=digest(pickle.dumps(js,5));exogenous=digest(repr([z['at'] for z in js]).encode())
    hist=r.decode(u,x,len(branches));old=r.codes(x['actions']);orig=x['actions'].tolist()
    plans={int(z['m']['step']):z for z in branches};assert len(plans)==10
    points={}
    with gzip.open(E/'data/snapshots'/(u+'.jsonl.gz'),'rb') as f:
        for line in f:
            sn=json.loads(line);k=sn['step'];assert digest(line)==plans[k]['m']['snap_sha'];points[k]=sn
    root.mkdir(parents=True,exist_ok=True)
    for t in TYPES:(root/t).mkdir(exist_ok=True)
    def single(item,idx,base,prefixes):
        isbase=item is None
        bid='BASE' if isbase else item['m']['bid']
        state=None if isbase else item['st'];k0=-1 if isbase else int(state['step'])
        proof=packet['baseline'] if isbase else item['proof']
        logp=root/(bid+'.json')
        assert not logp.exists(),bid
        marker=logs/(bid+'_'+u+'.started')
        with marker.open('x') as f:f.write(time.strftime('%Y-%m-%dT%H:%M:%S%z'))
        t0=time.perf_counter();r0=rng()
        s=r.Environment(js);r.advance(s);paired={}
        for k,orig_action in enumerate(orig):
            a=s.choose('EDF')
            if isbase or k<=k0:
                assert a==tuple(orig_action) and s.t==x['time'][k]
            if isbase and k in plans:
                prefixes[str(k)]=pre(s,k,points[k],plans[k]['st'])
            if k==k0:
                paired=pre(s,k,points[k],state)
                assert paired==prefixes[str(k)]
                a=r.action(item['c'])
                assert a!=tuple(orig_action) and list(a) in points[k]['actions']
                assert all(str(v)==str(item['c'][f]) for f,v in features(s,a).items())
            r.check_legal(s,a);s.step(a);r.advance(s)
        assert s.terminal and not s.events and not s.active and not any(s.count) and not s.ready and len(s.done)==len(js)
        assert len(s.admitted)==len(js) and digest(pickle.dumps(js,5))==js_sha and r0==rng()
        jj=s.results()
        traces=dict(tasks_sha=array_hash(s.tasks),links_sha=array_hash(s.links),clock_sha=array_hash(s.clock),reward_sha=array_hash(s.inc))
        assert all(v==proof[k] for k,v in traces.items()) and proof['input']==frozen
        assert proof['drained']=='True' and all(int(proof[f])==0 for f in ('illegal','capacity','unfinished','overlap','dependency','nonfinite'))
        codes=r.codes(np.asarray(s.tasks)[:,:3])
        assert np.array_equal(codes,old if isbase else hist[idx])
        if isbase:
            assert all(str(v)==b[k] for j,b in zip(jj,ref,strict=True) for k,v in j.items())
            dump(root/'prefixes.json',prefixes)
        else:assert digest(codes.tobytes())==item['m']['actions_sha']
        J=math.fsum(j['J'] for j in jj);check(J,len(js)*float(proof['J']))
        er=check(-math.fsum(s.inc),J)
        # Evidence is extracted after drain. No observer writes to the engine.
        mats=matrices(s,jj)
        assert traces==dict(tasks_sha=array_hash(s.tasks),links_sha=array_hash(s.links),clock_sha=array_hash(s.clock),reward_sha=array_hash(s.inc))
        assert rng()==r0 and jj==s.results()
        row=dict(uid=u,sid='BASE' if isbase else state['sid'],bid=bid,phase=phase,sim_end=s.t,
           jobs=len(js),nodes=len(codes),waits=len(s.clock),input_sha=frozen,arrival_sha=exogenous,actions_sha=digest(codes.tobytes()),
           **traces,J=J,reward_error=er,drained=1,recorder_exact=1,rng_exact=1,prefix_exact=1,legal_exact=1,
           deltaJ='',v51_error='',e1_error='',target_error='',other_error='',source_error='',status='PASS')
        if not isbase:
            gains=base[2][:,10]-mats[2][:,10];delta=-math.fsum(gains)
            c=item['c'];a=int(c['job']);b=int(c['base_job'])
            row.update(deltaJ=delta,v51_error=check(delta,-len(js)*float(c['deltaJ'])),e1_error=check(delta,float(item['e1']['deltaJ'])),
                target_error=check(gains[a],float(c['target_gain'])),source_error=check(gains[b],float(c['source_gain'])),
                other_error=check(-delta-gains[a],float(c['other_gain'])))
            check(-delta,float(c['sum_gain']))
        index=write(root,bid,mats,base)
        row['seconds']=time.perf_counter()-t0
        dump(logp,dict(row=row,state=paired,blocks=index))
        return mats
    if phase=='remaining' and pilot:
        base=read_mats(root,'BASE');prefixes=load(root/'prefixes.json')
    else:
        prefixes={};base=single(None,None,None,prefixes)
    count=0
    for j,z in enumerate(branches):
        if z['m']['phase']!=phase:continue
        single(z,j,base,prefixes);count+=1
    size=sum(p.stat().st_size for p in root.glob('*/*.z'))
    rec=dict(uid=u,phase=phase,branches=count,elapsed_s=time.perf_counter()-start,cpu_s=time.process_time()-cpu,peak_MiB=peak(),bytes_to_date=size)
    dump(logs/(phase+'_'+u+'.json'),rec)
    return rec
def verify_records(phase):
    results=[];idx=[]
    for u in U:
        if phase=='pilot' and U[u]!=1:continue
        root=store/u;expected=load(w/'inputs'/(u+'.json'))['branches']
        for bid in ['BASE']+[z['m']['bid'] for z in expected if phase!='pilot' or z['m']['phase']==phase]:
            z=load(root/(bid+'.json'));a=z['row'];assert a['status']=='PASS'
            results.append(dict(**a,**{k:z['state'].get(k,'') for k in ['prefix','hidden','before_rng','legal_hash','legal','ready','event']}))
            for t in z['blocks']:idx.append(dict(uid=u,sid=a['sid'],bid=bid,trajectory='base' if bid=='BASE' else 'edit',**t))
    table(o/('pilot_audit.csv' if phase=='pilot' else 'replay_audit.csv'),results)
    table(o/('pilot_index.csv' if phase=='pilot' else 'event_trace_index.csv'),idx)
    if phase=='pilot':
        assert len(results)==52;dump(o/'pilot_pass.json',dict(bases=4,edits=48,sha=sha(o/'pilot_audit.csv'),passed=True))
    else:assert len(results)==2758
    log('PASS',phase,'verified trajectories',len(results),'compressed blocks',len(idx),'bytes',sum(x['bytes'] for x in idx))
def main():
    phase=sys.argv[3];assert phase in ('pilot','remaining')
    for z in rows(o/'runtime_hashes.csv'):assert sha(rt/z['path'])==z['sha256']
    (w/'logs').mkdir(exist_ok=True)
    if phase=='remaining':
        assert sha(o/'pilot_audit.csv')==load(o/'pilot_pass.json')['sha']
    us=[u for u in U if phase=='remaining' or U[u]==1]
    log(phase,'START',len(us));t=time.perf_counter()
    with ProcessPoolExecutor(max_workers=min(8,len(us))) as pool:
        tasks={pool.submit(run,u):u for u in us[::-1]}
        for f in as_completed(tasks):
            try:log(f.result())
            except Exception as e:
                for g in tasks:g.cancel()
                dump(w/'logs'/('failure_'+tasks[f]+'.json'),dict(uid=tasks[f],phase=phase,exception=type(e).__name__,lines=[t.lineno for t in traceback.extract_tb(e.__traceback__)]))
                raise
    verify_records(phase);log('elapsed_s',time.perf_counter()-t)
if __name__=='__main__':main()
