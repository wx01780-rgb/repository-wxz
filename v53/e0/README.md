# V5.3 E0 一致性测试

[审查报告](../../results/v5.3/e0/E0审查报告.md) · [执行说明](../../results/v5.3/e0/README.md) · [锁定协议](protocol.json)

在仓库根目录使用 [PowerShell 入口](../../results/v5.3/e0/复现命令.ps1) 指定两份原始 ZIP 和全新工作目录。测试使用 Python 3.12.14、NumPy 2.3.5，不使用 GPU、训练库或任何模型权重。仅处理协议内 12 个开发窗口。保持 Python 断言开启。

|文件|职责|
|---|---|
|[setup_e0.py](setup_e0.py)|校验输入，提取所需文件，用原版恢复脚本补齐参数，锁定快照选择|
|[common.py](common.py)|绑定冻结运行副本，检查摘要、窗口白名单和审计条件|
|[record.py](record.py)|关、开、再开记录器，比较动作、事件、业务结果、成本和伪随机状态|
|[ledger.py](ledger.py)|只用已到达 DAG、当前时刻和先前派发重建预约与就绪集合|
|[online.py](online.py)|H1 竞争区间、H2 虚拟排程、递推和局部物理量|
|[units.py](units.py)|23 组确定性夹具和拒收测试|
|[features.py](features.py)|构建 32 列矩阵，检查 AST、结果污染、逐节点拓扑和单位|
|[provenance.py](provenance.py)|保护活动业务访问，生成冻结函数行号范围|
|[labels.py](labels.py)|仅离线进行 H3 双路重放，保留每次开始和结束记录|
|[verify.py](verify.py)|重读全部归档、验证复合主键和窗口分区，生成统计|
|[compare.py](compare.py)|复跑对账。排除耗时、序列化实现相关摘要，保留轨迹与结果对比|

## 存储规范

- raw 下每窗的 journal.jsonl.gz 首行为硬件参数。随后每行对应动作前状态，event 从零起计入 WAIT，step 从零起仅计派发。new 仅列新到达的业务。ready 元组按业务、节点排序，core_bits 的第 q 位指示该核可派发。二者的笛卡尔积就是完整派发表，其他任务行全零。wait 单独表示允许 WAIT，policy 或 base 为空表示执行 WAIT。
- 先用 Ledger.read 重建当步，再用 Ledger.dispatch 写入本次预约。完成集合、前驱和已派发位置是可逆账本状态。12 个标注点在 snapshots 中展开，可独立检查。单个在线快照不含未来流，离线重放另需冻结输入和同一前缀。
- 每个 actions.zlib 文件有多个带长度的压缩块。按标签 offset 读取 4 字节小端无符号长度，再解压等长的 zlib 块。每个小端 uint32 按高 16 位业务、中 8 位节点、低 8 位核心解码，与 V5.1 codes 一致。WAIT 由事件推进恢复。attempts.jsonl 记录每个动作的开始和最终状态。
- features_online.npy 是无对象的二维 float64 张量。row_keys.csv 按零基行号给出 sid 与 aid。特征构建不打开标签文件。verify.py 只在证据复核阶段读取两侧，绝不拼接训练数据。
- verify.py 会写 split_checks.csv 和 metrics.json。复核归档前请复制到新的可写目录，完整复现脚本会自动使用隔离目录。
