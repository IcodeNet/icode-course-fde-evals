"""Step 0.2: the team says the booking reader scores 92%. Is that evidence that it can be released?

acme-logistics' booking reader turns a customer's delivery request into a booking. The team ran it on a golden set and
reports 11 of 12 cases passed. This step checks the claim against what the files beside it hold: the golden set, the
prompt, the judge's verdicts next to a person's, and a week of live traffic. Every file is invented and recorded, so
nothing calls a model. Run it with `python main.py`.
"""

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# The commit that is about to be released. The report says which commit it measured.
CURRENT_COMMIT = "9b7e4d2"
# A live slice at least this share of the week's requests needs golden cases of its own.
MIN_SHARE = 0.02


class Case(BaseModel):
    """One golden case: a customer's request and its tags, such as "channel:email". Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str
    tags: list[str]


class Verdict(BaseModel):
    """The judge's verdict on one reply, and a person's, when a person has looked at it. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    judge: Literal["pass", "fail"]
    person: Literal["pass", "fail"] | None


class Report(BaseModel):
    """What the team's eval run says about itself. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    golden_set: str
    prompt_version: str
    commit: str
    cases: int
    passed: int
    judge: str


def load_golden(path: Path = HERE / "golden.jsonl") -> list[Case]:
    """The golden set, one JSON object per line. Given: nothing to write."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Case.model_validate_json(line) for line in lines if line.strip()]


def load_examples(path: Path = HERE / "prompt.json") -> list[str]:
    """The worked examples that the prompt shows the model. Given: nothing to write."""
    return list(json.loads(path.read_text(encoding="utf-8"))["examples"])


def load_verdicts(path: Path = HERE / "verdicts.json") -> list[Verdict]:
    """The judge's verdicts, with a person's label where there is one. Given: nothing to write."""
    return [Verdict.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def load_live(path: Path = HERE / "live.json") -> tuple[int, dict[str, int]]:
    """A week of live traffic: the number of requests, and how many carried each tag. Given: nothing to write."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return int(data["requests"]), {str(tag): int(count) for tag, count in data["tags"].items()}


def load_report(path: Path = HERE / "report.json") -> Report:
    """The team's report. Given: nothing to write."""
    return Report.model_validate_json(path.read_text(encoding="utf-8"))


def normalise(text: str) -> str:
    """Text as a comparison sees it: lower case, one space between words, no full stop, ! or ? at the end. Given."""
    return re.sub(r"\s+", " ", text).strip().rstrip(".!?").strip().casefold()


def leaked_cases(golden: list[Case], examples: list[str]) -> list[str]:
    """The ids of golden cases whose text is also one of the prompt's examples, after `normalise`, in golden order.

    A case the prompt already shows the model measures whether it can copy, not whether it can read a new request.
    """
    shown = {normalise(example) for example in examples}
    return [case.id for case in golden if normalise(case.text) in shown]


def lenient_passes(verdicts: list[Verdict]) -> list[str]:
    """The ids, in the order given, where the judge said pass and a person said fail.

    A verdict that no person has labelled (person is None) says nothing about the judge either way, so skip it.
    """
    return [verdict.id for verdict in verdicts if verdict.judge == "pass" and verdict.person == "fail"]


def unseen_slices(
    golden: list[Case], requests: int, live: dict[str, int], min_share: float = MIN_SHARE
) -> list[tuple[str, float]]:
    """Live tags with no golden case, that carry at least `min_share` of the week's requests, as (tag, share).

    The share is count / requests. Sort the biggest share first, and tags with the same share by name. With no
    requests there is no share to measure: return an empty list.
    """
    if requests <= 0:
        return []
    covered = {tag for case in golden for tag in case.tags}
    found = [(tag, count / requests) for tag, count in live.items() if tag not in covered]
    return sorted([(tag, share) for tag, share in found if share >= min_share], key=lambda item: (-item[1], item[0]))


def audit(
    report: Report,
    golden: list[Case],
    examples: list[str],
    verdicts: list[Verdict],
    requests: int,
    live: dict[str, int],
    current_commit: str = CURRENT_COMMIT,
) -> list[str]:
    """Every reason the report's score is not yet evidence for this release. Given: it uses your three functions."""
    findings = []
    if report.commit != current_commit:
        findings.append(
            f"Measured on commit {report.commit}, and the release is commit {current_commit}: run the eval on the"
            " commit you release (Module 3)."
        )
    leaked = leaked_cases(golden, examples)
    if leaked:
        findings.append(
            f"{len(leaked)} of {len(golden)} golden cases are also examples in the prompt ({', '.join(leaked)}):"
            " the score counts answers the prompt already holds (Module 1)."
        )
    lenient = lenient_passes(verdicts)
    if lenient:
        findings.append(
            f"The judge passed {len(lenient)} replies that a person failed ({', '.join(lenient)}): its passes are"
            " not evidence until it is checked (Module 2)."
        )
    for tag, share in unseen_slices(golden, requests, live):
        findings.append(f"{tag} is {share:.1%} of live requests and has no golden case (Modules 1, 5 and 6).")
    return findings


if __name__ == "__main__":
    report = load_report()
    requests, live = load_live()
    print(f"The report: {report.passed} of {report.cases} cases passed ({report.passed / report.cases:.0%}).")
    findings = audit(report, load_golden(), load_examples(), load_verdicts(), requests, live)
    for line in findings or ["No reason found to doubt the score."]:
        print(f"- {line}")
