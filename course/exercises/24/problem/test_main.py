"""Tests for step 2.3. They read the invented runs beside main.py and runs made in the test: no network, no model."""

from main import PINNED, Labelled, Run, agreement, lenient_by_slice, load, model_alert, regressions

NEWER = "claude-haiku-5-5-20270301"


def run(case_id, verdict="pass", model=PINNED):
    return Run(case_id=case_id, verdict=verdict, model=model)


def note(id, slice="channel:email", planner="fail"):
    return Labelled(id=id, slice=slice, planner=planner)


# model_alert: the reply says which snapshot answered.


def test_replies_from_the_pinned_snapshot_raise_no_alert():
    assert model_alert([run("A"), run("B")]) is None


def test_a_reply_from_another_snapshot_raises_the_alert():
    assert model_alert([run("A"), run("B", model=NEWER)]) == (
        f"The judge answered as {NEWER} instead of {PINNED}: replay the frozen sample before its verdicts count."
    )


def test_several_other_models_are_listed_sorted_once_each():
    runs = [run("A", model="model-b"), run("B", model="model-a"), run("C", model="model-b")]
    assert model_alert(runs, pinned="model-z") == (
        "The judge answered as model-a, model-b instead of model-z: replay the frozen sample before its verdicts count."
    )


def test_other_models_are_sorted_whatever_order_they_come_in():
    runs = [run("A", model="claude-haiku-5-5-20270401"), run("B", model=NEWER)]
    assert model_alert(runs) == (
        f"The judge answered as {NEWER}, claude-haiku-5-5-20270401 instead of {PINNED}:"
        " replay the frozen sample before its verdicts count."
    )


def test_the_pinned_snapshot_is_the_one_given():
    assert model_alert([run("A", model=NEWER)], pinned=NEWER) is None
    assert model_alert([run("A")], pinned=NEWER) is not None


def test_runs_with_no_reply_are_ignored():
    assert model_alert([run("A", verdict="no verdict", model=None), run("B")]) is None


# lenient_by_slice: on the planner's failed notes, slice by slice.


def test_lenient_passes_are_counted_out_of_the_planners_failed_notes():
    frozen = [note("A"), note("B"), note("C", planner="pass")]
    runs = [run("A", "pass"), run("B", "fail"), run("C", "fail")]
    assert lenient_by_slice(runs, frozen) == {"channel:email": (1, 2)}


def test_a_no_verdict_is_left_out_of_both_numbers():
    frozen = [note("A"), note("B")]
    assert lenient_by_slice([run("A", "no verdict", None), run("B", "fail")], frozen) == {"channel:email": (0, 1)}


def test_runs_are_matched_to_notes_by_id_not_by_position():
    frozen = [note("A", slice="channel:portal"), note("B", slice="channel:email")]
    runs = [run("B", "pass"), run("A", "fail")]
    assert lenient_by_slice(runs, frozen) == {"channel:email": (1, 1), "channel:portal": (0, 1)}


def test_slices_come_out_sorted():
    frozen = [note("A", slice="channel:whatsapp"), note("B", slice="channel:email")]
    assert list(lenient_by_slice([run("A"), run("B")], frozen)) == ["channel:email", "channel:whatsapp"]


# regressions: accepted before, not accepted now.


def test_a_slice_that_stays_acceptable_is_no_regression():
    assert regressions({"channel:portal": (0, 30)}, {"channel:portal": (0, 30)}) == []


def test_a_slice_that_lets_more_bad_notes_through_is_a_regression():
    assert regressions({"channel:email": (1, 40)}, {"channel:email": (4, 40)}) == [
        "channel:email: lenient on 1 of 40 failed notes with the old judge and 4 of 40 with the new one"
    ]


def test_a_slice_the_old_judge_was_not_accepted_on_is_not_reported():
    assert regressions({"channel:whatsapp": (6, 24)}, {"channel:whatsapp": (9, 24)}) == []


def test_a_slice_missing_from_the_new_run_is_a_regression():
    assert regressions({"channel:portal": (0, 30)}, {}) == [
        "channel:portal: lenient on 0 of 30 failed notes with the old judge and 0 of 0 with the new one"
    ]


def test_too_few_failed_notes_in_the_new_run_is_a_regression():
    assert regressions({"channel:portal": (0, 30)}, {"channel:portal": (0, 10)}) != []


# The provider's update.


def frozen_and_runs():
    frozen = [Labelled.model_validate(item) for item in load("frozen.jsonl")]
    old = [Run.model_validate(item) for item in load("old.jsonl")]
    new = [Run.model_validate(item) for item in load("new.jsonl")]
    return frozen, old, new


def test_the_update_is_caught_by_the_model_in_the_replies():
    _, old, new = frozen_and_runs()
    assert model_alert(old) is None
    assert model_alert(new) is not None and NEWER in model_alert(new)


def test_the_new_judge_agrees_more_overall_and_regresses_on_email():
    frozen, old, new = frozen_and_runs()
    old_agree, old_marked = agreement(old, frozen)
    new_agree, new_marked = agreement(new, frozen)
    assert new_agree / new_marked > old_agree / old_marked
    assert regressions(lenient_by_slice(old, frozen), lenient_by_slice(new, frozen)) == [
        "channel:email: lenient on 1 of 40 failed notes with the old judge and 4 of 40 with the new one"
    ]
