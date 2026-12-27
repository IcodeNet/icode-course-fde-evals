"""Step 1.5: report a pass rate as an interval, decide what it shows against the bar, and size a golden set.

A run that passes 118 of 120 cases scores 98.3%, but another 120 cases of the same kind could score a little more or
a little less. Wilson's score interval says how far the true rate could plausibly be from what was measured. Run it
with `python main.py`.
"""

import math
from typing import Literal

# 1.96 standard deviations either side cover 95% of a normal distribution: the usual 95% interval.
Z95 = 1.96
Verdict = Literal["met", "not met", "not shown"]

# acme-logistics' criteria and their latest results: (criterion, passed, cases, bar). Invented.
RESULTS = [
    ("C2 postcodes", 118, 120, 0.98),
    ("C3 legal documents to a planner", 15, 15, 1.0),
    ("C4 delivery windows", 497, 500, 0.98),
    ("C6 partial postcodes to a planner", 7, 12, 0.9),
]


def wilson(passed: int, cases: int, z: float = Z95) -> tuple[float, float]:
    """Wilson's score interval for `passed` out of `cases`, as (low, high), clipped to the range 0 to 1.

    With p = passed / cases and n = cases:
        centre = (p + z**2 / (2 * n)) / (1 + z**2 / n)
        half   = z / (1 + z**2 / n) * sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    and the interval is (centre - half, centre + half). A perfect run ends at exactly 1.0 and no passes start at
    exactly 0.0, whatever the rounding of the arithmetic. Raise ValueError when cases is below 1 or passed is not
    between 0 and cases.
    """
    if cases < 1 or not 0 <= passed <= cases:
        raise ValueError(f"{passed} passed out of {cases} cases is not a result")
    p, n = passed / cases, cases
    denominator = 1 + z**2 / n
    centre = (p + z**2 / (2 * n)) / denominator
    half = z / denominator * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))
    low = 0.0 if passed == 0 else max(0.0, centre - half)
    high = 1.0 if passed == cases else min(1.0, centre + half)
    return low, high


def verdict(passed: int, cases: int, bar: float, z: float = Z95) -> Verdict:
    """What the result shows against the bar: "met" when the whole interval is at or above the bar, "not met" when
    the whole interval is below it, and "not shown" when the interval reaches both sides.

    A bar of 1 ("never fails") is met by no interval, since a sample cannot show a rate of exactly 100%: a perfect
    run on a bar of 1 is "not shown", and any failure is "not met". Such a criterion is held by a rule in code and
    by every case passing, not by an interval.
    """
    low, high = wilson(passed, cases, z)
    if bar >= 1:
        return "not met" if passed < cases else "not shown"
    if low >= bar:
        return "met"
    if high < bar:
        return "not met"
    return "not shown"


def cases_needed(bar: float, z: float = Z95, limit: int = 100_000) -> int | None:
    """The fewest cases for which a perfect run (every case passed) is "met" against `bar`, or None when no number
    up to `limit` is enough (a bar of 1 never is). Count up from 1 and use `wilson`.
    """
    for cases in range(1, limit + 1):
        if wilson(cases, cases, z)[0] >= bar:
            return cases
    return None


if __name__ == "__main__":
    for name, passed, cases, bar in RESULTS:
        low, high = wilson(passed, cases)
        print(
            f"{name}: {passed}/{cases} = {passed / cases:.1%}, 95% interval {low:.1%} to {high:.1%},"
            f" bar {bar:.0%}: {verdict(passed, cases, bar)}"
        )
    for bar in (0.9, 0.95, 0.98, 0.99):
        print(f"To show {bar:.0%} with no failures takes at least {cases_needed(bar)} cases.")
