from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Core:
    id: int
    device: int
    tier: int
    speed: float
    power: float


@dataclass(frozen=True)
class Task:
    id: str
    job_id: str
    workload: float
    program_size: float
    compatible: tuple[int, ...]
    stage: str = ''


@dataclass(frozen=True)
class Edge:
    source: str
    target: str
    data_size: float


@dataclass(frozen=True)
class Job:
    id: str
    kind: str
    release: float
    deadline: float
    priority: float
    tasks: tuple[Task, ...]
    edges: tuple[Edge, ...]

    @property
    def D(self):
        return self.deadline - self.release


def validate(jobs, cores):
    if not jobs or not cores or len({j.id for j in jobs}) != len(jobs):
        raise ValueError('empty scenario or duplicate job')
    for q, c in enumerate(cores):
        if c.id != q or min(c.speed, c.power) <= 0 or not isfinite(c.speed+c.power):
            raise ValueError('invalid core')
    ids = set()
    for j in jobs:
        if (not j.tasks or j.release < 0 or min(j.D, j.priority) <= 0
                or not isfinite(j.deadline+j.priority+j.release)):
            raise ValueError('invalid job')
        order = {}
        for t in j.tasks:
            if (t.id in ids or t.job_id != j.id or t.workload <= 0 or t.program_size < 0
                    or not isfinite(t.workload+t.program_size) or not t.compatible
                    or not set(t.compatible) <= set(range(len(cores)))):
                raise ValueError('invalid task or compatibility')
            ids.add(t.id)
            order[t.id] = len(order)
        seen = set()
        for e in j.edges:
            if (e.source not in order or e.target not in order or order[e.source] >= order[e.target]
                    or not isfinite(e.data_size) or e.data_size <= 0 or (e.source, e.target) in seen):
                raise ValueError('edges must be unique, positive and topologically ordered')
            seen.add((e.source, e.target))
        if len(order) > 1 and set(order) != {v for pair in seen for v in pair}:
            raise ValueError('isolated node')
