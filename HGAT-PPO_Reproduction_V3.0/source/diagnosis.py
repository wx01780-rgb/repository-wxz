"""Descriptive paired comparisons using the frozen test data, no new training."""
from .audit import METHODS,PAPER,SCENARIOS,SUMMARY,OUT,ROOT,rows,save,load
from .report import csv_read
from .model import Instance
from statistics import mean,stdev
from collections import Counter
import math


def main():
    indexed={}
    for p in (OUT/'raw').glob('*/*.jsonl'):
        records=list(rows(p))
        indexed[records[0]['method'],p.stem]=records
    comparisons=[]
    distribution=[]
    for scenario,(scale,kw) in SCENARIOS.items():
        ref=indexed['HGAT-PPO',scenario]
        d=Instance('test',0,scale,**kw)
        for method in METHODS:
            sample=indexed[method,scenario]
            assert [i['input_sha'] for i in sample]==[i['input_sha'] for i in ref]
            if method!='HGAT-PPO':
                change=[i['cost']-j['cost'] for i,j in zip(ref,sample)]
                avg=mean(change)
                half=2.04523*stdev(change)/math.sqrt(len(change))
                comparisons.append(dict(scenario=scenario,against=method,mean_difference=avg,
                                     low95=avg-half,high95=avg+half,
                                     wins=sum(v<0 for v in change),n=len(change)))
            counts=Counter(int(d.tier[q]) for r in sample for _,q in r['actions'])
            total=sum(counts.values())
            distribution.append(dict(method=method,scenario=scenario,decisions=total,
                     local=counts[0]/total,edge=counts[1]/total,cloud=counts[2]/total))
    save('paired',comparisons)
    save('allocation',distribution)
    doc=['# 原论文与复现实验结果对照表','',
         '相对差 =（复现均值 / 论文值 − 1）× 100%。时延、能耗、成本均为每实例在所有车辆上的总和。'
         '每条件共 30 个相同输入。判定分开考察是否执行、相对排序和数值一致性。原文没有数值容差，未事后制定通过阈值。','']
    base={m:mean(a['cost'] for a in indexed[m,'M5N5']) for m in METHODS}
    local=next(r for r in distribution if r['method']=='HGAT-PPO' and r['scenario']=='M5N5')
    mainrows=indexed['HGAT-PPO','M5N5']
    t,e=[mean(r[k] for r in mainrows) for k in ('delay','energy')]
    limit=min(t,e)
    doc+=['## 默认规模的差异诊断','',
          f"HGAT-PPO 的平均时延总和为 {t:.4f} s，平均能耗总和为 {e:.4f} J。"
          f"保持这批动作和单位不变，对式 22 中任意非负且和为 1 的权重，重新评分的均值至少为 {limit:.4f}。"
          f"因此仅对已有轨迹调整权重无法得到 33.88。重新训练会改变策略，不能据此断言原论文存在错误。",'',
          f"HGAT-PPO 共作出 {local['decisions']} 个任务与核心联合决策，本地、边缘、云的占比分别为 "
          f"{local['local']:.2%}、{local['edge']:.2%} 和 {local['cloud']:.2%}。分配占比可用于核对网络是否偏向单一平台。",'',
          '### 对照趋势','',
          '|对照|原文相对降本|本次相对降本|HGAT-PPO 成本更低的实例|差值 95% 区间|方向一致|',
          '|---|---:|---:|---:|---:|---|']
    for v in comparisons:
        if v['scenario']!='M5N5':
            continue
        m=v['against']
        old=1-33.88/PAPER[m][0]
        new=1-base['HGAT-PPO']/base[m]
        doc.append(f"|{m}|{old:+.2%}|{new:+.2%}|{v['wins']}/30|[{v['low95']:.3f}, {v['high95']:.3f}]|{'是' if old*new>0 else '否'}|")
    doc+=['','差值取 HGAT-PPO 减对照。区间基于 30 个配对实例的均值，用 t 分布 29 个自由度。'
           '该结果不度量训练种子不确定性，未作多重比较修正。','',
           '### 默认规模成本差分解','',
           '|对照|0.99 × 时延差|0.01 × 能量差|总差|对照本地占比|对照边缘占比|对照云占比|',
           '|---|---:|---:|---:|---:|---:|---:|']
    for m in METHODS[1:]:
        ctrl=indexed[m,'M5N5']
        dt=.99*(t-mean(r['delay'] for r in ctrl))
        de=.01*(e-mean(r['energy'] for r in ctrl))
        v=next(r for r in distribution if r['scenario']=='M5N5' and r['method']==m)
        doc.append(f"|{m}|{dt:+.3f}|{de:+.3f}|{dt+de:+.3f}|{v['local']:.2%}|{v['edge']:.2%}|{v['cloud']:.2%}|")
    doc+=['','HGAT-PPO 相比本次 LPGO 的能耗较低，但节约的能量项未抵消时延项差距。'
           '与 ALE 相比，减少的时延成本几乎被更多的能耗抵消。分配占比只描述相关性，未进行额外干预训练。'
           'ALE、ROE 和 LPGO 的绝对成本接近论文值，不能反向证明权重、硬件、位置分布或生成流一致。','']
    review=[]
    for v in csv_read('paper_comparison'):
        name=v['method']
        if v['metric']=='seconds':
            reason='并发 CPU、实现与计时范围不同'
            if name=='LPGO':
                reason='HiGHS 含建模，原表 Gurobi 不含建模'
            status='计时完成，不能等价对比'
        else:
            reason='权重、坐标和输入实例未公开'
            if name in ('ODCO','VTSPO','LPGO'):
                reason+='，基线为近似重建'
            if v['table']=='VII' and name=='VTSPO' and v['scenario']=='M5N5':
                reason='表 V 和表 VII 原值冲突'
            status='已执行，数值一致性未确认'
        review.append(dict(**v,possible_reason=reason,assessment=status))
    save('paper_comparison_diagnosed',review)
    for tab,metric,caption in [('V','cost','表 V 综合成本'),('V','seconds','表 V 推理耗时 / s'),
                               ('VII','cost','表 VII 规模变化综合成本')]:
        doc+=['## '+caption,'','|实验指标|原论文|本次复现|相对差异|可能原因|是否满足复现要求|',
              '|---|---:|---:|---:|---|---|']
        for r in review:
            if r['table']!=tab or r['metric']!=metric:
                continue
            doc.append(f"|{r['method']} {r['scenario']}|{float(r['paper']):g}|{float(r['measured']):.4f}|"
                       f"{float(r['percent']):+.2f}%|{r['possible_reason']}|{r['assessment']}|")
        doc.append('')
    doc+=['## 原图 8–10 和分项指标','',
          '完整数值见 results/summary/metrics.csv。原文没有逐柱精确数据，图示只比较趋势。'
          '表 V 没有单列总时延及总能耗，因此不计算这两项与原文之间的百分差。','',
          '|实验指标|论文图示|HGAT-PPO 本次成本（按横轴顺序）|判断|','|---|---|---|---|']
    for group,labels,reference in [
        ('图 8 数据 1/2/4/8 倍',['M5N5','data2','data4','data8'],'总体增加'),
        ('图 9 计算 0.5/1/2/4 倍',['cpu0.5','M5N5','cpu2','cpu4'],'总体增加'),
        ('图 10 拓扑 I/II/III/IV',['M5N5','topo2','topo3','topo4'],'III < I < IV < II')]:
        a=[mean(x['cost'] for x in indexed['HGAT-PPO',k]) for k in labels]
        ok=a[-1]>a[0] if reference=='总体增加' else a[2]<a[0]<a[3]<a[1]
        doc.append('|'+group+'|'+reference+'|'+' / '.join(f'{v:.3f}' for v in a)+'|'+('方向相符' if ok else '方向不同')+'|')
    (ROOT/'reports/05_原论文与复现结果对照.md').write_text('\n'.join(doc)+'\n',encoding='utf8')
    print('\n'.join(doc[:20]))


if __name__=='__main__':
    main()
