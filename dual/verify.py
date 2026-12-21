from learn import *
from workload import generate
from copy import deepcopy
def main():
    net=model(42)
    from source.train import optimize,C as paper
    seed=42;w=weights(net);errors=[];graderr=[]
    s=Environment(generate(0,1999))
    e=Encoder(s);advance(s);data=[];raw=[];buf=[]
    for k in range(256):
        z=e.view();a=forward(z,w)
        if k%8==0:
            v=validate_obs(e,z);data.append(z);raw.append(v)
            with torch.no_grad():
                logits,vals=net(net.batch([v]))
                errors.append(float(np.max(abs(np.r_[logits.numpy()[0],vals.numpy()]-a))))
        action=e.act(z,int(a[:-1].argmax()))
        s.step(action);e.update(action);advance(s)
    z1,v1=net(net.batch(raw));z2,v2=packed(net,prepare(data))
    legal=torch.isfinite(z1)
    assert torch.equal(legal,torch.isfinite(z2))
    err=float(max((z1[legal]-z2[legal]).abs().max().item(),(v1-v2).abs().max().item()))
    for z,v in [(z1,v1),(z2,v2)]:
        net.zero_grad()
        (z[legal].square().mean()+v.square().mean()).backward()
        graderr.append(torch.cat([p.grad.flatten() for p in net.parameters()]))
    gd=(graderr[0]-graderr[1]).abs().max().item()
    a=z1.detach().argmax(1)
    lp=z1.detach().log_softmax(1)[torch.arange(len(a)),a]
    rewards=-torch.arange(len(a)).float()/1000.
    vals=v1.detach()
    buf=[(o,int(y),float(l),float(v),float(r)) for o,y,l,v,r in zip(raw,a,lp,vals,rewards)]
    net2=deepcopy(net)
    old=paper['gamma']
    try:
        paper['gamma']=1. # reference check in this process only; frozen file untouched
        result=optimize(net,torch.optim.Adam(net.parameters(),lr=.0002),buf)
    finally:paper['gamma']=old
    hist=update(net2,torch.optim.Adam(net2.parameters(),lr=.0002),data,(a,lp,vals,rewards))
    losses=max(abs(x[3]-y['loss']) for x,y in zip(result['detail'],hist))
    diff=abs(weights(net)-weights(net2))
    checks=dict(states=len(raw),observation_bitwise=True,native_score_value_max=max(errors),
        packed_score_value_max=err,gradient_max=gd,loss_max=losses,four_updates_weight_max=float(diff.max()),
        four_updates_weight_rms=float(np.sqrt(np.mean(diff**2))))
    print(checks)
    assert max(errors)<1e-4 and err<1e-4 and gd<1e-4 and losses<1e-4 and checks['four_updates_weight_rms']<1e-5
    save(Path(sys.argv[1]),checks)
if __name__=='__main__':main()
