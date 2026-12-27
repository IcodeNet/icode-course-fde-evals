"""Step 3.4: the gate in GitHub Actions, and who may move the bar.

eval-gate.yml, beside this file, is the workflow: it runs step 3.1's suite, takes the baseline from main, decides as
steps 3.2 and 3.3 do, and ends with this step's exit code. CODEOWNERS says who must approve a change to the gate's
policy and the golden sets. Everything here runs offline on invented events and reports. Run it with `python main.py`.
"""

import json
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

HERE = Path(__file__).parent
# The paths that set the bar: the gate's policy and quarantine list, and the golden sets.
PROTECTED = ("gate/", "golden/")


def owners_of(path: str, codeowners: str) -> list[str]:
    """The owners of a repository path, read from CODEOWNERS text as GitHub reads it: the last matching line wins.
    Given: nothing to write.

    This reads the three kinds of pattern the course's CODEOWNERS uses: "*" (every file), "/dir/" (everything under a
    folder at the top of the repository) and "/dir/*.ext" (a glob from the top). Blank lines and # comments are skipped.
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
            matched = fnmatch(path, pattern.lstrip("/"))
        if matched:
            owners = names
    return owners


def baseline_branch(event_name: str, event: dict[str, Any]) -> str:
    """The branch whose last successful run is the baseline, from GitHub's event name and event payload.

    - "pull_request": the branch the pull request will merge into, event["pull_request"]["base"]["ref"]. Never the
      pull request's own branch: a baseline from the change itself always agrees with the change.
    - "push": the repository's default branch, event["repository"]["default_branch"], when the push is to it
      (event["ref"] is "refs/heads/<default branch>"). A push to any other branch raises
      ValueError("a push to <ref> has no baseline: the gate runs on pull requests and on pushes to <default branch>").
    - Any other event raises ValueError("the gate does not run on <event name> events").
    """
    if event_name == "pull_request":
        return str(event["pull_request"]["base"]["ref"])
    if event_name == "push":
        default = str(event["repository"]["default_branch"])
        if event["ref"] == f"refs/heads/{default}":
            return default
        raise ValueError(
            f"a push to {event['ref']} has no baseline: the gate runs on pull requests and on pushes to {default}"
        )
    raise ValueError(f"the gate does not run on {event_name} events")


def gate_exit(report: Path, summary: Path) -> int:
    """Write the job summary and return the exit code that passes (0) or blocks (1) the pull request.

    - No report file: append "## Eval gate: no report\\n\\nThe eval report is missing, so the eval did not run.
      The gate blocks.\\n" to the summary and return 1. A missing report is never a pass.
    - Otherwise read the report, JSON with "result", "reasons", "set_version" and "commit", and append:
      "## Eval gate: <result>\\n\\nMeasured on <set_version> at commit <commit>.\\n\\n", then "- <reason>\\n" for each
      reason, then, for "inconclusive" only, "\\nA person decides: an owner of the gate policy approves this pull
      request, or the set gets more cases.\\n".
    - Return 1 for "block", and 0 for "pass" and "inconclusive". An inconclusive result passes the job, and
      bar_change_problems and the approval rules decide whether the pull request may merge.
    Append to the summary file, creating it if it is missing: other steps write to it too.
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
        if data["result"] == "inconclusive":
            out.write(
                "\nA person decides: an owner of the gate policy approves this pull request,"
                " or the set gets more cases.\n"
            )
    return 1 if data["result"] == "block" else 0


def bar_change_problems(changed: list[str], approvals: list[str], codeowners: str) -> list[str]:
    """Why a pull request that touches the bar may not merge yet, one line per problem. An empty list means it may.

    - For each changed file under PROTECTED, in sorted order, whose owners (owners_of) include nobody in `approvals`:
      "<file> needs an approval from <owners joined by ' or '>".
    - When the pull request changes files under PROTECTED and also any other file: "the bar and the code it judges
      change in one pull request: move the gate or golden-set change to its own pull request". A bar lowered beside
      the change it lets through hides the regression it was there to catch.
    """
    protected = sorted(path for path in changed if path.startswith(PROTECTED))
    problems = []
    for path in protected:
        owners = owners_of(path, codeowners)
        if not set(owners) & set(approvals):
            problems.append(f"{path} needs an approval from {' or '.join(owners)}")
    if protected and len(protected) < len(changed):
        problems.append(
            "the bar and the code it judges change in one pull request:"
            " move the gate or golden-set change to its own pull request"
        )
    return problems


if __name__ == "__main__":
    event = {"pull_request": {"base": {"ref": "main"}, "head": {"ref": "lower-the-bar"}}}
    print(f"baseline branch: {baseline_branch('pull_request', event)}")
    codeowners = (HERE / "CODEOWNERS").read_text(encoding="utf-8")
    changed = ["gate/policy.json", "reader/prompt.py"]
    for line in bar_change_problems(changed, ["@acme-logistics/booking-reader"], codeowners):
        print(f"cannot merge: {line}")
