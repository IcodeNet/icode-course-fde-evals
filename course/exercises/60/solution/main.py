"""Step 6.1: input drift: has the mix of requests moved away from what the golden set and last month look like?

The gate of Module 3 measures the golden set, and Module 5 scores live traffic. Both say something about the system
only while the requests look like the ones measured. This step compares this week's share of each slice (here the
channel a request came by) with the golden set's and last month's, as one number, the population stability index,
and lists every slice that is new this week or gone, which that number alone can hide. A week with too few requests
is not measured. Every count is invented. Run it with `python main.py`.
"""

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# A share of 0 has no logarithm, so before the index is worked out a share of 0 is raised to this floor: 1 request
# in 10,000. It is a convention, not a fact about the data: a different floor gives a different index for a slice
# that is new or gone, which is why drift() lists those slices by name as well.
FLOOR = 0.0001
# The usual rules of thumb for the index (Yurdakul, 2018, cited in the lesson): below 0.10 is "little shift", above
# 0.25 is "significant shift, action required", and in between is a moderate shift.
LITTLE = 0.10
SIGNIFICANT = 0.25
# The fewest requests a week needs before its mix is compared, agreed with the planners: in a quiet week the shares
# move by chance. At 1,000 requests a slice with a true share of 3% has a share within about 1 point of it in 95
# weeks out of 100.
MIN_REQUESTS = 1000

Level = Literal["little shift", "moderate shift", "significant shift"]


class Row(BaseModel):
    """One slice's share of the reference and of the week, each between 0 and 1. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    slice: str
    reference: float
    week: float


class Drift(BaseModel):
    """How far the week's mix has moved from a reference mix. Given: nothing to write.

    `psi` and `level` are None when the week has fewer than the minimum requests. `rows` holds every slice of either
    mix, the reference's slices first, in its order, then the week's new ones, in the week's order. `new` lists the
    slices the week has and the reference does not (missing or 0); `gone` the slices the reference has and the week
    does not. Both are sorted by name.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    requests: int
    psi: float | None
    level: Level | None
    rows: list[Row]
    new: list[str]
    gone: list[str]


def load_mixes(path: Path = HERE / "mixes.json") -> dict[str, dict[str, int]]:
    """Each named mix of requests by slice, from mixes.json; keys that start with _ are notes. Given."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {name: dict(counts) for name, counts in raw.items() if not name.startswith("_")}


def shares(counts: Mapping[str, int]) -> dict[str, float]:
    """Each slice's count divided by the total, in the same order. Given: nothing to write.

    A mix with no requests at all has no shares: raise ValueError, rather than divide by zero.
    """
    total = sum(counts.values())
    if total <= 0:
        raise ValueError("a mix with no requests has no shares")
    return {name: count / total for name, count in counts.items()}


def psi(reference: Mapping[str, int], week: Mapping[str, int]) -> float:
    """The population stability index of the week's mix against the reference mix.

    - Work over every slice of either mix: a slice missing from one has a count of 0 there.
    - Turn each mix into shares with shares(), then raise each share below FLOOR to FLOOR, in both mixes, so that a
      slice with no requests on one side (new this week, or gone) has a logarithm and is counted, not skipped.
    - The index is the sum over the slices of (week share - reference share) * ln(week share / reference share).
    Each term is 0 or more, so the index is 0 when the mixes are the same and grows as they move apart, and swapping
    the two mixes gives the same index.
    """
    names = list(dict.fromkeys([*reference, *week]))
    expected = shares({name: reference.get(name, 0) for name in names})
    actual = shares({name: week.get(name, 0) for name in names})
    total = 0.0
    for name in names:
        e, a = max(expected[name], FLOOR), max(actual[name], FLOOR)
        total += (a - e) * math.log(a / e)
    return total


def level(index: float) -> Level:
    """The rule of thumb for an index: "little shift" below LITTLE, "significant shift" above SIGNIFICANT, and
    "moderate shift" from LITTLE to SIGNIFICANT, both ends included."""
    if index < LITTLE:
        return "little shift"
    if index > SIGNIFICANT:
        return "significant shift"
    return "moderate shift"


def drift(reference: Mapping[str, int], week: Mapping[str, int], minimum: int = MIN_REQUESTS) -> Drift:
    """How far the week's mix has moved from the reference.

    - `requests` is the week's total.
    - `rows`: one Row per slice of either mix, the reference's slices first, then the week's new ones, with each
      share from shares() (0 for a slice missing on one side), not raised to the floor.
    - `new`: the slices with requests in the week and none in the reference (missing or 0), sorted by name, however
      few: a new kind of request is news even when it is small. `gone`: the slices with cases or requests in the
      reference and none in the week, sorted.
    - When the week has fewer than `minimum` requests, `psi` and `level` are None: its shares move by chance. The
      rows, `new` and `gone` are still reported.
    - A week with no requests at all has no shares: every row's week share is 0, every slice of the reference is
      gone, and `psi` and `level` are None, whatever the minimum. It is reported, not raised as an error.
    - Otherwise `psi` is psi(reference, week) and `level` is level(psi).
    """
    names = list(reference) + [name for name in week if name not in reference]
    expected = shares({name: reference.get(name, 0) for name in names})
    requests = sum(week.values())
    actual = shares({name: week.get(name, 0) for name in names}) if requests > 0 else dict.fromkeys(names, 0.0)
    rows = [Row(slice=name, reference=expected[name], week=actual[name]) for name in names]
    new = sorted(name for name in names if week.get(name, 0) > 0 and reference.get(name, 0) == 0)
    gone = sorted(name for name in names if reference.get(name, 0) > 0 and week.get(name, 0) == 0)
    if requests < minimum or requests == 0:
        return Drift(requests=requests, psi=None, level=None, rows=rows, new=new, gone=gone)
    index = psi(reference, week)
    return Drift(requests=requests, psi=index, level=level(index), rows=rows, new=new, gone=gone)


if __name__ == "__main__":
    mixes = load_mixes()
    for name in ("golden", "last_month"):
        for week_name in ("this_week", "quiet_week"):
            result = drift(mixes[name], mixes[week_name])
            print(f"{week_name} ({result.requests} requests) against {name}:")
            for row in result.rows:
                print(f"  {row.slice:<9} {row.reference:>6.1%} -> {row.week:>6.1%}")
            if result.psi is None:
                print(f"  not measured: fewer than {MIN_REQUESTS} requests")
            else:
                print(f"  population stability index {result.psi:.3f}: {result.level}")
            print(f"  new: {', '.join(result.new) or 'none'}; gone: {', '.join(result.gone) or 'none'}")
