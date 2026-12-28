# Burn-rate alerts

## Concept

**The goal:** wake someone at night only when quality or cost is going wrong fast enough to matter, and open a ticket for working hours when it is going wrong slowly. **What you build:** `threshold`, the burn rate at which each rule fires, `totals`, a window of traffic, `quality_burn` and `cost_burn`, how fast each budget is being used, and `alerts`, the rules that fire now, each checked over a long and a short window together. **Why:** an alert on every bad five minutes pages someone for a blip that fixed itself; an alert on the month's total comes days after the customer noticed. Both get switched off.

Step 6.2 watches each slice's pass rate over a rolling week, which is sure and slow: a drop that starts on the 25th is reported on the 27th. Step 6.3 reports each customer's cost per day. Neither answers the question at 02:00: every request has been failing for ten minutes, or a retry loop has been calling the model twenty times a request for an hour; does someone get up? This step answers it with the method of the [Google SRE workbook's chapter on alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

## Theory

**A budget for quality, and one for cost.** A **service level objective** (SLO) is a target over a period. Here, agreed with the customer: 98% of requests pass every check of step 5.1 over 30 days, the bar of criteria C2 and C4 (step 1.5). The other 2% is the **error budget**: the failures the agreement allows. The cost has a budget too: `COST_BUDGET`, 120 of course 2's invented credits over the same 30 days, agreed with the budget owner. Normal traffic, about 7,000 requests a day at step 6.3's prices, spends about 86% of it.

**The burn rate.** The **burn rate** is how fast a budget is being used, compared with the pace that would use exactly all of it over the period. For quality, it is the share of requests that failed divided by the share allowed to fail: 2% failing burns at 1, 4% at 2, and 100% at 50. For cost, it is what a window cost divided by the budget's share for a window that long: 120 credits over 30 days is a sixth of a credit an hour, so spending 2.4 credits in an hour burns at 14.4. A burn rate of 1 uses the budget exactly on time; at 14.4, the month's budget would be gone in 50 hours.

**From a share of the budget to a threshold.** A rule says how much of the budget may go in how long before someone is told. The workbook's three rules, in `RULES`, are: 2% of the budget in one hour, or 5% in six hours, pages someone at once; 10% in three days opens a ticket for working hours. `threshold` turns each into a burn rate: the share times the period divided by the window. 2% of 30 days (720 hours) in one hour is 0.02 × 720 = 14.4; 5% in 6 hours is 6; 10% in 3 days (72 hours) is 1. These are the workbook's numbers, not this course's: a team that agrees another period or other shares gets other thresholds from the same formula.

**Two windows, both above the line.** Each rule is checked over a **long window** (1 hour, 6 hours, 3 days) and a **short window**, a twelfth of it (5 minutes, 30 minutes, 6 hours), as the workbook recommends, and fires only when the burn rate is above the threshold in both:

- The long window stops a short blip from paging. With traffic steady at 24 requests every five minutes, every request fails from 02:00 to 02:10: the last five minutes burn at 50, but the last hour at about 8.3. Ten minutes of total failure use about 1.2% of the month's budget, below the 2% that pages; nobody is woken. With the short window alone, this pages someone for an outage that is over before they open their laptop. The example assumes steady traffic: the burn rate is a share of the window's requests, so if the volume surges during the ten minutes, the failed requests are a larger share of the hour and the same ten minutes can page.
- The short window stops an alert from ringing after the problem has gone. Every request fails from 02:00 to 02:20, which pages at 02:20, after four bad buckets of the hour's twelve (more than 28.8% of the hour failing burns above 14.4). From 02:25, the hour still burns at about 16.7, but the last five minutes are clean, so the alert resets. With the long window alone, it would page for another half hour about a problem already fixed.

A slow burn, 3% failing for three days, burns at 1.5 and opens only a ticket: the budget would be gone in 20 days, which is a problem for Monday, not for 3 a.m. The same rules watch cost: a retry loop that calls the model twenty times a request for an hour burns at about 17 and pages; a longer prompt that triples every request's cost burns at about 2.6, and after normal days it opens a ticket within about six hours, once the three days as a whole are past their share, and pages nobody.

**Exact numbers.** A rule fires only when a burn rate is strictly above its threshold, so a rate exactly at it must come out exactly at it. In floating point, 1 failure in 10,000 against a target of 99.99% comes out at 1.0000000000001, and a ticket would open for a service using its budget exactly on time. `threshold`, `quality_burn` and `cost_burn` therefore work in Python's `Fraction`, exact ratios of whole numbers, with each decimal read through its text, so 0.9999 is exactly 9,999/10,000; the `Alert` shows the results as ordinary numbers.

**Buckets.** The traffic is kept as five-minute **buckets**, each with its requests, failed requests and cost, as a metrics system keeps it. A window holds the buckets that start within it, and a bucket that starts at `now` has not happened yet. A window with no requests has no quality burn rate, so its rule does not fire: no data is not an outage, and traffic that stops needs a rule of its own.

**Where the numbers come from.** The failed count is step 5.1's checks, which see every request; the cost is step 6.3's, read before step 4.5's sampler. Both come from the service, not from the kept traces, which would undercount. [Langfuse 101, lesson 15](https://github.com/IcodeNet/langfuse-101/tree/main/15-sessions-users-production) shows cost monitoring and alerts inside Langfuse, whose [spend alerts](https://langfuse.com/docs/observability/features/token-and-cost-tracking) notify when spend crosses a threshold; a burn rate adds the question a threshold cannot answer: how fast.

## Check questions

```question
id: why-14-4
prompt: Where does the page threshold of 14.4 come from?
options:
  - It is the rate at which 2% of the 30-day budget is used in one hour, 0.02 × 720 hours
  - It is the number of failures in an hour
  - It is chosen at random
answer: It is the rate at which 2% of the 30-day budget is used in one hour, 0.02 × 720 hours
explanation: >-
  A burn rate of 1 uses the whole budget over the 30 days. Using 2% of it in one hour of 720 means burning 14.4
  times faster than that. The same formula gives 6 for 5% in 6 hours and 1 for 10% in 3 days.
```

```question
id: short-spike
prompt: Traffic is steady, and every request fails for ten minutes at 02:00, then recovers. Why does no rule page anyone?
options:
  - Because the five-minute burn rate is low
  - Because the hour's burn rate, about 8.3, is below 14.4, so the outage has not used enough of the month's budget to wake someone, even though the five-minute rate was 50
  - Because alerts are off at night
answer: Because the hour's burn rate, about 8.3, is below 14.4, so the outage has not used enough of the month's budget to wake someone, even though the five-minute rate was 50
explanation: >-
  A rule fires only when both windows are above the threshold. Checking the short window alone pages someone for an
  outage that is over before they look.
```

```question
id: reset
prompt: The outage lasts from 02:00 to 02:20. At 02:25 the hour still burns at about 16.7. Why has the page stopped?
options:
  - Because the last five minutes burn at 0, below 14.4, so the short window says the problem is no longer happening
  - Because the hour is below 14.4
  - Because pages last ten minutes
answer: Because the last five minutes burn at 0, below 14.4, so the short window says the problem is no longer happening
explanation: >-
  The long window remembers the outage for an hour. The short window, a twelfth of it, lets the alert reset within
  minutes of the fix.
```

```question
id: page-or-ticket
prompt: In your own words, why does a slow burn open a ticket instead of paging someone?
answer: >-
  Because at a burn rate of 1.5 the month's budget lasts 20 days: it needs fixing this week, by someone at work,
  not at 3 a.m. Paging for it would teach people to ignore pages, and the pages that matter would be missed.
explanation: >-
  The three rules split urgency by how much budget goes how fast: 2% in an hour or 5% in six hours is urgent; 10%
  in three days is real and slow.
```

## Hands-on

`main.py` holds `TARGET`, `PERIOD`, `COST_BUDGET`, `BUCKET`, the `Rule`, `Bucket` and `Alert` models, `RULES` and `steady`, which makes buckets of normal traffic. Write five functions, and read `test_main.py` first:

- `threshold(rule)` turns a rule's share of the budget into a burn rate.
- `totals(buckets, now, length)` adds up the buckets of one window.
- `quality_burn(requests, failed)` and `cost_burn(cost, length)` give the two burn rates.
- `alerts(buckets, now)` lists every rule that fires, both windows above the threshold.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/66   # this step's folder: 66 is step 6.4
python main.py
```

It prints the three thresholds, then a night with a ten-minute outage at 02:00, and shows that no rule fires.

## Recap and next

Quality and cost each have a budget, and a rule fires only when it is being used fast in both a long and a short window: a page for fast burns, a ticket for slow ones. **Next:** step 6.5 writes every alert as a rule with an owner, a minimum count, a quiet period and a runbook, and tests the rules on recorded days.
