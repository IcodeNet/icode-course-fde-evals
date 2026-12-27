# Recap: what we learned

Module 2 marks what code cannot, the booking reader's notes to planners, with an LLM judge, and makes its verdicts something a customer can rely on: recorded with their rubric and model, checked against the planners slice by slice, re-checked when the provider changes the model, and paid for no more than needed. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 2.1 · A judge in Python, on recorded replies

- **The problem.** A judge call can stop early, answer with something that is not a verdict, or never answer; counting any of those as a pass makes a struggling judge look good.
- **Our approach.** A structured verdict through the Anthropic SDK, played by recorded replies; `stop_reason` read first; strict validation; the rubric version and the answering model recorded with each verdict; "no verdict" counted on its own.
- **In production?** Yes. The judge's client also has a deadline and retries decided in one place, as [course 2's Module 5](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/50/README.md) teaches, and every verdict is stored with its rubric and model so it can be traced.

### 2.2 · Checking the judge against the customer's experts

- **The problem.** Pooled over every slice the judge looks acceptable, and on WhatsApp it passes a quarter of the notes planners fail.
- **Our approach.** Compare only where both marked; measure the lenient rate on the planners' failed notes with Wilson's interval; apply a rule agreed in advance; write a decision for each slice.
- **In production?** Yes. The labelled sample grows over time from the review queue (Module 5), and the per-slice decisions go into the eval spec (Module 7), so the customer can see which numbers rest on the judge.

### 2.3 · The judge's own regression set

- **The problem.** The provider can move the model alias behind the judge, and a new snapshot can agree more overall while letting more bad notes through on one slice.
- **Our approach.** An alert when a reply names a model other than the pinned snapshot; the labelled sample frozen as the judge's regression set; a regression is any slice accepted before and not now, by the same rule.
- **In production?** Yes. Teams pin a snapshot where the provider offers one, run the judge's regression set on a schedule and on every rubric change, and record each judge change with the customer (Module 7).

### 2.4 · What a judge costs, and how to spend less

- **The problem.** A judge on every note, on every pull request, costs more with every change, and spending less must not leave notes unmarked without saying so.
- **Our approach.** Code checks that fail notes on sight; a cache keyed by the rubric version, the model and the text; a budget checked with the call's most possible cost before the call; every note's outcome names its source.
- **In production?** Yes, with real prices from settings, the cache stored next to the baseline, and the spending reported per day beside course 2's ledger (Module 6 adds alerts on it).

## Check questions

```question
id: recap-which-counts
prompt: The judge is accepted on email and the portal and not on WhatsApp. How is a WhatsApp note marked in the golden set's score?
options:
  - By the judge, because it is the same judge
  - By a planner, because the judge's verdicts do not count on a slice where it was not accepted
  - It is left out of the score
answer: By a planner, because the judge's verdicts do not count on a slice where it was not accepted
explanation: >-
  Leaving the slice out would hide 14.5% of traffic. A planner's mark is the evidence until the judge earns its
  place on that slice.
```

```question
id: recap-new-snapshot
prompt: A reply names a newer snapshot of the judge's model. What happens before its verdicts count again?
options:
  - Nothing; snapshots of one model behave the same
  - The frozen labelled sample is replayed through it, and every slice it was accepted on must still pass step 2.2's rule
  - The cache is used, so nothing changes
answer: The frozen labelled sample is replayed through it, and every slice it was accepted on must still pass step 2.2's rule
explanation: >-
  A new snapshot is a new judge. The cache does not help, because the model is part of its key.
```

```question
id: recap-limits
prompt: In your own words, what does a checked judge prove about a note it passes, and what does it not?
answer: >-
  On a slice where it is accepted, its passes let through at most the agreed share of notes a planner would fail, as
  measured on the frozen sample. It does not prove that a particular note is good, it says nothing on slices where it
  is not accepted, and it holds only for the rubric and model it was checked with.
explanation: >-
  The judge's evidence is about rates on a sample, like every score in the course, which is why its decisions name
  the slice, the rubric version and the model.
```

## Further reading

- [Anthropic: structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs), the `output_config` schema the judge's request sends
- [Anthropic: models overview](https://platform.claude.com/docs/en/about-claude/models/overview), aliases and dated snapshots
- [AI Agents and Evals, step 4.2: calibration and agreement](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md), the confusion matrix and Cohen's kappa
- [Course 2, Module 6: tokens and money](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/60/README.md), counting, a ledger and budgets

**Next:** Module 3 puts the golden set, the metrics and the checked judge into a gate: a pytest suite run in CI on every pull request, compared with the baseline.
