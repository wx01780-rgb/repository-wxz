"""Render CIs and time slices directly from intervals.csv."""
from common import *
def make(o):
    ci={(r['load'],r['metric']):r for r in rows(o/'intervals.csv') if r['sample']=='all'}
    dest=o/'figures';dest.mkdir(exist_ok=True)
    c=['#225784','#b4512f','#168577'];ink='#183d57';grid='#d7e5e9'
    def start(h):return [f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="{h}" viewBox="0 0 860 {h}"><rect width="100%" height="100%" fill="#f4f8fa"/><g font-family="Microsoft YaHei, sans-serif" fill="{ink}" font-size="16">']
    def label(x,y,t,align='start',col=ink):s.append(f'<text x="{x}" y="{y}" text-anchor="{align}" fill="{col}">{t}</text>')
    def line(x,y,a,b,col,w=1):s.append(f'<path d="M{x} {y} L{a} {b}" fill="none" stroke="{col}" stroke-width="{w}"/>')
    def dot(x,y,col):s.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{col}"/>')
    def finish(name):(dest/name).write_bytes(('\n'.join(s)+'</g></svg>').encode())
    s=start(226);xx=lambda v:432+v*9
    label(22,30,'其他业务总成本差 ΔJ　·　均值和窗口级 95% 区间')
    for v in [-30,-20,-10,0,10,20,30]:
        line(xx(v),46,xx(v),176,ink if not v else grid);label(xx(v),202,str(v),'middle')
    for j,l in enumerate(['S2','S3','S23']):
        r=ci[l,'other_dJ'];a,b,t=[float(r[k]) for k in ['lo','hi','mean']]
        y=70+44*j;label(25,y+5,l if j<2 else 'S2 + S3')
        line(xx(a),y,xx(b),y,c[j],3);dot(xx(t),y,c[j])
        for h in [a,b]:line(xx(h),y-7,xx(h),y+7,c[j],2)
        label(826,y+5,f'{t:+.3f}','end',c[j])
    finish('cost.svg')
    s=start(264);yy=lambda v:126-v*6
    label(22,26,'全窗累计成本差 ΔJ　·　各时点单独积分')
    for v in [-10,-5,0,5,10]:
        line(72,yy(v),790,yy(v),ink if not v else grid);label(58,yy(v)+5,str(v),'end')
    for j,l in enumerate(['S2','S3']):
        last=None
        for i,h in enumerate(['100ms','500ms','1s','2s','end']):
            v=float(ci[l,'dJ_'+h]['mean']);x=103+163*i;y=yy(v)
            if last:line(*last,x,y,c[j],3)
            dot(x,y,c[j]);last=x,y
            if not j:label(x,248,['0.1 s','0.5 s','1 s','2 s','排空'][i],'middle')
        label(815,y+4,l,'middle',c[j])
    finish('horizon.svg')
if __name__=='__main__':make(Path(sys.argv[1]))
