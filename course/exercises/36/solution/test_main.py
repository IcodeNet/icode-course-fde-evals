"""Tests for step 3.4. They use invented events, reports and files written in the test: no network, no GitHub."""

import json
from pathlib import Path

import pytest

from main import bar_change_problems, baseline_branch, gate_exit, owners_of

HERE = Path(__file__).parent
CODEOWNERS = (HERE / "CODEOWNERS").read_text(encoding="utf-8")
OPS = "@acme-logistics/operations"
LEADS = "@acme-logistics/booking-reader-leads"
TEAM = "@acme-logistics/booking-reader"


def report(tmp_path, result, reasons):
    path = tmp_path / "report.json"
    document = {"result": result, "reasons": reasons, "set_version": "bookings-golden@v2", "commit": "9b7e4d2"}
    path.write_text(json.dumps(document))
    return path


# baseline_branch: main's results, never the pull request's own.


def test_a_pull_request_compares_with_the_branch_it_merges_into():
    event = {"pull_request": {"base": {"ref": "main"}, "head": {"ref": "lower-the-bar"}}}
    assert baseline_branch("pull_request", event) == "main"


def test_a_pull_request_into_a_release_branch_compares_with_that_branch():
    event = {"pull_request": {"base": {"ref": "release-2027-01"}, "head": {"ref": "fix-windows"}}}
    assert baseline_branch("pull_request", event) == "release-2027-01"


def test_a_push_to_the_default_branch_compares_with_it():
    event = {"ref": "refs/heads/main", "repository": {"default_branch": "main"}}
    assert baseline_branch("push", event) == "main"


def test_a_push_to_another_branch_has_no_baseline():
    event = {"ref": "refs/heads/lower-the-bar", "repository": {"default_branch": "main"}}
    with pytest.raises(ValueError) as raised:
        baseline_branch("push", event)
    assert str(raised.value) == (
        "a push to refs/heads/lower-the-bar has no baseline: the gate runs on pull requests and on pushes to main"
    )


def test_another_event_is_refused():
    with pytest.raises(ValueError) as raised:
        baseline_branch("schedule", {})
    assert str(raised.value) == "the gate does not run on schedule events"


# gate_exit: the summary and the exit code.


def test_a_missing_report_blocks(tmp_path):
    summary = tmp_path / "summary.md"
    assert gate_exit(tmp_path / "report.json", summary) == 1
    assert summary.read_text() == (
        "## Eval gate: no report\n\nThe eval report is missing, so the eval did not run. The gate blocks.\n"
    )


def test_a_block_writes_its_reasons_and_exits_one(tmp_path):
    summary = tmp_path / "summary.md"
    assert gate_exit(report(tmp_path, "block", ["worse: 9 regressions and 1 fix, p = 0.021"]), summary) == 1
    assert summary.read_text() == (
        "## Eval gate: block\n\nMeasured on bookings-golden@v2 at commit 9b7e4d2.\n\n"
        "- worse: 9 regressions and 1 fix, p = 0.021\n"
    )


def test_a_pass_exits_zero(tmp_path):
    summary = tmp_path / "summary.md"
    assert gate_exit(report(tmp_path, "pass", ["0 regressions and 3 fixes"]), summary) == 0
    assert summary.read_text().startswith("## Eval gate: pass\n")


def test_inconclusive_exits_zero_and_says_a_person_decides(tmp_path):
    summary = tmp_path / "summary.md"
    assert gate_exit(report(tmp_path, "inconclusive", ["2 regressions and 1 fix ..."]), summary) == 0
    assert summary.read_text().endswith(
        "- 2 regressions and 1 fix ...\n\nA person decides: an owner of the gate policy approves this pull request,"
        " or the set gets more cases.\n"
    )


def test_the_summary_is_appended_to_not_replaced(tmp_path):
    summary = tmp_path / "summary.md"
    summary.write_text("## Tests\n\nAll passed.\n\n")
    gate_exit(report(tmp_path, "pass", ["0 regressions and 0 fixes"]), summary)
    assert summary.read_text().startswith("## Tests\n\nAll passed.\n\n## Eval gate: pass\n")


# bar_change_problems: who may move the bar, and not beside the code it judges.


def test_the_codeowners_file_names_the_owners_of_each_path():
    assert owners_of("reader/prompt.py", CODEOWNERS) == [TEAM]
    assert owners_of("gate/policy.json", CODEOWNERS) == [OPS, LEADS]
    assert owners_of("golden/bookings.jsonl", CODEOWNERS) == [OPS]


def test_a_code_change_alone_needs_nothing_more():
    assert bar_change_problems(["reader/prompt.py"], [TEAM], CODEOWNERS) == []


def test_a_bar_change_approved_by_an_owner_may_merge():
    assert bar_change_problems(["gate/policy.json"], [LEADS], CODEOWNERS) == []


def test_a_bar_change_without_an_owners_approval_may_not():
    assert bar_change_problems(["gate/policy.json"], [TEAM], CODEOWNERS) == [
        f"gate/policy.json needs an approval from {OPS} or {LEADS}"
    ]


def test_a_golden_set_needs_the_customers_operations_owners():
    assert bar_change_problems(["golden/bookings.jsonl"], [LEADS], CODEOWNERS) == [
        f"golden/bookings.jsonl needs an approval from {OPS}"
    ]


def test_each_unapproved_file_is_listed_in_sorted_order():
    changed = ["golden/bookings.jsonl", "gate/quarantine.json", "gate/policy.json"]
    assert bar_change_problems(changed, [], CODEOWNERS) == [
        f"gate/policy.json needs an approval from {OPS} or {LEADS}",
        f"gate/quarantine.json needs an approval from {OPS} or {LEADS}",
        f"golden/bookings.jsonl needs an approval from {OPS}",
    ]


def test_the_bar_and_the_code_in_one_pull_request_is_refused_even_when_approved():
    assert bar_change_problems(["gate/policy.json", "reader/prompt.py"], [OPS], CODEOWNERS) == [
        "the bar and the code it judges change in one pull request:"
        " move the gate or golden-set change to its own pull request"
    ]


# The workflow.

WORKFLOW = (HERE / "eval-gate.yml").read_text(encoding="utf-8")


def test_the_workflow_runs_on_pull_requests_and_pushes_to_main():
    assert "  pull_request:\n  push:\n    branches: [main]\n" in WORKFLOW


def test_the_workflow_takes_the_baseline_from_the_base_branch_never_the_head():
    assert "github.base_ref || github.event.repository.default_branch" in WORKFLOW
    assert "head_ref" not in WORKFLOW


def test_the_workflow_reads_only_and_keeps_mains_results_as_the_next_baseline():
    assert "permissions:\n  contents: read\n" in WORKFLOW and "write" not in WORKFLOW
    assert "if: always() && github.ref == 'refs/heads/main'" in WORKFLOW


def test_the_workflow_ends_with_this_steps_exit_code():
    assert 'python -m evals.exit report.json "$GITHUB_STEP_SUMMARY"' in WORKFLOW
