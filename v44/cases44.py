"""Post-hoc explanatory examples and per-component opportunity counts. Never execute a replacement policy here."""
from common44 import *
def select_cases(src):
    result=[]
    for code,c,sgn in [('R',0,1),('R',0,-1),('I',1,1),('P',2,1),('U',3,1),('U',3,-1)]:
        ok=[x for x in src if x['code']==code and int(x['case'])==c and float(x['target_gain'])>EPS and sgn*float(x['window_gain'])>EPS]
        if code=='R':ok=[x for x in ok if float(x['old_energy'])>=float(x['alt_energy'])-EPS]
        ok.sort(key=lambda r:(abs(float(r['window_gain'])),r['uid']))
        example=ok[(len(ok)-1)//2]
        id='E'+str(len(result)+1)
        result.append(dict(example=id,subset=len(ok),**example))
    return result
def export():
    d=DST/'tables';destination=DST/'cases';destination.mkdir(exist_ok=True)
    chosen=select_cases(records(d/'single.csv'))
    for x in chosen:
        uid=x['uid'];step=int(x['step']);code=x['code']
        def extract(p):
            with np.load(p) as z:return list(zip(z['actions'].tolist(),z['time'].tolist(),z['finish'].tolist()))
        a=extract(tracefile('G1',uid));b=extract(DST/'branches'/f'{uid}_{code}'/'trace.npz')
        assert len(a)==len(b) and a[:step]==b[:step] and a[step]!=b[step]
        names=['step','forced']+[p+'_'+k for p in ['original','intervention'] for k in ['job','node','core','time','finish']]
        data=[(t,int(t==step),*i,u,v,*j,y,z) for t,((i,u,v),(j,y,z)) in enumerate(zip(a,b))]
        table(destination/(x['example']+'.csv'),data,names)
    table(d/'cases.csv',chosen)
    flags=[]
    for uid in TEST:
        with np.load(OUT/'test/C'/uid/'trace.npz') as z:I=z['I'];F=z['F']
        dev=np.array(DEV);a=dev[I[:,2]];b=dev[I[:,3]]
        for kind in range(4):
            m=(I[:,4]==kind) if kind else np.ones(len(a),bool)
            n=m&(F[:,2]>EPS)&(a!=b)
            flags.append(dict(**tag(uid),kind=kind,nodes=int(m.sum()),cross_earlier=int(n.sum()),
               faster_compute=int((n&(F[:,3]>EPS)).sum()),shorter_network=int((n&(F[:,4]>EPS)).sum()),
               lower_energy=int((n&(F[:,6]>EPS)).sum()),no_more_energy=int((n&(F[:,6]>=-EPS)).sum()),
               all_three=int((n&(F[:,3]>EPS)&(F[:,4]>EPS)&(F[:,6]>EPS)).sum()),
               faster_compute_savings=float(F[n,3].sum()),network_savings=float(F[n,4].sum()),
               queue_savings=float(F[n,5].sum()),energy_savings=float(F[n,6].sum())))
    table(d/'resource_tradeoffs.csv',flags)
    print([(x['example'],x['uid'],x['code'],x['step']) for x in chosen])
if __name__=='__main__':export()
