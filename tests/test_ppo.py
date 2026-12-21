import unittest
import torch
import numpy as np
from algorithms.hgat_ppo import HGAT,pack,update
from algorithms.adaptive_training import sample,POOL
from environment.dag_generator import instance
from environment.scheduler_env import WAIT
from experiments.runner import HP,TEST,VAL,roll,setup


class PPOTests(unittest.TestCase):
    def setUp(self):
        setup(11)

    def test_batch_equivalence_and_mask(self):
        states = [instance(k).observe() for k in (2,14,72)]
        for m in ('B0','B1','B2','B2att','B3','B4u'):
            net = HGAT(m,HP)
            scores,values = net(pack(states))
            for k,z in enumerate(states):
                s,v = net(pack([z]))
                n = int(z['mask'].sum())+int(z['wait'])
                torch.testing.assert_close(scores[k,:n],s[0,:n],atol=2e-6,rtol=2e-6)
                torch.testing.assert_close(values[k],v[0],atol=2e-6,rtol=2e-6)
                self.assertTrue(torch.isneginf(scores[k,n:]).all())

    def test_b0_information_boundary(self):
        z = instance(11).observe()
        net = HGAT('B0',HP)
        a,v = net(pack([z]))
        z['x'][:,14:] = 200
        z['y'][:,8:] = 100
        z['global_state'][4:] = 50
        b,w = net(pack([z]))
        self.assertTrue(torch.equal(a,b) and torch.equal(v,w))

    def test_update_and_determinism(self):
        net = HGAT('B0',HP)
        first = roll(net,TEST[0],'E1')[1]
        second = roll(net,TEST[0],'E1')[1]
        self.assertEqual(first['trace'],second['trace'])
        buf,row = roll(net,11001,'E1',True)
        self.assertAlmostEqual(sum(t[-1] for t in buf),row['reward'])
        before = [p.detach().clone() for p in (net.actor[0].weight,net.critic[0].weight,net.task1.a,net.core1.a)]
        stats = update(net,torch.optim.Adam(net.parameters(),lr=HP['lr']),buf,HP)
        self.assertEqual(stats['updates'],8)
        for p,a in zip((net.actor[0].weight,net.critic[0].weight,net.task1.a,net.core1.a),before):
            self.assertFalse(torch.equal(p,a))

    def test_sampler_and_splits(self):
        train = {1000*s+ep for s in HP['seeds'] for ep in range(1,HP['episodes']+1)}
        self.assertFalse(train.intersection(VAL+TEST) or set(VAL).intersection(TEST))
        for method in ('B4u','B4b','B4c','B4h'):
            history = []
            for ep in range(1,49):
                name = sample(method,11,ep,48,history)
                self.assertIn(name,POOL)
                history.append(dict(scenario=name,J=ep/100))
            if method=='B4b':
                self.assertEqual([sum(h['scenario']==i for h in history) for i in POOL],[8]*6)
