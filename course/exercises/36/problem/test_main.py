"""Tests for step 3.4. They use invented events, reports and files written in the test: no network, no GitHub."""

import json
from pathlib import Path

import pytest

from main import (
    PROTECTED,
    approving_teams,
    bar_change_problems,
    bar_check,
    baseline_source,
    gate_exit,
    override_problems,
    owners_of,
)

HERE = Path(__file__).parent
CODEOWNERS = (HERE / "CODEOWNERS").read_text(encoding="utf-8")
OPS = "@acme-logistics/operations"
LEADS = "@acme-logistics/booking-reader-leads"
TEAM = "@acme-logistics/booking-reader"
PR = 88


def report(tmp_path, result, reasons):
    path = tmp_path / "report.json"
    document = {"result": result, "reasons": reasons, "set_version": "bookings-golden@v2", "commit": "9b7e4d2"}
    path.write_text(json.dumps(document))
    return path


def override(tmp_path, **changes):
    path = tmp_path / f"{PR}.json"
    document = {"pull_request": PR, "approved_by": OPS, "reason": "The two regressions are flaky WhatsApp cases."}
    document.update(changes)
    path.write_text(json.dumps(document))
    return path


def run_gate(tmp_path, result, reasons, override_path=None):
    summary = tmp_path / "summary.md"
    code = gate_exit(report(tmp_path, result, reasons), summary, override_path or tmp_path / "none.json", PR)
    return code, summary.read_text()


# baseline_source: the base branch at the base commit, never the pull request's own.


def test_a_pull_request_compares_with_the_base_branch_at_its_base_commit():
    event = {"pull_request": {"base": {"ref": "main", "sha": "9b7e4d2"}, "head": {"ref": "x", "sha": "1111111"}}}
    assert baseline_source("pull_request", event) == ("main", "9b7e4d2")


def test_a_pull_request_into_a_release_branch_compares_with_that_branch():
    event = {"pull_request": {"base": {"ref": "release-2027-01", "sha": "abc1234"}, "head": {"ref": "fix", "sha": "e"}}}
    assert baseline_source("pull_request", event) == ("release-2027-01", "abc1234")


def test_a_push_to_the_default_branch_compares_with_the_commit_before_it():
    event = {"ref": "refs/heads/main", "before": "3f2a1c0", "repository": {"default_branch": "main"}}
    assert baseline_source("push", event) == ("main", "3f2a1c0")


def test_a_push_to_another_branch_has_no_baseline():
    event = {"ref": "refs/heads/lower-the-bar", "before": "3f2a1c0", "repository": {"default_branch": "main"}}
    with pytest.raises(ValueError) as raised:
        baseline_source("push", event)
    assert str(raised.value) == (
        "a push to refs/heads/lower-the-bar has no baseline: the gate runs on pull requests and on pushes to main"
    )


def test_another_event_is_refused():
    with pytest.raises(ValueError) as raised:
        baseline_source("schedule", {})
    assert str(raised.value) == "the gate does not run on schedule events"


# override_problems: a gate-policy owner's acceptance of one pull request's inconclusive result.


def test_a_complete_override_for_this_pull_request_has_no_problems(tmp_path):
    assert override_problems(override(tmp_path), PR) == []


def test_no_override_file_says_who_adds_one(tmp_path):
    missing = tmp_path / "88.json"
    assert override_problems(missing, PR) == [
        f"no override: an owner of the gate policy adds {missing} to this pull request, with a reason"
    ]


def test_an_override_for_another_pull_request_is_refused(tmp_path):
    assert override_problems(override(tmp_path, pull_request=87), PR) == ["the override is for pull request 87, not 88"]


def test_an_override_with_no_approver_or_reason_lists_both(tmp_path):
    assert override_problems(override(tmp_path, approved_by=" ", reason=""), PR) == [
        "the override names no approver",
        "the override gives no reason",
    ]


# gate_exit: the summary and the exit code.


def test_a_missing_report_blocks(tmp_path):
    summary = tmp_path / "summary.md"
    assert gate_exit(tmp_path / "report.json", summary, tmp_path / "none.json", PR) == 1
    assert summary.read_text() == (
        "## Eval gate: no report\n\nThe eval report is missing, so the eval did not run. The gate blocks.\n"
    )


def test_a_block_writes_its_reasons_and_exits_one(tmp_path):
    code, text = run_gate(tmp_path, "block", ["worse: 9 regressions and 1 fix, p = 0.021"])
    assert code == 1
    assert text == (
        "## Eval gate: block\n\nMeasured on bookings-golden@v2 at commit 9b7e4d2.\n\n"
        "- worse: 9 regressions and 1 fix, p = 0.021\n"
    )


def test_an_override_never_lets_a_block_through(tmp_path):
    assert run_gate(tmp_path, "block", ["x"], override(tmp_path))[0] == 1


def test_a_pass_exits_zero(tmp_path):
    code, text = run_gate(tmp_path, "pass", ["0 regressions and 3 fixes"])
    assert code == 0 and text.startswith("## Eval gate: pass\n")


def test_inconclusive_without_an_override_exits_one_and_says_who_decides(tmp_path):
    code, text = run_gate(tmp_path, "inconclusive", ["2 regressions and 1 fix ..."])
    assert code == 1
    assert text.endswith(
        "- 2 regressions and 1 fix ...\n\nA person decides:\n"
        f"- no override: an owner of the gate policy adds {tmp_path / 'none.json'} to this pull request,"
        " with a reason\n"
    )


def test_inconclusive_with_a_valid_override_exits_zero_and_names_who_accepted_it(tmp_path):
    code, text = run_gate(tmp_path, "inconclusive", ["2 regressions and 1 fix ..."], override(tmp_path))
    assert code == 0
    assert text.endswith(f"\nAccepted by {OPS}: The two regressions are flaky WhatsApp cases.\n")


def test_inconclusive_with_an_override_for_another_pull_request_exits_one(tmp_path):
    code, text = run_gate(tmp_path, "inconclusive", ["x"], override(tmp_path, pull_request=87))
    assert code == 1 and text.endswith("A person decides:\n- the override is for pull request 87, not 88\n")


@pytest.mark.parametrize("result", ["passed", "unknown", ""])
def test_a_result_the_gate_does_not_know_blocks(tmp_path, result):
    assert run_gate(tmp_path, result, ["x"])[0] == 1


def test_the_summary_is_appended_to_not_replaced(tmp_path):
    summary = tmp_path / "summary.md"
    summary.write_text("## Tests\n\nAll passed.\n\n")
    gate_exit(report(tmp_path, "pass", ["0 regressions and 0 fixes"]), summary, tmp_path / "none.json", PR)
    assert summary.read_text().startswith("## Tests\n\nAll passed.\n\n## Eval gate: pass\n")


# bar_change_problems: who may move the bar, and not beside the code it judges.


def test_the_codeowners_file_names_the_owners_of_each_path():
    assert owners_of("reader/prompt.py", CODEOWNERS) == [TEAM]
    for path in ["gate/policy.json", ".github/workflows/eval-gate.yml", "evals/decide.py", "recorded/outputs.jsonl"]:
        assert owners_of(path, CODEOWNERS) == [OPS, LEADS]
    assert owners_of("golden/v2/bookings.jsonl", CODEOWNERS) == [OPS]


def test_every_protected_path_has_owners_other_than_the_team():
    for entry in PROTECTED:
        path = entry + "any/file.txt" if entry.endswith("/") else entry
        assert owners_of(path, CODEOWNERS) != [TEAM], entry


def test_codeowners_itself_is_protected():
    assert bar_change_problems(["CODEOWNERS"], [TEAM], CODEOWNERS) == [
        f"CODEOWNERS needs an approval from {OPS} or {LEADS}"
    ]
    assert bar_change_problems(["CODEOWNERS", "reader/prompt.py"], [OPS], CODEOWNERS) == [
        "the bar and the code it judges change in one pull request: move the protected change to its own pull request"
    ]


# approving_teams: from the logins that approved to the teams that own paths.

MEMBERS = {OPS: ["ops-lead", "ops-planner"], LEADS: ["reader-lead"], TEAM: ["reader-lead", "reader-dev"]}


def test_an_approver_counts_for_every_team_they_are_in():
    assert approving_teams(["reader-lead"], MEMBERS) == sorted([LEADS, TEAM])


def test_an_approver_in_no_owner_team_counts_for_nothing():
    assert approving_teams(["visitor"], MEMBERS) == []


def test_logins_are_matched_whatever_their_case():
    assert approving_teams(["Ops-Lead"], MEMBERS) == [OPS]


def test_teams_come_out_sorted_once_each():
    assert approving_teams(["reader-dev", "ops-planner", "ops-lead"], MEMBERS) == sorted([OPS, TEAM])


def test_an_operations_member_approving_a_golden_set_change_may_merge():
    approvals = approving_teams(["Ops-Planner"], MEMBERS)
    assert bar_change_problems(["golden/bookings.jsonl"], approvals, CODEOWNERS) == []


def test_an_approver_outside_operations_cannot_approve_a_golden_set_change():
    approvals = approving_teams(["reader-lead"], MEMBERS)
    assert bar_change_problems(["golden/bookings.jsonl"], approvals, CODEOWNERS) == [
        f"golden/bookings.jsonl needs an approval from {OPS}"
    ]


def bar_files(tmp_path, changed, approvers):
    names = ("changed.txt", "approvers.txt", "members.txt")
    members = "".join(f"{team} {login}\n" for team, logins in MEMBERS.items() for login in logins)
    for name, text in zip(names, ("\n".join(changed) + "\n", "\n".join(approvers) + "\n", members), strict=True):
        (tmp_path / name).write_text(text, encoding="utf-8")
    return [tmp_path / name for name in names] + [HERE / "CODEOWNERS"]


def test_bar_check_passes_a_golden_set_change_an_operations_member_approved(tmp_path, capsys):
    assert bar_check(*bar_files(tmp_path, ["golden/bookings.jsonl"], ["ops-lead"])) == 0
    assert capsys.readouterr().out == ""


def test_bar_check_blocks_a_golden_set_change_only_a_reader_lead_approved(tmp_path, capsys):
    assert bar_check(*bar_files(tmp_path, ["golden/bookings.jsonl"], ["reader-lead"])) == 1
    assert capsys.readouterr().out == f"cannot merge: golden/bookings.jsonl needs an approval from {OPS}\n"


def test_a_code_change_alone_needs_nothing_more():
    assert bar_change_problems(["reader/prompt.py"], [TEAM], CODEOWNERS) == []


def test_a_bar_change_approved_by_an_owner_may_merge():
    assert bar_change_problems(["gate/policy.json"], [LEADS], CODEOWNERS) == []


def test_a_bar_change_without_an_owners_approval_may_not():
    assert bar_change_problems(["gate/policy.json"], [TEAM], CODEOWNERS) == [
        f"gate/policy.json needs an approval from {OPS} or {LEADS}"
    ]


@pytest.mark.parametrize("path", [".github/workflows/eval-gate.yml", "evals/decide.py", "recorded/outputs.jsonl"])
def test_the_workflow_the_eval_code_and_the_recorded_outputs_are_protected(path):
    assert bar_change_problems([path], [TEAM], CODEOWNERS) == [f"{path} needs an approval from {OPS} or {LEADS}"]


def test_a_nested_golden_set_needs_the_customers_operations_owners():
    assert bar_change_problems(["golden/v2/bookings.jsonl"], [LEADS], CODEOWNERS) == [
        f"golden/v2/bookings.jsonl needs an approval from {OPS}"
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
        "the bar and the code it judges change in one pull request: move the protected change to its own pull request"
    ]


def test_an_override_may_sit_beside_the_code_it_accepts_once_an_owner_approves():
    changed = ["gate/overrides/88.json", "reader/prompt.py"]
    assert bar_change_problems(changed, [OPS], CODEOWNERS) == []
    assert bar_change_problems(changed, [TEAM], CODEOWNERS) == [
        f"gate/overrides/88.json needs an approval from {OPS} or {LEADS}"
    ]


# The workflow.

WORKFLOW = (HERE / "eval-gate.yml").read_text(encoding="utf-8")


def test_the_workflow_runs_on_pull_requests_into_main_and_pushes_to_main():
    assert "  pull_request:\n    branches: [main]\n  push:\n    branches: [main]\n" in WORKFLOW


def test_the_baseline_is_a_push_run_on_the_base_branch_at_the_base_commit():
    assert '--event push --branch "$BASE" --commit "$BASE_SHA"' in WORKFLOW
    assert "github.base_ref || github.event.repository.default_branch" in WORKFLOW
    assert "github.event.pull_request.base.sha || github.event.before" in WORKFLOW
    assert "head_ref" not in WORKFLOW


def test_the_first_push_to_main_records_a_baseline():
    assert "--first" in WORKFLOW


def test_the_bar_check_runs_from_the_base_commit_not_the_pull_request():
    assert "ref: ${{ github.event.pull_request.base.sha }}\n          path: base" in WORKFLOW
    check = WORKFLOW.split("- name: Check who may move the bar\n")[1].split("- name:")[0]
    assert "working-directory: base" in check
    assert "python3 -m evals.bar_check ../changed.txt ../approvers.txt ../members.txt CODEOWNERS" in check
    assert 'GH_TOKEN="$TEAMS_TOKEN" gh api --paginate "orgs/$org/teams/$slug/members"' in check


def test_an_old_results_file_is_deleted_before_the_eval_runs():
    run = WORKFLOW.split("- name: Run the eval on recorded outputs\n")[1].split("- name:")[0]
    assert run.index("rm -f results.json report.json") < run.index("python3 -m evals.run")


def test_an_expired_baseline_is_never_downloaded_and_only_a_push_starts_a_new_one():
    download = WORKFLOW.split("- name: Download the baseline from main's last run\n")[1].split("- name:")[0]
    assert ".expired == false" in download
    assert 'elif [ "${{ github.event_name }}" = "push" ]; then' in download


def test_the_gate_step_always_runs_and_passes_the_override_for_this_pull_request():
    gate = WORKFLOW.split("- name: Gate\n")[1].split("- name:")[0]
    assert "if: always()" in gate
    assert 'python3 -m evals.exit report.json "$GITHUB_STEP_SUMMARY" "gate/overrides/' in gate


def test_every_action_is_pinned_by_commit():
    uses = [line.split("uses:")[1].strip() for line in WORKFLOW.splitlines() if "uses:" in line]
    assert uses and all("@" in use and len(use.split("@")[1].split()[0]) == 40 for use in uses)


def test_the_workflow_only_reads():
    assert "permissions:\n  contents: read\n" in WORKFLOW and ": write" not in WORKFLOW
    assert "if: always() && github.ref == 'refs/heads/main'" in WORKFLOW
