from core import *
def compare(ref,run):
    validate(run/'data');validate(ref/'data')
    # Timing and container metadata are not scientific parameters.
    skip={'fit_log.csv':{'train_s','prediction_us','weight_sha'},'metrics.csv':{'pred_us'},
        'state_errors.csv':{'prediction_us'},'weights_audit.csv':{'sha256'}}
    logrows=[]
    for folder in ['fit','analysis']:
        for p in sorted((run/folder).glob('*.csv')):
            q=ref/folder/p.name
            if p.name in skip:
                n=0
                for x,y in zip(rows(p),rows(q),strict=True):
                    assert all(x[k]==y[k] for k in x.keys()-skip[p.name]),(folder,p.name,n)
                    n+=1
            else:assert sha(p)==sha(q),p.name
            logrows.append(dict(file=folder+'/'+p.name,omitted=' '.join(sorted(skip.get(p.name,()))),status='PASS'))
    assert read(run/'analysis/verdict.json')==read(ref/'analysis/verdict.json')
    for name in ['actions.svg','contrasts.svg']:
        assert sha(run/'figures'/name)==sha(ref/'figures'/name)
    table(run/'reproduction.csv',logrows)
    log('PASS exact data lock and scientific replay',len(logrows),'tables; OOF predictions, gates, ranking, decisions and intervals matched')
if __name__=='__main__':compare(*map(Path,sys.argv[1:]))
