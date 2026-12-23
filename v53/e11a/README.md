# E1.1-A 复核说明

[本轮结果](../../results/v5.3/e11a/README.md) · [锁定协议](protocol.json) · [字段字典](fields.md)

使用 Python 3.12.14、NumPy 2.3.5、PowerShell 7。完整复跑建议使用 Windows 11 和本次相同版本。必须启用 Python 断言。工作目录为本分支仓库根目录，保持 .gitattributes 规定的字节。只做核验时无需仿真、GPU 或训练框架。

## 无仿真复核

克隆后直接检查在线表格、分层、成本加总、配对覆盖和文件摘要。第二条命令额外核对已下载的十一份原始 ZIP，包括每一块 SHA-256。最后两条仅展开例证，使用 03 分卷。

~~~powershell
python v53/e11a/verify.py results/v5.3/e11a
python v53/e11a/verify.py results/v5.3/e11a ../parts
Expand-Archive -LiteralPath ../parts/HGAT-PPO_V5.3_E11A_records_03.zip -DestinationPath ../probe
python v53/e11a/expand.py ../probe/records S2_4018_03485_07 ../example
~~~

[校验表](../../results/v5.3/e11a/archive_index.csv)提供每个分卷的窗口清单、直链、字节数和 SHA-256。分卷解压到同一目录，互不重叠。不要把 ZIP 拼接。展开命令自动引用同窗 BASE。按需展开一个分支，避免同时展开所有 CSV 占用过多空间。

## 完整复现命令

此操作会按原预算重新执行本轮仿真，仅供另行复现实验。仓库中已有本轮成果，复核无需重新派发。下载 [V5.1](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_full.zip) 和 [V4.2](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip)。另取原交接包中的科研纠偏手册 V3.1 与正式数学模型 M0.2 两份 Markdown 原件，按下例放置或传实际路径。两份交接文本按原摘要校验，未随公开包再分发。缺失或版本不符将中止，不能绕过。

~~~powershell
pwsh -File v53/e11a/run.ps1 -V51 ../HGAT-PPO_V5.1_full.zip -Review42 ../HGAT-PPO_V4.2_review.zip -Manual ../manual.md -M02 ../M0.2.md -Work ../audit-e11a
~~~

可用 -Python 指定解释器。使用不存在的独立工作目录，至少预留 12 GiB。先由 [prepare.py](prepare.py) 隔离恢复原表格和任务书、断言输入和历史摘要，并与本次锁定清单按字节比对。随后 [replay.py](replay.py) 分先导、余下两段运行，同一目录禁止重复启动已标记轨迹。每段保留日志，失败立即停止。[archive.py](archive.py) 只在排空后取数。[mechanism.py](mechanism.py) 独立复算物理量和成本，[summarize.py](summarize.py) 计算窗口及区间，[observe.py](observe.py) 校验 E1 输入，[evidence.py](evidence.py) 提取案例，[pack_records.py](pack_records.py) 按窗口归档，[verify.py](verify.py) 核对结果。实际时间、资源、文件时间、原始 ZIP 封装摘要可能变化，核对科学表及块内容。脚本不发布、不训练、不进入下一阶段。

报告图形使用 python v53/e11a/figures.py 加结果目录生成。报告制版使用 Node、marked、playwright、Edge，执行 node v53/e11a/print.cjs 加结果目录和临时 HTML 路径。制版仅在独立副本运行。[运行入口](run.ps1) 不改写已发布目录。
