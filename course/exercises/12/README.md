# A case schema with slices

## Concept

Step 1.1 scores each criterion on the cases that serve it, and trusts that every case is sound. A golden set is data that people edit by hand, and it has bugs like any code: a booking with no postcode, a window that ends at one o'clock and starts at three, a tag typed `Channel:Email`, two cases with the same id. A broken case does not crash the eval. It quietly fails, or quietly passes, and the score is wrong.

Step 0.2 also shows a second kind of gap: whole slices of real traffic (WhatsApp, hazardous goods) with no case at all. This step catches both when the set is loaded: each case is checked against a **schema**, and each criterion against the **slices** it needs.

[AI Agents and Evals, step 3.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/30/README.md) introduces validating a dataset before a run, and [lesson 13 of LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/13/README.md) loads a golden set from a JSON file. This step does it the way a production set is kept: JSON Lines, a Pydantic schema, one error per problem with its line, and slices required per criterion.

## Theory

**JSON Lines.** The set is one JSON object per line ([jsonlines.org](https://jsonlines.org/)). A reviewer sees a changed case as one changed line in a pull request, and a loader can refuse one bad line and keep the rest. Blank lines are skipped, but still counted, so "line 4" is the fourth line in the editor.

**The schema is the definition of a case.** `Case` is a Pydantic model, as [course 1's step 2.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/20/README.md) teaches. It holds:

| Field | Rule | Why |
|---|---|---|
| `id` | `BR-` and three digits | A stable name that reports and reviews use |
| `text` | Not empty | The request the reader gets |
| `expected` | A sound booking or a sound hand-over | The answer the metrics compare with |
| `tags` | At least one, each `channel:`, `service:` or `region:` and a lower-case name | The slices the case belongs to |
| `criteria` | At least one | What the case is evidence for |
| `labelled_by` | `planner` or `engineer` | Who decided the expected answer, so the customer can see which cases its experts confirmed |

Some rules involve more than one field: a booking needs a postcode and a whole window that ends after it starts, and a hand-over has none of them. A field type cannot say that, so `Expected` runs `booking_problems` in a model validator, after the fields are read ([Pydantic: model validators](https://docs.pydantic.dev/latest/concepts/validators/#model-validators)). A `ValueError` raised there becomes a validation error on `expected`.

**One error per problem, with where it is.** `ValidationError.errors()` lists every problem, each with a `loc` (the path to the field, such as `("tags", 0)`) and a `msg`. Writing each as `line 3: tags.0: <msg>` tells the person editing the file exactly what to fix, all at once, instead of one problem per run.

**Duplicate ids.** Two cases with one id make every report that names a case ambiguous, and a later case can silently replace an earlier one in a dictionary. The first valid case keeps the id; a later one is refused. A refused case does not reserve its id: the id belongs to the first case that loads.

**Slices each criterion needs.** A tag is a slice. The Head of Operations agrees which slices each criterion must be measured on, in `REQUIRED`: the postcode criterion on email, portal and WhatsApp requests; the legal-documents criterion on legal-document requests; and C7, hazardous goods are always handed to a planner, on hazardous requests, where no case serves it yet. A case covers a slice for a criterion only if it lists that criterion: a WhatsApp case that tests windows says nothing about postcodes. A criterion that no case serves is reported once, plainly.

## Check questions

```question
id: why-jsonl
prompt: Why does the golden set use JSON Lines rather than one big JSON array?
options:
  - JSON Lines files are smaller
  - Each case is one line, so a pull request shows each changed case as one changed line, and one bad line can be refused while the rest load
  - Pydantic cannot read JSON arrays
answer: Each case is one line, so a pull request shows each changed case as one changed line, and one bad line can be refused while the rest load
explanation: >-
  A golden set is reviewed like code. A bad case in a JSON array makes the whole file fail to parse; in JSON Lines
  it is one refused line with its number.
```

```question
id: cross-field
prompt: Where does the rule "a booking's window ends after it starts" belong?
options:
  - In the type of window_end, because it is about that field
  - In a model validator, because it compares two fields
  - In the metric, because that is where windows are compared
answer: In a model validator, because it compares two fields
explanation: >-
  A field's type sees only that field. A rule across fields runs after all of them are read. Catching it when the
  set is loaded means a broken case never reaches the metric.
```

```question
id: coverage-other-criterion
prompt: The golden set has a WhatsApp case that serves only the window criterion. Does it cover WhatsApp for the postcode criterion?
options:
  - Yes, because the set has a WhatsApp case
  - No, because the case is not evidence for the postcode criterion
answer: No, because the case is not evidence for the postcode criterion
explanation: >-
  A case covers a slice for the criteria it lists. Counting it for others would report coverage that the scores do
  not have: the postcode score never measures that case.
```

```question
id: labelled-by
prompt: In your own words, why does each case record who labelled it?
answer: >-
  The expected answer is a decision. A case labelled by the customer's planner is the customer's own judgement; one
  labelled by an engineer is a guess until a planner confirms it. Recording it lets the customer see how much of the
  evidence its experts have checked.
explanation: >-
  Module 7 puts this into the acceptance report, and Module 2 uses planner labels to check the judge.
```

## Hands-on

`main.py` holds `Expected` and `Case`, `REQUIRED`, and `golden.jsonl`, a small set with one broken case. Write three functions, and read `test_main.py` first:

- `booking_problems(outcome, postcode, start, end)` returns what is wrong with an expected booking, in the order of its docstring. `Expected` calls it.
- `load_cases(text)` returns the valid cases and one error line for each problem.
- `coverage_gaps(cases, required)` returns each required slice that has no case for its criterion.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/12   # this step's folder: 12 is step 1.2
python main.py
```

It loads six cases, refuses one with its reason, and names two missing slices.

## Recap and next

A broken case is now refused when it is loaded, with its line and its reason, and every criterion is checked for cases in the slices it needs. **Next:** step 1.3 fills the missing slices with cases taken from real requests, with people's details taken out first.
