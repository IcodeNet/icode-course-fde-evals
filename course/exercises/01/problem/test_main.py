"""Tests for step 0.1. They read criteria written in code only: no network, no model, no key."""

import pytest

from main import CRITERIA, Criterion, criterion_problems, passes_needed

READY = Criterion(
    id="R1",
    text="Postcodes are read correctly.",
    metric="the booking's postcode equals the expected postcode, after both are normalised",
    golden_set="bookings-golden@v1",
    cases=120,
    bar=0.98,
    owner="Head of Operations, acme-logistics",
)

# passes_needed: whole cases, counted exactly.


@pytest.mark.parametrize(
    ("cases", "bar", "needed"),
    [
        (120, 0.98, 118),
        (50, 0.98, 49),
        (20, 0.95, 19),
        (15, 1, 15),
        (7, 0.5, 4),
    ],
)
def test_passes_needed_rounds_up_to_a_whole_case(cases, bar, needed):
    assert passes_needed(cases, bar) == needed


def test_ten_cases_at_a_bar_of_ninety_percent_allow_one_failure():
    # As floats, 10 * (1 - 0.9) is 0.9999999999999998, which rounds down to no failures at all.
    assert 10 * (1 - 0.9) < 1
    assert passes_needed(10, 0.9) == 9


def test_a_bar_that_floats_just_above_a_whole_number_is_not_rounded_up():
    # As floats, 0.55 * 100 is 55.00000000000001, which rounds up to 56.
    assert 0.55 * 100 > 55
    assert passes_needed(100, 0.55) == 55


def test_a_score_exactly_at_the_bar_meets_it():
    assert passes_needed(25, 0.92) == 23


# criterion_problems: what is missing, in a fixed order.


def test_a_complete_criterion_is_ready():
    assert criterion_problems(READY) == []


def test_a_criterion_in_the_customers_words_only_lists_everything_missing():
    assert criterion_problems(Criterion(id="C1", text="The assistant should be accurate.")) == [
        "C1: no metric. Say what is checked on each case.",
        "C1: no versioned golden set. Name the set and its version, such as bookings-golden@v1.",
        "C1: no number of cases.",
        "C1: no bar. Give the share of cases that must pass, above 0 and at most 1.",
        "C1: no owner. Name who on the customer's side accepts the result.",
    ]


def test_a_metric_of_only_spaces_is_missing():
    assert criterion_problems(READY.model_copy(update={"metric": "   "})) == [
        "R1: no metric. Say what is checked on each case."
    ]


@pytest.mark.parametrize("golden_set", ["bookings-golden", "bookings-golden@", "@v1", " @ "])
def test_a_golden_set_needs_a_name_and_a_version(golden_set):
    assert criterion_problems(READY.model_copy(update={"golden_set": golden_set})) == [
        "R1: no versioned golden set. Name the set and its version, such as bookings-golden@v1."
    ]


@pytest.mark.parametrize("cases", [0, -3])
def test_no_cases_is_no_number_of_cases(cases):
    assert criterion_problems(READY.model_copy(update={"cases": cases})) == ["R1: no number of cases."]


@pytest.mark.parametrize("bar", [0, 0.0, -0.5, 1.2, 98])
def test_a_bar_must_be_above_zero_and_at_most_one(bar):
    assert criterion_problems(READY.model_copy(update={"bar": bar})) == [
        "R1: no bar. Give the share of cases that must pass, above 0 and at most 1."
    ]


def test_a_bar_of_one_means_never_and_is_ready():
    assert criterion_problems(READY.model_copy(update={"cases": 15, "bar": 1})) == []


def test_a_bar_that_allows_no_failure_on_this_many_cases_says_so():
    assert criterion_problems(READY.model_copy(update={"cases": 20, "bar": 0.98})) == [
        "R1: with 20 cases, one failure scores 95.0%, below the bar of 98.0%, so the bar allows no failures."
        " Add cases, or set the bar to 1."
    ]


def test_enough_cases_for_one_failure_is_ready():
    assert criterion_problems(READY.model_copy(update={"cases": 50, "bar": 0.98})) == []


def test_ten_cases_at_ninety_percent_allow_a_failure_and_are_ready():
    assert criterion_problems(READY.model_copy(update={"cases": 10, "bar": 0.9})) == []


def test_the_size_check_is_skipped_when_the_cases_or_the_bar_are_missing():
    assert criterion_problems(READY.model_copy(update={"cases": None, "bar": 0.98})) == ["R1: no number of cases."]
    assert criterion_problems(READY.model_copy(update={"cases": 20, "bar": None})) == [
        "R1: no bar. Give the share of cases that must pass, above 0 and at most 1."
    ]


def test_an_owner_of_only_spaces_is_missing():
    assert criterion_problems(READY.model_copy(update={"owner": " "})) == [
        "R1: no owner. Name who on the customer's side accepts the result."
    ]


# The Head of Operations' own criteria.


def test_only_the_postcode_and_legal_document_criteria_are_ready():
    ready = [criterion.id for criterion in CRITERIA if not criterion_problems(criterion)]
    assert ready == ["C2", "C3"]


def test_the_speed_criterion_lacks_a_version_cases_and_an_owner():
    speed = next(criterion for criterion in CRITERIA if criterion.id == "C5")
    assert criterion_problems(speed) == [
        "C5: no versioned golden set. Name the set and its version, such as bookings-golden@v1.",
        "C5: no number of cases.",
        "C5: no owner. Name who on the customer's side accepts the result.",
    ]
