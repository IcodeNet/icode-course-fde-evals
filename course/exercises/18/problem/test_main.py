"""Tests for step 1.5. Plain arithmetic, checked against published values: no network, no model."""

import math

import pytest

from main import RESULTS, cases_needed, verdict, wilson

# wilson: the worked examples for Wilson's score interval in Newcombe (1998), "Two-sided confidence intervals for the
# single proportion: comparison of seven methods", Statistics in Medicine 17(8), 857-872.


@pytest.mark.parametrize(
    ("passed", "cases", "low", "high"),
    [(81, 263, 0.2553, 0.3662), (15, 148, 0.0624, 0.1605), (0, 20, 0.0, 0.1611), (1, 29, 0.0061, 0.1718)],
)
def test_wilson_matches_the_published_values(passed, cases, low, high):
    assert wilson(passed, cases) == pytest.approx((low, high), abs=5e-5)


def test_a_perfect_run_has_an_upper_end_of_one_and_a_lower_end_below_it():
    low, high = wilson(10, 10)
    assert high == 1.0
    assert low == pytest.approx(10 / (10 + 1.96**2))


def test_a_run_with_no_passes_starts_at_zero():
    assert wilson(0, 20)[0] == 0.0


@pytest.mark.parametrize("cases", [1, 6, 11, 21, 22, 263])
def test_the_ends_are_exact_on_perfect_and_empty_runs(cases):
    assert wilson(cases, cases)[1] == 1.0
    assert wilson(0, cases)[0] == 0.0


def test_the_interval_is_never_a_single_point_at_one_hundred_percent():
    # The plain normal interval, p +/- z * sqrt(p(1-p)/n), collapses to (1, 1) on a perfect run.
    p = 1.0
    assert p - 1.96 * math.sqrt(p * (1 - p) / 10) == 1.0
    assert wilson(10, 10)[0] < 0.75


def test_more_cases_give_a_narrower_interval():
    small, large = wilson(19, 20), wilson(190, 200)
    assert large[1] - large[0] < small[1] - small[0]


def test_a_wider_z_gives_a_wider_interval():
    low95, high95 = wilson(19, 20)
    low99, high99 = wilson(19, 20, z=2.576)
    assert low99 < low95 and high99 > high95


@pytest.mark.parametrize(("passed", "cases"), [(1, 0), (0, 0), (-1, 10), (11, 10)])
def test_a_result_that_cannot_happen_is_refused(passed, cases):
    with pytest.raises(ValueError):
        wilson(passed, cases)


# verdict: what the interval shows against the bar.


def test_an_interval_wholly_above_the_bar_is_met():
    assert verdict(190, 200, 0.9) == "met"


def test_an_interval_wholly_below_the_bar_is_not_met():
    assert verdict(7, 12, 0.9) == "not met"


def test_a_score_above_the_bar_with_an_interval_below_it_is_not_shown():
    # 118/120 is 98.3%, above a bar of 98%, and the interval reaches down to 94.1%.
    assert 118 / 120 > 0.98
    assert verdict(118, 120, 0.98) == "not shown"


def test_an_interval_that_starts_exactly_at_the_bar_is_met():
    low, _ = wilson(19, 20)
    assert verdict(19, 20, low) == "met"


def test_a_bar_of_one_is_never_shown_by_an_interval():
    assert verdict(15, 15, 1.0) == "not shown"
    assert verdict(14, 15, 1.0) == "not met"


# cases_needed: how big a set the bar needs.


@pytest.mark.parametrize(("bar", "needed"), [(0.9, 35), (0.95, 73), (0.98, 189), (0.99, 381)])
def test_cases_needed_for_a_perfect_run_to_show_the_bar(bar, needed):
    assert cases_needed(bar) == needed
    assert verdict(needed, needed, bar) == "met"
    assert verdict(needed - 1, needed - 1, bar) == "not shown"


def test_a_bar_of_one_needs_more_cases_than_any_set_has():
    assert cases_needed(1.0, limit=1000) is None


def test_a_bar_beyond_the_limit_is_none():
    assert cases_needed(0.99, limit=100) is None


# acme-logistics' latest results.


def test_the_latest_results():
    assert [verdict(passed, cases, bar) for _, passed, cases, bar in RESULTS] == [
        "not shown",
        "not shown",
        "met",
        "not met",
    ]
