# V5.0 EDF+EFT 预实验复核指南

[在线报告](https://github.com/wx01780-rgb/repository-wxz/blob/hgat-ppo-v5.0-pilot/results/v5.0/pilot/report.md) · [归档下载](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.0-pilot)

本实验只允许四负载的 4000 和 4001 号旧窗口。独立验证和正式实验没有执行。使用 Python 3.12.14、NumPy 2.3.5、Windows x64，保留断言。无需模型、PyTorch 或加速库。不要对下载的 CSV 用电子表格软件另存，复核会检查字节。

## 快速复核

在 GitHub 源码根目录运行 `python v50/review.py results/v5.0/pilot`。若已解压预实验轻量包或完整包，在 HGAT_V50 内运行 `python v50/review.py pilot`。仅依赖标准库。核验文件哈希、预算、基准、样本概率、组别、闭合关系、审计记录和 8 张派生表。轻量包不含原始输入和完整轨迹。

## 逐步复核

使用本版本完整包，进入 HGAT_V50 目录。完整包包含 8 个输入、对应 G2 轨迹和逐业务结果、365 条预实验轨迹及所需代码。冻结的 V4.1 加载器会检查原表 SHA-256。把先前发布的 [V4.2 复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip) 放在同级工作目录中，沿用原有恢复程序。原始表与任务书未重复公开。

```powershell
python -m pip install numpy==2.3.5
python v43/restore_specs.py HGAT-PPO_V4.2_review.zip
python v50/replay.py pilot 6
```

最后一条命令会在临时目录按种子重建 8 个基准、入样清单和全部候选顺序。再逐步复核 365 条已保存轨迹及其终局成本，无须运行新的替代动作。数字表示工作进程数。在线仓库如需重放，须从完整包取得 frozen、pilot/traces 和 pilot/checks。

## 在独立空目录重做相同预实验

在完整包根目录执行以下命令。不得将 PILOT_DIR 指向现有结果。每步通过后再运行下一步，plan 会拒绝已有目录，smoke 的 4 个状态在 run 中跳过。失败记录保留在 failures 中。若出现异常请先查原因，不可删去失败后继续统计。重跑的墙钟时间、耗时统计及其文件哈希会变化。应比较输入、抽样、动作、收益、事件和成本。

```powershell
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '42'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:PILOT_INPUT = Join-Path $PWD 'frozen'
$env:PILOT_DIR = Join-Path $PWD 'repeat'
python v50/pilot.py plan 4
python v50/pilot.py smoke 4
python v50/pilot.py run 6
python v50/verify.py 6
python v50/stats.py repeat
python v50/review.py repeat
```

## 文件与计算方法

| 文件 | 用途 |
|---|---|
| [protocol.json](protocol.json) | 实验上限、环境、基准版本、逐文件 SHA-256 和保留窗口 |
| [design.py](design.py) | 分层抽样、在线特征、候选构造与平局规则 |
| [pilot.py](pilot.py) | 历史核对、无干预对照、抽样锁定、单步替换和原规则恢复 |
| [verify.py](verify.py) | 逐步重新判定合法性与 EDF+EFT，再从原始事件独立核算成本 |
| [stats.py](stats.py) | 重算 8 张统计表，保留负收益、空层和重叠成员 |
| [review.py](review.py) · [replay.py](replay.py) | 轻量复核及完整重放 |
| [chart.py](chart.py) · [print.cjs](print.cjs) · [report.css](report.css) | 根据敏感性表重绘图，按同一份 Markdown 打印 PDF |

输入和规则复用 v41 的 engine、workload、independent，dual 的 test_dual 和 bridge，v43 的 study、v44 的 common44。没有调用神经网络。原始输入的哈希同时与 V4.4 的 audit.csv、inputs.csv 和锁定清单核对。编号从 0 开始，核心编号指单个计算核。npz 均为纯数值数组，用 numpy.load 并设置 allow_pickle=False。tasks 的列为业务、节点、核心、派发、数据到达、开算、算完、排队、计算能耗、通信能耗。jobs 按业务编号排列，列为 J、T、E、超期标志、相对超期 U、反馈绝对时间。需要通信事件时可通过 replay.py 的 verify.check 重放得到 s.links、s.clock、s.inc。

抽样按窗口独立，用 PCG64 的种子序列 [42, 负载编号, 窗口编号, 1, 0]，候选随机排序将最后两项换为 2、决策步号。T 顺次交错绝对期限、节点裕量、完成时间、随机排列。R 使用完成时间、能耗、排队、随机排列。J 使用裕量、能耗、完成时间、随机排列。数值升序，平局按业务、节点、核心升序。可构成严格对照时，先取 EFT 仍配原核的最早期限替代任务、R 首选及二者交叉。按 T、R、J 轮流补至各四个成员，再循环补至十二个不同动作或耗尽。时间分段依据预定义到达时长 10 秒。未来到达时间和结果不参与候选筛选。跨业务时，目标为改派任务所属业务。

图表如需重新排版，请先复制报告目录到工作副本。使用 Node.js 24、marked、Playwright 和 Edge，确保模块可解析。执行 `python v50/chart.py 副本目录` 和 `node v50/print.cjs 副本目录`。PDF 含生成时间等元数据，不作为跨机器重算的一致性标准。
