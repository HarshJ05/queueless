"""When is the counter busiest, and what do people buy in the rush?"""
from __future__ import annotations

import pandas as pd

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
LUNCH = ("11:00", "13:00")  # the window we call "lunch rush"


def slot_profile(tix: pd.DataFrame, freq: str = "15min") -> pd.DataFrame:
    """Average orders per time slot for each weekday.

    Averages over the days the shop was open on that weekday (days with at
    least one order), so closed days do not pull the average down.
    Returns a table: rows = slot start time ("HH:MM"), columns = Mon..Sun.
    """
    t = tix.copy()
    t["slot"] = t["dt"].dt.floor(freq).dt.strftime("%H:%M")
    t["dow"] = t["dt"].dt.dayofweek
    counts = t.groupby(["dow", "date", "slot"]).size().rename("n").reset_index()
    open_days = t.groupby("dow")["date"].nunique()
    total = counts.groupby(["slot", "dow"])["n"].sum().unstack("dow").fillna(0)
    prof = total / open_days
    prof.columns = [WEEKDAYS[d] for d in prof.columns]
    return prof.sort_index()


def busiest_slots(tix: pd.DataFrame, n: int = 10, freq: str = "15min") -> pd.DataFrame:
    """The n busiest individual 15-minute windows in the whole history."""
    s = tix.groupby(tix["dt"].dt.floor(freq)).size().sort_values(ascending=False).head(n)
    return s.rename("orders").reset_index().rename(columns={"dt": "slot"})


def rush_summary(tix: pd.DataFrame, freq: str = "15min") -> dict:
    """Headline numbers about the rush."""
    prof = slot_profile(tix, freq)
    avg_all = prof.mean(axis=1)
    open_slots = avg_all[avg_all >= 1.0]               # slots with at least ~1 order on average
    peak_slot = avg_all.idxmax()
    in_lunch = tix["dt"].dt.strftime("%H:%M").between(LUNCH[0], LUNCH[1], inclusive="left")
    per_slot = tix.groupby(tix["dt"].dt.floor(freq)).size()
    return {
        "days": int(tix["date"].nunique()),
        "orders": int(len(tix)),
        "peak_slot": peak_slot,
        "peak_slot_avg_orders": round(float(avg_all.max()), 1),
        "open_slot_avg_orders": round(float(open_slots.mean()), 1),
        "peak_to_avg": round(float(avg_all.max() / open_slots.mean()), 2),
        "lunch_share_pct": round(100 * float(in_lunch.mean()), 1),
        "busiest_weekday": prof.sum().idxmax(),
        "p95_slot_orders": float(per_slot.quantile(0.95)),
        "max_slot_orders": int(per_slot.max()),
    }


def lunch_items(lines: pd.DataFrame, top: int = 12) -> pd.DataFrame:
    """Items sold mostly in the lunch window.

    lunch_share = share of the item's units sold 11:00-13:00. Compared with the
    shop-wide share, so 'index' > 1 means the item is a lunch-rush item.
    """
    hm = lines["dt"].dt.strftime("%H:%M")
    lun = hm.between(LUNCH[0], LUNCH[1], inclusive="left")
    by = lines.assign(lunch=lun * lines["quantity"]).groupby("article").agg(
        units=("quantity", "sum"), lunch_units=("lunch", "sum"))
    by = by[by["units"] >= 1000]
    overall = by["lunch_units"].sum() / by["units"].sum()
    by["lunch_share_pct"] = (100 * by["lunch_units"] / by["units"]).round(1)
    by["index"] = (by["lunch_units"] / by["units"] / overall).round(2)
    return by.sort_values("lunch_units", ascending=False).head(top).reset_index()
