# The acceptance run and its report

## Concept

**The goal of this step:** run the eval once, on exactly what both sides agreed, and hand the customer a report they can read and sign without an engineer beside them. **What you build:** `run_problems`, which checks that the run is the agreed one, `criterion_result`, which gives each criterion its passes, its interval, its bar and a verdict in words, `failures_by_slice`, which lists every failure where it happened, and `acceptance_report`, the Markdown page the customer's owners sign. **Why:** acceptance is the moment the customer pays for, or refuses, what was built. A report that says "98.9%, met" when the evidence cannot show it is a promise the supplier cannot keep, and a report on a commit nobody agreed is not evidence about the system that ships.

Step 7.1 writes the eval spec: the criteria, the golden set version, the bars and the owners. The CI gate of Module 3 runs on every change and compares it with the baseline; it answers "is this change worse?", for engineers. Acceptance asks another question, for the customer: "does the system meet the bars we agreed?" It is run once, on a commit both signatories chose in writing, and its report is read by the Bookings team lead, not by a CI log reader.

## Theory

**The agreed run.** `agreement.json` records what both signatories agreed before the run: commit `9b7e4d2` and `bookings-golden@v3`. `run.json` is the run: the spec version it measured, its commit, each set version with the hash it ran on, and one result per case and criterion, with the case's slice and who labelled it. `run_problems` checks, and names every problem at once:

- the spec version is the one in force, because a run against version 1's bars says nothing about version 2's;
- the commit is the agreed one, because a run on another commit is evidence about other code;
- every agreed set version was used, with the hash the registry holds (step 1.4): a set edited after it was agreed has another hash, and a set that was not agreed is reported too;
- every criterion's set version in the spec is one the agreement names: a run on `bookings-golden@v2`, agreed by both sides, is still the wrong run when the spec measures every criterion on v3;
- each case has one result per criterion, and each criterion has exactly the number of cases the spec says, so a case that failed to run is not silently left out.

`acceptance_report` refuses to write a report while any problem stands: there is no acceptance report on the wrong run, only a run to do again.

**Met, not met, not shown.** Step 1.5's Wilson interval says how far the true rate could plausibly be from the rate measured on these cases. `criterion_result` decides with the whole interval, as step 1.5's `verdict` does:

| C2, bar 98% | |
|---|---|
| Passed | 188 of 190, 98.9% |
| 95% interval | 96.2% to 99.7% |
| Result | not shown |

The point score, 98.9%, is above the bar, and a report that says "met" on it would claim more than 190 cases can show: the true rate could be 96.2%. That is the most common way an acceptance report misleads, and it does so without a single false number. The report says it in words instead: "not shown: 188 of 190 passed (98.9%), at or above the bar of 98.0%, but the 95% interval reaches down to 96.2%, so this run cannot show that the bar is met". "Not shown" is not a failure. It says the evidence is too thin, and the fix is more cases, as step 1.5's `cases_needed` sizes them, not a lower bar: about 190 cases with no failure, or more cases with a failure or two, show 98%. The other way round is said too: a rate below the bar with an interval that reaches above it is "not shown" to be missed, not "not met".

**A bar of 1.** C3 says a legal-document delivery is never booked without a planner. No interval reaches 100%, so step 1.5 says a sample cannot show a rate of exactly 1. A "never" criterion is held by a rule in code and by every case passing: 24 of 24 is "met", and the sentence says why; one failure is "not met", whatever the interval.

**Every failure by slice.** An overall rate hides where the failures are. `failures_by_slice` lists every failed case and criterion under its slice, slices by name and cases in the run's order, so the report shows at a glance that 10 of the 16 failures are on WhatsApp, the slice step 6.2 watches. The customer's owners can open each case, which is the point of listing them all rather than counting them.

**Who labelled the cases.** The report says how many results rest on cases labelled by the customer's planners and how many on cases labelled by engineers, as step 1.2 records for each case: 580 and 34. A planner's label is the customer's own judgement; an engineer's is a guess until a planner confirms it. The customer can see how much of the evidence its experts have checked.

**Sign-off.** The report ends with an overall line, "not accepted" with every criterion that is not met or not shown, and a line for each owner at the customer, with the criteria they own. Acceptance is the customer's to give, so only their owners sign. [AI Agents and Evals, step 5.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/52/README.md) writes an eval report for the team; this one is written for the customer, with intervals in words and a place to sign.

**What the gate and the report each say.** Step 3.2's gate passes a change when it is not shown to be worse than the baseline. That is not "shown to be as good", and it is not "meets the bar": a system can pass the gate on every change and still be "not shown" against a bar it was never measured well enough to meet. The acceptance report is where that difference reaches the customer.

## Check questions

```question
id: point-not-met
prompt: C2 passes 188 of 190 cases, 98.9%, against a bar of 98%. Its 95% interval is 96.2% to 99.7%. What does the report say, and why?
options:
  - Met, because 98.9% is above 98%
  - Not shown, because the interval reaches below the bar, so 190 cases cannot show that the true rate is at least 98%; the report says so in words
  - Not met, because the low end is below the bar
answer: Not shown, because the interval reaches below the bar, so 190 cases cannot show that the true rate is at least 98%; the report says so in words
explanation: >-
  "Met" on the point score claims more than the evidence holds. "Not met" claims too much the other way: the
  interval also reaches above the bar. The fix is more cases, not a lower bar.
```

```question
id: wrong-commit
prompt: The run in front of you is on commit 4c1f0aa, one commit after the agreed 9b7e4d2, and every criterion is met. Why does acceptance_report refuse to write the report?
options:
  - Because the agreed commit is the code both sides chose to accept, and a run on another commit is evidence about other code, so the run is done again on the agreed commit, or a new commit is agreed in writing
  - Because newer commits are always worse
  - It writes the report, because every criterion is met
answer: Because the agreed commit is the code both sides chose to accept, and a run on another commit is evidence about other code, so the run is done again on the agreed commit, or a new commit is agreed in writing
explanation: >-
  Step 0.2's first finding was a score measured on another commit. The acceptance run is the one place where
  that must never happen.
```

```question
id: never-bar
prompt: C3 has a bar of 1 and passes 24 of 24 cases. Its interval is 86.2% to 100%. Why is it met?
options:
  - Because no interval can show a rate of exactly 100%, so a "never" criterion is held by every case passing and a rule in code, and one failure would be not met
  - Because 86.2% is close enough
  - Because legal documents are rare
answer: Because no interval can show a rate of exactly 100%, so a "never" criterion is held by every case passing and a rule in code, and one failure would be not met
explanation: >-
  Step 1.5 explains why a bar of 1 is never met by an interval. The sentence in the report says so, so the
  customer reads why this criterion is judged differently.
```

```question
id: by-slice
prompt: In your own words, why does the report list every failure by slice instead of giving each criterion's rate alone?
answer: >-
  Because a rate hides where the failures are. Listed by slice, the report shows that most failures are on
  WhatsApp, and the customer's owners can open each failed case and see what went wrong, instead of trusting a
  number.
explanation: >-
  The same reason Module 6 never pools slices: a slice that fails is easy to miss in an average.
```

## Hands-on

`main.py` holds step 7.1's `EvalSpec` and its loaders unchanged, the `Result`, `Run`, `Agreement` and `CriterionResult` models, `load_run`, `load_agreement`, step 1.5's `wilson` and `percent`, which prints a bar. Beside it are `spec.json`, `sets.json`, `agreement.json` and `run.json`. Write four functions, and read `test_main.py` first:

- `run_problems(run, spec, agreement, sets)` names everything that makes the run not the agreed one.
- `criterion_result(criterion, results)` gives one criterion its counts, interval, status and sentence. Rates and intervals are printed with one decimal place; a bar is printed by the given `percent` with as many decimal places as it needs, because one place would print a bar of 99.999% as 100.0%, a promise the spec never made. Each end of the interval is printed by the given `end_text`: an end below the bar that would round to the bar is written "just under" it, because 94 of 98 has a low end of 89.97%, and "reaches down to 90.0%" against a bar of 90.0% contradicts itself.
- `failures_by_slice(results)` lists every failure under its slice.
- `acceptance_report(run, spec, agreement, sets)` writes the report, line by line as its docstring says.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/72   # this step's folder: 72 is step 7.2
python main.py
```

It prints the acceptance report: three criteria met, C2 not shown and C6 not met, the failures by slice, and the lines the customer's owners sign.

## Recap and next

The acceptance run is checked against what both sides agreed, and its report gives every criterion its interval and a verdict in words that never calls a point score "met" when the interval says otherwise. **Next:** step 7.3, change control: what happens when the customer wants a new bar, a new set version, a new model or a new judge after the spec is signed.
