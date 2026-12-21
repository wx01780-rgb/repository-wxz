from engine import *
from workload import *
from files import table
from state import observe

def task(c=.02,up=.1,out=.01,parents=None):
    return dict(name='P',c=c,upload=up,out=out,pred=parents or [])
def job(i=0,at=0.,D=.1,nodes=None):
    return dict(src=i,at=at,D=D,kind=1,p=2.,tp='fixture',b=0,nodes=nodes or [task()])
def bad(fn):
    try:fn()
    except ValueError:return 1
    return 0
def tests(out):
    rows=[]
    def check(k,ref,y,unit=''):
        err=abs(float(y)-ref)
        rows.append(dict(test=k,expected=ref,measured=float(y),unit=unit,error=err,passed=int(err<=1e-8)))
    for tp,bs in [('T1',(2,4)),('T2P',(2,4)),('T2S',(0,)),('T3',(3,5))]:
        for b in bs:
            labels,p=structure(tp,b)
            exp={'T1':(b+4,b+3),'T2P':(b+4,2*b+2),'T2S':(3,2),'T3':(b+3,2*b+1)}[tp]
            check(tp+' nodes '+str(b),exp[0],len(labels))
            check(tp+' edges '+str(b),exp[1],sum(map(len,p)))
            check(tp+' branches '+str(b),b,0 if tp=='T2S' else max(map(len,p)))
    check('capacity compute',20.5,CAP)
    check('same device',0,delay(1,1,.3),'s')
    check('end to other end',.015,delay(0,1,.1),'s')
    check('end to cloud',.04,delay(0,10,.1),'s')
    check('edge to edge',.004,delay(8,9,.1),'s')
    check('edge to cloud',.022,delay(5,10,.1),'s')
    s=Environment([job()])
    check('no voluntary initial wait',1,bad(lambda:s.step(WAIT)))
    check('invalid core',1,bad(lambda:s.step((0,0,34))))
    check('invalid job',1,bad(lambda:s.step((3,0,22))))
    s.step((0,0,22))
    check('repeat allocation rejected',1,bad(lambda:s.step((0,0,22))))
    check('upload',.015,s.links[0][-2],'s');check('tx in',.015,s.links[0][-1],'J')
    check('execute',.02,s.tasks[0][6]-s.tasks[0][5],'s');check('cpu',.2,s.tasks[0][8],'J')
    check('feedback',.0105,s.links[1][-2]-s.links[1][-3],'s');check('tx out',.021,s.links[1][-1],'J')
    s.step(WAIT);check('no early termination',0,s.terminal)
    s.step(WAIT);r=s.results()[0]
    check('round trip',.0455,r['T'],'s');check('total',.236,r['E'],'J')
    check('cost',.1382,r['J']);check('reward',-.1382,math.fsum(s.inc))
    check('drain',1,s.terminal and not s.events and not any(s.count))
    check('end rejects wait',1,bad(lambda:s.step(WAIT)))
    same=Environment([job(4)]);same.step((0,0,8));same.step(WAIT)
    check('changed source local',.08,same.t,'s');check('local energy',.24,same.energy[0],'J')
    j=job(nodes=[task(out=.1),task(out=.2),task(parents=[[0,.1],[1,.2]],up=0)])
    s=Environment([j])
    check('dependency',1,bad(lambda:s.step((0,2,22))))
    s.step((0,0,0));s.step((0,1,1));s.step(WAIT)
    check('simultaneous completion',2,len(s.completed));s.step((0,2,22))
    check('parallel max',.020,s.tasks[-1][4]-.08,'s')
    check('parallel energy',.035,sum(x[-1] for x in s.links if x[1]==2),'J')
    s=Environment([job(),job(nodes=[task(.001,0.,.01)]),job()])
    s.step((0,0,22));s.step((1,0,22))
    check('in flight capacity',2,s.count[22]);check('third rejected',1,bad(lambda:s.step((2,0,22))))
    check('nonpreemptive FIFO',.035,s.tasks[1][5],'s')
    check('reservation extra',.025,s.tasks[1][7],'s')
    check('voluntary wait',1,s.can_wait());s.step(WAIT)
    check('next event',.035,s.t,'s');check('release one slot',1,s.count[22])
    s=Environment([job(D=.04),job(at=.08)])
    s.step((0,0,0));s.step(WAIT)
    check('same time arrival finish feedback',1,0 in s.done and (1,0) in s.ready and not any(s.count))
    s.step((1,0,0));s.step(WAIT);check('late ratio',1,s.results()[0]['U'])
    check('late reward',-1.216,math.fsum(s.inc))
    s=Environment([job(D=.08)]);s.step((0,0,0));s.wait();check('exact deadline',0,s.results()[0]['late'])
    s=Environment([job(at=.2)])
    check('empty advance',1,s.can_wait());s.wait();check('arrival jump',.2,s.t,'s')
    for rule in ['EDF','EFT']:
        s=Environment([job(),job()])
        check(rule+' tie job and core',1,s.choose(rule)==(0,0,22))
    a=Environment([job(),job(at=.03)]);b=Environment([job(),job(4,at=.09)])
    for step in range(2):
        x=observe(a);y=observe(b)
        check('no future leak '+str(step),1,all(np.array_equal(l,r) for l,r in zip(x['inputs'],y['inputs'])) and x['wait']==y['wait'] and x['keys']==y['keys'])
        if step==0:
            p=x['inputs'][5][22]
            check('one hot length',17,len(p));check('kind',1,tuple(p[9:12])==(1,0,0))
            check('time normalization',.1,p[0]);check('energy normalization',.2,p[1])
            check('missing sentinel',-1,x['inputs'][0][0,11])
            for e in (a,b):e.step((0,0,22))
    table(out/'checks.csv',rows)
    passed=sum(x['passed'] for x in rows)
    print('hand checks',passed,len(rows),flush=True)
    assert passed==len(rows),[r for r in rows if not r['passed']]
    return passed
