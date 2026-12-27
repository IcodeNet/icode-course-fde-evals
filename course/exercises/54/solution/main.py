"""Step 5.3: a review queue: the requests a planner should look at, why, who owns each one and by when, and what the
reviewer sees, redacted.

Checks and the judge both make mistakes, and only people catch the judge's lenient passes. The queue takes every
request a check failed, every judge fail, every request where the judge and the checks disagree, and a small share
of the rest chosen by trace id, so a pass that looks clean is reviewed too. Each review has an owning team and a
deadline from the service level agreed with the planners, and shows the request with its phone numbers, email
addresses and contact name replaced. Every request and team is invented. Run it with `python main.py`.
"""

import re
from collections.abc import Mapping
from datetime import datetime, timedelta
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
# takes the shortest. A disagreement is first: it is where the judge's lenient passes are found.
SERVICE_LEVEL_HOURS = {"disagreement": 4, "check failed": 8, "judge failed": 24, "random": 72}
# The team that owns the reviews of each slice.
OWNERS = {"email": "planning-desk", "portal": "planning-desk", "whatsapp": "whatsapp-pilot"}
# Step 4.4's patterns for phone numbers and email addresses.
PHONE = re.compile(r"(?:\+44\s?|\b0)\d(?:\s?\d){8,9}\b")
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


def redact_value(text: str) -> str:
    """Step 4.4's redact_value: email addresses, then phone numbers, replaced by labels. Given: nothing to write."""
    return PHONE.sub("[phone]", EMAIL.sub("[email]", text))


def reasons(item: Item, share: float = RANDOM_SHARE) -> list[str]:
    """Why this request should be reviewed, in the order of REASONS; [] when it should not.

    - "check failed": any check's value is False. A check that did not run (None) is not a failure.
    - "judge failed": the judge's verdict is "fail".
    - "disagreement": the judge passed it while a check failed, or the judge failed it while at least one check ran
      and every check passed. A check that did not run means the checks cannot be said to agree.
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
    if (item.judge == "pass" and failed) or (item.judge == "fail" and all_passed):
        found.append("disagreement")
    if int(item.trace_id, 16) & LOW_BITS < share * (1 << 64):
        found.append("random")
    return found


def reviewer_view(item: Item) -> View:
    """What the reviewer sees: the request's text redacted, and its scores.

    - The text goes through redact_value, then the contact's name, when there is one, is replaced by "[name]" as a
      whole word, ignoring case, so "Priya Shah" and "PRIYA SHAH" are replaced and "Priyanka" is not.
    - `failed_checks` lists the checks whose value is False, in the order of item.checks.
    - The trace id, channel, outcome and judge's verdict are copied as they are.
    """
    text = redact_value(item.text)
    if item.contact:
        text = re.sub(rf"\b{re.escape(item.contact)}\b", "[name]", text, flags=re.IGNORECASE)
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

    - `owner` is owners[item.channel]. Raise ValueError("no owner for slice <channel>") when the slice has none: a
      review that nobody owns is never done.
    - `due` is `now` plus the shortest SERVICE_LEVEL_HOURS of the item's reasons.
    - `view` is reviewer_view(item).
    """
    tasks = []
    for item in items:
        found = reasons(item, share)
        if not found:
            continue
        if item.channel not in owners:
            raise ValueError(f"no owner for slice {item.channel}")
        hours = min(SERVICE_LEVEL_HOURS[reason] for reason in found)
        tasks.append(
            Task(
                trace_id=item.trace_id,
                reasons=found,
                owner=owners[item.channel],
                due=now + timedelta(hours=hours),
                view=reviewer_view(item),
            )
        )
    return sorted(tasks, key=lambda task: (task.due, task.trace_id))


def overdue(tasks: list[Task], now: datetime) -> dict[str, list[str]]:
    """The trace ids of the tasks past their due time at `now` (due strictly before now), by owner. Owners sorted by
    name; each owner's trace ids in the order of `tasks`. A task due exactly now is not yet overdue."""
    late: dict[str, list[str]] = {}
    for task in tasks:
        if task.due < now:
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
