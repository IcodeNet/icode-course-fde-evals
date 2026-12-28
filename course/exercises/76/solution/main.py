"""Step 7.4: quality after go-live: service levels for quality, measured each week on live traffic, a weekly report,
and what happens when a level is missed.

Acceptance (step 7.2) shows that the booking reader meets its bars on the golden set, once. After go-live the
customer needs a promise about every week that follows, on the requests it really receives. This step writes that
promise as service levels: for each slice, the share of live requests that pass every check of step 5.1, a target,
the fewest requests a week needs to be measured, and an owner; it measures each week from the live scores, says met,
missed or not measured, and turns a miss into an agreed action: a written review, and after a second missed week in a
row, the slice handed to planners. Every count and name is invented. Run it with `python main.py`.
"""

import json
from collections.abc import Sequence
from datetime import date, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
Source = Literal["live", "golden"]
Status = Literal["met", "missed", "not measured"]
Action = Literal["none", "review", "fallback"]
# What each action means, as the eval spec agrees it with the customer.
ACTIONS: dict[Action, str] = {
    "none": "none",
    "review": "review: the supplier writes a review within 5 working days, with a fix the owner accepts",
    "fallback": "fallback: every request on the slice goes to a planner until a week meets the level",
}


class ServiceLevel(BaseModel):
    """One service level for quality, as levels.json holds it. Given: nothing to write.

    `target` is the share of the week's scored requests on `slice` that must pass every check; `minimum` is the
    fewest scored requests a week needs to be measured at all; `source` says which scores it is measured on. The
    fields are plain types, so a level on the wrong source still loads, and level_problems names it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    slice: str
    source: Source
    target: float
    minimum: int
    owner: str


class Levels(BaseModel):
    """The service levels of one spec version. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    spec: str
    spec_version: int
    levels: list[ServiceLevel]


class DayScore(BaseModel):
    """One slice on one day, from one source: live requests scored by step 5.1's checks, or the golden set's run in
    the nightly gate. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    day: date
    source: Source
    slice: str
    passed: int
    scored: int


class WeekResult(BaseModel):
    """One level over one week, Monday to Sunday. Given: nothing to write. `rate` is None when not measured."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    level: str
    monday: date
    passed: int
    scored: int
    rate: float | None
    status: Status


def load_levels(path: Path = HERE / "levels.json") -> Levels:
    """The service levels. Given."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Levels.model_validate({key: value for key, value in raw.items() if not key.startswith("_")})


def load_scores(path: Path = HERE / "scores.jsonl") -> list[DayScore]:
    """The recorded days, one slice, source and day per line. Given."""
    return [DayScore.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def level_problems(levels: Sequence[ServiceLevel]) -> list[str]:
    """Everything wrong with the levels, one line per problem, level by level in order, and for each level:

    - "<id> is measured on the golden set; a service level after go-live is measured on live traffic" when its
      source is not "live";
    - "<id>: the target must be above 0 and below 1": a target of 1 is missed by a single failed request;
    - "<id> needs a minimum of at least 1 request";
    - "<id> has no owner" for an owner that is empty or only spaces;
    - "<id> is used by two levels" for an id used before.
    An empty list means every level can be measured.
    """
    problems = []
    seen = set()
    for level in levels:
        if level.source != "live":
            problems.append(
                f"{level.id} is measured on the golden set; a service level after go-live is measured on live traffic"
            )
        if not 0 < level.target < 1:
            problems.append(f"{level.id}: the target must be above 0 and below 1")
        if level.minimum < 1:
            problems.append(f"{level.id} needs a minimum of at least 1 request")
        if not level.owner.strip():
            problems.append(f"{level.id} has no owner")
        if level.id in seen:
            problems.append(f"{level.id} is used by two levels")
        seen.add(level.id)
    return problems


def week_status(level: ServiceLevel, rows: Sequence[DayScore], monday: date) -> WeekResult:
    """The level over the week that starts on `monday`: its seven days, Monday to Sunday, both included.

    Add up the rows from live traffic only, on the level's slice, whatever the level's own `source` says: the
    golden set's nightly run passes the cases it knows, and says nothing about the requests customers sent. Then:
    - fewer scored requests than `minimum`: "not measured", with `rate` None;
    - the rate, passed / scored, at or above the target: "met";
    - otherwise "missed".
    Raise ValueError("<monday> is not a Monday") for any other day, as 2027-01-12 is not a Monday.
    """
    if monday.weekday() != 0:
        raise ValueError(f"{monday.isoformat()} is not a Monday")
    sunday = monday + timedelta(days=6)
    week = [row for row in rows if row.source == "live" and row.slice == level.slice and monday <= row.day <= sunday]
    passed, scored = sum(row.passed for row in week), sum(row.scored for row in week)
    if scored < level.minimum:
        return WeekResult(level=level.id, monday=monday, passed=passed, scored=scored, rate=None, status="not measured")
    rate = passed / scored
    status: Status = "met" if rate >= level.target else "missed"
    return WeekResult(level=level.id, monday=monday, passed=passed, scored=scored, rate=rate, status=status)


def actions(results: Sequence[WeekResult]) -> list[Action]:
    """The action for each week of one level, in week order, as the spec agrees them:

    - a met week: "none", and it ends any run of missed weeks;
    - a missed week after a met week or at the start: "review";
    - a missed week straight after a missed one, counting only measured weeks: "fallback", and every missed week
      after it stays "fallback" until a week is met;
    - a week not measured: it neither ends nor adds to a run of missed weeks, since it says nothing. Its action is
      "fallback" while a fallback is in force (two or more missed weeks in the run so far), because the slice stays
      with the planners until a week meets the level; otherwise "none".
    """
    found: list[Action] = []
    missed = 0
    for result in results:
        if result.status == "met":
            missed = 0
            found.append("none")
        elif result.status == "missed":
            missed += 1
            found.append("review" if missed == 1 else "fallback")
        else:
            found.append("fallback" if missed >= 2 else "none")
    return found


def weekly_report(levels: Levels, rows: Sequence[DayScore], mondays: Sequence[date]) -> str:
    """The weekly report for the last Monday in `mondays`, as Markdown, with each level's action worked out over all
    the weeks in `mondays`, in order:

        # Quality after go-live: week of <last monday>
        (empty line)
        Service levels of eval spec <spec> version <spec_version>, measured on live traffic: every request scored
        by step 5.1's checks, Monday to Sunday in UTC.
        (empty line)
        | Level | Slice | Passed | Rate | Target | Result | Action |
        |---|---|---|---|---|---|---|
        | <id> | <slice> | <passed> of <scored> | <rate> | <target> | <status> | <ACTIONS text> |

    one row per level in order, with counts written with commas for thousands, such as 4,446, rates and targets
    as percentages with one decimal place, and "-" for the rate of a week not measured. Dates are written as
    2027-02-01. Raise ValueError with every line of level_problems joined by "; " when there are any. The report
    ends with a newline.
    """
    problems = level_problems(levels.levels)
    if problems:
        raise ValueError("; ".join(problems))
    last = mondays[-1]
    lines = [
        f"# Quality after go-live: week of {last.isoformat()}",
        "",
        f"Service levels of eval spec {levels.spec} version {levels.spec_version}, measured on live traffic: every"
        " request scored by step 5.1's checks, Monday to Sunday in UTC.",
        "",
        "| Level | Slice | Passed | Rate | Target | Result | Action |",
        "|---|---|---|---|---|---|---|",
    ]
    for level in levels.levels:
        results = [week_status(level, rows, monday) for monday in mondays]
        now, action = results[-1], actions(results)[-1]
        rate = "-" if now.rate is None else f"{now.rate:.1%}"
        lines.append(
            f"| {level.id} | {level.slice} | {now.passed:,} of {now.scored:,} | {rate} | {level.target:.1%} |"
            f" {now.status} | {ACTIONS[action]} |"
        )
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    levels, rows = load_levels(), load_scores()
    mondays = [date(2027, 1, 11) + timedelta(weeks=week) for week in range(4)]
    for count in range(1, len(mondays) + 1):
        print(weekly_report(levels, rows, mondays[:count]))
