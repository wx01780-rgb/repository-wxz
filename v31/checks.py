"""Verify input isolation, legal actions, initialization, added signal, batch padding and gradients."""
from variants import *
from cases import check_split
from source.run import episode
def main(out,info):
    split=check_split()
    table(out/'holdout.csv',split)
    old=lines(ROOT/'results/training'/TAG/'episodes.jsonl')
    assert all(r['input_sha']==Instance('train',k).digest for k,r in enumerate(old))
    d=Instance('val',0)
    net=original()
    sample_states=[]
    baseline=episode('HGAT-PPO',d,net)[1]
    env=Env(d)
    for k,(i,q) in enumerate(baseline['actions']):
        if k in (0,12,38,79):
            import copy
            sample_states.append(copy.deepcopy(env))
        env.step(i,q)
    ref=None;tests=[];saved={}
    for code in MODES:
        deterministic();v=Variant(code)
        if ref is None:ref=torch.get_rng_state().clone()
        assert torch.equal(torch.get_rng_state(),ref)
        z=[state(s,v) for s in sample_states]
        logits,values=v(collate(z))
        assert len(values)==4
        relevant=[]
        for k,(s,x) in enumerate(zip(sample_states,z)):
            i,q=x[-2:]
            assert np.array_equal(np.argwhere(s.ready[:,None]&s.d.valid),np.column_stack([i,q]))
            count=len(i)
            assert torch.isneginf(logits[k,count:]).all() and torch.isfinite(logits[k,:count]).all()
            pred=v(collate([x]))
            assert (pred[0][0]-logits[k,:count]).abs().max()<2e-5
            assert abs(float(pred[1][0].detach()-values[k].detach()))<2e-5
            if v.wait:
                expected=np.array([s.plan(a,b)[0]-max(s.rt[a]+s.d.up[a,b],s.delay[a,b]) for a,b in zip(i,q)])
                assert max(abs(expected-x[5][:,8]))<2e-6
                relevant.extend(expected)
        # Each pair of waiting and no-wait models begins with exactly the same original actor mapping.
        if not v.wait:saved[v.mode]=logits.detach()
        else:
            assert max(relevant)>0
            assert torch.allclose(saved[v.mode],logits.detach(),atol=2e-6),code
        loss=-logits.log_softmax(1)[:,0].mean()+values.square().mean()
        loss.backward()
        assert all(p.grad is not None and torch.isfinite(p.grad).all() for p in v.parameters())
        tests.append(dict(code=code,parameters=sum(p.numel() for p in v.parameters()),masked=int(torch.isneginf(logits).sum()),
                          finite_gradient=True,extra_wait_validated=bool(v.wait)))
    table(out/'architecture.csv',tests)
    return dict(inputs=len(split),prior_slot_overlap=0,old_case_matches=30,reused_graph_patterns=sum(r['same_graph_patterns'] for r in split),
                training_matches=len(old),programs=len(tests),gradient_write=False)
if __name__=='__main__':run('checks',main)
