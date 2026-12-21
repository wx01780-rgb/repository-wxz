"""Post-hoc tests motivated by near ties. No weight updates or changes to original policy."""
from common import *
from source.train import gae,optimize
from source.features import observe
from source.network import collate

def gradient(step):
    row=rows(TRAIN/'episodes.jsonl')[step//4]
    net=loadnet(step)
    d=Instance('train',row['instance']);s=Env(d)
    assert d.digest==row['input_sha']
    buf=[]
    with torch.no_grad():
        for i,q in row['actions']:
            z=observe(s)
            a=int(np.flatnonzero((z[-2]==i)&(z[-1]==q))[0])
            lg,v=net(collate([z]))
            buf.append((z,a,float(lg[0].log_softmax(0)[a]),float(v[0]),s.step(i,q)))
    states,actions,old,val,rew=zip(*buf)
    td=np.array(rew)+.99*np.r_[val[1:],0]-np.array(val)
    explicit=np.array([np.dot(td[k:],(.99*.98)**np.arange(len(td)-k)) for k in range(len(td))])
    got=gae(torch.tensor(rew),torch.tensor(val))
    err=float(abs(explicit-got.numpy()).max())
    assert err<1e-5
    # Replay just the first backward pass. The interceptor raises before any parameter write.
    class Stop(Exception):pass
    class NoWrite:
        def zero_grad(self,**kw):net.zero_grad(**kw)
        def step(self):raise Stop()
    before={k:x.clone() for k,x in net.state_dict().items()}
    try:optimize(net,NoWrite(),buf)
    except Stop:pass
    else:raise RuntimeError('expected interception')
    assert all(torch.equal(v,before[k]) for k,v in net.state_dict().items())
    norms={key:float(torch.cat([x.grad.flatten() for x in getattr(net,key).parameters()]).norm()) for key in ('t1','t2','c1','c2','actor','critic')}
    norm=np.linalg.norm(list(norms.values()))
    assert min(norms.values())>0
    # Independent calculation from the original frozen trajectory, padding ignored.
    with torch.no_grad():
        lg,v=net(collate(states)); p=lg.softmax(1)
        entropy=float(torch.special.entr(p).sum(1).mean())
        ratio=(lg.log_softmax(1)[torch.arange(len(buf)),list(actions)].double()-torch.tensor(old).double()).exp().numpy()
        adv=(explicit-explicit.mean())/(explicit.std()+1e-8)
        actor=-np.minimum(ratio*adv,np.clip(ratio,.8,1.2)*adv).mean()
        critic=((np.array(rew)+.99*np.r_[v.numpy()[1:],0]-v.numpy())**2).mean()
        loss=actor+.5*critic-.01*entropy
    errors=abs(np.array([actor,critic,entropy,loss,norm])-row['detail'][0][:5])
    assert errors.max()<1e-5
    return dict(step=step,episode=row['episode'],input_sha=d.digest,gae_error=err,max_replay_error=errors.max(),
        policy_loss=actor,value_loss=critic,entropy=entropy,total=loss,gradient=norm,**norms,initial_ratio_error=abs(ratio-1).max())

@torch.no_grad()
def ties():
    net=loadnet(1800)
    records=tests('HGAT-PPO');trace=[]
    hidden={}
    hooks=[getattr(net,k).register_forward_hook(lambda layer,inp,out,k=k:hidden.__setitem__(k,out[0])) for k in ('c1','c2')]
    for r in records:
        d=Instance('test',r['instance']);s=Env(d)
        for k,(i,q) in enumerate(r['actions']):
            same=np.flatnonzero(d.dev==d.dev[q])
            other=same[s.free[same].argmin()]
            gap=s.plan(i,q)[0]-s.plan(i,other)[0]
            if gap>1e-8:
                z=observe(s)
                logits=net(collate([z]))[0][0]
                lp=logits.log_softmax(0)
                a=int(lp.argmax())
                b=int(np.flatnonzero((z[-2]==i)&(z[-1]==other))[0])
                assert z[-2][a]==i and z[-1][a]==q
                u,v=z[7][a],z[7][b]
                assert s.free[q]>s.free[other]>s.time and d.tier[q]==0
                assert z[1][u,5]!=z[1][v,5] and np.array_equal(z[3][u],z[3][v]) and np.array_equal(z[4][:,u],z[4][:,v])
                assert np.array_equal(z[5][a],z[5][b])
                c1,c2=[float((hidden[t][u]-hidden[t][v]).abs().max()) for t in ['c1','c2']]
                trace.append(dict(instance=r['instance'],decision=k,task=i,selected=int(q),faster=int(other),clock=s.time,
                    free_selected=s.free[q],free_faster=s.free[other],start_gap=gap,first_index=int(a<b),
                    c1_maxdiff=c1,c2_maxdiff=c2,logit_gap=float(logits[a]-logits[b]),logp_gap=float(lp[a]-lp[b]),
                    pair_ready=z[5][a,6].item(),pair_wait=z[5][a,7].item()))
            s.step(i,q)
    for h in hooks:h.remove()
    assert len(trace)==682
    table('tie_trace',trace)
    return dict(n=len(trace),first=sum(r['first_index'] for r in trace),
                logp_ties=sum(r['logp_gap']==0 for r in trace),raw_ties=sum(r['logit_gap']==0 for r in trace),
                max_abs_raw=max(abs(r['logit_gap']) for r in trace),max_logp=max(r['logp_gap'] for r in trace),
                c1_max=max(r['c1_maxdiff'] for r in trace),c2_max=max(r['c2_maxdiff'] for r in trace),
                median_gap=float(np.median([r['start_gap'] for r in trace])),
                c2_exact=sum(r['c2_maxdiff']==0 for r in trace),example=trace[0])
def main():
    gradients=[gradient(step) for step in (0,1800)]
    table('gradients',gradients)
    return dict(gradients=gradients,queue=ties())
if __name__=='__main__':run('mechanism',main)
