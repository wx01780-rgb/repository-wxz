"""D1, D5, D6 historical evidence only. No new policy action is executed."""
from base import *
def window(r):
    js,data=fetch(r);s=Environment(js);advance(s)
    prefix=uidrow(r)
    bins=defaultdict(Counter);matrix=Counter();stage=defaultdict(Counter)
    gaps=data['gap'];choice=data['choices'];counter=0
    for k,(i,u,q) in enumerate(data['assign'].tolist()):
        j=js[i];v=j['nodes'][u]
        assert s.t==data['time'][k]
        m=options(s,i,u)
        best,a=min(m);eq=len(m)>1
        assert len(m)==choice[k,0] and len(s.ready)==choice[k,1]
        t=next(t for t,h in m if h==q)
        gap=t-best
        assert abs(gaps[k]-gap)<1e-10
        if gap>1e-9:counter+=1
        if r['arm'] in ('2','4'):assert gap<1e-9
        p,link,wait,en=parts(s,i,u,q)
        p0,l0,w0,e0=parts(s,i,u,a)
        assert abs(gap-(p-p0+link-l0+wait-w0))<1e-9
        slow=gap>1e-9
        costlier=slow and en>e0+1e-9
        saver=slow and en<e0-1e-9
        exit_node=u==len(j['nodes'])-1
        # At the unique exit there is no uncommitted successor; other energy cancels.
        dJ=finish_value(j,t,en)-finish_value(j,best,e0) if exit_node else 0.
        left=t>j['at']+j['D']
        rescue=int(exit_node and left and best<=j['at']+j['D'])
        a0=zone(q);a1=zone(a)
        matrix[(j['kind'],a0,a1,int(slow))]+=1
        values={'n':1,'multi':int(eq),'multi_dev':int(len({DEV[h] for _,h in m})>1),'slow':int(slow),
          'costlier':int(costlier),'saver':int(saver),'gap':gap,'proc':p-p0,'link':link-l0,'queue':wait-w0,'energy':en-e0,
          'exit':int(exit_node),'exit_late':int(exit_node and left),'exit_slow':int(exit_node and slow),
          'exit_rescue':rescue,'exit_improve':int(exit_node and dJ>1e-9),'exit_hurt':int(exit_node and dJ< -1e-9),
          'exit_gain':dJ,'slower_rate':int(SPEED[DEV[q]]<SPEED[DEV[a]] and slow),
          'same_device_slow':int(DEV[q]==DEV[a] and slow),
          'End':int(a0==0),'NX':int(a0==1),'i9':int(a0==2),'Cloud':int(a0==3)}
        bins[j['kind']].update(values)
        if prefix['arm']==1:stage[(j['kind'],v['name'][0])].update(values)
        s.step((i,u,q))
        assert s.tasks[-1][6]==data['finish'][k] and abs(en-s.tasks[-1][8]-s.tasks[-1][9])<1e-9
        advance(s)
    assert s.terminal and abs(-math.fsum(s.inc)/len(js)-float(r['J']))<1e-8
    assert len(s.tasks)==int(r['nodes'])
    return ([dict(**prefix,kind=k,**x) for k,x in sorted(bins.items())],
       [dict(**prefix,kind=k,picked=ZONE[u],earliest=ZONE[v],slow=z,n=n) for (k,u,v,z),n in sorted(matrix.items())],
       [dict(**prefix,kind=k,stage=name,**x) for (k,name),x in sorted(stage.items())])
def training(pair):
    seed,ep=pair
    meta=next(r for r in records(SRC/f'train_{seed}/history.csv') if int(r['episode'])==ep)
    js=load(SRC/'inputs'/(meta['uid']+'.json.gz'),meta['input_sha'])
    with np.load(SRC/f'train_{seed}/roll_{ep:02d}.npz') as z:
        actions=z['assignments'][:,:3].astype(int).tolist()
        v=z['values'].astype(float);r=z['rewards'].astype(float)
    td=r+np.r_[v[1:],0.]-v
    adv=0.;gae=[]
    for val in td[::-1]:
        adv=val+.98*adv;gae.append(adv)
    a=np.array(gae[::-1]);a=(a-a.mean())/(a.std()+1e-8)
    s=Environment(js);advance(s)
    rec=[];
    for k,(i,u,q) in enumerate(actions):
        j=js[i];m=options(s,i,u);best,h=min(m);actual=next(t for t,d in m if d==q)
        gain=actual-best
        prev=s.t;en=parts(s,i,u,q)[3]
        exit_node=u==len(j['nodes'])-1
        if exit_node:
            dJ=finish_value(j,actual,en)-finish_value(j,best,parts(s,i,u,h)[3])
        else:dJ=0.
        energy=s.step((i,u,q));dt=advance(s)
        assert abs(energy+dt-r[k])<1e-5 and abs(energy+.2*en)<1e-9
        # Own elapsed reward before the next decision is separated from simultaneous jobs.
        end=min(s.t,s.done.get(i,s.t))
        own=2*(end-prev)+.4*j['p']*max(0.,end-max(prev,j['at']+j['D']))/j['D']
        assert -dt+1e-8>=own
        rec.append((i,u,j['kind'],len(m),gain,energy,dt,own,a[k],dJ,int(exit_node)))
    assert s.terminal and abs(float(meta['J'])+math.fsum(s.inc)/len(js))<1e-7
    times=np.array([x[3] for x in s.tasks])
    assert np.all(np.diff(times)>=0)
    result=[]
    for k,line in enumerate(rec):
        i,u,kind,n,gain,energy,dt,own,adv,dJ,exit_node=line
        lag=int(np.searchsorted(times,s.done[i],side='left'))-1-k
        assert lag>=0
        result.append((seed,ep,k,i,u,kind,n,gain,energy,dt,own,adv,dJ,exit_node,lag,.98**lag))
    return result
if __name__=='__main__':
    dir=OUT/'history';runstamp(dir,'start')
    workers=int(sys.argv[1]) if len(sys.argv)>1 else 7
    with ProcessPoolExecutor(max_workers=workers) as pool:
        tr=[r for part in pool.map(training,itertools.product(SEEDS,range(1,13))) for r in part]
        table(dir/'credit.csv.gz',tr,'seed episode step job node kind options gap reward_E reward_time own_time advantage exit_gain exit lag attenuation'.split())
        print('training records',len(tr),flush=True);del tr
        allbins=[];choices=[];stages=[]
        for k,(b,c,t) in enumerate(pool.map(window,info()),1):
            allbins+=b;choices+=c;stages+=t
            if k%120==0:print('archive',k,flush=True)
    assert len(allbins)==2880 and sum(r['n'] for r in allbins)==5882120
    table(dir/'per_window.csv',allbins);table(dir/'device_matrix.csv',choices);table(dir/'stage.csv',stages)
    runstamp(dir,'complete')
