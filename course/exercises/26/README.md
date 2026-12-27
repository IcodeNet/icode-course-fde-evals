# What a judge costs, and how to spend less

## Concept

Steps 2.1 to 2.3 make the judge trustworthy. Each verdict is also a paid model call. Run on every note in the golden set, on every pull request, and later on a sample of live traffic (Module 5), the judge's bill grows with every change the team makes. Spending less must not mean marking less: a note the judge never sees must still get a verdict, or an honest "no verdict".

[Course 2's Module 6](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/60/README.md) teaches counting tokens, a cost ledger and budgets for model calls. This step uses that and adds three things that apply to a judge in particular: notes that code can fail on sight, verdicts that can be reused, and a budget that is checked before a call, not after.

## Theory

**Code first.** Some notes fail before any model reads them: an empty note, a note of two or three words, or one of the sentences planners have agreed never gives a reason, such as "Could not book this one." `cheap_check` fails those with a reason and costs nothing. It only ever fails a note: a note that passes the check still goes to the judge, because code cannot tell a good reason from a bad one.

**Reuse what is already known.** The golden set is marked again on every pull request, mostly with the same requests and the same notes, and customers resend the same request, which gets the same note. A verdict depends on four things: the rubric's version, the model, the request and the note. `cache_key` hashes exactly those four, with SHA-256 as in step 1.4, so a cached verdict is reused only when all four are the same. A new rubric version or a new snapshot is a new key, and the old verdicts are not used for the new judge. The case's id is left out, so the same request and note on two cases is one key.

**Check the budget before the call.** The day has a budget in dollars. A call's cost is only known after the provider replies, from the tokens it reports, so the check before the call uses the most it could cost: its text at about four characters a token, plus the rubric, plus the full `MAX_TOKENS` of output. If what is spent plus that estimate is above the budget, the note gets "no verdict" from the budget and the judge is not called. Checking after the call means the budget has already been passed by the time the code notices. What is added to the spending is what the call really cost, from the reported tokens, which is usually much less than the estimate.

**Every note gets an outcome.** Each note says where its verdict came from: `check`, `cache`, `judge` or `budget`. A report can say "6 notes: 2 failed on sight, 1 from the cache, 2 judged, 1 not marked because the budget ran out", and step 2.1's rule still holds: "no verdict" is never a pass.

**The prices here are invented.** `PRICE_IN` and `PRICE_OUT` are placeholders in dollars per million tokens. A provider's real prices are on its pricing page and change; in production they are read from settings, as course 2 does.

## Check questions

```question
id: cheap-check-direction
prompt: Why does cheap_check only ever fail a note, and never pass one?
options:
  - Because passing is the judge's job
  - Because code can see that a note gives no reason, but cannot tell whether a reason is the right one
  - Because failing is cheaper
answer: Because code can see that a note gives no reason, but cannot tell whether a reason is the right one
explanation: >-
  An empty note or a stock sentence is bad on sight. A note that names a reason may name the wrong one, which only
  the judge, or a planner, can tell.
```

```question
id: cache-key-parts
prompt: The team moves the rubric to handover-note@v3. What happens to the cached verdicts made with v2?
options:
  - They are reused, because the notes are the same
  - They are not used for the new rubric, because the rubric version is part of the key
  - They are deleted
answer: They are not used for the new rubric, because the rubric version is part of the key
explanation: >-
  A new rubric is a new judge, and its verdicts may differ. Keying on the rubric version and the model means a
  cached verdict is only ever reused for the judge that made it.
```

```question
id: budget-before
prompt: The day's budget is $5.00, $4.99 is spent, and the next call could cost up to $0.02. What happens?
options:
  - The call is made, and the budget is checked afterwards
  - The note gets "no verdict" from the budget, and the judge is not called
  - The note passes
answer: The note gets "no verdict" from the budget, and the judge is not called
explanation: >-
  Once a call is made, its cost is spent. Checking the estimate first keeps the day under its budget, and the
  unmarked note is counted as unmarked.
```

```question
id: same-note-two-cases
prompt: In your own words, why is the case id left out of the cache key?
answer: >-
  The verdict depends on what the judge reads, the rubric, the model, the request and the note, not on which case
  it is. Leaving the id out lets the same request and note on two cases share one verdict, which is where most of the saving
  comes from.
explanation: >-
  Anything that cannot change the verdict stays out of the key; anything that can change it must be in it.
```

## Hands-on

`main.py` holds the prices, the boilerplate notes, `Case` and `Outcome`, `normalise`, `estimate`, `fake_judge` and `TODAY`, six notes from one day. Write three functions, and read `test_main.py` first:

- `cache_key(case)` hashes the rubric version, the model, the request and the note.
- `cheap_check(note)` gives a reason to fail a note on sight, or `None`.
- `judge_all(cases, call, cache, budget)` gives each note its outcome, in the order of the docstring, and returns the money spent.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/26   # this step's folder: 26 is step 2.4
python main.py
```

It marks six notes with two judge calls: two fail on sight, one comes from the cache, and one is not marked because the budget would be passed.

## Recap and next

The judge now costs only what it must: code fails what it can, verdicts are reused only for the judge that made them, and the budget is never passed. **Next:** the recap of Module 2. Then Module 3 puts the golden set, the metrics and the judge into a gate that runs on every pull request.
