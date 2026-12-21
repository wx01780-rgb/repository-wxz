"""Online, event-driven simulator. Only observe() is policy input."""
from collections import defaultdict
from dataclasses import dataclass
from heapq import heappop, heappush
from math import isclose

from .resource_model import validate
from .communication import link
from .reward import increment, score

WAIT = 'WAIT'


@dataclass(frozen=True)
class Allocation:
    task: str
    core: int
    assigned: float
    start: float
    finish: float
    cpu_energy: float
    tx_energy: float
    transfers: tuple  # (source, duration, energy)


class SimulationError(RuntimeError):
    pass


class Scheduler:
    def __init__(self, jobs, cores, cfg, max_steps=None):
        validate(jobs, cores)
        self.cfg, self.cores = cfg, cores
        self._jobs = {j.id:j for j in jobs}
        self._events = []
        for j in jobs:
            heappush(self._events, (j.release, 'release', j.id))
        self.max_steps = max_steps if max_steps is not None else (
            len(jobs) + sum(2*len(j.tasks)+len(j.edges) for j in jobs) + 2)
        self.now = self.energy = self.cost = 0.
        self.steps = 0
        self.error = None
        self.active, self.finished = {}, {}
        self.tasks, self.status, self.alloc = {}, {}, {}
        self.pred, self.succ = defaultdict(list), defaultdict(list)
        self.free = [0.]*len(cores)
        self._remaining = {}
        self._busy = {}
        self._drain()

    @property
    def done(self):
        return len(self.finished) == len(self._jobs) and self.error is None

    def _fail(self, reason, action=None):
        self.error = dict(time=self.now, step=self.steps, reason=reason, action=repr(action))
        raise SimulationError(str(self.error))

    def _drain(self):
        # Resolve every event at exactly this timestamp before another decision.
        while self._events and self._events[0][0] == self.now:
            _, kind, i = heappop(self._events)
            if kind == 'release':
                j = self.active[i] = self._jobs[i]
                self._remaining[i] = len(j.tasks)
                for t in j.tasks:
                    self.tasks[t.id] = t
                    self.status[t.id] = 'pending'
                for e in j.edges:
                    self.pred[e.target].append(e)
                    self.succ[e.source].append(e)
            elif kind == 'data':
                if self.now == self.alloc[i].start:
                    self.status[i] = 'running'
            elif kind == 'finish':
                self.status[i] = 'done'
                del self._busy[self.alloc[i].core]
                owner = self.tasks[i].job_id
                self._remaining[owner] -= 1
                if not self._remaining[owner]:
                    self.finished[owner] = self.now
                    del self.active[owner]

    def ready(self, i):
        return self.status.get(i) == 'pending' and all(
            self.status[e.source] == 'done' for e in self.pred[i])

    def legal(self, action):
        if self.error or self.done:
            return False
        if action == WAIT:
            # Never reveal whether there is a hidden future arrival.
            return bool(self._busy) or not any(self.ready(i) for i in self.status)
        if not isinstance(action, tuple) or len(action) != 2:
            return False
        i, q = action
        return self.ready(i) and q in self.tasks[i].compatible and q not in self._busy

    def actions(self):
        pairs = [(i, q) for i, t in self.tasks.items() if self.ready(i)
                 for q in t.compatible if q not in self._busy]
        if self.legal(WAIT):
            pairs.append(WAIT)
        return pairs if not self.error else []

    def plan(self, i, q):
        c = self.cores[q]
        transfers = tuple((e.source, *link(self.cores[self.alloc[e.source].core],
                                          c, e.data_size, self.cfg['network']))
                          for e in self.pred[i])
        start = self.now + max((d for _, d, _ in transfers), default=0.)
        compute = self.tasks[i].workload / c.speed
        return Allocation(i, q, self.now, start, start + compute, compute*c.power,
                          sum(a[2] for a in transfers), transfers)

    def step(self, action):
        if self.error or self.done:
            raise SimulationError('episode already closed')
        if self.steps >= self.max_steps:
            self._fail('step_limit', action)
        if not self.legal(action):
            self._fail('illegal_action', action)
        self.steps += 1
        if action != WAIT:
            i, q = action
            a = self.alloc[i] = self.plan(i, q)
            self.free[q] = a.finish
            self._busy[q] = a
            for _, d, _ in a.transfers:
                if d:
                    heappush(self._events, (self.now+d, 'data', i))
            self.status[i] = 'transmitting' if a.start > self.now else 'running'
            heappush(self._events, (a.finish, 'finish', i))
            return 0.
        if not self._events:
            self._fail('deadlock', action)
        end = self._events[0][0]
        if end <= self.now:
            self._fail('nonadvancing_clock', action)
        # Integrate power over overlaps, including simultaneous incoming links.
        delta_e = 0.
        for q, a in self._busy.items():
            delta_e += self.cores[q].power * max(0., end-max(self.now,a.start))
            if a.start > self.now:
                for _, d, e in a.transfers:
                    if d:
                        delta_e += e/d * max(0., min(end,a.assigned+d)-self.now)
        delta = increment(self.cfg['objective'], self.active.values(), self.now, end, delta_e)
        self.cost += delta
        self.energy += delta_e
        self.now = end
        self._drain()
        return -delta

    def observe(self):
        from .features import observe
        return observe(self)

    def results(self):
        if not self.done:
            raise SimulationError('no objective for incomplete episode')
        rows = []
        for key, j in self._jobs.items():
            energy = sum(self.alloc[t.id].tx_energy+self.alloc[t.id].cpu_energy for t in j.tasks)
            rows.append(score(self.cfg['objective'], j, max(self.alloc[t.id].finish for t in j.tasks), energy))
        for actual, expected in ((self.cost, sum(r['J'] for r in rows)),
                                 (self.energy, sum(r['E'] for r in rows))):
            if not isclose(actual, expected, rel_tol=1e-9, abs_tol=1e-9):
                self._fail('accounting_mismatch')
        return rows
