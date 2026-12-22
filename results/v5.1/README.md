# V5.1 EDF+EFT 决策改善空间正式诊断

[完整在线报告](report.md) · [PDF](report.pdf) · [代码与复核说明](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v5.1/v51) · [完整包、轻量包与 Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.1) · [在线文件 SHA-256](SHA256SUMS.txt)

S0–S3 各 24 个历史窗口，种子 42，每窗 10 个决策状态，每状态最多 12 个不同候选。只做离线单步诊断。未训练模型，无新增训练日志。独立验证窗口 5000–5023 未启用。

## 直接查看数据

| 主题 | 文件 |
|---|---|
| 预注册和冻结 | [方法与输入指纹](protocol.json) · [干预前锁定清单](plan.json) |
| 复现和验收 | [总体与分业务基准](baseline.csv) · [基准审计](baseline_audit.csv) · [全部分支审计](audit.csv) · [验收指标](qa.json) · [轨迹清单](catalog.csv) |
| 决策时信息 | [总体与入样概率](population.csv) · [入样状态](states.csv) · [完整候选及未选项](candidates.csv) |
| 事后观测 | [所有正负分支](branches.csv) · [逐状态最佳收益](opportunities.csv) · [典型案例](cases.csv) |
| 原始和加权比较 | [分组统计](summary.csv) · [独立窗口明细](windows.csv) · [按窗口重抽区间](intervals.csv) · [阈值敏感性](sensitivity.csv) · [搜索深度](budget.csv) |
| 机理 | [条件分组](mechanisms.csv) · [目标和系统方向交叉](concordance.csv) · [联合额外价值](joint.csv) · [合法四格交互](interactions.csv) |
| 事后分解 | [成本分量及其他业务贡献](attribution.csv) · [按时段比较](periods.csv) |
| 折外诊断 | [分组概率与支持数](scores.csv) · [判别和校准](screen.csv) · [排序结果](ranking.csv) · [配对比较区间](screen_intervals.csv) |
| 图表 | [主要改善率与区间](figures/opportunity.svg) · [总体分层](figures/population.svg) · [折外排序与风险](figures/screening.svg) |

在仓库根目录运行 `python v51/review51.py results/v5.1`。统计复算命令为 `python v51/statistics51.py results/v5.1`。使用完整或轻量包时，进入 HGAT_V51 目录后把结果路径替换为 results。数据表较大时，可通过 GitHub 的 Raw 或下载原始文件按钮查看全部记录。

## 口径和字段

- uid 表示负载与窗口。sid 增加从 0 开始的派发步号。bid 再增加从 1 开始的候选序号。候选的 bid 为空时未运行。traces 中每个文件按同窗 branches 行顺序保存可逆动作差分。成本重算使用业务编号对齐。
- stratum 的 B、T、R、F 分别表示两种选择都有、只能换任务、只能换核心和唯一派发动作。groups 的 T、R、J 表示任务组、资源组和联合组。TJ 有两个成员身份，合计时只计一次。合法配对数 legal_pairs 包含基准，eligible 为三组去重后的替代数，searched 为实际检查数。组间覆盖差异会影响最佳值比较。
- population 以原 EDF 业务类型和时段分格，stratum_N 为层总体，quota 为每层名额，inclusion 为入样概率，weight 为倒数。period 的 0–2 为固定到达期三等份，3 为排空期。priority 为业务超期权重。slack 为期限减节点预计完成时刻，cp 为从当前节点到出口的理论最快剩余计算路径，cp_slack 为期限减当前时刻再减 cp。均未使用未来到达。
- branches 内的 kind 为改派业务类型，base_kind 为原类型。其余按状态分组的 kind 沿用原 EDF 类型。target_gain 为改派业务的最终成本下降，source_gain 为原业务的最终成本下降。业务相同时两项相同，不能重复求和。other_gain 为其他业务的成本下降合计。deltaJ 等于 target_gain 与 other_gain 之和除以窗口业务数。base 与 new 的 T、E、late 分别是整窗平均响应秒数、能耗焦耳和超期比例。cost_T、cost_E、cost_U 为加权成本分量。
- scope 的 all 与 no_pilot 分别表示 96 窗和去掉各负载 4000、4001 后的 88 窗。raw 为未加权，ipw 为入样概率逆加权。n、hits、tried、wins 等计数保留真实观测数，mass 为权重和。rate 和 material 表示整窗 ΔJ 严格超过 0.01。any 使用 10⁻⁹。positive、negative、strong、harm 是已搜索动作中正、负、超过 0.01、低于 −0.01 的比例。best 含保留原动作，max_raw 为实际候选最大值，rel1 为最佳值超过本窗基准 1%。
- 负载或业务条件下缺少合法机会的组不参与该组分母。mechanisms 的 priority、slack、cp_slack、compute_path、energy 使用替代值减原值的符号，immediate 使用原节点减替代节点的 2 倍完成时间差和 0.2 倍能耗差之和的符号。concordance 的正号为成本下降。joint 的 signed 是联合最佳减较好单项，added 只取非负部分。interactions 为匹配四个动作的收益差。
- scores 的 label 是事后观察到的阈值标签，support 为其余折的同格样本量。频率只使用同格其他折的结果。排名同分取并列动作收益均值。ranking 中 oracle 只代表本次事后搜索上限，真实全局最优未知。候选结果、事后赢家、后续事件与目标收益均不作为判断时输入。

## 版本链

本地实验分支为 `experiments/v5.1-edf-eft-diagnosis`，V5.0 起点为 `cc0f284fba0bad3058c4c387ac11758ba7faf7da`。方法冻结提交为 `d91b70929d622becb71f912b7371bf69d07e9f42`，干预前锁定清单提交为 `a86724bd6833b1282db7bf4b0527592cf2924a7d`。公开交付仓库的提交与本地实验库独立编号，详见仓库根目录 README。
