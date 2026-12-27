# Spans from Python, tested in memory

## Concept

Module 3's gate blocks a change that makes the booking reader worse on the golden set, before release. It says nothing about what happens after release. On Monday a planner at acme-logistics writes: "it booked my legal delivery for Monday". The booking reader's log has one line for the request, "REQ-1042 booked". Nobody can see whether the legal-documents rule ran, whether the model was asked, or what it answered.

A **trace** answers that. It is the record of one request, made of **spans**: one span for each piece of work, with when it started and ended, what it was about (its **attributes**, key and value pairs), things that happened during it (its **events**) and whether it failed (its **status**). Spans nest: the request's span is the parent, and the model call and the booking are its children. [AI Agents and Evals, step 5.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/50/README.md) teaches traces, observations and scores as ideas, and [lesson 14 of LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/14/README.md) traces an agent through LangChain's callbacks. This step makes the spans directly with **OpenTelemetry**, the open standard for traces that most tracing tools read, including [Langfuse](https://github.com/IcodeNet/langfuse-101), so the same code works whichever of them the customer uses.

This module builds the tracing that step 8.6 adds to the capstone, the [acme-logistics AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate).

## Theory

**The pieces of the SDK.** OpenTelemetry's Python SDK has three parts that matter here ([OpenTelemetry: Python instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/)):

| Piece | What it does |
|---|---|
| `TracerProvider` | Makes tracers, and holds the **resource**: the attributes every span shares, such as `service.name`, the name of the service that made it |
| Span processor | Gets each span when it ends, and passes it on. `SimpleSpanProcessor` passes it at once; `BatchSpanProcessor`, used in production, collects spans and sends them in batches from a background thread |
| Exporter | Sends spans somewhere. `InMemorySpanExporter` keeps them in a list that a test reads with `get_finished_spans()` |

In a test, `SimpleSpanProcessor` with `InMemorySpanExporter` means a span is in the list the moment it ends. With a batch processor the test would find the list empty, because the batch has not been sent yet.

**The batch processor in production.** `SimpleSpanProcessor` exports on the thread that ends the span, so a slow tracing tool slows every request. `BatchSpanProcessor` puts each ended span on a queue and a background thread sends them. With the pinned SDK's defaults, the queue holds 2,048 spans, a batch is at most 512, and a batch goes every 5 seconds. Two things lose spans. When the queue is full, new spans are dropped. When the process ends, spans still on the queue are lost unless the provider is shut down first: `provider.shutdown()` sends what is waiting, and `provider.force_flush()` sends it without shutting down, which a short-lived worker calls before it exits. The SDK registers `shutdown` to run when Python exits normally, but a container stopped with a signal the program does not handle never runs it, so a service handles the stop signal and shuts the provider down itself. Step 4.5's program shuts its provider down before it ends.

**Span names stay few.** A span's name says what kind of work it is: `booking request`, `read booking`. It is the same for every request, because tools group and count spans by name. The request's id, a postcode or the customer's words go in attributes, never in the name: a name like `booking request REQ-1042` makes every request a group of one, and a name can also carry a customer's details out of the service. Tools call this **cardinality**, the number of different values a field takes; names must have low cardinality, and the same goes for metric labels in Module 6, where each different value is a separate series that costs storage.

**Ending every span.** `tracer.start_as_current_span("name")` used with `with` starts a span, makes it the current span, so spans started inside the block become its children, and ends it when the block ends, however it ends. A span that never ends is never exported: the processor only sees a span when it ends. `tracer.start_span` returns a span that the code must end itself, and any path that forgets loses it.

**Errors.** When an exception leaves a `with` block, OpenTelemetry records it on the span as an event called `exception` and sets the span's status to `ERROR`. When the code catches the exception inside the block, as the booking reader does when the model fails, so it can hand the request over, OpenTelemetry sees no exception and does neither. The code must do both itself: `span.record_exception(error)` adds the event with the exception's type (its full name: `main.ReaderError` under the tests, `__main__.ReaderError` when you run `python main.py`), message and stack trace, and `span.set_status(Status(StatusCode.ERROR, message))` marks the span as failed. Without the status, a tool that lists failed requests never shows it: the event is there, but nothing says the span failed. The request itself did not fail: it was handed over to a planner, which is the correct answer when the model cannot read it, so its span has no error.

**The trace of the incident.** With spans, REQ-1042's trace reads:

```text
booking request
  read booking
  book delivery
```

The legal-documents rule did not fire: there is no `legal documents` event, the model was asked, and it booked. The request is lease papers for a conveyancer, a legal delivery that the rule's words (court, legal, solicitor, tribunal) do not cover. The trace does not fix the rule. It shows which path the request took, so the team knows where to look. Module 5 turns traces like this one into scores and a review queue, and step 5.4 turns a reviewed failure into a golden case for the gate.

## Check questions

```question
id: what-is-a-span
prompt: What is a span?
options:
  - One log line
  - One piece of work within a request, with its start and end, attributes, events and status, and a parent when it is part of a larger piece
  - A whole request from start to finish, with every service it passed through
answer: One piece of work within a request, with its start and end, attributes, events and status, and a parent when it is part of a larger piece
explanation: >-
  The whole request is the trace: all the spans that share its trace id. A span is one piece of it, such as the
  model call.
```

```question
id: caught-error
prompt: The model call fails, and handle catches ReaderError inside the span to hand the request over. What does OpenTelemetry record by itself?
options:
  - Nothing, because the exception never leaves the span, so the code must record it and set the status
  - The exception and an error status, because it watches every exception
  - Only the error status
answer: Nothing, because the exception never leaves the span, so the code must record it and set the status
explanation: >-
  OpenTelemetry records an exception and sets the status only when the exception leaves the with block. An
  exception caught inside it is invisible to the span.
```

```question
id: status-not-only-event
prompt: Why set the span's status to ERROR as well as recording the exception?
options:
  - Because record_exception raises the exception again
  - Because tracing tools find failed spans by their status, so a span with only an exception event does not show up as failed
  - Because the exporter refuses spans with events
answer: Because tracing tools find failed spans by their status, so a span with only an exception event does not show up as failed
explanation: >-
  The event says what went wrong; the status says that something did. Error rates and alerts in Module 6 count
  spans by status.
```

```question
id: why-simple-processor
prompt: Why does tracer_provider use SimpleSpanProcessor, when production uses BatchSpanProcessor?
options:
  - Because SimpleSpanProcessor sends each span to the exporter the moment it ends, so a test can read the exporter straight after the code runs
  - Because InMemorySpanExporter cannot be used with a batch processor
  - Because BatchSpanProcessor works only with a tracing server
answer: Because SimpleSpanProcessor sends each span to the exporter the moment it ends, so a test can read the exporter straight after the code runs
explanation: >-
  A batch processor sends spans later from a background thread, which keeps the request fast in production. In a
  test that delay means the exporter is still empty when the test reads it.
```

```question
id: trace-of-the-incident
prompt: In your own words, what does REQ-1042's trace tell the team that the log line "REQ-1042 booked" did not?
answer: >-
  That the legal-documents rule did not fire (there is no legal documents event), that the model was asked and
  answered "booked", and that the booking span followed. So the rule's words miss this kind of legal delivery, and
  the model cannot be trusted to hand it over.
explanation: >-
  A trace shows the path a request took, not just its result. That is what lets the team find the cause instead of
  guessing.
```

## Hands-on

`main.py` holds `Request`, `Booking`, `HAND_OVER`, `ReaderError`, `LEGAL`, `load_requests`, `recorded_reader`, which plays the model from `replies.json`, and `tree`, which prints a trace. Write two functions, and read `test_main.py` first:

- `tracer_provider(exporter)` returns a tracer provider whose spans name the service and reach `exporter` as soon as they end.
- `handle(request, tracer, reader)` handles one request with a span for the request, the model call and the booking, and returns the booking.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/40   # this step's folder: 40 is step 4.1
python main.py
```

It handles the five requests in `requests.jsonl` and prints each trace: two bookings, a legal hand-over, a failed model call and a hand-over by the model. REQ-1042 is the incident.

## Recap and next

Every request is now a trace of spans, with failures marked on the span that failed, and tests read the spans in memory. **Next:** step 4.2 names the model call's attributes the way tracing tools read them: which model was asked, which answered, and how many tokens it used.
