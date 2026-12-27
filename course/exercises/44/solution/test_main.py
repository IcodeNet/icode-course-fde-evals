"""Tests for step 4.3. The service runs in memory through FastAPI's TestClient, the queue is a list, and the spans go
to an InMemorySpanExporter: no network and no broker."""

import json
import re

from fastapi.testclient import TestClient
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, get_current_span

from main import Incoming, enqueue, incoming_context, make_app, work

# Two callers' trace contexts: version 00, a trace id, the caller's span id, and the flags 01 (sampled).
CALLER_A = "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
CALLER_B = "00-0af7651916cd43dd8448eb211c80319c-b7ad6b7169203331-01"
TRACEPARENT = re.compile(r"00-[0-9a-f]{32}-[0-9a-f]{16}-[0-9a-f]{2}")


def service():
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("test")
    queue = []
    return TestClient(make_app(tracer, queue)), queue, tracer, exporter


def post(client, request_id, traceparent=None):
    headers = {"traceparent": traceparent} if traceparent else {}
    reply = client.post("/bookings", json={"id": request_id, "text": "Three pallets."}, headers=headers)
    assert reply.status_code == 202


def spans_by(exporter, name):
    return [span for span in exporter.get_finished_spans() if span.name == name]


def trace_of(span):
    return f"{span.context.trace_id:032x}"


# incoming_context


def test_the_callers_trace_context_is_read_from_its_traceparent_header():
    span = get_current_span(incoming_context({"traceparent": CALLER_A}))
    assert f"{span.get_span_context().trace_id:032x}" == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert f"{span.get_span_context().span_id:016x}" == "00f067aa0ba902b7"
    assert span.get_span_context().is_remote


def test_no_header_or_a_broken_one_gives_no_trace_to_continue():
    for headers in ({}, {"traceparent": "not-a-trace"}):
        assert not get_current_span(incoming_context(headers)).get_span_context().is_valid


def test_the_service_span_continues_the_callers_trace():
    client, _, _, exporter = service()
    post(client, "REQ-1040", CALLER_A)
    [server] = spans_by(exporter, "POST /bookings")
    assert server.kind is SpanKind.SERVER
    assert trace_of(server) == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert f"{server.parent.span_id:016x}" == "00f067aa0ba902b7"


def test_a_request_with_no_trace_context_starts_a_new_trace():
    client, _, _, exporter = service()
    post(client, "REQ-1040")
    [server] = spans_by(exporter, "POST /bookings")
    assert server.parent is None


# enqueue


def test_the_message_carries_the_current_spans_traceparent_and_nothing_else():
    _, _, tracer, _ = service()
    queue = []
    with tracer.start_as_current_span("sender") as span:
        enqueue(queue, Incoming(id="REQ-1040", text="Three pallets."))
    [message] = queue
    context = span.get_span_context()
    assert message == {
        "id": "REQ-1040",
        "text": "Three pallets.",
        "headers": {"traceparent": f"00-{context.trace_id:032x}-{context.span_id:016x}-{context.trace_flags:02x}"},
    }
    assert json.loads(json.dumps(message)) == message


def test_the_service_puts_the_service_spans_context_on_the_queue():
    client, queue, _, exporter = service()
    post(client, "REQ-1040", CALLER_A)
    [server] = spans_by(exporter, "POST /bookings")
    [message] = queue
    assert TRACEPARENT.fullmatch(message["headers"]["traceparent"])
    assert message["headers"]["traceparent"].split("-")[1:3] == [trace_of(server), f"{server.context.span_id:016x}"]


# work


def test_the_worker_continues_the_trace_under_the_service_span():
    client, queue, tracer, exporter = service()
    post(client, "REQ-1040", CALLER_A)
    assert work(queue, tracer, lambda message: f"booked {message['id']}") == ["booked REQ-1040"]
    assert queue == []
    [server] = spans_by(exporter, "POST /bookings")
    [worker] = spans_by(exporter, "process booking")
    assert worker.kind is SpanKind.CONSUMER
    assert trace_of(worker) == trace_of(server) == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert worker.parent.span_id == server.context.span_id
    assert worker.attributes["acme.request.id"] == "REQ-1040"


def test_each_message_continues_its_own_trace():
    client, queue, tracer, exporter = service()
    post(client, "REQ-1040", CALLER_A)
    post(client, "REQ-1041", CALLER_B)
    work(queue, tracer, lambda message: "booked")
    workers = {span.attributes["acme.request.id"]: span for span in spans_by(exporter, "process booking")}
    assert trace_of(workers["REQ-1040"]) == "4bf92f3577b34da6a3ce929d0e0e4736"
    assert trace_of(workers["REQ-1041"]) == "0af7651916cd43dd8448eb211c80319c"


def test_the_handler_runs_inside_the_worker_span():
    client, queue, tracer, exporter = service()
    post(client, "REQ-1040", CALLER_A)

    def handle(message):
        with tracer.start_as_current_span("read booking"):
            return "booked"

    work(queue, tracer, handle)
    [worker] = spans_by(exporter, "process booking")
    [read] = spans_by(exporter, "read booking")
    assert read.parent.span_id == worker.context.span_id


def test_a_message_with_no_headers_is_still_handled_in_a_new_trace():
    _, _, tracer, exporter = service()
    queue = [{"id": "REQ-1042", "text": "Lease papers."}]
    assert work(queue, tracer, lambda message: "hand-over") == ["hand-over"]
    [worker] = spans_by(exporter, "process booking")
    assert worker.parent is None


def test_the_worker_handles_messages_in_the_order_they_arrived():
    client, queue, tracer, _ = service()
    for request_id in ("REQ-1040", "REQ-1041", "REQ-1042"):
        post(client, request_id, CALLER_A)
    assert work(queue, tracer, lambda message: message["id"]) == ["REQ-1040", "REQ-1041", "REQ-1042"]
