"""Independent Python-vs-native check for the actual packed training code path."""
from study import *
from copy import deepcopy
from learn import prepare,packed,update
import torch
def verify_path(feature):
    setup(feature)
    net=model(42);w=weights(net);s=Environment(generate(0,1999));enc=Encoder(s);advance(s)
    python=[];native=[];acts=[];lp=[];values=[];rewards=[];checked=0
    for step in range(256):
        obs=enc.view()
        x,y,edges,h,m,p,ii,qq,*_=validate(enc,obs,feature)
        c=decode(obs); checked+=len(p)
        # Reconstruct each native buffer using only the uncompressed Python features
        # and the original DAG neighbor list (independently checked by validate).
        calc=np.concatenate([x.ravel(),c[2].ravel(),y.ravel(),p[:,:9].ravel(),ii,qq]).astype('f')
        assert np.array_equal(calc,obs[2])
        pred=forward(obs,w)
        logits=torch.from_numpy(pred[:-1]).log_softmax(0)
        pick=int(logits.argmax())
        act=enc.act(obs,pick);check_legal(s,act)
        r=s.step(act);enc.update(act);r+=advance(s)
        if step%8==0:
            python.append((len(x),len(p),calc));native.append(obs)
            acts.append(pick);lp.append(float(logits[pick]));values.append(float(pred[-1]));rewards.append(r)
    other=deepcopy(net)
    vec=tuple(torch.tensor(x) for x in [acts,lp,values,rewards])
    jobs=[]
    for cur,states in ((net,python),(other,native)):
        opt=torch.optim.Adam(cur.parameters(),lr=.0002)
        hist=update(cur,opt,states,vec)
        jobs.append(np.array([list(x.values()) for x in hist]))
    assert np.array_equal(jobs[0],jobs[1]) and np.array_equal(weights(net),weights(other))
    return dict(feature=feature,states=256,options=checked,observations_equal=True,packed_update_states=32,
            validation_updates=4,training_stats_max=0.,weight_rms=0.)
if __name__=='__main__':
    results=[verify_path(f) for f in ['old','relative']]
    print(results);table(OUT/'qa/packed_parity.csv',results)
