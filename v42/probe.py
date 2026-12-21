"""Fixed-state, read-only probes of E2. No gradient updates, no alternative actions executed."""
from base import *
from bridge import validate_obs
EPOCHS=(0,4,8,12)
def actor_params(m):
    return [p.detach().numpy().astype('d') for p in (m[0].weight,m[0].bias,m[2].weight[0],m[2].bias)]
def split(V,l,r,par):
    # Integrated contribution along the straight segment. Exact tanh divided difference.
    W,b,w,c=par
    z=V[[l,r]]@W.T+b
    v=np.tanh(z)
    dz=z[0]-z[1]
    f=np.divide(v[0]-v[1],dz,out=1-v[1]**2,where=np.abs(dz)>1e-10)
    parts=(V[l]-V[r])*((w*f)@W)
    gap=float((v[0]-v[1])@w)
    err=abs(parts.sum()-gap)
    assert err<1e-8 and np.all(parts[:16]==0) and np.all(parts[40:72]==0)
    return dict(margin=gap,err=err,emb=parts[16:32].sum(),cpu=parts[32],joule=parts[33],
      wire=parts[34:38].sum(),clock=parts[38:40].sum(),wait=parts[72])
def cross(V,l,r,par):
    W,b,w,c=par
    U=V[[l,r,l,r]].copy()
    U[2:,72]=U[[1,0],72]
    a,d,b1,c1=np.tanh(U@W.T+b)@w
    return dict(early=a-d,emb=((a-c1)+(b1-d))/2,wait=((a-b1)+(c1-d))/2,
                emb_at_short=a-c1,emb_at_long=b1-d,wait_at_first=a-b1,wait_at_second=c1-d)
def contrasts(m,l,r):
    a,b=m[l],m[r]
    norm=np.linalg.norm
    return norm(a-b)/max(1e-14,(norm(a)+norm(b))/2)
def experiment(seed):
    import torch
    from source.network import pooling
    models={e:correct_weights(seed,e) for e in EPOCHS}
    net=models[12];par=actor_params(net.actor);ws={e:weights(v) for e,v in models.items()}
    dst=OUT/'probe'/str(seed);dst.mkdir(exist_ok=True)
    states=[];scores=[];pairs=[];clock=[];tensors=[]
    jobs=[r for r in info() if r['case']=='0' and r['arm']=='1' and int(r['seed'])==seed]
    with torch.no_grad():
      for order,r in enumerate(jobs):
        idx=int(r['index']);rng=np.random.default_rng(np.random.SeedSequence([42,seed,idx,4]))
        js,z=fetch(r);s=Environment(js);advance(s);enc=Encoder(s)
        indices=set(rng.choice(np.flatnonzero(z['choices'][:,0]>=2),48,replace=False))
        for k,(i,u,q) in enumerate(z['assign'].tolist()):
            if k in indices:
                obs=enc.view()
                x,y,g,h,mask,p,ii,qq,*_=validate_obs(enc,obs)
                row=enc.ids.tolist().index(enc.loc[i,u])
                which=np.flatnonzero(ii==row);Q=qq[which]
                opts=options(s,i,u)
                assert len(Q)>=2 and Q.tolist()==[a for ft,a in opts]
                tt=np.array([ft for ft,a in opts]);delta=tt-tt.min()
                a=int(tt.argmin());b=Q.tolist().index(q)
                assert abs(delta[b]-z['gap'][k])<1e-9
                meta=dict(seed=seed,index=idx,step=k,kind=js[i]['kind'],job=i,node=u,q=q,fast=Q[a],n=len(Q),gap=delta[b])
                for ep,w in ws.items():
                    logits=forward(obs,w)[:-1];sh=logits-logits.max()
                    lp=sh-np.log(np.exp(sh).sum())
                    if ep==12:
                        assert enc.act(obs,lp.argmax())==(i,u,q)
                        native=logits[which]
                    top=int(lp[which].argmax());lt=logits[which]
                    clock.append(dict(**meta,ep=ep,top=Q[top],delay=delta[top],hit=int(delta[top]<=1e-9),
                        spread=np.ptp(lt),excess=lt.max()-lt[delta<=1e-9].max(),wait=parts(s,i,u,Q[top])[2]))
                batch=net.batch([(x,y,g,h,mask,p,ii,qq,ii,qq)])
                task,c1,c2,core=net.encode(batch)
                glob=torch.cat((pooling(task,batch[2]),pooling(core,batch[3])),-1)
                mat=torch.cat([task[0,row].expand(len(Q),-1),core[0,Q],batch[5][which,:8],
                               glob.expand(len(Q),-1),batch[5][which,8:9]],dim=1)
                ref=net.actor(mat).flatten().numpy()
                if k==min(indices):assert np.max(abs(net(batch)[0][0,which].numpy()-ref))<1e-5
                diff=np.max(abs(ref-native))
                assert diff<1e-4,(seed,idx,k,diff)
                V=mat.numpy().astype('d')
                M=[a0.astype('d') for a0 in (y[Q],c1[0,Q].numpy(),c2[0,Q].numpy())]
                assert np.allclose(V[:,72]*.2,[parts(s,i,u,int(j))[2] for j in Q],atol=1e-7)
                states.append(dict(**meta,time=s.t,maxerr=diff,toploss=ref.max()-ref[b],
                      agree=int(ref.argmax()==b),same_dev=int(DEV[q]==DEV[Q[a]])))
                scores.append(dict(**meta,old_zone=zone(q),fast_zone=zone(Q[a]),
                              native=native[b]-native[a],**split(V,b,a,par)))
                # Per legal core. Keep full E2 input to enable independent reconstruction.
                tensors.append(np.column_stack([np.full(len(Q),len(states)-1),Q,*M,V,delta,native]))
                for j,j2 in itertools.combinations(range(len(Q)),2):
                    if DEV[Q[j]]!=DEV[Q[j2]] or min(s.tail[Q[j]],s.tail[Q[j2]])<=s.t:continue
                    l,r2=sorted([j,j2],key=lambda h:V[h,72])
                    wait=(V[r2,72]-V[l,72])*.2
                    if wait<=1e-7:continue
                    assert np.array_equal(V[l,32:72],V[r2,32:72])
                    pairs.append(dict(**meta,first=Q[l],second=Q[r2],wait_s=wait,
                      raw=contrasts(M[0],l,r2),layer1=contrasts(M[1],l,r2),layer2=contrasts(M[2],l,r2),
                      native=native[l]-native[r2],**cross(V,l,r2,par)))
            s.step((i,u,q));enc.update((i,u,q))
            if k not in indices:enc.times[enc.loc[i,u],0]=s.release_ready[i,u]
            advance(s)
        assert s.terminal
        if (order+1)%8==0:print(seed,order+1,len(pairs),flush=True)
    assert len(states)==1152
    for name,rows in [('states',states),('score',scores),('pairs',pairs),('checkpoint',clock)]:
        if rows:table(dst/(name+'.csv'),rows)
    A=np.concatenate(tensors)
    np.savez_compressed(dst/'reps.npz',state=A[:,0].astype(int),q=A[:,1].astype(int),
      raw=A[:,2:11].astype('f'),layer1=A[:,11:27].astype('f'),layer2=A[:,27:43].astype('f'),
      actor=A[:,43:116].astype('f'),delay=A[:,116],native=A[:,117].astype('f'))
if __name__=='__main__':
    d=OUT/'probe';runstamp(d,'start')
    assert (OUT/'history/behavior.csv').exists() and read(SRC/'fit_meta.json')['fast']==sha(Path(os.environ['DUAL_LIB']))
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as pool:list(pool.map(experiment,SEEDS))
    runstamp(d,'complete')
