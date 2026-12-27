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


def test_a_window_that_starts_and_ends_earlier_fails():
    earlier = datetime(2027, 1, 12, 8, tzinfo=UTC)
    eleven = datetime(2027, 1, 12, 11, tzinfo=UTC)
    assert failures(case(), output(window_start=earlier, window_end=eleven)) == [
        "window: expected 2027-01-12T09:00:00+00:00 to 2027-01-12T12:00:00+00:00,"
        " got 2027-01-12T08:00:00+00:00 to 2027-01-12T11:00:00+00:00"
    ]


def test_a_partial_postcode_never_matches():
    expected = BOOKED.model_copy(update={"postcode": "CV34"})
    assert failures(case(expected=expected), output(postcode="CV34")) == ["postcode: expected CV34, got CV34"]


def test_a_hand_over_needs_only_its_outcome():
    handed_over = output(outcome="hand-over", postcode=None, window_start=None, window_end=None)
    assert failures(case(expected=HAND_OVER), handed_over) == []


# Recorder: every result, written however a started session ends.

SUITE = """
import pytest

@pytest.fixture
def broken():
    raise RuntimeError("the fixture broke")

@pytest.fixture
def messy():
    yield
    raise RuntimeError("the clean-up broke")

@pytest.mark.parametrize("value", [pytest.param(1, id="A1"), pytest.param(2, id="A2"), pytest.param(3, id="A3"),
                                   pytest.param(4, id="A4"), pytest.param(5, id="A5")])
def test_value(value):
    if value == 2:
        assert value == 1, "a failed check"
    if value == 3:
        raise KeyError("the eval broke")
    if value == 4:
        pytest.skip("not today")
    if value == 5:
        pytest.fail("a failed check, said with pytest.fail")

def test_setup_breaks(broken):
    pass

def test_teardown_breaks(messy):
    pass

@pytest.mark.xfail(reason="known")
def test_expected_failure():
    assert False

@pytest.mark.xfail(reason="known", strict=True)
def test_strict_unexpected_pass():
    pass

@pytest.mark.xfail(reason="known")
def test_unexpected_pass():
    pass

def test_xfail_called():
    pytest.xfail("known")

@pytest.mark.xfail(run=False, reason="known, and not even run")
def test_xfail_not_run():
    pass
"""

KINDS = {
    "A1": "passed",
    "A2": "failed",
    "A3": "error",
    "A4": "skipped",
    "A5": "failed",
    "suite_{name}.py::test_setup_breaks": "error",
    "suite_{name}.py::test_teardown_breaks": "error",
    "suite_{name}.py::test_expected_failure": "xfailed",
    "suite_{name}.py::test_strict_unexpected_pass": "failed",
    "suite_{name}.py::test_unexpected_pass": "xpassed",
    "suite_{name}.py::test_xfail_called": "xfailed",
    "suite_{name}.py::test_xfail_not_run": "xfailed",
}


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
    assert document["results"] == {key.format(name="kinds"): value for key, value in KINDS.items()}


def test_the_file_holds_the_set_commit_exit_status_and_counts(tmp_path):
    _, document = run(tmp_path, SUITE, "suite_counts")
    assert document["set_version"] == "bookings-ci-sample@v1" and document["commit"] == "9b7e4d2"
    assert document["exitstatus"] == 1
    assert document["counts"] == {"passed": 1, "failed": 3, "error": 3, "skipped": 1, "xfailed": 3, "xpassed": 1}


def test_a_run_where_everything_passes_writes_exit_status_zero(tmp_path):
    code, document = run(tmp_path, "def test_one():\n    pass\n", "suite_green")
    assert code == 0 and document["exitstatus"] == 0


def test_a_param_id_that_looks_like_another_tests_node_id_never_overwrites_it(tmp_path):
    source = "import pytest\n"
    source += "@pytest.mark.parametrize('v', [pytest.param(1, id='suite_lookalike.py::test_plain')])\n"
    source += "def test_first(v):\n    assert False\n"
    source += "def test_plain():\n    pass\n"
    _, document = run(tmp_path, source, "suite_lookalike")
    assert document["results"] == {
        "suite_lookalike.py::test_plain": "failed",
        "suite_lookalike.py::test_plain (2)": "passed",
    }


def test_a_lookalike_numbered_key_is_never_reused(tmp_path):
    source = "import pytest\n"
    source += "@pytest.mark.parametrize('v', [\n"
    source += "    pytest.param(1, id='suite_numbered.py::test_plain (2)'),\n"
    source += "    pytest.param(2, id='suite_numbered.py::test_plain'),\n"
    source += "])\n"
    source += "def test_first(v):\n    assert False\n"
    source += "def test_plain():\n    pass\n"
    _, document = run(tmp_path, source, "suite_numbered")
    assert document["results"] == {
        "suite_numbered.py::test_plain (2)": "failed",
        "suite_numbered.py::test_plain": "failed",
        "suite_numbered.py::test_plain (3)": "passed",
    }


def test_run_suite_deletes_an_old_results_file_when_the_session_never_starts(tmp_path, monkeypatch):
    suite = tmp_path / "suite_stale.py"
    suite.write_text("def test_one():\n    pass\n", encoding="utf-8")
    results = tmp_path / "results.json"
    results.write_text('{"exitstatus": 0}\n', encoding="utf-8")
    monkeypatch.setenv("PYTEST_ADDOPTS", "--not-an-option")
    assert run_suite(suite, results) == 4
    assert not results.exists()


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
    assert document["results"] == {"suite_setup_skip.py::test_later": "skipped"}


def test_duplicate_param_ids_are_kept_apart(tmp_path):
    source = "import pytest\n@pytest.mark.parametrize('v', [pytest.param(1, id='A'), pytest.param(2, id='A')])\n"
    source += "def test_v(v):\n    assert v == 1\n"
    _, document = run(tmp_path, source, "suite_duplicates")
    assert document["results"] == {"A0": "passed", "A1": "failed"}


def test_the_same_param_id_in_two_tests_is_not_overwritten(tmp_path):
    source = "import pytest\n@pytest.mark.parametrize('v', [pytest.param(1, id='B')])\ndef test_one(v):\n    pass\n"
    source += "@pytest.mark.parametrize('v', [pytest.param(1, id='B')])\ndef test_two(v):\n    assert False\n"
    _, document = run(tmp_path, source, "suite_collide")
    assert document["results"] == {"B": "passed", "suite_collide.py::test_two[B]": "failed"}


def test_the_recorder_writes_the_version_and_commit_it_is_given(tmp_path):
    suite = tmp_path / "suite_given.py"
    suite.write_text("def test_one():\n    pass\n", encoding="utf-8")
    results = tmp_path / "given.json"
    pytest.main(args(tmp_path, suite), plugins=[Recorder(results, "set@v9", "abc1234")])
    document = json.loads(results.read_text(encoding="utf-8"))
    assert (document["set_version"], document["commit"]) == ("set@v9", "abc1234")


# The booking reader's suite.


def test_the_booking_readers_suite_fails_four_of_eight(tmp_path):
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
        "BR-007": "failed",
        "BR-008": "passed",
    }


def test_the_suite_loads_every_golden_case():
    cases, outputs = load_suite()
    assert len(cases) == 8
    assert set(outputs) == {"BR-001", "BR-002", "BR-003", "BR-004", "BR-005", "BR-006", "BR-008"}
