"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """Estimate demand from queue growth, allow for cold start, then drain backlog.

    Return a total worker target, counting starting workers once. Only shed one
    worker per decision after a quiet window; never cancel workers still starting.
    """
    current = obs.ready + obs.starting
    capacity = max(1e-6, obs.capacity)
    waiting = max(0, obs.waiting)
    cold = max(0.0, obs.cold_s)
    previous = mem.get("queue_previous")
    mem["queue_previous"] = (obs.t, waiting, obs.ready)
    mem.setdefault("queue_last_backlog", obs.t)

    if waiting:
        mem["queue_last_backlog"] = obs.t
        if previous is not None and obs.t > previous[0]:
            dt = obs.t - previous[0]
            # With backlog, old ready workers can serve at capacity during dt.
            service_rate = min(previous[2], obs.ready) * capacity
            arrival_rate = max(0.0, (waiting - previous[1]) / dt + service_rate)
        else:
            arrival_rate = obs.ready * capacity + waiting / DECIDE_EVERY
        old_rate = mem.get("queue_arrival_rate", arrival_rate)
        # React promptly to growth; smooth falling demand to avoid oscillation.
        rate = max(arrival_rate, 0.6 * arrival_rate + 0.4 * old_rate)
        mem["queue_arrival_rate"] = rate
        projected = waiting + max(0.0, rate - obs.ready * capacity) * cold
        drain_s = max(DECIDE_EVERY, cold)
        desired = math.ceil((rate + projected / drain_s) / capacity)
        desired = max(current, desired)
    else:
        quiet_s = max(3 * DECIDE_EVERY, cold)
        if obs.starting or obs.t - mem["queue_last_backlog"] < quiet_s:
            desired = current
        else:
            desired = current - 1
            mem["queue_arrival_rate"] = 0.0
    return max(MIN_WORKERS, min(MAX_WORKERS, desired))


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
