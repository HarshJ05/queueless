"""Next-day demand per item, so the kitchen bakes the right amount.

Every forecast for day D uses only sales from days before D (walk-forward),
so the test is fair: the model never sees the day it is predicting.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def daily_demand(lines: pd.DataFrame, items: list[str]) -> pd.DataFrame:
    """Units sold per open day (rows) and item (columns). Closed days are absent."""
    open_days = pd.DatetimeIndex(sorted(lines["date"].unique()))
    d = (lines[lines["article"].isin(items)]
         .groupby(["date", "article"])["quantity"].sum().unstack("article"))
    return d.reindex(index=open_days, columns=items).fillna(0.0)


def top_items(lines: pd.DataFrame, n: int = 15) -> list[str]:
    return lines.groupby("article")["quantity"].sum().nlargest(n).index.tolist()


def _same_weekday_history(hist: pd.DataFrame, day: pd.Timestamp, k: int) -> pd.DataFrame:
    same = hist[hist.index.dayofweek == day.dayofweek]
    return same.tail(k)


def predict(hist: pd.DataFrame, day: pd.Timestamp, method: str) -> pd.Series:
    """Forecast every item's units for `day`, using only `hist` (days before `day`)."""
    if method == "yesterday":           # bake what sold on the last open day
        return hist.iloc[-1]
    if method == "last_week":           # bake what sold on the same weekday last time
        same = _same_weekday_history(hist, day, 1)
        return same.iloc[-1] if len(same) else hist.iloc[-1]
    if method == "avg4":                # average of the last 4 same weekdays
        same = _same_weekday_history(hist, day, 4)
        return same.mean() if len(same) else hist.iloc[-1]
    if method == "median4":             # median of the last 4 same weekdays (ignores one-off spikes)
        same = _same_weekday_history(hist, day, 4)
        return same.median() if len(same) else hist.iloc[-1]
    if method in ("avg4_trend", "median4_trend"):
        # scale by the recent trend: last 14 open days vs the 14 before (tourist season, holidays)
        base = predict(hist, day, method.replace("_trend", ""))
        return base * trend_ratio(hist)
    raise ValueError(f"unknown method {method}")


def trend_ratio(hist: pd.DataFrame, window: int = 14, lo: float = 0.7, hi: float = 1.4) -> float:
    recent = hist.tail(window).sum().sum()
    before = hist.iloc[-2 * window:-window].sum().sum() if len(hist) >= 2 * window else recent
    return float(np.clip(recent / before, lo, hi)) if before > 0 else 1.0


METHODS = ["yesterday", "last_week", "avg4", "median4", "avg4_trend", "median4_trend"]
BASELINE = "last_week"   # what a shop typically does today: bake what sold the same day last week


def backtest(demand: pd.DataFrame, start: str, end: str | None = None,
             methods: list[str] = METHODS, warmup: int = 28) -> pd.DataFrame:
    """Walk-forward test over [start, end]. One row per (day, item, method) with prediction and actual."""
    rows = []
    days = demand.index[demand.index >= pd.Timestamp(start)]
    if end is not None:
        days = days[days <= pd.Timestamp(end)]
    for day in days:
        hist = demand[demand.index < day]
        if len(hist) < warmup:
            continue
        actual = demand.loc[day]
        for m in methods:
            pred = predict(hist, day, m).clip(lower=0).round()
            rows.append(pd.DataFrame({"date": day, "item": demand.columns, "method": m,
                                      "pred": pred.values, "actual": actual.values}))
    return pd.concat(rows, ignore_index=True)


def score(bt: pd.DataFrame) -> pd.DataFrame:
    """Per method: WAPE (total error / total sold), units over-baked (waste) and short (lost sales)."""
    e = bt.assign(over=(bt["pred"] - bt["actual"]).clip(lower=0),
                  short=(bt["actual"] - bt["pred"]).clip(lower=0))
    g = e.groupby("method").agg(actual=("actual", "sum"), over=("over", "sum"), short=("short", "sum"))
    g["wape_pct"] = (100 * (g["over"] + g["short"]) / g["actual"]).round(1)
    g["over_pct"] = (100 * g["over"] / g["actual"]).round(1)
    g["short_pct"] = (100 * g["short"] / g["actual"]).round(1)
    return g.sort_values("wape_pct")
