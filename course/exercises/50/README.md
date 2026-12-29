# Checks on every request

## Concept

Module 4 records every request as a trace, and keeps the traces of errors and hand-overs. It says what happened, not whether it was good. REQ-1042, the lease papers that the booking reader booked without a planner, has no error and no hand-over: its trace looks like any other booking, and at a rate of 10% the sampler drops it nine times in ten. Nobody hears about it until the planner does.

This module measures quality on real requests, after release. That is a **live score**: a judgement on one real request, kept next to its trace. This step starts with the cheapest kind, **code checks**, which mark every request in microseconds and cost nothing. [Step 1.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/10/README.md) checks a booking against the booking a planner expected. Live traffic has no expected booking, so each check here asks something the request itself can answer.

This module builds the live scores, the judged sample and the review queue that step 8.6 adds to the capstone, the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

## Theory

**Checks without an answer key.** A golden case has an expected answer, so step 1.1 can say "the postcode is wrong". A live request has none. A check on live traffic is **reference-free**: it compares the booking with the request and with the customer's rules, never with a right answer. It can catch a booking that cannot be right, but not every booking that is wrong. The three checks of this step:

| Check | Applies to | Fails when | What it cannot see |
|---|---|---|---|
| `postcode` | A booking | The booked postcode, normalised as in step 1.1, is not written anywhere in the request | A request that names two postcodes, and the wrong one booked |
| `window` | A booking | The window is missing, ends before it starts, or starts before the request arrived (a start at the very moment it arrived passes) | A window on the wrong day that is still in the future |
| `hand-over-rules` | Every request | A booking whose request looks like a legal delivery, or has no full postcode (step 1.1's criteria C3, legal documents always go to a planner, and C6, a partial postcode goes to a planner) | A legal delivery in words that are not on the list |

A score's comment holds no customer data, so the `postcode` check says "the booked postcode is not in the request" and not the postcode itself: a planner who needs it opens the trace. A hand-over always passes `hand-over-rules`: handing a request to a planner is never against these rules. Whether the hand-over note was useful is a question for the judge in step 5.2.

**A wider net than the rule.** The booking reader hands a request over when step 4.1's rule, `LEGAL`, finds court, legal, solicitor or tribunal. REQ-1042 says "lease" and "conveyancer", so the rule misses it. The check uses a longer list, `LEGAL_LOOKING`, agreed with the planners. A check can afford false alarms, because a false alarm costs a planner a minute of review (step 5.3), while a legal delivery booked without a planner costs a missed signing. So the check flags more than the rule hands over. Both lists match whole words (`\b` in the pattern), so "release" and "courtyard" do not count. When the planners confirm that the check was right, the word moves into the reader's rule through a new golden case and the gate, in step 5.4.

**A score names its trace.** Each result is a `Score`: the trace id, the check's name, a value and a comment. The **trace id** is the id that every span of one request shares (step 4.3). It is written as 32 lower-case hexadecimal digits, the form the [W3C Trace Context](https://www.w3.org/TR/trace-context/) header uses; a trace id of all zeros means "no trace", so `Score` refuses it. `format_trace_id` from `opentelemetry.trace` writes it with its leading zeros: a trace id written in decimal, or without its leading zeros, names no trace. The value is `True` for a pass, `False` for a fail, and `None` when the check raised and did not run, which is not a fail. Langfuse's scores have the same parts: [a name, a value, the trace id and a comment](https://langfuse.com/docs/evaluation/evaluation-methods/scores-via-sdk), with a boolean score sent as 1 or 0, and a score can be sent before its trace arrives. [Langfuse 101, lesson 12](https://github.com/IcodeNet/langfuse-101/tree/main/12-evaluations-scores) and [lesson 14](https://github.com/IcodeNet/langfuse-101/tree/main/14-evaluation) send scores with Langfuse's SDK; here they go to a `ScoreStore`, a list in memory, so the tests need no service.

**Never blocking the request.** The booking is the product; the score is a measurement of it. So:

- A check never changes the booking. `handle_and_score` returns exactly what the reader returned, whatever the checks say. Acting on a failed check (holding a booking back, say) is a decision for the customer, written in the eval spec of Module 7, and not a side effect of measuring.
- A check that raises becomes a score that did not run, and the checks after it still run. Its comment names only the error's type, such as `KeyError`, because an exception's message can hold the customer's words.
- A check that returns something malformed, such as `True` alone, `(True,)` or `(False, None)`, also becomes a score that did not run, with the comment "the check returned something other than (passed, comment)". `score_request` tests the result with `isinstance` before it builds a `Score`, because Pydantic would quietly turn `"yes"` or `1` into `True`.
- Tracing that is turned off loses the scores, not the booking. With `OTEL_SDK_DISABLED=true`, or in an app that never sets a tracer provider, OpenTelemetry hands out a tracer that does nothing, and its spans have no trace id, so `trace_id_hex` refuses them. `handle_and_score` catches any error after the reader has answered, logs a warning with the request id and the error's type, and returns the booking. Turning off telemetry must never stop the service. An error in the reader itself is not caught: then there is no booking to return.
- A score store that is down loses the scores, not the booking: `handle_and_score` logs a warning the same way, and returns the booking. In production the scores usually go through a queue to a background worker (step 4.3's shape), so a slow store never slows the request.

**The failed checks on the span.** `handle_and_score` also writes the names of the failed checks to the request's span, as `acme.checks.failed`, before the span ends. A tail sampler reads a span when it ends (step 4.5), so a team can add a third rule to step 4.5's `keep`: keep every trace with a failed check. REQ-1042's trace is then kept every time, not one time in ten. The span holds only the check names, never the comments, which step 4.4's redaction would otherwise have to clean.

## Check questions

```question
id: reference-free
prompt: Why can a live check not say "the postcode is wrong", as step 1.1 does?
options:
  - Because a live request has no expected booking, so a check can only compare the booking with the request and the rules
  - Because postcodes cannot be normalised on live traffic
  - Because live checks run before the model answers
answer: Because a live request has no expected booking, so a check can only compare the booking with the request and the rules
explanation: >-
  A golden case carries the answer a planner wrote down. Live traffic does not, so a live check catches bookings
  that cannot be right, such as a postcode that is not in the request, and misses wrong ones that look possible.
```

```question
id: wider-than-the-rule
prompt: The check's list of legal-looking words is longer than the reader's rule. Why is that the right way round?
options:
  - Because a longer list is faster to match
  - Because a false alarm from the check costs a minute of a planner's review, while a legal delivery the rule misses is booked without a planner
  - Because the rule and the check must never agree
answer: Because a false alarm from the check costs a minute of a planner's review, while a legal delivery the rule misses is booked without a planner
explanation: >-
  The rule acts on the booking, so a false alarm there sends ordinary bookings to planners. The check only flags,
  so it can afford to flag more, and its confirmed finds become golden cases.
```

```question
id: check-that-raises
prompt: A new check raises KeyError on a WhatsApp request. What does handle_and_score do?
options:
  - It hands the request over to a planner
  - It raises, so the service returns an error and the customer tries again
  - It returns the reader's booking unchanged, keeps a score for that check with no value and the comment "the check raised KeyError", and still runs the other checks
answer: It returns the reader's booking unchanged, keeps a score for that check with no value and the comment "the check raised KeyError", and still runs the other checks
explanation: >-
  A broken measurement must never break the thing it measures. The score with no value shows that the check is
  broken, and a count of them is worth an alert of its own, a rule like step 6.5's.
```

```question
id: trace-id-form
prompt: A score is stored with its trace id written as a decimal number instead. Why does Langfuse never show it next to its trace?
options:
  - Because a trace id is 32 lower-case hexadecimal digits, so a decimal number names no trace
  - Because Langfuse only accepts scores sent before the trace
  - Because decimal numbers are redacted
answer: Because a trace id is 32 lower-case hexadecimal digits, so a decimal number names no trace
explanation: >-
  The trace id is the join between the score and the trace. format_trace_id writes it in the form every tool uses,
  with its leading zeros.
```

## Hands-on

`main.py` holds `Request`, `Booking`, `Score` (which refuses a trace id that is not 32 hexadecimal digits, or is all zeros), `ScoreStore`, `LEGAL`, `LEGAL_LOOKING`, `normalise_postcode` and `postcodes_in`, `load_requests`, and `recorded_reader`, which plays the booking reader from `replies.json`. Write six functions, and read `test_main.py` first:

- `check_postcode`, `check_window` and `check_hand_over` each return `(passed, comment)`, or `None` when they do not apply.
- `score_request(request, booking, trace_id, checks)` runs every check and returns its scores, whatever a check does: raises, or returns something malformed.
- `trace_id_hex(span)` writes the span's trace id the way every tool reads it.
- `handle_and_score(request, tracer, reader, store, checks)` handles a request in its span, scores it, and returns the booking unchanged, even when tracing is turned off or the store is down.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/50   # this step's folder: 50 is step 5.1
python main.py
```

It handles the six requests in `requests.jsonl` and prints each one's scores: REQ-1042's lease papers fail `hand-over-rules`, REQ-1045's window starts before the request arrived, and REQ-1046's postcode is misread (CV7 9UJ for CV7 9JU). Each trace id is new on every run, because the SDK makes them at random.

## Recap and next

Every request is now scored by code checks, under its own trace id, and a failed, broken or malformed check, a store that is down or tracing that is turned off never changes or stops a booking. **Next:** step 5.2 adds what code cannot mark, a judge, on a sample of the day's traffic that fits the budget and still covers the small slices.
