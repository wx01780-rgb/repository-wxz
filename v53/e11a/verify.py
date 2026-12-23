"""Read-only execution checks. Optionally check all eleven records ZIPs and each indexed block."""
from common import *
import zipfile
def verify(o,parts=None):
    for name,s in load(o/'lock.json').items():
        assert sha((V if name.endswith('.json') else o)/name)==s
    m=rows(o/'sample_manifest.csv');ids=[r['bid'] for r in m]
    assert len(ids)==len(set(ids))==2734 and len(group(m,'sid'))==240
    assert set(group(m,'uid'))==set(U)
    assert all(len(group(rs,'sid'))==10 for rs in group(m,'uid').values())
    assert max(map(len,group(m,'sid').values()))<=12
    a=rows(o/'replay_audit.csv');pilot=rows(o/'pilot_audit.csv')
    assert sha(o/'pilot_audit.csv')==load(o/'pilot_pass.json')['sha']
    assert len(a)==2758 and len(pilot)==52 and all(r in a for r in pilot)
    assert len({r['uid'] for r in a if r['bid']=='BASE'})==24
    assert [r['bid'] for r in a if r['bid']!='BASE']==ids
    for z in a:
        assert z['status']=='PASS' and all(z[k]=='1' for k in ('drained','recorder_exact','rng_exact','prefix_exact','legal_exact'))
    for uid,rs in group(a,'uid').items():
        assert len({(r['input_sha'],r['arrival_sha'],r['jobs'],r['nodes']) for r in rs})==1
    for k in ['A1_resource','A2_dag','A4_chain']:
        data=rows(o/(k+'.csv'));assert [r['bid'] for r in data]==ids
    d=group(rows(o/'A3_deadline.csv'),'bid')
    assert set(d)==set(ids)
    for r in data:
        j=float(r['deltaJ']);g=d[r['bid']]
        assert int(r['jobs'])==sum(float(t['n']) for t in g)
        check(j,-float(r['gain']));check(j,float(r['dJ_end']))
        check(j,float(r['target_dJ'])+float(r['other_dJ']))
        check(j,math.fsum(float(t[k]) for t in g for k in ['cT','cE','cU']))
        for name,tst in [('other',lambda t:t['role']!='target'),('source_only',lambda t:t['role']=='source'),
               ('arrived',lambda t:t['role']!='target' and t['arrival']=='arrived'),
               ('future',lambda t:t['role']!='target' and t['arrival']=='future')]:
            check(float(r[name+'_dJ']),math.fsum(float(t['dJ']) for t in g if tst(t)))
            check(float(r['abs_'+name]),math.fsum(float(t['absJ']) for t in g if tst(t)))
    masks=rows(o/'visibility_checks.csv')
    assert len(masks)==2974 and all(int(z['poison_invariant']) and int(z['unfinished'])==0 for z in masks)
    assert all(int(r['eligible_online'])+int(r['future_truth'])==1 for r in rows(o/'A5_observability.csv'))
    ci=rows(o/'intervals.csv')
    for l in ['S0','S1','S2','S3','S23','ALL']:
        for s in ['discovery','internal','all']:
            r={z['metric']:z for z in ci if z['load']==l and z['sample']==s}
            check(float(r['share_arrived']['mean'])+float(r['share_future']['mean']),1)
            for k in ['share_penalty','share_future','share_reordered','direct','strict','other_dJ']:assert int(r[k]['valid_B'])==10000
    blocks=rows(o/'event_trace_index.csv')
    expected={'records/'+z['uid']+'/'+z['block']+'/'+z['bid']+'.z':z for z in blocks}
    assert len(expected)==11032
    if parts:
        found=set();meta=0
        for p in rows(o/'archive_index.csv'):
            fp=parts/p['file'];assert sha(fp)==p['sha256'] and fp.stat().st_size==int(p['bytes'])
            with zipfile.ZipFile(fp) as z:
                for n in z.namelist():
                    blob=z.read(n)
                    if n.endswith('.json'):
                        rec=json.loads(blob)
                        for t in rec['blocks']:
                            assert t['sha256']==expected[n.rsplit('/',1)[0]+'/'+t['block']+'/'+rec['row']['bid']+'.z']['sha256']
                        meta+=1;continue
                    assert n not in found and digest(blob)==expected[n]['sha256'] and len(blob)==int(expected[n]['bytes'])
                    found.add(n)
        assert found==set(expected) and meta==len(a)
    maxima={k:max(abs(float(t[k])) for t in rs if t[k]) for rs in [a,data] for k in rs[0] if k.endswith('_error')}
    assert max(maxima.values())<=1e-8
    if (o/'evidence_sha256.csv').exists():
        for q in rows(o/'evidence_sha256.csv'):assert sha(ROOT/q['file'])==q['sha256'],q['file']
    return dict(execution='PASS',windows=24,states=240,edits=len(ids),baselines=24,pilot_included=len(pilot),branches_failed=0,
           indexed_blocks=len(blocks),archives_checked=bool(parts),max_abs_error=maxima,poison_checks=len(masks),
           detected_forbidden_reads=0,training=0,sealed_windows=0,independent_final_test=False,G2='待验证，未通过',E11B='未启动')
if __name__=='__main__':
    print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2]) if len(sys.argv)>2 else None),ensure_ascii=False))
