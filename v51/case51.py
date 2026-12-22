"""Read archived decisions and export the complete paired histories for a selected branch."""
import os,sys
from pathlib import Path
def export(src,bid,d):
    os.environ['IN51']=str(src.parent/'frozen');os.environ['OUT51']=str(src)
    import run51 as r
    items=r.locked()
    uid=bid[:7];assert uid in items
    n=next(i for i,(_,z) in enumerate(items[uid]) if z['bid']==bid)
    st,c=items[uid][n];x,ref=r.history(uid)
    code=r.decode(uid,x,len(items[uid]))[n]
    assert r.hashlib.sha256(code.tobytes()).hexdigest()==next(z['actions_sha'] for z in r.records(src/'audit.csv') if z['bid']==bid)
    jobs=r.input_jobs(uid)
    base=r.simulate(jobs,x,None,None)
    changed=r.reconstruct(uid,jobs,r.unpack(code).tolist(),st,c)
    k=int(st['step']);assert base.tasks[:k]==changed.tasks[:k]
    from engine import TASK_FIELDS,LINK_FIELDS,CLOCK_FIELDS
    d.mkdir(exist_ok=False,parents=True)
    for name,s in [('base',base),('alternative',changed)]:
        jj,p=r.proof(s,uid,uid if name=='base' else bid)
        other=next(z for z in r.records(src/('baseline_audit.csv' if name=='base' else 'audit.csv')) if z['bid']==p['bid'])
        assert all(str(v)==other[key] for key,v in p.items())
        r.table(d/(name+'_jobs.csv.gz'),jj)
        for f,a,fields in [('tasks',s.tasks,TASK_FIELDS),('clock',s.clock,CLOCK_FIELDS),('links',s.links,LINK_FIELDS)]:
            r.table(d/(name+'_'+f+'.csv.gz'),a,fields)
        r.save(d/(name+'_audit.json'),p)
    print(bid,len(changed.tasks),k,'PASS')
if __name__=='__main__':export(Path(sys.argv[1]).resolve(),sys.argv[2],Path(sys.argv[3]))
