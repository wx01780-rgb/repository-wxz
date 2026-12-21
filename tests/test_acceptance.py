import math
import random
import unittest
from collections import defaultdict
from dataclasses import replace

import numpy as np
from environment.dag_generator import generate, instance, paths, scenario
from environment.resource_model import Edge, Job, Task
from environment.scheduler_env import Scheduler, WAIT, SimulationError
from environment.communication import link
from experiments.manual import toy, verify


def simulate(seed, name='E1', check_mask=False):
    s = instance(seed,scenario(name))
    rng = random.Random(seed)
    rewards = []
    while not s.done:
        actions = s.actions()
        if check_mask:
            z = s.observe()
            decoded = [(z['ids'][i],int(q)) for i,q in zip(*np.nonzero(z['mask']))]
            if z['wait']:
                decoded.append(WAIT)
            assert set(decoded)==set(actions)
            for f in ('x','y','pair','global_state'):
                assert np.isfinite(z[f]).all()
        # Include voluntary idling in test trajectories.
        rewards.append(s.step(rng.choice(actions)))
    return s,rewards


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.runs = [simulate(seed,name,seed==0 and name=='E1')
                    for seed in range(3) for name in ('E1','E2','E3','E4','E5','E6','E7','E8')]

    def test_A01_graph(self):
        cfg = scenario()
        for seed in range(60):
            jobs,cores = generate(seed,cfg)
            self.assertEqual([sum(c.tier==k for c in cores) for k in range(3)],[10,20,4])
            self.assertEqual(len(set(c.device for c in cores)),11)
            self.assertEqual(set(j.kind for j in jobs),set(cfg['types']))
            for j in jobs:
                sp = cfg['types'][j.kind]
                levels, neighbors, preds = defaultdict(int),defaultdict(set),defaultdict(list)
                order = {t.id:k for k,t in enumerate(j.tasks)}
                for e in j.edges:
                    self.assertLess(order[e.source],order[e.target])
                    neighbors[e.source].add(e.target)
                    neighbors[e.target].add(e.source)
                    preds[e.target].append(e.source)
                    self.assertTrue(sp['b'][0]<=e.data_size<=sp['b'][1])
                depth = {}
                for t in j.tasks:
                    self.assertTrue(neighbors[t.id])
                    self.assertTrue(sp['c'][0]<=t.workload<=sp['c'][1])
                    depth[t.id] = 1+max((depth[u] for u in preds[t.id]),default=0)
                    levels[depth[t.id]]+=1
                visited, stack = set(), [j.tasks[0].id]
                while stack:
                    v = stack.pop()
                    if v not in visited:
                        visited.add(v)
                        stack.extend(neighbors[v])
                self.assertEqual(len(visited),len(j.tasks))
                cp = max(paths(j.tasks,j.edges,cores).values())
                for key,value in [('n',len(j.tasks)),('d',len(levels)),('w',max(levels.values())),('alpha',j.D/cp)]:
                    self.assertTrue(sp[key][0]<=value<=sp[key][1])

    def test_A02_release(self):
        s = toy()
        self.assertFalse(s.legal(('B0',1)))
        for s,_ in self.runs:
            for i,a in s.alloc.items():
                self.assertGreaterEqual(a.assigned,s._jobs[s.tasks[i].job_id].release)

    def test_A03_dependency(self):
        s = toy()
        s.step(('A0',0))
        self.assertFalse(s.legal(('A1',1)))
        for s,_ in self.runs:
            for i,a in s.alloc.items():
                for e in s.pred[i]:
                    p = s.alloc[e.source]
                    self.assertGreaterEqual(a.assigned,p.finish)
                    dt,_ = link(s.cores[p.core],s.cores[a.core],e.data_size,s.cfg['network'])
                    self.assertGreaterEqual(a.start,a.assigned+dt)

    def test_A04_reservation(self):
        s = toy()
        for a in [('A0',0),WAIT,('B0',1),WAIT,('A1',1)]:
            s.step(a)
        self.assertEqual(s.status['A1'],'transmitting')
        self.assertFalse(s.legal(('B1',1)))
        for s,_ in self.runs:
            free = defaultdict(float)
            for a in s.alloc.values():
                self.assertGreaterEqual(a.assigned,free[a.core])
                free[a.core] = a.finish

    def test_A05_compatibility(self):
        self.assertFalse(toy().legal(('A0',1)))
        for s,_ in self.runs:
            for i,t in s.tasks.items():
                self.assertIn(s.alloc[i].core,t.compatible)

    def test_A06_parallel_links(self):
        base = toy()
        cores = base.cores + (replace(base.cores[0],id=2,device=2),)
        self.assertEqual(link(cores[0],replace(cores[0],id=3),10,base.cfg['network']),(0,0))
        tasks = tuple(Task(str(i),'C',1,1,(q,)) for i,q in enumerate([0,2,1]))
        j = Job('C','T1',0,1.75,1,tasks,(Edge('0','2',2),Edge('1','2',6)))
        s = Scheduler([j],cores,base.cfg)
        for a in [('0',0),('1',2),WAIT,('2',1)]:
            s.step(a)
        self.assertEqual(s.alloc['2'].start,3)
        self.assertEqual(s.alloc['2'].tx_energy,3)
        s.step(WAIT)
        self.assertEqual((s.now,s.energy,s.status['2']),(2,6,'transmitting'))
        s.step(WAIT)
        self.assertEqual((s.now,s.energy,s.status['2']),(3,7,'running'))
        s.step(WAIT)
        self.assertAlmostEqual(s.results()[0]['E'],10)

    def test_A07_compute(self):
        for s,_ in self.runs:
            for i,a in s.alloc.items():
                self.assertAlmostEqual(a.finish-a.start,s.tasks[i].workload/s.cores[a.core].speed)

    def test_A08_energy(self):
        self.assertEqual([r['E'] for r in verify()['jobs']],[23,18])
        for s,_ in self.runs:
            energy = 0.
            for i,a in s.alloc.items():
                energy += (a.finish-a.start)*s.cores[a.core].power
                for src,d,_ in a.transfers:
                    tier = s.cores[s.alloc[src].core].tier
                    energy += d*s.cfg['network']['power'][tier]
            self.assertAlmostEqual(s.energy,energy)

    def test_A09_reward(self):
        self.assertAlmostEqual(verify()['total_reward'],-1.19)
        for s,rewards in self.runs:
            rows = s.results()
            self.assertAlmostEqual(math.fsum(rewards),-sum(r['J'] for r in rows),places=9)

    def test_A10_no_future(self):
        a = toy()
        js = list(a._jobs.values())
        b = Scheduler([js[0]],a.cores,a.cfg)
        c = Scheduler([js[0],replace(js[1],kind='T5',release=3,deadline=100)],a.cores,a.cfg)
        for act in [None,('A0',0)]:
            if act:
                for s in (a,b,c):
                    s.step(act)
            za = a.observe()
            for s in (b,c):
                self.assertEqual(s.actions(),a.actions())
                for key,value in s.observe().items():
                    np.testing.assert_array_equal(za[key],value,err_msg=key)

    def test_A11_wait_progress(self):
        for seed in range(5):
            s = instance(seed)
            while not s.done:
                old = s.now
                if s.legal(WAIT):
                    s.step(WAIT)
                    self.assertGreater(s.now,old)
                else:
                    s.step(s.actions()[0])
            self.assertLessEqual(s.steps,s.max_steps)

    def test_A12_terminal(self):
        for s,_ in self.runs:
            self.assertTrue(s.done and not s.actions() and not s.active and not s._busy)
            self.assertEqual(len(s.alloc),sum(len(j.tasks) for j in s._jobs.values()))
            self.assertEqual(set(s.status.values()),{'done'})
            self.assertEqual(s.now,max(s.finished.values()))

    def test_A13_seeds(self):
        self.assertEqual(generate(31),generate(31))
        self.assertNotEqual(generate(31),generate(32))
        self.assertEqual(simulate(31)[1],simulate(31)[1])

    def test_A14_errors(self):
        cases = [(toy(0),('A0',0),'step_limit'),(toy(),('A0',1),'illegal_action')]
        dead = toy()
        dead.step(('A0',0))
        dead._events.clear()  # deliberate fault injection
        cases.append((dead,WAIT,'deadlock'))
        for s,a,reason in cases:
            with self.assertRaises(SimulationError):
                s.step(a)
            self.assertEqual(s.error['reason'],reason)
            self.assertFalse(s.done)
            with self.assertRaises(SimulationError):
                s.results()
        base = toy()
        job = base._jobs['A']
        with self.assertRaises(ValueError):
            Scheduler([replace(job,edges=job.edges+(Edge('A2','A0',1),))],base.cores,base.cfg)
