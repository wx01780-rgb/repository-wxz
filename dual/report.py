"""Read-only report for this V4.1 evaluation. Narrative is specific to the archived results."""
from bridge import *
from html import escape
root=Path(sys.argv[1]);data=root/'analysis'
report=root/'报告';report.mkdir(exist_ok=True)
def rows(n):return records(data/(n+'.csv'))
M={(int(v['case']),v['kind'],v['arm']):v for v in rows('metrics')}
D={(int(v['case']),v['kind'],v['pair']):v for v in rows('paired')}
S=read(data/'summary.json')
C=[1,0,2,3];CASES=['基准','低负载','高负载','超载']
ARMS=['1','2','3','4'];labels=['模型 / 模型','EDF / 最早完成','EDF / 模型','模型 / 最早完成']
colors=['#0c7668','#356490','#ac4d2d'];names=['联合模型','规则基准','换任务','换核心']
def f(x,d=3):return f'{float(x):.{d}f}'
def ms(x):return f(float(x)*1000,1)
def pct(x):return f'{float(x):.2%}'
def pp(x):return f'{100*float(x):+.2f}'
def sig(x):return f'{float(x):+.3f}'
def tab(head,body,small=False):
    return ('<table class="small">' if small else '<table>')+'<thead><tr>'+''.join('<th>'+s+'</th>' for s in head.split('|'))+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+escape(str(s))+'</td>' for s in r)+'</tr>' for r in body)+'</tbody></table>'
def note(s):return '<p class="fine">'+s+'</p>'
def para(s):return '<p>'+s+'</p>'
def call(title,s):return '<aside><b>'+title+'</b>'+s+'</aside>'
def h(s):return '<h2>'+s+'</h2>'
pages=[]
def page(section,title,lead,body,src):
    pages.append(f'<article><header>飞机装配云边端计算调度<span>V4.1　/　E2　　{section}</span></header><h1>{title}</h1><p class="lead">{lead}</p>'+body+
                 f'<footer><span>{src}</span><b>0{len(pages)+1}　/　08</b></footer></article>')
def chart(lines,series,w=670,height=220):
    h1=height-34;lo=min(min(v) for v in series);hi=max(max(v) for v in series)
    floor=math.floor((lo-(hi-lo)*.11)*10)/10
    ceil=math.ceil((hi+(hi-lo)*.09)*10)/10
    x=lambda k:56+(w-100)*k/(len(lines)-1)
    y=lambda v:h1-(h1-16)*(v-floor)/(ceil-floor)
    s=f'<svg viewBox="0 0 {w} {height}" width="100%" xmlns="http://www.w3.org/2000/svg">'
    for v in np.linspace(floor,ceil,5):
        s+=f'<line x1="50" x2="{w-24}" y1="{y(v)}" y2="{y(v)}" stroke="#d0dfe1"/><text x="40" y="{y(v)+4}" text-anchor="end">{v:.2f}</text>'
    for k,v in enumerate(lines):s+=f'<text x="{x(k)}" y="{height-9}" text-anchor="middle">{v}</text>'
    for i,arr in enumerate(series):
        coord=' '.join(f'{x(k)},{y(v)}' for k,v in enumerate(arr))
        s+=f'<polyline points="{coord}" fill="none" stroke="{colors[i]}" stroke-width="2.3"/>'
        for k,v in enumerate(arr):s+=f'<circle cx="{x(k)}" cy="{y(v)}" r="3.4" fill="{colors[i]}"/>'
    return s+'</svg>'
def bars(c):
    top=max(float(M[c,'ALL',a]['J']) for a in ARMS)*1.03
    body='<div class="chart">'
    for a in ARMS:
        row=M[c,'ALL',a]
        bits=''.join(f'<i style="background:{colors[i]};width:{100*float(row[k])/top}%"></i>' for i,k in enumerate(('cost_T','cost_E','cost_U')))
        body+=f'<div class="row"><span>{a} {names[int(a)-1]}</span><div class="track">{bits}</div><b>{f(row["J"])}</b></div>'
    return body+'</div>'
def legend(labels):
    return note('　　 '.join(f'<b class="p{i}">■ {n}</b>' for i,n in enumerate(labels)))
mhead='场景|联合模型 ①|规则 ②|换任务 ③|换核心 ④'
overview=tab(mhead,[[CASES[c]]+[f(M[c,'ALL',a]['J']) for a in ARMS] for c in C])
page('研究结论','HGAT-PPO 双决策能力专项诊断','在冻结的飞机装配辅助计算环境中，分别检验选择就绪任务和分配计算核的效果。',
call('结论占位','概括占位')+h('四组独立调度的平均业务成本 J　/　越低越好')+overview+
note('① E2 联合选择。② EDF 选任务、最早完成选核。③ 只将①的任务选择替换为 EDF。④ 只将①的选核替换为最早完成规则。所有结果使用同一批冻结测试输入。')+
h('基准场景的成本构成')+bars(0)+legend(['业务响应','能耗','优先级加权超期'])+
para('总结占位')+call('结论边界','使用改进型 V3.1 E2，保留等待量。每个训练种子只有 12 个完整窗口，评估的是这一预算下的策略。冻结环境采用合成业务参数，两条规则也可能受算力与网络制约。结果不能外推到已收敛策略或实际产线。'),
'证据　analysis/metrics.csv、paired.csv、training.csv')
page('实验设计','固定同一个模型，逐项替换决策','E2 对每个合法的任务与核心组合输出一个分数。四组都先确定合法动作，再按下表选取。每一步都在该组自己的当前状态上决策。',
tab('组别|任务从何而来|核心如何选择',[
['① 联合模型','联合最高分动作中的任务','同一动作中的核心'],
['② 规则基准','绝对截止时刻最早的任务','该任务预计完成最早的核'],
['③ 换任务','绝对截止时刻最早的任务','该任务下 E2 打分最高的核'],
['④ 换核心','联合最高分动作中的任务','该任务预计完成最早的核']])+
para('所有合法任务和核共同参与模型编码。③ 在打分后限定到 EDF 指定的任务，④ 从最高分动作取出任务后再按预计时间选核。只剩一个选项时按唯一选项执行。预计完成时刻计入输入、预约队尾、计算及必要的出口回传。')+
h('两条对照分别回答什么问题')+
tab('比较|保持一致|检验内容',[
['① 减 ④','模型选任务','模型选核相对最早完成规则的代价'],
['③ 减 ②','EDF 选任务','换成 EDF 后选核差距是否仍存在'],
['① 减 ③','模型选核','模型选任务相对 EDF 的代价'],
['④ 减 ②','最早完成选核','换成规则选核后任务差距是否仍存在']])+
note('差值为正表示左组在该项成本或超期指标上更高。每次替换都会影响后续队列和可选动作，测量的是整条策略的效果。')+
h('环境、训练与输入隔离')+
para('环境版本 92aa84f。全部 34 核兼容，每核最多预约两个未完成任务。有合法组合就分配，无组合时才等待。每个业务以结果返回来源端为完成。J 取 0.4T/0.2 + 0.2E/1 + 0.4p·max(0,T−D)/D 的业务均值。')+
para('环境种子 42。S0 训练窗口 2000–2011，验证 3000–3005，四个负载分别测试 4000–4023。不同负载有各自随机流。训练从随机初始化开始。①③④ 按种子共用权重，② 不含学习参数，每个窗口只运行一次。'),
'证据　dual/protocol.json、model_index.csv、inputs.csv、backup/frozen.json')
train=rows('training');val=rows('curves')
hist=[records(root/f'train_{s}/history.csv')[::4] for s in (42,43,44)]
page('训练稳定性','训练曲线与独立验证选择','训练时按联合分布采样，验证时使用最高分动作。按第 4、8、12 个完整窗口后验证均值最低的检查点入选，相同时选更早者。初始化只作参照。',
legend(['种子 42','种子 43','种子 44'])+h('训练输入的平均业务成本　/　横轴为窗口序号')+
chart(list(range(1,13)),[[float(r['J']) for r in block] for block in hist],height=184)+
h('固定六个验证窗口的平均成本　/　横轴为已训练窗口数')+
chart([0,4,8,12],[[float(v['J']) for v in val if v['seed']==str(s)] for s in (42,43,44)],height=184)+
tab('种子|分配样本|更新|初始 J|入选窗口|最佳 J|最终 J|最大梯度范数',[
[r['seed'],r['steps'],r['updates'],f(r['initial']),r['selected'],f(r['best']),f(r['final']),f(r['max_grad'],2)] for r in train],True)+
para('稳定性占位')+
note('保持 E2 双图、四头注意力和 PPO 联合更新。学习率 0.0002，GAE 系数 0.98，裁剪 0.2。遵守 V4.1 折扣 1。整窗梯度分块累计，四个优化步骤。各训练窗口难度不同，稳定性结合相同验证窗口与跨种子表现判断。'),
'证据　train_*/history.csv、curve.csv、validation.csv、analysis/training.csv')
narrative={
 '结论占位':'基准场景的主要短板仍是选核',
 '概括占位':'保留 E2 选任务，只换最早完成选核，平均成本从 2.199 降至 0.695，下降 68.42%。只换 EDF 选任务则下降 2.53%。高负载两项都重要，超载时任务排序影响更大，但效果随训练种子变化。',
 '总结占位':'基准下只换选核，平均响应由 423.1 降至 156.3 毫秒，业务超期率由 65.25% 降至 8.48%，每业务能耗也下降 0.087 焦耳。三项指标方向一致。纯规则组的平均成本仍为四组最低。',
 '稳定性占位':'三组最佳检查点都在最后一个窗口，验证成本从 1.583 到 2.793，结果对初始化敏感。种子 43 第一次验证较初始变差。各组梯度均为有限值，观察期内未触发 PPO 比值裁剪。有限预算下仍有继续学习的可能。',
 '整体占位':'超载时，种子 42 只换 EDF 后成本由 20.024 降到 3.491。种子 44 由 3.295 上升至 3.506。去掉种子 42 作敏感性检查，另两次的平均降幅为 23.46%，低于三次合并的 64.66%。',
 '选核占位':'两种任务选择方式下，四个场景的三个种子全部指向最早完成选核。基准下对①只换选核，24 个配对窗口的跨种子平均成本全部下降。',
 '选任务占位':'低负载未见一致优势。高负载用 EDF 替换后，三个种子的成本均下降。超载的平均成本降幅大，但只有两个种子改善，超期率也只下降 2.22 个百分点。',
 '业务占位':'基准下，只换选核使 T1 超期率从 88.80% 降至 13.02%，T3 的响应从 1.546 秒降至 0.652 秒，但 T3 每业务能耗从 13.12 升至 13.69 焦耳。超载下，换任务使 T1 的平均相对超期由 11.25 降至 3.02，仍有 94.78% 超期。',
 '行为占位':'基准下，联合模型 94.41% 的分配可选多个核，73.83% 的分配比当步最快核更迟完成，平均差 50.66 毫秒。超载时可选多个核的比例只有 10.43%，可选多个任务的比例达到 92.25%。'
}
answers=[
('任务选择是否优于 EDF？','没有稳定优于 EDF 的证据。低负载差异很小，基准下 EDF 略优。高负载时，改用 EDF 带来 31.76% 的成本降幅。'),
('选核是否优于最早完成规则？','在本轮四个负载、两种任务排序、三个训练种子的平均成本对照中，最早完成选核全部更优。低负载和基准的替换收益尤其大。'),
('各模块在哪些情形较弱？','只换选核的相对收益在低负载最高，达 71.99%。任务选择的跨种子平均成本差在超载最大，且最受个别种子影响。'),
('短板是否随负载转移？','基准以选核为主，高负载两者共同影响。超载换任务更能减轻严重超期，换选核更能降低超期发生率。两项替换的效果不可直接相加。'),
('下一步优先查什么？','先查基准下 T1 任务为何频繁放弃可更早完成的核，同时核对 T3 的能耗代价。超载另做延长训练和增加种子的复查，确认排序失效是否持续。')]
def overall(c,a):
    r=M[c,'ALL',a]
    return [CASES[c],a,f(r['J']),ms(r['T']),ms(r['P95']),pct(r['late']),f(r['U']),f(r['E'],2),f(r['cpu_J'],2)]
page('整体测试','四个负载下的时延、超期与能耗','所有方法单独推进至清空。每场景 24 个留出窗口。先对各窗口内的业务求均值，再按窗口与模型种子等权汇总。每个窗口计算一次 P95 后取平均。',
tab('场景|组|成本 J|响应 ms|P95 ms|超期率|超期度|总能耗 J|计算 J',[overall(c,a) for c in C for a in ARMS],True)+
note('响应从业务到达到最后结果回传。超期度是所有业务 max(0,T−D)/D 的平均值，含按时业务的零值。能耗单位为每业务焦耳，含发送与计算。表首 J 是无量纲成本。')+
call('整体解读','整体占位')+
h('各训练种子在①联合模型组的测试成本')+
tab('种子|低负载|基准|高负载|超载',[[s]+[f(next(r['J'] for r in rows('seeds') if r['seed']==str(s) and r['kind']=='ALL' and r['arm']=='1' and int(r['case'])==c)) for c in C] for s in [42,43,44]]),
'证据　analysis/metrics.csv、seeds.csv、windows.csv')
def pair(c,k):
    v=D[c,'ALL',k]
    return [CASES[c],k,sig(v['J']),f"{sig(v['lo'])} 至 {sig(v['hi'])}",ms(v['T']),pp(v['late']),sig(v['E']),v['seeds_positive']+'/3']
def comparisons(keys):
    return tab('场景|差值|ΔJ|配对 95% 区间|Δ响应 ms|Δ超期点|Δ能耗 J|正差种子',
       [pair(c,k) for c in C for k in keys],True)
page('决策拆分','替换哪一个决策更能降低成本','各列均为左组减右组，正值表示换成右侧规则后该项降低。超期变化以百分点表示。最后一列是平均成本差为正的种子数。',
h('选核检验　/　任务选择方式相同')+comparisons(['1-4','3-2'])+
para('选核占位')+
h('任务选择检验　/　选核方式相同')+comparisons(['1-3','4-2'])+
para('选任务占位')+
note('每个场景先将同一窗口的三个种子差取平均，再对 24 个配对窗口有放回重抽 10,000 次，取均值的 2.5% 和 97.5% 分位数。只反映给定种子下的输入波动，未做多重校正。区间跨零或不同种子方向相反时，避免断言稳定优势。'),
'证据　analysis/paired.csv、differences.csv、interaction.csv')
def typetable(k):
    return h(['','T1 实时感知与协同决策　/　100 ms','T2 质量检测与测量解算　/　500 ms','T3 装配分析与仿真　/　2,000 ms'][k])+tab('场景|①成本|②成本|③成本|④成本|①超期|②超期|③超期|④超期',
            [[CASES[c]]+[f(M[c,'T'+str(k),a]['J']) for a in ARMS]+[pct(M[c,'T'+str(k),a]['late']) for a in ARMS] for c in C],True)
page('业务分项','不同业务的成本和超期风险','① E2 联合决策　　② EDF 与最早完成选核　　③ 只换任务　　④ 只换核心',
''.join(typetable(k) for k in (1,2,3))+
call('业务侧重点','业务占位')+
note('按业务分类覆盖三个类型、四个负载和四个组合。详细数据同时记录业务耗时、计算能耗、传输能耗、归一化超期程度、任务时间和层级分配。各类业务量不同，不能直接将三行成本做算术平均来重建整窗成本。'),
'证据　analysis/metrics.csv 和 paired.csv 的 T1、T2、T3 行')
def taskrow(c,a):
    r=M[c,'ALL',a]
    return [CASES[c],a,ms(r['ready_T']),pct(r['on_time']),ms(r['queue']),pct(r['can_task']),pct(r['can_core']),ms(r['gap']),pct(r['terminal'])]
page('行为诊断','任务完成、排队和选核机会','任务时间从就绪至计算结束，含等待派发、数据到齐和核排队。V4.1 只定义业务期限，因此“任务按期”用任务计算结束不晚于所属业务绝对期限作代理。真实履约看业务回传。',
tab('场景|组|任务 ms|任务按期|排队 ms|多任务|多核|选核差 ms|端侧比',[taskrow(c,a) for c in C for a in ARMS],True)+
note('选核差为同一任务在所选核的预计完成时刻减去最快合法核的预计完成时刻。只有一个合法核时差为零。多任务、多核分别为分配时可选两个及以上任务、核的比例。核排队从输入到齐开始。')+
call('如何解释差距','行为占位')+
para('每一组策略都可能改变未来的资源拥塞程度。因此，不能用规则轨迹上的候选数代表模型轨迹，也不能把每步选核差直接累加为业务损失。'),
'证据　analysis/metrics.csv、test/组号/种子/窗口/trace.npz')
cross=rows('crosscheck')
def effects():
    s='<div class="chart">'
    for c in C:
        for i,key in enumerate(['1-4','1-3']):
            a=float(D[c,'ALL',key]['reduction'])
            lab=CASES[c]+(' 选核' if i==0 else ' 任务')
            s+=f'<div class="row"><span>{lab}</span><div class="track" style="position:relative"><i style="position:absolute;left:5%;height:100%;width:1px;background:#20374c"></i><i style="position:absolute;left:{5+min(0,a)*100}%;width:{abs(a)*100}%;background:{colors[i]}"></i></div><b>{pct(a)}</b></div>'
    return s+'</div>'
page('研究判断','研究结论与后续优先级','本轮只诊断已有策略。所有建议留待新的实验方案验证。',
h('五个研究问题')+'<ol>'+''.join('<li><b>'+k+'</b>　'+v+'</li>' for k,v in answers)+'</ol>'+
h('相对①只替换一项的成本降幅　/　竖线为零')+effects()+
h('独立校验与复查入口')+
para(f"三次训练共 {S['steps']:,} 个分配样本。{S['test_windows']} 个测试输入共运行 {S['trajectories']} 条独立轨迹、{S['assigned']:,} 次分配。全部输入哈希一致。冻结版独立程序从事件记录重算的总成本与负累计奖励，最大绝对差为 {float(S['max_error']):.2e}。")+
para(f"在 {len(cross)} 个抽查状态中，{sum(int(r['action_match']) for r in cross)} 个动作与 PyTorch 参考一致，最大打分误差 {max(float(r['max_score_error']) for r in cross):.2e}。浮点归约顺序影响接近并列的决策。训练与推理均保留原网络结构，使用任务图稀疏等价计算。")+
note('代码入口 dual/README.md。完整包可复算已存的派发轨迹。复查表见 analysis/audit.csv 与 crosscheck.csv。V4.1 的业务独热向量仍由环境提供，E2 沿用原先的八项候选特征和一项额外等待量，未另加业务打分层。'),
'版本　v4.1-frozen-before-dual　/　diagnostic/dual-v41')
style=(HERE/'report.css').read_text(encoding='utf8')
html='<!doctype html><html lang="zh-CN"><meta charset="UTF-8"><title>HGAT-PPO 双决策能力专项诊断</title><style>'+style+'</style><body>'+''.join(pages)+'</body></html>'
for k,v in narrative.items():html=html.replace(k,v)
assert '占位' not in html and len(pages)==8
(report/'HGAT-PPO双决策能力专项诊断报告.html').write_text(html,encoding='utf8')
