"""Tests for step 2.2. They read the invented sample beside main.py and rows made in the test: no network, no model."""

import itertools

import pytest

from main import Counts, Row, decide, lenient_rate, load_rows, slice_counts

IDS = itertools.count(1)


def row(slice="channel:email", judge="pass", planner="pass"):
    return Row(id=f"T-{next(IDS)}", slice=slice, judge=judge, planner=planner)


def counts(planner_fails, lenient, labelled=None):
    labelled = labelled if labelled is not None else planner_fails
    return Counts(labelled=labelled, agree=labelled - lenient, lenient=lenient, harsh=0, planner_fails=planner_fails)


# slice_counts: compare only where both marked.


def test_each_kind_of_agreement_and_disagreement_is_counted():
    rows = [row(judge="pass", planner="pass"), row(judge="fail", planner="fail"), row(judge="pass", planner="fail")]
    rows.append(row(judge="fail", planner="pass"))
    assert slice_counts(rows) == {"channel:email": Counts(labelled=4, agree=2, lenient=1, harsh=1, planner_fails=2)}


def test_unlabelled_rows_and_no_verdicts_are_left_out():
    rows = [row(planner=None), row(judge="no verdict", planner="fail"), row(judge="fail", planner="fail")]
    assert slice_counts(rows) == {"channel:email": Counts(labelled=1, agree=1, lenient=0, harsh=0, planner_fails=1)}


def test_slices_are_counted_separately_in_sorted_order():
    rows = [row(slice="channel:whatsapp", judge="pass", planner="fail"), row(slice="channel:email")]
    result = slice_counts(rows)
    assert list(result) == ["channel:email", "channel:whatsapp"]
    assert result["channel:whatsapp"].lenient == 1 and result["channel:email"].lenient == 0


def test_a_slice_with_nothing_comparable_is_not_in_the_result():
    assert slice_counts([row(slice="service:hazardous", planner=None)]) == {}


# lenient_rate: on the notes the planner failed.


def test_the_lenient_rate_is_out_of_the_planners_failed_notes():
    rate, low, high = lenient_rate(Counts(labelled=90, agree=86, lenient=1, harsh=3, planner_fails=40))
    assert rate == pytest.approx(1 / 40)
    assert (low, high) == pytest.approx((0.0044, 0.1288), abs=5e-5)


def test_no_lenient_passes_still_has_an_upper_end():
    rate, low, high = lenient_rate(counts(30, 0))
    assert (rate, low) == (0.0, 0.0)
    assert high == pytest.approx(1.96**2 / (30 + 1.96**2))


def test_a_slice_where_the_planner_failed_nothing_has_no_rate():
    assert lenient_rate(Counts(labelled=5, agree=5, lenient=0, harsh=0, planner_fails=0)) is None


# decide: a written decision per slice.


def test_a_slice_with_a_low_lenient_rate_on_enough_notes_is_accepted():
    assert decide({"channel:portal": counts(30, 0)}) == {
        "channel:portal": "accepted: lenient on at most 11% of failed notes"
    }


def test_a_lenient_slice_is_not_accepted_with_how_lenient_it_may_be():
    assert decide({"channel:whatsapp": counts(24, 6)}) == {
        "channel:whatsapp": "not accepted: lenient on up to 45% of failed notes, above 15%"
    }


def test_too_few_failed_notes_is_not_accepted_whatever_the_rate():
    assert decide({"service:hazardous": counts(6, 0)}) == {
        "service:hazardous": "not accepted: 6 failed notes labelled, at least 20 needed"
    }


def test_a_slice_with_no_failed_note_needs_more_labels():
    assert decide({"channel:sms": counts(0, 0, labelled=8)}) == {
        "channel:sms": "not accepted: 0 failed notes labelled, at least 20 needed"
    }


def test_the_bar_and_the_minimum_are_the_ones_given():
    assert decide({"channel:email": counts(40, 1)}, max_lenient=0.10) == {
        "channel:email": "not accepted: lenient on up to 13% of failed notes, above 10%"
    }
    assert decide({"channel:email": counts(40, 1)}, min_fails=50) == {
        "channel:email": "not accepted: 40 failed notes labelled, at least 50 needed"
    }


def test_exactly_the_minimum_of_failed_notes_is_enough():
    # With a bar of 20%, 0 lenient of 20 failed notes has an upper end of 16%: accepted. One note fewer is too few.
    assert decide({"channel:email": counts(20, 0)}, max_lenient=0.2) == {
        "channel:email": "accepted: lenient on at most 16% of failed notes"
    }
    assert decide({"channel:email": counts(19, 0)}, max_lenient=0.2) == {
        "channel:email": "not accepted: 19 failed notes labelled, at least 20 needed"
    }


def test_a_rate_whose_upper_end_is_exactly_the_bar_is_accepted():
    high = lenient_rate(counts(30, 0))[2]
    assert decide({"channel:portal": counts(30, 0)}, max_lenient=high)["channel:portal"].startswith("accepted")


# The planners' sample.


def test_the_judge_counts_on_email_and_portal_only():
    decisions = decide(slice_counts(load_rows()))
    assert decisions == {
        "channel:email": "accepted: lenient on at most 13% of failed notes",
        "channel:portal": "accepted: lenient on at most 11% of failed notes",
        "channel:whatsapp": "not accepted: lenient on up to 45% of failed notes, above 15%",
        "service:hazardous": "not accepted: 6 failed notes labelled, at least 20 needed",
    }


def test_pooled_over_every_slice_the_judge_would_look_acceptable():
    by_slice = slice_counts(load_rows())
    pooled = Counts(
        labelled=sum(c.labelled for c in by_slice.values()),
        agree=sum(c.agree for c in by_slice.values()),
        lenient=sum(c.lenient for c in by_slice.values()),
        harsh=sum(c.harsh for c in by_slice.values()),
        planner_fails=sum(c.planner_fails for c in by_slice.values()),
    )
    assert decide({"all": pooled}) == {"all": "accepted: lenient on at most 14% of failed notes"}
