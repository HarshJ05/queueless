# QueueLess

Lunch-rush analytics for food counters: when the rush hits, how much to make tomorrow, and whether pre-order pickup
slots would shorten the queue. Built on 135,356 real orders from a bakery's till records (Jan 2021 - Sep 2022).

**Live dashboard:** https://harshj05.github.io/queueless/

## Findings

- **Rush:** 38.2% of orders arrive between 11:00 and 13:00; the 11:45 slot gets 2.04x the orders of an average slot.
- **Forecast:** "average of the last 4 same weekdays + recent trend" cut forecast error from 35.2% to 32.3% and lost-sales
  units by 16.1% vs copying last week, with no extra waste (walk-forward test on Jan-Sep 2022, method chosen on 2021).
- **Queue:** replaying the 20 busiest days through one counter, 20% pre-orders cut the average rush wait from 78 s to 25 s
  (34-82% depending on the service-time assumption). A second counter removes the queue but costs a person.

What I'd ship and how I'd test it: [PRD.md](PRD.md). Every number explained: [GUIDE.md](GUIDE.md).

## Run

```
pip install -r requirements.txt
pytest -q
python -m queueless.run   # writes site/data.json and results/summary.md
```

| File | What it does |
|---|---|
| `queueless/data.py` | load and clean till records, group lines into orders |
| `queueless/rush.py` | orders per 15-minute slot, peak stats, lunch items |
| `queueless/forecast.py` | next-day demand per item, walk-forward backtest |
| `queueless/queue_sim.py` | counter queue simulation with pre-orders |
| `queueless/run.py` | runs everything, writes the dashboard data |
| `site/` | static dashboard (GitHub Pages) |

Data: "French Bakery Daily Sales" by Matthieu Gimbert on Kaggle, used here as a stand-in for a cafeteria counter.
