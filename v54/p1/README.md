# V5.4-P1 复现与复核

[报告](../../results/v5.4/p1/V5.4-P1实验报告.md) · [数据](../../results/v5.4/p1/README.md) · [源代码差异](../../results/v5.4/p1/source_diff.md) · [运行前锁定协议](protocol.json)

本轮只筛选整窗规则。建议先用只读核验入口。命令从本分支仓库根目录或解压后的 HGAT_V54_P1 目录运行。环境为 Windows 11、PowerShell 7、Python 3.12.14、NumPy 2.3.5。请保留 Python 断言和原文件字节。需要时将 -Python 指向对应解释器。

## 只读复核

第一条只检查在线表、预锁代码和摘要。第二条加查下载目录中的全部四个原始分卷。第三条只需 S3 分卷，目标 CSV 必须尚不存在。

~~~powershell
pwsh -File v54/p1/run.ps1
pwsh -File v54/p1/run.ps1 -Parts ../parts
python v54/p1/traces.py expand results/v5.4/p1 ../parts S3_4004 G2_025 ../S3_4004_G2_025.csv
~~~

没有 PowerShell 时可直接运行 python v54/p1/verify.py results/v5.4/p1，可选的第二参数为分卷目录。程序从逐业务表复算各成本项，重建所有负载和业务类型的点估计，按重采样计数矩阵核对 256 个成本与超期率区间以及七个候选的门槛。加入分卷后还会重建事件、奖励、计时分位数和原引擎摘要。不会调用仿真器。

## 完整复现入口

精确检出 [交付分支](https://github.com/wx01780-rgb/repository-wxz/tree/v5.4-p1-risk-scheduling) 以获得全部历史依赖。下载 [V5.1 完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_full.zip) 与 [V4.2 复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip)。准备空闲空间至少 3 GiB。指定一个尚不存在的独立工作目录。若仅检查材料、清单与合成小例，把 -Reproduce 改为 -PrepareOnly。

~~~powershell
pwsh -File v54/p1/run.ps1 -Reproduce -Work ../reproduction -V51 ../HGAT-PPO_V5.1_full.zip -V42 ../HGAT-PPO_V4.2_review.zip
~~~

完整命令会在新目录按原预算生成复现实验，不会覆盖交付文件。先导 32 条仅运行一次，检查通过后再执行 160 条。每个配置和窗口各自有启动标记，已存在的工作目录会被拒绝。任何错误应先查对应日志及 failure_log.csv，禁止填零或按结果换窗。复核逐业务结果、汇总、区间和筛选表。决策纳秒、耗时、含计时的轨迹摘要与压缩包摘要允许随机器和运行时间变化。

## 代码与数据流

1. [prepare.py](prepare.py) 在隔离目录通过 V5.1 内部清单、旧版交付摘要及原 v43/restore_specs.py 校验输入。核对 24 个业务集中的 DAG 均按节点 ID 拓扑排列且末节点唯一。[common.py](common.py) 统一路径、摘要、条件与数值容差。
2. [policy.py](policy.py) 实现在线 DS、EFT 和 CA，基准直接委托原始 EDF。[tests.py](tests.py) 使用合成图与受限状态检查可观测性、平局、符号和时间计算。
3. [execute.py](execute.py) 在不可重复的目录中逐轨迹执行，合法性、排空、历史一致性、奖励和物理核算均须通过。对基准路径逐派发额外比较 λ 为零时的选择，无额外完整轨迹。
4. [analysis.py](analysis.py) 汇总业务、窗口、负载、配对区间、组合差和筛选结果。[traces.py](traces.py) 打包及展开轨迹。[verify.py](verify.py) 独立只读复核。
5. [figures.py](figures.py) 和 [report.py](report.py) 服务于本次锁定结果的图文制版。后者的结论文字仅针对本轮实测值。制版请在交付目录的独立副本中进行。运行 python v54/p1/report.py results/v5.4/p1，再用 node v54/p1/print.cjs results/v5.4/p1 ../print.html 离线输出 PDF。需要 marked、playwright 和 Edge，其他 Chromium 路径可通过 CHROME_PATH 指定。
