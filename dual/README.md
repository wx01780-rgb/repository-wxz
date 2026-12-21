# 飞机装配计算调度双决策诊断

## 阅读顺序

1. 查看“报告”中的八页报告。数值对应 v4.1-frozen-before-dual 的合成环境，模型是 V3.1 E2。原论文最初的 E0 和 V4.0 的加宽打分层都不在本轮比较内。
2. 查看 analysis/metrics.csv、paired.csv、seeds.csv。按 case=1、0、2、3 依次为低负载、基准、高负载、超载。kind=ALL 是整窗，T1 至 T3 是分类。组号见下表。
3. 需要逐步复查时，读取 test 下具体的实例与训练种子目录。所有输入均由冻结 V4.1 生成，测试时按 SHA-256 核对。检查 inputs.csv 可定位。

|组别|任务|核心|学习参数|
|---|---|---|---|
|1|联合最高分对应的任务|联合最高分对应的核|E2|
|2|最早绝对截止时间|预计完成最早|无|
|3|最早绝对截止时间|固定该任务后从完整联合打分中取最高|同一 E2|
|4|联合最高分对应的任务|固定该任务后预计完成最早|同一 E2|

对照按真正改变的因子命名。1-4、3-2 检验选核。1-3、4-2 检验任务选择。差值为左减右，成本或超期差为正表示换用对应规则更好。两种模型决策来源相同，联合打分没有两个独立的策略头。模型的任务选择仍受各候选核心得分影响，不能解释为割裂的任务网络。在已选任务内比较核心时，不会先删除其他任务或改变图。三组共用模型可以消除不同训练轨迹造成的混杂。纯规则组没有训练日志或权重，目录中的种子 0 只表示共用规则结果。

## 模型、接口和预算

- 学习结构直接实例化 v31/variants.py 的 Variant('E2')。任务与核双图、两层四头编码、全局池化和单一联合 Actor 保留。参考实现位于 HGAT-PPO_Reproduction_V3.0/source/network.py 的 Joint.forward 和 source/train.py 的 sample、optimize，显式等待输入见 Variant.forward。模型按最高联合对选择，未改成边际概率选任务。
- 状态来自 v41/state.py。保留 22 维任务、9 维核心输入。E2 打分只消费候选对的前八列和原有额外等待列。后八列是 V4.1 可用的额外信息，未为本次诊断扩展 E2。CPU 缓存仅把已经到达且尚未计算完成的节点送入模型，未读取未来释放事件。时钟和分配均调用冻结的 Environment。无合法分配时才推进，不能通过主动 WAIT 区分算法。
- 从头训练，初始化种子 42、43、44。环境随机流固定 42。训练预算为每个种子 12 个完整 S0 窗口，使用预留训练编号 2000 至 2011，未耗尽预留 96 个编号。每窗一个完整轨迹，4 个 PPO 更新，共 48 次参数更新。初始保留，4、8、12 窗口后各验证 6 次，取非初始最低平均成本，平局取早。每个种子单独选型。无测试输入参与选择。该预算用于诊断，结论不推广至训练收敛或更长预算。
- 沿用学习率 0.0002、GAE 0.98、PPO 裁剪 0.2、价值系数 0.5、熵系数 0.01。按冻结的 V4.1 回报约定使用折扣 1。强制推进事件的增量奖励并入上次派发。首次到达前空窗奖励为零。业务、设备、参数、期限和归一化均未重新标定。
- 大图等价计算见 fast.c、bridge.py、learn.py。合法核各自连接同一组就绪任务，利用这一结构做求和。任务图按真实边计算。每次更新在分块间传递相邻状态的 TD 目标并累积全窗梯度。分块不增加更新次数。verify.py 在开发输入 1999 上核验冻结观测、原 PyTorch 网络、压缩计算、损失和梯度。浮点归约顺序和并列决策可能造成差别，数值核验见 checks.json 与 analysis/crosscheck.csv。
- 模型验证采用 PyTorch 对数概率。留出测试采用对应的 float32 对数概率。EDF 对并列业务依次按业务 ID、拓扑编号选任务。最早完成计入出口反馈，同分取核 ID 较小者。只有一个可选动作时直接执行，保持编码缓存同步。

## 执行

在解压后的 HGAT_Dual41 根目录运行，建议使用短路径。完整包保留全部训练、测试输入与结果。轻量包只提供指定样例、模型和完整汇总。Python 3.12.14，依赖见 dual/requirements.txt。不使用 python -O。下列复核只需 NumPy。

```powershell
python dual/replay.py . --uid S0_4000 --seed 42
```

完整包可重放所有轨迹并独立核对物理计时、回传、能耗及奖励。

```powershell
python dual/replay.py . --all --workers 6 --save replay_all.csv
```

复跑训练和测试需要 PyTorch 2.8.0 CPU、SciPy 1.16.3、NumPy 2.3.5。随包提供 Windows x64 AVX2 计算库和源代码。可使用 Zig 0.13.0 重建，跨机器的浮点与二进制摘要可能变化。依赖版本和运行信息见 fit_meta.json。使用全新结果目录 `repeat`。

```powershell
$env:PYTHONHASHSEED="42"
$env:PYTHONDONTWRITEBYTECODE="1"
$env:OPENBLAS_NUM_THREADS="1"
$env:OMP_NUM_THREADS="1"
$env:MKL_NUM_THREADS="1"
$env:DUAL_LIB=(Resolve-Path "native/fast.dll").Path
python dual/verify.py local_checks.json
python dual/fit.py repeat
python dual/lock.py repeat
python dual/test_dual.py repeat 6 all
python dual/analysis.py repeat
python dual/crosscheck.py repeat
```

可选的重新编译命令为 `zig cc -O3 -march=haswell -ffp-contract=off -shared dual/fast.c -o native/fast_local.dll`。如重建，应在生成本轮训练数据前将 DUAL_LIB 指向新文件，并在该轮中保持一致。源码以工作区外的 Zig 编译器构建，编译器未打包。独立复算已存轨迹始终不依赖本地动态库。报告脚本带本轮数据解释，修改实验后须重新核对文字。可用 `python dual/report.py .` 和本机带 Playwright 的 Node 环境 `node dual/print.cjs 报告` 重新生成。

## 原始数据索引

- train_种子 下的 epXX.pt 内含网络权重、优化器、随机状态、轮次和来源。epXX.npy 是同一权重按计算内核顺序排列的数组。roll_XX.npz 保留每次派发索引、旧对数概率、价值与奖励。history.csv 为逐步优化量，validation.csv 为逐验证实例，curve.csv 为验证均值。model_index.csv 对应各组模型与哈希。lock.json 为测试前入选结果。
- test/组号/种子/窗口 下的 trace.npz 保存按顺序的 assign 三列（业务号、拓扑号、核号）、time 派发时刻、ready 就绪时刻、finish 计算完成、gap 相对最快合法核的即时预计差、choices 三列（可选核数、就绪任务数、是否偏离 EDF 任务）。结合输入可复原全部状态与传输。jobs.csv.gz 为逐业务明细，scores.csv 为逐窗口各类型，audit.json 为独立重算与摘要。
- analysis/windows.csv 与 audit.csv 为各组原始汇总。E 为每业务计算与发送能耗，cpu_J 只含计算能耗。ready_T 为就绪至完成，release_T 为业务到达至节点完成，T 为业务到达至结果回传，单位都是秒。任务没有独立期限，on_time 为节点计算在所属业务时限前完成的比例，late 为实际业务超期率，U 为归一化超期量均值。gap 为同一任务上的一步选核时间差，不能当作总收益。
- metrics.csv 先按窗口内业务或任务平均，再对 24 个窗口与训练种子等权平均，P95 同样先在窗口内计算。paired.csv 对相同场景、输入、种子配对，先在种子上平均再按窗口重抽 10,000 次。lo、hi 为成本差的 95% 百分位区间，不反映重新训练的不确定性。reduction 是从左组切换到右组时的均值降幅。interaction.csv 是 1−3−4+2 的描述性差值。seeds.csv 和 differences.csv 保存独立种子与配对明细。
- Git 基线为 92aa84f。完整包 backup/V41-frozen.bundle 与 backup/dual-final.bundle 保存实验前后版本。可用 `git clone -c core.autocrlf=false backup/dual-final.bundle restored` 恢复。运行产物和权重以交付包保存，未写入环境版本。
