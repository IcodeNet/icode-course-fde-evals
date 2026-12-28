"""Step 5.2: a judge on a sample of the day's traffic, within a daily budget, with every slice judged enough to say
something, and the sample's pass rates weighted back to the whole day.

The judge marks what code cannot, such as whether a hand-over note gives the planner a reason, but each call costs
money, so only a sample is judged. A sample taken in proportion to traffic leaves a small slice, such as WhatsApp,
with a handful of verdicts. This step gives every slice a minimum first and shares the rest in proportion, picks the
requests by trace id so any process makes the same choice, and weights each slice's rate by its share of the day.
Nothing calls a model: the judge is played by a fake function, and the day's traffic is generated with a fixed seed.
Run it with `python main.py`.
"""

import hashlib
import math
import random
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict

# The judge's daily budget in US dollars, set by the customer's budget owner (step 2.4), and the most one judge call
# can cost, step 2.4's estimate for a booking request and its note rounded up. Both invented.
DAILY_BUDGET = Decimal("0.20")
COST_PER_CALL = Decimal("0.001")
# The fewest verdicts a slice gets before the rest of the budget is shared, agreed with the planners: with 30
# verdicts, step 1.5's interval on 27 passes is 74% to 97%, wide, but enough to see a slice in trouble.
MIN_PER_SLICE = 30
# The choice reads the lowest 64 bits of the trace id, as step 4.5's sampler does.
LOW_BITS = (1 << 64) - 1
# 1.96 standard deviations either side: step 1.5's 95% interval.
Z95 = 1.96
# The day's requests in each slice, and how often the fake judge passes each slice's notes. Invented.
DAY = {"email": 1240, "portal": 700, "whatsapp": 60}
PASS_RATES = {"email": 0.95, "portal": 0.93, "whatsapp": 0.6}

Verdict = Literal["pass", "fail", "no verdict"]


class LiveRequest(BaseModel):
    """One request of the day, as the sampler sees it: its trace id and its slice. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: str
    channel: str


class Estimate(BaseModel):
    """The day's pass rate from a judged sample. Given: nothing to write.

    `rate` is the weighted rate over the judged slices, or None when nothing was judged. `by_slice` is each judged
    slice's rate (passes out of passes and fails). `unjudged` lists the slices with traffic but no pass or fail, whose
    rate is unknown and left out of `rate`. `no_verdict` counts the judge calls that gave no verdict.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    rate: float | None
    by_slice: dict[str, float]
    unjudged: list[str]
    no_verdict: int


def calls_in_budget(budget: Decimal = DAILY_BUDGET, cost: Decimal = COST_PER_CALL) -> int:
    """How many judge calls the budget pays for, rounded down. Decimal, because in floating point 0.30 // 0.001 is
    299, not 300. Given: nothing to write."""
    return int(budget // cost)


def day(counts: dict[str, int] = DAY, seed: int = 52) -> list[LiveRequest]:
    """The day's traffic, with random trace ids from a fixed seed, so every run is the same day. Given."""
    rng = random.Random(seed)
    requests = [
        LiveRequest(trace_id=f"{rng.getrandbits(128):032x}", channel=channel)
        for channel, count in counts.items()
        for _ in range(count)
    ]
    rng.shuffle(requests)
    return requests


def fake_judge(request: LiveRequest) -> Verdict:
    """The judge, played: the same verdict for the same trace every time, passing about PASS_RATES of each slice.
    It reads a hash of the trace id, not its low bits, so the verdict has nothing to do with being chosen. Given."""
    digest = int.from_bytes(hashlib.sha256(request.trace_id.encode()).digest()[:8], "big")
    return "pass" if digest / 2**64 < PASS_RATES[request.channel] else "fail"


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


def allocate(counts: dict[str, int], calls: int, minimum: int = MIN_PER_SLICE) -> dict[str, int]:
    """How many requests of each slice to judge, for `calls` judge calls. The keys are those of `counts`, in order.

    - Raise ValueError("calls cannot be negative") when `calls` is below 0.
    - First every slice gets min(its count, minimum): a slice smaller than the minimum is judged whole.
    - Raise ValueError("<calls> calls cannot judge <minimum> requests in every slice") when those first shares need
      more than `calls`. Raising the budget or lowering the minimum is the budget owner's choice, not the code's.
    - The calls left are shared in proportion to each slice's requests not yet chosen, its "room" (count minus its
      first share). Use exact fractions: each slice gets the whole part of its share, and the calls still left go one
      each to the slices with the largest fractional parts, ties to the slice whose name sorts first.
    - When the calls left cover all the room, every request is judged: return the counts.
    The shares add up to exactly `calls` (or to the whole day), and no slice gets more than its count.
    """
    if calls < 0:
        raise ValueError("calls cannot be negative")
    first = {name: min(count, minimum) for name, count in counts.items()}
    if sum(first.values()) > calls:
        raise ValueError(f"{calls} calls cannot judge {minimum} requests in every slice")
    left = calls - sum(first.values())
    room = {name: counts[name] - first[name] for name in counts}
    if left >= sum(room.values()):
        return dict(counts)
    exact = {name: Fraction(left * room[name], sum(room.values())) for name in counts}
    shares = {name: math.floor(share) for name, share in exact.items()}
    by_remainder = sorted(counts, key=lambda name: (-(exact[name] - shares[name]), name))
    for name in by_remainder[: left - sum(shares.values())]:
        shares[name] += 1
    return {name: first[name] + shares[name] for name in counts}


def choose(requests: list[LiveRequest], allocation: dict[str, int]) -> list[LiveRequest]:
    """The requests to judge: in each slice, the allocation[slice] requests whose trace ids have the smallest lowest
    64 bits (int(trace_id, 16) & LOW_BITS). Return them in the order they appear in `requests`.

    The choice depends only on the trace ids, so it is the same on every run and in every process, and a request
    that step 4.5's sampler keeps by rate is among the first chosen. A slice missing from `allocation` gets none.
    Two requests can share a trace id (a retry, or two requests in one trace), so choose requests by their position
    in `requests`, not by trace id: a slice never gets more than allocation[slice], and of two requests with the same
    bits the one that comes first is chosen first.
    """
    chosen: set[int] = set()
    for name, wanted in allocation.items():
        in_slice = sorted(
            (index for index, request in enumerate(requests) if request.channel == name),
            key=lambda index: (int(requests[index].trace_id, 16) & LOW_BITS, index),
        )
        chosen.update(in_slice[:wanted])
    return [request for index, request in enumerate(requests) if index in chosen]


def estimate(verdicts: list[tuple[str, Verdict]], counts: dict[str, int]) -> Estimate:
    """The day's pass rate from the judged sample, each slice weighted by its share of the day's traffic.

    - `verdicts` holds (slice, verdict) for each judged request; `counts` the day's requests in each slice.
    - A slice's rate is its passes out of its passes and fails. "no verdict" is neither: it is left out of the rate
      and counted in `no_verdict` (step 2.1).
    - The weighted rate is the sum of count * rate over the judged slices, divided by the sum of their counts. A slice
      with traffic but no pass or fail is listed in `unjudged`, sorted by name, and left out of the weights: its
      rate is unknown, not zero. With no judged slice at all, the rate is None.
    """
    passed: Counter[str] = Counter()
    judged: Counter[str] = Counter()
    for name, verdict in verdicts:
        if verdict == "no verdict":
            continue
        judged[name] += 1
        passed[name] += verdict == "pass"
    by_slice = {name: passed[name] / judged[name] for name in counts if judged[name]}
    weight = sum(counts[name] for name in by_slice)
    rate = sum(counts[name] * by_slice[name] for name in by_slice) / weight if weight else None
    unjudged = sorted(name for name, count in counts.items() if count and name not in by_slice)
    no_verdict = sum(verdict == "no verdict" for _, verdict in verdicts)
    return Estimate(rate=rate, by_slice=by_slice, unjudged=unjudged, no_verdict=no_verdict)


if __name__ == "__main__":
    requests = day()
    tally = Counter(request.channel for request in requests)
    counts = {name: tally[name] for name in DAY}
    calls = calls_in_budget()
    allocation = allocate(counts, calls)
    sample = choose(requests, allocation)
    verdicts = [(request.channel, fake_judge(request)) for request in sample]
    result = estimate(verdicts, counts)
    print(f"{len(requests)} requests today; the budget of ${DAILY_BUDGET} pays for {calls} judge calls.")
    for name, count in counts.items():
        share = round(calls * count / len(requests))
        rate = result.by_slice[name]
        passes = sum(1 for slice_, verdict in verdicts if slice_ == name and verdict == "pass")
        # Out of the passes and fails only: a "no verdict" is neither, as in estimate.
        judged = sum(1 for slice_, verdict in verdicts if slice_ == name and verdict != "no verdict")
        low, high = wilson(passes, judged)
        print(
            f"  {name:<9} {count:>5} requests: {allocation[name]:>3} judged (in proportion: {share:>3}),"
            f" pass rate {rate:.0%} (95% interval {low:.0%} to {high:.0%})"
        )
    pooled = sum(verdict == "pass" for _, verdict in verdicts) / len(verdicts)
    print(f"Weighted to the day: {result.rate:.1%}. Pooled over the sample, unweighted: {pooled:.1%}.")
