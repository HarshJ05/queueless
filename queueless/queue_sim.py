"""Replay real busy days through a counter and measure how long people wait.

The till records when each order was paid (to the minute), not when the
customer joined the queue, so this is a model, with assumptions stated here:

* Arrival: the customer arrives at the paid minute, at a random second within it
  (fixed random seed, so results are repeatable).
* Service time at the counter for a walk-in order:
      BASE_S + PER_EXTRA_LINE_S x (number of different items - 1)
  i.e. ordering, packing and paying take longer for bigger orders.
* Pre-order: the customer ordered and paid in an app beforehand, so the
  counter only hands over a packed bag: PICKUP_S seconds.
* Counters serve first come, first served.

Change the constants (or pass them in) to test other assumptions.
"""
from __future__ import annotations

import heapq

import numpy as np
import pandas as pd

BASE_S = 25.0
PER_EXTRA_LINE_S = 8.0
PICKUP_S = 10.0


def simulate(arrivals: np.ndarray, service: np.ndarray, servers: int = 1) -> np.ndarray:
    """FIFO queue with `servers` counters. Returns each customer's wait (seconds) before service."""
    order = np.argsort(arrivals, kind="stable")
    free_at = [0.0] * servers                     # time each counter becomes free
    heapq.heapify(free_at)
    waits = np.empty(len(arrivals))
    for i in order:
        start = max(arrivals[i], heapq.heappop(free_at))
        waits[i] = start - arrivals[i]
        heapq.heappush(free_at, start + service[i])
    return waits


def day_waits(day_tix: pd.DataFrame, preorder_share: float = 0.0, servers: int = 1,
              base_s: float = BASE_S, per_line_s: float = PER_EXTRA_LINE_S,
              pickup_s: float = PICKUP_S, seed: int = 0) -> pd.DataFrame:
    """Simulate one day. Returns arrival time, whether pre-ordered, and wait per order."""
    rng = np.random.default_rng(seed)
    secs = (day_tix["dt"] - day_tix["dt"].dt.normalize()).dt.total_seconds().to_numpy()
    arrivals = secs + rng.uniform(0, 60, len(secs))
    pre = rng.random(len(secs)) < preorder_share
    walkin_service = base_s + per_line_s * (day_tix["lines"].to_numpy() - 1)
    service = np.where(pre, pickup_s, walkin_service)
    w = simulate(arrivals, service, servers)
    return pd.DataFrame({"arrival_s": arrivals, "preorder": pre, "wait_s": w})


def rush_stats(res: pd.DataFrame, start: str = "11:00", end: str = "13:00") -> dict:
    """Wait statistics for orders arriving in the rush window."""
    a = pd.to_timedelta(start + ":00").total_seconds()
    b = pd.to_timedelta(end + ":00").total_seconds()
    r = res[(res["arrival_s"] >= a) & (res["arrival_s"] < b)]
    return {"mean_wait_s": float(r["wait_s"].mean()), "p90_wait_s": float(r["wait_s"].quantile(0.9)),
            "max_wait_s": float(r["wait_s"].max()), "orders": int(len(r))}


def scenario_table(tix: pd.DataFrame, days: list, shares=(0, 0.1, 0.2, 0.3, 0.4, 0.5),
                   servers: int = 1, **kw) -> pd.DataFrame:
    """Average rush-window wait over the given days, for each pre-order share."""
    rows = []
    for share in shares:
        stats = [rush_stats(day_waits(tix[tix["date"] == d], share, servers, seed=i, **kw))
                 for i, d in enumerate(days)]
        rows.append({"preorder_pct": int(round(100 * share)),
                     "mean_wait_s": round(float(np.mean([s["mean_wait_s"] for s in stats])), 1),
                     "p90_wait_s": round(float(np.mean([s["p90_wait_s"] for s in stats])), 1),
                     "worst_wait_s": round(float(np.mean([s["max_wait_s"] for s in stats])), 1)})
    return pd.DataFrame(rows)


def utilisation(profile: pd.DataFrame, mean_service_s: float, servers: int = 1,
                slot_s: int = 900) -> pd.DataFrame:
    """Share of counter time needed in each slot (1.0 = counter busy the whole slot)."""
    return profile * mean_service_s / (slot_s * servers)
