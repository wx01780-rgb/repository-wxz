"""Collect EDF observations without changing the policy. Ground truth comparisons stay outside the recorder."""
from common import *
import gzip
from ledger import Ledger,maskbits
from online import vector

def hardware():
    return dict(dev=DEV,tier=TIER,speed=SPEED,power=[v[2] for v in C['devices']],
        tx=[v[3] for v in C['devices']],links=C['links'])
def visible(j):
    return dict(at=j['at'],src=j['src'],D=j['D'],kind=j['kind'],p=j['p'],
        nodes=[dict(name=v['name'],c=v['c'],out=v['out'],upload=v['upload'],pred=v['pred']) for v in j['nodes']])
def capture(s,u,event,step,seen,a,b):
    new=[[i,visible(s.jobs[i])] for i in sorted(s.active-seen)]
    return enc(dict(uid=u,event=event,step=step,t=s.t,new=new,active=sorted(s.active),ready=sorted(s.ready),
        count=list(s.count),tail=list(s.tail),core_bits=maskbits(s.count),wait=s.can_wait(),policy=a,base=b))
def mask_check(s,legal):
    z=observe(s);mat=z['inputs'][4];ids,cores=z['inputs'][6:]
    assert z['wait']==s.can_wait() and np.array_equal(np.where(mat),[ids,cores])
    assert [(*z['keys'][i],q) for i,q in zip(ids,cores)]==legal and mat.sum()==len(legal)
    return digest(mat.tobytes())
def freeze_point(s,ledger,row,z,legal):
    point=enc(ledger.expand(row));decoded=json.loads(point)
    assert decoded['actions']==list(map(list,legal)) and len(legal)==int(z['actions'])
    obs=mask_check(s,legal)
    # Only a witness. No state.py task tensors are passed to online.vector.
    from ledger import context
    x=context(decoded)
    errors=[];mat=[]
    for a in legal:
        v=vector(x,a)[0];mat.append(v)
        f=frozen_fields(s,a);g=r.task_fields(s,*a[:2])
        for l,b in [('eft_s','finish'),('comm_s','transfer'),('back_s','back'),('proc_s','compute'),
                    ('wait_hat_s','wait'),('energy_hat_J','energy'),('deadline_s','deadline')]:
            errors.append(abs(v[l]-f[b]))
        errors.extend([abs(v['cp_fast_s']-g['cp']),abs(v['age_s']-g['ready_age'])])
    assert max(errors)<=TOL['feature_abs'],max(errors)
    return point,dict(obs_sha=obs,point_sha=digest(point),features_sha=digest(enc(mat)),feature_error=max(errors),
        prefix_sha=digest(enc([s.tasks,s.clock,s.links,s.inc])),event=row['event'],t=row['t'])
def record(js,z,h,repeat):
    u=z['uid'];init();s=r.Environment(js);ledger=Ledger(hardware())
    seen=set();hasher=hashlib.sha256();info=None
    def journal(raw):
        if repeat:assert h.readline()==raw
        else:h.write(raw)
        hasher.update(raw)
        return json.loads(raw)
    hdr=journal(enc(dict(uid=u,hw=ledger.hw,format='E0-v1')))
    ledger=Ledger(hdr['hw']);k=ev=edges=optional=0
    while not s.terminal:
        a=s.choose('EDF');b=s.choose('EDF')
        row=journal(capture(s,u,ev,k,seen,a,b))
        assert row['event']==ev and row['uid']==u and row['t']==s.t and row['step']==k
        seen.update(i for i,_ in row['new'])
        legal,finished=ledger.read(row)
        assert ledger.active==s.active and len(seen)==len(s.admitted)
        assert all(key in s.completed for key in finished) and ledger.completed_count==len(s.completed)
        assert ledger.scheduled_count==len(s.scheduled) and all(s.release_ready[key]==at for key,at in ledger.ready.items())
        assert ledger.count==s.count and ledger.tail==s.tail and row['wait']==s.can_wait()
        # Environment.step rejects non-ready tasks and full/out-of-range cores.
        free=[q for q,n in enumerate(s.count) if n<2]
        live=[(i,v,q) for i,v in sorted(s.ready) for q in free]
        assert legal==live and row['core_bits']==sum(1<<q for q in free)
        edges+=len(live);optional+=int(row['wait'] and bool(live))
        if a is not None and k==int(z['step']):
            assert info is None
            point,info=freeze_point(s,ledger,row,z,live)
            p=OUT/'snapshots'/(u+'.json')
            if repeat:assert point==p.read_bytes()
            else:p.write_bytes(point)
        ledger.dispatch(row)
        s.step(a);ev+=1
        if a is not None:
            assert s.scheduled[a[:2]]==ledger.ass[a[0]][a[1]]==a[2]
            k+=1
    ledger.arrive(s.t,[])
    assert not ledger.active and not ledger.pending and not ledger.ready and ledger.count==s.count
    assert ledger.completed_count==len(s.completed)==k
    if repeat:assert not h.read(1)
    assert info and k==len(s.tasks) and ev==len(s.inc)
    return s,dict(**info,events=ev,dispatch=k,waits=ev-k,optional_wait=optional,
        legal_pairs=edges,exact_events=ev,journal_sha=hasher.hexdigest(),rng_sha=rng_hash())
def process(z):
    u=z['uid'];init();js=r.input_jobs(u);x,ref=r.history(u)
    init();off=r.Environment(js)
    while not off.terminal:off.step(off.choose('EDF'))
    rng=rng_hash();jr,pr=proof(off,u,u)
    assert all(str(v)==b[key] for j,b in zip(jr,ref,strict=True) for key,v in j.items())
    assert all(np.array_equal(np.array(off.tasks)[:,i],x[key]) for i,key in [(3,'time'),(6,'finish'),(7,'queue')])
    assert np.array_equal(np.array(off.tasks)[:,:3],x['actions'])
    path=RAW/(u+'.journal.jsonl.gz')
    with gzip.GzipFile(filename=str(path),mode='wb',mtime=0,compresslevel=3) as h:
        on,d=record(js,z,h,False)
    same(off,on)
    with gzip.open(path,'rb') as h:again,d2=record(js,z,h,True)
    same(on,again)
    assert d==d2 and d['rng_sha']==rng and js==r.input_jobs(u)
    costs=[math.fsum(t['J'] for t in a.results()) for a in (off,on,again)]
    assert len(set(costs))==1
    row=dict(**z,**d,drain_t=off.t,off_J=costs[0],on_J=costs[1],repeat_J=costs[2],
        jobs=len(jr),jobs_sha=digest(enc(jr)),tasks_sha=pr['tasks_sha'],clock_sha=pr['clock_sha'],
        links_sha=pr['links_sha'],reward_sha=pr['reward_sha'],reward_error=pr['reward_error'],
        input_sha=pr['input'],gzip_sha=sha(path),actions_exact=1,clock_exact=1,rng_exact=1,mask_exact=1,
        ready_exact=1,tail_exact=1,count_exact=1,repeat_exact=1,status='PASS')
    save(RAW/(u+'.record.json'),row)
    return dict(events=d['events'],pairs=d['legal_pairs'],feature_error=d['feature_error'])
if __name__=='__main__':
    (OUT/'snapshots').mkdir(exist_ok=True)
    run_workers('record',process)
    table(OUT/'快照一致性测试明细.csv',[load(RAW/(u+'.record.json')) for u in U])
