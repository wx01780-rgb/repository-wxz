"""The reference trajectory and numbers come from reports/02_算例.md."""
import json
from dataclasses import asdict
from math import isclose

from environment import config, ROOT
from environment.resource_model import Core, Task, Edge, Job
from environment.scheduler_env import Scheduler, WAIT


def toy(limit=None):
    cfg = config()
    cfg['objective'].update(T0=10, E0=20)
    cfg['network']['latency'][0][1] = .5
    cfg['network']['rate'][0][1] = 4
    cores = (Core(0,0,0,1,2), Core(1,1,1,2,6))
    jobs = []
    for j, kind, r, dl, p, work in [('A','T1',0,5,2,[2,4,2]), ('B','T2',1,7,1.5,[2,2,2])]:
        tasks = tuple(Task(j+str(k),j,w,1,(int(j!='A' or k!=0),)) for k,w in enumerate(work))
        edges = (Edge(j+'0',j+'1',2), Edge(j+'1',j+'2',1))
        jobs.append(Job(j,kind,r,dl,p,tasks,edges))
    return Scheduler(jobs, cores, cfg, limit)


def verify():
    s = toy()
    trace = []
    reference = [
        (('A0',0),1,2,-.06), (('B0',1),2,8,-.16), (('A1',1),3,1,-.09),
        (None,5,12,-.28), (('A2',1),6,6,-.30), (('B1',1),7,6,-.10), (('B2',1),8,6,-.20)]
    for action, time, energy, reward in reference:
        if action:
            allocation_reward = s.step(action)
            assert allocation_reward == 0
        before = s.energy
        actual = s.step(WAIT)
        assert s.now == time and s.energy-before == energy and isclose(actual, reward)
        trace.append(dict(t=s.now, delta_E=s.energy-before, reward=actual, expected=reward))
    assert [(a.assigned,a.start,a.finish) for a in s.alloc.values()] == [
        (0,0,2),(1,1,2),(2,3,5),(5,5,6),(6,6,7),(7,7,8)]
    rows = s.results()
    assert [r['E'] for r in rows] == [23,18] and [r['T'] for r in rows] == [6,7]
    assert all(isclose(r['J'], x) for r,x in zip(rows,[.63,.56]))
    assert isclose(sum(a['reward'] for a in trace),-1.19)
    return dict(trace=trace, jobs=rows, allocations=[asdict(a) for a in s.alloc.values()],
                J=s.cost/2, total_reward=-s.cost)


if __name__ == '__main__':
    result = verify()
    dest = ROOT/'results/raw/manual.json'
    dest.parent.mkdir(parents=True,exist_ok=True)
    dest.write_text(json.dumps(result,indent=2),encoding='utf8')
    print(result['trace'],result['jobs'],result['J'],result['total_reward'])
