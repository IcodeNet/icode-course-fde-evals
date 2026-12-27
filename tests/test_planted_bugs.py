"""Each lesson's tests catch the mistakes a learner is likely to make.

Every case copies a step's solution, plants one bug in its main.py, runs the step's own tests on the copy and expects
them to fail. A planted bug that the tests do not catch is a gap in the specification.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EXERCISES = Path(__file__).resolve().parents[1] / "course" / "exercises"

# (step, what the bug is, text in the solution's main.py, the text that replaces it)
PLANTED = [
    (
        "01",
        "the bar is multiplied as a float and rounded up",
        "    exact = Fraction(str(bar)) * cases\n    whole = exact.numerator // exact.denominator\n"
        "    return whole if whole == exact else whole + 1\n",
        "    import math\n\n    return math.ceil(bar * cases)\n",
    ),
    (
        "01",
        "the allowed failures are rounded down as a float",
        "    exact = Fraction(str(bar)) * cases\n    whole = exact.numerator // exact.denominator\n"
        "    return whole if whole == exact else whole + 1\n",
        "    import math\n\n    return cases - math.floor(cases * (1 - bar))\n",
    ),
    ("01", "a metric of only spaces counts", 'if not (criterion.metric or "").strip():', "if not criterion.metric:"),
    (
        "01",
        "a golden set without a version passes",
        "if not set_name.strip() or not version.strip():",
        "if not set_name.strip():",
    ),
    ("01", "a bar of 0 is accepted", "if bar is None or not 0 < bar <= 1:", "if bar is None or not 0 <= bar <= 1:"),
    (
        "01",
        "a bar of 1 is reported as allowing no failures",
        "and bar < 1 and passes_needed(cases, bar) == cases:",
        "and passes_needed(cases, bar) == cases:",
    ),
    (
        "01",
        "the size check runs against a missing bar",
        "    if cases is not None and bar is not None and bar < 1",
        "    if cases is not None and (bar or 0.98) < 1",
    ),
    ("02", "texts are compared without normalising", "if normalise(case.text) in shown]", "if case.text in shown]"),
    (
        "02",
        "an unlabelled verdict counts as lenient",
        'verdict.judge == "pass" and verdict.person == "fail"',
        'verdict.judge == "pass" and verdict.person != "pass"',
    ),
    (
        "02",
        "a harsh fail counts as lenient",
        'verdict.judge == "pass" and verdict.person == "fail"',
        "verdict.judge != verdict.person and verdict.person is not None",
    ),
    ("02", "a slice exactly at the minimum is dropped", "if share >= min_share]", "if share > min_share]"),
    ("02", "covered slices are reported too", "if tag not in covered]", "]"),
    ("02", "slices are sorted by name only", "key=lambda item: (-item[1], item[0])", "key=lambda item: item[0]"),
    ("02", "no requests divides by zero", "    if requests <= 0:\n        return []\n", ""),
]


@pytest.mark.parametrize(("step", "bug", "old", "new"), PLANTED, ids=[f"{step}: {bug}" for step, bug, _, _ in PLANTED])
def test_the_steps_tests_catch_the_planted_bug(step, bug, old, new, tmp_path):
    copy = tmp_path / step
    shutil.copytree(EXERCISES / step / "solution", copy, ignore=shutil.ignore_patterns("__pycache__", ".*"))
    source = (copy / "main.py").read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the text to replace is not in the solution once: {old!r}"
    (copy / "main.py").write_text(source.replace(old, new), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=copy,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 1, f"{step}: the tests pass with the bug '{bug}':\n{result.stdout[-2000:]}"
