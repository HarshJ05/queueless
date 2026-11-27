# QueueLess: guide to every number

Read this before an interview. Each section says what was done, why, and how to explain it.

## The question

At lunchtime everyone reaches the counter at the same time. Three things go wrong:
1. **Queues**: people with short breaks wait or give up.
2. **Sold-out items**: favourites run out because the kitchen guessed low.
3. **Waste**: the kitchen guessed high and throws food away.

QueueLess measures each of these on real data and tests two fixes: a better daily forecast and pre-order pickup slots.

## The data

"French Bakery Daily Sales" from Kaggle (uploaded by Matthieu Gimbert): the real till records of a bakery in France,
2 Jan 2021 to 30 Sep 2022. Each row is one line of a receipt: date, time (to the minute), receipt number, item,
quantity, unit price. 234,005 rows.

Cleaning (`queueless/data.py`):
- Removed refunds (quantity 0 or less) and zero-price lines.
- Removed till keys that are not real items ("." and "DIVERS ..." miscellaneous keys).
- Result: 230,265 sale lines, 135,356 receipts, 600 open days.

One receipt = one customer at the counter, so receipts are our "orders".

**Why a bakery and not a cafeteria?** No office cafeteria publishes order data. A bakery counter has the same shape:
one counter, a sharp lunch rush (sandwich combos), and items made in the morning that can sell out or be wasted.
Say this openly in an interview: it's a stand-in, and the method works on any cafeteria's order log.

## 1. The rush (`queueless/rush.py`)

- Count orders in every 15-minute slot of every day.
- For each weekday, average over the days the shop was open (closed days would pull the average down).

Results:
- Busiest slot on average: **11:45**, with **12.3 orders**, **2.04x** an average open slot (6.0).
- **38.2%** of all orders arrive in 11:00-13:00.
- Busiest weekday: Sunday. Busiest single slot in the data: 38 orders in 15 minutes.

Lunch items: "index" = (item's share of units sold at lunch) / (the shop's overall share). Above 1 means a lunch item.
Formule sandwich (a sandwich combo) sells 68.3% of its units at lunch (index 2.05); tartelette 48.4% (1.45).
Croissants are morning items (index 0.28).

## 2. Forecast (`queueless/forecast.py`)

Goal: tomorrow's units for each of the 15 best-selling items.

Methods compared:
| Method | Rule |
|---|---|
| Same as yesterday | copy the last open day |
| Same as last week (**baseline**) | copy the same weekday last week; what many shops do |
| Average / median of last 4 | average (or median) of the last 4 same weekdays |
| ... + recent trend | multiply by (last 14 open days ÷ the 14 before), limited to 0.7-1.4, to follow the tourist season |

**Fair testing:**
- **Walk-forward**: the forecast for day D uses only days before D. A test checks that changing a future day never
  changes an earlier forecast.
- **Choose on one period, report on another**: the method was chosen on Jul-Dec 2021 (validation). The numbers below
  are Jan-Sep 2022 (test), which played no part in the choice. Choosing on the test period would make results look better
  than they are.

Metrics:
- **WAPE** = (units over + units short) ÷ units actually sold. Lower is better.
- **Over** = made but not sold → waste. **Short** = wanted but not there → lost sales.

Results on Jan-Sep 2022:
| Method | WAPE | Over (waste) | Short |
|---|---|---|---|
| Average of last 4 + trend (chosen) | 32.3% | 17.8% | 14.5% |
| Same as last week (baseline) | 35.2% | 17.9% | 17.3% |

So the chosen method cut lost-sales units by **16.1%** and over-baked units by 0.5% (about the same waste).

Honest note: on the test period, "median of last 4 + trend" did slightly better (31.7%) than the chosen method. It was
not picked because the choice had to be made on the validation period, where the two were almost tied (27.6% vs 27.5%).
This is normal and the right way to report it.

Note: the till only records sales. If an item sold out, real demand was higher than recorded sales, so the true
"short" is probably higher than measured for every method.

## 3. Queue simulation (`queueless/queue_sim.py`)

The till records when each order was paid, not how long people queued, so wait time has to be simulated.

**How it works:** take a real day's orders in time order and run them through a counter, first come first served.
If the counter is busy when a customer arrives, they wait until it's free.

**Assumptions** (all in one place in the code, easy to change):
- A customer arrives at the minute they paid, at a random second within that minute (fixed seed, repeatable).
- A walk-in order takes **25 s + 8 s for each extra item** (average 30.6 s).
- A pre-order pickup takes **10 s** (already paid, bag already packed).
- Which customers pre-order is random.

**Days used:** the 20 days with the most orders between 11:00 and 13:00 (mostly summer Sundays), and 20 typical days
(median lunch volume) for comparison.

Results, one counter, 11:00-13:00:
| Pre-order share | Avg wait (peak days) | 90th percentile | Avg wait (typical day) |
|---|---|---|---|
| 0% | 77.5 s | 173.8 s | 4.7 s |
| 20% | 24.7 s | 67.8 s | 3.3 s |
| 50% | 11.2 s | 36.9 s | 2.1 s |

Two counters, no pre-orders, peak days: 1.6 s average.

**Why does a small change help so much?** On peak days the counter is busy 86-92% of the time between 11:00 and 11:45.
Near full capacity, waiting time rises very steeply (a basic result of queueing theory), so taking even a little load
off the counter cuts the wait a lot.

**Sensitivity** (how much the answer depends on the 25 s assumption), average wait on peak days:
| Walk-in base time | 0% pre-order | 20% pre-order | Cut |
|---|---|---|---|
| 20 s | 18.2 s | 12.0 s | 34% |
| 25 s | 77.5 s | 24.7 s | 68% |
| 30 s | 397.3 s | 72.9 s | 82% |

So the exact numbers depend on service time, but the direction is the same in all cases: pre-orders help, and they help
more the busier the counter is. To use this for a real cafeteria, time 50 orders at the counter and put the real number in.

## 4. What I'd recommend (see PRD.md)

1. Pre-order pickup slots for 11:00-13:00.
2. A second counter only on forecast peak days.
3. Plan production with the chosen forecast.
4. Lunch items first in the pre-order menu.
5. A/B test by counter/site (not by person, because everyone shares one queue).

## Likely interview questions

- *Why randomise by site and not by user?* Everyone shares the same queue. If half the users pre-order, the other half
  also waits less, so a user-level test would underestimate the effect (the groups affect each other).
- *What's your north-star metric?* Average wait in the 11:00-13:00 window, with guardrails on waste, cancellations and total orders.
- *Limitations?* Bakery stand-in for a cafeteria; simulated service times; sales are not true demand when items sell out;
  random choice of who pre-orders (in reality big orders might pre-order more, which would help even more).
- *How would you get the real data at HungerBox?* Order timestamps and pickup timestamps from the app, plus counter
  token times. Then the wait can be measured directly and the simulation calibrated.

## Run it

```
pip install -r requirements.txt
pytest -q                 # 14 tests
python -m queueless.run   # writes site/data.json and results/summary.md
```
