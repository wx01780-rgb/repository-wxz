"""Read-only inspection of C on its own on-policy states. No graph or actor input is altered."""
from common44 import *
from opportunities import cp_table
from branch44 import baseline,resume
from functools import lru_cache
import torch
sys.path.insert(0,str(HERE44.parent))
from v43.mechanism import cdist,effects
from source.network import pooling
@lru_cache(None)
def policy():
    w=frozen();m=load_ck('old',48)
    pars=tuple(x.detach().numpy().astype(float) for x in (m.actor[0].weight,m.actor[0].bias,m.actor[2].weight[0]))
    return m,w,pars
def attention(layer,features,batch,out,legal):
    _,_,_,h,mask,_,_,_=batch
    a=layer.W(features).reshape(1,34,layer.r,layer.d).transpose(1,2)
    scores=(a*layer.A[0,:,None]).sum(-1).unsqueeze(-1)+(a*layer.A[1,:,None]).sum(-1).unsqueeze(-2)
    edge=mask.transpose(1,2)[:,None]@(layer.edge(batch[0]).transpose(1,2).unsqueeze(-1)*mask[:,None])
    p=torch.nn.functional.leaky_relu(scores+edge,.2).masked_fill(~h[:,None],-1e9).softmax(-1)
    x=p@a
    calc=torch.nn.functional.elu(x.mean(1) if layer.last else x.transpose(1,2).reshape(1,34,-1))
    assert torch.allclose(calc,out,atol=1e-6,rtol=1e-6)
    att=p[0].numpy().astype(float)
    a=att[:,legal,:]
    e=edge[0].numpy()[:,legal,:][:,:,legal]
    assert np.max(np.ptp(e,axis=(1,2)))<1e-4
    b=a[:,:,legal].copy()
    mass=b.sum(2)
    def tv(a):return np.mean(.5*np.abs(a-a.mean(1,keepdims=True)).sum(2))
    legal_tv=tv(b/np.maximum(1e-300,mass[:,:,None])) if mass.min()>0 else ''
    return att,dict(rowtv=tv(a),legal_tv=legal_tv,legal_mass=mass.mean(),zero_mass=int(mass.min()==0),
                    entropy=-np.mean((a*np.log(np.maximum(a,1e-300))).sum(2))/np.log(34),
                    edge_span=np.max(np.ptp(e,axis=(1,2))))
def dense(z):
    x,y,g,p,i,q=decode(z)
    adj=np.zeros((len(x),len(x)),bool);u,v=np.where(g>=0);adj[u,g[u,v]]=True
    h=np.ones((34,34),bool);mask=np.zeros((len(x),34),np.float32)
    mask[i,q]=1
    return (x,y,adj,h,mask,p,i,q,i,q)
def compare(V,best,other,pars,pred):
    sc,part=effects(V,best,other,pars)
    assert abs(sc-(pred[best]-pred[other])).max()<1e-5
    agg=np.column_stack([part[:,:16].sum(1),part[:,16:32].sum(1),part[:,32:40].sum(1)+part[:,72]])
    assert np.max(abs(agg.sum(1)-sc))<1e-8
    return dict(score=sc.mean(),abs_score=abs(sc).mean(),positive=np.mean(sc>1e-7),tied=np.mean(abs(sc)<=1e-7),
        **{k:abs(agg[:,j]).mean() for j,k in enumerate(('abs_task','abs_core','abs_pair'))},
        **{k:part[:,j].mean() for j,k in [(32,'cpu'),(33,'joule'),(36,'arrival'),(38,'column7'),(39,'column8'),(72,'column9')]})
def choice(k,uid,s,enc,z,act,strata,picks,cp,folder,first):
    net,w,pars=policy()
    data=dense(z)
    if first:
        auth=validate(enc,z,'old')
        for u,v in zip(data[:8],auth[:8]):
            if u.ndim==2 and u.shape[1]==9 and v.shape[1]==17:v=v[:,:9]
            assert np.array_equal(u,v)
    _,y,_,_,mask,p,ii,qq,*_=data
    b=net.batch([data])
    t,c1,c2,core=net.encode(b)
    glob=torch.cat((pooling(t,b[2]),pooling(core,b[3])),-1)
    M=torch.cat([t[0,ii],core[0,qq],b[5][:,:8],glob.expand(len(ii),-1),b[5][:,8:9]],dim=1)
    pred=net.actor(M).flatten().numpy()
    native=forward(z,w)[:-1]
    err=float(np.max(abs(pred-native)))
    assert err<1e-4
    sh=native-native.max()
    top=int((sh-np.log(np.exp(sh).sum())).argmax())
    assert enc.act(z,top)==act
    V=M.numpy().astype(float)
    i,u,q=act;row=ii[top]
    sel=np.flatnonzero(ii==row);Q=qq[sel];n=len(Q)
    assert len(Q)==sum(cnt<2 for cnt in s.count) and np.all(mask[:,Q]==mask[:,Q[:1]])
    avg=(b[4].transpose(1,2)@t)/b[4].sum(1).clamp_min(1).unsqueeze(-1)
    a1,m1=attention(net.c1,torch.cat((b[1],avg),-1),b,c1,Q)
    a2,m2=attention(net.c2,c1,b,c2,Q)
    meta=dict(**tag(uid),step=k,job=i,node=u,kind=s.jobs[i]['kind'],q=q,cores=n,tasks=len(s.ready))
    state=dict(**meta,**{g:int(g in strata) for g in 'MRUPTK'},check=int(first),max_error=err,
          changed=int(pred.argmax()!=top),margin=float(pred.max()-pred[top]),
          **{f'l{h}_{k}':v for h,m in enumerate([m1,m2],1) for k,v in m.items()})
    pairs=[];X=[x.astype(float) for x in (y[Q],c1[0,Q].numpy(),c2[0,Q].numpy())]
    o=np.array([local_fields(s,i,u,int(v)) for v in Q])
    dev=np.asarray(DEV)[Q];busy=np.asarray(s.tail)[Q]>s.t
    L,R=np.triu_indices(n,1);ahead=o[L,1]<o[R,1]
    a=np.where(ahead,L,R);d=np.where(ahead,R,L)
    unequal=o[d,1]-o[a,1]>1e-7
    if 'M' in strata:
        for label,ind in [('all',np.ones(len(L),bool)),('cross',(dev[a]!=dev[d])&unequal),
                          ('two_busy',(dev[a]==dev[d])&busy[a]&busy[d]&unequal),
                          ('busy_first',busy[a]&(~busy[d])&unequal),
                          ('idle_first',(~busy[a])&busy[d]&unequal)]:
            if not ind.any():continue
            h=a[ind];j=d[ind]
            pairs.append(dict(**meta,group=label,n=len(h),**{name:cdist(z,h,j).mean() for z,name in zip(X,['raw','layer1','layer2'])},
                              **compare(V,sel[h],sel[j],pars,pred)))
    encrows=enc.ids.tolist()
    lookup={(enc.keys[encrows[v]],int(r)):j for j,(v,r) in enumerate(zip(ii,qq))}
    alts=[]
    for item in picks:
        alt=lookup[((item['job'],item['node']),item['q'])]
        alts.append(dict(**meta,code=item['code'],actual=native[top],alternative=native[alt],
                    **compare(V,np.array([top]),np.array([alt]),pars,pred)))
    for name in ('T','K'):
        if name not in strata:continue
        if name=='T':
            keys=list(s.ready);vals=[s.jobs[h]['at']+s.jobs[h]['D'] for h,j in keys]
        else:
            keys=[z for z in s.ready if z[0]==i];vals=[-cp[z] for z in keys]
        indices=np.array([lookup[(j,q)] for j in keys])
        l,r=np.triu_indices(len(keys),1);delta=np.asarray(vals)[l]-np.asarray(vals)[r]
        use=np.flatnonzero(abs(delta)>EPS)
        # For very large ready sets choose a uniform subset of up to 256 unequal pairs.
        if len(use)>256:
            rng=np.random.default_rng(np.random.SeedSequence([42,int(uid[1]),int(uid[-4:]),k]))
            use=rng.choice(use,256,replace=False)
        pos=indices[np.where(delta<0,l,r)[use]];neg=indices[np.where(delta<0,r,l)[use]]
        pairs.append(dict(**meta,group=name,n=len(pos),raw='',layer1='',layer2='',**compare(V,pos,neg,pars,pred)))
    arrays=dict(q=Q,raw=y[Q],layer1=c1[0,Q].numpy(),layer2=c2[0,Q].numpy(),actor=M.numpy()[sel],
                fields=o,logits=native[sel],attn1=a1.astype('f'),attn2=a2.astype('f'))
    return state,pairs,alts,arrays
@torch.no_grad()
def probe(uid):
    d=DST/'probe'/uid;d.mkdir(parents=True,exist_ok=True)
    plan=read(DST/'plans'/(uid+'.json'))
    picks=defaultdict(list);strata=defaultdict(set)
    for p in plan['probes']:strata[p['step']].add(p['code'])
    for p in plan['picks']:picks[p['step']].append(p)
    acts,_=baseline(uid)
    s=Environment(input_jobs(uid));cp=cp_table(s.jobs)
    policy();advance(s);e=Encoder(s)
    states=[];pairs=[];alts=[];data=defaultdict(list)
    end=max(set(strata)|set(picks))
    for k,act in enumerate(acts):
        act=tuple(act)
        if k in strata or k in picks:
            st,pr,ar,arr=choice(k,uid,s,e,e.view(),act,strata[k],picks[k],cp,d,not states)
            states.append(st);pairs+=pr;alts+=ar
            for name,x in arr.items():data[name].append(x)
        resume(e,s,act,True)
        if k==end:break
    arr={key:(np.stack(x) if key.startswith('attn') else np.concatenate(x)) for key,x in data.items()}
    np.savez_compressed(d/'arrays.npz',**arr,step=np.repeat([s['step'] for s in states],[s['cores'] for s in states]))
    for name,items in [('states',states),('pairs',pairs),('margins',alts)]:
        table(d/(name+'.csv'),items)
    return states
if __name__=='__main__':
    ids=TEST if len(sys.argv)==2 else sys.argv[2:]
    states=batch(probe,ids,int(sys.argv[1]),'probe')
    if len(ids)==96:
        for name in ['states','pairs','margins']:
            rows=[row for uid in TEST for row in records(DST/'probe'/uid/(name+'.csv'))]
            table(DST/'tables'/('graph_'+name+'.csv'),rows)
        print('unique states',len(states))
