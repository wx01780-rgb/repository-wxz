"""Standalone, offline SVG figures with numeric labels."""
from pathlib import Path
from statistics51 import read,LOAD
import sys,math
d=Path(sys.argv[1]);out=d/'figures';out.mkdir(exist_ok=True)
def query(rows,**params):
    hits=[r for r in rows if all(r[k]==str(v) for k,v in params.items())]
    assert len(hits)==1,params
    return hits[0]
N='#133b55';G='#087569';L='#8eabbc';O='#ba5224';B='#f3f7f9'
def rect(x,y,w,h,c):
    assert w>=0
    parts.append(f'<rect x="{x:.2f}" y="{y:.2f}" width="{w:.2f}" height="{h:.2f}" rx="2" fill="{c}"/>')
def label(x,y,t,anchor='start',c=N,size=13):
    parts.append(f'<text x="{x:.2f}" y="{y:.2f}" fill="{c}" text-anchor="{anchor}" font-size="{size}">{t}</text>')
def line(x,y,x2,y2,c,w=1):
    parts.append(f'<line x1="{x}" x2="{x2}" y1="{y}" y2="{y2}" stroke="{c}" stroke-width="{w}"/>')
def start(h):
    global parts
    parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="680" height="{h}" viewBox="0 0 680 {h}"><g font-family="Microsoft YaHei, Noto Sans CJK SC, Arial, sans-serif">']
    rect(0,0,680,h,B)
def finish(name):
    parts.append('</g></svg>')
    (out/(name+'.svg')).write_bytes(('\n'.join(parts)+'\n').encode())
def pct(v):return f'{100*float(v):.1f}%'
ci=read(d,'intervals');s=read(d,'summary')
start(240);label(16,25,'整窗成本下降超过 0.01 的状态占比',size=15)
label(657,25,'●  加权估计及 95% 区间　◆  原始比例','end',G,12)
for j in range(6):
    x=105+77*j
    line(x,42,x,206,'#cedde4')
    label(x,225,str(j*20)+'%','middle')
for i,l in enumerate(LOAD):
    y=62+42*i;meta=dict(scope='all',group='ALL',axis='load',value=l)
    raw=float(query(s,**meta,weighting='raw')['rate'])
    row=query(ci,**meta,weighting='ipw',metric='material')
    f=lambda t:105+385*float(t)
    a,b,c=[f(row[t]) for t in ['low','high','estimate']]
    label(15,y+4,['S0 基准','S1 低','S2 高','S3 过载'][i])
    line(a,y-3,b,y-3,G,3);line(a,y-8,a,y+2,G,2);line(b,y-8,b,y+2,G,2)
    parts.append(f'<circle cx="{c}" cy="{y-3}" r="5" fill="{G}"/>')
    x=f(raw);parts.append(f'<path d="M{x},{y+3}l5,5 -5,5 -5,-5z" fill="{N}"/>')
    label(660,y+4,pct(row['estimate'])+' ['+pct(row['low'])+', '+pct(row['high'])+']','end',N,12.4)
finish('opportunity')
pop=read(d,'population')
start(202);label(16,24,'决策自由度在不同负载下的分布',size=15)
for j,(t,c) in enumerate(zip(['仅任务','仅资源','两者','唯一'],[G,'#3e7099','#de9350','#a3adb6'])):
    rect(358+j*78,12,10,10,c);label(373+j*78,22,t,size=12)
for i,l in enumerate(LOAD):
    y=43+38*i;label(15,y+16,l)
    a=[sum(int(r['population']) for r in pop if r['load']==l and r['stratum']==key) for key in 'TRBF']
    x=58
    for v,c in zip(a,[G,'#3e7099','#de9350','#a3adb6']):
        w=508*v/sum(a);rect(x,y,w,22,c)
        if w>50:label(x+w/2,y+16,pct(v/sum(a)),'middle','#fff' if c!='#de9350' else N,12)
        x+=w
    label(660,y+16,f'{sum(a):,} 次','end')
finish('population')
tab=read(d,'screen_intervals');start(216)
label(16,26,'按整窗成本变化评价已搜索动作',size=15)
for i,c in enumerate([G,O]):rect(375+145*i,14,12,12,c)
label(395,25,'改善超过 0.01',size=12);label(540,25,'损失超过 0.01',size=12)
for j,l in enumerate(['S2','S3']):
    for i,k in enumerate(['uniform','top']):
        y=49+j*78+i*33
        label(16,y+14,l+('　均匀选择' if not i else '　频率最高'))
        for h,c in enumerate([G,O]):
            key=k+('_harm' if h else '_hit')
            q=query(tab,scope='no_pilot',weighting='ipw',source='ranking',metric=key,load=l)
            v=float(q['estimate']);x=133+h*265
            rect(x,y,190,17,'#e1e9ed');rect(x,y,190*v,17,c);label(x+241,y+14,pct(v),'end',N)
label(16,201,'剔除预实验的 88 窗，按入样概率加权。图中显示离线分组结果。',size=12)
finish('screening')
