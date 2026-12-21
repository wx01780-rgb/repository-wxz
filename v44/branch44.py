"""One forced assignment per selected state, then original deterministic C until the system drains."""
from common44 import *
from opportunities import cp_table
def baseline(uid):
    p=OUT/'test/C'/uid;meta=read(p/'audit.json')
    assert sha(p/'trace.npz')==meta['trace'] and sha(p/'jobs.csv.gz')==meta['jobs_sha']
    with np.load(p/'trace.npz') as f:actions=f['I'][:,:3].tolist()
    return actions,records(p/'jobs.csv.gz')
def inspect_action(s,cp,act):
    i,u,q=act;j=s.jobs[i];d=DEV[q]
    _,dur,proc,ret=s.ready[i,u]
    wait,end,energy=local_fields(s,i,u,q)
    return dict(job=i,node=u,core=q,kind=j['kind'],stage=j['nodes'][u]['name'],dev=d,speed=SPEED[d],
        busy=int(s.tail[q]>s.t),input=dur[d],back=ret[d],compute=proc[d],wait=wait,finish=end,energy=energy,
        deadline=j['at']+j['D'],cp=cp[i,u],slack=j['at']+j['D']-s.t-cp[i,u])
def resume(enc,s,a,skipped):
    s.step(a);enc.update(a)
    if skipped:enc.times[enc.loc[a[:2]],0]=s.release_ready[a[:2]]
    advance(s)
def branch(item):
    uid=item['uid'];code=item['code'];step=item['step']
    folder=DST/'branches'/f'{uid}_{code}';folder.mkdir(parents=True,exist_ok=True)
    w=frozen();acts,old=baseline(uid)
    js=input_jobs(uid);cp=cp_table(js);s=Environment(js);advance(s);enc=Encoder(s)
    new=item['job'],item['node'],item['q']
    before=tuple(item['original'])
    assert before!=new and list(before)==acts[step]
    for k,orig in enumerate(acts):
        if k<step:
            resume(enc,s,tuple(orig),True);continue
        a,_=select(s,enc,w,'1')
        if k==step:
            assert a==before
            check_legal(s,new)
            b=inspect_action(s,cp,a);n=inspect_action(s,cp,new)
            if code in 'RI':
                assert a[:2]==new[:2] and b['busy']==0 and n['busy']==int(code=='R')
                assert b['finish']>n['finish']+EPS
                opts=[(local_fields(s,*a[:2],q)[1],q) for q in range(34) if s.count[q]<2]
                assert n['finish']<=min(opts)[0]+EPS
                if code=='R':assert n['finish']+EPS<min(end for end,q in opts if s.tail[q]<=s.t)
            else:
                assert a[2]==new[2]
                if code=='U':assert n['deadline']+EPS<b['deadline']
                if code=='P':assert a[0]==new[0] and n['cp']>b['cp']+EPS
            info=dict(**tag(uid),code=code,step=k,opportunities=item['n'],at=s.t,ntask=len(s.ready),
                ncore=sum(count<2 for count in s.count),**{'old_'+key:v for key,v in b.items()},
                **{'alt_'+key:v for key,v in n.items()})
            a=new
        resume(enc,s,a,False)
    jobs,proof=audit(s);path=folder/'trace.npz';x=np.asarray(s.tasks);A=x[:,:3].astype(np.int32)
    assert np.array_equal(A[:step],np.asarray(acts,dtype=np.int32)[:step])
    np.savez_compressed(path,actions=A,time=x[:,3],finish=x[:,6])
    table(folder/'jobs.csv.gz',jobs)
    diff=np.array([float(r['J'])-v['J'] for r,v in zip(old,jobs)])
    target=new[0];source=before[0];total=math.fsum(diff)
    own=diff[target]
    assert all(int(r['job'])==int(v['job'])==h for h,(r,v) in enumerate(zip(old,jobs)))
    info.update(target=target,target_kind=js[target]['kind'],target_J_old=old[target]['J'],target_J_new=jobs[target]['J'],
        target_gain=own,source_gain=diff[source],other_gain=total-own,system_gain=total,window_gain=total/len(js),
        base_J=math.fsum(float(v['J']) for v in old)/len(js),changed_J=proof['J'],
        changed_actions=int(np.any(A!=np.asarray(acts),axis=1).sum()),affected_jobs=int(sum(abs(diff)>EPS)),
        **{'gain_'+key:float(old[target][key])-jobs[target][key] for key in ['T','E','late','U']},
        trace=sha(path),jobs_sha=sha(folder/'jobs.csv.gz'),reward_error=proof['reward_error'])
    assert abs(info['base_J']-proof['J']-info['window_gain'])<EPS
    save(folder/'audit.json',proof);table(folder/'outcome.csv',[info])
    return [info]
if __name__=='__main__':
    items=[r for uid in reversed(TEST) for r in read(DST/'plans'/(uid+'.json'))['picks']]
    rows=batch(branch,items,int(sys.argv[1]),'single')
    table(DST/'tables/single.csv',rows)
