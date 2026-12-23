"""Expand one indexed pair without importing the simulation engine. Pass records directory, bid and fresh output directory."""
from common import *
from archive import *
def unpack_pair(records,bid):
    uid=bid[:7];assert uid in U
    root=records/uid
    rows0=load(root/'BASE.json');rows1=load(root/(bid+'.json'))
    assert rows1['row']['bid']==bid
    b=read_mats(root,'BASE',meta=rows0['blocks'])
    return b,read_mats(root,bid,b,rows1['blocks'])
def render(m):
    n,e,b,c=m;j=n[:,0].astype(int);first=np.flatnonzero(n[:,1]==0)
    x=[];y=[];z=[];events=[];pred=defaultdict(list);packets=defaultdict(list)
    for k,v in enumerate(e):
        i,u,p=map(int,v[:3]);dst=first[i]+u;src=first[i]+p
        if u>=0:packets[dst].append(k)
        if u>=0 and p>=0:pred[dst].append(src)
        y.append(dict(zip(EDGE,v),feedback=int(u<0),duration=v[7]-v[6],
           parent_finish=n[src,6] if u>=0 and p>=0 else '',max_parent=int(u>=0 and p>=0 and n[src,6]==n[dst,11]),
           max_input=int(u>=0 and v[7]==n[dst,4])))
    for k,v in enumerate(n):
        i,u,q=map(int,v[:3]);prev=int(v[14]);device=int(e[packets[k][0],4])
        x.append(dict(zip(NAMES,v),device=device,tail_after=v[6],count_after=int(v[13])+1,prior_job=int(j[prev]) if prev>=0 else '',
          prior_node=int(n[prev,1]) if prev>=0 else '',blocked=int(v[7]>0),ready_wait=v[3]-v[11],input_time=v[4]-v[3],
          compute=v[6]-v[5],feedback_time=b[i,2]-v[6] if k==len(n)-1 or j[k+1]!=i else '',
          critical_pred='|'.join(str(int(n[l,1])) for l in pred[k] if n[l,6]==v[11]),
          critical_input='|'.join(str(int(e[l,2])) for l in packets[k] if e[l,7]==v[4])))
        events.extend([(v[3],3,int(v[10]),0,'DISPATCH',i,u,q,v[3],-.2*(v[8]+v[9]),''),
                       (v[6],0,i,u,'FINISH',i,u,q,v[6],0.,'')])
    for v in b:
        i=int(v[0]);z.append(dict(zip(BUS,v),cT=2*v[7],cE=.2*v[8],cU=.4*v[5]*v[9]))
        events.extend([(v[1],2,i,-1,'ARRIVE',i,-1,'',v[1],0.,''),(v[2],1,i,-1,'BACK',i,-1,'',v[2],0.,'')])
    for k,(t,nxt,active,reward) in enumerate(c):events.append((t,4,k,0,'WAIT','','','',nxt,reward,int(active)))
    seq=[]
    for h,(t,_,_,_,kind,i,u,q,at,reward,active) in enumerate(sorted(events)):
        seq.append(dict(event=h,t=t,event_type=kind,job=i,node=u,core=q,until=at,reward=reward,active=active))
    check(-math.fsum(t['reward'] for t in seq),math.fsum(b[:,10]))
    return x,y,z,seq
def main(records,bid,out):
    b,c=unpack_pair(records,bid)
    out.mkdir(parents=True,exist_ok=False);ident=dict(uid=bid[:7],sid=bid.rsplit('_',1)[0],bid=bid)
    a0,a1=render(b),render(c)
    for name,L,R in zip(TYPES[:3],a0,a1):
        def pair(l,r):
            key={k:int(l[k]) for k in ['job','node','parent'] if k in l}
            assert all(l[k]==r[k] for k in key)
            row=dict(**ident,**key)
            for k in l:
                if k in key:continue
                row[k+'_base']=l[k];row[k+'_edit']=r[k]
                if not isinstance(l[k],str) and not isinstance(r[k],str):row['d_'+k]=r[k]-l[k]
            return row
        # Non-applicable values such as non-sink feedback do not receive a numeric delta.
        data=[pair(l,r) for l,r in zip(L,R,strict=True)]
        table(out/(name+'.csv'),data,dict.fromkeys(k for row in data for k in row))
    table(out/'event_trace.csv',[dict(**ident,trajectory=tag,**r) for tag,a in [('base',a0),('edit',a1)] for r in a[3]])
    log('PASS',bid,[len(t) for t in a0],[len(t) for t in a1])
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2],Path(sys.argv[3]))
