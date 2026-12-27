"""Step 1.1: turn acme-logistics' success criteria into metrics, and score the booking reader's recorded outputs.

Each criterion names a metric: what is checked on one case. This step writes the metrics for the booking reader (the
postcode, the delivery window, and the outcome: booked or handed to a planner) and scores each criterion on the cases
that serve it. The outputs are recorded, so nothing calls a model. Run it with `python main.py`.
"""

import re
from datetime import datetime
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
Outcome = Literal["booked", "hand-over"]
Metric = Literal["postcode", "window", "outcome"]

# Each ready criterion and its metric. C2: postcodes are read correctly. C3: a legal-document delivery always goes to
# a planner. C4: delivery windows are right. C6: a request with a partial postcode goes to a planner.
CRITERIA: dict[str, Metric] = {"C2": "postcode", "C3": "outcome", "C4": "window", "C6": "outcome"}
# A full UK-shaped postcode with the space taken out: an outward code (one or two letters, a digit, and an optional
# letter or digit), then an inward code (a digit and two letters).
POSTCODE = re.compile(r"[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}")


class Booking(BaseModel):
    """What a planner expects, or what the booking reader answered. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Outcome
    postcode: str | None
    window_start: datetime | None
    window_end: datetime | None


class Case(BaseModel):
    """One golden case: the request, the booking a planner expects, and the criteria it serves. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str
    expected: Booking
    criteria: list[str]


class Output(Booking):
    """The booking reader's recorded answer to one case. Given: nothing to write."""

    case_id: str


class Score(BaseModel):
    """A criterion's result: cases passed, cases measured, and how many of those had no recorded output. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    passed: int
    measured: int
    missing: int


def load_cases(path: Path = HERE / "golden.jsonl") -> list[Case]:
    """The golden set, one JSON object per line. Given: nothing to write."""
    return [Case.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_outputs(path: Path = HERE / "outputs.jsonl") -> list[Output]:
    """The booking reader's recorded outputs, one per line. Given: nothing to write."""
    return [Output.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def normalise_postcode(text: str | None) -> str | None:
    """A postcode written one way, "CV9 4ZX", or None when `text` is not a full UK-shaped postcode.

    Upper-case it and take out every space, then check it against POSTCODE with fullmatch. A match is returned with
    one space before its last three characters (the inward code). "cv94zx", " CV9  4zx " and "CV9 4ZX" all give
    "CV9 4ZX"; "CV34", "" and None give None.
    """
    if text is None:
        return None
    joined = re.sub(r"\s+", "", text).upper()
    if not POSTCODE.fullmatch(joined):
        return None
    return f"{joined[:-3]} {joined[-3:]}"


def metric_results(expected: Booking, output: Booking | None) -> dict[Metric, bool]:
    """Pass or fail for each metric that applies to this case. `output` is None when nothing was recorded.

    - "outcome" always applies: it passes when the output's outcome equals the expected one.
    - "postcode" and "window" apply only when a booking is expected; when a hand-over is expected they are left out,
      because there is no postcode or window to read.
    - "postcode" passes when the output is a booking and both postcodes normalise to the same full postcode.
    - "window" passes when the output is a booking and its start and end are the same moments as the expected ones.
      Compare the datetimes, not their text: "09:00:00Z" and "09:00:00+00:00" are the same moment.
    - With no output, every metric that applies fails.
    """
    results: dict[Metric, bool] = {"outcome": output is not None and output.outcome == expected.outcome}
    if expected.outcome == "booked":
        booked = output is not None and output.outcome == "booked"
        wanted = normalise_postcode(expected.postcode)
        results["postcode"] = (
            booked and output is not None and wanted is not None and normalise_postcode(output.postcode) == wanted
        )
        results["window"] = (
            booked
            and output is not None
            and output.window_start is not None
            and output.window_end is not None
            and output.window_start == expected.window_start
            and output.window_end == expected.window_end
        )
    return results


def criterion_scores(
    cases: list[Case], outputs: list[Output], criteria: dict[str, Metric] = CRITERIA
) -> dict[str, Score]:
    """Each criterion's Score, measured on the cases that list it and to which its metric applies.

    A case with no recorded output is measured and fails, and counts in `missing`: an output that is not there is
    never a pass, and never quietly left out. A criterion with no case to measure has a Score of 0 passed out of 0.
    """
    by_case = {output.case_id: output for output in outputs}
    scores = {}
    for criterion, metric in criteria.items():
        passed = measured = missing = 0
        for case in cases:
            if criterion not in case.criteria:
                continue
            output = by_case.get(case.id)
            results = metric_results(case.expected, output)
            if metric not in results:
                continue
            measured += 1
            passed += results[metric]
            missing += output is None
        scores[criterion] = Score(passed=passed, measured=measured, missing=missing)
    return scores


if __name__ == "__main__":
    for criterion, score in criterion_scores(load_cases(), load_outputs()).items():
        note = f", {score.missing} with no output" if score.missing else ""
        print(f"{criterion} ({CRITERIA[criterion]}): {score.passed} of {score.measured} passed{note}")
