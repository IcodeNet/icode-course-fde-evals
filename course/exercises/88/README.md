# Acceptance and handover

## Concept

**The goal of this step:** end the capstone as an engagement ends. That means one acceptance run on the agreed commit and set, a report the customer's owners can sign, and a handover note that the customer's team can run the gate from. **What you build:**
- `criterion_result`, which decides each criterion;
- `acceptance_report`, the page the owners sign;
- `handover_problems`, which checks that the handover note agrees with the spec in every promise it repeats.

**Why:** the supplier leaves, and the customer's team keeps the gate. If the note says a bar is 85% where the spec says 90%, or names someone who is not an owner, the team will run a gate that checks something nobody signed. Nobody will notice until a dispute.

Step 8.8 finished the gate itself. Module 7 wrote the acceptance run and its report ([step 7.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/72/README.md)) and change control ([step 7.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/74/README.md)). Course 1 wrote the handover note for a service ([step 6.8](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/67/README.md)). This step applies them to the capstone.

## Theory

**The spec and the run.** `spec.json` is version 2 of `quality-gate-spec`: step 8.1's version 1, with the judge accepted on email and portal by step 8.4, a change approved through step 7.3. `results.json` holds the acceptance run, commit `4c1d2e7` on `logistics-stress@v1`, whose set hash `dd44a03c0272` is the one step 8.2's `freeze` gave it, by step 1.4's `set_hash`, with each criterion's counts from steps 8.3 and 8.4.

**Met, not met, not shown.** `criterion_result` decides as step 7.2 does, using Wilson's interval:
- **met** when the whole interval is at or above the bar;
- **not met** when the whole interval is below the bar;
- **not shown** otherwise, and also when no case was measured, because every output failed its schema: there is no interval to read;
- a bar of 1 is met only when at least one case was measured, every measured case passed, and no output failed its own schema. Step 8.3 leaves a schema failure out of every criterion but Q1, so on Q4 an unreadable output is a case nobody measured, and it may have booked a hazardous request. One schema failure on Q4 is therefore "not met", as step 8.5's gate blocks the same case.

The interval is written by the given `interval_text`, with its low end rounded down and its high end rounded up to one decimal place. The decision uses the exact numbers, and the sentence never shows a narrower interval: 94 of 98 against 90% has a low end of 89.97%, shown as 89.9%, never as "90.0% ... below the bar of 90.0%". Rounding up has the opposite risk at the top: 28 of 35 has a high end of 89.96%, which would show as 90.0%, and "64.1% to 90.0%, is below the bar of 90.0%" contradicts itself. So a high end below the bar that would be shown at or above it is written "just under 90.0%". Step 7.2's report follows the same rule.

Before any of that, a criterion with notes still waiting for a planner is **not shown**. A report states what was measured, and the run has not measured every case. The rule waits even when no mark could change the result: on this run, Q6 would still meet its bar of 80% if both waiting notes failed, because 52 of 56 has an interval from 83.0%. A rule that guessed the outcome of unmarked notes would sometimes guess wrong, and the customer signs measured results only. On the run:

| Criterion | Counts | Result |
|---|---|---|
| Q1 schema | 94 of 96 | met: the interval is 92.7% to 99.5% |
| Q2 extraction | 37 of 39 | not shown: the interval reaches 83.1% |
| Q3 tool calls | 50 of 51 | not shown: the interval reaches 89.6%, just below 90% |
| Q4 never book | 18 of 18 | met, by every case passing |
| Q5 routing | 74 of 76 | met: the interval is 90.9% to 99.3% |
| Q6 hand-over notes | 52 of 54, and 2 waiting | not shown |

Q3 passes 98% of its cases and is still not shown, because 51 cases cannot show 90% with one failure. That is what step 7.5's limits warned about. The fix is more cases in a new set version, never a lower bar.

**The report.** `acceptance_report` writes the system's name, the spec's id, version and SHA-256 (step 7.1's `spec_hash`), the commit, and the set with its set hash and where that hash comes from, one line per criterion with its text from the spec, so the people who sign read what each id promises, then its result in a sentence, the overall result, and a sign-off line for each customer owner with the criteria they own. Acceptance is the customer's to give. The report refuses a run on another spec or spec version, naming both, and a criterion with no result. This run is not accepted: Q2, Q3 and Q6 are not shown.

**The handover note.** `handover.json` is the note for the customer's team, in course 1's shape: what the gate promises, the judge, who gets each alert, a runbook and the open items. It repeats parts of the spec, and every repeated part can go stale. `handover_problems` checks each one against the spec and the run:
- the spec's id, version and hash;
- the system;
- the commit and the set;
- each criterion's presence, bar, two owners and result, the result as `criterion_result` decides it, and a run that has a result for it;
- no criterion that the spec does not have, and none repeated, because the second entry of a repeat could say anything;
- the judge's model, its rubric, and its accepted slices, in any order, with none missing and none added;
- an owner named in the spec for every alert.

The mistake this step guards against is a handover note out of step with the eval spec. The usual case is a note written for version 1 and never updated when the judge's slices made version 2: the note says the judge counts nowhere, and the gate counts it on two slices. The note's runbook and open items are free text for people. The open items are the report's gaps, each with its fix: more booked and rate-limited cases for Q2 and Q3 in `logistics-stress@v2`, the two WhatsApp notes for a planner, more WhatsApp labels for the judge, and phone cases and a baseline for the new channel.

**What the capstone ends with.** Steps 8.1 to 8.9 add up to the first version of [the acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate):
- a spec from the customer's brief;
- 96 stress cases;
- one interface for four systems;
- a judge checked per slice;
- a gate in CI that blocks a broken "never";
- traces that keep the customer's data in;
- live scores, alerts and a dashboard's data;
- a report and a handover note that agree with the spec.

When HQ builds the portfolio repository, it starts from these solutions.

## Check questions

```question
id: q3-not-shown
prompt: Q3 passes 50 of its 51 cases, 98%, against a bar of 90%. Why does the report say not shown, and what is the fix?
options:
  - Because the 95% interval on 50 of 51 reaches down to 89.6%, below the bar; the fix is more tool-call cases in a new set version, never a lower bar
  - Because one case failed
  - Because the bar is too high, so it should be lowered to 89%
answer: Because the 95% interval on 50 of 51 reaches down to 89.6%, below the bar; the fix is more tool-call cases in a new set version, never a lower bar
explanation: >-
  Step 1.5's cases_needed says a perfect run needs 35 cases for 90%; with one failure it needs more. The open items
  of the handover note name the fix.
```

```question
id: waiting-notes
prompt: Q6's 54 marked notes give an interval above its bar of 80%, but two notes wait for a planner. Why is Q6 not shown?
options:
  - Because a report states measured results only, and the run has not measured every case of Q6; the rule waits even though both waiting notes failing would still leave Q6 above its bar
  - Because 54 is too few
  - Because the judge is not accepted on email
answer: Because a report states measured results only, and the run has not measured every case of Q6; the rule waits even though both waiting notes failing would still leave Q6 above its bar
explanation: >-
  Even with both waiting notes failed, 52 of 56 has an interval from 83.0%, above 80%. The rule does not guess:
  a note waiting for its mark is neither passed nor failed yet, so the criterion waits until a planner marks it.
```

```question
id: stale-note
prompt: The handover note was written for version 1 of the spec, and the judge's slices made version 2. What does handover_problems report, and why does it matter?
options:
  - That the note names version 1 and the spec is version 2; the team would run the gate believing the judge counts nowhere, while it counts on email and portal
  - Nothing, because the criteria did not change
  - Only that the SHA-256 differs
answer: That the note names version 1 and the spec is version 2; the team would run the gate believing the judge counts nowhere, while it counts on email and portal
explanation: >-
  A handover note is a copy of promises, and a copy goes stale. Checking it against the spec, field by field, is
  how the customer's team inherits the gate that was signed.
```

```question
id: why-handover-checked
prompt: In your own words, why is the handover note checked by code against the spec, instead of reviewed by reading it?
answer: >-
  Because the note repeats dozens of facts: bars, owners, results, the judge's slices, who gets each alert. A reader
  checks the ones they remember, and a difference in one number looks like any other number. Code compares every
  repeated fact with the spec and the run, every time either changes, so the note can never quietly disagree with
  what was signed.
explanation: >-
  The same idea runs through the course: a promise written once, in the spec, and every other place that repeats
  it, the gate, the dashboard and the note, checked against it.
```

## Hands-on

`main.py` holds the `Owners`, `SpecCriterion`, `Judge`, `EvalSpec`, `Counts`, `Run`, `Result`, `NoteCriterion`, `NoteAlert` and `Handover` models, the loaders, step 7.1's `spec_hash`, step 1.5's `wilson`, `interval_text`, step 8.5's `count`, step 7.2's `percent` and `handover_markdown`. Beside it are `spec.json`, `results.json` and `handover.json`. Write three functions, and read `test_main.py` first:

- `criterion_result(criterion, counts)` decides one criterion on the run.
- `acceptance_report(spec, run)` writes the report the customer's owners sign.
- `handover_problems(note, spec, run)` names every way the handover note disagrees with the spec and the run.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/88   # this step's folder: 88 is step 8.9
python main.py
```

It prints the acceptance report, says that the handover note agrees with the spec, and prints the note as the customer's team reads it.

## Recap and next

The capstone ends with an acceptance report that says, criterion by criterion, what the run shows and what it cannot show yet. A handover note goes with it that agrees with the spec in every promise it repeats. **Next:** the recap of Module 8 goes back over the whole quality gate, and the courses that use it next.
