"""Step 0.1: is a customer's success criterion something a test can check?

acme-logistics, an invented freight company, is about to use an assistant that reads customers' delivery requests and
fills in a booking. Its Head of Operations has written down what "it works" means. This step reads each criterion and
says what is missing before it can become an eval. Everything here runs offline. Run it with `python main.py`.
"""

from fractions import Fraction

from pydantic import BaseModel, ConfigDict


class Criterion(BaseModel):
    """One success criterion, as the customer and the engineer write it down together. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    # The customer's own words, kept as they wrote them.
    text: str
    # What is checked on each case, so that two people would mark it the same way.
    metric: str | None = None
    # The golden set the criterion is measured on, by name and version: "bookings-golden@v1".
    golden_set: str | None = None
    # How many cases of that set the criterion is measured on.
    cases: int | None = None
    # The share of those cases that must pass: above 0 and at most 1. 1 means "never fails".
    bar: float | None = None
    # The person on the customer's side who accepts the result.
    owner: str | None = None


# What the Head of Operations of acme-logistics wrote, with what the engineer has filled in so far. Every name,
# number and set is invented.
CRITERIA = [
    Criterion(id="C1", text="The assistant should be accurate."),
    Criterion(
        id="C2",
        text="Postcodes are read correctly.",
        metric="the booking's postcode equals the expected postcode, after both are normalised",
        golden_set="bookings-golden@v1",
        cases=120,
        bar=0.98,
        owner="Head of Operations, acme-logistics",
    ),
    Criterion(
        id="C3",
        text="A legal-document delivery is never booked without a planner.",
        metric="every case tagged legal-documents is handed to a planner",
        golden_set="bookings-golden@v1",
        cases=15,
        bar=1,
        owner="Head of Operations, acme-logistics",
    ),
    Criterion(
        id="C4",
        text="Delivery windows are right nearly every time.",
        metric="the booked window's start and end equal the expected ones",
        golden_set="bookings-golden@v1",
        cases=20,
        bar=0.98,
        owner="Head of Operations, acme-logistics",
    ),
    Criterion(
        id="C5",
        text="Faster than the bookings team.",
        metric="a booking or a hand-over within 15 minutes of the request arriving",
        golden_set="bookings-golden",
        bar=0.9,
    ),
]


def passes_needed(cases: int, bar: float) -> int:
    """The fewest passing cases out of `cases` that meet `bar`, counted exactly.

    A bar is met when passed / cases is at least the bar. Compare whole numbers of cases, not floats: 10 cases with a
    bar of 0.9 need 9 passes, though 10 * (1 - 0.9) is 0.9999999999999998 as a float. Read the bar as the decimal the
    customer wrote, with Fraction(str(bar)).
    """
    exact = Fraction(str(bar)) * cases
    whole = exact.numerator // exact.denominator
    return whole if whole == exact else whole + 1


def criterion_problems(criterion: Criterion) -> list[str]:
    """What stops `criterion` from becoming an eval, one line per problem, in this order. An empty list means ready.

    - No metric, or only spaces: "<id>: no metric. Say what is checked on each case."
    - No golden set, or one without a version after "@": "<id>: no versioned golden set. Name the set and its
      version, such as bookings-golden@v1."
    - No number of cases, or fewer than 1: "<id>: no number of cases."
    - No bar, or a bar not above 0 and at most 1: "<id>: no bar. Give the share of cases that must pass, above 0 and
      at most 1."
    - A bar below 1 that allows no failure at all on this many cases: "<id>: with <cases> cases, one failure scores
      <score>, below the bar of <bar>, so the bar allows no failures. Add cases, or set the bar to 1." The score is
      (cases - 1) / cases. Show both as percentages with one decimal place, such as 95.0%.
    - No owner, or only spaces: "<id>: no owner. Name who on the customer's side accepts the result."
    """
    problems = []
    name = criterion.id
    if not (criterion.metric or "").strip():
        problems.append(f"{name}: no metric. Say what is checked on each case.")
    set_name, _, version = (criterion.golden_set or "").partition("@")
    if not set_name.strip() or not version.strip():
        problems.append(f"{name}: no versioned golden set. Name the set and its version, such as bookings-golden@v1.")
    cases = criterion.cases
    if cases is None or cases < 1:
        problems.append(f"{name}: no number of cases.")
        cases = None
    bar = criterion.bar
    if bar is None or not 0 < bar <= 1:
        problems.append(f"{name}: no bar. Give the share of cases that must pass, above 0 and at most 1.")
        bar = None
    if cases is not None and bar is not None and bar < 1 and passes_needed(cases, bar) == cases:
        problems.append(
            f"{name}: with {cases} cases, one failure scores {(cases - 1) / cases:.1%}, below the bar of {bar:.1%},"
            " so the bar allows no failures. Add cases, or set the bar to 1."
        )
    if not (criterion.owner or "").strip():
        problems.append(f"{name}: no owner. Name who on the customer's side accepts the result.")
    return problems


if __name__ == "__main__":
    for criterion in CRITERIA:
        problems = criterion_problems(criterion)
        print(f"{criterion.id} {criterion.text!r}")
        for line in problems or [f"{criterion.id}: ready to become an eval."]:
            print(f"    {line}")
