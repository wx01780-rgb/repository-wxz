"""Generate standalone, scalable charts and embed them in the offline HTML report."""
from pathlib import Path
import csv,math,os
from html import escape
root=Path(os.environ.get('STUDY43','HGAT_V43'))
out=root/'figures'
colors=['#21668f','#b9652d','#417997','#078070']
def rows(name):
    with (root/(name+'.csv')).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def get(data,**filters):
    return [v for v in data if all(v[k]==str(x) for k,x in filters.items())]
def one(data,**filters):
    r=get(data,**filters);assert len(r)==1,(filters,len(r));return r[0]
def text(x,y,t,anchor='start',fill='#314d60',bold=False):
    weight='bold' if bold else 'normal'
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" style="fill:{fill};font-weight:{weight}">{escape(str(t))}</text>'
def line(x,y,u,v,c='#d4dfe1',w=1,dash='none'):
    return f'<line x1="{x:.2f}" y1="{y:.2f}" x2="{u:.2f}" y2="{v:.2f}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash}"/>'
def rect(x,y,w,h,c):
    return f'<rect x="{x:.2f}" y="{y:.2f}" width="{max(0.,w):.2f}" height="{h}" fill="{c}"/>'
def circle(x,y,c,r=3):
    return f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r}" fill="{c}" stroke="white" stroke-width="0.8"/>'
def save(name,H,items,title):
    out.mkdir(exist_ok=True)
    s=f'<svg xmlns="http://www.w3.org/2000/svg" width="676" height="{H}" viewBox="0 0 676 {H}" style="font-family:Microsoft YaHei, sans-serif;font-size:12px" role="img"><title>{escape(title)}</title>'+''.join(items)+'</svg>'
    (out/(name+'.svg')).write_text(s,encoding='utf8')
    return s
def legend(p,x,y,labels,cols,step):
    for i,(label,col) in enumerate(zip(labels,cols)):
        p.extend([rect(x+step*i,y-10,12,10,col),text(x+step*i+17,y,label)])
def trend(monitor,k='J'):
    name='validation' if k=='J' else 'behavior'
    title='验证集平均成本 J' if k=='J' else '固定任务的选忙比例'
    p=[text(2,15,title,bold=True)]
    legend(p,440,15,['原特征','新特征'],colors,109)
    top=32;H=148 if k=='J' else 104
    x=lambda n:47+float(n)*12.55
    ymax=math.ceil(max(float(r[k]) for r in monitor)*2)/2 if k=='J' else 1.
    y=lambda v:top+H*(1-float(v)/ymax)
    n=int(ymax*2) if k=='J' else 4
    for i in range(n+1):
        val=ymax*i/n
        p.extend([text(37,y(val)+4,format(val,'.1f' if k=='J' else '.0%'),'end'),line(47,y(val),650,y(val))])
    for i in range(0,49,4):p.append(text(x(i),y(0)+17,str(i),'middle',bold=i in [12,48]))
    for i in [12,48]:p.append(line(x(i),top,x(i),y(0),'#708392',1,'4 3'))
    for f,c in zip(['old','relative'],colors):
        xy=[(x(r['episode']),y(r[k])) for r in get(monitor,feature=f)]
        p.extend(line(*a,*b,c,2.2) for a,b in zip(xy,xy[1:]))
        p.extend(circle(a,b,c,4 if i in [3,12] else 3) for i,(a,b) in enumerate(xy))
    return save(name,top+H+25,p,title+'随已训练窗口数的变化')
def paired_cost(effect):
    p=[text(0,16,'S0　成本降低量与 95% 配对区间',bold=True)]
    entries=[('A-B','短预算下换特征'),('C-D','长预算下换特征'),('A-C','原特征延长训练'),('B-D','新特征延长训练'),('interaction','交互作用')]
    data=[one(effect,case=0,kind=0,metric='J',contrast=k) for k,t in entries]
    lo=min(0.,min(float(r['lo']) for r in data));hi=max(0.,max(float(r['hi']) for r in data))
    x=lambda v:134+(float(v)-lo)/(hi-lo)*320
    p.append(line(x(0),25,x(0),140,'#3f5969',1,'4 2'))
    p.append(text(x(0),153,'0','middle'))
    p.append(text(672,16,'均值　 [下限, 上限]','end'))
    for i,((k,label),r) in enumerate(zip(entries,data)):
        y=38+i*23;m=float(r['mean']);l=float(r['lo']);h=float(r['hi'])
        c='#08796d' if l>0 else '#ae532f' if h<0 else '#708590'
        p.extend([text(1,y+4,label),line(x(l),y,x(h),y,c,2),line(x(l),y-4,x(l),y+4,c),
                  line(x(h),y-4,x(h),y+4,c),circle(x(m),y,c,4),text(671,y+4,f'{m:+.3f} 　 [{l:+.3f}, {h:+.3f}]','end')])
    return save('paired_S0',158,p,'S0 特征和训练预算的配对收益')
def paths(data):
    cols=['#b25b32','#92b7d1','#1b608a','#138379','#e4b572']
    items=['dispatch','transfer','queue','compute','feedback']
    p=[]
    legend(p,3,14,['派发前等待','输入传输','核排队','计算','回传'],cols,132)
    for i,case in enumerate([0,2,3]):
        base=4+i*224
        sel=get(data,case=case,kind=0)
        peak=max(float(r['T']) for r in sel)
        p.append(text(base,40,'S'+str(case)+'　响应时间（ms）',bold=True))
        for k,r in enumerate(sel):
            y=53+24*k;x=base+19
            p.append(text(base,y+11,r['arm'],bold=True))
            for c,f in zip(cols,items):
                w=float(r[f])/peak*134;p.append(rect(x,y,w,14,c));x+=w
            p.append(text(base+209,y+11,f"{float(r['T'])*1000:,.0f}",'end'))
    return save('response_paths',151,p,'按实际依赖路径分解响应时间，各栏独立刻度')
def paired_rank(pairs):
    p=[];legend(p,6,15,['偏向更早核','近似并列','偏向更晚核'],['#0a8072','#ced8df','#b96234'],147)
    for i,(g,label) in enumerate([('mixed','同设备忙闲配对'),('double','同设备双忙配对'),('cross','跨设备配对')]):
        base=5+i*223;p.append(text(base,42,label,bold=True))
        for k,r in enumerate(get(pairs,group=g)):
            y=54+k*23;x=base+18;p.append(text(base,y+11,r['arm'],bold=True))
            for c,f in zip(['#0a8072','#ced8df','#b96234'],['prefer_second','ties','prefer_first']):
                w=float(r[f])*134;p.append(rect(x,y,w,14,c));x+=w
            p.append(text(base+206,y+11,format(float(r['prefer_first']),'.1%'),'end'))
    return save('rank',147,p,'按状态等权的评分偏好，数字为偏晚核的比例')
