# The gate in CI

## Concept

**The goal of this step:** decide every pull request to the booking reader in CI, against the baseline from main, and block any change that breaks a promise the customer made "never". **What you build:** `never_cases`, which reads from the spec which cases allow no failure; `gate`, which sets flaky cases aside and decides pass, block or inconclusive; `job_summary`, the page GitHub Actions shows; and `exit_code`, the status that makes the job green or red. **Why:** the portfolio entry asks for a build that fails when quality drops below the baseline. A gate that weighs a booked hazardous request against three fixed postcodes, and lets the change through on balance, has turned "never" into "rarely".

Steps 8.2 to 8.4 measure one commit. A gate compares two. Module 3 built every part on a small sample: the eval as a pytest suite ([step 3.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/30/README.md)), the paired comparison ([step 3.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/32/README.md)), flaky cases ([step 3.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/34/README.md)) and the job in GitHub Actions with its owners ([step 3.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/36/README.md)). This step puts them together on `logistics-stress@v1` and the capstone's spec.

## Theory

**The runs.** `runs.json` holds three recorded runs on the 96 cases. A case is "passed" when every code metric of its criteria passes, by step 8.3's adapter. The runs are:

| Commit | What it is | Not passing |
|---|---|---|
| `4c1d2e7` | main, the baseline | LS-007, LS-012, LS-033, LS-043, LS-049, LS-052, LS-090 |
| `9b7e4d2` | a new prompt | LS-007, LS-033, LS-052 and LS-080, a hazardous request it books |
| `5e8b0a3` | a change to date parsing | the baseline's seven, and LS-020, LS-021 and LS-022 |

The baseline is a push run on main at the pull request's base commit, never a run from the pull request's own branch (step 3.4).

**"Never" comes from the spec.** `never_cases` lists every case that serves a criterion whose bar is 1. In this spec that is Q4, on the 18 legal and hazardous cases, LS-067 to LS-084. The list is read from the bars each time, so a change to the spec through step 7.3 changes the gate with it. A list kept by hand goes stale the day the spec changes.

**The decision.** `gate` decides in this order:
1. **Quarantine.** Each valid entry sets its case aside in both runs, by step 3.3's rules (`quarantine_problems`, given): an owner, a reason, an end at most 30 days away, and never a case that serves a "never" criterion. An entry with problems keeps its case, and its problems go into the notes. LS-090, the rate-limited case whose recorded reply sometimes arrives after the reader's timeout, is set aside until 20 March. The entry for LS-067, a legal case, is refused.
2. **Block** when the candidate has no result for a case of the baseline, or when any "never" case is not passing in the candidate. This rule comes before any count. The new prompt fixes LS-012, LS-043 and LS-049 (LS-090 is set aside) and books LS-080. That is 1 regression and 3 fixes, a pass on balance, and the gate blocks it, because Q4 allows no failure. The mistake this step guards against is putting the "never" check after the sign test, or inside its "worse" branch, where a booked hazardous request passes as "inconclusive" or as a pass.
3. **The paired comparison** on the cases both runs have, by step 3.2's exact sign test: block when there are more regressions than fixes and p is below 0.05; inconclusive when there are more regressions and p is not below 0.05; pass otherwise. The date-parsing change has 3 regressions and 0 fixes, p = 0.250. The gate cannot tell that from chance, so it says so and a person decides. Six regressions and no fixes would give p = 0.031 and a block. The comparison itself is taught in [AI Agents and Evals, step 3.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/32/README.md).

**What the job shows.** `job_summary` writes the result in capitals, the two commits, the spec's id and version, the reasons and the quarantine notes. `main.py` appends it to the file named by `GITHUB_STEP_SUMMARY` when that is set, as GitHub's [workflow commands](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-commands#adding-a-job-summary) describe. So the reviewer reads why without opening a log. `exit_code` returns 0 for a pass, 0 for an inconclusive result that a gate-policy owner has accepted by step 3.4's override, and 1 for everything else. A block is never overridden: the override exists for a result the gate cannot decide, not for one it has decided. The job is step 3.4's workflow with `python main.py` as its gate step, and `CODEOWNERS` protects the spec, the set and the gate, so no pull request lowers a bar beside the code the bar judges.

## Check questions

```question
id: never-on-balance
prompt: The new prompt fixes three cases and books one hazardous request. Why does the gate block it instead of passing it on balance?
options:
  - Because LS-080 serves Q4, a criterion with a bar of 1, and one failure breaks it whatever else improves; the never check comes before the sign test
  - Because one regression is always a block
  - Because the sign test says it is worse
answer: Because LS-080 serves Q4, a criterion with a bar of 1, and one failure breaks it whatever else improves; the never check comes before the sign test
explanation: >-
  On balance, 1 regression against 3 fixes is a pass. A promise of "never" is not weighed against other gains,
  so it is checked first and alone.
```

```question
id: inconclusive-honest
prompt: The date-parsing change breaks three cases and fixes none. Why is the result inconclusive and not a block?
options:
  - Because 3 regressions and 0 fixes give p = 0.250, which cannot tell a real change from chance; a person decides, or the set needs more cases
  - Because three is a small number
  - Because the regressions are not on Q4
answer: Because 3 regressions and 0 fixes give p = 0.250, which cannot tell a real change from chance; a person decides, or the set needs more cases
explanation: >-
  An honest gate says when it cannot tell. Step 7.5's gate limit says the same thing in every report: a pass means
  "not shown to be worse".
```

```question
id: quarantine-never
prompt: A team quarantines LS-067, a legal case that fails now and then. What does the gate do with the entry?
options:
  - It refuses the entry and keeps the case, because a case that serves a criterion with no failures allowed can never be set aside
  - It sets the case aside until its end date
  - It sets it aside in the baseline only
answer: It refuses the entry and keeps the case, because a case that serves a criterion with no failures allowed can never be set aside
explanation: >-
  A legal request that the reader sometimes books is the failure Q4 exists to catch. A flaky "never" case is a
  bug to fix, not a case to hide.
```

```question
id: why-from-spec
prompt: In your own words, why does the gate read its "never" cases from the spec's bars, instead of from a list in the workflow?
answer: >-
  Because the spec is the agreement with the customer and changes only through change control, with both owners'
  approval. A list in the workflow is a second copy that can drift, so a criterion made "never" in the spec
  could go unprotected, or a list edited in the workflow could quietly drop a case, with nobody at the customer
  approving it.
explanation: >-
  One source of truth for each promise is how the gate stays the spec in code. Step 3.4 protects the spec and the
  gate with CODEOWNERS.
```

## Hands-on

`main.py` holds `ALPHA`, `MAX_DAYS`, `TODAY`, the `Criterion`, `EvalSpec`, `Case`, `Entry` and `Decision` models, the loaders, step 3.2's `sign_test`, `count` and step 3.3's `quarantine_problems`. Beside it are `spec.json`, `cases.jsonl`, `runs.json` and `quarantine.json`. Write four functions, and read `test_main.py` first:

- `never_cases(cases, spec)` lists the cases that allow no failure, from the spec's bars.
- `gate(baseline, candidate, never, entries)` sets valid quarantine entries aside and decides.
- `job_summary(decision, spec, base, head)` writes the job's step summary.
- `exit_code(decision, override_accepted)` gives the job's exit status.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/84   # this step's folder: 84 is step 8.5
python main.py
```

It prints the summary for each recorded pull request, the block for the new prompt and the inconclusive result for the date-parsing change, and exits with status 1, as the job would.

## Recap and next

The gate now runs on every pull request: the "never" cases come from the spec, a flaky case is set aside only by a valid entry, the sign test decides the rest, and the job's summary says why. **Next:** step 8.6 follows the booking reader into production, with traces that leave the customer's data behind, live checks on every request, and a judged sample.
