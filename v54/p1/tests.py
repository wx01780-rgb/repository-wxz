"""Synthetic unit fixtures and a strict visible-state check. No full simulation."""
from common import *
import ast,copy
from types import SimpleNamespace,MethodType
def probe(s,known,cfg,a):
    from policy import choose
    visible={i for i,_ in s.ready}
    jobs={i:s.jobs[i] for i in visible}
    assert all(i in s.active and j['at']<=s.t for i,j in jobs.items())
    def shadow(extra):
        y=SimpleNamespace(t=s.t,jobs=jobs,ready=s.ready,tail=s.tail,count=s.count,**extra)
        y.choose=MethodType(type(s).choose,y)
        return choose(y,cfg,known)
    assert shadow({})==a
    bad={k:-9876543 for k in ('events','done','future','next_arrival','tasks','links','clock','energy','inc','J','reward','feedback','future_wait','results','suffix')}
    assert shadow(bad)==a
    return 1
def access(o):
    rows0=[]
    for p in (V/'policy.py',):
        tree=ast.parse(p.read_text('utf8'))
        for node in tree.body:
            if isinstance(node,ast.ImportFrom):assert node.module=='engine' and {v.name for v in node.names}=={'DEV','SPEED','delay'}
            if not isinstance(node,ast.FunctionDef):continue
            attrs={x.attr for x in ast.walk(node) if isinstance(x,ast.Attribute)}
            assert attrs<=set('jobs ready t tail count choose get copy append setdefault'.split()),attrs
            keys={x.slice.value for x in ast.walk(node) if isinstance(x,ast.Subscript) and isinstance(x.slice,ast.Constant) and isinstance(x.slice.value,str)}
            assert keys<=set('src nodes pred upload c out at D'.split()),keys
            rows0.append(dict(file=p.name,function=node.name,attributes=' '.join(sorted(attrs)),keys=' '.join(sorted(keys)),result='PASS'))
    table(o/'access_audit.csv',rows0)
def run():
    w,o=args();frozen(w,o);r=boot(w)
    from policy import choose,projection,paths,core,ds,remember,FAST,DEV,SPEED,delay
    access(o);tests=[]
    def ok(name,condition,detail):
        assert condition,name
        tests.append(dict(test=name,detail=str(detail),result='PASS'))
    def node(work,parents=(),size=0.):return dict(c=work,pred=[(j,0.) for j in parents],out=size,upload=0.)
    def job(nodes):return dict(at=0.,src=0,kind=1,D=10.,p=2.,nodes=nodes)
    def env(js):return r.Environment(js)
    js=job([node(.5),node(.25,[0]),node(.75,[0]),node(.125,[1,2],.1)])
    t=[0.]*34
    rh,q,ends=projection(js,0,0.,t,{})
    ok('fork_join',ends==[.51,.76,1.26,1.385] and q==[22,22,23,22] and t==[0.]*34,(q,ends))
    ok('sink_return',check(rh,ends[-1]+delay(8,0,.1))<=1e-12,rh)
    ok('longest_optimistic_path',paths(js['nodes'])==[1.375,.375,.875,.125] and FAST==1.,paths(js['nodes']))
    chain=job([node(.25),node(.125,[0]),node(.5,[1])])
    known={};remember(known,(0,0,0),.9);remember(known,(0,1,22),1.4)
    u=projection(chain,0,1.,[1.4 if k==22 else 0. for k in range(34)],known)
    ok('completed_and_reserved',u[1]==[0,22,22] and u[2]==[.9,1.4,1.9],u)
    ok('remaining_seconds',check(u[0],.91)<1e-12,u[0])
    a=env([job([node(.5)]),job([node(.5)])])
    ok('stable_ties',choose(a,C['G1'],{})==(0,0,22) and choose(a,C['G0'],{})==(0,0,22),'job then node then core')
    a.count=[2]*34
    ok('full_wait',all(choose(a,c,{}) is None for c in C.values()),'all full')
    a.count[0]=1;a.tail=[.01]*34
    ok('virtual_full_actual_mask',projection(a.jobs[0],0,0.,a.tail,{})[1]==[22] and all(choose(a,c,{})==(0,0,0) for c in C.values()),'virtual 22, actual 0')
    s=env([job([node(.125),node(.5),node(.25,[0,1])])])
    ok('within_job_priority',ds(s,{})==(0,1) and s.choose('EDF')[:2]==(0,0),'longer path')
    z=env([job([node(.125),node(.125),node(.25,[0,1])])])
    ok('node_tie',ds(z,{})==(0,0),'smaller node')
    z=env([job([node(.02)]),job([node(.5)])])
    ok('slack_sign',ds(z,{})==(1,0) and z.choose('EDF')[0]==0,'same deadline, larger remaining first')
    z=env([dict(job([node(.125)]),at=2.)])
    ok('empty_ready',all(choose(z,c,{}) is None for c in C.values()),'future arrival hidden')
    j=job([node(.5,size=1.)]);j['nodes'][0]['upload']=.4
    z=env([j])
    ok('input_and_back',check(projection(j,0,0.,z.tail,{})[0],delay(0,8,.4)+.5+delay(8,0,1.))<1e-12,'seconds')
    z.count=[2]*34;z.count[0]=z.count[1]=0
    z.ready[0,0]=(None,[0.]*11,[.5]*11,[0.]*11)
    # A controlled two-device fixture: lower completion vs lower reservation span.
    z.count[1]=2;z.count[2]=0;z.tail[2]=.32
    z.ready[0,0]=(None,[0.]*11,[.5,.2]+[.5]*9,[0.]*11)
    ok('CA_span_sign',core(z,(0,0),None)==0 and core(z,(0,0),.25)==2,'0.5 vs 0.52; CA 0.625 vs 0.57')
    ok('lambda_zero',choose(z,('EDF','CA',0.),{})==z.choose('EDF'),str(z.choose('EDF')))
    z.ready[0,0]=(None,[0.]*11,[.5,.2]+[.5]*9,[.2]+[0.]*10)
    ok('EFT_return',core(z,(0,0),None)==2,'sink return included')
    for name,c in C.items():
        ok('poison_'+name,probe(s,{},c,choose(s,c,{})),name)
    table(o/'unit_tests.csv',tests);log('PASS',len(tests),'unit checks, no full trajectories')
if __name__=='__main__':run()
