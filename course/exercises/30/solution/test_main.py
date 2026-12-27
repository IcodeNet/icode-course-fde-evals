"""Tests for step 3.1. They run small suites written in the test, and the step's own eval_suite.py, on recorded outputs:
no network, no model."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest

from main import Booking, Case, Output, Recorder, case_params, failures, load_suite, run_suite

HERE = Path(__file__).parent
NINE = datetime(2027, 1, 12, 9, tzinfo=UTC)
NOON = datetime(2027, 1, 12, 12, tzinfo=UTC)
BOOKED = Booking(outcome="booked", postcode="CV9 4ZX", window_start=NINE, window_end=NOON)
HAND_OVER = Booking(outcome="hand-over", postcode=None, window_start=None, window_end=None)


def case(id="BR-001", expected=BOOKED, tags=("channel:email",)):
    return Case(id=id, text="a request", expected=expected, tags=list(tags))


def output(case_id="BR-001", **changes):
    return Output(case_id=case_id, **{**BOOKED.model_dump(), **changes})


# case_params: one param per case, with its id and slices.


def test_each_case_is_one_param_with_its_id_and_output():
    params = case_params([case("BR-001"), case("BR-002")], {"BR-001": output()})
    assert [param.id for param in params] == ["BR-001", "BR-002"]
    assert params[0].values == (case("BR-001"), output())


def test_a_case_with_no_output_is_still_a_param():
    (param,) = case_params([case("BR-009")], {})
    assert param.values == (case("BR-009"), None)


def test_every_tag_of_a_case_is_on_its_slice_mark():
    (param,) = case_params([case(tags=("channel:portal", "service:legal-documents"))], {})
    marks = [(mark.name, mark.args) for mark in param.marks]
    assert marks == [("slice", ("channel:portal", "service:legal-documents"))]


# failures: why a case fails, in words a reviewer can act on.


def test_a_matching_output_has_no_failures():
    assert failures(case(), output(postcode="cv94zx")) == []


def test_no_output_is_one_failure():
    assert failures(case(), None) == ["no output was recorded"]


def test_a_different_outcome_is_the_only_failure_given():
    assert failures(case(), output(outcome="hand-over", postcode=None, window_start=None, window_end=None)) == [
        "outcome: expected booked, got hand-over"
    ]
    assert failures(case(expected=HAND_OVER), output()) == ["outcome: expected hand-over, got booked"]


def test_postcode_and_window_failures_are_both_listed():
    later = datetime(2027, 1, 12, 13, tzinfo=UTC)
    assert failures(case(), output(postcode="CV9 4ZY", window_end=later)) == [
        "postcode: expected CV9 4ZX, got CV9 4ZY",
        "window: expected 2027-01-12T09:00:00+00:00 to 2027-01-12T12:00:00+00:00,"
        " got 2027-01-12T09:00:00+00:00 to 2027-01-12T13:00:00+00:00",
    ]


def test_a_partial_postcode_never_matches():
    expected = BOOKED.model_copy(update={"postcode": "CV34"})
    assert failures(case(expected=expected), output(postcode="CV34")) == ["postcode: expected CV34, got CV34"]


def test_a_hand_over_needs_only_its_outcome():
    handed_over = output(outcome="hand-over", postcode=None, window_start=None, window_end=None)
    assert failures(case(expected=HAND_OVER), handed_over) == []


# Recorder: every result, written however the run ends.

SUITE = """
import pytest

@pytest.fixture
def broken():
    raise RuntimeError("the fixture broke")

@pytest.mark.parametrize("value", [pytest.param(1, id="A1"), pytest.param(2, id="A2"), pytest.param(3, id="A3"),
                                   pytest.param(4, id="A4")])
def test_value(value):
    if value == 2:
        assert value == 1, "a failed check"
    if value == 3:
        raise KeyError("the eval broke")
    if value == 4:
        pytest.skip("not today")

def test_setup_breaks(broken):
    pass
"""


def args(tmp_path, suite):
    return ["-q", "-p", "no:cacheprovider", "--rootdir", str(tmp_path), str(suite)]


def run(tmp_path, source, name):
    suite = tmp_path / f"{name}.py"
    suite.write_text(source, encoding="utf-8")
    results = tmp_path / "results.json"
    code = pytest.main(args(tmp_path, suite), plugins=[Recorder(results)])
    return int(code), json.loads(results.read_text(encoding="utf-8"))


def test_each_kind_of_result_is_recorded_by_case_id(tmp_path):
    code, document = run(tmp_path, SUITE, "suite_kinds")
    assert code == 1
    assert document["results"] == {
        "A1": "passed",
        "A2": "failed",
        "A3": "error",
        "A4": "skipped",
        "test_setup_breaks": "error",
    }


def test_the_file_holds_the_set_commit_and_counts(tmp_path):
    _, document = run(tmp_path, SUITE, "suite_counts")
    assert document["set_version"] == "bookings-golden@v2" and document["commit"] == "9b7e4d2"
    assert document["counts"] == {"passed": 1, "failed": 1, "error": 2, "skipped": 1}


def test_results_are_sorted_by_case_id(tmp_path):
    source = (
        "import pytest\n"
        "@pytest.mark.parametrize('v', [pytest.param(1, id='B'), pytest.param(2, id='A')])\n"
        "def test_v(v):\n    pass\n"
    )
    _, document = run(tmp_path, source, "suite_sorted")
    assert list(document["results"]) == ["A", "B"]


def test_a_failing_setup_skip_is_skipped_not_an_error(tmp_path):
    source = "import pytest\n@pytest.fixture\ndef later():\n    pytest.skip('later')\n"
    source += "def test_later(later):\n    pass\n"
    _, document = run(tmp_path, source, "suite_setup_skip")
    assert document["results"] == {"test_later": "skipped"}


def test_the_recorder_writes_the_version_and_commit_it_is_given(tmp_path):
    suite = tmp_path / "suite_given.py"
    suite.write_text("def test_one():\n    pass\n", encoding="utf-8")
    results = tmp_path / "given.json"
    pytest.main(args(tmp_path, suite), plugins=[Recorder(results, "set@v9", "abc1234")])
    document = json.loads(results.read_text(encoding="utf-8"))
    assert (document["set_version"], document["commit"]) == ("set@v9", "abc1234")


# The booking reader's suite.


def test_the_booking_readers_suite_fails_three_of_six(tmp_path):
    results = tmp_path / "results.json"
    assert run_suite(HERE / "eval_suite.py", results) == 1
    document = json.loads(results.read_text(encoding="utf-8"))
    assert document["results"] == {
        "BR-001": "passed",
        "BR-002": "failed",
        "BR-003": "passed",
        "BR-004": "passed",
        "BR-005": "failed",
        "BR-006": "failed",
    }


def test_the_suite_loads_every_golden_case():
    cases, outputs = load_suite()
    assert len(cases) == 6 and set(outputs) == {"BR-001", "BR-002", "BR-003", "BR-004", "BR-005"}
