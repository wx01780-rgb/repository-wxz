"""Build the offline, printable Chinese research report from sealed CSV/JSON tables."""
from pathlib import Path
import math,csv,json
ROOT=Path(__file__).resolve().parent
RUN=ROOT/'runs'
DST=ROOT/'报告'
DST.mkdir(exist_ok=True)
def read(folder,name='summary'):
    return json.loads((RUN/folder/(name+'.json')).read_text(encoding='utf8'))
def rows(folder,name):
    with (RUN/folder/(name+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def table(labels,lines,left=False):
    head=''.join('<th>'+x+'</th>' for x in labels.split('|'))
    cells=''.join('<tr>'+''.join('<td>'+str(a)+'</td>' for a in row)+'</tr>' for row in lines)
    return '<table class="'+('left' if left else '')+'"><thead><tr>'+head+'</tr></thead><tbody>'+cells+'</tbody></table>'
def stats(*items):
    return '<div class="stats">'+''.join('<div><strong>'+v+'</strong><small>'+k+'</small></div>' for v,k in items)+'</div>'
def box(s,warn=False):return '<div class="note'+(' warn' if warn else '')+'">'+s+'</div>'
def lead(s):return '<p class="small">'+s+'</p>'
def sub(s):return '<h2>'+s+'</h2>'
def para(s):return '<p>'+s+'</p>'
def page(i,tag,title,intro,body,foot):
    return f'<article><header><b>HGAT-PPO　/　V3.1</b><span>资源状态与调度　　·　　{tag}</span></header><h1>{title}</h1><p class="intro">{intro}</p>{body}<footer><span>{foot}</span><b>{i:02d}　/　09</b></footer></article>'
def fmt(x,k=2):return f'{float(x):.{k}f}'
def pct(x,k=1):return f'{float(x)*100:.{k}f}%'
def sig(x):
    x=float(x);return '&lt;0.001' if x<.001 else fmt(x,3)
def interval(x):return f'[{float(x["low"]):+.2f}, {float(x["high"]):+.2f}]'
def signed(x):return f'{float(x):+.2f}'
def diff(a,b,k='cost'):return float(means[a][k])-float(means[b][k])
def line(codes):
    raw=rows('lock','curves')
    colors=['#214662','#008172','#b86828','#73539c']
    data=[[float(r['cost']) for r in raw if r['code']==c and int(r['step'])] for c in codes]
    low=math.floor(min(map(min,data))/5)*5
    high=math.ceil(max(map(max,data))/5)*5
    y=lambda v:167-151*(v-low)/(high-low)
    x=lambda a:42+a*63
    svg='<svg viewBox="0 0 650 206" font-size="12" fill="#516875">'
    for v in range(low,high+1,5):
        svg+=f'<path d="M36 {y(v)} H620" stroke="#d6e0e5"/><text x="26" y="{y(v)+4}" text-anchor="end">{v}</text>'
    for a in range(10):svg+=f'<text x="{x(a)}" y="186" text-anchor="middle">{200*(a+1)}</text>'
    for color,l in zip(colors,data):
        pts=' '.join(f'{x(a)},{y(v)}' for a,v in enumerate(l))
        svg+=f'<polyline points="{pts}" stroke-width="2.4" fill="none" stroke="{color}"/>'
        for i,v in enumerate(l):svg+=f'<circle cx="{x(i)}" cy="{y(v)}" r="3" fill="{color}"/>'
    svg+='<text x="325" y="204" text-anchor="middle">梯度更新次数</text></svg>'
    names='　　 '.join(f'<b style="color:{color}">● {c} {names_short[c]}</b>' for c,color in zip(codes,colors))
    return '<figure>'+svg+'<center>'+names+'</center></figure>'
def dot():
    labels=['原图','残差','拼接','门控','动态注意力']
    matrix=[('E0','E2'),('E3','E23'),('E4','E24'),('E5','E25'),('E6','E26')]
    vals=[float(means[c]['cost']) for pair in matrix for c in pair]
    lo=math.floor((min(vals)-.25)/2)*2;hi=math.ceil((max(vals)+.25)/2)*2
    x=lambda v:122+(v-lo)/(hi-lo)*468
    svg='<svg viewBox="0 0 650 226" font-size="13" fill="#335161">'
    for v in range(lo,hi+1,2):svg+=f'<path d="M{x(v)} 12V195" stroke="#dde5e9"/><text x="{x(v)}" y="214" text-anchor="middle">{v}</text>'
    for k,(a,b) in enumerate(matrix):
        y=30+k*37
        p,q=[float(means[c]['cost']) for c in (a,b)]
        svg+=f'<text x="5" y="{y+4}">{labels[k]}</text><path d="M{x(p)} {y}H{x(q)}" stroke-width="3" stroke="#b0c4c7"/>'
        for v,color,z in [(p,'#234665',1 if p>=q else -1),(q,'#008373',-1 if p>=q else 1)]:
            side='start' if z>0 else 'end'
            svg+=f'<circle cx="{x(v)}" cy="{y}" r="5" fill="{color}"/><text x="{x(v)+z*10}" y="{y+4}" text-anchor="{side}" fill="{color}">{v:.2f}</text>'
    return '<figure>'+svg+'</svg><center><b style="color:#234665">● 不加等待</b>　　 <b style="color:#008373">● 加入显式等待</b>　　 横轴为平均综合成本，越低越好</center></figure>'
style="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>HGAT-PPO V3.1 资源状态机理与消融实验报告</title>
<style>@page{size:A4;margin:0}*{box-sizing:border-box}
body{background:#e9eff1;color:#1d3749;font:15px/1.65 "Segoe UI","Microsoft YaHei",sans-serif;margin:0;font-variant-numeric:tabular-nums}
article{width:210mm;height:296.6mm;margin:auto;background:white;padding:12mm 15mm;position:relative;break-after:page}
article:last-child{break-after:auto}header,footer{display:flex;justify-content:space-between;align-items:center;font-size:12px;color:#526b7b}
header{border-top:5px solid #163f5c;padding-top:9px;letter-spacing:.8px}header b{color:#007568}
footer{position:absolute;bottom:10mm;left:15mm;right:15mm;border-top:1px solid #c4d6d8;padding-top:8px}
footer b{color:#164462;font-size:13px}h1{font-size:28px;line-height:1.35;margin:22px 0 10px;color:#113d58}
h2{font-size:18px;color:#134966;margin:17px 0 6px}p{margin:6px 0 10px;text-align:justify}
.intro{color:#13596a;font-size:16px;margin-bottom:14px}.small{font-size:13px;color:#4a6576;line-height:1.63}
.note{background:#eaf6f3;padding:12px 16px;border-left:4px solid #058578;margin:14px 0}
.warn{background:#fcf4e5;border-color:#c47a2b}b{color:#174868}
table{font-size:14px;line-height:1.55;border-collapse:collapse;width:100%;margin:10px 0 12px}
th,td{text-align:right;padding:6px 8px;border-bottom:1px solid #d7e2e6;vertical-align:top}th{background:#1b4864;color:white}
tr:nth-child(odd) td{background:#f2f6f8}td:first-child,th:first-child,.left td,.left th{text-align:left}
.left td:first-child{white-space:nowrap;font-weight:600;color:#175571}.stats{display:flex;background:#f2f7f8;border-block:1px solid #cbdbdf;margin:16px 0 18px;padding:14px 0}
.stats>div{width:33.33%;padding:0 18px;border-right:1px solid #ccdce0}.stats>div:last-child{border:0}
.stats strong{display:block;font-size:31px;line-height:1.4;color:#007769}.stats small{display:block;font-size:13px}
figure{margin:12px 0;border:1px solid #d2dfe4;padding:8px 12px}svg{display:block;width:100%}
center{font-size:13px;color:#425f71;margin:5px auto}a{color:#0c7169;text-decoration:none}
article:is(:nth-of-type(1),:nth-of-type(3),:nth-of-type(9)) .left td{font-size:15px;line-height:1.7;padding:10px}
article:is(:nth-of-type(2),:nth-of-type(3),:nth-of-type(9)) p{line-height:1.8;margin-bottom:14px}
article:is(:nth-of-type(5),:nth-of-type(6)) :is(td,th){padding:3.6px 7px}
article:nth-of-type(5) td:first-child{white-space:nowrap}
@media screen{article{margin:18px auto;box-shadow:0 5px 18px #253d5420}}
</style><body>"""
names_short={'E0':'基线','E1':'并列处理','E2':'显式等待','E3':'残差','E4':'拼接','E5':'门控','E6':'动态注意力',
     'E23':'残差＋等待','E24':'拼接＋等待','E25':'门控＋等待','E26':'动态注意力＋等待','LPGO':'线性引导','ALE':'全本地'}
codes=list(names_short)
means={r['code']:r for r in rows('analysis','means')}
lock=read('lock');chosen=lock['validation_choice']
primary=rows('analysis','primary')
allpairs={(r['a'],r['b']):r for r in rows('analysis','exploratory')}
fact=rows('analysis','factorial')
fixed={r['code']:r for r in rows('fixed','summary')}
mechanism=read('mechanism')
analysis=read('analysis')
blocks=rows('lock','blocks')
pages={}

text5='E2 的时延总和减少 13.95 秒，能耗增加 180.77 焦耳。按当前权重，时延项减少 13.81，能耗项增加 1.81，净成本降幅为 12.00。与 E26 的成本差为 −0.08，配对区间 [−0.42, +0.27]，不足以区分两者优劣。'
text6='E25 优于原模型和单独门控，但 30 例均高于 E2。相对 E2，门控组合节省的能耗折合 1.04 个成本单位，额外时延增加 4.05 个成本单位。两者相抵后成本增加 3.01。'
text7a='E2 的二层 MAE 仍有 0.973 秒，但打分输入 MAE 降至约 0.000071 秒。其对数概率差绝对值中位数从基线的 0 升至 1.384。显式等待把原先无法区分的时间差直接送入了决策头。'
text7b='仅在精确并列时改选较早开工核，E1 判对率升至 94.05%。单独改动态注意力的 E6 判对率仍为 41.43%。E3、E4、E5 也都能正确选核，但在真实调度中的成本各不相同。'
text8='E2 把本地链上排队从 19.27 秒降到 2.77 秒，本地占比从 84.71% 降至 60.42%。E5 虽能在同设备内选对核心，仍把 91.42% 的任务放在本地，本地链上排队达 17.48 秒。区分同机两核只是一个环节，还要看是否把合适的任务分配给其他设备。'
pages[1]=page(1,'结论摘要','HGAT-PPO V3.1 机理与消融实验报告','建议保留原图编码器，将资源额外等待时间作为一个标量直接输入策略网络。该方案 E2 按验证集选定，在 30 个新测试实例中，成本均低于原模型。', 
    stats(('54.79','E0 原模型平均成本'),('42.79','E2 显式等待平均成本'),('21.90%','相对 E0 的平均降幅'))+
    sub('从状态信息丢失到调度成本')+
    table('研究问题|实验结论',[
        ['时间差去了哪里','在共享邻居的两颗忙核间，二层注意力的查询差异被归一化抵消。释放时间差的线性判断从原始输入的 100% 降到 50.48%。'],
        ['只处理并列够不够','精确并列时优先选较早开工核，成本降至 48.50。直接输入等待的 E2 又低 5.71 个成本单位。'],
        ['哪种组合值得保留','五种资源表示在加入等待后平均成本均下降。预先指定的门控加等待组合 E25 为 45.80，比单独显式等待高 3.01。'],
        ['是否超过 LPGO','E2 为 42.79，复现版 LPGO 为 43.20。E2 在 18/30 例胜出，差值的 95% 配对区间为 [−0.97, +0.15]，未能确认有稳定优势。'],
        ['对装配调度的启示','优先保留能决定实际开工时间的信息。区分同一资源组内部的先后与跨工位分配，需要分别验证。']],True)+
    box('<b>主要收益来自时延。</b>　E2 的平均成本差为 −12.00，95% 配对区间为 [−12.89, −11.11]。能耗反而增加，成本下降依赖当前时延与能耗权重。')+
    sub('研究范围')+
    para('包含冻结模型机理验证、10 个训练组、1 个并列处理对照及 2 个基准算法。统一种子 42，共训练 5,000 回合，独立复算 390 条测试轨迹。未以论文绝对数值调参。')+
    lead('第 2–3 页解释机理与设计，第 4–6 页列出选模和成本差，第 7–8 页区分同状态判断与实际队列，第 9 页说明限制及复验入口。'),
    'V3.1　 ·　 预案 da50b8f　 ·　 选模记录 92c95b1　 ·　 分析归档 7531d91')

pages[2]=page(2,'机理验证','可用时间差在哪一层变得难以恢复','冻结 V3.0 第 1,800 步检查点。在相同设备上，选取两个核心都在忙、可用时差超过一微秒且有共享就绪任务的状态，无论模型最后是否选择其中一颗核。', 
    stats(('907 组','训练输入中的探针对照'),('420 组','独立于探针拟合的验证对照'),('0.579 秒','验证集中时差绝对值中位数'))+
    sub('用线性回归读出两核的可用时间差')+
    table('特征位置|平均绝对误差（秒）|R²|方向判对率|近相同比例',
    [[label,fmt(v['mae'],6 if k==0 else 3),fmt(v['r2'],3),pct(v['sign_credit'],2),pct(v['near_equal'])] for k,(label,v) in enumerate(zip(['原始核心向量','第一层图编码','第二层图编码'],mechanism['probe']))])+
    lead('同一时刻每台设备只取编号最小的共享就绪任务。前 12 个训练实例拟合岭回归，5 个原验证实例评分。近相同指两向量各维最大绝对差不超过 10⁻⁶。方向预测为零计半分。')+
    para('始终预测时差为零，平均绝对误差是 0.948 秒。第二层线性探针误差为 0.975 秒，R² 为负，说明它在这批验证状态上无法可靠读出时差。线性探针有表达能力限制，因此还需要直接检查注意力运算。')+
    sub('为什么可用时刻不同，输出却几乎相同')+
    para('在同一注意力头中，若两颗核共享邻居和竞争边特征，打分可写成 LeakyReLU(uᵢ + vⱼ + eᵢⱼ)。若两行全部有效输入落在同一线性段，查询项 uᵢ 只给整行增加常数。逐行 softmax 会抵消该常数，两个核心收到相同的邻居加权和。')+
    para('第一层满足上述充分条件的受检头占 85.24%，第二层达到 100%（420 组 × 4 头）。显式重建的注意力输出与原网络一致。第二层没有直接传递原始核心特征，八维配对又对两颗忙核给出相同输入。')+
    box('<b>边界</b>　这些证据定位了当前权重、核心图和双忙状态下的具体机制。它们没有证明所有图网络都会出现这一现象，也不代表图的层数是唯一原因。')+
    lead('相对距离中位数从原始输入 2.37×10⁻² 降到一层 4.48×10⁻⁸、二层 1.35×10⁻⁸。原始向量的余弦相似度中位数本就为 0.99889，单看余弦容易忽略这次变化。'),
    'mechanism/pairs.csv　 ·　 probes.csv　 ·　 probe_predictions.csv')
pages[3]=page(3,'受控干预与实验设计','把编码、打分和并列选择分开检验','把一颗忙核的可用时刻单独延后 2 秒，420 组验证状态的两核相对对数概率变化均小于 10⁻⁶。另一项干预单独交换物理核对应的编号，只有 48 组仍选中原来的物理核。', 
    para('原模型在这 420 组比较中出现 368 次精确并列。交换标签时，输入特征随物理核一起移动。按原顺序取第一个最大值会在并列时改变被选中的物理核。以上实验限定同一任务下的两颗核，不改变回放轨迹。')+
    sub('拆分为五种资源表示与两种等待输入')+
    table('原组 / 加等待|资源表示干预|参数量（原组 / 加等待）',[[a+' / '+b,label,f"{int(means[a]['parameters']):,} / {int(means[b]['parameters']):,}"] for a,b,label in [
        ('E0','E2','原两层核心注意力'),('E3','E23','九维核心向量投影后与二层输出相加'),
        ('E4','E24','九维原始核心特征直接拼接到 Actor'),('E5','E25','门控融合原始投影和二层输出'),('E6','E26','资源图改用带竞争边的动态注意力')]],True)+
    para('等待输入只增加一个标量。先取任务上传完成时刻与最晚前驱数据到达时刻的较大值，记为数据就绪时刻。额外等待量为 max(0, 核可用时刻 − 数据就绪时刻)，单位为秒。该量只使用当前已知计划，不访问后续动作。')+
    para('E1 不重训，沿用 E0 的权重。仅当任务和设备相同、对数概率精确并列且处于最大值时，改选实际开工最早的核心。其余策略均按原贪心规则执行。')+
    sub('怎样控制比较条件')+
    para('每个训练组使用种子 42 和相同的 500 个训练输入。每回合 80 步，4 次全轨迹 PPO 更新。学习率 0.0002、折扣 0.99、GAE 参数 0.98、裁剪阈值 0.2。新增 Actor 输入列权重初始为零，共享参数沿用相同初始化流。')+
    lead('残差与门控同时影响策略和价值网络，直接拼接仅影响 Actor。E6/E26 在向量激活后投影并加竞争边偏置，属于带边的 GATv2 式变体。参数量没有强制配平，不能把组间差异全部归因于表征能力。'),
    '01_机理验证预案.md　 ·　 02_实验协议.md　 ·　 mechanism/counterfactual.csv')
pages[4]=page(4,'训练与选模','验证集决定使用哪个检查点','训练期间每 200 步评估相同的 5 个验证实例。排除初始化，取验证成本最低的检查点，若完全相同则取最早一步。全部模型锁定后，才在新测试集上计算成绩。', 
    line(['E0','E2','E5','E25'])+
    lead('纵轴为验证平均综合成本。图示预先指定的组合及三个对照，全部 10 组历史曲线均归档。')+
    table('训练组|最佳步数|验证最低|末步验证|首 50 回合成本|末 50 回合成本',
      [[c+' '+names_short[c],means[c]['best_step'],fmt(means[c]['validation']),fmt(next(r['cost'] for r in rows('lock','curves') if r['code']==c and r['step']=='2000')),
      *[fmt(r['cost']) for r in blocks if r['code']==c and r['first'] in ('1','451')]] for c in codes if c not in ('E1','ALE','LPGO')])+
    box(f'<b>按验证均值选择</b>　{chosen}（{names_short[chosen]}）的验证均值最低，为 {fmt(means[chosen]["validation"])}。这里只用验证结果选择候选，后面的 30 个新实例用于估计效果。')+
    lead('E0 重训的 500 条动作序列与 V3.0 逐条一致，11 个验证均值一致。E1 使用 E0 选定权重，验证均值为 '+fmt(means['E1']['validation'])+'。'),
    'lock/curves.csv　 ·　 blocks.csv　 ·　 models.csv　 ·　 checkpoints.csv')

pages[5]=page(5,'新实例配对结果','同一批输入上的成本、时间与能量','保持每车 16 个节点、5 车、5 边缘服务器和 1 云端。对每个新输入，所有方法共用可行性约束和能量模型。综合成本为 0.99 × 各车时延总和 + 0.01 × 各车能耗总和。', 
    table('方法|成本 ± 标准差|时延/秒|能耗/焦耳|本地|边缘|云端',
    [[c+' '+names_short[c],fmt(means[c]['cost'])+' ± '+fmt(means[c]['cost_sd']),fmt(means[c]['delay']),fmt(means[c]['energy'],1),pct(means[c]['local']),pct(means[c]['edge']),pct(means[c]['cloud'])] for c in codes])+
    lead('每行 30 例、2,400 个决策。各资源比例因四舍五入可能不恰好等于 100%。E1 是精确并列处理，LPGO 是 V3 复现版线性规划引导的贪心调度，ALE 是全本地执行。')+
    sub('时延与能耗分别贡献了多少')+
    table('比较（左减右）|加权时延差|加权能耗差|成本差|较低成本例数',[[a+' − '+b,signed(r['delay_part']),signed(r['energy_part']),signed(r['mean']),r['wins']+' / 30'] for a,b in [('E1','E0'),('E2','E0'),('E25','E0'),(chosen,'LPGO')] for r in [allpairs[a,b]]])+
    para(text5)+
    lead('此页测试样本与 V3.0 的 30 个样本不同，必须在本页同批输入内比较，不能拿新模型成绩直接减去历史 53.50。'),
    'holdout/scores.csv　 ·　 analysis/means.csv　 ·　 analysis/paired_costs.csv')
pages[6]=page(6,'组合消融','显式等待在不同资源表示下的效果','每行只改变是否把当前分配的额外等待秒数送入 Actor。表中成本差为加入等待组减去对应的无等待组，负值表示成本下降。',dot()+
    table('等待组 − 原组|平均成本差|95% 配对区间|胜出例数|交互差',[[r['plus_wait']+' − '+r['plain'],signed(r['mean']),interval(r),r['wins']+' / 30','—' if i==0 else signed(r['interaction'])] for i,r in enumerate(fact)])+
    lead('交互差是该行等待效应减去 E2 − E0 的效应。正值表示加入等待的降本幅度减小，负值表示降本幅度增大。组合是否有额外收益，还需直接和单因素比较。')+
    sub('预先指定的门控加等待组合')+
    table('主要比较|成本差|95% 配对区间|Holm 校正 p|胜出例数',[[r['a']+' − '+r['b'],signed(r['mean']),interval(r),sig(r['holm']),r['wins']+' / 30'] for r in primary])+
    para(text6)+
    lead('配对单位为独立场景输入，n=30。区间按双侧 t 分布计算，未经同时区间调整。主要三项 p 值使用 Holm 校正。其他比较属于探索性分析。'),
    'analysis/primary.csv　 ·　 factorial.csv　 ·　 exploratory.csv')
pages[7]=page(7,'表示与决策','能读出时间差，并不保证会按时间差选核','把各组已选策略放回相同的 420 组双忙状态。线性探针重新在同一批训练输入上拟合。比较同一任务的两颗核心，外部环境和队列不随策略改变。', 
    table('组别|二层 MAE|打分输入 MAE|精确并列|选较早开工核|换号后同核',
    [[c,fmt(fixed[c]['c2_mae'],3),fmt(fixed[c]['actor_mae'],6),pct(fixed[c]['tie']),pct(fixed[c]['earlier']),pct(fixed[c]['same_physical'])] for c in list(fixed)])+
    lead('MAE 以秒计。二层指原始图聚合输出，打分输入指实际送入 Actor 的整条向量。比较可开工先后的样本为 '+fixed['E0']['comparable']+' 组。换号时同步置换核心及所有对应配对特征，统计仍选择相同物理核的比例。E1 的原始并列率与 E0 相同。')+
    sub('如何判断信息从哪里传到了策略')+
    para(text7a)+para(text7b)+
    box('直接输入等待量或原始向量会给 Actor 一条绕开图聚合的信息路径。即使打分输入能恢复时差，也不能由此声称第二层注意力本身已经恢复了区分能力。')+
    lead('每个状态只比较同设备下的同一任务。大量样本来自相同实例且前后相关，表中比例是描述性统计，不使用 420 作为总体显著性检验的样本量。'),
    'fixed/probes.csv　 ·　 fixed/pairs.csv　 ·　 fixed/summary.csv')
pages[8]=page(8,'实际轨迹与计算开销','排队时间怎样影响任务完工','把每个策略放回自己形成的队列。对每车最晚回传的出口任务，沿最晚完成的前驱回溯，逐段累计数据就绪后到核心真正开工前的排队时间。', 
    table('组别|每任务等待/秒|本地链上排队/秒|可更早开工/次|端到端耗时/毫秒',
        [[c,fmt(means[c]['avg_wait'],3),fmt(means[c]['local_queue']),fmt(means[c]['earlier_available'],1),fmt(means[c]['median_ms'],1)] for c in codes])+
    lead('每任务等待使用所有任务。链上排队为每个实例中各车制约完工依赖链的本地排队总秒数。可更早开工是同机存在另一颗核心可让当前任务更早开工的平均次数，每例 80 次决策。')+
    sub('队列是否得到改善')+para(text8)+
    box('冻结状态只衡量当下能否区分两颗核。真实轨迹的工序顺序、设备选择与队列会随动作改变。两类指标不能直接等同，单次等待差也不能直接累加成可节省的总工期。')+
    lead('端到端耗时是每次 80 决策回放耗时的中位数，包含环境、动作计算和结算，LPGO 含 LP 求解。三进程并行，PyTorch 各用单线程，轮换执行顺序。该指标只表示本机观测，不作为严格速度排名。'),
    'holdout/actions.jsonl　 ·　 holdout/scores.csv　 ·　 analysis/means.csv')

pages[9]=page(9,'研究边界与复查','结论适用到哪里','本次只检验 V3.0 默认规模、固定种子和给定物理模型。设备选择与排队机制提供了可检验的解释，尚未将这些结果外推到飞机装配生产线。', 
    sub('进入工业场景前的三个验证条件')+
    table('问题|建议验收方式',[
    ['资源是否可互换','固定待加工工序，只调换能力相同的工位编号。检查物理派工是否稳定，并核对设备、人员和工装各自的最早可用时刻。'],
    ['等待从何时开始','先重建物料、工艺前置与工位日历共同决定的开工时刻，再区分资源排队和物料等待。不要把车联网传输直接视为搬运。'],
    ['收益能否重复','另行开展多训练种子、不同规模和真实工单的独立评估。当前区间反映固定模型间的实例差异，不包含训练随机性。']],True)+
    sub('复查与数据来源')+
    para('训练沿用 V3.0 的 500 个输入。新测试使用图槽 1900–1929 的第 16–20 张图和 PCG64(42) 的第 5001–5030 个跳跃子流。先复建旧测试集，30 例输入摘要全匹配。新输入未复用旧槽位，也未发现相同的单图位模式。')+
    para('10 个模型共 5,000 回合、20,000 次更新和 110 个权重文件。E1 复用基线权重。每个检查点均核对元数据、权重及 SHA256。13 种条件共回放 390 条测试轨迹。按原始输入另算时延与能耗，最大绝对差为 '+format(float(read('holdout')['physical_error']),'.2e')+'。')+
    para('机理、训练、模型锁定、配对测试及分析分别在 runs 下保留运行清单、完整提交号和文件摘要。备份恢复报告、提交历史和交付清单位于压缩包根目录或 git 目录。')+
    box('初版自动检查曾把等待组合与循环中的上一组网络误配。按编码器类型匹配后，10 组初始化与梯度检查通过。首次测试导出因基准实例编号重复传入而中断，修正记录格式后按原清单重放。两次记录均保留，未改变训练、选模或评分规则。')+
    lead('依据为用户提供的 Wu 等原论文（DOI 10.1109/JIOT.2025.3549441）、V3.0 源码和诊断归档。V3.1 的状态干预、对照和显式等待输入是本次实验选择，不能视为原作者实现。'),
    '原复现 801a359　 ·　 原诊断 e35c900　 ·　 V3.1 分支 experiments/hgat-ppo-v3.1')
assert set(pages)==set(range(1,10))
(DST/'HGAT-PPO_V3.1_机理与消融实验报告.html').write_text(style+'\n'.join(pages[k] for k in range(1,10))+'</body></html>',encoding='utf8')
