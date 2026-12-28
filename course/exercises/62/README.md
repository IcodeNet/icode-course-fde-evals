# Score drift

## Concept

**The goal:** say when a slice's live quality has fallen below what is normal for it, and only when the evidence shows it. **What you build:** `window_totals`, a slice's passes over a rolling week, `slice_status`, which puts Wilson's interval around the rate and compares it with the slice's baseline, and `score_drift`, the report for every slice, including one with no baseline yet. **Why:** a pass rate moves a little every day by chance, and a small slice moves a lot. An alert on every wobble is ignored within a week; no alert at all lets WhatsApp customers find the problem first.

Step 6.1 says when the mix of requests moves. It does not say whether the answers got worse: WhatsApp requests may be read as well as email ones. Module 5 gives the evidence for that: step 5.1 scores every request with code checks, so every day has a pass rate per slice, and step 5.2 adds a judged sample. Nothing yet reads those scores over time and decides that a slice is worse. This step does it for the check scores of step 5.1, which cover every request; the same rule applies to the judged sample's rate per slice.

## Theory

**A baseline per slice.** "Worse" needs a "normal" to compare with. `BASELINES` holds each slice's **baseline**: the share of its requests that passed every check in the four weeks after go-live, agreed with the planners: 97% for email, 96% for portal, 93% for WhatsApp. Each slice has its own, because WhatsApp messages are short and informal and never scored as high as email. A slice with no baseline, such as phone, which opened this month (step 6.1), is reported as "no baseline": the code does not invent one, and agreeing one is the planners' decision.

**A rolling week, each slice on its own.** One day of WhatsApp is about 50 requests on a weekday and 18 on a Saturday. `window_totals` adds up a slice's passes and scored requests over the **rolling window**: the last `WINDOW_DAYS` days, 7, ending on the day reported, both ends included. A whole week keeps the same weekdays in every window, so a quiet weekend does not look like a drop. Each slice is added up on its own. **Pooling** the slices, adding them together, hides the slice that matters: in the week to 27 January WhatsApp passes 241 of 275 requests, 87.6%, while all four slices together pass 95.9%, well above WhatsApp's 93%, so a pooled rate would raise no alarm for it.

**Worse, beyond chance.** Step 1.5's **Wilson interval** gives the range of rates that the window's passes are consistent with, at 95%. `slice_status` calls a slice **worse** only when the interval's high end is below the baseline: even the best rate the window allows is under normal. The point rate alone is not enough. 185 of 200 is 92.5%, below WhatsApp's 93%, but its interval reaches about 95%, so chance explains it; 160 of 200 is 80%, with an interval of about 74% to 85%, and that is worse. The interval's low end says how bad it could be, and the report shows both ends.

**Too few requests.** Five WhatsApp requests that all failed give an interval that ends at about 43%, far below 93%, and Wilson's interval would call it worse. `slice_status` reports "too few" instead, below `MIN_SCORED`, 100 scored requests in the window, a number agreed with the planners, for two reasons. The interval assumes that every request is an independent try, and five failed requests on a quiet day are often one customer sending one odd template five times: one piece of evidence, not five. And with many slices watched every day, small ones cross the line by chance every month; an alert that is often wrong is soon ignored. At 100 requests or more, a slice is judged; below it, the report says so.

**On the recorded month.** `days.jsonl` holds 28 invented days, from 4 to 31 January 2027. On 25 January a change to the reader's prompt makes it worse at short WhatsApp messages, and the slice's rate falls to about 80%. The window that ends on the 25th holds one bad day out of seven, and the interval still reaches 93%. By the 27th, three bad days are in the window: 241 of 275, an interval of 83.2% to 91.0%, "worse". The rolling week trades two days of delay for not raising the alarm on noise; step 6.4 adds a fast path for a sudden collapse.

**What it does not say.** "Within" is not "fine": it means the window cannot tell the rate from the baseline. A slice that is slowly getting worse, by a point a month, stays within for a long time; Module 7 turns the baselines into service levels that the customer reviews every week.

## Check questions

```question
id: why-high-end
prompt: The week's WhatsApp rate is 92.5%, on 200 requests, below its 93% baseline. Why is the slice still "within"?
options:
  - Because the interval around 92.5% reaches above 93%, so chance alone can explain the difference
  - Because WhatsApp is a small slice
  - Because the baseline is wrong
answer: Because the interval around 92.5% reaches above 93%, so chance alone can explain the difference
explanation: >-
  A slice is worse only when even the high end of its interval is below the baseline. A point rate one point below
  normal, on a few hundred requests, is what an unchanged system produces in some weeks.
```

```question
id: why-not-pooled
prompt: In the week to 27 January, all slices together pass 95.9% of requests. Why is WhatsApp still reported worse?
options:
  - Because each slice is compared with its own baseline on its own requests, and pooling lets the big email slice hide a WhatsApp drop
  - Because 95.9% is below every baseline
  - Because WhatsApp has the most requests
answer: Because each slice is compared with its own baseline on its own requests, and pooling lets the big email slice hide a WhatsApp drop
explanation: >-
  WhatsApp is about 14% of the requests. Its fall from 93% to below 88% moves the pooled rate by less than a point,
  which stays inside the range of a normal week.
```

```question
id: five-requests
prompt: A window holds only 5 scored portal requests, and none of them passed. What does slice_status report, and why?
options:
  - Worse, because the interval ends at about 43%
  - Too few, because 5 is below the 100 scored requests a window needs, and five requests may be one customer's odd template sent five times
  - Within, because portal is usually fine
answer: Too few, because 5 is below the 100 scored requests a window needs, and five requests may be one customer's odd template sent five times
explanation: >-
  The interval treats each request as an independent try. A handful is often one piece of evidence repeated, and an
  alert on handfuls is wrong often enough that people stop reading it.
```

```question
id: rolling-delay
prompt: In your own words, what does the seven-day window cost, and what does it buy?
answer: >-
  It costs time: a drop that starts on the 25th is called worse only on the 27th, once enough bad days are in the
  window. It buys evidence: each window holds a few hundred requests of the slice and the same weekdays every time,
  so a quiet weekend or a single odd day does not raise an alert.
explanation: >-
  A shorter window reacts sooner and raises more false alarms; a longer one is surer and later. Step 6.4 adds a
  second, fast rule for a sudden collapse, so the week is not the only guard.
```

## Hands-on

`main.py` holds `BASELINES`, `WINDOW_DAYS`, `MIN_SCORED`, the `DayScore` and `SliceDrift` models, `load_days` and step 1.5's `wilson`. Write three functions, and read `test_main.py` first:

- `window_totals(days, slice_, end, length)` adds up one slice's passes and scored requests over the window.
- `slice_status(slice_, passed, scored, baseline, minimum)` decides "no baseline", "too few", "worse" or "within".
- `score_drift(days, baselines, end, length, minimum)` reports every slice, with a baseline or not.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/62   # this step's folder: 62 is step 6.2
python main.py
```

It prints each slice's week to 24, 27 and 31 January: passes, interval, baseline and status.

## Recap and next

Each slice's live pass rate is now watched over a rolling week against its own baseline, with an alert only when the whole interval is below it and the window holds enough requests. **Next:** step 6.3 reads the other things that move in production, cost and latency, from the same spans that Module 4 records.
