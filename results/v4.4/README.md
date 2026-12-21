# V4.4 任务—资源匹配能力专项诊断

[Markdown 报告](report.md) · [PDF 报告](report.pdf) · [实验配置](protocol.json) · [源码与复核说明](https://github.com/wx01780-rgb/repository-wxz/tree/hgat-ppo-v4.4/v44) · [模型、完整轨迹与 Git 备份](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.4)

固定 V4.3 C 组 48 窗模型，训练种子 42。没有新训练。沿用 [V4.3 原特征训练日志](https://github.com/wx01780-rgb/repository-wxz/blob/hgat-ppo-v4.3/results/v4.3/train/old/history.csv) 和 [验证记录](https://github.com/wx01780-rgb/repository-wxz/blob/hgat-ppo-v4.3/results/v4.3/train/old/validation.csv)。G1 为原策略，G2 为 EDF 与 EFT 规则，G3 仅替换任务规则，G4 仅替换核心规则。

## 在线查询

| 研究问题 | 数据及记录 |
|---|---|
| 哪个决策主导成本差距 | [分场景与业务](tables/summary.csv) · [配对收益与区间](tables/effects.csv) · [逐窗口原值](tables/windows.csv) · [逐窗口差值](tables/paired.csv) |
| 有空闲核心时如何选择 | [派发与选核](tables/choices.csv) · [每窗计数](tables/behavior.csv) · [计算、通信和能耗](tables/resource_tradeoffs.csv) |
| 图注意力与评分 | [注意力摘要](tables/attention.csv) · [向量和分差](tables/representations.csv) · [留出窗口读出](tables/readout.csv) · [干预点贡献](tables/margin_summary.csv) |
| 固定状态原始记录 | [候选和注意力](tables/graph_states.csv) · [状态内配对](tables/graph_pairs.csv) · [实际动作与替代动作分数](tables/graph_margins.csv) |
| 改一个动作会怎样 | [339 次单步干预](tables/single.csv) · [分层统计](tables/single_effects.csv) · [按目标业务类型](tables/single_kind.csv) |
| 对照案例 | [案例索引](tables/cases.csv) · [E1](cases/E1.csv) · [E2](cases/E2.csv) · [E3](cases/E3.csv) · [E4](cases/E4.csv) · [E5](cases/E5.csv) · [E6](cases/E6.csv) |
| 轨迹与奖励是否一致 | [仿真核算](tables/audit.csv) · [四组重放](tables/replay_main.csv) · [干预重放](tables/replay_single.csv) · [文件校验表](SHA256SUMS.txt) |

场景编号 0 至 3 依次为基准、低负载、高负载和过载。kind 为 0 表示总体，1、2、3 表示三类业务。时间以秒计，能耗以焦耳计，比例用 0 至 1 记录。无可选机会时比例留空。窗口、任务、核心和步号按原始标识存储，步号从 0 起。案例轨迹中 forced 为 1 的行表示唯一强制改派的步骤。

## 快速复核

使用 Python 3.12，保留断言。克隆仓库后在仓库根目录执行 `python v44/review44.py results/v4.4`。若下载了完整包或轻量包，在解压出的 HGAT_V44 目录执行 `python v44/review44.py .`。以上数表复核只用标准库，完整重跑步骤见 v44/README.md。
