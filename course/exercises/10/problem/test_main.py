"""Tests for step 1.1. They read the recorded files beside main.py and bookings made in the test: no network."""

from datetime import UTC, datetime

import pytest

from main import (
    Booking,
    Case,
    Output,
    Score,
    criterion_scores,
    load_cases,
    load_outputs,
    metric_results,
    normalise_postcode,
)

START = datetime(2027, 1, 12, 9, tzinfo=UTC)
END = datetime(2027, 1, 12, 12, tzinfo=UTC)
BOOKED = Booking(outcome="booked", postcode="CV9 4ZX", window_start=START, window_end=END)
HAND_OVER = Booking(outcome="hand-over", postcode=None, window_start=None, window_end=None)


def output(case_id="BR-001", **changes):
    return Output(case_id=case_id, **{**BOOKED.model_dump(), **changes})


# normalise_postcode: one way of writing a postcode.


@pytest.mark.parametrize("text", ["CV9 4ZX", "cv94zx", " CV9  4zx ", "Cv9\t4Zx"])
def test_spellings_of_one_postcode_normalise_the_same(text):
    assert normalise_postcode(text) == "CV9 4ZX"


@pytest.mark.parametrize(
    ("text", "expected"), [("le198qq", "LE19 8QQ"), ("B120ZZ", "B12 0ZZ"), ("ng163qq", "NG16 3QQ")]
)
def test_the_space_goes_before_the_inward_code(text, expected):
    assert normalise_postcode(text) == expected


@pytest.mark.parametrize("text", ["CV34", "", "   ", None, "CV9 4Z", "CV9 4ZXX", "9CV 4ZX", "CV9-4ZX"])
def test_anything_that_is_not_a_full_postcode_is_none(text):
    assert normalise_postcode(text) is None


# metric_results: which metrics apply, and whether each passes.


def test_a_correct_booking_passes_every_metric():
    assert metric_results(BOOKED, output()) == {"outcome": True, "postcode": True, "window": True}


def test_a_postcode_written_another_way_still_passes():
    assert metric_results(BOOKED, output(postcode="cv94zx"))["postcode"] is True


def test_a_different_postcode_fails_only_the_postcode():
    assert metric_results(BOOKED, output(postcode="CV9 4ZY")) == {"outcome": True, "postcode": False, "window": True}


def test_a_partial_postcode_never_matches():
    expected = BOOKED.model_copy(update={"postcode": "CV34"})
    assert metric_results(expected, output(postcode="CV34"))["postcode"] is False


def test_the_same_moment_in_another_spelling_is_the_same_window():
    same = Output.model_validate_json(
        '{"case_id": "BR-001", "outcome": "booked", "postcode": "CV9 4ZX",'
        ' "window_start": "2027-01-12T09:00:00+00:00", "window_end": "2027-01-12T12:00:00Z"}'
    )
    assert metric_results(BOOKED, same)["window"] is True


def test_a_window_an_hour_longer_fails_only_the_window():
    later = datetime(2027, 1, 12, 13, tzinfo=UTC)
    assert metric_results(BOOKED, output(window_end=later)) == {"outcome": True, "postcode": True, "window": False}


def test_a_hand_over_when_a_booking_is_expected_fails_every_metric():
    assert metric_results(BOOKED, HAND_OVER) == {"outcome": False, "postcode": False, "window": False}


def test_an_expected_hand_over_is_measured_on_its_outcome_only():
    assert metric_results(HAND_OVER, HAND_OVER) == {"outcome": True}
    assert metric_results(HAND_OVER, output()) == {"outcome": False}


def test_no_output_fails_every_metric_that_applies():
    assert metric_results(BOOKED, None) == {"outcome": False, "postcode": False, "window": False}
    assert metric_results(HAND_OVER, None) == {"outcome": False}


# criterion_scores: each criterion on the cases that serve it.


def case(id, expected=BOOKED, criteria=("C2",)):
    return Case(id=id, text="a request", expected=expected, criteria=list(criteria))


def test_a_criterion_is_measured_only_on_the_cases_that_list_it():
    cases = [case("A1", criteria=["C2"]), case("A2", criteria=["C4"])]
    scores = criterion_scores(cases, [output("A1"), output("A2", postcode="B12 0ZZ")], {"C2": "postcode"})
    assert scores == {"C2": Score(passed=1, measured=1, missing=0)}


def test_a_missing_output_is_measured_as_a_failure():
    cases = [case("A1"), case("A2")]
    assert criterion_scores(cases, [output("A1")], {"C2": "postcode"}) == {"C2": Score(passed=1, measured=2, missing=1)}


def test_a_case_where_the_metric_does_not_apply_is_not_measured():
    cases = [case("A1"), case("A2", expected=HAND_OVER)]
    scores = criterion_scores(cases, [output("A1"), output("A2", outcome="hand-over")], {"C2": "postcode"})
    assert scores == {"C2": Score(passed=1, measured=1, missing=0)}


def test_a_criterion_with_no_case_scores_zero_of_zero():
    assert criterion_scores([case("A1")], [output("A1")], {"C9": "window"}) == {
        "C9": Score(passed=0, measured=0, missing=0)
    }


def test_the_booking_reader_on_its_recorded_outputs():
    assert criterion_scores(load_cases(), load_outputs()) == {
        "C2": Score(passed=3, measured=5, missing=1),
        "C3": Score(passed=1, measured=2, missing=0),
        "C4": Score(passed=2, measured=5, missing=1),
        "C6": Score(passed=0, measured=1, missing=0),
    }
