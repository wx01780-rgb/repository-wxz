"""Export offline report with embedded scenario comparison and sample decision explorer."""
import csv,json
from pathlib import Path
from html import escape as esc
H=Path(__file__).resolve().parent
OUT=H/'报告'
OUT.mkdir(exist_ok=True)
def rows(name):
    with (H/'runs'/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))
def n(row,k,d=3):return f'{float(row[k]):.{d}f}'
def pc(row,k,d=1):return f'{float(row[k]):.{d}%}'
def table(head,data,highlight=()):
    return '<table><thead><tr>'+''.join('<th>'+c+'</th>' for c in head.split('|'))+'</tr></thead><tbody>'+''.join(
        ('<tr class="hi">' if r[0] in highlight else '<tr>')+''.join('<td>'+str(c)+'</td>' for c in r)+'</tr>' for r in data)+'</tbody></table>'
def block(title,inner):
    return '<h2>'+title+'</h2>'+inner
def call(t,z):
    return f'<aside><b>{t}</b><div>{z}</div></aside>'
def page(code,title,caption,body,src):
    k=len(pages)+1
    pages.append(f'<article><header>航空制造计算调度研究<span>HGAT-PPO &nbsp; / &nbsp; V4.0 &nbsp; · &nbsp; {code}</span></header><h1>{title}</h1><p class="lead">{caption}</p>{body}<footer><span>{src}</span><b>{k:02d} &nbsp; / &nbsp; 07</b></footer></article>')
pages=[]
cfg=json.loads((H/'protocol.json').read_text(encoding='utf8'))
arms=cfg['arms']+cfg['baselines']
data=rows('stats/metrics')
m={(x['case'],x['method']):x for x in data}
t={(x['case'],x['method'],x['kind']):x for x in rows('stats/by_type')}
pairs=rows('stats/paired')[:6]
s0=data[:7]
split=rows('split/summary')
labels=['业务适配','普通微调','去等待量','从头训练','直接迁移','最早截止','最早完成']
def bars():
    lines=''
    for x,lab in zip(s0,labels):
        fill='teal' if x['method'] in ('COLD','ADAPT') else 'ink' if x['method'] in ('EDF','EFT') else 'muted'
        lines+=f'<div class="bar"><span>{lab}</span><div><i class="{fill}" style="width:{float(x["J"])*60:.3f}%"></i></div><b>{n(x,"J",4)}</b></div>'
    return '<div class="bars">'+lines+'</div>'
page('研究结论','飞机装配云边端计算调度','第一阶段适配研究 &nbsp; / &nbsp; 改进型 HGAT-PPO 在五类装配计算业务中的表现',
'''<section><strong>保留显式等待量，下一步先改进选核。</strong>
<p>使用 V3.1 E2 作为研究基础。任务图与资源图共同编码，每次选择一个就绪任务和一个合法计算核。研究指标覆盖结果回传时间、能耗和优先级加权超时。</p></section>'''
+block('基准场景的平均业务成本 J &nbsp; · &nbsp; 越低越好',bars())+
'''<p class="note">24 组配对实例，每组各含 5 类业务。每个模型只用一个训练种子。条形起点为 0。</p>
<div class="duo"><div><b>7.99%</b><p>在迁移微调组，保留显式等待量相对去掉它的成本降幅。24 组中有 23 组更低。</p></div>
<div><b>53.68%</b><p>另取 24 组新输入，保留模型选任务、改用最早完成选核后的成本降幅。能耗同时上升 15.93%。</p></div></div>'''
+call('直接迁移仍有明显差距','业务适配模型的成本为 1.4289。同结构从头训练为 1.2071，最早完成规则为 0.6121。下一轮应把结构选择和旧权重迁移分开验证。')
+'''<p class="note">本报告使用工程背景与合成负载。数值不代表生产线实测性能，也不能用于确定控制周期或安全边界。</p>''',
'数据源 &nbsp; runs/stats/metrics.csv &nbsp; · &nbsp; runs/split/summary.csv')

page('场景定义','一次装配业务何时算完成','从源端释放数据开始计时，直到所有出口结果传回源端。调度对象是计算任务及其数据依赖。',
block('五个典型源端及计算链',table('工艺位置|业务|计算依赖示意|输入 / 回传 MB',[
['部件定位对接','T1 感知融合','预处理 → 融合 → 状态估计','0.8 / 0.04'],
['组件柔性装配','T2 视觉检测','预处理 → 特征 → 识别 → 判定','4.0 / 0.10'],
['光控质量测试','T3 测量解算','配准 → 位姿 → 偏差评估','3.0 / 0.12'],
['线边仓储配送','T4 协同决策','状态 → 路径分析 → 冲突 → 分配','0.3 / 0.05'],
['结构总装','T5 分析仿真','初始化 → 并行仿真 → 融合 → 预测','2.0 / 0.50']]))+
'''<p class="note">每个入口、出口分别使用表内数据量。图内按前驱依赖推进，五类图独立释放。源端映射和数值均为建模假设。图中步骤可并行或分层展开。</p>
<div class="flow"><span>5 个源端<br><b>10 核</b></span><em>↔</em><span>5 个边缘设备<br><b>20 核</b></span><em>↔</em><span>1 个云设备<br><b>4 核</b></span></div>
<p>端侧限于业务源端。允许卸载的步骤可选择边缘或云。每核至多有两个未完成任务，按承诺顺序执行。只有没有合法动作时，环境才推进到下个事件。策略只能看到已释放的业务。</p>'''
+block('同一个决策如何影响时间、能耗和超时',
'''<section class="formula">开始时间 = max(输入到齐时间, 核心队尾时间)<br>J = 0.4 × T / 5 + 0.2 × E / 80 + 0.4 × p × max(0, T − D) / D</section>
<p>T 是业务耗时（秒），E 是计算和发送能耗（焦耳），p 是业务优先级，D 是相对时限（秒）。D 按乐观计算关键路径乘类型系数生成。对跨设备数据计入固定时延与传输时间，允许并发，不模拟带宽争用。程序假定已经部署。</p>''')
+call('工程证据的使用边界','业务背景来自《系统总体架构及功能设计》《飞机装配工艺及业务流程》及设备资料。资源参数沿用 V2 合成配置。设备指标未直接换算为任务时限，工作范围排除物理排产与设备闭环控制。'),
'建模依据 &nbsp; 01_场景定义与预案.md &nbsp; · &nbsp; protocol.json &nbsp; · &nbsp; configs/default.yaml')

page('适配与验证','保留 E2 的结构，独立比较权重来源','双图两层四头编码器与 PPO 沿用 V3.1。显式等待量表示输入到齐之后还要等多久才能获得该核。',
block('四组训练只使用基准场景 S0',table('代号|初始权重|显式等待量|新增业务输入|入选回合',[
[arm,'随机初始化' if arm=='COLD' else 'E2 第 2000 步','置零' if arm=='NO_WAIT' else '保留','无' if arm=='PLAIN' else '10 维',
json.loads((H/'runs'/arm/'summary.json').read_text())['selected']['episode']] for arm in cfg['arms']],['ADAPT']))+
'''<p>新增输入由五类业务标记、优先级、剩余时限、关键路径余量、候选核预计余量和加权超时风险组成。只扩展策略打分层，新增权重初始为零。NO_WAIT 仍保留其他时间线索，测量的是独立等待量的增量作用。</p>'''
+block('各检查点验证成本 &nbsp; · &nbsp; 每列使用相同 6 组实例',table('代号|初始化|第 24 回合|第 48 回合|第 72 回合|第 96 回合',[[a]+[n(x,'mean_J',4) for x in rows(a+'/curve')] for a in cfg['arms']],['COLD']))+
'''<p>训练使用 96 个独立输入，每回合更新 4 次。学习率 0.0002，折扣因子 1，GAE 系数 0.98。各组从训练后四个检查点中按最低验证成本选取，初始模型仅作记录。FROZEN 单独评估直接迁移。</p>'''
+call('验收与对照','两张三节点图的手算平均成本 0.38178125 与仿真一致。未来业务释放前的观测一致，新增列零初始化保留 E2 打分。七种方法共完成 1,176 条主测试轨迹和 94,493 次分配，独立回放最大绝对误差低于 2 × 10⁻¹³。')
+'''<p class="note">EDF 先按业务绝对截止时刻，再按候选预计完成时间排序。EFT 对调这两个排序键。预计完成时间包含出口回传。规则与模型共享就绪条件、核心限制和信息边界。</p>''',
'运行记录 &nbsp; runs/checks &nbsp; · &nbsp; runs/lock/models.csv &nbsp; · &nbsp; runs/test/summary.json')

def pv(x):
    f=float(x)
    return '&lt;0.0001' if f<.0001 else f'{f:.4f}'
page('主比较','业务特征尚未带来稳定收益','预先指定的比较对象为 ADAPT。所有方法在相同的 24 组 S0 实例上测试，模型以最大对数概率选择动作。',
block('时间、能源与时限的取舍',table('方法|成本 J|均时 s|P95 s|能耗 J|超时率|高优先级超时',[[x['method'],n(x,'J',4),n(x,'T',2),n(x,'P95',2),n(x,'E',2),pc(x,'late'),pc(x,'high_late')] for x in s0],['ADAPT','EFT']))+
'''<p class="note">P95 汇总每种方法的 120 个业务耗时。高优先级为 T1、T3 共 48 个业务。EDF 与 EFT 在 S0 的 24 条决策序列逐步相同，不能当作两份独立证据。</p>'''
+block('ADAPT 减去各对照 &nbsp; · &nbsp; 负差表示 ADAPT 成本更低',table('对照|相对差|平均差|平均差 95% 区间|胜 / 平 / 负|校正 p',[
[r['ref'],f"{float(r['relative']):+.2%}",n(r,'delta',4),f"{n(r,'low',4)} 至 {n(r,'high',4)}",f"{r['wins']} / {r['ties']} / {r['losses']}",pv(r['holm'])] for r in pairs],['NO_WAIT','COLD']))+
'''<p class="note">相对差按均值比计算。按实例做双侧配对 t 检验，六项 p 值使用 Holm 校正。区间是逐项未校正的配对差区间。单个模型种子的区间只描述实例差异。</p>'''
+call('如何解释结果','ADAPT 和 PLAIN、FROZEN 的成本差异均未达到显著水平。去掉显式等待量会增加成本。新场景从头训练的成本更低，但能耗更高。当前结果支持继续研究等待信息和选核机制。'),
'统计表 &nbsp; runs/stats/metrics.csv &nbsp; · &nbsp; runs/stats/paired.csv &nbsp; · &nbsp; runs/stats/differences.csv')
lb=rows('stats/lower_bounds')
def stress(c,desc):
    bounds=[r for r in lb if r['case']==c]
    return [c,desc]+[n(m[c,a],'J',4) for a in ('ADAPT','COLD','EFT')]+[pc(m[c,'ADAPT'],'late'),f"{sum(int(x['impossible']) for x in bounds)} / {len(bounds)}"]
page('压力场景','先区分任务过期与调度损失','以下比较只用于探索。七个场景使用同一组实例编号，限制变化会影响任务时限，场景之间不能合并计算样本量。',
block('各场景平均成本、ADAPT 超时率与理论上不可按时完成的业务',table('编号|变化|ADAPT|COLD|EFT|超时率|必超时数',[
stress('S'+str(i),x) for i,x in enumerate(['五类各 1 图','相对时限 × 0.65','到达尺度 2 → 0.4 s','速率减半','五类各 2 图','限端概率 15% → 40%','每核仅 1 个任务'])],['S0','S1']))+
'''<p class="note">放松排队、资源冲突及前驱放置一致性约束，在所有合法核心间逐节点传播最早可能完成时间，含输入和回传。若所得下界已超过 D，则在当前仿真下必超时。下界未超时不能保证可行。</p>'''
+block('基准场景中每类业务的超时率',table('业务|平均 D 秒|ADAPT|COLD|EFT|下界超过 D',[
[k+' '+v['name'],n(t['S0','ADAPT',k],'mean_D',2)]+[pc(t['S0',a,k],'late') for a in ('ADAPT','COLD','EFT')]+[str(round(float(t['S0','ADAPT',k]['lower_infeasible'])*24))+' / 24'] for k,v in cfg['profile'].items()],['T1 多源感知融合','T3 测量解算']))+
'''<p>紧时限下至少有 32 个业务无法按时完成。对 T1、T3 应先核对工位触发、传输、回传和实测期限。S6 中候选核均为空闲，额外等待量恒为零，训练所得权重仍有差异。</p>'''
+call('S5 有联动变化','限制可卸载范围会改变乐观关键路径，平均 D 从 13.48 秒变为 22.92 秒。S5 超时率降低不能归因于增加端侧限制。下轮应单独冻结期限重做这一项。'),
'探索数据 &nbsp; runs/stats/by_type.csv &nbsp; · &nbsp; runs/stats/lower_bounds.csv &nbsp; · &nbsp; runs/stats/metrics.csv')

def costchart():
    def line(v):
        return '<div class="bar"><span>'+v['method']+'</span><div>'+''.join(f'<i class="{color}" style="width:{float(v[k])*66}%"></i>' for color,k in [('ink','Tcost'),('teal','Ecost'),('rust','Dcost')])+'</div><b>'+n(v,'J',4)+'</b></div>'
    return '<div class="bars">'+''.join(line(x) for x in [s0[0],s0[3],s0[6]])+'</div>'
page('补充诊断','选核比改变任务顺序更值得优先验证','主分析结束后，另取 640000 至 640023 共 24 个新实例。固定 ADAPT 权重，分别替换任务选择和核心选择，未再训练或调参。',
block('四组策略的重新调度结果',table('任务选择|选核方式|成本 J|均时 s|能耗 J|超时率|端侧占比',[
['联合模型' if r['mode'][0]=='A' else 'EDF 任务','模型评分' if r['mode'][1]=='A' else '最早完成',n(r,'J',4),n(r,'T',2),n(r,'E',2),pc(r,'late'),pc(r,'terminal')] for r in split]))+
'''<p>每一步先用模型联合打分选中的任务，或用 EDF 选中的任务，再在该任务的合法核心里按模型评分或最早完成选核。每次分配都会改变后续状态。两端对照分别与原 ADAPT、EDF 逐动作一致。</p>
<div class="duo"><div><b>24 / 24</b><p>保留模型选任务、按最早完成选核，全部实例的成本下降。均时缩短 5.94 秒，平均能耗增加 10.92 焦耳。</p></div>
<div><b>3.09%</b><p>仅替换任务选择时的平均成本降幅，16 组改善，8 组变差。两种替换影响明显不同。</p></div></div>'''
+block('回到主测试集，S0 成本差主要来自时间和超时',costchart()+
'''<p class="note"><strong style="color:#163957">■ 耗时</strong>　<strong style="color:#09796d">■ 能耗</strong>　<strong style="color:#bd572e">■ 加权超时</strong>　各色段为归一化加权贡献，数值是三项之和。</p>''')
+call('关键行为线索','在补充样本中，当边缘或云存在合法选择时，模型平均仍有 59.0% 的决策选择端侧。对同一任务，所选核的预计完成时刻平均比最快合法核晚 0.842 秒。该差值描述单步机会，不能直接累加为业务延迟。')
+'''<p class="note">此项为事后诊断，只针对当前迁移模型。0.6241 与规则 0.6253 的微小差异不能证明学习选任务带来优势。</p>''',
'独立样本 &nbsp; runs/split/episodes.csv &nbsp; · &nbsp; runs/split/summary.csv &nbsp; · &nbsp; runs/split/rule_check.csv')
page('下一轮计划','从两条可追溯的业务链开始标定','建议以部件对接的多源融合和光控测试的测量解算作为首批对象，分别覆盖小数据紧时限与多阶段测量计算。',
block('现场先补四类可核验数据',table('表名|采集要点|用于检验',[
['jobs','触发、释放、期限来源、回传、失败','业务时限与完成定义'],
['tasks','就绪、派发、输入到齐、开工、结束','队列、核速率与能耗'],
['links','数据量、发收时刻、共享链路组','传输与带宽争用'],
['resources','可用窗口、并发限制、时钟误差','资源与时间边界']]))+
'''<p>仅使用获准的去标识记录。保留取消、超时和重试。按装配批次或日期隔离校准与测试样本，同源业务的各步骤保持在一个集合中。能耗无测量时单列延迟结果。</p>'''
+block('V4.1 的实验顺序',
'''<ol><li><b>先校准业务期限。</b> 对同一业务固定绝对截止时间，单独改变卸载限制。给出可行性下界与实际超时率，标出不可达的任务。</li>
<li><b>只增加一个选核特征。</b> 从头训练相同的 E2 扩展结构，比较加入候选核预计完成时间前后的结果。时刻包含传输、队尾、执行与必要回传，禁止读取未来到达。</li>
<li><b>再验证初始化方式。</b> 分开测试全重置、继承旧权重与仅重置输出头。若单一特征收益不足，再单独试验模仿最早完成规则后用 PPO 微调。</li>
<li><b>使用新批次和多个训练种子。</b> 固定预算及选择规则，至少五个训练种子。同步报告成本、能耗、高优先级超时、P95 以及对最快合法核的单步差值。</li></ol>''')
+call('研究结论的适用范围','本轮已完成算法迁移、在线仿真与对照诊断。真实业务链、计算量、共享网络和能耗仍待测量。只有在独立业务批次上确认优势与代价，才能讨论工程试用。')
+'''<p class="note">复查入口为压缩包中的离线交互报告、完整逐步轨迹与 demo.py。实验由 protocol.json 固定，V3.1 基础代码和权重保持原样。</p>''',
'实施资料 &nbsp; 02_现场标定与下一轮试验.md &nbsp; · &nbsp; 采集模板/ &nbsp; · &nbsp; demo.py')

details=rows('test/S0_first_trace')
keylist='step job kind task stage core tier assign inputs_ready start finish wait cpu_J tx_J deadline reply_if_exit'.split()
jsdata=dict(scenarios={k:v['name'] for k,v in cfg['scenarios'].items()},methods=arms,metrics=data,detail={
   a:[{k:r[k] for k in keylist} for r in details if r['method']==a] for a in arms})
template=(H/'template.html').read_text(encoding='utf8')
target=OUT/'HGAT-PPO_V4.0_飞机装配计算调度.html'
target.write_text(template.replace('<!--PAGES-->',''.join(pages)).replace('/*DATA*/',json.dumps(jsdata,ensure_ascii=False)),encoding='utf8')
print(len(pages),target.name,target.stat().st_size)
