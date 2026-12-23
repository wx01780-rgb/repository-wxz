# V5.3 E0 交付与证据索引

**E0通过，等待独立科研审查。** 已完成 12 个开发窗口的特征与全轨迹标签一致性检查。未启动 E1、独立验证、算法修改或训练。

[完整 Markdown 报告](E0审查报告.md) · [PDF](E0审查报告.pdf) · [测试源码](../../../v53/e0/README.md) · [发布页](https://github.com/wx01780-rgb/repository-wxz/releases/tag/hgat-ppo-v5.3-e0)

|版本记录|位置|
|---|---|
|独立交付分支|[v5.3-e0-audit](https://github.com/wx01780-rgb/repository-wxz/tree/v5.3-e0-audit)|
|冻结基线|[b218f5dbcb1bcafbe0d22ab92e21604ad85f68e1](https://github.com/wx01780-rgb/repository-wxz/commit/b218f5dbcb1bcafbe0d22ab92e21604ad85f68e1)|
|方案与输入锁定|[f0c47affe01ee09b729d106d39e5721a4981cdfc](https://github.com/wx01780-rgb/repository-wxz/commit/f0c47affe01ee09b729d106d39e5721a4981cdfc)|
|实验源码、数据与日志|[0b5a5e2ba3c023819f2088f0370ed3283a20f0ca](https://github.com/wx01780-rgb/repository-wxz/commit/0b5a5e2ba3c023819f2088f0370ed3283a20f0ca)|
|报告与交付提交|[5d38a3fc81ae82f95b814f7ee12b3d91c3b8932f](https://github.com/wx01780-rgb/repository-wxz/commit/5d38a3fc81ae82f95b814f7ee12b3d91c3b8932f)，与标签和包内 VERSION.txt 一致|

本版从 GitHub 交付仓库的冻结提交建立独立工作树，未使用本地实验源码库的默认远端。按交接书的冻结要求，入口限定在本版本目录，原根目录与 main 保持原状。所有相对路径均以当前交付树为准。

## 证据导航

|内容|可直接核对的文件|
|---|---|
|输入与配置|[输入 SHA-256](原始输入文件SHA256.txt) · [目录](archive_index.json) · [运行副本](runtime_hashes.csv) · [环境与容差](运行配置与环境清单.txt) · [恢复日志](setup.log)|
|方案|[协议](../../../v53/e0/protocol.json) · [锁定摘要](lock.json) · [标注点](plan.csv) · [冻结源码位置](source_map.csv)|
|E0-2|[快照一致性测试明细](快照一致性测试明细.csv) · [12 份展开快照](snapshots/) · [原始增量日志与动作档案](raw/)|
|E0-3|[H1 测试](H1特征单元测试报告.md) · [竞争资格、区间与权重](h1_pairs.csv) · [单测期望与实际](units.csv)|
|E0-4|[H2 测试](H2特征单元测试报告.md) · [逐节点递推](h2_nodes.csv)|
|E0-5|[H3 报告](H3收益标签一致性报告.md) · [离线标签及历史换算](labels_offline.csv) · [分区核对](split_checks.csv)|
|E0-6|[可观测性清单](字段可观测性与时间可得性清单.csv) · [泄漏审计](未来信息泄漏审计.csv) · [函数依赖](dependencies.csv) · [受限访问](guard.csv) · [扰动](poison.csv)|
|在线特征|[CSV](features_online.csv) · [NPY](features_online.npy) · [列顺序](schema.json) · [单独行键](row_keys.csv)|
|E0-7|[指标](metrics.json) · [复核日志](logs/verify.log) · [全新目录复跑](logs/repro.log) · [全部日志](logs/) · [交付文件清单](evidence_sha256.csv)|

## Windows 复跑

从仓库分支或完整 ZIP 解压根目录执行。使用 PowerShell 7、Python 3.12.14 和 NumPy 2.3.5，保持断言开启。需提供原交接包中的 V5.1 完整包和 V4.2 复核包。也可从 [V5.1](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_full.zip) 和 [V4.2](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip) 下载对应版本。按下面的文件名放在 inputs 下，两份 ZIP 的 SHA-256 必须与锁定协议一致。

~~~powershell
& "./results/v5.3/e0/复现命令.ps1" -V51 "./inputs/HGAT-PPO_V5.1_full.zip" -V42 "./inputs/HGAT-PPO_V4.2_review.zip" -Work "./e0-rerun" -Python "python"
~~~

[脚本](复现命令.ps1) 要求目标目录尚不存在。它校验档案、恢复参数、运行记录器与单测、导出特征、核对来源、双路重放、重读归档，最后与已发布结果逐项比较。运行耗时、进程完成顺序以及平台相关的序列化摘要可能不同。全部阶段通过应看到 PASS archived vs rerun。生成物在 e0-rerun/results，原目录只读。PDF 由 [离线打印脚本](../../../v53/e0/print.cjs) 从 Markdown 排版，测试无需 Node 或浏览器。

## 下载与校验

[完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e0/HGAT-PPO_V5.3_E0_full.zip) 收录 E0 代码、测试数据、运行日志与全部证据。[轻量复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e0/HGAT-PPO_V5.3_E0_review.zip) 省略 raw 目录，保留展开快照和核心数据。[Git 增量备份](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e0/HGAT-PPO_V5.3_E0_git.zip) 需已有 V5.1 基线，未收录未审查的其他分支。原始交接材料和参数文档未重新公开。

下载后以 Get-FileHash -Algorithm SHA256 核对[校验表](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.3-e0/HGAT-PPO_V5.3_E0_SHA256.txt)。包内 SHA256SUMS.txt 记录本包成员。evidence_sha256.csv 列出该提交中 E0 两个目录的成员，排除清单自身。


### 发布后完整性核对

已从公开下载地址回读 4 个附件，字节与本地完全一致。交付提交的 126 个文件已从 GitHub 源码归档逐一比对。本次索引补充只涉及 README 和对应清单。原包在版本记录表中使用标签名作为提交链接，GitHub 返回 404，请使用上表的完整提交号或包内 VERSION.txt。归档、标签、实验数据与代码保持不变。

|附件|字节|SHA-256|
|---|---:|---|
|HGAT-PPO_V5.3_E0_full.zip|18620117|fafd0502d7dd5960e36f586e38e9bc93c4204e20837b881c915a72dde2ced9f8|
|HGAT-PPO_V5.3_E0_git.zip|18596871|c7693751030183738ed622ff01a5dd3c083344eb8c1523bf01fa3b76f32d4302|
|HGAT-PPO_V5.3_E0_review.zip|765541|7951299a7b4960f14c5338a7269038eabde5ed62734bd4761941dedbe17db795|
|HGAT-PPO_V5.3_E0_SHA256.txt|277|047504393b7287defa1c2bd79969374591efd1731393c0aadb4f7824bfaa4422|
