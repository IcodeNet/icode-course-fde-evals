"""Step 2.4: what the judge costs, and how to spend less: code checks first, a cache of verdicts, and a daily budget
checked before every call.

Every judge call costs money. Many notes fail on sight (empty, a few words, the same useless sentence), many repeat
word for word, and the day has a budget. The judge here is a fake function, so nothing is called and nothing is
spent. Prices are invented; a real price is the provider's, and changes. Run it with `python main.py`.
"""

import hashlib
import json
import re
from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, ConfigDict

RUBRIC_VERSION = "handover-note@v2"
MODEL = "claude-haiku-5-5-20261201"
MAX_TOKENS = 120
# Invented prices in US dollars per million tokens, read from settings in production (course 2's Module 6).
PRICE_IN = 1.00
PRICE_OUT = 5.00
# The judge's system prompt has about this many tokens; it is sent with every call.
RUBRIC_TOKENS = 160
# Notes that never give a reason, agreed with the planners. Compared after `normalise`.
BOILERPLATE = {
    "could not book this one",
    "please see the request below",
    "this needs a planner to check",
    "see the request for details",
}

Verdict = Literal["pass", "fail", "no verdict"]
# A judge call: the verdict, and the input and output tokens the provider reported.
JudgeCall = Callable[["Case"], tuple[Literal["pass", "fail"], int, int]]


class Case(BaseModel):
    """One note to mark. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    request: str
    note: str


class Outcome(BaseModel):
    """A note's verdict and where it came from: a code check, the cache, the judge, or the budget. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    case_id: str
    verdict: Verdict
    source: Literal["check", "cache", "judge", "budget"]


def normalise(text: str) -> str:
    """Lower case, letters and digits only, single spaces. Given: nothing to write."""
    return " ".join(re.sub(r"[^0-9a-z]", " ", text.casefold()).split())


def estimate(case: Case) -> float:
    """The most a call for this case can cost: its text at about four characters a token plus the rubric, and the
    full MAX_TOKENS of output. Given: nothing to write."""
    input_tokens = RUBRIC_TOKENS + (len(case.request) + len(case.note)) // 4 + 1
    return input_tokens * PRICE_IN / 1_000_000 + MAX_TOKENS * PRICE_OUT / 1_000_000


def cache_key(case: Case, rubric_version: str = RUBRIC_VERSION, model: str = MODEL) -> str:
    """The SHA-256 hex digest of json.dumps([rubric_version, model, case.request, case.note], ensure_ascii=False),
    encoded as UTF-8. A verdict depends on all four, so a change to any of them is a new key; the case's id is left
    out, so the same request and note on two cases is one key."""
    payload = json.dumps([rubric_version, model, case.request, case.note], ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def cheap_check(note: str) -> str | None:
    """Why code alone can fail this note, or None when it needs the judge. In this order:
    - empty or only spaces: "the note is empty"
    - fewer than 4 words after `normalise`: "the note is too short to give a reason"
    - after `normalise`, one of BOILERPLATE: "the note gives no reason"
    """
    words = normalise(note)
    if not words:
        return "the note is empty"
    if len(words.split()) < 4:
        return "the note is too short to give a reason"
    if words in BOILERPLATE:
        return "the note gives no reason"
    return None


def judge_all(
    cases: list[Case], call: JudgeCall, cache: dict[str, Literal["pass", "fail"]], budget: float
) -> tuple[list[Outcome], float]:
    """Each case's Outcome, in order, and the money spent, in dollars.

    For each case, in this order:
    1. `cheap_check` gives a reason: "fail", from "check". Nothing is spent.
    2. Its `cache_key` is in `cache`: the cached verdict, from "cache". Nothing is spent.
    3. The money spent so far plus `estimate(case)` is above `budget`: "no verdict", from "budget". The judge is not
       called: the budget is checked before the call, never after.
    4. Otherwise `call(case)`: its verdict, from "judge". Add input tokens at PRICE_IN and output tokens at PRICE_OUT
       (per million) to the money spent, and store the verdict in `cache`.
    """
    outcomes = []
    spent = 0.0
    for case in cases:
        if cheap_check(case.note) is not None:
            outcomes.append(Outcome(case_id=case.id, verdict="fail", source="check"))
            continue
        key = cache_key(case)
        if key in cache:
            outcomes.append(Outcome(case_id=case.id, verdict=cache[key], source="cache"))
            continue
        if spent + estimate(case) > budget:
            outcomes.append(Outcome(case_id=case.id, verdict="no verdict", source="budget"))
            continue
        verdict, input_tokens, output_tokens = call(case)
        spent += input_tokens * PRICE_IN / 1_000_000 + output_tokens * PRICE_OUT / 1_000_000
        cache[key] = verdict
        outcomes.append(Outcome(case_id=case.id, verdict=verdict, source="judge"))
    return outcomes, spent


# A day's notes from the booking reader. Invented.
TODAY = [
    Case(
        id="HN-11",
        request="Pallet to CV34, morning please.",
        note="The postcode CV34 is partial: confirm the full postcode.",
    ),
    Case(id="HN-12", request="Court bundle to DE1 9XX by 4pm Friday.", note="Could not book this one."),
    Case(
        id="HN-13", request="Pallet to LE3, afternoon.", note="The postcode CV34 is partial: confirm the full postcode."
    ),
    Case(
        id="HN-14",
        request="Pallet to CV34, morning please.",
        note="The postcode CV34 is partial: confirm the full postcode.",
    ),
    Case(id="HN-15", request="Drums of solvent to NG2 7AA.", note="  "),
    Case(id="HN-16", request="Signed contracts to LE1 6ZZ by noon.", note="Legal documents always go to a planner."),
]


def fake_judge(case: Case) -> tuple[Literal["pass", "fail"], int, int]:
    """A stand-in for the judge: passes a note that names a postcode or legal documents. Given: nothing to write."""
    verdict: Literal["pass", "fail"] = "pass" if re.search(r"postcode|legal", case.note, re.IGNORECASE) else "fail"
    return verdict, 200, 30


if __name__ == "__main__":
    outcomes, spent = judge_all(TODAY, fake_judge, {}, budget=0.0012)
    for outcome in outcomes:
        print(f"{outcome.case_id}: {outcome.verdict:10} from {outcome.source}")
    calls = sum(outcome.source == "judge" for outcome in outcomes)
    print(f"{calls} judge calls for {len(outcomes)} notes, ${spent:.6f} spent")
