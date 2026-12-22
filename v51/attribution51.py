"""Post-hoc decomposition of published outcomes; no new state or action selection."""
from statistics51 import *
def decompose(d):
    out=[];scenarios=read(d,'branches')
    for sc,ids in [('all',P['windows']),('no_pilot',P['windows_without_pilot'])]:
        for l in ['ALL',*LOAD]:
            sub=[r for r in scenarios if r['uid'] in ids and (l=='ALL' or r['load']==l)]
            for key,rr in [('gain',[r for r in sub if gain(r)>CUT]),('loss',[r for r in sub if gain(r)< -CUT])]:
                if not rr:continue
                for wgt in ['raw','ipw']:
                    w=values(rr,'weight') if wgt=='ipw' else np.ones(len(rr));w=w/w.sum()
                    x=values(rr,'deltaJ');target=values(rr,'target_gain');other=values(rr,'other_gain')
                    z=values(rr,'jobs')
                    g={k:values(rr,'base_'+k)-values(rr,'new_'+k) for k in ['T','E','late','cost_T','cost_E','cost_U']}
                    assert max(abs(x-g['cost_T']-g['cost_U']-g['cost_E']))<1e-10
                    assert max(abs(x-(target+other)/z))<1e-10
                    out.append(dict(scope=sc,load=l,direction=key,weighting=wgt,n=len(rr),windows=len(set(r['uid'] for r in rr)),
                        delta=w@x,target_share=w@(target/z),other_share=w@(other/z),affected_fraction=w@(values(rr,'affected')/z),
                        opposite=w@((x*target<0)&(abs(target)>EPS)),**{k:w@v for k,v in g.items()}))
    output(d,'attribution',out)
    rows=[]
    for sc,ids in [('all',P['windows']),('no_pilot',P['windows_without_pilot'])]:
        a=[z for z in read(d,'opportunities') if z['uid'] in ids and z['group']=='ALL']
        for (l,t),sub in sorted(groupby(a,lambda r:(r['load'],r['period'])).items()):
            for wgt in ['raw','ipw']:
                w=values(sub,'weight') if wgt=='ipw' else np.ones(len(sub));w=w/w.sum()
                rows.append(dict(scope=sc,load=l,period=t,weighting=wgt,states=len(sub),windows=len(set(r['uid'] for r in sub)),
                    rate=w@values(sub,'material'),best=w@values(sub,'best'),uniform=w@values(sub,'mean')))
    output(d,'periods',rows)
if __name__=='__main__':decompose(Path(sys.argv[1]))
