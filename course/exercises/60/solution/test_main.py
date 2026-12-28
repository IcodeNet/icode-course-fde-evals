"""Tests for step 6.1. The mixes are invented counts in mixes.json: no network, and the same result every time."""

import math

import pytest

from main import FLOOR, MIN_REQUESTS, drift, level, load_mixes, psi, shares

MIXES = load_mixes()


# psi


def test_the_same_mix_has_an_index_of_zero_whatever_its_size():
    assert psi({"email": 60, "portal": 40}, {"email": 60, "portal": 40}) == 0
    assert psi({"email": 6, "portal": 4}, {"email": 6000, "portal": 4000}) == pytest.approx(0)


def test_the_index_is_the_sum_of_each_change_times_its_log_ratio():
    # 60/40 against 40/60: (0.4 - 0.6) ln(0.4 / 0.6) + (0.6 - 0.4) ln(0.6 / 0.4) = 0.4 ln 1.5, the lesson's example.
    assert psi({"email": 60, "portal": 40}, {"email": 40, "portal": 60}) == pytest.approx(0.4 * math.log(1.5))
    assert psi({"email": 60, "portal": 40}, {"email": 40, "portal": 60}) == pytest.approx(0.162186, abs=1e-6)


def test_swapping_the_two_mixes_gives_the_same_index():
    a, b = {"email": 70, "portal": 25, "whatsapp": 5}, {"email": 50, "portal": 30, "whatsapp": 20}
    assert psi(a, b) == pytest.approx(psi(b, a))


def test_a_slice_with_no_requests_on_one_side_is_floored_not_a_division_by_zero():
    # whatsapp has no requests last month: its share is raised to FLOOR before the logarithm.
    value = psi({"email": 90, "portal": 10, "whatsapp": 0}, {"email": 80, "portal": 10, "whatsapp": 10})
    expected = (0.8 - 0.9) * math.log(0.8 / 0.9) + (0.1 - FLOOR) * math.log(0.1 / FLOOR)
    assert value == pytest.approx(expected)


def test_a_slice_new_this_week_is_counted_in_the_index():
    without = psi({"email": 90, "portal": 10}, {"email": 90, "portal": 10})
    with_new = psi({"email": 90, "portal": 10}, {"email": 81, "portal": 9, "phone": 10})
    assert without == 0
    assert with_new == pytest.approx(
        (0.81 - 0.9) * math.log(0.81 / 0.9) + (0.09 - 0.1) * math.log(0.9) + (0.1 - FLOOR) * math.log(0.1 / FLOOR)
    )


def test_a_slice_gone_this_week_is_counted_in_the_index():
    assert psi({"email": 90, "fax": 10}, {"email": 100}) == pytest.approx(
        (1 - 0.9) * math.log(1 / 0.9) + (FLOOR - 0.1) * math.log(FLOOR / 0.1)
    )


def test_a_mix_with_no_requests_has_no_shares():
    with pytest.raises(ValueError):
        shares({"email": 0})


# level


def test_the_rules_of_thumb_and_their_ends():
    assert level(0.0) == "little shift"
    assert level(0.0999) == "little shift"
    assert level(0.10) == "moderate shift"
    assert level(0.25) == "moderate shift"
    assert level(0.2501) == "significant shift"


# drift


def test_this_week_against_last_month_finds_whatsapp_and_the_new_phone_slice():
    result = drift(MIXES["last_month"], MIXES["this_week"])
    assert result.requests == 2400
    assert result.level == "moderate shift"
    assert result.psi == pytest.approx(0.241, abs=0.001)
    whatsapp = next(row for row in result.rows if row.slice == "whatsapp")
    assert whatsapp.reference == pytest.approx(0.03) and whatsapp.week == pytest.approx(347 / 2400)
    assert result.new == ["phone"] and result.gone == []


def test_against_the_golden_set_the_index_is_small_and_the_new_slice_is_still_named():
    # The golden set already has WhatsApp cases, so the index says little shift; phone has no golden case at all.
    result = drift(MIXES["golden"], MIXES["this_week"])
    assert result.level == "little shift"
    assert result.new == ["phone"]


def test_rows_list_the_references_slices_first_then_the_new_ones_with_unfloored_shares():
    result = drift({"portal": 1, "email": 3}, {"email": 1500, "phone": 500})
    assert [row.slice for row in result.rows] == ["portal", "email", "phone"]
    assert [(row.reference, row.week) for row in result.rows] == [(0.25, 0.0), (0.75, 0.75), (0.0, 0.25)]
    assert result.new == ["phone"] and result.gone == ["portal"]


def test_new_and_gone_are_sorted_by_name():
    result = drift({"email": 5, "fax": 1, "post": 1}, {"whatsapp": 600, "email": 600, "phone": 600})
    assert result.new == ["phone", "whatsapp"]
    assert result.gone == ["fax", "post"]


def test_a_slice_with_zero_on_both_sides_is_neither_new_nor_gone():
    result = drift({"email": 10, "fax": 0}, {"email": 2000, "fax": 0})
    assert result.new == [] and result.gone == []
    assert result.psi == 0


def test_a_slice_listed_with_zero_in_the_reference_is_new():
    result = drift({"email": 10, "phone": 0}, {"email": 1900, "phone": 100})
    assert result.new == ["phone"]


def test_a_quiet_week_is_not_measured_but_its_new_slices_are_still_named():
    result = drift(MIXES["last_month"], MIXES["quiet_week"])
    assert result.requests == 600 < MIN_REQUESTS
    assert result.psi is None and result.level is None
    quiet_new = drift({"email": 10}, {"email": 300, "phone": 20})
    assert quiet_new.psi is None and quiet_new.new == ["phone"]


def test_a_week_of_exactly_the_minimum_is_measured():
    result = drift({"email": 1}, {"email": MIN_REQUESTS})
    assert result.psi == 0 and result.level == "little shift"
    assert drift({"email": 1}, {"email": 10}, minimum=10).psi == 0


def test_a_week_with_no_requests_is_reported_with_every_slice_gone():
    for week in ({}, {"email": 0, "portal": 0}):
        result = drift({"email": 10, "portal": 5}, week)
        assert result.requests == 0
        assert result.psi is None and result.level is None
        assert result.gone == ["email", "portal"] and result.new == []
        assert [(row.slice, row.week) for row in result.rows] == [("email", 0.0), ("portal", 0.0)]
    assert drift({"email": 10}, {}, minimum=0).psi is None
