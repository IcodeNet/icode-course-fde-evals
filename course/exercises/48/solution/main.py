"""Step 4.5: keep every trace that matters and a share of the rest, decided when the trace ends, and export the kept
traces over OTLP to a Langfuse on your own computer.

Sending every trace costs storage and money as traffic grows, so teams keep a sample. The traces that matter most,
errors and hand-overs, are rare, and a sample decided when a trace starts cannot know which ones they will be.
TailSampler holds each trace's spans until the trace's root span ends, then keeps or drops the whole trace by its
outcome. The exporter reads where to send and its key from the environment, never from code. The tests give the
exporter a fake HTTP session, so nothing is sent. Run it with `python main.py`; it sends to Langfuse only when the
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT variable is set.
"""

import os
from collections.abc import Sequence

import requests
from opentelemetry.context import Context
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, Span, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.trace import Status, StatusCode, Tracer

# The share of ordinary traces (no error, no hand-over) to keep.
RATE = 0.1
# The rate rule reads the lowest 64 bits of the trace id, as OpenTelemetry's TraceIdRatioBased sampler does, so every
# process that sees the same trace makes the same choice.
LOW_BITS = (1 << 64) - 1


def keep(spans: Sequence[ReadableSpan], rate: float) -> bool:
    """Whether to keep a whole trace, from all its spans:

    - always, when any span's status is ERROR;
    - always, when any span has the attribute "acme.booking.outcome" equal to "hand-over";
    - otherwise when the lowest 64 bits of the trace id (trace_id & LOW_BITS) are below rate * 2**64, so a rate of 0
      keeps none of the rest and a rate of 1 keeps them all.
    """
    if any(span.status.status_code is StatusCode.ERROR for span in spans):
        return True
    if any((span.attributes or {}).get("acme.booking.outcome") == "hand-over" for span in spans):
        return True
    low: int = spans[0].context.trace_id & LOW_BITS
    return low < rate * (1 << 64)


class TailSampler(SpanProcessor):
    """Holds each trace's spans in this process until its root span ends, then passes the whole trace to the
    processor it wraps, or drops it."""

    def __init__(self, inner: SpanProcessor, rate: float = RATE) -> None:
        """Given: nothing to write."""
        self.inner = inner
        self.rate = rate
        # Spans waiting for their trace's decision, by trace id.
        self.held: dict[int, list[ReadableSpan]] = {}
        # Decisions already made, by trace id, for spans that end after their root.
        self.decided: dict[int, bool] = {}

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        """Given: nothing to write."""
        self.inner.on_start(span, parent_context)

    def on_end(self, span: ReadableSpan) -> None:
        """Hold the span, or decide its trace.

        - A span whose trace is already decided goes to self.inner.on_end at once when the trace is kept, and is
          dropped when it is not.
        - Any other span is added to self.held under its trace id.
        - When the span is the trace's root in this process (it has no parent, or its parent is remote, from another
          process as in step 4.3), the trace is decided: keep(...) on every held span of the trace, which leave
          self.held; the decision goes in self.decided; and when kept, every one of them goes to self.inner.on_end, in
          the order they ended.

        Nothing reaches self.inner before its trace is decided.
        """
        trace_id = span.context.trace_id
        if trace_id in self.decided:
            if self.decided[trace_id]:
                self.inner.on_end(span)
            return
        self.held.setdefault(trace_id, []).append(span)
        if span.parent is None or span.parent.is_remote:
            spans = self.held.pop(trace_id)
            self.decided[trace_id] = keep(spans, self.rate)
            if self.decided[trace_id]:
                for held in spans:
                    self.inner.on_end(held)

    def shutdown(self) -> None:
        """Given: nothing to write."""
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Given: nothing to write."""
        return self.inner.force_flush(timeout_millis)


def tracer_provider(exporter: SpanExporter, rate: float = RATE) -> TracerProvider:
    """A tracer provider that records every span and samples at the end of each trace.

    - Its sampler is ALWAYS_ON: every span is recorded, because whether a trace matters is known only at its end. A
      head sampler such as TraceIdRatioBased(rate) decides when the trace starts and drops nine error traces in ten
      before they fail.
    - Its resource is {"service.name": "booking-reader"}.
    - Its one processor is TailSampler(SimpleSpanProcessor(exporter), rate). (In production the inner processor is
      a BatchSpanProcessor, and step 4.4's RedactingProcessor sits between the two.)
    """
    provider = TracerProvider(sampler=ALWAYS_ON, resource=Resource.create({"service.name": "booking-reader"}))
    provider.add_span_processor(TailSampler(SimpleSpanProcessor(exporter), rate))
    return provider


def langfuse_exporter(session: requests.Session | None = None) -> OTLPSpanExporter:
    """An OTLP over HTTP exporter that reads where to send and its key from the environment:
    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_TRACES_HEADERS, which the exporter reads by itself.
    So pass no endpoint and no headers, only `session`: the HTTP session to send with, which a test fakes."""
    return OTLPSpanExporter(session=session)


def request_trace(tracer: Tracer, outcome: str, failed: bool = False) -> None:
    """One request's trace: a root span with its outcome and a model-call child, failed or not. Given."""
    with tracer.start_as_current_span("booking request") as root:
        with tracer.start_as_current_span("read booking") as call:
            if failed:
                call.set_status(Status(StatusCode.ERROR, "the model did not answer within 20 seconds"))
        root.set_attribute("acme.booking.outcome", outcome)


if __name__ == "__main__":
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    exporter: SpanExporter = langfuse_exporter() if endpoint else InMemorySpanExporter()
    tracer = tracer_provider(exporter).get_tracer("booking-reader")
    for _ in range(40):
        request_trace(tracer, "booked")
    request_trace(tracer, "hand-over")
    request_trace(tracer, "hand-over", failed=True)
    if isinstance(exporter, InMemorySpanExporter):
        roots = [span for span in exporter.get_finished_spans() if span.parent is None]
        booked = sum(1 for span in roots if (span.attributes or {}).get("acme.booking.outcome") == "booked")
        print(f"Kept {booked} of the 40 booked traces (about 4 at a rate of 10%), and both hand-overs.")
        print("Nothing was sent anywhere: set OTEL_EXPORTER_OTLP_TRACES_ENDPOINT to send to Langfuse.")
    else:
        print(f"Sent the kept traces to {endpoint}.")
