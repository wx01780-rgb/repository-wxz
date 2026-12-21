"""Freeze the lowest-validation checkpoint per arm and validation-only candidate before any holdout scoring."""
from variants import *
from cases import holdout
from statistics import mean
from source.run import episode
def splitfile():
    choices=[p for p in (HERE/'runs').glob('checks*') if read(p/'run.json')['status']=='passed']
    assert len(choices)==1
    return choices[0]/'holdout.csv'
def main(out,info):
    frozen=[];curve=[];blocks=[];checks=[]
    inputs=list(csv.DictReader(splitfile().open(encoding='utf-8-sig')))
    assert len(inputs)==30 and all(r['input_sha']==holdout(k).digest for k,r in enumerate(inputs))
    orig=lines(ROOT/'results/training'/TAG/'episodes.jsonl')
    original_val=lines(ROOT/'results/training'/TAG/'validation.jsonl')
    val_rows=[]
    for code in MODES:
        part=HERE/'runs'/code
        runinfo=read(part/'run.json')
        assert runinfo['status']=='passed'
        for f,h in runinfo['files'].items():assert sha(part/f)==h
        for f,h in runinfo['source'].items():
            if f in ('shared.py','variants.py','train31.py'):assert sha(HERE/f)==h
        a=read(part/'summary.json');net=load(code)
        g=lines(part/'episodes.jsonl');v=lines(part/'validation.jsonl')
        assert len(g)==500 and len(v)==11
        assert len(list(part.glob('*.pt')))==11
        for k,r in enumerate(g):
            assert r['input_sha']==orig[k]['input_sha'] and r['step']==4*(k+1)
            assert len(r['detail'])==4 and np.isfinite(r['detail']).all()
            assert r['commit']==a['commit'] and r['seed']==42 and abs(r['reward']+r['cost']-r['initial'])<1e-7
        if code=='E0':
            assert all(r['actions']==orig[k]['actions'] for k,r in enumerate(g))
            assert all(abs(r['mean']-original_val[k]['mean'])<1e-7 for k,r in enumerate(v))
        for r in v:
            assert abs(np.mean([q['cost'] for q in r['records']])-r['mean'])<1e-7
            curve.append(dict(code=code,step=r['step'],cost=r['mean']))
        for k in range(0,500,50):
            rows=g[k:k+50]
            blocks.append(dict(code=code,first=k+1,last=k+50,**{key:mean(r[key] for r in rows) for key in
                ('cost','reward','delay','energy','grad_norm','loss','actor','critic','entropy','approx_kl','clipfrac')}))
        choose=min(v[1:],key=lambda r:(r['mean'],r['step']))
        assert choose['step']==a['selected_step'] and choose['mean']==a['best']
        frozen.append(dict(code=code,training_commit=a['commit'],step=a['selected_step'],mean=a['best'],sha=a['selected_sha'],
                       parameters=a['parameters'],train_seconds=a['wall_s']))
        for k,r in enumerate(choose['records']):
            val_rows.append(dict(code=code,instance=k,cost=r['cost'],delay=r['delay'],energy=r['energy']))
        for p in sorted(part.glob('*.pt')):
            ck=torch.load(p,weights_only=True,map_location='cpu')
            assert ck['commit']==a['commit'] and ck['code']==code and ck['seed']==42
            assert ck['step']==int(p.stem[7:]) and ck['config_sha']==ORIG['config_sha']
            net.load_state_dict(ck['model'])
            assert all(torch.isfinite(x).all() for x in net.parameters())
            checks.append(dict(code=code,checkpoint=p.name,sha=sha(p),step=ck['step'],commit_of_training=a['commit']))
    net=load('E0')
    alt=[]
    for k in range(5):
        row=roll(Instance('val',k),net,tie=True)[1]
        alt.append(row)
        val_rows.append(dict(code='E1',instance=k,cost=row['cost'],delay=row['delay'],energy=row['energy']))
    frozen.insert(1,dict(frozen[0],code='E1',mean=np.mean([r['cost'] for r in alt]),train_seconds=0.))
    save(out/'E1_validation.json',dict(records=alt))
    table(out/'models.csv',frozen);table(out/'checkpoints.csv',checks);table(out/'curves.csv',curve)
    table(out/'blocks.csv',blocks);table(out/'selected_validation.csv',val_rows)
    best=min(frozen,key=lambda r:r['mean'])
    return dict(validation_choice=best['code'],best_cost=best['mean'],sha_inputs=sha(splitfile()),models=frozen,
        updates=20000,episodes=5000,weights=len(checks),original_500_matched=True)
if __name__=='__main__':run('lock',main)
