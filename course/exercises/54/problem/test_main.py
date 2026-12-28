"""Tests for step 5.3. The day's scored requests are in items.jsonl, and every time is fixed: no clock, no network."""

from datetime import UTC, datetime, timedelta, tzinfo

import pytest

from main import Item, load_items, overdue, reasons, review_queue, reviewer_view

NOW = datetime(2027, 1, 18, 9, 0, tzinfo=UTC)
# Trace ids whose lowest 64 bits are far above and far below 2% of 2**64.
NOT_RANDOM = "4bf92f3577b34da6a3ce929d0e0e4736"
RANDOM = "7a3c90d1e5b84f2a0312a4f6c9d0b7e1"
CLEAN = {"postcode": True, "window": True, "hand-over-rules": True}


def item(
    trace_id=NOT_RANDOM,
    channel="email",
    checks=None,
    judge=None,
    text="2 pallets to LE10 3JA.",
    contact=None,
    outcome="booked",
):
    return Item(
        trace_id=trace_id,
        channel=channel,
        text=text,
        contact=contact,
        outcome=outcome,
        checks=CLEAN if checks is None else checks,
        judge=judge,
    )


FAILED_WINDOW = {**CLEAN, "window": False}


# reasons


def test_a_clean_request_the_judge_passed_is_not_reviewed():
    assert reasons(item(judge="pass")) == []
    assert reasons(item()) == []


def test_a_failed_check_is_reviewed_and_a_check_that_did_not_run_is_not_a_failure():
    assert reasons(item(checks=FAILED_WINDOW)) == ["check failed"]
    assert reasons(item(checks={**CLEAN, "window": None})) == []


def test_a_judge_fail_is_reviewed():
    assert reasons(item(checks=FAILED_WINDOW, judge="fail")) == ["check failed", "judge failed"]


def test_a_judge_pass_against_a_failed_check_is_a_disagreement():
    # Where the judge's lenient passes are found.
    assert reasons(item(checks=FAILED_WINDOW, judge="pass")) == ["check failed", "disagreement"]


def test_a_judge_fail_against_clean_checks_is_a_disagreement():
    assert reasons(item(judge="fail")) == ["judge failed", "disagreement"]


def test_a_judge_fail_on_a_hand_over_is_not_a_disagreement():
    # A hand-over always passes hand-over-rules, and the judge marks the note: the two measure different things.
    hand_over = item(checks={"hand-over-rules": True}, judge="fail", outcome="hand-over")
    assert reasons(hand_over) == ["judge failed"]


def test_a_judge_fail_with_a_check_that_did_not_run_is_not_a_disagreement():
    assert reasons(item(checks={**CLEAN, "window": None}, judge="fail")) == ["judge failed"]
    assert reasons(item(checks={}, judge="fail")) == ["judge failed"]


def test_no_verdict_from_the_judge_is_neither_a_pass_nor_a_fail():
    assert reasons(item(checks=FAILED_WINDOW, judge="no verdict")) == ["check failed"]


def test_a_share_of_clean_passes_is_reviewed_at_random_by_the_low_bits_of_the_trace_id():
    assert reasons(item(trace_id=RANDOM, judge="pass")) == ["random"]
    assert reasons(item(trace_id=RANDOM, judge="pass"), share=0) == []
    assert reasons(item(trace_id=NOT_RANDOM, judge="pass"), share=1) == ["random"]


def test_the_random_choice_ignores_the_high_bits():
    high = "ffffffffffffffff" + RANDOM[16:]
    assert reasons(item(trace_id=high)) == ["random"]
    low_high = RANDOM[:16] + "ffffffffffffffff"
    assert reasons(item(trace_id=low_high)) == []


def test_about_the_share_of_traces_is_chosen_at_random():
    import random

    rng = random.Random(54)
    chosen = sum(bool(reasons(item(trace_id=f"{rng.getrandbits(128):032x}"))) for _ in range(20_000))
    assert 340 <= chosen <= 460  # 2% of 20,000 is 400


# reviewer_view


def test_the_reviewer_sees_no_phone_number_email_address_or_contact_name():
    text = "Lease papers to CV1 2GT. Priya Shah, 07700 900123, priya.shah@example.com. PRIYA SHAH signs."
    view = reviewer_view(item(text=text, contact="Priya Shah"))
    assert view.text == "Lease papers to CV1 2GT. [name], [phone], [email]. [name] signs."


@pytest.mark.parametrize(
    ("text", "seen"),
    [
        ("Thanks, Priya.", "Thanks, [name]."),
        ("Ms Shah will sign", "Ms [name] will sign"),
        ("Priya  Shah", "[name]"),
        ("Priya\nShah", "[name]"),
        ("Call 07700-900123", "Call [phone]"),
        ("Call (07700) 900 123", "Call [phone]"),
        ("Call 07700.900.123", "Call [phone]"),
        ("Call +44 (0)7700 900123", "Call [phone]"),
        ("Call +44 (7700) 900123", "Call [phone]"),
        ("Call 0044 7700 900123", "Call [phone]"),
        ("Call 447700900123", "Call [phone]"),
        ("Call 07700  900123", "Call [phone]"),
        ("Call 07700 \u2013 900123 or 07700/900123", "Call [phone] or [phone]"),
        ("Call 0770 0900 123 or 077 00 900 123", "Call [phone] or [phone]"),
        ("Call 024 7600 1234, (024) 7600 1234 or +44 24 7600 1234", "Call [phone], [phone] or [phone]"),
        ("Call 07700 900123 12 pallets", "Call [phone] 12 pallets"),
        ("Call 07700 900123 / 024 7600 1234", "Call [phone] / [phone]"),
        ("Call 07700 900123, 024 7600 1234 or 0116 496 0123", "Call [phone], [phone] or [phone]"),
    ],
    ids=[
        "first name",
        "surname",
        "two spaces",
        "line break",
        "dash",
        "brackets",
        "dots",
        "+44 (0)",
        "+44 (7700)",
        "0044",
        "44 with no plus",
        "two spaces between groups",
        "a spaced en dash and a slash",
        "other groupings",
        "landlines",
        "a count after the number",
        "a number right after a trimmed one",
        "three numbers in a row",
    ],
)
def test_each_part_of_the_name_and_each_way_of_writing_a_phone_number_is_replaced(text, seen):
    assert reviewer_view(item(text=text, contact="Priya Shah")).text == seen


@pytest.mark.parametrize(
    "text",
    [
        "Deliver on 05.01.2027 09 to 12 please",
        "on 05-01-2027 10-12",
        "on 01/02/2027 10:00",
        "on 2027-01-18 09:00, \u00a30.20 a pallet, REQ-1042, LE10 3JA",
    ],
)
def test_dates_times_and_references_stay_readable(text):
    # The planner reviews the day asked for: the window check of step 5.1 cannot see a wrong day in the future.
    assert reviewer_view(item(text=text)).text == text


@pytest.mark.parametrize(
    ("contact", "text", "seen"),
    [
        ("Siobhan O'Neill-Murphy", "Ms Murphy and Siobhan O'Neill", "Ms [name] and [name] [name]"),
        ("Siobhan O'Neill-Murphy", "Siobhan O'Neill-Murphy here", "[name] here"),
        ("Mary-Jane Smith", "Mary Jane here", "[name] [name] here"),
        ("Jo Li", "Thanks, Jo", "Thanks, [name]"),
    ],
    ids=["hyphenated surname, in parts", "hyphenated surname, in full", "hyphenated first name", "two-letter parts"],
)
def test_hyphenated_and_short_names_are_replaced_part_by_part(contact, text, seen):
    assert reviewer_view(item(text=text, contact=contact)).text == seen


def test_a_name_inside_another_word_is_left_alone():
    view = reviewer_view(item(text="Ask Priyanka, or Priya.", contact="Priya"))
    assert view.text == "Ask Priyanka, or [name]."


def test_the_view_lists_the_failed_checks_in_order_and_copies_the_rest():
    checks = {"postcode": False, "window": None, "hand-over-rules": False}
    view = reviewer_view(item(checks=checks, judge="pass"))
    assert view.failed_checks == ["postcode", "hand-over-rules"]
    assert (view.trace_id, view.channel, view.outcome, view.judge) == (NOT_RANDOM, "email", "booked", "pass")


# review_queue


def test_each_review_has_its_owner_and_the_shortest_service_level_of_its_reasons():
    queue = review_queue([item(checks=FAILED_WINDOW, judge="pass", channel="whatsapp")], NOW)
    assert len(queue) == 1
    assert queue[0].owner == "whatsapp-pilot"
    assert queue[0].due == NOW + timedelta(hours=4)
    assert queue[0].reasons == ["check failed", "disagreement"]


def test_the_service_levels_of_each_reason():
    cases = [
        (item(checks=FAILED_WINDOW), 8),
        (item(checks=FAILED_WINDOW, judge="fail"), 8),
        (item(trace_id=RANDOM), 72),
    ]
    for case, hours in cases:
        assert review_queue([case], NOW)[0].due == NOW + timedelta(hours=hours)


def test_requests_with_no_reason_stay_out_of_the_queue():
    assert review_queue([item(judge="pass")], NOW) == []


def test_a_slice_with_no_owner_is_refused():
    with pytest.raises(ValueError, match="no owner for these slices: phone"):
        review_queue([item(channel="phone", checks=FAILED_WINDOW)], NOW)


def test_every_slice_with_no_owner_is_named_at_once():
    # A nightly job that stops at the first gap would need one failed run per missing owner.
    queue = [
        item(channel="sms", checks=FAILED_WINDOW),
        item(trace_id=RANDOM, channel="phone"),
        item(channel="fax", judge="pass"),
    ]
    with pytest.raises(ValueError, match="no owner for these slices: phone, sms$"):
        review_queue(queue, NOW)


class London(tzinfo):
    """Europe/London around Sunday 28 March 2027, when the clocks go forward from 01:00 GMT to 02:00 BST. Written
    here so the test needs no time-zone database. Like a named zone, Python adds hours to its clock on the wall."""

    def utcoffset(self, moment):
        return timedelta(hours=1) if moment.replace(tzinfo=None) >= datetime(2027, 3, 28, 1, 0) else timedelta(0)

    def dst(self, moment):
        return self.utcoffset(moment)

    def tzname(self, moment):
        return "BST" if self.utcoffset(moment) else "GMT"


def test_a_deadline_is_counted_in_real_hours_across_a_clock_change():
    saturday_night = datetime(2027, 3, 27, 23, 0, tzinfo=London())
    queue = review_queue([item(checks=FAILED_WINDOW, judge="pass")], saturday_night)
    assert queue[0].due.utcoffset() == timedelta(0)
    assert queue[0].due == saturday_night.astimezone(UTC) + timedelta(hours=4)
    three_and_a_half_hours_later = (saturday_night.astimezone(UTC) + timedelta(hours=3, minutes=30)).astimezone(
        London()
    )
    assert overdue(queue, three_and_a_half_hours_later) == {}


def test_a_time_with_no_time_zone_is_refused():
    naive = datetime(2027, 1, 18, 9, 0)
    with pytest.raises(ValueError, match="now needs a time zone"):
        review_queue([item(checks=FAILED_WINDOW)], naive)
    with pytest.raises(ValueError, match="now needs a time zone"):
        overdue(review_queue([item(checks=FAILED_WINDOW)], NOW), naive)


def test_the_queue_is_sorted_by_due_time_then_trace_id_and_redacted():
    queue = review_queue(list(reversed(load_items())), NOW)
    assert [(task.trace_id[:8], task.due - NOW) for task in queue] == [
        ("ee88ef37", timedelta(hours=4)),
        ("55c09836", timedelta(hours=8)),
        ("e0025e6a", timedelta(hours=8)),
        ("fae1245a", timedelta(hours=24)),
        ("7a3c90d1", timedelta(hours=72)),
    ]
    lease = queue[0].view.text
    assert "Priya" not in lease and "07700" not in lease
    assert "sam.okafor" not in queue[3].view.text


# overdue


def test_overdue_lists_the_late_reviews_by_owner_and_not_one_due_this_moment():
    queue = review_queue(load_items(), NOW)
    assert overdue(queue, NOW + timedelta(hours=4)) == {}
    assert overdue(queue, NOW + timedelta(hours=8, minutes=1)) == {
        "planning-desk": [
            "55c09836ca135e4645d3e1b11847440d",
            "e0025e6a4d161a54ff152dcb39fa732e",
        ],
        "whatsapp-pilot": ["ee88ef373e749e7f93fda1db8280ffbd"],
    }
