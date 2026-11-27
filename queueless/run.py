"""Run the whole study and write results for the dashboard.

    python -m queueless.run

Writes site/data.json (read by site/index.html) and results/summary.md.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

from . import data, forecast as fc, queue_sim as qs, rush

ROOT = Path(__file__).resolve().parent.parent
VALID = ("2021-07-01", "2021-12-31")   # used to choose the forecast method
TEST_START = "2022-01-01"              # reported results: Jan-Sep 2022, never used for choosing
BUSY_DAYS = 20
SHARES = (0, 0.1, 0.2, 0.3, 0.4, 0.5)


def busiest_rush_days(tix: pd.DataFrame, n: int = BUSY_DAYS) -> list[pd.Timestamp]:
    hm = tix["dt"].dt.strftime("%H:%M")
    lunch = tix[hm.between(*rush.LUNCH, inclusive="left")]
    return list(lunch.groupby("date").size().nlargest(n).index)


def typical_rush_days(tix: pd.DataFrame, n: int = BUSY_DAYS) -> list[pd.Timestamp]:
    hm = tix["dt"].dt.strftime("%H:%M")
    per_day = tix[hm.between(*rush.LUNCH, inclusive="left")].groupby("date").size()
    mid = per_day[(per_day >= per_day.quantile(0.45)) & (per_day <= per_day.quantile(0.55))]
    return list(mid.index[:n])


def main() -> dict:
    lines = data.load_lines()
    tix = data.tickets(lines)

    # 1. Rush
    summary = rush.rush_summary(tix)
    prof = rush.slot_profile(tix)
    prof = prof.loc["07:00":"19:45"]
    items_lunch = rush.lunch_items(lines)

    # 2. Forecast: choose on validation, report on test
    items = fc.top_items(lines, 15)
    demand = fc.daily_demand(lines, items)
    val = fc.score(fc.backtest(demand, *VALID))
    chosen = val.index[0]
    test = fc.score(fc.backtest(demand, TEST_START))
    base = test.loc[fc.BASELINE]
    best = test.loc[chosen]

    # 3. Queue simulation
    mean_service = float((qs.BASE_S + qs.PER_EXTRA_LINE_S * (tix["lines"] - 1)).mean())
    busy = busiest_rush_days(tix)
    typical = typical_rush_days(tix)
    busy_1 = qs.scenario_table(tix, busy, SHARES, servers=1)
    busy_2 = qs.scenario_table(tix, busy, SHARES, servers=2)
    typ_1 = qs.scenario_table(tix, typical, SHARES, servers=1)
    sens = {f"{b:.0f}s": qs.scenario_table(tix, busy, SHARES, servers=1, base_s=b).to_dict("records")
            for b in (20.0, 25.0, 30.0)}

    busy_prof = (tix[tix["date"].isin(busy)].assign(slot=lambda t: t["dt"].dt.floor("15min").dt.strftime("%H:%M"))
                 .groupby("slot").size() / len(busy)).reindex(prof.index).fillna(0)
    util_busy = (busy_prof * mean_service / 900).round(2)

    out = {
        "summary": summary,
        "profile": {"slots": list(prof.index), "weekdays": {c: prof[c].round(2).tolist() for c in prof.columns},
                    "busy_days": busy_prof.round(2).tolist()},
        "utilisation_busy": util_busy.tolist(),
        "lunch_items": items_lunch.to_dict("records"),
        "forecast": {
            "items": items, "valid_period": VALID, "test_start": TEST_START, "chosen": chosen,
            "baseline": fc.BASELINE, "validation": val.reset_index().to_dict("records"),
            "test": test.reset_index().to_dict("records"),
            "headline": {
                "wape_baseline": float(base["wape_pct"]), "wape_chosen": float(best["wape_pct"]),
                "short_cut_pct": round(100 * (1 - best["short"] / base["short"]), 1),
                "over_cut_pct": round(100 * (1 - best["over"] / base["over"]), 1),
            },
        },
        "queue": {
            "assumptions": {"base_s": qs.BASE_S, "per_extra_line_s": qs.PER_EXTRA_LINE_S, "pickup_s": qs.PICKUP_S,
                            "mean_walkin_service_s": round(mean_service, 1), "window": rush.LUNCH,
                            "busy_days": [d.strftime("%Y-%m-%d") for d in busy]},
            "busy_1_counter": busy_1.to_dict("records"),
            "busy_2_counters": busy_2.to_dict("records"),
            "typical_1_counter": typ_1.to_dict("records"),
            "sensitivity_base_service": sens,
        },
    }
    (ROOT / "site").mkdir(exist_ok=True)
    (ROOT / "site" / "data.json").write_text(json.dumps(out, indent=1, default=str))
    write_markdown(out)
    return out


def write_markdown(o: dict) -> None:
    s, f, q = o["summary"], o["forecast"], o["queue"]
    b1 = pd.DataFrame(q["busy_1_counter"]).set_index("preorder_pct")
    md = [
        "# QueueLess results", "",
        f"Data: {s['orders']:,} orders over {s['days']} open days (Jan 2021 - Sep 2022).", "",
        "## Rush",
        f"- Busiest 15-minute slot on average: {s['peak_slot']} with {s['peak_slot_avg_orders']} orders, "
        f"{s['peak_to_avg']}x the average open slot ({s['open_slot_avg_orders']}).",
        f"- {s['lunch_share_pct']}% of all orders fall in 11:00-13:00. Busiest weekday: {s['busiest_weekday']}.",
        f"- Busiest single slot in the data: {s['max_slot_orders']} orders in 15 minutes.", "",
        "## Forecast (walk-forward, test Jan-Sep 2022)",
        f"- Method chosen on Jul-Dec 2021: {f['chosen']}.",
        f"- Error (WAPE): {f['headline']['wape_chosen']}% vs {f['headline']['wape_baseline']}% for '{f['baseline']}'.",
        f"- Units short (lost sales) cut by {f['headline']['short_cut_pct']}%; units over-baked cut by {f['headline']['over_cut_pct']}%.", "",
        f"## Queue (one counter, {len(q['assumptions']['busy_days'])} busiest days, 11:00-13:00)",
        b1.to_markdown(), "",
    ]
    (ROOT / "results").mkdir(exist_ok=True)
    (ROOT / "results" / "summary.md").write_text("\n".join(md))


if __name__ == "__main__":
    o = main()
    print((ROOT / "results" / "summary.md").read_text())
