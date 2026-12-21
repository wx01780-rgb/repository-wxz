"""Window-level paired effects, clustered single-step summaries, C observations and probes."""
from pathlib import Path
import csv,os,json,sys,math,statistics as st
from functools import lru_cache
from collections import defaultdict
import numpy as np
ROOT=Path(os.environ.get('STUDY44','HGAT_V44'))
D=ROOT/'tables'
def rows(n):
    with (D/(n+'.csv')).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
def save(n,rr):
    with (D/(n+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rr[0]));w.writeheader();w.writerows(rr)
def get(rr,**kw):return [r for r in rr if all(r[k]==str(v) for k,v in kw.items())]
def col(rr,k):return np.array([float(x[k]) for x in rr])
def means(rr,fields):return {k:col(rr,k).mean() for k in fields.split()}
@lru_cache(None)
def draws(n):return np.random.default_rng(42).integers(0,n,(10000,n))
def summary(v):
    n=len(v)
    lo,hi=np.quantile(v[draws(n)].mean(1),[.025,.975]) if n>=6 else ('','')
    return dict(n=n,mean=v.mean(),median=np.median(v),lo=lo,hi=hi,pos=sum(v>1e-9),neg=sum(v< -1e-9))
def paired():
    inp=rows('windows');assert len(inp)==1536
    out=[];pairs=[];table=[]
    fields='J T E late U cost_T cost_E cost_U p95 queue dispatch gap task_opportunity core_opportunity different_edf later'
    coef={'G1-G2':[1,-1,0,0],'G1-G3':[1,0,-1,0],'G1-G4':[1,0,0,-1],'G4-G2':[0,-1,0,1],
          'G3-G2':[0,-1,1,0],'task':[.5,-.5,-.5,.5],'resource':[.5,-.5,.5,-.5],
          'interaction':[1,1,-1,-1],'task_minus_resource':[0,0,-1,1]}
    for c in range(4):
        for k in range(4):
            base=dict(case=c,kind=k)
            arms=[]
            for name in ('G1','G2','G3','G4'):
                rr=sorted(get(inp,**base,arm=name),key=lambda r:r['index'])
                assert [int(r['index']) for r in rr]==list(range(4000,4024))
                out.append(dict(**base,arm=name,n=24,**means(rr,fields)))
                arms.append(rr)
            for linked in zip(*arms):
                assert len({(x['uid'],x['jobs'],x['nodes']) for x in linked})==1
            for label,v in coef.items():
                changes={}
                for f in fields.split():
                    x=np.asarray(v)@np.stack([col(a,f) for a in arms])
                    changes[f]=x
                    table.append(dict(**base,contrast=label,metric=f,**summary(x)))
                for i in range(24):
                    pairs.append(dict(**base,contrast=label,index=4000+i,**{f:x[i] for f,x in changes.items()}))
    save('summary',out);save('effects',table);save('paired',pairs)
def behavior():
    src=rows('behavior');out=[]
    for c in range(4):
        for h in range(4):
            rr=get(src,case=c,kind=h)
            assert len(rr)==24
            t=lambda k:col(rr,k).sum()
            def rate(v,k):return t(v)/t(k) if t(k) else ''
            r=dict(case=c,kind=h,nodes=int(t('nodes')),core=rate('multi_core','nodes'),task=rate('multi_task','nodes'),
                   job_one=rate('onecore_jobs','nodes'),within_n=int(t('same_op')),within_late=int(t('same_slow')),
                   mixed_n=int(t('mixed')),mixed_busy=int(t('same_busy')),busy_first=int(t('global_busy_first')),
                   picked_idle=int(t('idle_ignored')),idle_rate=rate('idle_ignored','global_busy_first'),
                   dominated=int(t('idle_ignored_dominates')),gap_idle=rate('idle_gap','idle_ignored'),
                   later=int(t('slower')),dominated_all=int(t('faster_no_more_energy')),later_rate=rate('slower','multi_core'),
                   cpu_miss=rate('faster_cpu_miss','cpu_opp'),net_miss=rate('faster_net_miss','net_opp'),energy_miss=rate('lower_energy_miss','energy_opp'))
            for f in 'gap proc_gap net_gap queue_gap energy_gap'.split():r[f]=rate(f,'nodes')
            for label,opp in [('deadline','jobs_diff_deadline'),('slack','slack_opp'),('cp','siblings')]:
                r[label+'_windows']=sum(col(rr,opp)>0);r[label+'_n']=int(t(opp))
                for suf in ('hit','uniform','regret'):
                    m=label+'_'+suf;r[m]=rate(m,opp)
            out.append(r)
    save('choices',out)
def graph():
    src=rows('graph_states');rr=rows('graph_pairs');m=rows('graph_margins')
    measures=[];stats=[];influence=[]
    for c in range(4):
        sel=get(src,case=c,M=1);assert len(sel)==576
        stats.append(dict(case=c,states=len(sel),**means(sel,'l1_rowtv l2_rowtv l1_entropy l2_entropy l1_legal_mass l2_legal_mass'),
          **{k+'_max':col(sel,k).max() for k in ['l1_edge_span','l2_edge_span','max_error','margin']},
          **{k+'_median':np.median(col(sel,k)) for k in ['l1_rowtv','l2_rowtv']}))
        for g in ['all','cross','busy_first','idle_first','two_busy','T','K']:
            v=get(rr,case=c,group=g)
            if not v:continue
            r=dict(case=c,group=g,states=len(v),pairs=int(col(v,'n').sum()))
            for f in ['raw','layer1','layer2']:
                r[f]=np.median(col(v,f)) if g not in ['T','K'] else ''
            r.update(means(v,'abs_task abs_core abs_pair score abs_score positive tied cpu joule arrival column7 column8 column9'))
            s=sum(r[k] for k in ['abs_task','abs_core','abs_pair'])
            r.update(pair_share=r['abs_pair']/s if s else '',core_share=r['abs_core']/s if s else '')
            measures.append(r)
        for g in 'RIUP':
            v=get(m,case=c,code=g)
            if v:influence.append(dict(case=c,code=g,n=len(v),**means(v,'score abs_task abs_core abs_pair positive cpu joule arrival column7 column8 column9')))
    save('attention',stats);save('representations',measures);save('margin_summary',influence)
def interventions():
    src=rows('single');out=[];result=[]
    for c in range(4):
        for code in 'RIUP':
            v=sorted(get(src,case=c,code=code),key=lambda r:r['uid'])
            if not v:continue
            assert len(v)==len(set(x['uid'] for x in v))
            for metric in 'window_gain system_gain target_gain source_gain other_gain gain_T gain_E gain_late'.split():
                out.append(dict(case=c,code=code,metric=metric,**summary(col(v,metric))))
            for kind in (1,2,3):
                w=get(v,target_kind=kind)
                if w:result.append(dict(case=c,code=code,kind=kind,n=len(w),**means(w,'window_gain system_gain target_gain other_gain gain_T gain_E')))
    save('single_effects',out);save('single_kind',result)
def readout():
    s=rows('graph_states');out=[]
    for c in range(4):
        mat=defaultdict(list)
        for idx in range(4000,4024):
            uid=f'S{c}_{idx}';sel=get(s,uid=uid,M=1)
            with np.load(ROOT/'probe'/uid/'arrays.npz') as z:
                a={k:z[k].astype('d') for k in ['raw','layer1','layer2','actor','fields','step']}
                for state in sel:
                    ix=a['step']==int(state['step']);assert ix.sum()==int(state['cores'])
                    r=a['raw'][ix];b=a['actor'][ix];f=a['fields'][ix]
                    for name,v in [('raw',r),('layer1',a['layer1'][ix]),('layer2',a['layer2'][ix]),
                                   ('match',np.column_stack([b[:,32:40],b[:,72]])),
                                   ('target',np.column_stack([r[:,2],r[:,5]*.2,f[:,0],f[:,1],f[:,2]]))]:
                        mat[name].append(v-v.mean(0))
                    mat['idx'].append(np.full(len(r),idx))
        xx={k:np.concatenate(v) for k,v in mat.items()}
        fit=xx['idx']<4016;y=xx['target']
        for layer in ('raw','layer1','layer2','match'):
            v=xx[layer]
            for mode in ('common','column'):
                sd=v[fit].std(axis=0)
                z=v/np.maximum(1e-12,sd.max() if mode=='common' else sd)
                x=z[fit]
                w=np.linalg.solve(x.T@x/len(x)+np.eye(x.shape[1])*1e-5,x.T@y[fit]/len(x))
                diff=y[~fit]-z[~fit]@w
                for j,target in enumerate(['speed','tail','wait','finish','energy']):
                    t=y[~fit,j];e=diff[:,j];null=t@t
                    out.append(dict(case=c,layer=layer,scale=mode,target=target,train=len(x),test=len(t),
                        r2=1-(e@e)/null if null>1e-16 else '',mae=np.abs(e).mean(),baseline_mae=np.abs(t).mean()))
    save('readout',out)
if __name__=='__main__':
    paired();behavior();graph();readout()
    if '--partial' not in sys.argv:interventions()
