"""Step 3.4: the gate in GitHub Actions, and who may move the bar.

eval-gate.yml, beside this file, is the workflow: it checks who may move the bar, runs step 3.1's suite, takes the
baseline from main, decides as steps 3.2 and 3.3 do, and ends with this step's exit code. CODEOWNERS says who must
approve a change to the paths that decide what "worse" means. Everything here runs offline on invented events and
reports. Run it with `python main.py`.
"""

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
# The paths that decide what "worse" means: the gate's policy, quarantine list and overrides; the golden sets; the
# workflows; the eval code; the recorded outputs; and CODEOWNERS itself, which says who owns all of them.
PROTECTED = ("gate/", "golden/", ".github/", "evals/", "recorded/", "CODEOWNERS")
# A gate-policy owner's acceptance of an inconclusive result, one file per pull request. It may sit beside other code.
OVERRIDES = "gate/overrides/"
# The results that let a pull request through. Anything else, including a result the gate does not know, blocks.
PASSING = ("pass",)


def owners_of(path: str, codeowners: str) -> list[str]:
    """The owners of a repository path, read from CODEOWNERS text as GitHub reads it: the last matching line wins.
    Given: nothing to write.

    This reads the kinds of pattern the course's CODEOWNERS uses: "*" (every file), "/dir/" (every file under a folder
    at the top of the repository, at any depth) and "/path" (one file). GitHub also reads globs such as "*.jsonl",
    where "*" never crosses a "/"; this function does not, so a CODEOWNERS file with globs needs a real parser.
    Blank lines and # comments are skipped.
    """
    owners: list[str] = []
    for line in codeowners.splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        pattern, *names = line.split()
        if pattern == "*":
            matched = True
        elif pattern.startswith("/") and pattern.endswith("/"):
            matched = path.startswith(pattern[1:])
        else:
            matched = path == pattern.lstrip("/")
        if matched:
            owners = names
    return owners


def approving_teams(approvers: list[str], members: dict[str, list[str]]) -> list[str]:
    """The owner handles (teams, such as "@acme-logistics/operations") with at least one approver among their members,
    sorted. GitHub logins are not case-sensitive, so "Ops-Lead" and "ops-lead" are one person. `members` maps each
    team handle to its members' logins; the workflow reads it from GitHub's team API, which needs a token allowed to
    read the organisation's teams (a GitHub App's, for example), not the job's own token."""
    approving = {login.casefold() for login in approvers}
    return sorted(team for team, logins in members.items() if approving & {login.casefold() for login in logins})


def baseline_source(event_name: str, event: dict[str, Any]) -> tuple[str, str]:
    """The branch and the commit whose last successful push run is the baseline, from GitHub's event name and payload.

    - "pull_request": the branch the pull request will merge into and the commit it was opened against,
      (event["pull_request"]["base"]["ref"], event["pull_request"]["base"]["sha"]). Never the pull request's own
      branch: a baseline from the change itself always agrees with the change.
    - "push": the repository's default branch, event["repository"]["default_branch"], and the commit before the push,
      event["before"], when the push is to the default branch (event["ref"] is "refs/heads/<default branch>"). A push
      to any other branch raises ValueError("a push to <ref> has no baseline: the gate runs on pull requests and on
      pushes to <default branch>").
    - Any other event raises ValueError("the gate does not run on <event name> events").
    """
    if event_name == "pull_request":
        base = event["pull_request"]["base"]
        return str(base["ref"]), str(base["sha"])
    if event_name == "push":
        default = str(event["repository"]["default_branch"])
        if event["ref"] == f"refs/heads/{default}":
            return default, str(event["before"])
        raise ValueError(
            f"a push to {event['ref']} has no baseline: the gate runs on pull requests and on pushes to {default}"
        )
    raise ValueError(f"the gate does not run on {event_name} events")


def override_problems(override: Path, pull_request: int) -> list[str]:
    """Why the override file does not accept this pull request's inconclusive result. An empty list means it does.

    - No file: "no override: an owner of the gate policy adds <override> to this pull request, with a reason"
    - Otherwise read it, JSON with "pull_request", "approved_by" and "reason", and list, in this order:
      a different pull request number: "the override is for pull request <its number>, not <pull_request>";
      no approver, or only spaces: "the override names no approver"; no reason, or only spaces: "the override gives
      no reason".
    The file sits under /gate/, so GitHub asks a gate-policy owner to approve the pull request that adds it. The
    approver's name is what the file says, and nothing here checks it: the check is GitHub's code-owner review.
    """
    if not override.exists():
        return [f"no override: an owner of the gate policy adds {override} to this pull request, with a reason"]
    data = json.loads(override.read_text(encoding="utf-8"))
    problems = []
    if data.get("pull_request") != pull_request:
        problems.append(f"the override is for pull request {data.get('pull_request')}, not {pull_request}")
    if not str(data.get("approved_by") or "").strip():
        problems.append("the override names no approver")
    if not str(data.get("reason") or "").strip():
        problems.append("the override gives no reason")
    return problems


def gate_exit(report: Path, summary: Path, override: Path, pull_request: int) -> int:
    """Write the gate's section of the step summary, and return the exit code: 0 lets the pull request through, 1
    blocks it.

    - No report file: write "## Eval gate: no report\n\nThe eval report is missing, so the eval did not run.
      The gate blocks.\n" and return 1. A missing report is never a pass.
    - Otherwise read the report, JSON with "result", "reasons", "set_version" and "commit", and write:
      "## Eval gate: <result>\n\nMeasured on <set_version> at commit <commit>.\n\n", then "- <reason>\n" for each
      reason.
    - "pass" (the only result in PASSING) returns 0.
    - "inconclusive": with no override_problems, write "\nAccepted by <approved_by>: <reason>\n" and return 0;
      otherwise write "\nA person decides:\n" and "- <problem>\n" for each problem, and return 1.
    - "block", or any result the gate does not know, returns 1.
    Append to the summary file, creating it if it is missing, so nothing written there before is lost.
    """
    with summary.open("a", encoding="utf-8") as out:
        if not report.exists():
            out.write(
                "## Eval gate: no report\n\nThe eval report is missing, so the eval did not run. The gate blocks.\n"
            )
            return 1
        data = json.loads(report.read_text(encoding="utf-8"))
        out.write(
            f"## Eval gate: {data['result']}\n\nMeasured on {data['set_version']} at commit {data['commit']}.\n\n"
        )
        for reason in data["reasons"]:
            out.write(f"- {reason}\n")
        if data["result"] in PASSING:
            return 0
        if data["result"] == "inconclusive":
            problems = override_problems(override, pull_request)
            if not problems:
                accepted = json.loads(override.read_text(encoding="utf-8"))
                out.write(f"\nAccepted by {accepted['approved_by']}: {accepted['reason']}\n")
                return 0
            out.write("\nA person decides:\n")
            for problem in problems:
                out.write(f"- {problem}\n")
        return 1


def bar_change_problems(changed: list[str], approvals: list[str], codeowners: str) -> list[str]:
    """Why a pull request that touches a protected path may not merge yet, one line per problem. An empty list means it
    may. `approvals` are the owner handles (teams) whose members approved the pull request.

    - For each changed file under PROTECTED, in sorted order, whose owners (owners_of) include nobody in `approvals`:
      "<file> needs an approval from <owners joined by ' or '>".
    - When the pull request changes files under PROTECTED, other than an override under OVERRIDES, and also any file
      outside PROTECTED: "the bar and the code it judges change in one pull request: move the protected change to its
      own pull request". A bar lowered beside the change it lets through hides the regression it was there to catch.
      An override is the exception: it accepts one inconclusive result of the pull request it sits in.
    """
    protected = sorted(path for path in changed if path.startswith(PROTECTED))
    problems = []
    for path in protected:
        owners = owners_of(path, codeowners)
        if not set(owners) & set(approvals):
            problems.append(f"{path} needs an approval from {' or '.join(owners)}")
    moves_the_bar = [path for path in protected if not path.startswith(OVERRIDES)]
    if moves_the_bar and len(protected) < len(changed):
        problems.append(
            "the bar and the code it judges change in one pull request:"
            " move the protected change to its own pull request"
        )
    return problems


def bar_check(changed: Path, approvers: Path, members: Path, codeowners: Path) -> int:
    """The workflow's "Check who may move the bar" step: approving_teams, then bar_change_problems. Given: nothing to
    write. In a real repository evals/bar_check.py calls it with the four file names it is given. Each file is plain
    text, written by the workflow's earlier commands, so it runs offline here:

    - `changed`: the pull request's changed files, one path per line (gh pr diff --name-only).
    - `approvers`: the logins that approved it, one per line (GitHub's reviews API).
    - `members`: one "<team handle> <login>" line per member of each owner team in CODEOWNERS (GitHub's team API,
      read with a token allowed to read the organisation's teams).
    - `codeowners`: the CODEOWNERS file of the base commit.

    It prints each problem and returns 1 when there is one, 0 when there is none.
    """
    paths = changed.read_text(encoding="utf-8").split()
    logins = approvers.read_text(encoding="utf-8").split()
    teams: dict[str, list[str]] = {}
    for line in members.read_text(encoding="utf-8").splitlines():
        if line.strip():
            team, login = line.split()
            teams.setdefault(team, []).append(login)
    approvals = approving_teams(logins, teams)
    problems = bar_change_problems(paths, approvals, codeowners.read_text(encoding="utf-8"))
    for problem in problems:
        print(f"cannot merge: {problem}")
    return 1 if problems else 0


if __name__ == "__main__":
    event = {"pull_request": {"base": {"ref": "main", "sha": "9b7e4d2"}, "head": {"ref": "lower-the-bar"}}}
    branch, commit = baseline_source("pull_request", event)
    print(f"baseline: the last successful push run on {branch} at commit {commit}")
    codeowners = (HERE / "CODEOWNERS").read_text(encoding="utf-8")
    changed = ["gate/policy.json", "reader/prompt.py"]
    for line in bar_change_problems(changed, ["@acme-logistics/booking-reader"], codeowners):
        print(f"cannot merge: {line}")
