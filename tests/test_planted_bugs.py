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
    (
        "10",
        "postcodes are compared without normalising",
        "and normalise_postcode(output.postcode) == wanted",
        "and output.postcode == expected.postcode",
    ),
    ("10", "a partial postcode is matched", "    if not POSTCODE.fullmatch(joined):\n        return None\n", ""),
    (
        "10",
        "windows are compared as text",
        "and output.window_start == expected.window_start",
        "and str(output.window_start) == str(expected.window_start).replace('+00:00', 'Z')",
    ),
    ("10", "a hand-over is measured on the postcode", '    if expected.outcome == "booked":\n', "    if True:\n"),
    (
        "10",
        "a missing output is skipped",
        "            output = by_case.get(case.id)\n",
        "            output = by_case.get(case.id)\n            if output is None:\n                continue\n",
    ),
    ("12", "a booking with no postcode loads", 'if not (postcode or "").strip():', "if postcode is None and False:"),
    ("12", "a window ending at its start loads", "elif end <= start:", "elif end < start:"),
    (
        "12",
        "blank lines shift the numbering",
        "    for number, line in enumerate(text.splitlines(), start=1):\n"
        "        if not line.strip():\n            continue\n",
        "    lines = [line for line in text.splitlines() if line.strip()]\n"
        "    for number, line in enumerate(lines, start=1):\n",
    ),
    (
        "12",
        "a duplicate replaces the first",
        "        if case.id in seen:\n"
        '            errors.append(f"line {number}: duplicate id {case.id}")\n'
        "            continue\n",
        "",
    ),
    (
        "12",
        "a case for another criterion counts as coverage",
        "serving = [case for case in cases if criterion in case.criteria]",
        "serving = list(cases)",
    ),
    (
        "14",
        "+44 and 07 numbers get two placeholders",
        'return placeholder("PHONE", "0" + digits[2:] if digits.startswith("44") else digits)',
        'return placeholder("PHONE", digits)',
    ),
    (
        "14",
        "a name is matched inside another word",
        'pattern = re.compile(rf"\\b{re.escape(name)}\\b", re.IGNORECASE)',
        "pattern = re.compile(re.escape(name), re.IGNORECASE)",
    ),
    (
        "14",
        "placeholders are numbered across kinds",
        'count = sum(1 for known in seen if known.startswith(f"{kind}:"))',
        "count = len(seen)",
    ),
    (
        "14",
        "names are matched shortest first",
        "    for name in sorted(names, key=len, reverse=True):\n",
        "    for name in sorted(names, key=len):\n",
    ),
    ("14", "copies are kept", "        if key in keys:\n            continue\n", ""),
    (
        "14",
        "duplicates are found before redaction",
        "        key = duplicate_key(text)\n",
        "        key = duplicate_key(request.text)\n",
    ),
    (
        "16",
        "the hash depends on the order of the cases",
        'ordered = sorted(cases, key=lambda case: str(case["id"]))',
        "ordered = cases",
    ),
    (
        "16",
        "the hash depends on the order of the keys",
        "lines = [json.dumps(case, sort_keys=True,",
        "lines = [json.dumps(case, sort_keys=False,",
    ),
    (
        "16",
        "text outside ASCII is escaped",
        'separators=(",", ":"), ensure_ascii=False)',
        'separators=(",", ":"), ensure_ascii=True)',
    ),
    (
        "16",
        "leaks are checked against one prompt version only",
        "        for version in sorted(prompts):\n",
        "        for version in sorted(prompts)[-1:]:\n",
    ),
    (
        "16",
        "an edited set is compared under its old name",
        "    if baseline.set_hash != candidate.set_hash:\n",
        "    if False:\n",
    ),
    (
        "18",
        "the normal interval is used",
        "    half = z / denominator * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))\n",
        "    half = z * math.sqrt(p * (1 - p) / n)\n    centre = p\n",
    ),
    (
        "18",
        "the ends are left to rounding on perfect and empty runs",
        "    low = 0.0 if passed == 0 else max(0.0, centre - half)\n"
        "    high = 1.0 if passed == cases else min(1.0, centre + half)\n",
        "    low, high = max(0.0, centre - half), min(1.0, centre + half)\n",
    ),
    ("18", "met is decided on the point score", "    if low >= bar:\n", "    if passed / cases >= bar:\n"),
    (
        "18",
        "a bar of 1 is met by a perfect run",
        'return "not met" if passed < cases else "not shown"',
        'return "not met" if passed < cases else "met"',
    ),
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
