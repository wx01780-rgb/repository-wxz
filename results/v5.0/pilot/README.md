# V5.0 EDF+EFT 预实验数据与复核

已完成预实验并停止。正式诊断和独立验证待审批。没有训练、权重更新或训练日志。

[在线报告](report.md) · [PDF](report.pdf) · [诊断代码与复核命令](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v5.0-pilot/v50) · [完整包、轻量包及 Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.0-pilot) · [文件哈希](SHA256SUMS.txt)

| 内容 | 数据 |
|---|---|
| 环境、抽样、实际预算 | [执行协议](protocol.json) · [锁定清单](plan.json) · [冒烟](smoke.json) · [剩余批次](run.json) |
| 基准及审计 | [8 窗及 T1/T2/T3](baseline.csv) · [365 条轨迹审计](audit.csv) · [验收](qa.json) |
| 干预前可用数据 | [总体与抽样概率](population.csv) · [状态](states.csv) · [含未试动作的候选和排名](candidates.csv) |
| 事后评价 | [全部分支](branches.csv) · [各状态最佳值](opportunities.csv) · [正负案例](cases.csv) |
| 统计 | [分组汇总](summary.csv) · [局部与系统方向](concordance.csv) · [严格交互](interactions.csv) · [在线特征分组](features.csv) |
| 敏感性与审批 | [收益阈值](sensitivity.csv) · [图](figures/thresholds.svg) · [前缀预算与耗时](budget.csv) · [正式预算估算](proposals.csv) |

在 GitHub 仓库根目录执行 `python v50/review.py results/v5.0/pilot`。独立压缩包解压后在 HGAT_V50 目录运行 `python v50/review.py pilot`。完整重放需要冻结规格表，见代码复核指南。

- uid 为负载和历史窗口，sid 再加零基派发步号，bid 另加从 1 开始的替代动作序号。候选中 bid 为空表示没有试该动作。period 0、1、2 为到达期三等分，3 为排空期。inclusion 为总体内该状态的一阶入样概率。每个自然窗口内的多个状态与分支相关。
- stratum 是状态的自由度，B、T、R、F 依次表示两者可换、仅任务、仅资源、强制。groups 是替代动作的组别，TJ 同属两组，汇总 ALL 只计一次。rank 与 key 记录排序及首次入列依据。合法数量 legal_pairs 含原派发动作，eligible 限三组定义的去重替代集合。
- summary 的 kind 按原 EDF 业务划分。branches 的 base_kind 与 kind 分别指原业务和替代业务，target 为替代业务，source 为原 EDF 业务，other_gain 排除 target 后按业务求和。目标和原业务相同时，两列重复，不能相加。秒、焦耳、超期比例均使用原始单位。
- branches、cases 中的成本、后续动作、耗时和审计列均为事后数据。base_J、new_J 为整窗业务平均成本，deltaJ 为前者减后者。正负按 10⁻⁹ 判定，原始值不截断。best 含保留基准，max_raw 保留替代动作的实际最大值。没有候选的组留空。extra 为联合组相对单项最佳的有符号差，union_extra 为加上联合候选后新增的非负收益。
- 所有用于讨论正式实验的数字只是估算。历史实验库起点为 f73ca506c172f266ec4bf0ad3ff2b4688ae8b955，抽样协议和执行代码锁定提交为 5d0f05e5a8ada96911cd34be772e3d9ca4b2664b。交付仓库 V4.4 标签指向 1ea3b716a76dde8a1c9bcc630076ae15c11e17b5。
