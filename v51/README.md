# V5.1 EDF+EFT 正式诊断复核指南

[在线报告](https://github.com/wx01780-rgb/repository-wxz/blob/hgat-ppo-v5.1/results/v5.1/report.md) · [数据索引](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v5.1/results/v5.1) · [下载与校验](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.1)

V5.1 只在 S0–S3 的 4000–4023 号历史窗口做单步反事实诊断。运行程序核对允许的输入清单，禁止将 5000–5023 送入本轮流程。没有模型训练、策略更新或在线调度试验。

## 快速检查与统计复算

从 GitHub 仓库根目录运行以下命令。第一条只用 Python 3.12 标准库。第二条需要 NumPy 2.3.5，重算分组、置信区间、严格交互、案例选择及分窗频率分析。保留 Python 断言。已发布文件只读比对，数值允许因底层归约顺序产生末位舍入差异。

```powershell
python v51/review51.py results/v5.1
python v51/statistics51.py results/v5.1
python v51/attribution51.py results/v5.1
```

使用独立包时，请在解压后的 HGAT_V51 中将上述路径 results/v5.1 改为 results。原始执行环境为 Windows x64、Python 3.12.14、NumPy 2.3.5。无需学习模型、PyTorch、C++ 扩展或 GPU。

## 完整重放与案例导出

完整包包括冻结的 96 份输入、历史 G2 轨迹与业务结果及 96 份动作差分文件。V4.1 读取时需要校验原始规格表。把已发布的 [V4.2 复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip) 放入 HGAT_V51，原有恢复工具只提取两份指定的办公文档并检查哈希。本版不重复发布办公文档元数据。

在完整包 HGAT_V51 目录执行以下命令。重放程序在单独的临时目录重建基准和抽样，核对全部锁定清单。它从保存的动作序列逐步核验每条分支及事件摘要。最后两行演示如何把第一条案例导出至新目录，包含干预前后完整任务、通信、时钟与逐业务记录，时刻单位为秒，能耗单位为焦耳。

```powershell
python -m pip install numpy==2.3.5
python v43/restore_specs.py HGAT-PPO_V4.2_review.zip
python v51/replay51.py results 12
$case = Import-Csv results/cases.csv | Select-Object -First 1
python v51/case51.py results $case.bid exported_case
```

每窗的 traces/Sx_nnnn.bin 保存完整动作序列相对于同窗 G2 动作的逐项异或值。zlib 解压后为小端无符号 32 位整数，按该窗 branches.csv 原始行序、再按步号排列。位 16–31 为业务编号，8–15 为节点编号，0–7 为核心编号。还原后按行核对 SHA-256。每条轨迹的 task、link、clock、reward 使用小端浮点数按原始顺序求文件摘要。逐业务结果与通信事件可从同一输入和动作精确恢复。没有用抽样摘要代替动作序列。

## 从输入重新生成实验

下列命令只复做原 96 个窗口，沿用发布的抽样、候选、种子和阈值。先按上节恢复原表。OUT51 必须为新的输出路径。若已有原始实验进度，请检查 failures 和上一条命令状态。run 会保留已完成并核验的窗口，实际失败不可跳过。不要把重复计时作为新独立样本。

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
$env:PYTHONUTF8='1'
$env:PYTHONHASHSEED='42'
$env:OMP_NUM_THREADS='1'
$env:OPENBLAS_NUM_THREADS='1'
$env:MKL_NUM_THREADS='1'
$env:IN51=Join-Path $PWD 'frozen'
$env:OUT51=Join-Path $PWD 'repeat'
python v51/run51.py plan 10
python v51/run51.py run 12
python v51/statistics51.py repeat
python v51/attribution51.py repeat
python v51/review51.py repeat
```

plan 和 run 的最后参数为工作进程数，可根据机器内存调整。完全重做的耗时字段会变化，逐行比较动作、输入、未四舍五入的成本与事件哈希。交付仓库有源码与在线数据，完整重放还需要完整包内的 frozen、results/traces 和按上述步骤恢复的规格表。

## 代码与计算定义

| 文件 | 用途 |
|---|---|
| [protocol.json](protocol.json) · [locked_plan.json](locked_plan.json) | 运行前的诊断口径、窗口、依赖及输入摘要，干预前的实际候选锁 |
| [run51.py](run51.py) | 基准复现、抽样、干预、轨迹编码与独立逐步校验 |
| [statistics51.py](statistics51.py) | 分组、概率加权、窗口重抽、严格配对和事后案例 |
| [attribution51.py](attribution51.py) | 事后拆分成本项、目标与其余业务贡献，比较到达期和排空期 |
| [screen51.py](screen51.py) | 按历史窗口分六折的条件频率诊断 |
| [report51.py](report51.py) | 从已核对的 V5.1 数表与本轮解释生成 Markdown 正文 |
| [review51.py](review51.py) · [replay51.py](replay51.py) · [case51.py](case51.py) | 快速检查、完整重放和个案提取 |
| [figures51.py](figures51.py) · [print.cjs](print.cjs) · [report.css](report.css) | 根据数表生成 SVG，从同一份 Markdown 排版 PDF |

V4.1 的环境、成本和审计代码不变。复用 dual/test_dual.py 的 G2 检查、v43/study.py 的输入和局部量、v44/common44.py 的独立成本核算，以及 v50/design.py 和 v50/pilot.py 的候选与单步反事实。后者只调用通用函数，不调用预实验主流程。

**抽样。** 以派发步为总体，B、T、R 依次为两维均可变、只可换任务、只可换核心。F 只有一个派发动作，不进入机会率分母。每窗按 B、T、R 循环分配 10 个名额，跳过空层和已用尽层。每层按原 EDF 业务类型、时间段排序，各格内部随机排列。令 N 为层内步数，q 为配额，U 是 0 到 N−1 的均匀整数，选取索引 floor((jN+U)/q)，j 从 0 到 q−1。每个状态入样概率为 q/N。种子序列为 [42,负载,窗口,51]。10 秒到达期分成三等份，另列排空期。

**候选。** 任务组改任务并取其 EFT。资源组保留 EDF 任务换核心。联合组两者都变。TJ 在两组保留标记但只仿真一次。任务、资源、联合依次交错使用期限/裕量/完成时刻、完成时刻/能耗/排队、裕量/能耗/完成时刻及各自的随机排列。数值升序，同值按业务、节点、核心编号。若有匹配四格则优先组成，再循环补至每组四项及去重总数十二项，候选不足时穷举。随机序列沿用 [42,负载,窗口,2,步号]。备用核心仍为原核且不满足替代任务 EFT 时，该任务与原核的组合不在三组搜索并集内。

**统计。** 主指标取 max(0, 已搜 ΔJ 的最大值) 严格大于 0.01。状态均值与比例按每个状态 1 或 N/q 归一化。有对应选择机会的状态才进入该组分母。动作比例按已试动作继承状态权重，mean_equal 字段先在每个状态内对动作等权。置信区间在每个负载内对整窗等数有放回重抽 5,000 次后取百分位数，保留窗口内所有相关观测。不是对未搜索候选的校正。严格交互只在同一备选任务与同一备选核心四个格子均合法且实际观测时计算。

**事前信息。** 频率表按 (窗口号−4000) 对 6 取余分折，同一编号的四负载共同留出。排除预实验后独立重算。估计折内按逆概率累计，稀疏格向本负载改善率收缩等价 10 个平均权重，未见格退回负载先验。状态使用负载、可变维度、可用核数 1/2–8/9 以上、活跃业务数是否大于 34，以及到达期或排空期。动作再加入组别、同业务、空闲、节能及裕量更小标志。按频率最高的一批动作取实际 ΔJ 平均处理同分，不进行新调度。只在诊断集内部评估，窗口区间以已算出的折外分值为条件，未重复拟合频率表。

如需重新排版，请对报告目录副本执行 `python v51/figures51.py 副本目录` 和 `node v51/print.cjs 副本目录`，后者依赖 Node.js 24、marked、Playwright 和 Edge。
