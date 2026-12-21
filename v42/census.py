"""Supplementary check on every recorded E2 assignment, including the EDF-task arm."""
from base import *
def census(r):
    js,z=fetch(r);s=Environment(js);advance(s)
    n=both=sel=worse=busy_vs_idle=miss=0
    delay0=delay1=delay2=0.
    for k,(i,u,q) in enumerate(z['assign'].tolist()):
        opts=options(s,i,u);n+=1
        ft,a=min(opts);t=next(t0 for t0,h in opts if h==q)
        assert abs(z['gap'][k]-(t-ft))<1e-9
        delay0+=t-ft
        if t-ft>1e-9:worse+=1
        if len(opts)>1 and any(s.tail[h]>s.t for f,h in opts) and any(s.tail[h]<=s.t for f,h in opts):
            both+=1
            if s.tail[q]>s.t:
                sel+=1
                if s.tail[a]<=s.t and t-ft>1e-9:
                    busy_vs_idle+=1;delay1+=t-ft
                idle=[(f,h) for f,h in opts if DEV[h]==DEV[q] and s.tail[h]<=s.t]
                if idle:
                    e,h=min(idle)
                    if t-e>1e-9:
                        assert abs(parts(s,i,u,q)[3]-parts(s,i,u,h)[3])<1e-10
                        miss+=1;delay2+=t-e
        s.step((i,u,q));advance(s)
    assert s.terminal
    return dict(**uidrow(r),n=n,mixed=both,busy=sel,slow=worse,fast_idle=busy_vs_idle,
                same_device_idle=miss,gap=delay0,gap_fast_idle=delay1,gap_same=delay2)
if __name__=='__main__':
    d=OUT/'census';runstamp(d,'start')
    jobs=[r for r in info() if r['arm'] in ('1','3')]
    with ProcessPoolExecutor(max_workers=int(sys.argv[1])) as pool:
        raw=list(pool.map(census,jobs))
    assert len(raw)==576
    table(d/'windows.csv',raw)
    rows=[]
    for arm,c,s in itertools.product((1,3),CASES,[0,*SEEDS]):
        data=[r for r in raw if r['arm']==arm and r['case']==c and (not s or r['seed']==s)]
        x={k:sum(r[k] for r in data) for k in list(data[0])[4:]}
        rows.append(dict(arm=arm,case=c,seed=s,**x,busy_rate=percent(x['busy'],x['mixed']),
            slow_share=percent(x['fast_idle'],x['slow']),gap_share=percent(x['gap_fast_idle'],x['gap']),
            same_share=percent(x['same_device_idle'],x['slow']),same_gap=percent(x['gap_same'],x['gap'])))
    table(d/'summary.csv',rows);runstamp(d,'complete')
    print(len(raw),sum(r['n'] for r in raw))
