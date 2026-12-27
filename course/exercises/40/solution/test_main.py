"""Tests for step 4.1. Every span goes to an InMemorySpanExporter: no network, no model and no tracing server."""

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import StatusCode

from main import (
    HAND_OVER,
    SERVICE,
    Booking,
    ReaderError,
    Request,
    handle,
    load_requests,
    recorded_reader,
    tracer_provider,
    tree,
)

BOOKED = Booking(outcome="booked", postcode="LE10 3JA", window_start="2027-01-18T08:00:00Z")


def request(text="Three pallets to LE10 3JA on Monday 18 January, 8 to 11.", channel="email"):
    return Request(id="REQ-9001", channel=channel, text=text)


def run(item, reader):
    exporter = InMemorySpanExporter()
    tracer = tracer_provider(exporter).get_tracer("test")
    booking = handle(item, tracer, reader)
    return booking, {span.name: span for span in exporter.get_finished_spans()}, exporter


def answers(booking):
    return lambda _request: booking


def fails(message):
    def read(_request):
        raise ReaderError(message)

    return read


# tracer_provider


def test_every_span_names_the_service():
    _, spans, _ = run(request(), answers(BOOKED))
    assert {span.resource.attributes["service.name"] for span in spans.values()} == {SERVICE}


def test_each_span_reaches_the_exporter_as_soon_as_it_ends():
    exporter = InMemorySpanExporter()
    tracer = tracer_provider(exporter).get_tracer("test")
    with tracer.start_as_current_span("one"):
        pass
    assert [span.name for span in exporter.get_finished_spans()] == ["one"]


# handle: a booking


def test_a_booking_is_one_trace_of_three_spans_under_the_request():
    booking, spans, _ = run(request(), answers(BOOKED))
    assert booking == BOOKED
    assert set(spans) == {"booking request", "read booking", "book delivery"}
    root = spans["booking request"]
    assert root.parent is None
    for name in ("read booking", "book delivery"):
        assert spans[name].parent.span_id == root.context.span_id
        assert spans[name].context.trace_id == root.context.trace_id


def test_the_request_span_carries_the_request_and_the_outcome():
    _, spans, _ = run(request(channel="portal"), answers(BOOKED))
    attributes = dict(spans["booking request"].attributes)
    assert attributes == {
        "acme.request.id": "REQ-9001",
        "acme.request.channel": "portal",
        "acme.booking.outcome": "booked",
    }


def test_the_booking_span_carries_the_postcode():
    _, spans, _ = run(request(), answers(BOOKED))
    assert dict(spans["book delivery"].attributes) == {"acme.booking.postcode": "LE10 3JA"}


def test_the_model_call_ends_before_the_booking_starts():
    _, spans, _ = run(request(), answers(BOOKED))
    assert spans["read booking"].end_time <= spans["book delivery"].start_time


def test_no_span_has_an_error_when_everything_works():
    _, spans, _ = run(request(), answers(BOOKED))
    assert {span.status.status_code for span in spans.values()} == {StatusCode.UNSET}


# handle: hand-overs


@pytest.mark.parametrize("word", ["Court", "legal", "solicitor", "Tribunal"])
def test_legal_documents_are_handed_over_before_the_model_is_asked(word):
    def never(_request):
        raise AssertionError("the model was asked")

    booking, spans, _ = run(request(text=f"{word} papers for DE1 3AA by noon."), never)
    assert booking == HAND_OVER
    assert list(spans) == ["booking request"]
    root = spans["booking request"]
    assert [event.name for event in root.events] == ["legal documents"]
    assert root.attributes["acme.booking.outcome"] == "hand-over"
    assert root.attributes["acme.handover.reason"] == "legal documents"


def test_a_hand_over_from_the_reader_says_so_and_books_nothing():
    booking, spans, _ = run(request(), answers(HAND_OVER))
    assert booking == HAND_OVER
    assert set(spans) == {"booking request", "read booking"}
    assert spans["booking request"].attributes["acme.handover.reason"] == "the reader handed over"


# handle: a failed model call


def test_a_failed_call_marks_its_own_span_as_an_error_with_the_message():
    booking, spans, _ = run(request(), fails("no answer within 20 seconds"))
    assert booking == HAND_OVER
    call = spans["read booking"]
    assert call.status.status_code is StatusCode.ERROR
    assert call.status.description == "no answer within 20 seconds"


def test_a_failed_call_records_the_exception_as_an_event():
    _, spans, _ = run(request(), fails("no answer within 20 seconds"))
    [event] = spans["read booking"].events
    assert event.name == "exception"
    assert event.attributes["exception.type"] == "main.ReaderError"
    assert event.attributes["exception.message"] == "no answer within 20 seconds"


def test_a_failed_call_is_handed_over_and_the_request_itself_is_not_an_error():
    _, spans, _ = run(request(), fails("not a booking"))
    assert set(spans) == {"booking request", "read booking"}
    root = spans["booking request"]
    assert root.status.status_code is StatusCode.UNSET
    assert root.attributes["acme.handover.reason"] == "reader failed"
    assert root.attributes["acme.booking.outcome"] == "hand-over"


def test_an_error_that_is_not_a_reader_error_is_not_caught():
    def broken(_request):
        raise KeyError("REQ-9001")

    exporter = InMemorySpanExporter()
    tracer = tracer_provider(exporter).get_tracer("test")
    with pytest.raises(KeyError):
        handle(request(), tracer, broken)
    # The spans still end, and OpenTelemetry marks each one the error left as an error.
    spans = {span.name: span for span in exporter.get_finished_spans()}
    assert set(spans) == {"booking request", "read booking"}
    assert {span.status.status_code for span in spans.values()} == {StatusCode.ERROR}


# The recorded requests


def test_the_recorded_requests_give_the_traces_the_lesson_reads():
    exporter = InMemorySpanExporter()
    tracer = tracer_provider(exporter).get_tracer("test")
    reader = recorded_reader()
    traces = {}
    for item in load_requests():
        handle(item, tracer, reader)
        traces[item.id] = tree(exporter.get_finished_spans())
        exporter.clear()
    assert traces == {
        "REQ-1040": ["booking request", "  read booking", "  book delivery"],
        "REQ-1041": ["booking request [event: legal documents]"],
        # The incident: lease papers for a conveyancer are legal documents, but the rule does not know the word.
        "REQ-1042": ["booking request", "  read booking", "  book delivery"],
        "REQ-1043": ["booking request", "  read booking (error) [event: exception]"],
        "REQ-1044": ["booking request", "  read booking"],
    }
