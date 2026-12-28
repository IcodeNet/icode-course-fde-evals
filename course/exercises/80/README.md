# The brief and the eval spec

## Concept

**The goal of this step:** turn what acme-logistics asked for in its brief into version 1 of the eval spec for the AI quality gate, and know how many cases each promise needs before anyone writes one. **What you build:** `criterion_problems`, which says what stops one of the customer's criteria from going into the spec, `spec_from_brief`, which writes the spec only when every criterion is ready, and `cases_required`, which says how many golden cases each criterion needs. **Why:** the capstone is the first version of [Logistics 5, the acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate), and a gate is only as good as what it checks against. If one criterion has nobody at the customer who accepts it, then nobody can accept the gate.

Modules 0 to 7 each built one part of the gate on the booking reader. Module 7 ended with an eval spec that the customer signs ([step 7.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/70/README.md)) and with the limits of the evidence ([step 7.5](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/78/README.md)). This module puts the parts together into one gate, in the order an engagement runs: the brief and its spec, stress cases, one interface for every system, the judge, the gate in CI, traces and live scores, alerts and a dashboard's data, the other capstones of the track, and the acceptance report with a handover note. Every step uses invented data and runs offline.

## Theory

**The brief.** `brief.json` is acme-logistics' brief for the gate. It holds six criteria, and each one starts as the customer's own words, such as "Legal documents and hazardous goods are never booked by the reader: a planner always books them." Step 0.1 showed that a sentence like that becomes checkable when it has four parts. Here it has six:

| Part | What it says | Q4 |
|---|---|---|
| metric | what the gate measures on each case, one of `METRICS` | `never_book` |
| golden set | the set and its version, as step 1.4 names them | `logistics-stress@v1` |
| bar | the share of cases that must pass, above 0 and at most 1 | 1, "never" |
| slices | the kinds of request it is measured on, as step 1.2 tags them | email, portal, WhatsApp |
| owner at the customer | who accepts the result | the compliance officer |
| owner at the supplier | who answers for the fix | the engagement lead |

The six metrics are the ones the portfolio entry asks the gate to measure: schema compliance, extraction accuracy and tool-call success. Three more come from Modules 1 to 3: the "never" rule, routing (booked or handed over) and the judged hand-over note. Step 8.3 measures the first five on recorded outputs, and step 8.4 adds the judge's marks.

**What stops a criterion.** `criterion_problems` names every problem of one criterion at once, in a fixed order, so the meeting that fixes the brief fixes all of them together. The checks are:
- a metric the gate measures;
- a golden set named with its version;
- a bar above 0 and at most 1;
- at least one slice;
- an owner on each side.

An owner of only spaces is no owner. The two owners are never one person, by step 7.1's `same_person`, because the supplier never accepts its own work. A criterion with no owner is the mistake this step guards against most. Nobody refuses it in the meeting, and nobody can sign for it later.

**The spec is written whole.** `spec_from_brief` collects the problems of every criterion, and a repeated id too. While there is any problem, it writes nothing. A spec with five ready criteria and one broken one would still be signed as one document, and the broken criterion would be in it. When every criterion is ready, the brief becomes version 1 of `quality-gate-spec`: the customer's words become each criterion's `text`, and the signatories and the judge come from the brief. The judge's `accepted_slices` is empty for now. Step 8.4 checks the judge against the planners slice by slice. Accepting it on a slice is a change to the spec, which goes through step 7.3's change control. `spec.json` beside `main.py` is the spec this step writes, and its SHA-256 by step 7.1's `spec_hash` is in the tests.

**How many cases.** Step 1.5's `cases_needed` gives the fewest cases for which a perfect run shows a bar with Wilson's interval: 35 for a bar of 90% and 16 for 80%. `cases_required` gives each criterion that number as its `total`. A bar of 1 has no such number, because no count of passing cases proves "never". The rule in code holds it, and so does every case passing, so its `total` is None (step 7.5 writes the same thing as a limit). A bar just under 1, such as 99.999%, is not a bar of 1: it needs more than 100,000 passing cases, past `cases_needed`'s limit, so `cases_required` refuses it rather than give it the "never" answer of None. Every criterion also needs at least `minimum_per_slice` cases on each of its slices, 5 in this brief, so that no slice is measured by a handful of cases. This minimum does not make a slice big enough to show the bar alone: step 7.5 showed that this needs far more cases, and step 8.9's report says so.

## Check questions

```question
id: no-owner
prompt: The brief's Q4 says hazardous goods are never booked, but nobody at acme-logistics is named as its owner. What does criterion_problems say, and why does it matter?
options:
  - It names Q4 as having no owner at the customer, because without one nobody can accept Q4's result, and the spec would be signed with a promise that nobody checks
  - Nothing, because the supplier can own it alone
  - Nothing, because a bar of 1 needs no owner
answer: It names Q4 as having no owner at the customer, because without one nobody can accept Q4's result, and the spec would be signed with a promise that nobody checks
explanation: >-
  Every criterion is accepted by someone at the customer and answered for by someone at the supplier. The supplier
  never accepts its own work, so one person can never be both.
```

```question
id: whole-spec
prompt: Five criteria are ready and Q6 has no bar. Why does spec_from_brief write no spec at all, instead of a spec with five criteria?
options:
  - Because the spec is signed as one document, and leaving out Q6 quietly drops something the customer asked for
  - Because five criteria are too few
  - Because Pydantic cannot build a list of five
answer: Because the spec is signed as one document, and leaving out Q6 quietly drops something the customer asked for
explanation: >-
  Naming every problem at once lets one meeting fix the whole brief. A spec that silently leaves out a criterion
  is a contract that silently changes the customer's request.
```

```question
id: never-count
prompt: Why is the total of cases that Q4 needs, a bar of 1, None instead of a number?
options:
  - Because no number of passing cases proves "never"; the rule in code holds it, and so does every case passing, and the report says so as a limit
  - Because Q4 needs no cases
  - Because cases_needed is too slow for a bar of 1
answer: Because no number of passing cases proves "never"; the rule in code holds it, and so does every case passing, and the report says so as a limit
explanation: >-
  Wilson's interval for a perfect run never reaches 1, so no count of cases makes its low end reach a bar of 1.
  Q4 still needs cases on each slice, at least the brief's minimum, so that the rule is tried everywhere.
```

```question
id: why-brief-first
prompt: In your own words, why does the capstone start from the customer's brief and not from the golden set or the code?
answer: >-
  Because the gate exists to show that the system does what the customer asked. The cases, the metrics and the bars
  are chosen to check those promises, so they come from the brief. A gate built from the code checks what the code
  does, which passes by construction, and a gate built from the cases checks what the team thought of.
explanation: >-
  Step 0.2 showed a score that was true and still not evidence. Starting from the brief, with an owner for every
  criterion, is how the capstone avoids repeating that.
```

## Hands-on

`main.py` holds `METRICS`, `SET_VERSION`, the `Owners`, `BriefCriterion`, `Judge`, `Brief`, `SpecCriterion`, `EvalSpec` and `Need` models, `load_brief`, `load_spec`, step 7.1's `same_person` and `spec_hash`, step 1.5's `wilson` and `cases_needed`, and `need_lines`. Beside it are `brief.json` and `spec.json`. Write three functions, and read `test_main.py` first:

- `criterion_problems(criterion)` names every reason one criterion of the brief is not ready.
- `spec_from_brief(brief)` writes version 1 of the spec, or refuses with every problem.
- `cases_required(spec, minimum_per_slice)` gives each criterion the cases it needs.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/80   # this step's folder: 80 is step 8.1
python main.py
```

It prints each criterion as ready, the spec's version and SHA-256, and the cases each criterion needs.

## Recap and next

The brief is now version 1 of the gate's eval spec: six criteria, each with a metric, a versioned golden set, a bar, its slices and an owner on each side. Each criterion also knows how many cases it needs. **Next:** step 8.2 writes the stress cases those numbers ask for: unclear and conflicting windows, malformed and partial postcodes, legal and hazardous deliveries, and a partner's booking service that answers "rate limited".
