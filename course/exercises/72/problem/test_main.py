"""Tests for step 7.2. The spec, the agreement, the registry and the run are files beside main.py: no model is
called and the same report comes every time."""

import pytest

from main import (
    Result,
    acceptance_report,
    criterion_result,
    failures_by_slice,
    load_agreement,
    load_run,
    load_sets,
    load_spec,
    run_problems,
)

SPEC = load_spec()
RUN = load_run()
AGREEMENT = load_agreement()
SETS = load_sets()


def report():
    return acceptance_report(RUN, SPEC, AGREEMENT, SETS)


def criterion(name, **fields):
    found = next(item for item in SPEC.criteria if item.id == name)
    return found.model_copy(update=fields)


def results(passed, failed, name="C2", slice_="channel:email"):
    return [
        Result(case=f"BR-{number:04d}", criterion=name, slice=slice_, passed=number < passed, labelled_by="planner")
        for number in range(passed + failed)
    ]


# run_problems


def test_the_recorded_run_is_the_agreed_one():
    assert run_problems(RUN, SPEC, AGREEMENT, SETS) == []


def test_a_run_on_another_commit_is_not_the_acceptance_run():
    run = RUN.model_copy(update={"commit": "4c1f0aa"})
    assert run_problems(run, SPEC, AGREEMENT, SETS) == [
        "the run is on commit 4c1f0aa, and the agreed commit is 9b7e4d2"
    ]


def test_a_run_on_another_spec_version_is_reported():
    run = RUN.model_copy(update={"spec_version": 2})
    assert run_problems(run, SPEC, AGREEMENT, SETS) == [
        "the run measured booking-reader-spec version 2, and the spec is booking-reader-spec version 1"
    ]


def test_the_run_uses_the_agreed_set_version_with_the_registrys_hash():
    other = RUN.model_copy(update={"sets": {"bookings-golden@v2": "a83f10c6d2e4"}})
    assert run_problems(other, SPEC, AGREEMENT, SETS) == [
        "the run did not use bookings-golden@v3",
        "the run used bookings-golden@v2, which was not agreed",
    ]
    edited = RUN.model_copy(update={"sets": {"bookings-golden@v3": "5d0e2a7c41b9"}})
    assert run_problems(edited, SPEC, AGREEMENT, SETS) == [
        "the run's bookings-golden@v3 has hash 5d0e2a7c41b9, and the registry's is e19c47b02d5a"
    ]


def test_a_run_on_the_agreed_set_is_still_wrong_when_the_spec_measures_on_another():
    older = AGREEMENT.model_copy(update={"sets": ["bookings-golden@v2"]})
    run = RUN.model_copy(update={"sets": {"bookings-golden@v2": "a83f10c6d2e4"}})
    assert run_problems(run, SPEC, older, SETS) == [
        "C2 is measured on bookings-golden@v3, which the agreement does not name",
        "C3 is measured on bookings-golden@v3, which the agreement does not name",
        "C4 is measured on bookings-golden@v3, which the agreement does not name",
        "C6 is measured on bookings-golden@v3, which the agreement does not name",
        "C7 is measured on bookings-golden@v3, which the agreement does not name",
    ]


def test_every_case_has_one_result_and_every_criterion_its_cases():
    first = RUN.results[0]
    extra = Result(case="BR-9001", criterion="C9", slice="channel:email", passed=True, labelled_by="planner")
    run = RUN.model_copy(update={"results": [*RUN.results[1:], first, first, extra]})
    assert run_problems(run, SPEC, AGREEMENT, SETS) == [
        "BR-0001 has two results for C2",
        "BR-9001 has a result for C9, which the spec does not hold",
        "C2 has 191 results, and the spec says 190 cases",
    ]
    shorter = RUN.model_copy(update={"results": [item for item in RUN.results if item.case != "BR-0301"]})
    assert run_problems(shorter, SPEC, AGREEMENT, SETS) == ["C4 has 299 results, and the spec says 300 cases"]


# criterion_result


def test_a_point_score_above_the_bar_is_not_shown_when_the_interval_reaches_below_it():
    result = criterion_result(criterion("C2"), RUN.results)
    assert (result.passed, result.cases, result.status) == (188, 190, "not shown")
    assert result.low == pytest.approx(0.9624, abs=1e-4)
    assert result.sentence == (
        "not shown: 188 of 190 passed (98.9%), at or above the bar of 98.0%, but the 95% interval reaches down to"
        " 96.2%, so this run cannot show that the bar is met"
    )


def test_met_means_the_whole_interval_is_at_or_above_the_bar():
    result = criterion_result(criterion("C4"), RUN.results)
    assert (result.passed, result.cases, result.status) == (296, 300, "met")
    assert result.sentence == (
        "met: 296 of 300 passed (98.7%), and the whole 95% interval, 96.6% to 99.5%, is at or above the bar of 95.0%"
    )


def test_not_met_means_the_whole_interval_is_below_the_bar():
    result = criterion_result(criterion("C6"), RUN.results)
    assert (result.passed, result.status) == (31, "not met")
    assert result.sentence == (
        "not met: 31 of 40 passed (77.5%), and the whole 95% interval, 62.5% to 87.7%, is below the bar of 90.0%"
    )


def test_a_point_score_below_the_bar_is_not_shown_when_the_interval_reaches_above_it():
    result = criterion_result(criterion("C2", bar=0.9), results(17, 3))
    assert result.status == "not shown"
    assert result.sentence == (
        "not shown: 17 of 20 passed (85.0%), below the bar of 90.0%, but the 95% interval reaches up to 94.8%,"
        " so this run cannot show that the bar is missed"
    )


def test_a_bar_of_1_is_met_by_every_case_passing_and_missed_by_one_failure():
    met = criterion_result(criterion("C3"), RUN.results)
    assert (met.status, met.high) == ("met", 1.0)
    assert met.sentence == "met: all 24 cases passed; a bar of 100.0% is held by every case passing, not by an interval"
    missed = criterion_result(criterion("C3"), results(23, 1, "C3"))
    assert missed.status == "not met"
    assert missed.sentence == "not met: 1 of 24 cases failed, and a bar of 100.0% allows none"


def test_a_bar_is_written_as_the_spec_states_it_never_rounded_up_to_100_percent():
    result = criterion_result(criterion("C2", bar=0.99999), results(300, 0))
    assert result.sentence == (
        "not shown: 300 of 300 passed (100.0%), at or above the bar of 99.999%, but the 95% interval reaches down to"
        " 98.7%, so this run cannot show that the bar is met"
    )
    assert "| 99.999% |" in acceptance_report(
        RUN,
        SPEC.model_copy(update={"criteria": [criterion("C2", bar=0.99999), *SPEC.criteria[1:]]}),
        AGREEMENT,
        SETS,
    )


def test_an_end_below_the_bar_is_never_shown_as_the_bar():
    low = criterion_result(criterion("C2", bar=0.9), results(94, 4))
    assert low.sentence == (
        "not shown: 94 of 98 passed (95.9%), at or above the bar of 90.0%, but the 95% interval reaches down to just"
        " under 90.0%, so this run cannot show that the bar is met"
    )
    high = criterion_result(criterion("C2", bar=0.9), results(28, 7))
    assert high.sentence == (
        "not met: 28 of 35 passed (80.0%), and the whole 95% interval, 64.1% to just under 90.0%, is below the bar of"
        " 90.0%"
    )
    spec = SPEC.model_copy(update={"criteria": [criterion("C2", bar=0.9, cases=35), *SPEC.criteria[1:]]})
    shorter = RUN.model_copy(
        update={"results": [*results(28, 7), *(result for result in RUN.results if result.criterion != "C2")]}
    )
    assert "| 28 of 35 | 64.1% to just under 90.0% | 90.0% | not met |" in acceptance_report(
        shorter, spec, AGREEMENT, SETS
    )


def test_a_criterion_with_no_results_is_an_error():
    with pytest.raises(ValueError, match="C2 has no results"):
        criterion_result(criterion("C2"), [])


# failures_by_slice


def test_failures_are_listed_by_slice_in_the_runs_order():
    assert failures_by_slice(RUN.results) == {
        "channel:email": ["BR-0137 (C2)", "BR-0571 (C4)", "BR-0611 (C6)", "BR-0631 (C6)"],
        "channel:portal": ["BR-0333 (C4)", "BR-0618 (C6)"],
        "channel:whatsapp": [
            "BR-0042 (C2)",
            "BR-0412 (C4)",
            "BR-0458 (C4)",
            "BR-0603 (C6)",
            "BR-0607 (C6)",
            "BR-0615 (C6)",
            "BR-0622 (C6)",
            "BR-0627 (C6)",
            "BR-0636 (C6)",
            "BR-0744 (C7)",
        ],
    }
    assert list(failures_by_slice(list(reversed(RUN.results)))) == [
        "channel:email",
        "channel:portal",
        "channel:whatsapp",
    ]
    assert failures_by_slice(results(5, 0)) == {}


# acceptance_report


def test_the_report_names_the_spec_version_commit_and_set_it_measured():
    lines = report().splitlines()
    assert lines[0] == "# Acceptance report: acme-logistics booking reader"
    assert lines[2] == (
        "Measured against eval spec booking-reader-spec version 1, on commit 9b7e4d2, with bookings-golden@v3"
        " (e19c47b02d5a)."
    )
    assert lines[3] == (
        "Of 614 results, 580 are on cases labelled by the customer's planners and 34 on cases labelled by engineers."
    )


def test_the_report_gives_each_criterion_its_interval_bar_and_result():
    assert "| C2 Postcodes are read correctly. | 188 of 190 | 96.2% to 99.7% | 98.0% | not shown |" in report()
    assert (
        "| C6 A request with a partial postcode goes to a planner. | 31 of 40 | 62.5% to 87.7% | 90.0% | not met |"
        in report()
    )
    assert "- C2 not shown: 188 of 190 passed (98.9%), at or above the bar of 98.0%" in report()


def test_the_report_lists_every_failure_by_slice():
    assert (
        "## Failures by slice\n\n- channel:email: BR-0137 (C2), BR-0571 (C4), BR-0611 (C6), BR-0631 (C6)\n" in report()
    )
    assert "- channel:portal: BR-0333 (C4), BR-0618 (C6)\n" in report()


def test_the_report_is_not_accepted_until_every_criterion_is_met():
    assert report().endswith(
        "## Sign-off\n\n"
        "Overall: not accepted: C2 not shown, C6 not met.\n"
        "- Bookings team lead, acme-logistics (C2, C4, C6): signed ________ date ________\n"
        "- Head of Operations, acme-logistics (C3): signed ________ date ________\n"
        "- Planning desk lead, acme-logistics (C7): signed ________ date ________\n"
    )


def test_a_run_with_every_criterion_met_says_so():
    fixed = [item.model_copy(update={"passed": True}) for item in RUN.results]
    report = acceptance_report(RUN.model_copy(update={"results": fixed}), SPEC, AGREEMENT, SETS)
    assert "Overall: every criterion is met.\n" in report
    assert "## Failures by slice\n\nNone.\n" in report


def test_no_report_is_written_for_a_run_that_is_not_the_agreed_one():
    run = RUN.model_copy(update={"commit": "4c1f0aa", "spec_version": 2})
    with pytest.raises(ValueError) as raised:
        acceptance_report(run, SPEC, AGREEMENT, SETS)
    assert str(raised.value) == (
        "the run measured booking-reader-spec version 2, and the spec is booking-reader-spec version 1; "
        "the run is on commit 4c1f0aa, and the agreed commit is 9b7e4d2"
    )
