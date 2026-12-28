"""Tests for step 4.4. Spans go through the redacting processor to an InMemorySpanExporter: nothing leaves this
computer. Every name, number and address is invented."""

import time

import pytest
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Link, SpanKind, Status, StatusCode

from main import EVENT_NAMES, SPAN_NAMES, handle, redact_attributes, redact_value, tracer_provider

PHONE, EMAIL = "07700 900123", "priya.shah@acme-tiles.example"


def exported(make):
    exporter = InMemorySpanExporter()
    make(tracer_provider(exporter).get_tracer("test"))
    return {span.name: span for span in exporter.get_finished_spans()}


def everything(span):
    """Every string a span would send: attributes, event names and attributes, and the status description."""
    texts = [str(value) for value in (span.attributes or {}).values()]
    for event in span.events:
        texts += [event.name, *(str(value) for value in (event.attributes or {}).values())]
    return " ".join([*texts, span.status.description or ""])


# redact_value


@pytest.mark.parametrize(
    "number",
    [
        "07700 900123",
        "07700900123",
        "+44 7700 900123",
        "+447700900123",
        "0116 496 0123",
        "07700-900123",
        "07700.900.123",
        "07700/900123",
        "07700  900123",
        "07700 \u2013 900123",
        "(07700) 900 123",
        "+44 (0)7700 900123",
        "+44 (7700) 900123",
        "0044 7700 900123",
        "447700900123",
        "0770 0900 123",
        "024 7600 1234",
        "(024) 7600 1234",
        "0800 123 456",
    ],
)
def test_phone_numbers_are_replaced_however_they_are_written(number):
    assert redact_value(f"call {number} today") == "call [phone] today"


@pytest.mark.parametrize(
    "text",
    [
        "deliver on 05.01.2027 09 to 12",
        "on 05-01-2027 10-12",
        "on 01/02/2027 10:00",
        "at 2027-01-18 09:00, 0.001 USD",
        "order 0123 456",
    ],
)
def test_dates_times_and_amounts_are_kept(text):
    assert redact_value(text) == text


def test_a_count_written_after_a_number_is_kept():
    assert redact_value("call 07700 900123 12 pallets") == "call [phone] 12 pallets"


def test_a_number_right_after_another_is_found():
    assert redact_value("call 07700 900123 / 024 7600 1234") == "call [phone] / [phone]"


def test_email_addresses_are_replaced():
    assert redact_value(f"reply to {EMAIL}, thanks") == "reply to [email], thanks"


def test_an_address_with_digits_is_one_email_not_a_phone_number():
    assert redact_value("07700900123@acme-tiles.example") == "[email]"


def test_text_with_nothing_personal_is_unchanged():
    text = "REQ-1045: 6 pallets to LE10 3JA on 2027-01-18 between 08:00 and 11:00"
    assert redact_value(text) == text


# redact_attributes


def test_personal_attributes_are_replaced_whole_by_their_label():
    attributes = {
        "acme.contact.name": "Priya Shah",
        "acme.contact.phone": PHONE,
        "acme.contact.email": EMAIL,
        "acme.request.text": "Priya here, 6 pallets",
        "acme.handover.note": "Call Priya",
    }
    assert redact_attributes(attributes) == {
        "acme.contact.name": "[name]",
        "acme.contact.phone": "[phone]",
        "acme.contact.email": "[email]",
        "acme.request.text": "[text]",
        "acme.handover.note": "[text]",
    }


def test_any_other_string_is_redacted_by_pattern_and_other_values_are_kept():
    attributes = {"http.request.header.x-reply-to": PHONE, "acme.request.id": "REQ-1045", "acme.pallets": 6}
    assert redact_attributes(attributes) == {
        "http.request.header.x-reply-to": "[phone]",
        "acme.request.id": "REQ-1045",
        "acme.pallets": 6,
    }


def test_each_string_in_a_list_is_redacted():
    assert redact_attributes({"acme.copied_to": [EMAIL, "planner"]}) == {"acme.copied_to": ("[email]", "planner")}


def test_no_attributes_is_an_empty_dict():
    assert redact_attributes(None) == {}


# RedactingProcessor


def test_nothing_personal_reaches_the_exporter():
    spans = exported(handle)
    assert set(spans) == {"booking request", "read booking"}
    for span in spans.values():
        sent = everything(span)
        for personal in ("Priya", "Shah", "07700", "900123", "acme-tiles"):
            assert personal not in sent, f"{span.name}: {personal}"


def test_the_request_span_keeps_what_is_not_personal():
    root = exported(handle)["booking request"]
    assert dict(root.attributes) == {
        "acme.request.id": "REQ-1045",
        "acme.contact.name": "[name]",
        "acme.contact.phone": "[phone]",
        "acme.request.text": "[text]",
    }


def test_event_attributes_are_redacted_and_event_names_kept():
    root = exported(handle)["booking request"]
    assert [(event.name, dict(event.attributes)) for event in root.events] == [
        ("handed over", {"acme.handover.note": "[text]"}),
        ("contact", {"acme.contact.channel": "whatsapp", "acme.contact.reply_to": "[phone]"}),
    ]


def test_the_exception_event_keeps_its_type_and_loses_its_text_and_the_status_stays_an_error():
    call = exported(handle)["read booking"]
    [event] = call.events
    assert event.attributes["exception.type"] == "ValueError"
    assert event.attributes["exception.message"] == "[text]"
    assert event.attributes["exception.stacktrace"] == "[text]"
    assert call.status.status_code is StatusCode.ERROR
    assert call.status.description == "[text]"


def test_a_name_in_an_error_message_or_a_status_never_leaves():
    def make(tracer):
        with tracer.start_as_current_span("read booking") as span:
            error = ValueError("Priya Shah refused the window")
            span.record_exception(error)
            span.set_status(Status(StatusCode.ERROR, "Priya Shah refused the window"))

    span = exported(make)["read booking"]
    assert "Priya" not in everything(span)
    assert "Priya" not in str(span.events[0].attributes["exception.stacktrace"])


def test_span_names_and_event_names_are_redacted_by_pattern():
    def make(tracer):
        with tracer.start_as_current_span(f"booking for {EMAIL}") as span:
            span.add_event(f"called {PHONE}")

    [span] = exported(make).values()
    assert span.name == "booking for [email]"
    assert [event.name for event in span.events] == ["called [phone]"]


@pytest.mark.parametrize(
    "name",
    [
        "gen_ai.input.messages",
        "gen_ai.output.messages",
        "gen_ai.system_instructions",
        "gen_ai.prompt",
        "gen_ai.completion",
        "gen_ai.tool.call.arguments",
        "gen_ai.tool.call.result",
        "gen_ai.retrieval.query.text",
        "gen_ai.retrieval.documents",
    ],
)
def test_a_model_calls_prompt_and_reply_are_replaced_whole(name):
    value = '[{"role": "user", "content": "Priya Shah, 6 pallets to LE10 3JA"}]'
    assert redact_attributes({name: value}) == {name: "[text]"}


def test_link_attributes_are_redacted_and_the_link_keeps_its_span():
    def make(tracer):
        with tracer.start_as_current_span("earlier") as earlier:
            pass
        link = Link(earlier.get_span_context(), {"acme.note": f"call {PHONE}", "acme.contact.name": "Priya Shah"})
        with tracer.start_as_current_span("process booking", kind=SpanKind.CONSUMER, links=[link]):
            pass

    spans = exported(make)
    [link] = spans["process booking"].links
    assert link.context.span_id == spans["earlier"].context.span_id
    assert dict(link.attributes) == {"acme.note": "call [phone]", "acme.contact.name": "[name]"}


def test_the_copy_keeps_the_spans_kind():
    def make(tracer):
        with tracer.start_as_current_span("chat claude-haiku-5-5", kind=SpanKind.CLIENT):
            pass

    assert exported(make)["chat claude-haiku-5-5"].kind is SpanKind.CLIENT


def test_a_long_run_with_no_address_is_read_quickly():
    started = time.perf_counter()
    assert redact_value("a." * 8000) == "a." * 8000
    assert time.perf_counter() - started < 0.1


def test_the_booking_readers_span_and_event_names_are_fixed_strings():
    # The rule the processor cannot enforce: names are chosen in code and never hold customer data. A name in a span
    # name is caught only by this test and by code review.
    spans = exported(handle)
    assert set(spans) <= SPAN_NAMES
    assert {event.name for span in spans.values() for event in span.events} <= EVENT_NAMES


def test_a_name_in_a_span_name_is_not_caught_by_the_processor():
    # Why the rule above is needed: the patterns find numbers and addresses, never names.
    def make(tracer):
        with tracer.start_as_current_span("booking for Priya Shah"):
            pass

    assert list(exported(make)) == ["booking for Priya Shah"]


def test_the_postcode_is_kept_for_the_planners():
    assert redact_attributes({"acme.booking.postcode": "LE10 3JA"}) == {"acme.booking.postcode": "LE10 3JA"}


def test_a_span_with_no_status_description_keeps_none():
    def make(tracer):
        with tracer.start_as_current_span("quiet"):
            pass

    span = exported(make)["quiet"]
    assert span.status.status_code is StatusCode.UNSET and span.status.description is None


def test_the_copy_keeps_the_trace_the_times_and_the_resource():
    def make(tracer):
        with tracer.start_as_current_span("parent") as parent:
            parent.set_attribute("acme.contact.phone", PHONE)
            with tracer.start_as_current_span("child"):
                pass

    spans = exported(make)
    parent, child = spans["parent"], spans["child"]
    assert child.parent.span_id == parent.context.span_id
    assert child.context.trace_id == parent.context.trace_id
    assert parent.start_time <= child.start_time <= child.end_time <= parent.end_time
    assert parent.resource.attributes["service.name"] == "booking-reader"
    assert parent.instrumentation_scope.name == "test"


def test_event_times_are_kept():
    def make(tracer):
        with tracer.start_as_current_span("timed") as span:
            span.add_event("contact", {"acme.contact.reply_to": PHONE}, timestamp=1_768_723_200_000_000_000)

    [event] = exported(make)["timed"].events
    assert event.timestamp == 1_768_723_200_000_000_000
