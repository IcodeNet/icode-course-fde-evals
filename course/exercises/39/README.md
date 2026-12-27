# Recap: what we learned

Module 3 turns the golden set, the metrics and the checked judge into a gate that runs on every pull request into main: a pytest suite that records every case, a paired comparison with main that can say "inconclusive", a quarantine list for flaky cases, and a GitHub Actions job whose exit code blocks a worse change, with a bar that only its owners may move. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 3.1 · The eval as a pytest suite

- **The problem.** An eval run by hand describes whichever commit it ran on, and a crash in the eval looks like a worse system.
- **Our approach.** One parametrised test per golden case with its slices as a mark; failure messages in words; a plugin that records passed, failed, error and skipped by case id and writes them when the session ends.
- **In production?** Yes. The suite runs on recorded outputs in every pull request into main, and the results file is kept as a build artefact beside the set version and the commit.

### 3.2 · Against the baseline: a paired comparison

- **The problem.** A pass rate a point lower may be chance, and a pass rate a point higher may hide a broken "never" case.
- **Our approach.** Case by case against main; the exact sign test on the cases that changed; block on missing results, on any case under a bar of 1 that is not passing, or on a worse result beyond chance; inconclusive when the evidence cannot tell.
- **In production?** Yes, with α agreed with the customer, the quarantine list applied to both runs, and inconclusive results decided by a named person. Teams with more cases see smaller changes; step 1.5's sizing applies to the gate too.

### 3.3 · Flaky cases

- **The problem.** A real model passes some cases only some of the time, and each flip looks like a regression or a fix.
- **Our approach.** Repeated recorded runs find flaky cases; a quarantine needs an owner, a reason and an end date at most 30 days away, and never covers a case under a bar of 1; a broken entry keeps its case in the gate.
- **In production?** Yes. Teams re-record the repeated runs on a schedule and when the model changes, and the quarantine list lives under `/gate/`, owned like the bars.

### 3.4 · The gate in GitHub Actions, and who may move the bar

- **The problem.** Nothing runs the gate on a pull request, nobody is named to decide an inconclusive result, and the bar or the eval itself can be changed beside the change it would have caught.
- **Our approach.** A workflow that takes the baseline from a push run on the base branch at the base commit, writes the decision to the step summary and exits 1 unless the result is a pass or an inconclusive result a gate-policy owner accepted in an override file; `CODEOWNERS` on the gate, the golden sets, the workflows, the eval code, the recorded outputs and itself; a change to any of them refused beside other code, by a check run from the base commit.
- **In production?** Yes, with the actions pinned by commit, branch protection requiring the gate job and code-owner review, and a second workflow, run by hand, that records a real model's outputs for the suite (a paid-optional step, or free with Ollama).

## Check questions

```question
id: recap-order
prompt: A pull request's run has 6 regressions, no fixes, and one more case, passing on main, that now raised KeyError. No "never" case is affected. What does the gate decide?
options:
  - Pass, because the KeyError is the eval's fault
  - Block, because an error is not a pass, so the case counts as a regression, and 7 regressions with no fixes is worse beyond chance
  - Inconclusive, because errors make the run unreliable
answer: Block, because an error is not a pass, so the case counts as a regression, and 7 regressions with no fixes is worse beyond chance
explanation: >-
  Step 3.1 records the error separately so the team can see the eval broke; step 3.2 never counts it as a pass, so a
  broken eval cannot make a change look better.
```

```question
id: recap-quarantine-gate
prompt: A flaky case is validly quarantined. What does the gate's comparison do with it?
options:
  - Counts it as a pass
  - Leaves it out of the comparison until the entry ends, and shows a note in the job summary
  - Counts it as a regression
answer: Leaves it out of the comparison until the entry ends, and shows a note in the job summary
explanation: >-
  The case is set aside, not passed. When the entry ends, the case is back in the gate.
```

```question
id: recap-who-decides
prompt: In your own words, who decides when the gate says "inconclusive", and why not the author of the pull request?
answer: >-
  An owner of the gate policy, named in CODEOWNERS: the customer's operations owners or the team's leads, by adding an
  override file with a reason and approving the pull request. The author wants the change to merge, so leaving the
  decision to them would turn every inconclusive result into a pass.
explanation: >-
  Module 7 writes these roles into the eval spec, so the customer knows who answers for each decision.
```

## Further reading

- [pytest: writing hook functions](https://docs.pytest.org/en/stable/how-to/writing_hook_functions.html), the hooks the recorder implements
- [NIST: the sign test](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm), the paired test step 3.2 uses
- [GitHub: about code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners), how `CODEOWNERS` lines are matched
- [Langfuse 101, lesson 13: CI validation and gating](https://github.com/IcodeNet/langfuse-101/tree/main/13-ci-validation-gating), the same idea with Langfuse experiments

**Next:** Module 4 follows the booking reader into production: a trace of every request with OpenTelemetry, named so every tool reads it the same way, with customers' details taken out before anything leaves the service.
