"""Step 4.4: no phone number or email address leaves the service in any text a span holds, and no name or message
text leaves in the attributes listed in PERSONAL. Span and event names are fixed strings chosen in code, never
customer data; the patterns are only a safety net for them. The span's resource and instrumentation scope are passed
on as they are: code sets them when the provider and the tracer are made, never a request.

Spans carry what the code puts on them, and code written by anyone puts personal details there: the request's text in
an attribute, a phone number in a hand-over note, an email address in an exception's message. RedactingProcessor sits
between the tracer and the exporter, so every span, whoever made it, is redacted before it can be exported. Every
name, number and address here is invented: the phone numbers are in the range Ofcom keeps for drama, and the email
domains end in .example, which is never a real domain. Run it with `python main.py`.
"""

import re
from collections.abc import Mapping, Sequence

from opentelemetry.context import Context
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import Event, ReadableSpan, Span, SpanProcessor, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes
from opentelemetry.semconv.attributes import exception_attributes
from opentelemetry.trace import Link, Status, StatusCode, Tracer
from opentelemetry.util.types import AttributeValue

# Attributes whose whole value is personal, and the label that replaces it. Free text is replaced whole, because
# patterns find phone numbers and email addresses, never names: the request and a hand-over note; an error's message
# and stack trace, which repeat whatever the error said; a model call's prompt and reply, under the GenAI names
# (gen_ai.prompt and gen_ai.completion are old names, still sent by older code, and Langfuse reads them); and a
# tool call's arguments and result and a retrieval's query and documents, which carry what the customer wrote or
# what was found about them.
# acme.booking.postcode is kept on purpose: planners need the delivery area, and the eval spec of Module 7 records
# that decision with the customer.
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
# A UK mobile or landline number, with or without +44 and spaces: 07700 900123, +44 7700 900123, 0116 496 0123.
PHONE = re.compile(r"(?:\+44\s?|\b0)\d(?:\s?\d){8,9}\b")
# An email address. The look-behind starts a match only at the start of a run of address characters, so a long run
# with no "@" is read once, not once from every position.
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")


def redact_value(text: str) -> str:
    """The text with every phone number replaced by "[phone]" and every email address by "[email]". Emails first, so
    the digits in an address are never read as a phone number."""
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text))


def redact_attributes(attributes: Mapping[str, AttributeValue] | None) -> dict[str, AttributeValue]:
    """A redacted copy of a span's or an event's attributes:

    - a name in PERSONAL: its label, whatever the value;
    - any other string: redact_value(value);
    - a list or tuple of strings: each one through redact_value, as a tuple;
    - anything else (numbers, booleans): unchanged.

    None, for a span or event with no attributes, gives an empty dict.
    """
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
    """Redacts every span before it reaches the processor it wraps, and so the exporter behind that processor."""

    def __init__(self, inner: SpanProcessor) -> None:
        """Given: nothing to write."""
        self.inner = inner

    def on_start(self, span: Span, parent_context: Context | None = None) -> None:
        """Given: nothing to write."""
        self.inner.on_start(span, parent_context)

    def on_end(self, span: ReadableSpan) -> None:
        """Pass a redacted copy of the span to self.inner.on_end, and never the span itself.

        A finished span cannot be changed, so make a new ReadableSpan with everything the span has (context, parent,
        resource, kind, start_time, end_time, instrumentation_scope) and every place that can hold text redacted:

        - its name, through redact_value;
        - its attributes, through redact_attributes;
        - each event: a new Event with its name through redact_value, the same timestamp, and its attributes through
          redact_attributes (an exception event's exception.message and exception.stacktrace are in PERSONAL, so
          they are replaced whole, and exception.type is kept);
        - each link: a new Link to the same span context, with its attributes through redact_attributes;
        - its status: the same status code, and "[text]" as the description when there is one, because a
          description repeats an error's message.
        """
        events = [
            Event(redact_value(event.name), redact_attributes(event.attributes), timestamp=event.timestamp)
            for event in span.events
        ]
        links = [Link(link.context, redact_attributes(link.attributes)) for link in span.links]
        status = Status(span.status.status_code, "[text]" if span.status.description else None)
        copy = ReadableSpan(
            name=redact_value(span.name),
            context=span.context,
            parent=span.parent,
            resource=span.resource,
            attributes=redact_attributes(span.attributes),
            events=events,
            links=links,
            kind=span.kind,
            status=status,
            start_time=span.start_time,
            end_time=span.end_time,
            instrumentation_scope=span.instrumentation_scope,
        )
        self.inner.on_end(copy)

    def shutdown(self) -> None:
        """Given: nothing to write."""
        self.inner.shutdown()

    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Given: nothing to write."""
        return self.inner.force_flush(timeout_millis)


# The only span and event names the booking reader's code uses: fixed strings, never customer data. A test checks
# that handle uses no other; spans from libraries are checked in code review, because their names cannot be known
# in advance.
SPAN_NAMES = frozenset({"booking request", "read booking"})
EVENT_NAMES = frozenset({"handed over", "contact", "exception"})


def tracer_provider(exporter: SpanExporter) -> TracerProvider:
    """The booking reader's tracer provider: every span goes through RedactingProcessor and only then to the
    exporter. It is the provider's only processor, so no path reaches the exporter without redaction. Given."""
    provider = TracerProvider(resource=Resource.create({"service.name": "booking-reader"}))
    provider.add_span_processor(RedactingProcessor(SimpleSpanProcessor(exporter)))
    return provider


def handle(tracer: Tracer) -> None:
    """A hand-over with personal details in every place a span can hold them. Given: nothing to write."""
    with tracer.start_as_current_span("booking request") as root:
        root.set_attribute("acme.request.id", "REQ-1045")
        root.set_attribute("acme.contact.name", "Priya Shah")
        root.set_attribute("acme.contact.phone", "07700 900123")
        root.set_attribute("acme.request.text", "Priya here, 6 pallets to LE10 3JA, call me on 07700 900123")
        root.add_event("handed over", {"acme.handover.note": "No window given. Call Priya on +44 7700 900123."})
        root.add_event("contact", {"acme.contact.channel": "whatsapp", "acme.contact.reply_to": "+44 7700 900123"})
        with tracer.start_as_current_span("read booking") as call:
            error = ValueError("no booking in the reply to priya.shah@acme-tiles.example")
            call.record_exception(error)
            call.set_status(Status(StatusCode.ERROR, f"reader failed for 07700 900123: {error}"))


if __name__ == "__main__":
    exporter = InMemorySpanExporter()
    handle(tracer_provider(exporter).get_tracer("booking-reader"))
    for span in exporter.get_finished_spans():
        print(span.name, dict(span.attributes or {}), span.status.description or "")
        for event in span.events:
            print(f"  event {event.name}:", {name: value for name, value in (event.attributes or {}).items()})
