import unittest
import io
import numpy as np
import torch
from source.model import Instance, Env, C, BANK, validate, rates
from source.features import observe,competition
from source.train import deterministic,gae,optimize,sample
from source.network import Joint
from source.baselines import GRAPH,SEQUENTIAL,RULES,network,relaxation
from source.run import episode


def chain():
    d=Instance('val',0,(1,1))
    d.g=np.eye(16,k=1,dtype=bool)
    d.pred=[[]]+[[i] for i in range(15)]
    d.succ=[[i+1] for i in range(15)]+[[]]
    d.exit=~d.g.any(1)
    d.cycles[:]=[2e9,2.5e9,4e9]
    d.oa[:]=True
    d.xy[:]=[[0,0],[100,0],[200,0]]
    d.rate[:]=8e6
    d.prog[:]=1.
    d.out[:]=.5
    d.prepare()
    return d


class TestPaper(unittest.TestCase):
    def setUp(self):
        deterministic()

    def test01_dag(self):
        self.assertEqual(BANK.shape,(42600,16,16))
        self.assertFalse(np.tril(BANK).any())
        with self.assertRaises(ValueError):
            validate(np.eye(3))
        self.assertEqual(Instance('train',0).q,34)

    def test02_ready(self):
        s=Env(chain())
        self.assertEqual(s.ids.tolist(),[0])
        with self.assertRaises(ValueError):
            s.step(1,0)
        s.step(0,0)
        self.assertEqual((s.time,s.ids.tolist()),(1,[1]))

    def test03_platform(self):
        d=chain()
        np.testing.assert_allclose(d.exe[0,[0,2,6]],[1,1,1])
        self.assertEqual(len(set(d.cycles[0])),3)
        actual=Instance('train',0)
        f=actual.cycles[:,1:]/actual.cycles[:,:1]
        self.assertTrue(((f>=.8)&(f<=1.2)).all())

    def test04_communication(self):
        d=chain()
        self.assertAlmostEqual(rates(d.xy,d.power)[0,1],20e6*np.log2(1+1e6/100**2),places=5)
        s=Env(d)
        s.step(0,0)
        np.testing.assert_allclose(s.plan(1,2),[2,3,31.25,.015])
        s.step(1,2)
        self.assertEqual(s.plan(2,0)[0],3.5)
        self.assertEqual(s.plan(2,6)[3],.51)
        self.assertEqual(s.et[2,3],0.)

    def test05_energy(self):
        s=Env(chain())
        for i in range(16):
            s.step(i,0 if i<14 else 2)
        r=s.objective()
        for k,v in dict(delay=18.5,cpu_J=286.5,tx_J=.525,cost=21.18525).items():
            self.assertAlmostEqual(r[k],v)

    def test06_occupancy(self):
        s=Env(Instance('test',3))
        free=np.zeros(s.d.q)
        while not s.done:
            i=s.ids[0]
            q=np.flatnonzero(s.d.valid[i])[0]
            s.step(i,q)
            self.assertGreaterEqual(s.start[i],free[q])
            self.assertTrue(all(s.ft[j]<=s.start[i] for j in s.d.pred[i]))
            free[q]=s.ft[i]
        np.testing.assert_array_equal(free,s.free)

    def test07_constraints(self):
        d=chain()
        d.oa[0]=False
        d.xy[1,0]=501
        d.prepare()
        self.assertFalse(d.valid[0,6])
        self.assertFalse(d.valid[1,2])
        self.assertTrue(d.valid[1,6])
        with self.assertRaises(ValueError):
            Env(d).step(0,2)

    def test08_graph(self):
        s=Env(chain())
        z=observe(s,False)
        self.assertEqual(z[0].shape,(16,22))
        self.assertTrue(z[2][0,1] and not z[2][1,0])
        np.testing.assert_allclose(z[0][0,-6:],1)
        np.testing.assert_allclose(z[0][-1,-6:],1/16)
        s.step(0,0)
        self.assertEqual(len(observe(s)[0]),15)

    def test09_competition(self):
        d=Instance('test',0)
        s=Env(d)
        z=observe(s)
        x,y,_,g,can=z[:5]
        self.assertEqual(y.shape[1],9)
        e=competition(z)
        self.assertEqual(e.shape[2],22)
        self.assertTrue(np.array_equal(g,g.T))
        self.assertFalse(g[0,2])
        for i,j in [(0,0),(0,2),(0,1),(-1,-2)]:
            np.testing.assert_allclose(e[i,j],x[(can[:,i]*can[:,j])>0].sum(0),rtol=1e-5)
        W=Joint().c1.edge
        c=torch.from_numpy(can)
        projected=c.T[None]@(W(torch.from_numpy(x)).T[:,:,None]*c[None])
        torch.testing.assert_close(projected,W(torch.from_numpy(e)).permute(2,0,1),atol=2e-5,rtol=2e-5)
        before=g.shape
        while not s.done:
            i=s.ids[0]
            s.step(i,np.flatnonzero(d.valid[i])[0])
            if not s.done:
                last=observe(s)[3].shape
        self.assertLess(last[0],before[0])

    def test10_pairs(self):
        s=Env(chain());s.step(0,0)
        z=observe(s,False)
        r=np.flatnonzero(z[-1]==2)[0]
        np.testing.assert_allclose(z[5][r],[1,31.25,1,.01,1.5,.005,1,1])

    def test11_mask(self):
        net=Joint()
        states=[]
        for d in (chain(),Instance('val',1)):
            s=Env(d)
            z=observe(s)
            states.append(z)
            self.assertEqual(set(zip(*z[-2:])),set(zip(*np.nonzero(s.ready[:,None]&d.valid))))
        scores,_=net(net.batch(states))
        self.assertTrue(torch.isneginf(scores[0,len(states[0][5]):]).all())
        for k,z in enumerate(states):
            logits,_=net(net.batch([z]))
            torch.testing.assert_close(logits[0],scores[k,:len(z[5])],atol=2e-6,rtol=2e-6)

    def test12_reward(self):
        s=Env(chain())
        r=[s.step(i,0 if i<14 else 2) for i in range(16)]
        self.assertAlmostEqual(s.initial,18.4)
        np.testing.assert_allclose(r,[0]*14+[-1.14265,-1.6426],atol=1e-10)
        self.assertAlmostEqual(sum(r),s.initial-s.objective()['cost'])
        for method in RULES:
            episode(method,Instance('val',1))

    def test13_ppo(self):
        net=Joint()
        old=[p.detach().clone() for p in (net.actor[0].weight,net.critic[0].weight,net.t1.W.weight,net.c1.W.weight)]
        buf,row=episode('HGAT-PPO',Instance('val',1),net,True)
        stats=optimize(net,torch.optim.Adam(net.parameters(),lr=C['lr']),buf)
        self.assertEqual(stats['updates'],4)
        self.assertLess(stats['detail'][0][-1],1e-4)
        for a,b in zip(old,(net.actor[0].weight,net.critic[0].weight,net.t1.W.weight,net.c1.W.weight)):
            self.assertFalse(torch.equal(a,b))
        np.testing.assert_allclose(gae(torch.tensor([1.,2.]),torch.zeros(2)),[1+.99*.98*2,2])

    def test14_load(self):
        for method in GRAPH+SEQUENTIAL:
            net=network(method);out=io.BytesIO()
            torch.save(net.state_dict(),out);out.seek(0)
            other=network(method);other.load_state_dict(torch.load(out,weights_only=True))
            for u,v in zip(net.parameters(),other.parameters()):
                self.assertTrue(torch.equal(u,v))

    def test15_seed(self):
        d=Instance('train',0)
        self.assertEqual(d.digest,Instance('train',0).digest)
        self.assertEqual(len({Instance(k,0).digest for k in ['train','test','val']}),3)
        actions=episode('HGAT-PPO',d,Joint(),True)[1]['actions']
        deterministic()
        self.assertEqual(actions,episode('HGAT-PPO',d,Joint(),True)[1]['actions'])
