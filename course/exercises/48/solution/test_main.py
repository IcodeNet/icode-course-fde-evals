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

import main
from main import MAX_HOLD_NS, keep, langfuse_exporter, redact_value, request_trace, tracer_provider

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
    assert sampler_of(tracer_provider_).held == {}
    assert exporter.get_finished_spans() == ()


def test_a_span_continuing_a_remote_trace_is_this_processs_root():
    tracer, exporter = provider(rate=0)
    remote = SpanContext(trace_id=2**63, span_id=7, is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))
    context = trace.set_span_in_context(trace.NonRecordingSpan(remote))
    with tracer.start_as_current_span("process booking", context=context) as worker:
        worker.set_attribute("acme.booking.outcome", "hand-over")
    assert [item.name for item in exporter.get_finished_spans()] == ["process booking"]


def remote_context(trace_id, span_id):
    remote = SpanContext(trace_id=trace_id, span_id=span_id, is_remote=True, trace_flags=TraceFlags(TraceFlags.SAMPLED))
    return trace.set_span_in_context(trace.NonRecordingSpan(remote))


def test_a_hand_over_in_a_second_local_root_of_a_dropped_trace_is_kept():
    # Step 4.3's shape in one process: the service's span and the worker's span both continue the caller's trace.
    tracer, exporter = provider(rate=0)
    caller = 2**63 + 5
    with tracer.start_as_current_span("POST /bookings", context=remote_context(caller, 1)):
        pass
    with tracer.start_as_current_span("process booking", context=remote_context(caller, 2)) as worker:
        with tracer.start_as_current_span("read booking"):
            pass
        worker.set_attribute("acme.booking.outcome", "hand-over")
    assert [item.name for item in exporter.get_finished_spans()] == ["read booking", "process booking"]


def test_a_later_part_of_a_trace_with_a_kept_part_is_kept_whole():
    tracer, exporter = provider(rate=0)
    caller = 2**63 + 6
    with tracer.start_as_current_span("process booking", context=remote_context(caller, 1)) as first:
        first.set_attribute("acme.booking.outcome", "hand-over")
    with tracer.start_as_current_span("retry", context=remote_context(caller, 2)):
        pass
    assert [item.name for item in exporter.get_finished_spans()] == ["process booking", "retry"]


def test_a_child_that_fails_after_its_dropped_root_is_still_kept():
    tracer, exporter = provider(rate=0)
    root = tracer.start_span("booking request")
    late = tracer.start_span("send confirmation", context=trace.set_span_in_context(root))
    ordinary = tracer.start_span("log", context=trace.set_span_in_context(root))
    root.end()
    ordinary.end()
    late.set_status(Status(StatusCode.ERROR, "the mail server refused it"))
    late.end()
    assert [item.name for item in exporter.get_finished_spans()] == ["send confirmation"]


def test_spans_whose_root_never_ends_are_decided_after_the_time_limit():
    tracer, exporter = provider(rate=1)
    root = tracer.start_span("booking request")
    child = tracer.start_span("read booking", context=trace.set_span_in_context(root))
    child.end(end_time=1_000)
    assert exporter.get_finished_spans() == ()
    other = tracer.start_span("another request")
    other.end(end_time=1_000 + MAX_HOLD_NS + 1)
    assert [item.name for item in exporter.get_finished_spans()] == ["read booking", "another request"]


def test_the_time_limit_is_not_reached_at_exactly_max_hold():
    tracer, exporter = provider(rate=1)
    root = tracer.start_span("booking request")
    child = tracer.start_span("read booking", context=trace.set_span_in_context(root))
    child.end(end_time=1_000)
    tracer.start_span("another request").end(end_time=1_000 + MAX_HOLD_NS)
    assert [item.name for item in exporter.get_finished_spans()] == ["another request"]


def test_two_open_requests_wait_for_their_own_roots():
    tracer, exporter = provider(rate=1)
    first = tracer.start_span("first request")
    second = tracer.start_span("second request")
    tracer.start_span("first call", context=trace.set_span_in_context(first)).end()
    tracer.start_span("second call", context=trace.set_span_in_context(second)).end()
    assert exporter.get_finished_spans() == ()
    first.end()
    assert [item.name for item in exporter.get_finished_spans()] == ["first call", "first request"]


def sampler_of(provider_):
    [sampler] = provider_._active_span_processor._span_processors
    return sampler


def test_kept_traces_are_forgotten_oldest_first_past_the_limit(monkeypatch):
    monkeypatch.setattr(main, "MAX_KEPT", 3)
    exporter = InMemorySpanExporter()
    provider_ = tracer_provider(exporter, rate=0)
    tracer = provider_.get_tracer("test")
    for _ in range(5):
        request_trace(tracer, "hand-over")
    sampler = sampler_of(provider_)
    traces = [root.context.trace_id for root in roots(exporter)]
    assert list(sampler.kept_traces) == traces[-3:]
    assert sampler.held == {} and sampler.roots == {}


def test_a_keep_holds_for_later_parts_only_while_the_trace_is_remembered(monkeypatch):
    monkeypatch.setattr(main, "MAX_KEPT", 1)
    tracer, exporter = provider(rate=0)
    root = tracer.start_span("booking request")
    late = tracer.start_span("send confirmation", context=trace.set_span_in_context(root))
    root.set_attribute("acme.booking.outcome", "hand-over")
    root.end()
    request_trace(tracer, "hand-over")  # a second kept trace pushes the first out of kept_traces
    late.end()
    names = [item.name for item in exporter.get_finished_spans()]
    assert names[0] == "booking request" and "send confirmation" not in names


def test_spans_started_and_never_ended_are_forgotten_past_the_limit(monkeypatch):
    monkeypatch.setattr(main, "MAX_OPEN", 5)
    provider_ = tracer_provider(InMemorySpanExporter(), rate=0)
    tracer = provider_.get_tracer("test")
    started = [tracer.start_span(f"never ended {number}") for number in range(20)]
    assert list(sampler_of(provider_).roots) == [span.get_span_context().span_id for span in started[-5:]]


def test_an_error_whose_root_never_ends_is_exported_by_a_flush():
    for finish in ("force_flush", "shutdown"):
        exporter = InMemorySpanExporter()
        provider_ = tracer_provider(exporter, rate=0)
        tracer = provider_.get_tracer("test")
        root = tracer.start_span("stuck job")
        child = tracer.start_span("read booking", context=trace.set_span_in_context(root))
        child.set_status(Status(StatusCode.ERROR, "the model did not answer"))
        child.end()
        assert exporter.get_finished_spans() == ()
        getattr(provider_, finish)()
        assert [item.name for item in exporter.get_finished_spans()] == ["read booking"], finish
        assert sampler_of(provider_).held == {}


def test_a_flush_drops_ordinary_waiting_spans_by_rate():
    exporter = InMemorySpanExporter()
    provider_ = tracer_provider(exporter, rate=0)
    tracer = provider_.get_tracer("test")
    root = tracer.start_span("stuck job")
    tracer.start_span("log", context=trace.set_span_in_context(root)).end()
    provider_.force_flush()
    assert exporter.get_finished_spans() == () and sampler_of(provider_).held == {}


class CountingProcessor(SimpleSpanProcessor):
    """The processor TailSampler wraps, counting the flushes and shutdowns that reach it."""

    def __init__(self):
        super().__init__(InMemorySpanExporter())
        self.flushes = 0
        self.shutdowns = 0

    def force_flush(self, timeout_millis=30000):
        self.flushes += 1
        return super().force_flush(timeout_millis)

    def shutdown(self):
        self.shutdowns += 1
        super().shutdown()


def test_a_flush_and_a_shutdown_reach_the_processor_it_wraps():
    # With a BatchSpanProcessor inside, a flush that stopped at the sampler would leave the batch queue unsent.
    inner = CountingProcessor()
    sampler = main.TailSampler(inner, rate=0)
    assert sampler.force_flush() is True and inner.flushes == 1
    sampler.shutdown()
    assert inner.shutdowns == 1


def test_a_group_whose_own_spans_keep_ending_is_decided_after_the_time_limit():
    tracer, exporter = provider(rate=0)
    root = tracer.start_span("stuck job")
    context = trace.set_span_in_context(root)
    first = tracer.start_span("read booking", context=context)
    first.set_status(Status(StatusCode.ERROR, "the model did not answer"))
    first.end(end_time=1_000)
    tracer.start_span("retry", context=context).end(end_time=1_000 + MAX_HOLD_NS // 2)
    assert exporter.get_finished_spans() == ()
    tracer.start_span("retry again", context=context).end(end_time=1_000 + MAX_HOLD_NS + 1)
    assert [item.name for item in exporter.get_finished_spans()] == ["read booking", "retry", "retry again"]


def test_a_late_error_long_after_its_root_was_dropped_is_exported(monkeypatch):
    monkeypatch.setattr(main, "MAX_KEPT", 1)
    tracer, exporter = provider(rate=0)
    root = tracer.start_span("booking request")
    late = tracer.start_span("send confirmation", context=trace.set_span_in_context(root))
    root.end()
    for _ in range(5):
        request_trace(tracer, "hand-over")
    late.set_status(Status(StatusCode.ERROR, "the mail server refused it"))
    late.end()
    assert exporter.get_finished_spans()[-1].name == "send confirmation"


def test_a_late_span_of_a_trace_kept_by_another_local_root_is_kept():
    tracer, exporter = provider(rate=0)
    caller = 2**63 + 9
    service = tracer.start_span("POST /bookings", context=remote_context(caller, 1))
    audit = tracer.start_span("write audit log", context=trace.set_span_in_context(service))
    service.end()
    with tracer.start_as_current_span("process booking", context=remote_context(caller, 2)) as worker:
        worker.set_attribute("acme.booking.outcome", "hand-over")
    audit.end()
    assert [item.name for item in exporter.get_finished_spans()] == ["process booking", "write audit log"]


def test_nothing_personal_is_sent_to_langfuse(monkeypatch):
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT", LANGFUSE)
    monkeypatch.setenv("OTEL_EXPORTER_OTLP_TRACES_HEADERS", HEADERS)
    session, adapter = fake_session()
    tracer = tracer_provider(langfuse_exporter(session), rate=0).get_tracer("test")
    request_trace(tracer, "hand-over")
    bodies = b"".join(sent.body for sent in adapter.sent)
    assert b"[phone]" in bodies
    assert b"07700" not in bodies and b"900123" not in bodies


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


def test_the_given_redaction_matches_step_4_4():
    # The same UK phone pattern as step 4.4: dashes, brackets and landlines are replaced, and dates are kept.
    text = "call 07700-900123 or 024 7600 1234 on 05.01.2027 09"
    assert redact_value(text) == "call [phone] or [phone] on 05.01.2027 09"


def test_the_given_redaction_finds_a_number_right_after_another():
    assert redact_value("call 07700 900123 / 024 7600 1234") == "call [phone] / [phone]"
