"""Tests for step 4.5. Spans go to an InMemorySpanExporter, and the OTLP exporter sends through a fake HTTP session
that keeps each request instead of sending it: no network and no Langfuse."""

import requests
from opentelemetry import trace
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanContext, Status, StatusCode, TraceFlags
from requests.adapters import BaseAdapter
from requests.models import Response

from main import keep, langfuse_exporter, request_trace, tracer_provider

LANGFUSE = "http://localhost:3000/api/public/otel/v1/traces"
HEADERS = (
    "Authorization=Bearer%20sk-lf-test-0000,langfuse-project-id=acme-booking-reader,x-langfuse-ingestion-version=4"
)


def span(trace_id, status=StatusCode.UNSET, **attributes):
    context = SpanContext(trace_id=trace_id, span_id=1, is_remote=False, trace_flags=TraceFlags(TraceFlags.SAMPLED))
    return ReadableSpan("span", context=context, attributes=attributes, status=Status(status))


def provider(rate):
    exporter = InMemorySpanExporter()
    return tracer_provider(exporter, rate).get_tracer("test"), exporter


def roots(exporter):
    return [item for item in exporter.get_finished_spans() if item.parent is None]


# keep


def test_an_error_anywhere_keeps_the_trace_at_any_rate():
    assert keep([span(2**63), span(2**63, StatusCode.ERROR)], rate=0)


def test_a_hand_over_keeps_the_trace_at_any_rate():
    assert keep([span(2**63, **{"acme.booking.outcome": "hand-over"})], rate=0)


def test_the_rest_are_kept_by_the_low_64_bits_of_the_trace_id():
    low, middle, high = 0, 2**62, 2**64 - 1
    assert keep([span(low)], rate=0.1)
    assert not keep([span(middle)], rate=0.1)
    assert keep([span(middle)], rate=0.3)
    assert not keep([span(high)], rate=0.99)
    # The high 64 bits do not count.
    assert keep([span((2**64 - 1) << 64)], rate=0.1)


def test_a_rate_of_zero_keeps_none_of_the_rest_and_one_keeps_them_all():
    assert not keep([span(0)], rate=0)
    assert keep([span(2**64 - 1)], rate=1)


def test_a_booked_outcome_does_not_keep_a_trace():
    assert not keep([span(2**63, **{"acme.booking.outcome": "booked"})], rate=0.1)


# TailSampler, through tracer_provider


def test_every_error_trace_is_exported_even_when_none_of_the_rest_are():
    tracer, exporter = provider(rate=0)
    for _ in range(20):
        request_trace(tracer, "booked")
    request_trace(tracer, "booked", failed=True)
    request_trace(tracer, "hand-over")
    assert sorted(root.attributes["acme.booking.outcome"] for root in roots(exporter)) == ["booked", "hand-over"]
    assert len(exporter.get_finished_spans()) == 4


def test_a_kept_trace_is_exported_whole_in_the_order_its_spans_ended():
    tracer, exporter = provider(rate=1)
    request_trace(tracer, "booked")
    assert [item.name for item in exporter.get_finished_spans()] == ["read booking", "booking request"]


def test_nothing_is_exported_before_the_root_span_ends():
    tracer, exporter = provider(rate=1)
    with tracer.start_as_current_span("booking request"):
        with tracer.start_as_current_span("read booking"):
            pass
        assert exporter.get_finished_spans() == ()
    assert len(exporter.get_finished_spans()) == 2


def test_a_span_that_ends_after_its_root_follows_the_decision():
    for rate, expected in ((1, ["booking request", "late"]), (0, [])):
        tracer, exporter = provider(rate)
        root = tracer.start_span("booking request")
        late = tracer.start_span("late", context=trace.set_span_in_context(root))
        root.end()
        late.end()
        assert [item.name for item in exporter.get_finished_spans()] == expected


def test_a_dropped_trace_leaves_nothing_held():
    exporter = InMemorySpanExporter()
    tracer_provider_ = tracer_provider(exporter, rate=0)
    request_trace(tracer_provider_.get_tracer("test"), "booked")
    [sampler] = tracer_provider_._active_span_processor._span_processors
    assert sampler.held == {}
    assert exporter.get_finished_spans() == ()


def test_a_span_continuing_a_remote_trace_is_this_processs_root():
    tracer, exporter = provider(rate=0)
    remote = SpanContext(trace_id=2**63, span_id=7, is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))
    context = trace.set_span_in_context(trace.NonRecordingSpan(remote))
    with tracer.start_as_current_span("process booking", context=context) as worker:
        worker.set_attribute("acme.booking.outcome", "hand-over")
    assert [item.name for item in exporter.get_finished_spans()] == ["process booking"]


def test_traces_are_decided_one_by_one():
    tracer, exporter = provider(rate=0)
    with tracer.start_as_current_span("first") as first:
        first.set_attribute("acme.booking.outcome", "hand-over")
    with tracer.start_as_current_span("second") as second:
        second.set_attribute("acme.booking.outcome", "booked")
    assert [item.name for item in exporter.get_finished_spans()] == ["first"]


def test_every_span_is_recorded_so_the_decision_can_wait_for_the_end():
    tracer, _ = provider(rate=0)
    with tracer.start_as_current_span("booking request") as root:
        assert root.is_recording()


# langfuse_exporter


class Recording(BaseAdapter):
    """A fake HTTP connection: it keeps each request and answers 200, and sends nothing."""

    def __init__(self):
        super().__init__()
        self.sent = []

    def send(self, request, **kwargs):
        self.sent.append(request)
        response = Response()
        response.status_code, response._content, response.request, response.url = 200, b"", request, request.url
        return response

    def close(self):
        pass


def fake_session():
    session, adapter = requests.Session(), Recording()
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session, adapter


def test_the_exporter_sends_to_the_endpoint_and_with_the_key_in_the_environment(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", LANGFUSE)
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_HEADERS", HEADERS)
    session, adapter = fake_session()
    tracer = tracer_provider(langfuse_exporter(session), rate=0).get_tracer("test")
    request_trace(tracer, "hand-over")
    # SimpleSpanProcessor exports each span on its own: one request per span, in the order they ended.
    names = []
    for sent in adapter.sent:
        assert sent.method == "POST" and sent.url == LANGFUSE
        assert sent.headers["Authorization"] == "Bearer sk-lf-test-0000"
        assert sent.headers["langfuse-project-id"] == "acme-booking-reader"
        assert sent.headers["Content-Type"] == "application/x-protobuf"
        body = ExportTraceServiceRequest()
        body.ParseFromString(sent.body)
        [resource_spans] = body.resource_spans
        names += [item.name for item in resource_spans.scope_spans[0].spans]
        service = {item.key: item.value.string_value for item in resource_spans.resource.attributes}["service.name"]
        assert service == "booking-reader"
    assert names == ["read booking", "booking request"]


def test_another_environment_sends_elsewhere_with_its_own_key(monkeypatch):
    monkeypatch.setenv(
        "OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", "https://langfuse.acme-logistics.example/api/public/otel/v1/traces"
    )
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_HEADERS", "Authorization=Bearer%20sk-lf-staging-0000")
    session, adapter = fake_session()
    exporter = langfuse_exporter(session)
    provider_ = TracerProvider()
    provider_.add_span_processor(SimpleSpanProcessor(exporter))
    with provider_.get_tracer("test").start_as_current_span("one"):
        pass
    [sent] = adapter.sent
    assert sent.url == "https://langfuse.acme-logistics.example/api/public/otel/v1/traces"
    assert sent.headers["Authorization"] == "Bearer sk-lf-staging-0000"


def test_dropped_traces_are_never_sent(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", LANGFUSE)
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_HEADERS", HEADERS)
    session, adapter = fake_session()
    tracer = tracer_provider(langfuse_exporter(session), rate=0).get_tracer("test")
    request_trace(tracer, "booked")
    assert adapter.sent == []
