"""Tests for step 5.4. The golden set, the reviews and the runs are files beside main.py: no model, no network."""

import pytest
from pydantic import ValidationError

from main import (
    Booking,
    Run,
    load_names,
    load_reviews,
    load_runs,
    load_set,
    next_id,
    next_version,
    ship_problems,
    to_case,
)

NAMES = load_names()


def reviews():
    return {review.trace_id[:8]: review for review in load_reviews()}


def new_cases():
    current = load_set()
    lease, postcode = reviews()["ee88ef37"], reviews()["e0025e6a"]
    return [to_case(lease, next_id(current.cases), NAMES), to_case(postcode, next_id(current.cases, 1), NAMES)]


def run(name, golden, results):
    return Run(run=name, set_version=golden.tag, set_hash=golden.hash, results=results)


# to_case


def test_a_wrong_booking_becomes_a_redacted_case_labelled_by_the_planner():
    case = to_case(reviews()["ee88ef37"], "BR-010", NAMES)
    assert case.id == "BR-010"
    assert case.text == (
        "Signed lease papers for our conveyancer at CV1 2GT, Monday 18 January, any time before 5. [NAME-1], [PHONE-1]."
    )
    assert case.expected == Booking(outcome="hand-over")
    assert case.tags == ("channel:whatsapp",)
    assert case.criteria == ("C3",)
    assert case.labelled_by == "planner"


@pytest.mark.parametrize(
    ("words", "redacted"),
    [
        ("Thanks, Priya. 07700-900123", "Thanks, [NAME-1]. [PHONE-1]"),
        ("Ms Shah, (07700) 900 123", "Ms [NAME-1], [PHONE-1]"),
        ("PRIYA\nSHAH, 07700.900.123", "[NAME-1], [PHONE-1]"),
        ("Priya, +44 (0)7700 900123", "[NAME-1], [PHONE-1]"),
        ("Priya, +44 (7700) 900123", "[NAME-1], [PHONE-1]"),
    ],
    ids=["first name and a dash", "surname and brackets", "a line break and dots", "+44 (0)", "+44 (7700)"],
)
def test_every_part_of_a_name_and_every_way_of_writing_a_mobile_is_redacted(words, redacted):
    review = reviews()["ee88ef37"].model_copy(update={"text": f"Lease papers to CV1 2GT. {words}."})
    assert to_case(review, "BR-010", NAMES).text == f"Lease papers to CV1 2GT. {redacted}."


@pytest.mark.parametrize(
    ("words", "redacted"),
    [
        ("0044 7700 900123", "[PHONE-1]"),
        ("447700900123", "[PHONE-1]"),
        ("07700  900123", "[PHONE-1]"),
        ("07700 \u2013 900123", "[PHONE-1]"),
        ("07700/900123", "[PHONE-1]"),
        ("0770 0900 123", "[PHONE-1]"),
        ("077 00 900 123", "[PHONE-1]"),
        ("024 7600 1234", "[PHONE-1]"),
        ("+44 24 7600 1234", "[PHONE-1]"),
        ("(024) 7600 1234", "[PHONE-1]"),
    ],
    ids=[
        "0044",
        "44",
        "two spaces",
        "en dash",
        "slash",
        "0770 grouping",
        "077 grouping",
        "landline",
        "+44 landline",
        "bracketed landline",
    ],
)
def test_a_golden_case_keeps_no_uk_phone_number_in_the_forms_people_write(words, redacted):
    review = reviews()["ee88ef37"].model_copy(update={"text": f"Lease papers to CV1 2GT. Call {words}."})
    assert to_case(review, "BR-010", NAMES).text == f"Lease papers to CV1 2GT. Call {redacted}."


def test_a_number_right_after_another_is_found_and_a_repeat_gets_its_placeholder():
    review = reviews()["ee88ef37"].model_copy(
        update={"text": "Call 07700 900123 / 024 7600 1234, 07700-900123 or 07700 900123 12 pallets."}
    )
    assert to_case(review, "BR-010", NAMES).text == "Call [PHONE-1] / [PHONE-2], [PHONE-1] or [PHONE-1] 12 pallets."


def test_a_date_and_a_time_stay_in_the_case():
    review = reviews()["ee88ef37"].model_copy(update={"text": "Lease papers to CV1 2GT on 05.01.2027 09 to 12."})
    assert to_case(review, "BR-010", NAMES).text == review.text


@pytest.mark.parametrize(
    ("names", "words", "redacted"),
    [
        (["Siobhan O'Neill-Murphy"], "Ms Murphy and Siobhan O'Neill", "Ms [NAME-1] and [NAME-1] [NAME-1]"),
        (["Mary-Jane Smith"], "Mary Jane here", "[NAME-1] [NAME-1] here"),
        (["Jo Li"], "Thanks, Jo", "Thanks, [NAME-1]"),
    ],
    ids=["hyphenated surname", "hyphenated first name", "two-letter parts"],
)
def test_hyphenated_and_short_names_are_redacted_part_by_part(names, words, redacted):
    review = reviews()["ee88ef37"].model_copy(update={"text": words})
    assert to_case(review, "BR-010", names).text == redacted


def test_every_way_of_writing_the_same_mobile_gets_the_same_placeholder():
    review = reviews()["ee88ef37"].model_copy(
        update={"text": "Lease papers to CV1 2GT. 07700 900123, +44 (0)7700 900123 or +44 7700-900-123."}
    )
    assert to_case(review, "BR-010", NAMES).text == "Lease papers to CV1 2GT. [PHONE-1], [PHONE-1] or [PHONE-1]."


def test_the_case_leads_back_to_its_trace():
    assert to_case(reviews()["e0025e6a"], "BR-011", NAMES).source == "trace:e0025e6a4d161a54ff152dcb39fa732e"


def test_the_case_expects_the_planners_label_not_what_the_reader_booked():
    review = reviews()["e0025e6a"]
    case = to_case(review, "BR-011", NAMES)
    assert case.expected.postcode == "CV7 9JU" and review.booked.postcode == "CV7 9UJ"


def test_a_booking_reviewed_as_right_is_not_a_failure():
    with pytest.raises(ValueError, match="7a3c90d1e5b84f2a0312a4f6c9d0b7e1 was reviewed as right"):
        to_case(reviews()["7a3c90d1"], "BR-010", NAMES)


def test_a_wrong_booking_without_a_label_or_a_criterion_is_refused():
    review = reviews()["ee88ef37"]
    with pytest.raises(ValueError, match="has no label: a planner must say what the right booking is"):
        to_case(review.model_copy(update={"label": None}), "BR-010", NAMES)
    with pytest.raises(ValueError, match="names no criterion"):
        to_case(review.model_copy(update={"criteria": []}), "BR-010", NAMES)


# next_version


def test_the_new_version_holds_the_current_cases_then_the_new_ones():
    current = load_set()
    new_set = next_version(current, new_cases())
    assert new_set.tag == "bookings-golden@v4"
    assert [case.id for case in new_set.cases] == [case.id for case in current.cases] + ["BR-010", "BR-011"]
    assert new_set.hash != current.hash


def test_the_current_version_is_left_as_its_runs_measured_it():
    current = load_set()
    before = (current.tag, current.hash, len(current.cases))
    next_version(current, new_cases())
    assert (current.tag, current.hash, len(current.cases)) == before == ("bookings-golden@v3", "208df8214c34", 6)


def test_a_new_case_that_reuses_an_id_is_refused():
    current = load_set()
    case = new_cases()[0].model_copy(update={"id": "BR-003"})
    with pytest.raises(ValueError, match="BR-003 is already in the set"):
        next_version(current, [case])
    with pytest.raises(ValueError, match="BR-010 is already in the set"):
        next_version(current, [new_cases()[0], new_cases()[0].model_copy(update={"text": "Other words."})])


def test_a_new_case_that_repeats_a_cases_text_is_refused_however_it_is_written():
    current = load_set()
    copy = new_cases()[0].model_copy(
        update={"text": "COURT bundle for DE1 9XX, by 4pm Friday 15 January; signature required"}
    )
    with pytest.raises(ValueError, match="BR-010 repeats BR-003"):
        next_version(current, [copy])
    first, second = new_cases()
    with pytest.raises(ValueError, match="BR-011 repeats BR-010"):
        next_version(current, [first, second.model_copy(update={"text": first.text.upper()})])


def test_no_new_cases_makes_no_new_version():
    with pytest.raises(ValueError, match="no new cases: bookings-golden@v3 stays as it is"):
        next_version(load_set(), [])


def test_a_version_is_frozen():
    with pytest.raises(ValidationError):
        load_set().version = 4  # type: ignore[misc]


def test_a_cases_tags_and_criteria_cannot_be_changed_in_place_so_v3_never_changes():
    current = load_set()
    before = current.hash
    new_set = next_version(current, new_cases())
    with pytest.raises(AttributeError):
        new_set.cases[0].tags.append("edited-in-v4")  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        new_set.cases[0].criteria.append("C9")  # type: ignore[attr-defined]
    with pytest.raises(AttributeError):
        new_cases()[0].tags.append("edited")  # type: ignore[attr-defined]
    assert current.hash == before == "208df8214c34"


# ship_problems


def test_the_recorded_runs_are_ready_once_the_baseline_is_measured_on_the_new_version():
    new_set = next_version(load_set(), new_cases())
    runs = load_runs()
    assert ship_problems(new_set, runs["main-0118-v4"], runs["pr-112"], ["BR-010", "BR-011"]) == []


def test_a_baseline_measured_on_the_old_version_must_be_run_again():
    new_set = next_version(load_set(), new_cases())
    runs = load_runs()
    assert ship_problems(new_set, runs["main-0118"], runs["pr-112"], ["BR-010", "BR-011"]) == [
        "the baseline main-0118 was measured on bookings-golden@v3 (208df8214c34):"
        " run it on bookings-golden@v4 (c039cfc660f4)"
    ]


def test_a_run_that_calls_its_set_v4_but_measured_other_content_is_caught_by_the_hash():
    current = load_set()
    new_set = next_version(current, new_cases())
    relabelled = Run(run="main-0118", set_version="bookings-golden@v4", set_hash=current.hash, results={})
    problems = ship_problems(new_set, relabelled, run("pr-112", new_set, {"BR-010": "passed"}), ["BR-010"])
    assert problems == [
        "the baseline main-0118 was measured on bookings-golden@v4 (208df8214c34):"
        " run it on bookings-golden@v4 (c039cfc660f4)"
    ]


def test_the_candidate_must_be_measured_on_the_new_version_too():
    current = load_set()
    new_set = next_version(current, new_cases())
    baseline = run("main", new_set, {"BR-010": "failed"})
    problems = ship_problems(new_set, baseline, run("pr", current, {}), ["BR-010"])
    assert problems == [
        "the candidate pr was measured on bookings-golden@v3 (208df8214c34):"
        " run it on bookings-golden@v4 (c039cfc660f4)"
    ]


def test_a_new_case_that_passes_on_the_baseline_does_not_show_the_failure():
    new_set = next_version(load_set(), new_cases())
    baseline = run("main", new_set, {"BR-010": "passed", "BR-011": "failed"})
    candidate = run("pr", new_set, {"BR-010": "passed", "BR-011": "passed"})
    assert ship_problems(new_set, baseline, candidate, ["BR-010", "BR-011"]) == [
        "BR-010 passes on the baseline, so it does not show the reviewed failure"
    ]


def test_no_new_case_to_check_is_refused():
    new_set = next_version(load_set(), new_cases())
    runs = load_runs()
    with pytest.raises(ValueError, match="no new case ids: name the cases the reviews added"):
        ship_problems(new_set, runs["main-0118-v4"], runs["pr-112"], [])


def test_an_id_that_is_not_new_or_not_in_the_set_is_reported():
    new_set = next_version(load_set(), new_cases())
    runs = load_runs()
    problems = ship_problems(new_set, runs["main-0118-v4"], runs["pr-112"], ["BR-001", "BR-099", "BR-010"])
    assert problems[:2] == ["BR-001 is not from a reviewed trace", "BR-099 is not in bookings-golden@v4"]
    assert sum("BR-099" in problem for problem in problems) == 1


def test_the_same_run_as_baseline_and_candidate_is_reported():
    new_set = next_version(load_set(), new_cases())
    same = run("pr-112", new_set, {"BR-010": "failed"})
    problems = ship_problems(new_set, same, same, ["BR-010"])
    assert problems[0] == "the baseline and the candidate are the same run, pr-112"


def test_a_new_case_that_still_fails_or_has_no_result_is_reported():
    new_set = next_version(load_set(), new_cases())
    baseline = run("main", new_set, {"BR-010": "failed"})
    candidate = run("pr", new_set, {"BR-010": "failed", "BR-011": "passed"})
    assert ship_problems(new_set, baseline, candidate, ["BR-010", "BR-011"]) == [
        "BR-011 has no result in the baseline",
        "BR-010 still fails with the fix",
    ]
    assert ship_problems(new_set, run("main", new_set, {"BR-010": "failed"}), run("pr", new_set, {}), ["BR-010"]) == [
        "BR-010 has no result in the candidate"
    ]
