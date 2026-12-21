# V4.3 实验结果与复核入口

[在线报告](report.md) · [PDF 报告](report.pdf) · [完整实验代码](../../v43/) · [复核和重跑说明](../../v43/README.md) · [发布与下载](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.3)

训练种子为 42。A、C 共用原特征训练轨迹，B、D 共用连续相对时间特征轨迹，分别在 12 窗和 48 窗截取。每个场景使用相同的 24 个输入窗口。四组的窗口内平均业务成本 J 如下，越低越好。

| 场景 | A 原特征 12 窗 | B 新特征 12 窗 | C 原特征 48 窗 | D 新特征 48 窗 |
|---|---:|---:|---:|---:|
| S0 基准 | 2.867 | 2.580 | 1.026 | 2.068 |
| S1 低负载 | 3.302 | 3.178 | 1.077 | 2.364 |
| S2 高负载 | 4.647 | 7.449 | 3.270 | 7.560 |
| S3 过载 | 20.024 | 30.144 | 5.804 | 29.722 |

## 直接查阅数据

| 内容 | 文件与说明 |
|---|---|
| 实验设计 | [审批方案](../../v43/approval/审批方案.md) · [特征对照](../../v43/approval/新旧特征对照.csv) · [预算](../../v43/approval/训练预算及分组.csv) |
| 执行配置 | [本次实际参数](analysis/executed.json) · [输入索引](inputs.csv) · [仿真配置](../../v41/settings.json) · [训练清单](study.json) 内 settings 保留旧协议，本次仅用种子 42 |
| 核心指标 | [分工况和业务的均值](analysis/summary.csv) · [逐窗指标](test/windows.csv) · [指标计算](../../v43/evaluate.py) |
| 配对统计 | [主效应、交互与 95% 区间](analysis/effects.csv) · [逐窗配对差](analysis/paired_windows.csv) · [统计脚本](../../v43/statistics43.py) |
| 原特征训练 | [192 次更新](train/old/history.csv) · [验证曲线](train/old/curve.csv) · [逐实例验证](train/old/validation.csv) |
| 新特征训练 | [192 次更新](train/relative/history.csv) · [验证曲线](train/relative/curve.csv) · [逐实例验证](train/relative/validation.csv) |
| 训练充分性 | [每轮表现](analysis/training_cycles.csv) · [策略变化](analysis/monitor.csv) · [验证终点与最优点](analysis/validation_endpoints.csv) · [逐窗变化](analysis/validation_change.csv) |
| 资源辨识 | [固定状态评分](analysis/fixed_policy.csv) · [核配对与贡献](analysis/fixed_pairs.csv) · [线性读出](analysis/readout.csv) · [尺度敏感性](analysis/readout_scale_audit.csv) |
| 适用范围 | [忙闲机会](analysis/opportunity.csv) · [逐状态分层](analysis/opportunity_details.csv) · [响应路径](analysis/path_means.csv) · [路径分量配对](analysis/path_effects.csv) |
| 核验 | [环境检查](qa/checks.csv) · [实际更新对照](qa/packed_parity.csv) · [单精度例外与双精度复查](qa/relative_precision.csv) · [训练回放](qa/train_replay_48.csv) · [测试检查](test/audit.csv) · [测试重放](test/replay.csv) |

case 对应 S0 至 S3，kind 为 0 时表示全部业务，1 至 3 分别为 T1、T2、T3。T、queue、gap 的单位是秒，E 的单位是焦耳，late 为超期率。same_busy 在同设备有空闲核与忙核时计算，unnecessary 按全部分配计实际多等率。条件比例无分母时留空。统计时窗口等权，合并计数另列。成本比较以降低为正，交互为 (C−D)−(A−B)。[字段解释](../../v43/README.md) 包含完整口径。

## 从仓库直接复核

在仓库根目录执行以下命令。仅需 Python 3.12 标准库，保持断言启用。

```console
python v43/review.py results/v4.3
```

[文件校验表](SHA256SUMS.txt) 覆盖本目录除校验表自身外的文件。完整重跑需要从 [Releases](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.3) 下载包含 26 个模型检查点、输入和完整轨迹的实验包。两份原始规格文档从 [V4.2 复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip) 恢复，见 [操作步骤](../../v43/README.md)。
