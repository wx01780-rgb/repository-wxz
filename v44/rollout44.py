"""Four paired policies. Preserve exactly the same joint decision implementation as V4.3."""
from common44 import *
def run(item):
    arm,uid=item
    path=tracefile(arm,uid);folder=path.parent
    folder.mkdir(parents=True,exist_ok=True)
    w=frozen()
    s=Environment(input_jobs(uid));advance(s)
    enc=Encoder(s) if arm!='G2' else None
    stats=[]
    while not s.terminal:
        act,extra=select(s,enc,w,arm[1])
        check_legal(s,act);s.step(act)
        if enc:enc.update(act)
        stats.append(extra);advance(s)
    jobs,proof=audit(s)
    x=np.asarray(s.tasks);z=np.asarray(stats)
    acts=x[:,:3].astype(np.int32)
    assert len(z)==len(x)
    if arm=='G1':
        prior=OUT/'test/C'/uid
        meta=read(prior/'audit.json')
        assert meta['model_sha']==CFG['flat'] and meta['input_sha']==INDEX[uid]['sha']
        assert sha(prior/'trace.npz')==meta['trace'] and abs(meta['J']-proof['J'])<1e-9
        with np.load(prior/'trace.npz') as v:
            assert np.array_equal(v['I'][:,:3],acts)
            assert np.array_equal(v['F'][:,0],x[:,3])
            assert np.max(abs(v['F'][:,2]-z[:,4]))<1e-9
    np.savez_compressed(path,actions=acts,time=x[:,3],finish=x[:,6],ready=z[:,0],queue=x[:,7],
                        ncore=z[:,1].astype('i2'),ntask=z[:,2].astype('i4'),non_edf=z[:,3].astype('i1'),gap=z[:,4])
    table(folder/'jobs.csv.gz',jobs)
    base=dict(arm=arm,**tag(uid))
    proof.update(**base,input=INDEX[uid]['sha'],trace=sha(path),jobs_sha=sha(folder/'jobs.csv.gz'))
    save(folder/'audit.json',proof)
    k=np.asarray([j['kind'] for j in s.jobs])[acts[:,0]]
    data=[]
    for t in range(4):
        jj=[j for j in jobs if not t or j['kind']=='T'+str(t)]
        mask=(k==t) if t else (k>0)
        summary=record_cost(jj)
        avg=lambda a:float(np.mean(a[mask]))
        data.append(dict(**base,kind=t,jobs=len(jj),nodes=int(mask.sum()),**summary,
             p95=np.percentile([r['T'] for r in jj],95),dispatch=avg(x[:,3]-z[:,0]),queue=avg(x[:,7]),
             gap=avg(z[:,4]),task_opportunity=avg(z[:,2]>1),core_opportunity=avg(z[:,1]>1),
             different_edf=avg(z[:,3]),later=avg(z[:,4]>EPS)))
    table(folder/'metrics.csv',data)
    return data
if __name__=='__main__':
    d=DST/'tables';d.mkdir(parents=True,exist_ok=True)
    items=[(a,uid) for uid in reversed(TEST) for a in ('G1','G4','G2','G3')]
    rows=batch(run,items,int(sys.argv[1]),'paired')
    aud=[read(tracefile(*p).with_name('audit.json')) for p in items]
    table(d/'windows.csv',rows);table(d/'audit.csv',aud)
    print('paired windows',len(aud),sum(r['nodes'] for r in aud))
