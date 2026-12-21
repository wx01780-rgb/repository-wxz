"""Frozen-policy observations, one-factor score probes and validation-only replays."""
from common import *
from source.features import observe,competition
from source.baselines import relaxation,rule
from source.run import episode
from source.train import sample
from statistics import mean

def stats(records):
    return dict(**{k:mean(r[k] for r in records) for k in ('cost','delay','energy','local','edge','cloud')})
def result(d,mode,row,shifts=0):
    a=d.tier[[q for i,q in row['actions']]]
    return dict(instance=row['instance'],input_sha=d.digest,mode=mode,**{k:row[k] for k in ('cost','delay','energy')},
                local=float(np.mean(a==0)),edge=float(np.mean(a==1)),cloud=float(np.mean(a==2)),order_shifts=shifts)

def rerun(d,ref,mode):
    s=Env(d)
    rank=np.zeros(d.n,int);core=rank.copy()
    for k,(i,q) in enumerate(ref['actions']):rank[i]=k;core[i]=q
    shifts=0;replay=[]
    while not s.done:
        i=s.ids[rank[s.ids].argmin()]
        shifts+=int(i!=ref['actions'][s.selected][0])
        q=core[i]
        if mode=='same_device':
            choices=np.where(d.dev==d.dev[q])[0]
            q=choices[s.free[choices].argmin()]
        if mode=='LPGO_placement':
            j,q=rule(s,'LPGO',None,rank)
            assert j==i
        s.step(i,q)
        replay.append([int(i),int(q)])
    row=dict(**s.objective(),instance=ref['instance'],actions=replay)
    if mode=='control':
        assert replay==ref['actions'] and abs(row['cost']-ref['cost'])<1e-8
    if mode=='same_device':
        assert abs(row['energy']-ref['energy'])<1e-7
    return result(d,mode,row,shifts),replay

def probe(net,x,selected,other):
    # Same task and global state. Change one input group in the final scorer at a time.
    v=x[selected];w=x[other]
    variants=[v,w]
    groups={'core':slice(16,32),'exe':32,'cpu_energy':33,'upload_time':34,'upload_energy':35,
            'data_arrival':36,'data_energy':37,'pair_ready':38,'pair_wait':39}
    assert torch.equal(v[:16],w[:16]) and torch.equal(v[40:],w[40:])
    for a in groups.values():
        z=v.clone();z[a]=w[a];variants.append(z)
    y=net.actor(torch.stack(variants)).flatten().tolist()
    return dict(margin=y[0]-y[1],**{k:y[0]-val for k,val in zip(groups,y[2:])})

def audit_state(s,z,net,checks):
    d=s.d
    ii,qq=z[-2:]
    allowed=s.ready[:,None]&d.valid
    assert np.array_equal(np.column_stack([ii,qq]),np.argwhere(allowed))
    ids=np.flatnonzero(~s.assigned|(s.ft>s.time))
    adj=d.g[np.ix_(ids,ids)]|np.eye(len(ids),dtype=bool)
    assert np.array_equal(z[2],adj) and z[0].shape==(len(ids),22) and z[1].shape[1]==9 and z[5].shape[1]==8
    cores=np.flatnonzero(d.valid[~s.assigned].any(0))
    v=d.valid[~s.assigned][:,cores]
    assert np.array_equal(z[3],(v.T.astype(int)@v)>0)
    a=z[4]
    assert np.array_equal(a,allowed[np.ix_(ids,cores)])
    checks['states']+=1
    checks['inflight_flags']+=int((z[0][:,10]>0).sum())
    if s.selected in [0,40,79]:
        for layer in (net.c1,net.c2):
            full=layer.edge(torch.from_numpy(competition(z)))
            linear=layer.edge(torch.from_numpy(z[0]))
            fast=torch.einsum('iq,ir,ih->qrh',torch.from_numpy(a),torch.from_numpy(a),linear)
            diff=float((fast-full).abs().max())
            checks['max_edge_error']=max(diff,checks['max_edge_error']);checks['edge_checks']+=1
            assert diff<5e-5

def assess(d,ref,net,split,step,checks,probes):
    s=Env(d);details=[]
    capture=[]
    handle=net.actor.register_forward_pre_hook(lambda module,args: capture.append(args[0]))
    try:
        for k,(i,q) in enumerate(ref['actions']):
            z=observe(s);audit_state(s,z,net,checks)
            capture.clear()
            logits=net(net.batch([z]))[0][0]
            x=capture[0]
            p=logits.log_softmax(0).exp().numpy()
            a=int(logits.log_softmax(0).argmax())
            ii,qq=z[-2:]
            assert i==ii[a] and q==qq[a] and abs(p.sum()-1)<1e-5
            tier=d.tier[qq]
            mass=np.bincount(tier,weights=p,minlength=3)
            within=ii==i
            m=np.bincount(tier[within],weights=p[within],minlength=3);m/=m.sum()
            same=np.where(within&(d.dev[qq]==d.dev[q]))[0]
            b=same[s.free[qq[same]].argmin()]
            gap=s.plan(i,q)[0]-s.plan(i,qq[b])[0]
            legal=np.where(d.valid[i])[0]
            assert d.oa[i]==bool(m[2]>0)
            def immediate(j):
                _,ft,ec,et=s.plan(i,j)
                return .99*(ft+d.down[i,j])+.01*(ec+et)
            best=min(legal,key=immediate)
            one=dict(split=split,step=step,instance=ref['instance'],decision=k,task=i,core=q,tier=d.tier[q],
                     offload=int(d.oa[i]),edge_valid=int(m[1]>0),cloud_valid=int(m[2]>0),actions=len(p),
                     mass_local=mass[0],mass_edge=mass[1],mass_cloud=mass[2],
                     task_mass_local=m[0],task_mass_edge=m[1],task_mass_cloud=m[2],
                     same_device_gap=gap,best_core=int(qq[b]),other_free=int(s.free[qq[b]]<=s.time+1e-8),
                     immediate_best=d.tier[best],immediate_gap=immediate(q)-immediate(best),
                     normalized_entropy=float(-np.sum(p*np.log(p))/np.log(len(p))))
            details.append(one)
            if split=='test':
                candidates={}
                if gap>1e-8:candidates['faster_sibling']=b
                if d.tier[q]==0:
                    for name,j in [('edge',1),('cloud',2)]:
                        ids=np.where(within&(tier==j))[0]
                        if len(ids):candidates[name]=ids[int(logits[ids].argmax())]
                for name,j in candidates.items():
                    probes.append(dict(instance=ref['instance'],decision=k,task=i,chosen=q,alternative=qq[j],contrast=name,
                                       **probe(net,x,a,j)))
            s.step(i,q)
        assert abs(s.objective()['cost']-ref['cost'])<1e-8
    finally:handle.remove()
    return details

def describe(a):
    subset=[r for r in a if r['offload']]
    alt=[r for r in a if r['same_device_gap']>1e-8]
    return dict(n=len(a),offload=len(subset),greedy=[sum(int(r['tier']==i) for r in a) for i in range(3)],
       mass=[float(np.mean([r['mass_'+k] for r in a])) for k in ['local','edge','cloud']],
       normalized_entropy=float(np.mean([r['normalized_entropy'] for r in a])),
       eligible_local=sum(r['tier']==0 for r in subset),cloud_valid=sum(r['cloud_valid'] for r in a),
       local_edge_mass_higher=sum(r['tier']==0 and r['task_mass_edge']>r['task_mass_local'] for r in subset),
       local_edge_available=sum(r['tier']==0 and r['edge_valid'] for r in a),
       local_immediate_edge_better=sum(r['tier']==0 and r['immediate_best']==1 and r['immediate_gap']>1e-8 for r in subset),
       local_immediate_cloud_better=sum(r['tier']==0 and r['immediate_best']==2 and r['immediate_gap']>1e-8 for r in subset),
       other_earlier=len(alt),other_idle=sum(r['other_free'] for r in alt),local_among_earlier=sum(r['tier']==0 for r in alt))
@torch.no_grad()
def main():
    checks=dict(states=0,edge_checks=0,max_edge_error=0.,inflight_flags=0)
    val={r['updates']:r['records'] for r in rows(TRAIN/'validation.jsonl')}
    probes=[];decisions=[];summary={};controls=[];acts=[]
    for step in [0,1800,2000]:
        net=loadnet(step)
        for split in (['val','test'] if step==1800 else ['val']):
            records=tests('HGAT-PPO') if split=='test' else val[step]
            out=[]
            for r in records:
                d=Instance(split,r['instance']);assert d.digest==r['input_sha']
                out.extend(assess(d,r,net,split,step,checks,probes))
            decisions.extend(out)
            summary[split+str(step)]=describe(out)
        if step==0:continue
        deterministic()
        for k,ref in enumerate(val[step]):
            d=Instance('val',k)
            if step==1800:
                for mode in ['control','same_device','LPGO_placement']:
                    a,actions=rerun(d,ref,mode);controls.append(a)
                    acts.append(dict(mode=mode,instance=k,actions=actions))
                r=episode('LPGO',d,index=k)[1]
                controls.append(result(d,'LPGO',r));acts.append(dict(mode='LPGO',instance=k,actions=r['actions']))
            else:controls.append(result(d,'greedy2000',ref))
            r=episode('HGAT-PPO',d,net,True,k)[1]
            controls.append(result(d,'sample'+str(step),r));acts.append(dict(mode='sample'+str(step),instance=k,actions=r['actions']))
    table('decisions',decisions);table('score_probes',probes);table('validation_controls',controls)
    save('control_actions',dict(records=acts))
    ctrl={m:stats([r for r in controls if r['mode']==m]) for m in sorted({r['mode'] for r in controls})}
    contrasts=[]
    for name in ['faster_sibling','edge','cloud']:
        a=[r for r in probes if r['contrast']==name]
        if a:
            contrasts.append(dict(contrast=name,count=len(a),**{k:float(np.mean([x[k] for x in a])) for k in list(a[0])[6:]},
                          flips_core=sum(x['core']>x['margin']+1e-6 for x in a),
                          flips_ready=sum(x['pair_ready']>x['margin']+1e-6 for x in a),
                          ties=sum(abs(x['margin'])<1e-6 for x in a)))
    table('score_means',contrasts)
    return dict(test=summary['test1800'],validation=ctrl,probes=contrasts,checks=checks,groups=summary)
if __name__=='__main__':run('policy',main)
