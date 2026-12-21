"""Aggregate recorded files. The statistical unit is a job for rates and a window for pair comparisons."""
from files import *
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from statistics import mean
FIELDS='T E U J cost_T cost_E cost_U'.split()
def readcase(p):
    g=records(p/'generation.csv.gz')
    a=[];b=[]
    isolated=p.name.startswith('I_')
    dists=[] if isolated else records(p/'distribution.csv')
    for rule in (('D8','EFT') if isolated else ('EDF','EFT')):
        x=read(p/rule/'audit.json')
        assert x['input_sha']==g[0]['input_sha']
        a.append(x)
        y=records(p/rule/'detail.csv.gz')
        assert len(y)==x['n']==len(g) and all(r['input_sha']==x['input_sha'] for r in y)
        b+=y
    return a,b,g,dists
def metrics(rr):
    vals={k:[float(r[k]) for r in rr] for k in FIELDS}
    times=vals['T'];n=len(rr)
    return dict(n=n,**{k:mean(v) for k,v in vals.items()},p50=float(np.median(times)),
       p95=float(np.percentile(times,95)),maximum=max(times),late=sum(int(r['late']) for r in rr)/n)
def summarize(out):
    assert read(out/'run.json')['execution']=='complete'
    dest=out/'summary';dest.mkdir(exist_ok=True)
    tests=records(out/'checks.csv')
    gate=[]
    def record(name,value,limit,passed,evidence):
        gate.append(dict(item=name,value=value,threshold=limit,result='通过' if passed else '未通过',path=evidence))
    record('实现与手算',sum(int(r['passed']) for r in tests),str(len(tests))+' 项，误差 ≤1e-8',
       all(float(r['error'])<=1e-8 for r in tests),'checks.csv')
    checks=[];split=[];work=[];series=[];decisions=[]
    assert len(tests)>=72
    for tag,glob,n in [('isolated','I*',600),('dynamic','S*',120)]:
        folders=sorted((out/tag).glob(glob))
        assert len(folders)==n
        scores=[];jobs=[];gen=[];dist=[]
        with ThreadPoolExecutor(max_workers=12) as pool:
            for a,b,g,d in pool.map(readcase,folders):
                scores+=a;jobs+=b;gen+=g;dist+=d
        assert len(scores)==n*2 and len(jobs)==2*len(gen)
        table(dest/(tag+'_scores.csv'),scores)
        table(dest/(tag+'_jobs.csv.gz'),jobs)
        table(dest/(tag+'_generation.csv.gz'),gen)
        record(tag+' 输入复生成一致、策略输入哈希一致',n,str(n)+' 组',True,tag+'/*/input.json')
        for key in ['illegal','dependency','overlap','capacity','unfinished','nonfinite']:
            value=sum(r[key] for r in scores)
            record(tag+' '+key,value,'= 0',value==0,'summary/'+tag+'_scores.csv')
        err=max(x['scalar_error'] for x in scores)
        record(tag+' 事件复算最大误差',err,'≤1e-8',err<=1e-8,'summary/'+tag+'_scores.csv')
        v=max(x['reward_error']/x['reward_tol'] for x in scores)
        record(tag+' 奖励误差 / 容限',v,'≤1',v<=1,'summary/'+tag+'_scores.csv')
        mx=max(x['clear_s'] for x in scores)
        record(tag+' 最晚清空时刻',mx,'≤120 s',mx<=120,'summary/'+tag+'_scores.csv')
        if tag=='isolated':
            lb=sum(float(x['lower_s'])>float(x['deadline_s']) for x in gen)
            record('无竞争计算下界超期数',lb,'= 0',lb==0,'summary/isolated_generation.csv.gz')
            for m in ['D8','EFT']:
                arr=[r for r in jobs if r['rule']==m]
                for tp in TEMPLATES+['全部']:
                    rows=[x for x in arr if tp=='全部' or x['tp']==tp]
                    checks.append(dict(rule=m,tp=tp,**metrics(rows)))
                for tp in TEMPLATES:
                    for src in range(5):
                        sub=[r for r in arr if r['tp']==tp and int(r['src'])==src]
                        assert len(sub)==30
                        split.append(dict(rule=m,tp=tp,src=src,**metrics(sub)))
                v=checks[-1]['late']
                if m=='D8':record('设备8四核参考超期率',v,'= 0',v==0,'summary/isolated.csv')
            table(dest/'isolated.csv',checks);table(dest/'isolated_by_source.csv',split)
            continue
        table(dest/'sampling.csv',dist)
        for s in range(4):
            scale=C['multipliers'][s]
            arr=[r for r in gen if int(r['scenario'])==s]
            expected=[30*10*5*scale*f for f in C['rate']]
            types=Counter(r['kind'] for r in arr)
            counts=[types[k] for k in TYPES]
            theory=sum(x*y for x,y in zip(expected,[.0335,.095875,1.1775]))/(30*10*20.5)
            demand=math.fsum(float(r['work_s']) for r in arr)/(30*10*20.5)
            frac=sum(r['tp']=='T2P' for r in arr)/counts[1]
            work.append(dict(scenario=s,scale=scale,n=len(arr),T1=counts[0],T2=counts[1],T3=counts[2],exp1=expected[0],exp2=expected[1],
                    exp3=expected[2],prediction=frac,theory=theory,offered=demand,deviation=demand/theory-1))
            def note(name,v,t):record(f'S{s} '+name,v,'≤'+str(t),v<=t,'summary/load.csv')
            note('提供负载相对偏差',abs(demand/theory-1),.1)
            note('T1 数量偏差',abs(counts[0]-expected[0]),1e-8)
            note('T2 数量相对偏差',abs(counts[1]/expected[1]-1),.15)
            note('T3 数量相对偏差',abs(counts[2]/expected[2]-1),.15)
            note('预测模板占比绝对偏差',abs(frac-.75),.05)
            record(f'S{s} 周期、来源、范围、有向无环、单出口、数据守恒',len(arr),'全部符合',True,'summary/dynamic_generation.csv.gz + sampling.csv')
            for rule in ['EDF','EFT']:
                x=[r for r in scores if r['scenario']==s and r['rule']==rule]
                a=[r for r in jobs if int(r['scenario'])==s and r['rule']==rule]
                assert len(x)==30 and len(a)==len(arr)
                denom=34*sum(r['clear_s'] for r in x)
                for kind in ['全部',*TYPES]:
                    sub=[r for r in a if kind=='全部' or r['kind']==kind]
                    def total(k):return math.fsum(float(r[k]) for r in sub)
                    count=sum(total(k+'_nodes') for k in ['end','edge','cloud'])
                    series.append(dict(scenario=s,rule=rule,kind=kind,**metrics(sub),tasks=int(count),
                       end=total('end_nodes')/count,edge=total('edge_nodes')/count,cloud=total('cloud_nodes')/count,
                       util=total('busy_s')/denom,reservation=total('reserved_precompute_s')/denom,
                       queue_per_node=total('queue_s')/count,comm_per_job=total('communication_s')/len(sub),
                       peak=max(r['peak'] for r in x),clear_mean=mean(r['clear_s'] for r in x),
                       clear_max=max(r['clear_s'] for r in x),drain_mean=mean(r['drain_s'] for r in x),ns=total('decision_ns')/count))
        table(dest/'load.csv',work);table(dest/'metrics.csv',series)
        for s in [0,1]:
            def find(m,k):return next(x['late'] for x in series if x['scenario']==s and x['kind']==k and x['rule']==m)
            ok=[]
            for m in ['EDF','EFT']:
                ok.append(find(m,'全部')<=(.2 if s==0 else .1) and (s or find(m,'T1')<=.3))
            record('基准超期' if s==0 else '低负载超期',' / '.join(f"{m} 总体 {find(m,'全部'):.3%}、T1 {find(m,'T1'):.3%}" for m in ['EDF','EFT']),
                     '同一策略总体≤20%、T1≤30%' if s==0 else '总体≤10%',any(ok),'summary/metrics.csv')
    if not (out/'choices.csv').exists():
        from choice_audit import review
        review(out)
    cc=records(out/'choices.csv')
    assert len(cc)==1440
    record('逐步检查合法候选、启发式排序及并列处理',sum(int(x['machine_ties']) for x in cc),'偏离参考排序 = 0',
           all(int(x['machine_ties'])==0 for x in cc),'choices.csv')
    for s in range(4):
        for m in ['EDF','EFT']:
            a=[x for x in cc if x['uid'].startswith('S'+str(s)+'_') and x['rule']==m]
            n=sum(int(x['tasks']) for x in a)
            assert n==next(x['tasks'] for x in series if x['scenario']==s and x['rule']==m and x['kind']=='全部')
            decisions.append(dict(scenario=s,rule=m,n=n,**{k:sum(int(x[k]) for x in a)/n
                for k in ['multiple_task','multiple_job','multiple_core','multiple_device','one_task_multi_device','all_full_except_one']}))
    table(dest/'choices.csv',decisions)
    table(dest/'acceptance.csv',gate)
    count=sum(x['result']=='通过' for x in gate)
    status='通过待负责人确认' if count==len(gate) else '未通过待修订'
    report=dict(status=status,passed=count,criteria=len(gate),traces=len(cc),tasks=sum(x['n'] for x in decisions),
          max_reward_error=max(r['reward_error'] for r in scores),jobs=sum(r['n'] for r in scores),
          late_EFT=checks[-1]['late'])
    save(dest/'outcome.json',report)
    from explain import analyze
    analyze(out)
    print(report)
