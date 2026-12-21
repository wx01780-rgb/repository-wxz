"""Post-hoc scale and error concentration audit. No change to the policy or main readout."""
from statistics43 import *
def audit():
    stats=[]
    for arm in 'ABCD':
        rows=source('probe/'+arm+'/states')
        with np.load(ROOT/'probe'/arm/'representations.npz') as z:
            idx=z['state'];fit=A(rows,'index')[idx]<4016
            test=~fit;state=idx[test]
            y=center(np.column_stack([z['raw'][:,5].astype(float)*.2,z['actor'][:,72].astype(float)*.2]),idx)
            for layer in ['layer1','layer2']:
                x=center(z[layer].astype(float),idx)
                scale=x[fit].std(axis=0)
                shift=max(x[test].std(axis=0)/np.maximum(1e-12,scale))
                for method,factor in [('per_column',np.maximum(1e-12,scale)),('common',scale.max())]:
                    X=x/factor;v=X[fit]
                    coef=np.linalg.solve(v.T@v/len(v)+np.eye(v.shape[1])*1e-5,v.T@y[fit]/len(v))
                    residual=y[test]-X[test]@coef
                    for j,name in enumerate(['tail','wait']):
                        e=residual[:,j];t=y[test,j]
                        err=np.bincount(state,weights=e**2)
                        peak=rows[err.argmax()]
                        r2=1-(e@e)/(t@t)
                        if method=='per_column':
                            reference=subset(source('analysis/readout'),arm=arm,layer=layer,target=name)[0]
                            assert np.isclose(r2,float(reference['r2']),atol=1e-8)
                        stats.append(dict(arm=arm,layer=layer,method=method,target=name,r2=r2,
                            mae=abs(e).mean(),null_mae=abs(t).mean(),max_column_sd_ratio=shift,
                            peak_window=peak['index'],peak_step=peak['step'],peak_sse_share=err.max()/err.sum()))
    save('readout_scale_audit',stats)
if __name__=='__main__':audit()
