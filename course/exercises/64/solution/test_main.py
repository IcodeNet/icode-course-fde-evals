"""Tests for step 6.3. The spans are made from recorded calls in calls.jsonl and kept in memory, and the prices are
invented: no model, no network, and the same result every time."""

from datetime import date
from decimal import Decimal

import pytest
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes as gen_ai
from opentelemetry.trace import SpanContext, SpanKind

from main import (
    CACHE_WRITE_NEW,
    CUSTOMER,
    UnknownPrice,
    UnmatchedCalls,
    call_cost,
    load_prices,
    percentile,
    record,
    summarise,
    token_counts,
)

PRICES = load_prices()
SPANS = record()


def answered(model="claude-haiku-5-5-20261201", fresh=0, read=0, write=0, output=0, write_name=None):
    return {
        gen_ai.GEN_AI_OPERATION_NAME: "chat",
        gen_ai.GEN_AI_PROVIDER_NAME: "anthropic",
        gen_ai.GEN_AI_REQUEST_MODEL: "claude-haiku-5-5",
        gen_ai.GEN_AI_RESPONSE_MODEL: model,
        gen_ai.GEN_AI_USAGE_INPUT_TOKENS: fresh + read + write,
        gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS: output,
        gen_ai.GEN_AI_USAGE_CACHE_READ_INPUT_TOKENS: read,
        write_name or gen_ai.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS: write,
    }


# token_counts


def test_the_fresh_input_is_the_input_minus_what_the_cache_read_and_wrote():
    # Step 4.2's cached reply: 412 input tokens on the span, 388 of them read from the cache.
    assert token_counts(answered(fresh=24, read=388, output=38)).model_dump() == {
        "fresh": 24,
        "cache_write": 0,
        "cache_read": 388,
        "output": 38,
    }
    assert token_counts(answered(fresh=24, write=388, output=51)).model_dump() == {
        "fresh": 24,
        "cache_write": 388,
        "cache_read": 0,
        "output": 51,
    }


def test_the_newer_name_for_cache_writes_is_read_too():
    tokens = token_counts(answered(fresh=24, write=388, output=51, write_name=CACHE_WRITE_NEW))
    assert (tokens.fresh, tokens.cache_write) == (24, 388)


def test_a_failed_call_has_no_tokens():
    assert token_counts(
        {gen_ai.GEN_AI_OPERATION_NAME: "chat", "error.type": "anthropic.RateLimitError"}
    ).model_dump() == {
        "fresh": 0,
        "cache_write": 0,
        "cache_read": 0,
        "output": 0,
    }


# call_cost


def test_cached_tokens_are_priced_at_their_own_price():
    # 24 fresh at 2, 388 read from the cache at 0.2 and 38 out at 10, per million: 505.6 millionths of a credit.
    assert call_cost(answered(fresh=24, read=388, output=38), PRICES) == Decimal("0.0005056")
    # 24 fresh at 2, 388 written to the cache at 2.5 and 51 out at 10: 1,528 millionths.
    assert call_cost(answered(fresh=24, write=388, output=51), PRICES) == Decimal("0.001528")
    assert call_cost(answered(fresh=24, write=388, output=51, write_name=CACHE_WRITE_NEW), PRICES) == Decimal(
        "0.001528"
    )


def test_the_price_is_the_answering_models_not_the_aliass():
    # Asked for the haiku alias, answered by claude-sonnet-5-6, which costs three times as much.
    attributes = answered(model="claude-sonnet-5-6", fresh=100, output=10)
    assert call_cost(attributes, PRICES) == Decimal("0.0009")


def test_a_model_with_no_price_is_refused():
    with pytest.raises(UnknownPrice, match="no price for anthropic/claude-unlisted-1"):
        call_cost(answered(model="claude-unlisted-1", fresh=10), PRICES)


def test_a_call_that_did_not_answer_costs_nothing():
    assert call_cost({gen_ai.GEN_AI_OPERATION_NAME: "chat", "error.type": "anthropic.RateLimitError"}, PRICES) == 0


def test_the_cost_is_exact():
    assert isinstance(call_cost(answered(fresh=1, output=1), PRICES), Decimal)
    assert sum((call_cost(answered(fresh=1), PRICES) for _ in range(1000)), Decimal(0)) == Decimal("0.002")


# percentile


def test_the_95th_percentile_is_a_value_by_nearest_rank_not_the_mean():
    values = [100] * 19 + [10_000]
    assert percentile(values) == 100
    assert percentile(values + [9_000]) == 9_000
    assert percentile(list(range(1, 101))) == 95
    assert percentile(list(range(1, 21))) == 19


def test_the_percentile_ignores_the_order_of_the_values():
    assert percentile([900, 100, 500, 300, 700, 9000, 200, 400]) == 9000
    assert percentile([5, 1, 4, 2, 3], 50) == 3


def test_one_value_is_its_own_percentile_and_none_is_refused():
    assert percentile([1234]) == 1234
    with pytest.raises(ValueError):
        percentile([])


# summarise


def test_the_recorded_days_per_customer_sorted_by_day_then_customer():
    rows = summarise(SPANS, PRICES)
    assert [(row.day, row.customer, row.requests) for row in rows] == [
        (date(2027, 1, 26), "hinckley-fields-retail", 20),
        (date(2027, 1, 26), "nene-tyres", 12),
        (date(2027, 1, 26), "soar-valley-legal", 8),
        (date(2027, 1, 27), "hinckley-fields-retail", 20),
        (date(2027, 1, 27), "nene-tyres", 12),
        (date(2027, 1, 27), "soar-valley-legal", 8),
    ]


def test_each_customers_day_costs_what_its_calls_cost():
    rows = summarise(SPANS, PRICES)
    assert [row.cost for row in rows] == [
        Decimal("0.0261096"),
        Decimal("0.0125196"),
        Decimal("0.0076468"),
        Decimal("0.0175352"),
        Decimal("0.0109816"),
        Decimal("0.0059276"),
    ]


def test_the_latency_is_the_95th_percentile_of_the_request_spans_with_the_mean_beside_it():
    rows = summarise(SPANS, PRICES)
    assert [row.p95_ms for row in rows] == [8896, 7927, 9386, 1969, 1951, 9352]
    first = rows[0]
    assert first.mean_ms == pytest.approx(2112.6)
    assert first.p95_ms > 4 * first.mean_ms


def test_a_retry_after_a_rate_limit_costs_only_the_call_that_answered():
    spans = [span for span in SPANS if span.attributes and span.attributes.get(gen_ai.GEN_AI_OPERATION_NAME)]
    failed = [span for span in spans if span.attributes and "error.type" in span.attributes]
    assert failed and all(call_cost(span.attributes, PRICES) == 0 for span in failed)


def test_the_cost_of_a_call_goes_to_the_customer_of_its_own_trace():
    rows = {(row.customer, row.day): row.cost for row in summarise(SPANS, PRICES)}
    requests = {
        span.context.trace_id: (span.attributes[CUSTOMER], span.start_time)
        for span in SPANS
        if span.attributes and CUSTOMER in span.attributes and span.context
    }
    assert len(requests) == 80
    legal = Decimal(0)
    for span in SPANS:
        if span.attributes and span.attributes.get(gen_ai.GEN_AI_OPERATION_NAME) == "chat" and span.context:
            customer, start = requests[span.context.trace_id]
            if customer == "soar-valley-legal" and start < 1_801_008_000_000_000_000:
                legal += call_cost(span.attributes, PRICES)
    # 1,801,008,000 seconds after 1970 is 27 January 2027 at midnight, UTC.
    assert rows[("soar-valley-legal", date(2027, 1, 26))] == legal


def test_spans_that_are_neither_requests_nor_model_calls_are_ignored():
    request = next(span for span in SPANS if span.kind is SpanKind.SERVER)
    # A booking span inside the same request, carrying the customer too, and an embedding call with tokens.
    booking = ReadableSpan(
        name="booking",
        context=request.context,
        kind=SpanKind.INTERNAL,
        attributes={CUSTOMER: "hinckley-fields-retail"},
        start_time=request.start_time,
        end_time=(request.start_time or 0) + 2_000_000,
    )
    embedding = ReadableSpan(
        name="embeddings",
        context=request.context,
        kind=SpanKind.CLIENT,
        attributes={**answered(fresh=1_000_000), gen_ai.GEN_AI_OPERATION_NAME: "embeddings"},
        start_time=request.start_time,
        end_time=request.end_time,
    )
    assert summarise([*SPANS, booking, embedding], PRICES) == summarise(SPANS, PRICES)


def test_a_request_just_before_midnight_stays_on_its_own_day():
    # 100 nanoseconds before midnight on 26 January, UTC. Divided as a float, it rounds up into the 27th.
    midnight = 1_801_008_000_000_000_000
    request = next(span for span in SPANS if span.kind is SpanKind.SERVER)
    late = ReadableSpan(
        name="booking request",
        context=request.context,
        kind=SpanKind.SERVER,
        attributes={CUSTOMER: "nene-tyres"},
        start_time=midnight - 100,
        end_time=midnight + 1_500_000_000,
    )
    rows = summarise([late], PRICES)
    assert [(row.customer, row.day, row.p95_ms) for row in rows] == [("nene-tyres", date(2027, 1, 26), 1500)]


def test_a_model_call_with_no_request_in_its_trace_is_named_not_dropped():
    # A judge call in a trace of its own, twice, and another lone call: two traces with no request span.
    def lone(trace_id):
        return ReadableSpan(
            name="chat claude-haiku-5-5",
            context=SpanContext(trace_id=trace_id, span_id=1, is_remote=False),
            kind=SpanKind.CLIENT,
            attributes=answered(fresh=100, output=10),
            start_time=1,
            end_time=2,
        )

    # A Python set holds 0x18 before 0x11, so the ids come out sorted only when they are sorted on purpose.
    assert list({0x18, 0x11}) == [0x18, 0x11]
    with pytest.raises(UnmatchedCalls) as caught:
        summarise([*SPANS, lone(0x18), lone(0x11), lone(0x18)], PRICES)
    assert str(caught.value) == (
        "model calls with no request span, in traces: "
        "00000000000000000000000000000011, 00000000000000000000000000000018"
    )
