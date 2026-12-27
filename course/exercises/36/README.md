# The gate in GitHub Actions, and who may move the bar

## Concept

Steps 3.1 to 3.3 have every piece of a gate: a suite that writes each case's result, a comparison with main that says pass, block or inconclusive, and a quarantine list for flaky cases. None of it stops a bad change yet, because nothing runs it on a pull request, and nothing stops the easiest way around a gate: lowering the bar in the same pull request as the change it would have caught.

This step puts the gate into a GitHub Actions workflow and decides who may change the bar. [Langfuse 101, lesson 13](https://github.com/IcodeNet/langfuse-101/tree/main/13-ci-validation-gating) shows a gate built on Langfuse experiments, and [course 1's step 6.8](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/67/README.md) writes a CI workflow; this gate needs no service at all, and runs on the recorded outputs.

## Theory

**The workflow.** `eval-gate.yml` (beside `main.py`, to read) is the gate as a GitHub Actions workflow ([GitHub: workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). It runs on every pull request and on every push to main, with read-only permissions, in this order:

1. Run step 3.1's suite on the recorded outputs. A failing case does not stop the job here; the decision comes from the report.
2. Download the baseline: `results.json` from the last successful run on the branch the pull request merges into.
3. Decide, as steps 3.2 and 3.3 do, and write `report.json`.
4. Write the job summary and exit with this step's code.
5. On main only, keep `results.json` as the next baseline.

**The baseline comes from the base branch.** On a pull request, GitHub's event says which branch it merges into (`pull_request.base.ref`, usually main) and which branch it comes from (`head`). The baseline is always the base: results from the pull request's own branch already include the change, so they always agree with it. A push to main compares with main's previous run; a push to any other branch has no baseline, and the gate refuses rather than guessing.

**The exit code is the gate.** A job that exits 1 fails, and a branch rule that requires the job blocks the merge. `gate_exit` returns 1 for a block, 0 for a pass, and 0 for inconclusive, with a line saying a person decides. A missing report means the eval did not run at all, and returns 1: a gate that passes when its own evidence is missing is not a gate. The decision and its reasons go into `$GITHUB_STEP_SUMMARY`, a file GitHub shows on the run's page ([GitHub: adding a job summary](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary)); other steps write to it too, so the gate appends.

**Who may move the bar.** The bars, the quarantine list and the golden sets decide what "worse" means. A `CODEOWNERS` file names who must approve a change to each path; with branch protection turned on, GitHub asks those owners to review ([GitHub: about code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)). Here `/gate/` belongs to the customer's operations owners or the team's leads, and the golden sets to the operations owners only: the customer's own experts decide what counts as right. In `CODEOWNERS` the last matching line wins, so the specific lines come after the general one.

**Not in the same pull request.** Even with an owner's approval, a pull request that lowers a bar and changes the booking reader together hides the regression the bar was there to catch: the gate runs against the new bar. `bar_change_problems` refuses that mix, and asks for the bar change in its own pull request, where the owner sees it alone.

## Check questions

```question
id: base-not-head
prompt: Why does the workflow take the baseline from the branch the pull request merges into, not from the pull request's own branch?
options:
  - Because the pull request's branch has no results
  - Because results from the pull request's branch already include the change, so comparing with them always agrees with the change
  - Because main is faster to download
answer: Because results from the pull request's branch already include the change, so comparing with them always agrees with the change
explanation: >-
  A baseline must describe the system before the change. The base branch's last successful run does.
```

```question
id: missing-report
prompt: The eval step crashed and wrote no report. What should the gate's exit code be?
options:
  - 0, because no regression was found
  - 1, because a missing report means the eval did not run, and a missing check is never a pass
answer: 1, because a missing report means the eval did not run, and a missing check is never a pass
explanation: >-
  The same rule as a missing output in step 1.1: what was not measured cannot count as good.
```

```question
id: bar-with-code
prompt: A pull request lowers the postcode bar from 98% to 95% and edits the booking reader's prompt. The operations owner approves it. Why is it still refused?
options:
  - Because 95% is too low
  - Because the gate then judges the new prompt against the lowered bar, hiding any regression the old bar would have caught
  - Because only one file may change per pull request
answer: Because the gate then judges the new prompt against the lowered bar, hiding any regression the old bar would have caught
explanation: >-
  In its own pull request, the bar change is seen and judged on its own. Then the prompt change meets whichever bar
  was agreed.
```

```question
id: golden-owners
prompt: In your own words, why are the golden sets owned by the customer's operations owners and not only by the engineering team?
answer: >-
  The golden set says what the right answer is for each case. That is the customer's judgement, not the engineers'.
  If the team that changes the system could also change the answers it is marked against, a gate would mark the team's
  own homework.
explanation: >-
  Module 7 writes this into the eval spec: who owns each criterion, set and bar, and how a change is agreed.
```

## Hands-on

`main.py` holds `PROTECTED` and `owners_of`. `eval-gate.yml` is the workflow and `CODEOWNERS` the owners file. Write three functions, and read `test_main.py` first:

- `baseline_branch(event_name, event)` returns the branch whose last run is the baseline.
- `gate_exit(report, summary)` appends the job summary and returns 0 or 1.
- `bar_change_problems(changed, approvals, codeowners)` returns why a pull request that touches the bar may not merge yet.

Press **Run tests**. Red at the start is normal. A few tests pass from the start: they check the given workflow and `owners_of`.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/36   # this step's folder: 36 is step 3.4
python main.py
```

It names main as the baseline for a pull request, and refuses a pull request that lowers the bar beside a prompt change without an owner's approval.

## Recap and next

The gate now runs on every pull request, blocks with its reasons in the job summary, and the bar can only move with its owner's approval and on its own. **Next:** the recap of Module 3. Then Module 4 follows the booking reader into production, with a trace of every request.
