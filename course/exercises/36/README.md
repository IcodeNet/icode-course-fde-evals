# The gate in GitHub Actions, and who may move the bar

## Concept

Steps 3.1 to 3.3 have every piece of a gate: a suite that writes each case's result, a comparison with main that says pass, block or inconclusive, and a quarantine list for flaky cases. None of it stops a bad change yet: nothing runs it on a pull request, nobody is named to decide an inconclusive result, and nothing stops the easiest ways around a gate, such as lowering the bar, or editing the eval, in the same pull request as the change it would have caught.

This step puts the gate into a GitHub Actions workflow and decides who may change the bar. [Langfuse 101, lesson 13](https://github.com/IcodeNet/langfuse-101/tree/main/13-ci-validation-gating) shows a gate built on Langfuse experiments, and [course 1's step 6.8](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/67/README.md) writes a CI workflow; this gate needs no service at all, and runs on the recorded outputs.

## Theory

**The workflow.** `eval-gate.yml` (beside `main.py`, to read) is the gate as a GitHub Actions workflow ([GitHub: workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax)). It runs on every pull request into main and on every push to main, with read-only permissions, in this order:

1. Install the pinned packages. `--require-hashes` makes pip install only packages whose hashes are in `requirements.lock`, so nothing else can slip in.
2. On a pull request, check who may move the bar (below), with the check and `CODEOWNERS` taken from the base commit.
3. Run step 3.1's suite on the recorded outputs. A failing case does not stop the job here; the decision comes from the report.
4. Download the baseline.
5. Decide, as steps 3.2 and 3.3 do, after checking the golden set's version and hash (step 1.4), and write `report.json`.
6. Write the job summary and exit with this step's code. This step has `if: always()`, so it runs even when an earlier step failed, and a missing report blocks instead of being skipped.
7. On main only, keep `results.json` as the next baseline.

Each action is pinned by its full commit id, with its tag in a comment, as this course's own CI pins them: a tag can be moved to other code, a commit cannot.

**Where the baseline comes from.** On a pull request, GitHub's event names the branch it merges into and the commit it was opened against (`pull_request.base.ref` and `pull_request.base.sha`), and the branch it comes from (`head`). The baseline is always from the base: results from the pull request's own branch already include the change, so they always agree with it. The workflow runs only on pull requests into main, because main is the branch with baselines; `baseline_source` works for any base branch, for a team that gates release branches too. The workflow asks for the last successful run of this workflow that was a **push** (`--event push`) to the base branch at the base commit (`--commit`). Leaving out pull request runs matters: a fork can open a pull request from a branch of its own called `main`, and without `--event push` that fork's run could become the baseline. A push to main compares with the commit before the push (`before`).

**The first run, and old baselines.** The first push to main has no baseline yet. The workflow records its results and passes with the reason "no baseline yet", so the next run has one. Only a push to main may start a baseline: a pull request with no baseline gets no report, and blocks. The workflow also checks that the baseline run's results file has not expired before it downloads it, and an error from `gh`, such as no access or no network, fails the step, so the gate blocks: an error is never read as "no baseline". GitHub keeps a workflow's uploaded files for 90 days by default ([GitHub: artifact retention](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/remove-workflow-artifacts#setting-the-retention-period-for-an-artifact)), so when main has had no push for longer than that it has no baseline either, and the next push to main records one. Pushes to other branches do not run the workflow, so they never record a baseline.

**The exit code is the gate.** A job that exits 1 fails; with the job required (below), the pull request cannot merge. `gate_exit` returns 0 only for a pass, and for an inconclusive result that a gate-policy owner has accepted. A block, a missing report, an unaccepted inconclusive result and any result the gate does not know all return 1. The decision and its reasons go into the step summary: GitHub gives each step its own `$GITHUB_STEP_SUMMARY` file and shows them together on the run's page ([GitHub: adding a job summary](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary)). `gate_exit` appends to it rather than replacing it, so nothing written there before in the same step is lost.

**Who decides an inconclusive result.** "A person decides" must name the person, or the author of the pull request ends up deciding. The accepted way is an **override**: a file `gate/overrides/<pull request number>.json` with the pull request's number, the approver and a reason. It lives under `/gate/`, so GitHub asks a gate-policy owner to approve the pull request that adds it. `override_problems` checks it is for this pull request and names an approver and a reason, and the summary says who accepted the result and why. The approver's name is what the file says, and nothing in the gate checks it: GitHub's code-owner review of the file is the check. An override never lets a block through.

**What is protected.** Everything that decides what "worse" means is in `CODEOWNERS` ([GitHub: about code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)): the gate's policy, quarantine list and overrides (`/gate/`), the golden sets (`/golden/`, every file under it, at any depth), the workflows (`/.github/`), the eval code (`/evals/`) and the recorded outputs (`/recorded/`), and `CODEOWNERS` itself, so nobody can hand themselves the protected paths. The workflow runs the pull request's own copy of all of these, so without owners a pull request could change the eval that judges it. The recorded outputs change only through the by-hand recording workflow, whose pull requests the same owners approve. The golden sets belong to the customer's operations owners alone: the customer's experts decide what counts as right. In `CODEOWNERS` the last matching line wins, so the specific lines come after the general one. `owners_of` reads only the three kinds of line this file uses; GitHub also reads globs such as `*.jsonl`, which `owners_of` does not.

**Making GitHub enforce it.** `CODEOWNERS` only asks; branch protection on main enforces ([GitHub: about protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)). Turn on "Require a pull request before merging" with "Require review from Code Owners" and "Dismiss stale pull request approvals when new commits are pushed", and add the gate job as a required status check. The owner teams need write access to the repository, or GitHub cannot ask them to review.

**Not in the same pull request.** Even with an owner's approval, a pull request that lowers a bar and changes the booking reader together hides the regression the bar was there to catch: the gate runs against the new bar. `bar_change_problems` refuses that mix, and the workflow's "Check who may move the bar" step runs it on the pull request's changed files, with the teams of the people who approved it. GitHub lists approvals by login, so `approving_teams` turns logins into the owner teams they belong to; reading team membership needs a token allowed to read the organisation's teams, such as a GitHub App's, because the job's own token cannot. The step writes three plain files, the changed paths, the approvers' logins and one `<team> <login>` line per member of each team in `CODEOWNERS`, and `bar_check` (given) reads them, runs `approving_teams`, passes its teams to `bar_change_problems`, prints each problem and exits 1 on any. The files keep the check testable offline. The step runs the check, and reads `CODEOWNERS`, from the base commit, checked out on its own: a check run from the pull request's code could be changed by the pull request it judges. An override is the one exception: it accepts one inconclusive result of the pull request it sits in, so it sits beside that pull request's code, and still needs an owner.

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

```question
id: who-decides
prompt: The gate says inconclusive on a pull request that changes the booking reader's prompt. How can it merge?
options:
  - The author re-runs the job until it passes
  - A gate-policy owner adds gate/overrides/<number>.json with a reason, and approves the pull request
  - Nobody can merge it
answer: A gate-policy owner adds gate/overrides/<number>.json with a reason, and approves the pull request
explanation: >-
  The override names who accepted the result and why, and CODEOWNERS makes GitHub ask a gate-policy owner to approve
  it. Re-running on recorded outputs gives the same result; adding cases to the set is the other way through.
```

## Hands-on

`main.py` holds `PROTECTED`, `OVERRIDES`, `PASSING`, `owners_of` and `bar_check`, the workflow's bar check, which joins two of your functions. `eval-gate.yml` is the workflow and `CODEOWNERS` the owners file. Write five functions, and read `test_main.py` first:

- `approving_teams(approvers, members)` returns the owner teams that have an approver among their members.
- `baseline_source(event_name, event)` returns the branch and the commit whose last push run is the baseline.
- `override_problems(override, pull_request)` returns why an override does not accept this pull request's inconclusive result.
- `gate_exit(report, summary, override, pull_request)` appends the gate's summary and returns 0 or 1.
- `bar_change_problems(changed, approvals, codeowners)` returns why a pull request that touches a protected path may not merge yet.

Press **Run tests**. Red at the start is normal. A few tests pass from the start: they check the given workflow and `owners_of`.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/36   # this step's folder: 36 is step 3.4
python main.py
```

It names main at the base commit as the baseline for a pull request, and refuses a pull request that lowers the bar beside a prompt change without an owner's approval.

## Recap and next

The gate now runs on every pull request into main, blocks with its reasons in the job summary, and the bar can only move with its owner's approval and on its own. **Next:** the recap of Module 3. Then Module 4 follows the booking reader into production, with a trace of every request.
