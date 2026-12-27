"""Tests for step 2.4. The judge is a fake function made in the test: nothing is called and nothing is spent."""

import hashlib
import json

import pytest

from main import PRICE_IN, PRICE_OUT, TODAY, Case, Outcome, cache_key, cheap_check, estimate, fake_judge, judge_all

GOOD = "The postcode CV34 is partial: confirm the full postcode."


def case(id="A", request="Pallet to CV34, morning please.", note=GOOD):
    return Case(id=id, request=request, note=note)


class Judge:
    """A fake judge that records every case it is called with."""

    def __init__(self, verdict="pass", tokens=(200, 30)):
        self.calls = []
        self.verdict = verdict
        self.tokens = tokens

    def __call__(self, case):
        self.calls.append(case.id)
        return self.verdict, *self.tokens


COST = 200 * PRICE_IN / 1_000_000 + 30 * PRICE_OUT / 1_000_000

# cache_key: everything a verdict depends on, and nothing else.


def test_the_key_is_sha256_of_the_four_parts():
    payload = json.dumps(["handover-note@v2", "claude-haiku-5-5-20261201", case().request, GOOD], ensure_ascii=False)
    assert cache_key(case()) == hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_the_same_note_on_two_cases_is_one_key():
    assert cache_key(case(id="A")) == cache_key(case(id="B"))


@pytest.mark.parametrize(
    "changes",
    [{"rubric_version": "handover-note@v3"}, {"model": "claude-haiku-5-5-20270301"}],
)
def test_a_new_rubric_or_model_is_a_new_key(changes):
    assert cache_key(case(), **changes) != cache_key(case())


def test_a_different_request_or_note_is_a_new_key():
    assert cache_key(case(request="Pallet to LE3.")) != cache_key(case())
    assert cache_key(case(note=GOOD + "!")) != cache_key(case())


def test_text_outside_ascii_is_kept_as_written():
    accented = case(note="Café on the corner: postcode partial.")
    payload = json.dumps(
        ["handover-note@v2", "claude-haiku-5-5-20261201", accented.request, accented.note], ensure_ascii=False
    )
    assert cache_key(accented) == hashlib.sha256(payload.encode("utf-8")).hexdigest()


# cheap_check: fail on sight what code can fail.


@pytest.mark.parametrize("note", ["", "   ", "\n"])
def test_an_empty_note_fails_on_sight(note):
    assert cheap_check(note) == "the note is empty"


@pytest.mark.parametrize("note", ["Partial postcode.", "No.", "see the request"])
def test_a_note_of_fewer_than_four_words_fails_on_sight(note):
    assert cheap_check(note) == "the note is too short to give a reason"


@pytest.mark.parametrize("note", ["Could not book this one.", "COULD NOT BOOK THIS ONE", "could not, book this one!"])
def test_a_boilerplate_note_fails_on_sight(note):
    assert cheap_check(note) == "the note gives no reason"


@pytest.mark.parametrize("note", ["Please see the request below.", "This needs a planner to check!"])
def test_every_boilerplate_note_has_four_or_more_words_and_fails_on_sight(note):
    assert cheap_check(note) == "the note gives no reason"


def test_a_three_word_note_is_too_short_even_if_it_sounds_like_boilerplate():
    assert cheap_check("Needs a planner.") == "the note is too short to give a reason"


def test_a_four_word_note_that_is_not_boilerplate_needs_the_judge():
    assert cheap_check("Partial postcode, please confirm.") is None


def test_a_note_that_could_give_a_reason_needs_the_judge():
    assert cheap_check(GOOD) is None
    assert cheap_check("Legal documents always go to a planner.") is None


# judge_all: checks, cache, budget, then the judge.


def test_a_note_that_fails_on_sight_never_reaches_the_judge():
    judge = Judge()
    outcomes, spent = judge_all([case(note="Please check.")], judge, {}, budget=1.0)
    assert outcomes == [Outcome(case_id="A", verdict="fail", source="check")]
    assert (judge.calls, spent) == ([], 0.0)


def test_a_note_that_fails_on_sight_is_failed_even_when_the_cache_has_a_pass():
    judge = Judge()
    note = case(note="Could not book this one.")
    outcomes, _ = judge_all([note], judge, {cache_key(note): "pass"}, budget=1.0)
    assert outcomes == [Outcome(case_id="A", verdict="fail", source="check")] and judge.calls == []


def test_a_judged_note_is_paid_for_and_cached():
    judge, cache = Judge(), {}
    outcomes, spent = judge_all([case()], judge, cache, budget=1.0)
    assert outcomes == [Outcome(case_id="A", verdict="pass", source="judge")]
    assert spent == pytest.approx(COST)
    assert cache == {cache_key(case()): "pass"}


def test_a_repeated_note_comes_from_the_cache_for_free():
    judge = Judge()
    outcomes, spent = judge_all([case(id="A"), case(id="B")], judge, {}, budget=1.0)
    assert [outcome.source for outcome in outcomes] == ["judge", "cache"]
    assert judge.calls == ["A"] and spent == pytest.approx(COST)


def test_a_cache_from_an_earlier_run_is_used():
    judge = Judge()
    outcomes, _ = judge_all([case()], judge, {cache_key(case()): "fail"}, budget=1.0)
    assert outcomes == [Outcome(case_id="A", verdict="fail", source="cache")] and judge.calls == []


def test_the_budget_is_checked_before_the_call():
    judge = Judge()
    budget = estimate(case()) - 0.000001
    outcomes, spent = judge_all([case()], judge, {}, budget=budget)
    assert outcomes == [Outcome(case_id="A", verdict="no verdict", source="budget")]
    assert (judge.calls, spent) == ([], 0.0)


def test_a_call_whose_estimate_fits_exactly_is_made():
    judge = Judge()
    outcomes, _ = judge_all([case()], judge, {}, budget=estimate(case()))
    assert outcomes[0].source == "judge"


def test_the_budget_counts_what_was_spent_not_what_was_estimated():
    # Each call is estimated at about 0.00078 dollars and costs 0.00035; after two calls 0.0007 is spent.
    judge = Judge()
    cases = [case(id=str(n), note=f"{GOOD} Case {n}.") for n in range(3)]
    outcomes, spent = judge_all(cases, judge, {}, budget=0.0012)
    assert [outcome.source for outcome in outcomes] == ["judge", "judge", "budget"]
    assert spent == pytest.approx(2 * COST)


def test_a_budget_refusal_is_not_cached():
    cache = {}
    judge_all([case()], Judge(), cache, budget=0.0)
    assert cache == {}


def test_a_failing_verdict_from_the_judge_is_cached_too():
    cache = {}
    judge_all([case()], Judge(verdict="fail"), cache, budget=1.0)
    assert cache == {cache_key(case()): "fail"}


# The day's notes.


def test_the_day_uses_two_calls_for_six_notes_and_stops_at_the_budget():
    outcomes, spent = judge_all(TODAY, fake_judge, {}, budget=0.0012)
    assert [(outcome.case_id, outcome.verdict, outcome.source) for outcome in outcomes] == [
        ("HN-11", "pass", "judge"),
        ("HN-12", "fail", "check"),
        ("HN-13", "pass", "judge"),
        ("HN-14", "pass", "cache"),
        ("HN-15", "fail", "check"),
        ("HN-16", "no verdict", "budget"),
    ]
    assert spent == pytest.approx(2 * COST)
