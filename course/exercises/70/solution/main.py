"""Step 7.1: the eval spec: what "it works" means, written down once, checked by code and named by the contract.

Modules 1 to 6 measure the booking reader and watch it, and every number they produce rests on choices: which
criteria, which golden set version, which bar, who accepts the result, which slices the judge may mark, which personal
data leaves the service, and who settles a case the two sides disagree on. This step writes those choices into one
versioned file, spec.json, checks it against a JSON Schema made from its Pydantic model and against the registry of
golden set versions, and checks that the statement of work names the spec by its version and its SHA-256 hash. Every
name, number and set is invented. Run it with `python main.py`.
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, ValidationError

HERE = Path(__file__).parent
# A golden set and its version, as step 1.4 writes them: a name, "@v" and a whole number from 1, such as
# bookings-golden@v3.
SET_VERSION = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*@v[1-9][0-9]*")
# How the statement of work names the spec: "eval spec <id> version <n>, SHA-256 <64 hex digits>", with no hex
# digit after the 64th, so a longer string of digits is not taken for a hash.
REFERENCE = re.compile(r"eval spec (\S+) version (\d+), SHA-256 ([0-9a-f]{64})(?![0-9A-Fa-f])")
# The same reference with any token after "SHA-256 ", to say why a REFERENCE did not match: a hash of the wrong
# length or case, or one that is not hex at all.
MALFORMED = re.compile(r"eval spec (\S+) version (\d+), SHA-256 \S+")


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


def schema_text() -> str:
    """The JSON Schema of EvalSpec, as eval-spec.schema.json holds it. Given.

    Pydantic writes the schema from the model, and a test compares them, so the file describes the model the code
    uses. schema_problems validates in strict mode, which also refuses 1.0 for a whole number, though JSON Schema
    accepts it. The customer's team can check a spec with any JSON Schema tool, without Python.
    """
    return json.dumps(EvalSpec.model_json_schema(), indent=2, ensure_ascii=False) + "\n"


def schema_problems(text: str) -> list[str]:
    """Every way `text` breaks the schema, one line per error, in Pydantic's order, as "<location>: <message>".

    Validate with EvalSpec.model_validate_json(text, strict=True), so that "1" or true is not taken for a number,
    as the schema says it is not. The location is the error's "loc" joined with ".", such as
    "criteria.0.owners", or "(the file)" when it is empty, as it is for text that is not JSON; the message is the
    error's "msg". An empty list means the file matches the schema.
    """
    try:
        EvalSpec.model_validate_json(text, strict=True)
    except ValidationError as error:
        return [
            f"{'.'.join(str(part) for part in item['loc']) or '(the file)'}: {item['msg']}" for item in error.errors()
        ]
    return []


def spec_problems(spec: EvalSpec, sets: dict[str, GoldenSet]) -> list[str]:
    """Everything that stops the spec from being agreed, one line per problem, in this order.

    For each criterion, in order:
    - "<id>: <golden_set> is not a set name and version, such as bookings-golden@v3" when SET_VERSION does not match
      the whole of it; otherwise "<id>: <golden_set> is not in the registry" when the registry has no such version;
      otherwise "<id>: the spec says <cases> cases, and <golden_set> holds <n>" when the registry's count for this
      criterion, 0 when it has none, is not `cases`;
    - "<id>: the bar must be above 0 and at most 1";
    - "<id> has no owner at the customer" and "<id> has no owner at the supplier", for an owner that is empty or
      only spaces;
    - "<id>: one person owns both sides" when the two owners, stripped and compared without case, are the same;
    - "<id> is used by two criteria" for an id used by an earlier criterion.
    Then for the spec:
    - "the spec has no signatory at the customer" and "the spec has no signatory at the supplier";
    - for each data decision, in order: "<attribute> is <decision> with no reason";
    - "disputes: nobody is named to decide" and "disputes: a decision needs at least 1 working day".
    An empty list means the spec is ready to sign.
    """
    problems = []
    seen = set()
    for criterion in spec.criteria:
        name, golden = criterion.id, criterion.golden_set
        if not SET_VERSION.fullmatch(golden):
            problems.append(f"{name}: {golden} is not a set name and version, such as bookings-golden@v3")
        elif golden not in sets:
            problems.append(f"{name}: {golden} is not in the registry")
        elif sets[golden].criteria.get(name, 0) != criterion.cases:
            held = sets[golden].criteria.get(name, 0)
            problems.append(f"{name}: the spec says {criterion.cases} cases, and {golden} holds {held}")
        if not 0 < criterion.bar <= 1:
            problems.append(f"{name}: the bar must be above 0 and at most 1")
        customer, supplier = criterion.owners.customer.strip(), criterion.owners.supplier.strip()
        if not customer:
            problems.append(f"{name} has no owner at the customer")
        if not supplier:
            problems.append(f"{name} has no owner at the supplier")
        if customer and customer.casefold() == supplier.casefold():
            problems.append(f"{name}: one person owns both sides")
        if name in seen:
            problems.append(f"{name} is used by two criteria")
        seen.add(name)
    if not spec.signatories.customer.strip():
        problems.append("the spec has no signatory at the customer")
    if not spec.signatories.supplier.strip():
        problems.append("the spec has no signatory at the supplier")
    for item in spec.data:
        if not item.reason.strip():
            problems.append(f"{item.attribute} is {item.decision} with no reason")
    if not spec.disputes.decided_by.strip():
        problems.append("disputes: nobody is named to decide")
    if spec.disputes.within_days < 1:
        problems.append("disputes: a decision needs at least 1 working day")
    return problems


def spec_hash(spec: EvalSpec) -> str:
    """The SHA-256 of the spec's content, as 64 lower-case hex digits, the same however the file is laid out.

    Write spec.model_dump(mode="json") as canonical JSON, as step 1.4 does for a golden set:
    json.dumps(..., sort_keys=True, separators=(",", ":"), ensure_ascii=False), encode it as UTF-8 and hash it. Any
    change to any field changes the hash; the spacing and key order of the file do not.
    """
    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sow_problems(sow: str, spec: EvalSpec) -> list[str]:
    """Whether the statement of work names this spec as it is, one line per problem.

    Find every REFERENCE in `sow` whose id is spec.id; references to other specs are not this one's business.
    - None, when a MALFORMED reference names the id: ["the statement of work names eval spec <id> with a SHA-256
      that is not 64 lower-case hex digits"]: a digit too many or too few, an upper-case digit, or a token that
      is not hex at all.
    - None at all: ["the statement of work does not name eval spec <id>"].
    - For each, in order: "the statement of work names version <n> of <id>, and the spec is version <version>"
      when the version differs; otherwise "the statement of work's SHA-256 for version <n> does not match the spec"
      when the hash is not spec_hash(spec): the spec was edited without a new version.
    An empty list means the contract and the file agree.
    """
    found = [match for match in REFERENCE.finditer(sow) if match.group(1) == spec.id]
    if not found:
        if any(match.group(1) == spec.id for match in MALFORMED.finditer(sow)):
            return [
                f"the statement of work names eval spec {spec.id} with a SHA-256 that is not 64 lower-case hex digits"
            ]
        return [f"the statement of work does not name eval spec {spec.id}"]
    problems = []
    for match in found:
        version, digest = int(match.group(2)), match.group(3)
        if version != spec.version:
            problems.append(
                f"the statement of work names version {version} of {spec.id}, and the spec is version {spec.version}"
            )
        elif digest != spec_hash(spec):
            problems.append(f"the statement of work's SHA-256 for version {version} does not match the spec")
    return problems


if __name__ == "__main__":
    text = (HERE / "spec.json").read_text(encoding="utf-8")
    print(f"schema: {schema_problems(text) or 'matches'}")
    spec = load_spec()
    print(f"{spec.id} version {spec.version}: {spec_problems(spec, load_sets()) or 'ready to sign'}")
    for criterion in spec.criteria:
        print(f"  {criterion.id} {criterion.golden_set}, {criterion.cases} cases, bar {criterion.bar:.0%}")
    print(f"the statement of work names it as: eval spec {spec.id} version {spec.version}, SHA-256 {spec_hash(spec)}")
    sow = (HERE / "sow.md").read_text(encoding="utf-8")
    print(f"statement of work: {sow_problems(sow, spec) or 'names this spec as it is'}")
