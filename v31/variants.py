"""Only resource representation or pair waiting changes. Shared V3 Joint, train and Env remain untouched."""
from shared import *
from torch import nn
from torch.nn import functional as F
from source.network import pooling
MODES={'E0':('base',False),'E2':('base',True),'E3':('res',False),'E4':('cat',False),
       'E5':('gate',False),'E6':('v2',False),'E23':('res',True),'E24':('cat',True),
       'E25':('gate',True),'E26':('v2',True)}
class Dynamic(nn.Module):
    """Edge-conditioned GATv2 variant: vector LeakyReLU then projection; original edge score retained as additive bias."""
    def __init__(self,layer):
        super().__init__()
        self.W=layer.W;self.edge=layer.edge;self.r=layer.r;self.d=layer.d;self.last=layer.last
        self.query=nn.Linear(self.W.in_features,self.W.out_features,bias=False)
        self.a=nn.Parameter(layer.A[0].detach().clone())
    def forward(self,x,adj,mask,raw):
        b,n,_=x.shape
        def project(w):return w(x).reshape(b,n,self.r,self.d).transpose(1,2)
        k=project(self.W);q=project(self.query)
        scores=(F.leaky_relu(q[:,:,:,None,:]+k[:,:,None,:,:],.2)*self.a[None,:,None,None,:]).sum(-1)
        edge=mask.transpose(1,2)[:,None]@(self.edge(raw).transpose(1,2).unsqueeze(-1)*mask[:,None])
        prob=(scores+edge).masked_fill(~adj[:,None],-1e9).softmax(-1)
        v=prob@k
        return F.elu(v.mean(1) if self.last else v.transpose(1,2).reshape(b,n,-1))

class Variant(Joint):
    def __init__(self,code):
        super().__init__()
        self.code=code;self.mode,self.wait=MODES[code]
        # Start every arm's sampling at the RNG state immediately after the common V3 initialization.
        with torch.random.fork_rng(devices=[]):
            if self.mode=='v2':
                self.c1=Dynamic(self.c1);self.c2=Dynamic(self.c2)
            if self.mode in ('res','gate'):
                self.raw=nn.Linear(9,16,bias=False)
            if self.mode=='gate':self.gate=nn.Linear(32,16)
            extra=9*int(self.mode=='cat')+int(self.wait)
            if extra:
                old=self.actor[0]
                new=nn.Linear(72+extra,64)
                with torch.no_grad():
                    new.weight[:,:72].copy_(old.weight);new.bias.copy_(old.bias)
                    new.weight[:,72:].zero_()
                self.actor[0]=new
    def encode(self,batch):
        x,y,g,h,mask,p,ids,r=batch
        task=self.t2(self.t1(x,g),g)
        avg=(mask.transpose(1,2)@task)/mask.sum(1).clamp_min(1).unsqueeze(-1)
        c1=self.c1(torch.cat((y,avg),-1),h,mask,x)
        c2=self.c2(c1,h,mask,x)
        core=c2
        if self.mode=='res':core=c2+self.raw(y)
        if self.mode=='gate':
            v=self.raw(y)
            gate=torch.sigmoid(self.gate(torch.cat([c2,v],-1)))
            core=gate*c2+(1-gate)*v
        return task,c1,c2,core
    def forward(self,batch):
        if self.code=='E0':return super().forward(batch)
        x,y,g,h,mask,p,ids,r=batch
        b,i,q,j=ids
        task,c1,c2,core=self.encode(batch)
        glob=torch.cat((pooling(task,g),pooling(core,h)),-1)
        inputs=[task[b,i],core[b,q],p[:,:8],glob[b]]
        if self.mode=='cat':inputs.append(y[b,q])
        if self.wait:inputs.append(p[:,8:9])
        score=self.actor(torch.cat(inputs,-1)).flatten()
        logits=x.new_full((len(x),r),-torch.inf)
        logits[b,j]=score
        return logits,self.critic(glob).flatten()

def state(s,net):
    z=observe(s)
    if not net.wait:return z
    i,q=z[-2:]
    ready=np.maximum(s.rt[i]+s.d.up[i,q],s.delay[i,q])
    wait=np.maximum(0.,s.free[q]-ready)
    return (*z[:5],np.column_stack([z[5],wait.astype(np.float32)]),*z[6:])

def predict(net,s,training=False,tie=False):
    z=state(s,net)
    if not tie:
        a,lp,v=sample(net,z,training)
    else:
        assert not training and net.code=='E0'
        with torch.no_grad():
            logits,val=net(net.batch([z]))
            l=logits[0].log_softmax(0);a=int(l.argmax())
            i,q=z[-2][a],z[-1][a]
            ids=np.where((z[-2]==i)&(s.d.dev[z[-1]]==s.d.dev[q])&(l.numpy()==float(l[a])))[0]
            a=min(ids,key=lambda j:s.plan(i,z[-1][j])[0])
            lp=float(l[a]);v=float(val[0])
    return z,int(a),lp,v

def roll(d,net,training=False,tie=False):
    s=Env(d);buf=[];R=0.;D=0.;t=time.perf_counter()
    while not s.done:
        z,a,lp,v=predict(net,s,training,tie)
        i,q=int(z[-2][a]),int(z[-1][a])
        dr=s.step(i,q)
        D+=dr*C['gamma']**(s.selected-1);R+=dr
        if training:buf.append((z,a,lp,v,dr))
    score=s.objective()
    assert abs(score['initial']-score['cost']-R)<1e-7
    return buf,dict(**score,input_sha=d.digest,reward=R,discounted=D,seconds=time.perf_counter()-t,
                    actions=[[r[0],r[1]] for r in s.record])

def load(code):
    if code=='E1':code='E0'
    path=HERE/'runs'/code
    result=read(path/'summary.json')
    p=path/result['selected']
    assert sha(p)==result['selected_sha']
    ck=torch.load(p,weights_only=True,map_location='cpu')
    assert ck['code']==code and ck['commit']==result['commit']
    net=Variant(code)
    net.load_state_dict(ck['model'])
    return net.eval()
