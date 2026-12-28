"""Step 7.2: the acceptance run and its report: one run on the agreed commit and set version, and a report the
customer can read and sign.

Step 7.1 writes down what is promised. Acceptance is the day the promise is checked: both signatories agree a commit
and a golden set version in writing, the gate runs once on exactly those, and the customer reads a report that says,
for each criterion, what passed, the interval around it, the bar, and whether the bar is met, not met or not shown,
with every failure listed by slice. Every case, result and name is invented. Run it with `python main.py`.
"""

import json
import math
from collections.abc import Sequence
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# 1.96 standard deviations either side: step 1.5's 95% interval.
Z95 = 1.96

Status = Literal["met", "not met", "not shown"]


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
    names every problem at once.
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


class GoldenSet(BaseModel):
    """One golden set version in the registry: step 1.4's hash, and how many of its cases serve each criterion."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    hash: str
    criteria: dict[str, int]


def load_spec(path: Path = HERE / "spec.json") -> EvalSpec:
    """The eval spec. Given."""
    return EvalSpec.model_validate_json(path.read_text(encoding="utf-8"))


def load_sets(path: Path = HERE / "sets.json") -> dict[str, GoldenSet]:
    """The registry of golden set versions, by name and version. Given."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {name: GoldenSet.model_validate(value) for name, value in raw["sets"].items()}


class Result(BaseModel):
    """One case's result for one criterion in the acceptance run, with its slice and who labelled the case. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case: str
    criterion: str
    slice: str
    passed: bool
    labelled_by: Literal["planner", "engineer"]


class Run(BaseModel):
    """The acceptance run: the spec version it measured, the commit, each golden set version with the hash it ran
    on, and every result. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    spec: str
    spec_version: int
    commit: str
    sets: dict[str, str]
    results: list[Result]


class Agreement(BaseModel):
    """What both signatories agreed in writing before the run: the commit and the golden set versions. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    commit: str
    sets: list[str]
    agreed_on: str


class CriterionResult(BaseModel):
    """One criterion in the report. Given: nothing to write. `low` and `high` are Wilson's interval."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    passed: int
    cases: int
    low: float
    high: float
    bar: float
    status: Status
    sentence: str


def load_run(path: Path = HERE / "run.json") -> Run:
    """The acceptance run. Given."""
    return Run.model_validate_json(path.read_text(encoding="utf-8"))


def load_agreement(path: Path = HERE / "agreement.json") -> Agreement:
    """The written agreement on what the run is on. Given."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Agreement.model_validate({key: value for key, value in raw.items() if not key.startswith("_")})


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


def end_text(value: float, bar: float) -> str:
    """One end of Wilson's interval as a percentage with one decimal place, such as 96.2%. An end below the bar that
    would be shown at or above it is written "just under <bar>", the bar by `percent`: 94 of 98 has a low end of
    0.89971, and "reaches down to 90.0%" against a bar of 90.0% would contradict itself. Given."""
    text = f"{value:.1%}"
    if value < bar and Decimal(text[:-1]) >= Decimal(repr(bar)) * 100:
        return f"just under {percent(bar)}"
    return text


def run_problems(run: Run, spec: EvalSpec, agreement: Agreement, sets: dict[str, GoldenSet]) -> list[str]:
    """Everything that stops the run from being the acceptance run, one line per problem, in this order.

    - "the run measured <run.spec> version <run.spec_version>, and the spec is <spec.id> version <spec.version>"
      when either differs;
    - "the run is on commit <run.commit>, and the agreed commit is <agreement.commit>";
    - for each agreed set, in the agreement's order: "the run did not use <set>" when the run has no such set, or
      "the run's <set> has hash <hash>, and the registry's is <registry hash>" when the hashes differ;
    - for each set in the run that was not agreed, in the run's order: "the run used <set>, which was not agreed";
    - for each criterion of the spec, in order, whose golden_set the agreement does not name: "<id> is measured on
      <golden_set>, which the agreement does not name": a run on the set both sides agreed is still the wrong run
      when the spec measures the criterion on another;
    - for each result, in order, whose case already has a result for the same criterion: "<case> has two results
      for <criterion>"; and for a result whose criterion is not in the spec: "<case> has a result for <criterion>,
      which the spec does not hold";
    - for each criterion of the spec, in order, whose number of results is not its `cases`: "<id> has <n> results,
      and the spec says <cases> cases".
    An empty list means the run is the one both sides agreed.
    """
    raise NotImplementedError("Not implemented: run_problems")


def criterion_result(criterion: SpecCriterion, results: Sequence[Result]) -> CriterionResult:
    """The criterion's result, from the results for its id, with a sentence that says what the run shows.

    Count the passes and the cases, put Wilson's interval around them, and decide, with rates written with one
    decimal place, such as 98.9%, each end of the interval written by `end_text` with the criterion's bar, and the
    bar written by `percent`, such as 98.0% or 99.999%:
    - A bar of 1 ("never"): "met" when every case passed, with the sentence "met: all <cases> cases passed; a bar
      of 100.0% is held by every case passing, not by an interval"; otherwise "not met", with "not met: <failed> of
      <cases> cases failed, and a bar of 100.0% allows none".
    - Otherwise, when the whole interval is at or above the bar: "met", with "met: <passed> of <cases> passed
      (<rate>), and the whole 95% interval, <low> to <high>, is at or above the bar of <bar>".
    - When the whole interval is below the bar: "not met", with "not met: <passed> of <cases> passed (<rate>), and
      the whole 95% interval, <low> to <high>, is below the bar of <bar>".
    - Otherwise "not shown". When the rate is at or above the bar: "not shown: <passed> of <cases> passed (<rate>),
      at or above the bar of <bar>, but the 95% interval reaches down to <low>, so this run cannot show that the
      bar is met". When it is below: "not shown: <passed> of <cases> passed (<rate>), below the bar of <bar>, but
      the 95% interval reaches up to <high>, so this run cannot show that the bar is missed".
    Raise ValueError("<id> has no results") when there are none.
    """
    raise NotImplementedError("Not implemented: criterion_result")


def failures_by_slice(results: Sequence[Result]) -> dict[str, list[str]]:
    """Every failed result, as "<case> (<criterion>)", by slice: slices sorted by name, failures in the run's order.
    A slice with no failure is left out."""
    raise NotImplementedError("Not implemented: failures_by_slice")


def acceptance_report(run: Run, spec: EvalSpec, agreement: Agreement, sets: dict[str, GoldenSet]) -> str:
    """The report the customer reads and signs, as Markdown, line by line:

        # Acceptance report: <spec.system>
        (empty line)
        Measured against eval spec <spec.id> version <spec.version>, on commit <commit>, with <set> (<hash>).
        Of <n> results, <p> are on cases labelled by the customer's planners and <e> on cases labelled by engineers.
        (empty line)
        | Criterion | Passed | 95% interval | Bar | Result |
        |---|---|---|---|---|
        | <id> <text> | <passed> of <cases> | <low> to <high> | <bar> | <status> |    (one row per criterion)
        (empty line)
        - <id> <sentence>    (one line per criterion)
        (empty line)
        ## Failures by slice
        (empty line)
        - <slice>: <failure>, <failure>    (failures_by_slice; "None." when there is no failure)
        (empty line)
        ## Sign-off
        (empty line)
        Overall: every criterion is met.  or  Overall: not accepted: <id> <status>, <id> <status>.
        - <customer owner> (<ids>): signed ________ date ________    (each customer owner once, in order of first
          appearance, with the criteria they own: acceptance is the customer's to give)

    Sets are listed as "<set> (<hash>)" joined by ", ", in the run's order. Rates have one decimal place, the ends
    of each interval are written by `end_text` with the criterion's bar, and bars are written by `percent`. Raise
    ValueError with every line of run_problems joined by "; " when there are any: a report on another commit or set
    version is not the acceptance report. The report ends with a newline.
    """
    raise NotImplementedError("Not implemented: acceptance_report")


if __name__ == "__main__":
    print(acceptance_report(load_run(), load_spec(), load_agreement(), load_sets()), end="")
