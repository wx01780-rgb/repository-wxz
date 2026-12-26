# HGAT-PPO 飞机装配云边端计算调度

## V5.4-P1 高负载 DAG 超期风险感知调度

**执行验收通过，7 个候选均未通过预定筛选。** 24 个历史开发窗口与 8 种配置完成 192 条轨迹。保留 EDF+EFT，等待科研审查。未启动 P2、PPO 或独立最终测试。

[实验报告](results/v5.4/p1/V5.4-P1实验报告.md) · [PDF](results/v5.4/p1/V5.4-P1实验报告.pdf) · [数据及日志](results/v5.4/p1/README.md) · [筛选结果](results/v5.4/p1/screening.csv) · [源码及复核](v54/p1/README.md) · [动作分卷](results/v5.4/p1/archive_index.csv) · [GitHub Release](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.4-p1)

- [独立分支 v5.4-p1-risk-scheduling](https://github.com/wx01780-rgb/repository-wxz/tree/v5.4-p1-risk-scheduling) 从 E1.1-A 交付点 a16ab8c98736a1b5e5894bc427c5dcc9afe0d73e 建立。本版实验在 GitHub 交付仓库的独立工作树执行，未修改本地旧源码库 v3repo，未合并 main。
- 运行前锁定协议和实验源码的提交为 614ed430d3ef028e28b042a1d10058cff58ffa9b。逐业务数据和复核程序提交为 c55a04ece41405b1b18622ad15ba6b75ad97d597。
- [交付提交 eb706e3699d87a8032422d424305c1f01f335c06](https://github.com/wx01780-rgb/repository-wxz/commit/eb706e3699d87a8032422d424305c1f01f335c06) 已发布。查看[发布核验和附件校验值](results/v5.4/p1/发布核验.md)。发布后仅补充核验记录，标签仍对应交付提交。
- 源码在 v54/p1，结果在 results/v5.4/p1。发布标签为 hgat-ppo-v5.4-p1，完整交付包括实验包、轻量复核包、增量 Git 备份、四个动作分卷及 SHA-256 清单。

## V5.3 E1.1-A 跨任务影响机制专项诊断

**执行验收通过，停止等待科研验收，G2 未通过。** 24 个历史开发窗口、240 个状态、2,734 个单步替代动作与 24 条基准轨迹全部完成。严格路径中有 7 条涉及已到达业务。未来到达和后续重排高度重叠，不能单独归因。未启动 E1.1-B 或训练。

[专项报告](results/v5.3/e11a/E1.1-A专项诊断报告.md) · [PDF](results/v5.3/e11a/E1.1-A专项诊断报告.pdf) · [数据与日志](results/v5.3/e11a/README.md) · [源码与一键复核](v53/e11a/README.md) · [阶段验收](results/v5.3/e11a/阶段验收.json) · [分卷及校验值](results/v5.3/e11a/archive_index.csv) · [GitHub Release](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.3-e11a)

- 独立分支为 [v5.3-e11a-mechanism-diagnostic](https://github.com/wx01780-rgb/repository-wxz/tree/v5.3-e11a-mechanism-diagnostic)，起点为 553fde8796272fdf70367cf7215eac302b5fc3fe。本轮直接在交付仓库的独立工作树执行，本地旧源码库 v3repo 未改动。未合并 main。
- 协议及样本锁定提交为 555dbb1f1ffb0e2b2d0afe5b63fa5e0648b14894，配对重放源码为 bc0662a67f215625c9ff0f2cd71fb963702879c0，统计与核验源码为 a55b7d92ad9521e810039cfdb6a9ef16638b97da。
- 交付源码目录为 v53/e11a，结果目录为 results/v5.3/e11a。发布标签为 hgat-ppo-v5.3-e11a。完整实验包、轻量包、Git 备份及十一份原始轨迹分卷均按文件名核验。

## V5.3 E1 全局收益辨识能力实验

**实验执行通过，科学目标未通过，等待独立科研审查。** 已完成 84 个正式开发窗口、9,531 个替代动作的六折对照。主分析没有发现稳定的 H1 或 H2 增量，未启动 E2 或训练 PPO。

[实验报告](results/v5.3/e1/E1实验报告.md) · [PDF](results/v5.3/e1/E1实验报告.pdf) · [数据与日志索引](results/v5.3/e1/README.md) · [完整源码与复现](v53/e1/README.md) · [GitHub Release](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.3-e1)

- 独立分支为 [v5.3-e1-gain-prediction](https://github.com/wx01780-rgb/repository-wxz/tree/v5.3-e1-gain-prediction)，E0 起点为 d78338258ab61699d29f6501608440550a6d9ef8。
- 运行前协议与数据提交为 [829c2eb6e2e0e4ef33c658831868956e235010b5](https://github.com/wx01780-rgb/repository-wxz/commit/829c2eb6e2e0e4ef33c658831868956e235010b5)。
- 实验源码、报告、权重和结果提交为 [221d4f84cd9f0edcd3b6012bf9b4adede81a2a61](https://github.com/wx01780-rgb/repository-wxz/commit/221d4f84cd9f0edcd3b6012bf9b4adede81a2a61)。
- 交付提交及发布标签指向 [a88a31869daa642678a49a88ebae8b2b89dcd575](https://github.com/wx01780-rgb/repository-wxz/commit/a88a31869daa642678a49a88ebae8b2b89dcd575)。[下载路径、SHA-256 和发布核验](results/v5.3/e1/发布核验.md) 记录四个附件的回下载结果。
- 本版直接从交付仓库的 E0 分支建立独立工作树。原本地实验库的默认远端未作交付地址。仅更新本分支，main、E0、V5.1 及其标签保持不变。

## 历史版本记录

当前版本为 **V5.1 EDF+EFT 决策改善空间正式诊断**。96 个历史窗口、960 个状态、10,915 个不同替代动作已完成逐步复核。固定种子 42，仿真、约束及目标沿用 V4.1。没有改动调度规则或训练模型，独立验证与扩搜尚未执行。

[在线报告](results/v5.1/report.md) · [PDF 报告](results/v5.1/report.pdf) · [原始数据及统计图表](results/v5.1/README.md) · [源代码及复核](v51/README.md) · [GitHub Release](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.1)

按入样概率加权，整窗平均成本可下降超过 0.01 的状态比例在 S2 为 53.9%，S3 为 79.4%。剔除预实验 8 窗后分别为 53.6% 和 77.9%。这些比例来自限定搜索的事后观察，无法当作在线收益。下一步建议先研究改派风险与后续业务超期影响，等待审批。

| 交付项目 | 版本和位置 |
|---|---|
| 状态 | 96 个基准、10,915 个反事实分支核验通过，96 个独立验证窗口未启用 |
| 实验源码库 | 本地 v3repo 分支 `experiments/v5.1-edf-eft-diagnosis` · Commit `fae450b252f8098535217c0d120f6d2bb58849e5` |
| GitHub 交付库 | repository-wxz 的 [main](https://github.com/wx01780-rgb/repository-wxz/tree/main) 与 [独立分支](https://github.com/wx01780-rgb/repository-wxz/tree/experiments/v5.1-edf-eft-diagnosis) · [hgat-ppo-v5.1](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v5.1) |
| 交付内容 Commit | [92745623051382d3c6d34ebeefacdc92997dcf71](https://github.com/wx01780-rgb/repository-wxz/commit/92745623051382d3c6d34ebeefacdc92997dcf71) · 含实验源码、统计脚本、配置、在线数据与报告，索引提交另列下载信息 |
| 实验记录 | [冻结方案](results/v5.1/protocol.json) · [入样锁定](results/v5.1/plan.json) · [基准](results/v5.1/baseline.csv) · [验收](results/v5.1/qa.json) · 无新增训练日志 |
| 诊断数据 | [抽样概率](results/v5.1/population.csv) · [决策状态](results/v5.1/states.csv) · [候选](results/v5.1/candidates.csv) · [全部干预](results/v5.1/branches.csv) · [典型案例](results/v5.1/cases.csv) |
| 统计结果 | [原始与加权](results/v5.1/summary.csv) · [区间](results/v5.1/intervals.csv) · [超期与成本贡献](results/v5.1/attribution.csv) · [联合价值](results/v5.1/joint.csv) · [折外诊断](results/v5.1/screen.csv) |
| 源码 | [执行与重放](v51/run51.py) · [统计](v51/statistics51.py) · [条件频率](v51/screen51.py) · [快速核验](v51/review51.py) · [案例导出](v51/case51.py) |
| 发布归档 | [完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_full.zip) · [轻量包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_review.zip) · [公开 Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_git.zip) · [压缩包 SHA-256](HGAT-PPO_V5.1_SHA256.txt) · [在线文件校验表](results/v5.1/SHA256SUMS.txt) |

在仓库根目录执行 `python v51/review51.py results/v5.1` 快速复核。实验库与公开交付库各自维护提交历史，公开备份止于上述交付内容提交。

## 历史版本 V5.0

以下为 **V5.0 EDF+EFT 预实验**。预实验已完成并通过复核，正式诊断和独立验证待审批。本版固定 V4.1 和种子 42，未训练、改进或调用学习策略。

[在线报告及正式实验建议](results/v5.0/pilot/report.md) · [PDF 报告](results/v5.0/pilot/report.pdf) · [数据索引](results/v5.0/pilot/README.md) · [源代码与复核命令](v50/README.md) · [GitHub Release](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.0-pilot)

在 EDF+EFT 的 8 个历史窗口抽取 32 个状态，比较 357 个不同的单步替代动作。107 个动作改善、210 个变差、40 个持平。24 个状态至少找到一次改善，整窗成本降幅超过 0.01 的 8 个状态均来自 S2 或 S3。样本为分层抽取，结果不能解释为全轨迹改善率或在线策略收益。

| 交付项目 | 版本和位置 |
|---|---|
| 完成状态 | 8 个基准和 357 个分支完整重放通过，预留窗口 5000–5023 未使用 |
| 实验源码库 | 本地 v3repo 独立分支 `experiments/v5.0-edf-eft-pilot` · Commit `cc0f284fba0bad3058c4c387ac11758ba7faf7da` |
| 公开交付库 | repository-wxz 的 [main](https://github.com/wx01780-rgb/repository-wxz/tree/main) 与 [独立分支](https://github.com/wx01780-rgb/repository-wxz/tree/experiments/v5.0-edf-eft-pilot) · [hgat-ppo-v5.0-pilot](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v5.0-pilot) |
| 交付内容 Commit | [950c7e6d4267d7979f2694919008aa2532acc0eb](https://github.com/wx01780-rgb/repository-wxz/commit/950c7e6d4267d7979f2694919008aa2532acc0eb) · 包含源码、配置、报告、复核脚本与在线数据，后续索引提交仅补充版本与校验信息 |
| 实验记录 | [执行协议](results/v5.0/pilot/protocol.json) · [抽样计划](results/v5.0/pilot/plan.json) · [历史基准](results/v5.0/pilot/baseline.csv) · [验收](results/v5.0/pilot/qa.json) · 本版未训练，无新增训练日志 |
| 核心数据 | [状态](results/v5.0/pilot/states.csv) · [候选](results/v5.0/pilot/candidates.csv) · [原始结果](results/v5.0/pilot/branches.csv) · [统计](results/v5.0/pilot/summary.csv) · [严格交互](results/v5.0/pilot/interactions.csv) · [案例](results/v5.0/pilot/cases.csv) |
| 程序 | [候选与配置](v50/design.py) · [干预](v50/pilot.py) · [统计](v50/stats.py) · [复核](v50/review.py) · [重放](v50/replay.py) |
| 发布与备份 | [完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.0-pilot/HGAT-PPO_V5.0_pilot_full.zip) · [轻量复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.0-pilot/HGAT-PPO_V5.0_pilot_review.zip) · [公开 Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.0-pilot/HGAT-PPO_V5.0_pilot_git.zip) · [压缩包 SHA-256](HGAT-PPO_V5.0_pilot_SHA256.txt) · [在线数据校验表](results/v5.0/pilot/SHA256SUMS.txt) |

在本仓库根目录运行 `python v50/review.py results/v5.0/pilot` 即可复算关键结果。实验源码库与公开交付库历史各自独立，提交编号不同。公开 Git 备份止于上述交付内容提交。

## 历史版本 V4.4

以下为 **V4.4 任务—资源匹配能力专项诊断**。实验使用合成计算任务，研究云、边、端之间的任务分配和核心选择。

[在线阅读报告](results/v4.4/report.md) · [PDF 报告](results/v4.4/report.pdf) · [实验数据和案例](results/v4.4/README.md) · [诊断源码](v44/) · [发布页](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.4)

在 V4.3 C 组的 96 个相同测试输入上，低负载与基准负载的主要改善空间来自跨设备匹配，高负载两类决策共同制约，过载时任务排序贡献更大。单步改派让目标业务受益时，整窗成本仍可能增加。结论限于种子 42 和指定规则。

| V4.4 交付项目 | 位置与状态 |
|---|---|
| 完成状态 | 384 条四组对照、339 条干预轨迹均已重放。5,705 个状态完成评分核对，6 组案例附完整动作记录 |
| 实验分支与 Commit | 本地 `experiments/v4.4-task-resource` · `f73ca506c172f266ec4bf0ad3ff2b4688ae8b955` |
| GitHub 分支与标签 | [main](https://github.com/wx01780-rgb/repository-wxz/tree/main) · [hgat-ppo-v4.4](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v4.4) |
| GitHub 实验内容 Commit | [024feeee846ce4d6277d5f58436ee123e36f721f](https://github.com/wx01780-rgb/repository-wxz/commit/024feeee846ce4d6277d5f58436ee123e36f721f) · 含全部诊断源码、报告与在线数据 |
| 交付仓库 Git 备份 | [main 截至 024feee](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.4/HGAT-PPO_V4.4_git.zip) · [三个压缩包的 SHA-256](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.4/HGAT-PPO_V4.4_SHA256.txt) |
| 源码与复核 | [执行配置](v44/protocol.json) · [对照](v44/rollout44.py) · [单步干预](v44/branch44.py) · [图与 Actor](v44/graph44.py) · [统计](v44/stats44.py) · [复核说明](v44/README.md) |
| 训练与模型 | 无新增训练，冻结 V4.3 C 组第 48 窗末权重 · [训练日志](results/v4.3/train/old/history.csv) · [验证日志](results/v4.3/train/old/validation.csv) |
| 数据与案例 | [成本和指标](results/v4.4/tables/summary.csv) · [配对与区间](results/v4.4/tables/effects.csv) · [任务与核心选择](results/v4.4/tables/choices.csv) · [干预记录](results/v4.4/tables/single.csv) · [案例](results/v4.4/tables/cases.csv) |
| 下载与校验 | [完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.4/HGAT-PPO_V4.4_full.zip) · [轻量复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.4/HGAT-PPO_V4.4_review.zip) · [压缩包 SHA-256](HGAT-PPO_V4.4_SHA256.txt) · [在线文件校验表](results/v4.4/SHA256SUMS.txt) |

在仓库根目录运行 `python v44/review44.py results/v4.4` 即可用 Python 3.12 标准库复核在线数据。完整重跑需要从 V4.2 复核包恢复两份原始规格文档，详见 [复算步骤](v44/README.md)。

## V4.3 资源状态特征与训练充分性验证

[在线阅读报告](results/v4.3/report.md) · [PDF](results/v4.3/report.pdf) · [实验数据索引](results/v4.3/README.md) · [源代码与复核说明](v43/README.md) · [GitHub Releases](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.3)

| V4.3 交付项目 | 位置与状态 |
|---|---|
| 完成状态 | 已完成 96 个训练窗口、384 条测试轨迹及回放。单精度压力测试有一项超限，见报告第 10 节 |
| 实验分支与 Commit | 本地 `experiments/v4.3-resource-budget` · `50a1d765c315bc0e4684044ae7686a1744b7c9ca` |
| GitHub 分支与标签 | [main](https://github.com/wx01780-rgb/repository-wxz/tree/main) · [hgat-ppo-v4.3](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v4.3) |
| GitHub 实验内容 Commit | [9fff69bd3e1585dfc5eed4892c70224750cbece0](https://github.com/wx01780-rgb/repository-wxz/commit/9fff69bd3e1585dfc5eed4892c70224750cbece0) · 含源码、报告与数据，后续索引提交补充本行和 Git 备份信息 |
| 实验代码与配置 | [v43](v43/) · [批准方案](v43/approval/审批方案.md) · [执行配置](results/v4.3/analysis/executed.json) · [统计脚本](v43/statistics43.py) |
| 数据与日志 | [评价指标](results/v4.3/analysis/summary.csv) · [配对分析](results/v4.3/analysis/effects.csv) · [原特征日志](results/v4.3/train/old/history.csv) · [新特征日志](results/v4.3/train/relative/history.csv) |
| 报告与在线文件 | [results/v4.3](results/v4.3/) · [文件校验表](results/v4.3/SHA256SUMS.txt) |
| 下载与校验 | [完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.3/HGAT-PPO_V4.3_full.zip) · [轻量复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.3/HGAT-PPO_V4.3_review.zip) · [SHA-256](HGAT-PPO_V4.3_SHA256.txt) |
| Git 历史备份 | [交付仓库 main 截至 9fff69b](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.3/HGAT-PPO_V4.3_git.zip) · [三个压缩包的 SHA-256](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.3/HGAT-PPO_V4.3_SHA256.txt) |

固定训练种子 42。原特征、12 窗训练的 A 组在基准场景的综合成本为 2.867，延长至 48 窗的 C 组为 1.026，在四种负载下均取得最低平均成本。新特征的短预算收益随负载变化，延长训练后四种负载的平均成本均高于 C。单种子结果不代表跨初始化的稳定性。复核记录保留单精度压力测试中一项略高于预定阈值的差异。

可在本仓库根目录执行 `python v43/review.py results/v4.3` 复核已提交的表格。下载 V4.3 复核包或完整包后，在解压出的 HGAT_V43 目录执行 `python v43/review.py .`。重跑仿真所需的两份原始文档沿用 V4.2 复核包，恢复方法见 [复算步骤](v43/README.md)。

## V4.2 资源选择能力专项机理诊断

[查看诊断方案](v42/方案.md) · [查看复核步骤](v42/复核说明.md) · [下载 V4.2 实验数据和报告](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.2)

## 源码入口

| 研究环节 | 主要文件 |
| --- | --- |
| V4.3 对照实验 | [Python 特征](v43/study.py) · [C 实现](v43/relative.c) · [训练](v43/train.py) · [测试](v43/evaluate.py) · [固定状态](v43/mechanism.py) · [配对统计](v43/statistics43.py) · [复核](v43/review.py) |
| HGAT 联合网络与 PPO 训练 | [网络](HGAT-PPO_Reproduction_V3.0/source/network.py) · [训练](HGAT-PPO_Reproduction_V3.0/source/train.py) |
| V3.1 的 E2 模型和显式等待特征 | [模型变体](v31/variants.py) · [机理实验](v31/mechanism.py) |
| V4.1 工作负载与调度环境 | [参数](v41/settings.json) · [任务生成](v41/workload.py) · [事件仿真](v41/engine.py) · [状态和匹配特征](v41/state.py) |
| 四组对照与运行库 | [训练入口](dual/fit.py) · [决策规则](dual/test_dual.py) · [接口](dual/bridge.py) · [C 实现](dual/fast.c) |
| V4.2 诊断 | [历史回放](v42/historical.py) · [分层表征与打分](v42/probe.py) · [固定状态交叉打分](v42/cross.py) · [忙闲统计](v42/census.py) |
| 干预与复核 | [单步换核](v42/branch.py) · [汇总](v42/stats.py) · [轨迹复验](v42/verify.py) · [完整性检查](v42/review.py) |

早期实验保留在 [algorithms](algorithms)、[environment](environment)、[experiments](experiments)、[tests](tests)、[diagnosis](diagnosis) 和 [v40](v40) 等目录。V4.2 使用 V4.1 冻结环境和既有 E2 权重。早期脚本引用的独立实验输出不随源码分发。

## 快速复核 V4.2

使用 Python 3.12，在仓库根目录打开 PowerShell。下载[复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip)到仓库根目录。以下步骤只需要 Python 标准库。

```powershell
python -m zipfile -e HGAT-PPO_V4.2_review.zip .
python v42/review.py HGAT_V42
```

检查通过后，在 `HGAT_V42/报告` 查看 PDF 和离线 HTML。原发布页有校验表，下载文件的英文名称与原始中文名称对应关系见发布说明。

## 运行 V4.1 仿真检查

从上一步解压的复核包复制原版仿真参数表与任务书。环境加载时校验原始文件的 SHA-256，保留 Python 断言。输出目录需使用尚不存在的路径。

```powershell
Copy-Item -LiteralPath .\HGAT_V42\v41\spec -Destination .\v41 -Recurse
python -m pip install -r v41/requirements.txt
python v41/run.py test local_hand
```

若需重放全部实验，请下载[完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_full.zip)，在独立目录中解压，按[复核说明](v42/复核说明.md)准备原始轨迹、模型、Windows x64 运行库和 [Python 依赖](dual/requirements.txt)。模型权重、轨迹、Git 历史备份和原始文档保留在发布包中。

## 版本对应

V4.3 实验源码对应 `50a1d765c315bc0e4684044ae7686a1744b7c9ca`，交付仓库的 `hgat-ppo-v4.3` 标签包含该版代码。实验仓库与交付仓库的提交编号不同。

V4.2 源码对应实验仓库提交 `e1d1f4146b93287a9d40f6ea72ae17e3d3dbf0b3`。既有发布标签 `hgat-ppo-v4.2` 创建于源码补交前。请从 [V4.2 源码提交](https://github.com/wx01780-rgb/repository-wxz/tree/d9f6e2c6f5fa337671060d3537408957a654b377) 浏览对应源码。
