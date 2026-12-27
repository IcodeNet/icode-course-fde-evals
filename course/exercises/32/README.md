# Against the baseline: a paired comparison

## Concept

Step 3.1 runs the eval on every change and writes each case's result to a file. A file of results is not yet a decision. The pull request that edits the booking reader's prompt passes 111 of 120 cases; main passes 112. Is the change worse? It might have broken two cases and fixed one, by chance, as a real model's answers vary. Or it might have broken a case that the customer said must never fail.

[AI Agents and Evals, step 3.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/32/README.md) teaches the comparison case by case against a baseline (regressions, fixes, added, removed) and a gate policy, and warns that small sets are noisy. `compare_runs` here does that comparison and is written for you. This step adds what the warning leaves open: a test that says whether the regressions and fixes are more than chance, a third answer, **inconclusive**, for when the evidence cannot tell, and the customer's "never" criteria, which block on one regression.

## Theory

**The baseline.** The baseline is the result file of main's last successful run, on the same golden set version and hash (step 1.4). Comparing with anything else, such as the pull request's own previous run, compares the change with itself.

**Pairing.** Both runs mark the same 120 cases, so they can be compared case by case. Most cases pass in both or fail in both, and say nothing about the change. The cases that changed carry all the evidence: a **regression** passed on main and does not pass now; a **fix** did not pass and passes now. An error or a skip (step 3.1) is not a pass.

**The sign test.** If the change made no difference, each changed case is as likely to go one way as the other, like a fair coin. The **exact sign test** asks how likely a split at least as uneven as the one seen would be under that coin: with n changed cases and k on the smaller side, p = 2 × (C(n,0) + … + C(n,k)) / 2ⁿ, at most 1 ([NIST: the sign test](https://www.itl.nist.gov/div898/software/dataplot/refman1/auxillar/signtest.htm)). C(n,k), the number of ways to choose k cases out of n, is `math.comb(n, k)` in Python.

| Regressions | Fixes | p | With α = 0.05 |
|---|---|---|---|
| 2 | 1 | 1.000 | inconclusive |
| 5 | 0 | 0.063 | inconclusive |
| 6 | 0 | 0.031 | block |
| 9 | 1 | 0.021 | block |

α (alpha), here 0.05, is the chance of blocking a harmless change that the team accepts; it is agreed with the customer in advance, like every bar. Five regressions and no fixes is still inconclusive: five heads in a row happens about once in 16 tosses of a fair coin, counting both directions. That surprises most teams, and it is why a gate on 120 cases cannot see small changes.

**Three answers.**

- **Block** when results are missing for some cases (a case removed from the run is never a quiet pass), when a case that serves a criterion with a bar of 1 regresses (one failure breaks "never"), or when the change is worse beyond chance.
- **Inconclusive** when there are more regressions than fixes but the test cannot tell them from chance. A person decides, or the set grows. Step 3.4 says who.
- **Pass** otherwise. "Not shown to be worse" is not "shown to be as good"; Module 7 says so in the customer's report.

## Check questions

```question
id: unchanged-cases
prompt: Why does the sign test count only the cases that changed between the two runs?
options:
  - To make it run faster
  - Because a case that passes or fails in both runs gives no evidence about which way the change pushed
  - Because unchanged cases are removed from the golden set
answer: Because a case that passes or fails in both runs gives no evidence about which way the change pushed
explanation: >-
  Counting all 120 cases would make any change look tiny and drown the evidence. The paired comparison keeps only
  the cases where the two runs disagree.
```

```question
id: five-zero
prompt: A pull request has 5 regressions and no fixes on 120 cases. What does the gate say at alpha 0.05?
options:
  - Block, because every changed case got worse
  - Inconclusive, because p is about 0.063, so five in a row can happen by chance
  - Pass, because 115 of 120 still pass
answer: Inconclusive, because p is about 0.063, so five in a row can happen by chance
explanation: >-
  2 × 1/32 = 0.0625. A person looks at the five cases, or the team adds cases so smaller changes can be seen.
  A sixth regression with no fixes would block.
```

```question
id: never-blocks
prompt: A pull request fixes four cases and breaks BR-003, which serves "legal documents always go to a planner". What does the gate say?
options:
  - Pass, because there are more fixes than regressions
  - Block, because a case under a criterion that allows no failures regressed
  - Inconclusive, because one regression is not significant
answer: Block, because a case under a criterion that allows no failures regressed
explanation: >-
  A "never" criterion is not a rate, so no test of rates applies. One failure breaks it, whatever else improved.
```

```question
id: inconclusive-meaning
prompt: In your own words, why is "inconclusive" better than forcing every result into pass or block?
answer: >-
  With a small set, many changes cannot be told from chance. Forcing a pass hides real regressions; forcing a block
  stops harmless changes and teaches the team to ignore the gate. Inconclusive says honestly that the evidence is not
  enough, and hands the decision to a named person or to more cases.
explanation: >-
  It is step 1.5's "not shown", applied to a change instead of a bar.
```

## Hands-on

`main.py` holds `Diff` and `Decision`, `load_runs`, `compare_runs` and `count`. `runs.json` holds main's run and six pull requests' runs. Write two functions, and read `test_main.py` first:

- `sign_test(regressions, fixes)` returns the exact two-sided p for the changed cases.
- `gate(baseline, candidate, never)` returns block, inconclusive or pass, with reasons in words.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/32   # this step's folder: 32 is step 3.2
python main.py
```

It decides on six pull requests: one passes, one is inconclusive, and four are blocked, each for a different reason.

## Recap and next

A change is now judged case by case against main, with an honest third answer when the evidence cannot tell, and "never" criteria that one regression breaks. **Next:** step 3.3 deals with cases that pass and fail on the same code, which this comparison would count as regressions and fixes.
