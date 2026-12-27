# One trace across a service and a worker

## Concept

Steps 4.1 and 4.2 trace a request inside one process. The booking reader in production is two: [course 1's FastAPI service](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/50/README.md) accepts the request and answers at once, and a worker takes it off a queue and handles it later, so a slow model call never keeps the customer's portal waiting. Each process makes its own spans. Without help, the worker's spans start a trace of their own: one request becomes two traces, and the planner's question, "what happened to REQ-1042?", has half an answer in each.

The fix is to send the trace along with the work. The **W3C trace context** is a standard header, `traceparent`, that names the trace and the span a piece of work belongs to ([W3C: Trace Context](https://www.w3.org/TR/trace-context/)). The caller sends it to the service in the HTTP request; the service writes it into the queue message; the worker reads it back and continues the same trace. [Langfuse 101](https://github.com/IcodeNet/langfuse-101) shows context propagation in Langfuse's own SDK; this step does it with OpenTelemetry, which works whichever tool reads the traces.

## Theory

**The header.** A `traceparent` has four parts joined by dashes:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

The version (`00`), the **trace id** (32 hexadecimal characters, the same for every span of the trace), the **parent id** (16 characters, the span that sent it) and the **flags** (`01` means sampled: the caller is recording this trace). This example is the W3C specification's own, from Level 1 of the standard. Level 2, the newer version, adds the flag `02`, which says the trace id is random; the pinned SDK sets it on every trace it starts, so a header it writes for a new trace ends in `03`.

**Inject and extract.** OpenTelemetry's `TraceContextTextMapPropagator` does the reading and writing:

| Call | Where | What it does |
|---|---|---|
| `PROPAGATOR.extract(headers)` | The service, on an HTTP request; the worker, on a message | Reads `traceparent` into a context. A missing or broken header gives an empty context |
| `start_as_current_span(..., context=context)` | Wherever a context was extracted | Starts the span as a child of the remote span, in its trace. With an empty context, it starts a new trace |
| `PROPAGATOR.inject(headers)` | The service, before it sends the message | Writes the current span's `traceparent` into a dict |

A message on the queue holds only strings, `{"id", "text", "headers"}`, because a real queue carries bytes, not Python objects: the span itself cannot travel, only its ids.

**Kinds of span.** The conventions give each span a kind that says its role: `SERVER` for the service handling an HTTP request, `CONSUMER` for the worker handling a message, and `CLIENT` for a call out, such as step 4.2's model call. A tool uses the kinds to draw the trace across services.

**What this service leaves out.** The given service is kept small so the trace context stands out. In production, the [OpenTelemetry instrumentation for FastAPI](https://pypi.org/project/opentelemetry-instrumentation-fastapi/) makes the `SERVER` span itself, with the stable HTTP names such as `http.request.method`, `http.route` and `http.response.status_code`. The messaging conventions, still in development (OpenTelemetry's word for experimental), add a `PRODUCER` span when the message is sent, `messaging.*` attributes such as the queue's name, and span names of the form `process <queue>`. Step 4.2's rule holds here too: take those names from the pinned package when you add them.

**Each message has its own trace.** The worker reads many messages, from many requests. Each one's span must continue the trace in that message's own headers. Reading the context once, from the first message, puts every later request in the first request's trace: the traces look complete and are wrong, which is worse than missing.

## Check questions

```question
id: why-propagate
prompt: Without propagation, what does the worker's span become?
options:
  - A child of the service span, because they share the process's tracer
  - The root of a new trace, so one request shows up as two traces that nothing joins
  - Nothing, because the exporter drops it
answer: The root of a new trace, so one request shows up as two traces that nothing joins
explanation: >-
  The worker runs later, in another process in production. Only the ids carried in the message can tell it which
  trace the work belongs to.
```

```question
id: traceparent-parts
prompt: Which part of a traceparent is the same in every span of one request?
options:
  - The parent id
  - The trace id, the 32 hexadecimal characters after the version
  - The flags
answer: The trace id, the 32 hexadecimal characters after the version
explanation: >-
  The parent id changes at each hop: it names the span that sent the header, so the receiver's span becomes its
  child.
```

```question
id: which-message
prompt: The worker reads three messages from three requests. Where does each span's context come from?
options:
  - From the first message, read once, because they share a queue
  - From each message's own headers, so each request continues its own trace
  - From the worker's current span
answer: From each message's own headers, so each request continues its own trace
explanation: >-
  A context read from the wrong message puts a request into another request's trace, and the traces look complete
  while telling the wrong story.
```

```question
id: why-strings
prompt: In your own words, why does the service put the trace context in the message as a header of strings, instead of putting the span on the queue?
answer: >-
  A real queue carries bytes between processes, often on different computers, so a Python object cannot travel. The
  traceparent string carries the trace id and the span id, which is all the worker needs to continue the trace.
explanation: >-
  The same header works across languages and services, which is why it is a W3C standard.
```

## Hands-on

`main.py` holds `PROPAGATOR`, `Incoming` and `make_app`, the booking service: a FastAPI app whose `POST /bookings` handles a request in a `SERVER` span and puts it on the queue. Write three functions, and read `test_main.py` first:

- `incoming_context(headers)` reads the caller's trace context from its HTTP headers.
- `enqueue(queue, item)` puts the request on the queue with the current span's `traceparent`.
- `work(queue, tracer, handle)` handles every message in a `CONSUMER` span that continues the message's own trace.

Press **Run tests**. Red at the start is normal. The tests call the service through FastAPI's `TestClient`, in memory, as course 1 does.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/44   # this step's folder: 44 is step 4.3
python main.py
```

It sends one request with a caller's `traceparent`, prints the message on the queue, runs the worker, and prints each span's trace, span and parent ids: one trace, from the caller through the service to the worker.

## Recap and next

One request is now one trace, from the caller through the service and the queue to the worker. **Next:** step 4.4 makes sure that no customer's name, phone number or message text leaves the service inside a span.
