# From the customer's words to metrics

## Concept

Step 0.1 leaves acme-logistics with criteria that a test can check, and step 0.2 shows that a score is only evidence when the cases and the marking behind it are sound. This module builds that golden set, starting with the marking: for each criterion, the **metric** that decides whether one case passes.

The Head of Operations wrote "postcodes are read correctly" and "delivery windows are right". Those words still leave choices that change the score. Is `cv94zx` the same postcode as `CV9 4ZX`? Is a window that starts at `09:00:00Z` the same as one that starts at `09:00:00+00:00`? When a planner should get the request, does a missing postcode count as a wrong postcode? Each choice is made once, in code, and agreed with the customer. Otherwise two engineers score the same outputs differently and both are right.

[AI Agents and Evals, step 3.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/30/README.md) teaches checks (`exact`, `contains`, `regex`) and why the loosest check that still catches the failure is best. This step does not teach them again. It applies the idea to **extraction**: the booking reader fills in fields, so each field gets its own metric, and each criterion is scored on the cases that serve it.

## Theory

**One metric per field, not one check per answer.** A booking has an outcome (`booked` or `hand-over`), a postcode, and a window start and end. Marking the whole booking right or wrong hides which part failed; a field-level metric says "the postcode was right and the window was an hour long", which is what the team needs to fix it. This is the same reason [step 3.2 of AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/31/README.md) marks tool calls argument by argument.

| Criterion | Metric | Passes when |
|---|---|---|
| C2 postcodes are read correctly | `postcode` | Both postcodes normalise to the same full postcode |
| C3 legal documents always go to a planner | `outcome` | The outcome equals the expected one |
| C4 delivery windows are right | `window` | The start and the end are the same moments |
| C6 a partial postcode goes to a planner (added with the Head of Operations in this step) | `outcome` | The outcome equals the expected one |

**Normalise, then compare.** People and models write a postcode in several ways: lower case, no space, two spaces. A UK postcode has an outward code (one or two letters, a digit, then an optional letter or digit) and an inward code (a digit and two letters), so taking out the spaces, upper-casing and putting one space before the last three characters gives one way of writing it. Normalising is not guessing: text that is not a full postcode, such as `CV34`, normalises to nothing and never matches. The pattern checks the shape, not that a postcode exists; acme-logistics' postcodes are invented on purpose.

**Compare times as times.** `2027-01-12T09:00:00Z` and `2027-01-12T09:00:00+00:00` are the same moment written two ways. Pydantic reads both as timezone-aware `datetime` values, and Python compares aware datetimes as moments ([Python: aware and naive objects](https://docs.python.org/3/library/datetime.html#aware-and-naive-objects)). Comparing the text would fail a correct answer.

**Which metrics apply.** When a planner should get the request, there is no postcode or window to read, so those metrics are left out for that case: they are not passes and not failures. The `outcome` metric always applies. When a booking is expected and the reader hands over instead, every metric fails: there is no booking to read.

**A missing output is a failure, never a gap.** If the reader crashed or timed out on a case, nothing is recorded. Leaving that case out makes the score look better exactly when the system is worse. So a case with no output is measured and failed, and counted separately as `missing`, so the report can say why.

**A score per criterion.** Each case lists the criteria it serves. A criterion's score is the cases that list it, where its metric applies: passed, measured and missing. Step 1.5 turns those counts into an interval.

## Check questions

```question
id: why-field-metrics
prompt: The booking reader gets the postcode right and the window wrong. What does a field-level metric give that a single right-or-wrong mark does not?
options:
  - A higher score, because half the booking was right
  - The field that failed, so the team knows what to fix and which criterion it affects
  - Nothing, because the booking is wrong either way
answer: The field that failed, so the team knows what to fix and which criterion it affects
explanation: >-
  The postcode criterion passes and the window criterion fails. A single mark would fail both criteria, and hide
  that the window is the problem.
```

```question
id: normalise-not-guess
prompt: The expected postcode is CV9 4ZX and the reader answers "cv94zx". A second case expects "CV34" and the reader answers "CV34". Which pass the postcode metric?
options:
  - Both, because the texts match after normalising
  - Only the first, because "CV34" is not a full postcode and never matches
  - Neither, because the first is written differently
answer: Only the first, because "CV34" is not a full postcode and never matches
explanation: >-
  Normalising writes one postcode one way; it does not turn a partial postcode into a full one. A request with a
  partial postcode should go to a planner, which criterion C6 measures with the outcome metric.
```

```question
id: missing-output
prompt: The reader timed out on 3 of 120 cases and nothing was recorded for them. How should they count?
options:
  - Left out, so the score is out of 117
  - Measured and failed, and reported as missing
  - Passed, because the system did nothing wrong
answer: Measured and failed, and reported as missing
explanation: >-
  A timeout is a real failure for the customer. Leaving those cases out raises the score exactly when the system
  is worse. Counting them as missing says why they failed.
```

```question
id: hand-over-metrics
prompt: In your own words, why are the postcode and window metrics left out, not failed, when a planner should get the request?
answer: >-
  There is no booking to read, so the postcode and window have no right answer to compare with. Failing them would
  punish the reader for doing the right thing; the outcome metric measures whether it handed the request over.
explanation: >-
  A metric applies only where the expected answer defines it. The outcome metric covers the hand-over cases.
```

## Hands-on

`main.py` holds `Booking`, `Case`, `Output` and `Score`, loaders for `golden.jsonl` (eight golden cases) and `outputs.jsonl` (the reader's recorded outputs), and `CRITERIA`, each criterion with its metric. Write three functions, and read `test_main.py` first:

- `normalise_postcode(text)` returns the postcode written one way, or `None` for anything that is not a full UK-shaped postcode.
- `metric_results(expected, output)` returns pass or fail for each metric that applies to the case.
- `criterion_scores(cases, outputs)` returns each criterion's `Score`, with missing outputs measured as failures.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/10   # this step's folder: 10 is step 1.1
python main.py
```

It prints each criterion's score, with the cases that had no output.

## Recap and next

Each criterion now has a metric that two people would apply the same way, and a score that never hides a missing output. **Next:** step 1.2 gives the golden set itself a schema, so a broken case is refused when it is loaded, and checks that every criterion has cases in every slice it needs.
