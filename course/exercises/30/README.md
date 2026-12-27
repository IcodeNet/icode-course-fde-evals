# The eval as a pytest suite

## Concept

Modules 1 and 2 give acme-logistics a trusted golden set, metrics for every field, and a judge that counts only where the planners' marks show it is safe. Step 0.2's first finding is still open: the team's 92% was measured on commit `3f2a1c0`, and the release is commit `9b7e4d2`. An eval run by hand, in a notebook, describes whichever commit it happened to run on.

This module runs the eval on every change, automatically, and blocks the changes that make the system worse. The first piece is to make the eval an ordinary test suite, so that the same tool that already runs on every pull request, pytest, runs it too, and to make every case's result a file that the next steps can compare.

[Lesson 13 of LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/13/README.md) runs an eval in pytest with a bar, and [course 1's step 3.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/30/README.md) teaches fixtures and parametrised tests. This step uses both and adds what a gate needs: one test per golden case with its slices, and a plugin that records every result, however a session that has started ends.

## Theory

**One test per case.** `eval_suite.py` (written for you) parametrises one test over the golden set: `case_params` gives each case its own `pytest.param`, with the case id as the test id, so a failure reads `test_case[BR-005]` in the CI log. A case with no recorded output is still a param, and fails: step 1.1's rule, a missing output is never a gap.

**Slices as a mark.** Each param carries `pytest.mark.slice("channel:email", ...)` with the case's tags. pytest needs a mark to be registered, so `pytest.ini` declares it ([pytest: registering marks](https://docs.pytest.org/en/stable/how-to/mark.html#registering-marks)). The mark's tags travel with each test to plugins, so a report can group results by slice. The mark does not select a slice on the command line: `-m slice` selects every marked test. To run some cases, use `-k`, which selects tests whose name or id contains a word, such as `-k "BR-003 or BR-005"`.

**Failure messages a reviewer can act on.** `failures` returns one line per problem: `outcome: expected hand-over, got booked`, or `window: expected … to …, got … to …`. The test asserts the list is empty, so pytest prints the problems in the CI log. "assert False" tells a reviewer nothing.

**A failed case is not a broken eval.** pytest's own report says passed, failed or skipped, with more for tests marked as expected failures. A gate needs one more distinction. A case whose check fails (an `AssertionError`, or `pytest.fail("...")`, pytest's way of failing a check in words) is a verdict on the booking reader: **failed**. A case whose test raises anything else, a `KeyError` in the eval's own code or a fixture that cannot load the data, says nothing about the reader: it is an **error**, and the eval itself needs fixing. A clean-up that fails after the test (a teardown error) is an **error** too, whatever the test itself did. Mixing the two lets a broken eval look like a worse system, or hides a worse system behind "the tests crashed".

**Expected failures.** pytest lets a test be marked as one that is expected to fail (`@pytest.mark.xfail`, or `pytest.xfail()` inside it). The recorder keeps such results apart: **xfailed** when it failed as expected, **xpassed** when it passed anyway, and **failed** when the mark is strict and it passed, because strict means "an unexpected pass is a failure". A golden-set suite should not need these marks: a known failure is a failure, or a quarantine entry in step 3.3. Step 3.2 counts only **passed** as a pass.

**A plugin that writes the results.** pytest calls hooks on any object passed in `plugins=[...]` ([pytest: writing hook functions](https://docs.pytest.org/en/stable/how-to/writing_hook_functions.html)). `Recorder` implements two:

- `pytest_runtest_makereport(item, call)` makes the report of each phase of each test: setup, call and teardown. The recorder wraps pytest's own version of the hook (`@pytest.hookimpl(wrapper=True)`): `report = yield` hands over to pytest, then the recorder reads the finished report's `when` (the phase), its outcome, its `wasxfail` (set for an expected failure) and `call.excinfo` (the exception, if one was raised), records a result under the case id, and returns the report unchanged. The case id is the param id, `item.callspec.id`; pytest gives two params with the same id distinct ids (`A0`, `A1`), and a test with no params, or a param id that another test already used, is recorded under its node id, the file and test name pytest prints. A param id can look like a node id, so when another test already holds the node id too, the key is the first of `<node id> (2)`, `<node id> (3)` and so on that is free, kept for that test, so no two tests ever share a key.
- `pytest_sessionfinish(session, exitstatus)` is called once, when the session ends, however its tests went. Writing the file there means failures and errors never lose the results. It is only called once a session has started: a command line pytest cannot read stops the run before that (exit status 4, for example with `PYTEST_ADDOPTS=--not-an-option`) and no file is written. `run_suite` deletes any old results file before the run, so an earlier run's file is never read as this run's, and the gate in step 3.4 treats the missing file as a missing report, and blocks.

The file holds the set version (step 1.4), the commit, pytest's exit status, every case's result sorted by id, and the counts. pytest's exit status is a number: 0 when every test passed, 1 when some failed, 2 when the run was interrupted, 3 for an internal error, 4 for a misused command line and 5 when no test was collected ([pytest: exit codes](https://docs.pytest.org/en/stable/reference/exit-codes.html)). `run_suite` passes `-p no:cacheprovider`, which turns off pytest's cache plugin, so a run in CI writes no `.pytest_cache` folder. Step 3.2 compares two such files.

**This step's cases.** `golden.jsonl` holds step 1.1's eight cases, with their slices, as a small set of its own, `bookings-ci-sample@v1`. A separate version means its results are never compared with the full golden set's, as step 1.4 requires.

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
  Only an AssertionError or pytest.fail from the case's check is a verdict on the system. Anything else means the eval needs fixing,
  and step 3.2 treats an error as not passing, so it cannot hide a regression either.
```

```question
id: why-sessionfinish
prompt: Why does the recorder write its file in pytest_sessionfinish?
options:
  - Because it is the fastest hook
  - Because it runs once when the session ends, however its tests went, so failing and broken cases are written too
  - Because pytest deletes results after each test
answer: Because it runs once when the session ends, however its tests went, so failing and broken cases are written too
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
- `Recorder.pytest_runtest_makereport` wraps pytest's report and records passed, failed, error, skipped, xfailed or xpassed for each case.
- `Recorder.pytest_sessionfinish` writes the results file.

Press **Run tests**. Red at the start is normal. The tests run small suites of their own through your recorder, as well as the booking reader's suite.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/30   # this step's folder: 30 is step 3.1
python main.py
```

It runs the suite, prints pytest's report with four failures and their reasons, and writes `results.json`.

## Recap and next

The eval is now a pytest suite that any CI can run, and every case's result lands in a file, with failures and errors kept apart. **Next:** step 3.2 compares that file with main's, case by case, and decides whether the change is worse.
