"""Window-clustered descriptive inference for the locked, finite action search. No simulation."""
from pathlib import Path
from collections import defaultdict
import io,csv,math,json,sys
import numpy as np
HERE=Path(__file__).resolve().parent
P=json.loads((HERE/'protocol.json').read_text('utf8'));EPS=P['tolerance'];CUT=P['primary']
LOAD=['S0','S1','S2','S3']
def read(d,f):
    with (d/(f+'.csv')).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def output(d,f,rr):
    buf=io.StringIO(newline='');w=csv.DictWriter(buf,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
    data=buf.getvalue().encode('utf-8-sig');path=d/(f+'.csv')
    if path.exists():
        if path.read_bytes()!=data:
            # Different BLAS builds may differ at the last bit. Never overwrite reference tables.
            for old,new in zip(read(d,f),csv.DictReader(io.StringIO(buf.getvalue())),strict=True):
                assert old.keys()==new.keys()
                for k,v in old.items():
                    if v!=new[k]:assert math.isclose(float(v),float(new[k]),rel_tol=1e-11,abs_tol=1e-12),(f,k)
    else:path.write_bytes(data)
    print(f,len(rr),flush=True)
def val(r,key):return float(r[key])
def gain(r):return val(r,'deltaJ')
def sign(x):return int(x>EPS)-int(x< -EPS)
def avg(x):return math.fsum(x)/len(x)
def groupby(rows,key):
    out=defaultdict(list)
    for r in rows:out[key(r)].append(r)
    return out
def weighted_median(vals,w):
    i=np.argsort(vals,kind='stable');v=vals[i];cs=np.cumsum(w[i]);m=cs[-1]/2
    j=int(np.searchsorted(cs,m))
    return float((v[j]+v[j+1])/2) if j+1<len(v) and abs(cs[j]-m)<1e-9 else float(v[j])
def state_cell(s):
    c=int(s['cores']);n=int(s['active'])
    return (s['load'],s['stratum'],'one' if c==1 else 'few' if c<=8 else 'many',
            'high' if n>34 else 'low','drain' if s['period']=='3' else 'arrivals')
def action_cell(r,s):
    return (*state_cell(s),r['groups'],int(r['job']==r['base_job']),1-int(r['busy']),int(val(s,'base_energy')-val(r,'energy')>EPS),int(val(s,'base_slack')-val(r,'slack')>EPS))
def derive(states,br):
    by=groupby(br,lambda r:r['sid']);out=[];pairs=[];pool=defaultdict(list)
    for s in states:
        sid=s['sid'];rows=sorted(by[sid],key=lambda r:int(r['order']))
        both=s['stratum']=='B'
        for group in ('ALL','T','R','J'):
            rr=rows if group=='ALL' else [r for r in rows if group in r['groups']]
            size=int(s['eligible' if group=='ALL' else 'available_'+group])
            assert len(rr)==int(s['searched' if group=='ALL' else 'searched_'+group])
            if not size:assert not rr;continue
            assert rr
            top=max(rr,key=gain);g=[gain(r) for r in rr];best=max(0.,max(g))
            z=dict(sid=sid,uid=s['uid'],load=s['load'],kind=s['kind'],stratum=s['stratum'],period=s['period'],
                group=group,weight=float(s['weight']),inclusion=s['inclusion'],eligible=size,searched=len(g),coverage=len(g)/size,
                max_raw=max(g),best=best,bid=top['bid'] if best>0 else '',any=int(best>EPS),material=int(best>CUT),
                relative=best/float(top['base_J']),rel1=int(best>0.01*float(top['base_J'])),
                wins=sum(y>EPS for y in g),losses=sum(y< -EPS for y in g),strong=sum(y>CUT for y in g),
                harm=sum(y< -CUT for y in g),mean=avg(g),worst=min(g),opposite=sum(sign(gain(r))*sign(val(r,'target_gain'))<0 for r in rr),
                ready=int(s['ready']),cores=int(s['cores']),ready_jobs=int(s['ready_jobs']),active=int(s['active']),
                extra='',added='',joint_better='',**{'k'+str(k):max([0.]+g[:k]) for k in (1,4,8,12)})
            out.append(z);pool[sid].append(z)
        if not both:continue
        gs={z['group']:z for z in pool[sid]};diff=gs['J']['best']-max(gs['T']['best'],gs['R']['best'])
        gs['ALL'].update(extra=diff,added=max(0.,diff),joint_better=int(diff>EPS))
        for j in [r for r in rows if 'J' in r['groups']]:
            ts=[r for r in rows if 'T' in r['groups'] and r['core']==s['base_core'] and (r['job'],r['node'])==(j['job'],j['node'])]
            rs=[r for r in rows if 'R' in r['groups'] and r['core']==j['core']]
            if not ts or not rs:continue
            t=ts[0];r=rs[0]
            assert len(ts)==len(rs)==1 and len({r['bid'],t['bid'],j['bid']})==3
            pairs.append(dict(sid=sid,uid=s['uid'],load=s['load'],kind=s['kind'],weight=s['weight'],T=t['bid'],R=r['bid'],J=j['bid'],
                dT=gain(t),dR=gain(r),dJ=gain(j),interaction=gain(j)-gain(t)-gain(r),extra=gain(j)-max(0.,gain(t),gain(r))))
    return out,pairs
class Bootstrap:
    def __init__(self,uids):
        self.ids={u:i for i,u in enumerate(sorted(uids))}
        rng=np.random.default_rng(42)
        loads=[sum(u.startswith(l) for u in self.ids) for l in LOAD]
        assert len(set(loads))==1
        self.M=np.hstack([rng.multinomial(n,np.ones(n)/n,size=5000) for n in loads]).astype(float)
    def ratio(self,uu,num,den):
        ix=np.array([self.ids[u] for u in uu])
        a=np.bincount(ix,weights=num,minlength=len(self.ids));b=np.bincount(ix,weights=den,minlength=len(self.ids))
        y=self.M@b;x=self.M@a
        ok=y>0
        return (float(a.sum()/b.sum()),*np.quantile(x[ok]/y[ok],[.025,.975]),int(ok.sum()))
def values(rows,key):return np.array([float(r[key]) for r in rows])
def summarize(scope,states,allrows,pairs,boot):
    sums=[];ci=[];sense=[];win=[];extra=[];budget=[]
    uids=sorted(boot.ids)
    def interval(meta,key,uu,num,den):
        est,lo,hi,n=boot.ratio(uu,num,den)
        ci.append(dict(**meta,metric=key,estimate=est,low=lo,high=hi,valid=n,windows=len(set(uu))))
    for group,rr in groupby(allrows,lambda r:r['group']).items():
        sets=[('ALL','ALL',rr)]
        for axis in ['load','kind','stratum','period','uid']:
            sets.extend((axis,k,z) for k,z in sorted(groupby(rr,lambda r:r[axis]).items()))
        for axis,fn in [('load_kind',lambda r:r['load']+'_'+r['kind']),('load_stratum',lambda r:r['load']+'_'+r['stratum']),
                         ('competition',lambda r:r['load']+'_'+('one' if r['cores']==1 else 'few' if r['cores']<=8 else 'many')+'_'+('multi' if r['ready_jobs']>1 else 'single'))]:
            sets.extend((axis,k,z) for k,z in sorted(groupby(rr,fn).items()))
        for axis,name,rows in sets:
            uu=[z['uid'] for z in rows]
            v={k:values(rows,k) for k in 'best any material rel1 relative searched eligible wins losses strong harm mean worst opposite'.split()}
            for weighting in ['raw','ipw']:
                w=np.ones(len(rows)) if weighting=='raw' else values(rows,'weight')
                den=float(w.sum());rate=lambda x:float(w@v[x]/den)
                meta=dict(scope=scope,group=group,axis=axis,value=name,weighting=weighting)
                row=dict(**meta,windows=len(set(uu)),n=len(rows),mass=den,any_n=int(sum(v['any'])),
                   material_n=int(sum(v['material'])),any_rate=rate('any'),rate=rate('material'),
                   mean_best=rate('best'),median_best=weighted_median(v['best'],w),max_best=max(v['best']),
                   relative=rate('relative'),rel1=rate('rel1'),mean_equal=rate('mean'),worst=min(v['worst']),
                   eligible=int(sum(v['eligible'])),tried=int(sum(v['searched'])),coverage=rate('searched')/rate('eligible'),
                   wins=int(sum(v['wins'])),losses=int(sum(v['losses'])),positive=rate('wins')/rate('searched'),
                   negative=rate('losses')/rate('searched'),strong=rate('strong')/rate('searched'),
                   harm=rate('harm')/rate('searched'),opposite=rate('opposite')/rate('searched'))
                if axis=='uid':win.append(row);continue
                sums.append(row)
                if axis not in ['ALL','load']:continue
                for key in ['material','any','best','mean','rel1']:
                    interval(meta,key,uu,w*v[key],w)
                for key in ['strong','harm','wins','losses']:
                    interval(meta,key,uu,w*v[key],w*v['searched'])
                for k in P['cutoffs']:
                    sense.append(dict(**meta,cut=k,hits=int(sum(v['best']>k)),n=len(w),rate=w@(v['best']>k)/den))
                if group!='ALL':continue
                for k in [1,4,8,12]:
                    best=values(rows,'k'+str(k))
                    budget.append(dict(**meta,k=k,actual=int(np.minimum(k,v['searched']).sum()),n=len(w),
                           any_rate=w@(best>EPS)/den,rate=w@(best>CUT)/den,mean_best=w@best/den))
                ix=[j for j,z in enumerate(rows) if z['stratum']=='B'];both=[rows[j] for j in ix];w=w[ix];den=w.sum()
                if not len(w):continue
                ids={z['sid'] for z in both};ps=[z for z in pairs if z['sid'] in ids]
                e=values(both,'extra');q=values(ps,'interaction')
                pw=np.ones(len(ps)) if weighting=='raw' else values(ps,'weight')
                extra.append(dict(**meta,n=len(e),higher=int(sum(e>EPS)),lower=int(sum(e< -EPS)),material=int(sum(e>CUT)),
                  higher_rate=w@(e>EPS)/den,material_rate=w@(e>CUT)/den,added=w@np.maximum(e,0)/den,signed=w@e/den,
                  pair_states=len({z['sid'] for z in ps}),pairs=len(ps),int_pos=int(sum(q>EPS)),int_neg=int(sum(q< -EPS)),
                  int_mean=pw@q/pw.sum() if len(ps) else '',int_median=weighted_median(q,pw) if len(ps) else ''))
                for key,vals in [('joint_extra',np.maximum(e,0)),('joint_rate',e>CUT)]:
                    interval(meta,key,[z['uid'] for z in both],w*vals,w)
    return dict(summary=sums,intervals=ci,sensitivity=sense,windows=win,joint=extra,budget=budget)
def action_analysis(scope,states,br):
    ss={z['sid']:z for z in states};pools=defaultdict(list);matrix=defaultdict(list)
    for r in br:
        s=ss[r['sid']]
        for group in ['ALL',*r['groups']]:
            f={'all':'all','core_count':state_cell(s)[2],'jobs':'multiple' if int(s['ready_jobs'])>1 else 'single',
               'active':state_cell(s)[3],'period':'drain' if s['period']=='3' else 'arrivals','kind':s['kind']}
            if group=='T' or group=='J':
                f.update(job='same' if r['job']==r['base_job'] else 'other',
                   deadline='later' if val(r,'deadline')>val(s,'base_deadline')+EPS else 'same',
                   priority=str(sign(val(r,'priority')-val(s,'base_priority'))),
                   slack=str(sign(val(r,'slack')-val(s,'base_slack'))),cp_slack=str(sign(val(r,'cp_slack')-val(s,'base_cp_slack'))),
                   compute_path=str(sign(val(r,'cp')-val(s,'base_cp'))))
            if group=='R':
                dt=val(r,'finish')-val(s,'base_finish');de=val(r,'energy')-val(s,'base_energy')
                assert dt>=-EPS
                def level(d):return 'end' if int(d)<5 else 'edge' if int(d)<10 else 'cloud'
                f.update(energy=str(sign(de)),idle='busy' if int(r['busy']) else 'idle',
                   same_device='same' if r['device']==s['base_device'] else 'different',
                   delay='tie' if dt<=EPS else 'le10ms' if dt<=.01 else 'gt10ms',
                   immediate=str(sign(-2*dt-.2*de)),tier=level(s['base_device'])+'_'+level(r['device']))
            for load in ['ALL',r['load']]:
                matrix[group,load,sign(val(r,'target_gain')),sign(gain(r))].append(r)
                for axis,key in f.items():pools[group,load,axis,key].append(r)
    out=[];joint=[]
    for (g,l,a,k),rows in sorted(pools.items()):
        d=values(rows,'deltaJ');y=values(rows,'target_gain')
        for method in ['raw','ipw']:
            w=np.ones(len(d)) if method=='raw' else values(rows,'weight');w=w/w.sum()
            out.append(dict(scope=scope,group=g,load=l,axis=a,value=k,weighting=method,n=len(d),states=len({r['sid'] for r in rows}),
               windows=len({r['uid'] for r in rows}),any_rate=w@(d>EPS),rate=w@(d>CUT),harm=w@(d< -CUT),
               mean=w@d,median=weighted_median(d,w),max=max(d),min=min(d),
               target_better=w@(y>EPS),local_win_system_loss=w@((y>EPS)&(d< -EPS)),
               local_loss_system_win=w@((y< -EPS)&(d>EPS)),affected=w@values(rows,'affected'),
               **{'gain_'+x:w@(values(rows,'base_'+x)-values(rows,'new_'+x)) for x in ['T','E','late','cost_T','cost_E','cost_U']}))
    for g in ('ALL','T','R','J'):
        for l in ['ALL',*LOAD]:
            rows=pools[g,l,'all','all'];mass=sum(val(r,'weight') for r in rows)
            if not rows:continue
            for a in [-1,0,1]:
                for b in [-1,0,1]:
                    rr=matrix[g,l,a,b]
                    joint.append(dict(scope=scope,group=g,load=l,target=a,system=b,n=len(rr),total=len(rows),
                                      raw=len(rr)/len(rows),ipw=sum(val(r,'weight') for r in rr)/mass))
    return dict(mechanisms=out,concordance=joint)
def cases(br,opp):
    out=[]
    best={r['sid']:r for r in opp if r['group']=='ALL'}
    for label,group,fn,reverse in [('positive_T','T',lambda r:True,True),('positive_R','R',lambda r:True,True),
       ('positive_J','J',lambda r:best[r['sid']]['bid']==r['bid'] and best[r['sid']]['extra']>0,True),
       ('worst','',lambda r:True,False),('target_hurt','',lambda r:float(r['target_gain'])< -EPS,True),
       ('target_helped','',lambda r:float(r['target_gain'])>EPS,False)]:
        pool=[r for r in br if group in r['groups'] and fn(r) and int(r['uid'][-4:])>=4002]
        r=sorted(pool,key=gain,reverse=reverse)[0]
        out.append(dict(case=label,**r))
    return out
def analyze(d):
    from screen51 import screen
    states=read(d,'states');b=read(d,'branches')
    opp,pairs=derive(states,b)
    out=defaultdict(list)
    for scope,us in [('all',P['windows']),('no_pilot',P['windows_without_pilot'])]:
        u=set(us);subset=lambda a:[r for r in a if r['uid'] in u]
        st,br,ss,ps=map(subset,[states,b,opp,pairs])
        boot=Bootstrap(us)
        for results in [summarize(scope,st,ss,ps,boot),action_analysis(scope,st,br),screen(scope,st,ss,br,boot)]:
            for k,v in results.items():out[k].extend(v)
    out.update(opportunities=opp,interactions=pairs,cases=cases(b,opp))
    for name,rr in out.items():output(d,name,rr)
if __name__=='__main__':analyze(Path(sys.argv[1]))
