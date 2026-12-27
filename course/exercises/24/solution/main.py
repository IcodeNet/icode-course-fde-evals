"""Step 2.3: the judge's own regression set. When the provider moves the judge's model alias to a new snapshot, catch
it, replay the frozen labelled sample, and refuse the new judge on any slice where it lets more bad notes through.

frozen.jsonl is the labelled sample from step 2.2, frozen as the judge's golden set: each note's slice and the
planner's mark. old.jsonl and new.jsonl are the judge's recorded verdicts on it, before and after the provider's
update, with the model each reply named. All are invented. Run it with `python main.py`.
"""

import json
import math
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# The snapshot the judge was accepted with, in step 2.2. The request names the alias "claude-haiku-5-5"; the reply
# names the snapshot that answered.
PINNED = "claude-haiku-5-5-20261201"
Z95 = 1.96
MAX_LENIENT = 0.15
MIN_FAILS = 20


class Labelled(BaseModel):
    """One note in the frozen sample, with the planner's mark. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    slice: str
    planner: Literal["pass", "fail"]


class Run(BaseModel):
    """The judge's recorded verdict on one frozen note, and the model that answered (None when no reply came). Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    verdict: Literal["pass", "fail", "no verdict"]
    model: str | None


def load(name: str) -> list[dict[str, object]]:
    """A JSON Lines file beside main.py, as plain dictionaries. Given: nothing to write."""
    lines = (HERE / name).read_text(encoding="utf-8").splitlines()
    return [dict(json.loads(line)) for line in lines if line.strip()]


def wilson_high(passed: int, cases: int, z: float = Z95) -> float:
    """The upper end of Wilson's interval, as step 1.5 builds it. Given: nothing to write."""
    if passed == cases:
        return 1.0
    p, n = passed / cases, cases
    denominator = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denominator
    half = z / denominator * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    return min(1.0, centre + half)


def accepted(lenient: int, fails: int, max_lenient: float = MAX_LENIENT, min_fails: int = MIN_FAILS) -> bool:
    """Step 2.2's rule: enough failed notes, and the lenient rate's upper end at most the bar. Given."""
    return fails >= min_fails and wilson_high(lenient, fails) <= max_lenient


def agreement(runs: list[Run], frozen: list[Labelled]) -> tuple[int, int]:
    """How many verdicts agree with the planner, out of those with a verdict: the one number that hides the slices.
    Given: nothing to write."""
    planner = {item.id: item.planner for item in frozen}
    marked = [run for run in runs if run.verdict != "no verdict"]
    return sum(run.verdict == planner[run.case_id] for run in marked), len(marked)


def model_alert(runs: list[Run], pinned: str = PINNED) -> str | None:
    """None when every reply came from the pinned snapshot; otherwise a line for the team.

    Replies with no model (no reply came) are ignored. The line is "The judge answered as <models> instead of
    <pinned>: replay the frozen sample before its verdicts count.", with the other models sorted and joined by ", ".
    """
    others = sorted({run.model for run in runs if run.model is not None and run.model != pinned})
    if not others:
        return None
    return (
        f"The judge answered as {', '.join(others)} instead of {pinned}:"
        " replay the frozen sample before its verdicts count."
    )


def lenient_by_slice(runs: list[Run], frozen: list[Labelled]) -> dict[str, tuple[int, int]]:
    """For each slice in sorted order, (lenient, planner fails): how many notes the planner failed that the judge
    passed, out of the notes the planner failed that got a verdict. Runs are matched to notes by id; a "no verdict" is
    left out of both numbers."""
    planner = {item.id: item for item in frozen}
    result: dict[str, list[int]] = {}
    for run in runs:
        note = planner[run.case_id]
        if run.verdict == "no verdict" or note.planner != "fail":
            continue
        counts = result.setdefault(note.slice, [0, 0])
        counts[0] += run.verdict == "pass"
        counts[1] += 1
    return {name: (result[name][0], result[name][1]) for name in sorted(result)}


def regressions(old: dict[str, tuple[int, int]], new: dict[str, tuple[int, int]]) -> list[str]:
    """Every slice the old judge was accepted on and the new one is not, in sorted order, as "<slice>: lenient on
    <a> of <n> failed notes with the old judge and <b> of <m> with the new one". A slice the new run has no failed
    notes for counts as not accepted, with 0 of 0."""
    found = []
    for name in sorted(old):
        lenient, fails = old[name]
        if not accepted(lenient, fails):
            continue
        new_lenient, new_fails = new.get(name, (0, 0))
        if not accepted(new_lenient, new_fails):
            found.append(
                f"{name}: lenient on {lenient} of {fails} failed notes with the old judge"
                f" and {new_lenient} of {new_fails} with the new one"
            )
    return found


if __name__ == "__main__":
    frozen = [Labelled.model_validate(item) for item in load("frozen.jsonl")]
    old = [Run.model_validate(item) for item in load("old.jsonl")]
    new = [Run.model_validate(item) for item in load("new.jsonl")]
    print(model_alert(new) or "The judge answered as the pinned snapshot.")
    for label, runs in (("old", old), ("new", new)):
        agree, marked = agreement(runs, frozen)
        print(f"{label} judge: agrees with the planners on {agree} of {marked} ({agree / marked:.1%})")
    for line in regressions(lenient_by_slice(old, frozen), lenient_by_slice(new, frozen)) or ["No slice regressed."]:
        print(f"regressed  {line}")
