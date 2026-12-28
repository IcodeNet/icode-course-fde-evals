"""Step 7.5: what evals cannot promise: the limits of the evidence, written into the spec and into every report
the customer reads.

Steps 7.1 to 7.4 say what is promised and how it is checked. Every one of those checks has an edge: a slice with too
few golden cases to show its bar, a slice where the judge was never accepted, a kind of request the golden set has
never seen, and a gate that passes a change only because it cannot show it is worse. Left unsaid, each edge becomes
a promise nobody made. This step finds them from the spec, the golden set's coverage and live traffic, writes them
into the spec, and adds them to the customer's report. Every count and name is invented. Run it with `python main.py`.
"""

import json
import math
from collections.abc import Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HERE = Path(__file__).parent
# 1.96 standard deviations either side: step 1.5's 95% interval.
Z95 = 1.96
# The criteria marked by the judge, where planners mark the notes on a slice the judge is not accepted on.
JUDGED = {"C7"}
# What every report says, whatever the numbers: step 3.2's gate passes a change it cannot show to be worse.
GATE_LIMIT = (
    "A change that passes the gate was not shown to be worse than the baseline; that is not the same as shown to be"
    " as good."
)

Kind = Literal["thin", "judge", "unseen"]


class Owners(BaseModel):
    """The two people who answer for something: one at the customer, one at the supplier. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    customer: str
    supplier: str


class SpecCriterion(BaseModel):
    """One success criterion, with the four parts of step 0.1 and an owner on each side. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str
    metric: str
    golden_set: str
    cases: int
    bar: float
    owners: Owners


class Judge(BaseModel):
    """The judge the spec accepts: its pinned snapshot, its rubric version, and the slices where step 2.2 accepted
    its verdicts. On every other slice planners mark the notes. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    rubric: str
    accepted_slices: list[str]


class DataDecision(BaseModel):
    """What happens to one attribute that could leave the service in a trace (step 4.4), and why. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    attribute: str
    decision: Literal["kept", "redacted"]
    reason: str


class Disputes(BaseModel):
    """How a case the two sides disagree on is settled: who decides, within how many working days, and what the
    gate does meanwhile. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    decided_by: str
    within_days: int
    meanwhile: str


class EvalSpec(BaseModel):
    """The eval spec, as spec.json holds it. Given: nothing to write.

    Every field is required and no other field is allowed, so a typing mistake in the file is an error, not a field
    that nobody reads. The fields are plain types, so a spec with an empty owner still loads, and spec_problems
    names every problem at once. `limits` lists what the evals cannot promise; with_limits writes them in.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    version: int
    system: str
    model: str
    statement_of_work: str
    signatories: Owners
    criteria: list[SpecCriterion]
    judge: Judge
    on_failed_check: str
    data: list[DataDecision]
    disputes: Disputes
    limits: list[str] = Field(default_factory=list, exclude_if=lambda limits: not limits)


def load_spec(path: Path = HERE / "spec.json") -> EvalSpec:
    """The eval spec. Given."""
    return EvalSpec.model_validate_json(path.read_text(encoding="utf-8"))


class Limit(BaseModel):
    """One thing the evals cannot promise: its kind, what it is about, and the sentence the customer reads. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    kind: Kind
    subject: str
    text: str


def load_coverage(path: Path = HERE / "slice-cases.json") -> dict[str, dict[str, int]]:
    """Cases per criterion and slice in the golden set. Given."""
    cases: dict[str, dict[str, int]] = json.loads(path.read_text(encoding="utf-8"))["cases"]
    return cases


def load_live(path: Path = HERE / "live.json") -> dict[str, int]:
    """Live requests per slice over the last 28 days. Given."""
    requests: dict[str, int] = json.loads(path.read_text(encoding="utf-8"))["requests"]
    return requests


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


def percent(value: float) -> str:
    """A bar as a percentage with as many decimal places as it needs to be the bar the spec states, and at least
    one: 0.98 is 98.0%, 0.975 is 97.5% and 0.99999 is 99.999%, where one decimal place would print 100.0%. Given."""
    text = format(Decimal(repr(value)) * 100, "f")
    whole, _, digits = text.partition(".")
    return f"{whole}.{digits.rstrip('0') or '0'}%"


def cases_needed(bar: float, z: float = Z95, limit: int = 100_000) -> int | None:
    """Step 1.5's cases_needed: the fewest cases for which a perfect run is "met" against `bar`, or None when no
    number up to `limit` is enough. The search stops at `limit`, 100,000 cases, so a bar that needs more is always
    reported as thin, even where a larger set would meet it. Given: nothing to write."""
    for cases in range(1, limit + 1):
        if wilson(cases, cases, z)[0] >= bar:
            return cases
    return None


def with_limits(spec: EvalSpec, limits: Sequence[Limit]) -> EvalSpec:
    """A copy of the spec with every limit's text written into `limits`, in order. Given."""
    return spec.model_copy(update={"limits": [limit.text for limit in limits]})


def thin_limits(spec: EvalSpec, coverage: Mapping[str, Mapping[str, int]]) -> list[Limit]:
    """The criteria whose cases are too few to show their bar, criterion by criterion in the spec's order.

    - A bar of 1: one limit, subject the criterion's id: "<id>: no number of cases shows a bar of 100.0%; it is
      held by a rule in code and by every case passing".
    - Otherwise, with needed = cases_needed(bar): first, when the criterion's cases (the sum over its slices) are
      fewer than needed, a limit with subject "<id>": "<id>: its <n> cases cannot show the bar of <bar> even with
      none failed; at least <needed> are needed". When cases_needed returns None, no number up to its limit is
      enough: every count is too few, and "at least <needed> are needed" reads "no number up to 100,000 is enough".
      Then, when any slice holds fewer than needed, one limit with
      subject "<id> by slice": "<id>: too few cases to show the bar of <bar> on one slice alone: <slice> has <n>
      cases, <slice> has <n> cases; at least <needed> are needed", the thin slices sorted by name.
    The bar is written by `percent`, such as 98.0% or 99.999%. A criterion with no coverage has 0 cases.
    """
    found = []
    for criterion in spec.criteria:
        slices = coverage.get(criterion.id, {})
        shown = percent(criterion.bar)
        if criterion.bar >= 1:
            found.append(
                Limit(
                    kind="thin",
                    subject=criterion.id,
                    text=(
                        f"{criterion.id}: no number of cases shows a bar of {shown}; it is held by a rule"
                        " in code and by every case passing"
                    ),
                )
            )
            continue
        needed = cases_needed(criterion.bar)
        total = sum(slices.values())
        enough = "no number up to 100,000 is enough" if needed is None else f"at least {needed} are needed"
        if needed is None or total < needed:
            found.append(
                Limit(
                    kind="thin",
                    subject=criterion.id,
                    text=(
                        f"{criterion.id}: its {total} cases cannot show the bar of {shown} even with none"
                        f" failed; {enough}"
                    ),
                )
            )
        thin = [
            f"{name} has {slices[name]} cases" for name in sorted(slices) if needed is None or slices[name] < needed
        ]
        if thin:
            found.append(
                Limit(
                    kind="thin",
                    subject=f"{criterion.id} by slice",
                    text=(
                        f"{criterion.id}: too few cases to show the bar of {shown} on one slice alone:"
                        f" {', '.join(thin)}; {enough}"
                    ),
                )
            )
    return found


def judge_limits(spec: EvalSpec, coverage: Mapping[str, Mapping[str, int]]) -> list[Limit]:
    """The slices where a judged criterion (JUDGED) has at least one case and the judge is not accepted
    (spec.judge), criterion by criterion in the spec's order and slices sorted by name, each with subject
    "<id> on <slice>": "<id> on <slice>: the judge is not accepted here, so planners mark these notes, and the live
    scores of this slice carry no judge's marks"."""
    found = []
    for criterion in spec.criteria:
        if criterion.id not in JUDGED:
            continue
        for name, cases in sorted(coverage.get(criterion.id, {}).items()):
            if cases > 0 and name not in spec.judge.accepted_slices:
                found.append(
                    Limit(
                        kind="judge",
                        subject=f"{criterion.id} on {name}",
                        text=(
                            f"{criterion.id} on {name}: the judge is not accepted here, so planners mark these notes,"
                            " and the live scores of this slice carry no judge's marks"
                        ),
                    )
                )
    return found


def unseen_limits(coverage: Mapping[str, Mapping[str, int]], live: Mapping[str, int]) -> list[Limit]:
    """Every slice of live traffic with no golden case for any criterion, sorted by name, each with the slice as
    its subject: "<slice>: <n> live requests in the last 28 days and no golden case, so nothing in this report
    measures them", with n written with commas for thousands. A slice is covered when any criterion holds at least
    one case on it; one with 0 cases listed is not covered. A slice with no live requests is left out."""
    covered = {name for slices in coverage.values() for name, cases in slices.items() if cases > 0}
    return [
        Limit(
            kind="unseen",
            subject=name,
            text=(
                f"{name}: {live[name]:,} live requests in the last 28 days and no golden case, so nothing in this"
                " report measures them"
            ),
        )
        for name in sorted(live)
        if live[name] > 0 and name not in covered
    ]


def customer_report(report: str, spec: EvalSpec) -> str:
    """The customer's report with its limits: `report`, without its trailing newlines, then

        (empty line)
        ## What this report cannot show
        (empty line)
        - <limit>    (every one of spec.limits, in order)
        - <GATE_LIMIT>

    ending with a newline. Raise ValueError("the spec lists no limits") when spec.limits is empty: every eval has
    some, and a spec that lists none has not been checked for them.
    """
    if not spec.limits:
        raise ValueError("the spec lists no limits")
    lines = [report.rstrip("\n"), "", "## What this report cannot show", ""]
    lines.extend(f"- {text}" for text in [*spec.limits, GATE_LIMIT])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    spec, coverage, live = load_spec(), load_coverage(), load_live()
    limits = thin_limits(spec, coverage) + judge_limits(spec, coverage) + unseen_limits(coverage, live)
    spec = with_limits(spec, limits)
    report = "# Acceptance report: acme-logistics booking reader\n\n(the criteria, failures and sign-off of step 7.2)\n"
    print(customer_report(report, spec), end="")
