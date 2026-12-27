"""Step 4.5: keep every error and hand-over and a share of the rest, decided when each part of a trace ends, and
export the kept spans, redacted, over OTLP to a Langfuse on your own computer.

Sending every trace costs storage and money as traffic grows, so teams keep a sample. The traces that matter most,
errors and hand-overs, are rare, and a sample decided when a trace starts cannot know which ones they will be.
TailSampler holds the spans under each local root (a span with no parent in this process) until that root ends, then
keeps or drops them together by their outcome. Step 4.4's RedactingProcessor sits between the sampler and the
exporter, so nothing leaves unredacted. The exporter reads where to send and its key from the environment, never from
code. The tests give the exporter a fake HTTP session, so nothing is sent. Run it with `python main.py`; it sends to
Langfuse only when the OTEL_EXPORTER_OTLP_TRACES_ENDPOINT variable is set.
"""

import os
import re
import threading
from collections import OrderedDict
from collections.abc import Mapping, Sequence

import requests
from opentelemetry import trace
from opentelemetry.context import Context
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Event, ReadableSpan, Span, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.sampling import ALWAYS_ON
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes
from opentelemetry.semconv.attributes import exception_attributes
from opentelemetry.trace import Link, Status, StatusCode, Tracer
from opentelemetry.util.types import AttributeValue

# The share of ordinary traces (no error, no hand-over) to keep.
RATE = 0.1
# The rate rule reads the lowest 64 bits of the trace id, as the pinned SDK's TraceIdRatioBased sampler does, so every
# process that sees the same trace makes the same choice.
LOW_BITS = (1 << 64) - 1
# How many decisions to remember, for spans that end after their local root. About a day of acme-logistics'
# traffic; the oldest is forgotten first, so memory stays bounded however long the service runs.
MAX_DECIDED = 10_000
# How long a local root's spans may wait for it, in nanoseconds (60 seconds). A part whose root never ends in this
# process, because it crashed or the root was never ended, is decided when this runs out instead of staying in
# memory for ever.
MAX_HOLD_NS = 60 * 1_000_000_000


# Step 4.4's redaction, given here so this step's provider never exports an unredacted span.
PERSONAL = {
    "acme.contact.name": "[name]",
    "acme.contact.phone": "[phone]",
    "acme.contact.email": "[email]",
    "acme.request.text": "[text]",
    "acme.handover.note": "[text]",
    exception_attributes.EXCEPTION_MESSAGE: "[text]",
    exception_attributes.EXCEPTION_STACKTRACE: "[text]",
    gen_ai_attributes.GEN_AI_INPUT_MESSAGES: "[text]",
    gen_ai_attributes.GEN_AI_OUTPUT_MESSAGES: "[text]",
    gen_ai_attributes.GEN_AI_SYSTEM_INSTRUCTIONS: "[text]",
    gen_ai_attributes.GEN_AI_PROMPT: "[text]",
    gen_ai_attributes.GEN_AI_COMPLETION: "[text]",
}
PHONE = re.compile(r"(?:\+44\s?|\b0)\d(?:\s?\d){8,9}\b")
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")


def redact_value(text: str) -> str:
    """Step 4.4's redact_value. Given: nothing to write."""
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text))


def redact_attributes(attributes: Mapping[str, AttributeValue] | None) -> dict[str, AttributeValue]:
    """Step 4.4's redact_attributes. Given: nothing to write."""
    redacted: dict[str, AttributeValue] = {}
    for name, value in (attributes or {}).items():
        if name in PERSONAL:
            redacted[name] = PERSONAL[name]
        elif isinstance(value, str):
            redacted[name] = redact_value(value)
        elif isinstance(value, Sequence) and all(isinstance(item, str) for item in value):
            redacted[name] = tuple(redact_value(str(item)) for item in value)
        else:
            redacted[name] = value
    return redacted


class RedactingProcessor(SpanProcessor):
    """Step 4.4's processor: every span is copied, redacted, before it reaches the processor it wraps. Given."""

    def __init__(self, inner: SpanProcessor) -> None:
        self.inner = inner

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        self.inner.on_start(span, parent_context)

    def on_end(self, span: ReadableSpan) -> None:
        events = [
            Event(redact_value(event.name), redact_attributes(event.attributes), timestamp=event.timestamp)
            for event in span.events
        ]
        links = [Link(link.context, redact_attributes(link.attributes)) for link in span.links]
        copy = ReadableSpan(
            name=redact_value(span.name),
            context=span.context,
            parent=span.parent,
            resource=span.resource,
            attributes=redact_attributes(span.attributes),
            events=events,
            links=links,
            kind=span.kind,
            status=Status(span.status.status_code, "[text]" if span.status.description else None),
            start_time=span.start_time,
            end_time=span.end_time,
            instrumentation_scope=span.instrumentation_scope,
        )
        self.inner.on_end(copy)

    def shutdown(self) -> None:
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        return self.inner.force_flush(timeout_millis)


def keep(spans: Sequence[ReadableSpan], rate: float) -> bool:
    """Whether to keep a group of spans, from all of them:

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
    """Holds the spans under each local root until that root ends, then passes them all to the processor it wraps,
    or drops them. A local root is a span with no parent in this process: the trace's root, or a span that continues
    a trace from another process, as the service's and the worker's spans do in step 4.3."""

    def __init__(self, inner: SpanProcessor, rate: float = RATE) -> None:
        """Given: nothing to write."""
        self.inner = inner
        self.rate = rate
        # Each started span's local root, by span id, from on_start.
        self.roots: dict[int, int] = {}
        # Spans waiting for their local root, by the root's span id.
        self.held: dict[int, list[ReadableSpan]] = {}
        # Decisions already made, by local root, for spans that end after it; at most MAX_DECIDED, oldest first out.
        self.decided: OrderedDict[int, bool] = OrderedDict()
        # Traces with a kept part, so every later part of the same trace is kept too; bounded the same way.
        self.kept_traces: OrderedDict[int, None] = OrderedDict()
        # Spans end on whichever thread ends them. The lock makes each span's check, hold and decision one step, so a
        # child ending on another thread can never slip in between its root's check and its root's decision.
        self.lock = threading.Lock()

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        """Note the span's local root: its parent's, when the parent is a span started in this process that is still
        open, and otherwise the span itself. Given: nothing to write."""
        parent = trace.get_current_span(parent_context).get_span_context()
        with self.lock:
            root = self.roots.get(parent.span_id) if parent.is_valid and not parent.is_remote else None
            self.roots[span.context.span_id] = root if root is not None else span.context.span_id
        self.inner.on_start(span, parent_context)

    def remember(self, root: int, trace_id: int, kept: bool) -> None:
        """Store a decision, and the trace when it is kept, forgetting the oldest past MAX_DECIDED. Given: nothing to
        write. Call it with self.lock held."""
        self.decided[root] = kept
        if kept:
            self.kept_traces[trace_id] = None
        for remembered in (self.decided, self.kept_traces):
            while len(remembered) > MAX_DECIDED:
                remembered.popitem(last=False)

    def on_end(self, span: ReadableSpan) -> None:
        """Hold the span, or decide its group, all with self.lock held, and pass what is kept to self.inner.on_end
        after the lock is released, so a slow exporter never holds up other threads.

        The span's group is its local root: self.roots.pop(span id), or the span itself when it is not there.

        - A span whose group is already decided (it ended after its local root): passed on when the group was kept,
          and also when the span itself is an error or a hand-over (keep([span], 0.0): at a rate of 0 only those
          count), which upgrades the group to kept. A drop can become a keep; a keep never becomes a drop.
        - Any other span is added to self.held under its group. Then each other group whose first held span ended
          more than MAX_HOLD_NS before this span is decided, so a root that never ends cannot keep its spans in
          memory for ever; and, when the span is its own group's root, its group is decided last.
        - Deciding a group: kept when its trace already has a kept part (self.kept_traces), or when keep(...) on its
          held spans says so; the held spans leave self.held, the decision is remembered with self.remember, and
          the kept spans are passed on in the order they ended.
        """
        span_id, trace_id = span.context.span_id, span.context.trace_id
        out: list[ReadableSpan] = []
        with self.lock:
            group = self.roots.pop(span_id, span_id)
            if group in self.decided:
                if self.decided[group] or keep([span], 0.0):
                    self.remember(group, trace_id, True)
                    out.append(span)
            else:
                self.held.setdefault(group, []).append(span)
                now = span.end_time or 0
                due = [
                    waiting
                    for waiting, spans in self.held.items()
                    if waiting != group and now - (spans[0].end_time or now) > MAX_HOLD_NS
                ]
                if group == span_id:
                    due.append(group)
                for root in due:
                    spans = self.held.pop(root)
                    kept = spans[0].context.trace_id in self.kept_traces or keep(spans, self.rate)
                    self.remember(root, spans[0].context.trace_id, kept)
                    if kept:
                        out.extend(spans)
        for kept_span in out:
            self.inner.on_end(kept_span)

    def shutdown(self) -> None:
        """Given: nothing to write."""
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Given: nothing to write."""
        return self.inner.force_flush(timeout_millis)


def tracer_provider(exporter: SpanExporter, rate: float = RATE) -> TracerProvider:
    """A tracer provider that records every span, samples at the end, and redacts before export.

    - Its sampler is ALWAYS_ON: every span is recorded, because whether a trace matters is known only at its end. A
      head sampler such as TraceIdRatioBased(rate) decides when the trace starts and drops nine error traces in ten
      before they fail.
    - Its resource is {"service.name": "booking-reader"}.
    - Its one processor is TailSampler(RedactingProcessor(SimpleSpanProcessor(exporter)), rate): sample first, so a
      dropped span is never redacted or sent; then redact; then export. (In production the innermost processor is a
      BatchSpanProcessor.)
    """
    provider = TracerProvider(sampler=ALWAYS_ON, resource=Resource.create({"service.name": "booking-reader"}))
    provider.add_span_processor(TailSampler(RedactingProcessor(SimpleSpanProcessor(exporter)), rate))
    return provider


def langfuse_exporter(session: requests.Session | None = None) -> OTLPSpanExporter:
    """An OTLP over HTTP exporter that reads where to send and its key from the environment:
    OTEL_EXPORTER_OTLP_TRACES_ENDPOINT and OTEL_EXPORTER_OTLP_TRACES_HEADERS, which the exporter reads by itself.
    So pass no endpoint and no headers, only `session`: the HTTP session to send with, which a test fakes."""
    return OTLPSpanExporter(session=session)


def request_trace(tracer: Tracer, outcome: str, failed: bool = False) -> None:
    """One request's trace: a root span with its outcome and the customer's phone number, and a model-call child,
    failed or not. Given: nothing to write."""
    with tracer.start_as_current_span("booking request") as root:
        root.set_attribute("acme.contact.phone", "07700 900123")
        with tracer.start_as_current_span("read booking") as call:
            if failed:
                call.set_status(Status(StatusCode.ERROR, "the model did not answer within 20 seconds"))
        root.set_attribute("acme.booking.outcome", outcome)


if __name__ == "__main__":
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    exporter: SpanExporter = langfuse_exporter() if endpoint else InMemorySpanExporter()
    provider = tracer_provider(exporter)
    tracer = provider.get_tracer("booking-reader")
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
        print(f"Sending the kept traces to {endpoint}.")
    # Shutting down exports what is still waiting (a batch processor's queue) before the process ends.
    provider.shutdown()
