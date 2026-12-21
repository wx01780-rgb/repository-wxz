"""Build an offline results viewer from audited CSV files, no network needed."""
import json
import csv
from environment import ROOT


def read(name):
    with (ROOT/'results/summary'/f'{name}.csv').open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        for key,value in row.items():
            if key not in ('scenario','method','unit','kind','control','policy'):
                try:
                    row[key] = round(float(value),7)
                except ValueError:
                    pass
    return rows


def main():
    data = {name:read(name) for name in ('metrics','by_type','per_seed','paired','training','validation')}
    template = (ROOT/'experiments/template.html').read_text(encoding='utf8')
    dest = ROOT/'reports/results.html'
    dest.write_text(template.replace('/*PAYLOAD*/',json.dumps(data,separators=(',',':'),allow_nan=False)),encoding='utf8')
    print(dest.name,dest.stat().st_size)
    paired = [r for r in data['paired'] if r['scenario']=='E1-E6']
    e1 = {r['method']:r for r in data['metrics'] if r['scenario']=='E1'}
    audit = json.loads((ROOT/'results/summary/audit.json').read_text())
    lines = [
        f"主实验包括 {audit['models']} 次独立训练、{audit['train']:,} 个训练回合和 {audit['test']:,} 个测试回合。测试共 {audit['jobs']:,} 次业务执行、{audit['decisions']:,} 次策略决策，记录到 {audit['illegal']} 个非法动作。按原始逐业务结果重算训练和测试的总奖励，最大绝对误差为 {audit['max_reward_error']:.2e}。这些回合复用相同测试实例，不能视作同等数量的独立样本。",
        "",
        "下表的 E1 列是默认场景的五种子均值和样本标准差。配对差取候选成本减对照成本，先按种子在 E1–E6 等权平均，再跨种子计算。负差表示改善。区间为探索性双侧 95% t 区间，未作多重比较校正。",
        "",
        "|方法|E1 的 J ± 标准差|对照|平均配对差|差的 95% 区间|成本降低种子数|",
        "|---|---:|---|---:|---:|---:|",
        f"|B0 基础|{e1['B0']['J']:.4f} ± {e1['B0']['sd']:.4f}|—|—|—|—|"]
    labels = dict(B1="业务特征",B2="条件变换",B2att="条件注意力",B3="需求融合",
                  B4u="均匀采样",B4b="均衡采样",B4c="课程采样",B4h="困难采样")
    for r in paired:
        m = r['method']
        lines.append(f"|{m} {labels[m]}|{e1[m]['J']:.4f} ± {e1[m]['sd']:.4f}|{r['control']}|{r['delta']:+.4f}|[{r['lo']:+.4f}, {r['hi']:+.4f}]|{int(r['wins'])}/5|")
    if all(r['lo']<=0<=r['hi'] for r in paired):
        lines.extend(['','所有上述配对区间均跨过零。若只看 E1 均值，B2 比 B1 低，但在 E1–E6 等权比较中仅 2 个种子降低了成本。现有结果不足以区分稳定改进与个别种子的大幅改善。'])
    md = ROOT/'reports/00_实验报告.md'
    before,rest = md.read_text(encoding='utf8').split('<!-- comparisons -->')
    after = rest.split('<!-- end-comparisons -->')[1]
    md.write_text(before+'<!-- comparisons -->\n'+'\n'.join(lines)+'\n<!-- end-comparisons -->'+after,encoding='utf8')


if __name__=='__main__':
    main()
