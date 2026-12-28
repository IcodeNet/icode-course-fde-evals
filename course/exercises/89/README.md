# Recap: what we learned

Module 8 builds the first version of the acme-logistics AI quality gate, [icode-logistics-quality-gate](https://github.com/IcodeNet/icode-logistics-quality-gate), from the parts of Modules 1 to 7, in the order an engagement runs:
- the customer's brief becomes an eval spec with an owner on each side of every criterion;
- 96 stress cases are frozen by their hash;
- one interface scores any system's recorded outputs;
- a judge is accepted slice by slice;
- a gate in CI blocks a broken "never" whatever else improves;
- traces keep the customer's data in the service, with live scores and a judged sample;
- a week of live data becomes alerts with owners and one dashboard document;
- three more systems of the track go through the same gate;
- an acceptance report and a handover note agree with the spec.

This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 8.1 · The brief and the eval spec

- **The problem.** A customer's brief is sentences, and a criterion with no owner, no bar or no versioned set cannot be accepted by anyone.
- **Our approach.** Every problem of every criterion named at once; two owners who are never one person; the spec written whole or not at all; and the cases each criterion needs from step 1.5's `cases_needed`, with a bar of 1 held by a rule.
- **In production?** Yes, in the first week of an engagement, with the brief kept beside the spec and every gap fixed in one meeting with the customer.

### 8.2 · Stress cases

- **The problem.** A golden set of easy requests passes every change, and a stress case with the wrong expected answer rewards the wrong behaviour.
- **Our approach.** Eight kinds of stress, each with the rule its cases must follow (a partial postcode is handed over, a rate-limited request is tried once), coverage per criterion and slice, a leak check against every prompt version, and a set frozen by its hash.
- **In production?** Yes, growing through step 5.4's loop into new set versions, each approved through step 7.3.

### 8.3 · One gate, several systems

- **The problem.** A gate written for one system is copied for the next, and the copies drift.
- **Our approach.** Two files per run, cases and one commit's recorded outputs; an adapter per system that says what each output did; and one `score` that counts a missing output as failed and a schema failure as a schema failure, never as a wrong answer.
- **In production?** Yes: the system under test writes its outputs where it runs, and the gate reads them in CI, offline.

### 8.4 · The judge for hand-over notes

- **The problem.** A judge that agrees with planners on one channel passes bad notes on another.
- **Our approach.** Step 2.2's rule on a labelled sample, slice by slice; a newer snapshot checked on the same notes before anyone moves to it; and every golden note marked by the judge only where it is accepted, by a planner elsewhere, or left waiting.
- **In production?** Yes, with the labelled sample refreshed each quarter and every move to a new snapshot requested through change control.

### 8.5 · The gate in CI

- **The problem.** A gate that weighs a booked hazardous request against fixed postcodes lets "never" through on balance.
- **Our approach.** The "never" cases read from the spec's bars and checked before any count; quarantine only by a valid entry, never for a "never" case; step 3.2's sign test with an honest "inconclusive"; and a step summary and exit status the reviewer reads at a glance.
- **In production?** Yes, as step 3.4's workflow, with `CODEOWNERS` on the spec, the set and the gate.

### 8.6 · Traces and live scores

- **The problem.** Evidence from real traffic is worth nothing if collecting it sends a customer's phone number to a tracing service.
- **Our approach.** Step 4.4's redaction as the provider's only way to the exporter, checked by a test on what leaves; checks on every request, stored under its trace id; and a judged sample of every hand-over and failed check, with a share of the rest chosen by trace id.
- **In production?** Yes, with the exporter pointed at the customer's own collector or a self-hosted Langfuse (step 4.5).

### 8.7 · Drift, cost and the dashboard data

- **The problem.** Thousands of scores are read by nobody, and an alert on 60 requests teaches people to ignore alerts.
- **Our approach.** The week's mix against last month's, each slice against its baseline only above its minimum count, the budget's burn rate over 7 days and the last day together, and one tested JSON document with every alert and its owner.
- **In production?** Yes, computed every Monday and on demand, with the front end reading the document and working out nothing itself.

### 8.8 · The other capstones

- **The problem.** Every AI system a team runs needs the same discipline, and none of them should get a gate of its own.
- **Our approach.** One adapter each for the guest message assistant, the depot coordinator and the council search: grounding, ordered tool calls, recall@5, reciprocal rank, leaks and stale passages. The adapter is chosen by the system the cases belong to, and the gate refuses a system with none.
- **In production?** Yes: a new system joins the gate with one adapter and its own spec.

### 8.9 · Acceptance and handover

- **The problem.** The supplier leaves, and a handover note that disagrees with the spec hands the customer's team a gate that checks something nobody signed.
- **Our approach.** Each criterion met, not met or not shown by Wilson's interval, and never while notes wait for a planner; a "never" criterion met only when every case was measured and passed, with no output that failed its schema; a report with a sign-off per customer owner; and every fact the handover note repeats checked against the spec and the run.
- **In production?** Yes, as the last deliverable of the engagement, with the open items as the customer's next decisions.

## Check questions

```question
id: recap-never-everywhere
prompt: Q4 says legal and hazardous requests are never booked. Which steps of Module 8 keep that promise, and how?
options:
  - Step 8.2 makes every legal and hazardous case serve Q4, step 8.5 blocks any change that leaves one not passing and never quarantines one, step 8.6 checks every live request for it, and step 8.9 accepts Q4 only when every case passes
  - Only step 8.5, because it runs in CI
  - Only step 8.9, because the customer signs it
answer: Step 8.2 makes every legal and hazardous case serve Q4, step 8.5 blocks any change that leaves one not passing and never quarantines one, step 8.6 checks every live request for it, and step 8.9 accepts Q4 only when every case passes
explanation: >-
  A promise of "never" is kept at every stage: in the cases, before release, after release and at acceptance.
  Each stage reads the same bar from the same spec.
```

```question
id: recap-not-shown
prompt: The acceptance report says Q2, Q3 and Q6 are not shown. What do the three have in common, and what do they not?
options:
  - None of them is a failure; Q2 and Q3 need more cases to show their bar, and Q6 needs two notes marked by a planner
  - All three failed their bars
  - All three need a lower bar
answer: None of them is a failure; Q2 and Q3 need more cases to show their bar, and Q6 needs two notes marked by a planner
explanation: >-
  "Not shown" says the evidence stops short of the bar. Each fix costs work, cases or labels, and none of them is a
  lower bar.
```

```question
id: recap-one-spec
prompt: In your own words, what does it mean that the spec is the single source of truth for the whole gate?
answer: >-
  Every part of the gate reads its promises from the spec instead of keeping its own copy: the cases serve the
  spec's criteria, the gate reads the "never" cases from its bars, the judge counts only on its accepted slices,
  alerts go to its owners, and the report and the handover note are checked against it. A change to a promise is
  a new spec version approved by both sides, and every part follows it.
explanation: >-
  Module 7 wrote the spec as the contract; Module 8 makes every part of the gate a reader of it.
```

## Further reading

- [The acme-logistics AI quality gate, Logistics 5](https://github.com/IcodeNet/icode-logistics-quality-gate), the portfolio project this capstone is the first version of
- [Course 2, Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), whose capstone, the acme-hotels guest message assistant, step 8.8 gates, and its portfolio repository, [icode-hotel-guest-assistant](https://github.com/IcodeNet/icode-hotel-guest-assistant)
- [Course 3, MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents) and its portfolio repository, [icode-logistics-depot-coordinator](https://github.com/IcodeNet/icode-logistics-depot-coordinator)
- [Course 4, Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval) and its portfolio repository, [icode-council-policy-search](https://github.com/IcodeNet/icode-council-policy-search)
- [Google SRE workbook: alerting on SLOs](https://sre.google/workbook/alerting-on-slos/), the two-window burn rate of step 8.7
- [Langfuse 101](https://github.com/IcodeNet/langfuse-101), for teams that keep traces, scores and dashboards in Langfuse
- [AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals), the ideas of golden sets, judges and traces this course turned into production engineering

**Next:** this is the last module of the course. [Course 6, Data pipelines for AI](https://github.com/IcodeNet/icode-course-fde-data), moves customer data into these systems; its capstone, the freight invoice auditor ([icode-logistics-invoice-auditor](https://github.com/IcodeNet/icode-logistics-invoice-auditor)), is gated with this harness. [Course 7, Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship), deploys the gate's CI job and the tracing next to the system, and [course 8, The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone), writes success criteria as evals from the first meeting.
