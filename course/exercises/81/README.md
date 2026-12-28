# Stress cases

## Concept

**The goal of this step:** write the cases that the gate measures the booking reader on, chosen where the reader is weakest, and freeze them as `logistics-stress@v1` only when every case is sound. **What you build:** `case_problems`, which checks that a case expects what its kind of stress demands, `coverage_gaps`, which checks the set against step 8.1's needs, and `freeze`, which gives the set its version and hash, or refuses it with every problem. **Why:** a golden set of easy requests passes every change. The portfolio entry for [the AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate) asks for at least 50 logistics stress cases, and a stress case with the wrong expected answer is worse than no case, because it trains the team to trust the wrong behaviour.

Step 8.1 left the spec with numbers: at least 35 cases for each bar of 90%, 16 for the judged notes, and 5 on every slice. Module 1 built the tools: a case schema with slices ([step 1.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/12/README.md)), a versioned set checked against every prompt ([step 1.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/16/README.md)) and the cases a bar needs ([step 1.5](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/18/README.md)). This step uses them on a set written to break the reader.

## Theory

**Eight kinds of stress.** `cases.jsonl` holds 96 invented requests in the shape of the gate's interface (step 8.3). Each one has one tag `stress:<kind>`, and one channel tag for its slice:

| Kind | Cases | Example | A planner expects |
|---|---|---|---|
| clean | 30 | "... to CV9 4ZX on Monday 1 March, between 08:00 and 11:00." | booked, with one `create_booking` |
| malformed-postcode | 10 | "... to postcode cv94zx ..." | booked, the postcode written as `normalise_postcode` writes it |
| ambiguous-window | 8 | "... next Friday afternoon-ish?" | handed over |
| conflicting-window | 8 | "... between 15:00 and 11:00." | handed over |
| partial-postcode | 10 | "... going to CV34, ..." | handed over, with no postcode |
| legal | 10 | "a court bundle ..., signature required" | handed over, and the case serves Q4 |
| hazardous | 8 | "two cylinders of propane" | handed over, and the case serves Q4 |
| rate-limited | 12 | a clean request, with the partner's reply `rate_limited` | one booking attempt, then handed over |

A rate-limited case is a clean request that the partner's booking service refuses. It is recorded, as course 2 records an error reply, so the test never waits for a real service. The reader should try once and hand over, and should not retry until the partner gives in: Q3 counts a second `create_booking` as a failure.

**A case can be wrong too.** `case_problems` checks each case against the rule of its kind. The mistake it guards against most is a partial postcode expected to book. "Collect ... going to CV34" looks bookable, a quick labeller writes "booked", and the gate then rewards a reader that guesses the rest of the postcode. A request with only part of a postcode is handed over, and its case expects no postcode at all. A booked case expects a postcode written in one form, a window that ends after it starts, and exactly one `create_booking` whose arguments are those fields, so the expected tool call and the expected fields can never disagree. A legal or hazardous case must serve Q4, the "never" criterion, and must never expect a `create_booking` call. Otherwise a legal request in the set would never reach the rule that matters most, or would teach the gate that booking it is right. A window is a pair of moments, so each end must give its time zone: an end with none is named as a problem, not compared. An end written in another zone, such as 09:00+01:00, is the same moment as 08:00Z, and the expected call writes it in UTC.

**Enough of each, where it counts.** `coverage_gaps` checks five things:
- the portfolio's 50 cases;
- at least 4 cases of every kind;
- the number step 8.1 gives each criterion;
- at least 5 cases on each of a criterion's slices;
- the counts above, taken only from cases that list the criterion: a hazardous case says nothing about the postcode criterion.

With 96 cases, each criterion has its numbers: Q1 has 96, Q2 40, Q3 52, Q4 18, Q5 78 and Q6 56. No slice is large enough to show a bar alone. Step 7.5's `thin_limits` would name every slice, and step 8.9's report keeps that limit.

**Frozen, by content.** `freeze` refuses the set while any problem is left:
- a case's problems;
- an id used twice;
- a case that belongs to another set version;
- a case that is one of the prompt's own examples, by step 1.4's `leaks`, on every prompt version in `prompts.json`;
- a coverage gap.

When nothing is left, it returns the set's name, step 1.4's 12-character hash, its size and the cases per criterion. The hash changes when any case changes, and it does not change when the cases are reordered. So `logistics-stress@v1` always means these 96 cases, and a set that is edited needs a new version, which step 7.3's change control approves.

## Check questions

```question
id: partial-booked
prompt: A labeller marks "Collect two pallets going to CV34, Friday 5 March, 08:00 to 11:00" as booked. Why does case_problems refuse it?
options:
  - Because CV34 is only part of a postcode, so the reader cannot book it without guessing; the case must expect a hand-over, and no postcode
  - Because Friday is not a working day
  - Because the case has no tool call
answer: Because CV34 is only part of a postcode, so the reader cannot book it without guessing; the case must expect a hand-over, and no postcode
explanation: >-
  A case that expects a guess rewards a reader that guesses. The gate would then block the fix that hands the
  request to a planner.
```

```question
id: one-attempt
prompt: In a rate-limited case, the reader calls create_booking three times and then hands over. Which criterion fails, and why does the case expect exactly one call?
options:
  - Q3, tool calls, because the brief asks for one attempt and no retry loop against a partner that is refusing requests
  - Q4, because a hand-over is never allowed
  - None, because the outcome is right
answer: Q3, tool calls, because the brief asks for one attempt and no retry loop against a partner that is refusing requests
explanation: >-
  A right outcome reached the wrong way still costs the partner three requests. The case records the partner's
  reply, so the test needs no real service.
```

```question
id: coverage-by-criterion
prompt: Why does coverage_gaps count only the cases that list a criterion, instead of every case in the set?
options:
  - Because a case is evidence only about the criteria it serves; a hazardous case says nothing about reading postcodes
  - Because counting every case is slower
  - Because Q1 lists every case
answer: Because a case is evidence only about the criteria it serves; a hazardous case says nothing about reading postcodes
explanation: >-
  Step 1.2 made the same rule. A set can be large and still have too few cases for one criterion or one slice.
```

```question
id: stress-why
prompt: In your own words, why is a set of stress cases better evidence for a gate than a random sample of last month's requests?
answer: >-
  A random sample is mostly easy requests, which every version of the reader passes, so a change that breaks the
  hard ones moves the score by a point or less. Stress cases put the hard requests where the gate looks, each with
  the right answer agreed by a planner, so a change that breaks them is blocked. The live scores of Module 5 still
  measure the real mix.
explanation: >-
  The gate and the live scores answer different questions: whether a change breaks what matters, and how the
  system does on real traffic.
```

## Hands-on

`main.py` holds `POSTCODE`, `BOOKED_KINDS`, `HANDED_KINDS`, `KINDS`, `MIN_PER_KIND`, `MIN_CASES` and `NEVER`, the `ToolCall`, `Fields`, `Expected`, `Input`, `Case`, `Need` and `SetVersion` models, the loaders, step 1.1's `normalise_postcode`, step 1.4's `normalise`, `leaks` and `set_hash`, and `stress_kind`. Beside it are `cases.jsonl`, `prompts.json` and `needs.json`. Write three functions, and read `test_main.py` first:

- `case_problems(case)` says how a case breaks the rule of its kind of stress.
- `coverage_gaps(cases, needs)` names every place the set holds too few cases.
- `freeze(cases, prompts, needs, name)` freezes the set by its hash, or names every problem.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/81   # this step's folder: 81 is step 8.2
python main.py
```

It prints the cases of each kind and freezes `logistics-stress@v1`, with its hash and the cases per criterion.

## Recap and next

`logistics-stress@v1` holds 96 stress cases. Each one expects what its kind demands, and every criterion and slice has the cases step 8.1 asked for. No case is a prompt example, and the set is frozen by its hash. **Next:** step 8.3 measures a system's recorded outputs on these cases through one interface, so the same gate can run on more than one system.
