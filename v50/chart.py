"""Draw the threshold count figure from the tabulated outcomes."""
from stats import read,select
from pathlib import Path
import sys
d=Path(sys.argv[1]);a=read(d,'sensitivity')
parts=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 680 202" width="680" height="202">',
       '<rect width="680" height="202" fill="#f2f7fa" rx="9"/><g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" font-size="13" fill="#16384e">']
def text(x,y,t):
    parts.append(f'<text x="{x}" y="{y}">{t}</text>')
text(19,25,'每种负载各抽 8 个状态')
for x,c,t in [(297,'#16786e','ΔJ > 0.01'),(425,'#a6d8d3','仅超过容差，至多 0.01'),(592,'#d4e0e9','无改善')]:
    parts.append(f'<rect x="{x}" y="14" width="12" height="12" rx="2" fill="{c}"/>');text(x+17,25,t)
for i,load in enumerate(['S0','S1','S2','S3']):
    rows=select(a,load=load);lo=int(rows[0]['opportunities']);hi=int(rows[-1]['opportunities'])
    y=43+i*39
    text(19,y+17,load+'  '+['基准','低负载','高负载','过载'][i])
    for k in range(8):
        c='#16786e' if k<hi else '#a6d8d3' if k<lo else '#d4e0e9'
        parts.append(f'<rect x="{118+53*k}" y="{y}" width="48" height="23" fill="{c}" rx="3"/>')
    text(560,y+17,f'{hi} 个超过 0.01')
parts.append('</g></svg>')
(d/'figures').mkdir(exist_ok=True)
(d/'figures/thresholds.svg').write_bytes(('\n'.join(parts)+'\n').encode())
