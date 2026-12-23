"""Lossless event journal decoder. Replay on pre-action online information only."""
from online import times

def keyset(ready,count):
    return [(*key,q) for key in sorted(ready) for q,n in enumerate(count) if n<2]
def maskbits(count):
    return sum((n<2)<<q for q,n in enumerate(count))
class Ledger:
    def __init__(self,hw):
        self.hw=hw;self.active=set();self.jobs={};self.ready={};self.ass={};self.done={}
        self.tail=[0.]*len(hw['dev']);self.count=[0]*len(self.tail)
        self.pending={};self.back={};self.completed_count=0;self.scheduled_count=0
    def offer(self,i,t):
        for v,z in enumerate(self.jobs[i]['nodes']):
            if v not in self.ass[i] and all(p in self.done[i] for p,_ in z['pred']):
                self.ready.setdefault((i,v),t)
    def arrive(self,t,new):
        for i,j in new:
            assert i not in self.jobs and j['at']==t
            self.jobs[i]=j;self.done[i]=set();self.ass[i]={};self.active.add(i)
            self.offer(i,t)
        completed=[]
        for (i,v),end in list(self.pending.items()):
            assert end>=t
            if end==t:
                del self.pending[i,v];self.done[i].add(v)
                self.count[self.ass[i][v]]-=1;self.completed_count+=1
                completed.append((i,v));self.offer(i,t)
        for i,end in list(self.back.items()):
            assert end>=t
            if end==t:
                self.active.remove(i);del self.back[i]
        return completed
    def read(self,row):
        completed=self.arrive(row['t'],row['new'])
        assert sorted(self.active)==row['active'] and self.tail==row['tail'] and self.count==row['count']
        assert sorted(self.ready)==[tuple(k) for k in row['ready']]
        assert maskbits(self.count)==row['core_bits'] and self.scheduled_count==row['step']
        assert row['wait']==bool(any(self.count) or not self.ready or min(self.count)>=2)
        legal=keyset(self.ready,self.count)
        assert row['policy']==row['base']
        if row['policy'] is None:assert not legal and row['wait']
        else:assert tuple(row['policy']) in legal
        return legal,completed
    def dispatch(self,row):
        if row['policy'] is None:return
        i,u,q=row['policy'];j=self.jobs[i]
        assert (i,u) in self.ready and self.count[q]<2
        _,hi,_,_,back,_=times(self.hw,j,u,q,row['t'],self.tail,self.ass[i])
        self.tail[q]=self.pending[i,u]=hi;self.count[q]+=1;self.ass[i][u]=q
        self.scheduled_count+=1;del self.ready[i,u]
        if u==len(j['nodes'])-1:self.back[i]=hi+back
    def expand(self,row):
        graph=[]
        for i in sorted(self.active):
            graph.append(dict(i=i,job=self.jobs[i],scheduled=sorted(self.ass[i].items()),
                completed=sorted(self.done[i]),reserved=sorted((v,hi) for (b,v),hi in self.pending.items() if b==i)))
        return dict(**row,hw=self.hw,graph=graph,ready_since=[(*k,self.ready[k]) for k in sorted(self.ready)],
            actions=keyset(self.ready,self.count))
def context(snap):
    graph=snap['graph']
    return dict(hw=snap['hw'],jobs={r['i']:r['job'] for r in graph},ass={r['i']:dict(r['scheduled']) for r in graph},
        completed={r['i']:set(r['completed']) for r in graph},reserved={r['i']:dict(r['reserved']) for r in graph},
        since={(i,k):t for i,k,t in snap['ready_since']},ready=list(map(tuple,snap['ready'])),t=snap['t'],
        count=snap['count'],tail=snap['tail'])
