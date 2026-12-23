"""Paired mechanism measurements from completed archives only. No policy calls here."""
from common import *
from archive import *
from concurrent.futures import ProcessPoolExecutor,as_completed
eps=1e-8
settings=load(ROOT/'v41/settings.json')
dev=np.array([i for i,d in enumerate(settings['devices']) for _ in range(d[0])])
speed,power,tx=np.array(settings['devices']).T[1:4]
tier=[0]*5+[1]*5+[2]
def channel(i,j):
    if i==j:return 0.,0.
    lag,rate=settings['links'][''.join(map(str,sorted([tier[i],tier[j]])))]
    return lag,1/rate
lag,inv=np.array([[channel(i,j) for j in range(11)] for i in range(11)]).transpose(2,0,1)
def err(a,b):
    e=np.abs(a-b)
    assert np.all(e<=eps+1e-10*np.maximum(np.abs(a),np.abs(b))),float(e.max())
    return float(np.max(e,initial=0.))
def ratio(a,b):return a/b if b>0 else ''
def count(x):return int(np.sum(x))
def geometry(m):
    n,e,b,c=m
    j=n[:,0].astype(int);first=np.flatnonzero(n[:,1]==0);sink=np.r_[first[1:]-1,len(j)-1]
    assert len(first)==len(b)
    edgejob=e[:,0].astype(int);incoming=e[:,1]>=0;arcs=incoming&(e[:,2]>=0)
    dst=(first[edgejob]+e[:,1]).astype(int);src=(first[edgejob]+e[:,2]).astype(int)
    deg=np.bincount(dst[arcs],minlength=len(j))
    pred=[[] for _ in n]
    for a,v in zip(src[arcs],dst[arcs]):pred[v].append(int(a))
    return j,first,sink,edgejob,incoming,arcs,dst,src,deg,pred
def validate(m,geo):
    n,e,b,c=m;j,first,sink,ej,inc,arcs,dst,src,deg,pred=geo
    assert all(np.isfinite(t).all() for t in m)
    # Physical identity for every packet and each node.
    sender=e[:,3].astype(int);receiver=e[:,4].astype(int)
    dt=lag[sender,receiver]+e[:,5]*inv[sender,receiver]
    ready=np.where(deg==0,b[j,1],0.)
    np.maximum.at(ready,dst[arcs],n[src[arcs],6])
    received=np.zeros(len(n));np.maximum.at(received,dst[inc],e[inc,7])
    assert np.array_equal(n[dst[inc],3],e[inc,6]) and np.array_equal(n[sink,6],e[~inc,6])
    assert np.array_equal(dev[n[dst[inc],2].astype(int)],receiver[inc])
    assert np.array_equal(dev[n[src[arcs],2].astype(int)],sender[arcs])
    assert np.all(n[:,3]>=ready) and np.all(n[:,6]>=n[:,5])
    energies=np.bincount(ej,weights=e[:,8])+np.bincount(j,weights=n[:,8])
    pp=(n[:,6]-n[:,5])*power[dev[n[:,2].astype(int)]]
    T=b[:,2]-b[:,1];U0=np.maximum(T-b[:,4],0)/b[:,4]
    v=[err(e[:,6]+dt,e[:,7]),err(dt*tx[sender],e[:,8]),err(ready,n[:,11]),err(received,n[:,4]),
        err(n[:,5]-n[:,4],n[:,7]),err(pp,n[:,8]),err(b[:,2],e[~inc,7]),err(b[:,8],energies),
        err(np.bincount(j,weights=n[:,9]),np.bincount(ej,weights=e[:,8])),err(T,b[:,7]),err(U0,b[:,9]),
        err(2*T+.2*energies+.4*b[:,5]*U0,b[:,10]),err(n[:,5],np.maximum(n[:,4],n[:,12]))]
    assert np.array_equal(c[:-1,1],c[1:,0]) and np.all(c[:,1]>c[:,0])
    check(-math.fsum(c[:,3])+.2*math.fsum(n[:,8]+n[:,9]),math.fsum(b[:,10]))
    return max(v)
def horizons(m,t,k):
    n,e,b,c=m;out=[]
    # Right inclusive. Prefix dispatches at the same t have already been charged and cancel.
    for duration in P['horizons']:
        h=t+duration if duration!='end' else math.inf
        finish=np.minimum(b[:,2],h)
        resp=2*np.maximum(0,finish-np.maximum(t,b[:,1])).sum()
        late=.4*np.sum(b[:,5]/b[:,4]*np.maximum(0,finish-np.maximum(t,b[:,3])))
        charge=(n[:,10]>=k)&(n[:,3]<=h)
        energy=.2*(n[charge,8]+n[charge,9]).sum()
        at=(c[:,0]>=t)&(c[:,1]<=h)
        integral=-np.sum(c[at,3])
        # For a horizon between events evaluate only the unfinished interval analytically.
        prev=max(t,float(c[at,1][-1]) if np.any(at) else t)
        cut=np.minimum(b[:,2],h)
        integral+=2*np.maximum(0,cut-np.maximum(prev,b[:,1])).sum()
        integral+=.4*np.sum(b[:,5]/b[:,4]*np.maximum(0,cut-np.maximum(prev,b[:,3])))
        check(integral,resp+late)
        out.append([resp,energy,late,resp+energy+late])
    return np.array(out)
def sign(x):return 'positive' if x>eps else 'negative' if x<-eps else 'zero'
def ordered_changes(n,m,skip):
    # Delete both edited nodes; mark actual inversions, not a uniform one-place shift.
    a=np.argsort(n[:,10]);b=np.argsort(m[:,10])
    keep=np.ones(len(a),bool);keep[skip]=False
    x=a[keep[a]];ranks=m[x,10]
    changed=(np.maximum.accumulate(ranks)>ranks)|(np.minimum.accumulate(ranks[::-1])[::-1]<ranks)
    return a,b,x[changed]
def causal_paths(geo,n,m,b,y,direct,cost):
    j,first,sink,ej,inc,arcs,dst,src,deg,pred=geo
    df=m[:,6]-n[:,6];dr=m[:,11]-n[:,11];dw=m[:,7]-n[:,7]
    source=src[arcs];dest=dst[arcs];join=deg[dest]>=2
    is0=n[source,6]==n[dest,11];is1=m[source,6]==m[dest,11]
    up=df[source];down=dr[dest]
    hit=((up>eps)&is1&(down>eps))|((up< -eps)&is0&(down< -eps))
    absorbed=(abs(up)>eps)&join&(abs(down)<=eps)
    change=np.unique(dest[join&(is0!=is1)])
    # A changed incoming edge can alter the maximizing set even when no unique winner exists.
    w0=np.bincount(dest[is0],minlength=len(n));w1=np.bincount(dest[is1],minlength=len(n))
    switches=change[(w0[change]==1)&(w1[change]==1)]
    result=[];strict_jobs=set();mixed_jobs=set();terminal_jobs=set()
    for root in np.flatnonzero(direct):
        job=j[root];end=sink[job];d=dw[root];sg=1 if d>0 else -1
        arm=m if sg>0 else n
        def propagated(v):return sg*df[v]>eps
        common=n[root,2]==m[root,2] and propagated(root)
        clean=common and all(abs(m[root,q]-n[root,q])<=eps for q in [3,4]) and abs(df[root]-d)<=eps
        paths={root:([int(root)],clean)} if common else {}
        for v in range(root+1,end+1):
            if not (propagated(v) and sg*dr[v]>eps):continue
            for par in pred[v]:
                if par not in paths or arm[par,6]!=arm[v,11]:continue
                path,ok=paths[par]
                ok=ok and m[v,2]==n[v,2] and all(abs(m[v,q]-n[v,q]-d)<=eps for q in [11,3,4,5,6])
                if v not in paths or ok:paths[v]=(path+[v],ok)
        dc=y[job,2]-b[job,2];dj=cost[job]
        linked=end in paths and sg*dc>eps and sg*dj>eps
        path,pure=paths.get(end,([int(root)],False))
        strict=linked and pure and abs(dc-d)<=eps and root!=end
        status='strict' if strict else 'sink_only' if linked and root==end else 'mixed' if linked else 'unresolved'
        if strict:strict_jobs.add(int(job))
        elif status=='mixed':mixed_jobs.add(int(job))
        elif status=='sink_only':terminal_jobs.add(int(job))
        result.append(dict(job=job,root=int(n[root,1]),slower='edit' if sg>0 else 'base',core0=int(n[root,2]),core1=int(m[root,2]),
           blocker_job=int(j[int(arm[root,14])]),blocker_node=int(n[int(arm[root,14]),1]),dqueue=d,dfinish=df[root],
           dC=dc,dJ=dj,trace='>'.join(str(int(n[l,1])) for l in path),status=status))
    def edge_first(mask):
        ix=np.flatnonzero(mask)
        if not len(ix):return ''
        a=ix[0];return f'{j[source[a]]}/{int(n[source[a],1])}>{int(n[dest[a],1])}'
    return result,strict_jobs,mixed_jobs,terminal_jobs,dict(
       changed_finish=count(abs(df)>eps),changed_ready=count(abs(dr)>eps),changed_joins=count((abs(dr)>eps)&(deg>1)),
       critical_set_changes=len(change),critical_switches=len(switches),absorbed_edges=count(absorbed),transmitted_edges=count(hit),
       join_transmitted=count(hit&join),absorb_example=edge_first(absorbed),transfer_example=edge_first(hit&join),
       strict_jobs=len(strict_jobs),mixed_jobs=len(mixed_jobs),sink_jobs=len(terminal_jobs),strict=int(bool(strict_jobs)),
       path=int(bool(strict_jobs|mixed_jobs)))
def business_strata(ident,b,y,i,src,t,parts,dj):
    at=b[:,1]<=t
    code=(b[:,9]>0).astype(int)*2+(y[:,9]>0).astype(int)
    # index encodes other role, arrival class, deadline crossing and business kind.
    role=np.zeros(len(b),int);role[src]=1;role[i]=2
    bins=role*24+at.astype(int)*12+code*3+b[:,6].astype(int)-1
    columns=dict(n=np.ones(len(b)),affected=abs(dj)>eps,dT=y[:,7]-b[:,7],dE=y[:,8]-b[:,8],dU=y[:,9]-b[:,9],
       cT=parts[:,0],cE=parts[:,1],cU=parts[:,2],dJ=dj,absT=abs(parts[:,0]),absE=abs(parts[:,1]),absU=abs(parts[:,2]),absJ=abs(dj))
    sums={k:np.bincount(bins,weights=v,minlength=72) for k,v in columns.items()}
    out=[]
    for h in np.flatnonzero(sums['n']):
        q=int(h%3)
        out.append(dict(**ident,role=['third','source','target'][h//24],arrival=['future','arrived'][h//12%2],
           deadline=['never','enter','exit','both'][h//3%4],kind='T'+str(1+q),D=settings['deadline'][q],priority=settings['priority'][q],
           **{k:v[h] for k,v in sums.items()}))
    check(sum(g['dJ'] for g in out),sum(dj))
    return out
def divergence(n,m,order0,order1,k,t):
    a=n[order0];b=m[order1]
    different=(order0!=order1)|(a[:,2]!=b[:,2])
    diff_time=a[:,3]!=b[:,3]
    def get(mask):
        ii=np.flatnonzero(mask[k+1:]);return int(ii[0])+k+1 if len(ii) else None
    act=get(different);any_event=get(different|diff_time)
    changed_ready=changed_legal=0
    if any_event is not None:
        h=any_event
        def sets(q,at):
            ready=(q[:,10]>=h)&(q[:,11]<=at)
            busy=(q[:,10]<h)&(q[:,6]>at)
            capacity=np.bincount(q[busy,2].astype(int),minlength=34)
            return ready,capacity<2
        r0,c0=sets(n,a[h,3]);r1,c1=sets(m,b[h,3])
        changed_ready=count(r0!=r1);changed_legal=count(c0!=c1)
    def fields(h):
        if h is None:return ['']*5
        return [h,a[h,3]-t,b[h,3]-t,label(a[h,:3].astype(int)),label(b[h,:3].astype(int))]
    return dict(zip('first_step rel_t0 rel_t1 next0 next1 first_action_step action_t0 action_t1 action0 action1'.split(),
                     fields(any_event)+fields(act))),changed_ready,changed_legal,count(different[k+1:])
def measurements(z,snap,base,alt,geo,validation):
    h=z['m'];u=h['uid'];k=int(h['step']);t=float(h['t']);sid=h['sid'];bid=h['bid']
    n,e,b,c=base;m,ee,y,cc=alt;j,first,sink,ej,inc,arcs,dst,src,deg,pred=geo
    assert np.array_equal(n[:,:2],m[:,:2]) and np.array_equal(b[:,[0,1,3,4,5,6]],y[:,[0,1,3,4,5,6]])
    assert np.array_equal(e[:,[0,1,2,5]],ee[:,[0,1,2,5]])
    er=validate(alt,geo)
    ib=int(np.flatnonzero(n[:,10]==k)[0]);ic=int(np.flatnonzero(m[:,10]==k)[0]);i=j[ic];source=j[ib]
    assert n[ib,3]==m[ic,3]==t and snap['t']==t
    qb=int(n[ib,2]);qc=int(m[ic,2])
    assert int(z['c']['job'])==i
    p0=n[:,10]<k
    assert np.array_equal(p0,m[:,10]<k) and np.array_equal(n[p0],m[p0])
    other=np.arange(len(b))!=i;third=other&(np.arange(len(b))!=source)
    arrived=b[:,1]<=t;on=j!=i
    delta=y-b;dj=delta[:,10];gain=-math.fsum(dj)
    parts=delta[:,[7,8,9]]*np.column_stack((np.full(len(b),2.),np.full(len(b),.2),.4*b[:,5]))
    per=err(dj,parts.sum(axis=1));total=check(-gain,parts.sum());check(-gain,float(z['e1']['deltaJ']))
    check(-float(z['c']['other_gain']),math.fsum(dj[other]))
    small=gain/len(b)
    ident=dict(**key(u),sid=sid,bid=bid,change=h['change'],sign=sign(gain),
        band='benefit' if small>.01 else 'loss' if small<-.01 else 'small')
    strata=business_strata(ident,b,y,i,source,t,parts,dj)
    absj=np.abs(dj);mass=absj[other].sum()
    d=m-n;dw=d[:,7];dready=d[:,3]-d[:,11];dinput=d[:,4]-d[:,3];dproc=d[:,6]-d[:,5]
    prev0=n[:,14].astype(int);prev1=m[:,14].astype(int)
    direct=on&(((prev1==ic)&(dw>eps)&(m[:,7]>eps))|((prev0==ib)&(dw< -eps)&(n[:,7]>eps)))
    direct_jobs=np.unique(j[direct])
    later=on&~direct&(((prev1>=0)&(m[prev1,10]>k)&(dw>eps))|((prev0>=0)&(n[prev0,10]>k)&(dw< -eps)))
    order0,order1,inversions=ordered_changes(n,m,[ib,ic])
    both=(n[:,10]>k)&(m[:,10]>k);moved=both&(n[:,2]!=m[:,2])
    affected_order=np.zeros(len(b),bool);affected_order[j[inversions]]=True;affected_order[j[moved]]=True
    firstdiff,rd,ld,changes=divergence(n,m,order0,order1,k,t)
    paths,strict,mixed,sinks,dag=causal_paths(geo,n,m,b,y,direct,dj)
    for row in paths:row.update(ident)
    reordered=other&affected_order
    reordered[direct_jobs]=False
    # Record earliest post-edit legal/ready differences independently of optional waits.
    tail=np.array(snap['tail']);cnt=np.array(snap['count'])
    tail0=tail.copy();tail1=tail.copy();cnt0=cnt.copy();cnt1=cnt.copy()
    tail0[qb]=n[ib,6];tail1[qc]=m[ic,6];cnt0[qb]+=1;cnt1[qc]+=1
    assert np.all(cnt0<=2) and np.all(cnt1<=2)
    ready=np.array([first[u0]+v for u0,v in snap['ready']],int)
    assert ib in ready and ic in ready
    waiters=ready[j[ready]!=i];r0=set(ready)-{ib};r1=set(ready)-{ic}
    baseline_q=set(np.flatnonzero(cnt0<2));edited_q=set(np.flatnonzero(cnt1<2))
    xor=len(r0)*len(baseline_q)+len(r1)*len(edited_q)-2*len(r0&r1)*len(baseline_q&edited_q)
    resource=dict(**ident,source=source,target=i,step=k,t=t,base=h['base'],alternative=h['alternative'],
       q0=qb,q1=qc,prior_tail0=tail[qb],prior_tail1=tail[qc],start0=n[ib,5],start1=m[ic,5],end0=n[ib,6],end1=m[ic,6],
       post_q0_tail0=tail0[qb],post_q0_tail1=tail1[qb],post_q1_tail0=tail0[qc],post_q1_tail1=tail1[qc],
       q0_count0=cnt0[qb],q0_count1=cnt1[qb],q1_count0=cnt0[qc],q1_count1=cnt1[qc],
       tail_changes=count(abs(tail0-tail1)>eps),count_changes=count(cnt0!=cnt1),core_legal_xor=len(baseline_q^edited_q),
       ready_xor=len(r0^r1),pair_xor=xor,other_ready=len(waiters),other_ready_jobs=len(set(j[waiters])),
       waiting_core_changed=count(n[waiters,2]!=m[waiters,2]),ready_dqueue=dw[waiters].sum(),ready_ddispatch=d[waiters,3].sum(),
       direct_nodes=count(direct),direct_ready=count(direct[waiters]),later_blocks=count(later),direct=int(direct.any()),
       direct_dqueue=dw[direct].sum(),other_dqueue=dw[on].sum(),other_dready_wait=dready[on].sum(),
       other_dinput=dinput[on].sum(),other_dcompute=dproc[on].sum(),other_dreturn=(delta[:,2]-d[sink,6])[other].sum(),
       **firstdiff,first_ready_xor=rd,first_core_xor=ld,changed_suffix=changes,changed=int(changes>0),
       moved=count(moved),matched=count(both),reassign_share=ratio(count(moved),count(both)),inversions=len(inversions),
       prefix_nodes=k,prefix_delta=0,after_order_change=count(affected_order&other))
    dd=horizons(alt,t,k)-horizons(base,t,k);check(dd[-1,-1],-gain)
    timeline={f'{v}_{h0}':d0 for h0,vec in zip(['100ms','500ms','1s','2s','end'],dd) for v,d0 in zip(['T','E','U','dJ'],vec)}
    penalties=np.abs(parts[other,2]).sum();abs_comp=np.abs(parts[other]).sum()
    job_delta=math.fsum(dj[other]);only_source=dj[source] if source!=i else 0.
    arr_abs=absj[other&arrived].sum();fut_abs=absj[other&~arrived].sum()
    def mass_of(ix):return absj[list(ix)].sum() if len(ix) else 0.
    check(job_delta,only_source+math.fsum(dj[third]))
    strict_abs=mass_of(strict)
    chain=dict(**ident,step=k,t=t,base=h['base'],alternative=h['alternative'],source=source,target=i,jobs=len(b),gain=gain,
       mean_gain=small,deltaJ=-gain,target_dJ=dj[i],other_dJ=job_delta,displaced=int(source!=i),source_only_dJ=only_source,third_dJ=math.fsum(dj[third]),
       arrived_dJ=math.fsum(dj[other&arrived]),future_dJ=math.fsum(dj[other&~arrived]),abs_other=mass,abs_arrived=arr_abs,
       abs_future=fut_abs,abs_third=absj[third].sum(),abs_source_only=abs(only_source),
       abs_reordered=absj[reordered].sum(),abs_order_only_arrived=absj[reordered&arrived].sum(),abs_direct=mass_of(direct_jobs),abs_strict=strict_abs,
       abs_component=abs_comp,abs_penalty=penalties,net_time=parts[other,0].sum(),net_energy=parts[other,1].sum(),
       net_penalty=parts[other,2].sum(),other_affected=count(other&(absj>eps)),enter=count(other&(b[:,9]==0)&(y[:,9]>0)),
       exit=count(other&(b[:,9]>0)&(y[:,9]==0)),direct=resource['direct'],path=dag['path'],strict=dag['strict'],
       strict_harm=int(any(dj[z]>eps for z in strict)),strict_help=int(any(dj[z]<-eps for z in strict)),
       first_step=firstdiff['first_step'],first_action_step=firstdiff['first_action_step'],suffix_change=resource['changed'],
       max_job_error=per,total_error=total,physics_error=max(er,validation),**timeline)
    return resource,dict(**ident,**dag),strata,chain,paths
def work(u,w):
    t=time.perf_counter();cpu=time.process_time()
    root=w/'records'/u
    packet=load(w/'inputs'/(u+'.json'))['branches']
    base=read_mats(root,'BASE',meta=load(root/'BASE.json')['blocks']);geo=geometry(base);validation=validate(base,geo)
    with gzip.open(E/'data/snapshots'/(u+'.jsonl.gz'),'rb') as f:
        pts=[json.loads(x) for x in f]
    points={v['step']:v for v in pts}
    buf=[[] for _ in FILES]
    for z in packet:
        bid=z['m']['bid'];mats=read_mats(root,bid,base,load(root/(bid+'.json'))['blocks'])
        try:
            result=measurements(z,points[int(z['m']['step'])],base,mats,geo,validation)
        except Exception as e:
            print('ACCOUNTING ERROR',u,bid,repr(e),flush=True);raise
        for acc,data in zip(buf,result,strict=True):acc.extend(data if isinstance(data,list) else [data])
    for f,d in zip(FILES,buf):
        if d:table(w/'metrics'/(u+'_'+f+'.csv'),d)
    return dict(uid=u,phase='accounting',branches=len(packet),elapsed_s=time.perf_counter()-t,cpu_s=time.process_time()-cpu,peak_MiB=peak(),bytes_to_date=0)
FILES=['A1_resource','A2_dag','A3_deadline','A4_chain','blocker_paths']
def main():
    assert len(rows(o/'replay_audit.csv'))==2758
    (w/'metrics').mkdir(exist_ok=True)
    with ProcessPoolExecutor(8) as pool:
        for f in as_completed([pool.submit(work,u,w) for u in list(U)[::-1]]):
            z=f.result();log(z);dump(w/'logs'/('accounting_'+z['uid']+'.json'),z)
    for name in FILES:
        data=[]
        for u in U:
            f=w/'metrics'/(u+'_'+name+'.csv')
            if f.exists():data.extend(rows(f))
        table(o/(name+'.csv'),data)
        log('PASS',name,len(data))
if __name__=='__main__':
    w,o=setup_args()
    main()
