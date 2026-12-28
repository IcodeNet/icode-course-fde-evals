"""Tests for step 7.4. The service levels and the scores are recorded files beside main.py: nothing is measured
live and the same report comes every time."""

from datetime import date, timedelta

import pytest

from main import DayScore, WeekResult, actions, level_problems, load_levels, load_scores, week_status, weekly_report

LEVELS = load_levels()
ROWS = load_scores()
MONDAYS = [date(2027, 1, 11) + timedelta(weeks=week) for week in range(4)]
EMAIL, PORTAL, WHATSAPP, PHONE = LEVELS.levels


def level(**fields):
    return EMAIL.model_copy(update=fields)


def result(status):
    return WeekResult(level="SL-9", monday=date(2027, 1, 11), passed=0, scored=0, rate=None, status=status)


# level_problems


def test_the_agreed_levels_have_no_problems():
    assert level_problems(LEVELS.levels) == []


def test_a_level_on_the_golden_set_is_refused():
    assert level_problems([level(source="golden")]) == [
        "SL-1 is measured on the golden set; a service level after go-live is measured on live traffic"
    ]


def test_a_target_is_above_0_and_below_1_and_a_week_needs_a_minimum():
    assert level_problems([level(target=1.0), level(id="SL-8", target=0, minimum=0)]) == [
        "SL-1: the target must be above 0 and below 1",
        "SL-8: the target must be above 0 and below 1",
        "SL-8 needs a minimum of at least 1 request",
    ]


def test_every_level_has_an_owner_and_its_own_id():
    assert level_problems([level(owner="  "), level()]) == ["SL-1 has no owner", "SL-1 is used by two levels"]


# week_status


def test_a_normal_week_meets_its_level():
    found = week_status(EMAIL, ROWS, MONDAYS[0])
    assert (found.passed, found.scored, found.status) == (4446, 4573, "met")
    assert found.rate == pytest.approx(4446 / 4573)


def test_the_level_is_measured_on_live_traffic_not_on_the_golden_set():
    # From 25 January WhatsApp's live rate is 84.1%; its golden cases pass every night.
    found = week_status(WHATSAPP, ROWS, MONDAYS[2])
    assert (found.passed, found.scored, found.status) == (265, 315, "missed")


def test_the_week_is_monday_to_sunday_both_included():
    assert [week_status(WHATSAPP, ROWS, monday).status for monday in MONDAYS] == ["met", "met", "missed", "missed"]
    sunday = DayScore(day=date(2027, 1, 31), source="live", slice="channel:whatsapp", passed=0, scored=1)
    monday = DayScore(day=date(2027, 2, 1), source="live", slice="channel:whatsapp", passed=0, scored=1)
    found = week_status(WHATSAPP, [sunday, monday], MONDAYS[2])
    assert (found.passed, found.scored) == (0, 1)


def test_a_week_with_too_few_requests_is_not_measured():
    found = week_status(PHONE, ROWS, MONDAYS[0])
    assert (found.scored, found.rate, found.status) == (49, None, "not measured")


def test_a_week_of_exactly_the_minimum_is_measured():
    rows = [DayScore(day=date(2027, 1, 11), source="live", slice="channel:phone", passed=190, scored=200)]
    assert week_status(PHONE, rows, MONDAYS[0]).status == "met"


def test_a_rate_exactly_at_the_target_meets_it():
    rows = [DayScore(day=date(2027, 1, 13), source="live", slice="channel:portal", passed=950, scored=1000)]
    assert week_status(PORTAL, rows, MONDAYS[0]).status == "met"
    rows = [DayScore(day=date(2027, 1, 13), source="live", slice="channel:portal", passed=949, scored=1000)]
    assert week_status(PORTAL, rows, MONDAYS[0]).status == "missed"


def test_a_week_starts_on_a_monday():
    with pytest.raises(ValueError, match="2027-01-12 is not a Monday"):
        week_status(EMAIL, ROWS, date(2027, 1, 12))


# actions


def test_a_first_miss_asks_for_a_review_and_a_second_in_a_row_falls_back_to_planners():
    assert actions([result(item) for item in ["met", "missed", "missed", "missed", "met", "missed"]]) == [
        "none",
        "review",
        "fallback",
        "fallback",
        "none",
        "review",
    ]


def test_a_week_not_measured_neither_ends_nor_adds_to_a_run_of_misses():
    assert actions([result(item) for item in ["missed", "not measured", "missed"]]) == ["review", "none", "fallback"]
    assert actions([result(item) for item in ["not measured", "missed"]]) == ["none", "review"]


def test_a_week_not_measured_during_a_fallback_stays_on_the_fallback():
    weeks = ["missed", "missed", "not measured", "missed", "not measured", "met", "not measured"]
    assert actions([result(item) for item in weeks]) == [
        "review",
        "fallback",
        "fallback",
        "fallback",
        "fallback",
        "none",
        "none",
    ]


def test_the_recorded_weeks_give_each_level_its_actions():
    assert actions([week_status(WHATSAPP, ROWS, monday) for monday in MONDAYS]) == [
        "none",
        "none",
        "review",
        "fallback",
    ]
    assert actions([week_status(PORTAL, ROWS, monday) for monday in MONDAYS]) == ["none", "review", "none", "none"]


# weekly_report


def test_the_weekly_report_gives_each_level_its_week_and_its_action():
    report = weekly_report(LEVELS, ROWS, MONDAYS)
    assert report.splitlines()[0] == "# Quality after go-live: week of 2027-02-01"
    assert "Service levels of eval spec booking-reader-spec version 1, measured on live traffic:" in report
    assert "| SL-1 | channel:email | 4,445 of 4,572 | 97.2% | 96.0% | met | none |\n" in report
    assert (
        "| SL-3 | channel:whatsapp | 264 of 313 | 84.3% | 90.0% | missed | fallback: every request on the slice goes to"
        " a planner until a week meets the level |\n"
    ) in report
    assert report.endswith("| SL-4 | channel:phone | 42 of 48 | - | 90.0% | not measured | none |\n")


def test_the_action_depends_on_the_weeks_before():
    report = weekly_report(LEVELS, ROWS, MONDAYS[:3])
    assert (
        "| SL-3 | channel:whatsapp | 265 of 315 | 84.1% | 90.0% | missed | review: the supplier writes a review within"
        " 5 working days, with a fix the owner accepts |\n"
    ) in report


def test_no_report_is_written_while_a_level_has_a_problem():
    broken = LEVELS.model_copy(update={"levels": [level(source="golden"), level(id="SL-2", owner="")]})
    with pytest.raises(ValueError) as raised:
        weekly_report(broken, ROWS, MONDAYS)
    assert str(raised.value) == (
        "SL-1 is measured on the golden set; a service level after go-live is measured on live traffic;"
        " SL-2 has no owner"
    )
