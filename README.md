# HGAT-PPO 飞机装配云边端计算调度

当前实验版本为 **V4.2 资源选择能力专项机理诊断**。本仓库提供可直接浏览的算法、仿真、训练、历史回放和诊断源码。实验使用合成计算任务，研究云、边、端之间的任务分配和核心选择。

[查看诊断方案](v42/方案.md) · [查看复核步骤](v42/复核说明.md) · [下载 V4.2 实验数据和报告](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v4.2)

## 源码入口

| 研究环节 | 主要文件 |
| --- | --- |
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

本次源码取自实验仓库提交 `e1d1f4146b93287a9d40f6ea72ae17e3d3dbf0b3`。实验仓库与交付仓库的提交编号不同。既有发布标签 `hgat-ppo-v4.2` 创建于源码补交前。请从本仓库的 [main 分支](https://github.com/wx01780-rgb/repository-wxz/tree/main) 浏览源码。
