"""The booking reader's eval as a pytest suite: one test per golden case, marked with its slices. Given.

Run it through main.py's run_suite, which adds the Recorder plugin. pytest.ini registers the slice mark. The file's
name does not start with test_, so the step's own tests do not collect it.
"""

import pytest

from main import Case, Output, case_params, failures, load_suite

CASES, OUTPUTS = load_suite()


@pytest.mark.parametrize(("case", "output"), case_params(CASES, OUTPUTS))
def test_case(case: Case, output: Output | None) -> None:
    problems = failures(case, output)
    assert not problems, "; ".join(problems)
