from io40 import *
from agent import *
from audit import replay
from environment.resource_model import Job,Task,Core,Edge

def manual():
    c=scenario();c['capacity']=2
    cores=(Core(0,0,0,1.,2.),Core(1,5,1,2.,7.))
    def job(a,t,D,vol,work):
        tasks=tuple(Task(a+str(i),a,w,1.,(0,) if i==0 else (0,1)) for i,w in enumerate(work))
        edges=tuple(Edge(a+str(i),a+str(i+1),v) for i,v in enumerate(vol))
        return Job(a,'T4',t,t+D,1.5,tasks,edges)
    d=Plant((job('A',0.,3.,[2.,.5],[2.,2.,.5]),job('B',.5,4.,[1.,.8],[1.,1.,1.])),cores,c)
    s=Online(d)
    for action in [(3,0),(0,1),(1,0)]:
        try:s.step(*action)
        except ValueError:continue
        raise AssertionError('mask')
    R=0
    for i,q,t,start,end in [(0,0,0,0,2),(3,0,.5,2,3),(1,1,2,2.11,3.11),(4,1,3,3.11,3.61),
                             (2,0,3.11,3.145,3.645),(5,1,3.61,3.61,4.11)]:
        assert abs(s.now-t)<1e-8
        R+=s.step(i,q)
        assert np.allclose(s.rows[-1][3:5],[start,end])
    jobs=s.result()
    assert np.allclose([r['E'] for r in jobs],[12.18,9.085])
    assert abs(R+.7635625)<1e-8 and abs(s.now-4.1225)<1e-8
    rec=dict(input_sha=d.digest,actions=s.rows,jobs=jobs,J=-R/2,reward=R,end=s.now)
    rec['error']=replay(d,rec)
    return rec
def verify(out,meta):
    m=manual();save(out/'manual.json',m)
    d=make('S0',610000)
    assert (d.m,d.q)==(5,34)
    assert all(np.bincount(d.tier)==[10,20,4])
    a=Online(d)
    first=d.jobs[0]
    assert d.jobs[1].release>first.release
    b=Online(Plant((first,),d.cores,d.cfg))
    # Compare all common states before the first unobserved release.
    seen=0;net=Policy('FROZEN')
    while not b.terminal and a.now<d.jobs[1].release:
        z=a.observe();z2=b.observe()
        assert all(np.array_equal(x,y) for x,y in zip(z,z2))
        ix=sample(net,z,False)[0]
        move=[int(z[j][ix]) for j in [-2,-1]]
        a.step(*move);b.step(*move);seen+=1
    assert seen>=1
    d=make('S0',610001);s=Online(d);count=0;positive=0
    while not s.terminal:
        z=s.observe()
        u,v=z[-2:]
        assert np.array_equal(np.argwhere(s.can),np.column_stack([u,v]))
        assert z[0].shape[1]==22 and z[1].shape[1]==9 and z[5].shape[1]==19
        assert np.allclose(z[5][:,8],s.planned(u,v)[2])
        positive+=int((z[5][:,8]>1e-6).sum())
        assert all(d.rel[k]<=s.now for k in u)
        s.step(int(u[0]),int(v[0]));count+=1
    assert positive>0 and count==d.n
    frozen=Policy('FROZEN');warm=Policy('ADAPT')
    z=Online(d).observe()
    with torch.no_grad():
        l,f=frozen(frozen.batch([z]))
        l2,f2=warm(warm.batch([z]))
        assert torch.allclose(l,l2,atol=1e-6) and torch.equal(f,f2)
    for name in P['scenarios']:
        d=make(name,610002)
        assert d.digest==make(name,610002).digest
        for method in ['EDF','EFT']:
            r,_=play(d,method)
            replay(d,r)
            if name=='S6':assert r['busy_candidates']==r['queued']==0
    cold=Policy('COLD')
    traj,buf=play(make('S0',610003),'COLD',cold,True)
    st=update(cold,torch.optim.Adam(cold.parameters(),lr=P['lr']),buf)
    assert len(st)==4 and min(x['grad'] for x in st)>0
    return dict(manual=m['J'],observation_pairs=seen,legal_steps=count,positive_wait_candidates=positive,
                independent_rule_replays=14,zero_context_matches=True,ppo_test_updates=len(st),test_model_saved=False)
if __name__=='__main__':start('checks',verify)
