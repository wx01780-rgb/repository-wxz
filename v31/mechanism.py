"""E0 on-policy state collection. Probes on training inputs, evaluated on separate validation graphs."""
from shared import *
import torch.nn.functional as F
def pairs(s,z):
    # Both busy, same owner, dissimilar release times. Use one common ready task per owner.
    d=s.d;ii,qq=z[-2:]
    for u in range(d.m):
        a,b=2*u,2*u+1
        if min(s.free[a],s.free[b])<=s.time+1e-9 or abs(s.free[a]-s.free[b])<1e-6:continue
        ln=np.where(qq==a)[0]
        if not len(ln):continue
        i=ii[ln[0]]
        j,k=[int(np.where((ii==i)&(qq==q))[0][0]) for q in (a,b)]
        x,y=z[7][j],z[7][k]
        assert np.array_equal(z[3][x],z[3][y]) and np.array_equal(z[4][:,x],z[4][:,y])
        assert np.array_equal(z[5][j],z[5][k])
        yield int(i),a,b,x,y,j,k
def attention(layer,h,z):
    mask=torch.tensor(z[4]);raw=torch.tensor(z[0])
    proj=layer.W(h).reshape(len(h),layer.r,layer.d).transpose(0,1)
    row=(proj*layer.A[0,:,None]).sum(-1)
    col=(proj*layer.A[1,:,None]).sum(-1)
    edge=mask.T[None]@(layer.edge(raw).T[:,:,None]*mask[None])
    u=row[:,:,None]+col[:,None,:]+edge
    adj=torch.tensor(z[3])[None]
    alpha=F.leaky_relu(u,.2).masked_fill(~adj,-1e9).softmax(-1)
    result=alpha@proj
    h2=F.elu(result.mean(0) if layer.last else result.transpose(0,1).reshape(len(h),-1))
    return alpha,u,h2
def encode(m,z):
    x,y,g,h,mask,p,ids,r=collate([z])
    task=m.t2(m.t1(x,g),g)
    core=torch.cat((y,(mask.transpose(1,2)@task)/mask.sum(1).clamp_min(1).unsqueeze(-1)),-1)
    c1=m.c1(core,h,mask,x)
    c2=m.c2(c1,h,mask,x)
    return core[0],c1[0],c2[0]
def probe(A,B,ytrain,yval):
    # Include swapped signed pairs implicitly via no intercept. Ridge objective on standardized differences.
    scale=np.sqrt(np.mean(A**2,axis=0));scale[scale<1e-12]=1.
    A=A/scale;B=B/scale
    w=np.linalg.solve(A.T@A+len(A)*1e-6*np.eye(A.shape[1]),A.T@ytrain)
    pred=B@w
    return dict(mae=np.mean(abs(pred-yval)),rmse=np.mean((pred-yval)**2)**.5,
      r2=1-np.sum((pred-yval)**2)/np.sum((yval-yval.mean())**2),
      sign_credit=np.mean((pred*yval>0)+.5*(pred==0))),pred
def relative(a,b):
    return float(torch.norm(a-b)/(torch.norm(a)+torch.norm(b)+1e-12))
@torch.no_grad()
def main(out,info):
    m=original()
    data=[];controls=[];feats=[];maxerr=0.;sets=[]
    for split,n in [('train',12),('val',5)]:
        for ix in range(n):
            d=Instance(split,ix);s=Env(d);acts=[]
            while not s.done:
                z=observe(s);ps=list(pairs(s,z))
                lp=m(collate([z]))[0][0].log_softmax(0)
                chosen=int(lp.argmax())
                if ps:
                    h=encode(m,z)
                    att=[attention(layer,h[k],z) for k,layer in enumerate((m.c1,m.c2))]
                    for l in range(2):maxerr=max(maxerr,float((att[l][-1]-h[l+1]).abs().max()))
                    for i,a,b,x,y,j,k in ps:
                        delta=s.free[a]-s.free[b]
                        r=dict(split=split,instance=ix,decision=s.selected,task=i,first=a,second=b,free_gap=delta,
                               start_gap=s.plan(i,a)[0]-s.plan(i,b)[0],lp_gap=float(lp[j]-lp[k]),chosen=int(chosen in (j,k)))
                        arrays=(torch.tensor(z[1]),h[1],h[2])
                        feats.append([((g[x]-g[y]).numpy().astype(float)) for g in arrays])
                        for name,g in zip(['raw','layer1','layer2'],arrays):
                            r[name+'_dist']=relative(g[x],g[y])
                            r[name+'_cos']=float(F.cosine_similarity(g[x].double(),g[y].double(),dim=0))
                            r[name+'_max']=float((g[x]-g[y]).abs().max())
                        for l,(p,u,_) in enumerate(att,1):
                            sel=z[3][x]
                            g=u[:,[x,y]][:,:,sel].reshape(4,-1)
                            r[f'linear_heads{l}']=int(((g.min(1).values>=0)|(g.max(1).values<=0)).sum())
                            r[f'alpha_gap{l}']=float(abs(p[:,x]-p[:,y]).max())
                        data.append(r)
                        if split!='val':continue
                        # Observation counterfactuals only. For two busy identical cores, other fields are unchanged.
                        alt=list(z);alt[1]=z[1].copy()
                        alt[1][[x,y]]=z[1][[y,x]]
                        sw=m(collate([alt]))[0][0].log_softmax(0)
                        alt[1]=z[1].copy();alt[1][x,5]+=2/10
                        changed=encode(m,alt)
                        newlp=m(collate([alt]))[0][0].log_softmax(0)
                        u0=int(lp[j]>=lp[k]);u1=int(sw[j]>=sw[k])
                        controls.append(dict(instance=ix,decision=s.selected,task=i,gap=delta,lp_gap=float(lp[j]-lp[k]),
                            swapped_lp_gap=float(sw[j]-sw[k]),same_label=int(u0==u1),same_physical=int(u0!=u1),
                            swap_error=float(max(abs(lp[j]-sw[k]),abs(lp[k]-sw[j]))),
                            plus2_c1=float(abs(h[1][x]-changed[1][x]).max()),plus2_c2=float(abs(h[2][x]-changed[2][x]).max()),
                            plus2_score_effect=float((newlp[j]-newlp[k])-(lp[j]-lp[k]))))
                i,q=int(z[-2][chosen]),int(z[-1][chosen]);acts.append([i,q]);s.step(i,q)
            sets.append(dict(split=split,index=ix,input_sha=d.digest,cost=s.objective()['cost'],actions=acts))
    assert maxerr<2e-5
    table(out/'pairs.csv',data);table(out/'counterfactual.csv',controls)
    save(out/'states.json',dict(checkpoint=sha(BASE/'update_1800.pt'),episodes=sets))
    n=len(data)-len(controls);y=np.array([r['free_gap'] for r in data])
    val=data[n:];metrics=[]
    preds=[dict(instance=r['instance'],decision=r['decision'],task=r['task'],actual=r['free_gap']) for r in val]
    for k,name in enumerate(['raw','layer1','layer2']):
        a=np.stack([x[k] for x in feats])
        stats,pred=probe(a[:n],a[n:],y[:n],y[n:])
        for r,v in zip(preds,pred):r[name]=v
        metrics.append(dict(layer=name,**stats,median_distance=np.median([r[name+'_dist'] for r in val]),
          median_cosine=np.median([r[name+'_cos'] for r in val]),near_equal=np.mean([r[name+'_max']<=1e-6 for r in val])))
    table(out/'probes.csv',metrics);table(out/'probe_predictions.csv',preds)
    correct=[int((r['lp_gap']>=0)==(r['free_gap']<0)) for r in val]
    return dict(train_pairs=n,val_pairs=len(val),probe=metrics,attention_reconstruction_error=maxerr,
        alpha_close=[np.mean([r[f'alpha_gap{k}']<1e-6 for r in val]) for k in (1,2)],
        one_linear_region=[sum(r[f'linear_heads{k}'] for r in val)/(4*len(val)) for k in (1,2)],
        median_abs_gap=np.median(abs(y[n:])),zero_mae=np.mean(abs(y[n:])),lp_exact=sum(r['lp_gap']==0 for r in val),
        earlier_rate=np.mean(correct),swap_same_physical=sum(r['same_physical'] for r in controls),
        swap_max_error=max(r['swap_error'] for r in controls),
        shift_two_near_zero=np.mean([abs(r['plus2_score_effect'])<1e-6 for r in controls]))
if __name__=='__main__':run('mechanism',main)
