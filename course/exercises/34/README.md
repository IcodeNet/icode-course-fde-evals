# Flaky cases

## Concept

Step 3.2 counts every case that changed between main's run and the pull request's as a regression or a fix. That assumes a case changes only when the code changes. With a real model behind the booking reader, some cases pass on one run and fail on the next, on the same code: the model reads "weds" as Wednesday three times in five. Such a case is **flaky**. In a paired comparison it turns up as a regression on one pull request and a fix on the next, and each time someone loses an hour looking for a cause that is not there.

[AI Agents and Evals, step 3.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/32/README.md) names the problem: a real model varies between runs, so a case can flip with no change. This step finds the flaky cases from repeated runs and gives the team a way to set one aside without losing it: a **quarantine** with an owner and an end date, which never applies to a case the customer said must never fail.

## Theory

**Finding flaky cases.** The CI gate runs on recorded outputs, which never vary. Flakiness lives in the real model, so the team records the booking reader's answers several times on the same code, here five runs a case (`repeats.json`), as [course 2's step 1.3](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/14/README.md) does for a single reply. A case that passed in some runs and failed in others is flaky, and the share of runs it passed says how badly. A case that always passes or always fails is not flaky: it is a pass or a failure, and it stays in the gate.

**What a quarantine is.** Quarantining a case takes it out of the gate's comparison for a while, so it stops raising false alarms, while someone fixes it: a clearer golden case, a better prompt, or a rule in code. Without limits, a quarantine list becomes the place where hard cases go to be forgotten, and the golden set quietly shrinks to the easy cases. So each entry must have:

| Field | Rule | Why |
|---|---|---|
| `owner` | Not empty | Someone is responsible for the fix |
| `reason` | Not empty | Reviewers can see why the case is set aside |
| `until` | Not in the past, at most 30 days away | It expires; renewing it needs a new reason |
| `case_id` | Not a case that serves a criterion with a bar of 1 | "Legal documents always go to a planner" cannot be set aside because it is hard |

An entry that ends today is still in force; one that ended yesterday is expired, and its case is back in the gate.

**The gate sees what the list allows.** `apply_quarantine` takes a run's results out for valid entries, and the decision step applies it to both runs, main's and the pull request's, so a quarantined case is out of the comparison on both sides. It writes a note for each so the job summary shows what was set aside, and keeps the case in the gate when its entry has problems, with each problem as a note. A broken entry never quietly removes a case.

**A flaky "never" case is a bug, not noise.** BR-003 and BR-005, the legal documents of step 1.1, serve a criterion that allows no failures. BR-003, the court bundle, is booked instead of handed over in one run in five. The criterion behind it allows no failures, so its flakiness is itself a failure: one in five legal deliveries booked without a planner. The fix is a rule in code that hands legal documents over before the model is asked.

## Check questions

```question
id: what-is-flaky
prompt: Over five recorded runs on the same code, which case is flaky?
options:
  - BR-010, which failed all five times
  - BR-004, which passed three times and failed twice
  - BR-001, which passed all five times
answer: BR-004, which passed three times and failed twice
explanation: >-
  Flaky means the result changes with no change to the code. A case that always fails is a real failure, and it
  stays in the gate.
```

```question
id: why-end-date
prompt: Why must a quarantine entry end within 30 days?
options:
  - Because GitHub deletes old files
  - So that setting a case aside is a short promise to fix it, not a way to drop hard cases from the golden set for good
  - Because the case's data expires
answer: So that setting a case aside is a short promise to fix it, not a way to drop hard cases from the golden set for good
explanation: >-
  An entry that expires puts the case back in the gate. Renewing it needs a new reason, which a reviewer sees.
```

```question
id: never-quarantine
prompt: BR-003, a legal-document case, passes four runs in five. Can it be quarantined?
options:
  - Yes, because 80% is a good rate
  - No, because its criterion allows no failures, so failing one run in five is itself the bug to fix
  - Yes, if the owner agrees
answer: No, because its criterion allows no failures, so failing one run in five is itself the bug to fix
explanation: >-
  "Never" is a rule, held in code where possible. A flaky "never" case shows the rule is not held, which the gate
  must keep showing until it is.
```

```question
id: broken-entry
prompt: In your own words, why does an entry with a problem keep its case in the gate instead of removing it?
answer: >-
  A quarantine removes evidence from the gate, so it has to be justified. If an entry with no owner or an expired date
  still removed its case, the list would hide cases without anyone answering for them. Keeping the case, with the
  problem as a note, makes the team fix the entry or the case.
explanation: >-
  The same rule runs through the course: when something is unclear, the safe default is to keep the evidence.
```

## Hands-on

`main.py` holds `Entry`, `TODAY`, `NEVER`, `MAX_DAYS`, and loaders for `repeats.json` and `quarantine.json`. Write three functions, and read `test_main.py` first:

- `flaky_cases(repeats)` returns the flaky cases with the share of runs each passed.
- `quarantine_problems(entry)` returns why an entry may not set its case aside.
- `apply_quarantine(results, entries)` returns the results the gate sees, and notes for the report.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/34   # this step's folder: 34 is step 3.3
python main.py
```

It finds three flaky cases, sets one aside, and refuses three entries, each with its reason.

## Recap and next

Flaky cases are now found from repeated runs and set aside only with an owner, a reason and an end date, and never when the customer said "never". **Next:** step 3.4 puts the gate into GitHub Actions, and decides who may change the bar.
