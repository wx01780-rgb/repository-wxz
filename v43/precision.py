"""Paired native parity and numerical stress test on the same 32-state batches.
The 64-bit replay is isolated to this diagnostic. Production remains float32.
"""
from study import *
import torch,verify,learn
from copy import deepcopy
from source.train import optimize,C as original
def higher(batch):
    return tuple(x.double() if torch.is_tensor(x) and x.dtype==torch.float32 else x for x in batch)
def diagnostic(feature):
    # Precompute the old greedy path once, so the two feature variants see the exact same tasks.
    setup('old')
    net=model(42);w=weights(net);path=[]
    s=Environment(generate(0,1999));e=Encoder(s);advance(s)
    for step in range(256):
        z=e.view();a=e.act(z,forward(z,w)[:-1].argmax());path.append(a)
        s.step(a);e.update(a);advance(s)
    setup(feature)
    class PairedEncoder(Encoder):
        def act(self,z,index):
            act=path[len(self.s.tasks)]
            check_legal(self.s,act)
            return act
    sys.argv=['verify.py',str(OUT/'qa'/f'{feature}_paired.json')]
    bind(verify.main,Encoder=PairedEncoder,validate_obs=lambda e,z:validate(e,z,feature))()
def stress(feature):
    setup(feature)
    net=model(42);w=weights(net)
    s=Environment(generate(0,1999));e=Encoder(s);advance(s)
    raw=[];obs=[];native=0.
    for k in range(256):
        z=e.view();p=forward(z,w)
        if k%8==0:
            raw.append(validate(e,z,feature));obs.append(z)
            with torch.no_grad():
                l,v=net(net.batch(raw[-1:]))
                native=max(native,float(np.max(abs(np.r_[l.numpy()[0],v.numpy()]-p))))
        act=e.act(z,int(p[:-1].argmax()))
        check_legal(s,act);s.step(act);e.update(act);advance(s)
    with torch.no_grad():
        z,v=net(net.batch(raw));a=z.argmax(1)
        lp=z.log_softmax(1)[torch.arange(len(a)),a]
        rew=-torch.arange(len(a)).float()/1000.
    buf=[(o,int(y),float(l),float(vv),float(r)) for o,y,l,vv,r in zip(raw,a,lp,v,rew)]
    logs=[]
    for prec in (32,64):
        left=deepcopy(net)
        if prec==64:
            left=left.double()
            left.batch=lambda r:higher(net.batch(r))
        right=deepcopy(left)
        def prepare(bs):
            x,m=learn.prepare(bs)
            return (higher(x),m) if prec==64 else (x,m)
        update=bind(learn.update,prepare=prepare)
        zs,vs=left(left.batch(raw));zt,vt=learn.packed(right,prepare(obs))
        ok=torch.isfinite(zs)
        assert torch.equal(ok,torch.isfinite(zt))
        err=float(max((zs[ok]-zt[ok]).abs().max().item(),(vs-vt).abs().max().item()))
        grad=[]
        for m,l,vv in [(left,zs,vs),(right,zt,vt)]:
            m.zero_grad();(l[ok].square().mean()+vv.square().mean()).backward()
            grad.append(torch.cat([p.grad.flatten() for p in m.parameters()]))
        gd=(grad[0]-grad[1]).abs().max().item()
        def track(model):
            opt=torch.optim.Adam(model.parameters(),lr=.0002);hist=[]
            def capture(optimizer,args,kwargs):
                hist.append((weights(model).copy(),np.concatenate([p.grad.detach().cpu().numpy().reshape(-1) for p in model.parameters()])))
            opt.register_step_post_hook(capture)
            return opt,hist
        opt1,h1=track(left);opt2,h2=track(right)
        old=original['gamma']
        try:
            original['gamma']=1.
            reference=optimize(left,opt1,buf)
        finally:original['gamma']=old
        packed=update(right,opt2,obs,(a,lp,v,rew))
        assert len(h1)==len(h2)==4
        for idx,((wc,gc),(wp,gp)) in enumerate(zip(h1,h2)):
            diff=abs(wc-wp);ge=abs(gc-gp)
            logs.append(dict(feature=feature,precision=prec,epoch=idx+1,native=native,forward=err,grad=gd,
                train_grad_max=ge.max(),loss=abs(reference['detail'][idx][3]-packed[idx]['loss']),
                weight_rms=float(np.sqrt(np.mean(diff**2))),weight_max=diff.max(),
                sign_flips=int(np.sum(gc*gp<0)),max_flip_grad=np.max(abs(gc)[gc*gp<0],initial=0.)))
        print(feature,prec,logs[-1],flush=True)
    table(OUT/'qa'/f'{feature}_precision.csv',logs)
    assert all(max(t['native'],t['forward'],t['grad'],t['loss'])<1e-4 for t in logs)
    assert logs[-1]['weight_rms']<1e-5
if __name__=='__main__':
    for feature in ('old','relative'):
        stress(feature);diagnostic(feature)
