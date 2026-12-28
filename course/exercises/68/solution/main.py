"""Step 6.5: alert rules as tested code: each rule with a threshold, a minimum count, a quiet period, an owner and a
runbook, checked when it is loaded and run against recorded days.

Steps 6.1 to 6.4 each work out a signal: a mix that moved, a slice that is worse, a slow percentile, a budget burning
fast. An alert is the rule that turns a signal into a message to a named team. Written in a dashboard by hand, a rule
has no review and no test: it fires every hour for one incident, wakes a team nobody told, or never fires at all.
Here the rules are data in rules.json, checked by code, and run on 48 recorded hours, and every message carries its
runbook and an example request with the customer's contact details replaced. Every request, team and address is
invented. Run it with `python main.py`.
"""

import json
import re
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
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

# Step 6.4's quality burn rates over its first rule's two windows, one hour and five minutes, and the signal that
# says both are high: the smaller of the two.
BURN_LONG = "quality.burn.1h"
BURN_SHORT = "quality.burn.5m"
BURN_BOTH = "quality.burn.1h_5m"

Comparison = Literal["above", "below"]


class AlertRule(BaseModel):
    """One alert rule, as rules.json holds it. Given: nothing to write.

    It fires when the signal's value is past `threshold` in the direction of `comparison`, on at least `minimum`
    requests. After it notifies, it stays quiet for `quiet_minutes`, however often it fires, so it sends at most
    one message per quiet period, counted from its last message, reminders included. `owner` is the team that is
    told; `runbook` is the page that says what to do. The fields are plain types, so a rule with a missing owner
    loads, and rule_problems names what is wrong with every rule at once.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    signal: str
    comparison: Comparison
    threshold: float
    minimum: int
    quiet_minutes: int
    owner: str = ""
    runbook: str = ""


class Observation(BaseModel):
    """One signal at one hour: its value, how many requests it was worked out on, and, for some signals, one of the
    requests behind it, as the customer wrote it. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    time: datetime
    signal: str
    value: float
    count: int
    example: str | None = None


class Notification(BaseModel):
    """One message to a team. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    rule: str
    owner: str
    time: datetime
    text: str
    runbook: str
    example: str | None


def load_rules(path: Path = HERE / "rules.json") -> list[AlertRule]:
    """The team's rules. Given."""
    return [AlertRule.model_validate(rule) for rule in json.loads(path.read_text(encoding="utf-8"))["rules"]]


def load_hours(path: Path = HERE / "hours.jsonl") -> list[Observation]:
    """The recorded observations, one signal and time per line, with step 6.4's two-window result added. Given.

    For every time that has both a one-hour burn rate (BURN_LONG) and a five-minute one (BURN_SHORT), it adds an
    observation of BURN_BOTH whose value is the smaller of the two, on the one-hour window's count: "above 14.4"
    then means both windows are above, as step 6.4's rules require, so the page stops as soon as the last five
    minutes are clean, even while the hour still remembers the outage.
    """
    lines = path.read_text(encoding="utf-8").splitlines()
    observations = [Observation.model_validate_json(line) for line in lines if line]
    long = {item.time: item for item in observations if item.signal == BURN_LONG}
    short = {item.time: item for item in observations if item.signal == BURN_SHORT}
    both = [
        Observation(
            time=moment,
            signal=BURN_BOTH,
            value=min(long[moment].value, short[moment].value),
            count=long[moment].count,
        )
        for moment in sorted(long)
        if moment in short
    ]
    return observations + both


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


def rule_problems(rules: Sequence[AlertRule]) -> list[str]:
    """Everything wrong with the rules, one line per problem, rule by rule in order, and for each rule in this order:

    - "<name> has no owner" when the owner is empty or only spaces: an alert nobody owns is read by nobody;
    - "<name> has no runbook" when the runbook is empty, or "<name>'s runbook is not an https address" when it does
      not start with https://;
    - "<name> needs a minimum of at least 1 request" when minimum is below 1;
    - "<name> needs a quiet period" when quiet_minutes is below 1;
    - and then, for a name used before: "<name> is used by two rules".
    An empty list means every rule can be run.
    """
    problems = []
    seen = set()
    for rule in rules:
        if not rule.owner.strip():
            problems.append(f"{rule.name} has no owner")
        if not rule.runbook:
            problems.append(f"{rule.name} has no runbook")
        elif not rule.runbook.startswith("https://"):
            problems.append(f"{rule.name}'s runbook is not an https address")
        if rule.minimum < 1:
            problems.append(f"{rule.name} needs a minimum of at least 1 request")
        if rule.quiet_minutes < 1:
            problems.append(f"{rule.name} needs a quiet period")
        if rule.name in seen:
            problems.append(f"{rule.name} is used by two rules")
        seen.add(rule.name)
    return problems


def fires(rule: AlertRule, observation: Observation) -> bool:
    """Whether one observation breaks the rule: it is the rule's signal, it was worked out on at least
    `rule.minimum` requests, and its value is strictly above the threshold ("above") or strictly below it ("below").
    A value exactly at the threshold does not fire."""
    if observation.signal != rule.signal or observation.count < rule.minimum:
        return False
    if rule.comparison == "above":
        return observation.value > rule.threshold
    return observation.value < rule.threshold


def evaluate(rules: Sequence[AlertRule], hours: Sequence[Observation]) -> list[Notification]:
    """The messages the rules send over the recorded hours, in time order, and for one hour in the order of the rules.

    - Raise ValueError with every line of rule_problems, joined by "; ", when there are any: no rule runs until
      every rule can.
    - Raise ValueError("an observation at <time> has no time zone") for the first observation, in the order given,
      whose time has no time zone: a time with no zone cannot be ordered against UTC times, as step 5.3 says of
      `now`.
    - Go through the hours in time order, and within one hour through the rules in their order, whatever order
      the observations arrive in. When an observation of that hour fires a rule, the rule notifies unless it sent a
      message less than `quiet_minutes` before: a rule sends at most one message per quiet period, counted from its
      last message, reminders included, never one an hour.
    - The text is "<name>: <signal> is <value> (<comparison> <threshold>) on <count> requests". The example is the
      observation's example with redact_value applied, or None: a message goes to a chat channel, outside the
      customer's systems, so a phone number or email address in a request never travels with it.
    """
    problems = rule_problems(rules)
    if problems:
        raise ValueError("; ".join(problems))
    for item in hours:
        if item.time.tzinfo is None or item.time.utcoffset() is None:
            raise ValueError(f"an observation at {item.time} has no time zone")
    last: dict[str, datetime] = {}
    sent = []
    by_time: dict[datetime, list[Observation]] = {}
    for item in hours:
        by_time.setdefault(item.time, []).append(item)
    for moment in sorted(by_time):
        for rule, observation in [(rule, item) for rule in rules for item in by_time[moment]]:
            if not fires(rule, observation):
                continue
            previous = last.get(rule.name)
            if previous is not None and observation.time - previous < timedelta(minutes=rule.quiet_minutes):
                continue
            last[rule.name] = observation.time
            sent.append(
                Notification(
                    rule=rule.name,
                    owner=rule.owner,
                    time=observation.time,
                    text=(
                        f"{rule.name}: {observation.signal} is {observation.value:g} ({rule.comparison}"
                        f" {rule.threshold:g}) on {observation.count} requests"
                    ),
                    runbook=rule.runbook,
                    example=redact_value(observation.example) if observation.example is not None else None,
                )
            )
    return sent


if __name__ == "__main__":
    rules = load_rules()
    print(f"{len(rules)} rules, problems: {rule_problems(rules) or 'none'}")
    for message in evaluate(rules, load_hours()):
        print(f"{message.time:%a %d %b %H:%M} to {message.owner}: {message.text}")
        print(f"  runbook: {message.runbook}")
        if message.example:
            print(f"  for example: {message.example}")
