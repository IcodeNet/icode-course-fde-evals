"""What the lessons of Modules 4 and 6 say about the pinned OpenTelemetry packages, checked against them."""

import inspect
import re
from pathlib import Path

import pytest
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes
from opentelemetry.trace import StatusCode, TraceFlags


def spans(make):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    make(provider.get_tracer("test"))
    return {span.name: span for span in exporter.get_finished_spans()}


class AcmeError(Exception):
    pass


def test_an_exception_that_leaves_a_span_is_recorded_and_sets_its_status():
    def make(tracer):
        with pytest.raises(AcmeError), tracer.start_as_current_span("left"):
            raise AcmeError("boom")

    span = spans(make)["left"]
    assert span.status.status_code is StatusCode.ERROR
    assert [event.name for event in span.events] == ["exception"]
    # The exception event names the type with its module (step 4.1).
    assert span.events[0].attributes["exception.type"].endswith(".AcmeError")


def test_an_exception_caught_inside_a_span_is_neither_recorded_nor_an_error():
    def make(tracer):
        with tracer.start_as_current_span("caught"):
            try:
                raise AcmeError("boom")
            except AcmeError:
                pass

    span = spans(make)["caught"]
    assert span.status.status_code is StatusCode.UNSET and span.events == ()


def test_a_new_trace_is_sampled_and_says_its_trace_id_is_random():
    def make(tracer):
        with tracer.start_as_current_span("root"):
            pass

    flags = spans(make)["root"].context.trace_flags
    # The traceparent flags 03 of step 4.3: sampled (01) and a random trace id (02).
    assert flags == TraceFlags.SAMPLED | TraceFlags.RANDOM_TRACE_ID == 0x03


GEN_AI_SOURCE = Path(inspect.getfile(gen_ai_attributes)).read_text(encoding="utf-8")


def description(name):
    return re.search(rf'^{name}: Final = "[^"]+"\n"""\n(.*?)\n"""', GEN_AI_SOURCE, re.MULTILINE | re.DOTALL).group(1)


@pytest.mark.parametrize(
    "name",
    [
        "GEN_AI_OPERATION_NAME",
        "GEN_AI_PROVIDER_NAME",
        "GEN_AI_REQUEST_MODEL",
        "GEN_AI_RESPONSE_MODEL",
        "GEN_AI_USAGE_INPUT_TOKENS",
        "GEN_AI_USAGE_OUTPUT_TOKENS",
        "GEN_AI_RESPONSE_FINISH_REASONS",
    ],
)
def test_every_gen_ai_name_step_4_2_uses_is_in_development_and_has_moved(name):
    # Step 4.2: the names sit in the _incubating module, and each says it has moved to the GenAI repository.
    assert "_incubating" in gen_ai_attributes.__name__
    assert "Moved to the [OpenTelemetry GenAI semantic conventions repository]" in description(name)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("GEN_AI_SYSTEM", "gen_ai.provider.name"),
        ("GEN_AI_USAGE_PROMPT_TOKENS", "gen_ai.usage.input_tokens"),
        ("GEN_AI_USAGE_COMPLETION_TOKENS", "gen_ai.usage.output_tokens"),
    ],
)
def test_the_old_names_step_4_2_refuses_are_replaced_in_the_pinned_release(old, new):
    assert f"Replaced by `{new}`" in description(old)


def test_no_gen_ai_name_is_stable_in_the_pinned_release():
    import opentelemetry.semconv.attributes as stable

    assert not any("gen_ai" in path.name for path in Path(stable.__file__).parent.iterdir())


def test_the_otlp_exporter_takes_a_requests_session_to_send_with():
    # Step 4.5's tests give it a fake session, so nothing is sent.
    assert "session" in inspect.signature(OTLPSpanExporter).parameters


def test_a_batch_processor_sends_its_spans_when_flushed_and_its_defaults_are_the_ones_step_4_1_gives():
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    exporter = InMemorySpanExporter()
    processor = BatchSpanProcessor(exporter)
    provider = TracerProvider(shutdown_on_exit=False)
    provider.add_span_processor(processor)
    with provider.get_tracer("test").start_as_current_span("queued"):
        pass
    # Only what force_flush guarantees is checked: the batch thread may also send on its own, at any moment.
    assert provider.force_flush()
    assert [span.name for span in exporter.get_finished_spans()] == ["queued"]
    provider.shutdown()

    import opentelemetry.sdk.trace.export as export

    assert (export._DEFAULT_MAX_QUEUE_SIZE, export._DEFAULT_MAX_EXPORT_BATCH_SIZE) == (2048, 512)
    assert export._DEFAULT_SCHEDULE_DELAY_MILLIS == 5000


def test_the_ratio_sampler_reads_the_low_64_bits_of_the_trace_id():
    from opentelemetry.sdk.trace.sampling import TraceIdRatioBased

    assert TraceIdRatioBased.TRACE_ID_LIMIT == (1 << 64) - 1


@pytest.mark.parametrize("batch", [False, True])
def test_the_sdks_processors_drop_a_span_that_reaches_them_after_shutdown(batch):
    # Step 4.5: a span that ends while the provider shuts down can be lost, by any OpenTelemetry processor.
    from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter, SpanExportResult

    class Recording(SpanExporter):
        """Keeps every span it is given, even after shutdown, so only the processor can drop the late span."""

        def __init__(self):
            self.spans = []

        def export(self, spans):
            self.spans.extend(spans)
            return SpanExportResult.SUCCESS

        def shutdown(self):
            pass

    exporter = Recording()
    processor = BatchSpanProcessor(exporter) if batch else SimpleSpanProcessor(exporter)
    provider = TracerProvider(shutdown_on_exit=False)
    early = provider.get_tracer("test").start_span("early")
    early.end()
    processor.on_end(early)  # type: ignore[arg-type]
    span = provider.get_tracer("test").start_span("late")
    processor.shutdown()
    span.end()
    processor.on_end(span)  # type: ignore[arg-type]
    processor.force_flush()
    assert [item.name for item in exporter.spans] == ["early"]


def test_the_pinned_release_names_cache_writes_cache_creation_and_not_yet_cache_write():
    # Step 6.3 reads both names: the pinned package's, which step 4.2 writes, and version 0.1.0 of the GenAI
    # conventions repository's, which renames it to gen_ai.usage.cache_write.input_tokens.
    names = {value for key, value in vars(gen_ai_attributes).items() if key.startswith("GEN_AI_")}
    assert gen_ai_attributes.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS == "gen_ai.usage.cache_creation.input_tokens"
    assert "gen_ai.usage.cache_write.input_tokens" not in names
