# The judge for hand-over notes

## Concept

**The goal of this step:** mark Q6, "the note tells the planner why", on the golden set's hand-over notes, with the judge where the planners have checked it and with the planners' own labels everywhere else. **What you build:** `lenience` and `accepted_slices`, which accept the judge slice by slice; `judge_regressions`, which checks a newer judge snapshot against the same notes; and `note_marks`, which marks every golden note and says who marked it. **Why:** Module 2 showed that a judge can agree with planners on one channel and pass bad notes on another. A gate that uses the judge's marks where nobody checked them gives a pass rate that nobody can stand behind.

Step 8.3 scored Q1 to Q5 with code. Q6 has no code check, because whether a note explains itself is a judgement. Module 2 built the parts: a judge on recorded replies ([step 2.1](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/20/README.md)), checking it against the customer's experts ([step 2.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/22/README.md)) and its own regression set ([step 2.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/24/README.md)). The ideas behind them, rubrics and agreement with experts, are taught in AI Agents and Evals, [step 4.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/40/README.md) and [step 4.2](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md). This step applies them to the capstone's spec.

## Theory

**The labelled sample.** `calibration-20261201.jsonl` holds 351 live hand-over notes. A planner has labelled each one pass or fail, except 12 that are unlabelled. The pinned judge, `claude-haiku-5-5-20261201` with rubric `handover-note@v2` (the judge of step 8.1's spec), has marked every one, with "no verdict" on 9. The verdicts are recorded, as Module 2 records them, so the test calls no model.

**Accepted slice by slice.** `lenience` counts two numbers on each slice. The first is the notes a planner failed and the judge passed: the lenient ones, the mistake that matters, because a lenient judge lets a bad note through. The second is all the notes a planner failed that have a verdict. An unlabelled note says nothing about the judge. "No verdict" is not a pass (step 2.1), so it is in neither number. `accepted_slices` applies step 2.2's rule, which was agreed with the Head of Operations before the sample was labelled: at least 20 failed notes, and the upper end of the lenient rate's 95% Wilson interval at most 15%. The pinned judge is lenient on 2 of 80 failed notes on email and 2 of 50 on portal, so it is accepted on both. On WhatsApp it is lenient on 6 of 30, and the interval reaches 37%, so it is not. Even 20 failed notes with none lenient do not pass the rule, because 20 notes leave an interval that reaches 16.1%.

**A newer snapshot is a new judge.** `calibration-20270301.jsonl` holds the same notes, marked by the provider's newer snapshot. `judge_regressions` names every slice where the pinned judge is accepted and the new one, on the same notes, is not. A slice that is missing from the new run counts as lost, with 0 of 0. The new snapshot is lenient on 9 of 80 failed notes on email, so email would be lost. The gate keeps the pinned snapshot. A move to the new one goes through step 7.3's change control, with its own accepted slices, and never takes over the old judge's slices.

**Marking the golden notes.** `verdicts.json` holds the pinned judge's verdicts on the 56 notes of Q6 for commit `4c1d2e7`, and `planner-labels.json` holds the planners' labels for the notes the judge may not mark. `note_marks` gives each note a mark, and says who gave it:

| Slice | The judge's verdict | Marked by |
|---|---|---|
| accepted | pass or fail | the judge |
| accepted | no verdict | a planner, when there is a label |
| not accepted | anything | a planner, when there is a label; never the judge |
| either | no label where one is needed | nobody yet: the note waits for a planner |

The mistake this step guards against is the judge's mark used on a slice where it was not accepted. On WhatsApp the judge passes LS-087, but a planner has not labelled that note yet, so it waits: the gate does not fill the gap with a mark that nobody checked. On the recorded commit, 54 notes are marked, 36 of them by the judge, and 52 pass. LS-087 and LS-093 wait for a planner. LS-060's note says only "Handed to a planner.", and a planner fails it. Step 8.9's report states the notes still waiting, because a criterion with unmarked notes has not been measured on all its cases.

## Check questions

```question
id: whatsapp-judge
prompt: The judge passes LS-087, a WhatsApp note, and no planner has labelled it. How does note_marks mark it, and why?
options:
  - It leaves the note unmarked, waiting for a planner, because the judge is not accepted on WhatsApp and its mark there has not been checked
  - Pass, because the judge passed it
  - Fail, because there is no label
answer: It leaves the note unmarked, waiting for a planner, because the judge is not accepted on WhatsApp and its mark there has not been checked
explanation: >-
  On WhatsApp the judge passed 6 of 30 notes the planners failed. Using its pass would put an unchecked mark in a
  score the customer signs.
```

```question
id: twenty-not-enough
prompt: A slice has 20 failed notes and the judge is lenient on none of them. Why is the judge still not accepted there?
options:
  - Because Wilson's interval on 0 of 20 reaches 16.1%, above the 15% the rule allows, so 20 notes cannot show the judge is strict enough
  - Because 20 is below the minimum
  - Because a judge with no lenient notes is suspicious
answer: Because Wilson's interval on 0 of 20 reaches 16.1%, above the 15% the rule allows, so 20 notes cannot show the judge is strict enough
explanation: >-
  The rule asks for evidence, not a clean record. About 30 failed notes with none lenient, or more notes with a few,
  are needed before the interval is below 15%.
```

```question
id: new-snapshot
prompt: The provider's newer snapshot is lenient on 9 of 80 failed notes on email, where the pinned one is lenient on 2. What does the gate do?
options:
  - It keeps the pinned snapshot; a move to the new one is a change to the spec, accepted slice by slice on its own results, which would lose email
  - It moves to the new snapshot, because newer is better
  - It averages the two snapshots
answer: It keeps the pinned snapshot; a move to the new one is a change to the spec, accepted slice by slice on its own results, which would lose email
explanation: >-
  Step 2.3 built the judge's regression set for exactly this. A new snapshot is a new instrument, and step 7.3 never
  lets it inherit the old judge's slices.
```

```question
id: why-who-marked
prompt: In your own words, why does every mark carry who gave it, the judge or a planner?
answer: >-
  Because the two marks are evidence of different strength and cost. The customer can see how much of Q6 rests on
  the judge and on which slices, a dispute about one note can go to the right person, and the planners' workload
  shows where the judge is not yet good enough, which is where more labels would pay for themselves.
explanation: >-
  Step 7.1's spec names the judge's accepted slices; the marks show the spec being followed note by note.
```

## Hands-on

`main.py` holds `MAX_LENIENT`, `MIN_FAILS`, the `Row`, `Case` and `Mark` models, the loaders, step 1.5's `wilson`, step 2.2's rule as `accepted`, and `slice_of`. Beside it are `cases.jsonl`, the two labelled samples, `verdicts.json` and `planner-labels.json`. Write four functions, and read `test_main.py` first:

- `lenience(rows)` counts, per slice, the lenient notes out of the planners' failed notes with a verdict.
- `accepted_slices(rows)` gives the slices where the judge is accepted.
- `judge_regressions(old, new)` names the slices a newer snapshot loses.
- `note_marks(cases, verdicts, planner, accepted_on)` marks every golden note of Q6, and says who marked it.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/83   # this step's folder: 83 is step 8.4
python main.py
```

It prints the slices where the pinned judge is accepted, the slice the newer snapshot would lose, and Q6's marks with the notes that wait for a planner.

## Recap and next

Q6 is now marked note by note: by the pinned judge on email and portal, where the planners accepted it, and by planners on WhatsApp. A newer snapshot is checked against the same notes before anyone moves to it. **Next:** step 8.5 runs the gate in CI: it compares each change with the baseline, sets flaky cases aside, and blocks any change that breaks a "never" criterion.
