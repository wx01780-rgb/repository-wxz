"""Rebuild C's candidate sets without calling a new decision rule. Conditional counts use explicit denominators."""
from common44 import *
CAND=[[q for q in range(34) if DEV[q]==d] for d in range(11)]
def cp_table(jobs):
    cp={}
    for i,j in enumerate(jobs):
        kids=defaultdict(list)
        for u,v in reversed(list(enumerate(j['nodes']))):
            cp[i,u]=v['c']/max(SPEED)+max(kids[u],default=0.)
            for p,_ in v['pred']:kids[p].append(cp[i,u])
    return cp
def opportunities(uid):
    path=OUT/'test/C'/uid;assert sha(path/'trace.npz')==read(path/'audit.json')['trace']
    with np.load(path/'trace.npz') as z:I=z['I'].tolist();F=z['F'].tolist()
    js=input_jobs(uid);cp=cp_table(js)
    dl=[j['at']+j['D'] for j in js]
    s=Environment(js);advance(s)
    sums=[defaultdict(float) for _ in range(4)];pools=defaultdict(list)
    names=('nodes multi_core multi_task jobs_diff_deadline deadline_hit deadline_uniform deadline_regret '
        'slack_opp slack_hit slack_uniform slack_regret siblings cp_hit cp_uniform cp_regret onecore_jobs '
        'same_op same_slow mixed same_busy busy anymix global_busy_first busy_hit idle_ignored '
        'idle_ignored_dominates idle_gap slower faster_no_more_energy gap proc_gap net_gap queue_gap energy_gap '
        'queue speed_up network_up energy_up cpu_opp net_opp energy_opp '
        'faster_cpu_miss faster_net_miss lower_energy_miss job_opp').split()
    for k,(a,f) in enumerate(zip(I,F)):
        i,u,q,fast,kind,n,busy,mixed,chosen,miss,covered,single,slow,both=a
        t=s.t;key=(i,u);d=DEV[q];b=DEV[fast]
        assert t==f[0] and key in s.ready and s.count[q]<2
        _,dur,proc,ret=s.ready[key];tail=s.tail
        legal=[v for v,x in enumerate(s.count) if x<2]
        assert len(legal)==n
        same=[v for v in CAND[d] if s.count[v]<2]
        same_gap=max(t+dur[d],tail[q])-max(t+dur[d],min(tail[v] for v in same))
        def ft(v):
            g=DEV[v];return max(tail[v],t+dur[g])+proc[g]+ret[g]
        assert abs(ft(q)-ft(fast)-f[2])<EPS
        slack=dl[i]-t-cp[key]
        earlier=longer=False
        st=defaultdict(float)
        st.update(nodes=1,multi_core=n>1,multi_task=len(s.ready)>1,same_op=len(same)>1,same_slow=same_gap>EPS,
            mixed=mixed,same_busy=chosen,busy=busy,anymix=both,slower=slow,
            faster_no_more_energy=slow and f[6]>=-EPS,gap=f[2],proc_gap=f[3],net_gap=f[4],queue_gap=f[5],
            energy_gap=f[6],queue=f[1],speed_up=slow and f[3]>EPS,network_up=slow and f[4]>EPS,
            energy_up=slow and f[6]>EPS)
        if len(s.ready)>1:
            keys=list(s.ready);sib=[a for a in keys if a[0]==i]
            if len(sib)>1:
                longest=min(sib,key=lambda z:(-cp[z],z))
                if cp[longest]-min(cp[z] for z in sib)>EPS:
                    longer=cp[longest]-cp[key]>EPS
                    st.update(siblings=1,cp_hit=not longer,cp_uniform=sum(cp[longest]-cp[z]<=EPS for z in sib)/len(sib),
                              cp_regret=cp[longest]-cp[key])
                    pools['K'].append(k)
                    if longer:pools['P'].append((k,*longest,q))
            if len(keys)>len(sib):
                st.update(job_opp=1,onecore_jobs=single)
                ed=min(keys,key=lambda z:(dl[z[0]],z))
                if max(dl[h] for h,v in keys)-dl[ed[0]]>EPS:
                    earlier=dl[i]-dl[ed[0]]>EPS
                    st.update(jobs_diff_deadline=1,deadline_hit=not earlier,deadline_regret=dl[i]-dl[ed[0]],
                              deadline_uniform=sum(dl[h]-dl[ed[0]]<=EPS for h,v in keys)/len(keys))
                    pools['T'].append(k)
                    if earlier:pools['U'].append((k,*ed,q))
                other=min(dl[h]-t-cp[h,v] for h,v in keys)
                if max(dl[h]-t-cp[h,v] for h,v in keys)-other>EPS:
                    st.update(slack_opp=1,slack_hit=slack-other<=EPS,slack_regret=slack-other,
                              slack_uniform=sum(dl[h]-t-cp[h,v]-other<=EPS for h,v in keys)/len(keys))
        if n>1:
            pools['M'].append(k)
            offers={DEV[v] for v in legal}
            cpu=min(proc[g] for g in offers);wire=min(dur[g]+ret[g] for g in offers)
            if max(proc[g] for g in offers)-cpu>EPS:
                st.update(cpu_opp=1,faster_cpu_miss=proc[d]>cpu+EPS)
            if max(dur[g]+ret[g] for g in offers)-wire>EPS:
                st.update(net_opp=1,faster_net_miss=dur[d]+ret[d]>wire+EPS)
            ens={DEV[v]:local_fields(s,i,u,v)[2] for v in [next(a for a in CAND[g] if s.count[a]<2) for g in offers]}
            if max(ens.values())-min(ens.values())>EPS:
                st.update(energy_opp=1,lower_energy_miss=ens[d]>min(ens.values())+EPS)
            if both and tail[fast]>t:
                idle=min(ft(v) for v in legal if tail[v]<=t)
                if ft(fast)+EPS<idle:
                    st.update(global_busy_first=1,busy_hit=busy,idle_ignored=1-busy,
                              idle_ignored_dominates=(not busy and f[6]>=-EPS),idle_gap=f[2]*(1-busy))
                    if not busy:pools['R'].append((k,i,u,fast))
            if slow and not busy:
                best_idle=min((ft(v),v) for v in legal if tail[v]<=t)
                if best_idle[0]<=ft(fast)+EPS:pools['I'].append((k,i,u,best_idle[1]))
        for name,val in st.items():
            sums[0][name]+=val;sums[kind][name]+=val
        s.step((i,u,q));advance(s)
    assert s.terminal and sum(r['nodes'] for r in sums[1:])==len(I)
    output=[dict(**tag(uid),kind=h,**{key:r[key] for key in names}) for h,r in enumerate(sums)]
    d=DST/'plans';d.mkdir(exist_ok=True)
    picks=[];probes=[]
    for code in 'RIUP':
        options=pools[code]
        if options:
            k,i,u,q=options[take(uid,code,len(options))]
            picks.append(dict(**tag(uid),code=code,n=len(options),step=k,job=i,node=u,q=q,original=I[k][:3]))
    for code in 'MRUPTK':
        options=pools[code];n=min(24 if code=='M' else 8,len(options))
        rng=np.random.default_rng(np.random.SeedSequence([42,int(uid[1]),int(uid[-4:]),ord(code),44]))
        for j in rng.choice(len(options),size=n,replace=False):
            row=options[j];k=row[0] if isinstance(row,tuple) else row
            probes.append(dict(code=code,step=k,n=len(options)))
    save(d/(uid+'.json'),dict(picks=picks,probes=probes))
    return output
if __name__=='__main__':
    rows=batch(opportunities,TEST,int(sys.argv[1]),'choices')
    table(DST/'tables/behavior.csv',rows)
