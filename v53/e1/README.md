# V5.3 E1 全局收益辨识实验代码

[协议与口径](../../results/v5.3/e1/E1实验协议.md) · [科学报告](../../results/v5.3/e1/E1实验报告.md) · [环境版本](requirements.txt) · [执行脚本](../../results/v5.3/e1/复现命令.ps1)

## Windows 全量复现

在本分支或完整包的根目录使用 PowerShell 7。采用 CPython 3.12.14 和 [requirements.txt](requirements.txt) 中的精确依赖。运行前保留断言。两个原始包按示例命名放置，按 [锁定输入](../../results/v5.3/e1/data/source.json) 核验。

~~~powershell
python -m venv .venv-e1
& ./.venv-e1/Scripts/python.exe -m pip install -r v53/e1/requirements.txt
& "./results/v5.3/e1/复现命令.ps1" -V51 "./inputs/HGAT-PPO_V5.1_full.zip" -V42 "./inputs/HGAT-PPO_V4.2_review.zip" -Work "./rerun-e1" -Python "./.venv-e1/Scripts/python.exe"
~~~

- [V5.1 原始完整包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v5.1/HGAT-PPO_V5.1_full.zip) · [V4.2 原始复核包](https://github.com/wx01780-rgb/repository-wxz/releases/download/hgat-ppo-v4.2/HGAT-PPO_V4.2_review.zip)
- 目标目录必须是新目录，历史输入只读。脚本从原始归档恢复运行副本，不触碰封存窗口。所需 E0 代码和核验材料在本分支及完整 ZIP 中。依赖外部两份历史原包的做法避免再分发原始参数文档。
- 复跑依次创建 runtime、results、weights 及分阶段日志。锁定清单含二进制压缩摘要，建议使用相同 Windows、Python 和 NumPy 版本。若锁定失败，应检查版本和输入，不得关闭断言。计时随硬件与进程调度变化，比较时也忽略容器封装哈希，不忽略权重重载误差、预测、排序、选择或区间。
- 阶段脚本会写入输出目录，完整入口自动隔离。若只核验公开结果，可将 results/v5.3/e1 整个复制到全新临时目录，然后运行下方命令。不会重训。

~~~powershell
Copy-Item -LiteralPath ./results/v5.3/e1 -Destination ./check-e1 -Recurse
& ./.venv-e1/Scripts/python.exe v53/e1/verify.py ./check-e1 ./check-e1/weights
& ./.venv-e1/Scripts/python.exe v53/e1/review.py ./check-e1
~~~

## 阶段与证据

|代码|职责|
|---|---|
|[protocol.json](protocol.json) · [core.py](core.py)|锁定特征、预算、窗口划分、数据清单及评分阈值|
|[prepare.py](prepare.py)|核验 E0 交付、输入包与冻结目录，调用原版 restore_specs|
|[dataset.py](dataset.py)|逐步重建、核对候选、估计抽样概率、转标签、验证 E0 在线量并写入审计文件|
|[fit.py](fit.py)|6 个折各自的内训练和验证、回退阈值、外层重拟合、计时、权重导出|
|[analysis.py](analysis.py)|统一排名与决策、配对 Bootstrap、分负载比较、预设科学判定|
|[verify.py](verify.py)|独立解读 72 份纯数值参数，核对所有正式状态和折外选择，输出完整性记录|
|[review.py](review.py)|生成字段来源表、选择审计、门控行为统计和极值案例|
|[figures.py](figures.py)|从 CSV 直接绘制两个 SVG 区间图|
|[compare.py](compare.py)|对照首轮与复跑数据和科研指标|
|[print.cjs](print.cjs) · [report.css](report.css)|可选，使用 Node.js、marked、Playwright 和本地 Edge 将 Markdown 离线排版为同内容 PDF|

浏览器排版不影响实验复现。需要重新排版时在具有上述 Node 依赖的目录运行下列命令，第二个路径的父目录需已存在。

~~~powershell
node v53/e1/print.cjs check-e1 e1-print.html
~~~

## 数据关联规则

1. 窗口 uid、状态 sid 和历史分支 bid 分层关联。aid 按业务、节点、核心编号组合。每窗 snapshots 压缩 JSONL 有 10 行，含已知活动图、时钟、预约和合法动作。完整事件堆和未到达业务不进入在线特征。
2. pool.csv 中无 bid 代表该资格动作未评估。fixed_inclusion 为原种子的 0/1 选择，p_conditional 为固定状态下设计随机化的条件概率估计。event_pi 是状态入样概率，两者分别解释。
3. features.csv 和 labels.csv 一一对应，包含审查专用的 12 窗。fit.py 按窗口白名单剔除后仅保留正式样本。折外表以模型、组、bid 定位，收益等于预测或实际成本差取负。G0 为单独参考。
4. 数值权重使用 NPZ，内部只含浮点或整数数组。读取时保持 allow_pickle=False。训练日志记录外层权重文件名、SHA-256、验证指标、警告和推理计时。
