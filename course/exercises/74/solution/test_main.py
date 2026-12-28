"""Tests for step 7.3. The spec, the registry and the change requests are files beside main.py: nothing is sent
anywhere and the same result comes every time."""

from datetime import date

import pytest

from main import (
    Approval,
    ChangeRequest,
    apply_change,
    change_problems,
    load_changes,
    load_sets,
    load_spec,
    spec_hash,
    spec_notice,
)

SPEC = load_spec()
SETS = load_sets()
CHANGES = {change.id: change for change in load_changes()}
BOOKINGS = "Bookings team lead, acme-logistics"
ENGINEER = "Lead engineer, booking reader team"
HEAD = "Head of Operations, acme-logistics"
LEAD = "Engagement lead, booking reader team"


def request(kind="bar", approved=(BOOKINGS, ENGINEER), **fields):
    values = {
        "id": "CHG-009",
        "kind": kind,
        "criterion": "C4",
        "bar": 0.96,
        "reason": "Planners ask for a higher bar.",
        "approvals": [Approval(name=name, on=date(2027, 4, 1)) for name in approved],
        "on": date(2027, 4, 1),
    }
    return ChangeRequest(**(values | fields))


def accepted():
    spec = SPEC
    for name in ("CHG-002", "CHG-003", "CHG-004"):
        spec = apply_change(spec, CHANGES[name], SETS)
    return spec


# change_problems


def test_a_lower_bar_approved_by_the_supplier_alone_is_refused():
    assert change_problems(CHANGES["CHG-001"], SPEC, SETS) == [f"CHG-001 is not approved by {BOOKINGS}"]


def test_a_bar_needs_both_of_its_criterions_owners():
    assert change_problems(request(), SPEC, SETS) == []
    assert change_problems(request(approved=(BOOKINGS,)), SPEC, SETS) == [f"CHG-009 is not approved by {ENGINEER}"]
    # Two approvals by the customer's side are still not the supplier's.
    assert change_problems(request(approved=(BOOKINGS, HEAD)), SPEC, SETS) == [f"CHG-009 is not approved by {ENGINEER}"]


def test_an_approval_is_matched_without_case_or_spaces_at_the_ends():
    assert (
        change_problems(request(approved=(" bookings team lead, ACME-logistics", ENGINEER.upper())), SPEC, SETS) == []
    )


def test_the_model_and_the_judge_need_the_spec_signatories():
    model = request("model", criterion=None, bar=None, model="claude-haiku-5-5-20270301")
    assert change_problems(model, SPEC, SETS) == [
        f"CHG-009 is not approved by {HEAD}",
        f"CHG-009 is not approved by {LEAD}",
    ]
    assert change_problems(model.model_copy(update={"approvals": CHANGES["CHG-003"].approvals}), SPEC, SETS) == []


def test_every_change_gives_a_reason():
    assert change_problems(request(reason="  "), SPEC, SETS) == ["CHG-009 gives no reason"]


def test_a_bar_or_a_set_names_a_criterion_of_the_spec():
    assert change_problems(request(criterion="C9", reason=""), SPEC, SETS) == [
        "CHG-009 gives no reason",
        "CHG-009 names no criterion of the spec",
    ]
    assert change_problems(request(criterion=None), SPEC, SETS) == ["CHG-009 names no criterion of the spec"]


def test_a_new_bar_is_above_0_and_at_most_1():
    assert change_problems(request(bar=None), SPEC, SETS) == ["CHG-009 gives no bar above 0 and at most 1"]
    assert change_problems(request(bar=0), SPEC, SETS) == ["CHG-009 gives no bar above 0 and at most 1"]


def test_a_new_set_version_is_in_the_registry_with_the_cases_it_holds():
    change = CHANGES["CHG-002"]
    assert change_problems(change, SPEC, SETS) == []
    assert change_problems(change.model_copy(update={"golden_set": "bookings-golden@v5"}), SPEC, SETS) == [
        "CHG-002: bookings-golden@v5 is not in the registry"
    ]
    assert change_problems(change.model_copy(update={"cases": 250}), SPEC, SETS) == [
        "CHG-002: bookings-golden@v4 holds 240 cases for C2, not 250"
    ]
    assert change_problems(change.model_copy(update={"cases": None}), SPEC, SETS) == [
        "CHG-002 gives no set version and number of cases"
    ]


def test_a_new_judge_is_accepted_slice_by_slice_again():
    change = CHANGES["CHG-004"]
    assert change_problems(change, SPEC, SETS) == []
    assert change_problems(change.model_copy(update={"accepted_slices": None}), SPEC, SETS) == [
        "CHG-004 gives no accepted slices for the new judge"
    ]
    assert change_problems(change.model_copy(update={"model": None}), SPEC, SETS) == [
        "CHG-004 gives no judge model or rubric"
    ]
    assert change_problems(change.model_copy(update={"model": "  "}), SPEC, SETS) == ["CHG-004 gives no model"]
    assert change_problems(change.model_copy(update={"model": ""}), SPEC, SETS) == ["CHG-004 gives no model"]
    assert change_problems(change.model_copy(update={"rubric": " "}), SPEC, SETS) == ["CHG-004 gives no rubric"]
    assert change_problems(change.model_copy(update={"rubric": ""}), SPEC, SETS) == ["CHG-004 gives no rubric"]
    model = CHANGES["CHG-003"]
    assert change_problems(model.model_copy(update={"model": None}), SPEC, SETS) == ["CHG-003 gives no model"]
    assert change_problems(model.model_copy(update={"model": "  "}), SPEC, SETS) == ["CHG-003 gives no model"]


# apply_change


def test_a_refused_change_makes_no_new_version():
    with pytest.raises(ValueError, match=f"CHG-001 is not approved by {BOOKINGS}"):
        apply_change(SPEC, CHANGES["CHG-001"], SETS)


def test_a_new_set_version_is_a_new_spec_version_with_its_decision():
    spec = apply_change(SPEC, CHANGES["CHG-002"], SETS)
    assert spec.version == 2
    assert (spec.criteria[0].golden_set, spec.criteria[0].cases) == ("bookings-golden@v4", 240)
    assert spec.criteria[1:] == SPEC.criteria[1:]
    decision = spec.history[-1]
    assert decision.model_dump(mode="json") == {
        "version": 2,
        "change": "CHG-002",
        "kind": "set",
        "summary": "C2 bookings-golden@v3 (190 cases) to bookings-golden@v4 (240 cases)",
        "reason": CHANGES["CHG-002"].reason,
        "approved_by": [BOOKINGS, ENGINEER],
        "on": "2027-02-15",
    }
    assert SPEC.version == 1 and SPEC.history == []


def test_version_1_keeps_the_hash_the_statement_of_work_signed():
    assert spec_hash(SPEC) == "9372d23686009c56265385d9c81ed264bc762266441596b2c5faf19f76f5a65b"
    assert spec_hash(apply_change(SPEC, CHANGES["CHG-002"], SETS)) != spec_hash(SPEC)


def test_a_new_bar_says_what_it_was_and_what_it_is():
    spec = apply_change(SPEC, request(), SETS)
    assert spec.criteria[2].bar == 0.96
    assert spec.history[-1].summary == "C4 bar 95.0% to 96.0%"


def test_the_model_and_the_judge_change_in_turn():
    spec = accepted()
    assert spec.version == 4
    assert spec.model == "claude-haiku-5-5-20270301"
    assert spec.judge.model_dump() == {
        "model": "claude-haiku-5-5-20270301",
        "rubric": "handover-note@v2",
        "accepted_slices": ["channel:portal"],
    }
    assert [decision.summary for decision in spec.history] == [
        "C2 bookings-golden@v3 (190 cases) to bookings-golden@v4 (240 cases)",
        "model claude-haiku-5-5-20261201 to claude-haiku-5-5-20270301",
        "judge claude-haiku-5-5-20261201 with handover-note@v2 to claude-haiku-5-5-20270301 with handover-note@v2,"
        " accepted on channel:portal",
    ]


def test_a_judge_accepted_nowhere_says_so():
    change = CHANGES["CHG-004"].model_copy(update={"accepted_slices": [], "model": None, "rubric": "handover-note@v3"})
    spec = apply_change(SPEC, change, SETS)
    assert spec.judge.accepted_slices == []
    assert spec.history[-1].summary == (
        "judge claude-haiku-5-5-20261201 with handover-note@v2 to claude-haiku-5-5-20261201 with handover-note@v3,"
        " accepted on none"
    )


# spec_notice


def test_a_report_on_the_version_in_force_says_so():
    assert spec_notice(1, SPEC) == "Measured against eval spec booking-reader-spec version 1, the version in force."
    assert spec_notice(4, accepted()) == (
        "Measured against eval spec booking-reader-spec version 4, the version in force."
    )


def test_a_report_on_an_old_version_says_so_and_names_the_changes_since():
    assert spec_notice(2, accepted()) == (
        "Measured against eval spec booking-reader-spec version 2, not the version in force: version 4 has been in"
        " force since 2027-03-10, after CHG-003, CHG-004. This report does not measure its bars and sets."
    )
    assert "after CHG-002, CHG-003, CHG-004." in spec_notice(1, accepted())


def test_a_version_that_never_existed_is_an_error():
    with pytest.raises(ValueError, match="eval spec booking-reader-spec has no version 5"):
        spec_notice(5, accepted())
    with pytest.raises(ValueError, match="has no version 0"):
        spec_notice(0, SPEC)
