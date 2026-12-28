# Drift, cost and the dashboard data

## Concept

**The goal of this step:** turn a week of live scores and costs into the few things a person should act on, each with its owner, and into one document that a dashboard reads. **What you build:**
- `mix_status`, which compares the week's mix of requests with last month's;
- `slice_status`, which says whether a slice passes less often than its baseline;
- `cost_status`, which says how fast the budget is going;
- `dashboard`, which puts them together with every alert.

**Why:** step 8.6 scores every request, and nobody reads thousands of scores. The portfolio entry for [the AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate) names a dashboard. A dashboard that raises an alarm on a slice of 60 requests teaches its readers to ignore it.

Module 6 built each check on its own: input drift ([step 6.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/60/README.md)), score drift ([step 6.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/62/README.md)), cost from spans ([step 6.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/64/README.md)), burn-rate alerts ([step 6.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/66/README.md)) and alert rules with owners ([step 6.5](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/68/README.md)). This step runs them together on one week of the capstone and writes the result as data. Langfuse users can see the same kind of numbers in [Langfuse 101's lesson 19, dashboard widgets](https://github.com/IcodeNet/langfuse-101/tree/main/19-dashboard-widgets).

## Theory

**The week.** `monitoring.json` holds the week from Monday 1 March 2027:
- last month's mix of requests per channel;
- the week's mix;
- each slice's passed and scored requests;
- 28 days of model-call cost, in course 2's invented credits.

**The mix.** `mix_status` works out step 6.1's population stability index (`psi`, given) of the week's mix against last month's, and its rule of thumb: little shift below 0.10, significant shift above 0.25. A week with fewer than 1,000 requests gets no index, because its shares move by chance. A slice with requests this week and none last month is named as new, whatever the index says, because a new kind of request is something no golden case has tried. This week the index is 0.0869, a little shift, and the phone channel is new, with 60 requests.

**The slices.** `slice_status` decides each slice by step 6.2's rule: "worse" only when the whole 95% Wilson interval is below the slice's agreed baseline. WhatsApp passes 760 of 900 (84.4%), and its interval reaches up only to 86.7%, below its baseline of 93%: worse. Portal passes exactly 96.0%, at its baseline, and its interval reaches above it: normal. A slice with fewer than 100 scored requests is never called worse, however low its interval: if WhatsApp had passed 40 of 60, its interval would end at 77.3%, below its baseline of 93%, and it would still be "too few to tell". A handful of requests is often one customer's template sent a few times, and with many slices, some small slice would cross the line by chance most weeks. The mistake this step guards against is an alert on a slice below its minimum count. Such a slice is shown on the dashboard as "too few to tell" and never alerts. A slice with no agreed baseline is shown as "no baseline", and nobody can call it worse until the planners agree one. The phone channel is that case this week: it is new, so it had no weeks after go-live to give it a baseline, and its 40 of 60 (66.7%) are shown with the new-slice alert, as the handover note of step 8.9 says.

**The cost.** The budget is 120 credits for 30 days, 4 a day. `cost_status` gives two burn rates: the last 7 days' average spend against 4 a day, and the last day's spend against 4. A burn rate of 1 spends the budget exactly over its period. The alert fires when both are at least 1.5. This is step 6.4's two-window idea on daily totals, from the [Google SRE workbook's chapter on alerting on SLOs](https://sre.google/workbook/alerting-on-slos/): the long window says the spending is real, and the short one says it is still going on. This week, from Wednesday, the reader retries the partner's rate-limited bookings, and each day costs about 9 credits. The 7-day burn rate is 1.885 and the last day's 2.328, so the alert fires. One busy day after a quiet week does not fire it, because the 7-day rate stays low. A busy week that ended with a quiet day does not fire it either, because the last day's rate is below the alert threshold of 1.5.

**The dashboard's data.** `dashboard` puts the mix, every slice, the cost and the alerts in one `Dashboard` document. Each alert has its owner from the spec (`OWNERS`): the evals engineer for the mix, the planning desk lead for quality and the engagement lead for cost. `dashboard_json`, given, writes the document with sorted keys. A React page, a static report or a person reading the JSON then all show the same numbers, and the tests check the numbers once, in Python. The plan leaves the front end out of a Python course (see "Departures" in [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md)).

## Check questions

```question
id: small-slice
prompt: Suppose WhatsApp had passed 40 of only 60 scored requests this week, so its whole interval was below its baseline of 93%. Why would there be no quality alert for it?
options:
  - Because it would have fewer than 100 scored requests, the minimum agreed for calling a slice worse; it would be shown as too few to tell
  - Because 66.7% is good enough
  - Because WhatsApp has no owner
answer: Because it would have fewer than 100 scored requests, the minimum agreed for calling a slice worse; it would be shown as too few to tell
explanation: >-
  Wilson's interval assumes independent requests. Sixty requests are often a few customers writing several times,
  and an alert on them would send the planning desk lead after noise most weeks.
```

```question
id: two-windows
prompt: A quiet week ends with one day that costs 12 credits, three times the daily budget. Why does the cost alert not fire?
options:
  - Because the 7-day burn rate is still below 1.5; the alert needs the long window and the short one to agree, so one busy day alone is not an alert
  - Because 12 credits is within the monthly budget
  - Because the cost is measured only on weekdays
answer: Because the 7-day burn rate is still below 1.5; the alert needs the long window and the short one to agree, so one busy day alone is not an alert
explanation: >-
  The two windows are the SRE workbook's way of alerting on spending that is real and still going on. This week's
  retries fire it because they last five days.
```

```question
id: why-json
prompt: Why does the capstone produce the dashboard's data as one JSON document, instead of a dashboard page?
options:
  - So that every front end, or a person reading the file, shows the same numbers, and the numbers are tested once in Python
  - Because JSON is faster than HTML
  - Because dashboards cannot show alerts
answer: So that every front end, or a person reading the file, shows the same numbers, and the numbers are tested once in Python
explanation: >-
  A front end that works out its own rates can disagree with the gate. Keeping the numbers in one tested document
  leaves the page with nothing to get wrong but the layout.
```

```question
id: owner-each
prompt: In your own words, why does every alert on the dashboard carry an owner?
answer: >-
  Because an alert that goes to everyone is read by nobody. With an owner, the alert reaches the one person who can
  act on it: the planning desk lead decides about WhatsApp's quality, and the engagement lead about the cost. The
  owners come from the spec the customer signed, so who acts is agreed before anything goes wrong.
explanation: >-
  Step 6.5 made an owner part of every rule; here the owners are the spec's, so the dashboard and the contract name
  the same people.
```

## Hands-on

`main.py` holds the thresholds, `BASELINES`, `BUDGET`, `BURN` and `OWNERS`, the `Day`, `Monitoring`, `Mix`, `SliceRow`, `Cost`, `Alert` and `Dashboard` models, `load_monitoring`, step 1.5's `wilson`, step 6.1's `psi` and `dashboard_json`. Beside it is `monitoring.json`. Write four functions, and read `test_main.py` first:

- `mix_status(reference, week, minimum)` compares the week's mix with last month's and names new slices.
- `slice_status(name, passed, scored, minimum)` decides one slice against its baseline.
- `cost_status(days, budget, period_days)` gives the two burn rates and the cost alert.
- `dashboard(data, spec, spec_version)` puts them together, with every alert and its owner.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/86   # this step's folder: 86 is step 8.7
python main.py
```

It prints the dashboard's document on standard output and the week's three alerts, each with its owner, on standard error, so a program that reads the output gets only the JSON.

## Recap and next

A week of live data is now a short list of alerts that each have an owner, and one tested document that any dashboard can show: the mix, every slice with its status, and the cost against its budget. **Next:** step 8.8 runs the same gate on three more systems of the track, each through its own adapter.
