# Checking the judge against the customer's experts

## Concept

Step 2.1 gives every note a verdict, or an honest "no verdict". It does not say whether the verdicts are right. A judge is a model, and step 0.2 shows it passing notes that a planner failed. Before its verdicts count in any score, the judge is compared with the people whose judgement it stands in for: acme-logistics' planners.

[AI Agents and Evals, step 4.2](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md) teaches how agreement is measured: the confusion matrix, why raw agreement flatters a lazy judge, and Cohen's kappa. This step assumes those and adds what a customer engagement needs: the comparison **slice by slice**, the dangerous mistake measured with an **interval**, and a **written decision** for each slice that says where the judge may count. Position and verbosity bias, the judge's habit of preferring the first or the longest answer, are taught in [step 4.3 of that course](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/42/README.md) and matter less here, where the judge marks one note at a time.

## Theory

**The sample.** Planners mark a sample of notes, without seeing the judge's verdict first, so they do not simply agree with it. Each row in `labels.jsonl` has the note's slice, the judge's verdict and the planner's mark. Only rows with both marks are compared: a note no planner has marked, or one the judge gave no verdict on, says nothing about how the two agree.

**The mistake that matters most.** A judge can be wrong in two directions. A **harsh** fail sends a good note back for a second look; it costs a little time. A **lenient** pass lets a bad note count as good, and a gate built on the judge then passes a system that is not good enough. So the number that decides is the **lenient rate**: of the notes a planner failed, the share the judge passed. Its denominator is the planner's failed notes, not all notes, because a judge cannot be lenient about a note that deserved to pass.

**Slice by slice.** Pooled over every slice, this judge agrees with the planners on 182 of 194 notes, and passes 7 of 100 notes they failed: by the rule below, it would be accepted everywhere. Split by slice, it passes 6 of 24 failed WhatsApp notes. WhatsApp requests, 14.5% of live traffic, are short and informal, the notes about them are harder to mark, and the pooled number hides it. This is the same lesson as step 1.2's slices, applied to the judge. Each sampled note is filed under one slice for this check: a hazardous note is not counted again under its channel.

**An interval, then a rule written in advance.** With step 1.5's Wilson interval, "1 of 40" is a lenient rate between 0.4% and 12.9%. The Head of Operations and the engineer agree the rule before the sample is labelled, so the bar is not moved to fit the result: the judge counts for a slice only if the upper end of its lenient rate is at most 15%, measured on at least 20 notes a planner failed. Then each slice gets a decision in words:

| Slice | Lenient | Decision |
|---|---|---|
| channel:email | 1 of 40 | accepted: lenient on at most 13% of failed notes |
| channel:portal | 0 of 30 | accepted: lenient on at most 11% of failed notes |
| channel:whatsapp | 6 of 24 | not accepted: lenient on up to 45% of failed notes, above 15% |
| service:hazardous | 0 of 6 | not accepted: 6 failed notes labelled, at least 20 needed |

**What "not accepted" means.** On WhatsApp and hazardous notes, the judge's verdicts do not count in any score; planners mark those notes, until a better rubric or more labels earn the judge a place. Module 5 sends them to a review queue, and Module 7 writes the decision into the eval spec, so the customer knows which numbers rest on the judge.

## Check questions

```question
id: lenient-denominator
prompt: Why is the lenient rate measured out of the notes the planner failed, not out of all notes?
options:
  - Because it gives a smaller number
  - Because the judge can only be lenient about a note that deserved to fail, so those are the cases where the mistake can happen
  - Because passed notes are not labelled
answer: Because the judge can only be lenient about a note that deserved to fail, so those are the cases where the mistake can happen
explanation: >-
  Out of all notes, a sample with few bad notes would make any judge look safe. The question is: when a note is bad,
  how often does the judge let it through?
```

```question
id: pooled-hides
prompt: Pooled, the judge passes 7 of 100 notes the planners failed, and would be accepted. Why is it not accepted for WhatsApp?
options:
  - Because WhatsApp is a new channel
  - Because on WhatsApp alone it passes 6 of 24 failed notes, and the pooled figure hides that slice
  - Because the pooled figure is wrong
answer: Because on WhatsApp alone it passes 6 of 24 failed notes, and the pooled figure hides that slice
explanation: >-
  Most of the pooled notes come from email and the portal, where the judge is good. A score built on the judge
  would be wrong on WhatsApp notes, which are 14.5% of live traffic.
```

```question
id: too-few
prompt: The judge passed none of the 6 failed hazardous-goods notes. Why is it still not accepted there?
options:
  - Because 0 of 6 fits a lenient rate up to 39%, so six notes cannot show that it is safe
  - Because hazardous goods are always failed
  - Because it should have passed some
answer: Because 0 of 6 fits a lenient rate up to 39%, so six notes cannot show that it is safe
explanation: >-
  A perfect record on a few cases is weak evidence, as step 1.5 shows. The rule asks for at least 20 failed notes
  before the judge can count.
```

```question
id: rule-before
prompt: In your own words, why are the bar of 15% and the minimum of 20 failed notes agreed before the planners label the sample?
answer: >-
  If the bar is chosen after seeing the result, it can be moved to make the judge pass. Agreeing it first, with the
  customer, makes the decision a test of the judge rather than a description of it.
explanation: >-
  AI Agents and Evals step 4.2 gives the same advice for kappa. Module 7 keeps the bar in the eval spec, where both
  sides see it.
```

## Hands-on

`main.py` holds `Row` and `Counts`, `load_rows`, `wilson` from step 1.5, and the agreed bar and minimum. Write three functions, and read `test_main.py` first:

- `slice_counts(rows)` counts agreement, lenient passes and harsh fails for each slice, on rows both marked.
- `lenient_rate(counts)` returns the lenient rate with its interval, or `None`.
- `decide(by_slice)` writes the decision for each slice.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/22   # this step's folder: 22 is step 2.2
python main.py
```

It prints each slice's agreement, lenient count and decision: accepted on email and the portal, not on WhatsApp or hazardous goods.

## Recap and next

The judge now counts only where the planners' own marks show it is safe, with a decision in words for each slice. **Next:** step 2.3 freezes this labelled sample as the judge's own regression set, and uses it when the provider changes the model behind the judge.
