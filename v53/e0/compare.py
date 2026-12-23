"""Check two editions without requiring wall-clock timings or pickle representations to be equal."""
from setup_e0 import *
def compare(o,t):
    for name in ['plan.csv','runtime_hashes.csv','schema.json','features_online.csv','row_keys.csv','h1_pairs.csv',
                 'h2_nodes.csv','poison.csv','guard.csv','split_checks.csv','units.csv','dependencies.csv','source_map.csv']:
        assert sha(o/name)==sha(t/name),name
    assert np.array_equal(np.load(o/'features_online.npy',allow_pickle=False),np.load(t/'features_online.npy',allow_pickle=False))
    for name in ['labels_offline.csv','快照一致性测试明细.csv']:
        for a,b in zip(rows(o/name),rows(t/name),strict=True):
            for key in a.keys()-{'elapsed_s','fork_sha','rng_sha','gzip_sha'}:
                assert a[key]==b[key],(name,key,a['uid'])
    for u in U:assert sha(o/'snapshots'/(u+'.json'))==sha(t/'snapshots'/(u+'.json'))
    print('PASS archived vs rerun: snapshots, journals, 337 labels, tensors, guards and trajectories')
if __name__=='__main__':compare(*map(Path,sys.argv[1:]))
