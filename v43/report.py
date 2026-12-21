"""Static published interpretation for seed 42, with tables and charts rebuilt from CSV."""
from charts import *
data=rows('analysis/summary');effects=rows('analysis/effects');monitor=rows('analysis/monitor')
paths_data=rows('analysis/path_means');pstat=rows('analysis/fixed_pairs')
fixed=rows('analysis/fixed_policy');ops=rows('analysis/opportunity');reg=rows('analysis/readout')
budget=rows('analysis/validation_endpoints')
aud=rows('test/audit');train=rows('qa/train_replay_48')
def pct(x):
    if x=='':return '—'
    return format(float(x),'.4%' if 0<float(x)<.00005 else '.2%')
def n(x,k=3):return f'{float(x):.{k}f}'
def ms(x,k=1):return n(1000*float(x),k)
def count(x):return f'{int(float(x)):,}'
def fmt(r,keys,digits=3):return [n(r[k],digits) for k in keys.split()]
def sumrow(c,a,k=0):return one(data,case=c,arm=a,kind=k)
def eff(c,code,metric='J',k=0):return one(effects,case=c,kind=k,metric=metric,contrast=code)
def interval(r):return f"[{float(r['lo']):+.3f}, {float(r['hi']):+.3f}]"
def tab(cols,records,style='small',focus=(),sep=()):
    body=''
    for i,cells in enumerate(records):
        assert len(cells)==len(cols.split()),(cols,cells)
        cls='focus' if i in focus else 'sep' if i in sep else ''
        body+='<tr class="'+cls+'">'+''.join('<td>'+str(v)+'</td>' for v in cells)+'</tr>'
    return '<table class="'+style+'"><thead><tr>'+''.join('<th>'+v+'</th>' for v in cols.split())+'</tr></thead><tbody>'+body+'</tbody></table>'
def box(title,p,style=''):
    return f'<aside class="{style}"><b>{title}</b>{p}</aside>'
def note(t):return f'<p class="fine">{t}</p>'
def h(t):return f'<h2>{t}</h2>'
pages=[]
def page(tag,title,lead,body,foot):
    num=len(pages)+1
    pages.append(f'<article><header><span>飞机装配 · 云边端计算调度　/　HGAT-PPO</span><span>V4.3　{tag}</span></header><h1>{title}</h1><p class="lead">{lead}</p>{body}<footer><span>{foot}</span><span>{num:02}　/　10</span></footer></article>')
labels={0:'S0 基准',1:'S1 低',2:'S2 高',3:'S3 过载'}
names={'A':'原特征 · 12 窗','B':'新特征 · 12 窗','C':'原特征 · 48 窗','D':'新特征 · 48 窗'}
models='ABCD'
def coretable():
    a=[]
    for arm in models:
        r=sumrow(0,arm)
        a.append([arm,names[arm],n(r['J']),ms(r['T']),n(r['E']),pct(r['late']),pct(r['unnecessary'])])
    return tab('组别 设计 J↓ 响应/ms 能耗/J 超期率 实际多等',a,'',focus=[min(range(4),key=lambda i:float(a[i][2]))])
page('研究结论','资源状态特征与训练充分性验证',
 '固定种子 42，比较两种资源特征和两个训练预算。每组评估同一批 96 个窗口。',
 box('主要发现','在种子 42 下，原训练预算不足是同设备有空闲核却仍排队的重要原因。仅延长原特征训练，S0 综合成本下降 64.2%。替换第 7 列能缓解短预算下的选忙偏好，但收益随预算和负载改变。')+
 h('基准负载下，四组的业务成本与资源选择')+coretable()+
 note('J 为平均每业务综合成本，越低越好。实际多等指同设备有合法空闲核，但所选忙核在输入到齐后仍需排队，占全部分配的比例。先按窗口计算，再对 24 个窗口等权平均。')+
 paired_cost(effects)+
 h('三项决定后续研究方向的观察')+
 '<ol><li>保留原特征，S0 从 A 到 C 的平均排队从 41.95 降到 6.60 毫秒，响应时间约减半，超期率下降 35.73 个百分点。</li><li>短预算换特征，S0 成本降低 0.287，超期率却上升 1.15 个百分点。长预算换特征，成本反而上升 1.042。两个因素相互影响。</li><li>高负载 S2 下，B 的同设备实际多等比 A 少，成本却高出 2.802。只看忙闲核选择会遗漏任务在派发前的延误。</li></ol>'+
 box('下一阶段建议','保留 C 作后续对照。优先检验跨设备时对空闲核的偏好，以及高负载下任务派发次序对成本的影响。暂缓修改图注意力。','note'),
 '主表　analysis/summary.csv · effects.csv　　基线 e1d1f41　/　审批 7dc8497')
page('实验设计','第 7 列表达什么，训练预算怎样控制',
 '只改任务与计算核的匹配特征第 7 列。资源节点向量、两层图注意力、动作掩码、网络结构、仿真事件、奖励和 PPO 超参数保持原样。',
 h('把派发前后两段时间分开')+
 '<p>t 为当前派发时刻，r 为任务就绪时刻，F 为计算核队尾时刻，d 为输入传输耗时。时间单位为秒，τ = 0.2。第 7 列直接进入联合 Actor，不进入图编码器。</p>'+
 tab('匹配输入 A、C B、D',[
 ['第 7 列','空闲时 max(r,F)/τ，忙时 −1','u / (τ + |u|)，u = min(F−t,d)'],
 ['第 8 列','(t−r+max(0,t−F))/τ','保留原值'],
 ['第 9 列','W/τ，W = max(0,F−t−d)','保留原值']],'')+
 '<p>u 为负时表示已空闲时长，正值表示能被传输覆盖的占用时间。F−t = u + W。若两个忙核均在数据到齐后释放，两者第 7 列相同，剩余排队差由第 9 列提供。新表达在零点连续，也同时改变了数值尺度。</p>'+
 box('同一设备有空闲核，选忙核也可能合理','若输入还需 20 毫秒，忙核 10 毫秒后释放，任务无需额外排队。若要等 50 毫秒才释放，则有 30 毫秒实际排队。两种选择的代价不同。')+
 h('训练与测试的随机种子固定为 42')+
 tab('项目 预定设计',[
 ['原始训练集','S0 的 2000–2011 号窗口，顺序重复四轮，每轮重新采样'],
 ['A、C 共用原特征轨迹','第 12 窗取 A，第 48 窗取 C，分别为 48 和 192 次更新'],
 ['B、D 共用新特征轨迹','第 12 窗取 B，第 48 窗取 D，两个初始网络权重逐项相同'],
 ['验证','S0 的 3000–3005 号窗口，初始及每 4 窗验证一次'],
 ['测试','S0 至 S3 各用 4000–4023 号窗口，共 384 条完整轨迹'],
 ['训练参数','Adam 0.0002，γ = 1，λ = 0.98，裁剪 0.2，价值 0.5，熵 0.01']])+
 '<p>每窗到达期 10 秒，随后清空所有业务。34 个核心，每核最多容纳两项计算。每个训练窗口进行 4 次全窗更新。无合法分配时才推进时钟。两条训练轨迹实际合计 96 窗、384 次更新。</p>'+
 note('原预算复现了 V4.2 种子 42 的 E2 策略。主评估点为第 12、48 窗，两组另存非初始验证最优模型。各预算共享前缀，未作为独立训练重复。'),
 '输入与协议　approval/审批方案.md · analysis/executed.json · stage.py · study.py')
def valtable():
    output=[]
    for row in budget:
        f=row['feature'];ep=int(row['budget']);end=one(monitor,feature=f,episode=ep)
        output.append([('原' if f=='old' else '新')+'特征 '+str(ep)+' 窗',n(row['end_J']),row['best_ep'],n(row['best_J']),pct(end['hit']),pct(end['flip']),n(end['tv'],4)])
    return tab('组别 末点J 最优窗 最优J 命中最早核 改选率 TV',output)
page('训练充分性','验证集成本与固定任务选择的变化',
 '上图比较每个检查点完整运行 6 个验证窗口的平均成本。下图固定 288 个状态和任务，只比较核心排序。横轴均为已训练的完整窗口数。',
 trend(monitor)+trend(monitor,'busy')+
 h('预算末点与各预算内验证最优点')+valtable()+
 note('验证状态取自原特征初始网络的轨迹，每窗抽 48 个多选状态。改选率和 TV 比较当前与前一检查点，分别表示首选核改变的比例和条件概率分布总变差距离。最优点按验证 J 选择，同分取早。')+
 box('如何判断训练充分性','原特征第 12 至 24 窗的验证成本从 2.793 降至 1.087，固定状态选忙比例从 81.94% 降到 0.35%。第 36、40、44、48 窗成本依次为 1.102、1.074、1.059、1.029，趋于平稳，仍有改选。')+
 '<p>新特征末段依次为 1.739、1.465、1.581、2.053。第 48 窗的 6 个验证实例均优于第 12 窗，又均差于第 40 窗。概率变化虽小，首选仍频繁改变，尚无稳定收敛证据。</p>'+
 note('末段均值取第 33–48 窗的训练日志。'+'。'.join(label+'的策略熵 '+n(sum(float(x['train_entropy']) for x in get(monitor,feature=f)[-4:])/4)+'，KL '+format(sum(float(x['train_KL']) for x in get(monitor,feature=f)[-4:])/4,'.2e')+'，裁剪占比 '+pct(sum(float(x['train_clip']) for x in get(monitor,feature=f)[-4:])/4) for f,label in [('old','原特征'),('relative','新特征')])+'。'),
 '训练证据　analysis/monitor.csv · validation_endpoints.csv · training_cycles.csv')
def costtable():
    records=[]
    for c in [1,0,2,3]:
        for label,desc in [('A-B','短预算换特征'),('C-D','长预算换特征'),('A-C','原特征加训练'),('B-D','新特征加训练'),('interaction','交互')]:
            r=eff(c,label)
            records.append([labels[c],desc,('差中差' if label=='interaction' else label),f"{float(r['mean']):+.3f}",interval(r),str(r['positive'])+' / '+str(r['negative'])])
    return tab('场景 配对比较 对比 收益均值 95%区间 正/负窗口',records,'tight',focus=[4,9,14,19],sep=[5,10,15])
page('两因素贡献','训练延长后，换特征的收益是否改变？',
 '同一个输入窗口内比较。成本收益取前组减后组，正值表示后组成本较低。交互量为 (C−D)−(A−B)，正值表示长预算下换特征收益更大。',
 costtable()+
 h('对两种预算、两种特征等权后的平均效应')+
 tab('场景 特征主效应 训练主效应 联合收益A−D',[[labels[c],*[n(eff(c,q)['mean']) for q in ('feature','budget','A-D')]] for c in [1,0,2,3]])+
 '<p>原特征延长训练在 96 个测试窗口中逐一降低成本。S0 换特征的收益从 +0.287 变为 −1.042，交互量为 −1.329。新特征长预算时的表现不能从短预算结果外推。</p>'+
 note('每个场景 24 个输入窗口，按编号共同重抽 A/B/C/D 10,000 次，取均值的 2.5% 和 97.5% 分位。正负窗口以 10⁻⁹ 为容差。区间仅反映当前实例波动，多个次要比较未作多重性校正。'),
 '配对表　analysis/effects.csv · paired_windows.csv　　正值表示降低成本，交互项单独解释')
def localtable():
    data0=[]
    for c in [1,0,2,3]:
        for a in models:
            r=sumrow(c,a)
            data0.append([labels[c]+' '+a,count(r['mixed']),pct(r['same_busy']),pct(r['covered_share']),
                        pct(r['unnecessary']),pct(r['queue_rate']),ms(r['queue'],2),ms(r['gap'],2)])
    return tab('组别 机会数 有机会选忙 选忙免排队 实际多等 排队率 排队/ms 时差/ms',data0,'tight',sep=[4,8,12])
page('选择行为','选忙核、实际排队与最早完成时差',
 '机会数为所选设备同时有合法忙核和空闲核的决策总数。比例按窗口等权，分母为零的窗口不参与该项比例计算。',localtable()+
 note('“有机会选忙”分母为左列所述机会。“选忙免排队”分母为其中实际选择忙核的次数。“实际多等”分母为全部分配数。排队率、平均排队和预计完成时差都对全部分配计，未排队和单选保留零值。')+
 h('同设备的等能耗替代机会　S0')+
 tab('组别 全部分配 机会率 选忙 免排队 多等 条件多等 合并多等 排队P95 时差P95',[[r['arm'],count(r['nodes']),pct(r['opportunity']),*[count(r[k]) for k in ('mixed_busy','covered','miss')],pct(r['conditional_miss']),pct(r['pooled_miss']),ms(r['queue_p95']),ms(r['gap_p95'])] for r in get(data,case=0,kind=0)],'tight')+
 box('怎样解读比例变化','C 的 S0 同设备忙闲并存机会有 98,839 次，均选空闲核。另有 13.25% 的分配选了忙核，发生在所选设备没有空闲替代时。平均完成时差仍为 33.01 毫秒，说明仍有跨设备或同为忙核时的选择差异。')+
 note('条件多等按机会数计。合并多等按总次数计。P95 为每窗第 95 百分位的均值，单位毫秒。最早完成包含出口回传，只用于衡量同任务当前可用替代。策略可能合理地用时间换能耗或未来调度空间。'),
 '原始结果　test/windows.csv · analysis/summary.csv　　时差为所选核相对当前最早核的预计完成延迟')
def pairtable():
    labels={'mixed':'忙闲','double':'双忙'}
    out=[]
    for g in labels:
        for a in models:
            r=one(pstat,arm=a,group=g)
            out.append([labels[g]+a,count(r['states']),count(r['pairs']),*[f"{float(r[k]):.2e}" for k in ('raw','layer1','layer2')],n(r['match'],3),*[f"{float(r[k]):+.2e}" for k in ('score','p6')]])
    return tab('配对 状态 核对数 原始 距离L1 距离L2 匹配距 分差 第7列贡献',out,'tight',sep=[4])
def read(a,k,layer):
    val=float(one(reg,arm=a,target=k,layer=layer)['r2'])
    return n(val,3) if abs(val)<100 else f'{val:.2e}'
def ranks():
    r=[]
    for a in models:
        s=one(fixed,arm=a)
        r.append([a,*[read(a,'tail',l) for l in ['raw','layer1','layer2']],read(a,'wait','layer2'),read(a,'wait','pair9'),pct(s['hit']),ms(s['gap']),pct(s['swap_flip'])])
    return tab('组别 原始F L1的F L2的F L2的W 匹配W 最早命中 时差/ms 互换改选',r,'tight')
page('固定状态诊断','两层图编码后，Actor 怎样区分资源？',
 '复用 A 在 S0 的 1,152 个多选状态。保留原任务、完整图和合法候选，四组在同一状态评分。配对先在状态内平均，再对适用状态等权。',
 paired_rank(pstat)+
 note('图右数字为评分偏向较晚核的比例，并列容差 10⁻⁷。前两类限同设备，忙闲限忙核更晚，双忙限等待不同，预计完成差需超过 10⁻⁷ 秒。跨设备允许能耗、传输、速度不同。')+
 pairtable()+
 note('原始和两层距离为两核向量之差的范数除以平均范数，匹配距为 9 列欧氏距离。分差按晚核减早核，第 7 列贡献由 Actor 沿两输入连线分解。两种距离尺度不同。')+
 h('线性读出的样本外 R² 与固定任务排序')+ranks()+
 note('同状态候选先去均值，窗口 4000–4015 拟合岭回归，4016–4023 评估。F 为队尾时刻，W 为额外等待。互换仅在评分时替换第 7 列，记录首选变化，输入分布会改变。')+
 box('可辨识性与实际选择','A 到 C 的忙闲配对中，第 7 列分差贡献从 +0.250 变为 −0.697，偏晚比例从 95.7% 降至 0。两层后双忙核距离约为 10⁻⁷，但 A、C 的第 9 列仍能区分等待，374 对均偏向更早核。')+
 '<p>负 R² 表示预测差于状态均值。D 的第一层读出受窗口 4016 中一个极端状态影响，改用全层公共尺度后 F 的 R² 为 0.267，第二层仍为 −54.65。读出不稳定，不能单凭距离判定信息消失。</p>',
 '固定图与评分　analysis/fixed_pairs.csv · fixed_policy.csv · readout.csv')
def pathtable():
    ret=[]
    for c in [0,2,3]:
        for a in models:
            r=one(paths_data,case=c,kind=0,arm=a)
            ret.append(['S'+str(c)+' '+a,*[ms(r[k]) for k in ['dispatch','transfer','queue','compute','feedback','T']],n(sumrow(c,a)['cost_U'])])
    return tab('组别 派发前 输入 核排队 计算 回传 总响应 超期成本',ret,'tight',sep=[4,8])
page('补充分析','从业务出口回看，时间花在了哪里',
 '从出口沿实际最晚完成的前驱回溯，每个业务的响应时间可逐项相加。柱长在各场景内比较，时间均为毫秒，最右列为综合成本中的超期项。',
 paths(paths_data)+pathtable()+
 note('路径会随决策变化。派发前指任务就绪到分配的时间，核排队指输入到齐后还要等的时间。这里每项沿路径累计，与第 5 页按全部任务分配取平均的口径不同。')+
 box('高负载下的主要变化','S2 从 A 换到 B，核排队少了约 10 毫秒，派发前等待却增加 392 毫秒。S3 从 A 到 C，总响应减少 1,908 毫秒，其中派发前等待减少 1,873 毫秒。这项分解无法单独归因于排序或选核。')+
 h('最快忙核优于所有空闲核时，C 在 45 个状态中仍全部选空闲核')+
 tab('固定候选集 状态数 A选忙 B选忙 C选忙 D选忙',[[label,one(ops,arm='A',stratum=g)['n'],*[pct(one(ops,arm=a,stratum=g)['busy']) for a in models]] for g,label in [('busy_first','最快忙核更早'),('tie','二者等时'),('idle_first','最快空闲核更早')]],'tight')+
 note('在 1,152 个固定状态中，1,008 个同时有忙核和空闲核，允许跨设备。表中仅统计所选类别，选对类别仍可能错过该类最快核。该分层和路径分解均属事后探索。'),
 '补充表　analysis/path_means.csv · path_effects.csv · opportunity.csv')
def perf(c):
    rows=[]
    for k,tag in enumerate(('总体','T1','T2','T3')):
        for a in models:
            r=sumrow(c,a,k)
            rows.append([tag+' '+a,n(r['J']),ms(r['T']),n(r['E']),pct(r['late']),n(r['U']),n(r['cost_U'])])
    return rows
def loadpage(cases,title,obs):
    l,r=cases
    cell=[]
    for x,y in zip(perf(l),perf(r)):
        cell.append(x[:5]+y[1:5])
    tail=[[x[0],*x[5:],*y[5:]] for x,y in zip(perf(l)[:4],perf(r)[:4])]
    page('业务表现',title,'T1 感知与协同决策，T2 检测预测或测量解算，T3 分析仿真。每个场景 24 个输入窗口。J 为综合成本，T 为每业务响应时间（毫秒），E 为平均能耗（焦耳）。',
       h(f"左列组为 {labels[l]}{'负载' if l!=3 else ''}　｜　右列组为 {labels[r]}{'负载' if r!=3 else ''}")+
       tab(f'业务组 S{l}·J T E 超期率 S{r}·J T E 超期率',cell,'tight',sep=[4,8,12])+
       h('全部业务的超期严重程度')+
       tab(f'组别 S{l}·超期幅度 S{l}·超期成本 S{r}·超期幅度 S{r}·超期成本',tail,'tight')+
       note('超期幅度 U = max(0, T−D) / D，D 为相同单位的业务时限。成本 J = 2T + 0.2E + 0.4pU，式中 T 用秒，p 为业务优先级权重。超期成本先逐业务加权，再求平均。')+
       box('业务间差异',obs),
       '分类型配对　analysis/summary.csv · effects.csv　　窗口内按业务平均，各窗口等权')
loadpage([1,0],'低负载与基准负载的业务结果','S0 短预算换特征，T1 成本从 2.946 降至 2.406，T2 和 T3 均上升。C 的 T2 超期率降到 1.6%，但 T1 仍有 56.6% 超期。S1 的 D 组 T3 超期率为 72.1%。')
loadpage([2,3],'高负载与过载的业务结果','S2 原特征加训练，T1、T2 成本下降，T3 成本却从 6.343 升到 6.836。S3 的 C 组平均成本最低，T1 超期率仍达 95.0%。单靠总体成本不足以判断各类业务能否按时完成。')
def err(records,k):return format(max(abs(float(x[k])) for x in records),'.2e')
def total(records,key):return count(sum(int(x[key]) for x in records))
replay=rows('test/replay')
page('复核与边界','哪些结果经得起复核，哪些仍待验证',
 'A 组复现冻结版本的种子 42。训练与测试使用固定的 114 个输入，文件清单记录了每个窗口及模型的 SHA-256。',
 h('仿真、训练与测试复核')+
 tab('核验项目 复核范围 观察结果',[
 ['环境检查','V4.1 原有 72 项','全部通过'],
 ['原模型对照','第 0、4、8、12 窗展平权重','逐项相同'],
 ['原测试对照','A 组 96 个测试窗口','历史动作一致'],
 ['训练轨迹',total(train,'nodes')+' 次分配','核算最大差 '+err(train,'audit_error')],
 ['测试轨迹',total(aud,'nodes')+' 次分配','非法、依赖、重叠、超容均为 0'],
 ['逐窗奖励','累计奖励与总成本相加取绝对值','测试最大值 '+err(aud,'reward_error')],
 ['测试重放','384 条全轨迹','逐业务成本最大差 '+err(replay,'maxcost')],
 ['固定状态评分','Python 与底层实现','首选不同 '+total(fixed,'disagreements')+' / 4,608，分差 ≤ 1.79×10⁻⁷']])+
 h('一项单精度压力测试超出原定阈值')+
 '<p>在新特征自行生成的 32 状态样本上，稠密与打包实现做 4 次 Adam 更新后，权重均方根差为 1.0724×10⁻⁵，略高于 10⁻⁵。梯度最大差约为 1.49×10⁻⁷，出现接近零的梯度异号。在原样本以双精度重算，权重差降至 1.97×10⁻¹⁴，与浮点归约顺序敏感相符。</p>'+
 '<p>补充检验共用同一批开发状态，原、新特征的单精度差分别为 6.40×10⁻⁶ 和 6.66×10⁻⁶。再沿实际打包训练路径检查 512 个状态、17,745 对候选，Python 和 C 输入逐位一致，4 次更新后权重差为零。保留原超限记录，训练精度与阈值均未调整。</p>'+
 box('结论范围','预算效应只适用于重复相同 12 个训练输入、种子 42 和当前测试集。特征替换同时影响语义、尺度和连续性。跨负载比较不能隔离任务排序、设备选择、核心选择三者的因果贡献。','note')+
 h('后续验证顺序')+
 '<p>以 C 为对照，先在最快忙核更早的状态固定任务，单步换核后沿原策略运行，比较最终成本与能耗。再单独检验高负载下 T1、T3 的派发次序。若仍存在可回收损失且编码读出薄弱，再评估注意力改动。</p>'+
 note('解压后在 HGAT_V43 下执行 python v43/review.py . 可离线复核数表。重跑仿真前按 v43/README.md 从 V4.2 复核包恢复两份原始规格文档。'),
 '核验记录　qa/ · test/audit.csv · test/replay.csv　　实验分支 experiments/v4.3-resource-budget')
assert len(pages)==10
style=Path(__file__).with_name('report.css').read_text(encoding='utf8')
doc='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>V4.3 资源状态特征与训练充分性验证</title><style>'+style+'</style><body>'+''.join(pages)+'</body></html>'
target=root/'报告'
target.mkdir(exist_ok=True)
(target/'V4.3_资源状态特征与训练充分性验证报告.html').write_text(doc,encoding='utf8')
