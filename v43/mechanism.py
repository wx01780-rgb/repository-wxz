"""Hold inputs and selected tasks fixed across the four endpoint networks."""
from study import *
import itertools
from collections import defaultdict
import torch
from source.network import pooling

def cdist(X,L,R):
    norm=lambda a:np.linalg.norm(a,axis=1)
    return norm(X[L]-X[R])/np.maximum(1e-14,(norm(X[L])+norm(X[R]))*.5)
def effects(M,L,R,coeff):
    W,b,w=coeff
    z=M@W.T+b;v=np.tanh(z)
    dz=z[L]-z[R]
    f=np.divide(v[L]-v[R],dz,out=1-v[R]**2,where=np.abs(dz)>1e-10)
    c=(M[L]-M[R])*((w*f)@W)
    score=(v[L]-v[R])@w
    assert abs(score-c.sum(1)).max()<1e-8
    return score,c
def analyze(arm):
    f,ep=ARMS[arm];setup(f)
    net=load_ck(f,ep);ws=weights(net)
    W,b,w=[t.detach().numpy().astype(float) for t in (net.actor[0].weight,net.actor[0].bias,net.actor[2].weight[0])]
    desired={(int(v['index']),int(v['step'])):v for v in records(OUT/'legacy/fixed_states.csv')}
    assert len(desired)==1152
    folder=OUT/'probe'/arm;folder.mkdir(parents=True,exist_ok=True)
    states=[];pairs=[];tensors=[]
    for idx in range(4000,4024):
        uid='S0_'+str(idx)
        with np.load(OUT/'test/A'/uid/'trace.npz') as z:acts=z['I'][:,:3].tolist()
        s=Environment(input_jobs(uid));advance(s);e=Encoder(s)
        for k,(i,u,q) in enumerate(acts):
            if (idx,k) in desired:
                prior=desired[idx,k]
                assert (i,u,q)==tuple(int(prior[n]) for n in ['job','node','q'])
                z=e.view();data=validate(e,z,f)
                x,y,g,h,mask,p,ii,qq,*_=data
                j=e.ids.tolist().index(e.loc[i,u])
                which=np.flatnonzero(ii==j);Q=qq[which]
                assert len(Q)==int(prior['n']) and len(Q)>1
                logits=forward(z,ws)[:-1];shifted=logits-logits.max()
                prob=shifted-np.log(np.exp(shifted).sum())
                native=logits[which];top=int(prob[which].argmax())
                if arm=='A':assert q==Q[top] and e.act(z,int(prob.argmax()))==(i,u,q)
                o=np.array([local_fields(s,i,u,a) for a in Q])
                delta=o[:,1]-o[:,1].min()
                assert np.isclose(delta[Q==q][0],float(prior['gap']),atol=1e-10)
                batch=net.batch([data])
                t,c1,c2,core=net.encode(batch)
                glob=torch.cat((pooling(t,batch[2]),pooling(core,batch[3])),-1)
                M=torch.cat([t[0,j].expand(len(Q),-1),core[0,Q],batch[5][which,:8],
                             glob.expand(len(Q),-1),batch[5][which,8:9]],dim=1)
                pred=net.actor(M).flatten().numpy()
                err=np.max(abs(pred-native))
                assert err<1e-4
                V=M.numpy().astype(float)
                B=np.array([s.tail[a]>s.t for a in Q]);D=np.array([DEV[a] for a in Q])
                other=observation(s,'relative' if f=='old' else 'old')['inputs'][5]
                alt=M.clone();alt[:,38]=torch.from_numpy(other[which,6])
                altval=net.actor(alt).flatten().numpy()
                # Check the graph-only encoding under a column swap in every state.
                swapped=list(batch);swapped[5]=batch[5].clone()
                swapped[5][:,6]=torch.from_numpy(other[:,6])
                for first,second in zip((t,c1,c2,core),net.encode(swapped)):assert torch.equal(first,second)
                R=[a.astype(float) for a in (y[Q],c1[0,Q].numpy(),c2[0,Q].numpy())]
                target=np.column_stack([R[0][:,2],R[0][:,3]*10,R[0][:,5]*.2,V[:,36]*.2,V[:,72]*.2])
                meta=dict(arm=arm,index=idx,step=k,kind=s.jobs[i]['kind'],job=i,node=u)
                tensors.append(np.column_stack([np.full(len(Q),len(states)),Q,*R,V,delta,native,B,D,altval]))
                states.append(dict(**meta,n=len(Q),top=Q[top],origin=q,hit=int(delta[top]<=1e-9),
                    gap=delta[top],wait=o[top,0],busy=int(B[top]),miss=int(B[top] and o[top,0]>1e-9 and np.any((D==D[top])&~B)),
                    native_error=err,torch_disagree=int(top!=pred.argmax()),regret=pred.max()-pred[top],
                    swap_flip=int(pred.argmax()!=altval.argmax()),swap_gap=delta[altval.argmax()]))
                l,r=np.triu_indices(len(Q),1)
                unequal=np.abs(delta[l]-delta[r])>1e-7
                L=np.where(delta[l]>delta[r],l,r);Rr=np.where(delta[l]>delta[r],r,l)
                same=D[l]==D[r];mixed=B[l]!=B[r]
                groups={'mixed':same&mixed&unequal,'double':same&B[l]&B[r]&unequal,
                        'cross':(~same)&unequal,'covered':same&mixed&(~unequal)}
                for label,mask0 in groups.items():
                    if not mask0.any():continue
                    if label=='covered':
                        a=np.where(B[l],l,r)[mask0];b0=np.where(B[l],r,l)[mask0]
                    else:a=L[mask0];b0=Rr[mask0]
                    if label=='mixed':
                        assert np.all(B[a]&~B[b0]) and np.max(abs(o[a,2]-o[b0,2]))<1e-9
                    sc,part=effects(V,a,b0,(W,b,w))
                    assert abs(sc-(pred[a]-pred[b0])).max()<1e-5
                    altm=altval[a]-altval[b0]
                    pairs.append(dict(**meta,group=label,n=len(a),gap=np.mean(delta[a]-delta[b0]),
                       raw=cdist(R[0],a,b0).mean(),layer1=cdist(R[1],a,b0).mean(),layer2=cdist(R[2],a,b0).mean(),
                       match=np.linalg.norm((V[a]-V[b0])[:,[32,33,34,35,36,37,38,39,72]],axis=1).mean(),
                       score=sc.mean(),abs_score=np.abs(sc).mean(),prefer_first=np.mean(sc>1e-7),
                       prefer_second=np.mean(sc< -1e-7),ties=np.mean(np.abs(sc)<=1e-7),
                       swap_first=np.mean(altm>1e-7),emb=part[:,16:32].sum(1).mean(),
                       cpu=part[:,32].mean(),joule=part[:,33].mean(),wire=part[:,34:38].sum(1).mean(),
                       p6=part[:,38].mean(),p7=part[:,39].mean(),p8=part[:,72].mean()))
            act=(i,u,q);s.step(act);e.update(act)
            if (idx,k) not in desired:e.times[e.loc[i,u],0]=s.release_ready[i,u]
            advance(s)
        assert s.terminal
    assert len(states)==1152
    table(folder/'states.csv',states);table(folder/'pairs.csv',pairs)
    Z=np.concatenate(tensors)
    assert Z.shape[1]==121
    np.savez_compressed(folder/'representations.npz',state=Z[:,0].astype(int),q=Z[:,1].astype(int),
        raw=Z[:,2:11].astype('f'),layer1=Z[:,11:27].astype('f'),layer2=Z[:,27:43].astype('f'),
        actor=Z[:,43:116].astype('f'),delay=Z[:,116],native=Z[:,117].astype('f'),
        busy=Z[:,118].astype(bool),device=Z[:,119].astype(int),swap=Z[:,120].astype('f'))
    print(arm,len(states),len(pairs),len(Z),now(),flush=True)

if __name__=='__main__':
    with torch.no_grad():
        for a in sys.argv[1]:analyze(a)
