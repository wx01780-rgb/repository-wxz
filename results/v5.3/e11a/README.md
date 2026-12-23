# V5.3 E1.1-A 跨任务影响机制专项诊断

**执行验收通过，科研结论待验收，G2 未通过。** 本次只做历史配对诊断。没有读取封存窗、启动 E1.1-B、算法训练或技术选型。原始轨迹以十一份独立 ZIP 提供，均按完整窗口划分。

[专项报告](E1.1-A专项诊断报告.md) · [PDF](E1.1-A专项诊断报告.pdf) · [阶段验收](阶段验收.json) · [复核说明与一键命令](../../../v53/e11a/README.md) · [字段字典](../../../v53/e11a/fields.md) · [版本发布](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.3-e11a)

|内容|在线数据|
|---|---|
|材料、预算与预先锁定|[协议](../../../v53/e11a/protocol.json) · [锁文件](lock.json) · [环境](environment.json) · [运行清单](runtime_hashes.csv) · [窗口](windows.csv) · [样本](sample_manifest.csv)|
|无扰动与正确性|[先导摘要](pilot_pass.json) · [先导结果](pilot_audit.csv) · [先导索引](pilot_index.csv) · [前缀](prefix_check.csv) · [全部重放审计](replay_audit.csv) · [失败记录](failure_log.csv)|
|A1–A2|[核心预约与分歧](A1_resource.csv) · [DAG 传播](A2_dag.csv) · [阻塞证据](blocker_paths.csv)|
|A3–A4|[逐分支超期分解](A3_deadline.csv) · [期限统计](deadline_stats.csv) · [影响链与累计成本](A4_chain.csv)|
|A5|[逐字段登记](A5_observability.csv) · [读取审查](dependencies.csv) · [状态覆盖](visibility_states.csv) · [逐动作复算与扰动](visibility_checks.csv)|
|估计与分层|[窗口均值](window_stats.csv) · [区间和分位数](intervals.csv) · [分支分布](branch_distribution.csv) · [动作类型、符号、阈值及暴露](strata.csv)|
|案例|[固定案例](cases.csv) · [业务](case_jobs.csv) · [节点](case_nodes.csv) · [前驱与输入](case_arcs.csv)|
|图表|[成本区间](figures/cost.svg) · [累计变化](figures/horizon.svg)|
|运行日志|[准备](logs/prepare.log) · [先导](logs/pilot.log) · [剩余](logs/remaining.log) · [复算](logs/accounting.log) · [首次分卷](logs/pack.log) · [进程资源](worker_log.csv)|
|原始证据与版本|[最终分卷索引](archive_index.csv) · [所有数据块](event_trace_index.csv) · [文件 SHA-256](evidence_sha256.csv) · [分卷调整](logs/transport.json)|

总成本差取替代减基准，收益符号相反。其他业务排除替代业务。后续重排与未来到达可重叠。发现和内部复核均为已使用的历史开发数据。选择器未训练，无训练日志。完整实验包与原始轨迹分卷共同构成本版全量交付。原始大文件按窗口选取，无需下载所有分卷才能看报告。

[完整实验包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e11a/HGAT-PPO_V5.3_E11A_full.zip) · [轻量复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e11a/HGAT-PPO_V5.3_E11A_review.zip) · [增量 Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e11a/HGAT-PPO_V5.3_E11A_git.zip) · [全部附件校验表](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e11a/HGAT-PPO_V5.3_E11A_SHA256.txt)
