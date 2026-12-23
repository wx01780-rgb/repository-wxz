"""Pure E0-v1 observables. No simulator, results, random source, files or model dependencies."""
import math

def delay(hw,a,b,mb):
    if a==b:return 0.
    lag,rate=hw['links'][''.join(map(str,sorted([hw['tier'][a],hw['tier'][b]])))]
    return lag+mb*(1/rate)
def times(hw,j,u,q,release,tail,ass):
    d=hw['dev'][q];v=j['nodes'][u]
    packets=[(hw['dev'][ass[p]],mb) for p,mb in v['pred']] or [(j['src'],v['upload'])]
    comm=max(delay(hw,a,d,w) for a,w in packets)
    start=max(release+comm,tail[q]);p=v['c']/hw['speed'][d]
    back=delay(hw,d,j['src'],v['out']) if u==len(j['nodes'])-1 else 0.
    energy=hw['power'][d]*p+sum(hw['tx'][a]*delay(hw,a,d,w) for a,w in packets)+hw['tx'][d]*back
    assert all(map(math.isfinite,(release,tail[q],comm,p,back,energy,start,start+p))) and p>0
    return start,start+p,comm,p,back,energy

def legal(x,key,q):
    return (key in x['ready'] and 0<=q<len(x['count']) and x['count'][q]<2
            and ('allowed' not in x or q in x['allowed'][key]))
def demand(x,key,q):
    i,u=key
    if not legal(x,key,q):raise ValueError('ineligible')
    return times(x['hw'],x['jobs'][i],u,q,x['t'],x['tail'],x['ass'][i])

def resource(x,a):
    i,u,q=a
    left,right,*_=demand(x,(i,u),q)
    rivals=[]
    for j,v in x['ready']:
        if i==j:continue
        can=legal(x,(j,v),q)
        lo,hi=demand(x,(j,v),q)[:2] if can else (None,None)
        hit=can and max(left,lo)<min(right,hi)
        rivals.append(dict(q=q,rival_job=j,rival_node=v,eligible=int(can),left_s=left,right_s=right,
            other_left_s=lo,other_right_s=hi,overlap=int(hit),weight=1))
    return sum(r['weight']*r['overlap'] for r in rivals),rivals

def project(x,a):
    """Commit candidate first. Estimate just its own DAG against current virtual core tails."""
    i,u,q=a;t=x['t'];hw=x['hw'];j=x['jobs'][i];nodes=j['nodes']
    demand(x,(i,u),q)
    ass=dict(x['ass'][i]);done=x['completed'][i];end={};tail=list(x['tail'])
    succ=[[] for _ in nodes];out=[]
    for v,z in enumerate(nodes):
        for p,mb in z['pred']:
            assert 0<=p<v
            succ[p].append((v,mb))
        out.append(dict(v=v,unfinished=sum(p not in done for p,_ in z['pred']),status='',q=None,
            release_hat_s=None,left_hat_s=None,end_hat_s=None,in_hat_s=None,p_hat_s=0.,back_hat_s=None))
    eligible=[c for c,n in enumerate(x['count']) if n<2]
    for v in [u]+[k for k in range(len(nodes)) if k!=u]:
        row=out[v]
        if v in done:
            assert v in ass and not row['unfinished']
            row.update(status='completed',q=ass[v]);end[v]=t
        elif v in ass:
            assert not row['unfinished']
            end[v]=x['reserved'][i][v];d=hw['dev'][ass[v]]
            assert end[v]>=t
            p=min(nodes[v]['c']/hw['speed'][d],end[v]-t)
            row.update(status='reserved',q=ass[v],end_hat_s=end[v],p_hat_s=p)
        else:
            release=max([t]+[end[p] for p,w in nodes[v]['pred'] if p not in done])
            def rank(c):
                z=times(hw,j,v,c,release,tail,ass)
                return z[1]+z[4],c,z
            _,c,(lo,hi,comm,p,back,_)=min(rank(c) for c in ([q] if v==u else eligible))
            tail[c]=end[v]=hi;ass[v]=c
            row.update(status='candidate' if v==u else 'estimate',q=c,release_hat_s=release,left_hat_s=lo,
                end_hat_s=hi,in_hat_s=comm,p_hat_s=p,back_hat_s=back)
    for v in reversed(range(len(nodes))):
        row=out[v];cw=cp=rem=0.;arcs=[]
        if v not in done:
            d=hw['dev'][ass[v]]
            arcs=[(b,delay(hw,d,hw['dev'][ass[b]],w)) for b,w in succ[v]]
            cw=nodes[v]['c']+max((out[b]['cp_work'] for b,_ in arcs),default=0.)
            cp=nodes[v]['c']/max(hw['speed'])+max((out[b]['cp_fast_s'] for b,_ in arcs),default=0.)
            rem=row['p_hat_s']+max((cost+out[b]['R_hat_s'] for b,cost in arcs),default=0.)
        row.update(cp_work=cw,cp_fast_s=cp,R_hat_s=rem,arcs_s=arcs)
    sinks=[v for v,c in enumerate(succ) if not c and v not in done]
    eta=max(end[v]+(out[v]['back_hat_s'] or 0.) for v in sinks)-t
    return out,eta,j['at']+j['D']-t-eta

def vector(x,a):
    i,u,q=a;j=x['jobs'][i];d=x['hw']['dev'][q];t=x['t']
    lo,hi,comm,p,back,energy=demand(x,(i,u),q)
    g,rivals=resource(x,a);nodes,eta,slack=project(x,a);node=nodes[u]
    y=dict(t_s=t,priority=j['p'],limit_s=j['D'],deadline_s=j['at']+j['D'],kind=j['kind'],
        age_s=t-x['since'][i,u],core=q,device=d,rate=x['hw']['speed'][d],tail_s=x['tail'][q],
        count=x['count'][q],work=j['nodes'][u]['c'],comm_s=comm,proc_s=p,back_s=back,
        wait_hat_s=lo-(t+comm),left_s=lo,right_s=hi,eft_s=hi+back,energy_hat_J=energy,
        rivals=len(rivals),G=g,cp_work=node['cp_work'],cp_fast_s=node['cp_fast_s'],
        R_hat_s=node['R_hat_s'],eta_s=eta,slack_hat_s=slack,unfinished=node['unfinished'])
    assert all(map(math.isfinite,y.values())) and 0<=g<=len(rivals)
    return y,rivals,nodes
