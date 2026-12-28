"""Tests for step 5.2. The day's traffic comes from a fixed seed and the judge is a fake function: no model, no
network, and the same result every time."""

from collections import Counter
from decimal import Decimal

import pytest

import main
from main import DAY, LOW_BITS, LiveRequest, allocate, calls_in_budget, choose, day, estimate, fake_judge


def low(request):
    return int(request.trace_id, 16) & LOW_BITS


def request(number, channel, high=0):
    return LiveRequest(trace_id=f"{high:016x}{number:016x}", channel=channel)


# allocate


def test_every_slice_gets_its_minimum_and_the_rest_is_shared_by_room_with_the_largest_remainders():
    # 90 first, then 110 shared by room 1210, 670 and 30: 69.69, 38.59 and 1.73, so the two calls left go to
    # whatsapp (0.73) and email (0.69).
    assert allocate(DAY, 200, 30) == {"email": 100, "portal": 68, "whatsapp": 32}


def test_a_small_slice_is_judged_even_when_proportion_alone_would_give_it_almost_nothing():
    shares = allocate({"email": 9000, "whatsapp": 100}, 100, 30)
    assert shares["whatsapp"] >= 30
    assert sum(shares.values()) == 100


def test_a_slice_smaller_than_the_minimum_is_judged_whole():
    assert allocate({"email": 500, "whatsapp": 12}, 100, 30) == {"email": 88, "whatsapp": 12}


def test_the_shares_add_up_to_the_calls_and_never_pass_a_slices_count():
    counts = {"email": 777, "portal": 333, "whatsapp": 41, "phone": 7}
    for calls in (88, 89, 97, 150, 431, 1000):
        shares = allocate(counts, calls, 20)
        assert sum(shares.values()) == calls, calls
        assert all(0 <= shares[name] <= counts[name] for name in counts), calls
        assert list(shares) == list(counts)


def test_ties_in_the_remainders_go_to_the_slice_whose_name_sorts_first():
    assert allocate({"portal": 50, "email": 50}, 21, 0) == {"portal": 10, "email": 11}


def test_a_budget_that_covers_the_whole_day_judges_every_request():
    assert allocate({"email": 40, "portal": 10}, 60, 30) == {"email": 40, "portal": 10}
    assert allocate({"email": 40, "portal": 10}, 50, 30) == {"email": 40, "portal": 10}


def test_a_budget_too_small_for_the_minimums_is_refused():
    with pytest.raises(ValueError, match="60 calls cannot judge 30 requests in every slice"):
        allocate(DAY, 60, 30)


def test_a_negative_number_of_calls_is_refused_as_such():
    with pytest.raises(ValueError, match="calls cannot be negative"):
        allocate({"email": 0, "portal": 0}, -5, 30)


def test_a_slice_with_no_traffic_gets_nothing():
    assert allocate({"email": 300, "whatsapp": 0}, 100, 30) == {"email": 100, "whatsapp": 0}


def test_the_budget_buys_exactly_200_calls():
    assert calls_in_budget() == 200
    assert calls_in_budget(Decimal("0.30"), Decimal("0.001")) == 300


# choose


def test_the_chosen_requests_are_those_with_the_smallest_low_bits_in_each_slice():
    requests = [request(number, "email") for number in (9, 3, 7, 1)] + [request(5, "whatsapp")]
    chosen = choose(requests, {"email": 2, "whatsapp": 1})
    assert [low(item) for item in chosen] == [3, 1, 5]


def test_the_choice_ignores_the_high_bits_of_the_trace_id():
    requests = [request(2, "email", high=0), request(1, "email", high=0xFFFF)]
    assert [low(item) for item in choose(requests, {"email": 1})] == [1]


def test_the_choice_is_the_same_on_every_run_and_keeps_the_days_order():
    requests = day()
    allocation = allocate(DAY, 200)
    first = choose(requests, allocation)
    assert first == choose(list(requests), allocation)
    positions = [requests.index(item) for item in first]
    assert positions == sorted(positions)
    assert Counter(item.channel for item in first) == Counter(allocation)


def test_requests_that_share_a_trace_id_are_never_chosen_beyond_the_allocation():
    # A retry, or two requests in one trace: each extra request chosen is a judge call the budget did not pay for.
    retry = [request(1, "email"), request(1, "email"), request(1, "email"), request(2, "email")]
    chosen = choose(retry, {"email": 1})
    assert len(chosen) == 1 and chosen[0] is retry[0]
    assert len(choose(retry, {"email": 3})) == 3


def test_a_slice_left_out_of_the_allocation_gets_none():
    requests = [request(1, "email"), request(2, "phone")]
    assert [item.channel for item in choose(requests, {"email": 1})] == ["email"]


# estimate


def verdicts(channel, passes, fails, none=0):
    return [(channel, "pass")] * passes + [(channel, "fail")] * fails + [(channel, "no verdict")] * none


def test_each_slices_rate_is_weighted_by_its_share_of_the_days_traffic():
    sample = verdicts("email", 45, 5) + verdicts("whatsapp", 25, 25)
    result = estimate(sample, {"email": 900, "whatsapp": 100})
    # 900 at 90% and 100 at 50%: 86% of the day, where pooling the sample would say 70%.
    assert result.rate == pytest.approx(0.86)
    assert result.by_slice == {"email": 0.9, "whatsapp": 0.5}


def test_no_verdict_is_neither_a_pass_nor_a_fail_and_is_counted():
    result = estimate(verdicts("email", 9, 1, none=10), {"email": 100})
    assert result.rate == pytest.approx(0.9)
    assert result.no_verdict == 10


def test_a_slice_with_traffic_and_no_verdict_is_unknown_not_zero():
    sample = verdicts("email", 8, 2) + verdicts("whatsapp", 0, 0, none=3)
    result = estimate(sample, {"email": 900, "portal": 50, "whatsapp": 100, "phone": 0})
    assert result.rate == pytest.approx(0.8)
    assert result.unjudged == ["portal", "whatsapp"]
    assert "whatsapp" not in result.by_slice


def test_nothing_judged_gives_no_rate():
    result = estimate([], {"email": 10})
    assert result.rate is None and result.unjudged == ["email"]


# The day


def test_the_day_judges_whatsapp_enough_and_reports_its_rate_weighted():
    requests = day()
    counts = {name: sum(item.channel == name for item in requests) for name in DAY}
    allocation = allocate(counts, calls_in_budget())
    sample = choose(requests, allocation)
    result = estimate([(item.channel, fake_judge(item)) for item in sample], counts)
    assert allocation == {"email": 100, "portal": 68, "whatsapp": 32}
    assert result.unjudged == [] and result.no_verdict == 0
    assert result.by_slice["whatsapp"] == pytest.approx(24 / 32)
    assert result.rate == pytest.approx(sum(counts[name] * result.by_slice[name] for name in counts) / 2000)
    assert round(result.rate, 3) == 0.953


def test_the_fake_judge_gives_the_same_verdict_for_the_same_trace():
    item = day()[0]
    assert fake_judge(item) == fake_judge(LiveRequest(trace_id=item.trace_id, channel=item.channel))
    assert main.PASS_RATES["whatsapp"] < main.PASS_RATES["email"]
