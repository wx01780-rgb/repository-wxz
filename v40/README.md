# HGAT-PPO V4.0 飞机装配云边端计算调度

## 阅读顺序

先看“报告”中的七页 PDF 或离线 HTML。HTML 的两个交互附录分别切换场景和查询 S0 首个测试实例的逐步轨迹。然后阅读 01_场景定义与预案.md 和 02_现场标定与下一轮试验.md。采集模板目录只含空表头，未包含现场记录。

- 基础版本为 V3.1 E2，源提交 `88c912c`，历史参数文件 `v31/runs/E2/update_2000.pt`。保留双图编码、联合动作、独立等待量和 PPO。所有新研究文件位于 v40 下。
- S0 业务适配 ADAPT 的平均成本 1.4289，保留等待量比 NO_WAIT 低 7.99%。与普通微调及直接迁移相比未观察到显著优势。从头训练 COLD 为 1.2071，EDF 和 EFT 均为 0.6121。
- 补充诊断使用全新 24 组输入。保留模型任务选择并让最早完成规则选核，平均成本降低 53.68%，平均能耗升高 15.93%。此项未作为主检验，也未调整原模型。下一步优先标定 T1 与 T3，单独检验预计完成时间特征。
- 工作面向计算调度，覆盖在线到达、任务依赖、核队列、传输和结果回传。只使用合成参数与单个训练种子。该版本不提供现场控制、物理装配排程或原论文指标优化。

## 离线复查

从压缩包的“项目”目录执行。建议 Python 3.12。参考环境为 Python 3.12.14、NumPy 2.3.5、SciPy 1.16.3、PyTorch 2.8.0 CPU、单线程推理。未内置 Python 与第三方库，可在本地已有的环境运行，或按 v40/requirements.txt 安装依赖。无需外部数据下载。请保留断言，勿使用 python -O。

```powershell
python v40/demo.py
python v40/demo.py --case S4 --index 630005 --method COLD --trace example.csv
python v40/check_archive.py
```

demo 默认重建 S0 第 630000 号实例，对七个策略逐动作匹配已存结果。导出 CSV 时使用新文件名。check_archive 校验九个运行目录中的记录摘要和 E2 参数，重新逐步复算主测试及补充诊断。硬件和浮点库差异可能影响接近并列的决策。

## 恢复 Git 和完整重跑

从解压后的根目录执行下列命令，各目标目录须为全新路径。用 Git 备份即可恢复研究所用的全部跟踪文件和版本。包中不含原始项目文档、第三方依赖缓存或未跟踪的其他历史数据。

```powershell
git clone -c core.autocrlf=false backup/after.bundle restored
git -C restored status --short --branch
git -C restored log -1 --oneline
python 项目/v40/reproduce.py backup/after.bundle new_run --execute
```

reproduce.py 只操作新克隆的 local-repeat 分支。从环境代码提交 b647127 取无输出状态，再检出发布标签的脚本，依次执行验收、训练、冻结、主测试、统计、拆分诊断和 HTML 报告。各步执行后写入本地提交。去掉 --execute 只准备新克隆。训练与测试各使用 4 个工作进程。结果含运行时间和新提交号，字节哈希会改变。PDF 可选，使用安装 Playwright 的 Node 环境运行 node v40/render.cjs，默认调用 Windows Edge，也可提供 CHROME_PATH。报告正文包含原实验解读，改变实验方案后应重新写作。

## 结果索引

|相对 v40 的位置|用途|
|---|---|
|protocol.json、industry.py、agent.py|方案、仿真和模型，权重校验值在方案内|
|verify.py、audit.py、runs/checks|手算、因果掩码、独立回放与训练接口核验|
|runs/ADAPT、PLAIN、NO_WAIT、COLD|每组 5 份检查点、训练与验证曲线及逐回合日志，各目录均位于 runs 下|
|runs/lock/models.csv|入选回合、权重 SHA-256 和训练提交|
|runs/test/inputs.csv、scores.csv、jobs.csv、traces.jsonl|场景编号与输入摘要、逐实例与逐业务指标、动作序列|
|runs/test/S0_first_input.json、S0_first_trace.csv|第 630000 号实例及完整任务、核心、回传明细|
|runs/stats/metrics.csv、by_type.csv|总体与分类型指标。P95 按同场景同方法的业务合并计算|
|runs/stats/paired.csv、differences.csv|预设比较与逐对差。非 S0 不做主检验|
|runs/stats/lower_bounds.csv|事后可行性分析。仅对超过时限的乐观下界作必超时判断|
|runs/split/summary.csv、episodes.csv、traces.jsonl、rule_check.csv|补充实验与 EDF/EFT 逐步一致性核验|

**口径细节**　traces.jsonl 每个动作按顺序保存任务序号、核序号、派发、开工、结束、输入到齐后的额外等待、计算能耗与发送能耗。序号从零起，单位为秒及焦耳。E 为业务总能耗，J 为无量纲综合成本，U 为相对超期量，pU 是加权超期量。分层占比和等待比例按任务统计，util 是 34 核在整个观测窗口内的计算利用率均值。input_sha 汇总 DAG、资源、源端、输入回传量及网络参数，容量单列，因此 S0 与 S6 的输入摘要相同。场景编号与容量须一起使用。

**补充诊断**　AA、AH、HA、HH 第一个字母用于选择任务，A 是 ADAPT 联合得分最高动作中的任务，H 是 EDF 选定的任务。第二个字母用于该任务的核心选择，A 最大化模型对数概率，H 最小化预计完成时刻。初次核对用原始分数导致同速核心在浮点近似并列时编号不一致，验收停止。修正为与原策略一致的 log_softmax 选择后再运行全部补充样本，两端对照全部逐步一致。主实验没有使用该拆分脚本。
