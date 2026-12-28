# Recap: what we learned

Module 6 watches production over time and says when something has moved enough to tell a person: the mix of requests drifting from the golden set and from last month, with new and gone slices named; each slice's pass rate over a rolling week, called worse only when the whole interval is below its own baseline and the window holds enough requests; cost and latency per customer and per day, read from the spans with cached tokens at their own price and the 95th percentile beside the mean; burn-rate alerts on an error budget and a cost budget, each over a long and a short window together; and every alert as a reviewed, tested rule with an owner, a runbook and a quiet period, whose examples carry no customer's contact details. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 6.1 · Input drift: the mix of requests

- **The problem.** Every score describes the requests it was measured on, and nothing said when the requests stopped looking like them: WhatsApp growing, a new phone channel, a quiet channel going silent.
- **Our approach.** This week's share of each slice against the golden set and against last month, as one number, the population stability index, with a floor for slices with no requests and the usual rules of thumb for reading it; every new or gone slice named as well, because the index barely moves for a small new one; and no index for a week with too few requests.
- **In production?** Yes, weekly, per tag (channel, service, region), with the counts from the live scores that see every request, a new slice opening a task for the golden set's owners, and the floor and thresholds written down as the team's choices.

### 6.2 · Score drift

- **The problem.** A pass rate moves by chance every day, and a small slice moves a lot, so an alert on the point rate is wrong half the time and an average over all slices hides the one that fell.
- **Our approach.** Each slice on its own over a rolling seven-day window, Wilson's interval around its rate, "worse" only when the whole interval is below the slice's own baseline, "too few" below 100 scored requests, and a slice with no baseline reported as such, never given one by the code.
- **In production?** Yes, for the check scores and for the judged sample's rates, with the baselines agreed with the planners and reviewed when the system changes on purpose; Module 7 turns them into service levels.

### 6.3 · Cost and latency from spans

- **The problem.** The bill and the waiting time move without a failed check, and the cost code lives in several services, while every service already writes spans.
- **Our approach.** Each model call's tokens from its span under the GenAI convention names, the fresh input as the input minus both cache counts, cache writes read under the pinned name or the newer one, the price of the model that answered from course 2's file, exact `Decimal` money, and per customer and day the 95th percentile of the request spans' latency by nearest rank, beside the mean.
- **In production?** Yes, from a processor or exporter placed before the tail sampler, or from the GenAI token metrics, which sampling does not touch; the price file kept with the date its prices were read.

### 6.4 · Burn-rate alerts

- **The problem.** An alert on a bad five minutes wakes someone for a blip, and an alert on the month's total comes too late.
- **Our approach.** An error budget for quality (2% of requests over 30 days) and a budget for cost, the burn rate as how fast each is used, and the Google SRE workbook's three rules: 2% of the budget in an hour or 5% in six hours pages, 10% in three days opens a ticket, each firing only when both its long window and its short window, a twelfth as long, are above the threshold.
- **In production?** Yes, in the metrics system, on five-minute buckets, with the thresholds worked out from the agreed period and shares, and a separate rule for traffic that stops.

### 6.5 · Alert rules as tested code

- **The problem.** A rule typed into a dashboard has no review and no test, so it fires every hour for one incident, tells nobody, or never fires.
- **Our approach.** Rules as data in the repository with a signal, a threshold, a minimum count, a quiet period, an owner and an https runbook; every problem of every rule named at once, and no rule run until all pass; the rules run on 48 recorded hours with the exact messages checked; and each example request redacted with the course's one UK phone pattern before it leaves the customer's systems.
- **In production?** Yes, with the rules' owners in `CODEOWNERS`, a recorded hour that fires and one that does not for every new rule, and the same rules exported to whatever pages the team.

## Check questions

```question
id: recap-which-signal
prompt: WhatsApp's share of requests has nearly quintupled since last month. Which step says whether its answers got worse?
options:
  - Step 6.1, because the mix moved
  - Step 6.2, because input drift says the requests moved, and only the slice's own pass rate against its baseline says whether the answers are worse
  - Step 6.4, because every drift is an outage
answer: Step 6.2, because input drift says the requests moved, and only the slice's own pass rate against its baseline says whether the answers are worse
explanation: >-
  Drift in the inputs is a reason to check coverage and look at the scores. A slice can grow and be answered as
  well as before; another can shrink and get worse.
```

```question
id: recap-two-windows
prompt: Steps 6.2 and 6.4 both avoid alerts on noise. How does each do it?
options:
  - Both use only the mean
  - Step 6.2 needs the whole Wilson interval below the baseline on at least 100 requests over a week; step 6.4 needs the burn rate above the threshold over a long and a short window together
  - Neither does
answer: Step 6.2 needs the whole Wilson interval below the baseline on at least 100 requests over a week; step 6.4 needs the burn rate above the threshold over a long and a short window together
explanation: >-
  The week is sure and slow; the burn-rate rules are fast for a collapse and, at steady traffic, still ignore a
  ten-minute blip (a surge in volume during the blip can still page). Step 6.5 adds the minimum count and the
  quiet period to every rule.
```

```question
id: recap-owner-runbook
prompt: In your own words, why does every alert in this module need an owner, a runbook and a quiet period?
answer: >-
  The owner is the team that is told and answers for the rule, so the message reaches someone who can act; the
  runbook gives the first steps to whoever is woken, at 3 a.m., without a search; and the quiet period lets a rule
  send at most one message per quiet period, counted from its last, reminders included, not one an hour, so the rule is never muted. Without any of the three,
  an alert that fires correctly still does not get the problem fixed.
explanation: >-
  An alert is a promise that a person will look. Module 7 writes the same owners into the contract with the
  customer, with what happens when a service level is missed.
```

## Further reading

- [Google SRE workbook: alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), error budgets, burn rates and the multiwindow, multi-burn-rate rules of step 6.4
- [OpenTelemetry GenAI semantic conventions](https://github.com/open-telemetry/semantic-conventions-genai), the token names of step 6.3, its [note on adding up token usage](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md#how-to-aggregate-token-usage) and its [changelog](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md), with the rename of the cache-write count
- [Langfuse: token and cost tracking](https://langfuse.com/docs/observability/features/token-and-cost-tracking), how Langfuse prices OpenTelemetry spans and alerts on spend
- [Langfuse 101, lesson 15](https://github.com/IcodeNet/langfuse-101/tree/main/15-sessions-users-production), cost monitoring and alerting with Langfuse's SDK
- [Yurdakul: Statistical Properties of Population Stability Index](https://scholarworks.wmich.edu/dissertations/3208/), the index of step 6.1 and where its rules of thumb come from
- [AI Agents and Evals, step 5.2](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/51/README.md), cost and latency as ideas
- [Course 2, step 6.2](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/62/README.md), the cost ledger and the price file step 6.3 reads

**Next:** Module 7 writes, with the customer, what is promised and how both sides know it is kept: the eval spec, the acceptance run and its report, change control, service levels for quality after go-live from this module's live scores, and what evals cannot promise. Module 7 is coming soon; [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md) describes it.
