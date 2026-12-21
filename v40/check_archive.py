"""Verify artifact hashes and independently replay the two held-out series offline."""
from io40 import *
from audit import replay
def main():
    assert __debug__ and sha(REPO/P['source'])==P['sha']
    base=HERE/'runs'
    outputs=0
    for name in ['checks',*P['arms'],'lock','test','stats','split']:
        meta=read(base/name/'run.json')
        assert meta['status']=='passed' and meta['protocol']==sha(HERE/'protocol.json')
        for k,v in meta['files'].items():
            assert sha(base/name/k)==v,(name,k)
            outputs+=1
    print('Verified',outputs,'run artifacts and E2 source')
    for dataset,expected in [('test',1176),('split',96)]:
        prev=None;maxerr=0;count=0
        for row in lines(base/dataset/'traces.jsonl'):
            key=(row.get('case','S0'),row['index'])
            if key!=prev:
                d=make(*key);prev=key
            maxerr=max(maxerr,replay(d,row))
            count+=1
        assert count==expected
        print(dataset,count,'independent replays. Largest error',maxerr)
if __name__=='__main__':main()
