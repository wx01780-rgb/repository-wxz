# V4.1 飞机装配辅助计算调度

状态为 **通过待负责人确认**。仅环境与启发式验证。独立交付目录的唯一仿真入口为 `v41/run.py`。其中没有模型加载、反向传播或自动调参代码。旧版只用于备份与历史核对，切勿把 v40、environment 目录的脚本用作 V4.1 入口。Git 备份包含旧代码以供版本恢复，旧权重未经改动。手算和验收汇总分别在 validation/checks.csv 和 validation/summary/acceptance.csv。

## 运行

将下载包解压到较短的目录，进入含 v41、validation、backup 的 HGAT_V41 目录。Python 3.12.14 和 NumPy 2.3.5 可直接运行。仿真不依赖 Torch、GPU、Office 或网络。使用独立空输出目录，保留 Python 断言，不使用 -O。以下为 PowerShell 示例。

```powershell
python -m pip install -r v41/requirements.txt
python v41/run.py test local_hand
python v41/run.py quick local_quick
python v41/compare.py validation local_quick
python v41/run.py validate repeat --workers 7
```

test 做手算核验，quick 再做 S0 第 0 号窗口。compare 核对相同版本下的 72 项手算、输入哈希、所有动作、业务记录、时钟、传输和成本。计时器读数不要求相同。validate 在空目录依次做手算、600 组单例、120 组动态输入和统计。计算用时受工作进程数、文件系统和机器影响。需要重算汇总时可在独立的结果副本上执行 `python v41/run.py summarize repeat`，仅重建 summary，若已有 choices.csv 则复用轨迹核对表。

在同一版本参数与验证数据上重建报告可用 `python v41/report.py repeat report_copy`，在装有 Playwright 1.62.1 和本地 Edge 的 Node 环境还可用 `node v41/print.cjs report_copy` 离线导出 PDF。可通过 CHROME_PATH 指定浏览器。报告中的文字解释针对本次结果，改变参数版本后需重新撰写。

## 输入与时间

- 原始表及任务书在 v41/spec，二者的 SHA-256 记录在 settings.json。该文件是 v1.0 固定参数的转录，分支、排序、目标及验收规则也由版本化代码落实。变更参数须作为新方案实施。本轮未改工作簿，未从结果反推任何参数。
- 业务编号取 T1、T2、T3 的数字部分 1、2、3。来源为 0 至 4，流编号依次为到达、模板、分支、负载、输出、入口。随机种子按表格“执行说明”第 5 行组合，PCG64 生成。T1 周期初相，T2 与 T3 首个到达也取指数间隔。T2P 表示预测，T2S 表示解算。按来源端、业务类、到达序号和拓扑序采样。业务 ID 按规定排序后从零连续编号。
- 单例枚举基准场景、实例 1000 至 1029、来源 0 至 4 和四种模板，强制在 0 时刻释放。相同来源、编号下两个 T2 模板使用指定的同一组随机流，因而部分节点采样相关。600 个实例均独立清空，不能据此视为 600 个统计上完全独立的随机种子。
- 动态场景 0 至 3 各 30 个窗口，窗口编号 0 至 29。两种规则共享同一个已写盘的 instance.json.gz，运行前复核文件哈希。由于场景号进入种子，不对不同场景按编号作同样本推断。
- 物理量用 s、MB、J、W。任务就绪后分配才发起所有输入传输，出口回传不占用核。预约占用为派发至开工，包含传输与输入到齐后的排队。预约和计算不合并成计算利用率。通信统计逐边求和，并行边对响应仅计最迟到齐。截止为释放加固定相对时限，超期不丢弃。WAIT 只推进到下一个严格未来事件，所有同时事件先处理。满核、非法前驱、重复分配或无可达事件均有检查。超过 120 秒会报错。
- J 每业务按 0.4T/0.2 + 0.2E/1 + 0.4p·max(0,T−D)/D 计算。流逝时间按未完成业务数积分，越过时限后按 p/D 积分。能量在派发时预记，含已知的出口反馈。每条轨迹按 |累计奖励 + M·J| 对照容限。结果由 independent.py 直接读原始事件 CSV 复算，不调用环境成本函数。choice_audit.py 另外重建就绪集合、可选核、合法时刻和规则排序。

## 查证路径

|相对 validation 的位置|内容|
|---|---|
|run.json、checks.csv|运行提交、源文件摘要、环境、手算预期与实际|
|isolated/I_编号_来源_模板|单业务实例、生成明细和 D8、EFT 输出|
|dynamic/S场景_编号|动态输入、分布、EDF 和 EFT 输出|
|每个策略的 tasks.csv.gz|每次分配、输入到齐、开工、完成、核等待、计算和发送能量、分配决策纳秒|
|links.csv.gz、clock.csv.gz|传输、发送与接收时间、能耗和 WAIT 区间及增量奖。parent=-1 表示入口，node=-1 表示回传|
|jobs.csv.gz、detail.csv.gz、audit.json|逐业务计分、执行层级明细及独立验证|
|summary/acceptance.csv、outcome.json|逐项验收、门槛、证据路径和状态|
|summary/load.csv、sampling.csv、dynamic_generation.csv.gz|数量与负载、各阶段每窗口的采样统计和逐业务生成属性|
|summary/isolated.csv、isolated_by_source.csv|单例两法按模板及来源汇总|
|summary/metrics.csv|按场景、规则、类型的分位数、超期与能耗、成本、分层占比、利用率与预约比例|
|summary/*_scores.csv、*_jobs.csv.gz|逐实例及逐业务原始结果|
|choices.csv、summary/choices.csv|逐实例合法候选核对和按场景汇总的选择机会|
|summary/t1_paths.csv.gz、t1_composition.csv|S0 感知类实际路径的耗时分解|

压缩 CSV 解压后为 UTF-8 带列名文件。所有逐步日志的实例和规则由上级目录标识。统计表 T、P50、P95、maximum、queue_per_node、comm_per_job 均用秒。按场景同策略汇总全部业务。层级比例按任务数，分业务类型的利用率与预约比例是该类对系统合计的贡献。峰值与清空时间按整个窗口统计，分类型行沿用所在场景的全局值。决策耗时只计核心选择与任务排序，不含执行推进、日志写入或 WAIT。低负载及基准服务阈值仅为本次工程验收条件。

## Git 恢复

```powershell
git clone -c core.autocrlf=false backup/V41-after.bundle restored
git -C restored switch --detach v4.1-env-validation
python restored/v41/run.py quick restored_quick
python restored/v41/compare.py validation restored_quick
```

V40-before.bundle 和 V41-after.bundle 保存跟踪的全部历史。V40-workspace.zip 保留基线全部文件含 385 个未跟踪文件。v41 的新增完整原始数据在本交付包 validation，未将数百 MB 事件日志写入 Git。SHA256SUMS.txt 覆盖归档中除清单本身外的文件。Git 最终提交、变更列表和恢复验证在 backup。
