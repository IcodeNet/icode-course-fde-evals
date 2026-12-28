"""Tests for step 6.2. The days are invented counts in days.jsonl: no network, and the same result every time."""

from datetime import date

import pytest

from main import BASELINES, MIN_SCORED, DayScore, load_days, score_drift, slice_status, wilson, window_totals

DAYS = load_days()


def row(day, slice_, passed, scored):
    return DayScore(day=date(2027, 1, day), slice=slice_, passed=passed, scored=scored)


def statuses(results):
    return {result.slice: result.status for result in results}


# window_totals


def test_the_window_holds_the_seven_days_that_end_on_its_last_day_both_ends_included():
    days = [row(day, "email", day, 10 * day) for day in range(1, 11)]
    # 4 to 10 January: passes 4 + ... + 10 = 49, scored ten times that.
    assert window_totals(days, "email", date(2027, 1, 10)) == (49, 490)
    assert window_totals(days, "email", date(2027, 1, 10), 1) == (10, 100)


def test_rows_after_the_end_or_before_the_window_are_left_out():
    days = [row(2, "email", 1, 1), row(3, "email", 2, 2), row(9, "email", 4, 4), row(10, "email", 8, 8)]
    assert window_totals(days, "email", date(2027, 1, 9)) == (6, 6)


def test_slices_are_never_pooled():
    days = [row(5, "email", 99, 100), row(5, "whatsapp", 10, 20)]
    assert window_totals(days, "whatsapp", date(2027, 1, 5)) == (10, 20)


def test_a_day_with_no_row_adds_nothing():
    assert window_totals([row(1, "email", 5, 5)], "portal", date(2027, 1, 3)) == (0, 0)


# slice_status


def test_worse_only_when_the_whole_interval_is_below_the_baseline():
    # 160 of 200 is 80%, with an interval of about 74% to 85%: all of it below 93%.
    worse = slice_status("whatsapp", 160, 200, 0.93)
    assert worse.status == "worse"
    assert (worse.low, worse.high) == pytest.approx(wilson(160, 200))
    # 180 of 200 is 90%, below 93%, but the interval reaches about 93.4%: chance explains it.
    assert slice_status("whatsapp", 180, 200, 0.93).status == "within"


def test_the_point_rate_below_the_baseline_is_not_enough():
    low, high = wilson(185, 200)
    assert 185 / 200 < 0.93 < high
    assert slice_status("whatsapp", 185, 200, 0.93).status == "within"


def test_an_interval_that_ends_exactly_at_the_baseline_is_within():
    _, high = wilson(160, 200)
    assert slice_status("whatsapp", 160, 200, high).status == "within"


def test_five_failed_requests_raise_no_alert():
    # Five out of five failed: Wilson's interval ends at about 43%, far below the baseline, and it is still five
    # requests, perhaps one customer's template sent five times.
    result = slice_status("portal", 0, 5, 0.96)
    assert result.high is not None and result.high < 0.96
    assert result.status == "too few"


def test_a_window_of_exactly_the_minimum_can_be_worse():
    assert slice_status("whatsapp", 50, MIN_SCORED, 0.93).status == "worse"
    assert slice_status("whatsapp", 49, MIN_SCORED - 1, 0.93).status == "too few"


def test_a_slice_with_no_baseline_is_reported_as_such_whatever_its_count():
    result = slice_status("phone", 0, 500, None)
    assert result.status == "no baseline" and result.baseline is None


def test_nothing_scored_has_no_interval():
    result = slice_status("portal", 0, 0, 0.96)
    assert result.low is None and result.high is None and result.status == "too few"


# score_drift


def test_whatsapp_drops_from_25_january_and_the_rolling_window_sees_it_by_the_27th():
    assert statuses(score_drift(DAYS, BASELINES, date(2027, 1, 24)))["whatsapp"] == "within"
    # On the 25th only one of the window's seven days is bad: not yet enough to be sure.
    assert statuses(score_drift(DAYS, BASELINES, date(2027, 1, 25)))["whatsapp"] == "within"
    result = score_drift(DAYS, BASELINES, date(2027, 1, 27))
    whatsapp = next(item for item in result if item.slice == "whatsapp")
    assert (whatsapp.status, whatsapp.passed, whatsapp.scored) == ("worse", 241, 275)


def test_pooling_the_slices_would_hide_the_drop():
    first = date(2027, 1, 21)
    passed = sum(day.passed for day in DAYS if first <= day.day <= date(2027, 1, 27))
    scored = sum(day.scored for day in DAYS if first <= day.day <= date(2027, 1, 27))
    assert wilson(passed, scored)[1] > BASELINES["whatsapp"]
    assert statuses(score_drift(DAYS, BASELINES, date(2027, 1, 27))) == {
        "email": "within",
        "portal": "within",
        "whatsapp": "worse",
        "phone": "no baseline",
    }


def test_slices_with_a_baseline_come_first_then_the_others_sorted():
    days = [row(5, "zulu", 1, 1), row(5, "phone", 1, 1), row(5, "email", 1, 1)]
    result = score_drift(days, {"portal": 0.9, "email": 0.9}, date(2027, 1, 5))
    assert [item.slice for item in result] == ["portal", "email", "phone", "zulu"]
    assert statuses(result)["portal"] == "too few"


def test_one_quiet_day_on_its_own_raises_no_alert():
    # Saturday 30 January: 14 of 18 WhatsApp requests passed, far below 93%, on 18 requests.
    assert window_totals(DAYS, "whatsapp", date(2027, 1, 30), 1) == (14, 18)
    assert statuses(score_drift(DAYS, BASELINES, date(2027, 1, 30), 1))["whatsapp"] == "too few"


def test_the_new_phone_slice_is_reported_with_no_baseline():
    result = next(item for item in score_drift(DAYS, BASELINES, date(2027, 1, 31)) if item.slice == "phone")
    assert (result.status, result.passed, result.scored) == ("no baseline", 14, 17)
