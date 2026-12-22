"""Reproduce the locked design, then replay every archived transition. No new actions are searched."""
import tempfile,os,sys,shutil
from pathlib import Path
def prepare(r,src,d):
    # Recreate per-window audit and branch tables from their lossless concatenations.
    for name in ('audit','branches'):
        g={u:[] for u in r.U}
        for z in r.records(src/(name+'.csv')):g[z['uid']].append(z)
        for u,rows in g.items():r.table(d/'windows'/(u+'_'+name+'.csv'),rows)
    for z in r.records(src/'catalog.csv'):
        u=z['uid'];p=src/'traces'/(u+'.bin')
        assert r.sha(p)==z['actions']
        shutil.copyfile(p,d/'traces'/p.name)
        for k in ('size','n'):z[k]=int(z[k])
        r.save(d/'windows'/(u+'.json'),z)
def replay(src,w):
    from review51 import check
    check(src)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)/'results'
        os.environ['OUT51']=str(d);os.environ['IN51']=str(src.parent/'frozen')
        import run51 as r
        r.plan(w)
        for f,h in r.read(src/'plan.json')['files'].items():assert r.sha(d/f)==h,f
        prepare(r,src,d)
        r.run('replay',w)
        print('PASS all baseline and intervention histories')
if __name__=='__main__':replay(Path(sys.argv[1]).resolve(),int(sys.argv[2]))
