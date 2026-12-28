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
from collections.abc import Callable, Mapping, Sequence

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
# How many kept traces to remember, so a part of a trace that ends after another part was kept is kept too. At a
# rate of 10%, with a few percent of hand-overs and errors, 10,000 kept traces is well over a week of
# acme-logistics' traffic; the oldest is forgotten first, so memory stays bounded however long the service runs.
MAX_KEPT = 10_000
# How many open spans to remember the local root of. A span that is started and never ended (a bug in the calling
# code) is forgotten once 10,000 newer spans have started; if it ever ends, it is decided on its own.
MAX_OPEN = 10_000
# How long a group's spans may wait for their local root, in nanoseconds (60 seconds), measured by the spans' own end
# times rather than a clock, so tests can set them. A group whose root never ends in this process, because it is
# stuck or was never ended, is decided at the first span end after its first span has waited this long.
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
    gen_ai_attributes.GEN_AI_TOOL_CALL_ARGUMENTS: "[text]",
    gen_ai_attributes.GEN_AI_TOOL_CALL_RESULT: "[text]",
    gen_ai_attributes.GEN_AI_RETRIEVAL_QUERY_TEXT: "[text]",
    gen_ai_attributes.GEN_AI_RETRIEVAL_DOCUMENTS: "[text]",
}
# A UK phone number, mobile or landline, in the forms people write: an international prefix (+44, 0044 or 44, with an
# optional (0)) or a 0, an area or mobile code of 2 to 4 digits, in optional brackets, then one to three groups of 2
# to 4 digits. Between the parts, any run of spaces, dots, slashes or dashes (- or –): 07700 900123, 07700-900123,
# 07700  900123, 07700 – 900123, 07700/900123, 07700.900.123, (07700) 900 123, 0770 0900 123, 024 7600 1234,
# +44 (0)7700 900123, +44 (7700) 900123, 0044 7700 900123 and 447700900123. The code is written with no separator
# after its 0, so a date such as 05.01.2027 09 or 05-01-2027 10-12 is not a number. uk_phone then checks the length.
PHONE = re.compile(
    r"(?<![\w+])(?:(?:\+|00)?44[\s./\u2013-]*(?:\(0\)[\s./\u2013-]*)?(?:\(\d{2,4}\)|\d{2,4})|\(0\d{2,4}\)|0\d{2,4})"
    r"(?:[\s./\u2013-]*\d{2,4}){1,3}(?!\w)"
)
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")


def uk_phone(found: str) -> tuple[str, int] | None:
    """For a match of PHONE: the number in one normal form, 0 and then its national digits, and how many characters
    of `found` the number takes; None when it is not a UK number. Given: nothing to write.

    A UK number has 9 or 10 digits after its 0, or after its 44 and any (0). Digit groups at the end that make it too
    long, such as a count of pallets written after the number, are left out of it.
    """
    prefix = re.match(r"\+?(?:00)?44", found)
    runs = list(re.finditer(r"\d+", found))
    for keep in range(len(runs), 0, -1):
        digits = "".join(run.group() for run in runs[:keep])
        if prefix:
            national = digits[len(prefix.group().lstrip("+")) :].removeprefix("0")
        else:
            national = digits[1:]
        if len(national) in (9, 10):
            return "0" + national, runs[keep - 1].end()
    return None


def replace_phones(text: str, label: Callable[[str], str]) -> str:
    """`text` with every UK phone number replaced by label(its normal form). Given: nothing to write.

    It scans with explicit positions, not PHONE.sub: when uk_phone leaves the end of a match out, the scan goes on
    from where the number ends, so a number written right after it, as in "07700 900123 / 024 7600 1234", is still
    found. A match that is not a number is skipped by one character, so a number inside it is still found too.
    """
    pieces, position = [], 0
    while (match := PHONE.search(text, position)) is not None:
        found = uk_phone(match.group())
        if found is None:
            pieces.append(text[position : match.start() + 1])
            position = match.start() + 1
            continue
        pieces.append(text[position : match.start()])
        pieces.append(label(found[0]))
        position = match.start() + found[1]
    pieces.append(text[position:])
    return "".join(pieces)


def redact_value(text: str) -> str:
    """Step 4.4's redact_value. Given: nothing to write."""
    return replace_phones(EMAIL.sub("[email]", text), lambda _: "[phone]")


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
    a trace from another process, as the service's and the worker's spans do in step 4.3. A span that ends after its
    group was decided is a group of its own."""

    def __init__(self, inner: SpanProcessor, rate: float = RATE) -> None:
        """Given: nothing to write."""
        self.inner = inner
        self.rate = rate
        # Each open span's local root, by span id, from on_start; at most MAX_OPEN, oldest first out.
        self.roots: OrderedDict[int, int] = OrderedDict()
        # Spans waiting for their local root, by the root's span id, in the order they ended.
        self.held: dict[int, list[ReadableSpan]] = {}
        # Traces with a kept part, so every later part of the same trace is kept too; at most MAX_KEPT, oldest out.
        self.kept_traces: OrderedDict[int, None] = OrderedDict()
        # Spans end on whichever thread ends them. The lock makes each span's hold and decision one step, so a child
        # ending on another thread can never be held after its root's group has been decided.
        self.lock = threading.Lock()

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        """Note the span's local root: its parent's, when the parent is an open span of this process, and otherwise
        the span itself. (A remote parent's span id is never in self.roots; the is_remote check says so for the
        reader.) Given: nothing to write."""
        parent = trace.get_current_span(parent_context).get_span_context()
        with self.lock:
            root = self.roots.get(parent.span_id) if parent.is_valid and not parent.is_remote else None
            self.roots[span.context.span_id] = root if root is not None else span.context.span_id
            while len(self.roots) > MAX_OPEN:
                self.roots.popitem(last=False)
        self.inner.on_start(span, parent_context)

    def decide(self, groups: list[int]) -> list[ReadableSpan]:
        """Decide each of these held groups, in order, and return the spans to pass on. Call it with self.lock held.

        For each group: its spans leave self.held; it is kept when its trace already has a kept part
        (self.kept_traces) or when keep(spans, self.rate) says so; when kept, its trace goes in self.kept_traces
        (the oldest forgotten past MAX_KEPT) and its spans join the result in the order they ended. Its spans that
        are still open leave self.roots, so each of them, when it ends, is a group of its own.
        """
        out: list[ReadableSpan] = []
        for group in groups:
            spans = self.held.pop(group)
            trace_id = spans[0].context.trace_id
            if trace_id in self.kept_traces or keep(spans, self.rate):
                self.kept_traces[trace_id] = None
                while len(self.kept_traces) > MAX_KEPT:
                    self.kept_traces.popitem(last=False)
                out.extend(spans)
            for open_span in [span_id for span_id, root in self.roots.items() if root == group]:
                del self.roots[open_span]
        return out

    def on_end(self, span: ReadableSpan) -> None:
        """Hold the span, and decide the groups that are due, with self.lock held; then pass what is kept to
        self.inner.on_end after the lock is released, so a slow exporter never holds up other threads.

        - The span's group is its local root: self.roots.pop(span id), or the span itself when it is not there (a
          local root, or a span whose group was already decided).
        - The span is added to self.held under its group.
        - Due: every held group, its own included, whose first span ended more than MAX_HOLD_NS before this span
          ended; and the span's own group, last, when the span is its group's root.
        - The due groups go to self.decide, and what it returns is passed on.

        Within one decision the spans are passed on in the order their on_end calls took the lock, which for spans
        ending at the same moment on two threads can differ from the order of their end times. Across threads the
        exporter may receive two decisions' spans in either order. Tracing tools do not mind: they order spans by
        their times. A keep holds for later parts only while the trace is among the last MAX_KEPT kept traces.
        """
        span_id = span.context.span_id
        with self.lock:
            group = self.roots.pop(span_id, span_id)
            self.held.setdefault(group, []).append(span)
            now = span.end_time or 0
            due = [waiting for waiting, spans in self.held.items() if now - (spans[0].end_time or now) > MAX_HOLD_NS]
            if group == span_id and group not in due:
                due.append(group)
            out = self.decide(due)
        for kept_span in out:
            self.inner.on_end(kept_span)

    def decide_all(self) -> None:
        """Decide every held group, and pass the kept spans on, so no span waiting here is lost. A span that ends
        while the provider is shutting down can still be lost: it may be decided just before this runs and reach the
        inner processor after its shutdown, which drops it, as the SDK's processors drop any span that reaches them
        after shutdown. So shut the provider down after the work has stopped. Given: nothing to write."""
        with self.lock:
            out = self.decide(list(self.held))
        for kept_span in out:
            self.inner.on_end(kept_span)

    def shutdown(self) -> None:
        """Decide every held group, then shut the inner processor down. Given: nothing to write."""
        self.decide_all()
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Decide every held group, then flush the inner processor. Given: nothing to write."""
        self.decide_all()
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
        print("Nothing is sent anywhere: set OTEL_EXPORTER_OTLP_TRACES_ENDPOINT to send to Langfuse.")
    else:
        print(f"Sending the kept traces to {endpoint}.")
    # Shutting down exports what is still waiting (a batch processor's queue) before the process ends.
    provider.shutdown()
