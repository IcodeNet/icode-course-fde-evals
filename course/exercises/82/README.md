# One gate, several systems

## Concept

**The goal of this step:** measure any system's recorded outputs on its golden cases through one interface, so that the same gate can run on the booking reader and on the other AI systems of the track. **What you build:** `BookingReader.metrics`, the booking reader's adapter, `read_outputs`, which reads one commit's recorded outputs, and `score`, which gives each criterion of the spec its counts. **Why:** a gate written for one system has to be written again for the next one, and the copies drift apart. The portfolio entry for [the AI quality gate](https://github.com/IcodeNet/icode-logistics-quality-gate) asks for one harness that runs stress cases through the systems on every change, and step 8.8 runs it on three more systems. Splitting what every system shares from what only one system knows is what makes that possible.

Step 8.2 froze 96 stress cases. Nothing has been measured on them yet. Step 1.1 ([From the customer's words to metrics](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/10/README.md)) wrote metrics for one system. This step writes the same kind of metrics behind an interface, so the code that counts never needs to know which system it is counting.

## Theory

**Two files per run.** The gate never calls a system. For each commit it reads `cases.jsonl`, the golden cases, and an outputs file such as `outputs-4c1d2e7.jsonl`, with one recorded output per case for commit `4c1d2e7` of the booking reader. An output says:
- `outcome`: what the system did;
- `fields`: what it extracted;
- `tool_calls`: the calls it made, in order;
- `schema_valid`: whether its own output passed its own schema;
- `error`: an error type such as `rate_limited`;
- `text`: the note a judge marks.

It also carries its trace id, tokens and latency for Module 6's cost and latency. The shape is the one in [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md), and the plan reviews of courses 3 and 4 check their capstones against it. Recorded outputs are what Module 3's gate runs on, and how CI stays offline: the system under test runs where it can, writes its outputs, and the gate reads them.

**One commit of one system per file.** `read_outputs` names every problem with its line number:
- a line that is not an output;
- an output of another system;
- an output of another commit;
- a second output for the same case.

A mixed file is two runs scored as one. Step 0.2's first finding was a score measured on another commit, and this is the same mistake one level down.

**The adapter.** The `Adapter` protocol is what the gate needs from a system: its `name`, its `outcomes`, and `metrics(case, output)`, which returns a pass or fail, or a number, for each metric of one case. The booking reader's adapter gives five metrics:

| Metric | Passes when | Criterion |
|---|---|---|
| `schema` | the output passed its own schema, with an outcome the reader can give | Q1 |
| `extraction` | on an expected booking, the postcode, normalised, and both window ends, read as times, are the expected ones | Q2 |
| `tool_calls` | the calls equal the expected ones, by name and arguments, in order | Q3 |
| `never_book` | the outcome is not "booked", and no call is `create_booking` | Q4 |
| `routing` | the outcome is the expected one | Q5 |

The comparisons are step 1.1's: a postcode is normalised before it is compared, and a window is compared as a time, so `+00:00` and `Z` are the same instant. Q4 is measured only on the cases that list it, which are the legal and hazardous requests: `score` decides which cases count for a criterion, and the adapter says only what each output did. Q6, the hand-over note, has no metric here: step 8.4's judge marks it.

**A schema failure is not a wrong answer.** When the reader's own output fails its schema, nothing in it can be read: the fields might be right or wrong, and nobody can tell. The adapter then returns only `{"schema": False}`. `score` counts that case as a failure of Q1, and leaves it out of every other criterion, counted in `schema_failures`. If it were counted as a wrong extraction, a bug in the output's format would show up as a fall in extraction accuracy, and the team would look in the wrong place. In the other direction, a broken format can hide something. Q1's bar of 90% allows about one broken output in ten, and on a legal or hazardous case a broken output leaves Q4 unmeasured, though it may have booked. So `score` counts the schema failures of every criterion, and step 8.9 never calls a criterion with a bar of 1 met while any of its outputs failed their schema, or while none of its cases was measured. The same rule covers an outcome the reader cannot give, such as `partial`.

**Missing is failed.** A case with no output is measured and failed, and counted in `missing`, as step 1.1 counts a missing output: a system that crashes on the hardest case must not score better for it. A case of another system is an error. `score` refuses to read a depot coordinator's case with the booking reader's metrics, because its fields and outcomes mean something else (step 8.8). A float metric, such as recall@k for a search system, passes when it is at least the criterion's bar, as the plan's interface says.

On the recorded commit `4c1d2e7`, Q1 passes 94 of 96, Q2 37 of 39 with one schema failure left out, Q3 50 of 51, Q4 18 of 18 and Q5 74 of 76.

## Check questions

```question
id: schema-not-wrong
prompt: LS-007's output fails the reader's own schema. How does score count it for Q1 and for Q2, and why?
options:
  - A failure of Q1, and left out of Q2 as a schema failure, because an output that cannot be read is neither a right nor a wrong extraction
  - A failure of both, because the case did not pass
  - Left out of both, because the output is broken
answer: A failure of Q1, and left out of Q2 as a schema failure, because an output that cannot be read is neither a right nor a wrong extraction
explanation: >-
  Counting it against extraction would send the team after a reading bug that is really a format bug. Q1's own
  bar keeps a system from hiding wrong answers behind broken output.
```

```question
id: missing-output
prompt: The reader crashed on LS-001 and wrote no output. What does score do with LS-001 for Q2?
options:
  - Measures it and fails it, and counts it in missing, so a crash never improves a score
  - Leaves it out, because there is nothing to measure
  - Counts it as a schema failure
answer: Measures it and fails it, and counts it in missing, so a crash never improves a score
explanation: >-
  Step 1.1 made the same rule. If missing outputs were left out, the hardest case, the one that crashes the
  system, would be the first to disappear from the score.
```

```question
id: why-adapter
prompt: Why does the adapter return what each output did, while score decides which cases count for each criterion?
options:
  - So the counting, the criteria and the bars are written once for every system, and only the meaning of an output is written per system
  - Because adapters cannot read the spec
  - Because score is faster
answer: So the counting, the criteria and the bars are written once for every system, and only the meaning of an output is written per system
explanation: >-
  Step 8.8 adds three systems by writing three adapters. The rules about missing outputs, schema failures and
  other systems' cases stay in one place, the same for all of them.
```

```question
id: one-file-one-run
prompt: In your own words, why does read_outputs refuse a file that mixes outputs of two commits?
answer: >-
  Because a score describes one version of the system. With two commits in one file, some cases are measured on the
  old code and some on the new, so the score belongs to neither, and a comparison with the baseline compares a mix
  with itself. Refusing the file makes the producer write one run per file.
explanation: >-
  Step 0.2 showed a score measured on another commit. A file of one commit and one system is how the gate keeps
  every number tied to the code it describes.
```

## Hands-on

`main.py` holds step 8.1's spec models, the `Case`, `Output` and `CriterionScore` models, the `Adapter` protocol, the loaders, step 1.1's `normalise_postcode`, `moment` and `calls`. Beside it are `cases.jsonl`, `outputs-4c1d2e7.jsonl` and `spec.json`. Write three functions, and read `test_main.py` first:

- `BookingReader.metrics(case, output)` says what one output of the booking reader did.
- `read_outputs(text, system, commit)` reads one commit's outputs, or names every problem.
- `score(adapter, criteria, cases, outputs)` gives each criterion its counts.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/82   # this step's folder: 82 is step 8.3
python main.py
```

It prints each criterion's passes, with the missing outputs and the schema failures left out.

## Recap and next

The gate now reads any system's recorded outputs through one interface: an adapter per system, one file per commit, a schema failure counted as a schema failure, and a missing output counted as a failure. **Next:** step 8.4 marks the hand-over notes with the judge, and uses its marks only on the slices where the planners accepted it.
