# V5.4-P1 高负载 DAG 超期风险感知调度

**执行通过，7 个候选均未满足筛选条件。** 维持 EDF+EFT，等待科研验收。仅使用既有开发窗口，无训练、独立验证或 P2。

[完整报告](V5.4-P1实验报告.md) · [PDF](V5.4-P1实验报告.pdf) · [代码与一键复核](../../../v54/p1/README.md) · [执行验收](acceptance.json) · [GitHub Release](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.4-p1)

|内容|直接查阅|
|---|---|
|预注册|[协议和配置](../../../v54/p1/protocol.json) · [逐窗配置清单](sample_manifest.csv) · [清单锁](prelock.json) · [环境](environment.json) · [输入与代码哈希](runtime_hashes.csv) · [实现差异](source_diff.md)|
|整窗结果|[192 条正式轨迹](trajectory_metrics.csv) · [32 条先导](pilot_metrics.csv) · [负载均值](summary.csv) · [筛选明细](screening.csv)|
|业务级原始结果|[S0](jobs/S0.csv) · [S1](jobs/S1.csv) · [S2](jobs/S2.csv) · [S3](jobs/S3.csv)|
|业务类型|[逐窗业务类型](type_metrics.csv) · [分负载及业务类型](type_summary.csv)|
|统计及开销|[配对变化](paired.csv) · [区间](intervals.csv) · [组合差异](contrasts.csv) · [时延](timing.csv)|
|图表|[成本改善率与区间](figures/cost.svg) · [逐窗成本差异](figures/windows.svg)|
|回归与边界|[单元测试](unit_tests.csv) · [访问路径](access_audit.csv) · [历史一致性](baseline_checks.csv) · [失败记录](failure_log.csv)|
|阶段及运行日志|[准备](logs/prepare.log) · [合成测试](logs/tests.log) · [先导](logs/pilot.log) · [先导验收](pilot_pass.json) · [剩余轨迹](logs/remaining.log) · [执行验收记录](remaining_pass.json) · [筛选日志](logs/analysis.log) · [打包日志](logs/trace.log)|
|逐动作记录|[分卷地址与摘要](archive_index.csv) · [192 份轨迹索引](trace_index.csv) · [展开程序](../../../v54/p1/traces.py) · [项目 SHA256SUMS](SHA256SUMS.txt)|

## 口径和文件格式

- uid 为负载和历史窗口，config 为实验配置。G0 是基准，G1 只改任务，G2 只改核心，G3 同改两处。后缀 025、050、100 分别表示 λ 为 0.25、0.5、1。配置编号与科研阶段门无关。先导已包含在全表，不能重复追加。
- 逐业务表按 uid、config、job 组合定位。release、deadline、feedback 为到达、绝对期限、回传时刻。D 为相对期限，p 为优先级，kind 为业务类型，tp 为拓扑模板。T 为秒，E 为焦耳，U 为归一化超期，late 为超期指示，J 为成本。cost_T、cost_E、cost_U 为三项带权成本，weighted_U 为 pU 的平均值。窗口列 J 为每业务均值，total_J 为整窗总和。
- 跨窗成本改善率按两个等权均值计算，正值有利。late 为比例，late_pp 为候选减基准的百分点差，负值有利。配对表的 delta 列均为候选减基准。intervals 的 late 以比例计。组合表的交互差为 G3−G2−G1+G0。未通过项计数只对候选配置适用。每种负载仅六窗，阈值比较不用区间或舍入值。
- 四个 ZIP 互相独立。按 trace_index 中的 member 路径读取 NPZ，数组 tasks 和 wait 按列存储，转置后每行为一次派发或等待。tasks 顺序为业务、节点、核心、派发、输入可用、开始、结束、核心排队、CPU 能耗和通信能耗。wait 为当前时间、下一时间、活跃业务数、区间奖励。event 指向派发在合并事件流中的零起始序号，其他位置依次填入等待。decision_ns 为各派发的决策纳秒。完整事件流可由展开程序复原。SHA-256 对实际下载文件及成员分别提供。
- failure_log 仅有表头代表没有失败分支。没有模型训练，未生成权重或训练日志。SHA256SUMS 对应交付提交的本版源码和结果，排除校验表自身以及随后的发布核验记录。

[完整实验包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.4-p1/HGAT-PPO_V5.4_P1_full.zip) · [轻量包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.4-p1/HGAT-PPO_V5.4_P1_review.zip) · [Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.4-p1/HGAT-PPO_V5.4_P1_git.zip) · [附件校验表](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.4-p1/HGAT-PPO_V5.4_P1_SHA256.txt)
