# Recap: what we learned

Module 4 follows the booking reader into production and records every request as a trace: spans from the OpenTelemetry SDK, tested in memory; the model call under the GenAI convention names; one trace from the caller through the service and the queue to the worker; every span's personal attributes, free text, phone numbers and email addresses redacted before export, with span and event names kept as fixed strings chosen in code; and a tail sampler that keeps every error and hand-over it sees, flushed or not, and a share of the rest, with the kept spans redacted and sent over OTLP to Langfuse. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 4.1 · Spans from Python, tested in memory

- **The problem.** After release, a planner reports a wrong booking, and a log line says only "booked": nobody can see which path the request took.
- **Our approach.** A span for the request, the model call and the booking; an event when the legal-documents rule fires; a caught model failure recorded and marked as an error on its own span; every span checked through `InMemorySpanExporter`.
- **In production?** Yes, with a `BatchSpanProcessor` instead of the simple one, so exporting never slows a request, and the provider shut down, or flushed, before the process ends, so the spans still on its queue are sent.

### 4.2 · Names everyone reads the same way

- **The problem.** A span with home-made names shows up in no tool's model or token views, and names chosen today break when the team changes tools.
- **Our approach.** The GenAI convention names, taken from the pinned package: the model asked for and the snapshot that answered, why the reply stopped, its tokens with cached ones counted, and `error.type` on a failure; a check that refuses home-made names, and the replaced and removed names the package's own notes list.
- **In production?** Yes. The names are still in development (experimental), so the package stays pinned exactly and the check runs in CI: when the pin moves to a release that marks a name the code uses as replaced or removed, the tests fail. Message text stays off, as the conventions' opt-in rule says.

### 4.3 · One trace across a service and a worker

- **The problem.** The service and the worker each start their own trace, so one request becomes two that nothing joins.
- **Our approach.** The W3C `traceparent` header: read from the caller's HTTP request, written into each queue message, and read back from that message in the worker, in `SERVER` and `CONSUMER` spans.
- **In production?** Yes. OpenTelemetry's instrumentation packages for FastAPI and for most queues read and write the header themselves; knowing what they do is what lets a team find the hop that breaks a trace.

### 4.4 · What never leaves the customer

- **The problem.** Spans carry the request's text, names, phone numbers and email addresses, in attributes, events and error messages, to a tool outside the customer's systems.
- **Our approach.** A span processor in front of the exporter that copies each span with personal attributes and free text replaced whole by labels (the request, notes, an error's message, stack trace and status description, and a model call's prompt and reply), and phone numbers and email addresses replaced in every other string: the span's name, its attributes, event names and attributes, and link attributes.
- **In production?** Yes, as the only path to the exporter, with the list of personal attributes in the eval spec of Module 7 and reviewed when a new attribute is added. Span and event names are fixed strings chosen in code, checked by a test and in code review: the processor's patterns catch phone numbers and email addresses in them, never a name.

### 4.5 · Sampling, and export to Langfuse

- **The problem.** Keeping every trace costs too much, and a sample decided when a trace starts keeps errors and hand-overs no more often than anything else.
- **Our approach.** Every span recorded; a tail sampler that holds the spans under each local root until it ends, keeps every error and hand-over and a share of the rest by trace id, and keeps a late error or hand-over even after a drop; step 4.4's redaction before export; the OTLP exporter with its endpoint and key in the environment.
- **In production?** The rule, yes; where it runs, often not. Traces that cross services are sampled whole in an OpenTelemetry Collector, which every service sends to; each service then keeps every span (`rate=1`, or no tail sampler), so the Collector sees whole traces, and the Collector forwards the kept traces to Langfuse or another tool.

## Check questions

```question
id: recap-order-of-processors
prompt: In production, in which order does a span pass through the processors of this module?
options:
  - Batch export, then redaction, then the tail sampler
  - The tail sampler, then redaction, then batch export, so a dropped trace is never redacted or sent, and nothing is sent unredacted
  - Redaction only, because sampling happens in the tool
answer: The tail sampler, then redaction, then batch export, so a dropped trace is never redacted or sent, and nothing is sent unredacted
explanation: >-
  Each processor wraps the next, and step 4.5's tracer_provider builds exactly this order. Export comes last, so
  every rule before it holds for every span that leaves.
```

```question
id: recap-incident
prompt: A booked request like REQ-1042, lease papers booked without a planner, has no error and no hand-over. How likely is its trace to be kept at a rate of 10%?
options:
  - Always, because the planner complained about it
  - About one time in ten, because the tail sampler keeps only errors and hand-overs every time, so a wrong booking needs a check of its own to be found
  - Never, because booked traces are dropped
answer: About one time in ten, because the tail sampler keeps only errors and hand-overs every time, so a wrong booking needs a check of its own to be found
explanation: >-
  A wrong booking looks like a right one to the sampler. Module 5 scores every request with cheap checks, so a
  booking that looks like a legal delivery is flagged, and its trace can be kept, even when the rate would drop it.
```

```question
id: recap-why-otlp
prompt: In your own words, why does this course send OpenTelemetry spans over OTLP to Langfuse, instead of using Langfuse's own SDK?
answer: >-
  So the booking reader's code depends on one open standard, not on a tool. The same spans go to Langfuse on a laptop,
  to another tool the customer already runs, or to an OpenTelemetry Collector: changing two environment variables
  changes where the spans go (sampling for a Collector also means keeping every span in the process), and the tests
  read the spans in memory with no tool at all.
explanation: >-
  Langfuse 101 teaches the Langfuse SDK for teams that want its extra features.
```

## Further reading

- [OpenTelemetry: Python instrumentation](https://opentelemetry.io/docs/languages/python/instrumentation/), the SDK pieces steps 4.1 to 4.5 use
- [OpenTelemetry GenAI semantic conventions](https://github.com/open-telemetry/semantic-conventions-genai), the names of step 4.2
- [W3C: Trace Context](https://www.w3.org/TR/trace-context/), the `traceparent` header of step 4.3
- [OpenTelemetry: sampling](https://opentelemetry.io/docs/concepts/sampling/), head and tail sampling, and the Collector
- [Langfuse: OpenTelemetry](https://langfuse.com/integrations/native/opentelemetry), Langfuse's OTLP endpoint and headers
- [Langfuse 101](https://github.com/IcodeNet/langfuse-101), Langfuse itself, with its own SDK

**Next:** Module 5 scores the traced requests: code checks on every one, a judge on a sample, a review queue, and the path from a reviewed failure to a new golden case. Module 5 is coming soon; [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md) describes it.
