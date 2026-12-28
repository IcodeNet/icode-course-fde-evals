"""Tests for step 1.3. They read the invented export beside main.py and text made in the test: no network, no model."""

import re

import pytest

from main import Request, candidates, duplicate_key, load_names, load_requests, redact

NAMES = ["Dana Whitfield", "Sam Okafor"]


def request(id, text, channel="email"):
    return Request(id=id, received="2027-01-04", channel=channel, text=text)


# redact: no name, phone number or email address is left.


def test_an_email_address_is_replaced():
    assert redact("Write to sam.okafor@example.com today.", [], {}) == "Write to [EMAIL-1] today."


@pytest.mark.parametrize(
    "number",
    [
        "07700 900123",
        "07700900123",
        "07700 900 123",
        "+44 7700 900123",
        "+447700900123",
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
        "077 00 900 123",
    ],
)
def test_each_way_of_writing_a_mobile_number_is_replaced_by_one_placeholder(number):
    seen: dict[str, str] = {}
    assert redact(f"Call {number} please.", [], seen) == "Call [PHONE-1] please."
    assert redact("or 07700 900123", [], seen) == "or [PHONE-1]"


@pytest.mark.parametrize("number", ["024 7600 1234", "020 7946 0018", "(024) 7600 1234", "+44 24 7600 1234"])
def test_a_landline_is_replaced(number):
    assert redact(f"Call {number} please.", [], {}) == "Call [PHONE-1] please."


@pytest.mark.parametrize(
    "text",
    [
        "Deliver on 05.01.2027 09 to 12.",
        "on 05-01-2027 10-12",
        "on 01/02/2027 10:00",
        "on 2027-01-18 09:00, REQ-2101",
        "order 0123 456",
    ],
)
def test_dates_times_and_references_are_kept(text):
    assert redact(text, NAMES, {}) == text


def test_a_count_after_the_number_is_kept():
    assert redact("Call 07700 900123 12 pallets", [], {}) == "Call [PHONE-1] 12 pallets"


def test_a_number_right_after_another_is_found():
    text = "Call 07700 900123 / 024 7600 1234 or 07700-900123"
    assert redact(text, [], {}) == "Call [PHONE-1] / [PHONE-2] or [PHONE-1]"


def test_a_name_is_replaced_whatever_its_case():
    assert redact("its dana whitfield again", NAMES, {}) == "its [NAME-1] again"


def test_a_name_inside_another_word_is_left_alone():
    # "Sam" is a part of Sam Okafor, so it is replaced; "Okaforth" is another word, so "Okafor" is not cut out of it.
    assert redact("Sam Okaforth called.", NAMES, {}) == "[NAME-1] Okaforth called."
    assert redact("Okaforth called.", NAMES, {}) == "Okaforth called."


@pytest.mark.parametrize(
    ("names", "text", "redacted"),
    [
        (NAMES, "Thanks, Dana. Ms Whitfield signs.", "Thanks, [NAME-1]. Ms [NAME-1] signs."),
        (NAMES, "Dana  Whitfield, or Dana\nWhitfield", "[NAME-1], or [NAME-1]"),
        (["Siobhan O'Neill-Murphy"], "Ms Murphy and Siobhan O'Neill", "Ms [NAME-1] and [NAME-1] [NAME-1]"),
        (["Mary-Jane Smith"], "Mary Jane here", "[NAME-1] [NAME-1] here"),
        (["Jo Li"], "Thanks, Jo", "Thanks, [NAME-1]"),
    ],
    ids=[
        "first name and surname alone",
        "two spaces and a line break",
        "hyphenated surname",
        "hyphenated first name",
        "two-letter parts",
    ],
)
def test_each_part_of_a_name_takes_its_full_names_placeholder(names, text, redacted):
    assert redact(text, names, {}) == redacted


def test_the_longest_name_is_matched_first():
    assert redact("Sam Okafor called Sam.", ["Sam", "Sam Okafor"], {}) == "[NAME-1] called [NAME-2]."


def test_kinds_are_numbered_separately_in_the_order_met():
    text = "Dana Whitfield, 07700 900123, dana@example.com; Sam Okafor, 07700 900456"
    assert redact(text, NAMES, {}) == "[NAME-1], [PHONE-1], [EMAIL-1]; [NAME-2], [PHONE-2]"


def test_the_same_person_gets_the_same_placeholder_across_a_batch():
    seen: dict[str, str] = {}
    assert redact("Sam Okafor on +44 7700 900789", NAMES, seen) == "[NAME-1] on [PHONE-1]"
    assert redact("this is sam okafor, 07700 900 789", NAMES, seen) == "this is [NAME-1], [PHONE-1]"
    assert redact("Dana Whitfield on 07700 900123", NAMES, seen) == "[NAME-2] on [PHONE-2]"


def test_an_email_in_another_case_is_the_same_address():
    seen: dict[str, str] = {}
    redact("Sam.Okafor@Example.com", [], seen)
    assert redact("sam.okafor@example.com", [], seen) == "[EMAIL-1]"


def test_a_postcode_and_a_time_are_kept():
    assert redact("2 pallets to CV9 4ZX on Tuesday, 9 to 12.", NAMES, {}) == "2 pallets to CV9 4ZX on Tuesday, 9 to 12."


def test_the_phone_digits_inside_an_email_address_are_part_of_the_email():
    assert redact("07700900123@example.com", [], {}) == "[EMAIL-1]"


# duplicate_key: two copies of one request share a key.


def test_spacing_case_and_punctuation_do_not_change_the_key():
    assert duplicate_key("Please deliver  2 pallets!") == duplicate_key("please deliver 2 pallets.")


def test_placeholders_keep_their_numbers_in_the_key():
    assert duplicate_key("Call [PHONE-3], [NAME-1]!") == "call [phone-3] [name-1]"
    assert duplicate_key("Call [PHONE-1]") != duplicate_key("Call [PHONE-2]")


def test_a_different_request_has_a_different_key():
    assert duplicate_key("2 pallets on Tuesday") != duplicate_key("2 pallets on Wednesday")


# candidates: the whole batch.


def test_a_copy_of_an_earlier_request_is_left_out():
    batch = [request("R1", "Hi, Dana Whitfield here. 2 pallets."), request("R2", "hi dana whitfield here,  2 pallets!")]
    assert [candidate.source for candidate in candidates(batch, NAMES)] == ["R1"]


def test_one_person_writing_their_number_two_ways_is_one_request():
    batch = [
        request("R1", "2 pallets to CV9 4ZX. Call 07700 900789."),
        request("R2", "2 pallets to CV9 4ZX. Call +44 7700 900789."),
    ]
    assert [candidate.source for candidate in candidates(batch, NAMES)] == ["R1"]


def test_the_same_words_from_two_people_are_two_requests():
    batch = [
        request("R1", "2 pallets to CV9 4ZX. Call 07700 900123."),
        request("R2", "2 pallets to CV9 4ZX. Call 07700 900456."),
    ]
    assert [candidate.source for candidate in candidates(batch, NAMES)] == ["R1", "R2"]


def test_a_candidate_keeps_its_source_date_and_channel():
    (candidate,) = candidates([request("R9", "pallet to le19 8qq", channel="whatsapp")], NAMES)
    assert (candidate.source, candidate.received, candidate.tags) == ("R9", "2027-01-04", ["channel:whatsapp"])


def test_the_week_gives_five_candidates_and_no_personal_details():
    kept = candidates(load_requests(), load_names())
    assert [candidate.source for candidate in kept] == ["REQ-2101", "REQ-2102", "REQ-2104", "REQ-2105", "REQ-2106"]
    everything = " ".join(candidate.text for candidate in kept)
    assert "@" not in everything
    assert not re.search(r"\d{6}", everything.replace(" ", ""))
    assert all(name.lower() not in everything.lower() for name in load_names())


def test_the_same_customer_is_one_placeholder_all_week():
    kept = {candidate.source: candidate.text for candidate in candidates(load_requests(), load_names())}
    assert kept["REQ-2101"].startswith("Hi, [NAME-1] here.")
    assert kept["REQ-2105"] == "its [NAME-1] again, same as yesterday but Wednesday"
    assert "[PHONE-3]" in kept["REQ-2104"] and "[PHONE-3]" in kept["REQ-2106"]
