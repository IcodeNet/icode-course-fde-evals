"""Step 3.3: flaky cases. Find the cases a real model passes only some of the time, and keep a quarantine list that
lets the gate set a case aside with an owner and an end date, and never a case that allows no failures.

repeats.json holds five recorded runs of the booking reader on a real model for each case, and quarantine.json the
team's quarantine list. All are invented. Run it with `python main.py`.
"""

import json
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
TODAY = date(2027, 1, 11)
# The cases that serve a criterion with a bar of 1 (step 0.1): BR-003 and BR-005, the legal documents of step 1.1,
# always go to a planner.
NEVER = ["BR-003", "BR-005"]
# A quarantine is a promise to fix the case soon: it may last at most this long.
MAX_DAYS = 30


class Entry(BaseModel):
    """One case on the quarantine list. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    owner: str
    until: date
    reason: str


def load_repeats(path: Path = HERE / "repeats.json") -> dict[str, list[bool]]:
    """Each case's pass or fail in every repeated run. Given: nothing to write."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {case: [bool(result) for result in results] for case, results in data["results"].items()}


def load_quarantine(path: Path = HERE / "quarantine.json") -> list[Entry]:
    """The quarantine list. Given: nothing to write."""
    return [Entry.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def flaky_cases(repeats: dict[str, list[bool]]) -> dict[str, float]:
    """The cases that both passed and failed across the repeated runs, with the share of runs they passed, sorted by id.
    A case that always passes or always fails is not flaky: it is a pass or a failure, and stays in the gate."""
    raise NotImplementedError("Not implemented: flaky_cases")


def quarantine_problems(
    entry: Entry, today: date = TODAY, never: list[str] = NEVER, max_days: int = MAX_DAYS
) -> list[str]:
    """Why this entry may not set its case aside, one line per problem, in this order. An empty list means it may.

    - The case is in `never`: "<id>: serves a criterion that allows no failures, so it cannot be quarantined"
    - No owner, or only spaces: "<id>: no owner. Name who fixes it"
    - No reason, or only spaces: "<id>: no reason"
    - `until` before today: "<id>: expired on <until>. Fix the case, or renew it with a new reason"
    - `until` more than max_days after today: "<id>: ends on <until>, more than <max_days> days away"
    Dates are written as ISO dates, such as 2027-01-25. An entry ending today is still in force.
    """
    raise NotImplementedError("Not implemented: quarantine_problems")


def apply_quarantine(
    results: dict[str, str], entries: list[Entry], today: date = TODAY, never: list[str] = NEVER
) -> tuple[dict[str, str], list[str]]:
    """The results the gate sees, and notes for the report.

    For each entry, in the order given: with no problems, its case is left out of the results and the note is
    "<id> quarantined until <until> by <owner>: <reason>"; with problems, its case stays in the results and each
    problem is a note. A case on the list more than once, whatever its entries say and in whatever order, stays in the
    results, with one note where its first entry is: "<id>: on the quarantine list more than once. Keep one entry".
    Results for cases that are not on the list are kept as they are.
    """
    raise NotImplementedError("Not implemented: apply_quarantine")


if __name__ == "__main__":
    repeats = load_repeats()
    for case, rate in flaky_cases(repeats).items():
        print(f"flaky   {case}: passed {rate:.0%} of {len(repeats[case])} runs")
    results = {case: "passed" if runs[0] else "failed" for case, runs in repeats.items()}
    kept, notes = apply_quarantine(results, load_quarantine())
    for note in notes:
        print(f"note    {note}")
    print(f"The gate sees {len(kept)} of {len(results)} cases.")
