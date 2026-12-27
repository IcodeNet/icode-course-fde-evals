"""Tests for step 3.2. They read the invented runs beside main.py and runs made in the test: no network, no model."""

import math

import pytest

from main import Decision, gate, load_runs, sign_test

NEVER = ["BR-003", "BR-005"]


def run(**results):
    return {case.replace("_", "-"): result for case, result in results.items()}


def baseline(passed=20, failed=5):
    """Cases BR-001 to BR-<passed> pass; the next <failed> fail."""
    cases = {f"BR-{n:03d}": "passed" for n in range(1, passed + 1)}
    cases.update({f"BR-{n:03d}": "failed" for n in range(passed + 1, passed + failed + 1)})
    return cases


def candidate(base, regress=(), fix=(), **extra):
    result = dict(base)
    result.update({case: "failed" for case in regress})
    result.update({case: "passed" for case in fix})
    result.update({case.replace("_", "-"): value for case, value in extra.items()})
    return result


# sign_test: the exact two-sided test on the changed cases.


@pytest.mark.parametrize(
    ("regressions", "fixes", "expected"),
    [
        (9, 1, 22 / 1024),
        (6, 0, 2 / 64),
        (5, 0, 2 / 32),
        (2, 1, 1.0),
        (1, 1, 1.0),
        (10, 3, 2 * (1 + 13 + 78 + 286) / 2**13),
    ],
)
def test_sign_test_matches_the_binomial_sums(regressions, fixes, expected):
    assert sign_test(regressions, fixes) == pytest.approx(expected)


def test_the_test_is_two_sided_so_the_order_does_not_matter():
    assert sign_test(1, 9) == pytest.approx(sign_test(9, 1))


def test_no_changed_cases_is_one():
    assert sign_test(0, 0) == 1.0


def test_the_result_is_never_above_one():
    assert sign_test(3, 3) == 1.0


def test_the_sum_uses_binomial_coefficients():
    assert sign_test(7, 2) == pytest.approx(2 * sum(math.comb(9, k) for k in range(3)) / 2**9)


# gate: block, inconclusive or pass.


def test_no_change_passes():
    base = baseline()
    assert gate(base, dict(base), NEVER) == Decision(result="pass", reasons=["0 regressions and 0 fixes"])


def test_more_fixes_than_regressions_passes():
    base = baseline()
    decision = gate(base, candidate(base, regress=["BR-010"], fix=["BR-021", "BR-022"]), NEVER)
    assert decision == Decision(result="pass", reasons=["1 regression and 2 fixes"])


def test_a_few_more_regressions_than_fixes_is_inconclusive():
    base = baseline()
    decision = gate(base, candidate(base, regress=["BR-010", "BR-011"], fix=["BR-021"]), NEVER)
    assert decision == Decision(
        result="inconclusive",
        reasons=[
            "2 regressions and 1 fix cannot tell a change from chance (p = 1.000): a person decides,"
            " or the set needs more cases"
        ],
    )


def test_five_regressions_and_no_fixes_is_still_inconclusive():
    base = baseline()
    decision = gate(base, candidate(base, regress=[f"BR-{n:03d}" for n in range(10, 15)]), NEVER)
    assert decision.result == "inconclusive"


def test_six_regressions_and_no_fixes_blocks():
    base = baseline()
    decision = gate(base, candidate(base, regress=[f"BR-{n:03d}" for n in range(10, 16)]), NEVER)
    assert decision == Decision(result="block", reasons=["worse: 6 regressions and 0 fixes, p = 0.031"])


def test_a_p_exactly_at_alpha_is_not_enough_to_block():
    base = baseline()
    worse = candidate(base, regress=[f"BR-{n:03d}" for n in range(10, 16)])
    assert gate(base, worse, NEVER, alpha=2 / 64).result == "inconclusive"


def test_the_alpha_given_is_used():
    base = baseline()
    worse = candidate(base, regress=[f"BR-{n:03d}" for n in range(10, 16)])
    assert gate(base, worse, NEVER, alpha=0.01).result == "inconclusive"


def test_one_regression_on_a_never_case_blocks_whatever_else_improved():
    base = baseline()
    decision = gate(base, candidate(base, regress=["BR-003"], fix=["BR-021", "BR-022", "BR-023"]), NEVER)
    assert decision == Decision(
        result="block", reasons=["BR-003 is not passing, and it serves a criterion that allows no failures"]
    )


def test_missing_results_block_and_are_listed_with_never_regressions():
    base = baseline()
    worse = candidate(base, regress=["BR-003"])
    del worse["BR-024"], worse["BR-025"]
    assert gate(base, worse, NEVER).reasons == [
        "results missing for BR-024, BR-025",
        "BR-003 is not passing, and it serves a criterion that allows no failures",
    ]


@pytest.mark.parametrize("result", ["error", "skipped"])
def test_an_error_or_a_skip_is_not_a_pass(result):
    base = baseline()
    assert gate(base, candidate(base, BR_003=result), NEVER).result == "block"


def test_a_never_case_failing_on_both_runs_still_blocks():
    base = baseline()
    base["BR-003"] = "failed"
    assert gate(base, dict(base), NEVER) == Decision(
        result="block", reasons=["BR-003 is not passing, and it serves a criterion that allows no failures"]
    )


def test_a_new_never_case_that_fails_blocks():
    base = baseline()
    assert gate(base, candidate(base, BR_099="failed"), ["BR-099"]).reasons == [
        "BR-099 is not passing, and it serves a criterion that allows no failures"
    ]


def test_a_never_case_missing_from_both_runs_blocks():
    assert gate({"BR-001": "passed"}, {"BR-001": "passed"}, ["BR-099"]) == Decision(
        result="block", reasons=["BR-099 is not passing, and it serves a criterion that allows no failures"]
    )


def test_every_never_case_that_is_not_passing_is_listed_in_id_order():
    base = baseline()
    assert gate(base, candidate(base, regress=["BR-005", "BR-003"]), ["BR-005", "BR-003"]).reasons == [
        "BR-003 is not passing, and it serves a criterion that allows no failures",
        "BR-005 is not passing, and it serves a criterion that allows no failures",
    ]


def test_as_many_regressions_as_fixes_passes():
    base = baseline()
    decision = gate(base, candidate(base, regress=["BR-010", "BR-011"], fix=["BR-021", "BR-022"]), NEVER)
    assert decision == Decision(result="pass", reasons=["2 regressions and 2 fixes"])


# The six pull requests.


def test_the_six_pull_requests():
    runs, never = load_runs()
    base = runs.pop("main-0412")
    decisions = {name: gate(base, run, never) for name, run in runs.items()}
    assert {name: decision.result for name, decision in decisions.items()} == {
        "pr-101": "inconclusive",
        "pr-102": "block",
        "pr-103": "block",
        "pr-104": "pass",
        "pr-105": "block",
        "pr-106": "block",
    }
    assert decisions["pr-102"].reasons == ["worse: 9 regressions and 1 fix, p = 0.021"]
    assert decisions["pr-106"].reasons == ["worse: 6 regressions and 0 fixes, p = 0.031"]
