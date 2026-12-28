"""Tests for step 7.1. The spec, the registry and the statement of work are files beside main.py: nothing is sent
anywhere, and the same result comes every time."""

import hashlib
import json
from pathlib import Path

from main import (
    DataDecision,
    EvalSpec,
    load_sets,
    load_spec,
    schema_problems,
    schema_text,
    sow_problems,
    spec_hash,
    spec_problems,
)

HERE = Path(__file__).parent
SPEC = load_spec()
SETS = load_sets()
SOW = (HERE / "sow.md").read_text(encoding="utf-8")
TEXT = (HERE / "spec.json").read_text(encoding="utf-8")


def raw():
    return json.loads(TEXT)


def changed(**fields):
    return SPEC.model_copy(update=fields)


def criterion(number=0, **fields):
    criteria = list(SPEC.criteria)
    criteria[number] = criteria[number].model_copy(update=fields)
    return changed(criteria=criteria)


def owners(number=0, **fields):
    return criterion(number, owners=SPEC.criteria[number].owners.model_copy(update=fields))


# schema_problems


def test_the_given_spec_matches_its_schema():
    assert schema_problems(TEXT) == []


def test_the_schema_file_is_the_one_the_model_writes():
    assert (HERE / "eval-spec.schema.json").read_text(encoding="utf-8") == schema_text()


def test_a_field_the_schema_does_not_know_is_an_error_with_its_location():
    spec = raw()
    spec["criteria"][1]["weight"] = 2
    assert schema_problems(json.dumps(spec)) == ["criteria.1.weight: Extra inputs are not permitted"]


def test_every_error_is_named_at_once():
    spec = raw()
    del spec["criteria"][0]["owners"]
    del spec["disputes"]["within_days"]
    assert schema_problems(json.dumps(spec)) == [
        "criteria.0.owners: Field required",
        "disputes.within_days: Field required",
    ]


def test_a_number_written_as_text_or_as_true_is_not_a_number():
    spec = raw()
    spec["version"] = "1"
    spec["criteria"][0]["cases"] = True
    assert schema_problems(json.dumps(spec)) == [
        "version: Input should be a valid integer",
        "criteria.0.cases: Input should be a valid integer",
    ]


def test_text_that_is_not_json_is_one_error_about_the_file():
    problems = schema_problems('{"id": "booking-reader-spec",')
    assert len(problems) == 1
    assert problems[0].startswith("(the file): Invalid JSON")


# spec_problems


def test_the_given_spec_is_ready_to_sign():
    assert spec_problems(SPEC, SETS) == []


def test_a_criterion_on_a_set_version_that_does_not_exist_is_refused():
    assert spec_problems(criterion(golden_set="bookings-golden@v4"), SETS) == [
        "C2: bookings-golden@v4 is not in the registry"
    ]


def test_a_set_with_no_version_is_refused():
    assert spec_problems(criterion(golden_set="bookings-golden"), SETS) == [
        "C2: bookings-golden is not a set name and version, such as bookings-golden@v3"
    ]
    assert spec_problems(criterion(golden_set="bookings-golden@v0"), SETS) == [
        "C2: bookings-golden@v0 is not a set name and version, such as bookings-golden@v3"
    ]


def test_the_number_of_cases_is_the_number_the_set_holds():
    assert spec_problems(criterion(cases=200), SETS) == [
        "C2: the spec says 200 cases, and bookings-golden@v3 holds 190"
    ]
    # An older version holds fewer cases for the same criterion.
    assert spec_problems(criterion(golden_set="bookings-golden@v2"), SETS) == [
        "C2: the spec says 190 cases, and bookings-golden@v2 holds 150"
    ]
    assert spec_problems(criterion(id="C9", cases=5), SETS) == [
        "C9: the spec says 5 cases, and bookings-golden@v3 holds 0"
    ]


def test_a_bar_is_above_0_and_at_most_1():
    assert spec_problems(criterion(bar=0), SETS) == ["C2: the bar must be above 0 and at most 1"]
    assert spec_problems(criterion(bar=1.5), SETS) == ["C2: the bar must be above 0 and at most 1"]
    assert spec_problems(criterion(bar=1), SETS) == []


def test_each_criterion_has_an_owner_on_each_side():
    assert spec_problems(owners(customer=""), SETS) == ["C2 has no owner at the customer"]
    assert spec_problems(owners(supplier="   "), SETS) == ["C2 has no owner at the supplier"]


def test_one_person_cannot_own_both_sides():
    same = owners(customer="Lead engineer, booking reader team", supplier=" lead engineer, Booking Reader team ")
    assert spec_problems(same, SETS) == ["C2: one person owns both sides"]


def test_a_criterion_id_is_used_once():
    spec = changed(criteria=[*SPEC.criteria, SPEC.criteria[1]])
    assert spec_problems(spec, SETS) == ["C3 is used by two criteria"]


def test_the_spec_names_its_signatories_its_data_reasons_and_who_settles_a_dispute():
    spec = changed(
        signatories=SPEC.signatories.model_copy(update={"customer": " "}),
        data=[*SPEC.data, DataDecision(attribute="acme.depot.code", decision="kept", reason="  ")],
        disputes=SPEC.disputes.model_copy(update={"decided_by": "", "within_days": 0}),
    )
    assert spec_problems(spec, SETS) == [
        "the spec has no signatory at the customer",
        "acme.depot.code is kept with no reason",
        "disputes: nobody is named to decide",
        "disputes: a decision needs at least 1 working day",
    ]
    assert spec_problems(changed(signatories=SPEC.signatories.model_copy(update={"supplier": ""})), SETS) == [
        "the spec has no signatory at the supplier"
    ]


def test_every_problem_of_every_criterion_is_named_at_once_in_order():
    criteria = list(SPEC.criteria)
    criteria[0] = criteria[0].model_copy(update={"golden_set": "bookings-golden@v4", "bar": 0})
    criteria[3] = criteria[3].model_copy(
        update={"cases": 41, "owners": criteria[3].owners.model_copy(update={"customer": ""})}
    )
    assert spec_problems(changed(criteria=criteria), SETS) == [
        "C2: bookings-golden@v4 is not in the registry",
        "C2: the bar must be above 0 and at most 1",
        "C6: the spec says 41 cases, and bookings-golden@v3 holds 40",
        "C6 has no owner at the customer",
    ]


# spec_hash


def test_the_hash_is_the_sha256_of_the_canonical_json():
    assert spec_hash(SPEC) == "9372d23686009c56265385d9c81ed264bc762266441596b2c5faf19f76f5a65b"


def test_the_layout_of_the_file_does_not_change_the_hash():
    spaced = json.dumps(dict(reversed(list(raw().items()))), indent=4)
    assert spec_hash(EvalSpec.model_validate_json(spaced)) == spec_hash(SPEC)


def test_any_change_to_the_content_changes_the_hash():
    assert spec_hash(criterion(bar=0.97)) != spec_hash(SPEC)
    assert spec_hash(changed(on_failed_check=SPEC.on_failed_check + " ")) != spec_hash(SPEC)


def test_text_outside_ascii_is_hashed_as_written():
    spec = changed(system="acme-logistics booking reader – café depot")
    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert "café" in canonical
    assert spec_hash(spec) == hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# sow_problems


def test_the_statement_of_work_names_this_spec_as_it_is():
    assert sow_problems(SOW, SPEC) == []


def test_a_statement_of_work_that_does_not_name_the_spec_is_reported():
    assert sow_problems("Acceptance is agreed between the parties.", SPEC) == [
        "the statement of work does not name eval spec booking-reader-spec"
    ]


def test_a_new_spec_version_needs_a_new_clause():
    assert sow_problems(SOW, changed(version=2)) == [
        "the statement of work names version 1 of booking-reader-spec, and the spec is version 2"
    ]


def test_a_spec_edited_without_a_new_version_is_caught_by_its_hash():
    assert sow_problems(SOW, criterion(bar=0.97)) == [
        "the statement of work's SHA-256 for version 1 does not match the spec"
    ]


def test_a_hash_not_64_lower_case_hex_digits_is_not_this_specs_hash_and_says_why():
    reference = f"eval spec booking-reader-spec version 1, SHA-256 {spec_hash(SPEC)}"
    malformed = [
        "the statement of work names eval spec booking-reader-spec with a SHA-256 that is not 64 lower-case hex digits"
    ]
    assert sow_problems(reference + "0", SPEC) == malformed
    assert sow_problems(reference + "A", SPEC) == malformed
    assert sow_problems(reference[:-1], SPEC) == malformed
    upper = f"eval spec booking-reader-spec version 1, SHA-256 {spec_hash(SPEC).upper()}"
    assert sow_problems(upper, SPEC) == malformed
    assert sow_problems("eval spec booking-reader-spec version 1, SHA-256 " + "x" * 64, SPEC) == malformed
    assert sow_problems("eval spec booking-reader-spec version 1, SHA-256 ", SPEC) == [
        "the statement of work does not name eval spec booking-reader-spec"
    ]
    assert sow_problems("eval spec booking-reader-spec version 1", SPEC) == [
        "the statement of work does not name eval spec booking-reader-spec"
    ]
    assert sow_problems(reference + ", signed on 1 February 2027.", SPEC) == []


def test_a_reference_to_another_spec_is_not_this_ones_business():
    other = "eval spec depot-coordinator-spec version 4, SHA-256 " + "0" * 64
    assert sow_problems(other + "\n" + SOW, SPEC) == []
