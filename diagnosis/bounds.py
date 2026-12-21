"""Independent SI replay and examination of the implemented LP only, for release=0."""
import types,itertools
from unittest.mock import patch
import scipy.optimize
from common import *

def independent(d):
    # Reconstruct physical arrays from raw inputs and paper table III, not Env's arrays.
    tier=d.dvtype
    f=np.choose(tier,[2e9,2.5e9,4e9])
    power=np.choose(tier,[.01,1.,1.])
    k=np.choose(tier,[2e-27,2e-27,2.5e-27])
    dist2=((d.xy[:,None,:]-d.xy[None,:,:])**2).sum(2)
    seconds=8e6/(20e6*np.log2(1+power[:,None]*1e8/np.maximum(1,dist2)))
    np.fill_diagonal(seconds,0.)
    m=d.owner
    ok=(np.arange(len(tier))==m[:,None])|((tier>0)&d.oa[:,None]&(dist2[m]<=np.choose(tier,[0.,500.**2,2000.**2])))
    proc=d.cycles[:,tier]/f
    joules=d.cycles[:,tier]*k*f**2
    up=d.prog[:,None]*seconds[m]
    back=d.out[:,None]*seconds.T[m]*d.exit[:,None]
    assert np.all(d.release==0) and np.array_equal(ok[:,d.dev],d.valid)
    err=max(abs(a[:,d.dev]-b).max() for a,b in ((up,d.up),(back,d.down),(proc,d.exe),(joules,d.ee),(seconds,d.hop)))
    assert err<1e-9
    return (proc,joules,up,back,power,seconds,ok,err)

def replay(d,p,row):
    proc,joules,up,back,power,seconds,ok,_=p
    assert row['input_sha']==d.digest
    ft=np.zeros(d.n);server=np.full(d.n,-1);free=np.zeros(d.q);ec=et=0.
    for i,q in row['actions']:
        j=d.dev[q]
        assert ok[i,j] and server[i]<0
        pred=np.where(d.g[:,i])[0]
        assert np.all(server[pred]>=0)
        hops=d.out[pred]*seconds[server[pred],j]
        begin=max(free[q],ft[pred].max(initial=0.)+up[i,j],(ft[pred]+hops).max(initial=0.))
        ft[i]=free[q]=begin+proc[i,j];server[i]=j
        ec+=joules[i,j]
        et+=.01*up[i,j]+power[j]*back[i,j]+np.dot(hops,power[server[pred]])
    assert min(server)>=0
    job=np.array([max(ft[i]+back[i,server[i]] for i in np.where(d.exit&(d.owner==a))[0]) for a in range(d.m)])
    cost=.99*sum(job)+.01*(ec+et)
    err=max(abs(ec-row['cpu_J']),abs(et-row['tx_J']),abs(job.sum()-row['delay']),abs(cost-row['cost']))
    assert err<1e-8
    ii,jj=np.nonzero(ok)
    return np.r_[(server[ii]==jj).astype(float),ft,job],err

def lp(d):
    from source.baselines import relaxation
    # Use an isolated function namespace to bind the number of tasks for miniature cases.
    solve=types.FunctionType(relaxation.__code__,dict(relaxation.__globals__,N=d.n//d.m))
    original=scipy.optimize.linprog
    capture={}
    def inspect(c,**kw):
        sol=original(c,**kw)
        capture.update(c=c,sol=sol,**kw)
        return sol
    with patch.object(scipy.optimize,'linprog',inspect):
        value=solve(d)[1]
    U=capture['A_ub'].tocsr();E=capture['A_eq'].tocsr()
    b=np.array(capture['b_ub']);f=capture['b_eq'];c=capture['c'];res=capture['sol']
    u=np.minimum(0,res.ineqlin.marginals);e=res.eqlin.marginals
    dual=u@b+e@f
    deficit=np.maximum(0,U.T@u+E.T@e-c)
    def violation(x):
        return max(0.,(U@x-b).max(),abs(E@x-f).max(),-min(x))
    assert violation(res.x)<1e-7 and abs(value-dual)<1e-6 and deficit.max()<1e-6
    def embed(x,cost):
        assert violation(x)<1e-7 and c@x<=cost+1e-7
        return violation(x)
    return value,dual,deficit,violation(res.x),embed

def full():
    methods=['HGAT-PPO','LPGO','ALE','ROE','HGCN-PPO','HGAT-A2C','HGCN-A2C','VTSPO','ODCO']
    data={m:tests(m) for m in methods}
    records=[]
    for k in range(30):
        d=Instance('test',k)
        a=independent(d)
        value,dual,deficit,err,embed=lp(d)
        old=data['LPGO'][k]
        assert abs(value-old['lp_bound'])<1e-7
        # Any improving integral schedule has all times <= feasible incumbent / 0.99, and every x <= 1.
        safe=dual-max(1.,old['cost']/.99)*deficit.sum()
        errors=[];viol=[]
        for m in methods:
            x,delta=replay(d,a,data[m][k])
            errors.append(delta);viol.append(embed(x,data[m][k]['cost']))
        assert safe<=value+1e-6 and value<=old['cost']+1e-7
        records.append(dict(instance=k,input_sha=d.digest,lp=value,dual=dual,corrected_dual=safe,
            lp_primal_error=err,dual_deficit=deficit.max(),embed_error=max(viol),input_error=a[-1],
            physical_error=max(errors),lp_log_error=abs(value-old['lp_bound']),lpgo=old['cost'],hgat=data['HGAT-PPO'][k]['cost']))
    table('lp',records)
    return dict(instances=len(records),schedules=len(methods)*len(records),
        lp_mean=np.mean([r['lp'] for r in records]),lp_min=min(r['lp'] for r in records),lp_max=max(r['lp'] for r in records),
        corrected_min=min(r['corrected_dual'] for r in records),
        **{k:max(r[k] for r in records) for k in ('input_error','physical_error','embed_error','lp_primal_error','dual_deficit','lp_log_error')})

def mini(k,edges,n):
    d=Instance('val',k,(1,1))
    d.n=n
    d.xy[:]=[[100.,50.],[150.,100.],[0.,0.]]
    from source.model import rates
    d.rate=rates(d.xy,d.power)
    for key in ('prog','out','cycles','oa','owner'):
        setattr(d,key,getattr(d,key)[:n].copy())
    d.oa[:]=True
    if k==2:d.oa[1]=False
    d.g=np.zeros((n,n),bool)
    for a,b in edges:d.g[a,b]=True
    d.pred=[np.where(v)[0].tolist() for v in d.g.T]
    d.succ=[np.where(v)[0].tolist() for v in d.g]
    d.exit=~d.g.any(1)
    d.prepare()
    proc,joules,up,back,power,seconds,ok,_=independent(d)
    value,dual,deficit,err,embed=lp(d)
    assignments=np.array(list(itertools.product(*[np.where(ok[i,d.dev])[0] for i in range(n)])))
    servers=d.dev[assignments]
    idx=np.arange(len(servers));best=np.inf;count=0;orders=0;witness=None
    for order in itertools.permutations(range(n)):
        if any(order.index(a)>order.index(b) for a,b in edges):continue
        orders+=1
        count+=len(servers)
        free=np.zeros((len(idx),d.q));ft=np.zeros_like(servers,float);en=np.zeros(len(idx))
        for i in order:
            core=assignments[:,i];j=servers[:,i]
            r=np.zeros(len(idx));arr=r.copy()
            for a,b in edges:
                if b!=i:continue
                h=d.out[a]*seconds[servers[:,a],j]
                en+=h*power[servers[:,a]]
                r=np.maximum(r,ft[:,a]);arr=np.maximum(arr,ft[:,a]+h)
            begin=np.maximum(np.maximum(free[idx,core],arr),r+up[i,j])
            free[idx,core]=ft[:,i]=begin+proc[i,j]
            en+=joules[i,j]+.01*up[i,j]+power[j]*back[i,j]
        job=np.max((ft+back[np.arange(n),servers])[:,d.exit],axis=1)
        costs=.99*job+.01*en
        z=costs.argmin()
        if costs[z]<best:
            best=costs[z];ii,jj=np.nonzero(ok)
            x=np.r_[(servers[z,ii]==jj).astype(float),ft[z],job[z]]
            embed(x,best)
            witness=dict(order=list(order),cores=assignments[z].tolist(),ft=ft[z].tolist(),delay=job[z],energy=en[z])
    assert value<=best+1e-8
    return dict(case=k,edges=edges,n=n,orders=orders,enumerated=count,lp=value,exact=best,gap=best-value,witness=witness)
def main():
    cases=[mini(0,[(0,1),(1,2)],3),mini(1,[(0,1),(0,2),(1,3),(2,3)],4),mini(2,[(0,3),(1,3),(2,3)],4),
           mini(3,[],4)]
    save('miniatures',dict(cases=cases))
    return dict(full=full(),cases=[{k:r[k] for k in ['case','n','enumerated','lp','exact']} for r in cases])
if __name__=='__main__':run('bounds',main)
