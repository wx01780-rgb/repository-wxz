"""Compare independent quick-test outputs with archived S0_0000. Invocation recorded in README."""
from files import *
import sys
def compare(ref,repeated):
    assert records(ref/'checks.csv')==records(repeated/'checks.csv')
    a=ref/'dynamic/S0_0000';b=repeated/'dynamic/S0_0000'
    result=dict(hand_checks=len(records(ref/'checks.csv')),input_sha=sha(a/'instance.json.gz'),rules={})
    assert sha(a/'instance.json.gz')==sha(b/'instance.json.gz')
    for m in ['EDF','EFT']:
        saved=read(a/m/'audit.json');other=read(b/m/'audit.json')
        assert {k:v for k,v in saved.items() if k!='decision_ns_mean'}=={k:v for k,v in other.items() if k!='decision_ns_mean'}
        for name in ['jobs.csv.gz','links.csv.gz','clock.csv.gz']:
            assert sha(a/m/name)==sha(b/m/name)
        x=numeric(a/m/'tasks.csv.gz');y=numeric(b/m/'tasks.csv.gz')
        assert [u[:-1] for u in x]==[u[:-1] for u in y]
        result['rules'][m]=dict(allocations=len(x),J=other['J'],jobs=other['n'],links=other['transfers'],
            jobs_hash=sha(b/m/'jobs.csv.gz'),actions_exact=True,links_exact=True,clock_exact=True)
    return result
if __name__=='__main__':
    x=compare(Path(sys.argv[1]),Path(sys.argv[2]))
    if len(sys.argv)>3:save(Path(sys.argv[3]),x)
    print(json.dumps(x))
