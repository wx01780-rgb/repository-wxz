"""Common-state probes. Use the original frozen trajectory for every variant so policies see identical queues."""
from variants import *
from mechanism import pairs,probe,relative
def pick(gap,available,policy):
    if gap==0 and policy=='E1':return int(available<=0)
    return int(gap>=0)
@torch.no_grad()
def measure(code,net,recorded):
    # Capture actual pre-Actor features, not a separate graph computed on different batches.
    stats={};hs=[]
    for idx,layer in enumerate((net.c1,net.c2)):
        hs.append(layer.register_forward_hook(lambda m,inp,out,k=idx:stats.__setitem__(k,out[0])))
    hs.append(net.actor.register_forward_pre_hook(lambda m,inp:stats.__setitem__('input',inp[0])))
    xx=[];yy=[];data=[];nf=0
    for traj in recorded:
        d=Instance(traj['split'],traj['index']);assert d.digest==traj['input_sha']
        s=Env(d)
        for i,q in traj['actions']:
            base=observe(s)
            ps=list(pairs(s,base))
            if ps:
                z=state(s,net);logits=net(net.batch([z]))[0][0];lp=logits.log_softmax(0)
                hidden=stats.copy()
                for task,a,b,x,y,j,k in ps:
                    delta=s.free[a]-s.free[b]
                    gg=s.plan(task,a)[0]-s.plan(task,b)[0]
                    xx.append([v.double().numpy() for v in (hidden[0][x]-hidden[0][y],hidden[1][x]-hidden[1][y],hidden['input'][j]-hidden['input'][k])])
                    yy.append(delta)
                    if traj['split']=='train':
                        nf+=1;continue
                    diff=float(lp[j]-lp[k])
                    sel=pick(diff,gg,code)
                    alt=list(z);alt[1]=z[1].copy();alt[1][[x,y]]=z[1][[y,x]]
                    # Both busy cores have identical valid-task masks and identical graph neighborhoods.
                    # Swap all associated pair features, including the optional wait column.
                    ia,ib=np.flatnonzero(z[-1]==a),np.flatnonzero(z[-1]==b)
                    assert np.array_equal(z[-2][ia],z[-2][ib])
                    alt[5]=z[5].copy();alt[5][ia]=z[5][ib];alt[5][ib]=z[5][ia]
                    sw=net(net.batch([alt]))[0][0].log_softmax(0)
                    flip=pick(float(sw[j]-sw[k]),-gg,code)
                    data.append(dict(code=code,instance=traj['index'],step=s.selected,task=task,first_core=a,free_gap=delta,
                        start_gap=gg,lp_gap=diff,raw_gap=float(logits[j]-logits[k]),swapped_gap=float(sw[j]-sw[k]),
                        same_physical=int(sel!=flip),earlier=int((gg<0)==bool(sel)) if abs(gg)>1e-8 else -1,
                        c1_distance=relative(hidden[0][x],hidden[0][y]),c2_distance=relative(hidden[1][x],hidden[1][y]),
                        actor_input_gap=float(abs(hidden['input'][j]-hidden['input'][k]).max())))
            s.step(i,q)
        assert abs(s.objective()['cost']-traj['cost'])<1e-7
    for h in hs:h.remove()
    assert nf==907 and len(data)==420
    fitted=[]
    for idx,layer in enumerate(['layer1','layer2','actor_input']):
        a=np.stack([r[idx] for r in xx]);u=np.array(yy)
        res,pred=probe(a[:nf],a[nf:],u[:nf],u[nf:])
        fitted.append(dict(code=code,layer=layer,**res))
        for r,t in zip(data,pred):r['pred_'+layer]=t
    valid=[r for r in data if r['earlier']>=0]
    summary=dict(code=code,n=len(data),comparable=len(valid),earlier=sum(r['earlier'] for r in valid)/len(valid),
        tie=np.mean([r['lp_gap']==0 for r in data]),near=np.mean([abs(r['lp_gap'])<1e-6 for r in data]),
        same_physical=np.mean([r['same_physical'] for r in valid]),median_margin=np.median([abs(r['lp_gap']) for r in data]),
        actor_near=np.mean([r['actor_input_gap']<1e-6 for r in data]),actor_mae=fitted[-1]['mae'],
        c2_mae=fitted[1]['mae'],actor_r2=fitted[-1]['r2'])
    if code=='E0':
        assert sum(r['lp_gap']==0 for r in data)==368
        assert abs(fitted[1]['mae']-read(HERE/'runs/mechanism/summary.json')['probe'][-1]['mae'])<1e-7
    return summary,fitted,data
def main(out,info):
    recorded=read(HERE/'runs/mechanism/states.json')['episodes']
    codes=sys.argv[1:] or ['E0','E1',*list(MODES)[1:]]
    stats=[];probes=[];full=[]
    for code in codes:
        x,p,f=measure(code,load(code),recorded)
        print(code,x['earlier'],x['tie'],x['actor_mae'],flush=True)
        stats.append(x);probes.extend(p);full.extend(f)
    table(out/'summary.csv',stats);table(out/'probes.csv',probes);table(out/'pairs.csv',full)
    return dict(codes=codes,stats=stats)
if __name__=='__main__':run('fixed' if not sys.argv[1:] else 'fixed_'+'_'.join(sys.argv[1:]),main)
