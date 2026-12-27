# The eval as a pytest suite

## Concept

Modules 1 and 2 give acme-logistics a trusted golden set, metrics for every field, and a judge that counts only where the planners' marks show it is safe. Step 0.2's first finding is still open: the team's 92% was measured on commit `3f2a1c0`, and the release is commit `9b7e4d2`. An eval run by hand, in a notebook, describes whichever commit it happened to run on.

This module runs the eval on every change, automatically, and blocks the changes that make the system worse. The first piece is to make the eval an ordinary test suite, so that the same tool that already runs on every pull request, pytest, runs it too, and to make every case's result a file that the next steps can compare.

[Lesson 13 of LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/13/README.md) runs an eval in pytest with a bar, and [course 1's step 3.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/30/README.md) teaches fixtures and parametrised tests. This step uses both and adds what a gate needs: one test per golden case with its slices, and a plugin that records every result, however the run ends.

## Theory

**One test per case.** `eval_suite.py` (written for you) parametrises one test over the golden set: `case_params` gives each case its own `pytest.param`, with the case id as the test id, so a failure reads `test_case[BR-005]` in the CI log. A case with no recorded output is still a param, and fails: step 1.1's rule, a missing output is never a gap.

**Slices as a mark.** Each param carries `pytest.mark.slice("channel:email", ...)` with the case's tags. pytest needs a mark to be registered, so `pytest.ini` declares it ([pytest: registering marks](https://docs.pytest.org/en/stable/how-to/mark.html#registering-marks)). The mark's arguments go with each test into reports and plugins, so results can be grouped by slice; the case ids also let a team run one slice's cases with `-k`.

**Failure messages a reviewer can act on.** `failures` returns one line per problem: `outcome: expected hand-over, got booked`, or `window: expected … to …, got … to …`. The test asserts the list is empty, so pytest prints the problems in the CI log. "assert False" tells a reviewer nothing.

**A failed case is not a broken eval.** pytest's own report has passed, failed and skipped. A gate needs one more distinction. A case whose check fails (an `AssertionError`) is a verdict on the booking reader: **failed**. A case whose test raises anything else, a `KeyError` in the eval's own code or a fixture that cannot load the data, says nothing about the reader: it is an **error**, and the eval itself needs fixing. Mixing the two lets a broken eval look like a worse system, or hides a worse system behind "the tests crashed".

**A plugin that writes the results.** pytest calls hooks on any object passed in `plugins=[...]` ([pytest: writing hook functions](https://docs.pytest.org/en/stable/how-to/writing_hook_functions.html)). `Recorder` implements two:

- `pytest_runtest_makereport(item, call)` is called after each phase of each test (setup, call, teardown), with `call.excinfo` holding the exception if one was raised. The recorder keeps a result under the case id, `item.callspec.id`, and returns nothing, so pytest still makes its own report.
- `pytest_sessionfinish(session, exitstatus)` is called once, when the run ends, however it ends. Writing the file there means failures and errors never lose the results.

The file holds the set version (step 1.4), the commit, every case's result sorted by id, and the counts. Step 3.2 compares two such files.

## Check questions

```question
id: failed-or-error
prompt: A test in the eval suite raises KeyError because a case's data is missing a field. How should the gate record it?
options:
  - As failed, because the test did not pass
  - As an error, because the eval itself broke and it says nothing about the booking reader
  - As skipped, because there was nothing to check
answer: As an error, because the eval itself broke and it says nothing about the booking reader
explanation: >-
  Only an AssertionError from the case's check is a verdict on the system. Anything else means the eval needs fixing,
  and step 3.2 treats an error as not passing, so it cannot hide a regression either.
```

```question
id: why-sessionfinish
prompt: Why does the recorder write its file in pytest_sessionfinish?
options:
  - Because it is the fastest hook
  - Because it runs once when the run ends, however it ends, so failing and broken cases are written too
  - Because pytest deletes results after each test
answer: Because it runs once when the run ends, however it ends, so failing and broken cases are written too
explanation: >-
  A gate needs every case's result, most of all when cases fail. Writing at the end of the session keeps them all in
  one file, which step 3.2 compares with main's.
```

```question
id: missing-output-param
prompt: The booking reader recorded no output for BR-006. What does case_params do with BR-006?
options:
  - Leaves it out, because there is nothing to test
  - Makes it a param with output None, so its test fails with "no output was recorded"
  - Marks it skipped
answer: Makes it a param with output None, so its test fails with "no output was recorded"
explanation: >-
  Leaving it out would raise the pass rate exactly when the system is worse. A missing output is a failure, as in
  step 1.1.
```

```question
id: why-one-test-per-case
prompt: In your own words, why is each golden case its own test rather than one test that loops over all the cases?
answer: >-
  One test per case reports each case by id, passed or failed with its own message, and keeps going after a failure.
  A single looping test stops at the first failure and reports one result, so the gate cannot compare case by case.
explanation: >-
  Step 3.2 compares runs case by case; that needs one result per case, which parametrised tests give.
```

## Hands-on

`main.py` holds `Booking`, `Case` and `Output`, `load_suite`, `normalise_postcode` from step 1.1, and `run_suite`. `eval_suite.py` is the suite. Write four pieces, and read `test_main.py` first:

- `case_params(cases, outputs)` returns one `pytest.param` per case, with its id and its slice mark.
- `failures(case, output)` returns why an output fails its case.
- `Recorder.pytest_runtest_makereport` records passed, failed, error or skipped for each case.
- `Recorder.pytest_sessionfinish` writes the results file.

Press **Run tests**. Red at the start is normal. The tests run small suites of their own through your recorder, as well as the booking reader's suite.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/30   # this step's folder: 30 is step 3.1
python main.py
```

It runs the suite, prints pytest's report with three failures and their reasons, and writes `results.json`.

## Recap and next

The eval is now a pytest suite that any CI can run, and every case's result lands in a file, with failures and errors kept apart. **Next:** step 3.2 compares that file with main's, case by case, and decides whether the change is worse.
