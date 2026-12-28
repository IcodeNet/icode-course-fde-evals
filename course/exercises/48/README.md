# Sampling, and export to Langfuse

## Concept

Steps 4.1 to 4.4 trace every request, redacted, across the service and the worker. acme-logistics handles about 40,000 requests a week, and every trace costs storage in the tracing tool and, with a hosted one, money. Teams keep a **sample**: a share of the traces. The obvious way to sample drops the traces that matter. The planner's complaint in step 4.1 is about a legal delivery; errors and hand-overs are a few percent of the traffic, and a sample of one trace in ten keeps one in ten of them.

This step decides at the end, when the outcome is known: every error and every hand-over the service records is kept, and a share of the rest. Then it redacts the kept spans, as step 4.4 does, and sends them to a tracing tool, over **OTLP**, OpenTelemetry's own protocol, which Langfuse and most other tools receive. Langfuse is optional here: you can run it on your own computer, and no test needs it. [Langfuse 101](https://github.com/IcodeNet/langfuse-101) teaches Langfuse itself, with its own SDK; this course sends OpenTelemetry spans only, so the code does not change with the tool.

## Theory

**Head and tail sampling.** The [OpenTelemetry sampling docs](https://opentelemetry.io/docs/concepts/sampling/) name two kinds:

| Kind | Decides | Can it keep every error? |
|---|---|---|
| Head sampling, such as the `TraceIdRatioBased` sampler | When the trace starts, from the trace id | No: the request has not failed yet, so it keeps errors at the same rate as everything else |
| Tail sampling | When the trace ends, from all its spans | Yes: the status and the outcome are known |

A head sampler that drops a trace drops it whole: its spans are never recorded, so nothing later can bring them back. So the tracer provider records every span (`ALWAYS_ON`), and `TailSampler` decides.

**Holding the spans.** `TailSampler` is a span processor that wraps the ones that redact and export. It holds each span in memory until its **local root** ends: the span above it with no parent in this process. That is the trace's root, or a span that continues a trace from another process, as the service's span and the worker's span do in step 4.3. Both can run in one process, so one trace can have two local roots, and each is decided on its own, with `keep`: always for an error or a hand-over among its spans, and otherwise by the trace id. Nothing is exported before its group is decided, so a part of a trace is never sent with half its spans, except in the late and timed-out cases in the table below.

**What "always kept" covers.** Every error and hand-over the sampler sees is kept, whenever it ends:

| Case | What happens |
|---|---|
| An error or a hand-over under a local root, ending before it | The whole group is kept |
| A second local root of the same trace, with a hand-over, after the first was dropped by rate | It is kept: each local root is decided on its own |
| A later part of a trace that already has a kept part, including a span that ends after its own root was dropped | It is kept, so the trace is as complete as possible |
| A span that ends after its group was decided, such as background work the request started | It is a group of its own: dropped by rate like the rest of its trace, unless it is an error or a hand-over, or its trace has a kept part. A drop can become a keep |
| A group whose root has not ended after 60 seconds | Decided at the next span end, with what it holds |
| Spans still waiting when the provider is flushed or shut down | Every waiting group is decided, so an error under a root that never ends is still sent |

A kept part keeps the later parts of its trace only while the trace is among the last `MAX_KEPT` kept traces (see **Memory** below). After that, a later ordinary part is decided by rate like any other.

What it cannot bring back is a span already dropped: when a late error is kept after its group was dropped, the spans dropped with the first decision are gone, and the trace shows the error without them.

A flush decides every waiting group at once, including the groups of requests still running on other threads, so call `force_flush` when the work has stopped, not on a timer while requests run. Flushed early, an open hand-over request's earlier spans are decided without the hand-over: when they hold no error and their trace has no kept part, they are dropped by rate, and the root, ending later with the hand-over, is kept on its own.

**Threads.** Spans end on whichever thread ends them, so `on_end` holds the span and decides what is due under one **lock** (a `threading.Lock`, which lets one thread at a time run the code inside it). Without it, a child ending on another thread could be held just after its root's group was decided, and stay held for ever. `on_end` passes the kept spans on after it lets the lock go, so a slow exporter never holds up other threads.

**Order.** Within one decision, the spans go on in the order their `on_end` calls took the lock. For spans that end at the same moment on two threads, that can differ from the order of their end times. Across threads, two decisions may reach the exporter in either order. Tracing tools do not mind, because they order spans by their start and end times.

**Memory.** Three limits keep memory bounded however long the service runs:

- `MAX_KEPT`, 10,000: the kept traces remembered, so their later parts are kept too. At a rate of 10% with a few percent of hand-overs, that is well over a week of acme-logistics' traffic. The trace kept first is forgotten first.
- `MAX_OPEN`, 10,000: the open spans whose local root it remembers. A span started and never ended is forgotten once 10,000 newer spans have started.
- `MAX_HOLD_NS`, 60 seconds (written in nanoseconds, the unit of span times): how long a group may wait for its root. The wait is measured by the spans' own end times, not by a clock, so tests can set them. A group is decided at the first span end, its own spans' included, after its first span has waited 60 seconds.

For clarity, this sampler reads its maps in full: `decide` looks through every open span in `roots`, and `on_end` looks through every waiting group. Under the lock, that work grows with the number of requests running at once. At acme-logistics' traffic it does not matter, but a production sampler (or the Collector below) keeps indexes instead: each group's open spans, and the waiting groups ordered by deadline, so it can stop at the first one not yet due. `held` itself cannot be cut short that way, because groups enter it in the order their first spans took the lock, which is not always the order of their end times.

**Flush and shutdown.** `force_flush` and `shutdown` decide every waiting group first, so a span waiting in the sampler is not lost when the process ends. A span that ends while the provider is shutting down can still be lost: the sampler may have decided it just before, and the SDK's own `SimpleSpanProcessor` and `BatchSpanProcessor` drop any span that reaches them after shutdown. That is true of every OpenTelemetry processor, so shut the provider down after the work has stopped.

**The same choice everywhere.** For the rest, `keep` reads the lowest 64 bits of the trace id, which are random, and keeps the trace when they fall below `rate × 2⁶⁴`, as the pinned SDK's `TraceIdRatioBased` does. A random number would also keep about 10%, but two processes holding parts of the same trace would choose differently. The trace id gives them the same answer. (Newer OpenTelemetry specifications sample on the lowest 56 bits, the part that the W3C random flag of step 4.3 promises is random; the pinned Python SDK still reads 64.)

**Redaction before export.** The sampler wraps step 4.4's `RedactingProcessor`, which wraps the processor that exports: `TailSampler(RedactingProcessor(SimpleSpanProcessor(exporter)))`. Sampling comes first, so a dropped span is never redacted or sent, and the sampler can still read the outcome; redaction comes next, so nothing reaches the exporter unredacted. This step's `main.py` holds a copy of step 4.4's redaction, given.

**What this sampler cannot do.** It sees only this process's spans. When the service and the worker run in different processes, the worker can keep its part of a hand-over trace while the service, which never saw the outcome, drops its part by rate. Production teams that need whole traces across services send every span to an **OpenTelemetry Collector**, a separate program that receives spans from every service, and run its tail-sampling processor there, as the sampling docs describe. Each service then keeps every span (`rate=1`, or no `TailSampler` at all), so the Collector sees each trace whole: pointing the exporter at a Collector changes where spans go, not where they are sampled. The rule, keep every error and hand-over and a share of the rest, is the same; it moves to where every span arrives. The Collector bounds its memory the same way, with a time limit for each trace.

**Export to Langfuse, with no key in code.** The OTLP exporter sends spans over HTTP, as protobuf (a compact binary format), using the `requests` library. It reads where to send and how to authenticate from two environment variables, so the code passes neither: the same code sends to a local Langfuse on a laptop and to the customer's own in production, and no key is ever in the repository. Langfuse's [OpenTelemetry guide](https://langfuse.com/integrations/native/opentelemetry) gives the values; for a Langfuse on your own computer (version 3.22.0 or later):

```sh
export OTEL_EXPORTER_OTLP_TRACES_ENDPOINT="http://localhost:3000/api/public/otel/v1/traces"
export OTEL_EXPORTER_OTLP_TRACES_HEADERS="Authorization=Bearer%20sk-lf-...,langfuse-project-id=<your project id>,x-langfuse-ingestion-version=4"
```

`sk-lf-...` is your project's secret key, from Langfuse's settings; `%20` is a space, because the header list is URL-encoded. `x-langfuse-ingestion-version=4` asks Langfuse to make the spans appear straight away; without it, Langfuse's guide says, spans sent directly can take up to 10 minutes to appear. Langfuse receives OTLP over HTTP, not over gRPC. To run Langfuse itself, follow [its self-hosting guide](https://langfuse.com/self-hosting), or Langfuse 101's lesson on self-hosting; it runs with Docker and costs nothing. The tests never send anything: they give the exporter a fake `requests` session that keeps each request instead of sending it, and read the endpoint, the headers and the spans from it.

## Check questions

```question
id: head-cannot-keep-errors
prompt: A head sampler keeps 10% of traces. What share of error traces does it keep?
options:
  - All of them, because errors are important
  - About 10%, because it decides when the trace starts, before anyone knows it will fail
  - None
answer: About 10%, because it decides when the trace starts, before anyone knows it will fail
explanation: >-
  A sampler can only use what it knows when it decides. At the start of a trace that is the trace id, not the
  outcome.
```

```question
id: why-hold
prompt: Why does TailSampler hold every span under a local root until that root ends, instead of passing each one on as it ends?
options:
  - To save memory
  - Because the outcome is known only at the end, and passing spans on earlier would send dropped traces in part, or kept ones without their decision
  - Because the exporter needs spans in batches
answer: Because the outcome is known only at the end, and passing spans on earlier would send dropped traces in part, or kept ones without their decision
explanation: >-
  The model call's span ends before the request's span knows the outcome. Only the local root's end decides, and
  a later error can still upgrade a drop to a keep.
```

```question
id: trace-id-not-random
prompt: For the ordinary traces, why does keep use the trace id instead of a random number?
options:
  - Because random numbers are slow
  - Because every process that sees the same trace then makes the same choice, so a kept trace is not missing the parts another process dropped
  - Because the trace id is shorter
answer: Because every process that sees the same trace then makes the same choice, so a kept trace is not missing the parts another process dropped
explanation: >-
  The trace id is random already, so the share kept is still about the rate.
```

```question
id: key-in-environment
prompt: In your own words, why does langfuse_exporter pass no endpoint and no headers?
answer: >-
  The exporter reads them from the environment, so the key is never written in code or committed to the repository,
  and the same code sends to a local Langfuse, a staging one or the customer's own by changing two variables.
explanation: >-
  A key in code is a key in every copy of the repository. AGENTS.md forbids it, and the tests check that the
  environment's values are the ones sent.
```

## Hands-on

`main.py` holds `RATE`, `LOW_BITS`, `MAX_KEPT`, `MAX_OPEN`, `MAX_HOLD_NS`, a copy of step 4.4's redaction (`RedactingProcessor` and its helpers), the rest of `TailSampler` (`on_start` notes each span's local root; `force_flush` and `shutdown` decide every waiting group), and `request_trace`, which makes one request's trace with the customer's phone number on it. Write five pieces, and read `test_main.py` first:

- `keep(spans, rate)` decides whether to keep a group of spans.
- `TailSampler.decide(groups)` decides held groups and returns the spans to pass on.
- `TailSampler.on_end(span)` holds the span and decides the groups that are due, under the lock.
- `tracer_provider(exporter, rate)` records every span, samples at the end, and redacts before export.
- `langfuse_exporter(session)` returns an OTLP exporter that reads its endpoint and key from the environment.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/48   # this step's folder: 48 is step 4.5
python main.py
```

It makes 42 traces, 40 booked and 2 handed over, one of them with a failed model call, and says how many it kept: about four of the booked ones, and both hand-overs. With the two variables above set and Langfuse running, it sends the kept traces there instead, redacted. It shuts the provider down after the last request, so no span waiting in the sampler is lost.

## Recap and next

The booking reader keeps every error and hand-over it records and a share of the rest, decided when each local root ends, and sends them, redacted, to Langfuse with the key in the environment. **Next:** the recap of Module 4. Then Module 5 scores the traced requests: checks on every one, a judge on a sample, and a review queue.
