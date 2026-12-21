"""Test fixed endpoints with native joint decision rule; replay and audit saved trajectories."""
from study import *
from test_dual import select,memory_audit
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from collections import defaultdict
CAND=[[q for q in range(34) if DEV[q]==d] for d in range(11)]
EPS=1e-9
INTS='job node q fast kind legal busy mixed selected_busy_in_mixed missed busy_no_wait single slow anymix'.split()
FLOATS='time queue gap proc_gap net_gap queue_gap energy_gap'.split()
TEST=[k for k in INDEX if INDEX[k]['part']=='test']
REF={v['uid']:v for v in records(OUT/'legacy/audit.csv') if v['arm']=='1' and v['seed']=='42'}
@lru_cache(None)
def detector(arm):
    f,e=ARMS[arm]
    root=OUT/'train'/f
    r=read(root/f'budget{e}.json')['primary']
    assert r['episode']==e and sha(root/r['native'])==r['native_sha']
    return np.load(root/r['native']),r['native_sha']
def detail(s,act,stats):
    i,u,q=act
    t=s.t;d=DEV[q]
    _,dur,proc,ret=s.ready[i,u]
    legal=[a for a in range(34) if s.count[a]<2]
    def finish(a):
        j=DEV[a]
        return max(t+dur[j],s.tail[a])+proc[j]+ret[j]
    fast=min(legal,key=finish);b=DEV[fast]
    w,ft,en=local_fields(s,i,u,q)
    w0,ft0,en0=local_fields(s,i,u,fast)
    gap=ft-ft0
    same=[h for h in CAND[d] if s.count[h]<2]
    busy=s.tail[q]>t
    idle=any(s.tail[h]<=t for h in same)
    mixed=idle and any(s.tail[h]>t for h in same)
    anymix=any(s.tail[h]<=t for h in legal) and any(s.tail[h]>t for h in legal)
    miss=busy and idle and w>EPS
    if miss:
        alt=next(h for h in same if s.tail[h]<=t)
        _,a_ft,a_en=local_fields(s,i,u,alt)
        assert abs(ft-a_ft-w)<EPS and abs(en-a_en)<EPS
    comp=proc[d]-proc[b];net=dur[d]+ret[d]-dur[b]-ret[b]
    assert abs(gap-(comp+net+w-w0))<EPS and gap>=-EPS
    if stats is not None:assert abs(stats[-1]-gap)<EPS and stats[1]==len(legal)
    return (i,u,q,fast,s.jobs[i]['kind'],len(legal),busy,mixed,busy and mixed,miss,busy and idle and not miss,
        len(legal)==1,gap>EPS,anymix,t,w,gap,comp,net,w-w0,en-en0)
def trajectory43(arm,uid,replay=False):
    f,ep=ARMS[arm];setup(f);w,model_sha=detector(arm)
    js=input_jobs(uid)
    s=Environment(js);advance(s)
    dest=OUT/'test'/arm/uid
    trace=dest/'trace.npz'
    if replay:
        with np.load(trace) as z:
            actions=z['I'][:,:3].tolist();stored=z['I'];timing=z['F']
    else:
        enc=Encoder(s);dest.mkdir(parents=True,exist_ok=True)
    rows=[];k=0
    while not s.terminal:
        if replay:
            act,stats=tuple(actions[k]),None
        else:
            act,stats=select(s,enc,w,'1')
        check_legal(s,act)
        row=detail(s,act,stats);rows.append(row)
        s.step(act)
        assert abs(s.tasks[-1][7]-row[len(INTS)+1])<EPS
        if not replay:enc.update(act)
        advance(s);k+=1
    summary=cost(s);jobs=s.results();audit=memory_audit(s,jobs)
    assert abs(audit['J']-summary['J'])<1e-8
    raw=np.asarray(rows);I=raw[:,:len(INTS)].astype(np.int32);F=raw[:,len(INTS):]
    if arm=='A':
        ref=REF[uid]
        assert abs(summary['J']-float(ref['J']))<1e-9
        # Re-create the reference fields from the physical replay and compare all
        # assignments where the prior V4.1 traces were supplied.
        src=Path(os.environ.get('LEGACY43','HGAT_Dual41'))/'test/1/42'/uid/'trace.npz'
        if src.is_file():
            assert sha(src)==ref['trace']
            with np.load(src) as z:assert np.array_equal(I[:,:3],z['assign']) and np.array_equal(F[:,0],z['time'])
    if replay:
        assert np.array_equal(I,stored) and np.array_equal(F,timing)
        a=read(dest/'audit.json')
        assert sha(trace)==a['trace'] and sha(dest/'jobs.csv.gz')==a['jobs_sha']
        assert abs(a['J']-summary['J'])<1e-10 and len(I)==len(actions)
        return dict(arm=arm,uid=uid,n=len(I),reward_error=summary['reward_error'],maxcost=audit['scalar_error'])
    np.savez_compressed(trace,I=I,F=F)
    table(dest/'jobs.csv.gz',jobs)
    meta=dict(arm=arm,uid=uid,case=INDEX[uid]['case'],index=INDEX[uid]['index'])
    y=dict(**meta,input_sha=INDEX[uid]['sha'],model_sha=model_sha,trace=sha(trace),jobs_sha=sha(dest/'jobs.csv.gz'),**audit)
    save(dest/'audit.json',y)
    x={k:I[:,j] for j,k in enumerate(INTS)}
    x.update({k:F[:,j] for j,k in enumerate(FLOATS)})
    windows=[]
    for h in range(4):
        m=x['kind']==h if h else np.ones(len(I),bool)
        jj=[r for r in jobs if not h or r['kind']=='T'+str(h)]
        def n(k):return int(x[k][m].sum())
        def avg(k):return float(np.mean(x[k][m]))
        mixed=n('mixed');miss=n('missed');nodes=int(m.sum());multi=nodes-n('single')
        assert n('busy_no_wait')+miss==n('selected_busy_in_mixed')
        windows.append(dict(**meta,kind=h,jobs=len(jj),nodes=nodes,
             **{k:math.fsum(z[k] for z in jj)/len(jj) for k in ['J','T','E','late','U','cost_T','cost_E','cost_U']},
             T95=float(np.percentile([r['T'] for r in jj],95)),
             mixed=mixed,mixed_busy=n('selected_busy_in_mixed'),miss=miss,covered=n('busy_no_wait'),
             busy=avg('busy'),opportunity=mixed/nodes,same_busy=n('selected_busy_in_mixed')/mixed if mixed else '',
             unnecessary=miss/nodes,conditional_miss=miss/mixed if mixed else '',
             covered_share=n('busy_no_wait')/n('selected_busy_in_mixed') if n('selected_busy_in_mixed') else '',
             multi=multi,slow=n('slow'),slow_share=n('slow')/multi if multi else '',
             queue_rate=float((x['queue'][m]>EPS).mean()),queue_p95=float(np.percentile(x['queue'][m],95)),
             gap_p95=float(np.percentile(x['gap'][m],95)),
             **{k:avg(k) for k in FLOATS[1:]}))
    table(dest/'windows.csv',windows)
    return y
def one(pair):return trajectory43(*pair)
def aggregate():
    dest=OUT/'test'
    rows=[];aud=[]
    for arm in ARMS:
        for uid in TEST:
            p=dest/arm/uid
            a=read(p/'audit.json')
            assert a['model_sha']==detector(arm)[1] and a['input_sha']==INDEX[uid]['sha']
            assert sha(p/'trace.npz')==a['trace'] and sha(p/'jobs.csv.gz')==a['jobs_sha']
            assert a['reward_error']<1e-5
            aud.append(a);rows+=records(p/'windows.csv')
    assert len(rows)==1536 and len(aud)==384
    table(dest/'windows.csv',rows);table(dest/'audit.csv',aud)
    save(dest/'complete.json',dict(end=now(),trajectories=len(aud),nodes=sum(r['nodes'] for r in aud),jobs=sum(r['n'] for r in aud)))
if __name__=='__main__':
    command=sys.argv[1];d=OUT/'test';d.mkdir(exist_ok=True)
    if command=='aggregate':aggregate();sys.exit()
    replay=command=='replay'
    group='ABCD' if replay else command
    tasks=[(a,k,replay) for k in TEST for a in group]
    if not replay:
        save(d/'schema.json',dict(I=INTS,F=FLOATS))
        save(d/(group+'_start.json'),dict(arms=group,commit=revision(),start=now()))
    results=[]
    with ProcessPoolExecutor(max_workers=int(sys.argv[2])) as pool:
        for i,v in enumerate(pool.map(one,tasks),1):
            results.append(v)
            if i%24==0:print(command,i,len(tasks),now(),flush=True)
    if replay:
        table(d/'replay.csv',results)
        aggregate()
    print('finished',command,len(results),time.time())
