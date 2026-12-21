"""Generate the review copy from validation data. No dynamic scripts or network dependencies."""
from files import *
import sys
from html import escape as e
out=Path(sys.argv[1]);root=out/'summary'
dest=Path(sys.argv[2]);dest.mkdir(exist_ok=True,parents=True)
def rows(name):return records(root/(name+'.csv'))
res=read(root/'outcome.json')
assert res['passed']==50 and res['tasks']==1472712
loadrows=rows('load');metrics=rows('metrics');choices=rows('choices');accept=rows('acceptance')
def p(x):return f'{float(x):.2%}'
def f(x,d=3):return f'{float(x):.{d}f}'
def ms(x):return f'{1000*float(x):.2f}'
def table(head,data,cls=''):
    return f'<table class="{cls}"><thead><tr>'+''.join('<th>'+s+'</th>' for s in head.split('|'))+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+e(str(x))+'</td>' for x in row)+'</tr>' for row in data)+'</tbody></table>'
def sec(t):return '<h2>'+t+'</h2>'
def note(s):return '<p class="note">'+s+'</p>'
def box(a,b):return f'<aside><strong>{a}</strong><div>{b}</div></aside>'
def bars(data,scale=1):
    h=''
    for name,a,b in data:
        h+='<div class="line"><span>'+name+'</span><div class="tracks">'
        for j,v in enumerate((a,b)):
            h+=f'<div class="track"><i class="c{j}" style="width:{float(v)/scale*100}%"></i></div>'
        h+='</div><b>'+p(a)+'　'+p(b)+'</b></div>'
    return '<div class="chart">'+h+'</div>'
pages=[]
def page(key,h,lead,body,ref):
    pages.append(f'<article><header>飞机装配云边端计算调度研究<span>V4.1　/　{key}</span></header><h1>{h}</h1><p class="lead">{lead}</p>'+body+
      f'<footer><span>{ref}</span><b>0{len(pages)+1}　/　07</b></footer></article>')
summary=[x for x in metrics if x['kind']=='全部']
page('环境验收','基准场景优先查选核，超载时要查排序','仿真环境验收报告　　实施基准 v1.0　　随机种子 42',
'''<section><strong>通过待负责人确认</strong><p>72 项手算与实现检查、50 项验收记录均通过。完成 600 个无竞争实例和 120 个动态实例，合计 1,440 条调度轨迹。没有加载或训练 HGAT-PPO。</p></section>'''
+sec('四种负载下，调度器有多少次选择机会')+
note('EDF 的分配时刻。绿色为可选多个设备，蓝色为可选多个业务。两者可以同时发生。')+
bars([(v,a['multiple_device'],a['multiple_job']) for v,a in zip(['基准','低负载','高负载','超载'],choices[::2])])+
'''<p>基准下，每次分配都能选择不同设备，70.84% 的分配只有一个就绪任务。其余可选任务来自同一业务。超载时，EDF 有 80.07% 的分配只剩一个可选核，79.36% 可在不同业务间选择。</p>'''
+box('对研究问题的判断','选核是基准场景下值得优先验证的假设。超载场景中，选择哪项业务先执行可能更重要。当前两条规则都按预计最早完成选核，不能据此判定 HGAT-PPO 已经出现或消除了某个瓶颈。')
+sec('建议的后续对照')+
'''<p>确认参数版本后，在独立输入上分别替换任务选择、核心选择以及两者。分负载报告成本、T1 超期率和能耗，单列只有一个合法核或任务的决策。实际启用算法实验前，需先完成环境确认。</p>'''
+note('本阶段只涉及辅助计算调度。运行参数来自研究设定，未使用产线实测轨迹。结果不能用于设备控制或生产安全承诺。'),
'证据　summary/choices.csv、outcome.json、acceptance.csv')

page('建模核对','固定业务时限，独立生成负载','五个来源端均生成三类业务。每个窗口从空系统开始，在 [0,10) 秒到达，停止到达后继续执行至所有结果回传。',
sec('四个计算图模板，共享 34 个兼容核')+
table('业务|结构|每端每秒|时限|分支|权重',[
['T1 感知与协同决策','并行预处理后配准、融合、识别、决策','10','100 ms','2–4','2'],
['T2 检测预测','特征提取、并行转换、推理、评价','4 × 75%','500 ms','2–4','1.5'],
['T2 测量解算','预处理、解算、评价','4 × 25%','500 ms','无','1.5'],
['T3 分析仿真','准备、并行分析、融合、评价','1.5','2,000 ms','3–5','1']], 'small')+
'''<p>端侧 10 核、边缘 20 核、云侧 4 核，总等效算力 20.5。按来源、业务和随机流独立采样。T1 采用随机初相的周期到达。T2、T3 采用指数到达间隔。四个场景只改变频率倍率，场景间使用不同随机流。</p>'''
+sec('到达数量和提供负载')+
table('场景|T1|T2|T3|预测比例|理论负载|实际负载|相对偏差',[
['S'+x['scenario']+' ×'+x['scale'],x['T1'],x['T2'],x['T3'],p(x['prediction']),p(x['theory']),p(x['offered']),p(x['deviation'])] for x in loadrows])+
note('提供负载为 30 个窗口的总等效工作量除以 30 × 10 × 20.5。三类业务平均等效计算工作量分别为 33.5、95.875、1,177.5 毫秒。与按实际清空时刻计算的核利用率分开统计。')+
sec('无竞争能否满足业务时限')+
table('模板|样本|时限 ms|设备 8 最慢 ms|EFT 最慢 ms|两法超期数',[
[x['tp'],x['n'],str(d),ms(x['maximum']),ms(y['maximum']),'0 / 0'] for x,y,d in zip(rows('isolated')[:4],rows('isolated')[5:9],[100,500,500,2000])])+
'''<p>每个模板、每个来源端 30 个业务，时刻 0 单独到达。纯计算关键路径下界超过时限的数量为零。设备 8 四核拓扑顺序参考和 EFT 均在全部 600 个实例中按期完成。</p>''',
'证据　summary/load.csv、sampling.csv、isolated.csv、isolated_by_source.csv')

page('动态竞争','低负载可按期完成大多数业务，超载需清空积压','每个场景 30 个窗口，策略共用输入文件。基准和低负载设有超期门槛，高负载及超载保留所有超期实例。',
sec('总体表现　/　业务响应含出口回传')+
table('场景|策略|平均 ms|P95 ms|超期率|能耗 J|成本 J*|利用率|清空 s',[
['S'+r['scenario'],r['rule'],f(1000*float(r['T']),1),f(1000*float(r['p95']),1),p(r['late']),f(r['E'],2),f(r['J']),p(r['util']),f(r['clear_mean'],2)] for r in summary],'small')+
note('J* 是无量纲平均业务成本。利用率为总计算忙时除以 34 核乘清空时刻之和，预约单列。清空列为窗口起点至最后反馈的平均时间。平均值与分位数按业务汇总。')+
sec('基准场景唯一出现超期的是 T1 业务')+
table('策略|业务|数量|平均 ms|P95 ms|超期率|时延项|能耗项|超期项',[
[x['rule'],x['kind'],x['n'],f(1000*float(x['T']),1),f(1000*float(x['p95']),1),p(x['late']),f(x['cost_T']),f(x['cost_E']),f(x['cost_U'])] for x in metrics if x['scenario']=='0' and x['kind']!='全部'],'small')+
box('时限与成本反映不同取舍','S0 中 EFT 的超期率低 0.35 个百分点，整体成本却略高。S3 中 EFT 比 EDF 的超期率低 6.08 个百分点，均值成本也更低。两者都按最早完成选核，差异与就绪任务排序及其后续状态有关。')+
note('EDF 先按绝对时限、业务 ID、拓扑编号选任务，再选最早完成核。EFT 在所有合法对中比较预计完成时间。预计时间含必要回传，并列按 ID 升序。两者有合法动作就派发。'),
'证据　summary/metrics.csv、dynamic_scores.csv、dynamic_jobs.csv.gz')

com=rows('t1_composition')
page('瓶颈线索','超期组的主要时间差出现在计算段','仅分析 S0 的 T1 业务。选取最后完成的预处理分支，沿配准、融合、识别、决策一直追踪到反馈到达。每条路径的分项之和均与业务耗时核对。',
sec('关键路径平均时间分解　/　毫秒')+
table('策略|分组|条数|总响应|等效工作量|算力差额|传输回传|核等待',[
[r['rule'],'超期' if r['late']=='1' else '按期',r['n'],ms(r['T']),ms(r['work']),ms(r['slower']),ms(r['comm']),ms(r['queue'])] for r in com])+
note('算力差额等于实际计算时间减去同一条路径按单位算力执行的时间。传输含并行输入的最慢传输和出口回传。派发前等待在这组记录中为零。')+
box('EFT 超期组比按期组平均多用 33.35 毫秒','其中计算工作量差 5.92 毫秒，算力差额相差 24.59 毫秒，传输回传差 0.16 毫秒，核等待差 2.69 毫秒。分组与业务本身的繁重程度、分配时资源状态有关。不能把 24.59 毫秒解释为切换设备必然带来的收益。')+
sec('分配时的合法候选比例')+
table('场景|策略|分配次数|多任务|多业务|多设备|仅一核',[
['S'+x['scenario'],x['rule'],x['n'],p(x['multiple_task']),p(x['multiple_job']),p(x['multiple_device']),p(x['all_full_except_one'])] for x in choices])+
note('多任务表示至少两个就绪任务，多业务表示至少两个不同业务的任务可分配。候选数量由已发生的决策共同决定，不能外推为其他策略的固定比例。'),
'证据　summary/t1_composition.csv、t1_paths.csv.gz、choices.csv')

def hist(vals,edges,labels):
    counts=[np.histogram(x,bins=edges)[0] for x in vals]
    assert all(c.sum()==len(x) for c,x in zip(counts,vals))
    return bars([(key,a/len(vals[0]),b/len(vals[1])) for key,a,b in zip(labels,*counts)])
traces=records(root/'t1_paths.csv.gz')
s0=[[1000*float(x['T']) for x in traces if x['rule']==m] for m in ['EDF','EFT']]
win=rows('dynamic_scores')
high=[[float(r['clear_s']) for r in win if r['rule']=='EFT' and int(r['scenario'])==s] for s in [2,3]]
page('分布与复算','响应分布和清空时刻','图中各区间包含左端点，不含右端点。彩条范围为 0 至 100%，右侧分别标出两组样本的占比。',
sec('基准 T1 响应时间　/　毫秒')+
note('绿色为 EDF，蓝色为 EFT。每组 15,000 个业务，时限为 100 毫秒。')+
hist(s0,[0,60,80,100,120,140,np.inf],['低于 60','60 – 80','80 – 100','100 – 120','120 – 140','140 以上'])+
sec('EFT 清空时刻　/　秒')+
note('绿色为高负载 S2，蓝色为超载 S3。各 30 个窗口，10 秒时停止新到达。')+
hist(high,[0,11,12,13,14,15,16,np.inf],['低于 11','11 – 12','12 – 13','13 – 14','14 – 15','15 – 16','16 以上'])+
box('独立复算','从任务、传输与时钟日志重建能耗、最晚回传和综合成本。动态轨迹的累计奖励与负总成本最大绝对误差为 1.82 × 10⁻¹²。另用独立候选重建核对每步动作，未发现错误排序或主动空等。'),
'证据　summary/t1_paths.csv.gz、dynamic_scores.csv、choices.csv')
names=dict(illegal='非法动作',dependency='依赖违规',overlap='核重叠',capacity='容量违规',unfinished='未完成业务',nonfinite='非有限值')
def shortname(x):
    for k,v in names.items():x=x.replace(k,v)
    return x.replace('isolated ','单例 ').replace('dynamic ','动态 ').replace('输入复生成一致、策略输入哈希一致','输入复生成与哈希匹配').replace('周期、来源、范围、有向无环、单出口、数据守恒','周期、采样与图结构').replace('逐步检查合法候选、启发式排序及并列处理','逐步排序与并列处理')
def fmt(x):
    try:
        a=float(x)
        return f'{a:.5g}' if a else '0'
    except ValueError:return x
def gates(rr):
    data=[]
    for x in rr:
        k=shortname(x['item'])
        if k in ('基准超期','低负载超期'):continue
        path=x['path'].replace('summary/','').replace('dynamic_generation.csv.gz + sampling.csv','dynamic_generation.csv.gz')
        data.append([k,fmt(x['value']),x['threshold'],x['result'],path])
    return table('检查项|实际值|条件|判定|证据文件',data,'tight')
page('验收记录 1','实现、可行性及轨迹一致性','表中证据位于 validation/summary，原始输入清单与 checks.csv 位于 validation。各阈值、实际值和路径在 acceptance.csv 中逐项列出。',
gates(accept[:23])+
note('每一项违规统计均由独立回放断言检查。误差以秒或焦耳等原单位计算。奖励误差容限为 10⁻⁷ × max(1, M × J)，M 为业务数。清空以最后反馈事件为准。')+
box('手算基准','100 KB 端至边上传 15 毫秒，单位算力核执行 20 毫秒，10 KB 回传 10.5 毫秒。总耗时 45.5 毫秒，总能耗 0.236 焦耳。双输入 15 和 20 毫秒并行时耗时 20 毫秒，发送能量按两条链路相加。'),
'证据　checks.csv、summary/acceptance.csv、各实例 audit.json')
page('验收记录 2','采样、负载与时限门槛','数量和负载对照理论值，预测比例与 0.75 比较。四场景均逐例核对分支范围、来源、周期、工作量与数据量、无环结构、单出口和边数据守恒。',
gates(accept[23:])+
sec('动态超期验收')+
table('范围|EDF 总体|EFT 总体|EDF / EFT 的 T1|条件|判定',[
['基准','9.15%','8.79%','14.19% / 13.65%','总体 ≤20%，T1 ≤30%','通过'],
['低负载','1.42%','1.26%','2.19% / 1.95%','总体 ≤10%','通过']],'small')+
note('两条规则均达到门槛。设备 8 参考零超期，无竞争 EFT 零超期。无异常实例剔除。参数、时限与归一化尺度在验证过程中保持不变。工程验收不代表实际工位的服务承诺。'),
'证据　summary/acceptance.csv、load.csv、metrics.csv、sampling.csv')
style=(HERE/'report.css').read_text(encoding='utf8')
(dest/'V4.1_仿真环境验收报告.html').write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>V4.1 仿真环境验收报告</title><style>'+style+'</style><body>'+''.join(pages)+'</body></html>',encoding='utf8')
print('pages',len(pages))

