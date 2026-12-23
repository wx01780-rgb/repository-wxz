"""Deterministic, hand-computable feature checks. These fixtures do not invoke the simulator."""
from setup_e0 import *
from online import *
from ledger import keyset
from copy import deepcopy

def example(work,preds=None,n=2):
    hw=dict(dev=[0]*n,tier=[0,1],links={'01':[1.,1.]},speed=[1.,1.],power=[1.,1.],tx=[1.,1.])
    j=dict(at=0.,src=0,D=10.,p=1.,kind=1,nodes=[
        dict(c=c,out=0.,upload=0.,pred=ps) for c,ps in zip(work,preds or [[]]*len(work),strict=True)])
    ready=[(0,i) for i,v in enumerate(j['nodes']) if not v['pred']]
    return dict(hw=hw,t=0.,count=[0]*n,tail=[0.]*n,jobs={0:j},ready=ready,since=dict.fromkeys(ready,0.),
        ass={0:{}},completed={0:set()},reserved={0:{}})
A=(0,0,0)
def rivals():
    x=example([2.]);x['jobs'][1]=deepcopy(x['jobs'][0]);x['ready'].append((1,0));x['ass'][1]={}
    x['hw']['links']['01']=[0.,1.]
    return x
def rival_check(x):
    g,p=resource(x,A)
    return [g,len(p)]+([p[0][k] for k in ('eligible','overlap','weight','other_left_s','other_right_s')] if p else [])
def reject(fn):
    try:fn()
    except (AssertionError,ValueError,ZeroDivisionError):return True
    return False
def run(out):
    tests=[]
    def check(which,case,expect,fn):
        try:
            obs=fn()
            ok=len(obs)==len(expect) and all(a==b if a is None or b is None or isinstance(a,str) else math.isclose(a,b,rel_tol=0,abs_tol=CFG['tolerance']['feature_abs']) for a,b in zip(obs,expect))
        except Exception as ex:obs=[repr(ex)];ok=False
        tests.append(dict(group=which,case=case,expect=json.dumps(expect),actual=json.dumps(obs),status='PASS' if ok else 'FAIL'))
    def h1(case,exp,fn):check('H1',case,exp,fn)
    def h2(case,exp,fn):check('H2',case,exp,fn)
    x=rivals();x['allowed']={(0,0):[0],(1,0):[1]}
    h1('两任务候选集合不相交',[0,1,0,0,1,None,None],lambda:rival_check(x))
    for gap in (3.,2.,1.,0.):
        x=rivals();x['jobs'][1].update(src=1);x['jobs'][1]['nodes'][0]['upload']=gap
        hit=int(gap<2.)
        h1('同核区间 [0,2) 与 [%g,%g)'%(gap,gap+2),[hit,1,1,hit,1,gap,gap+2],lambda:rival_check(x))
    x=rivals();x['count'][0]=2
    h1('满核剔除且拒绝强制派发',[False,True],lambda:[A in keyset(x['ready'],x['count']),reject(lambda:resource(x,A))])
    x=rivals();x['ready']=[]
    h1('空 ready 无派发动作',[0,True],lambda:[len(keyset(x['ready'],x['count'])),reject(lambda:resource(x,A))])
    x=example([1.,1.])
    h1('同业务有两个 ready 也排除自身',[0,0],lambda:rival_check(x))
    x=rivals();x['jobs'][1]['nodes']*=2;x['ready'].append((1,1));x['tail'][0]=4.;x['count'][0]=1
    h1('单位权重逐任务加总并尊重尾部',[2,2,1,1,1,4.,6.],lambda:rival_check(x))
    x=rivals();x['jobs'][0]['nodes'][0]['c']=float('inf')
    h1('无穷工作量拒绝',[True],lambda:[reject(lambda:resource(x,A))])
    def values(x,act=A):
        r,eta,sl=project(x,act);v=r[act[1]]
        return [v['cp_work'],v['cp_fast_s'],v['R_hat_s'],eta,sl]
    x=example([6.]);x['hw']['speed']=[2.,2.]
    h2('单节点非单位速度，工作量与秒分离',[6,3,3,3,7],lambda:values(x))
    x=example([2.,3.,4.],[[],[(0,1)],[(1,1)]])
    h2('线性链反向递推',[9,9,9,9,1],lambda:values(x))
    def fork(w):return example([1.,5.,w,1.],[[],[(0,1)],[(0,1)],[(1,2),(2,2)]])
    h2('双分支汇合取最大值',[7,7,7,7,3],lambda:values(fork(2.)))
    h2('短支延长两秒被吸收',[7,7,8],lambda:[values(fork(w))[3] for w in [2.,4.,6.]])
    h2('长支延长两秒向后传播',[9],lambda:[values(example([1,7,2,1],[[],[(0,1)],[(0,1)],[(1,2),(2,2)]]))[3]])
    x=example([1.,1.],[[],[(0,2.)]])
    x['hw'].update(dev=[0,1],speed=[.1,1.])
    x['jobs'][0]['nodes'][1]['out']=1.
    h2('跨设备依赖及终端回传',[2,2,14,16,-6],lambda:values(x))
    x=example([2.]);x['hw']['dev']=[0,1];x['jobs'][0]['nodes'][0].update(upload=3.,out=1.)
    h2('入口上传四秒和回传两秒',[2,2,2,8,2],lambda:values(x,(0,0,1)))
    x=example([1.,1.,2.],[[],[],[(0,2.),(1,4.)]])
    x.update(ready=[(0,2)],completed={0:{0,1}},ass={0:{0:1,1:1}})
    x['hw']['dev']=[0,1]
    h2('已完成子图归零，多输入取最大五秒',[0,0,0,5,7],lambda:[project(x,(0,2,0))[0][0][f] for f in ('cp_work','cp_fast_s','R_hat_s')]+[demand(x,(0,2),0)[2],values(x,(0,2,0))[3]])
    x.update(ready=[(0,1)],completed={0:{0}},ass={0:{0:0}})
    h2('汇合前驱未齐不可派发',[True,1],lambda:[reject(lambda:project(x,(0,2,0))),project(x,(0,1,0))[0][2]['unfinished']])
    x=example([3.,1.,2.],[[],[],[(0,0.),(1,0.)]])
    x.update(ready=[(0,1)],ass={0:{0:1}},reserved={0:{0:4.}},count=[0,1],tail=[0.,4.],t=2.)
    h2('已预约父节点限制汇合释放',[2,4,4,4],lambda:[project(x,(0,1,0))[0][0]['p_hat_s'],project(x,(0,1,0))[0][2]['release_hat_s'],*values(x,(0,1,0))[3:]])
    x=example([1.]);x['tail'][0]=12.
    h2('尾部排队使估计裕量为负',[1,1,1,13,-3],lambda:values(x))
    x=example([2.]);x['jobs'][0].update(actual_finish=-1,final_cost=1e20)
    h2('伪造事后结果不影响估计',[2,2,2,2,8],lambda:values(x))
    x['jobs'][0]['nodes'][0]['c']=float('nan')
    h2('NaN 拒绝',[True],lambda:[reject(lambda:vector(x,A))])
    table(out/'units.csv',tests)
    for row in tests:print(*row.values())
    assert all(z['status']=='PASS' for z in tests)
if __name__=='__main__':run(Path(sys.argv[1]))
