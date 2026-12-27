"""Step 3.2: compare a pull request's eval run with the baseline from main, case by case, and decide: pass, block, or
inconclusive.

runs.json holds the baseline run of main (named main-0412: the branch, and the number of the run on it) and six pull
requests' runs on bookings-golden@v2, 120 cases each, as step 3.1's recorder writes them, after step 3.3's quarantine
list is applied to both runs, and the cases that serve a criterion allowing no failures (BR-003 and BR-005, the legal
documents of step 1.1). All are invented. The golden set's version and hash are checked first, as step 1.4 does, so
both runs are on the same exam. Run it with `python main.py`.
"""

import json
import math
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# The chance of a difference this large or larger, if the change made no difference, below which the gate blocks.
ALPHA = 0.05


class Diff(BaseModel):
    """Case by case against the baseline, each list sorted by id. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    regressions: list[str]
    fixes: list[str]
    added: list[str]
    removed: list[str]


class Decision(BaseModel):
    """The gate's decision and its reasons, in words. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    result: Literal["pass", "block", "inconclusive"]
    reasons: list[str]


def load_runs(path: Path = HERE / "runs.json") -> tuple[dict[str, dict[str, str]], list[str]]:
    """Every run's results by case id, and the cases that allow no failures. Given: nothing to write."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return data["runs"], list(data["never"])


def compare_runs(baseline: dict[str, str], candidate: dict[str, str]) -> Diff:
    """Line two runs up by case id, as AI Agents and Evals step 3.3 does. Only "passed" is a pass: a failure, an error
    and a skip all count as not passing. Given: nothing to write."""

    def passed(run: dict[str, str], case: str) -> bool:
        return run.get(case) == "passed"

    shared = sorted(set(baseline) & set(candidate))
    return Diff(
        regressions=[case for case in shared if passed(baseline, case) and not passed(candidate, case)],
        fixes=[case for case in shared if not passed(baseline, case) and passed(candidate, case)],
        added=sorted(set(candidate) - set(baseline)),
        removed=sorted(set(baseline) - set(candidate)),
    )


def count(number: int, noun: str) -> str:
    """ "1 regression", "2 regressions", "1 fix", "0 fixes". Given: nothing to write."""
    plural = noun + ("es" if noun.endswith("x") else "s")
    return f"{number} {noun if number == 1 else plural}"


def sign_test(regressions: int, fixes: int) -> float:
    """The exact two-sided sign test on the cases that changed: if the change made no difference, each changed case is
    as likely to be a regression as a fix, like a fair coin. Return the chance of a split at least this uneven.

    With n = regressions + fixes and k = the smaller of the two, that is 2 * (C(n, 0) + ... + C(n, k)) / 2**n,
    at most 1.
    With no changed cases (n = 0), return 1.0. Use math.comb. Cases that did not change are not counted: they say
    nothing about which way the change pushed.
    """
    changed = regressions + fixes
    if changed == 0:
        return 1.0
    smaller = min(regressions, fixes)
    tail = sum(math.comb(changed, k) for k in range(smaller + 1))
    return min(1.0, 2 * tail / 2**changed)


def gate(baseline: dict[str, str], candidate: dict[str, str], never: list[str], alpha: float = ALPHA) -> Decision:
    """The gate's decision on a candidate run against the baseline.

    Block, with every reason that applies, in this order:
    - cases with no result in the candidate: "results missing for <ids joined by ', '>"
    - each case in `never` that is not "passed" in the candidate, in id order, whether it passed on main or not, and
      whether or not either run has it at all: "<id> is not passing, and it serves a criterion that allows no
      failures". One failure breaks "never", so a case failing on both runs, new and failing, or missing, blocks too
    Otherwise, with r regressions and f fixes and p = sign_test(r, f) shown to 3 decimal places:
    Write "<r> regressions" and "<f> fixes" with `count`, such as "1 regression" and "0 fixes".
    - r > f and p < alpha: block, "worse: <r> regressions and <f> fixes, p = <p>"
    - r > f and p >= alpha: inconclusive, "<r> regressions and <f> fixes cannot tell a change from chance (p = <p>):
      a person decides, or the set needs more cases"
    - otherwise: pass, "<r> regressions and <f> fixes"
    """
    diff = compare_runs(baseline, candidate)
    blocks = []
    if diff.removed:
        blocks.append(f"results missing for {', '.join(diff.removed)}")
    blocks += [
        f"{case} is not passing, and it serves a criterion that allows no failures"
        for case in sorted(never)
        if candidate.get(case) != "passed"
    ]
    if blocks:
        return Decision(result="block", reasons=blocks)
    r, f = len(diff.regressions), len(diff.fixes)
    p = sign_test(r, f)
    changes = f"{count(r, 'regression')} and {count(f, 'fix')}"
    if r > f and p < alpha:
        return Decision(result="block", reasons=[f"worse: {changes}, p = {p:.3f}"])
    if r > f:
        reason = (
            f"{changes} cannot tell a change from chance (p = {p:.3f}): a person decides, or the set needs more cases"
        )
        return Decision(result="inconclusive", reasons=[reason])
    return Decision(result="pass", reasons=[changes])


if __name__ == "__main__":
    runs, never = load_runs()
    baseline = runs.pop("main-0412")
    for name, run in runs.items():
        decision = gate(baseline, run, never)
        print(f"{name}: {decision.result:12} {'; '.join(decision.reasons)}")
