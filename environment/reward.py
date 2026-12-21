def increment(weights, active, start, end, energy):
    w = weights
    flow = len(active) * (end - start)
    late = sum(j.priority * max(0., end - max(start, j.deadline)) / j.D for j in active)
    return w['wT']*flow/w['T0'] + w['wE']*energy/w['E0'] + w['wD']*late


def score(weights, job, finish, energy):
    """Independent terminal evaluation (no incremental costs)."""
    duration = finish-job.release
    overdue = max(0., duration-job.D)/job.D
    objective = (weights['wT']*duration/weights['T0'] + weights['wE']*energy/weights['E0']
                 + weights['wD']*job.priority*overdue)
    return dict(job=job.id, kind=job.kind, T=duration, E=energy, U=overdue,
                late=int(overdue > 0), J=objective, D=job.D, p=job.priority)
