"""Tests for step 6.4. The traffic is made in the tests with `steady`: no network, and the same result every time."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from main import (
    BUCKET,
    COST_BUDGET,
    PERIOD,
    RULES,
    Bucket,
    alerts,
    cost_burn,
    quality_burn,
    steady,
    threshold,
    totals,
)

NIGHT = datetime(2027, 1, 26, 0, 0, tzinfo=UTC)


def at(hours=0, minutes=0):
    return NIGHT + timedelta(hours=hours, minutes=minutes)


def normal_until(end, failed=0):
    """Three days of normal traffic up to `end`."""
    start = end - timedelta(days=3)
    return steady(start, (end - start) / timedelta(hours=1), failed=failed)


def outage(start, minutes, after_hours=4):
    """Normal traffic, then `minutes` in which every request fails, then normal again."""
    end = start + timedelta(minutes=minutes)
    return normal_until(start) + steady(start, minutes / 60, failed=24) + steady(end, after_hours)


def kinds(found):
    return [(alert.signal, alert.severity, alert.long) for alert in found]


# threshold


def test_the_thresholds_are_the_budget_shares_over_the_long_windows():
    assert [threshold(rule) for rule in RULES] == pytest.approx([14.4, 6.0, 1.0])
    assert [rule.short for rule in RULES] == [rule.long / 12 for rule in RULES]


# totals


def test_a_window_holds_the_buckets_that_start_within_it_and_not_one_that_starts_at_now():
    buckets = steady(at(1), 2, requests=10, failed=1)
    assert totals(buckets, at(2), timedelta(hours=1)) == (120, 12, Decimal("0.144"))
    assert totals(buckets, at(1, 5), BUCKET) == (10, 1, Decimal("0.012"))
    assert totals(buckets, at(1), timedelta(hours=1)) == (0, 0, Decimal(0))


# quality_burn and cost_burn


def test_the_quality_burn_rate_is_the_failed_share_over_the_allowed_share():
    assert quality_burn(1000, 20) == pytest.approx(1.0)
    assert quality_burn(1000, 288) == pytest.approx(14.4)
    assert quality_burn(100, 0) == 0
    assert quality_burn(1000, 5, target=0.999) == pytest.approx(5.0)


def test_no_requests_have_no_quality_burn_rate():
    assert quality_burn(0, 0) is None


def test_the_cost_burn_rate_compares_the_window_with_its_share_of_the_budget():
    # 120 credits over 30 days is 1/6 of a credit an hour: spending that in an hour burns at exactly 1.
    assert cost_burn(Decimal(120) / 720, timedelta(hours=1)) == pytest.approx(1.0)
    assert cost_burn(Decimal("2.4"), timedelta(hours=1)) == pytest.approx(14.4)
    assert cost_burn(COST_BUDGET, PERIOD) == pytest.approx(1.0)
    # Normal traffic: 0.012 a bucket is about 86% of the budget over 30 days.
    assert cost_burn(Decimal("0.144"), timedelta(hours=1)) == pytest.approx(0.864)


# alerts


def test_normal_traffic_raises_nothing():
    assert alerts(normal_until(at(2)), at(2)) == []
    # One request in 200 failing burns at 0.25.
    assert alerts(steady(at(-72), 74, requests=200, failed=1), at(2)) == []


def test_a_ten_minute_outage_at_night_wakes_nobody():
    # Every request fails from 02:00 to 02:10. The last five minutes burn at 50, the last hour at about 8.3: the
    # hour has not used 2% of the month's budget, so nobody is woken.
    buckets = outage(at(2), 10)
    for now in (at(2, 5), at(2, 10), at(2, 15)):
        assert kinds(alerts(buckets, now)) == []
    short = totals(buckets, at(2, 10), timedelta(minutes=5))
    assert quality_burn(short[0], short[1]) == pytest.approx(50)


def test_an_outage_that_goes_on_pages_within_twenty_minutes():
    # More than 28.8% of the hour failing burns above 14.4: four buckets of the twelve.
    buckets = outage(at(2), 60)
    assert kinds(alerts(buckets, at(2, 15))) == []
    assert kinds(alerts(buckets, at(2, 20))) == [("quality", "page", timedelta(hours=1))]
    found = alerts(buckets, at(2, 20))[0]
    assert found.long_rate == pytest.approx(16.67, abs=0.01) and found.short_rate == pytest.approx(50)


def test_the_page_stops_once_the_short_window_has_recovered():
    # Twenty minutes of outage, then normal. From 02:25 the hour still burns at about 16.7, but the last five
    # minutes are clean, so the page resets instead of ringing for another half hour.
    buckets = outage(at(2), 20)
    assert kinds(alerts(buckets, at(2, 20))) == [("quality", "page", timedelta(hours=1))]
    hour = totals(buckets, at(2, 25), timedelta(hours=1))
    assert quality_burn(hour[0], hour[1]) == pytest.approx(16.67, abs=0.01)
    assert kinds(alerts(buckets, at(2, 25))) == []
    assert kinds(alerts(buckets, at(2, 30))) == []


def test_a_slow_burn_opens_a_ticket_and_pages_nobody():
    # 3 requests in 100 failing for three days burns at 1.5: the month's budget would be gone in 20 days.
    buckets = steady(at(-72), 72, requests=100, failed=3)
    assert kinds(alerts(buckets, at(0))) == [("quality", "ticket", timedelta(days=3))]


def test_a_cost_runaway_pages_and_a_dearer_prompt_opens_a_ticket():
    # A retry loop calls the model twenty times for each request for an hour: about 17 times the budget's pace.
    runaway = normal_until(at(2)) + steady(at(2), 1, cost=Decimal("0.24"))
    # The hour also takes the last three days past their share, so a ticket opens beside the page.
    assert kinds(alerts(runaway, at(3))) == [
        ("cost", "page", timedelta(hours=1)),
        ("cost", "ticket", timedelta(days=3)),
    ]
    # A longer prompt triples the cost of every request for three days: about 2.6 times the pace.
    dearer = steady(at(-72), 72, cost=Decimal("0.036"))
    assert kinds(alerts(dearer, at(0))) == [("cost", "ticket", timedelta(days=3))]


def test_quality_comes_before_cost_and_rules_keep_their_order():
    buckets = steady(at(-72), 72, requests=10, failed=10, cost=Decimal("1"))
    assert kinds(alerts(buckets, at(0))) == [
        ("quality", "page", timedelta(hours=1)),
        ("quality", "page", timedelta(hours=6)),
        ("quality", "ticket", timedelta(days=3)),
        ("cost", "page", timedelta(hours=1)),
        ("cost", "page", timedelta(hours=6)),
        ("cost", "ticket", timedelta(days=3)),
    ]


def test_a_window_with_no_requests_raises_no_quality_alert():
    quiet = [Bucket(start=at(1, 55), requests=0, failed=0, cost=Decimal(0))]
    assert alerts(quiet, at(2)) == []


def test_the_target_and_budget_can_be_changed():
    buckets = steady(at(-72), 72, requests=100, failed=1)
    assert alerts(buckets, at(0)) == []
    assert kinds(alerts(buckets, at(0), target=0.995)) == [("quality", "ticket", timedelta(days=3))]
    assert kinds(alerts(steady(at(-72), 72), at(0), budget=Decimal("60"))) == [("cost", "ticket", timedelta(days=3))]


def test_a_cost_page_stops_once_the_runaway_stops():
    # The loop is fixed at 03:00. At 03:10 the last hour still burns above 14.4, but the last five minutes cost what
    # they should, so the page stops; the three days are still past their share, so the ticket stays.
    buckets = normal_until(at(2)) + steady(at(2), 1, cost=Decimal("0.24")) + steady(at(3), 2)
    hour = totals(buckets, at(3, 10), timedelta(hours=1))
    assert cost_burn(hour[2], timedelta(hours=1)) > 14.4
    assert kinds(alerts(buckets, at(3, 10))) == [("cost", "ticket", timedelta(days=3))]


def test_a_burn_rate_exactly_at_the_threshold_does_not_fire_and_just_above_does():
    # 1 failure in 10,000 against 99.99% uses the budget exactly on time: a burn rate of exactly 1, not a hair above.
    assert quality_burn(10_000, 1, target=0.9999) == 1
    exact = steady(at(-72), 72, requests=10_000, failed=1, cost=Decimal(0))
    assert alerts(exact, at(0), target=0.9999) == []
    # One more failure in the last five minutes takes both of the ticket's windows just above 1.
    above = steady(at(-72), 72 - 1 / 12, requests=10_000, failed=1, cost=Decimal(0)) + steady(
        at(0) - BUCKET, 1 / 12, requests=10_000, failed=2, cost=Decimal(0)
    )
    assert kinds(alerts(above, at(0), target=0.9999)) == [("quality", "ticket", timedelta(days=3))]


def test_the_burn_rates_and_thresholds_are_exact():
    assert threshold(RULES[1]) == 6
    # 120 credits over 720 hours is half a credit every three hours.
    assert cost_burn(Decimal("0.5"), timedelta(hours=3)) == 1


def test_a_dearer_prompt_after_normal_days_opens_a_ticket_within_about_six_hours():
    # Normal traffic, then every request costs three times as much from midnight. After five hours the three days as
    # a whole are still within their share; after six they are just past it, at about 1.01.
    def dearer_for(hours):
        return normal_until(at(0)) + steady(at(0), hours, cost=Decimal("0.036"))

    assert kinds(alerts(dearer_for(5), at(5))) == []
    assert kinds(alerts(dearer_for(6), at(6))) == [("cost", "ticket", timedelta(days=3))]
    three_days = totals(dearer_for(6), at(6), timedelta(days=3))
    assert cost_burn(three_days[2], timedelta(days=3)) == pytest.approx(1.008, abs=0.001)
