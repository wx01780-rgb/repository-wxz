"""Static report figures using the same equal-window estimates as the tables."""
from common import *
def make(o):
    data=rows(o/'summary.csv')
    S={(r['load'],r['config']):r for r in data}
    dest=o/'figures';dest.mkdir(exist_ok=True)
    ink='#163952';warm='#b74f2f';teal='#087768';muted='#547287';grid='#d3e0e6'
    def start(h):
        return [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{h}" viewBox="0 0 900 {h}"><rect width="100%" height="100%" fill="#f5f8fa"/><g font-family="Microsoft YaHei,sans-serif" font-size="16" fill="{ink}">']
    def label(x,y,t,a='start',col=ink,fs=16):
        lines.append(f'<text x="{x}" y="{y}" font-size="{fs}" text-anchor="{a}" fill="{col}">{t}</text>')
    def line(x,y,a,b,col=grid,w=1,d='none'):
        lines.append(f'<path d="M{x} {y} L{a} {b}" fill="none" stroke="{col}" stroke-width="{w}" stroke-dasharray="{d}"/>')
    def dot(x,y,col,r=5):
        lines.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}"/>')
    def finish(name):
        (dest/name).write_bytes(('\n'.join(lines)+'</g></svg>').encode())
    lines=start(365)
    label(20,29,'相对 G0 的成本改善率与窗口配对 95% 区间（%）',fs=18)
    label(875,29,'虚线为 3% 筛选门槛','end',teal)
    for l,z in [('S2',116),('S3',505)]:
        label(z+178,63,l+('  高负载' if l=='S2' else '  过载'),'middle',ink,18)
        x=lambda t:z+(t+32)*8.65
        for tick in [-30,-20,-10,0,3]:
            line(x(tick),81,x(tick),319,ink if tick==0 else teal if tick==3 else grid,1.4,'4 4' if tick==3 else 'none')
            label(x(tick),343,tick,'middle',muted,14)
        for j,c in enumerate(list(C)[1:]):
            r=S[l,c];y=94+j*35
            if l=='S2':label(18,y+5,c)
            v,a,b=[float(r[k]) for k in ('improvement_pct','gain_lo','gain_hi')]
            col=warm if v<0 else teal
            line(x(a),y,x(b),y,col,2.4)
            for t in [a,b]:line(x(t),y-5,x(t),y+5,col,2)
            dot(x(v),y,col)
            label(z+372,y+5,f'{v:+.2f}','end',col,15)
    finish('cost.svg')
    lines=start(290)
    label(20,29,'G2_025 逐窗成本改善率（%）',fs=18)
    label(877,29,'同负载下仍有正负反转','end',muted)
    pairs=rows(o/'paired.csv')
    for l,offset in [('S2',18),('S3',459)]:
        label(offset+204,61,l,'middle',ink,18)
        a=[r for r in pairs if r['load']==l and r['kind']=='ALL' and r['config']=='G2_025']
        line(offset,159,offset+414,159,ink)
        line(offset,93,offset+414,93,teal,1.5,'4 4')
        for i,r in enumerate(a):
            x=offset+35+i*68;v=float(r['improvement_pct']);y=159-22*v;col=warm if v<0 else teal
            line(x,159,x,y,col,20)
            label(x,y+(-8 if v>=0 else 17),f'{v:+.2f}','middle',col,15)
            label(x,275,r['uid'][3:],'middle',ink,15)
    finish('windows.svg')
if __name__=='__main__':make(Path(sys.argv[1]))
