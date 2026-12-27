"""Step 1.2: a golden set with a schema, so a broken case is refused when it is loaded, and slices that every criterion
needs are checked for cases.

The cases live in golden.jsonl, one JSON object per line (JSON Lines). Each case says what a planner expects, which
criteria it serves, which slices it belongs to (its tags) and who labelled it. Run it with `python main.py`.
"""

import json
from datetime import datetime
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, ValidationError, model_validator

HERE = Path(__file__).parent
# A tag names one slice: the channel a request came by, the service it asks for, or the region it is for.
Tag = Annotated[str, StringConstraints(pattern=r"^(channel|service|region):[a-z0-9-]+$")]

# The slices each criterion must have at least one case in, agreed with the Head of Operations.
REQUIRED: dict[str, list[str]] = {
    "C2": ["channel:email", "channel:portal", "channel:whatsapp"],
    "C3": ["service:legal-documents"],
    "C4": ["channel:email", "channel:portal", "service:timed"],
    "C6": ["channel:email"],
    "C7": ["service:hazardous"],
}


def booking_problems(outcome: str, postcode: str | None, start: datetime | None, end: datetime | None) -> list[str]:
    """What is wrong with an expected booking, one line per problem, in this order. An empty list means it is sound.

    For "booked":
    - no postcode, or only spaces: "a booking needs a postcode"
    - a start or an end missing: "a booking needs a window start and end"
    - both present and the end not after the start: "the window does not end after it starts"
    For "hand-over":
    - a postcode, a start or an end set: "a hand-over has no postcode or window"
    """
    problems = []
    if outcome == "booked":
        if not (postcode or "").strip():
            problems.append("a booking needs a postcode")
        if start is None or end is None:
            problems.append("a booking needs a window start and end")
        elif end <= start:
            problems.append("the window does not end after it starts")
    elif postcode is not None or start is not None or end is not None:
        problems.append("a hand-over has no postcode or window")
    return problems


class Expected(BaseModel):
    """What a planner expects for one request. Given: its check calls your booking_problems."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal["booked", "hand-over"]
    postcode: str | None
    window_start: datetime | None
    window_end: datetime | None

    @model_validator(mode="after")
    def sound(self) -> "Expected":
        problems = booking_problems(self.outcome, self.postcode, self.window_start, self.window_end)
        if problems:
            raise ValueError("; ".join(problems))
        return self


class Case(BaseModel):
    """One golden case. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: Annotated[str, StringConstraints(pattern=r"^BR-\d{3}$")]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    expected: Expected
    tags: Annotated[list[Tag], Field(min_length=1)]
    criteria: Annotated[list[str], Field(min_length=1)]
    labelled_by: Literal["planner", "engineer"]


def load_cases(text: str) -> tuple[list[Case], list[str]]:
    """The valid cases in `text` (JSON Lines), and one error line for each problem, numbering lines from 1.

    - A blank line (empty or only spaces) is skipped, and still counts in the numbering.
    - A line that is not JSON: "line <n>: not JSON".
    - A line that is JSON but not a valid Case: one error per Pydantic error, "line <n>: <location>: <message>",
      where location is the error's "loc" joined with dots (such as "tags.0" or "expected") and message is its "msg".
    - A valid case whose id an earlier valid case already has: "line <n>: duplicate id <id>", and the case is left out.
    A bad line never stops the rest of the file from loading.
    """
    cases: list[Case] = []
    errors: list[str] = []
    seen: set[str] = set()
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            errors.append(f"line {number}: not JSON")
            continue
        try:
            case = Case.model_validate(data)
        except ValidationError as error:
            for problem in error.errors():
                location = ".".join(str(part) for part in problem["loc"])
                errors.append(f"line {number}: {location}: {problem['msg']}")
            continue
        if case.id in seen:
            errors.append(f"line {number}: duplicate id {case.id}")
            continue
        seen.add(case.id)
        cases.append(case)
    return cases, errors


def coverage_gaps(cases: list[Case], required: dict[str, list[str]] = REQUIRED) -> list[str]:
    """Each required slice with no case, in the order of `required` and of its tags.

    A case covers a slice for a criterion only when it lists that criterion and carries that tag.
    - A criterion that no case lists at all: "<criterion>: no case serves it" (and nothing else for it).
    - Otherwise, for each required tag with no case: "<criterion>: no case for <tag>".
    """
    gaps = []
    for criterion, tags in required.items():
        serving = [case for case in cases if criterion in case.criteria]
        if not serving:
            gaps.append(f"{criterion}: no case serves it")
            continue
        for tag in tags:
            if not any(tag in case.tags for case in serving):
                gaps.append(f"{criterion}: no case for {tag}")
    return gaps


if __name__ == "__main__":
    cases, errors = load_cases((HERE / "golden.jsonl").read_text(encoding="utf-8"))
    print(f"{len(cases)} cases loaded.")
    for line in errors:
        print(f"refused  {line}")
    for line in coverage_gaps(cases):
        print(f"missing  {line}")
