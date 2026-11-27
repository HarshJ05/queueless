# PRD: Pre-order pickup slots for the lunch rush

Owner: Harsh Jindal · Status: proposal, based on the QueueLess analysis

## 1. Problem

In an office cafeteria (or any food counter), most orders arrive in a short lunch window. In the bakery data used here,
38.2% of all orders arrive between 11:00 and 13:00, and the busiest 15-minute slot (11:45) gets 2.04 times as many
orders as an average open slot. On peak days one counter is close to full capacity, so queues build up:
in the simulation, the average customer on the 20 busiest days waits 1 min 18 s, and 1 in 10 waits nearly 3 minutes.

People with a short lunch break skip the queue, and the cafeteria loses those orders.

## 2. Users

| User | What they want | Pain today |
|---|---|---|
| Employee with a 30-45 min break | Get food fast, get what they wanted | Queue at 12:00, favourite item sold out |
| Food vendor at the counter | Serve more orders in the rush, waste less | Rush is chaotic; over- or under-produces |
| Facilities / cafeteria admin | Happy employees, fewer complaints | No data on queues or wait times |

## 3. Proposal

Let employees order and pay in the app before the rush and pick a **15-minute pickup slot**. The vendor packs these orders
before the slot, and pickup at the counter takes about 10 seconds instead of about 30.

- Slots from 11:00 to 13:00, capacity set per slot so pickups do not crowd out walk-ins.
- Lunch items shown first (sandwich combos and tartelettes sell 68% and 48% of their units in this window).
- Vendor screen: list of pre-orders per slot, sorted by pickup time.
- Daily production plan per item from the forecast (average of the last 4 same weekdays, scaled by the recent trend).

Out of scope for v1: delivery to desks, group orders, dynamic pricing.

## 4. Expected impact (from the simulation, see GUIDE.md)

| Pre-order share | Average wait, peak days | 90th percentile wait |
|---|---|---|
| 0% | 1 min 18 s | 2 min 54 s |
| 20% | 25 s | 1 min 08 s |
| 40% | 14 s | 44 s |

The size of the gain depends on how long a walk-in order takes. With 20 s per order the average wait falls 34% at 20%
pre-orders; with 30 s it falls 82%. On a normal (median) day the wait is already about 5 seconds, so the feature mainly
helps on peak days.

Alternative considered: a second counter on peak days. In the simulation it removes the queue almost completely
(about 2 s average), but costs a staff member. Pre-orders get most of the gain with the same staff, and a second
counter can be added only on forecast peak days.

## 5. Metrics

**Primary:** average wait in the 11:00-13:00 window (measured from app check-in or a counter camera/token system).

**Secondary:**
- Share of rush orders that are pre-orders (adoption)
- Orders per day in the rush window (do we win back people who skipped the queue?)
- Items sold out before 13:00 (count per week)

**Guardrails:**
- Pre-order no-shows and cancellations
- Units thrown away at closing (waste)
- Walk-in wait must not get worse (pickups must not jump the queue unfairly)

## 6. A/B test plan

- **Unit:** cafeteria (counter), not person, because all customers share one queue. Randomising people would mix both
  groups in the same queue.
- **Design:** switch the feature on at half of the comparable counters/sites, or alternate weeks at one site
  (week A on, week B off) for 6-8 weeks so every weekday appears in both arms.
- **Success:** at least 30% lower average rush wait, with no rise in waste and no drop in total orders.
- **Watch for:** novelty effect in week 1, and weather or holidays (compare same weekdays).

## 7. Risks

| Risk | Mitigation |
|---|---|
| Customers don't adopt it | Push reminder at 11:15 with the day's menu; reorder last order in one tap |
| No-shows leave packed food | Pay at order time; release unclaimed orders 15 min after the slot |
| Vendors can't pack ahead | Cap each slot; start with lunch combos only |

## 8. Release plan

1. Pilot at one counter for 2 weeks, combos only.
2. A/B test across sites for 6-8 weeks.
3. Roll out with slot capacity set from each site's own rush profile.
