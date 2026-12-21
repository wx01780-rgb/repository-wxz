from io40 import *
import csv

def lock(out,meta):
    base=HERE/'runs'
    rows=[];common=None
    for arm in P['arms']:
        folder=base/arm
        cfg=read(folder/'run.json')
        assert cfg['status']=='passed' and cfg['protocol']==meta['protocol']
        assert all(sha(folder/k)==v for k,v in cfg['files'].items())
        val=lines(folder/'validation.jsonl')
        history=lines(folder/'episodes.jsonl')
        ids=[]
        for split,data,cycles in [('train',history,1),('val',val,len(P['validate_at']))]:
            a,b=P['split'][split]
            assert [r['index'] for r in data]==list(range(a,a+b))*cycles
            ids.extend((r['index'],r['input_sha']) for r in data)
            assert all(r['error']<1e-7 and r['commit']==cfg['commit'] for r in data)
        if common is None:common=ids
        assert ids==common
        val_J={ep:float(np.mean([r['J'] for r in val if r['episode']==ep])) for ep in P['validate_at'][1:]}
        ep=min(val_J,key=lambda e:(val_J[e],e))
        select=read(folder/'summary.json')['selected']
        assert select['episode']==ep and val_J[ep]==select['mean_J']
        assert sha(folder/select['filename'])==select['sha']
        rows.append(dict(**select,fit_commit=cfg['commit']))
    assert len({r['fit_commit'] for r in rows})==1
    csvout(out/'models.csv',rows)
    save(out/'selected.json',{r['arm']:r for r in rows})
    return dict(n=len(rows),matched_instances=len(set(common)),episodes={r['arm']:r['episode'] for r in rows})
if __name__=='__main__':start('lock',lock)
