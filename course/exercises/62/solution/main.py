"""Step 6.2: score drift: has a slice's live pass rate fallen below its baseline, by more than chance explains?

Step 5.1 scores every request with code checks, so every day has a pass rate per slice. A rate moves a little every
day by chance, and a small slice moves a lot. This step adds up the last seven days of each slice on its own, puts
Wilson's interval around the rolling rate, and calls a slice worse only when the whole interval is below the
baseline agreed with the planners, and only when the window holds enough requests to say anything. Every count is
invented. Run it with `python main.py`.
"""

import math
from collections.abc import Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# Each slice's baseline: the share of requests passing every check of step 5.1 in the four weeks after go-live,
# agreed with the planners as what "normal" means. A new slice has none until the planners agree one. Invented.
BASELINES = {"email": 0.97, "portal": 0.96, "whatsapp": 0.93}
# The rolling window, in days: a whole week, so that every window holds the same weekdays and a quiet weekend does
# not look like a drop.
WINDOW_DAYS = 7
# The fewest scored requests a window needs before a slice can be called worse, agreed with the planners. Wilson's
# interval assumes every request is an independent try; a handful of requests is often one customer's template sent
# a few times, and with many slices a few small ones would cross the line by chance every month.
MIN_SCORED = 100
# 1.96 standard deviations either side: step 1.5's 95% interval.
Z95 = 1.96

Status = Literal["worse", "within", "too few", "no baseline"]


class DayScore(BaseModel):
    """One slice on one day: how many requests passed every check, out of how many were scored. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    day: date
    slice: str
    passed: int
    scored: int


class SliceDrift(BaseModel):
    """One slice over one window. Given: nothing to write.

    `low` and `high` are Wilson's interval on the window's rate, None when nothing was scored. `baseline` is None for
    a slice with no baseline.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    slice: str
    passed: int
    scored: int
    low: float | None
    high: float | None
    baseline: float | None
    status: Status


def load_days(path: Path = HERE / "days.jsonl") -> list[DayScore]:
    """The recorded days, one slice and day per line. Given: nothing to write."""
    return [DayScore.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def wilson(passed: int, cases: int, z: float = Z95) -> tuple[float, float]:
    """Step 1.5's Wilson interval for `passed` out of `cases`, as (low, high). Given: nothing to write."""
    if cases < 1 or not 0 <= passed <= cases:
        raise ValueError(f"{passed} passed out of {cases} cases is not a result")
    p, n = passed / cases, cases
    denominator = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denominator
    half = z / denominator * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    low = 0.0 if passed == 0 else max(0.0, centre - half)
    high = 1.0 if passed == cases else min(1.0, centre + half)
    return low, high


def window_totals(days: Sequence[DayScore], slice_: str, end: date, length: int = WINDOW_DAYS) -> tuple[int, int]:
    """The passes and scored requests of one slice over the `length` days that end on `end`, both included: from
    end - (length - 1) days to end. Only that slice's rows count: slices are never pooled. A day with no row adds
    nothing, and rows after `end` or before the window are left out."""
    first = end - timedelta(days=length - 1)
    rows = [row for row in days if row.slice == slice_ and first <= row.day <= end]
    return sum(row.passed for row in rows), sum(row.scored for row in rows)


def slice_status(
    slice_: str, passed: int, scored: int, baseline: float | None, minimum: int = MIN_SCORED
) -> SliceDrift:
    """One slice's drift over a window.

    - `low` and `high` are wilson(passed, scored), or None when scored is 0.
    - The status, in this order: "no baseline" when `baseline` is None; "too few" when scored is below `minimum`;
      "worse" when the interval's high end is below the baseline, so that even the best rate the window allows is
      under it; otherwise "within".
    """
    low, high = wilson(passed, scored) if scored > 0 else (None, None)
    status: Status
    if baseline is None:
        status = "no baseline"
    elif scored < minimum:
        status = "too few"
    elif high is not None and high < baseline:
        status = "worse"
    else:
        status = "within"
    return SliceDrift(slice=slice_, passed=passed, scored=scored, low=low, high=high, baseline=baseline, status=status)


def score_drift(
    days: Sequence[DayScore],
    baselines: Mapping[str, float],
    end: date,
    length: int = WINDOW_DAYS,
    minimum: int = MIN_SCORED,
) -> list[SliceDrift]:
    """Every slice's drift over the window that ends on `end`: the slices of `baselines` first, in their order, then
    the slices of `days` with no baseline, sorted by name, each worked out on its own rows with window_totals and
    slice_status. A slice with no baseline is still reported, as "no baseline", so a new channel is never silently
    left out."""
    names = list(baselines) + sorted({row.slice for row in days} - set(baselines))
    results = []
    for name in names:
        passed, scored = window_totals(days, name, end, length)
        results.append(slice_status(name, passed, scored, baselines.get(name), minimum))
    return results


if __name__ == "__main__":
    days = load_days()
    for end in (date(2027, 1, 24), date(2027, 1, 27), date(2027, 1, 31)):
        print(f"The {WINDOW_DAYS} days to {end}:")
        for result in score_drift(days, BASELINES, end):
            rate = f"{result.passed / result.scored:.1%}" if result.scored else "none"
            interval = f"{result.low:.1%} to {result.high:.1%}" if result.low is not None and result.high else "none"
            baseline = f"{result.baseline:.0%}" if result.baseline is not None else "none"
            print(
                f"  {result.slice:<9} {result.passed:>5} of {result.scored:>5} passed ({rate}), interval {interval},"
                f" baseline {baseline}: {result.status}"
            )
