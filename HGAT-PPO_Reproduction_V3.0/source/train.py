"""Algorithm 1. Freeze behavior log probabilities for the full K epochs."""
import random
import numpy as np
import torch
from .model import C


def deterministic():
    assert C['seed']==42
    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)


def sample(net,z,training):
    with torch.no_grad():
        logits,v=net(net.batch([z]))
        lp=logits[0].log_softmax(-1)
        idx=int(torch.multinomial(lp.exp(),1)) if training else int(lp.argmax())
        return idx,float(lp[idx]),float(v[0])


def gae(reward,value):
    vnext=torch.cat([value[1:],value.new_zeros(1)])
    td=reward+C['gamma']*vnext-value
    out=np.empty(len(td),np.float32)
    tail=0.
    for i,delta in reversed(list(enumerate(td.tolist()))):
        tail=delta+C['gamma']*C['lambda']*tail
        out[i]=tail
    return torch.from_numpy(out)


def optimize(net,opt,buf,a2c=False):
    states,actions,old,values,rewards=zip(*buf)
    old=torch.tensor(old,dtype=torch.float32)
    idx=torch.tensor(actions)
    rewards=torch.tensor(rewards,dtype=torch.float32)
    advantage=gae(rewards,torch.tensor(values,dtype=torch.float32))
    adv=(advantage-advantage.mean())/(advantage.std(unbiased=False)+1e-8)
    batch=net.batch(states)
    log=[]
    for _ in range(1 if a2c else C['epochs']):
        logits,v=net(batch)
        lp=logits.log_softmax(-1)
        ent=-(lp.exp()*lp.masked_fill(~torch.isfinite(lp),0)).sum(1).mean()
        chosen=lp.gather(1,idx[:,None]).flatten()
        ratio=(chosen-old).exp()
        clipped=ratio.clamp(1-C['clip'],1+C['clip'])
        actor=-(chosen*adv).mean() if a2c else -torch.minimum(ratio*adv,clipped*adv).mean()
        target=rewards+C['gamma']*torch.cat((v[1:].detach(),v.new_zeros(1)))
        critic=(v-target).square().mean()
        loss=actor+C['value']*critic-C['entropy']*ent
        if not torch.isfinite(loss):
            raise FloatingPointError('loss')
        opt.zero_grad(set_to_none=True)
        loss.backward()
        norm=torch.nn.utils.clip_grad_norm_(net.parameters(),float('inf'),error_if_nonfinite=True)
        opt.step()
        log.append([actor.item(),critic.item(),ent.item(),loss.item(),norm.item(),
                    ((ratio-1)-(chosen-old)).mean().item(),(ratio!=clipped).float().mean().item(),
                    (ratio-1).abs().max().item()])
    return dict(zip(('actor','critic','entropy','loss','grad_norm','approx_kl','clipfrac','max_ratio_change'),
                    np.mean(log,axis=0).tolist()),updates=len(log),detail=log)
