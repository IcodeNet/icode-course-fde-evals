# Recap: what we learned

Module 7 writes down, with the customer, what is promised and how both sides know it is kept: the eval spec, a versioned file with the criteria, set versions, bars, owners on both sides, the judge's slices, the data that leaves the service and the rule for disputes, named by the statement of work by version and SHA-256; the acceptance run on the agreed commit and set, with a report that never calls a point score "met" when its interval reaches below the bar; change control, where every new bar, set, model or judge is a new version approved by both owners and every report says which version it measured; service levels for quality measured every week on live traffic, with agreed actions when a level is missed; and the limits of the evidence, in the spec and in every report. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 7.1 · The eval spec

- **The problem.** Every number in Modules 1 to 6 rests on choices, and choices kept in emails are remembered differently by each side when a result is disputed.
- **Our approach.** One versioned file, checked by a JSON Schema written from its Pydantic model, with every problem named at once; checks across files for what a schema cannot know, such as a criterion that points at a set version that does not exist; two owners per criterion who are never one person; and a statement of work that names the spec by version and SHA-256, so an edit without a new version is caught.
- **In production?** Yes, as an appendix to the statement of work, kept in the repository beside the golden sets under step 3.4's `CODEOWNERS`, with the schema file given to the customer's team.

### 7.2 · The acceptance run and its report

- **The problem.** A report that says "met" on a point score claims more than the cases show, and a report on a commit nobody agreed is evidence about other code.
- **Our approach.** One run on the agreed commit, spec version and set version, refused when anything differs; each criterion's passes, Wilson's interval, its bar and "met", "not met" or "not shown" in words; a bar of 1 met only by every case passing; every failure listed by slice; the share of cases labelled by planners; and a sign-off for each customer owner.
- **In production?** Yes, once per release that the customer accepts, with the report kept beside the spec version and the run's results, and "not shown" fixed by more cases rather than a lower bar.

### 7.3 · Change control

- **The problem.** After signing, bars, sets, models and judges change, and a quiet change makes last month's report a comparison of two different things.
- **Our approach.** A change request with a reason and the approval of both people who answer for what it touches: a criterion's owners for its bar or set, the signatories for the model or the judge; a new judge accepted slice by slice again; each change applied as a new version with its decision in the spec's history; and a first line on every report that says which version it measured, and when that is not the version in force.
- **In production?** Yes, as a pull request that changes the spec, with the approvals recorded in its history, the statement of work's clause updated to the new version and hash, and step 2.3's regression set run before any judge change is requested.

### 7.4 · Quality after go-live

- **The problem.** Acceptance is one run on the golden set; after go-live the customer needs a promise about every week, on the requests it really receives, and a target with no consequence is not an agreement.
- **Our approach.** Service levels per slice on the live check scores of every request, never on the golden set, Monday to Sunday, with a minimum count and an owner; the week's rate against the target with no interval, because every request is scored; and actions agreed in advance: a written review after a missed week, and the slice handed to planners after a second in a row, until a week is met.
- **In production?** Yes, with the weekly report sent to each owner, the fallback switched on through the system's own hand-over, and the targets reviewed with the baselines of step 6.2 when the system changes on purpose.

### 7.5 · What evals cannot promise

- **The problem.** A report with no limits reads as a promise about everything, including slices it never measured.
- **Our approach.** Limits found from the spec, the coverage and live traffic: criteria and slices with too few cases to show their bar, by step 1.5's `cases_needed`; a bar of 1 that no number of cases shows; slices where the judge is not accepted; live slices with no golden case; and what a passing gate does not say. All written into the spec, and every one added to the customer's report.
- **In production?** Yes, recomputed whenever the set, the judge or the traffic changes, each limit with its fix (more cases, more labels, a new slice in the golden set) for the customer to choose from.

## Check questions

```question
id: recap-where-promise
prompt: A planner says the booking reader has got worse on WhatsApp since February. Which parts of Module 7 decide what happens next?
options:
  - Step 7.4's service level for WhatsApp, measured on live traffic, with its agreed review and fallback; step 7.5's limits, which say what the golden set can show about WhatsApp; and step 7.1's disputes rule for any case the two sides disagree on
  - Only step 7.2's acceptance report, because it was signed
  - None, because acceptance is over
answer: Step 7.4's service level for WhatsApp, measured on live traffic, with its agreed review and fallback; step 7.5's limits, which say what the golden set can show about WhatsApp; and step 7.1's disputes rule for any case the two sides disagree on
explanation: >-
  Acceptance shows what was true on one commit and one set. After go-live the promise is the service level, its
  limits are written down, and a disputed case has a rule agreed before anyone disagreed.
```

```question
id: recap-not-shown-everywhere
prompt: Steps 7.2 and 7.5 both say "not shown" about something. How do they differ?
options:
  - Step 7.2 says a criterion's run cannot show its bar, because the interval reaches below it; step 7.5 says where no run on this set can show it, such as a slice with fewer cases than a perfect run needs
  - They are the same
  - Step 7.2 is about the judge and step 7.5 about the gate
answer: Step 7.2 says a criterion's run cannot show its bar, because the interval reaches below it; step 7.5 says where no run on this set can show it, such as a slice with fewer cases than a perfect run needs
explanation: >-
  One is about a result, the other about the evidence a set can ever give. Both are fixed with more cases, never
  with a lower bar.
```

```question
id: recap-why-both-owners
prompt: In your own words, why does almost everything in this module name two people, one at the customer and one at the supplier?
answer: >-
  Because an eval in a contract is a promise between two sides. The customer's person accepts results and agrees
  to changes, so the supplier never marks its own work or moves its own bar; the supplier's person answers for the
  system and for the fix when a level is missed. With only one side named, a disagreement has nobody to settle it.
explanation: >-
  The capstone, Module 8, writes the same spec for the acme-logistics AI quality gate and ends with the acceptance
  report and a handover note that must agree with it.
```

## Further reading

- [Google SRE book: service level objectives](https://sre.google/sre-book/service-level-objectives/), SLIs, SLOs and SLAs, and why an agreement includes the consequences of missing a target
- [Pydantic: JSON Schema](https://pydantic.dev/docs/validation/latest/concepts/json_schema/index.md), how step 7.1's schema file is written from its model
- [Google SRE workbook: alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), the error budgets of step 6.4 that step 7.4's service levels sit beside
- [AI Agents and Evals, step 5.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/52/README.md), an eval report for the team, which step 7.2 writes for the customer
- [Langfuse 101](https://github.com/IcodeNet/langfuse-101), for teams that keep their scores and datasets in Langfuse: lesson 13 gates on experiments and lesson 16 closes the feedback loop, the same evidence a spec can point at
- [Course 1, step 6.8](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/67/README.md), the handover note that Module 8's capstone writes beside the acceptance report

**Next:** Module 8, the capstone, builds the first version of the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate): the brief and its eval spec, stress cases, one gate for several systems, the judge, the gate in CI, traces and live scores, drift and cost alerts, and the acceptance report with a handover note. Module 8 is coming soon; [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md) describes it.
