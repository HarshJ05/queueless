import numpy as np
import pandas as pd
import pytest

from queueless import data, forecast as fc, queue_sim as qs, rush


# ---------- data ----------
def raw_rows():
    return pd.DataFrame({
        "date": ["2021-01-02"] * 5,
        "time": ["11:00", "11:00", "11:05", "11:20", "12:10"],
        "ticket_number": [1.0, 1.0, 2.0, 3.0, 4.0],
        "article": ["BAGUETTE", "COOKIE", "BAGUETTE", ".", "CROISSANT"],
        "Quantity": [2.0, 1.0, -1.0, 1.0, 3.0],
        "unit_price": ["0,90 €", "1,20 €", "0,90 €", "0,50 €", "1,10 €"],
    })


def test_clean_drops_refunds_and_non_items():
    lines = data.clean_lines(raw_rows())
    assert set(lines["ticket"]) == {1, 4}          # ticket 2 was a refund, ticket 3 a placeholder key
    assert lines["price"].tolist() == [0.9, 1.2, 1.1]
    assert lines.loc[lines["article"] == "BAGUETTE", "revenue"].item() == pytest.approx(1.8)


def test_tickets_one_row_per_receipt():
    t = data.tickets(data.clean_lines(raw_rows()))
    assert len(t) == 2
    assert t.loc[t["ticket"] == 1, "lines"].item() == 2
    assert t.loc[t["ticket"] == 1, "units"].item() == 3


# ---------- rush ----------
def make_tix(times_by_day):
    rows = []
    for day, times in times_by_day.items():
        for i, tm in enumerate(times):
            rows.append({"dt": pd.Timestamp(f"{day} {tm}"), "lines": 1})
    t = pd.DataFrame(rows)
    t["date"] = t["dt"].dt.normalize()
    return t


def test_slot_profile_averages_over_open_days_only():
    # Two Saturdays: 4 orders at 11:00-11:15 on the first, 2 on the second -> average 3
    t = make_tix({"2021-01-02": ["11:01", "11:02", "11:03", "11:14"], "2021-01-09": ["11:05", "11:10"]})
    prof = rush.slot_profile(t)
    assert prof.loc["11:00", "Sat"] == pytest.approx(3.0)


def test_rush_summary_finds_peak():
    t = make_tix({"2021-01-04": ["09:00"] + ["11:45"] * 5 + ["16:00"]})
    s = rush.rush_summary(t)
    assert s["peak_slot"] == "11:45"
    assert s["max_slot_orders"] == 5


# ---------- forecast ----------
def toy_demand():
    idx = pd.bdate_range("2021-01-04", periods=60)
    rng = np.random.default_rng(1)
    return pd.DataFrame({"A": 10 + idx.dayofweek * 2 + rng.integers(0, 3, 60), "B": 5.0}, index=idx)


def test_last_week_uses_same_weekday():
    d = toy_demand()
    day = d.index[-1]
    hist = d[d.index < day]
    expected = hist[hist.index.dayofweek == day.dayofweek].iloc[-1]
    pd.testing.assert_series_equal(fc.predict(hist, day, "last_week"), expected)


def test_backtest_has_no_look_ahead():
    """Changing a future day must not change any earlier forecast."""
    d = toy_demand()
    bt1 = fc.backtest(d, "2021-02-15")
    d2 = d.copy()
    d2.iloc[-1] = 999
    bt2 = fc.backtest(d2, "2021-02-15")
    last = d.index[-1]
    a = bt1[bt1["date"] < last].reset_index(drop=True)
    b = bt2[bt2["date"] < last].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)


def test_score_counts_over_and_short():
    bt = pd.DataFrame({"method": ["m", "m"], "pred": [12, 8], "actual": [10, 10]})
    s = fc.score(bt).loc["m"]
    assert s["over"] == 2 and s["short"] == 2 and s["wape_pct"] == 20.0


def test_constant_demand_is_forecast_exactly():
    d = toy_demand()[["B"]]
    s = fc.score(fc.backtest(d, "2021-02-15"))
    assert (s["wape_pct"] == 0).all()


# ---------- queue ----------
def test_single_counter_queue_by_hand():
    # arrivals 0, 1, 2 s; each takes 10 s -> waits 0, 9, 18
    w = qs.simulate(np.array([0.0, 1.0, 2.0]), np.array([10.0, 10.0, 10.0]), servers=1)
    assert w.tolist() == [0.0, 9.0, 18.0]


def test_two_counters_share_the_load():
    w = qs.simulate(np.array([0.0, 1.0, 2.0]), np.array([10.0, 10.0, 10.0]), servers=2)
    assert w.tolist() == [0.0, 0.0, 8.0]


def test_no_wait_when_customers_are_spread_out():
    w = qs.simulate(np.arange(0, 1000, 100.0), np.full(10, 30.0))
    assert (w == 0).all()


def test_preorders_never_increase_waiting():
    t = make_tix({"2021-01-03": [f"11:{m:02d}" for m in range(0, 60) for _ in range(2)]})
    t["lines"] = 2
    base = qs.rush_stats(qs.day_waits(t, 0.0, seed=3))
    more = qs.rush_stats(qs.day_waits(t, 0.5, seed=3))
    assert more["mean_wait_s"] <= base["mean_wait_s"]


def test_simulation_is_repeatable():
    t = make_tix({"2021-01-03": ["11:00"] * 20})
    t["lines"] = 1
    a = qs.day_waits(t, 0.3, seed=7)
    b = qs.day_waits(t, 0.3, seed=7)
    pd.testing.assert_frame_equal(a, b)


# ---------- real data (skipped if the CSV is missing) ----------
@pytest.mark.skipif(not data.DATA_PATH.exists(), reason="data file not present")
def test_real_data_shape():
    lines = data.load_lines()
    t = data.tickets(lines)
    assert lines["dt"].min() >= pd.Timestamp("2021-01-01")
    assert t["date"].nunique() == 600
    assert (lines["quantity"] > 0).all() and (lines["price"] > 0).all()
