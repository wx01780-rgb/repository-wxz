"""Published V4.4 interpretation. All tables and SVG figures are read from frozen measurements."""
from stats44 import *
from html import escape
FILE='V4.4任务—资源匹配能力专项诊断报告'
def pick(data,**kw):
    r=get(data,**kw);assert len(r)==1,(len(r),kw)
    return r[0]
def f(x,n=3):
    if x=='':return '—'
    val=float(x)
    if n==3 and 0<abs(val)<0.0005:n=5
    return f'{val:.{n}f}'
def pp(x):return f'{float(x):.2%}' if x!='' else '—'
def count(x):return f'{int(float(x)):,}'
def sci(x):return f'{float(x):.2e}'
def cells(r,fields,fn=f):return [fn(r[k]) for k in fields.split()]
def ms(x):return f(1000*float(x),1)
cases=[0,1,2,3]
labels=['S0 基准','S1 低','S2 高','S3 过载']
arms='G1 G2 G3 G4'.split()
metrics=rows('summary');eff=rows('effects');ch=rows('choices');times=rows('resource_tradeoffs')
prop=rows('representations');atts=rows('attention');margins=rows('margin_summary');read=rows('readout')
ex=rows('cases');sing=rows('single_effects');steps=rows('single')
def result(c,a,h=0):return pick(metrics,case=c,kind=h,arm=a)
def e(c,key,h=0):return pick(eff,case=c,kind=h,contrast=key,metric='J')
def choices(c,h=0):return pick(ch,case=c,kind=h)
def ci(r,n=3):
    return '['+f(r['lo'],n)+', '+f(r['hi'],n)+']' if r['lo'] else '样本不足'
def mdrow(rr):return '| '+' | '.join(str(x).replace('|','&#124;') for x in rr)+' |'
articles=[];md=['# '+FILE,'[PDF 报告](report.pdf) · [数据与复核入口](README.md) · [逐窗对照](tables/windows.csv) · [单步干预](tables/single.csv)']
def page(label,title,lead,ref):
    global body,src
    src=ref
    body=['<header><b>飞机装配　/　云边端计算调度</b><b>HGAT-PPO　　V4.4　·　'+label+'</b></header>',
          '<h1>'+title+'</h1>','<p class="lead">'+lead+'</p>']
    md.extend(['## '+str(len(articles)+1)+'. '+title,lead])
def h(t):
    body.append('<h2>'+t+'</h2>');md.append('### '+t)
def p(t,cls=''):
    body.append('<p class="'+cls+'">'+escape(t)+'</p>');md.append(t)
def fine(t):p(t,'fine')
def box(label,t,alt=False):
    body.append('<aside class="'+('warm' if alt else '')+'"><b>'+label+'</b>'+escape(t)+'</aside>')
    md.append('> **'+label+'**\n>\n> '+t)
def end():
    body.append('<footer><span>'+src+'</span><span>'+f'{len(articles)+1:02}　/　11</span></footer>')
    articles.append('<article>'+''.join(body)+'</article>')
def tab(keys,arr,style='',sep=()):
    ks=keys.split()
    assert all(len(r)==len(ks) for r in arr),(keys,arr[0])
    head='<thead><tr>'+''.join('<th>'+escape(x)+'</th>' for x in ks)+'</tr></thead>'
    tbody=''.join('<tr class="'+('sep' if j in sep else '')+'">'+''.join('<td>'+escape(str(z))+'</td>' for z in r)+'</tr>' for j,r in enumerate(arr))
    body.append(f'<table class="{style}">'+head+'<tbody>'+tbody+'</tbody></table>')
    md.append('\n'.join([mdrow(ks),mdrow([':---']+['---:']*(len(ks)-1)),*[mdrow(r) for r in arr]]))
def chart(file,title,series,legend,fmt=f):
    w=670;H=43+len(series)*54
    low=min(0,min(min(x) for x in series));high=max(max(x) for x in series)
    colors=['#21678c','#bb592c'];x0=97-455*low/(high-low)
    x=lambda v:97+455*(v-low)/(high-low)
    def t(xx,yy,msg,anchor='start',color='#17364d'):
        return f'<text x="{xx}" y="{yy}" fill="{color}" text-anchor="{anchor}">{escape(msg)}</text>'
    z=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{H}" viewBox="0 0 {w} {H}" font-family="Microsoft YaHei,Arial,sans-serif" font-size="13"><title>{title}</title>',t(1,16,title)]
    for j,label in enumerate(legend):
        u=391+j*135
        z.append(f'<rect x="{u}" y="5" width="12" height="11" fill="{colors[j]}"/>'+t(u+18,16,label))
    for i,values in enumerate(series):
        yy=35+i*54
        z.append(t(1,yy+19,labels[i]))
        for j,val in enumerate(values):
            b=yy+j*19
            z.append(f'<rect x="{min(x0,x(val))}" y="{b}" width="{abs(x(val)-x0)}" height="12" fill="{colors[j]}"/>'+t(658,b+11,fmt(val),'end',colors[j]))
    z.append(f'<line x1="{x0}" x2="{x0}" y1="27" y2="{H-5}" stroke="#6c8192"/></svg>')
    data=''.join(z);folder=ROOT/'figures';folder.mkdir(exist_ok=True)
    (folder/(file+'.svg')).write_bytes(data.encode())
    body.append(data);md.append(f'![{title}](figures/{file}.svg)')
page('研究结论','任务—资源匹配能力专项诊断','V4.3 C 组 · 训练种子 42 · 48 窗权重冻结 · 96 个测试输入 · 384 条对照轨迹 · 339 次单步干预','概览　tables/summary.csv · effects.csv · single_effects.csv')
box('瓶颈随负载改变','基准与低负载优先查跨设备资源匹配。高负载下两类决策都有改善空间，资源选择的平均贡献较大。过载时，任务派发先后顺序成为首要限制。')
h('每业务平均综合成本 J　较低为优')
tab('场景 G1原策略 G2双规则 G3只换任务 G4只换资源',[[labels[c],*[f(result(c,a)['J']) for a in arms]] for c in cases])
chart('contributions','相对双规则差距的平均贡献（成本单位）',[[float(e(c,z)['mean']) for z in ['task','resource']] for c in cases],['任务排序','资源匹配'])
fine('G2 先选截止期最早的业务，再选当前任务预计完成最早的合法核。贡献按两种替换顺序等权分配。负值表示该替换在平均意义下增加成本。')
p('S0 只换资源规则，成本从 1.026 降到 0.693。S3 只换任务规则，从 5.804 降到 3.391。两种规则都用时，四个场景的 96 个窗口成本均低于原策略。')
box('优先建议','以负载与候选数量为条件，分开处理任务紧迫性和跨设备完成代价。先验证任务内的资源排序，再验证任务间的派发政策。本轮没有训练新策略。',True)
end()
page('实验方法','怎样分开任务选择和资源选择','沿用冻结的 V4.1 模拟器和 V3.1 E2 网络。只在诊断时指定最终选择的动作，网络输入、注意力、奖励及环境参数均保持不变。','设计　v44/protocol.json · rollout44.py · opportunities.py · branch44.py')
h('相同的输入和起点')
p('C 使用原第 7 列和第 9 列等待时间，训练 48 窗，累计 192 次更新。模型权重文件以 27954214 开头，底层推理权重以 d789f9b7 开头，均按 SHA-256 核对。每个场景使用 4000–4023 号窗口。每窗到达期 10 秒，随后清空积压任务。')
tab('组别 任务选择 核心选择',[
 ['G1','完整联合动作中得分最高的任务','同一联合动作上的核心'],
 ['G2','截止期最早 EDF','预计完成最早 EFT'],
 ['G3','截止期最早 EDF','原图上该任务得分最高的核'],
 ['G4','保留 C 在当前状态提议的任务','预计完成最早 EFT']])
p('EDF 按绝对期限、业务号、任务号排序。EFT 对同一个任务比较传输到齐与队尾释放的较晚时刻，再加计算和出口回传。并列按核号处理。只要可派发就不等待。各组独立运行至结束，后续状态会分化。')
h('怎样计算收益')
p('T 为业务从到达到结果回传的秒数，E 为焦耳，D 为业务时限，p 为优先级权重。超期幅度 U = max(0, T−D) / D。平均业务成本按 J = 2T + 0.2E + 0.4pU 计算。配对单位是同一场景的同一个输入窗口，窗口等权。')
tab('统计量 公式',[
 ['单独替换任务、资源','G1−G3、G1−G4'],
 ['任务平均贡献','(G1−G3 + G4−G2) / 2'],
 ['资源平均贡献','(G1−G4 + G3−G2) / 2'],
 ['交互量','G1−G3−G4+G2']])
p('两项平均贡献之和为 G1−G2。正交互表示单项收益之和超过联合收益。固定种子 42，对 24 个窗口配对重抽 10,000 次，取均值的 2.5% 和 97.5% 分位。区间描述当前实例波动，未校正多重比较。')
fine('按动作统计的比例合并计数，图探针先在状态内平均再按状态等权。单步分层每窗至多抽一次。规则是可实现的比较基准，无法由此给出全局最优上界。')
box('保持对照有效','G3 在原完整状态上只限制最终任务，G4 使用本组当前状态下 C 的任务提议。两者都允许改派后的队列、释放时刻和后续决策自然变化。单步干预则共享直至干预前的全部动作。')
end()
page('配对效应','改变哪一步能降低整窗成本？','下表给出每一项的平均收益、配对 95% 区间和成本改善或变差的窗口数。正值表示节省成本。交互行的正负表示交互方向。','配对明细　tables/paired.csv · effects.csv　　各场景 24 个窗口')
tab('场景 对照 均值 95%区间 正/负',[[labels[c],lab,f(r['mean']),ci(r),r['pos']+' / '+r['neg']] for c in cases for z,lab in [('G1-G3','只换任务'),('G1-G4','只换资源'),('task','任务平均贡献'),('resource','资源平均贡献'),('interaction','交互')] for r in [e(c,z)]],'dense',[5,10,15])
h('贡献大小的直接比较')
tab('场景 任务贡献减资源贡献 95%区间',[[labels[c],f(e(c,'task_minus_resource')['mean']),ci(e(c,'task_minus_resource'))] for c in cases],'dense')
box('为何 S2 需要同时研究两类决策','S2 单独换任务节省 1.055，单独换资源节省 1.338，合计 2.393。一起替换只节省 1.796，两者相差 0.597。当前分配会影响未来的队列和可选动作，不能把两次节省直接相加。')
fine('S2 的贡献差区间靠近零，资源贡献领先的幅度仍有不确定性。S3 任务贡献约占 G1 与 G2 成本差的 77.6%。')
end()
page('资源选择','空闲偏好有多强，代价在哪里？','在 C 的 588,212 次分配中，先比较同设备合法核心，再比较所有合法设备。忙核按派发时队尾尚未释放判断。所有比例使用对应机会合并计数。','资源数据　tables/choices.csv · resource_tradeoffs.csv · behavior.csv')
h('在所选设备内部比较')
tab('场景 同设备多核可选 同设备有更早核 忙闲并存 该设备选忙',[[labels[c],*cells(choices(c),'within_n within_late mixed_n mixed_busy',count)] for c in cases])
p('同设备有多个合法核心的 271,706 次机会中，仅一次有更早替代，时差约 0.41 微秒。V4.3 短预算模型的同设备排队问题，在当前轨迹中已经极少出现。')
h('当最快忙核严格早于全部空闲核时')
tab('场景 机会 仍选空闲 比例 快且不多耗能 平均时差/ms',[[labels[c],count(r['busy_first']),count(r['picked_idle']),pp(r['idle_rate']),count(r['dominated']),ms(r['gap_idle'])] for c in cases for r in [choices(c)]])
fine('时差只在仍选空闲的动作中计算。较快替代核以最早完成、核号最小为准。即时能耗含计算、输入与出口回传，不含后续业务的变化。')
h('存在更早完成的跨设备替代时，逐项比较')
fields='cross_earlier faster_compute shorter_network lower_energy all_three'
tab('场景 机会 计算更快 通信更短 能耗更低 三项均优',[[labels[c],*[count(col(get(times,case=c,kind=0),k).sum()) for k in fields.split()]] for c in cases])
fine('各列可重叠。通信比较并行输入到齐时间加出口回传。三项均优仅指同一个更早完成的替代核同时满足三项严格优势，含等待后的完成时间也更早。')
box('局部匹配仍有改善空间','S0 有 7,353 次选空闲时，最快忙核更早且即时能耗不增加。另有 54,642 次已选空闲核但其他空闲核能更早完成。检查资源匹配时还需覆盖空闲核之间的异构差异。')
fine('当前任务更早完成并不保证系统成本下降。这里的时差没有直接加到业务成本上，见第 9 页的单步检验。')
end()
page('任务选择','期限、剩余裕量和并行路径','期限不同的业务同时可派发时，比较模型是否选择最早期限或最小裕量。均匀参照指在同一状态的就绪任务中等概率选择，已计入并列。','任务数据　tables/behavior.csv · choices.csv · representations.csv')
h('是否存在实际决策空间')
tab('场景 多核可选 多任务可选 多业务仅一核 期限机会 窗口数',[[labels[c],*cells(r,'core task job_one',pp),count(r['deadline_n']),r['deadline_windows']] for c in cases for r in [choices(c)]])
fine('前三列以全部分配为分母。多任务可能来自同一业务。多业务仅一核指至少两项不同业务同时就绪、全系统仅一个合法核心。')
h('在跨业务竞争中是否优先处理紧迫任务')
tab('场景 最早期限 均匀参照 最小裕量 均匀参照值 期限差/ms',[[labels[c],*cells(r,'deadline_hit deadline_uniform slack_hit slack_uniform',pp),ms(r['deadline_regret']) if r['deadline_regret'] else '—'] for c in cases for r in [choices(c)]])
fine('裕量 = 绝对期限 − 当前时刻 − 最快理论计算路径时长。只在候选有差异时计分。期限差为所选业务与最早期限之差。S0 仅 3 窗有机会，S1 无机会。')
p('S3 的最早期限命中率为 7.30%，高于均匀参照 1.64%。在同一核上比较两项不同期限任务，模型平均有 61.71% 的配对给更早任务更高分。能区分部分任务，仍不足以稳定选出最紧急者。')
h('同一业务有多项就绪任务时，是否选择更长路径')
tab('场景 路径不同次数 选最长 均匀参照 平均路径差/ms',[[labels[c],count(r['cp_n']),pp(r['cp_hit']),pp(r['cp_uniform']),ms(r['cp_regret'])] for c in cases for r in [choices(c)]])
fine('路径长度按当前节点至出口最长剩余计算量除以最快设备速度，不包含传输与排队。它是结构上的优先级线索，无法代替调度完成后实际决定完工时间的路径。')
box('分开解释两种排序','S0、S1 对长路径的选择低于均匀参照，S2、S3 则高于参照。EDF 在过载下能显著降低成本，但 EDF 同时改变并列任务的次序，无法把收益全部归因于期限。')
end()
page('业务分层','过载下，T1 和 T3 的瓶颈仍不同','T1 感知与协同决策，期限 100 ms。T2 检测预测或测量解算，期限 500 ms。T3 分析仿真，期限 2,000 ms。每个场景 24 窗。','分业务成本、时间、能耗、超期率及区间　tables/summary.csv · effects.csv')
h('四组成本与两项平均贡献')
tab('业务 G1 G2 G3 G4 任务贡献 资源贡献',[[f'S{c}　T{k}',*[f(result(c,a,k)['J']) for a in arms],f(e(c,'task',k)['mean']),f(e(c,'resource',k)['mean'])] for c in cases for k in (1,2,3)],'dense',[3,6,9])
h('各组超期率与原策略平均响应时间、能耗')
tab('业务 G1 G2 G3 G4 G1响应/ms G1能耗/J',[[f'S{c}　T{k}',*[pp(result(c,a,k)['late']) for a in arms],ms(result(c,'G1',k)['T']),f(result(c,'G1',k)['E'])] for c in cases for k in (1,2,3)],'dense',[3,6,9])
box('同一工况下分开制定研究重点','S3 中任务贡献减资源贡献，T1 为 +2.391 [2.089, 2.699]，T3 为 −0.783 [−0.914, −0.650]。对 T1 优先检验紧迫性排序，对 T3 优先检验算力、传输与排队的权衡。')
fine('各业务先在每窗内部求平均，再按窗等权。T3 的单业务成本高并不意味着其对总体成本差的贡献最大。')
end()
page('图注意力','资源竞争信号能否区分候选核心？','从 C 自身轨迹每窗等概率抽取 24 个有多个合法核的状态，共 2,304 个。每次保留完整图、任务、候选与权重，逐层复算注意力并核对网络输出。','图证据　tables/attention.csv · graph_states.csv · representations.csv · readout.csv')
h('共享的竞争信息能表达什么')
p('同一个状态下，每个合法核心都能接收全部就绪任务，候选掩码的合法列完全相同。任务聚合均值在这些核心间相同。资源图中两合法核的竞争边由共同就绪任务求和，在同一注意力头内理论上是相同的加项。原始属性仍会影响注意力。')
p('将每个合法查询核对全部 34 个键的注意力分布，与该头合法查询核的平均分布比较，计算总变差距离 TV。数值越小，查询核的注意力分布越相似。')
tab('场景 一层TV 二层TV 二层归一熵 原始距离 一层距离 二层距离',[[labels[c],sci(a['l1_rowtv']),sci(a['l2_rowtv']),f(a['l2_entropy']),*cells(r,'raw layer1 layer2',sci)] for c in cases for a in [pick(atts,case=c)] for r in [pick(prop,case=c,group='all')]])
fine('每状态先对核对的相对欧氏距离取均值，再报状态中位数。分母为两向量范数的均值。TV 和熵按头、合法查询核和状态取均值，熵除以 log(34)。')
h('留出窗口中，线性读出能恢复多少资源差异？')
def r2(c,l,k):return f(pick(read,case=c,layer=l,target=k,scale='common')['r2'])
tab('场景 原始队尾 一层队尾 二层队尾 二层速度 二层完成 匹配完成',[[labels[c],*[r2(c,l,'tail') for l in ['raw','layer1','layer2']],r2(c,'layer2','speed'),r2(c,'layer2','finish'),r2(c,'match','finish')] for c in cases])
fine('同状态内去均值。用 4000–4015 拟合固定正则系数 10⁻⁵ 的岭回归，用 4016–4023 检查 R²。每层统一除以拟合集最大列标准差，另存逐列缩放复查。负值表示比预测状态均值更差。')
box('相对差异明显减弱','二层表示中的队尾、速度与预计完成时刻都难以线性恢复。直接匹配特征能较准确地恢复完成时差。竞争信息可能仍反映全局拥塞或核心是否可用，本实验没有证明所有非线性信息消失。')
end()
page('Actor 分析','哪部分输入实际改变了排序？','将每一对候选经过 Actor 的分数差，沿两输入连线拆分到任务向量、核心向量与 9 个匹配值。使用 tanh 割线逐单元分解，三组贡献之和与直接分差核对。','评分数据　tables/graph_pairs.csv · graph_margins.csv · margin_summary.csv')
h('同一任务比较不同核心')
tab('场景 状态数 核对数 核心向量贡献 直接匹配贡献',[[labels[c],r['states'],count(r['pairs']),sci(r['abs_core']),f(r['abs_pair'],5)] for c in cases for r in [pick(prop,case=c,group='all')]])
fine('各组先按通道有符号求和，再取绝对值，状态内核对等权，状态间等权。此时任务向量和图池化向量完全相同。图的共同上下文仍可改变非线性评分的敏感度。')
h('原策略选空闲核，另有严格更早的忙核')
tab('场景 原选减替代 第7列 第8列 第9列 计算时间 输入到齐',[[labels[c],*cells(pick(margins,case=c,code='R'),'score column7 column8 column9 cpu arrival',lambda x:f(x,5))] for c in cases])
fine('每场景 24 个 R 干预状态，表内为有符号平均贡献，列出主要通道。第 7 列空闲时取 max(就绪时刻, 队尾时刻) / 0.2，忙时取 −1。第 9 列为数据到齐后额外等待 / 0.2。')
p('S0 上原选核平均领先 0.67836 分，其中第 7 列贡献 0.67798。该列同时编码忙闲与绝对时间。分差分解能定位当前排序来源，不能单独确定训练过程中偏好形成的原因。')
h('同一核心比较不同期限的任务')
tab('场景 状态数 更早期限得分高 任务向量贡献 直接匹配贡献',[[labels[c],r['states'],pp(r['positive']),f(r['abs_task'],5),f(r['abs_pair'],5)] for c in (0,2,3) for r in [pick(prop,case=c,group='T')]])
fine('每窗最多抽 8 个跨业务竞争状态，每状态最多均匀抽取 256 对不同期限任务。并列容差 10⁻⁷。S1 无跨业务竞争。')
box('两条决策路径不能混为一谈','固定任务后，核心排序的直接分差几乎都来自匹配值。固定核心后，任务编码对跨期限任务的排序仍有可测贡献。两项结论只针对当前冻结模型。')
end()
page('单步干预','局部更早完成，整窗是否获益？','每个窗口、每类有机会时均匀抽取一个动作，固定此前历史，只强制该步，之后恢复 C 至清空。收益为原轨迹成本减干预轨迹成本。不同类别的起点可能重叠。','实验明细　tables/single.csv · single_effects.csv · single_kind.csv')
p('R 更早的忙核替代所选空闲核。I 更早的空闲核替代所选空闲核。U 固定核心优先派发严格更早截止的业务。P 固定业务与核心，改派同业务中最长剩余计算路径的就绪任务。')
def effect_table():
    data=[]
    for code in 'RIUP':
        for c in cases:
            s=get(sing,code=code,case=c,metric='window_gain')
            if not s:continue
            r=s[0];g=pick(sing,code=code,case=c,metric='target_gain')
            data.append([code+'　S'+str(c),r['n'],g['pos'],f(g['mean']),r['pos']+' / '+r['neg'],f(r['mean'],5),ci(r,5)])
    return data
tab('组别 次数 目标改善 目标均益 窗正/负 窗均收益 95%区间',effect_table(),'dense',[4,8,11])
fine('目标为被优先执行的业务，R、I、P 中业务不变。整窗指标为每业务均值。正负次数不含 10⁻⁹ 以内的零变化。S0 的 U 只有 3 窗，未计算区间。S1 无 U。')
box('单步证据的边界','339 次中目标业务改善 210 次，整窗改善 147 次，整窗变差 182 次。108 次目标改善却让整窗变差。R 组 96 次中目标改善 61 次，整窗改善 47 次。所有可计算的整窗区间都跨零。')
p('单步试验只测一次改派后的传播结果，四组试验则在每次决策持续使用指定规则。后者收益明确，不代表每次改动都有利。抽样只覆盖有机会的窗口，不能把各类干预的和当成策略总体平均效应。')
tab('类型 干预次数 目标受益 整窗受益 目标受益但整窗变差',[[code,len(v),sum(col(v,'target_gain')>1e-9),sum(col(v,'window_gain')>1e-9),sum((col(v,'target_gain')>1e-9)&(col(v,'window_gain')< -1e-9))] for code in 'RIUP' for v in [get(steps,code=code)]],'dense')
end()
page('案例复盘','同样是换核，为什么收益会反转？','按干预类型、场景、目标收益为正和整窗收益正负分层，从各指定子集选取整窗绝对变化接近中位数的案例。R 另要求替代核即时能耗不增加。案例用于解释过程。','案例文件　tables/cases.csv · cases/E1.csv 至 E6.csv　　每个文件均含两条完整轨迹')
h('原动作与替代动作')
def action(r,prefix):
    return 'T'+r[prefix+'_kind']+' / '+r[prefix+'_job']+'·'+r[prefix+'_node']+' / '+r[prefix+'_core']
tab('案例 类型 窗口 步号 原业务/节点/核 替代业务/节点/核',[[r['example'],r['code'],r['uid'],r['step'],action(r,'old'),action(r,'alt')] for r in ex])
fine('T 表示业务类型，中间一栏为业务号·节点号。编号均从 0 起。干预后的两个分支按各自的决策步记录，步号相同不代表仿真时刻相同。')
h('把目标收益与其他业务的连带变化分开')
tab('案例 子集数 目标收益 其他业务合计 整窗平均收益 改变动作数',[[r['example'],r['subset'],f(r['target_gain'],5),f(r['other_gain'],4),f(r['window_gain'],6),count(r['changed_actions'])] for r in ex])
box('E1 与 E2　相同的局部优势，不同的后续代价','均从设备 5 的空闲核改到设备 8 的忙核，即时能耗持平。E1 的输入传输覆盖了剩余忙时，计算缩短约 2.75 毫秒，整窗获益。E2 计算缩短约 20.79 毫秒，只需再等约 0.21 毫秒，目标业务获益，但其他业务合计多付 3.368 个成本单位。')
p('E3 在空闲核之间改选，同时降低了当前能耗与整窗成本。E4 保持业务和核心不变，调换同一业务内两个就绪任务，优先处理剩余计算路径更长者，整窗获益。')
p('E5 把唯一一次强制派发从 T3 改给期限更早的 T1，整窗成本降低。E6 在两项 T1 之间优先执行期限更早者，目标收益为 0.476，其他业务合计损失约 72.18。个案无法支持固定的业务优先级。')
md.append(' · '.join(f"[{r['example']} 完整对照轨迹](cases/{r['example']}.csv)" for r in ex))
end()
page('研究决策','六项判断与下一步验证','结论适用于冻结的 C 组、当前 96 个合成输入和指定替代规则。没有新增训练种子，也没有检验未见工况。','版本记录　v44/protocol.json · tables/audit.csv · replay_main.csv · replay_single.csv')
h('1　是否过度偏好空闲资源？')
p('局部决策中存在很强的空闲偏好。17,554 次最快忙核严格领先的机会中，17,510 次仍选空闲。即使替代即时能耗不增加也会发生。单步整窗收益未稳定为正，不能把这些动作一律计为错误。')
h('2　是否充分考虑紧迫程度、关键路径和业务期限？')
p('任务排序有期限倾向，过载时仍不充分。最早期限和最小裕量命中都高于均匀参照，但持续采用 EDF 的改善明显。并行长路径偏好随负载改变，未证实始终优先长路径有益。')
h('3　图注意力是否保留资源差异并辨识竞争？')
p('两层编码后，合法核心间差异大幅收缩，线性读出弱。边项共享同一批就绪任务，尚缺乏区分合法核心间竞争强弱的正面证据。不能排除全局竞争信息的作用。')
h('4　选核主要依靠哪些输入？')
p('同一任务的核心排序主要由直接匹配值拉开分差。在错过更早忙核的抽样中，第 7 列贡献突出。模型对跨任务差异仍使用任务编码。')
h('5　主要瓶颈是什么？')
p('S0、S1 是跨设备匹配，S2 两种决策共同制约且资源贡献更大，S3 是任务派发顺序。T3 在过载时仍以资源选择改善为主。')
box('6　下一阶段最值得开展的创新','优先验证按候选空间分解任务排序与资源评分。保留联合状态，在同任务合法设备之间学习相对完成时差、通信与能耗代价，在多业务竞争时比较期限与剩余裕量。先分别做单因素对照，再检查交互。保留 C、EDF 和 EFT，按负载与业务检验整窗 J 和超期率。',True)
fine('复核覆盖 384 条对照和 339 条干预轨迹，共 4,534,799 次分配。G1 与 V4.3 C 的动作和时间逐项一致，G2 与旧规则成本一致。独立核算的逐窗奖励最大误差 1.82×10⁻¹²。')
fine('5,705 个状态中，Python 与底层评分最大绝对差 6.11×10⁻⁷。70 个首选编号不同，原动作与 Python 最高分的差不超过 3.28×10⁻⁷。主轨迹始终沿用冻结的底层决策。')
end()
assert len(articles)==11
(ROOT/'report.md').write_bytes(('\n\n'.join(md)+'\n').encode())
css=Path(__file__).with_name('report.css').read_text(encoding='utf8')
doc='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>'+FILE+'</title><style>'+css+'</style><body>'+''.join(articles)+'</body></html>'
(ROOT/'report.html').write_bytes(doc.encode())
