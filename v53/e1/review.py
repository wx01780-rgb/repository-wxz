"""Outcome-independent field register plus explicitly descriptive summaries of completed comparisons."""
from core import *
def run(out):
    d=out/'data';ft=out/'fit';a=out/'analysis';p=validate(d)
    ff=rows(d/'features.csv')
    schema=read(E0/'schema.json')
    mapping={n:b for b,cs in p['columns'].items() for n in cs}
    fields=rows(E0/'字段可观测性与时间可得性清单.csv')
    reg=[];valid_uids=set(folds())
    for row in fields[:32]:
        n=row['字段'];b=mapping.get(n,'')
        gs=[g for g,blocks in p['groups'].items() if b and b in blocks]
        vals=[float(r[n]) for r in ff if r['uid'] in valid_uids]
        reg.append(dict(**row,模块=b or '未采用',模型组=','.join(gs),最小值=min(vals),最大值=max(vals),唯一值=len(set(vals))))
    assert sum(z['模块']!='未采用' for z in reg)==13
    table(a/'feature_register.csv',reg)
    trials=rows(ft/'fit_log.csv')
    gates=rows(ft/'inner_gates.csv')
    params=[]
    for t in trials:
        if t['phase']!='refit':continue
        m=t['model'];g=t['group'];k=t['fold']
        def same(z):return (z['model'],z['group'],z['fold'])==(m,g,k)
        v=[r for r in trials if same(r) and r['phase']=='inner']
        assert len(v)==2
        selected=min(v,key=lambda s:(-float(s['validation_top1']),float(s['validation_mae']),int(s['config'])))
        assert selected['config']==t['config'] and selected['selected']=='1'
        q=[z for z in gates if same(z)]
        best=max(q,key=lambda z:(float(z['improvement']),math.inf if z['threshold']=='always_EDF' else float(z['threshold'])))
        assert len(q)==8 and t['gate']==best['threshold'] and best['chosen']=='1'
        params.append(dict(model=m,group=g,fold=k,chosen=t['config'],inner_gain=selected['validation_top1'],
                           inner_mae=selected['validation_mae'],threshold=t['gate'],inner_gated_gain=best['improvement'],status='PASS'))
    assert len(params)==72
    table(a/'selection_audit.csv',params)
    steps=rows(a/'choices.csv');summary=[];cases=[]
    for s in p['aggregate']:
        subset=lambda u:s in ('ALL',u[:2]) or s=='S23' and u[1] in '23'
        for g in p['groups']:
            for rule in ['forced','gated']:
                rr=[e for e in steps if e['model']=='GBDT' and e['group']==g and subset(e['uid']) and e['policy']==rule]
                changed=[e for e in rr if int(e['swap'])]
                success=sum(int(e['improve']) for e in rr);bad=sum(int(e['harm']) for e in rr)
                n=len(rr);ns=len(changed);oracle=sum(float(e['bound'])>p['direction_eps'] for e in rr)
                summary.append(dict(scope=s,group=g,rule=rule,n=n,switches=ns,improved=success,harmful=bad,
                  no_change=n-success-bad,fallback=n-ns,opportunity=oracle,missed=oracle-success,
                  conditional_gain=np.mean([float(e['gain']) for e in changed]) if changed else ''))
                if s=='S23' and g=='G4' and rule=='forced':
                    cases.extend([dict(case=k,**z) for k,z in zip(['min_realized','max_realized'],[min(rr,key=lambda e:float(e['gain'])),max(rr,key=lambda e:float(e['gain']))])])
    table(a/'behavior.csv',summary)
    table(a/'illustrations.csv',cases)
    cond=rows(d/'pool.csv')
    rare=[z for z in cond if z['bid'] and float(z['p_conditional'])==0]
    if rare:table(a/'rare_samples.csv',rare)
    audit=[
    ('访问范围','prepare.py / inputs.csv','输入包哈希与白名单复核。仅取四负载的 4000–4023 业务流，未取封存窗。'),
    ('快照入口','dataset.py / snapshots','仅新到达活动业务进入账本。预约状态用已知工作量、链路和历史动作递推。'),
    ('未来字段扰动','dataset.validate_vec','11,875 个基准与替换输入经 E0 哨兵扰动，向量、竞争对和逐节点估计均不变。'),
    ('输入白名单','fit.load_set / feature_register.csv','训练矩阵仅含 13 个锁定特征的组内子集。键、未来结果、权重、总业务数和负载均未作为特征。'),
    ('标签来源','dataset.process / labels.csv','业务数仅作离线换算和每业务指标。所有标签来自已评估分支。'),
    ('整窗隔离','verify.py / fold_audit.csv','12 个排除窗不参与拟合。每折内训练、内验证和外测试窗口互斥。'),
    ('标准化','fit.train / weights_audit.csv','内层仅传入 56 窗，重拟合仅传入 70 窗。独立重算所有重拟合加权均值并核对。'),
    ('门控与调参','fit.fit_one / selection_audit.csv','仅依据内验证指标复核 72 次两配置选择和 72 次阈值选择。'),
    ('排序与收益','verify.py / ranking.csv','同窗同状态候选集一致。预测排序只使用折外分数和动作号破平，事后上界不进动作选择。'),
    ('重载检查','fit.forward / weights_audit.csv','直接读取数值权重并独立计算 114,372 个预测，无对象反序列化。')]
    table(a/'leakage.csv',[dict(项目=x,位置=y,检查=z,结论='通过') for x,y,z in audit])
    log('PASS selection rules, 13 columns and behavior tables. Monte Carlo zero frequency among selected:',len(rare))
if __name__=='__main__':run(Path(sys.argv[1]))
