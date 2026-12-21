# HGAT-PPO 原论文复现实验 V3.0

先读 [六页实验验收报告](reports/HGAT-PPO_复现实验验收报告.pdf) 或 [离线 HTML](reports/验收报告.html)。公式、原始计量单位和实现差异见 [论文与实现对应](reports/01_论文与实现对应.md)、[特征说明](reports/02_特征和未公开项.md) 和 [对照实现](reports/03_对照.md)。逐项数值、原因分析和限制见 [原论文与本轮结果对照](reports/05_原论文与复现结果对照.md)。

本版使用原文车辆、边缘和云的计算卸载模型，未接入飞机装配仿真。采用固定单训练种子 42，测试结果只用于复现核对。所有公开参数、明确选取的额外参数、对照近似和负面结果一并保留。训练版本由 results/runs/*.json 指向。备份恢复结果见 backup_manifest/restore.json。

## 1. 读取和校验

在解压后的 HGAT-PPO_Reproduction_V3.0 目录运行。下列 PowerShell 命令适用于有 Python 3.12 的 Windows 环境。实际验证环境为 Windows 11、Python 3.12.14、NumPy 2.3.5、PyTorch 2.8.0+cpu、SciPy 1.16.3。本版计算在 CPU 上完成，论文为 Python 3.10、PyTorch 2.4 并报告 RTX 3060Ti。平台版本、BLAS 及浮点实现可能影响收敛轨迹和时间。固定图输入无需另行下载数据集。

```powershell
python -m venv .venv
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -r requirements.txt
$env:PYTHONHASHSEED = "42"
$env:PYTHONDONTWRITEBYTECODE = "1"
$env:OMP_NUM_THREADS = "1"
$env:MKL_NUM_THREADS = "1"
$env:OPENBLAS_NUM_THREADS = "1"
& $py -m source.verify_files
& $py -m unittest discover -s tests -v
```

source.verify_files 检查 SHA256SUMS.txt 包含的每个文件。清单不含自身。外层 ZIP 摘要另存为 .zip.sha256。Git Bundle 可在空目录恢复。完整性验证之后如需重新计算分析，可在交付包的独立副本中按顺序运行以下命令。

```powershell
& $py -m source.seal
& $py -m source.audit
& $py -m source.report
& $py -m source.diagnosis
```

audit 按独立标量公式重算每个测试动作序列的时间、能量和总成本，再生成汇总 CSV。report 生成 SVG 和自包含 HTML，浏览器按 A4、100% 缩放、开启背景、关闭页眉页脚打印即可导出 PDF。diagnosis 生成配对分析和逐项对照。HTML 和 Markdown 解释针对本次冻结实验。任何新实验的数值和判断都应单独核对。

## 2. 从 Git 复跑训练

交付目录保留原结果，训练入口拒绝向已存在的同名试验写入。请用 Git Bundle 克隆出全新目录。V3 的代码位于仓库内同名子目录，其上层目录为保留的 V2 文件。以下复跑不会触及交付数据。Git 只跟踪运行元数据、分析结果和原始文件摘要。大体积的原始结果和权重另存于交付包。恢复命令默认检出交付版，若需完全对应原训练提交，可按下方命令定位。

```powershell
$bundle = (Resolve-Path git_backup/hgat-ppo-reproduction-v3.0.bundle).Path
$replay = Join-Path (Split-Path -Parent (Get-Location).Path) "hgat-v3-replay"
git -c core.autocrlf=false clone $bundle $replay
git -C $replay fsck --full
git -C $replay log --all --oneline --decorate
git -C $replay switch --detach 0bd1fbac44e6c222b62207ff5593b754cf7cbc97
git -C $replay branch -m reproduction/hgat-ppo-v3.0 delivery-snapshot
git -C $replay switch -c reproduction/hgat-ppo-v3.0
Push-Location (Join-Path $replay "HGAT-PPO_Reproduction_V3.0")
& $py -m source.run --workers 7
Pop-Location
```

分支重命名只在新的恢复副本中进行，保留交付提交，原始仓库不变。这里只使用训练提交中的文件，汇总脚本在后续提交中提供。对新跑的数据可将交付版的 source/audit.py、figures.py、report.py、diagnosis.py 和 seal.py 复制到新副本的 source 目录后运行。若要节省并行内存，可把 --workers 改为 1。只复跑主算法时可在空白恢复副本将启动命令改为 `python -m source.run --workers 1 --only HGAT-PPO_M5N5`。完整汇总要求全部 21 个试验完成。

算法每轮在独立进程内设定唯一训练种子 42。PPO 每次采样完整应用集合并按算法 1 执行四次更新，500 回合共 2,000 步。A2C 每回合一步，共 2,000 回合。顺序决策的 VTSPO 和 ODCO 对七种规模分别重训。正式入口检查工作区、分支、PYTHONHASHSEED 和 15 项验收，失败则中止并保留错误。训练时仅按 5 个固定验证实例选择检查点，初始化权重不参与选择。程序码在 source/run.py 和 source/train.py。检查点可通过 `torch.load(path, map_location="cpu", weights_only=True)` 打开，包含模型、Adam 状态、当前回合和更新数、Torch 随机状态、训练提交和配置校验值。

## 3. 复原输入与图

configs/paper.json 固定全部核心参数。configs/daggen.bits 是从论文引用的 Daggen 0.0.5 C 生成器导出的源到目标布尔邻接库。source/model.py 中 Instance('test', 0, (5,5)) 恢复默认首例，data、cpu 和 topo 参数与 source/run.py 的 cases 对应。所有试验按相同输入指纹进行比较。训练、验证和测试的属性流与拓扑索引分离。图生成器不参与运行时依赖。

如需重建图输入，可在单独副本下载 [Daggen 0.0.5 源码包](https://pypi.org/project/daggen/0.0.5/)，准备 Windows Zig 0.13.0，并执行 `python -m source.corpus <daggen-0.0.5.tar.gz> <zig.exe> <空的临时目录>`。脚本校验压缩包哈希，使用原始 C 函数和固定随机入口。不同 C 运行库的 rand 序列可能不同，先核对拓扑库 SHA-256。正式复跑应使用交付的位图。

## 4. 数据词典

|路径|内容|
|---|---|
|reports/04_验收与手算.md、reports/tests/、results/acceptance/|解析算例、开发验收与正式启动前复验|
|results/runs/|方法、规模、配置及图摘要、运行命令、Git ID、版本、起止时间、检查点摘要和选模步数|
|results/training/*/episodes.jsonl|回合、更新步、成本、延迟、计算/通信能量、奖励、折扣回报、动作和诊断。detail 每行依次为策略损失、价值损失、熵、总损失、梯度范数、近似 KL、裁剪比例、最大比率变化|
|results/training/*/validation.jsonl|每 200 步及初始化时的独立验证均值、逐实例数据和完整动作|
|checkpoints/|每个训练试验 11 份，包括第 0 步、第 2,000 步和中间点。选中权重见对应 runs 文件 selected|
|results/raw/|每行一个测试实例。actions 为零基任务与核心编号，input_sha 是输入数据摘要。M5N5 为 5 车 5 边缘，data、cpu、topo 为三类变化实验|
|results/summary/|配对比较、验证轨迹、预算、完整统计、资源选择比例、原论文对照和独立核算摘要|
|results/figures/|四张可放大矢量图。论文图 4–6 的调参扫描不属这次核心验证范围，未另行扫描|
|git_backup/|修改前后完整 Git Bundle、Git 历史、独立的原工业版 ZIP。V2 标签 industrial-adaptation-v2.0|
|backup_manifest/、reports/training_SHA256.txt|实际恢复测试记录和与训练版本对应的原始数据校验清单|

时延及能量均按全部车辆求和。总成本越小越好。未折扣总奖励为初始估计成本减终值。表中置信区间来自固定策略的 30 个配对或独立测试实例，不是跨训练重复的统计证据。
