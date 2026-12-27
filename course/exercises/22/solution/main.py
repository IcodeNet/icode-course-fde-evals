"""Step 2.2: check the hand-over note judge against acme-logistics' planners, slice by slice, and decide where its
verdicts may count.

labels.jsonl holds a sample of notes, each with the slice it belongs to, the judge's verdict and, where a planner has
looked, the planner's own mark. All are invented. Run it with `python main.py`.
"""

import math
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
Z95 = 1.96
# Agreed with the Head of Operations before the sample was labelled: the judge may count for a slice only if, at 95%
# confidence, it passes at most 15% of the notes a planner fails, measured on at least 20 notes a planner failed.
MAX_LENIENT = 0.15
MIN_FAILS = 20


class Row(BaseModel):
    """One note in the sample. `planner` is None when no planner has marked it yet. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    slice: str
    judge: Literal["pass", "fail", "no verdict"]
    planner: Literal["pass", "fail"] | None


class Counts(BaseModel):
    """One slice's comparison, on the notes both the judge and a planner marked. Given.

    - labelled: notes with both marks; agree: both said the same.
    - lenient: the judge passed a note the planner failed; harsh: the judge failed a note the planner passed.
    - planner_fails: notes the planner failed, the denominator of the lenient rate.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    labelled: int
    agree: int
    lenient: int
    harsh: int
    planner_fails: int


def load_rows(path: Path = HERE / "labels.jsonl") -> list[Row]:
    """The labelled sample. Given: nothing to write."""
    return [Row.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def wilson(passed: int, cases: int, z: float = Z95) -> tuple[float, float]:
    """Wilson's score interval, as step 1.5 builds it. Given: nothing to write."""
    p, n = passed / cases, cases
    denominator = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denominator
    half = z / denominator * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    low = 0.0 if passed == 0 else max(0.0, centre - half)
    high = 1.0 if passed == cases else min(1.0, centre + half)
    return low, high


def slice_counts(rows: list[Row]) -> dict[str, Counts]:
    """Counts for each slice, with the slices in sorted order.

    Use only the rows a planner has marked and the judge gave a verdict on: a row with planner None, or with the judge's
    "no verdict", says nothing about how the judge agrees with planners. A slice whose rows are all left out is not
    in the result.
    """
    grouped: dict[str, list[Row]] = {}
    for row in rows:
        if row.planner is None or row.judge == "no verdict":
            continue
        grouped.setdefault(row.slice, []).append(row)
    counts = {}
    for name in sorted(grouped):
        items = grouped[name]
        counts[name] = Counts(
            labelled=len(items),
            agree=sum(row.judge == row.planner for row in items),
            lenient=sum(row.judge == "pass" and row.planner == "fail" for row in items),
            harsh=sum(row.judge == "fail" and row.planner == "pass" for row in items),
            planner_fails=sum(row.planner == "fail" for row in items),
        )
    return counts


def lenient_rate(counts: Counts) -> tuple[float, float, float] | None:
    """The share of the planner's failed notes that the judge passed, with Wilson's interval: (rate, low, high).
    None when the planner failed no note in the slice, since there is nothing to be lenient about."""
    if counts.planner_fails == 0:
        return None
    low, high = wilson(counts.lenient, counts.planner_fails)
    return counts.lenient / counts.planner_fails, low, high


def decide(by_slice: dict[str, Counts], max_lenient: float = MAX_LENIENT, min_fails: int = MIN_FAILS) -> dict[str, str]:
    """For each slice, in the order given, whether the judge's verdicts may count there, and why.

    - Fewer than `min_fails` notes the planner failed: "not accepted: <n> failed notes labelled, at least <min_fails>
      needed".
    - Otherwise, the upper end of the lenient rate's interval above `max_lenient`: "not accepted: lenient on up to
      <high> of failed notes, above <max_lenient>".
    - Otherwise: "accepted: lenient on at most <high> of failed notes".
    Show <high> and <max_lenient> as whole percentages, such as 13% and 15%.
    """
    decisions = {}
    for name, counts in by_slice.items():
        rate = lenient_rate(counts)
        if counts.planner_fails < min_fails or rate is None:
            decisions[name] = f"not accepted: {counts.planner_fails} failed notes labelled, at least {min_fails} needed"
        elif rate[2] > max_lenient:
            decisions[name] = f"not accepted: lenient on up to {rate[2]:.0%} of failed notes, above {max_lenient:.0%}"
        else:
            decisions[name] = f"accepted: lenient on at most {rate[2]:.0%} of failed notes"
    return decisions


if __name__ == "__main__":
    rows = load_rows()
    by_slice = slice_counts(rows)
    for name, decision in decide(by_slice).items():
        counts = by_slice[name]
        unmarked = sum(row.slice == name and row.judge == "no verdict" for row in rows)
        agree = f"agree {counts.agree}/{counts.labelled}"
        print(f"{name:18} {agree}, lenient {counts.lenient}/{counts.planner_fails}, no verdict {unmarked}: {decision}")
