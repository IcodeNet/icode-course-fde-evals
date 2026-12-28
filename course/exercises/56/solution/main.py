"""Step 5.4: turn a reviewed live failure into a golden case, in a new version of the golden set, and check that the
fix is measured against it before it ships.

A planner's review says a live booking was wrong and what the right one is. That is the best golden case there is:
a real request the system got wrong. It is redacted as in step 1.3, labelled by the planner, added to a new version of
the set as in step 1.4, and the gate of Module 3 then needs both the baseline and the fix measured on that version:
the case fails on the baseline, because it is the failure, and passes with the fix. Every request, name and number is
invented. Run it with `python main.py`.
"""

import hashlib
import json
import re
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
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
SET_NAME = "bookings-golden"


class Booking(BaseModel):
    """A booking or a hand-over, as the reader answered or as a planner labels it. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal["booked", "hand-over"]
    postcode: str | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None


class Review(BaseModel):
    """A planner's review from step 5.3's queue: the live request, what the reader booked, the planner's verdict,
    the right booking when it was wrong (`label`), and the criteria it bears on. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: str
    channel: str
    text: str
    booked: Booking
    verdict: Literal["right", "wrong"]
    label: Booking | None
    criteria: list[str]
    reviewer: str


class Case(BaseModel):
    """A golden case, as in step 1.2, with where it came from: "written", or "trace:<trace id>". Given.

    `tags` and `criteria` are tuples, not lists: `frozen=True` stops a field from being replaced, but a list in it can
    still be changed in place, and two versions of the set share their cases. A tuple cannot be changed at all.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str
    expected: Booking
    tags: tuple[str, ...]
    criteria: tuple[str, ...]
    labelled_by: str
    source: str


class GoldenSet(BaseModel):
    """One version of the golden set. A version never changes: a new case makes a new version, and every field of
    every case is frozen or a tuple, so nothing can change it in place. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    version: int
    cases: tuple[Case, ...]

    @property
    def tag(self) -> str:
        """The set's name and version, as runs record it: "bookings-golden@v3"."""
        return f"{self.name}@v{self.version}"

    @property
    def hash(self) -> str:
        """Step 1.4's content hash of the cases."""
        return set_hash([case.model_dump(mode="json") for case in self.cases])


class Run(BaseModel):
    """One eval run: the set it was measured on, by tag and hash, and each case's result. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run: str
    set_version: str
    set_hash: str
    results: dict[str, Literal["passed", "failed"]]


def set_hash(cases: list[dict[str, Any]]) -> str:
    """Step 1.4's set_hash: 12 hex characters of the SHA-256 of the canonical JSON, sorted by id. Given."""
    ordered = sorted(cases, key=lambda case: str(case["id"]))
    lines = [json.dumps(case, sort_keys=True, separators=(",", ":"), ensure_ascii=False) for case in ordered]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:12]


def normalise(text: str) -> str:
    """Step 1.4's normalise: lower case, letters and digits only, single spaces. Given: nothing to write."""
    return " ".join(re.sub(r"[^0-9a-z]", " ", text.casefold()).split())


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


def redact(text: str, names: list[str], seen: dict[str, str]) -> str:
    """Step 1.3's redact: emails, UK phone numbers and contact names replaced by numbered placeholders. Given.

    A name's parts are split on spaces and hyphens, so O'Neill-Murphy has the parts O'Neill and Murphy. Each name is
    matched as whole words, ignoring case: first every full name, longest first, with any spaces, line breaks or
    hyphens between its parts, then every part two letters or longer, longest first. A part takes the placeholder of
    its full name, so "Priya Shah" and a later "Priya" are both [NAME-1].
    """

    def placeholder(kind: str, value: str) -> str:
        key = f"{kind}:{value}"
        if key not in seen:
            count = sum(1 for known in seen if known.startswith(f"{kind}:"))
            seen[key] = f"[{kind}-{count + 1}]"
        return seen[key]

    text = EMAIL.sub(lambda match: placeholder("EMAIL", match.group().lower()), text)
    text = replace_phones(text, lambda number: placeholder("PHONE", number))

    def split(name: str) -> list[str]:
        return [part for part in re.split(r"[\s-]+", name) if part]

    whole = [(r"[\s-]+".join(map(re.escape, split(name))), name) for name in sorted(names, key=len, reverse=True)]
    parts = sorted(
        ((part, name) for name in names for part in split(name) if len(part) >= 2), key=lambda pair: -len(pair[0])
    )
    for pattern, name in whole + [(re.escape(part), name) for part, name in parts]:
        found = re.compile(rf"\b{pattern}\b", re.IGNORECASE)
        if pattern and found.search(text):
            text = found.sub(placeholder("NAME", " ".join(name.lower().split())), text)
    return text


def load_set(path: Path = HERE / "golden.jsonl", version: int = 3) -> GoldenSet:
    """The golden set as it stands, bookings-golden@v3. Given: nothing to write."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return GoldenSet(
        name=SET_NAME, version=version, cases=tuple(Case.model_validate_json(line) for line in lines if line)
    )


def load_reviews(path: Path = HERE / "reviews.jsonl") -> list[Review]:
    """The planners' reviews from this week's queue. Given: nothing to write."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Review.model_validate_json(line) for line in lines if line.strip()]


def load_names(path: Path = HERE / "contacts.json") -> list[str]:
    """The contacts' names from the customer records. Given: nothing to write."""
    return [str(name) for name in json.loads(path.read_text(encoding="utf-8"))["names"]]


def load_runs(path: Path = HERE / "runs.json") -> dict[str, Run]:
    """The eval runs, by name. Given: nothing to write."""
    return {item["run"]: Run.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))}


def next_id(cases: tuple[Case, ...], offset: int = 0) -> str:
    """The next case id after the highest one in `cases`, "BR-010" after "BR-009", plus `offset`. Given: nothing to
    write.

    An id below the highest whose case was removed, such as BR-004, is never handed out again. The highest id is
    reused only if its own case is removed: pass the cases of the latest version, which next_version only appends to,
    and a set whose owners remove cases records the highest id ever used in its changelog (step 1.4).
    """
    highest = max(int(case.id.removeprefix("BR-")) for case in cases)
    return f"BR-{highest + 1 + offset:03d}"


def to_case(review: Review, case_id: str, names: list[str]) -> Case:
    """The golden case a review gives.

    - Raise ValueError("<trace id> was reviewed as right: it is not a failure") when the verdict is "right".
    - Raise ValueError("<trace id> has no label: a planner must say what the right booking is") when it was wrong
      but `label` is None.
    - Raise ValueError("<trace id> names no criterion") when `criteria` is empty: a case serves a criterion.
    - Otherwise: `text` is redact(review.text, names, {}), `expected` the planner's label, `tags`
      ("channel:<channel>",), `criteria` the review's as a tuple, `labelled_by` the reviewer, and `source`
      "trace:<trace id>", so the case leads back to the request it came from.
    """
    if review.verdict == "right":
        raise ValueError(f"{review.trace_id} was reviewed as right: it is not a failure")
    if review.label is None:
        raise ValueError(f"{review.trace_id} has no label: a planner must say what the right booking is")
    if not review.criteria:
        raise ValueError(f"{review.trace_id} names no criterion")
    return Case(
        id=case_id,
        text=redact(review.text, names, {}),
        expected=review.label,
        tags=(f"channel:{review.channel}",),
        criteria=tuple(review.criteria),
        labelled_by=review.reviewer,
        source=f"trace:{review.trace_id}",
    )


def next_version(current: GoldenSet, new_cases: list[Case]) -> GoldenSet:
    """A new version of the set: the same name, version + 1, the current cases followed by `new_cases`.

    `current` is not changed: the runs measured on it still describe it. Raise ValueError:
    - "no new cases: <tag> stays as it is" when `new_cases` is empty;
    - "<id> is already in the set" when a new case's id is a current case's id, or another new case's;
    - "<new id> repeats <id>" when a new case's text, after normalise, is the same as an earlier case's text
      (a current case, or a new case before it).
    """
    if not new_cases:
        raise ValueError(f"no new cases: {current.tag} stays as it is")
    cases = list(current.cases)
    for case in new_cases:
        if any(case.id == earlier.id for earlier in cases):
            raise ValueError(f"{case.id} is already in the set")
        for earlier in cases:
            if normalise(case.text) == normalise(earlier.text):
                raise ValueError(f"{case.id} repeats {earlier.id}")
        cases.append(case)
    return GoldenSet(name=current.name, version=current.version + 1, cases=tuple(cases))


def ship_problems(new_set: GoldenSet, baseline: Run, candidate: Run, new_ids: list[str]) -> list[str]:
    """What stops the fix from going to the gate of step 3.2; [] when nothing does.

    `new_ids` are the ids of the cases the reviews added. Raise ValueError("no new case ids: name the cases the
    reviews added") when it is empty: with nothing new to check, "ready" would mean nothing. Then, in this order:
    - "the baseline and the candidate are the same run, <run>" when the baseline and the candidate have the same
      run name: one run cannot both show the failure and show the fix.
    - For each new id, in order: "<id> is not in <tag>" when new_set has no case with that id, or "<id> is not from a
      reviewed trace" when its case's source does not start with "trace:", such as a written case of an older
      version.
    Then for the baseline (the main branch) and then the candidate (the fix), labelled "baseline" and "candidate":
    - When the run's set_version is not new_set.tag, or its set_hash is not new_set.hash:
      "the <label> <run> was measured on <its set_version> (<its set_hash>): run it on <tag> (<hash>)", and no more
      problems for that run, because its results are for another set.
    - Otherwise, for each new id that is in new_set, in order (an id not in it is reported once, above):
      "<id> has no result in the <label>" when it is missing;
      for the baseline, "<id> passes on the baseline, so it does not show the reviewed failure" when it passed;
      for the candidate, "<id> still fails with the fix" when it failed.
    """
    if not new_ids:
        raise ValueError("no new case ids: name the cases the reviews added")
    problems = []
    if baseline.run == candidate.run:
        problems.append(f"the baseline and the candidate are the same run, {baseline.run}")
    sources = {case.id: case.source for case in new_set.cases}
    for case_id in new_ids:
        if case_id not in sources:
            problems.append(f"{case_id} is not in {new_set.tag}")
        elif not sources[case_id].startswith("trace:"):
            problems.append(f"{case_id} is not from a reviewed trace")
    for label, run in (("baseline", baseline), ("candidate", candidate)):
        if run.set_version != new_set.tag or run.set_hash != new_set.hash:
            problems.append(
                f"the {label} {run.run} was measured on {run.set_version} ({run.set_hash}):"
                f" run it on {new_set.tag} ({new_set.hash})"
            )
            continue
        for case_id in new_ids:
            if case_id not in sources:
                continue
            result = run.results.get(case_id)
            if result is None:
                problems.append(f"{case_id} has no result in the {label}")
            elif label == "baseline" and result == "passed":
                problems.append(f"{case_id} passes on the baseline, so it does not show the reviewed failure")
            elif label == "candidate" and result == "failed":
                problems.append(f"{case_id} still fails with the fix")
    return problems


if __name__ == "__main__":
    current, names = load_set(), load_names()
    wrong = [review for review in load_reviews() if review.verdict == "wrong"]
    new_cases = [to_case(review, next_id(current.cases, number), names) for number, review in enumerate(wrong)]
    new_set = next_version(current, new_cases)
    print(f"{current.tag} ({current.hash}): {len(current.cases)} cases")
    for case in new_cases:
        print(f"  + {case.id} from {case.source}: {case.text}")
    print(f"{new_set.tag} ({new_set.hash}): {len(new_set.cases)} cases")
    runs = load_runs()
    new_ids = [case.id for case in new_cases]
    for baseline_name in ("main-0118", "main-0118-v4"):
        problems = ship_problems(new_set, runs[baseline_name], runs["pr-112"], new_ids)
        print(f"\nBaseline {baseline_name}, candidate pr-112:")
        for line in problems or ["ready for the gate (step 3.2)"]:
            print(f"  {line}")
