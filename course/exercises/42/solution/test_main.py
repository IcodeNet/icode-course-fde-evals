"""Tests for step 4.2. The model is played from recorded.json and spans stay in memory: no network, no key."""

import anthropic
import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import SpanKind, StatusCode

from main import (
    GEN_AI_NAMES,
    MAX_TOKENS,
    MODEL,
    OLD_NAMES,
    naming_problems,
    qualified_name,
    recorded_client,
    request_attributes,
    response_attributes,
    traced_call,
)

SNAPSHOT = "claude-haiku-5-5-20261201"
TEXT = "Three pallets to LE10 3JA, Monday 18 January, 8 to 11."


def call(*names):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    client = recorded_client(*names)
    reply = traced_call(provider.get_tracer("test"), client, TEXT)
    [span] = exporter.get_finished_spans()
    return reply, span


def failed_call(name):
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    with pytest.raises(anthropic.APIError) as raised:
        traced_call(provider.get_tracer("test"), recorded_client(name), TEXT)
    [span] = exporter.get_finished_spans()
    return raised.value, span


def booked_reply():
    return recorded_client("booked").messages.create(
        model=MODEL, max_tokens=MAX_TOKENS, messages=[{"role": "user", "content": TEXT}]
    )


# request_attributes and response_attributes


def test_the_request_names_the_operation_the_provider_the_model_asked_for_and_the_limit():
    assert request_attributes("claude-haiku-5-5", 60) == {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "anthropic",
        "gen_ai.request.model": "claude-haiku-5-5",
        "gen_ai.request.max_tokens": 60,
    }


def test_the_response_names_the_snapshot_that_answered_its_id_why_it_stopped_and_its_tokens():
    assert response_attributes(booked_reply()) == {
        "gen_ai.response.model": SNAPSHOT,
        "gen_ai.response.id": "msg_acme_reader_01",
        "gen_ai.response.finish_reasons": ["end_turn"],
        "gen_ai.usage.input_tokens": 412,
        "gen_ai.usage.output_tokens": 38,
        "gen_ai.usage.cache_read.input_tokens": 0,
        "gen_ai.usage.cache_creation.input_tokens": 0,
    }


def test_cached_input_tokens_count_as_input_and_are_also_named_on_their_own():
    reply = recorded_client("cached").messages.create(
        model=MODEL, max_tokens=MAX_TOKENS, messages=[{"role": "user", "content": TEXT}]
    )
    attributes = response_attributes(reply)
    # Anthropic's input_tokens (24) leaves out the 388 tokens read from the cache; the conventions count them all.
    assert attributes["gen_ai.usage.input_tokens"] == 24 + 388
    assert attributes["gen_ai.usage.cache_read.input_tokens"] == 388
    assert attributes["gen_ai.usage.cache_creation.input_tokens"] == 0


def test_tokens_written_to_the_cache_count_as_input_and_a_missing_count_is_zero():
    usage = booked_reply().usage.model_copy(
        update={"cache_creation_input_tokens": 100, "cache_read_input_tokens": None}
    )
    attributes = response_attributes(booked_reply().model_copy(update={"usage": usage}))
    assert attributes["gen_ai.usage.input_tokens"] == 412 + 100
    assert attributes["gen_ai.usage.cache_creation.input_tokens"] == 100
    assert attributes["gen_ai.usage.cache_read.input_tokens"] == 0


def test_a_reply_with_no_stop_reason_has_no_finish_reasons():
    reply = booked_reply().model_copy(update={"stop_reason": None})
    assert response_attributes(reply)["gen_ai.response.finish_reasons"] == []


def test_every_name_used_is_one_the_pinned_conventions_define():
    names = set(request_attributes(MODEL, MAX_TOKENS)) | set(response_attributes(booked_reply()))
    assert names <= GEN_AI_NAMES


# traced_call


def test_the_span_is_named_by_the_operation_and_the_model_asked_for_and_is_a_client_call():
    _, span = call("booked")
    assert span.name == "chat claude-haiku-5-5"
    assert span.kind is SpanKind.CLIENT


def test_the_span_carries_both_models_and_the_tokens():
    reply, span = call("booked")
    assert reply.id == "msg_acme_reader_01"
    attributes = dict(span.attributes)
    assert attributes["gen_ai.request.model"] == MODEL
    assert attributes["gen_ai.response.model"] == SNAPSHOT
    assert attributes["gen_ai.usage.input_tokens"] == 412
    assert attributes["gen_ai.usage.output_tokens"] == 38
    assert attributes["gen_ai.response.finish_reasons"] == ("end_turn",)
    assert naming_problems(attributes) == []


def test_a_cut_off_reply_says_why_it_stopped_and_is_not_an_error():
    _, span = call("cut_off")
    assert span.attributes["gen_ai.response.finish_reasons"] == ("max_tokens",)
    assert span.attributes["gen_ai.usage.output_tokens"] == 60
    assert span.status.status_code is StatusCode.UNSET


def test_a_failed_call_keeps_what_was_asked_and_names_the_error():
    error, span = failed_call("rate_limited")
    assert isinstance(error, anthropic.RateLimitError)
    attributes = dict(span.attributes)
    assert attributes == {
        "gen_ai.operation.name": "chat",
        "gen_ai.provider.name": "anthropic",
        "gen_ai.request.model": MODEL,
        "gen_ai.request.max_tokens": MAX_TOKENS,
        "error.type": "anthropic.RateLimitError",
    }
    assert span.status.status_code is StatusCode.ERROR
    assert [event.name for event in span.events] == ["exception"]
    assert span.events[0].attributes["exception.type"] == attributes["error.type"]


def test_qualified_name_leaves_built_in_errors_bare():
    assert qualified_name(ValueError("x")) == "ValueError"


# naming_problems


def test_convention_names_and_our_own_names_have_no_problems():
    attributes = {**request_attributes(MODEL, MAX_TOKENS), "acme.request.id": "REQ-1040", "error.type": "x"}
    assert naming_problems(attributes) == []


def test_deprecated_names_identify_the_supported_names():
    attributes = {
        **request_attributes(MODEL, MAX_TOKENS),
        "gen_ai.system": "anthropic",
        "gen_ai.usage.prompt_tokens": 412,
        "gen_ai.usage.completion_tokens": 38,
    }
    assert naming_problems(attributes) == [
        "gen_ai.system is an old name: use gen_ai.provider.name",
        "gen_ai.usage.completion_tokens is an old name: use gen_ai.usage.output_tokens",
        "gen_ai.usage.prompt_tokens is an old name: use gen_ai.usage.input_tokens",
    ]


def test_home_made_names_are_refused_in_sorted_order():
    attributes = {**request_attributes(MODEL, MAX_TOKENS), "model": MODEL, "llm.tokens": 450}
    assert naming_problems(attributes) == [
        "llm.tokens is a home-made name: use a convention name, or the acme. prefix for our own",
        "model is a home-made name: use a convention name, or the acme. prefix for our own",
    ]


def test_removed_names_are_refused_because_they_carry_the_prompt_and_the_reply():
    attributes = {**request_attributes(MODEL, MAX_TOKENS), "gen_ai.prompt": "hi", "gen_ai.completion": "booked"}
    assert naming_problems(attributes) == [
        "gen_ai.completion is removed: do not send it",
        "gen_ai.prompt is removed: do not send it",
    ]


def test_every_name_the_package_marks_as_replaced_is_refused():
    attributes = {**request_attributes(MODEL, MAX_TOKENS), "gen_ai.openai.request.seed": 7}
    assert naming_problems(attributes) == ["gen_ai.openai.request.seed is an old name: use gen_ai.request.seed"]


def test_the_old_names_come_from_the_packages_own_notes():
    assert OLD_NAMES["gen_ai.system"] == "gen_ai.provider.name"
    assert OLD_NAMES["gen_ai.prompt"] is None
    assert not set(OLD_NAMES) & GEN_AI_NAMES
    # A name whose only note is that it has moved to the GenAI repository is current.
    assert "gen_ai.usage.input_tokens" in GEN_AI_NAMES and "gen_ai.usage.input_tokens" not in OLD_NAMES


def test_the_openai_conventions_names_that_replace_old_ones_are_accepted():
    attributes = {**request_attributes(MODEL, MAX_TOKENS), "openai.request.service_tier": "default"}
    assert OLD_NAMES["gen_ai.openai.request.service_tier"] == "openai.request.service_tier"
    assert naming_problems(attributes) == []


def test_a_gen_ai_name_the_conventions_do_not_define_is_refused():
    attributes = {**request_attributes(MODEL, MAX_TOKENS), "gen_ai.usage.total_tokens": 450}
    assert naming_problems(attributes) == ["gen_ai.usage.total_tokens is not a GenAI convention name"]


def test_missing_required_names_come_last_in_their_own_order():
    assert naming_problems({"llm.model": MODEL}) == [
        "llm.model is a home-made name: use a convention name, or the acme. prefix for our own",
        "gen_ai.operation.name is missing",
        "gen_ai.provider.name is missing",
        "gen_ai.request.model is missing",
    ]


def test_an_old_name_does_not_stand_in_for_a_required_one():
    attributes = {"gen_ai.system": "anthropic", "gen_ai.operation.name": "chat", "gen_ai.request.model": MODEL}
    assert naming_problems(attributes) == [
        "gen_ai.system is an old name: use gen_ai.provider.name",
        "gen_ai.provider.name is missing",
    ]
