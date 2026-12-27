"""Step 3.1: the booking reader's eval as a pytest suite, with a plugin that writes every case's result to a file.

eval_suite.py, beside this file, is the suite: one test per golden case, tagged with the case's slices. The booking
reader's answers are recorded in outputs.jsonl, so nothing calls a model. Run it with `python main.py`: it runs the
suite and writes results.json.
"""

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import pytest
from _pytest.mark.structures import ParameterSet
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
SET_VERSION = "bookings-golden@v2"
COMMIT = "9b7e4d2"
Result = Literal["passed", "failed", "error", "skipped"]
RESULTS: tuple[Result, ...] = ("passed", "failed", "error", "skipped")
POSTCODE = re.compile(r"[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}")


class Booking(BaseModel):
    """What a planner expects, or what the booking reader answered. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal["booked", "hand-over"]
    postcode: str | None
    window_start: datetime | None
    window_end: datetime | None


class Case(BaseModel):
    """One golden case with its slices. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    text: str
    expected: Booking
    tags: list[str]


class Output(Booking):
    """The booking reader's recorded answer to one case. Given."""

    case_id: str


def load_suite() -> tuple[list[Case], dict[str, Output]]:
    """The golden set and the recorded outputs, keyed by case id. Given: nothing to write."""
    cases = [
        Case.model_validate_json(line)
        for line in (HERE / "golden.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    outputs = [
        Output.model_validate_json(line)
        for line in (HERE / "outputs.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return cases, {output.case_id: output for output in outputs}


def normalise_postcode(text: str | None) -> str | None:
    """Step 1.1's postcode, written one way, or None. Given: nothing to write."""
    if text is None:
        return None
    joined = re.sub(r"\s+", "", text).upper()
    return f"{joined[:-3]} {joined[-3:]}" if POSTCODE.fullmatch(joined) else None


def case_params(cases: list[Case], outputs: dict[str, Output]) -> list[ParameterSet]:
    """One pytest.param per case, in order: the case and its output (None when nothing was recorded), with the case id
    as the test's id, and one mark, pytest.mark.slice, carrying every tag of the case, so that `-m` and reports can pick
    slices. A missing output is a param too: step 1.1's rule, a missing output is a failure, never a gap."""
    return [
        pytest.param(case, outputs.get(case.id), id=case.id, marks=[pytest.mark.slice(*case.tags)]) for case in cases
    ]


def failures(case: Case, output: Output | None) -> list[str]:
    """Why the output fails the case, one line per problem, in this order. An empty list means it passes.

    - No output: "no output was recorded" (and nothing else).
    - Outcomes differ: "outcome: expected <expected>, got <actual>" (and nothing else).
    - For an expected booking, postcodes that do not normalise to the same full postcode:
      "postcode: expected <expected>, got <actual as recorded>".
    - For an expected booking, a different start or end: "window: expected <start> to <end>, got <start> to <end>",
      each written with datetime's isoformat().
    """
    if output is None:
        return ["no output was recorded"]
    expected = case.expected
    if output.outcome != expected.outcome:
        return [f"outcome: expected {expected.outcome}, got {output.outcome}"]
    problems = []
    if expected.outcome == "booked":
        wanted = normalise_postcode(expected.postcode)
        if wanted is None or normalise_postcode(output.postcode) != wanted:
            problems.append(f"postcode: expected {expected.postcode}, got {output.postcode}")
        if (output.window_start, output.window_end) != (expected.window_start, expected.window_end):
            problems.append(
                f"window: expected {_iso(expected.window_start)} to {_iso(expected.window_end)},"
                f" got {_iso(output.window_start)} to {_iso(output.window_end)}"
            )
    return problems


def _iso(moment: datetime | None) -> str:
    """A moment as isoformat(), or "none". Given: nothing to write."""
    return moment.isoformat() if moment is not None else "none"


class Recorder:
    """A pytest plugin that keeps every test's result by case id and writes them to a JSON file when the run ends."""

    def __init__(self, path: Path, set_version: str = SET_VERSION, commit: str = COMMIT) -> None:
        self.path = path
        self.set_version = set_version
        self.commit = commit
        self.results: dict[str, Result] = {}

    def pytest_runtest_makereport(self, item: pytest.Item, call: pytest.CallInfo[None]) -> None:
        """Record one test's result under its case id: the param id (item.callspec.id), or the test's name when it has
        no params.

        - In the "call" phase: "passed" with no exception; "skipped" when the exception is pytest.skip.Exception;
          "failed" when it is an AssertionError (the case's check failed); "error" for any other exception (the eval
          itself broke, which is not a verdict on the system).
        - In the "setup" phase, an exception that is not pytest.skip.Exception is "error"; a skip there is "skipped".
        - Return None, so pytest goes on to make its own report.
        """
        callspec = getattr(item, "callspec", None)
        case_id = callspec.id if callspec is not None else item.name
        excinfo = call.excinfo
        if call.when == "setup" and excinfo is not None:
            self.results[case_id] = "skipped" if excinfo.errisinstance(pytest.skip.Exception) else "error"
        elif call.when == "call":
            if excinfo is None:
                self.results[case_id] = "passed"
            elif excinfo.errisinstance(pytest.skip.Exception):
                self.results[case_id] = "skipped"
            elif excinfo.errisinstance(AssertionError):
                self.results[case_id] = "failed"
            else:
                self.results[case_id] = "error"

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        """Write the file however the run ended, failures and errors included:
        {"set_version": ..., "commit": ..., "results": {case id: result, sorted by id},
         "counts": {"passed": n, "failed": n, "error": n, "skipped": n}}, as JSON with an indent of 2."""
        counts = {name: sum(result == name for result in self.results.values()) for name in RESULTS}
        document: dict[str, Any] = {
            "set_version": self.set_version,
            "commit": self.commit,
            "results": dict(sorted(self.results.items())),
            "counts": counts,
        }
        self.path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def run_suite(suite: Path, results: Path) -> int:
    """Run one suite file with a Recorder, quietly and with no cache, and return pytest's exit code. Given."""
    return int(pytest.main(["-q", "-p", "no:cacheprovider", str(suite)], plugins=[Recorder(results)]))


if __name__ == "__main__":
    code = run_suite(HERE / "eval_suite.py", HERE / "results.json")
    print(f"pytest exit code {code}; results in results.json")
    print(json.dumps(json.loads((HERE / "results.json").read_text(encoding="utf-8"))["counts"]))
