"""Build a self-contained Chinese report and four publication-size vector figures."""
import csv
import json
from html import escape
from statistics import mean
from .audit import METHODS,PAPER,SUMMARY,ROOT,SCALE_ORDER,load
from .figures import learning,comparison,scale_plot,sweeps

REPORT=ROOT/'reports'
STYLE="""
@page {size: A4; margin:0}
*{box-sizing:border-box}
body{margin:0;color:#163244;background:#e8edf0;font:14px/1.64 "Segoe UI","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
article{max-width:210mm;background:white;margin:18px auto;padding:14mm 15mm 18mm;position:relative;min-height:297mm}
header{display:flex;justify-content:space-between;align-items:center;border-top:4px solid #007567;padding:10px 0 15px;color:#466072;font-size:12px;letter-spacing:.6px}
h1{margin:6px 0 16px;font-size:27px;line-height:1.26;letter-spacing:.3px}
h2{font-size:17px;margin:18px 0 5px;color:#005f54;line-height:1.4}
p{margin:5px 0 10px}
.note{font-size:12px;color:#4b6370}
.lead{background:#e8f6f1;padding:13px 16px;margin:10px 0 16px;border-left:3px solid #007567;line-height:1.75}
code{font:12px/1.55 Consolas,monospace;word-break:break-all}
footer{position:absolute;bottom:10mm;left:15mm;right:15mm;border-top:1px solid #cedadd;display:flex;justify-content:space-between;color:#506979;font-size:11px;padding-top:6px}
table{border-collapse:collapse;width:100%;font-size:12.5px;margin:10px 0}
td,th{padding:5px 7px;text-align:right;border-bottom:1px solid #dee6e9;white-space:nowrap}
th{background:#eaf0f3;font-weight:600}
td:first-child,th:first-child{text-align:left}
tr.focus td{background:#e5f6ef;color:#006458;font-weight:600}
svg{display:block;width:100%;height:auto;margin:6px auto 10px}
ul{padding-left:18px;margin:7px 0}
li{margin-bottom:5px}
a{color:#006a62}
@media print{html,body{background:white;print-color-adjust:exact;-webkit-print-color-adjust:exact}
article{margin:0;break-after:page;min-height:296.8mm}article:last-child{break-after:auto}}
@media screen and (max-width:680px){article{padding:20px 16px;min-height:0}footer{position:static;margin-top:24px}.wrap{overflow:auto}h1{font-size:22px}}
"""


def csv_read(name):
    with (SUMMARY/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def table(cols,lines):
    head=''.join(f'<th>{escape(v)}</th>' for v in cols)
    rows=''
    for data in lines:
        css=' class="focus"' if data[0] in ('HGAT-PPO','5 × 5') else ''
        rows+=f'<tr{css}>'+''.join(f'<td>{escape(str(v))}</td>' for v in data)+'</tr>'
    return f'<div class="wrap"><table><thead><tr>{head}</tr></thead><tbody>{rows}</tbody></table></div>'


def page(k,title,body):
    return f"""<article><header><span>HGAT-PPO　/　原论文复现实验　·　V3.0</span><span>IEEE IoTJ　·　2025　/　22915–22933</span></header>
    <h1>{title}</h1>{body}<footer><span>单训练种子 42　·　独立验证与测试　·　成本越低越好</span><span>0{k}　/　06</span></footer></article>"""


def delta(a,b):
    return f'{100*(a/b-1):+.2f}%'


def main():
    audit=load(SUMMARY/'audit.json')
    hist=csv_read('selection')
    curves=csv_read('curves')
    episodes=csv_read('training')
    stats={(r['method'],r['scenario']):{k:float(v) for k,v in r.items() if k not in ('method','scenario')}
           for r in csv_read('metrics')}
    target='HGAT-PPO'
    default='M5N5'
    base={name:stats[name,default] for name in METHODS}
    rank=sorted(METHODS,key=lambda m:base[m]['cost'])
    ours=base[target]
    ref=PAPER[target][0]
    seq=next(r for r in hist if r['run']=='HGAT-PPO_M5N5')
    best=int(seq['selected_step'])
    mode=f"第 {best} 次更新"
    gain=100*(1-ours['cost']/base['LPGO']['cost'])
    improve=100*(1-float(seq['best'])/float(seq['initial']))
    learn=learning(episodes,curves,best)
    compare=comparison(stats)
    scale=scale_plot(stats)
    sweep=sweeps(stats)
    totals=table(['方法','论文成本','复现成本','相对差','总时延 / s','总能耗 / J'],[
        [m,f'{PAPER[m][0]:.2f}',f"{base[m]['cost']:.2f}",delta(base[m]['cost'],PAPER[m][0]),
         f"{base[m]['delay']:.2f}",f"{base[m]['energy']:.2f}"] for m in METHODS])
    a=page(1,'HGAT-PPO 复现结果与验收结论',f"""
    <div class="lead"><strong>复现运行已完成，未确认与原论文数值等价。</strong><br>
    在 5 车、5 边缘、1 云的默认规模，HGAT-PPO 综合成本为 <b>{ours['cost']:.2f}</b>，
    相对论文表 V 的 33.88 变化 <b>{delta(ours['cost'],ref)}</b>，在本次九种方法中排第 {rank.index(target)+1}。
    本次平均成本最低的是 {rank[0]}，为 {base[rank[0]]['cost']:.2f}。</div>
    <h2>表 V　同一批默认测试实例</h2>{totals}
    <p class="note">时延和能耗先在每个实例内对车辆求和，再对 30 个实例求均值。相对差为（复现值 / 论文值 − 1）× 100%。正数表示本次成本更高。三种近似对照的范围见第 5 页。</p>
    <h2>实验规模与结论边界</h2>
    <p>采用论文车辆卸载场景，未加入工业业务类型、截止时间、额外奖励或手工选核。18 次训练均使用单一种子 42，覆盖 9 种方法、16 个条件和 {audit['test_schedules']:,} 次测试。每个条件使用同一组 30 个实例，跨条件保持基础随机量配对。</p>
    <p>论文只规定时延与能耗权重之和为 1。此次训练前按两项量级选取 0.99 与 0.01。保持动作和单位不变，任意非负凸组合至少为 {min(ours['delay'],ours['energy']):.2f}。因此仅对现有轨迹重新加权无法得到 33.88。</p>
    <p class="note">基准文献　Wu et al. (2025), Dependency-Aware Task Offloading Strategy via Heterogeneous Graph Neural Network and Deep Reinforcement Learning. DOI 10.1109/JIOT.2025.3549441。</p>""")
    b=page(2,'训练轨迹与模型选择',f"""
    {learn}
    <h2>验证选择</h2>
    <p>初始验证成本 {float(seq['initial']):.3f}，{mode}达到已训练检查点最低值 {float(seq['best']):.3f}，相对初始下降 {improve:.2f}%。末轮成本为 {float(seq['final']):.3f}。测试前已锁定权重，重载后逐步动作和验证成本均一致。</p>
    <p>主模型训练 500 回合，每回合 80 次联合分配，完成四次全轨迹 PPO 更新。图 7 横轴终点为 2,000 个梯度步，论文未明确给出总回合数。A2C 采用一次更新一个回合。训练前的模型仅用于记录起点。</p>
    <h2>如何判断是否学到策略</h2>
    <p>验证曲线显示这一次训练能否改善固定样本上的成本。论文约在 1,500 步后趋稳。本次只在每 200 步检查，无法精确判定收敛时刻，也无法用单一种子判断统计稳定性。原始训练奖励是估计成本之差，随任务实例变化。</p>
    <p class="note">HGAT-PPO 参数量 {int(seq['parameters']):,}，训练流程耗时 {float(seq['seconds']):.1f} 秒，包含验证与写盘。CPU 单线程模型，多个训练进程同时运行。实际耗时受机器负载影响。</p>""")
    timing=table(['方法','论文 / s','本次 / s','本次每节点 / ms','计算 / J','通信 / J'],[
        [m,f'{PAPER[m][1]:.3f}',f"{base[m]['seconds']:.4f}",f"{base[m]['seconds']*1000/80:.3f}",
         f"{base[m]['cpu_J']:.2f}",f"{base[m]['tx_J']:.3f}"] for m in METHODS])
    c=page(3,'性能差异与推理开销',f"""
    {compare}
    <p>相对本次 LPGO，HGAT-PPO 的降本率为 {gain:+.2f}%，论文表 V 为 +19.48%。时延项增加 {0.99*(ours['delay']-base['LPGO']['delay']):.2f}，能耗项节约 {0.01*(base['LPGO']['energy']-ours['energy']):.2f}，总成本更高。区间仅反映测试实例差异。</p>
    {timing}
    <p class="note">秒数按每个 80 节点实例计，计入环境调度和策略推理，不含场景构造。LPGO 计入线性规划建模及求解；论文用 Gurobi 并排除约 900 秒的建模。硬件、API 和统计边界不同，不能解释为硬件加速比。</p>""")
    rows=[]
    for k,name in enumerate(SCALE_ORDER):
        val=stats[target,name]
        published=PAPER[target][2][k]
        rows.append([name[1:].replace('N',' × '),f'{published:.2f}',f"{val['cost']:.2f}",
                     delta(val['cost'],published),f"{val['delay']:.2f}",f"{val['energy']:.2f}",
                     f"{100*(1-val['cost']/stats['LPGO',name]['cost']):+.2f}%"])
    scalable=table(['车 × 边','论文','本次','相对差','时延 / s','能耗 / J','较 LPGO 降本'],rows)
    pairs=[('M5N5','M5N7'),('M10N5','M10N10'),('M20N5','M20N10')]
    diffs='、'.join(delta(stats[target,j]['cost'],stats[target,i]['cost']) for i,j in pairs)
    d=page(4,'表 VII　车辆与边缘资源变化',f"""
    {scale}
    {scalable}
    <h2>泛化核对</h2>
    <p>车辆数固定为 5、10、20 时，按表中相邻两种边缘配置增加边缘服务器，本次成本依次变化 {diffs}。同一规模的所有方法共用实例。图方法只用 5 车 5 边缘训练，VTSPO 和 ODCO 按各规模分别重新训练，LPGO 重新建模。</p>
    <p>原文表 VII 中默认规模 HGAT-PPO 的列值为 33.88，增加到 7 个边缘后为 33.93。原表本身也没有呈现每对条件都严格下降的趋势。与 LPGO 比较时须考虑 LP 线性化差异。</p>
    <p class="note">完整的九种方法、七种规模和论文逐项相对差在 results/summary/paper_comparison.csv。保留原表中 VTSPO 的两个冲突条目。</p>""")
    top=['M5N5','topo2','topo3','topo4']
    order=sorted(range(4),key=lambda j:stats[target,top[j]]['cost'])
    topology='、'.join(['I','II','III','IV'][i] for i in order)
    details=table(['条件','数据 1×','2×','4×','8×','计算 0.5×','1×','2×','4×'],[
        [label]+[f"{stats[target,k][key]:.2f}" for k in ['M5N5','data2','data4','data8','cpu0.5','M5N5','cpu2','cpu4']]
        for label,key in [('成本','cost'),('时延 / s','delay'),('能耗 / J','energy')]])
    e=page(5,'图 8–10　任务属性和拓扑实验',f"""
    {sweep}{details}
    <p>拓扑按本次成本由低到高排列为 {topology}。原图对应顺序为 III、I、IV、II。所有曲线采用默认规模的选中权重，不在每个倍率重选。变化趋势只作定性核对，图内没有精确标注的柱高不作为精确原值。</p>
    <h2>对照算法的适用边界</h2>
    <p>ALE 采用本地可用核心，ROE 在合法核心内随机。两个 HGCN 变体用度归一的卷积替换图注意力，两种 A2C 使用在线对数概率更新。原文没有公开消融代码。</p>
    <p>LPGO 用连续分配下界和贪心调度重建。VTSPO 采用计算量递推排序与三层全连接 PPO。ODCO 采用计算及通信优先级、车内卷积和多头历史查询。后两者的队列规则、分布式训练和原始超参数资料不完整。这三项是近似对照，不代表原作者的代码结果。</p>
    <p class="note">拓扑、物理量、详细超参数与未公开项见 reports/01 至 03。全部测试计入汇总，包括不利结果。</p>""")
    f=page(6,'正确性、可追溯性与限制',f"""
    <h2>数学模型</h2>
    <p>按式 1–22 实现覆盖半径、平台相关 CPU 周期、程序上传、前驱数据传输、出口反馈、计算与通信能耗。式 6、11、17 按联合动作选定的具体核心求开始时刻。15 项测试全部通过。人工链的手算与程序均得到 18.5 秒、286.5 J 计算、0.525 J 通信和 21.18525 总成本。</p>
    <h2>异构图与学习算法</h2>
    <p>22 维任务、9 维核心、8 维配对特征以及共同就绪任务的完整向量构成状态。双图各两层四头，末层取平均。Actor 同时选择任务与核心。没有额外等待动作。式 30–37 按已分配实际值及未分配递推值求势差。γ=0.99 的折扣训练回报与未折扣成本恒等式分开记录。</p>
    <h2>独立复核</h2>
    <ul><li>训练 {audit['episodes']:,} 回合、{audit['updates']:,} 次更新。保留 {audit['checkpoints']} 个含初始化的检查点。{audit['models_reloaded']} 个选中模型全部通过重载回放。</li>
    <li>按输入摘要核查各方法的配对，训练、验证、测试间未发现相同实例。用独立标量公式重算 {audit['test_schedules']:,} 条测试轨迹，成本、时延、能量最大绝对误差 {audit['max_absolute_replay_error']:.2e}。</li>
    <li>检查 {audit['records_checked']:,} 条训练、验证和测试记录。未折扣奖励和与初末估计成本差的最大绝对误差 {audit['max_potential_error']:.2e}。</li></ul>
    <h2>仍不能确认的事项</h2>
    <p>署名项目仓库公开页面只列 README。权重、坐标分布、OA 概率、释放过程、隐藏层、归一化、部分基线及训练预算换算均含补充选择。已验证代码实现和本次记录的内部一致性，未验证作者私有实现或数值等价性。单种子结果仅支持初步算法核对。</p>
    <h2>运行版本</h2>
    <p class="note">分支 reproduction/hgat-ppo-v3.0<br>Commit　<code>{audit['commit']}</code><br>配置 SHA-256　<code>{audit['config_sha']}</code><br>拓扑 SHA-256　<code>{audit['graph_sha']}</code></p>
    <p class="note">运行命令、恢复方法及文件位置见 README.md。原始数据包括每回合损失、熵、策略诊断、动作序列、分项能量和测试输入摘要。</p>""")
    html='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>HGAT-PPO 原论文复现实验验收报告</title><style>'+STYLE+'</style><body>'+a+b+c+d+e+f+'</body></html>'
    (REPORT/'验收报告.html').write_text(html,encoding='utf8')
    for m in METHODS:
        r=base[m]
        print(m,*(round(r[k],5) for k in ('cost','delay','energy','seconds')))
    print('chosen',seq)
    print('paired scales',diffs,'topology',topology,'gain over LPGO',gain)


if __name__=='__main__':
    main()
