"""Verify decisions on held-out trajectories against reference PyTorch weights."""
from learn import *
from test_dual import select
def check(root,seed,c,arm):
    folder=root/f'train_{seed}'
    b=read(folder/'selected.json');net=model(seed)
    net.load_state_dict(torch.load(folder/b['model'],map_location='cpu',weights_only=True)['model'])
    net.eval()
    w=np.load(folder/b['native']);assert np.array_equal(w,weights(net))
    name=f'S{c}_4000'
    path=root/'test'/arm/str(seed)/name
    r=read(path/'audit.json')
    s=Environment(load(root/'inputs'/(name+'.json.gz'),r['input_sha']))
    advance(s);enc=Encoder(s)
    actions=np.load(path/'trace.npz')['assign'].tolist()
    ids=set(np.linspace(0,len(actions)-1,12,dtype=int))
    results=[]
    for j,(i,u,q) in enumerate(actions):
        if j in ids:
            act,_=select(s,enc,w,arm)
            assert act==(i,u,q)
            z=enc.view();n,r,b=z
            full=n<=480
            with torch.no_grad():
                if full:
                    ref=validate_obs(enc,z)
                    logits,value=net(net.batch([ref]))
                else:logits,value=packed(net,prepare([z]))
            v=forward(z,w)
            err=abs(v[:-1]-logits[0].numpy()).max()
            lp=logits[0].log_softmax(0)
            nr=sum(v<2 for v in s.count)
            first=min(s.ready,key=lambda a:(s.jobs[a[0]]['at']+s.jobs[a[0]]['D'],*a))
            if arm=='3':
                k=sorted(s.ready).index(first)*nr
                idx=k+int(lp[k:k+nr].argmax())
            else:idx=int(lp.argmax())
            gold=enc.act(z,idx)
            if arm=='4':
                a,b,_=gold
                _,dur,proc,back=s.ready[a,b]
                def ft(h):
                    d=DEV[h];return max(s.tail[h],s.t+dur[d])+proc[d]+back[d]
                gold=(a,b,min([h for h,x in enumerate(s.count) if x<2],key=ft))
            applied=sorted(s.ready).index((i,u))*nr+[h for h,x in enumerate(s.count) if x<2].index(q)
            if arm=='4':gap=float(lp[idx]-lp[applied//nr*nr:(applied//nr+1)*nr].max())
            else:gap=float(lp[idx]-lp[applied])
            results.append(dict(seed=seed,case=c,arm=arm,step=j,task_nodes=n,pairs=r,reference='dense' if full else 'packed',
                  max_score_error=float(err),value_error=abs(float(value[0])-float(v[-1])),action_match=int(act==gold),logprob_gap=gap))
        else:
            # Advance the incremental view to the same live indices without a model call.
            enc.view()
        s.step((i,u,q));enc.update((i,u,q));advance(s)
    return results
if __name__=='__main__':
    root=Path(sys.argv[1]);rows=[]
    for c in range(4):
        for k,arm in enumerate(['1','3','4']):
            rows+=check(root,42+(c+k)%3,c,arm)
    table(root/'analysis/crosscheck.csv',rows)
    print(len(rows),sum(r['action_match'] for r in rows),max(r['max_score_error'] for r in rows),max(r['logprob_gap'] for r in rows))
