"""Independent post-fit checks and prespecified effect summaries. No new model fitting."""
from core import *
from fit import forward,load_set
from analysis import bootstrap
import gzip,ast
def main(out,md):
    d=out/'data';fit=out/'fit';a=out/'analysis';p=validate(d)
    audit=read(d/'audit.json');assert audit['missing']==audit['held_out']==0
    assert set(folds())=={z['uid'] for z in rows(d/'windows.csv') if z['usage']=='sixfold'}
    assert len(set(z['input_sha'] for z in rows(d/'window_audit.csv')))==96
    ss=rows(d/'states.csv');states={z['sid']:z for z in ss}
    full={z['bid']:z for z in rows(d/'labels.csv')}
    pool=rows(d/'pool.csv');included={r['bid'] for r in pool if r['bid']}
    assert included==set(full) and len(included)==10915
    assert {z['sid'] for z in full.values()}==set(states)
    pop=grouped(pool,'sid');labels=grouped(full.values(),'sid')
    cv=folds();scope=[]
    for u in U:
        with gzip.open(d/'snapshots'/(u+'.jsonl.gz'),'rb') as stream:
            count=0
            for buf in stream:
                sn=json.loads(buf);count+=1
                sid=f"{u}_{sn['step']:05d}";z=states[sid]
                assert z['snap_sha']==digest(buf) and z['uid']==u
                assert all(g['job']['at']<=sn['t'] for g in sn['graph'])
                legal={'-'.join(map(str,x)) for x in sn['actions']}
                assert len(legal)==int(z['legal']) and z['base'] in legal
                assert all(c['aid'] in legal-{z['base']} for c in pop[sid])
                assert set(c['aid'] for c in labels[sid])=={q['aid'] for q in pop[sid] if q['bid']}
                assert abs(math.fsum(float(c['p_conditional']) for c in pop[sid])-int(z['searched']))<1e-10
                assert len(labels[sid])==int(z['searched'])
                for c in labels[sid]:
                    assert abs(float(c['action_sum'])-float(c['base_sum'])-float(c['deltaJ']))<1e-8
                    assert float(c['deltaJ'])==-int(c['jobs'])*float(c['v51_mean_gain'])
            assert count==10
    for s in ['S0','S1','S2','S3','S23','ALL']:
        for use in ['all','formal','excluded']:
            q=[z for z in ss if (s==z['uid'][:2] or s=='ALL' or (s=='S23' and z['uid'][1] in '23')) and
               (use=='all' or (z['uid'] in cv)==(use=='formal'))]
            eligible=sum(int(z['eligible']) for z in q);n=sum(int(z['searched']) for z in q)
            scope.append(dict(scope=s,usage=use,windows=len(q)//10,states=len(q),legal=sum(int(z['legal']) for z in q),
               eligible=eligible,labeled=n,unlabeled=eligible-n,pooled_coverage=n/eligible,
               full_coverage_states=sum(z['eligible']==z['searched'] for z in q),missing=0))
    table(a/'coverage.csv',scope)
    split=grouped(rows(fit/'splits.csv'),'outer');cases=[]
    for k,fold in split.items():
        r=grouped(fold,'role')
        assert len(fold)==len({x['uid'] for x in fold})==96
        assert [len(r[n]) for n in ['outer_test','inner_valid','inner_train','excluded']]==[14,14,56,12]
        for t in fold:
            u=t['uid'];j=int(k)
            expect='excluded' if u not in cv else 'outer_test' if cv[u]==j else 'inner_valid' if cv[u]==(j+1)%6 else 'inner_train'
            assert t['role']==expect and int(t['refit'])==int(expect in ['inner_valid','inner_train'])
        cases.append(dict(fold=k,inner_train=56,inner_valid=14,refit=70,outer=14,excluded=12,intersection=0,
            test_windows=' '.join(q['uid'] for q in r['outer_test']),status='PASS'))
    table(a/'fold_audit.csv',cases)
    names,meta,x,y,w=load_set(d,p)
    assert not set(names)&set(read(E0/'schema.json')['deny'])
    assert 'jobs' not in names and len(set(names))==13
    idx={v[2]:j for j,v in enumerate(meta)}
    preds=defaultdict(dict)
    for z in rows(fit/'oof.csv'):
        k=(z['model'],z['group'],int(z['fold']))
        assert z['bid'] not in preds[k] and cv[z['uid']]==k[2]
        preds[k][z['bid']]=float(z['pred_delta'])
    assert len(preds)==72 and sum(map(len,preds.values()))==114372
    auditweights=[];logrows=rows(fit/'fit_log.csv')
    assert len(logrows)==216 and len(rows(fit/'mlp_loss.csv'))==5760
    for z in logrows:
        if z['phase']!='refit':continue
        m,g,k=z['model'],z['group'],int(z['fold'])
        file=md/z['weight_file'];assert sha(file)==z['weight_sha']
        ct=[names.index(f) for b in p['groups'][g] for f in p['columns'][b]]
        test=[j for j,v in enumerate(meta) if v[4]==k];train=[j for j,v in enumerate(meta) if v[4]!=k]
        xx=x[:,ct]
        with np.load(file,allow_pickle=False) as ws:
            err=max(np.max(abs(ws['xmean']-np.average(xx[train],weights=w[train],axis=0))),
                    abs(ws['ymean'][0]-np.average(y[train],weights=w[train])))
            assert err<1e-9
        store=preds[m,g,k];assert len(store)==len(test)
        ref=[store[meta[j][2]] for j in test]
        diff=max(abs(forward(file,m,xx[test])-ref))
        assert diff<1e-8
        auditweights.append(dict(model=m,group=g,fold=k,fit_rows=len(train),test_rows=len(test),
           scaler_error=err,max_oof_error=diff,sha256=z['weight_sha'],status='PASS'))
    table(a/'weights_audit.csv',auditweights)
    rank=defaultdict(list)
    for q in rows(a/'ranking.csv'):
        h=(q['model'],q['group'],q['sid']);rank[h].append(q)
        assert float(q['pred_gain'])==-preds[q['model'],q['group'],int(q['fold'])][q['bid']]
        assert float(q['gain'])==-float(full[q['bid']]['deltaJ'])
    assert len(rank)==10080
    choices=rows(a/'choices.csv');rands={};group=defaultdict(list)
    for q in choices:
        key=(q['model'],q['group'],q['sid']);sid=q['sid'];r=q['policy'];gs=[-float(t['deltaJ']) for t in labels[sid]]
        assert q['uid'] in cv and int(q['fold'])==cv[q['uid']]
        if r in ['forced','gated']:
            alts=rank[key]
            assert {z['bid'] for z in alts}=={z['bid'] for z in labels[sid]}
            assert alts==sorted(alts,key=lambda t:(-float(t['pred_gain']),tuple(map(int,t['action'].split('-')))))
            top=alts[0];chosen=(r=='forced' or (q['gate']!='always_EDF' and float(top['pred_gain'])>float(q['gate'])))
            assert q['bid']==(top['bid'] if chosen else '')
        if r=='uniform_expectation':actual=math.fsum(gs)/len(gs)
        elif r=='oracle':actual=max([0.]+gs)
        elif r=='EDF':actual=0.
        else:actual=-float(full[q['bid']]['deltaJ']) if q['bid'] else 0.
        assert actual==float(q['gain']) and float(q['regret'])==max([0.]+gs)-actual
        group[q['model'],q['group'],r,q['uid']].append(actual)
    assert len(group)==28*84 and all(len(z)==10 for z in group.values())
    for t in rows(a/'window_actions.csv'):
        assert abs(float(t['gain'])-np.mean(group[t['model'],t['group'],t['policy'],t['uid']]))<1e-9
    # Separate descriptive checks after the prespecified analysis, never used for model choice.
    extra=[]
    for scope in p['aggregate']:
        us=sorted(u for u in cv if scope in [u[:2],'ALL'] or (scope=='S23' and u[1] in '23'))
        wboot=bootstrap(us,p)
        def v(m,g,r):return np.asarray([np.mean(group[m,g,r,u]) for u in us])
        f=v('GBDT','G4','forced');h=v('GBDT','G4','gated')
        for what,ds in [('G4_forced_minus_uniform',f-v('reference','G0','uniform_expectation')),('G4_gated_minus_forced',h-f),
                      ('oracle_minus_G4_forced',v('reference','G0','oracle')-f)]:
            l,r=np.quantile(wboot@ds,[.025,.975])
            extra.append(dict(scope=scope,contrast=what,windows=len(us),estimate=ds.mean(),lo=l,hi=r,role='descriptive'))
    table(a/'supplement.csv',extra)
    v=read(a/'verdict.json')
    save(a/'qa.json',dict(execution=True,science=v['science'],leakage_findings=0,split_overlap=0,missing_rows=0,
        traced=10915,formal=9531,models=12,refits=72,windows=84,states=840,decision_rows=len(choices),
        weights_max_error=float(max(z['max_oof_error'] for z in auditweights)),fit_warnings=sum(bool(z['warnings']) for z in logrows)))
    log('PASS',read(a/'qa.json'))
if __name__=='__main__':main(*map(Path,sys.argv[1:]))
