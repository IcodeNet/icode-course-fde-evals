"""Step 1.4: give the golden set a version that changes whenever its content changes, check it against every prompt
version, and refuse to compare scores measured on different sets.

golden.jsonl is acme-logistics' golden set, prompts.json the worked examples in each version of the booking reader's
prompt, and scores.json the results of four eval runs. All are invented. Run it with `python main.py`.
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent


class Score(BaseModel):
    """One eval run's result, with the golden set it was measured on. Given: nothing to write."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    run: str
    set_version: str
    set_hash: str
    passed: int
    cases: int


class SetMismatch(ValueError):
    """Two scores were measured on different golden sets, so their difference means nothing. Given."""


def load_cases(path: Path = HERE / "golden.jsonl") -> list[dict[str, Any]]:
    """The golden set as plain dictionaries, one per line. Given: nothing to write."""
    lines = path.read_text(encoding="utf-8").splitlines()
    return [dict(json.loads(line)) for line in lines if line.strip()]


def load_prompts(path: Path = HERE / "prompts.json") -> dict[str, list[str]]:
    """Each prompt version's worked examples. Given: nothing to write."""
    data = json.loads(path.read_text(encoding="utf-8"))
    return {str(version): [str(example) for example in examples] for version, examples in data.items()}


def load_scores(path: Path = HERE / "scores.json") -> list[Score]:
    """The eval runs. Given: nothing to write."""
    return [Score.model_validate(item) for item in json.loads(path.read_text(encoding="utf-8"))]


def normalise(text: str) -> str:
    """Text as a leak check sees it: lower case, every character that is not a letter or digit as a space, and runs
    of spaces as one, trimmed. Given: nothing to write."""
    return " ".join(re.sub(r"[^0-9a-z]", " ", text.casefold()).split())


def set_hash(cases: list[dict[str, Any]]) -> str:
    """The first 12 hex characters of the SHA-256 of the set's content, the same whatever order the cases are in.

    Sort the cases by "id". Write each as canonical JSON, json.dumps(case, sort_keys=True, separators=(",", ":"),
    ensure_ascii=False), join them with "\\n", encode as UTF-8, and hash. Any change to any case changes the hash;
    moving cases around, or the spacing of the file, does not.
    """
    ordered = sorted(cases, key=lambda case: str(case["id"]))
    lines = [json.dumps(case, sort_keys=True, separators=(",", ":"), ensure_ascii=False) for case in ordered]
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()[:12]


def leaks(cases: list[dict[str, Any]], prompts: dict[str, list[str]]) -> list[str]:
    """Every case whose text, after `normalise`, is a worked example in a prompt version, as
    "<case id> is an example in <prompt version>". Cases in the set's order; for each case, prompt versions sorted.
    """
    found = []
    for case in cases:
        text = normalise(str(case["text"]))
        for version in sorted(prompts):
            if text in {normalise(example) for example in prompts[version]}:
                found.append(f"{case['id']} is an example in {version}")
    return found


def compare(baseline: Score, candidate: Score) -> int:
    """How many more cases the candidate passed than the baseline, when both were measured on the same set.

    - Different set versions: raise SetMismatch("Measured on <baseline version> and <candidate version>: not the
      same golden set.")
    - The same version with different hashes: raise SetMismatch("<version> has two contents (<baseline hash> and
      <candidate hash>): give the edited set a new version.")
    """
    if baseline.set_version != candidate.set_version:
        raise SetMismatch(f"Measured on {baseline.set_version} and {candidate.set_version}: not the same golden set.")
    if baseline.set_hash != candidate.set_hash:
        raise SetMismatch(
            f"{baseline.set_version} has two contents ({baseline.set_hash} and {candidate.set_hash}):"
            " give the edited set a new version."
        )
    return candidate.passed - baseline.passed


if __name__ == "__main__":
    cases = load_cases()
    print(f"golden.jsonl: {len(cases)} cases, hash {set_hash(cases)}")
    for line in leaks(cases, load_prompts()) or ["No case is a worked example in any prompt."]:
        print(f"leak     {line}")
    baseline, *others = load_scores()
    for score in others:
        try:
            difference = compare(baseline, score)
            unit = "case" if abs(difference) == 1 else "cases"
            print(f"{score.run}: {difference:+d} {unit} against {baseline.run}")
        except SetMismatch as error:
            print(f"{score.run}: {error}")
