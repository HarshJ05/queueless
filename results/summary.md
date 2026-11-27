# QueueLess results

Data: 135,356 orders over 600 open days (Jan 2021 - Sep 2022).

## Rush
- Busiest 15-minute slot on average: 11:45 with 12.3 orders, 2.04x the average open slot (6.0).
- 38.2% of all orders fall in 11:00-13:00. Busiest weekday: Sun.
- Busiest single slot in the data: 38 orders in 15 minutes.

## Forecast (walk-forward, test Jan-Sep 2022)
- Method chosen on Jul-Dec 2021: avg4_trend.
- Error (WAPE): 32.3% vs 35.2% for 'last_week'.
- Units short (lost sales) cut by 16.1%; units over-baked cut by 0.5%.

## Queue (one counter, 20 busiest days, 11:00-13:00)
|   preorder_pct |   mean_wait_s |   p90_wait_s |   worst_wait_s |
|---------------:|--------------:|-------------:|---------------:|
|              0 |          77.5 |        173.8 |          239   |
|             10 |          39.8 |        104.7 |          161.2 |
|             20 |          24.7 |         67.8 |          126.2 |
|             30 |          18   |         52.2 |          100.5 |
|             40 |          14.2 |         44.4 |           92.5 |
|             50 |          11.2 |         36.9 |           84.7 |
