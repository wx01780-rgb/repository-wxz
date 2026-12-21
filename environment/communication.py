def link(a, b, size, network):
    """Seconds, joules. Units are MB, MB/s and W at source."""
    if a.device == b.device:
        return 0., 0.
    u, v = a.tier, b.tier
    duration = network['latency'][u][v] + size / network['rate'][u][v]
    return duration, duration * network['power'][u]
