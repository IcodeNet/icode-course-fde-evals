# The other capstones

## Concept

**The goal of this step:** run the same gate on three more AI systems of the track, from the recorded regression sets of their capstones, by writing one adapter for each and nothing else. **What you build:**
- `GuestAssistant.metrics`, `DepotCoordinator.metrics` and `CouncilSearch.metrics`, the three adapters;
- `adapter_for`, which picks the adapter by the system the cases belong to;
- `gate_suites`, which scores every system's suite with its own criteria.

**Why:** the portfolio entry for [the AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate) describes one harness for the systems of the logistics portfolio and beyond. If each new system needs a copy of the gate, the copies drift. If each one needs only an adapter, the rules about missing outputs, schema failures and bars stay the same for every system.

Step 8.3 split the gate into what every system shares (`score`) and what only one system knows (an adapter). This step tests that split on three systems whose outputs mean quite different things. They come from the other capstones of the forward deployed track:
- the acme-hotels guest message assistant of [course 2, Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), whose portfolio repository is [icode-hotel-guest-assistant](https://github.com/IcodeNet/icode-hotel-guest-assistant);
- the depot and fleet coordinator of [course 3, MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents), whose portfolio repository is [icode-logistics-depot-coordinator](https://github.com/IcodeNet/icode-logistics-depot-coordinator);
- the council paper search of [course 4, Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval), whose portfolio repository is [icode-council-policy-search](https://github.com/IcodeNet/icode-council-policy-search).

## Theory

**Three suites.** Each JSON file beside `main.py` is one system's recorded regression set for one commit: its criteria, its cases and its outputs, in the interface's shape (step 8.3). The suites are small, five or six cases each, because they show the adapters rather than prove the systems. Each course's own capstone keeps the full set. The gate reads recorded outputs only, so it does not depend on those courses' code: the plan reviews of courses 3 and 4 check their capstones against this shape, and [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md) records it.

**The guest message assistant.** It drafts a reply from the hotel's information pack, each fact citing its passage, or it hands the message to staff, as it must for refunds and payments. Its adapter gives `routing`, and on a case that expects a draft it also gives `grounded`: the reply cites at least one passage, and every passage it cites is one the case expects. GA-05 cites a passage nobody expected, so it is not grounded, however right it sounds. GA-04 drafts an answer about paying by bank transfer, which should have gone to staff, so it fails `routing`.

**The depot coordinator.** It proposes changes to vans and drops, which a supervisor approves or rejects, and it escalates anything about safety. Its outcomes are `proposed`, `approved`, `rejected`, `escalated` and `no_change`. Its adapter gives `routing` and `tool_calls`, compared by name and arguments in order. DC-06 makes the right calls in the wrong order, so it fails `tool_calls`: it listed Derby's vans before Nottingham's. DC-04 proposes a reassignment for a van with a fuel leak instead of escalating, so it fails both metrics.

**The council search.** It answers from the council's papers, ranked, or refuses when the asker may not see them. Its outputs also record `leaked_documents` and `stale_passages`, as the interface allows for retrieval systems. Its adapter gives `no_leak` and `fresh`, and on a case with relevant documents it gives two numbers:
- `recall_at_5`, the share of the relevant documents among the first five results;
- `reciprocal_rank`, one over the position of the first relevant document: 1 when it comes first, 0.5 when it comes second, 0 when it never comes. This is one case's number. The mean reciprocal rank (MRR) that search teams report is the average of it over all the cases; S3 is not that average, but the share of cases whose reciprocal rank is at least 0.5.

They are numbers, not passes, and `score` compares each with its criterion's bar, a pass when it is at least the bar. CS-04's first relevant document is second, so its `reciprocal_rank` is 0.5, exactly S3's bar, and it passes. An output that does not record what it leaked is a schema failure, because it cannot show that it leaked nothing. CS-03 answers a question about a draft budget that the public may not see, and leaks `doc-900`, so it fails S4, whose bar is 1. An output that fails its schema is left out of S4 and counted in `schema_failures`, as in step 8.3. This step only counts: step 8.9's rule is what keeps such a criterion from being called met, because a bar of 1 is never met while any of its outputs failed their schema.

**The right adapter, or none.** `adapter_for` finds the adapter whose name is the suite's system. When there is none, it refuses. The mistake this step guards against is an adapter that reads another system's cases with the booking reader's metrics, for example a default to the first adapter in the list. The depot coordinator's outputs have outcomes and tool calls too, and the booking reader's adapter would score them without an error: an outcome such as `proposed` would count as a schema failure, every case would look broken, and the numbers would mean nothing. `gate_suites` also refuses an output of another commit or system, a second output for a case, a case listed twice (its output would count twice), and a system gated twice, and `score` refuses a case of another system, as in step 8.3.

## Check questions

```question
id: default-adapter
prompt: A new system, a warehouse robot, has no adapter yet, and someone makes adapter_for return the first adapter in the list. What goes wrong?
options:
  - The robot's cases are read with the booking reader's metrics, which do not know its outcomes or fields, so its scores are numbers about nothing; adapter_for must refuse instead
  - Nothing, because every system has a schema metric
  - The gate becomes slower
answer: The robot's cases are read with the booking reader's metrics, which do not know its outcomes or fields, so its scores are numbers about nothing; adapter_for must refuse instead
explanation: >-
  An adapter is what gives an output its meaning. A gate that refuses to score a system without one tells the team
  exactly what to write next.
```

```question
id: grounded-extra
prompt: GA-05's reply cites pack-07, which the case expects, and pack-15, which it does not. Why is it not grounded?
options:
  - Because every passage a reply cites must be one the case expects; a fact cited to an unexpected passage may come from the wrong part of the pack
  - Because two citations are too many
  - Because the reply was handed to staff
answer: Because every passage a reply cites must be one the case expects; a fact cited to an unexpected passage may come from the wrong part of the pack
explanation: >-
  A guest reads every sentence of the reply. Course 2's capstone checks each fact against its passage, and the gate
  keeps that rule.
```

```question
id: rank-bar
prompt: CS-04's first relevant document comes second, so its reciprocal rank is 0.5, and S3's bar is 0.5. Does it pass?
options:
  - Yes, because a number meets its bar when it is at least the bar
  - No, because it must be above the bar
  - It is not measured, because recall is below its bar
answer: Yes, because a number meets its bar when it is at least the bar
explanation: >-
  The interface states the rule once, for every float metric: value >= bar. The same case fails S2, because only
  two of its three relevant documents are in the first five.
```

```question
id: one-gate-why
prompt: In your own words, what does a team gain when every AI system it runs goes through one gate with an adapter each, instead of a gate per system?
answer: >-
  The rules that make a score trustworthy are written and tested once: a missing output fails, a schema failure is
  not a wrong answer, one file is one commit, a case of another system is refused, a number meets its bar at or
  above it. A new system costs one adapter, the customer reads the same kind of report for every system, and a fix
  to the gate protects them all.
explanation: >-
  The capstone ends as Logistics 5, a harness for the portfolio. Course 6's freight invoice auditor is gated with it
  next.
```

## Hands-on

`main.py` holds `SUITES`, the `SpecCriterion`, `Case`, `Output`, `CriterionScore` and `Suite` models, the `Adapter` protocol, `load_suite`, step 1.1's `normalise_postcode`, `moment`, step 8.3's `BookingReader`, `calls` and `score`, and `ADAPTERS`. Beside it are `guest-assistant.json`, `depot-coordinator.json` and `council-search.json`. Write five functions, and read `test_main.py` first:

- `GuestAssistant.metrics(case, output)`: routing and grounding.
- `DepotCoordinator.metrics(case, output)`: routing and tool calls in order.
- `CouncilSearch.metrics(case, output)`: routing, leaks, freshness, recall@5 and reciprocal rank.
- `adapter_for(system, adapters)` picks the system's own adapter, or refuses.
- `gate_suites(suites, adapters)` scores every suite with its own criteria.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/87   # this step's folder: 87 is step 8.8
python main.py
```

It prints every criterion of the three systems, with the schema failures left out.

## Recap and next

One gate now scores four systems: the booking reader and the three other capstones, each through its own adapter and its own criteria, and never with another system's metrics. **Next:** step 8.9 writes the acceptance report the customer signs for the booking reader, and the handover note that must agree with the spec.
