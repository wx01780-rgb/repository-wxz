"""Sole entry point. No inference/training or loading of old policies."""
import argparse,datetime,traceback,subprocess
from validate import *
from preflight import tests
def now():return datetime.datetime.now().astimezone().isoformat()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['test','quick','validate','summarize'])
    parser.add_argument('output',type=Path)
    parser.add_argument('--workers',type=int,default=4)
    args=parser.parse_args()
    if args.mode=='summarize':
        from evaluate_results import summarize
        summarize(args.output);return
    if not __debug__:raise RuntimeError('Assertions required')
    assert sha(next((HERE/'spec').glob('*.docx')))==C['docx_sha256']
    path=args.output.resolve();path.mkdir(exist_ok=False,parents=True)
    commit=None
    if (HERE.parent/'.git').exists():
        commit=subprocess.check_output(['git','-C',str(HERE),'rev-parse','HEAD'],text=True).strip()
    meta=dict(start=now(),python=sys.version,numpy=np.__version__,host=platform.platform(),model_training=False,
        source_commit=commit,code_sha={f.name:sha(f) for f in sorted(HERE.glob('*.py'))},seed=42,settings=sha(HERE/'settings.json'),
        parameters=C['xlsx_sha256'],mode=args.mode,workers=args.workers)
    save(path/'run.json',meta)
    try:
        meta['tests']=tests(path);save(path/'run.json',meta)
        if args.mode=='quick':batch(path/'dynamic','quick',1)
        if args.mode=='validate':
            batch(path/'isolated','isolated',args.workers)
            batch(path/'dynamic','dynamic',args.workers)
        meta['execution']='complete'
    except BaseException:
        meta.update(execution='error',error=traceback.format_exc());raise
    finally:
        meta.update(finish=now())
        save(path/'run.json',meta)
    if args.mode=='validate' and (HERE/'evaluate_results.py').exists():
        from evaluate_results import summarize
        summarize(path)
if __name__=='__main__':main()
