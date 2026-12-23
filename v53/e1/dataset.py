"""Rebuild all historical snapshots using E0. Audit the full V5.1 branch archive, never a holdout."""
from core import *
from concurrent.futures import ProcessPoolExecutor, as_completed
import zlib, gzip
rt,out=[Path(t).resolve() for t in sys.argv[1:3]]
hist=rt/'results'
os.environ['IN51']=str(rt/'frozen');os.environ['OUT51']=str(hist)
sys.path[:0]=[str(rt/'v51'),str(OLD)]
import run51 as r
from workload import C,DEV,SPEED,TIER
from ledger import Ledger,context,maskbits
from features import COLUMNS,encode,verify_nodes,poison
from design import features as local
def hardware():
    return dict(dev=DEV,tier=TIER,speed=SPEED,power=[v[2] for v in C['devices']],tx=[v[3] for v in C['devices']],links=C['links'])
def descriptor(j):
    return dict(at=j['at'],src=j['src'],D=j['D'],kind=j['kind'],p=j['p'],
           nodes=[dict(name=v['name'],c=v['c'],out=v['out'],upload=v['upload'],pred=v['pred']) for v in j['nodes']])
def row_before(s,uid,book,ev,step,a):
    new=[[i,descriptor(s.jobs[i])] for i in sorted(s.active-book.active)]
    return json.loads(binary(dict(uid=uid,event=ev,step=step,t=s.t,new=new,active=sorted(s.active),ready=sorted(s.ready),
        count=list(s.count),tail=list(s.tail),core_bits=maskbits(s.count),wait=s.can_wait(),policy=a,base=a)))
def probability(uid,k,b,cs):
    # V5.0 rank: three deterministic queues and one random permutation. Paired slots precede filling.
    n=len(cs);actual={i for i,c in enumerate(cs) if c['bid']}
    if len(actual)==n:return np.ones(n),0
    ids=[r.action(c) for c in cs];where={a:i for i,a in enumerate(ids)}
    queues={'T':['deadline','slack','finish'],'R':['finish','energy','wait'],'J':['slack','energy','finish']}
    groups={g:[i for i,c in enumerate(cs) if g in c['groups']] for g in queues}
    fixed={g:list(zip(*[sorted(v,key=lambda i:(cs[i][key],ids[i])) for key in queues[g]])) for g,v in groups.items()}
    sets={g:set(v) for g,v in groups.items()}
    paired=[i for i in groups['T'] if ids[i][2]==b[2]]
    initial=[]
    if paired and groups['R']:
        t=min(paired,key=lambda i:(cs[i]['deadline'],ids[i]));q=fixed['R'][0][0]
        initial=[t,q,where[(*ids[t][:2],ids[q][2])]]
    def sample(gen):
        choices=set(initial);rank={}
        for g,v in groups.items():
            order={}
            for det,j in zip(fixed[g],gen.permutation(len(v))):
                for i in (*det,v[j]):order[i]=None
                if len(order)>=12:break
            rank[g]=iter(order)
        for limit in (4,12):
            for _ in range(limit):
                for g in 'TRJ':
                    if len(choices)>=12:return choices
                    if len(sets[g]&choices)<limit:
                        i=next((j for j in rank[g] if j not in choices),None)
                        if i is not None:choices.add(i)
        return choices
    assert sample(np.random.default_rng([42,int(uid[1]),int(uid[-4:]),2,k]))==actual
    gen=np.random.default_rng([42,531,int(uid[1]),int(uid[-4:]),k])
    count=np.zeros(n)
    for _ in range(512):count[list(sample(gen))]+=1
    assert count.sum()==512*len(actual)
    return count/512,512
def validate_vec(x,b,s,other):
    y,rr,ns=encode(x,b)
    assert (y,rr,ns)==encode(other,b)
    verify_nodes(x,b,y,ns)
    f=local(s,b);g=r.task_fields(s,*b[:2])
    for k,z in [('eft_s','finish'),('comm_s','transfer'),('proc_s','compute'),('back_s','back'),('energy_hat_J','energy'),('wait_hat_s','wait'),('deadline_s','deadline')]:
        assert abs(y[k]-f[z])<=1e-10
    assert abs(y['cp_fast_s']-g['cp'])<=1e-10 and abs(y['age_s']-g['ready_age'])<=1e-10
    return y
def process(args):
    u,states,pool,branches,aud,cat=args
    assert u in U and u==cat['uid']
    js=r.input_jobs(u);x,ref=r.history(u);n=len(js);s=r.Environment(js);k=ev=0
    pick,pop=r.draw(u,x,js);book=Ledger(hardware())
    states={st['sid']:st for st in states};by=grouped(pool,'sid');observed={}
    trace=hist/'traces'/(u+'.bin')
    assert sha(trace)==cat['actions'] and int(cat['n'])==len(branches)
    codes=r.codes(x['actions']);seq=r.decode(u,x,len(branches))
    assert len(seq)==len(aud)==len(branches)
    j0=math.fsum(float(z['J']) for z in ref)
    bset={}
    for row,p,a in zip(branches,aud,seq,strict=True):
        sid,bid=row['sid'],row['bid'];st=states[sid];ix=int(st['step'])
        assert p['bid']==bid and bid not in bset and p['uid']==u and p['input']==row['input']==r.H[u]['input']
        assert p['actions_sha']==row['trace']==digest(a.tobytes()) and np.array_equal(a[:ix],codes[:ix])
        assert all(int(p[key])==0 for key in ['illegal','dependency','overlap','capacity','unfinished','nonfinite'])
        assert p['drained']=='True' and row['legal']==row['prefix_ok']=='1' and int(p['n'])==n==int(row['jobs'])
        assert int(row['restored_steps'])==len(codes)-ix-1==int(p['restored_steps'])
        assert r.action(row)==tuple(r.unpack(a[ix:ix+1])[0]) and a[ix]!=codes[ix]
        dj=-n*float(row['deltaJ'])
        errors=[abs(j0-n*float(row['base_J'])),abs(n*float(row['new_J'])-j0-dj),abs(dj+float(row['sum_gain'])),
                abs(n*float(p['J'])-j0-dj),abs(float(p['reward'])+j0+dj)]
        assert max(errors)<1e-8
        bset[bid]=(row,dj,max(errors))
    # Independent complete EDF replay for the first historical branch in candidate-file order per window.
    first=branches[0];check=r.simulate(js,x,states[first['sid']],first)
    jj,p=r.proof(check,u,first['bid'])
    spot=abs(math.fsum(z['J'] for z in jj)-j0-bset[first['bid']][1])
    assert spot<1e-8 and p['tasks_sha']==aud[0]['tasks_sha'] and p['clock_sha']==aud[0]['clock_sha']
    features=[];labels=[];candidates=[];checks=[];base=[];snaps=[]
    while not s.terminal:
        a=s.choose('EDF')
        row=row_before(s,u,book,ev,k,a)
        legal,completed=book.read(row)
        assert len(s.completed)==book.completed_count and all(z in s.completed for z in completed)
        assert legal==[(i,v,q) for i,v in sorted(s.ready) for q,c in enumerate(s.count) if c<2]
        if a is not None:
            assert a==tuple(x['actions'][k]) and s.t==x['time'][k]
            if k in pick:
                new,cs=r.candidates(u,k,s,a,pick[k]);sid=new['sid'];st=states[sid]
                assert all(st[f]==str(v) for f,v in new.items())
                assert float(st['weight'])==1/float(st['inclusion'])
                snap=book.expand(row);snap_bytes=binary(snap);snaps.append(snap_bytes)
                snap=json.loads(snap_bytes);cx=context(snap);bad=poison(snap)
                assert all(j['at']<=s.t for j in cx['jobs'].values())
                v=validate_vec(cx,a,s,bad)
                base.append(dict(uid=u,sid=sid,**v))
                probs,reps=probability(u,k,a,cs)
                for old,c,prob in zip(by[sid],cs,probs,strict=True):
                    act=r.action(c);bid=c['bid']
                    c.update(**r.task_fields(s,*act[:2]))
                    assert all(old[key]==str(val) for key,val in c.items()) and act in legal and act!=a
                    candidates.append(dict(sid=sid,aid='-'.join(map(str,act)),groups=c['groups'],bid=bid,
                       fixed_inclusion=int(bool(bid)),p_conditional=prob,mc_trials=reps,mc_se=math.sqrt(prob*(1-prob)/reps) if reps else 0))
                    if not bid:continue
                    t,dj,err=bset[bid]
                    assert all(t[key]==old[key] for key in old) and all(st[f]==t[f] for f in ['uid','step','time','inclusion','weight','base_job','base_node','base_core'])
                    assert bid not in observed;observed[bid]=True
                    key=dict(uid=u,sid=sid,bid=bid,aid='-'.join(map(str,act)))
                    y=validate_vec(cx,act,s,bad)
                    features.append(dict(**key,**y))
                    labels.append(dict(**key,jobs=n,base_sum=j0,action_sum=n*float(t['new_J']),v51_mean_gain=t['deltaJ'],
                         deltaJ=dj,delta_mean=dj/n,error=err,actions_sha=t['trace'],prefix_ok=1,drained=1))
                checks.append(dict(uid=u,sid=sid,step=k,event=ev,t=s.t,base='-'.join(map(str,a)),stratum=st['stratum'],
                    event_pi=st['inclusion'],event_weight=st['weight'],legal=len(legal),eligible=len(cs),
                    searched=st['searched'],coverage=st['coverage'],snap_sha=digest(snap_bytes),match=1))
            k+=1
        book.dispatch(row);s.step(a);ev+=1
    assert set(observed)==set(bset) and len(checks)==len(states)==10
    jj,proof=r.proof(s,u,u)
    assert all(str(v)==b[key] for j,b in zip(jj,ref,strict=True) for key,v in j.items())
    assert k==len(codes) and js==r.input_jobs(u) and not s.events
    gz=out/'snapshots'/(u+'.jsonl.gz')
    data=b''.join(snaps);gz.write_bytes(gzip.compress(data,compresslevel=5,mtime=0));assert gzip.decompress(gz.read_bytes())==data
    return (dict(uid=u,input_sha=proof['input'],steps=k,events=ev,jobs=n,states=len(checks),branches=len(labels),eligible=len(candidates),
         archive=cat['actions'],spot_bid=first['bid'],spot_err=spot,all_deltas_err=max(z['error'] for z in labels),status='PASS'),checks,candidates,features,labels,base)
def build():
    for z in rows(out/'inputs.csv'):assert sha(rt/z['path'])==z['sha256']
    qa=read(hist/'qa.json')
    assert qa['branches']==qa['replayed']==10915 and qa['drained'] and not qa['failures'] and not qa['holdout_runs']
    assert set(r.U)==set(U)
    fields=['states','candidates','branches','audit','catalog']
    for name in fields[:2]:assert sha(hist/(name+'.csv'))==read(hist/'plan.json')['files'][name+'.csv']
    st,ca,br,au,ct=[grouped(rows(hist/(name+'.csv')),'sid' if name=='candidates' else 'uid') for name in fields]
    jobs=[(u,st[u],[c for s in st[u] for c in ca[s['sid']]],br[u],au[u],ct[u][0]) for u in U]
    (out/'snapshots').mkdir(exist_ok=True)
    parts={}
    with ProcessPoolExecutor(8) as pool:
        tasks={pool.submit(process,job):job[0] for job in jobs[::-1]}
        for f in as_completed(tasks):
            u=tasks[f];parts[u]=f.result()
            log(u,'PASS',parts[u][0]['branches'],'branches',parts[u][0]['events'],'events')
    sets=[[parts[u][0] for u in U]]+[[z for u in U for z in parts[u][i]] for i in range(1,6)]
    assert list(map(len,sets))==[96,960,46795,10915,10915,960]
    assert len({z['bid'] for z in sets[4]})==10915
    assert len({z['input_sha'] for z in sets[0]})==96
    assert len({z['sid'] for z in sets[1]})==960
    for file,data in zip(['window_audit','states','pool','features','labels','baseline_features'],sets):
        table(out/(file+'.csv'),data)
    old={z['v51_bid']:z for z in rows(E0/'labels_offline.csv') if z['v51_bid']}
    e0={z['bid']:z for z in sets[4] if z['bid'] in old}
    assert len(old)==len(e0)==144
    delta=max(abs(float(old[k]['deltaJ'])-z['deltaJ']) for k,z in e0.items())
    assert delta<1e-8
    for z in rows(E0/'plan.csv'):
        x=next(s for s in sets[1] if s['sid']==z['v51_sid'])
        assert x['snap_sha']==sha(E0/'snapshots'/(z['uid']+'.json'))
    count=sum(z['uid'] in folds() for z in sets[4]);assert count==9531
    save(out/'audit.json',dict(windows=96,states=960,eligible=len(sets[2]),evaluated=10915,formal_rows=count,excluded_rows=10915-count,
       formal_windows=84,formal_states=840,missing=0,overlap_E0=144,old_error=delta,spot_checks=96,
       max_spot_error=max(z['spot_err'] for z in sets[0]),max_identity_error=max(z['all_deltas_err'] for z in sets[0]),
       snapshot_rebuilt=960,events=sum(z['events'] for z in sets[0]),dispatch=sum(z['steps'] for z in sets[0]),
       poison_invariant=10915+960,held_out=0))
    manifest(out)
    log('PASS',read(out/'audit.json'),'data lock',sha(out/'input_lock.csv'))
if __name__=='__main__':build()
