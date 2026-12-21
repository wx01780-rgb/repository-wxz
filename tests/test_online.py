"""Cross-check the policy's observation against independent simulator plans."""
import unittest
import numpy as np
from environment.dag_generator import instance,scenario,generate
from environment.scheduler_env import WAIT,Scheduler
from environment.features import observe


class OnlineTests(unittest.TestCase):
    def test_observation_matches_engine(self):
        s = instance(400003,scenario('E8'))
        rng = np.random.default_rng(109)
        sampled = 0
        while not s.done:
            z = observe(s)
            if not z['mask'].any():
                s.step(WAIT)
                continue
            i,q = np.nonzero(z['mask'])
            for j in rng.choice(len(i),size=min(3,len(i)),replace=False):
                action = z['ids'][i[j]],int(q[j])
                a = s.plan(*action)
                f = z['pair'][i[j],q[j]]
                np.testing.assert_allclose(f[:8],[1,(a.finish-a.start)/5,(a.start-s.now)/5,0,
                                           a.finish/10,a.cpu_energy/20,a.tx_energy/10,
                                           (a.cpu_energy+a.tx_energy)/20],rtol=1e-5,atol=1e-6)
                sampled += 1
            s.step(action)
        self.assertGreater(sampled,100)
        self.assertEqual(observe(s)['x'].shape,(0,22))

    def test_identical_visible_history(self):
        cfg = scenario('E7')
        jobs,cores = generate(109,cfg)
        long = Scheduler(jobs,cores,cfg)
        short = Scheduler(jobs[:1],cores,cfg)
        self.assertEqual(jobs[0].release,0)
        while long.now<jobs[1].release and not short.done:
            a,b = long.observe(),short.observe()
            for field in a:
                np.testing.assert_array_equal(a[field],b[field],err_msg=field)
            if long.actions()==[WAIT]:
                break
            act = long.actions()[0]
            self.assertEqual(long.step(act),short.step(act))

    def test_periodicity_and_delayed_first_release(self):
        cfg = scenario('E7')
        jobs,_ = generate(225,cfg)
        for kind in ('T1','T5'):
            r = [j.release for j in jobs if j.kind==kind]
            self.assertAlmostEqual(r[1]-r[0],cfg['period'])
        cfg['mix'] = [0,1,0,0,0]
        s = instance(911,cfg)
        self.assertEqual(s.actions(),[WAIT])
        self.assertEqual(s.observe()['ids'],())
        self.assertEqual(s.step(WAIT),0)
        self.assertGreater(s.now,0)
        self.assertTrue(s.actions() and WAIT not in s.actions())
