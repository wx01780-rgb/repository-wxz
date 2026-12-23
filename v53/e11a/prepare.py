"""Verify published inputs and create an ID-only manifest before running any trajectory."""
from common import *
import shutil,subprocess,zipfile,importlib.metadata
def main(w,out,archive,review,manual,model):
    gen=np.random.default_rng(42)
    assert [gen.choice(range(4003,4024),6,replace=False).tolist() for _ in range(4)]==P['sample']
    assert sha(archive)==P['v51'] and sha(review)==P['v42']
    assert sha(model)==load(ROOT/'v53/e1/protocol.json')['model_sha256']
    assert sha(manual)=='3c9ff4cf89c1b5308fbf8ec011b9b379021dc3aa03c49e67c4f522e1adc88da7'
    out.mkdir(parents=True,exist_ok=True);rt=w/'runtime';rt.mkdir(parents=True,exist_ok=False)
    (w/'inputs').mkdir(exist_ok=True)
    assert shutil.disk_usage(w).free>=12*2**30
    for f,col in [(E/'evidence_sha256.csv','file'),(E.parent/'e0/evidence_sha256.csv','path')]:
        for z in rows(f):
            name=z[col]
            if '/snapshots/' in name and Path(name).name.split('.')[0] not in U:continue
            assert sha(ROOT/name)==z['sha256'],name
    for p in [E/'E1实验报告.md',E/'E1实验协议.md',E.parent/'e0/E0审查报告.md',model,manual]:
        assert len(p.read_text('utf-8-sig'))>1000
    files=[]
    with zipfile.ZipFile(archive) as z:
        prefix='HGAT_V51/'
        checks={s.split('  ',1)[1]:s[:64] for s in z.read(prefix+'SHA256SUMS.txt').decode('utf-8-sig').splitlines()}
        inputs=load(E/'data/source.json')
        assert inputs['V51']==sha(archive) and inputs['V42']==sha(review)
        for f in rows(E/'data/inputs.csv')+[dict(path='results/baseline_audit.csv',sha256=checks['results/baseline_audit.csv'],origin='V5.1')]:
            k=f['path']
            if f['origin']!='V5.1':continue
            if any(x in k for x in ['inputs/','G2/','traces/']) and not any(u in k for u in U):continue
            p=rt/k
            assert p.resolve().is_relative_to(rt.resolve())
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(prefix+k))
            assert sha(p)==checks[k]==f['sha256']
            if k.endswith('.py'):assert sha(ROOT/k)==sha(p)
            files.append(f)
    subprocess.run([sys.executable,str(rt/'v43/restore_specs.py'),str(review)],check=True)
    for ext in ['xlsx','docx']:
        f=next((rt/'v41/spec').glob('*.'+ext));assert sha(f)==load(rt/'v41/settings.json')[ext+'_sha256']
        files.append(dict(path=f.relative_to(rt).as_posix(),sha256=sha(f),origin='V4.2'))
    table(out/'runtime_hashes.csv',files)
    hist=rt/'results';data=E/'data'
    assert sha(hist/'branches.csv')==sha(ROOT/'results/v5.1/branches.csv')
    def filt(p,by='uid'):return [z for z in rows(p) if z[by][:7] in U]
    win=filt(data/'windows.csv')
    assert len(win)==24 and all(x['usage']=='sixfold' for x in win)
    ss=filt(data/'states.csv');st=group(ss,'uid');assert len(ss)==240
    old={x['sid']:x for x in filt(hist/'states.csv')}
    labels={x['bid']:x for x in filt(data/'labels.csv')}
    feats={x['bid']:x for x in filt(data/'features.csv')}
    pools={x['bid']:x for x in filt(data/'pool.csv','sid') if x['bid']}
    previous={x['bid']:x for x in filt(hist/'audit.csv')}
    baseline={x['uid']:x for x in filt(hist/'baseline_audit.csv')}
    choices=filt(E/'analysis/choices.csv')
    assert len(choices)==240*28 and all(not x['bid'] or x['bid'] in labels for x in choices)
    source=group(filt(hist/'branches.csv'),'uid')
    assert len(previous)==len(labels)==len(feats)==len(pools)==sum(map(len,source.values()))<=2880
    manifest=[];scope=[]
    for u in U:
        order=sorted(st[u],key=lambda z:int(z['step']));assert len(order)==10
        sid={s['sid']:i+1 for i,s in enumerate(order)}
        packet=[]
        for row in source[u]:
            b=row['bid'];h=row['sid'];z=old[h];i=sid[h]
            orig=tuple(int(z['base_'+k]) for k in ['job','node','core'])
            a=act(row);assert a!=orig and label(a)==labels[b]['aid']==feats[b]['aid']==pools[b]['aid']
            assert row['trace']==previous[b]['actions_sha']==labels[b]['actions_sha']
            assert all(v['sid']==h for v in [labels[b],feats[b],pools[b]])
            phase='pilot' if U[u]==1 and i==1 else 'remaining'
            m=dict(**key(u),draw=U[u],state_order=i,phase=phase,sid=h,bid=b,step=z['step'],t=z['time'],
                base=label(orig),alternative=label(a),change='R' if orig[:2]==a[:2] else 'T' if orig[2]==a[2] else 'J',
                snap_sha=order[i-1]['snap_sha'],actions_sha=row['trace'])
            manifest.append(m)
            packet.append(dict(m=m,c=row,st=z,e1=labels[b],proof=previous[b]))
        assert all(sum(x['m']['sid']==s['sid'] for x in packet)==int(s['searched']) for s in order)
        dump(w/'inputs'/(u+'.json'),dict(baseline=baseline[u],branches=packet))
        scope.append(dict(**key(u),draw=U[u],states=len(order),alternatives=len(packet),pilot=sum(x['m']['phase']=='pilot' for x in packet),
                          input_sha=baseline[u]['input'],packet_sha=sha(w/'inputs'/(u+'.json'))))
    assert len({m['bid'] for m in manifest})==len(manifest) and len({z['input_sha'] for z in scope})==24
    table(out/'sample_manifest.csv',manifest);table(out/'windows.csv',scope)
    runtime=dict(python=platform.python_version(),numpy=np.__version__,os=platform.platform(),cpu=platform.processor(),logical=os.cpu_count(),ram_GiB=number(),
                 disk_free_GiB=round(shutil.disk_usage(w).free/2**30,2),seed=42,workers=8,assertions=__debug__,manual=sha(manual),M02=sha(model),
                 e1_check=sha(E/'evidence_sha256.csv'),e0_check=sha(E.parent/'e0/evidence_sha256.csv'),e1_protocol=sha(ROOT/'v53/e1/protocol.json'),
                 e1_report=sha(E/'E1实验报告.md'),e0_report=sha(E.parent/'e0/E0审查报告.md'),formal_choices=len(choices))
    dump(out/'environment.json',runtime)
    dump(out/'lock.json',{p.name:sha(p) for p in [V/'protocol.json',out/'sample_manifest.csv',out/'runtime_hashes.csv',out/'windows.csv']})
    log('LOCK 24 windows 240 states',len(manifest),'alternatives; pilot',sum(x['pilot'] for x in scope),'RAM GiB',number(),'input files',len(files))
if __name__=='__main__':main(*(Path(s).resolve() for s in sys.argv[1:]))
