"""Static measurements on archived trajectories and step-by-step deterministic cost replay."""
from common import *
from statistics import mean
from scipy.stats import t
def paired(a):
    m=float(np.mean(a));h=t.ppf(.975,len(a)-1)*np.std(a,ddof=1)/np.sqrt(len(a))
    return dict(mean=m,low=m-h,high=m+h,wins=int(np.sum(np.array(a)<0)))
def timeparts(d,record):
    assert d.digest==record['input_sha']
    s=Env(d)
    parts=np.zeros((d.n,7))
    detail=[]
    reward=discount=0.
    for k,(i,q) in enumerate(record['actions']):
        r=s.rt[i]
        data=max(r+d.up[i,q],s.delay[i,q])
        w=max(s.free[q]-data,0.)
        alt=max(s.free[d.dev==d.dev[q]].min()-data,0.)
        detail.append(dict(task=i,tier=d.tier[q],queue=w,avoidable=w-alt,mandatory=int(not d.oa[i])))
        if d.pred[i]:
            j=max(d.pred[i],key=lambda a:s.ft[a])
            parts[i]=parts[j]
        parts[i,0]+=d.exe[i,q]
        parts[i,1]+=data-r
        parts[i,2+d.tier[q]]+=w
        parts[i,5]+=d.down[i,q]
        parts[i,6]+=w-alt
        dr=s.step(i,q)
        reward+=dr
        discount+=dr*.99**k
        assert abs(sum(parts[i,:6])-s.ft[i]-d.down[i,q])<1e-8
    v=s.objective()
    errors=[abs(v[a]-record[a]) for a in v]+[abs(record['reward']-reward),abs(discount-record['discounted'])]
    assert max(errors)<1e-7
    critical=np.zeros(7)
    for a in range(d.m):
        exits=np.flatnonzero(d.exit&(d.owner==a))
        i=max(exits,key=lambda j:s.ft[j]+d.down[j,s.loc[j]])
        critical+=parts[i]
    assert abs(critical[:6].sum()-v['delay'])<1e-7
    return dict(instance=record['instance'],input_sha=d.digest,method=record['method'],**v,
        **dict(zip(['compute','data_wait','queue_local','queue_edge','queue_cloud','feedback','same_device_avoidable_on_path'],critical)),
        queued=sum(a['queue']>1e-8 for a in detail),alternate_core=sum(a['avoidable']>1e-8 for a in detail),
        mandatory=sum(a['mandatory'] for a in detail),no_edge=int((~d.valid[:,d.tier==1].any(1)&d.oa).sum()),
        local=sum(a['tier']==0 for a in detail),edge=sum(a['tier']==1 for a in detail),cloud=sum(a['tier']==2 for a in detail),
        max_error=max(errors))
def main():
    episodes=rows(TRAIN/'episodes.jsonl');val=rows(TRAIN/'validation.jsonl')
    assert len(episodes)==500 and len(val)==11
    details=np.array([r['detail'] for r in episodes])
    assert details.shape==(500,4,8) and np.isfinite(details).all()
    assert all(r['episode']==k+1 and r['gradient_step']==4*(k+1) for k,r in enumerate(episodes))
    blocks=[]
    for start in range(0,500,50):
        g=episodes[start:start+50]
        a=[q for r in g for _,q in r['actions']]
        tiers=Instance('train',0).tier[a]
        b=dict(first=start+1,last=start+50,**{key:mean(r[key] for r in g) for key in
            ('cost','delay','energy','reward','discounted','entropy','actor','critic','loss','grad_norm','approx_kl','clipfrac','max_ratio_change')})
        b.update(cost_sd=np.std([r['cost'] for r in g],ddof=1),local=np.mean(tiers==0),edge=np.mean(tiers==1),cloud=np.mean(tiers==2))
        blocks.append(b)
    table('blocks',blocks)
    validation=[]
    for v in val:
        a=[q for r in v['records'] for _,q in r['actions']]
        tiers=Instance('val',0).tier[a]
        assert abs(mean(r['cost'] for r in v['records'])-v['mean'])<1e-8
        validation.append(dict(step=v['updates'],cost=v['mean'],local=np.mean(tiers==0),edge=np.mean(tiers==1),cloud=np.mean(tiers==2),
            **{'case_'+str(k):r['cost'] for k,r in enumerate(v['records'])}))
    table('validation',validation)
    methods=['HGAT-PPO','LPGO','ALE','VTSPO','ODCO','HGCN-PPO','HGAT-A2C','HGCN-A2C','ROE']
    inputs=[Instance('test',k) for k in range(30)]
    by={m:[timeparts(d,r) for d,r in zip(inputs,tests(m),strict=True)] for m in methods}
    table('paths',[a for g in by.values() for a in g])
    keys=list(by['LPGO'][0])[3:]
    avg=[dict(method=m,**{k:float(np.mean([r[k] for r in group])) for k in keys}) for m,group in by.items()]
    table('means',avg)
    pairs=[]
    for m in methods[1:]:
        z=list(zip(by['HGAT-PPO'],by[m]))
        diff=[x['cost']-y['cost'] for x,y in z]
        pairs.append(dict(against=m,**paired(diff),delay_part=mean(.99*(x['delay']-y['delay']) for x,y in z),
                          energy_part=mean(.01*(x['energy']-y['energy']) for x,y in z)))
    table('pairs',pairs)
    old=tests('LPGO')
    return dict(blocks=[blocks[0],blocks[-1]],min_valid=min(v['cost'] for v in validation[1:]),
        max_clip=details[:,:,6].max(),max_ratio_distance=details[:,:,7].max(),mean_kl=details[:,:,5].mean(),
        min_grad=details[:,:,4].min(),max_grad=details[:,:,4].max(),reward_identity=max(abs(r['reward']+r['cost']-r['initial']) for r in episodes),
        max_replay_error=max(x['max_error'] for g in by.values() for x in g),trajectories=sum(map(len,by.values())),
        methods=avg[:2],pairs=pairs[:2],lp_mean=mean(x['lp_bound'] for x in old))
if __name__=='__main__':run('history',main)
