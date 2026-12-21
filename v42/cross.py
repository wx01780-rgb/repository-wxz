"""Exploratory cross-model comparisons on the same jobs, tasks and queues."""
from base import *
from probe import actor_params
def head(A,par):
    W,b,w,c=par
    return np.tanh(A@W.T+b)@w
def effect(U,V,par):
    W,b,w,c=par
    diff=U-V
    z=V@W.T+b;dz=diff@W.T
    y=np.tanh(z)
    f=np.divide(np.tanh(z+dz)-y,dz,out=1-y**2,where=np.abs(dz)>1e-10)
    c=((w*f)@W)*diff
    a=U.copy();d=V.copy()
    a[:,38]=V[:,38];d[:,38]=U[:,38]
    orig=c.sum(1)
    equal=(head(a,par)-head(V,par)+head(U,par)-head(d,par))*.5
    return orig,c[:,38],c[:,39],c[:,72],equal
def repeat(seed):
    import torch
    from source.network import pooling
    nets={k:correct_weights(k) for k in SEEDS}
    par={k:actor_params(m.actor) for k,m in nets.items()}
    folder=OUT/'probe'/str(seed)
    wanted={(int(x['index']),int(x['step'])):x for x in records(folder/'states.csv')}
    results=[];contrasts=[];attr=[]
    jobs=[r for r in info() if r['case']=='0' and r['arm']=='1' and int(r['seed'])==seed]
    with torch.no_grad():
      for r in jobs:
        idx=int(r['index']);js,z=fetch(r);s=Environment(js);advance(s)
        for k,(i,u,q) in enumerate(z['assign'].tolist()):
            if (idx,k) in wanted:
                meta=dict(seed=seed,index=idx,step=k,kind=js[i]['kind'])
                obs=observe(s);x,y,g,h,m,p,ii,qq=obs['inputs']
                row=obs['keys'].index((i,u));ix=np.flatnonzero(ii==row);Q=qq[ix]
                busy=np.array([s.tail[a]>s.t for a in Q])
                assert np.all(busy==(p[ix,6]<0))
                time=np.array([t for t,a in options(s,i,u)]);delay=time-time.min()
                b=Q.tolist().index(q);a=int(time.argmin())
                bytype={'mixed':[],'both':[]}
                for j,l in itertools.combinations(range(len(Q)),2):
                    if DEV[Q[j]]!=DEV[Q[l]]:continue
                    late,early=sorted([j,l],key=lambda t:-p[ix[t],8])
                    if (float(p[ix[late],8])-float(p[ix[early],8]))*.2<=1e-7:continue
                    assert np.array_equal(p[ix[late],:6],p[ix[early],:6]) and busy[late]
                    bytype['both' if busy[early] else 'mixed'].append((late,early))
                batch=nets[seed].batch([(*obs['inputs'],ii,qq)])
                for modelid,net in nets.items():
                    task,c1,c2,core=net.encode(batch)
                    glob=torch.cat((pooling(task,batch[2]),pooling(core,batch[3])),-1)
                    mat=torch.cat([task[0,row].expand(len(Q),-1),core[0,Q],batch[5][ix,:8],
                         glob.expand(len(Q),-1),batch[5][ix,8:9]],dim=1)
                    V=mat.numpy().astype('d');score=net.actor(mat).flatten().numpy()
                    top=score.argmax()
                    results.append(dict(**meta,model=modelid,mixed=int(busy.any() and not busy.all()),n=len(Q),
                       top=int(Q[top]),hit=int(delay[top]<=1e-9),gap=delay[top],busy=int(busy[top]),share=busy.mean()))
                    if modelid==seed and delay[b]>1e-9:
                        o,c6,c7,w,e=effect(V[[b]],V[[a]],par[modelid])
                        attr.append(dict(**meta,pick_busy=int(busy[b]),fast_busy=int(busy[a]),gap=delay[b],
                           orig=o[0],p6=c6[0],p7=c7[0],wait=w[0],same6=e[0]))
                    for label,pairs in bytype.items():
                        if not pairs:continue
                        ll,ee=np.asarray(pairs).T
                        o,c6,c7,w,e=effect(V[ll],V[ee],par[modelid])
                        assert np.max(np.abs(o-(score[ll]-score[ee])))<2e-6
                        contrasts.append(dict(**meta,model=modelid,group=label,n=len(ll),slow=(o>1e-7).mean(),
                            early=(o< -1e-7).mean(),same6_slow=(e>1e-7).mean(),mean=o.mean(),p6=c6.mean(),
                            p7=c7.mean(),wait=w.mean(),same6=e.mean(),gap=(time[ll]-time[ee]).mean()))
            s.step((i,u,q));advance(s)
    assert len(results)==3456
    for n,rows in [('scores',results),('pairs',contrasts),('fields',attr)]:table(OUT/'cross'/f'{n}_{seed}.csv',rows)
    print(seed,len(results),len(contrasts),len(attr),flush=True)
if __name__=='__main__':
    d=OUT/'cross';runstamp(d,'start')
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as pool:list(pool.map(repeat,SEEDS))
    runstamp(d,'complete')
