"""Lossless paired blocks. Column-major float64, candidate bits XOR base bits, zlib."""
from common import *
NAMES='job node core dispatch input start finish queue cpu tx step ready tail_before count_before previous'.split()
EDGE='job node parent sender receiver mb send receive energy'.split()
BUS='job arrival completion deadline D p kind T E U J'.split()
CLOCK='t next active reward'.split()
TYPES=['node_pairs','edge_pairs','business_pairs','event_trace']
def matrices(s,jj):
    # No callbacks into step or process. Post-drain reader only.
    tasks=np.array(s.tasks,dtype='<f8')
    ids=tasks[:,0].astype(int);nodes=tasks[:,1].astype(int)
    order=np.lexsort((nodes,ids));node=np.empty((len(tasks),len(NAMES)),dtype='<f8')
    node[:,:10]=tasks[:,:10];node[:,10]=np.arange(len(tasks))
    node[:,11]=[s.release_ready[int(i),int(u)] for i,u in zip(ids,nodes)]
    node[:,12:14]=0;node[:,14]=-1
    inv=np.argsort(order)
    for q in range(34):
        ix=np.flatnonzero(tasks[:,2]==q)
        if not len(ix):continue
        before,after=ix[:-1],ix[1:]
        node[after,12]=tasks[before,6];node[after,14]=inv[before]
        node[after,13]=tasks[before,6]>tasks[after,3]
        # A legal dispatch has at most one in-flight reservation before it.
        assert np.all(tasks[ix[:-2],6]<=tasks[ix[2:],3])
    e=np.array(s.links,dtype='<f8')
    b=np.array([[j['job'],j['release'],j['feedback'],j['deadline'],js['D'],js['p'],js['kind'],
                j['T'],j['E'],j['U'],j['J']] for js,j in zip(s.jobs,jj,strict=True)],dtype='<f8')
    assert np.array_equal(node[:,5],np.maximum(node[:,4],node[:,12]))
    assert np.all(node[:,11]<=node[:,3]) and np.all(node[:,13]<=1)
    return [node[order],e[np.lexsort((e[:,2],e[:,1],e[:,0]))],b,np.asarray(s.clock,dtype='<f8').reshape(-1,4)]
def pack(mat,base=None):
    x=np.ascontiguousarray(mat.T,dtype='<f8').view('<u8')
    if base is not None:
        k=min(len(mat),len(base))
        x[:,:k]^=base.T[:,:k].view('<u8')
    return zlib.compress(struct.pack('<II',*x.shape)+x.tobytes(),3)
def unpack(b,base=None):
    raw=zlib.decompress(b);shape=struct.unpack('<II',raw[:8])
    x=np.frombuffer(raw,dtype='<u8',offset=8).reshape(shape).copy()
    if base is not None:
        k=min(x.shape[1],len(base))
        x[:,:k]^=base.T[:,:k].view('<u8')
    return x.view('<f8').T
def write(root,bid,mats,base=None):
    sizes=[];index=[]
    for i,(typ,m) in enumerate(zip(TYPES,mats)):
        p=root/typ/(bid+'.z')
        b=pack(m,None if base is None else base[i])
        assert np.array_equal(unpack(b,None if base is None else base[i]),m)
        p.write_bytes(b);index.append(dict(block=typ,rows=len(m),bytes=len(b),sha256=digest(b)))
    return index
def read_mats(root,bid,base=None,meta=None):
    mats=[]
    for i,typ in enumerate(TYPES):
        b=(root/typ/(bid+'.z')).read_bytes()
        if meta is not None:assert digest(b)==meta[i]['sha256']
        mats.append(unpack(b,None if base is None else base[i]))
    return mats
