"""Step 6.4: burn-rate alerts: a budget for quality and a budget for cost, and an alert on how fast each is used.

A service level says how good the service must be over a long period: here, that 98% of requests pass every check of
step 5.1 over 30 days, and that the model calls cost at most a budget agreed for the same 30 days. The 2% of requests
allowed to fail is the error budget. An alert on a single bad minute wakes someone for nothing; an alert on the
whole month comes too late. This step alerts on the burn rate, how fast the budget is being used, over a long and a
short window together, with the windows and rates of the Google SRE workbook. Every request, count and cost is
invented. Run it with `python main.py`.
"""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel, ConfigDict

# The service level for quality, agreed with the customer: 98% of requests pass every check of step 5.1, the bar of
# criteria C2 and C4 (step 1.5), over 30 days. The other 2% is the error budget.
TARGET = 0.98
PERIOD = timedelta(days=30)
# The model calls' budget for the same 30 days, in course 2's invented credits, agreed with the budget owner.
COST_BUDGET = Decimal("120")
# How long one bucket of the recorded traffic covers.
BUCKET = timedelta(minutes=5)

Severity = Literal["page", "ticket"]
Signal = Literal["quality", "cost"]


class Rule(BaseModel):
    """One multiwindow burn-rate rule: it fires when `budget_share` of the period's budget would be used within the
    long window at the current rate, and the short window, a twelfth of the long one, agrees. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    severity: Severity
    budget_share: float
    long: timedelta
    short: timedelta


# The SRE workbook's three rules: 2% of the budget in an hour or 5% in six hours wakes someone; 10% in three days
# opens a ticket for working hours.
RULES = (
    Rule(severity="page", budget_share=0.02, long=timedelta(hours=1), short=timedelta(minutes=5)),
    Rule(severity="page", budget_share=0.05, long=timedelta(hours=6), short=timedelta(minutes=30)),
    Rule(severity="ticket", budget_share=0.10, long=timedelta(days=3), short=timedelta(hours=6)),
)


class Bucket(BaseModel):
    """Five minutes of traffic, from `start`: requests, how many failed a check, and what the model calls cost, in
    credits. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    start: datetime
    requests: int
    failed: int
    cost: Decimal


class Alert(BaseModel):
    """A rule that fires, with the burn rates over both its windows. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    signal: Signal
    severity: Severity
    long: timedelta
    threshold: float
    long_rate: float
    short_rate: float


def steady(
    start: datetime, hours: float, requests: int = 24, failed: int = 0, cost: Decimal = Decimal("0.012")
) -> list[Bucket]:
    """`hours` of traffic from `start`, the same in every bucket: by default about 7,000 requests a day, none failing,
    at 0.012 credits a bucket, which uses about 86% of the cost budget over 30 days. Given."""
    count = round(timedelta(hours=hours) / BUCKET)
    return [Bucket(start=start + n * BUCKET, requests=requests, failed=failed, cost=cost) for n in range(count)]


def ratio(part: timedelta, whole: timedelta) -> Fraction:
    """One length of time divided by another, exactly, counted in microseconds. Given."""
    return Fraction(part // timedelta(microseconds=1), whole // timedelta(microseconds=1))


def threshold(rule: Rule, period: timedelta = PERIOD) -> Fraction:
    """The burn rate at which `rule.budget_share` of the budget is used within `rule.long`: the share times the
    period divided by the long window, exactly, as a Fraction. 2% of 30 days in an hour is 0.02 * 720 = 14.4. Read
    the share through its text, Fraction(str(share)), so 0.02 is exactly 2/100 and not the float nearest it."""
    return Fraction(str(rule.budget_share)) * ratio(period, rule.long)


def totals(buckets: Sequence[Bucket], now: datetime, length: timedelta) -> tuple[int, int, Decimal]:
    """The requests, failed requests and cost of the buckets that start within the `length` before `now`: a bucket
    counts when now - length <= its start < now. Buckets from `now` on have not happened yet."""
    inside = [bucket for bucket in buckets if now - length <= bucket.start < now]
    return (
        sum(bucket.requests for bucket in inside),
        sum(bucket.failed for bucket in inside),
        sum((bucket.cost for bucket in inside), Decimal(0)),
    )


def quality_burn(requests: int, failed: int, target: float = TARGET) -> Fraction | None:
    """How fast the error budget is used: the share of requests that failed, divided by the share allowed to fail
    (1 - target), exactly, as a Fraction, with the target read through its text, Fraction(str(target)). A burn rate
    of 1 uses exactly the whole budget over the period; in floating point, 1 failure in 10,000 against a target of
    0.9999 comes out a hair above 1. None when there were no requests: nothing was measured."""
    if requests <= 0:
        return None
    return Fraction(failed, requests) / (1 - Fraction(str(target)))


def cost_burn(cost: Decimal, length: timedelta, budget: Decimal = COST_BUDGET, period: timedelta = PERIOD) -> Fraction:
    """How fast the cost budget is used: what the window cost, divided by the budget's share for a window that long
    (budget * length / period), exactly, as a Fraction. A burn rate of 1 spends exactly the budget over the period."""
    allowed = Fraction(budget) * ratio(length, period)
    return Fraction(cost) / allowed


def alerts(
    buckets: Sequence[Bucket], now: datetime, target: float = TARGET, budget: Decimal = COST_BUDGET
) -> list[Alert]:
    """Every rule that fires at `now`, quality first, then cost, each in the order of RULES.

    For each signal and rule, work out the burn rate over the rule's long window and over its short window, with
    totals(). The rule fires only when both are above threshold(rule): the long window says enough budget has gone
    to matter, and the short window says it is still going now. A rate exactly at the threshold does not fire. A
    window with no requests has no quality burn rate, and its rule does not fire. The comparison is made on the
    exact Fractions; the Alert holds them as floats.
    """
    found = []
    for signal in ("quality", "cost"):
        for rule in RULES:
            rates: list[Fraction | None] = []
            for length in (rule.long, rule.short):
                requests, failed, cost = totals(buckets, now, length)
                if signal == "quality":
                    rates.append(quality_burn(requests, failed, target))
                else:
                    rates.append(cost_burn(cost, length, budget))
            long_rate, short_rate = rates
            limit = threshold(rule)
            if long_rate is not None and short_rate is not None and long_rate > limit and short_rate > limit:
                found.append(
                    Alert(
                        signal="quality" if signal == "quality" else "cost",
                        severity=rule.severity,
                        long=rule.long,
                        threshold=float(limit),
                        long_rate=float(long_rate),
                        short_rate=float(short_rate),
                    )
                )
    return found


if __name__ == "__main__":
    night = datetime(2027, 1, 26, 0, 0, tzinfo=UTC)
    # Three days of normal traffic, then ten minutes at 02:00 in which every request fails, then normal again.
    before = steady(night - timedelta(days=3), 72 + 2)
    spike = steady(night + timedelta(hours=2), 10 / 60, failed=24)
    after = steady(night + timedelta(hours=2, minutes=10), 4)
    buckets = before + spike + after
    for rule in RULES:
        print(f"{rule.severity}: above {threshold(rule):.1f} over {rule.long} and {rule.short}")
    for minutes in (125, 130, 140, 190):
        now = night + timedelta(minutes=minutes)
        fired = alerts(buckets, now)
        hour = totals(buckets, now, timedelta(hours=1))
        rate = quality_burn(hour[0], hour[1])
        print(f"{now:%H:%M}: burn rate over the last hour {rate:.1f}; alerts: {[a.severity for a in fired] or 'none'}")
