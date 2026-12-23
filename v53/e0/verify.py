"""Offline verifier for the delivered journal, paired traces, membership and feature tensors."""
from setup_e0 import *
from ledger import Ledger
from features import COLUMNS,FORBIDDEN
import collections,struct,zlib,gzip,ast
def check(out,raw):
    from collections import Counter
    from hashlib import sha256
    locked=load(out/'lock.json')
    assert locked['protocol']==sha(HERE/'protocol.json') and locked['plan']==sha(out/'plan.csv')
    assert locked['runtime']==sha(out/'runtime_hashes.csv')
    plan=rows(out/'plan.csv');assert [z['uid'] for z in plan]==U
    features=rows(out/'features_online.csv')
    assert list(features[0])==COLUMNS and not set(COLUMNS)&set(FORBIDDEN)
    assert np.array_equal(np.load(out/'features_online.npy',allow_pickle=False),np.asarray([[float(v) for v in row.values()] for row in features]))
    rec=rows(out/'快照一致性测试明细.csv');assert [z['uid'] for z in rec]==U
    tests=rows(out/'units.csv');assert all(x['status']=='PASS' for x in tests)
    assert Counter(x['group'] for x in tests)==dict(H1=10,H2=13)
    labels=rows(out/'labels_offline.csv');keys=rows(out/'row_keys.csv')
    def counts(rs):return Counter((z['uid'],z['sid'],z['aid']) for z in rs)
    assert counts(labels)==counts(keys) and len(counts(keys))==len(labels)==337
    assert list(range(337))==[int(t['row']) for t in keys]
    assert all(z['status']=='PASS' for z in rows(out/'dependencies.csv'))
    hist=[z for z in labels if z['v51_bid']]
    checks=[]
    for z,d,f in zip(plan,rec,rows(out/'poison.csv'),strict=True):
        u=z['uid'];sid=z['v51_sid'];part=CFG['part'][u[-4:]]
        ss=out/'snapshots'/(u+'.json');snap=load(ss)
        assert d['point_sha']==sha(ss) and d['features_sha']==f['base_sha'] and f['uid']==u and f['poison_unchanged']==z['actions']
        assert d['off_J']==d['on_J']==d['repeat_J'] and d['events']==d['exact_events'] and d['status']=='PASS'
        journal=raw/(u+'.journal.jsonl.gz')
        assert d['gzip_sha']==sha(journal)
        hasher=sha256();trajectory=[];total=0;event=-1
        with gzip.open(journal,'rb') as h:
            line=h.readline();hasher.update(line);book=Ledger(json.loads(line)['hw'])
            for event,line in enumerate(h):
                hasher.update(line);row=json.loads(line)
                assert row['uid']==u and row['event']==event
                legal,_=book.read(row);total+=len(legal)
                if event==snap['event']:
                    assert json.loads(json.dumps(book.expand(row)))==snap
                if row['policy'] is not None:trajectory.append(row['policy'])
                book.dispatch(row)
        assert hasher.hexdigest()==d['journal_sha'] and total==int(d['legal_pairs']) and event+1==int(d['events'])
        arr=np.asarray(trajectory,dtype='<u4')
        codes=(arr[:,0]<<16)|(arr[:,1]<<8)|arr[:,2]
        assert len(arr)==int(d['dispatch'])
        sub=[a for a in labels if a['uid']==u]
        assert len(sub)==len(snap['actions'])==int(z['actions'])
        assert set(x['aid'] for x in sub)=={'-'.join(map(str,a)) for a in snap['actions']}
        assert {x['part'] for x in sub}=={part}=={z['part']} and {x['sid'] for x in sub}=={sid}
        assert len({x['fork_sha'] for x in sub})==len({x['arrivals_sha'] for x in sub})==1
        attempts=[json.loads(line) for line in (raw/(u+'.attempts.jsonl')).read_bytes().splitlines()]
        assert len(attempts)==2*len(sub) and all(a['status']=='started' and b['status']=='PASS' and a['aid']==b['aid']==c['aid'] for a,b,c in zip(attempts[::2],attempts[1::2],sub,strict=True))
        assert sum(int(a['reference']) for a in sub)==1
        k=int(z['step']);assert snap['step']==k and snap['policy']==trajectory[k]
        with (raw/(u+'.actions.zlib')).open('rb') as h:
            for a in sub:
                assert a['status']=='PASS' and a['drained']==a['legal']=='1' and a['timeout']=='0'
                assert a['prefix_sha']==d['prefix_sha'] and a['input_sha']==d['input_sha'] and a['J0']==d['off_J']
                assert a['event']==d['event'] and a['t']==d['t'] and a['jobs']==d['jobs']
                assert a['J1']==a['J_repeat'] and a['deltaJ']==a['deltaJ_repeat']
                assert float(a['deltaJ'])==float(a['J1'])-float(a['J0'])
                assert h.tell()==int(a['offset'])
                buf=zlib.decompress(h.read(struct.unpack('<I',h.read(4))[0]))
                assert sha256(buf).hexdigest()==a['actions_sha']
                trace=np.frombuffer(buf,dtype='<u4')
                assert len(trace)==len(codes) and np.array_equal(trace[:k],codes[:k])
                act=int(trace[k])
                assert a['aid']==f'{act>>16}-{(act>>8)&255}-{act&255}'
                if a['reference']=='1':
                    assert np.array_equal(trace,codes) and float(a['deltaJ'])==0
                    assert all(a[key]==d[key] for key in ('jobs_sha','tasks_sha','links_sha','clock_sha'))
                if a['v51_bid']:
                    assert a['trace_match']=='1' and abs(-int(d['jobs'])*float(a['v51_delta_mean'])-float(a['deltaJ']))<=CFG['tolerance']['historical_abs']
            assert not h.read(1)
        checks.append(dict(uid=u,sid=sid,partition=part,events=d['events'],rows=len(sub),labels=len(sub),
          references=1,v51=sum(bool(a['v51_bid']) for a in sub),swapped=len(sub)-1,other_partitions=0,status='PASS'))
        print(u,part,'PASS journal, masks, keys, paired archives, historical conversions',len(sub),flush=True)
    assert len({a['input_sha'] for a in rec})==12 and len(hist)==144 and len({a['v51_bid'] for a in hist})==144
    table(out/'split_checks.csv',checks)
    def totals(key):return sum(int(z[key]) for z in rec)
    def largest(key,ds=labels):return max(abs(float(z[key])) for z in ds if z[key])
    summary=dict(windows=len(U),events=totals('events'),dispatch=totals('dispatch'),waits=totals('waits'),
        optional_wait=totals('optional_wait'),jobs=totals('jobs'),legal_pairs=totals('legal_pairs'),
        exact=totals('exact_events'),label_snapshots=len(rec),label_pairs=len(labels),non_reference=325,
        v51_matched=len(hist),conversion_abs_max=largest('conversion_error'),sum_abs_max=largest('sum_error'),
        base_abs_max=largest('deltaJ',[x for x in labels if x['reference']=='1']),reward_abs_max=largest('reward_error'),
        feature_abs_max=largest('feature_error',rec),max_s=largest('elapsed_s'),failures=sum(a['status']!='PASS' for a in labels),
        illegal=sum(a['legal']!='1' for a in labels),timeout=sum(int(a['timeout']) for a in labels),
        undrained=sum(a['drained']!='1' for a in labels),H1=len(rows(out/'h1_pairs.csv')),H2=len(rows(out/'h2_nodes.csv')),
        max_G=max(int(x['G']) for x in features),positive_G=sum(int(x['G'])>0 for x in features),
        partitions=dict(Counter(a['part'] for a in labels)),unit_tests=len(tests),columns=len(COLUMNS),
        splits_crossed=0,poison_unchanged=337,repeat_exact=337,window_ids=U)
    save(out/'metrics.json',summary)
    print('PASS',json.dumps(summary))
if __name__=='__main__':check(*map(Path,sys.argv[1:]))
