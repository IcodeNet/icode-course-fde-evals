# A score that is not evidence yet

## Concept

Step 0.1 turns a customer's words into criteria that a test can check. This step shows why a checkable criterion and a good score are still not enough. acme-logistics' team has run the booking reader on its first draft of a golden set, 12 cases called `bookings-draft@v0`, and reports: **11 of 12 cases passed, 92%**. The Head of Operations asks the question a customer always asks: "So can we switch it on?"

The honest answer is "not yet", and this step finds out why from the files the team left behind. None of them is wrong on its own. Each shows a different way in which a true number stops being evidence:

| File | What it holds | What can go wrong |
|---|---|---|
| `report.json` | The team's result, with the commit, golden set, prompt and judge it used | The number describes another version of the code |
| `golden.jsonl` | The 12 golden cases, one JSON object per line, each with tags such as `channel:email` | Some cases are also in the prompt |
| `prompt.json` | The worked examples that the prompt shows the model | The model is shown the answers to the exam |
| `verdicts.json` | The judge's pass or fail on each reply, beside a planner's where a planner has looked | The judge passes replies a person fails |
| `live.json` | How many of last week's 2,400 real requests carried each tag | Real traffic holds kinds of request the golden set never tries |

Every file is recorded and invented, so nothing here calls a model, and the same files give the same findings every time.

## Theory

**A score is evidence about one thing.** It says how one version of the system did on one set of cases, as marked by one set of checks or one judge. The four findings below each break one part of that sentence.

**1. Another version.** The report was measured on commit `3f2a1c0`, and the release is commit `9b7e4d2`. Any change in between, to the prompt, the code or a library, can change the answers. The cure is to run the eval on the commit you release, every time, which is what a regression gate in CI does. [AI Agents and Evals, step 3.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/32/README.md) teaches the idea; Module 3 builds it in pytest and GitHub Actions.

**2. Cases the prompt already holds.** A prompt often shows the model a few worked examples ("few-shot" prompting). If a golden case is also one of those examples, the model is not reading a new request: it has the answer in front of it. The score on that case measures copying. This is a form of **leakage**: information from the test reaching the system under test. It is easy to cause by accident, because the best examples for a prompt are the clear, typical requests, and so are the first cases anyone writes into a golden set. Comparing texts exactly misses most leaks, because a copy picks up a double space, a capital letter or a "!" on the way. `normalise` in `main.py` lowers the case, folds runs of spaces and line breaks into one space, and drops a final full stop, `!` or `?`, before texts are compared. Module 1 checks a versioned golden set against every prompt version.

**3. A judge nobody has checked.** Some cases are marked by an LLM judge. A judge is a model, so it can be wrong, and the dangerous mistake for a release is a **lenient pass**: the judge passes a reply that the customer's own expert fails. Here a planner has marked 11 of the 12 replies. The judge failed one reply the planner also failed, and passed two the planner failed. Until the judge's marks agree with the experts', its passes are not evidence. A judge failing a good reply is a mistake too, but it errs on the side of caution. [AI Agents and Evals, step 4.2](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md) teaches how agreement is measured; Module 2 checks a judge against the customer's experts, slice by slice. A verdict that no person has labelled says nothing about the judge, either way.

**4. Traffic the golden set never tries.** Each case and each live request carries tags: the channel it came by and the service it asks for. A **slice** is all the cases, or all the requests, with one tag. Last week, 347 of 2,400 real requests (14.5%) came by WhatsApp, and 104 (4.3%) asked to move hazardous goods. Neither slice has a single golden case, so the 92% says nothing about them. The share of a slice is its count divided by all requests; a slice worth testing is one with at least a minimum share, 2% here, which is a choice the team makes and writes down. Module 1 adds cases for each slice, Module 5 picks new cases from live traffic, and Module 6 raises an alert when the mix of slices moves.

**What the step does not do.** It does not recompute the score, and it does not say the system is bad: the booking reader may well be good enough. It says that the evidence does not yet show it. Each finding names the module that fixes it, and the course builds those fixes one by one.

## Check questions

```question
id: leak-why
prompt: A golden case is one of the prompt's worked examples. Why does that make the score less trustworthy?
options:
  - Because the case is too easy to write
  - Because the model is shown that request and its answer, so passing it measures copying, not reading a new request
  - Because a golden set may not contain examples
answer: Because the model is shown that request and its answer, so passing it measures copying, not reading a new request
explanation: >-
  The golden set is meant to stand for requests the system has not seen. A case that is also in the prompt is one it
  has seen, with the answer, so it inflates the score. Module 1 checks every set version against every prompt.
```

```question
id: lenient-or-harsh
prompt: Which judge mistake matters more for a release decision?
options:
  - Passing a reply that a planner failed, because it lets a bad answer count as good
  - Failing a reply that a planner passed, because it makes the score look worse
answer: Passing a reply that a planner failed, because it lets a bad answer count as good
explanation: >-
  Both are mistakes, and both are measured in Module 2. A lenient pass hides a failure behind a good number, so the
  system may be released with it; a harsh fail costs a second look at a good reply.
```

```question
id: unlabelled-verdict
prompt: The judge passed reply G12, and no planner has looked at G12. What does G12 tell you about the judge?
options:
  - That the judge is lenient, because nobody confirmed the pass
  - That the judge is right, because nobody disagreed
  - Nothing, because there is no person's mark to compare it with
answer: Nothing, because there is no person's mark to compare it with
explanation: >-
  Agreement can only be measured where both a person and the judge have marked a reply. Counting unlabelled
  verdicts either way makes the judge look better or worse than the evidence says.
```

```question
id: slice-share
prompt: In your own words, why is a 92% score on the golden set no evidence about WhatsApp requests, when 14.5% of live requests come that way?
answer: >-
  The golden set holds no WhatsApp request, so the score was measured without a single one. WhatsApp messages can be
  shorter, less formal and split over several messages, so the system may do much worse on them, and the score
  cannot show it either way.
explanation: >-
  A score describes the cases it was measured on. A slice that real traffic has and the golden set lacks needs cases
  of its own before the score covers it.
```

## Hands-on

`main.py` holds the Pydantic models of the files (`Case`, `Verdict`, `Report`), a loader for each, `normalise`, and `audit`, which puts your functions together into the findings. The first test passes from the start: it shows the 92% that the report claims. Write three functions, and read `test_main.py` first:

- `leaked_cases(golden, examples)` returns the ids of golden cases whose text is also a prompt example, after `normalise`, in the golden set's order.
- `lenient_passes(verdicts)` returns the ids where the judge said pass and a person said fail, skipping any verdict that no person labelled.
- `unseen_slices(golden, requests, live, min_share)` returns each live tag that no golden case carries and that has at least `min_share` of the week's requests, as `(tag, share)`, the biggest share first.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/02   # this step's folder: 02 is step 0.2
python main.py
```

It prints the team's 92%, then five findings, each with the module that fixes it.

## Recap and next

You have seen a true score fall short of evidence in four ways that no one sees in a demo: another commit, cases the prompt already holds, an unchecked judge, and live traffic with no cases. **Next:** the recap of Module 0. Then Module 1 builds golden sets from the customer's criteria, versioned and checked against every prompt.
