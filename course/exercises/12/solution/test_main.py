"""Tests for step 1.2. They read golden.jsonl beside main.py and lines made in the test: no network, no model."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from main import REQUIRED, Case, booking_problems, coverage_gaps, load_cases

NINE = datetime(2027, 1, 12, 9, tzinfo=UTC)
NOON = datetime(2027, 1, 12, 12, tzinfo=UTC)


def row(id="BR-001", **changes):
    data = {
        "id": id,
        "text": "Deliver 4 pallets to CV9 4ZX on Tuesday between 9 and 12.",
        "expected": {
            "outcome": "booked",
            "postcode": "CV9 4ZX",
            "window_start": "2027-01-12T09:00:00Z",
            "window_end": "2027-01-12T12:00:00Z",
        },
        "tags": ["channel:email"],
        "criteria": ["C2"],
        "labelled_by": "planner",
    }
    data.update(changes)
    return json.dumps(data)


def case(id, tags=("channel:email",), criteria=("C2",)):
    return Case.model_validate_json(row(id, tags=list(tags), criteria=list(criteria)))


# booking_problems: what a sound expected booking holds.


def test_a_sound_booking_has_no_problems():
    assert booking_problems("booked", "CV9 4ZX", NINE, NOON) == []


def test_a_booking_with_nothing_lists_both_problems():
    assert booking_problems("booked", None, None, None) == [
        "a booking needs a postcode",
        "a booking needs a window start and end",
    ]


def test_a_postcode_of_only_spaces_is_missing():
    assert booking_problems("booked", "  ", NINE, NOON) == ["a booking needs a postcode"]


def test_half_a_window_is_missing():
    assert booking_problems("booked", "CV9 4ZX", NINE, None) == ["a booking needs a window start and end"]


@pytest.mark.parametrize("end", [NINE, datetime(2027, 1, 12, 8, tzinfo=UTC)])
def test_a_window_that_does_not_end_after_it_starts_is_refused(end):
    assert booking_problems("booked", "CV9 4ZX", NINE, end) == ["the window does not end after it starts"]


def test_a_sound_hand_over_has_nothing_set():
    assert booking_problems("hand-over", None, None, None) == []


@pytest.mark.parametrize(("postcode", "start"), [("CV9 4ZX", None), (None, NINE)])
def test_a_hand_over_with_a_postcode_or_a_window_is_refused(postcode, start):
    assert booking_problems("hand-over", postcode, start, None) == ["a hand-over has no postcode or window"]


# load_cases: refuse each broken line, keep the rest.


def test_valid_lines_load_with_no_errors():
    cases, errors = load_cases(row("BR-001") + "\n" + row("BR-002") + "\n")
    assert [case.id for case in cases] == ["BR-001", "BR-002"]
    assert errors == []


def test_blank_lines_are_skipped_and_still_counted():
    cases, errors = load_cases("\n   \n" + row("BR-001") + "\nnot json\n")
    assert [case.id for case in cases] == ["BR-001"]
    assert errors == ["line 4: not JSON"]


def test_a_case_with_no_expected_booking_is_refused():
    data = json.loads(row())
    del data["expected"]
    cases, errors = load_cases(json.dumps(data))
    assert cases == []
    assert len(errors) == 1 and errors[0].startswith("line 1: expected: ")


def test_an_expected_booking_with_no_postcode_is_refused_with_its_reason():
    expected = {"outcome": "booked", "postcode": None, "window_start": None, "window_end": None}
    _, errors = load_cases(row(expected=expected))
    assert len(errors) == 1
    assert errors[0].startswith("line 1: expected: ")
    assert "a booking needs a postcode; a booking needs a window start and end" in errors[0]


def test_every_problem_on_a_line_is_listed_with_its_location():
    _, errors = load_cases(row(id="BR-1", tags=["Channel:Email"], labelled_by="intern"))
    assert [error.split(": ")[1] for error in errors] == ["id", "tags.0", "labelled_by"]
    assert all(error.startswith("line 1: ") for error in errors)


def test_a_case_with_no_criteria_or_no_tags_is_refused():
    _, errors = load_cases(row(criteria=[], tags=[]))
    assert sorted(error.split(": ")[1] for error in errors) == ["criteria", "tags"]


def test_a_duplicate_id_is_refused_and_the_first_kept():
    cases, errors = load_cases(row("BR-001") + "\n" + row("BR-001", text="Another request entirely."))
    assert [case.text for case in cases] == ["Deliver 4 pallets to CV9 4ZX on Tuesday between 9 and 12."]
    assert errors == ["line 2: duplicate id BR-001"]


def test_a_refused_case_does_not_reserve_its_id():
    bad = row("BR-001", labelled_by="intern")
    cases, errors = load_cases(bad + "\n" + row("BR-001"))
    assert [case.id for case in cases] == ["BR-001"]
    assert len(errors) == 1 and errors[0].startswith("line 1: labelled_by: ")


# coverage_gaps: every criterion's slices have cases.


def test_full_coverage_has_no_gaps():
    cases = [case("BR-001", tags=["channel:email"]), case("BR-002", tags=["channel:portal"])]
    assert coverage_gaps(cases, {"C2": ["channel:email", "channel:portal"]}) == []


def test_a_slice_with_no_case_is_a_gap():
    assert coverage_gaps([case("BR-001")], {"C2": ["channel:email", "channel:whatsapp"]}) == [
        "C2: no case for channel:whatsapp"
    ]


def test_a_case_for_another_criterion_does_not_cover_the_slice():
    cases = [case("BR-001", tags=["channel:email"]), case("BR-002", tags=["channel:whatsapp"], criteria=["C4"])]
    assert coverage_gaps(cases, {"C2": ["channel:whatsapp"]}) == ["C2: no case for channel:whatsapp"]


def test_a_criterion_with_no_case_says_so_once():
    assert coverage_gaps([case("BR-001")], {"C7": ["service:hazardous", "channel:email"]}) == ["C7: no case serves it"]


def test_gaps_follow_the_order_of_the_requirements():
    required = {"C4": ["service:timed"], "C2": ["channel:whatsapp", "channel:sms"]}
    assert coverage_gaps([case("BR-001", criteria=["C2", "C4"])], required) == [
        "C4: no case for service:timed",
        "C2: no case for channel:whatsapp",
        "C2: no case for channel:sms",
    ]


# The acme-logistics golden set.


def test_the_golden_set_refuses_one_case_and_misses_two_slices():
    cases, errors = load_cases((Path(__file__).parent / "golden.jsonl").read_text(encoding="utf-8"))
    assert len(cases) == 6
    assert len(errors) == 1 and errors[0].startswith("line 4: expected: ")
    assert "the window does not end after it starts" in errors[0]
    assert coverage_gaps(cases, REQUIRED) == ["C2: no case for channel:whatsapp", "C7: no case serves it"]
