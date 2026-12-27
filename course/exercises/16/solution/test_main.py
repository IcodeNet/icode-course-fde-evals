"""Tests for step 1.4. They read the invented files beside main.py and cases made in the test: no network, no model."""

import hashlib
import json

import pytest

from main import Score, SetMismatch, compare, leaks, load_cases, load_prompts, load_scores, set_hash

A = {"id": "BR-001", "text": "Deliver to CV9 4ZX.", "tags": ["channel:email"]}
B = {"id": "BR-002", "text": "Deliver to LE19 8QQ.", "tags": ["channel:portal"]}


def score(run="r", version="bookings-golden@v1", digest="aaaaaaaaaaaa", passed=3):
    return Score(run=run, set_version=version, set_hash=digest, passed=passed, cases=4)


# set_hash: the set's content, not its file.


def test_the_hash_is_twelve_hex_characters():
    digest = set_hash([A, B])
    assert len(digest) == 12 and all(character in "0123456789abcdef" for character in digest)


def test_the_hash_is_sha256_of_the_canonical_lines_sorted_by_id():
    lines = [json.dumps(case, sort_keys=True, separators=(",", ":"), ensure_ascii=False) for case in (A, B)]
    assert set_hash([B, A]) == hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:12]


def test_the_order_of_cases_does_not_change_the_hash():
    assert set_hash([A, B]) == set_hash([B, A])


def test_the_order_of_keys_does_not_change_the_hash():
    assert set_hash([A]) == set_hash([dict(reversed(list(A.items())))])


def test_any_edit_to_a_case_changes_the_hash():
    assert set_hash([A, B]) != set_hash([A, {**B, "text": "Deliver to LE19 8QZ."}])
    assert set_hash([A, B]) != set_hash([A, {**B, "tags": ["channel:email"]}])


def test_adding_or_removing_a_case_changes_the_hash():
    assert set_hash([A]) != set_hash([A, B])


def test_text_outside_ascii_is_hashed_as_written():
    accented = {**A, "text": "Livraison à CV9 4ZX."}
    lines = json.dumps(accented, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert set_hash([accented]) == hashlib.sha256(lines.encode("utf-8")).hexdigest()[:12]


# leaks: no case is a worked example in any prompt version.


def test_a_case_that_is_an_example_in_one_prompt_version_is_named_with_it():
    prompts = {"reader@v8": ["deliver to cv9 4zx!"], "reader@v7": ["Something else."]}
    assert leaks([A, B], prompts) == ["BR-001 is an example in reader@v8"]


def test_a_case_in_several_prompt_versions_is_listed_for_each_in_sorted_order():
    prompts = {"reader@v8": ["Deliver to CV9 4ZX."], "reader@v7": ["Deliver to  CV9 4ZX"]}
    assert leaks([A], prompts) == ["BR-001 is an example in reader@v7", "BR-001 is an example in reader@v8"]


def test_no_shared_text_is_no_leak():
    assert leaks([A, B], {"reader@v7": ["Deliver to CV9 4ZY."]}) == []


# compare: only scores on the same set.


def test_scores_on_the_same_set_compare_by_passes():
    assert compare(score(passed=3), score(passed=4)) == 1
    assert compare(score(passed=3), score(passed=1)) == -2


def test_scores_on_different_versions_refuse_to_compare():
    with pytest.raises(SetMismatch) as raised:
        compare(score(), score(version="bookings-golden@v2", digest="bbbbbbbbbbbb"))
    assert str(raised.value) == "Measured on bookings-golden@v1 and bookings-golden@v2: not the same golden set."


def test_an_edited_set_under_the_same_version_refuses_to_compare():
    with pytest.raises(SetMismatch) as raised:
        compare(score(), score(digest="bbbbbbbbbbbb"))
    assert str(raised.value) == (
        "bookings-golden@v1 has two contents (aaaaaaaaaaaa and bbbbbbbbbbbb): give the edited set a new version."
    )


def test_a_set_mismatch_is_a_value_error():
    assert issubclass(SetMismatch, ValueError)


# The acme-logistics files.


def test_the_recorded_baseline_was_measured_on_this_golden_set():
    baseline = load_scores()[0]
    assert baseline.set_hash == set_hash(load_cases())


def test_the_new_prompt_version_leaks_one_case():
    assert leaks(load_cases(), load_prompts()) == ["BR-003 is an example in booking-reader@v8"]


def test_only_one_run_can_be_compared_with_the_baseline():
    baseline, *others = load_scores()
    assert compare(baseline, others[0]) == 1
    for other in others[1:]:
        with pytest.raises(SetMismatch):
            compare(baseline, other)
