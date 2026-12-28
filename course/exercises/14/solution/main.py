"""Step 1.3: turn a week of real requests into candidate golden cases, with people's details taken out.

requests.jsonl is an export of acme-logistics' live requests, and contacts.json lists the customer contacts' names
from its customer records. Both are invented. A candidate keeps where it came from, so a planner can label it and an
auditor can trace it, and keeps no name, phone number or email address. Run it with `python main.py`.
"""

import json
import re
from collections.abc import Callable
from pathlib import Path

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


class Request(BaseModel):
    """One live request as exported. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    received: str
    channel: str
    text: str


class Candidate(BaseModel):
    """A candidate golden case: redacted text, its slice, and where it came from. A planner labels it next. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    source: str
    received: str
    tags: list[str]
    text: str


def load_requests(path: Path = HERE / "requests.jsonl") -> list[Request]:
    """The exported requests. Given: nothing to write."""
    return [Request.model_validate_json(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def load_names(path: Path = HERE / "contacts.json") -> list[str]:
    """The contacts' names from the customer records. Given: nothing to write."""
    return [str(name) for name in json.loads(path.read_text(encoding="utf-8"))["names"]]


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
    """`text` with every email address, UK phone number and contact name replaced by a placeholder.

    - Replace email addresses first (EMAIL), then phone numbers (PHONE), then names.
    - Replace phone numbers with replace_phones, whose label gets each number's normal form.
    - A name's parts are split on spaces and hyphens (re.split(r"[\\s-]+", name)), so O'Neill-Murphy has the parts
      O'Neill and Murphy. Replace, as whole words and ignoring case, first every full name, longest first, with any
      spaces, line breaks or hyphens between its parts ([\\s-]+), so "Sam Okafor" goes before a shorter name such as
      "Sam"; then every part two letters or longer, longest first, so "Thanks, Dana" and "Ms Whitfield" are caught.
    - Placeholders are "[EMAIL-1]", "[PHONE-1]", "[NAME-1]": numbered per kind, in the order each value is first met.
    - `seen` maps a value to its placeholder and is shared across a batch, so the same person gets the same
      placeholder in every request. Add new values to it, only for values that are in the text. Key each value by
      kind and its normal form: an email in lower case, a phone number as uk_phone's normal form (0 and its national
      digits), a name as its full name in lower case with single spaces, also when only a part of it matched. So
      "+44 7700 900789" and "07700 900 789" are the same number, and "Dana" is the [NAME-1] of "Dana Whitfield".
    """

    def placeholder(kind: str, value: str) -> str:
        key = f"{kind}:{value}"
        if key not in seen:
            count = sum(1 for known in seen if known.startswith(f"{kind}:"))
            seen[key] = f"[{kind}-{count + 1}]"
        return seen[key]

    def split(name: str) -> list[str]:
        return [part for part in re.split(r"[\s-]+", name) if part]

    text = EMAIL.sub(lambda match: placeholder("EMAIL", match.group().lower()), text)
    text = replace_phones(text, lambda number: placeholder("PHONE", number))
    whole = [(r"[\s-]+".join(map(re.escape, split(name))), name) for name in sorted(names, key=len, reverse=True)]
    parts = sorted(
        ((part, name) for name in names for part in split(name) if len(part) >= 2), key=lambda pair: -len(pair[0])
    )
    for pattern, name in whole + [(re.escape(part), name) for part, name in parts]:
        found = re.compile(rf"\b{pattern}\b", re.IGNORECASE)
        if pattern and found.search(text):
            text = found.sub(placeholder("NAME", " ".join(name.lower().split())), text)
    return text


def duplicate_key(text: str) -> str:
    """What two copies of one request share, after redaction: lower case, every character that is not a letter, a
    digit, a hyphen or a square bracket as a space, and runs of spaces as one, trimmed. Placeholders keep their numbers,
    so the same request from two different people ("[PHONE-1]" and "[PHONE-2]") is not a copy.
    """
    return " ".join(re.sub(r"[^0-9a-z\[\]-]", " ", text.casefold()).split())


def candidates(requests: list[Request], names: list[str]) -> list[Candidate]:
    """One Candidate per request, in order, redacted with one shared `seen`, leaving out any request whose
    duplicate_key an earlier kept request has. Its tags are ["channel:<channel>"] and its source is the request id.
    """
    seen: dict[str, str] = {}
    keys: set[str] = set()
    kept = []
    for request in requests:
        text = redact(request.text, names, seen)
        key = duplicate_key(text)
        if key in keys:
            continue
        keys.add(key)
        kept.append(
            Candidate(source=request.id, received=request.received, tags=[f"channel:{request.channel}"], text=text)
        )
    return kept


if __name__ == "__main__":
    for candidate in candidates(load_requests(), load_names()):
        print(f"{candidate.source} {candidate.tags[0]:18} {candidate.text}")
