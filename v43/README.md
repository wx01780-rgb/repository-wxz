# V4.3 资源状态特征与训练充分性验证

本实验固定种子 42，采用 V4.1 事件仿真器、V3.1 E2 联合策略及 V4.2 的诊断口径。[审批方案](approval/审批方案.md) 与 [新旧特征对照](approval/新旧特征对照.csv) 给出预定比较。每条轨迹使用原 S0 的 12 个输入窗口，顺序重复四轮，每窗用当时的策略重新采样。每个训练窗口包含 4 次全窗 PPO 梯度更新。除公式所在的通道和训练预算外，保留原实现。

|组别|代码中的特征名|匹配第 7 列|评估点|累计更新|
|---|---|---|---:|---:|
|A|old|原表达|12|48|
|B|relative|连续相对时间|12|48|
|C|old|原表达|48|192|
|D|relative|连续相对时间|48|192|

每种特征有一条独立训练轨迹。A 是 C 的第 12 窗，B 是 D 的第 12 窗。两条轨迹共有 384 次优化器更新。测试按预算末点评价。每四窗验证一次，同时保留按原验证规则选出的模型。原协议文件和 study.json 的 settings 字段保留旧设计，实际执行配置见 analysis/executed.json。legacy 中其他种子的既有汇总只用于保留原始索引，不进入本次对照。

## 主要发现

S0 的 24 个测试窗口中，A、B、C、D 四组综合成本依次为 2.867、2.580、1.026、2.068。保留原特征把预算从 12 窗增加至 48 窗，成本下降 64.2%。第 7 列替换在短预算时降低了 S0 成本，在长预算时增加了 S0 成本。C 在同设备有合法空闲核和忙核的 98,839 次机会中全部选择空闲核，但仍有 13.25% 的分配选中忙核。全部分配上的平均额外排队仍有 6.60 毫秒。

第 7 列进入 Actor 的任务与核心匹配输入，对比 [Python 实现](study.py)、[原底层实现](../dual/fast.c) 和 [新底层实现](relative.c)。后者保留了生成的 C 文件，和完整包中 native/relative.c 逐字节相同。完整版本的配对区间、不同业务的变化和单精度检验例外见报告。数值只适用于当前训练种子与既有输入集。

## 读结果和验证

从[发布页](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.3)下载复核包或完整包之一。解压后进入 HGAT_V43 目录。报告目录包含 PDF 和离线 HTML，figures 包含 SVG。Windows PowerShell 使用 Python 3.12，保持断言启用。第一条复核命令不需要安装第三方库。

```powershell
python v43/review.py .
```

- analysis/summary.csv 给出四组分场景、分业务的平均值。case=0、1、2、3 依次是基准、低、高和过载。kind=0 是全体，1、2、3 是业务类别。时间单位为秒，能耗单位为焦耳，J 为成本。各输入窗口等权。pooled 前缀表示将计数合并后计算。
- analysis/effects.csv 对每个场景和类型计算 8 种配对差。paired_windows.csv 给出各窗口的原值差。正值表示前组指标高于后组。对成本、延迟或超期率，正值说明后组更好。busy 不是单调优劣指标。feature 是 (A−B+C−D)/2，budget 是 (A−C+B−D)/2，interaction 是 (C−D)−(A−B)。窗口内四组一起重抽 10,000 次。条件比例只让有定义的窗口参与，自助抽样时保留原分母缺失状态。
- test/windows.csv 中 mixed 表示选中的设备内同时存在合法忙核和合法空闲核。same_busy 是在这些机会中选忙核的比例。miss 是选忙且实际需额外排队超过 10⁻⁹ 秒，同时本设备有空闲替代的次数。unnecessary 为 miss 除以本窗口总分配数，conditional_miss 为 miss 除以 mixed。covered 是选中忙核但无需额外排队的次数。queue 是到齐后额外排队时长，gap 是所选核比最早合法核的预计完成时差，均含零值。T95、queue_p95 和 gap_p95 为窗内分位数再取窗口平均。
- analysis/monitor.csv 列出两条验证曲线。训练损失统计按最近 4 个窗口汇总。固定状态来自旧特征初始网络的 6 条验证轨迹，每条抽 48 个多选动作。flip、tv 分别比较相邻检查点在同一任务上首选核变化的比例和条件概率总变差距离。初始点无前项，用零占位。
- analysis/fixed_policy.csv、fixed_pairs.csv、readout.csv 对应 1,152 个基准测试状态。固定原任务，保留全图。对 mixed、double、cross 三类配对，prefer_first 表示分数更偏向较晚的核，绝对分差 ≤10⁻⁷ 计为近似并列。covered 组以忙核为第一项，二者时间近似相等。配对先按状态内平均再按状态等权汇总。p6、p7、p8 是第 7、8、9 列按打分网络直线段 tanh 割线分解的有符号贡献。swap 指权重固定，只在评分时互换新旧第 7 列。它仅衡量敏感性。
- analysis/opportunity.csv 为补充分析，将同一批忙闲均有的状态按最快忙核和最快空闲核谁更早分层。analysis/path_means.csv 和 path_effects.csv 是另一个补充分析，从真实回传出口反向跟踪最后完成的前驱，同分取编号小者。将响应时间精确分为就绪至派发、输入传输、排队、计算和出口回传。路径随策略而变，不能把该分解解读为独立的干预效应。
- analysis/readout_scale_audit.csv 记录离线线性读出的尺度敏感性。per_column 沿用主结果的分列标准化，common 将各列统一除以训练集最大列标准差。两者使用相同岭系数、训练与留出窗口。peak_sse_share 是单个状态占留出集预测平方误差的最高比例。D 的第一层队尾预测在分列标准化下几乎全部平方误差来自窗口 4016 的一个状态，不能用极端负值衡量编码质量的差距。
- qa 下保留原 72 项检查、独立训练轨迹核验、Python 与 C 的逐项对照、32 位和 64 位数值压力测试。relative_precision.csv 中原始自选开发路径的单精度权重差超过预定阈值，不能按全面通过解读。共同开发路径的两组检验达到阈值。实际训练实现与超参数未改，具体数值见报告。

## 从头复算

完整包包含两个运行库、输入窗口、全部模型和原始轨迹。标准环境为 Windows x64 AVX2、Python 3.12.14、PyTorch 2.8.0 CPU、NumPy 2.3.5、SciPy 1.16.3。用依赖清单 dual/requirements.txt 准备 Python 环境。命令在完整包根目录执行。源码仓库使用者可从完整包取得数据及运行库。仿真环境启动前需要已发布的原版 V4.1 参数表和任务书，按根目录说明放入 v41/spec。

为避免再次分发文档作者和路径元数据，两个原始文档沿用已公开的 [V4.2 复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip)。复核数表和查看模型无需该文件。完整重跑仿真时，将 V4.2 复核包放在当前目录，执行 `python v43/restore_specs.py HGAT-PPO_V4.2_review.zip`，脚本仅恢复并核对两份文档。已具备匹配文档时可略过。

以下示例使用独立的 repeat 目录，避免覆盖交付文件。任一步报错时检查原因后再继续。末尾的并发数只控制分配给任务的工作进程数。完整训练和测试需要较长时间。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '42'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:STUDY43 = Join-Path $PWD 'repeat'
New-Item -ItemType Directory -Path $env:STUDY43 -ErrorAction Stop | Out-Null
foreach ($folder in 'inputs','native','legacy') {
    Copy-Item -LiteralPath $folder -Destination $env:STUDY43 -Recurse
}
Copy-Item -LiteralPath 'inputs.csv' -Destination $env:STUDY43
New-Item -ItemType Directory -Path 'repeat/qa' | Out-Null
python v43/checks.py
python v43/pathcheck.py
python v43/train.py
python v43/anchors.py prepare
python v43/anchors.py 48
python v43/evaluate.py AB 6
python v43/evaluate.py CD 6
python v43/mechanism.py ABCD
python v43/train_audit.py 48 4
python v43/explain.py AB 4
python v43/explain.py CD 4
python v43/evaluate.py replay 6
python v43/statistics43.py
python v43/breakdown.py
python v43/busy_opportunity.py
python v43/readout_check.py
python v43/review.py repeat
```

若需仅复算汇总，将完整包复制到单独目录，设置 STUDY43 指向该副本后从 statistics43.py 开始。完整包 test 下的 trace.npz 按 test/schema.json 中的 I、F 列名保存整数标志和双精度逐动作数据。模型目录中的 epXX.pt 同时含网络、Adam、随机状态和版本信息，epXX.npy 是底层推理所用的展平数组。roll_XX.npz 记录每个训练窗口原始动作、采样索引、对数概率、价值和奖励。

如需重新生成本次归档的图表和离线 HTML，在副本上执行 `python v43/report.py`。表图从 CSV 读取，文字对应本次冻结数据，变更实验后需重新分析。PDF 使用 Node.js、Playwright 及 Edge 生成，命令为 `node v43/print.cjs "$env:STUDY43/报告"`。

stage.py 用上一轮完整归档建立新实验输入。它核验原有模型和编译库，只替换 C 中的 b[6]，生成 native/relative.c。原特征使用原版库。需重建新库时使用 Zig 0.13.0，命令为 `zig cc -O3 -march=haswell -ffp-contract=off -shared native/relative.c -o native/relative.dll`。跨平台、不同归约顺序和近似并列均可能改变训练轨迹。报告中的解释仅对应已提交的数据。
