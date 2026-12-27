"""Step 4.3: one trace from the booking service's HTTP request to the worker that reads the queue.

The booking service, a FastAPI app as in course 1, accepts a request and puts it on a queue; a worker takes it off and
handles it later, in another process in production. Without help, the worker's spans start a trace of their own, and
one request becomes two traces that nobody can join. The W3C trace context, a `traceparent` header, carries the trace
from the caller to the service and from the service, inside the message, to the worker. The queue here is a list in
memory and the spans go to an InMemorySpanExporter, so nothing leaves this computer. Run it with `python main.py`.
"""

import json
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI
from fastapi import Request as HttpRequest
from fastapi.testclient import TestClient
from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, Tracer
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from pydantic import BaseModel, ConfigDict

# The W3C trace context: reads and writes the `traceparent` header (and `tracestate`, when there is one).
PROPAGATOR = TraceContextTextMapPropagator()
# A message on the queue: {"id": ..., "text": ..., "headers": {...}}. Only strings, so it can be sent as JSON.
Message = dict[str, Any]


class Incoming(BaseModel):
    """A delivery request as the booking service receives it. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str


def incoming_context(headers: dict[str, str]) -> Context:
    """The trace context the caller sent in its HTTP headers, read with PROPAGATOR.extract. With no `traceparent`
    header, or one that is not valid, it is an empty context, and the service's span starts a new trace."""
    return PROPAGATOR.extract(headers)


def enqueue(queue: list[Message], item: Incoming) -> None:
    """Put the request on the queue as a message {"id", "text", "headers"}, where headers holds the current trace
    context written with PROPAGATOR.inject: the `traceparent` of the span that is current when enqueue runs."""
    headers: dict[str, str] = {}
    PROPAGATOR.inject(headers)
    queue.append({"id": item.id, "text": item.text, "headers": headers})


def work(queue: list[Message], tracer: Tracer, handle: Callable[[Message], str]) -> list[str]:
    """Take every message off the queue, in order, and handle each one in a span "process booking" of kind CONSUMER,
    with the attribute "acme.request.id". Each span continues the trace in its own message's headers (read with
    PROPAGATOR.extract), so it is a child of the span that put the message on the queue. Returns what `handle`
    returned for each message, and leaves the queue empty."""
    results = []
    while queue:
        message = queue.pop(0)
        context = PROPAGATOR.extract(message.get("headers", {}))
        with tracer.start_as_current_span("process booking", context=context, kind=SpanKind.CONSUMER) as span:
            span.set_attribute("acme.request.id", message["id"])
            results.append(handle(message))
    return results


def make_app(tracer: Tracer, queue: list[Message]) -> FastAPI:
    """The booking service: POST /bookings takes an Incoming request in a SERVER span that continues the caller's
    trace, puts it on the queue and answers 202 (accepted, to be handled later). Given: nothing to write."""
    app = FastAPI()

    @app.post("/bookings", status_code=202)
    def accept(item: Incoming, request: HttpRequest) -> dict[str, str]:
        context = incoming_context(dict(request.headers))
        with tracer.start_as_current_span("POST /bookings", context=context, kind=SpanKind.SERVER) as span:
            span.set_attribute("acme.request.id", item.id)
            enqueue(queue, item)
        return {"queued": item.id}

    return app


if __name__ == "__main__":
    exporter = InMemorySpanExporter()
    provider = TracerProvider(resource=Resource.create({"service.name": "booking-reader"}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("booking-reader")
    queue: list[Message] = []
    client = TestClient(make_app(tracer, queue))
    # The caller, acme-logistics' customer portal, sends its own trace context with the request.
    caller = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    client.post(
        "/bookings", json={"id": "REQ-1040", "text": "Three pallets to LE10 3JA."}, headers={"traceparent": caller}
    )
    print("on the queue:", json.dumps(queue))
    work(queue, tracer, lambda message: "booked")
    for span in exporter.get_finished_spans():
        parent = f"{span.parent.span_id:016x}" if span.parent else "none"
        print(f"{span.name}: trace {span.context.trace_id:032x}, span {span.context.span_id:016x}, parent {parent}")
