# V4.4 任务—资源匹配能力专项诊断源码

[在线报告](https://github.com/wx01780-rgb/repository-wxz/blob/hgat-ppo-v4.4/results/v4.4/report.md) · [结果索引](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v4.4/results/v4.4) · [发布附件](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.4)

本版仅诊断。[配置](protocol.json) 指定种子 42、旧特征、V4.3 第 48 窗末权重和底层库的校验值。没有新训练或超参数搜索。实验源码分支为 experiments/v4.4-task-resource。完整包按照以下相对路径打包，复核包仅供核对数表、算法和案例。

| 入口 | 作用 |
|---|---|
| [common44.py](common44.py) | 锁定模型、运行库与输入标识，复用 V4.1 独立核算器 |
| [rollout44.py](rollout44.py) | 复用 dual/test_dual.py 的四种动作选择规则，逐动作比对 G1 与原 C |
| [opportunities.py](opportunities.py) | 恢复候选与业务期限、统计真实选择机会，并建立抽样清单 |
| [branch44.py](branch44.py) | 固定干预前所有动作，强制一个动作后恢复原策略 |
| [graph44.py](graph44.py) | 核查原始输入、复算两层注意力与分差贡献 |
| [verify44.py](verify44.py) | 从初始状态重放轨迹，核对动作合法性、依赖、容量、成本与奖励 |
| [stats44.py](stats44.py) | 按窗口配对、重抽、分业务计算贡献，并作离线线性读出 |
| [cases44.py](cases44.py) | 导出正反案例完整轨迹和三类资源代价比较 |
| [review44.py](review44.py) | 不加载模型，不需要第三方库的离线数表检查 |
| [report44.py](report44.py) · [print.cjs](print.cjs) | 用同一组统计表生成 Markdown、HTML 和 PDF |

## 先复核

在 GitHub 仓库根目录运行 `python v44/review44.py results/v4.4`。完整包和复核包在解压后的 HGAT_V44 内运行 `python v44/review44.py .`。使用 Python 3.12 并启用断言。程序检查 SHA-256 后重算配对贡献、核验动作计数、单步收益和案例前缀。完整包另核对 723 个轨迹文件及相应业务数据。

## 从完整包重新运行

使用 Windows x64 AVX2、Python 3.12、NumPy 2.3.5、PyTorch 2.8.0 CPU 和 SciPy 1.16.3。依赖清单见 dual/requirements.txt。原始权重、模型输入和测试窗口在 frozen 目录。V4.1 工作负载模块依赖原始规格文件，避免重复分发办公文档元数据，请从 [V4.2 复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip) 恢复。V4.3 归档中的提取程序仅恢复两份规格文件并核验 SHA-256。

在 HGAT_V44 根目录执行以下 PowerShell 示例。脚本要求独立的空 repeat 目录。若任何命令失败，先检查报错再继续。末尾数字表示工作进程数，可按机器内存调整。首次读取冻结模型会验证其校验值。

```powershell
python v43/restore_specs.py HGAT-PPO_V4.2_review.zip
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONHASHSEED = '42'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$env:OPENBLAS_NUM_THREADS = '1'
$env:STUDY43 = Join-Path $PWD 'frozen'
$env:STUDY44 = Join-Path $PWD 'repeat'
New-Item -ItemType Directory -Path repeat -ErrorAction Stop | Out-Null
Copy-Item -LiteralPath protocol.json -Destination repeat
python v44/rollout44.py 8
python v44/opportunities.py 5
python v44/branch44.py 6
python v44/graph44.py 3
python v44/verify44.py main 5
python v44/verify44.py single 5
python v44/stats44.py
python v44/cases44.py
```

在复跑目录核对新生成的独立数表时，可执行 `python v44/review44.py repeat`，程序使用同层 frozen 或 STUDY43 指定的模型路径。若仅需复算已发布数表，在完整包副本上设置 STUDY44 为副本根目录，直接从 stats44.py 开始。报告文字对应本次归档的观测，数据变更时应重新分析。重新排版使用 `python v44/report44.py`，以及装有 Node.js、Playwright 和 Edge 的环境下的 `node v44/print.cjs "$env:STUDY44"`。

## 指标与抽样

- 时间按秒、能耗按焦耳、绝对期限按业务到达加时限计算。场景与业务独立汇总。总成本是单业务 J 的窗口内均值，再对窗口等权。动作行为表用机会总计数作分母，按业务类型分组时使用当时选中业务的类型。选择机会比例和 V4.3 按窗等权结果可能略有不同。
- G1 是 C，G2 为 EDF+EFT，G3 只换任务，G4 只换资源。G3 仅限制候选任务，G4 保留本组当前联合策略建议的任务。配对差按编号逐窗计算。interaction 为两项单独收益之和减去联合收益。task 和 resource 是两种替换顺序上的平均边际收益。
- 跨业务比较仅在存在不同期限时统计最早到期命中。松弛量使用理论最快路径，未加入未来排队或传输。路径比较只在所选业务当前至少有两个不同路径长度的任务时统计。均匀参照是当时均匀抽一个合法任务的理论命中概率。决策时不读取未来事件。
- R 为有更快忙核仍选空闲，I 为其他空闲核能严格提前且达到当前全局最早时刻，U 为同核改派更早截止业务，P 为保持业务和核心改派最长剩余计算路径。每个输入窗口分别对每个有机会的类别均匀抽取一个起点，种子由 42、场景、窗口和类别编号派生。无机会留空，各层独立报告。相同窗口的多个干预不能充当独立样本。置信区间只描述实例波动。
- M 表示每窗 24 个多核状态。R、U、P 是对应干预机会池的补充状态，T、K 分别是不同期限竞争和不同长度的同业务就绪路径，均每窗最多抽 8 个。还核验每个实际干预点。联合去重后为 5,705 个状态。graph_pairs 的 all、cross、two_busy、busy_first、idle_first 取 M，按状态内配对求均值。all 含等时核对，仅用于表示距离和绝对贡献。T、K 在固定核心上比较任务。R、U、P 标识补充抽样，与干预点按窗口和步号另行关联。
- 距离按两核向量差的二范数除以平均范数。注意力 TV 为每个合法查询核对所有键的分布与该头合法查询均值的总变差。edge_span 为合法子矩阵竞争项的极差。合法掩码列完全相同，浮点归约可产生微小差异。Actor 分差按割线积分分解，graph_margins 按原动作减替代动作，positive/tied 采用 10⁻⁷ 容差。直接匹配的 9 列和图向量分开计算。readout 仅在留出窗口验证，未回传到策略。
- traces/G1 至 G4 和 branches 下均保留从第 0 步到末步的完整动作、派发时刻、计算结束时刻与逐业务数据。原始候选输入可用 frozen 和动作重放重建。probe 按窗口存储原始特征、两层嵌入、Actor 输入及四头注意力。案例为事后按方向分层的解释性样本，原动作并非经证明的全局错误。
