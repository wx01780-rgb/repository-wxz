# V5.3 E1 全局收益辨识能力实验

**执行通过，科学目标未通过。** 本阶段仅限历史开发窗口的离线诊断。没有训练 PPO、引入新图网络、使用封存窗口或启动 E2。待独立科研审查。

[完整报告 Markdown](E1实验报告.md) · [PDF](E1实验报告.pdf) · [锁定协议](E1实验协议.md) · [源码与复核](../../../v53/e1/README.md) · [发布页](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.3-e1)

|记录|链接|
|---|---|
|实验分支|[v5.3-e1-gain-prediction](https://github.com/wx01780-rgb/repository-wxz/tree/v5.3-e1-gain-prediction)|
|E0 验收起点|[d78338258ab61699d29f6501608440550a6d9ef8](https://github.com/wx01780-rgb/repository-wxz/commit/d78338258ab61699d29f6501608440550a6d9ef8)|
|拟合前协议和数据|[829c2eb6e2e0e4ef33c658831868956e235010b5](https://github.com/wx01780-rgb/repository-wxz/commit/829c2eb6e2e0e4ef33c658831868956e235010b5)|
|实验源码、报告、结果与权重|[221d4f84cd9f0edcd3b6012bf9b4adede81a2a61](https://github.com/wx01780-rgb/repository-wxz/commit/221d4f84cd9f0edcd3b6012bf9b4adede81a2a61)|
|发布索引|[E1 分支根目录与附件校验记录](https://github.com/wx01780-rgb/repository-wxz/tree/v5.3-e1-gain-prediction)|

## 从结论到原始数据

|内容|可直接查阅的证据|
|---|---|
|判定|[执行验收](analysis/qa.json) · [科学判定](analysis/verdict.json) · [配置](../../../v53/e1/protocol.json)|
|输入|[来源与历史审计](data/source.json) · [417 个运行文件](data/inputs.csv) · [锁定清单](data/input_lock.csv) · [样本审查](样本完整性审查报告.md)|
|窗口与状态|[窗口及排除原因](data/windows.csv) · [分折清单](fit/splits.csv) · [状态入样](data/states.csv) · [快照](data/snapshots/) · [逐窗重放](data/window_audit.csv)|
|候选与标签|[资格及概率](data/pool.csv) · [覆盖率](analysis/coverage.csv) · [稀有样本](analysis/rare_samples.csv) · [换算明细](data/labels.csv) · [输入审计汇总](data/audit.json)|
|特征|[字段、单位与取值范围](analysis/feature_register.csv) · [替换动作](data/features.csv) · [原动作](data/baseline_features.csv)|
|防泄漏|[审查报告](未来信息泄漏审查报告.md) · [逐项记录](analysis/leakage.csv) · [分折隔离](analysis/fold_audit.csv) · [选择规则](analysis/selection_audit.csv)|
|训练与推理|[环境](fit/run.json) · [216 次拟合](fit/fit_log.csv) · [逐轮损失](fit/mlp_loss.csv) · [阈值](fit/inner_gates.csv) · [模型权重](weights/) · [独立重载审计](analysis/weights_audit.csv)|
|预测|[全部折外预测](fit/oof.csv) · [状态误差](analysis/state_errors.csv) · [分负载指标与时延](analysis/metrics.csv) · [误差变化](analysis/mae_changes.csv)|
|动作选择|[逐候选排序](analysis/ranking.csv) · [逐状态选择](analysis/choices.csv) · [动作计数](analysis/behavior.csv) · [极值案例](analysis/illustrations.csv)|
|收益贡献|[逐窗动作收益](analysis/window_actions.csv) · [分负载汇总](analysis/decision.csv) · [配对区间](analysis/paired.csv) · [补充诊断](analysis/supplement.csv)|
|图表|[收益及参考上界](figures/actions.svg) · [特征增量与交互](figures/contrasts.svg)|
|运行日志|[原始包恢复](logs/setup.log) · [数据](logs/build.log) · [拟合](logs/fit.log) · [统计](logs/analysis.log) · [核验](logs/verify.log) · [审查](logs/review.log)|
|复现|[PowerShell 命令](复现命令.ps1) · [隔离复跑](logs/reproduction.log) · [图表核对](logs/confirm.log) · [23 表清单](logs/reproduction.csv) · [免训练核验](logs/local_check.log) · [科研文件 SHA-256](evidence_sha256.csv)|

在线目录保留 72 个纯数值 NPZ 文件及全部核心 CSV，逐一哈希在训练日志与文件清单中。较大表在 GitHub 无法直接预览时可使用 Raw 下载。按模型与组、sid、bid 关联预测和标签，原动作及未替换情况单列。

## 下载

[交付提交、直接下载、大小及 SHA-256 核验记录](发布核验.md)

[完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e1/HGAT-PPO_V5.3_E1_full.zip) 含 E1、复现依赖的 E0 目录和全部归档证据。另需两份历史原始输入，下载方式见源码说明。

[轻量包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e1/HGAT-PPO_V5.3_E1_review.zip) 供快速阅读与查数，不含逐窗压缩快照、权重、完整候选大表或 E0 目录。

[Git 增量备份](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e1/HGAT-PPO_V5.3_E1_git.zip) 以 E0 验收提交为前提。

[附件 SHA-256](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e1/HGAT-PPO_V5.3_E1_SHA256.txt) 用于压缩包校验。各包内另有文件清单。
