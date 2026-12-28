# What evals cannot promise

## Concept

**The goal of this step:** write down, in the spec and in every report the customer reads, what the evidence does not show. **What you build:** `thin_limits`, which finds the criteria and slices with too few cases to show their bar, `judge_limits`, which finds the slices where the judge's marks do not count, `unseen_limits`, which finds live traffic the golden set has never seen, and `customer_report`, which adds every limit to the report. **Why:** a report with no limits reads as a promise about everything. When the phone channel the golden set has never seen goes wrong, the customer remembers the green report, not the cases it was measured on. A limit written down before it matters is honesty; the same limit explained after an incident sounds like an excuse.

Steps 7.1 to 7.4 say what is promised and how it is kept: the spec, the acceptance report, change control, and service levels on live traffic. Each check has an edge, and earlier steps have met each one: step 1.5 shows that a perfect run on 40 cases cannot show 98%; step 2.2 accepts the judge on email and portal only; step 0.2 and step 6.1 find live slices the golden set has no case for; step 3.2's gate passes a change it cannot show to be worse. This step collects them into one list, the spec's `limits`, so the customer reads them in the same place as the results.

## Theory

**Too few cases to show a bar.** `slice-cases.json` counts the golden set's cases per criterion and slice, as step 1.2 counts coverage. Step 1.5's `cases_needed`, given here unchanged, says how many cases a perfect run needs before its interval is all above a bar: 189 for 98%, 73 for 95% and 35 for 90%. `thin_limits` compares:

- **The whole criterion.** When all of a criterion's cases together are fewer than needed, no run on this set can meet it, and the limit says so first. In the given set every criterion has enough in total.
- **Each slice.** A criterion can be shown overall and still not on any one slice. C2 has 190 cases, enough for 98% overall, but 80 on email, 70 on portal and 40 on WhatsApp: no slice on its own can show 98%. The acceptance report of step 7.2 gives each criterion one result over all its slices, so the customer must not read it as a promise about WhatsApp. One limit per criterion names every thin slice and its count.
- **A bar of 1.** No number of cases shows a rate of exactly 100% (step 1.5). C3 is held by a rule in code and by every case passing, and its limit says that, because "met" on C3 means something different from "met" on C4.

A slice of exactly the number needed is not thin: a perfect run on it shows the bar. When `cases_needed` finds no number up to its limit of 100,000, as for a bar of 99.999%, the limit says so instead of staying silent. The search stops at 100,000 cases, so a bar that needs more is always reported as thin, even though a far larger set (384,157 cases with none failed, for 99.999%) would meet it. Golden sets hold hundreds of cases, so the difference never arises in practice.

**Where the judge does not count.** C7, the hand-over notes, is marked by the judge, on the slices where step 2.2 accepted it. On WhatsApp it was not accepted, so planners mark those notes, and step 5.2's judged sample of live traffic carries no judge's marks there. `judge_limits` names every slice with at least one C7 case that is not in the spec's `accepted_slices`; a slice listed with 0 cases has no notes to mark. After step 7.3's CHG-004, the new judge is accepted on portal only, and the same function then names email as well.

**Kinds of request never seen.** `live.json` counts the last 28 days of live requests per slice. `unseen_limits` names every live slice with no golden case for any criterion: the phone channel, with 199 requests, has none. Nothing in the acceptance report measures it, and step 7.4's service level for it is not measured either. A slice listed in the coverage with 0 cases is not covered. The limit is also a to-do: step 5.4's loop turns reviewed phone requests into cases for the next set version, and the limit goes away when they exist.

**What the gate cannot say.** Step 3.2's gate passes a change when it is not shown to be worse than the baseline. A change that is a little worse on a few cases often passes, because so few changed cases cannot show that it is worse. `GATE_LIMIT` says so in every report, whatever the numbers.

**Into the spec, and into every report.** `with_limits`, given, writes the limits' sentences into the spec's `limits`, so they are part of what both sides sign, with a version and a hash like everything else in it (step 7.1). `customer_report` adds a section, "What this report cannot show", after the report: every limit in the spec, in order, and the gate's limit last. Every limit, not a selection: a limit left out of the customer's report is a limit the customer never agreed to. It refuses a spec that lists no limits, because every eval has some, and a spec with none has not been checked for them.

**Limits are not failures.** None of these says the system is bad. They say where the evidence stops. Most of them have a fix that costs work, not a lower bar: more cases on a slice, more planner labels for the judge, phone cases in the golden set. Writing them down is how the customer can choose which to pay for first.

## Check questions

```question
id: overall-not-slice
prompt: C2 has 190 cases, enough to show 98% overall, with 40 of them on WhatsApp. What may the customer conclude about WhatsApp from C2's acceptance result?
options:
  - Nothing on its own, because 40 cases cannot show 98% even with none failed; the report lists that as a limit
  - That WhatsApp meets 98%, because C2 does
  - That WhatsApp fails, because 40 is too few
answer: Nothing on its own, because 40 cases cannot show 98% even with none failed; the report lists that as a limit
explanation: >-
  A result over all slices is evidence about all slices together. Step 1.5's cases_needed says a slice needs 189
  cases with no failure to show 98% by itself.
```

```question
id: never-seen
prompt: The phone channel had 199 live requests in the last 28 days and has no golden case. What does the report say about it?
options:
  - That nothing in the report measures it, as a limit, until reviewed phone requests become golden cases through step 5.4's loop
  - That it passes, because nothing failed on it
  - Nothing, because it is small
answer: That nothing in the report measures it, as a limit, until reviewed phone requests become golden cases through step 5.4's loop
explanation: >-
  No case is no evidence, in either direction. Saying so is how the customer knows the phone channel is outside
  what was accepted.
```

```question
id: left-out
prompt: Why does customer_report add every limit in the spec, and refuse a spec with none, instead of choosing the limits that matter most?
options:
  - Because a limit left out of the customer's report is one the customer never agreed to, and a spec with no limits has not been checked for them
  - Because the report must be long
  - Because the customer reads only the last line
answer: Because a limit left out of the customer's report is one the customer never agreed to, and a spec with no limits has not been checked for them
explanation: >-
  Choosing which limits to show is the supplier deciding what the customer needs to know about the supplier's own
  evidence. The spec lists them all, and the report shows them all.
```

```question
id: limits-not-failures
prompt: In your own words, why is writing a limit into the spec before go-live better than explaining it after an incident?
answer: >-
  Written before, the limit is part of what the customer accepted, and the customer can choose to pay for more
  cases, more labels or a new slice in the golden set. Explained after an incident, the same limit sounds like an
  excuse, and the customer has already relied on a promise nobody made.
explanation: >-
  The limits turn the edges of the evidence into decisions both sides can see, with a fix for each that costs work
  rather than a lower bar.
```

## Hands-on

`main.py` holds step 7.1's `EvalSpec`, with `limits` added, `JUDGED`, `GATE_LIMIT`, the `Limit` model, `load_coverage`, `load_live`, step 1.5's `wilson` and `cases_needed`, `percent`, which prints a bar, and `with_limits`. Beside it are `spec.json`, `slice-cases.json` and `live.json`. Write four functions, and read `test_main.py` first:

- `thin_limits(spec, coverage)` names the criteria and slices with too few cases, and every bar of 1. Its bars are printed by the given `percent`, so a bar of 99.999% reads 99.999%, never 100.0%.
- `judge_limits(spec, coverage)` names the slices where the judge is not accepted.
- `unseen_limits(coverage, live)` names the live slices with no golden case.
- `customer_report(report, spec)` adds every limit in the spec, and the gate's, to the report.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/78   # this step's folder: 78 is step 7.5
python main.py
```

It finds the seven limits of eval spec version 1, writes them into the spec, and prints the section the customer reads under the report.

## Recap and next

The limits of the evidence are now part of the spec and of every report: thin slices, a bar of 1, slices where the judge does not count, kinds of request never seen, and what a passing gate does not say. **Next:** the recap of Module 7 goes back over the spec, the acceptance report, change control, quality after go-live and the limits.
