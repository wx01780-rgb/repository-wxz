"""Offline SVG plots from the audited records. No paper figures are copied."""
from html import escape
from statistics import mean
from .audit import OUT,METHODS,PAPER,SCALE_ORDER

INK='#142f46'
TEAL='#007567'
AMBER='#ad4b22'
GREY='#4d6372'
LINE='#dae2e6'


def text(x,y,s,size=15,color=INK,anchor='start',bold=False):
    return (f'<text x="{x:.1f}" y="{y:.1f}" fill="{color}" font-size="{size}" '
            f'font-weight="{600 if bold else 400}" text-anchor="{anchor}">{escape(str(s))}</text>')


def line(x,y,u,v,color=LINE,width=1,dash='none'):
    return f'<line x1="{x}" y1="{y}" x2="{u}" y2="{v}" stroke="{color}" stroke-width="{width}" stroke-dasharray="{dash}"/>'


def dot(x,y,c,r=4):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{c}"/>'


def curve(xy,color,width):
    points=' '.join(f'{x:.2f},{y:.2f}' for x,y in xy)
    return f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round"/>'


def save_svg(name,size,title,content):
    dest=OUT/'figures'
    dest.mkdir(exist_ok=True,parents=True)
    svg=(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 {size}" width="960" height="{size}" '
         f'font-family="Segoe UI, Microsoft YaHei, sans-serif" role="img"><title>{escape(title)}</title>'
         f'<rect width="960" height="{size}" fill="white"/>'+''.join(content)+'</svg>')
    (dest/(name+'.svg')).write_text(svg,encoding='utf8')
    return svg


def learning(train,vals,selected):
    items=[text(20,30,'HGAT-PPO · 训练奖励与独立验证成本',22,INK,'start',True)]
    train=[r for r in train if r['run']=='HGAT-PPO_M5N5']
    vals=[r for r in vals if r['run']=='HGAT-PPO_M5N5']
    x=lambda v:83+820*v/2000
    for title,series,color,top in [
        ('每回合奖励',[(int(r['gradient_step']),float(r['reward'])) for r in train],TEAL,85),
        ('验证集平均成本',[(int(r['step']),float(r['validation_cost'])) for r in vals],AMBER,320)]:
        low=min(y for _,y in series)
        high=max(y for _,y in series)
        pad=max(.1,(high-low)*.08)
        low-=pad
        high+=pad
        y=lambda v:top+146*(high-v)/(high-low)
        items.append(text(20,top-17,title,16,color,'start',True))
        for i in range(4):
            v=low+(high-low)*i/3
            items.extend([line(83,y(v),903,y(v)),text(71,y(v)+5,f'{v:.1f}',14,GREY,'end')])
        for step in range(0,2001,400):
            items.append(text(x(step),top+167,step,14,GREY,'middle'))
        pts=[(x(step),y(v)) for step,v in series]
        if len(series)>30:
            smooth=[(x(k),y(mean(t[1] for t in series[max(0,j-19):j+1]))) for j,(k,v) in enumerate(series)]
            items.extend([curve(pts,'#b9d8d1',1.2),curve(smooth,color,2.6),
                          text(903,top-17,'浅色为原始值，深色为截至当前的 20 回合均值',14,GREY,'end')])
        else:
            items.extend([curve(pts,color,2.5),line(x(selected),top,x(selected),top+146,INK,1.4,'4 3'),
                          text(903,top-17,f'虚线标出验证选中的第 {selected} 次更新',14,GREY,'end')])
            for a,b in pts:
                items.append(dot(a,b,color))
    items.append(text(493,519,'梯度更新次数',15,GREY,'middle'))
    return save_svg('learning',539,'HGAT-PPO 训练奖励及验证成本',items)


def comparison(stats):
    items=[text(20,30,'默认规模 · 总成本与论文表 V 的比较',22,INK,'start',True),
           text(20,57,'每项 30 个实例，水平线为实例均值的 95% t 区间。成本越低越好。',15,GREY),
           dot(691,52,GREY),text(702,57,'原文',15,GREY),dot(777,52,TEAL),text(788,57,'本次复现',15,TEAL)]
    maximum=max(70,max(stats[m,'M5N5']['high95'] for m in METHODS))*1.07
    x=lambda v:168+655*v/maximum
    for i in range(6):
        a=x(maximum*i/5)
        items.extend([line(a,82,a,433),text(a,455,f'{maximum*i/5:.0f}',13,GREY,'middle')])
    for i,m in enumerate(METHODS):
        r=stats[m,'M5N5']
        y=99+39*i
        old=PAPER[m][0]
        items.extend([text(20,y+5,m,16,INK,'start',i==0),line(x(old),y,x(r['cost']),y,'#afbdc3',2),
                      dot(x(old),y,GREY,5),line(x(r['low95']),y,x(r['high95']),y,TEAL,2),
                      dot(x(r['cost']),y,TEAL,6),text(926,y+5,f"{r['cost']:.2f}",16,TEAL,'end',True)])
    return save_svg('comparison',471,'表 V 成本比较',items)


def scale_plot(stats):
    vals=[stats['HGAT-PPO',k]['cost'] for k in SCALE_ORDER]
    paper=PAPER['HGAT-PPO'][2]
    maximum=max(vals+paper)*1.18
    items=[text(20,30,'HGAT-PPO · 跨规模总成本',22,INK,'start',True),
           text(20,56,'横轴为车辆数 × 边缘服务器数。所有规模使用同一个默认规模检查点。',15,GREY),
           dot(717,51,GREY),text(728,56,'表 VII',14,GREY),dot(811,51,TEAL),text(822,56,'本次复现',14,TEAL)]
    y=lambda v:322-235*v/maximum
    for i in range(5):
        v=i*maximum/4
        items.extend([line(61,y(v),938,y(v)),text(51,y(v)+4,f'{v:.0f}',14,GREY,'end')])
    for j,(a,b) in enumerate(zip(paper,vals)):
        x=126+j*123
        for v,offset,col in [(a,-40,GREY),(b,3,TEAL)]:
            items.append(f'<rect x="{x+offset}" y="{y(v)}" width="37" height="{322-y(v)}" fill="{col}"/>')
            items.append(text(x+offset+18,y(v)-8,f'{v:.1f}',13,col,'middle',True))
        items.append(text(x,346,SCALE_ORDER[j][1:].replace('N',' × '),15,INK,'middle'))
    return save_svg('scale',363,'表 VII 跨规模总成本',items)


def sweeps(stats):
    items=[text(20,30,'子任务属性与拓扑变化 · HGAT-PPO 总成本',22,INK,'start',True)]
    for k,(label,keys,titles) in enumerate([
        ('程序与输出数据倍率',['M5N5','data2','data4','data8'],['1','2','4','8']),
        ('计算量倍率',['cpu0.5','M5N5','cpu2','cpu4'],['0.5','1','2','4']),
        ('拓扑条件',['M5N5','topo2','topo3','topo4'],['I','II','III','IV'])]):
        a=20+312*k
        vals=[stats['HGAT-PPO',key]['cost'] for key in keys]
        items.append(text(a,70,label,16,INK,'start',True))
        items.append(line(a,250,a+285,250))
        for i,value in enumerate(vals):
            x=a+37+i*70
            h=136*value/max(vals)
            items.extend([f'<rect x="{x-18}" y="{250-h}" width="36" height="{h}" fill="{TEAL}"/>',
                          text(x,242-h,f'{value:.1f}',14,INK,'middle'),text(x,272,titles[i],14,GREY,'middle')])
    items.append(text(20,308,'各面板从零起，纵轴上限不同。原文图 8–10 未逐柱标注精确数值，仅核对变化方向。',14,GREY))
    return save_svg('sweeps',324,'任务属性和拓扑实验',items)
