from workload import *
import csv,io
from contextlib import contextmanager
@contextmanager
def stream(p,mode):
    if p.suffix=='.gz':
        with p.open(mode+'b') as raw:
            with gzip.GzipFile(filename='',mode=mode+'b',fileobj=raw,mtime=0,compresslevel=2) as g:
                with io.TextIOWrapper(g,encoding='utf-8-sig',newline='') as t:yield t
    else:
        with p.open(mode,encoding='utf-8-sig',newline='') as f:yield f
def table(path,rows,fields=None):
    with stream(path,'w') as f:
        if fields:
            w=csv.writer(f);w.writerow(fields);w.writerows(rows)
        else:
            w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
def records(path):
    with stream(path,'r') as f:return list(csv.DictReader(f))
def numeric(path):
    with stream(path,'r') as f:
        r=csv.reader(f);next(r)
        return [tuple(map(float,row)) for row in r]
