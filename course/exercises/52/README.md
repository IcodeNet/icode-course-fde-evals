# A judge on a sample, within a budget

## Concept

Step 5.1 scores every request with code checks. Some of what matters, code cannot mark: whether a hand-over note tells the planner why the request could not be booked, for one. That needs the judge of Module 2, checked against the planners in [step 2.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/22/README.md). A judge call costs money, and [step 2.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/26/README.md) gives the judge a daily budget, so on live traffic only a **sample** is judged: a share of the day's requests.

The obvious sample, a share of each slice in proportion to its traffic, fails the slice that most needs watching. WhatsApp, the new channel of step 0.2, is 60 of acme-logistics' 2,000 requests a day. A proportional sample of 200 judges 6 of them, and 6 verdicts say almost nothing. This step gives every slice enough verdicts, and then corrects for having done so.

## Theory

**Stratified sampling.** A **stratified sample** splits the traffic into groups, here the slices of step 1.2 (the channel), and samples each group on its own. `allocate` does it in two passes:

1. Every slice gets `MIN_PER_SLICE`, 30 verdicts, or the whole slice when it is smaller. Thirty is the planners' choice: with 27 passes out of 30, step 1.5's interval runs from 74% to 97%, wide, but enough to see a slice in trouble.
2. The calls left are shared in proportion to each slice's **room**, its requests not yet chosen. A share is rarely a whole number, so each slice gets the whole part, and the few calls still left go one each to the slices with the largest fractional parts (the **largest remainder** method), ties to the name that sorts first. The shares then add up to exactly the calls the budget pays for.

With the day's 1,240 email, 700 portal and 60 WhatsApp requests, and 200 calls:

| Slice | Requests | In proportion to traffic | `allocate` |
|---|---|---|---|
| email | 1,240 | 124 | 100 |
| portal | 700 | 70 | 68 |
| whatsapp | 60 | 6 | 32 |

When the minimums alone need more calls than the budget pays for, `allocate` refuses. Raising the budget or lowering the minimum is a decision for the budget owner, not something the code should choose quietly.

**The budget in calls.** `calls_in_budget` divides the daily budget by the most one call can cost, step 2.4's estimate rounded up to $0.001, and rounds down: $0.20 pays for 200 calls. It uses `Decimal`, Python's exact decimal numbers, because floating point rounds: in floating point, `0.30 // 0.001` is 299, not 300. Spending is still checked before each call, as step 2.4 does, because a real call can cost less than the estimate but never more.

**Which requests.** Within each slice, `choose` takes the requests whose trace ids have the smallest lowest 64 bits, the same bits step 4.5's sampler reads. The choice depends only on the trace id, so it is the same on every run and in every process, and the requests chosen first are the ones the tail sampler keeps by rate, so most judged requests have their whole trace in the tracing tool for a reviewer in step 5.3. A slice judged beyond the rate is the exception: WhatsApp has 32 judged and about 6 kept by a rate of 10%, so the others' traces are there only when they hold an error or a hand-over. The review queue in step 5.3 therefore shows the request itself, not only a link to its trace. The judge's verdict must not depend on those bits: the fake judge reads a hash of the trace id, and a real judge reads only the request and the note. Two requests can share a trace id, a retry or two requests in one trace, so `choose` counts requests by their place in the day, not by trace id: otherwise one allocated call could choose three requests, and two of them would be judge calls the budget never paid for.

Choosing by the lowest 64 bits is a fair sample only when those bits are random. The Python SDK makes all 128 bits of a trace id at random. A trace id that arrives from an upstream system, in its `traceparent` header, is random only where that system makes it so: [W3C Trace Context Level 2](https://www.w3.org/TR/trace-context-2/)'s random flag promises the rightmost 56 bits, which are among the 64 read here.

**Weighting back.** The sample now holds WhatsApp five times more often than the day does, so its pass rate counts five times too much if the verdicts are simply pooled. Each slice's rate is weighted by its share of the day's traffic:

`rate = (count_email × rate_email + count_portal × rate_portal + count_whatsapp × rate_whatsapp) / (count_email + count_portal + count_whatsapp)`

For 900 email requests at 90% and 100 WhatsApp requests at 50%, with 50 of each judged, the day's rate is 86%; pooling the 100 verdicts says 70%. On the recorded day, `python main.py` prints 95.3% weighted and 92.5% pooled. The counts come from step 5.1's scores, which cover every request, not from the traces, which the tail sampler has thinned.

Two rules keep the estimate honest. A "no verdict" from the judge (step 2.1) is neither a pass nor a fail: it is left out of the rate and counted on its own. A slice with traffic and no verdict at all is **unjudged**: its rate is unknown, not zero, so it is listed and left out of the weights, and the rate covers only the slices it names. Each slice's own rate still has its own interval (step 1.5); step 6.2 watches those intervals day by day.

## Check questions

```question
id: why-minimum
prompt: Why does allocate give every slice 30 verdicts before sharing the rest in proportion?
options:
  - Because a proportional sample gives a small slice like WhatsApp so few verdicts that its rate says almost nothing
  - Because the judge is cheaper on small slices
  - Because every slice has the same number of requests
answer: Because a proportional sample gives a small slice like WhatsApp so few verdicts that its rate says almost nothing
explanation: >-
  Six WhatsApp verdicts would give an interval too wide to act on. The minimum buys each slice enough verdicts to
  see trouble, and the weighting afterwards corrects the day's rate for it.
```

```question
id: why-weight
prompt: The sample holds 32 WhatsApp verdicts out of 200, but WhatsApp is 60 of the day's 2,000 requests. What goes wrong if the 200 verdicts are pooled?
options:
  - Nothing, because the sample is random
  - WhatsApp's rate counts about five times more than its share of the day, so a weak WhatsApp slice pulls the day's rate down further than it really is
  - The judge is called twice
answer: WhatsApp's rate counts about five times more than its share of the day, so a weak WhatsApp slice pulls the day's rate down further than it really is
explanation: >-
  WhatsApp is 16% of the sample and 3% of the day. Weighting each slice's rate by its traffic gives the day's rate;
  pooling gives the sample's.
```

```question
id: unjudged-slice
prompt: A new slice, phone, has 50 requests today and no verdict, because the judge's calls for it all failed. What does estimate report?
options:
  - A phone rate of 0%, weighted into the day
  - Phone listed as unjudged and left out of the weights, so the rate covers only the slices it names
  - An error, because every slice must be judged
answer: Phone listed as unjudged and left out of the weights, so the rate covers only the slices it names
explanation: >-
  No verdict is not a fail. Counting the slice as 0% would invent a collapse; leaving it out silently would hide
  that a slice was never measured. Listing it does neither.
```

```question
id: choose-by-trace-id
prompt: In your own words, why does choose pick by the trace id's lowest 64 bits instead of with random.sample?
answer: >-
  So the choice is the same on every run and in every process, which makes the sample reproducible in a test and
  in an audit, and so the first requests chosen are the ones step 4.5's sampler keeps by rate, whose traces a
  reviewer can then open.
explanation: >-
  The trace id is already random, so the sample is still a fair one; it is just not a different one each time.
```

## Hands-on

`main.py` holds `DAILY_BUDGET`, `COST_PER_CALL`, `MIN_PER_SLICE`, `LiveRequest`, `Estimate`, `calls_in_budget`, `day` (the day's 2,000 requests, from a fixed seed), `fake_judge` and step 1.5's `wilson`. Write three functions, and read `test_main.py` first:

- `allocate(counts, calls, minimum)` shares the day's judge calls between the slices.
- `choose(requests, allocation)` picks the requests to judge in each slice by trace id.
- `estimate(verdicts, counts)` weights each slice's pass rate back to the day's traffic.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/52   # this step's folder: 52 is step 5.2
python main.py
```

It shares 200 calls between the slices, judges the sample with the fake judge, and prints each slice's rate with its interval, the weighted rate and the pooled one.

## Recap and next

A judged sample now covers every slice within the budget, and its rates are weighted back to the day. **Next:** step 5.3 sends the requests that need a person's eyes to the planners, in a review queue with an owner and a deadline, including the passes the judge may have got wrong.
