"""Extract business and predecessor witnesses from existing pairs only."""
from common import *
from expand import unpack_pair
from archive import NAMES,BUS
def main(w,o):
    ch={r['bid']:r for r in rows(o/'A4_chain.csv')}
    examples=[r for r in rows(o/'cases.csv') if r['bid']]
    strict=[r for r in rows(o/'blocker_paths.csv') if r['status']=='strict']
    nodes=[];jobs=[];arcs=[]
    for bid in sorted(set(r['bid'] for r in examples+strict)):
        (n,e,b,c),(m,ee,y,cc)=unpack_pair(w/'records',bid)
        h=ch[bid];t=float(h['t']);i=int(h['target']);source=int(h['source'])
        take=defaultdict(set)
        take[i].add('target');take[source].add('base_action_job')
        for p in [r for r in strict if r['bid']==bid]:
            j=int(p['job']);take[j].add('strict')
            check(y[j,2]-b[j,2],float(p['dqueue']))
            check(y[j,10]-b[j,10],float(p['dJ']))
        for name,mask in [('arrived',b[:,1]<=t),('future',b[:,1]>t)]:
            mask[i]=False;q=np.flatnonzero(mask)
            if len(q):take[q[np.argmax(np.abs(y[q,10]-b[q,10]))]].add('largest_'+name)
        for p in [a for a in examples if a['bid']==bid]:
            for field in ('absorb_example','transfer_example'):
                if p[field]:take[int(p[field].split('/')[0])].add(field)
        for j,roles in sorted(take.items()):
            ident=dict(uid=h['uid'],sid=h['sid'],bid=bid,job=int(j),selection='|'.join(sorted(roles)),arrived=int(b[j,1]<=t))
            def pair(a0,a1,names):
                return {k+s:float(val) for k,v,z in zip(names,a0,a1) for s,val in [('_base',v),('_edit',z),('_delta',z-v)]}
            jobs.append(dict(**ident,**pair(b[j],y[j],BUS)))
            nn=n[n[:,0]==j];mm=m[m[:,0]==j]
            for v,z in zip(nn,mm,strict=True):
                u=int(v[1]);ix=np.flatnonzero((e[:,0]==j)&(e[:,1]==u))
                nodes.append(dict(**ident,node=u,**pair(v,z,NAMES),return_base=b[j,2]-v[6] if u==len(nn)-1 else '',
                   return_edit=y[j,2]-z[6] if u==len(nn)-1 else '',max_base='|'.join(str(int(e[l,2])) for l in ix if e[l,2]>=0 and nn[int(e[l,2]),6]==v[11]),
                   max_edit='|'.join(str(int(e[l,2])) for l in ix if e[l,2]>=0 and mm[int(e[l,2]),6]==z[11])))
                for l in ix:
                    p=int(e[l,2])
                    if p<0:continue
                    arcs.append(dict(**ident,node=u,parent=p,finish_base=nn[p,6],finish_edit=mm[p,6],d_parent=mm[p,6]-nn[p,6],
                       max_base=int(nn[p,6]==v[11]),max_edit=int(mm[p,6]==z[11]),parents=len(ix),d_ready=z[11]-v[11],
                       recv0=e[l,7],recv1=ee[l,7],d_input=z[4]-v[4],d_queue=z[7]-v[7],d_finish=z[6]-v[6]))
    for name,a in [('case_nodes',nodes),('case_arcs',arcs),('case_jobs',jobs)]:table(o/(name+'.csv'),a)
    print('witness jobs',len(jobs),'strict',[(j['bid'],j['arrived'],j['E_delta'],j['U_delta']) for j in jobs if 'strict' in j['selection']])
if __name__=='__main__':main(*setup_args())
