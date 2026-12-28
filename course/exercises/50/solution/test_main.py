"""Tests for step 5.1. The booking reader is played from replies.json and spans stay in an InMemorySpanExporter: no
model, no network, and the same result every time."""

import logging
from datetime import UTC, datetime

import pytest
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.sdk.trace.id_generator import RandomIdGenerator
from opentelemetry.trace import format_trace_id
from pydantic import ValidationError

from main import (
    CHECKS,
    Booking,
    Request,
    Score,
    ScoreStore,
    check_hand_over,
    check_postcode,
    check_window,
    handle_and_score,
    load_requests,
    recorded_reader,
    score_request,
    trace_id_hex,
)

FRIDAY = datetime(2027, 1, 15, 10, 0, tzinfo=UTC)
TRACE = "0af7651916cd43dd8448eb211c80319c"


def request(text, received=FRIDAY, channel="email"):
    return Request(id="REQ-9001", channel=channel, received=received, text=text)


def booked(postcode="LE10 3JA", start="2027-01-18T08:00:00Z", end="2027-01-18T11:00:00Z"):
    return Booking.model_validate({"outcome": "booked", "postcode": postcode, "window_start": start, "window_end": end})


HAND_OVER = Booking(outcome="hand-over")
PLAIN = "3 pallets to LE10 3JA on Monday 18 January between 8 and 11."


class FixedIds(RandomIdGenerator):
    """Trace ids with leading zeros, so a trace id written without them is caught."""

    def generate_trace_id(self):
        return 0x00AB_0000_0000_0000_0000_0000_0000_0001


def tracing(ids=None):
    exporter = InMemorySpanExporter()
    provider = TracerProvider(id_generator=ids or RandomIdGenerator())
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    return provider.get_tracer("test"), exporter


def run_day():
    tracer, exporter = tracing()
    store, reader = ScoreStore(), recorded_reader()
    bookings = {item.id: handle_and_score(item, tracer, reader, store) for item in load_requests()}
    spans = {span.attributes["acme.request.id"]: span for span in exporter.get_finished_spans()}
    return bookings, spans, store


def by_name(scores):
    return {score.name: score for score in scores}


# check_postcode


def test_the_postcode_passes_when_the_booked_one_is_in_the_request_however_either_is_written():
    assert check_postcode(request("3 pallets to le103ja, Monday."), booked("LE10 3JA")) == (True, "")
    assert check_postcode(request(PLAIN), booked("le10 3ja")) == (True, "")


def test_a_postcode_written_with_several_spaces_still_counts():
    text = "3 pallets to LE10  3JA on Monday 18 January between 8 and 11."
    assert check_postcode(request(text), booked("LE10 3JA")) == (True, "")
    assert check_hand_over(request(text), booked("LE10 3JA")) == (True, "")


def test_the_postcode_fails_when_the_model_misread_it():
    text = "Ten boxes to Unit 9, Ansty Park, CV7 9JU, Tuesday 19 January."
    assert check_postcode(request(text), booked("CV7 9UJ")) == (False, "the booked postcode is not in the request")


def test_the_postcode_fails_when_the_booking_has_no_full_postcode():
    assert check_postcode(request(PLAIN), booked("LE10")) == (False, "the booking has no full postcode")
    assert check_postcode(request(PLAIN), booked(None)) == (False, "the booking has no full postcode")


def test_the_postcode_and_window_do_not_apply_to_a_hand_over():
    assert check_postcode(request(PLAIN), HAND_OVER) is None
    assert check_window(request(PLAIN), HAND_OVER) is None


# check_window


def test_a_window_after_the_request_passes():
    assert check_window(request(PLAIN), booked()) == (True, "")


def test_a_window_that_starts_before_the_request_arrived_fails():
    arrived = datetime(2027, 1, 18, 10, 30, tzinfo=UTC)
    result = check_window(request(PLAIN, received=arrived), booked(start="2027-01-18T09:00:00Z"))
    assert result == (False, "the window starts before the request arrived")


def test_a_window_whose_end_is_already_past_also_fails_on_its_start():
    arrived = datetime(2027, 1, 18, 12, 0, tzinfo=UTC)
    result = check_window(request(PLAIN, received=arrived), booked())
    assert result == (False, "the window starts before the request arrived")


def test_a_window_starting_the_moment_the_request_arrived_passes():
    arrived = datetime(2027, 1, 18, 8, 0, tzinfo=UTC)
    assert check_window(request(PLAIN, received=arrived), booked()) == (True, "")


def test_a_window_that_ends_before_it_starts_or_is_missing_fails():
    backwards = booked(start="2027-01-18T11:00:00Z", end="2027-01-18T08:00:00Z")
    assert check_window(request(PLAIN), backwards) == (False, "the window ends before it starts")
    empty = booked(start="2027-01-18T08:00:00Z", end="2027-01-18T08:00:00Z")
    assert check_window(request(PLAIN), empty) == (False, "the window ends before it starts")
    assert check_window(request(PLAIN), booked(end=None)) == (False, "the booking has no window")


# check_hand_over


def test_a_booked_request_that_looks_legal_fails_even_when_the_readers_rule_misses_it():
    text = "Signed lease papers for our conveyancer at CV1 2GT, Monday 18 January."
    assert check_hand_over(request(text), booked("CV1 2GT")) == (
        False,
        "booked, but it looks like a legal delivery (lease)",
    )


@pytest.mark.parametrize("word", ["Court", "solicitors", "Deeds", "contract", "Conveyancer", "probate", "LEGAL"])
def test_every_legal_looking_word_counts_in_any_case(word):
    passed, comment = check_hand_over(request(f"{word} papers to LE10 3JA."), booked()) or (True, "")
    assert not passed and comment.endswith(f"({word.lower()})")


def test_words_inside_other_words_do_not_count():
    text = "Release the pallets at the courtyard gate, LE10 3JA, Monday 8 to 11."
    assert check_hand_over(request(text), booked()) == (True, "")


def test_a_booked_request_with_no_full_postcode_fails():
    text = "Collect from our usual place and drop at the new site next week."
    assert check_hand_over(request(text), booked()) == (False, "booked, but the request has no full postcode")


def test_a_hand_over_always_passes_the_rules():
    assert check_hand_over(request("Court bundle, no address yet."), HAND_OVER) == (True, "handed over")


# score_request


def test_each_check_that_applies_gives_one_score_with_the_trace_id_in_order():
    scores = score_request(request(PLAIN), booked(), TRACE)
    assert [score.name for score in scores] == ["postcode", "window", "hand-over-rules"]
    assert all(score.trace_id == TRACE and score.value is True for score in scores)
    assert [score.name for score in score_request(request(PLAIN), HAND_OVER, TRACE)] == ["hand-over-rules"]


def raises(request, booking):
    raise KeyError(request.text)


def test_a_check_that_raises_gives_a_score_that_did_not_run_and_the_rest_still_run():
    checks = {"postcode": check_postcode, "broken": raises, "window": check_window}
    scores = by_name(score_request(request(PLAIN), booked(), TRACE, checks))
    assert list(scores) == ["postcode", "broken", "window"]
    assert scores["broken"].value is None and scores["window"].value is True


def test_a_check_that_raised_is_described_by_its_type_only_never_the_customers_words():
    text = "Call Priya Shah on 07700 900123 about LE10 3JA."
    scores = by_name(score_request(request(text), booked(), TRACE, {"broken": raises}))
    assert scores["broken"].comment == "the check raised KeyError"


MALFORMED = "the check returned something other than (passed, comment)"


@pytest.mark.parametrize(
    "result",
    [True, (True,), ("maybe", "x"), (False, None), ("yes", ""), (1, ""), [True, ""]],
    ids=["a bool", "a one-item tuple", "a value that is not a bool", "no comment", "yes", "one", "a list"],
)
def test_a_check_that_returns_something_malformed_gives_a_score_that_did_not_run(result):
    checks = {"odd": lambda request, booking: result, "window": check_window}
    scores = by_name(score_request(request(PLAIN), booked(), TRACE, checks))
    assert (scores["odd"].value, scores["odd"].comment) == (None, MALFORMED)
    assert scores["window"].value is True


def test_a_score_names_a_real_trace():
    with pytest.raises(ValidationError):
        Score(trace_id="0" * 32, name="window", value=True, comment="")
    with pytest.raises(ValidationError):
        Score(trace_id="12345", name="window", value=True, comment="")


# trace_id_hex


def test_the_trace_id_is_32_lower_case_hex_digits_with_its_leading_zeros():
    tracer, _ = tracing(FixedIds())
    with tracer.start_as_current_span("booking request") as span:
        assert trace_id_hex(span) == "00ab0000000000000000000000000001"


def test_a_span_with_no_trace_is_refused():
    with pytest.raises(ValueError, match="no trace"):
        trace_id_hex(trace.INVALID_SPAN)


# handle_and_score


def test_every_request_is_scored_under_its_own_trace_id():
    _, spans, store = run_day()
    for span in spans.values():
        trace_id = format_trace_id(span.context.trace_id)
        assert [score for score in store.scores if score.trace_id == trace_id], span.attributes["acme.request.id"]
    assert {score.trace_id for score in store.scores} == {format_trace_id(s.context.trace_id) for s in spans.values()}


def test_the_scores_trace_id_keeps_its_leading_zeros():
    tracer, _ = tracing(FixedIds())
    store = ScoreStore()
    handle_and_score(request(PLAIN), tracer, lambda _: booked(), store)
    assert {score.trace_id for score in store.scores} == {"00ab0000000000000000000000000001"}


def test_the_recorded_day_flags_the_lease_papers_the_early_window_and_the_misread_postcode():
    _, spans, store = run_day()
    failed = {request_id: span.attributes.get("acme.checks.failed") for request_id, span in spans.items()}
    assert failed == {
        "REQ-1040": None,
        "REQ-1042": ("hand-over-rules",),
        "REQ-1043": None,
        "REQ-1045": ("window",),
        "REQ-1046": ("postcode",),
        "REQ-1047": None,
    }
    assert sum(score.value is False for score in store.scores) == 3
    assert len(store.scores) == 16


def test_the_request_span_carries_its_id_channel_and_outcome():
    _, spans, _ = run_day()
    span = spans["REQ-1042"]
    assert span.name == "booking request"
    assert span.attributes["acme.request.channel"] == "whatsapp"
    assert span.attributes["acme.booking.outcome"] == "booked"


def test_the_booking_is_returned_unchanged_even_when_a_check_fails():
    bookings, _, _ = run_day()
    reader = recorded_reader()
    assert bookings == {item.id: reader(item) for item in load_requests()}


def test_a_check_that_raises_does_not_drop_the_booking_and_is_not_listed_as_failed():
    tracer, exporter = tracing()
    store = ScoreStore()
    checks = {**CHECKS, "broken": raises}
    booking = handle_and_score(request(PLAIN), tracer, lambda _: booked(), store, checks)
    assert booking == booked()
    span = exporter.get_finished_spans()[0]
    assert "acme.checks.failed" not in span.attributes
    assert by_name(store.scores)["broken"].value is None


class BrokenChecks(dict):
    def items(self):
        raise RuntimeError("the checks could not be read")


def test_any_error_after_the_reader_keeps_the_booking_not_only_a_missing_trace(caplog):
    tracer, _ = tracing()
    with caplog.at_level(logging.WARNING, logger="booking-reader.scores"):
        booking = handle_and_score(request(PLAIN), tracer, lambda _: booked(), ScoreStore(), BrokenChecks())
    assert booking == booked()
    assert "REQ-9001" in caplog.text and "RuntimeError" in caplog.text


class BrokenStore(ScoreStore):
    def add(self, scores):
        raise ConnectionError("the scores table is down")


def test_a_store_that_fails_does_not_drop_the_booking_and_says_so_in_the_log(caplog):
    tracer, exporter = tracing()
    with caplog.at_level(logging.WARNING, logger="booking-reader.scores"):
        booking = handle_and_score(request(PLAIN), tracer, lambda _: booked(), BrokenStore())
    assert booking == booked()
    assert [span.name for span in exporter.get_finished_spans()] == ["booking request"]
    assert "REQ-9001" in caplog.text and "ConnectionError" in caplog.text


def test_tracing_turned_off_still_returns_the_booking_and_says_so_in_the_log(caplog):
    # OTEL_SDK_DISABLED=true, or an app that never sets a tracer provider, gives a NoOpTracer: its spans have no trace.
    store = ScoreStore()
    with caplog.at_level(logging.WARNING, logger="booking-reader.scores"):
        booking = handle_and_score(request(PLAIN), trace.NoOpTracer(), lambda _: booked(), store)
    assert booking == booked()
    assert store.scores == []
    assert "REQ-9001" in caplog.text and "ValueError" in caplog.text


def test_a_malformed_check_on_live_traffic_does_not_drop_the_booking():
    tracer, _ = tracing()
    store = ScoreStore()
    checks = {**CHECKS, "odd": lambda request, booking: True}
    assert handle_and_score(request(PLAIN), tracer, lambda _: booked(), store, checks) == booked()
    assert by_name(store.scores)["odd"].comment == MALFORMED


def test_the_failed_checks_are_on_the_span_before_it_ends():
    # A tail sampler (step 4.5) reads a span when it ends, so the attribute must be there by then.
    tracer, exporter = tracing()
    handle_and_score(request("Signed contracts to LE10 3JA."), tracer, lambda _: booked(), ScoreStore())
    assert exporter.get_finished_spans()[0].attributes["acme.checks.failed"] == ("hand-over-rules",)
