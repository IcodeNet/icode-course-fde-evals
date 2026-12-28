# Course plan: Eval gates and production monitoring

Course 5 of the forward deployed AI engineer track, in [Icode Workshop](https://github.com/IcodeNet/Icode-workshop). It follows the shape of the worked examples in [AGENTS.md](../AGENTS.md#plan-a-course-from-these-examples) and the plans of course 1, [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python/blob/main/docs/course-plan.md), and course 2, [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models/blob/main/docs/course-plan.md). Modules 0 to 7 are written; Module 8 follows, in its own PR.

Every example follows acme-logistics, an invented freight company with depots in the English Midlands, and its AI systems. Every customer, request, consignment, postcode, price and person is made up.

## Problem

A team builds an AI system, tries it on the examples it knows, and it looks fine. Then it has to be released, and nobody can say, with evidence, that it is good enough: the customer's idea of "working" was never written down, the eval in the notebook ran on another commit, half its cases are the prompt's own examples, and its judge passes replies the customer's experts would fail. After release the prompt is edited, the provider updates the model and customers write in new ways. Nothing crashes when the answers get worse, so nobody notices until a customer does, and nobody can show the customer what was promised or whether it is kept.

## Goal

Prove that an AI system works and keep proving it, in Python: turn a customer's success criteria into versioned golden sets; score answers with code checks and with an LLM judge checked against the customer's experts; block a change in CI when it makes the system worse; trace every request in production with OpenTelemetry, and send traces to Langfuse when the customer wants it; score live traffic; raise alerts when inputs or scores drift or cost climbs; and write the criteria, sets, bars and owners into the contract with the customer. Every test runs offline on recorded replies, at no cost. The capstone is the first version of the acme-logistics AI quality gate.

## Main terms

| Term | The question it answers |
|---|---|
| Success criterion (metric, golden set, bar, owner) | What does "it works" mean, in a form a test can check, and who on the customer's side accepts it? |
| Golden set and slice | Which cases do we measure on, which version of them, and which kinds of request (channel, service, region) do they cover? |
| Check | Which answers can code mark pass or fail, the same way every time? |
| LLM judge and checking the judge | Who marks what code cannot, and how do we know its marks agree with the customer's experts? |
| Baseline and regression gate | Does this change make the system worse than the last accepted version, by enough to block it? |
| Trace and span (OpenTelemetry) | What happened to one real request in production, step by step, with timing, tokens and outcome? |
| Live score | How good are the answers to real requests, measured after release? |
| Drift | Has real traffic, or the quality of the answers to it, moved away from what we measured? |
| Alert and burn rate | When is a change in quality, cost or latency worth telling a named person, and how fast is the budget going? |
| Eval spec | What did we promise the customer, and how do both sides know the promise is kept? |

How they differ: a check marks one answer, a golden set is the cases, a criterion is the bar and its owner; a check is code, a judge is a model that is checked before its marks count; a regression gate runs before release on the golden set, a live score after release on real traffic; drift says the golden set no longer looks like real traffic; a trace is a record, a live score is a judgement on it, an alert is the rule that tells someone; the eval spec is the promise, and the rest of the course is how it is kept.

## Before

Courses 1 and 2 of the track, or the same skills, and the ideas of evals from [AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals). This course links them step by step instead of teaching them again:

| From | Used here for |
|---|---|
| Course 1, [2.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/20/README.md) and [2.2](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/22/README.md): Pydantic models and safe errors | Every case, criterion, verdict and score is a Pydantic model |
| Course 1, [3.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/30/README.md): fixtures and parametrised tests | Module 3's eval suite as parametrised pytest cases |
| Course 1, [5.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/50/README.md) to [5.5](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/58/README.md): a FastAPI service, in-memory tests, structured logs | Module 4 traces a service; Module 5 scores its traffic |
| Course 1, [6.8](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/67/README.md): a CI workflow and a handover note | Module 3's gate job; the capstone's handover |
| Course 2, [0.2](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/02/README.md) and Module 1: recorded replies through `httpx2.MockTransport` | Every judge call in Module 2 is played the same way |
| Course 2, Module 2: structured output | The judge's verdict is a Pydantic schema |
| Course 2, Module 5, step 5.6: one log line per model call | Module 4 turns the same facts into span attributes |
| Course 2, Module 6: tokens, a cost ledger and budgets | Module 2's judge budget; Module 6's cost alerts |
| AI Agents and Evals, [3.1 golden sets and checks](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/30/README.md), [3.2 tool-call correctness](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/31/README.md), [3.3 pass rates and regression gates](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/32/README.md) | The ideas of Modules 1 and 3: assumed, not taught |
| AI Agents and Evals, [4.1 rubrics](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/40/README.md), [4.2 calibration and agreement](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md) (Cohen's kappa), [4.3 position and verbosity bias](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/42/README.md) | The ideas of Module 2: assumed, not taught |
| AI Agents and Evals, [5.1 traces, observations and scores](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/50/README.md), [5.2 cost and latency](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/51/README.md), [5.3 an eval report](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/52/README.md) | The vocabulary of Modules 4 to 7 |
| LangChain and LangGraph, [13 testing and evaluation](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/13/README.md) and [14 observability](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/14/README.md) | A first eval with a bar, and a first trace with redaction, of an agent in Python |
| [Langfuse 101](https://github.com/IcodeNet/langfuse-101): self-hosting (00b), tracing (01 to 05), scores (12, 14), CI gating with experiments (13), production patterns (15), the feedback loop (16), dashboards (19) | Langfuse as a product: linked wherever Langfuse appears, never taught again |

## How it runs: £0, offline by default

- **Every test plays the system and the judge.** The system's outputs are recorded files beside `main.py`. A judge called through the Anthropic or OpenAI SDK is played through `httpx2.MockTransport`, as course 2 teaches, with a fake key and `max_retries=0`.
- **Traces in tests stay in memory.** OpenTelemetry's `InMemorySpanExporter` collects every span for the test to read. No test sends a span anywhere.
- **Langfuse is optional and self-hosted.** Step 4.5 shows the OTLP exporter pointed at a Langfuse running on the learner's own computer, by [its self-hosting guide](https://langfuse.com/self-hosting) and Langfuse 101's lesson 00b; the step's tests use a fake endpoint. No step needs a Langfuse Cloud account.
- **A real judge is optional.** Free with Ollama (`npm run local-model`, llama3.2). With a paid key only in a step marked `paid-optional`, whose tests still pass without it.
- **CI never calls a provider, Ollama or Langfuse.**
- **No new statistics library.** The intervals and tests that the course uses (Wilson's interval, the exact sign test on paired results, the population stability index) are short, and the learner writes them in plain Python with `math` and `fractions`. Wilson's interval and the sign test are checked against published values; the population stability index (step 6.1) is checked against values worked out from its definition. Module 1 adds no SciPy: step 1.5's tests check Newcombe's published values.

## Lessons

Folder IDs follow the track's rule: Module M owns `M0`–`M9`, recap at `M9`; learners see M.N. Every step has a failing starter (`Not implemented: <name>`), the same `test_main.py` in `problem/` and `solution/`, and planted bugs in `tests/test_planted_bugs.py`. The libraries named are the ones a module adds; versions are pinned when the module is written.

### Module 0 · Start here (written)

| Step | ID | Title | The learner builds | Planted bugs the tests catch |
|---|---|---|---|---|
| 0.1 | `01` | Start here: the goal, the terms and the path | The three opening paragraphs, the main terms and the track; `passes_needed`, a bar counted in whole cases with `Fraction`, and `criterion_problems`, which says what stops each of the customer's criteria from becoming an eval | The bar multiplied as a float and rounded up; the allowed failures rounded down as a float; a metric of only spaces; a golden set with no version; a bar of 0; a bar of 1 reported as allowing no failures; the size check run against a missing bar |
| 0.2 | `02` | A score that is not evidence yet | The problem in one exercise: a report of 92% checked against its files. `leaked_cases` (golden cases that are prompt examples), `lenient_passes` (the judge passed what a planner failed), `unseen_slices` (live tags with no golden case); a given `audit` adds a score measured on another commit | Texts compared without normalising; an unlabelled verdict counted as lenient; a harsh fail counted as lenient; a slice exactly at the minimum dropped; covered slices reported; slices sorted by name only; no requests divides by zero |
| 0.3 | `09` | Recap: what we learned | | |

### Module 1 · Success criteria as golden sets (written)

Step 0.1 makes a criterion checkable; step 0.2 shows a golden set that leaks into the prompt and misses live slices. This module builds the golden set a criterion is measured on, and makes it trustworthy.

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 1.1 | `10` | From the customer's words to metrics | `normalise_postcode` (one way of writing a UK-shaped postcode, None for a partial one), `metric_results` (postcode, window and outcome per case, leaving out what does not apply) and `criterion_scores` (each criterion on the cases that list it, a missing output measured as a failure) | pydantic | Postcodes compared without normalising; a partial postcode matched; windows compared as text; a hand-over counted against the postcode; a missing output skipped |
| 1.2 | `12` | A case schema with slices | `booking_problems` (a check across fields, run by a Pydantic model validator), `load_cases` (JSON Lines, one error per problem with its line and location, duplicates refused) and `coverage_gaps` (every criterion's required slices) | pydantic | A booking with no postcode loads; a window ending at its start loads; blank lines shift the numbering; a duplicate replaces the first; a case for another criterion counts as coverage |
| 1.3 | `14` | Cases from production, safely | `redact` (consistent placeholders for emails, UK phone numbers, mobile or landline, in the forms people write, with dates kept, and contact names in full and in parts, split on spaces and hyphens, each matched in a normal form), `duplicate_key` and `candidates` (redacted, copies left out, source kept) | (none: `re`) | `+44` and `07` numbers given two placeholders; a name matched inside another word; names matched shortest first; placeholders numbered across kinds; copies kept; copies looked for before redaction, so one number written two ways is two requests; only full names replaced; a name split on spaces only; a two-letter part kept; a part given a placeholder of its own; a match that is not a number replaced anyway; landlines not caught; a run of separators not allowed; a date taken for a phone number; the 0044 prefix not read; a count after the number taken as part of it |
| 1.4 | `16` | A versioned set, checked against every prompt | `set_hash` (SHA-256 of canonical JSON sorted by id), `leaks` (every case against every prompt version) and `compare` (refuses scores on different versions, or on one version with two contents) | (none: `hashlib`) | A hash that changes with the order of the cases or keys; text outside ASCII escaped; a leak checked against one prompt version only; an edited set compared under its old name |
| 1.5 | `18` | How many cases: an interval, not a point | `wilson` (checked against Newcombe's 1998 worked examples), `verdict` (met, not met, not shown) and `cases_needed` | (none: `math`) | The normal interval used; the ends left to rounding on perfect and empty runs; "met" on the point score; a bar of 1 reported as met |
| 1.6 | `19` | Recap: what we learned | | | |

### Module 2 · LLM judges you have checked (written)

Module 1's checks mark what code can mark. The booking reader's hand-over note to a planner ("why could you not book this?") needs a judge, and step 0.2 shows a judge that passes what planners fail.

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 2.1 | `20` | A judge in Python, on recorded replies | `read_verdict` (stop reason first, strict `Verdict`, the rubric version and the answering model recorded), `judge` (error statuses and unreachable services as "no verdict") and `tally` (no verdict counted on its own). The rubric itself is AI Agents and Evals 4.1's, linked | anthropic 2.25.0, httpx2 2.18.2 (course 2's pins) | Stop reason not read; only the first text block read; the requested model recorded instead of the answering one; only rate limits caught; a refused connection not caught; "no verdict" counted as a pass |
| 2.2 | `22` | Checking the judge against the customer's experts | `slice_counts` (agreement, lenient and harsh on rows both marked), `lenient_rate` (out of the planners' failed notes, with Wilson's interval) and `decide` (a decision in words per slice, by a rule agreed in advance). Kappa is AI Agents and Evals 4.2's, linked | pydantic | Unlabelled rows counted; no verdicts counted; the lenient rate out of all notes; the point rate used instead of the upper end; too few failed notes accepted |
| 2.3 | `24` | The judge's own regression set | `model_alert` (a reply from a model other than the pinned snapshot), `lenient_by_slice` (on the frozen sample, matched by id) and `regressions` (accepted before, not now) | pydantic | Rows matched by position; no verdicts counted as fails; a slice missing from the new run ignored; a slice the old judge was never accepted on reported; runs with no reply raise the alert |
| 2.4 | `26` | What a judge costs, and how to spend less | `cache_key` (SHA-256 of rubric version, model, request and note), `cheap_check` (fail on sight) and `judge_all` (check, cache, budget before the call, then the judge) | pydantic | The rubric version left out of the key; the case id in the key; the budget checked without the call's estimate; the budget checked after the call; the estimate added to spending instead of the real cost; a budget refusal cached |
| 2.5 | `29` | Recap: what we learned | | | |

### Module 3 · Regression gates in CI (written)

Modules 1 and 2 give a trusted golden set and a trusted judge. Step 0.2's first finding is still open: the score describes another commit. This module runs the eval on every change and blocks the ones that make the system worse. Its four steps keep the plan's five topics; who may move the bar is part of step 3.4.

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 3.1 | `30` | The eval as a pytest suite | `case_params` (one `pytest.param` per case, its id and a `slice` mark), `failures` (problems in words) and a `Recorder` plugin: `pytest_runtest_makereport` as a wrapper (passed, failed, error, skipped, xfailed and xpassed by case id, from pytest's own report; a teardown error is an error) and `pytest_sessionfinish` (the results file with pytest's exit status, however a started session ends; `run_suite` deletes an old file first). Step 1.1's eight cases, as `bookings-ci-sample@v1` | pytest | A missing output left out; only the first tag on the mark; an outcome mismatch reported with its field problems; an error recorded as a failure; `pytest.fail` recorded as an error; an expected failure recorded as a skip; an unexpected pass recorded as a pass; a teardown error ignored; a shared param id overwritten; a param id that looks like a node id overwriting that test; a numbered key used without checking it is free; an old results file kept when the session never starts; the exit status not written; results written only when every case passes |
| 3.2 | `32` | Against the baseline: a paired comparison | `sign_test` (exact, two-sided, on the changed cases: McNemar's exact test) and `gate` (block on missing results, on any "never" case, BR-003 or BR-005, that is not passing in the candidate or is missing from it, or when worse beyond chance; inconclusive when it cannot tell; pass otherwise). The comparison itself is AI Agents and Evals 3.3's, given | (none: `math`) | Missing results ignored; the test run on all cases; one-sided p; a "never" case blocking only when it regressed; a "never" case missing from both runs passing; inconclusive reported as a pass |
| 3.3 | `34` | Flaky cases | `flaky_cases` (mixed outcomes over repeated recorded runs), `quarantine_problems` (owner, reason, an end date at most 30 days away, never a "never" case) and `apply_quarantine`, applied to both runs; a case listed twice stays in | pydantic | An always-failing case called flaky; an expired entry accepted; an entry ending today refused; a "never" case quarantined; a broken entry removing its case; a case listed twice using one of its entries |
| 3.4 | `36` | The gate in GitHub Actions, and who may move the bar | `approving_teams` (approving logins to owner teams), `baseline_source` (a push run on the base branch at the base commit, never the head), `override_problems` (a gate-policy owner's acceptance of one inconclusive result), `gate_exit` (step summary; exit 0 only for a pass or an accepted inconclusive result) and `bar_change_problems` (owners from `CODEOWNERS` for `/gate/`, `/golden/`, `/.github/`, `/evals/`, `/recorded/` and `/CODEOWNERS`; never beside other code, overrides apart). The workflow runs on pull requests into main, deletes old results before the run, and runs the bar check from the base commit. `bar_check` (given) joins `approving_teams` and `bar_change_problems` on plain files the workflow writes. The workflow, pinned by commit, and `CODEOWNERS` are given files | (none) | The baseline taken from the pull request's own branch; a push compared with the pushed commit; the job green when the report is missing; inconclusive passing without an override; an unknown result passing; an override for another pull request, or with no reason, accepted; an override letting a block through; the summary replaced; the workflows unprotected; `CODEOWNERS` unprotected; a team counted with no approver in it; logins matched by case; an override refused beside the code it accepts; an override needing no owner; a bar lowered beside the code it lets through; the bar check passing logins as teams |
| 3.5 | `39` | Recap: what we learned | | | |

Langfuse 101 lesson 13 shows the same kind of gate with Langfuse experiments and is linked from step 3.4; this module's gate needs no service.

### Module 4 · Tracing in production with OpenTelemetry (written)

The gate covers known cases before release. In production a planner reports "it booked my legal delivery for Monday", and nobody can see what happened. This module records every request as a trace. Its tracing is what step 8.6 adds to the capstone, the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 4.1 | `40` | Spans from Python, tested in memory | `tracer_provider` (the resource's `service.name`, a `SimpleSpanProcessor` so each span reaches the exporter as it ends) and `handle` (spans for the request, the model call and the booking; an event when the legal-documents rule fires; a caught `ReaderError` recorded and marked `ERROR` on the model call's span, and the request handed over with its reason). The five recorded requests include the incident, REQ-1042, which the rule's words miss | opentelemetry-api, opentelemetry-sdk | A span never ended; an exception recorded without setting the span's status; a batch processor, so the test finds nothing; the request's own span marked as an error; the model asked before the legal rule; the service not named |
| 4.2 | `42` | Names everyone reads the same way | `request_attributes`, `response_attributes` (input tokens with cached ones counted, and the cache counts on their own), `traced_call` (a `CLIENT` span named `chat <model asked for>`, request attributes from the start, `error.type` on a failure) and `naming_problems` (replaced and removed names, read from the package's own deprecation notes, unknown and home-made names, and missing required ones), on recorded Anthropic replies. Message content is opt-in and stays off. In the pinned release every GenAI name is in the `_incubating` module and marked as moved to the [GenAI conventions repository](https://github.com/open-telemetry/semantic-conventions-genai) | opentelemetry-semantic-conventions | Tokens recorded under a home-made name; the requested model reported as the one that answered; the request attributes set only after the call; no `error.type`; the span not a client call; old names accepted; a missing required name not reported; cached input tokens left out; a removed name reported as replaced |
| 4.3 | `44` | One trace across a service and a worker | `incoming_context` (the caller's `traceparent`), `enqueue` (the current context written into the message) and `work` (a `CONSUMER` span per message, continuing that message's trace), through a FastAPI service called with `TestClient` | opentelemetry-api, fastapi, httpx | The worker starts a new trace; the context read from the wrong message; the caller's context ignored; the worker's span of the wrong kind |
| 4.4 | `46` | What never leaves the customer | `redact_value` (UK phone numbers in the forms people write, with dates kept, and email addresses, emails first, with patterns that stay linear on long text), `redact_attributes` (personal attributes and free text replaced whole by labels: the request, notes, an error's message and stack trace, and the GenAI prompt, reply, tool-call and retrieval names) and `RedactingProcessor.on_end` (a redacted copy of every span: its name, attributes, events, links and status, with the same ids, times and kind, passed on instead of the span). Span and event names are fixed strings chosen in code, listed and checked by a test, because the patterns cannot find a name. The postcode is kept for the planners, a decision for Module 7's eval spec. LangChain lesson 14 redacts in its callback; here the rule holds for any code | opentelemetry-sdk | A redacted attribute still present in an event; redaction after export; the status description not redacted; phone numbers matched before email addresses; landlines not caught; a run of separators not allowed; a date taken for a phone number; the 0044 prefix not read; a count after the number taken as part of it; the rest of a match after the number dropped; a name redacted by pattern only; the copy's trace ids lost; the span's name, link attributes, an error's message or a model call's prompt not redacted; the copy's links or kind lost; an email pattern that tries every position; a tool call's arguments redacted by pattern only |
| 4.5 | `48` | Sampling, and export to Langfuse | `keep` (every error and hand-over, and the rest by the low 64 bits of the trace id), `TailSampler.decide` and `TailSampler.on_end` (the spans under each local root held until it ends, then kept or dropped together, under a lock; a later part of a kept trace kept; a late span a group of its own, so a late error or hand-over is kept after a drop; a 60-second limit for every waiting group, its own spans included; kept traces and open spans bounded; every waiting group decided on flush and shutdown), `tracer_provider` (`ALWAYS_ON`, because head sampling cannot know the outcome, as the [OpenTelemetry sampling docs](https://opentelemetry.io/docs/concepts/sampling/) describe) and `langfuse_exporter` (the OTLP HTTP exporter, with its endpoint and key read from the environment), with step 4.4's redaction given and placed between the sampler and the exporter, tested through a fake `requests` session | opentelemetry-exporter-otlp-proto-http | A head sampler promised to keep error traces; a trace exported before its last span ends; the exporter's keys in code; hand-overs dropped at the rate; a span after a dropped trace's root exported; the high bits of the trace id used; spans held by trace id, not by local root; open spans left in a decided group; a later part of a kept trace decided by rate; kept traces or open spans never forgotten, or the newest forgotten first; spans held for ever; a group's own spans resetting its time limit; held spans dropped at shutdown; the redacting processor left out |
| 4.6 | `49` | Recap: what we learned | | | |

The course sends traces to Langfuse over OTLP only. Step 4.5 links [Langfuse 101](https://github.com/IcodeNet/langfuse-101) for anyone who wants the Langfuse SDK. The OTLP HTTP exporter sends protobuf with the `requests` library and accepts a `session`, which the tests replace with a fake that keeps each request. Langfuse's endpoint and headers are from [its OpenTelemetry guide](https://langfuse.com/integrations/native/opentelemetry): `/api/public/otel/v1/traces` on a local Langfuse at port 3000 (version 3.22.0 or later), with `Authorization=Bearer <secret key>`, the project id and the ingestion version as headers, over HTTP and not gRPC.

### Module 5 · Scoring live traffic (written)

Module 4 records what happened; nobody yet says whether it was good. This module measures quality on real requests. Its live scores, judged sample and review queue are what step 8.6 adds to the capstone, the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 5.1 | `50` | Checks on every request | `check_postcode` (the booked postcode, normalised, written in the request), `check_window` (a window that starts no earlier than the request arrived and ends after it starts), `check_hand_over` (no booking of a legal-looking request, with a wider word list than step 4.1's rule, or of one with no full postcode; a hand-over always passes), `score_request` (one `Score` per check that applies; a check that raises, or returns anything but a pair of a bool and a str, becomes a score that did not run, described in words with no customer data), `trace_id_hex` (32 lower-case hex digits with leading zeros; no trace refused) and `handle_and_score` (the booking returned unchanged, the failed checks on the request span before it ends, tracing turned off, any other error after the reader and a failing score store logged and survived) | pydantic, opentelemetry-api, opentelemetry-sdk | The trace id in decimal, or without its leading zeros; a span with no trace accepted; a check that raises drops the booking; an exception's message in the comment; postcodes compared without normalising; the window checked by its end; the reader's narrow legal rule used; a booking with no postcode in the request passed; a hand-over failed; the failed checks not on the span, or set after it ends; a check that did not run listed as failed; a failing store drops the booking; tracing turned off drops the booking; a result that is not a tuple, a one-item result, a value that is not a bool, or a comment that is not text accepted; the booked postcode in the comment; a postcode written with several spaces not found; only a span with no trace caught after the reader |
| 5.2 | `52` | A judge on a sample, within a budget | `allocate` (a minimum per slice, the rest by room with the largest remainder, ties by name, a budget too small for the minimums refused, negative calls refused as such), `choose` (the smallest lowest 64 bits of the trace id per slice, by position, so requests that share a trace id never go over the allocation, in the day's order) and `estimate` (each slice's rate weighted by its traffic; no verdict and unjudged slices kept apart), within a `Decimal` daily budget from step 2.4 | (none: `fractions`, `decimal`) | The calls shared in proportion only, so WhatsApp gets a handful; the calls left over given to the biggest slice; calls left unspent; a budget too small accepted; ties by the larger count; the high bits used; every request that shares a chosen trace id chosen; the sample pooled, unweighted; no verdict counted as a fail; an unjudged slice weighted as 0%; negative calls reported as a missing minimum |
| 5.3 | `54` | A review queue | `reasons` (a failed check, a judge fail, a disagreement between them on a booking, a random 2% share of all requests by trace id), `reviewer_view` (email addresses by step 4.4's pattern, UK phone numbers, mobile or landline, in the forms people write, with dates kept readable, and the contact's full name and each part of it, split on spaces and hyphens, as whole words, in any case), `review_queue` (an owner per slice with no default, every missing owner named at once, the shortest service level in clock hours as the due time, in UTC, a `now` with no time zone refused, sorted) and `overdue` (by owner, strictly past due, in UTC) | pydantic | Only low scores reviewed, so the judge's lenient passes are never seen; no disagreement reason; a check that did not run counted as agreeing; the high bits used; a slice with no owner given a default; the longest service level used; the text not redacted; the contact's name kept, matched inside another word, or matched in one case only; only the full name replaced; the full name matched with one space only; a name split on spaces only; a two-letter part kept; landlines not caught; the 0044 prefix not read; a run of separators not allowed; a count after the number taken as part of it; the scan resumed after the whole match, so a number right after a trimmed one is kept; a date taken for a phone number; a judge fail on a hand-over called a disagreement; the queue stopped at the first slice with no owner; the deadline counted on the local clock; a `now` with no time zone accepted by `review_queue` or `overdue`; a review due now reported overdue; the queue left unsorted |
| 5.4 | `56` | From a reviewed failure to a golden case | `to_case` (a wrong, labelled review with a criterion, redacted by step 1.3's `redact` with every part of a name and UK phone numbers in the forms step 5.3 catches, each in one normal form, its tags and criteria tuples, its source the trace), `next_version` (v3 left as it is, v4 with the new cases; reused ids and repeated texts refused) and `ship_problems` (no new ids refused; the same run as both sides, an id not in v4 (once) or not from a trace reported; the baseline and the fix both measured on v4, by tag and hash; the new case failing on the baseline and passing with the fix) | pydantic | The new case added to the set the current baseline was measured on; a right review made a case; the reader's booking used as the label; the text not redacted; no source; a repeated text accepted; a run checked by its tag only; the baseline's own result not checked; a missing result passed; a case's tags and criteria as lists, which can change in place; only the full name redacted; a name split on spaces only; a two-letter part kept; landlines not caught; the 0044 prefix not read; a run of separators not allowed; a date taken for a phone number; every form of one number given its own placeholder; the scan resumed after the whole match; an id not in the set reported again for each run; no new case to check read as ready; an old case checked as if it were new; an id not in the set accepted; the same run as baseline and candidate accepted |
| 5.5 | `59` | Recap: what we learned | | | |

Langfuse 101 lessons 12, 14 and 16 show scores, evaluators and the feedback loop inside Langfuse; this module builds the same loop as tested code, and links them, with [Langfuse's custom scores](https://langfuse.com/docs/evaluation/evaluation-methods/custom-scores) and [annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues).

### Module 6 · Drift and cost alerts (written)

Module 5 produces live scores every day. This module says when they, the inputs or the bill have moved enough to tell someone. Its drift and burn-rate alerts are what step 8.7 adds to the capstone, the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 6.1 | `60` | Input drift: the mix of requests | `psi` (the population stability index over every slice of either mix, each share below a floor of 1 in 10,000 raised to it on both sides), `level` (below 0.10 little shift, above 0.25 significant shift, as [Yurdakul (2018)](https://scholarworks.wmich.edu/dissertations/3208/) records the rules of thumb) and `drift` (this week against the golden set and against last month: rows, the index and its level, and every new or gone slice named, with no index below 1,000 requests); step 0.2's WhatsApp slice, measured, and a new phone channel | (none: `math`) | An empty slice divides by zero; only the reference's shares floored; a slice new this week left out of the index, or not reported; a slice listed with 0 in the reference not called new; a quiet week measured anyway; a week of exactly the minimum not measured; a quiet week's new slices dropped; a week with no requests raising an error; an index of exactly 0.10 called little shift; the rows showing floored shares |
| 6.2 | `62` | Score drift | `window_totals` (one slice's passes over the seven days that end on a day, both ends included), `slice_status` ("worse" only when the high end of Wilson's interval is below the slice's own baseline, "too few" below 100 scored requests, "no baseline" for a slice without one) and `score_drift` (every slice, never pooled, a new slice reported with no baseline), on 28 recorded days in which WhatsApp falls from 25 January | (none: `math`) | An alert on five requests; a window of exactly the minimum refused; slices pooled; worse on the point rate; worse when the interval only reaches below the baseline; an interval ending at the baseline called worse; a window one day too long; rows after the end counted; a slice with no baseline left out, or judged on a default |
| 6.3 | `64` | Cost and latency from spans | `token_counts` (fresh input as `gen_ai.usage.input_tokens` minus both cache counts; cache writes under the pinned name or the GenAI repository's newer `gen_ai.usage.cache_write.input_tokens`), `call_cost` (course 2's price file, by `gen_ai.response.model`, exact `Decimal`, an unknown model refused), `percentile` (nearest rank) and `summarise` (per customer and UTC day: requests from `SERVER` spans, cost from `chat` spans in the same trace, the 95th percentile of latency beside the mean; a model call whose trace has no request span raised as `UnmatchedCalls`, naming the traces), on recorded spans in an in-memory exporter | opentelemetry-sdk, opentelemetry-semantic-conventions | The mean reported as the 95th percentile; cached tokens at the full price; cache writes at the input price; cached tokens counted twice; the newer cache-write name not read; a call priced by the model asked for; an unknown model priced at zero; the percentile's rank rounded down; the values not sorted; every span with the customer counted as a request; the start divided as a float, so a request just before midnight moves to the next day; every span with tokens counted as a model call; a call with no request in its trace dropped; the unmatched trace ids not sorted |
| 6.4 | `66` | Burn-rate alerts | `threshold` (the burn rate at which a rule's share of the budget, 2%, 5% or 10%, is used within its long window: burn-rate thresholds of 14.4, 6 and 1), `totals` (five-minute buckets that start within the window), `quality_burn` (the failed share over the 2% allowed), `cost_burn` (a window's cost over its share of the 30-day budget) and `alerts` (the Google SRE workbook's three rules, each firing only when its long window and its short window, a twelfth as long, are both above the threshold) | (none) | One window only, so a short spike pages someone at night; the long window only, so the page goes on after the outage ends; either window enough; the burn rate divided by the target; the cost compared with the whole month's budget; one threshold for every rule; a bucket that starts at now counted; no requests dividing by zero; the short window not used for cost; the burn rate in floating point, so a rate exactly at the threshold fires |
| 6.5 | `68` | Alert rules as tested code | `rule_problems` (no owner, no https runbook, no minimum, no quiet period, a name used twice: every problem of every rule at once), `fires` (the rule's signal, at least its minimum count, strictly past its threshold) and `evaluate` (no rule run until all pass; at most one message per quiet period, counted from the rule's last message, reminders included, and within one hour the rules' order whatever the order of the observations; each message with its runbook and an example redacted by step 5.3's `redact_value`, the course's one UK phone pattern), on the team's `rules.json` and 48 recorded hours; the fast-burn rule reads step 6.4's two-window result, the smaller of the one-hour and five-minute burn rates, and the WhatsApp rule is a fast 24-hour point rate that accepts more noise than step 6.2's weekly check; an observation time with no time zone refused | pydantic | An alert that fires every hour for one incident; the quiet period restarting at every hour that fires; an alert with no owner accepted, or with an owner of only spaces; a rule with no runbook accepted; a rule firing below its minimum count; a value at the threshold firing; the example sent without redaction; rules with problems still run; the hours read in the order given; one hour's observations read in their own order, not the rules'; only the first problem named; the given redaction keeping landlines or not reading the 0044 prefix; the two-window burn signal reading the long window only; an observation with no time zone accepted |
| 6.6 | `69` | Recap: what we learned | | | |

Langfuse 101 lesson 15 shows cost monitoring and alerting in Langfuse; AI Agents and Evals 5.2 aggregates cost and latency. Both are linked. Burn-rate alerting follows the [Google SRE workbook's chapter on alerting on SLOs](https://sre.google/workbook/alerting-on-slos/). Step 6.2 compares the high end of each slice's interval with its baseline, so a slice is worse only when even the best rate its window allows is below normal; the low end is reported beside it. Step 6.1's index is checked in its tests against values worked out from its definition; no published worked example is used.

### Module 7 · Evals as the contract with the customer (written)

Modules 1 to 6 measure and watch. This module writes down, with the customer, what is promised, and how both sides know it is kept. Its eval spec, acceptance report and limits are what steps 8.1 and 8.9 apply to the capstone, the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

| Step | ID | Title | The learner builds | Libraries | Planted bugs the tests catch |
|---|---|---|---|---|---|
| 7.1 | `70` | The eval spec | `schema_problems` (every error against the JSON Schema that `model_json_schema` writes from `EvalSpec`, with its location; the schema file checked against the model), `spec_problems` (each criterion's set version written as `name@vN`, in the registry, with the cases it holds for that criterion; a bar above 0 and at most 1; an owner at the customer and one at the supplier, never the same person; an id used once; the signatories, a reason for every data decision, and who settles a dispute within how many working days), `spec_hash` (SHA-256 of canonical JSON, as step 1.4) and `sow_problems` (the statement of work names the spec by id, version and hash; another spec's reference ignored). The spec holds the criteria, the judge's snapshot, rubric and accepted slices, what happens to a booking that fails a live check, the attributes kept or redacted in traces (the postcode kept, step 4.4), and the disputes rule | pydantic | A criterion that points at a set version that does not exist; the cases not compared with the set's; an owner of only spaces; one person owning both sides; an id used twice; a set with no version; only the first schema error named; text outside ASCII escaped in the hash; the statement of work's hash never checked; a hash with a digit too many read by its first 64; a hash of the wrong length or case given the message for a missing reference; a number written as text passing the schema check; another spec's reference checked against this one |
| 7.2 | `72` | The acceptance run and its report | `run_problems` (the spec version, the agreed commit, every agreed set with the registry's hash, no set that was not agreed, one result per case and criterion, the spec's number of cases per criterion), `criterion_result` (step 1.5's interval: met only when the whole interval is at or above the bar, not met when it is all below, otherwise not shown, in words that say which way; a bar of 1 met by every case passing), `failures_by_slice` and `acceptance_report` (spec version, commit and set; who labelled the cases; a row and a sentence per criterion; every failure by slice; "not accepted" with each criterion that is not met; a sign-off per customer owner; no report on a run with problems). On 614 recorded results, C2 is not shown at 188 of 190 and C6 is not met | pydantic | "Met" on a point score whose interval reaches below the bar, without saying so; a rate below the bar called not met when the interval reaches above it; a bar of 1 judged by the interval; another commit, an edited set, a set not agreed, or a criterion's set the agreement does not name accepted; a case with two results counted twice; slices in the run's order; a bar printed with one decimal place, so 99.999% reads 100.0%; a report on a run with problems; engineers' labels counted as the planners' |
| 7.3 | `74` | Change control | `change_problems` (a reason; a criterion of the spec for a bar or a set; a bar in range; a set version in the registry with its cases; a model; a judge's model or rubric and its accepted slices, never inherited; the approval of both people who answer for the change: the criterion's owners, or the signatories for the model and the judge), `apply_change` (a new version, the change made, a decision with a summary, the approvers and the day in the spec's history) and `spec_notice` (the report's first line: the version in force, or the version measured, the one in force since when and the changes after it). Four recorded requests: a lower bar approved by the supplier alone is refused; a new set, model and judge make versions 2, 3 and 4 | pydantic | A report measured on an old spec version without saying so; a change approved by one side only; a new judge inheriting the old judge's slices; a set not in the registry; a reason of only spaces; a model of only spaces; a judge model or rubric of only spaces; an empty history kept in version 1's content, so it loses its signed hash; the decision leaving out the reason; the version not raised; the history keeping only the latest decision; the change that made the measured version named as a later one |
| 7.4 | `76` | Quality after go-live | `level_problems` (live traffic only, a target above 0 and below 1, a minimum, an owner, an id used once), `week_status` (Monday to Sunday, live rows only, not measured below the minimum, met at or above the target, no interval because every request is scored), `actions` (a review after a first missed week, the slice handed to planners after a second in a row until a week is met, a week not measured neither ending nor adding to a run, and kept on the fallback while one is in force) and `weekly_report`, on four recorded weeks in which WhatsApp falls from 25 January while its golden cases pass | pydantic | A service level measured on the golden set instead of live traffic; a level on the golden set accepted; a week one day too long; a week with too few requests measured; a week of exactly the minimum not measured; a rate at the target missed; a target of 1 accepted; a week not starting on a Monday accepted; every miss falling back at once; a week not measured ending a run; a week not measured during a fallback reporting no action; a met week not ending the fallback |
| 7.5 | `78` | What evals cannot promise | `thin_limits` (a criterion whose cases cannot show its bar, every slice too small to show it alone, by step 1.5's `cases_needed`, and every bar of 1), `judge_limits` (slices of the judged criterion where the judge is not accepted), `unseen_limits` (live slices with no golden case) and `customer_report` (every limit in the spec, then the gate's own limit, step 3.2's "not shown to be worse"; no report from a spec with no limits) | pydantic | A limit left out of the customer's report; the gate's limit left out; a report from a spec with no limits; a slice of exactly the cases needed called thin; only the whole set checked; a bar of 1 with no limit; a whole set too small not named; a bar no number of cases can show given no limit; a slice where the judge is not accepted not named, or one with no judged cases named; a slice listed with 0 cases counted as covered; a slice never seen not named; an empty list of limits kept in the spec's content, so its hash is not version 1's; a bar printed with one decimal place |
| 7.6 | `79` | Recap: what we learned | | | |

Service levels follow the [Google SRE book's chapter on service level objectives](https://sre.google/sre-book/service-level-objectives/): an agreement is an objective with consequences, and the consequences here are a review and a fallback to planners rather than money. The JSON Schema of step 7.1 is written by Pydantic, whose [JSON Schema guide](https://pydantic.dev/docs/validation/latest/concepts/json_schema/) says its schemas follow JSON Schema Draft 2020-12 and OpenAPI 3.1.0.

### Module 8 · Capstone (advanced): the acme-logistics AI quality gate

The first version of **[Logistics 5, the AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate)**, from iCode's logistics portfolio: a continuous evaluation harness that runs logistics stress cases through the systems on every change, with strict regression thresholds on schema compliance, extraction accuracy and tool-call success, and a build that fails when accuracy drops below the baseline. It is applied first to this course's booking reader, then, through the same interface, to the capstones of courses 2 to 4: the acme-hotels guest message assistant (course 2), the depot and fleet coordinator (course 3, Logistics 2) and council paper search (course 4).

| Step | ID | Title | Goal | Planted bugs |
|---|---|---|---|---|
| 8.1 | `80` | The brief and the eval spec | The customer's brief, its criteria and owners, and the eval spec (Module 7) | A criterion with no owner accepted |
| 8.2 | `81` | Stress cases | At least 50 logistics cases, as the portfolio asks: ambiguous or conflicting time windows, malformed or partial postcodes, legal-document and hazardous deliveries, and recorded partner rate-limit errors, versioned and checked for leakage (Module 1) | A partial postcode case expected to book instead of hand over |
| 8.3 | `82` | One gate, several systems | An interface for a system under test, with the booking reader's adapter read from recorded outputs; schema compliance, extraction accuracy and tool-call success as metrics | A system's own schema errors counted as wrong answers instead of schema failures |
| 8.4 | `83` | The judge for hand-over notes | The judge, checked against planners per slice, with its regression set (Module 2) | The judge used on a slice where it was not accepted |
| 8.5 | `84` | The gate in CI | The suite, the paired comparison, quarantine and the GitHub Actions job (Module 3) | A regression on a "never" criterion passes as inconclusive |
| 8.6 | `85` | Traces and live scores | The booking reader traced, redacted and sampled, with live checks and a judged sample (Modules 4 and 5) | A trace with a customer's phone number exported |
| 8.7 | `86` | Drift, cost and the dashboard data | Drift and burn-rate alerts (Module 6), and the JSON that a dashboard reads | An alert on a slice below its minimum count |
| 8.8 | `87` | The other capstones | The same gate on recorded regression sets from the capstones of courses 2, 3 and 4 (the acme-hotels guest message assistant, the depot and fleet coordinator, council paper search), one adapter each, through the interface of step 8.3 | An adapter that reads another system's cases with the booking reader's metrics |
| 8.9 | `88` | Acceptance and handover | The acceptance report for the customer (Module 7) and a handover note, as in course 1's step 6.8 | A handover note out of step with the eval spec |
| 8.10 | `89` | Recap: what we learned | | |

### Draft: the step 8.3 interface (the recorded-output shape the capstone gates)

A draft, written now so that the plan reviews of courses 3 and 4 can check their capstones against it. It is fixed when step 8.3 is written.

Each system under test gives the gate two files per golden set version, as JSON Lines:

```text
cases.jsonl     one golden case per line
outputs.jsonl   one recorded output per line, for one commit of the system
```

A case:

```json
{"id": "BR-014", "system": "booking-reader", "set": "bookings-golden@v1",
 "input": {"text": "Court bundle to DE1 9XX by 4pm Friday, signature required."},
 "expected": {"outcome": "hand-over", "fields": {"postcode": "DE1 9XX"}, "tools": []},
 "tags": ["channel:portal", "service:legal-documents"], "criteria": ["C3"], "labelled_by": "planner"}
```

A recorded output:

```json
{"case_id": "BR-014", "system": "booking-reader", "commit": "9b7e4d2", "trace_id": "acme-trace-0014",
 "outcome": "hand-over", "fields": {"postcode": "DE1 9XX"}, "tool_calls": [],
 "schema_valid": true, "error": null, "text": "Legal documents always go to a planner.",
 "usage": {"input_tokens": 412, "output_tokens": 38}, "latency_ms": 1840}
```

- `outcome` is one of the system's own outcomes, or `partial` for an answer that covers only part of the request (for the booking reader: `booked` or `hand-over`; for the depot coordinator: `proposed`, `approved`, `rejected` (the supervisor says no), `escalated`, `no_change` (nothing to do); for the council search: `answered` or `refused`).
- `fields` holds the extracted values the metrics compare; `tool_calls` lists `{"name": ..., "arguments": {...}}` in order, for tool-call success.
- `schema_valid` is false when the system's own output failed its schema; such a case counts as a schema failure, not a wrong answer (step 8.3's planted bug).
- `error` holds an error type such as `rate_limited` when the system could not answer; `text` is the reply or note a judge marks.
- A retrieval system's output may also record `leaked_documents` (ids of documents returned that the asker may not see) and `stale_passages` (ids of passages older than the index's freshness limit), both lists, empty when none.
- Ids are synthetic; no field holds a real person's data.

Each system also gives an adapter, a Python class with `name`, `outcomes` and `metrics(case, output) -> dict[str, bool | float]` (a pass or fail, or a number such as recall@k, the share of the right passages found in the top k results, or MRR, mean reciprocal rank: how near the top the first right passage comes, for a retrieval system); a float metric meets a bar when `value >= bar`. An adapter that uses `partial` lists it in its `outcomes`. So the gate never reads one system's cases with another's metrics (step 8.8's planted bug).

## What's new here

Every lesson, with the existing lesson it builds on, or "new". Each "builds on" lesson is linked from the step and not taught again.

| Step | Builds on | What is new here |
|---|---|---|
| 0.1 Start here | Course 1 and 2 step 0.1 (shape of the opening) | New: success criteria with four parts, bars counted in whole cases |
| 0.2 A score that is not evidence yet | AI Agents and Evals 3.1 (golden sets), 4.2 (agreement) | New: leakage into the prompt, lenient passes, unseen live slices |
| 1.1 From the customer's words to metrics | AI Agents and Evals 3.1 (checks); LangChain 13 (scorers) | New: metrics derived from a customer's criteria, field-level extraction metrics |
| 1.2 A case schema with slices | AI Agents and Evals 3.1 (tags); LangChain 13 (golden set file) | New: a validated JSON Lines schema, cases required per criterion and slice |
| 1.3 Cases from production, safely | Course 1 2.2 (safe errors); LangChain 14 (redaction) | New |
| 1.4 A versioned set, checked against every prompt | Step 0.2 | New |
| 1.5 How many cases | AI Agents and Evals 3.3 ("small sets are noisy") | New: Wilson's interval and set size for a bar |
| 2.1 A judge in Python, on recorded replies | AI Agents and Evals 4.1 (rubrics, strict parsing: linked, not taught); LangChain 13 (rubric score); course 2 Modules 1 and 2 | New: the SDK judge on recorded replies, "no verdict" handling, the rubric version on each verdict |
| 2.2 Checking the judge against the customer's experts | AI Agents and Evals 4.2 (calibration, kappa) | New: per-slice acceptance, the lenient rate with an interval, a written decision |
| 2.3 The judge's own regression set | AI Agents and Evals 4.2 ("repeat when the rubric or model changes") | New: catching a provider's model update to the judge |
| 2.4 What a judge costs | Course 2 Module 6 (ledger, budgets) | New: verdict caching, cheap checks first |
| 3.1 The eval as a pytest suite | LangChain 13 (a bar in pytest); course 1 3.1 (parametrised tests) | New: pytest hooks that write results, slices as markers |
| 3.2 Against the baseline | AI Agents and Evals 3.3 (compare runs, gate policy) | New: the exact sign test and "inconclusive" |
| 3.3 Flaky cases | AI Agents and Evals 3.3 (flakiness named) | New: repeated runs, quarantine with owner and expiry |
| 3.4 The gate in GitHub Actions, and who may move the bar | Langfuse 101 13 (CI gating with experiments); course 1 6.8 (CI workflow) | New: baseline from the base branch, job summary, no service; `CODEOWNERS` on the bar, and the bar never changed beside the code it judges |
| 4.1 Spans from Python, tested in memory | LangChain 14 (spans via callbacks); AI Agents and Evals 5.1 (trace trees); Langfuse 101 01 to 05 | New: the OpenTelemetry SDK and in-memory tests |
| 4.2 Names everyone reads the same way | Course 2 5.6 (one log line per call) | New: the GenAI semantic conventions |
| 4.3 One trace across a service and a worker | Langfuse 101 03 (context propagation) | New: W3C propagation through FastAPI and a queue |
| 4.4 What never leaves the customer | LangChain 14 (redaction in a callback) | New: redaction at the export boundary for all spans |
| 4.5 Sampling, and export to Langfuse | Langfuse 101 00b (self-hosting) | New: tail sampling by outcome and the OTLP exporter |
| 5.1 Checks on every request | Langfuse 101 12 and 14 (scores) | New: scores keyed by trace id, tested offline |
| 5.2 A judge on a sample | | New: stratified sampling, weighting back, a budget |
| 5.3 A review queue | Langfuse 101 16 (annotation queues) | New: queue rules in code |
| 5.4 From a reviewed failure to a golden case | Langfuse 101 16 (feedback loop); Modules 1 and 3 | New: the loop through set versions and the gate |
| 6.1 Input drift | Step 0.2 | New |
| 6.2 Score drift | | New |
| 6.3 Cost and latency from spans | AI Agents and Evals 5.2; course 2 6.2 (cost ledger) | New: from OpenTelemetry spans |
| 6.4 Burn-rate alerts | Langfuse 101 15 (cost monitoring, alerting) | New: multi-window burn rate |
| 6.5 Alert rules as tested code | | New |
| 7.1 The eval spec | | New |
| 7.2 The acceptance run and its report | AI Agents and Evals 5.3 (an eval report) | New: a report for the customer, with intervals and sign-off |
| 7.3 Change control | Module 3, step 3.4 | New |
| 7.4 Quality after go-live | Module 6 | New: service levels for quality on live traffic |
| 7.5 What evals cannot promise | | New |
| 8.1 The brief and the eval spec | Module 7 | New: applied to the capstone |
| 8.2 Stress cases | Module 1 | New: the logistics stress cases |
| 8.3 One gate, several systems | | New: the system-under-test interface |
| 8.4 The judge for hand-over notes | Module 2 | New: applied to the capstone |
| 8.5 The gate in CI | Module 3 | New: applied to the capstone |
| 8.6 Traces and live scores | Modules 4 and 5 | New: applied to the capstone |
| 8.7 Drift, cost and the dashboard data | Module 6 | New: the dashboard's JSON |
| 8.8 The other capstones | Step 8.3 | New: the gate on the course 2, 3 and 4 capstones |
| 8.9 Acceptance and handover | Module 7; course 1 6.8 | New: applied to the capstone |

## Ends with

The acme-logistics AI quality gate: versioned golden sets of at least 50 logistics stress cases built from the customer's criteria; code checks and a judge accepted per slice against the planners' labels; a pytest suite and a GitHub Actions job that compares every change with the baseline and blocks regressions; the booking reader traced with OpenTelemetry, redacted and sampled, with live checks, a judged sample and a review queue; drift and burn-rate alerts with owners; and an eval spec with an acceptance report the customer signs. The same gate runs on the recorded regression sets of the course 2, 3 and 4 capstones. When HQ builds the Logistics 5 portfolio repository, it starts from the reviewed capstone solution.

## Next

- **[Course 6, Data pipelines for AI](https://github.com/IcodeNet/icode-course-fde-data),** moves customer data into these systems; its capstone, the freight invoice auditor ([Logistics 6](https://github.com/IcodeNet/icode-logistics-invoice-auditor)), is gated with this course's harness.
- **[Course 7, Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship),** deploys the gate's CI job and the tracing next to the system, and adds cost alerts to the cloud bill.
- **[Course 8, The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone),** writes success criteria as evals from the first meeting, with Module 7's eval spec.
- **The Forward Deployed newsletter:** edition 3 (success criteria as evals) can link Modules 1 and 3, and edition 8 (pilot to production, Tue 26 Jan) the production-monitoring modules, 4 to 6 (tracing, live scores, drift and cost alerts), once each is live and reviewed by its "needed by" date. Module 4, tracing, Module 5, live scores, and Module 6, drift and cost alerts, are written, and so is Module 7, the eval spec as the contract with the customer.

## Libraries

Pinned exactly in `pyproject.toml` when the module that uses them is written; each version is checked against PyPI then.

| Module | Adds |
|---|---|
| 0 | pydantic 2.14.4, packaging 26.4, pytest 9.2.0, uv 0.14.0, ruff 0.17.8, mypy 2.5.0 (course 2's pins) |
| 1 | none |
| 2 | anthropic and httpx2, at course 2's pins |
| 3 | none |
| 4 | opentelemetry-api 1.46.2, opentelemetry-sdk 1.46.2, opentelemetry-semantic-conventions 0.67b2, opentelemetry-exporter-otlp-proto-http 1.46.2; fastapi 0.168.5 and httpx 0.29.0, course 2's pins |
| 5 | none |
| 6 | none |
| 7 | none |
| 8 | none expected |

The Langfuse Python SDK is not used: Langfuse receives OpenTelemetry spans over OTLP, so the course stays on one tracing API, and step 4.5 links Langfuse 101 for the SDK.

## To check before the module that needs it is written

- Ollama's compatible endpoint: which structured-output features the free judge can use (step 2.1).

## Departures from plans/fde-track.md

- **Vision cases.** The Logistics 5 portfolio entry lists poorly lit or damaged label photographs. This course has no image model; the capstone's stress cases are text only, and image cases are left to a later portfolio version.
- **Dashboard.** The portfolio entry names a React dashboard. The capstone produces the dashboard's data as JSON and a static report; a React front end is out of scope for a Python course.
- **Test tools.** The portfolio names Vitest, Jest, Cypress and Playwright. The track is Python, so the gate is pytest.
- **The other capstones.** Courses 3 and 4 are not written yet. The capstone reads recorded outputs shaped like their capstones, so it does not depend on their code; the draft interface above is the shape those courses' plan reviews check against.
