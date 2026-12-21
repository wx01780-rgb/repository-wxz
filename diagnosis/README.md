# HGAT-PPO 复现专项诊断

直接阅读 报告/HGAT-PPO复现专项诊断报告.pdf 或离线 HTML。01_静态审查与诊断方案.md 给出数学差异、代码行号和预设比较。原论文以用户所给 PDF 的哈希及 DOI 定位，未在此重复分发。

## 复查证据

所有脚本以 Git 检出的同级 HGAT-PPO_Reproduction_V3.0 目录为数据源。按交付根目录的恢复说明还原后，使用 Python 3.12、NumPy 2.3.5、PyTorch 2.8.0 CPU、SciPy 1.16.3。直接读结果无需上述库。以下命令从已恢复的诊断后工作树根目录运行。

```powershell
$env:PYTHONHASHSEED='42'
$env:PYTHONDONTWRITEBYTECODE='1'
python diagnosis/history.py
python diagnosis/policy.py
python diagnosis/mechanism.py
python diagnosis/bounds.py
```

原始目录和既有证据不会覆盖。每次复查产生同名带时间戳的新 evidence 子目录，run.json 标明本次 Git HEAD。要核查当初的具体提交，查看归档各 run.json 的 diagnosis_commit 以及 training_commit。CSV 行也带两个提交 ID 与固定种子。附属 JSON 的提交 ID 在同目录 run.json 中，由 outputs 的 SHA256 逐项关联。单独下载脚本不含原数据。

|目录|文件与解释|
|---|---|
|history|blocks 为 50 回合分段，validation 为 11 个检查点，paths 为逐例时延分解，means 为 9 种方法均值，pairs 为配对 t 区间。same_device_avoidable_on_path 是冻结状态差的沿链累积，不能解释为真正节省的时间。|
|policy|decisions 为逐决策概率，mass 按所有动作汇总，task_mass 对选定任务条件化。tier 的 0、1、2 分别为本地、边缘和云。score_probes 为 Actor 输入单项替换，score_means 记录均值。替换时重新组批，近零分差可能因浮点运算不同，精确并列以 mechanism 为准。validation_controls 与 control_actions 为验证回放，order_shifts 只比较三种优先序回放。|
|mechanism|tie_trace 为原批次前向计算的同机二核比较，时间单位为秒，pair_ready 为缩放后的 −0.1。编号从 0 开始。gradients 用原动作、旧权重验证每个指定回合第一次反向传播，拦截优化器写入，不更新参数。|
|bounds|lp 为 30 例的原始/对偶可行性、成本和误差。miniatures 保存小图边、穷举规模、最优证据。连续份额放松采用本地 V3 版 LPGO，非论文原始求解代码。|

## 诊断范围与保留事项

四组脚本均一次通过。历史 21 份运行清单均记录 complete。原始验收记录、训练日志和先前环境问题说明随 455 文件原包保留。另有交付排版过程记录，见交付根目录 Git 恢复验证报告。未调用原始训练入口，未新增训练或改变测试选模。脚本的策略采样调用 episode 的采样模式，仅取轨迹，未调用更新。mechanism 的反向传播在 step 写入前停止。

报告为静态文档。render.cjs 仅在需要重印时使用，依赖 Playwright 与本地 Edge 或 CHROME_PATH，要求可用的中文字体。verify_delivery.py 从完整交付根目录验证并恢复两个时间点，依赖 Git 与 Python 标准库。
