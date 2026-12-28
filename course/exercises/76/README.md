# Quality after go-live

## Concept

**The goal of this step:** promise the customer a level of quality for every week after go-live, measured on the requests it really receives, and agree in advance what happens when a week falls short. **What you build:** `level_problems`, which checks the service levels, `week_status`, which measures one level over one week, `actions`, which turns a run of weeks into the agreed actions, and `weekly_report`, the page the customer's owners read every Monday. **Why:** acceptance (step 7.2) is one run on one commit and the golden set. A month later the provider has updated a model, customers write by WhatsApp, and the golden set still passes every night. A promise that is checked only on the golden set is kept by the cases the team chose, not by the service the customer gets.

Module 6 already watches live quality: step 6.2 says when a slice's rate has fallen below its own baseline, and step 6.5 tells a team. Those are the supplier's own alarms. This step writes the part the customer can hold the supplier to: a target per slice, how it is measured, and what the supplier does when it is missed. In the words of the [Google SRE book's chapter on service level objectives](https://sre.google/sre-book/service-level-objectives/), an SLI (service level indicator) is a measure of the service, an SLO (service level objective) is a target for it, and an SLA (service level agreement) is a contract that includes consequences of meeting or missing the SLOs. A target with no consequence is an SLO; this step adds the consequences, so the service levels are part of the agreement. [AI Agents and Evals, step 5.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/50/README.md) introduces scores on traces as ideas, and [Langfuse 101, lesson 15](https://github.com/IcodeNet/langfuse-101/tree/main/15-sessions-users-production) shows production monitoring in Langfuse; the service levels here are plain code on the scores, so they work wherever the scores are kept.

## Theory

**A service level for quality.** `levels.json` holds the four service levels of eval spec version 1, one per channel:

| Part | What it says | SL-3, WhatsApp |
|---|---|---|
| slice | which requests | `channel:whatsapp` |
| source | which scores | `live`: every request, scored by step 5.1's checks |
| target | the share of the week's scored requests that pass every check | 90% |
| minimum | the fewest scored requests a week needs to be measured | 200 |
| owner | who at the customer reads it and answers for it | the WhatsApp pilot lead |

Each target sits below the slice's baseline of step 6.2 (email 97%, portal 96%, WhatsApp 93%), so a normal week meets it with room to spare: the target says "this bad and no worse", not "as good as our best week". A target of 100% is refused, because one failed request would miss it.

**Live traffic, never the golden set.** `scores.jsonl` holds four weeks of daily scores from two sources: `live`, every request scored by the checks of step 5.1, and `golden`, the golden set's nightly run in the gate. From 25 January, WhatsApp's live rate falls to about 84%, as in Module 6, while its golden cases pass every night: the gate checks the cases it knows, and those did not change. A service level measured on the golden set would report the week of 25 January as met. That is the mistake this step guards against twice: `level_problems` refuses a level whose source is not `live`, and `week_status` adds up only live rows, whatever the level says.

**No interval here.** Step 7.2 puts an interval around a rate, because 190 cases are a sample of the requests the system will see. Step 5.1's checks score every live request, so a week's rate is not an estimate of that week: it is what happened in it. A service level asks "did this week meet the target?", which the rate answers; step 6.2 asks "has the system got worse?", a question about what comes next, which needs an interval. A judged sample (step 5.2) is a sample, and a service level on it would need step 5.2's weights and an interval; these levels use the checks only.

**Too few to measure.** A week with fewer scored requests than the level's minimum is "not measured": with 50 requests, one customer's template sent ten times can move the rate by 20 points. The phone channel, new and small, has about 50 requests a week and its minimum is 200, so it is not measured yet. It is reported, not hidden, so both sides see it, and step 7.5 writes it down as a limit. A week of exactly the minimum is measured.

**Weeks, Monday to Sunday.** A week starts on a Monday, as `week_status` checks (Python's `date.weekday()` returns 0 for Monday), and holds seven days, both ends included, so every week has the same weekdays and a quiet weekend does not look like a drop. The days are UTC dates, as Module 5 keeps its times.

**What happens when a level is missed.** The spec agrees the consequences before any week is missed, so nobody negotiates them during an incident:

| Week | Action |
|---|---|
| met | none; it ends any run of missed weeks |
| first missed week | **review**: the supplier writes a review within 5 working days, with a fix the owner accepts |
| a second missed week in a row, and every one after | **fallback**: every request on the slice goes to a planner until a week meets the level |
| not measured | it neither ends nor adds to a run, because it says nothing: **fallback** while a fallback is in force, since the slice stays with the planners until a week meets the level, and none otherwise |

The fallback is the booking reader's own hand-over, used for a whole slice: the system stops booking where it is not good enough, and the planners do the work they did before go-live. A money penalty is another kind of consequence; for an AI system the customer usually wants the service kept safe first, and the SRE chapter notes that consequences are chosen by business and legal teams, so the engineer's part is to make the measurement objective. On the recorded weeks, portal misses once in the week of 18 January (94.6%) and gets a review; WhatsApp misses from 25 January, gets a review, and is handed to planners from 1 February.

**Measuring a slice on fallback.** While a slice is on fallback, every request on it goes to a planner, and step 5.1's hand-over check passes every hand-over, so the slice's own live scores would pass every request and say nothing about the reader. A week on fallback can be measured fairly only if the reader keeps running in shadow on that slice: it reads every request and step 5.1's checks score its booking, but the planner's booking is the one sent, and those shadow scores are the rows the week is measured on. This step does not build shadow scoring: the recorded weeks hold none, and `week_status` does not tell a shadow row from any other. That is a limit of this step, and a spec that uses the fallback writes shadow scoring into its service levels, so both sides know how the slice comes back.

**The weekly report.** `weekly_report` writes the page for the last week given: which spec version's levels it measures, that it measures live traffic, and one row per level with its counts, rate, target, result and action. It refuses to write anything while a level has a problem, because a report on a level measured on the golden set would be wrong in the customer's favourite way: green.

## Check questions

```question
id: golden-green
prompt: In the week of 25 January, WhatsApp's golden cases pass every night and 84.1% of its live requests pass every check. Which does SL-3 report, and why?
options:
  - The live rate, missed, because a service level after go-live promises the quality of the requests customers send, and the golden set holds only the cases the team chose
  - The golden rate, met, because the golden set is trusted
  - Both averaged together
answer: The live rate, missed, because a service level after go-live promises the quality of the requests customers send, and the golden set holds only the cases the team chose
explanation: >-
  The gate checks known cases before release; the service level checks real traffic after it. Measured on the
  golden set, the level would stay green while WhatsApp customers got worse answers.
```

```question
id: no-interval
prompt: Step 7.2 puts an interval around every rate. Why does a weekly service level compare the rate with the target directly?
options:
  - Because step 5.1's checks score every live request, so the week's rate is what happened that week, not an estimate from a sample
  - Because intervals are only for small numbers
  - Because the customer does not understand intervals
answer: Because step 5.1's checks score every live request, so the week's rate is what happened that week, not an estimate from a sample
explanation: >-
  An interval answers a question about what the system will do; the service level asks what it did. The minimum
  count still keeps a tiny week from being judged on a few requests.
```

```question
id: second-miss
prompt: WhatsApp misses its level in the weeks of 25 January and 1 February. What are the two actions?
options:
  - A review in the first week, and the fallback to planners in the second, until a week meets the level
  - Two reviews
  - The fallback in both weeks
answer: A review in the first week, and the fallback to planners in the second, until a week meets the level
explanation: >-
  One bad week is a reason to look; two in a row show that the fix has not worked, so the slice stops being
  booked by the system until it is good enough again.
```

```question
id: why-agreed-first
prompt: In your own words, why are the actions for a missed level written into the spec before go-live, instead of decided when a level is missed?
answer: >-
  Because when a level is missed both sides are under pressure, and the supplier would argue for the mildest
  action and the customer for the strongest. Agreed in advance, the action follows from the week's result, the
  customer knows its slice is protected, and the supplier knows exactly what it has to do and by when.
explanation: >-
  The same reason the disputes rule of step 7.1 is agreed before any dispute: neither side knows yet which way
  it will go.
```

## Hands-on

`main.py` holds `ACTIONS`, the `ServiceLevel`, `Levels`, `DayScore` and `WeekResult` models, `load_levels` and `load_scores`. Beside it are `levels.json` and `scores.jsonl`, four weeks from Monday 11 January 2027. Write four functions, and read `test_main.py` first:

- `level_problems(levels)` names every problem of every level, in order.
- `week_status(level, rows, monday)` measures one level over one week of live traffic.
- `actions(results)` gives the agreed action for each week of one level.
- `weekly_report(levels, rows, mondays)` writes the report for the last week, with each action worked out over all the weeks.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/76   # this step's folder: 76 is step 7.4
python main.py
```

It prints the weekly report for each of the four weeks: portal's review in the second, WhatsApp's review in the third and its fallback to planners in the fourth, and the phone channel not measured.

## Recap and next

Quality after go-live is now a promise per slice, measured every week on live traffic with a minimum count, with a review after one missed week and the slice handed to planners after two. **Next:** step 7.5 writes down what the evals cannot promise: slices with too few cases, slices where the judge is not accepted, and kinds of request never seen, so the customer's report states its own limits.
