"""Step 1.3: turn a week of real requests into candidate golden cases, with people's details taken out.

requests.jsonl is an export of acme-logistics' live requests, and contacts.json lists the customer contacts' names
from its customer records. Both are invented. A candidate keeps where it came from, so a planner can label it and an
auditor can trace it, and keeps no name, phone number or email address. Run it with `python main.py`.
"""

import json
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
# A UK mobile number, written 07700 900123, 07700900123, 07700 900 123 or +44 7700 900123.
PHONE = re.compile(r"(?:\+44\s?7\d{3}|\b07\d{3})\s?\d{3}\s?\d{3}\b")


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


def redact(text: str, names: list[str], seen: dict[str, str]) -> str:
    """`text` with every email address, UK mobile number and contact name replaced by a placeholder.

    - Replace email addresses first (EMAIL), then phone numbers (PHONE), then each name in `names` as a whole word,
      ignoring case, longest name first, so "Sam Okafor" is replaced before a shorter name such as "Sam".
    - Placeholders are "[EMAIL-1]", "[PHONE-1]", "[NAME-1]": numbered per kind, in the order each value is first met.
    - `seen` maps a value to its placeholder and is shared across a batch, so the same person gets the same
      placeholder in every request. Add new values to it. Key each value by kind and its normal form: an email in
      lower case, a phone number as its digits with a leading 44 written as 0, a name in lower case. So
      "+44 7700 900789" and "07700 900 789" are the same number.
    """

    def placeholder(kind: str, value: str) -> str:
        key = f"{kind}:{value}"
        if key not in seen:
            count = sum(1 for known in seen if known.startswith(f"{kind}:"))
            seen[key] = f"[{kind}-{count + 1}]"
        return seen[key]

    def phone(match: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", match.group())
        return placeholder("PHONE", "0" + digits[2:] if digits.startswith("44") else digits)

    text = EMAIL.sub(lambda match: placeholder("EMAIL", match.group().lower()), text)
    text = PHONE.sub(phone, text)
    for name in sorted(names, key=len, reverse=True):
        pattern = re.compile(rf"\b{re.escape(name)}\b", re.IGNORECASE)
        text = pattern.sub(lambda match: placeholder("NAME", match.group().lower()), text)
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
