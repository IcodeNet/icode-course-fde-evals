"""Step 3.1: the booking reader's eval as a pytest suite, with a plugin that writes every case's result to a file.

eval_suite.py, beside this file, is the suite: one test per golden case, tagged with the case's slices. golden.jsonl
holds step 1.1's eight cases, with their slices, as a small set of its own, and the booking reader's answers are
recorded in outputs.jsonl, so nothing calls a model. Run it with `python main.py`: it runs the suite and writes
results.json.
"""

import json
import re
from collections.abc import Generator
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

import pytest
from _pytest.mark.structures import ParameterSet
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
# The eight cases of step 1.1, kept as a small set with its own version so its results are never compared with the
# full golden set's (step 1.4).
SET_VERSION = "bookings-ci-sample@v1"
COMMIT = "9b7e4d2"
Result = Literal["passed", "failed", "error", "skipped", "xfailed", "xpassed"]
RESULTS: tuple[Result, ...] = ("passed", "failed", "error", "skipped", "xfailed", "xpassed")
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
    as the test's id, and one mark, pytest.mark.slice, carrying every tag of the case as metadata that plugins and
    reports can read to group results by slice. A missing output is a param too: step 1.1's rule, a missing output is a
    failure, never a gap."""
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
        self.nodes: dict[str, str] = {}

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_makereport(
        self, item: pytest.Item, call: pytest.CallInfo[None]
    ) -> Generator[None, pytest.TestReport, pytest.TestReport]:
        """Wrap pytest's own report for each phase of each test, record a result under the case id, and return the
        report unchanged.

        The case id is the param id (item.callspec.id), or the test's node id (item.nodeid) when it has no params or
        when another test already holds that id. If another test holds the node id too (a param id can look like a
        node id), it is the first of "<node id> (2)", "<node id> (3)", ... that no other test holds, and the key is
        kept for this test, so no two tests ever share a key.
        Read `report = yield`, then, using report.when,
        report.outcome, getattr(report, "wasxfail", None) and call.excinfo:

        - "setup": a failure is "error"; a skip is "xfailed" when wasxfail is set, otherwise "skipped".
        - "call": a pass is "xpassed" when wasxfail is set (an xfail test that passed), otherwise "passed"; a skip is
          "xfailed" when wasxfail is set (an expected failure, or pytest.xfail()), otherwise "skipped"; a failure is
          "failed" when there is no exception (a strict xfail that passed) or the exception is an AssertionError or
          pytest.fail's (a check that failed), and "error" for any other exception (the eval itself broke).
        - "teardown": a failure is "error", whatever the earlier phases recorded; a pass changes nothing.
        """
        report: pytest.TestReport = yield
        callspec = getattr(item, "callspec", None)
        case_id = callspec.id if callspec is not None else item.nodeid
        if self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:
            case_id = item.nodeid
            number = 2
            while self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:
                case_id = f"{item.nodeid} ({number})"
                number += 1
        xfail = getattr(report, "wasxfail", None) is not None
        excinfo = call.excinfo
        if report.when == "setup":
            if report.failed:
                self.results[case_id] = "error"
            elif report.skipped:
                self.results[case_id] = "xfailed" if xfail else "skipped"
        elif report.when == "call":
            if report.passed:
                self.results[case_id] = "xpassed" if xfail else "passed"
            elif report.skipped:
                self.results[case_id] = "xfailed" if xfail else "skipped"
            elif excinfo is None or excinfo.errisinstance((AssertionError, pytest.fail.Exception)):
                self.results[case_id] = "failed"
            else:
                self.results[case_id] = "error"
        elif report.failed:
            self.results[case_id] = "error"
        return report

    def pytest_sessionfinish(self, session: pytest.Session, exitstatus: int) -> None:
        """Write the file however the session ended, failures and errors included. pytest calls this once a session
        has started; a command line it cannot read (exit status 4) stops it before that, and no file is written:
        {"set_version": ..., "commit": ..., "exitstatus": pytest's exit code as a number,
         "results": {case id: result, sorted by id}, "counts": {each of RESULTS: how many}},
        as JSON with an indent of 2."""
        counts = {name: sum(result == name for result in self.results.values()) for name in RESULTS}
        document: dict[str, Any] = {
            "set_version": self.set_version,
            "commit": self.commit,
            "exitstatus": int(exitstatus),
            "results": dict(sorted(self.results.items())),
            "counts": counts,
        }
        self.path.write_text(json.dumps(document, indent=2) + "\n", encoding="utf-8")


def run_suite(suite: Path, results: Path) -> int:
    """Run one suite file with a Recorder, quietly and with no cache, and return pytest's exit code. Given.
    It deletes any old results file first, so a run that writes none (exit status 4) leaves no file to misread."""
    results.unlink(missing_ok=True)
    return int(pytest.main(["-q", "-p", "no:cacheprovider", str(suite)], plugins=[Recorder(results)]))


if __name__ == "__main__":
    code = run_suite(HERE / "eval_suite.py", HERE / "results.json")
    if (HERE / "results.json").exists():
        print(f"pytest exit code {code}; results in results.json")
        print(json.dumps(json.loads((HERE / "results.json").read_text(encoding="utf-8"))["counts"]))
    else:
        print(f"pytest exit code {code}; no results file: the session never started, so the gate blocks")
