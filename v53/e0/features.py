"""Build online-only evidence directly from snapshots. The offline join runs separately."""
from setup_e0 import *
from online import vector
from ledger import context
import copy,ast,math
COLUMNS='t_s priority limit_s deadline_s kind age_s core device rate tail_s count work comm_s proc_s back_s wait_hat_s left_s right_s eft_s energy_hat_J rivals G cp_work cp_fast_s R_hat_s eta_s slack_hat_s unfinished deadline_left_s eligible_n tail_offset_s ready_n'.split()
FORBIDDEN='actual_start actual_finish wait_actual completion_time tardiness final_cost deltaJ return episode_outcome decision_ns deltaU feedback J0 J1 final_J actual_wait reward done events tasks links_trace inc future_arrivals'.split()
def encode(x,a):
    y,edges,nodes=vector(x,a)
    y.update(deadline_left_s=y['deadline_s']-x['t'],eligible_n=sum(n<2 for n in x['count']),
             tail_offset_s=y['tail_s']-x['t'],ready_n=len(x['ready']))
    assert list(y)==COLUMNS
    return y,edges,nodes
def poison(s):
    bad={k:-1900123.75 for k in FORBIDDEN}
    fake=copy.deepcopy(s);fake.update(bad,policy=None,base=None,uid='perturbed',event=-1,step=-1)
    for g in fake['graph']:
        g.update(bad);g['job'].update(bad)
        for v in g['job']['nodes']:v.update(bad)
    x=context(fake);x.update(bad)
    return x
def dumps(x):return (json.dumps(x,separators=(',',':'),sort_keys=True,allow_nan=False)+'\n').encode()
def inspect_sources(out):
    assert not set(COLUMNS)&set(FORBIDDEN)
    result=[]
    for file in ['online.py','ledger.py','record.py','features.py']:
        root=ast.parse((HERE/file).read_text('utf8'))
        if file in ('online.py','ledger.py'):
            for st in ast.walk(root):
                if isinstance(st,ast.Import):assert [n.name for n in st.names]==['math']
                if isinstance(st,ast.ImportFrom):assert st.module=='online'
        for fn in ast.walk(root):
            if not isinstance(fn,ast.FunctionDef):continue
            if file=='record.py' and fn.name not in ['visible','capture','hardware']:continue
            if file=='features.py' and fn.name!='encode':continue
            reads=set();attrs=set();calls=set()
            for st in ast.walk(fn):
                if isinstance(st,ast.Subscript) and isinstance(st.ctx,ast.Load) and isinstance(st.slice,ast.Constant) and isinstance(st.slice.value,str):
                    reads.add(st.slice.value)
                if isinstance(st,ast.Attribute) and isinstance(st.value,ast.Name) and st.value.id=='s':
                    attrs.add(st.attr)
                if isinstance(st,ast.Call) and isinstance(st.func,ast.Name):calls.add(st.func.id)
            assert not reads.intersection(FORBIDDEN)
            assert attrs<={'active','t','jobs','ready','tail','count','can_wait'}
            assert not calls.intersection('open getattr eval exec globals locals __import__ vars input'.split())
            result.append(dict(file=file,function=fn.name,line=fn.lineno,keys=' '.join(sorted(reads)),
                               simulator_attrs=' '.join(sorted(attrs)),calls=' '.join(sorted(calls)),status='PASS'))
    table(out/'dependencies.csv',result)
    return len(result)
def verify_nodes(x,a,y,nodes):
    """Independent checks of the complete selected DAG, including all arcs and the barrier."""
    i,u,q=a;j=x['jobs'][i];hw=x['hw'];t=x['t'];speed=hw['speed'];src=j['src']
    def near(l,r):assert abs(l-r)<=CFG['tolerance']['feature_abs']
    def tau(m,n,v):
        if m==n:return 0.
        c=''.join(str(k) for k in sorted((hw['tier'][m],hw['tier'][n])))
        lag,rate=hw['links'][c];return lag+v/rate
    ds=[hw['dev'][r['q']] for r in nodes]
    ends=[]
    for v,r in enumerate(nodes):
        z=j['nodes'][v]
        assert r['unfinished']==sum(p not in x['completed'][i] for p,w in z['pred'])
        if v in x['completed'][i]:
            assert r['status']=='completed' and r['cp_work']==r['cp_fast_s']==r['R_hat_s']==0
            continue
        arcs=[(b,tau(ds[v],ds[b],w)) for b,vv in enumerate(j['nodes']) for p,w in vv['pred'] if p==v]
        assert len(arcs)==len(r['arcs_s'])
        for (b,c),(d,f) in zip(arcs,r['arcs_s'],strict=True):
            assert b==d>v;near(c,f)
        near(r['cp_work'],z['c']+max([nodes[b]['cp_work'] for b,c in arcs] or [0]))
        near(r['cp_fast_s'],r['cp_work']/max(speed))
        near(r['R_hat_s'],r['p_hat_s']+max([nodes[b]['R_hat_s']+c for b,c in arcs] or [0]))
        if r['status']=='reserved':
            near(r['end_hat_s'],x['reserved'][i][v]);near(r['p_hat_s'],min(z['c']/speed[ds[v]],r['end_hat_s']-t))
        else:
            assert x['count'][r['q']]<2
            inputs=[tau(ds[p],ds[v],w) for p,w in z['pred']] or [tau(src,ds[v],z['upload'])]
            near(r['release_hat_s'],max([t]+[nodes[p]['end_hat_s'] for p,w in z['pred'] if p not in x['completed'][i]]))
            near(r['in_hat_s'],max(inputs));near(r['p_hat_s'],z['c']/speed[ds[v]])
            near(r['end_hat_s'],r['left_hat_s']+r['p_hat_s'])
            assert r['left_hat_s']+1e-10>=max(x['tail'][r['q']],r['release_hat_s']+max(inputs))
        if not arcs:ends.append(r['end_hat_s']+tau(ds[v],src,z['out']))
    near(y['eta_s'],max(ends)-t);near(y['slack_hat_s'],j['at']+j['D']-max(ends))
    assert nodes[u]['q']==q and not nodes[u]['unfinished']
def main(out):
    nf=inspect_sources(out);matrix=[];edges=[];dag=[];keys=[];aud=[]
    for z in rows(out/'plan.csv'):
        uid=z['uid'];snap=load(out/'snapshots'/(uid+'.json'))
        x=context(snap);other=poison(snap);vectors=[];digest=[]
        assert all(j['at']<=x['t'] for j in x['jobs'].values())
        for a in map(tuple,snap['actions']):
            y,rr,ns=encode(x,a)
            assert (y,rr,ns)==encode(other,a)
            verify_nodes(x,a,y,ns)
            assert all(c['overlap']==int(c['eligible'] and min(c['right_s'],c['other_right_s'])>max(c['left_s'],c['other_left_s'])) for c in rr)
            assert len(rr)==sum(j!=a[0] for j,_ in x['ready']) and y['G']==sum(c['overlap'] for c in rr)
            key=dict(uid=uid,sid=z['v51_sid'],aid='-'.join(map(str,a)))
            keys.append(dict(row=len(matrix),**key));matrix.append(y);vectors.append(y)
            digest.append({k:v for k,v in y.items() if k in COLUMNS[:-4]})
            edges.extend(dict(**key,**c) for c in rr)
            dag.extend(dict(**key,**{**n,'arcs_s':json.dumps(n['arcs_s'])}) for n in ns)
        aud.append(dict(uid=uid,actions=len(vectors),base_sha=hashlib.sha256(dumps(digest)).hexdigest(),
            tensor_sha=hashlib.sha256(dumps(vectors)).hexdigest(),poison_unchanged=len(vectors),status='PASS'))
    table(out/'h1_pairs.csv',edges);table(out/'h2_nodes.csv',dag)
    table(out/'features_online.csv',matrix);table(out/'row_keys.csv',keys);table(out/'poison.csv',aud)
    data=np.array([list(v.values()) for v in matrix],dtype='<f8')
    assert data.shape==(337,len(COLUMNS)) and np.isfinite(data).all()
    np.save(out/'features_online.npy',data,allow_pickle=False)
    save(out/'schema.json',dict(columns=COLUMNS,deny=FORBIDDEN,shape=list(data.shape),dtype='<f8',version='E0-v1'))
    print('PASS AST functions',nf,'online matrix',data.shape,'poisoned rows',sum(v['poison_unchanged'] for v in aud),'H1 rivals',len(edges),'H2 nodes',len(dag))
if __name__=='__main__':main(Path(sys.argv[1]))
