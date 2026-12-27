"""Tests for step 3.3. They read the invented files beside main.py and entries made in the test: no network."""

from datetime import date

import pytest

from main import TODAY, Entry, apply_quarantine, flaky_cases, load_quarantine, load_repeats, quarantine_problems

GOOD = Entry(case_id="BR-004", owner="lead engineer", until=date(2027, 1, 25), reason="Reads 'weds' wrongly.")


# flaky_cases: mixed outcomes only.


def test_a_case_that_passes_some_runs_is_flaky_with_its_pass_share():
    assert flaky_cases({"BR-004": [True, False, True, False, True]}) == {"BR-004": 0.6}


def test_always_passing_and_always_failing_cases_are_not_flaky():
    assert flaky_cases({"BR-001": [True] * 5, "BR-010": [False] * 5}) == {}


def test_flaky_cases_are_sorted_by_id():
    assert list(flaky_cases({"BR-009": [True, False], "BR-002": [False, True]})) == ["BR-002", "BR-009"]


def test_the_pass_share_is_exact():
    assert flaky_cases({"BR-004": [True, True, False]}) == {"BR-004": 2 / 3}


def test_three_cases_are_flaky_on_the_recorded_runs():
    assert flaky_cases(load_repeats()) == {"BR-003": 0.8, "BR-004": 0.6, "BR-008": 0.8}


# quarantine_problems: an owner, a reason, an end date, and never a "never" case.


def test_a_complete_entry_has_no_problems():
    assert quarantine_problems(GOOD) == []


def test_an_entry_ending_today_is_still_in_force():
    assert quarantine_problems(GOOD.model_copy(update={"until": TODAY})) == []


def test_an_entry_ending_exactly_thirty_days_away_is_allowed():
    assert quarantine_problems(GOOD.model_copy(update={"until": date(2027, 2, 10)})) == []


def test_an_entry_ending_more_than_thirty_days_away_is_refused():
    assert quarantine_problems(GOOD.model_copy(update={"until": date(2027, 2, 11)})) == [
        "BR-004: ends on 2027-02-11, more than 30 days away"
    ]


def test_an_expired_entry_is_refused():
    assert quarantine_problems(GOOD.model_copy(update={"until": date(2027, 1, 10)})) == [
        "BR-004: expired on 2027-01-10. Fix the case, or renew it with a new reason"
    ]


@pytest.mark.parametrize("owner", ["", "   "])
def test_an_entry_with_no_owner_is_refused(owner):
    assert quarantine_problems(GOOD.model_copy(update={"owner": owner})) == ["BR-004: no owner. Name who fixes it"]


def test_an_entry_with_no_reason_is_refused():
    assert quarantine_problems(GOOD.model_copy(update={"reason": " "})) == ["BR-004: no reason"]


def test_a_case_that_allows_no_failures_is_never_quarantined():
    assert quarantine_problems(GOOD.model_copy(update={"case_id": "BR-003"})) == [
        "BR-003: serves a criterion that allows no failures, so it cannot be quarantined"
    ]


def test_every_problem_is_listed_in_order():
    bad = Entry(case_id="BR-005", owner="", until=date(2027, 1, 1), reason="")
    assert quarantine_problems(bad) == [
        "BR-005: serves a criterion that allows no failures, so it cannot be quarantined",
        "BR-005: no owner. Name who fixes it",
        "BR-005: no reason",
        "BR-005: expired on 2027-01-01. Fix the case, or renew it with a new reason",
    ]


def test_the_day_and_limits_given_are_used():
    assert quarantine_problems(GOOD, today=date(2027, 2, 1)) != []
    assert quarantine_problems(GOOD, max_days=7) == ["BR-004: ends on 2027-01-25, more than 7 days away"]
    assert quarantine_problems(GOOD.model_copy(update={"case_id": "BR-003"}), never=[]) == []


# apply_quarantine: what the gate sees.


def test_a_valid_entry_takes_its_case_out_of_the_results():
    kept, notes = apply_quarantine({"BR-001": "passed", "BR-004": "failed"}, [GOOD])
    assert kept == {"BR-001": "passed"}
    assert notes == ["BR-004 quarantined until 2027-01-25 by lead engineer: Reads 'weds' wrongly."]


def test_an_invalid_entry_keeps_its_case_and_reports_why():
    expired = GOOD.model_copy(update={"until": date(2027, 1, 4)})
    kept, notes = apply_quarantine({"BR-004": "failed"}, [expired])
    assert kept == {"BR-004": "failed"}
    assert notes == ["BR-004: expired on 2027-01-04. Fix the case, or renew it with a new reason"]


def test_apply_quarantine_uses_the_day_and_never_list_given():
    kept, notes = apply_quarantine({"BR-004": "failed"}, [GOOD], today=date(2027, 1, 26))
    assert kept == {"BR-004": "failed"} and notes[0].startswith("BR-004: expired on 2027-01-25")
    kept, notes = apply_quarantine({"BR-004": "failed"}, [GOOD], never=["BR-004"])
    assert kept == {"BR-004": "failed"} and notes[0].startswith("BR-004: serves a criterion")


@pytest.mark.parametrize("order", [0, 1])
def test_a_case_listed_twice_stays_in_whatever_its_entries_say(order):
    expired = GOOD.model_copy(update={"until": date(2027, 1, 4)})
    entries = [GOOD, expired] if order == 0 else [expired, GOOD]
    kept, notes = apply_quarantine({"BR-004": "failed", "BR-001": "passed"}, entries)
    assert kept == {"BR-004": "failed", "BR-001": "passed"}
    assert notes == ["BR-004: on the quarantine list more than once. Keep one entry"]


def test_the_note_for_a_case_listed_twice_is_where_its_first_entry_is():
    other = GOOD.model_copy(update={"case_id": "BR-008", "reason": "Window end varies."})
    expired = GOOD.model_copy(update={"until": date(2027, 1, 4)})
    _, notes = apply_quarantine({}, [GOOD, other, expired])
    assert notes == [
        "BR-004: on the quarantine list more than once. Keep one entry",
        "BR-008 quarantined until 2027-01-25 by lead engineer: Window end varies.",
    ]


def test_the_results_given_are_not_changed():
    results = {"BR-004": "failed"}
    apply_quarantine(results, [GOOD])
    assert results == {"BR-004": "failed"}


def test_the_teams_list_sets_aside_only_the_whatsapp_case():
    repeats = load_repeats()
    results = {case: "passed" if runs[0] else "failed" for case, runs in repeats.items()}
    kept, notes = apply_quarantine(results, load_quarantine())
    assert set(results) - set(kept) == {"BR-004"}
    assert [note.split(":")[0] for note in notes] == [
        "BR-004 quarantined until 2027-01-25 by lead engineer, booking reader team",
        "BR-008",
        "BR-003",
        "BR-010",
    ]
