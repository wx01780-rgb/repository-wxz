"""Audit frozen line numbers and protect the release boundary with a pre-arrival access guard."""
from common import *
import ast
from record import capture,visible
from features import FORBIDDEN
class ActiveOnly:
    def __init__(self,s):self.s=s;self.hits=[]
    def __getitem__(self,i):
        assert i in self.s.active
        j=self.s.jobs[i]
        assert j['at']<=self.s.t
        self.hits.append(i)
        bad={key:object() for key in FORBIDDEN}
        return {**j,**bad,'nodes':[{**z,**bad} for z in j['nodes']]}
class Guard:
    def __init__(self,s):
        self.jobs=ActiveOnly(s)
        self.t=s.t;self.active=s.active;self.count=s.count;self.tail=s.tail;self.ready=s.ready
        self.flag=s.can_wait()
    def can_wait(self):return self.flag
    def __getattr__(self,k):raise AssertionError(k)
def check():
    verify();sources=[]
    for z in rows(OUT/'runtime_hashes.csv'):
        p=RT/z['file']
        if p.suffix!='.py':continue
        st=ast.parse(p.read_text('utf-8-sig'))
        for f in ast.walk(st):
            if not isinstance(f,ast.FunctionDef):continue
            sources.append(dict(source=z['file'],function=f.name,start=f.lineno,end=f.end_lineno,sha256=z['sha256']))
    table(OUT/'source_map.csv',sources)
    checks=[]
    for z in plan:
        uid=z['uid'];s=r.Environment(r.input_jobs(uid));k=0
        while not s.terminal:
            a=s.choose('EDF')
            if a and k==int(z['step']):break
            s.step(a);k+=int(a is not None)
        g=Guard(s)
        # Emulate a new recorder attached with no prior cache. Read every active descriptor.
        payload=capture(g,uid,len(s.inc),k,set(),a,a)
        assert payload==capture(s,uid,len(s.inc),k,set(),a,a)
        assert set(g.jobs.hits)==s.active
        snap=load(OUT/'snapshots'/(uid+'.json'))
        assert json.loads(payload)['new']==[[v['i'],v['job']] for v in snap['graph']]
        checks.append(dict(uid=uid,active=len(s.active),reads=len(g.jobs.hits),outside=0,
            after_fields=0,poison_unchanged=True,sha256=digest(payload),status='PASS'))
    table(OUT/'guard.csv',checks)
    print('PASS guarded descriptors',sum(x['reads'] for x in checks),'across',len(checks),'snapshots. Frozen function ranges',len(sources))
if __name__=='__main__':check()
