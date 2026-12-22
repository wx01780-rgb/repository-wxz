"""Pilot sampling and candidate rules. No access to post-intervention outcomes."""
import os,sys,math
from pathlib import Path
from collections import defaultdict
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
D=Path(os.environ.get('PILOT_DIR','HGAT_V50/pilot')).resolve()
F=Path(os.environ.get('PILOT_INPUT','HGAT_V50/frozen')).resolve()
os.environ['STUDY43']=str(F)
sys.path.insert(0,str(ROOT/'v44'))
from common44 import (input_jobs,advance,DEV,read,save,table,records,sha,np,Environment,select,
                      check_legal,audit,local_fields,record_cost,generate,INDEX)
P=read(HERE/'protocol.json')
U=P['windows']
EPS=P['tolerance']
assert __debug__ and P['seed']==42 and U==[f'S{l}_{i}' for l in range(4) for i in [4000,4001]]
assert not D.is_relative_to(F)
def freeze():
    for base,field in [(ROOT,'sources'),(F,'frozen')]:
        for file,h in P[field].items():assert sha(base/file)==h,file
    assert not any(5000<=int(z['index'])<=5023 for z in INDEX.values())
def rng(uid,stage,k=0):
    return np.random.default_rng([42,int(uid[1]),int(uid[-4:]),stage,k])
def stratum(t,r):
    return 'B' if t>1 and r>1 else 'T' if t>1 else 'R' if r>1 else 'F'
def sample(uid,x,jobs):
    # Partition using only pre-action counts, EDF job kind, fixed time bands.
    pools=defaultdict(lambda:defaultdict(list))
    for k,((i,u,q),t,n,m) in enumerate(zip(x['actions'],x['time'],x['ntask'],x['ncore'],strict=True)):
        key=stratum(n,m)
        pools[key]['T'+str(jobs[i]['kind']),min(3,int(t/(10/3)))].append(k)
    gen=rng(uid,1)
    quota=dict.fromkeys('BTRF',0)
    for _ in range(4):
        for key in 'BTR':
            if sum(quota.values())<4 and quota[key]<sum(map(len,pools[key].values())):quota[key]+=1
    chosen={};pop=[]
    for key in 'BTRF':
        cells=pools[key];need=quota[key];q=dict.fromkeys(cells,0);ex=dict.fromkeys(cells,0.)
        while need:
            eligible=sorted(z for z in cells if q[z]<len(cells[z]))
            take=min(need,len(eligible))
            for z in eligible:ex[z]+=take/len(eligible)
            for ix in gen.permutation(len(eligible))[:take]:q[eligible[ix]]+=1
            need-=take
        for kind,period in [(f'T{t}',b) for t in range(1,4) for b in range(4)]:
            z=kind,period
            a=cells.get(z,[]);n=len(a)
            row=dict(uid=uid,load=uid[:2],stratum=key,kind=kind,period=period,
                     population=n,quota=quota[key],sampled=q.get(z,0),inclusion=ex[z]/n if n else 0.)
            pop.append(row)
            if n:
                for k in gen.choice(a,size=q[z],replace=False):chosen[int(k)]=row
    assert len(chosen)==sum(quota.values())==4
    return chosen,pop
def features(s,a):
    i,u,q=a
    check_legal(s,a)
    j=s.jobs[i];assert i in s.admitted and j['at']<=s.t
    d=DEV[q];wait,finish,e=local_fields(s,i,u,q)
    _,dur,proc,ret=s.ready[i,u]
    dl=j['at']+j['D']
    return dict(job=i,node=u,core=q,device=d,kind='T'+str(j['kind']),stage=j['nodes'][u]['name'],
       deadline=dl,slack=dl-finish,finish=finish,energy=e,wait=wait,busy=int(s.tail[q]>s.t),
       transfer=dur[d],compute=proc[d],back=ret[d])
def eft(s,k,qs):
    _,dur,proc,ret=s.ready[k]
    def end(q):
        d=DEV[q]
        return max(s.t+dur[d],s.tail[q])+proc[d]+ret[d]
    return min(qs,key=lambda q:(end(q),q))
def rank(groups,info,gen):
    orders={'T':['deadline','slack','finish'],'R':['finish','energy','wait'],'J':['slack','energy','finish']}
    out={}
    for g,keys in orders.items():
        ids=sorted(groups[g])
        lists=[sorted(ids,key=lambda a:(info[a][key],a)) for key in keys]
        lists.append([ids[i] for i in gen.permutation(len(ids))])
        ranks={}
        for col in zip(*lists):
            for key,a in zip(keys+['random'],col):
                if a not in ranks:ranks[a]=(len(ranks)+1,key)
        out[g]=ranks
    return out
def candidates(uid,k,s,a,cell):
    qs=[q for q,c in enumerate(s.count) if c<2]
    tasks=sorted(s.ready)
    assert a==(*min(tasks,key=lambda z:(s.jobs[z[0]]['at']+s.jobs[z[0]]['D'],*z)),eft(s,a[:2],qs))
    assert stratum(len(tasks),len(qs))==cell['stratum']
    sid=f'{uid}_{k:05d}'
    info={};groups={g:set() for g in 'TRJ'}
    for z in tasks:
        top=eft(s,z,qs)
        for q in qs:
            alt=(*z,q)
            if alt==a:continue
            info[alt]=features(s,alt)
            if z==a[:2]:groups['R'].add(alt)
            else:
                if q==top:groups['T'].add(alt)
                if q!=a[2]:groups['J'].add(alt)
    ranks=rank(groups,info,rng(uid,2,k))
    selected={}
    def take(alt,key):
        if len(selected)<12 and alt not in selected:selected[alt]=key
    paired=[b for b in groups['T'] if b[2]==a[2]]
    if paired and groups['R']:
        t=min(paired,key=lambda b:(info[b]['deadline'],b));r=next(iter(ranks['R']))
        take(t,'pair_T');take(r,'pair_R');take((*t[:2],r[2]),'pair_J')
    for limit in [4,12]:
        for _ in range(limit):
            for g in 'TRJ':
                if len(groups[g].intersection(selected))<limit:
                    b=next((b for b in ranks[g] if b not in selected),None)
                    if b:take(b,'fill'+str(limit)+'_'+g)
    union=set().union(*groups.values())
    assert len(selected)==min(len(union),12)
    base=features(s,a)
    state=dict(sid=sid,**cell,step=k,time=s.t,ready=len(tasks),cores=len(qs),active=len(s.active),
      legal_pairs=len(tasks)*len(qs),eligible=len(union),searched=len(selected),coverage=len(selected)/len(union),
      **{'base_'+key:val for key,val in base.items()})
    for g in 'TRJ':
        state['available_'+g]=len(groups[g]);state['searched_'+g]=len(groups[g].intersection(selected))
    rows=[]
    for alt in sorted(union):
        cols={}
        for g in 'TRJ':
            cols['rank_'+g],cols['key_'+g]=ranks[g].get(alt,('',''))
        label=''.join(g for g in 'TRJ' if alt in groups[g])
        i=list(selected).index(alt)+1 if alt in selected else 0
        rows.append(dict(sid=sid,bid=f'{sid}_{i:02d}' if i else '',order=i,groups=label,reason=selected.get(alt,''),
            **info[alt],**cols))
    return state,rows
