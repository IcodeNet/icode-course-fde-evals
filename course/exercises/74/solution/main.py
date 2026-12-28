"""Step 7.3: change control: a new bar, a new set version, a new model or a new judge goes through a recorded
decision with both owners, and every report says which spec version it measured.

The spec of step 7.1 is signed, and then the world moves: a criterion is not met, a set gets more cases, the
provider retires a model snapshot, the judge's regression set catches a change. Each of those changes what the
numbers mean. This step makes each change a request with a reason, approved by the two people who answer for what it
touches, applied as a new version of the spec with its decision in the spec's history, and it makes every report say
which version it measured, and when it is not the version in force. Every name, date and number is invented. Run it
with `python main.py`.
"""

import hashlib
import json
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

HERE = Path(__file__).parent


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


class Decision(BaseModel):
    """One accepted change, as the spec's history records it: the version it made, the change request, what changed
    and why, who approved it and when it took effect. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    version: int
    change: str
    kind: str
    summary: str
    reason: str
    approved_by: list[str]
    on: date


class EvalSpec(BaseModel):
    """The eval spec, as spec.json holds it. Given: nothing to write.

    Every field is required and no other field is allowed, so a typing mistake in the file is an error, not a field
    that nobody reads. The fields are plain types, so a spec with an empty owner still loads, and spec_problems
    names every problem at once. `history` records every decision that made a new version; version 1 has none,
    and an empty history is left out of model_dump, so version 1 keeps the hash it was signed with.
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
    history: list[Decision] = Field(default_factory=list, exclude_if=lambda history: not history)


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


class Approval(BaseModel):
    """One person's written approval of a change, and the day it was given. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    on: date


class ChangeRequest(BaseModel):
    """A request to change the spec. Given: nothing to write.

    - "bar": a new `bar` for `criterion`;
    - "set": a new `golden_set` and its number of `cases` for `criterion`;
    - "model": a new pinned `model` for the system;
    - "judge": a new judge `model` or `rubric`, with the slices where the new judge is accepted, `accepted_slices`.
    `on` is the day the change takes effect.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    kind: Literal["bar", "set", "model", "judge"]
    criterion: str | None = None
    bar: float | None = None
    golden_set: str | None = None
    cases: int | None = None
    model: str | None = None
    rubric: str | None = None
    accepted_slices: list[str] | None = None
    reason: str
    approvals: list[Approval]
    on: date


def load_changes(path: Path = HERE / "changes.json") -> list[ChangeRequest]:
    """The change requests, in the order they were decided. Given."""
    return [ChangeRequest.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))["changes"]]


def same_person(first: str, second: str) -> bool:
    """Whether two names are one person's, compared without spaces at the ends and without case, as step 7.1
    compares owners. Given."""
    return first.strip().casefold() == second.strip().casefold()


def approvers(change: ChangeRequest, spec: EvalSpec) -> Owners:
    """The two people who must approve the change: the criterion's owners for a bar or a set, the spec's signatories
    for the model or the judge, which every criterion depends on. Given: nothing to write. Raise KeyError for a
    criterion the spec does not hold."""
    if change.kind in ("model", "judge"):
        return spec.signatories
    for criterion in spec.criteria:
        if criterion.id == change.criterion:
            return criterion.owners
    raise KeyError(change.criterion)


def change_problems(change: ChangeRequest, spec: EvalSpec, sets: dict[str, GoldenSet]) -> list[str]:
    """Everything that stops the change from being applied, one line per problem, in this order.

    - "<id> gives no reason" for a reason that is empty or only spaces.
    - For a bar or a set: "<id> names no criterion of the spec" when `criterion` is None or not in the spec; stop
      there, since nobody can say who must approve it.
    - "bar": "<id> gives no bar above 0 and at most 1" when `bar` is None or outside that range.
    - "set": "<id> gives no set version and number of cases" when either is None; otherwise "<id>: <set> is not in
      the registry", or "<id>: <set> holds <n> cases for <criterion>, not <cases>" (n is 0 when it holds none).
    - "model": "<id> gives no model" when `model` is None, empty or only spaces.
    - "judge": "<id> gives no judge model or rubric" when both are None; "<id> gives no model" when `model` is given
      but empty or only spaces, and "<id> gives no rubric" when `rubric` is; and "<id> gives no accepted slices for
      the new judge" when `accepted_slices` is None: a new judge is accepted slice by slice again, by step 2.3's
      regression set, and never inherits the old judge's slices.
    - Then, for the customer's approver and then the supplier's (approvers): "<id> is not approved by <name>" when
      no approval is by that person (same_person).
    An empty list means the change can be applied.
    """
    problems = []
    if not change.reason.strip():
        problems.append(f"{change.id} gives no reason")
    if change.kind in ("bar", "set") and change.criterion not in {item.id for item in spec.criteria}:
        problems.append(f"{change.id} names no criterion of the spec")
        return problems
    if change.kind == "bar" and (change.bar is None or not 0 < change.bar <= 1):
        problems.append(f"{change.id} gives no bar above 0 and at most 1")
    if change.kind == "set":
        if change.golden_set is None or change.cases is None:
            problems.append(f"{change.id} gives no set version and number of cases")
        elif change.golden_set not in sets:
            problems.append(f"{change.id}: {change.golden_set} is not in the registry")
        else:
            held = sets[change.golden_set].criteria.get(str(change.criterion), 0)
            if held != change.cases:
                problems.append(
                    f"{change.id}: {change.golden_set} holds {held} cases for {change.criterion}, not {change.cases}"
                )
    if change.kind == "model" and not (change.model or "").strip():
        problems.append(f"{change.id} gives no model")
    if change.kind == "judge":
        if change.model is None and change.rubric is None:
            problems.append(f"{change.id} gives no judge model or rubric")
        if change.model is not None and not change.model.strip():
            problems.append(f"{change.id} gives no model")
        if change.rubric is not None and not change.rubric.strip():
            problems.append(f"{change.id} gives no rubric")
        if change.accepted_slices is None:
            problems.append(f"{change.id} gives no accepted slices for the new judge")
    owners = approvers(change, spec)
    for name in (owners.customer, owners.supplier):
        if not any(same_person(approval.name, name) for approval in change.approvals):
            problems.append(f"{change.id} is not approved by {name}")
    return problems


def apply_change(spec: EvalSpec, change: ChangeRequest, sets: dict[str, GoldenSet]) -> EvalSpec:
    """The next version of the spec, with the change made and its decision added to the history.

    Raise ValueError with every line of change_problems joined by "; " when there are any. Otherwise return a copy
    with `version` one higher, the change made, and a Decision appended to `history`: the new version, the change's
    id and kind, a summary, the change's reason, the approvers' names in the order of the approvals, and the
    change's `on`. Summaries, with bars as percentages with one decimal place:
    - "bar": "<criterion> bar <old> to <new>", such as "C6 bar 90.0% to 85.0%";
    - "set": "<criterion> <old set> (<old cases> cases) to <new set> (<new cases> cases)";
    - "model": "model <old> to <new>";
    - "judge": "judge <old model> with <old rubric> to <new model> with <new rubric>, accepted on <slices>", the
      slices joined by ", ", or "none"; a model or rubric the change does not give stays as it was.
    """
    problems = change_problems(change, spec, sets)
    if problems:
        raise ValueError("; ".join(problems))
    update: dict[str, object] = {"version": spec.version + 1}
    summary = ""
    if change.kind in ("bar", "set"):
        criteria = list(spec.criteria)
        number = next(index for index, item in enumerate(criteria) if item.id == change.criterion)
        old = criteria[number]
        if change.kind == "bar" and change.bar is not None:
            criteria[number] = old.model_copy(update={"bar": change.bar})
            summary = f"{old.id} bar {old.bar:.1%} to {change.bar:.1%}"
        else:
            criteria[number] = old.model_copy(update={"golden_set": change.golden_set, "cases": change.cases})
            summary = f"{old.id} {old.golden_set} ({old.cases} cases) to {change.golden_set} ({change.cases} cases)"
        update["criteria"] = criteria
    elif change.kind == "model":
        update["model"] = change.model
        summary = f"model {spec.model} to {change.model}"
    else:
        judge = Judge(
            model=change.model or spec.judge.model,
            rubric=change.rubric or spec.judge.rubric,
            accepted_slices=list(change.accepted_slices or []),
        )
        update["judge"] = judge
        slices = ", ".join(judge.accepted_slices) or "none"
        summary = (
            f"judge {spec.judge.model} with {spec.judge.rubric} to {judge.model} with {judge.rubric},"
            f" accepted on {slices}"
        )
    decision = Decision(
        version=spec.version + 1,
        change=change.id,
        kind=change.kind,
        summary=summary,
        reason=change.reason,
        approved_by=[approval.name for approval in change.approvals],
        on=change.on,
    )
    update["history"] = [*spec.history, decision]
    return spec.model_copy(update=update)


def spec_hash(spec: EvalSpec) -> str:
    """Step 7.1's spec_hash: the SHA-256 of the spec's canonical JSON. Given: nothing to write."""
    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def spec_notice(measured: int, current: EvalSpec) -> str:
    """The line at the top of a report that says which version of the spec it measured.

    - The version in force: "Measured against eval spec <id> version <n>, the version in force."
    - An older one: "Measured against eval spec <id> version <n>, not the version in force: version <current> has
      been in force since <day>, after <changes>. This report does not measure its bars and sets." The day is the
      latest decision's `on`, written as 2027-03-10, and the changes are the ids of every decision that made a
      version after <n>, in order, joined by ", ".
    - Raise ValueError("eval spec <id> has no version <n>") for a version below 1 or above the current one.
    """
    if not 1 <= measured <= current.version:
        raise ValueError(f"eval spec {current.id} has no version {measured}")
    if measured == current.version:
        return f"Measured against eval spec {current.id} version {measured}, the version in force."
    since = current.history[-1].on.isoformat()
    later = ", ".join(decision.change for decision in current.history if decision.version > measured)
    return (
        f"Measured against eval spec {current.id} version {measured}, not the version in force: version"
        f" {current.version} has been in force since {since}, after {later}. This report does not measure its bars"
        " and sets."
    )


if __name__ == "__main__":
    spec, sets = load_spec(), load_sets()
    for change in load_changes():
        problems = change_problems(change, spec, sets)
        if problems:
            print(f"{change.id} refused: {'; '.join(problems)}")
            continue
        spec = apply_change(spec, change, sets)
        decision = spec.history[-1]
        print(f"{change.id} accepted as version {spec.version} on {decision.on}: {decision.summary}")
    print(spec_notice(2, spec))
