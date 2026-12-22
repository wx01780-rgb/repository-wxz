"""Descriptive statistics only. Preserve window IDs, signs, overlaps and missing strata."""
from pathlib import Path
import statistics as st,csv,sys,math,json
def read(d,f):
    with (d/(f+'.csv')).open(encoding='utf-8-sig') as h:return list(csv.DictReader(h))
def sign(x):return int(float(x)>1e-9)-int(float(x)<-1e-9)
def gain(v):return float(v['deltaJ'])
def numeric(r,k):return float(r[k])
def ratio(x,y):return x/y if y else ''
def dist(x,pre=''):
    return {pre+k:(f(x) if x else '') for k,f in [('mean',st.mean),('median',st.median),('min',min),('max',max)]}
def select(rr,**kw):return [r for r in rr if all(r[k]==v for k,v in kw.items())]
def analyze(d):
    states=read(d,'states');b=read(d,'branches');pop=read(d,'population')
    ss={s['sid']:s for s in states}
    by={sid:select(b,sid=sid) for sid in ss}
    result={};opp=[];pairs=[];cases=[]
    def write(name,rr):result[name]=rr
    def grp(rows,g):return [v for v in rows if g=='ALL' or g in v['groups']]
    for sid,rows in by.items():
        s=ss[sid]
        out={k:s[k] for k in 'sid uid load kind stratum period step inclusion searched eligible coverage'.split()}
        for g in ('ALL','T','R','J'):
            sub=grp(rows,g)
            top=max(sub,key=gain) if sub else None
            out['best_'+g]=max(0.,gain(top)) if top else ''
            out['bid_'+g]=top['bid'] if top and gain(top)>0 else ''
            out['max_raw_'+g]=gain(top) if top else ''
        out['extra']='';out['union_extra']=''
        if s['stratum']=='B':
            delta=out['best_J']-max(out['best_T'],out['best_R'])
            out.update(extra=delta,union_extra=max(0.,delta))
        for limit in [1,4,8,12]:
            out['at_'+str(limit)]=max([0.]+[gain(r) for r in rows if int(r['order'])<=limit])
        opp.append(out)
        # Only valid 2x2, T must keep the original core and be EFT on the alternative task.
        for j in grp(rows,'J'):
            for t in grp(rows,'T'):
                if t['core']!=s['base_core'] or (t['job'],t['node'])!=(j['job'],j['node']):continue
                for r in grp(rows,'R'):
                    if r['core']!=j['core']:continue
                    pairs.append(dict(sid=sid,uid=s['uid'],load=s['load'],T=t['bid'],R=r['bid'],J=j['bid'],
                         dT=gain(t),dR=gain(r),dJ=gain(j),interaction=gain(j)-gain(t)-gain(r)))
    write('opportunities',opp)
    write('interactions',pairs)
    summary=[];local=[];signals=[];scale=[]
    slices=[('ALL','ALL',states,pop)]
    for axis,vals in [('load',['S0','S1','S2','S3']),('kind',['T1','T2','T3']),('stratum',list('BTRF')),
        ('period',list('0123')),('uid',sorted(set(s['uid'] for s in states)))]:
        for val in vals:slices.append((axis,val,select(states,**{axis:val}),select(pop,**{axis:val})))
    for l in ['S0','S1','S2','S3']:
        for k in ['T1','T2','T3']:
            for z in ['B','T','R','F']:
                kw=dict(load=l,kind=k,stratum=z)
                slices.append(('load_kind_stratum',l+'_'+k+'_'+z,select(states,**kw),select(pop,**kw)))
    for axis,val,subset,pp in slices:
        ids={s['sid'] for s in subset}
        sub=[r for r in b if r['sid'] in ids]
        base=dict(axis=axis,value=val)
        population=sum(int(r['population']) for r in pp)
        for g in ['ALL','T','R','J']:
            rows=grp(sub,g)
            x=[gain(r) for r in rows]
            best=[o['best_'+g] for o in opp if o['sid'] in ids and o['best_'+g]!='']
            ns=len(best)
            eligible=sum(int(s['eligible' if g=='ALL' else 'available_'+g]) for s in subset)
            pos=sum(y>1e-9 for y in x);neg=sum(y< -1e-9 for y in x);win=sum(y>1e-9 for y in best)
            denominator=sum(int(r['population']) for r in pp if r['stratum'] in {'ALL':'BTR','T':'BT','R':'BR','J':'B'}[g])
            summary.append(dict(**base,group=g,windows=len({r['uid'] for r in rows}),population=population,
              eligible_population=denominator,population_share=ratio(denominator,population),sampled=ns,
              state_coverage=ratio(ns,denominator),opportunities=win,opportunity_rate=ratio(win,ns),
              **dist(best,'best_'),eligible=eligible,searched=len(x),coverage=ratio(len(x),eligible),
              wins=pos,losses=neg,ties=len(x)-pos-neg,positive_rate=ratio(pos,len(x)),**dist(x,'action_'),
              positive_mean=st.mean([y for y in x if y>1e-9]) if pos else '',
              positive_median=st.median([y for y in x if y>1e-9]) if pos else '',
              strict_pair_n=sum(p['sid'] in ids for p in pairs) if g=='J' else ''))
            if axis in ('ALL','load','kind','stratum'):
                for i in (-1,0,1):
                    for j in (-1,0,1):
                        z=[r for r in rows if sign(r['target_gain'])==i and sign(gain(r))==j]
                        local.append(dict(**base,group=g,target_sign=i,window_sign=j,n=len(z),denominator=len(x),rate=ratio(len(z),len(x))))
        if axis not in ('ALL','load','uid','kind','stratum'):continue
        for key in ['ALL','T','R','J']:
            rr=grp(sub,key)
            if not rr:continue
            preds={}
            if key=='R':
                preds['immediate_net']=lambda r:2*(float(ss[r['sid']]['base_finish'])-float(r['finish']))+.2*(float(ss[r['sid']]['base_energy'])-float(r['energy']))
                preds['energy_saving']=lambda r:float(ss[r['sid']]['base_energy'])-float(r['energy'])
                preds['idle']=lambda r:1-int(r['busy'])
                preds['same_device']=lambda r:int(ss[r['sid']]['base_device']==r['device'])
            if key in ['T','J']:
                preds['earlier_slack']=lambda r:float(ss[r['sid']]['base_slack'])-float(r['slack'])
                preds['same_job']=lambda r:int(r['base_job']==r['job'])
            for code,fn in preds.items():
                for yes in [1,0]:
                    pool=[r for r in rr if int(fn(r)>1e-9)==yes]
                    v=[gain(r) for r in pool]
                    signals.append(dict(**base,group=key,feature=code,positive=yes,n=len(v),
                        states=len({r['sid'] for r in pool}),windows=len({r['uid'] for r in pool}),
                        wins=sum(y>1e-9 for y in v),rate=ratio(sum(y>1e-9 for y in v),len(v)),**dist(v)))
        tt=[float(r['elapsed_s']) for r in sub]
        if tt:
            item=dict(**base,actions=len(tt),total_s=math.fsum(tt),**dist(tt,'seconds_'))
            for limit in [1,4,8,12]:
                values=[o['at_'+str(limit)] for o in opp if o['sid'] in ids]
                item['wins_'+str(limit)]=sum(v>1e-9 for v in values)
                item['best_mean_'+str(limit)]=st.mean(values)
                item['unique_'+str(limit)]=sum(int(r['order'])<=limit for r in sub)
            scale.append(item)
    write('summary',summary);write('concordance',local);write('features',signals);write('budget',scale)
    thresholds=[]
    for eps in [1e-9,1e-5,1e-4,1e-3,1e-2]:
        for value in ['ALL','S0','S1','S2','S3']:
            v=[z for z in opp if value=='ALL' or z['load']==value]
            a=[r for z in v for r in by[z['sid']]]
            thresholds.append(dict(load=value,threshold=eps,states=len(v),
                opportunities=sum(z['best_ALL']>eps for z in v),actions=len(a),
                wins=sum(gain(r)>eps for r in a),losses=sum(gain(r)<-eps for r in a)))
    write('sensitivity',thresholds)
    qa=json.loads((d/'qa.json').read_text(encoding='utf-8'))
    avg=st.mean(z['seconds_mean'] for z in scale if z['axis']=='load')
    proposals=[]
    for n in [12,24]:
        cap=96*10*n
        proposals.append(dict(authorized=0,windows=96,states_per_window=10,actions_per_state=n,
              max_branches=cap,assumed_parallel=6,branch_worker_s=avg,ideal_run_min=cap*avg/360,
              replay_min=cap*qa['verify_s']/qa['trajectories']/60,
              archive_est_MB=cap*qa['archive_bytes']/qa['trajectories']/1e6))
    write('proposals',proposals)
    for name,rr in [('best',sorted(b,key=gain,reverse=True)),('worst',sorted(b,key=gain)),
                ('target_helps_system_hurts',sorted([r for r in b if sign(r['target_gain'])>0],key=gain)),
                ('joint_extra',[next(r for r in b if r['bid']==o['bid_J']) for o in sorted([o for o in opp if o['extra']!='' and o['extra']>1e-9],key=lambda z:-z['extra'])]),
                ('both_gain',sorted([r for r in b if sign(r['target_gain'])>0],key=gain,reverse=True))]:
        if rr:
            r=rr[0];s=ss[r['sid']]
            cases.append(dict(case=name,**r,base_finish=s['base_finish'],base_energy=s['base_energy'],base_device=s['base_device']))
    write('cases',cases)
    return result
def render(rr):
    import io
    f=io.StringIO(newline='')
    w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
    return f.getvalue().encode('utf-8-sig')
if __name__=='__main__':
    d=Path(sys.argv[1])
    for name,rr in analyze(d).items():
        p=d/(name+'.csv')
        if p.exists():assert p.read_bytes()==render(rr),name
        else:p.write_bytes(render(rr))
        print(name,len(rr))
