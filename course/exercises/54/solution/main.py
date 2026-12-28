"""Step 5.3: a review queue: the requests a planner should look at, why, who owns each one and by when, and what the
reviewer sees, redacted.

Checks and the judge both make mistakes, and only people catch the judge's lenient passes. The queue takes every
request a check failed, every judge fail, every request where the judge and the checks disagree, and a small share
of all requests chosen by trace id, whatever their scores, so a pass that looks clean is reviewed too. Each review
has an owning team and a deadline from the service level agreed with the planners, kept in UTC, and shows the
request with its phone numbers, email addresses and the contact's name, and each part of it, replaced. Every request
and team is invented. Run it with `python main.py`.
"""

import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# The share of the other requests reviewed at random, by the lowest 64 bits of the trace id, as step 4.5's sampler
# reads them. At 2%, below step 4.5's rate of 10%, every request chosen at random has its trace kept.
RANDOM_SHARE = 0.02
LOW_BITS = (1 << 64) - 1
# The reasons a request is reviewed, in the order they are listed.
REASONS = ("check failed", "judge failed", "disagreement", "random")
# How many hours each reason gives the owner to review, agreed with the planners. A request with several reasons
# takes the shortest. A disagreement is first: it is where the judge's lenient passes are found. Clock hours, around
# the clock, weekends included: counting working hours only would be a different agreement.
SERVICE_LEVEL_HOURS = {"disagreement": 4, "check failed": 8, "judge failed": 24, "random": 72}
# The team that owns the reviews of each slice.
OWNERS = {"email": "planning-desk", "portal": "planning-desk", "whatsapp": "whatsapp-pilot"}
# A UK phone number, mobile or landline, in the forms people write: an international prefix (+44, 0044 or 44, with an
# optional (0)) or a 0, an area or mobile code of 2 to 4 digits, in optional brackets, then one to three groups of 2
# to 4 digits. Between the parts, any run of spaces, dots, slashes or dashes (- or –): 07700 900123, 07700-900123,
# 07700  900123, 07700 – 900123, 07700/900123, 07700.900.123, (07700) 900 123, 0770 0900 123, 024 7600 1234,
# +44 (0)7700 900123, +44 (7700) 900123, 0044 7700 900123 and 447700900123. The code is written with no separator
# after its 0, so a date such as 05.01.2027 09 or 05-01-2027 10-12 is not a number. uk_phone then checks the length.
PHONE = re.compile(
    r"(?<![\w+])(?:(?:\+|00)?44[\s./\u2013-]*(?:\(0\)[\s./\u2013-]*)?(?:\(\d{2,4}\)|\d{2,4})|\(0\d{2,4}\)|0\d{2,4})"
    r"(?:[\s./\u2013-]*\d{2,4}){1,3}(?!\w)"
)
# Step 4.4's pattern for email addresses.
EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")

Verdict = Literal["pass", "fail", "no verdict"]


class Item(BaseModel):
    """One scored request: step 5.1's checks by name (None when a check did not run) and step 5.2's verdict (None
    when the request was not in the judged sample). `contact` is the customer contact's name, from the booking
    system. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: str
    channel: str
    text: str
    contact: str | None = None
    outcome: Literal["booked", "hand-over"]
    checks: dict[str, bool | None]
    judge: Verdict | None = None


class View(BaseModel):
    """What the reviewer sees. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: str
    channel: str
    text: str
    outcome: str
    failed_checks: list[str]
    judge: Verdict | None


class Task(BaseModel):
    """One review in the queue. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: str
    reasons: list[str]
    owner: str
    due: datetime
    view: View


def load_items(path: Path = HERE / "items.jsonl") -> list[Item]:
    """The day's scored requests. Given: nothing to write."""
    return [Item.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def uk_phone(found: str) -> tuple[str, int] | None:
    """For a match of PHONE: the number in one normal form, 0 and then its national digits, and how many characters
    of `found` the number takes; None when it is not a UK number. Given: nothing to write.

    A UK number has 9 or 10 digits after its 0, or after its 44 and any (0). Digit groups at the end that make it too
    long, such as a count of pallets written after the number, are left out of it.
    """
    prefix = re.match(r"\+?(?:00)?44", found)
    runs = list(re.finditer(r"\d+", found))
    for keep in range(len(runs), 0, -1):
        digits = "".join(run.group() for run in runs[:keep])
        if prefix:
            national = digits[len(prefix.group().lstrip("+")) :].removeprefix("0")
        else:
            national = digits[1:]
        if len(national) in (9, 10):
            return "0" + national, runs[keep - 1].end()
    return None


def replace_phones(text: str, label: Callable[[str], str]) -> str:
    """`text` with every UK phone number replaced by label(its normal form). Given: nothing to write.

    It scans with explicit positions, not PHONE.sub: when uk_phone leaves the end of a match out, the scan goes on
    from where the number ends, so a number written right after it, as in "07700 900123 / 024 7600 1234", is still
    found. A match that is not a number is skipped by one character, so a number inside it is still found too.
    """
    pieces, position = [], 0
    while (match := PHONE.search(text, position)) is not None:
        found = uk_phone(match.group())
        if found is None:
            pieces.append(text[position : match.start() + 1])
            position = match.start() + 1
            continue
        pieces.append(text[position : match.start()])
        pieces.append(label(found[0]))
        position = match.start() + found[1]
    pieces.append(text[position:])
    return "".join(pieces)


def redact_value(text: str) -> str:
    """Step 4.4's redact_value: email addresses, then UK phone numbers, replaced by labels. Given: nothing to write."""
    return replace_phones(EMAIL.sub("[email]", text), lambda _: "[phone]")


def reasons(item: Item, share: float = RANDOM_SHARE) -> list[str]:
    """Why this request should be reviewed, in the order of REASONS; [] when it should not.

    - "check failed": any check's value is False. A check that did not run (None) is not a failure.
    - "judge failed": the judge's verdict is "fail".
    - "disagreement": the judge passed it while a check failed, or the judge failed a booking while at least one
      check ran and every check passed. A check that did not run means the checks cannot be said to agree. A judge
      fail on a hand-over is not a disagreement: its only check, "hand-over-rules", passes every hand-over, while the
      judge marks the note, so the two measure different things.
    - "random": the lowest 64 bits of the trace id (int(trace_id, 16) & LOW_BITS) are below share * 2**64, whatever
      the scores say, so passes that look clean are reviewed too.
    """
    values = list(item.checks.values())
    failed = any(value is False for value in values)
    all_passed = bool(values) and all(value is True for value in values)
    found = []
    if failed:
        found.append("check failed")
    if item.judge == "fail":
        found.append("judge failed")
    if (item.judge == "pass" and failed) or (item.judge == "fail" and all_passed and item.outcome == "booked"):
        found.append("disagreement")
    if int(item.trace_id, 16) & LOW_BITS < share * (1 << 64):
        found.append("random")
    return found


def reviewer_view(item: Item) -> View:
    """What the reviewer sees: the request's text redacted, and its scores.

    - The text goes through redact_value. Then, when there is a contact, their name is replaced by "[name]", as
      whole words and ignoring case. Its parts are split on spaces and hyphens (re.split(r"[\\s-]+", ...)). First
      the full name, with any spaces, line breaks or hyphens between its parts ([\\s-]+), then each part of it two
      letters or longer, longest first. So "Priya Shah", "PRIYA  SHAH", "Priya" and the
      "Shah" of "Ms Shah" are all replaced, and "Priyanka" is not.
    - `failed_checks` lists the checks whose value is False, in the order of item.checks.
    - The trace id, channel, outcome and judge's verdict are copied as they are.
    """
    text = redact_value(item.text)
    parts = [part for part in re.split(r"[\s-]+", item.contact or "") if part]
    if parts:
        full = r"[\s-]+".join(re.escape(part) for part in parts)
        each = [re.escape(part) for part in sorted(parts, key=len, reverse=True) if len(part) >= 2]
        for pattern in [full, *each]:
            text = re.sub(rf"\b{pattern}\b", "[name]", text, flags=re.IGNORECASE)
    failed = [name for name, value in item.checks.items() if value is False]
    return View(
        trace_id=item.trace_id,
        channel=item.channel,
        text=text,
        outcome=item.outcome,
        failed_checks=failed,
        judge=item.judge,
    )


def review_queue(
    items: list[Item], now: datetime, share: float = RANDOM_SHARE, owners: Mapping[str, str] = OWNERS
) -> list[Task]:
    """A Task for every item with at least one reason, sorted by due time, then by trace id.

    - Raise ValueError("now needs a time zone") when `now` has none (now.utcoffset() is None), as datetime.now()
      gives: it cannot be compared with a time that has one.
    - `owner` is owners[item.channel]. Before building any task, find every slice with a reason to review and no
      owner, and raise ValueError("no owner for these slices: <slices>"), the slices sorted by name and joined by
      ", ": a review that nobody owns is never done, and one error that names every gap gets them all fixed at once.
    - `due` is `now` converted to UTC (now.astimezone(UTC)) plus the shortest SERVICE_LEVEL_HOURS of the item's
      reasons. In UTC, adding hours adds real hours; in a named zone such as Europe/London, Python adds them to the
      clock on the wall, which is wrong across a clock change.
    - `view` is reviewer_view(item).
    """
    if now.utcoffset() is None:
        raise ValueError("now needs a time zone")
    queued = now.astimezone(UTC)
    to_review = [(item, found) for item in items if (found := reasons(item, share))]
    missing = sorted({item.channel for item, _ in to_review if item.channel not in owners})
    if missing:
        raise ValueError(f"no owner for these slices: {', '.join(missing)}")
    tasks = []
    for item, found in to_review:
        hours = min(SERVICE_LEVEL_HOURS[reason] for reason in found)
        tasks.append(
            Task(
                trace_id=item.trace_id,
                reasons=found,
                owner=owners[item.channel],
                due=queued + timedelta(hours=hours),
                view=reviewer_view(item),
            )
        )
    return sorted(tasks, key=lambda task: (task.due, task.trace_id))


def overdue(tasks: list[Task], now: datetime) -> dict[str, list[str]]:
    """The trace ids of the tasks past their due time at `now` (due strictly before now), by owner. Owners sorted by
    name; each owner's trace ids in the order of `tasks`. A task due exactly now is not yet overdue.

    Raise ValueError("now needs a time zone") when `now` has none, as review_queue does, and compare in UTC.
    """
    if now.utcoffset() is None:
        raise ValueError("now needs a time zone")
    at = now.astimezone(UTC)
    late: dict[str, list[str]] = {}
    for task in tasks:
        if task.due < at:
            late.setdefault(task.owner, []).append(task.trace_id)
    return {owner: late[owner] for owner in sorted(late)}


if __name__ == "__main__":
    monday = datetime.fromisoformat("2027-01-18T09:00:00+00:00")
    queue = review_queue(load_items(), monday)
    print(f"{len(queue)} reviews queued at {monday:%a %d %b %H:%M}:")
    for task in queue:
        print(f"  {task.due:%a %H:%M}  {task.owner:<15} {task.trace_id[:8]}…  {', '.join(task.reasons)}")
        print(f"      {task.view.text}")
    tuesday = monday + timedelta(hours=26)
    for owner, late in overdue(queue, tuesday).items():
        print(f"Overdue at {tuesday:%a %H:%M} for {owner}: {len(late)}")
