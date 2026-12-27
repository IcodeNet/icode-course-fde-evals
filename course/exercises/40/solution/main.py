"""Step 4.1: a trace of every booking request, with spans from the OpenTelemetry SDK, tested in memory.

The booking reader reads a delivery request and either books it or hands it over to a planner. Each request becomes
one trace: a span for the request, a span for the model call and a span for the booking. Nothing calls a model: the
reader's answers are recorded in replies.json, and the spans go to an InMemorySpanExporter that the tests read, so no
span leaves this computer. Every request is invented. Run it with `python main.py`: it handles the five requests in
requests.jsonl and prints each trace as a tree.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Literal

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Status, StatusCode, Tracer
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# The name every span of this service carries, so a tracing tool can tell the booking reader from other services.
SERVICE = "booking-reader"
# Step 3.3's rule in code: legal documents go to a planner before the model is asked. It knows these words only.
LEGAL = re.compile(r"\b(court|legal|solicitors?|tribunal)\b", re.IGNORECASE)


class Request(BaseModel):
    """One delivery request as it reaches the booking reader. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    channel: Literal["email", "portal", "whatsapp"]
    text: str


class Booking(BaseModel):
    """What the booking reader decided: a booking with its postcode and window, or a hand-over to a planner. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal["booked", "hand-over"]
    postcode: str | None = None
    window_start: str | None = None
    window_end: str | None = None


HAND_OVER = Booking(outcome="hand-over")


class ReaderError(Exception):
    """The model call failed: no answer in time, or an answer that is not a booking. Given."""


Reader = Callable[[Request], Booking]


def load_requests() -> list[Request]:
    """The requests in requests.jsonl. Given: nothing to write."""
    lines = (HERE / "requests.jsonl").read_text(encoding="utf-8").splitlines()
    return [Request.model_validate_json(line) for line in lines if line.strip()]


def recorded_reader() -> Reader:
    """The booking reader's model call, played from replies.json: the recorded answer for the request's id, or
    ReaderError when the recording is a failure. Given: nothing to write."""
    replies = json.loads((HERE / "replies.json").read_text(encoding="utf-8"))

    def read(request: Request) -> Booking:
        reply = replies[request.id]
        if "error" in reply:
            raise ReaderError(reply["error"])
        return Booking.model_validate(reply)

    return read


def tracer_provider(exporter: SpanExporter) -> TracerProvider:
    """A tracer provider for the booking reader.

    - Its resource names the service: {"service.name": SERVICE}, made with Resource.create.
    - Every span goes to `exporter` the moment it ends, through a SimpleSpanProcessor. (A BatchSpanProcessor, used in
      production, sends spans later in batches, so a test that reads the exporter straight away would find nothing.)
    """
    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider


def handle(request: Request, tracer: Tracer, reader: Reader) -> Booking:
    """Handle one request, with one span for each thing that happened, and return the booking.

    - A span "booking request" around everything, with the attributes "acme.request.id" and "acme.request.channel".
    - When LEGAL finds a word in the text: an event "legal documents" on that span, and a hand-over, with no model
      call.
    - Otherwise a child span "read booking" around the reader's call. When the reader raises ReaderError, that span
      records the exception (record_exception) and its status is set to ERROR with the error's message, and the
      request is handed over. The error is caught inside the span, so OpenTelemetry does not see it leave the span
      and sets nothing by itself.
    - When the booking is "booked": a child span "book delivery" with the attribute "acme.booking.postcode".
    - On the "booking request" span: "acme.booking.outcome", and for a hand-over "acme.handover.reason", one of
      "legal documents", "reader failed" or "the reader handed over".

    Every span is started with `with tracer.start_as_current_span(...)`, which ends it when the block ends, whatever
    happens, and makes it the parent of the spans started inside the block.
    """
    with tracer.start_as_current_span("booking request") as root:
        root.set_attribute("acme.request.id", request.id)
        root.set_attribute("acme.request.channel", request.channel)
        if LEGAL.search(request.text):
            root.add_event("legal documents")
            booking, reason = HAND_OVER, "legal documents"
        else:
            reason = "the reader handed over"
            with tracer.start_as_current_span("read booking") as call:
                try:
                    booking = reader(request)
                except ReaderError as error:
                    call.record_exception(error)
                    call.set_status(Status(StatusCode.ERROR, str(error)))
                    booking, reason = HAND_OVER, "reader failed"
            if booking.outcome == "booked":
                with tracer.start_as_current_span("book delivery") as book:
                    book.set_attribute("acme.booking.postcode", booking.postcode or "")
        root.set_attribute("acme.booking.outcome", booking.outcome)
        if booking.outcome == "hand-over":
            root.set_attribute("acme.handover.reason", reason)
        return booking


def tree(spans: tuple[ReadableSpan, ...]) -> list[str]:
    """One trace as indented lines, parents before children, for reading. Given: nothing to write."""
    children: dict[int | None, list[ReadableSpan]] = {}
    for span in spans:
        children.setdefault(span.parent.span_id if span.parent else None, []).append(span)
    lines: list[str] = []

    def walk(parent: int | None, depth: int) -> None:
        for span in sorted(children.get(parent, []), key=lambda item: item.start_time or 0):
            status = " (error)" if span.status.status_code is StatusCode.ERROR else ""
            events = "".join(f" [event: {event.name}]" for event in span.events)
            lines.append(f"{'  ' * depth}{span.name}{status}{events}")
            walk(span.context.span_id, depth + 1)

    walk(None, 0)
    return lines


if __name__ == "__main__":
    exporter = InMemorySpanExporter()
    tracer = tracer_provider(exporter).get_tracer("booking-reader")
    reader = recorded_reader()
    for request in load_requests():
        booking = handle(request, tracer, reader)
        print(f"{request.id}: {booking.outcome}")
        for line in tree(exporter.get_finished_spans()):
            print(f"  {line}")
        exporter.clear()
