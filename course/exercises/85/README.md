# Traces and live scores

## Concept

**The goal of this step:** follow the booking reader into production: trace every request with no customer data leaving the service, score each request as it happens, and choose the ones the judge marks. **What you build:** `tracer_provider`, which puts step 4.4's redaction between the tracer and the exporter; `handle`, which traces and scores one request; and `judge_sample`, which picks the traces for the judge. **Why:** the gate in CI proves a change is not worse on the cases the team chose. Real customers write in ways no case tried, so the gate also needs evidence from real traffic. That evidence is worth nothing if collecting it sends a customer's phone number to a tracing service.

Step 8.5 closed the gate before release. Module 4 traced the booking reader ([step 4.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/40/README.md)), redacted every span at the export boundary ([step 4.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/46/README.md)) and sampled by outcome ([step 4.5](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/48/README.md)). Module 5 scored live requests ([step 5.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/50/README.md)) and judged a sample ([step 5.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/52/README.md)). This step joins them for the capstone. Traces, observations and scores as ideas are in [AI Agents and Evals, step 5.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/50/README.md).

## Theory

**The requests.** `requests.jsonl` holds eight invented live requests. Each has who sent it, the trace id it was given and the reader's recorded reply. Several carry personal details: REQ-2001 says "ring Priya on 07700 900123", and REQ-2004 gives an email address and a Nottingham number. REQ-2002 is a court bundle, and the reader's hand-over note repeats the sender's phone number.

**Redaction at the boundary.** Code that writes spans writes what is useful to the person debugging. Here that is the request's text, the contact and the note. The rule about what leaves the service lives in one place: `RedactingProcessor`, given from step 4.4. It passes the exporter a copy of every span, with:
- the free text and the contact attributes in `PERSONAL` replaced whole, by `[text]`, `[name]`, `[phone]` and `[email]`;
- every other string searched for phone numbers and email addresses.

`tracer_provider` gives the provider exactly one processor: the redacting one, wrapped around a `SimpleSpanProcessor` for the exporter, so each span reaches the exporter as it ends and the test can read it. The mistake this step guards against is a trace exported with a customer's phone number. That happens when the exporter is attached by its own processor, or beside the redacting one: every span then leaves as it was written. The postcode is kept on purpose, because planners need the delivery area, and the spec records that decision (step 7.1). Only text that `normalise_postcode` reads as a postcode is kept: a reader that put a name in the postcode field would otherwise export it under a key the redaction trusts. The test checks what leaves with a wider net of its own. It looks for any run of three or more digits followed by another, and any address at `.example`, in every span's name, attributes, events and status. It does not trust the code that wrote the span.

**Scored where it happens.** `handle` opens the span "booking request" with the request's attributes, sets the outcome, and for a booking the postcode. For a hand-over it adds the event "handed over" with the note. It runs step 5.1's checks (given): the booked postcode is written in the request, and a request that looks legal or hazardous is never booked. Each check that applies is a `Score` under the span's trace id, written as 32 lower-case hex digits, as step 5.1 writes it, so a score and its trace can always be found together. The failed checks also go on the span as `acme.checks.failed`, even when none failed, so a query can tell "no failure" from "not checked". The reply is returned unchanged: the checks watch the reader, they never change what it did. On the recorded requests, REQ-2004 books two cylinders of propane, and REQ-2006 books DE1 6XZ when the customer wrote DE21 6XZ.

**The judge's sample.** `judge_sample` picks the traces whose hand-over notes and bookings the judge marks, by step 5.2's idea and step 4.5's rule: every hand-over, every trace with a failed check, and of the rest those whose trace id's lowest 64 bits are below 25% of 2⁶⁴. A choice by trace id gives the same answer on every run, in every service that sees the trace, with no list to keep. With a rate of 0 the judge sees only the traces that must be judged, and with 1 it sees them all. In production, Module 5's weights turn the sample back into a rate for the whole day.

## Check questions

```question
id: phone-exported
prompt: A developer attaches the exporter to the provider through its own SimpleSpanProcessor, beside the redacting one, to see spans sooner. What happens to REQ-2001's span?
options:
  - It is exported twice, once redacted and once as written, with "ring Priya on 07700 900123" in its text, because a processor beside the redacting one sees the original span
  - It is exported once, redacted, because the redacting processor runs first
  - It is not exported at all
answer: It is exported twice, once redacted and once as written, with "ring Priya on 07700 900123" in its text, because a processor beside the redacting one sees the original span
explanation: >-
  Every processor of a provider receives every span. Redaction protects the exporter only when it is the one way
  to it.
```

```question
id: postcode-kept
prompt: Why is acme.booking.postcode kept in the exported span while the request's text is replaced whole?
options:
  - Because the planners need the delivery area to read a trace, and the customer agreed to it in the spec; the text can hold anything, so it never leaves
  - Because postcodes are never personal
  - Because the redaction patterns cannot find postcodes
answer: Because the planners need the delivery area to read a trace, and the customer agreed to it in the spec; the text can hold anything, so it never leaves
explanation: >-
  What leaves the service is a decision with the customer, recorded in the eval spec's data decisions (step 7.1),
  not a default of the code.
```

```question
id: always-judged
prompt: REQ-2006 booked DE1 6XZ for a request that says DE21 6XZ, and its trace id is above the 25% rate. Does the judge mark it?
options:
  - Yes, because every trace with a failed check is judged, whatever its trace id
  - No, because the rate did not pick it
  - Only if a planner asks
answer: Yes, because every trace with a failed check is judged, whatever its trace id
explanation: >-
  The rate samples the requests nothing has flagged. A request that a check failed, or that was handed over, is
  where the judge's mark matters most, so it is always included.
```

```question
id: why-boundary
prompt: In your own words, why is redaction done in one processor at the export boundary, instead of by each piece of code that writes an attribute?
answer: >-
  Because code is written by many people, and any of them can put a phone number into an attribute, a note or an
  error message without meaning to. One processor that every span must pass through applies the rule to all of them,
  including code written later, and a test can check that rule once. Redaction left to each writer fails the first
  time one writer forgets.
explanation: >-
  Step 4.4 built the processor; this step makes it the only way to the exporter, and the test checks what leaves
  rather than what the code meant.
```

## Hands-on

`main.py` holds `RATE`, `LOW_BITS`, step 4.4's `PERSONAL`, `PHONE`, `EMAIL`, `uk_phone`, `replace_phones`, `redact_value`, `redact_attributes` and `RedactingProcessor`, the `Contact`, `Reply`, `Request` and `Score` models, `RecordedIds`, `load_requests`, step 1.1's `normalise_postcode`, step 5.1's two checks in `CHECKS`, `SPAN_NAMES` and `EVENT_NAMES`. Beside it is `requests.jsonl`. Write three functions, and read `test_main.py` first:

- `tracer_provider(exporter, ids)` makes the provider, with redaction as the only way to the exporter.
- `handle(request, tracer, store)` traces and scores one request, and returns its reply unchanged.
- `judge_sample(spans, rate)` picks the traces the judge marks.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/85   # this step's folder: 85 is step 8.6
python main.py
```

It prints each exported span's attributes, with no phone number or email address in them, the two failed checks, and the end of each trace id the judge marks.

## Recap and next

Every live request is now traced with redaction as the only way to the exporter, scored by its checks under its trace id, and either judged or left out by a rule that gives the same answer everywhere. **Next:** step 8.7 watches those scores over time: drift in the mix of requests, slices whose rate falls, the cost against its budget, and the data a dashboard reads.
