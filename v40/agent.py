from industry import *
import torch
from torch import nn
from variants import Variant
from source.network import pooling
from source.train import deterministic,sample
import time

class Policy(Variant):
    """Keep all original E2 weights, append ten QoS channels only to the actor if enabled."""
    def __init__(self,arm):
        super().__init__('E2')
        self.arm=arm
        self.context=arm in ('ADAPT','COLD','NO_WAIT')
        if arm!='COLD':
            p=REPO/P['source']
            assert hashlib.sha256(p.read_bytes()).hexdigest()==P['sha']
            ck=torch.load(p,weights_only=True,map_location='cpu')
            assert ck['code']=='E2' and ck['step']==2000
            self.load_state_dict(ck['model'],strict=True)
        if self.context:
            with torch.random.fork_rng(devices=[]):
                old=self.actor[0];new=nn.Linear(83,64)
                with torch.no_grad():
                    new.weight[:,:73].copy_(old.weight);new.weight[:,73:].zero_();new.bias.copy_(old.bias)
                self.actor[0]=new
    def forward(self,batch):
        if not self.context:return super().forward(batch)
        x,y,g,h,mask,p,ids,r=batch
        b,i,q,j=ids
        task,_,_,core=self.encode(batch)
        glob=torch.cat((pooling(task,g),pooling(core,h)),-1)
        w=p[:,8:9] if self.arm!='NO_WAIT' else torch.zeros_like(p[:,8:9])
        scores=self.actor(torch.cat([task[b,i],core[b,q],p[:,:8],glob[b],w,p[:,9:]],-1)).flatten()
        logits=x.new_full((len(x),r),-torch.inf)
        logits[b,j]=scores
        return logits,self.critic(glob).flatten()

def update(net,opt,buf):
    states,actions,old,values,rewards=zip(*buf)
    old=torch.tensor(old)
    values=torch.tensor(values)
    idx=torch.tensor(actions)
    rewards=torch.tensor(rewards)
    # Undiscounted finite-horizon return, TD advantages fixed for the four PPO updates.
    td=rewards+torch.cat([values[1:],torch.zeros(1)])-values
    gae=0.;adv=[]
    for val in reversed(td.tolist()):
        gae=val+P['gae']*gae
        adv.append(gae)
    a=torch.tensor(adv[::-1])
    a=(a-a.mean())/(a.std(unbiased=False)+1e-8)
    batch=net.batch(states);metrics=[]
    for k in range(P['epochs']):
        logits,v=net(batch);lp=logits.log_softmax(1)
        entropy=-(lp.exp()*lp.masked_fill(~torch.isfinite(lp),0)).sum(1).mean()
        ratio=(lp[torch.arange(len(idx)),idx]-old).exp()
        if k==0:assert float((ratio-1).abs().max().detach())<1e-4
        clipped=ratio.clamp(1-P['clip'],1+P['clip'])
        actor=-torch.minimum(ratio*a,clipped*a).mean()
        critic=(v-rewards-torch.cat([v[1:].detach(),torch.zeros(1)])).square().mean()
        loss=actor+P['value']*critic-P['entropy']*entropy
        assert torch.isfinite(loss)
        opt.zero_grad(set_to_none=True);loss.backward()
        norm=nn.utils.clip_grad_norm_(net.parameters(),float('inf'),error_if_nonfinite=True)
        opt.step()
        metrics.append(dict(loss=loss.item(),actor=actor.item(),critic=critic.item(),entropy=entropy.item(),
                            grad=norm.item(),clip=float((ratio!=clipped).float().mean())))
    return metrics

def play(d,arm,net=None,train=False):
    tic=time.perf_counter()
    s=Online(d);buf=[];reward=0.;available=0;busy_candidates=0
    while not s.terminal:
        if net is None:
            ii,qq=np.where(s.can)
            _,end,_=s.planned(ii,qq)
            finish=end+d.down[ii,qq]
            if arm=='EDF':a=np.lexsort((qq,ii,finish,d.deadl[ii]))[0]
            else:
                assert arm=='EFT'
                a=np.lexsort((qq,ii,d.deadl[ii],finish))[0]
            i,q=ii[a],qq[a]
        else:
            z=s.observe()
            a,lp,val=sample(net,z,train)
            i,q=z[-2][a],z[-1][a]
        available+=int(s.can.sum())
        busy_candidates+=int((s.can&(s.free>s.now)).sum())
        dr=s.step(int(i),int(q));reward+=dr
        if train:buf.append((z,a,lp,val,dr))
    jobs=s.result()
    assert abs(sum(x['J'] for x in jobs)+reward)<1e-7
    q=s.where
    rows=np.array(s.rows)
    tier=d.tier[q]
    duration=s.now-d.release.min()
    r=dict(method=arm,input_sha=d.digest,jobs=jobs,**{key:float(np.mean([x[key] for x in jobs])) for key in ('J','E','T','U','late')},
        weighted_late=np.mean([j['p']*j['U'] for j in jobs]),reward=reward,tasks=len(rows),actions=s.rows,
        end=s.now,wait=rows[:,5].mean(),queued=int((rows[:,5]>1e-9).sum()),busy_candidates=busy_candidates,available=available,
        util=np.sum(d.proc[np.arange(d.n),q])/(duration*d.q),terminal=np.mean(tier==0),edge=np.mean(tier==1),cloud=np.mean(tier==2),
        runtime=time.perf_counter()-tic)
    return r,buf
