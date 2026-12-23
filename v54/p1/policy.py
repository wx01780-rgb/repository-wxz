"""P1 selectors. Only visible dispatch state and known reservations enter this module."""
from engine import DEV,SPEED,delay
FAST=max(SPEED)
CORES=tuple(enumerate(DEV))
def remember(known,action,finish):
    # The finish is fixed at dispatch, not taken from a later outcome.
    known[action[:2]]=(action[2],finish)

def projection(job,i,t,tails,known):
    """One job in isolation with private virtual tails. Node IDs are topological."""
    nodes=job['nodes'];src=job['src'];tail=tails.copy()
    end=[0.]*len(nodes);cores=[-1]*len(nodes)
    for u,v in enumerate(nodes):
        prev=known.get((i,u))
        if prev is not None:
            cores[u],end[u]=prev
            continue
        release=t;packets=[]
        for p,mb in v['pred']:
            if end[p]>release:release=end[p]
            packets.append((DEV[cores[p]],mb))
        if not packets:packets=[(src,v['upload'])]
        a,w=packets[0]
        arrivals=[release+delay(a,d,w) for d in range(11)]
        for a,w in packets[1:]:
            for d in range(11):
                z=release+delay(a,d,w)
                if z>arrivals[d]:arrivals[d]=z
        times=[v['c']/s for s in SPEED]
        best=float('inf');chosen=-1
        for q,d in CORES:
            x=arrivals[d]
            ft=(tail[q] if tail[q]>x else x)+times[d]
            if ft<best:best,chosen=ft,q
        cores[u]=chosen;end[u]=tail[chosen]=best
    back=delay(DEV[cores[-1]],src,nodes[-1]['out'])
    return max(0.,end[-1]+back-t),cores,end

def paths(nodes):
    length=[0.]*len(nodes)
    for u in reversed(range(len(nodes))):
        length[u]+=nodes[u]['c']/FAST
        for p,_ in nodes[u]['pred']:
            if length[u]>length[p]:length[p]=length[u]
    return length

def ds(s,known):
    eligible={}
    for i,u in s.ready:eligible.setdefault(i,[]).append(u)
    def rank(i):
        j=s.jobs[i]
        r=projection(j,i,s.t,s.tail,known)[0]
        return (j['at']+j['D']-s.t-r,i)
    i=min(eligible,key=rank)
    cp=paths(s.jobs[i]['nodes'])
    return i,min(eligible[i],key=lambda u:(-cp[u],u))

def core(s,key,lam):
    _,dur,proc,ret=s.ready[key]
    best=float('inf');chosen=-1;t=s.t
    for q,d in CORES:
        if s.count[q]>=2:continue
        tail=s.tail[q];f=max(t+dur[d],tail)+proc[d]
        completion=f+ret[d]
        # Use the original comparison also in the exact lambda=0 regression.
        score=completion if not lam else (completion-t)+lam*max(0.,f-max(t,tail))
        if score<best:best,chosen=score,q
    assert chosen>=0
    return chosen

def choose(s,cfg,known):
    task,resource,lam=cfg
    if task=='EDF' and resource=='EFT':return s.choose('EDF')
    if not s.ready or min(s.count)>=2:return None
    if task=='DS':key=ds(s,known)
    else:key=min(s.ready,key=lambda k:(s.jobs[k[0]]['at']+s.jobs[k[0]]['D'],*k))
    return (*key,core(s,key,lam))
