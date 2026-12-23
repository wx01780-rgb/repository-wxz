"""Static confidence interval figures generated solely from the reported CSVs."""
from core import *
from html import escape
def forest(dest,data,limits,ticks,caption):
    h=86+42*len(data)
    svg=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 {h}" width="960" height="{h}" role="img"><title>{escape(caption)}</title>',
      '<rect width="100%" height="100%" rx="12" fill="#f3f7f9"/><g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif">']
    def text(x,y,s,c='#1b3d51',anchor='start',size=18):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{c}">{escape(s)}</text>')
    def line(x,y,x1,y1,c,w):
        svg.append(f'<line x1="{x}" x2="{x1}" y1="{y}" y2="{y1}" stroke="{c}" stroke-width="{w}"/>')
    def pos(v):return 224+435*(v-limits[0])/(limits[1]-limits[0])
    text(18,29,caption,size=19);text(935,29,'均值及 95% 区间',anchor='end')
    for v in ticks:
        x=pos(v);line(x,44,x,h-37,'#667e8c' if not v else '#d5e1e6',2 if not v else 1)
        text(x,h-13,str(v),'#577181','middle',16)
    for i,(name,row) in enumerate(data):
        m,l,r=[float(row['gain'+key]) for key in ('','_lo','_hi')]
        assert limits[0]<=l<=m<=r<=limits[1]
        y=62+42*i;cl='#00796b' if m>=0 else '#bc4b2f'
        text(18,y+6,name)
        line(pos(l),y,pos(r),y,cl,3.5)
        for v in (l,r):line(pos(v),y-6,pos(v),y+6,cl,2)
        svg.append(f'<circle cx="{pos(m)}" cy="{y}" r="6.7" fill="{cl}"/>')
        text(935,y+6,f'{m:+.2f}  [{l:+.2f}, {r:+.2f}]',cl,'end',18)
    dest.write_bytes(('\n'.join(svg)+'</g></svg>\n').encode())
def run(out):
    f=out/'figures';f.mkdir(exist_ok=True)
    a=out/'analysis'
    dec={(r['group'],r['policy']):r for r in rows(a/'decision.csv') if r['scope']=='S23' and r['model'] in ['reference','GBDT']}
    forest(f/'actions.svg',[(k,dec[b]) for k,b in [('随机替换',('G0','random')),('G1 局部',('G1','forced')),('G4 联合',('G4','forced')),('G4 允许回退',('G4','gated')),('事后参考上界',('G0','oracle'))]],
       (-34,87),[-30,0,30,60,80],'相对 EDF+EFT 的单步收益')
    paired={(r['model'],r['contrast']):r for r in rows(a/'paired.csv') if r['scope']=='S23' and r['policy']=='forced'}
    forest(f/'contrasts.svg',[(k,paired['GBDT',v]) for k,v in [('资源  G2 − G1','G2-G1'),('DAG  G3 − G1','G3-G1'),('DAG  G4 − G2','G4-G2'),('联合  G4 − G1','G4-G1'),('资源  G4 − G3','G4-G3'),('两类特征交互','G4-G3-G2+G1')]],
       (-20,24),[-20,-10,0,10,20],'GBDT 强制 Top-1 配对收益增量')
    log('PASS 2 figures')
if __name__=='__main__':run(Path(sys.argv[1]))
