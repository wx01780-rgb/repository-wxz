"""Run one workload offline from the extracted project; no Git checkout or training required."""
import argparse
from evaluate import METHODS,loadnet,trace_rows
from io40 import *
from agent import play,deterministic
from audit import replay

def run():
    ap=argparse.ArgumentParser(description='Replay aircraft-assembly compute schedules')
    ap.add_argument('--case',choices=list(P['scenarios']),default='S0')
    ap.add_argument('--index',type=int,default=630000)
    ap.add_argument('--method',choices=METHODS+['ALL'],default='ALL')
    ap.add_argument('--trace',type=Path,help='Optional new CSV path for task details')
    args=ap.parse_args()
    assert __debug__
    deterministic()
    d=make(args.case,args.index)
    methods=METHODS if args.method=='ALL' else [args.method]
    details=[]
    a,n=P['split']['test']
    ref={}
    if a<=args.index<a+n:
        with (HERE/'runs/test/traces.jsonl').open(encoding='utf8') as f:
            for line in f:
                row=json.loads(line)
                if row['index']==args.index and row['case']==args.case:ref[row['method']]=row
        assert len(ref)==len(METHODS)
    print(args.case,args.index,'jobs',d.m,'tasks',d.n,'cores',d.q)
    print('policy        cost    time_s     energy_J    late   replay')
    for m in methods:
        r,_=play(d,m,loadnet(m))
        err=replay(d,r)
        if ref:
            assert r['input_sha']==ref[m]['input_sha']
            assert [list(x) for x in r['actions']]==ref[m]['actions']
        print(f"{m:10} {r['J']:7.4f}   {r['T']:7.3f}   {r['E']:10.3f} {r['late']:7.1%}  {err:.2g}")
        details.extend(trace_rows(d,r))
    if ref:print('Saved decisions matched step for step.')
    if args.trace:
        with args.trace.open('x',encoding='utf-8-sig',newline='') as f:
            w=csv.DictWriter(f,fieldnames=details[0].keys())
            w.writeheader();w.writerows(details)
if __name__=='__main__':run()
