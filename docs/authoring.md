# Authoring a course

A short guide to building a course from this template. The engine's own reference is `docs/course-authoring.md` in the [Icode Workshop repository](https://github.com/IcodeNet/Icode-workshop), with check questions in `docs/check-questions.md` and actions, indicators and sidecars in `docs/course-operations.md`.

All commands run in `course/`.

## How the course is laid out

```text
course/
  course.json              title, repository, tracks, modules and step order
  exercises/NN/
    lab.json               title, description, runtime, entry, test script
    README.md              the lesson
    problem/               failing starter (main.py), tests (test_main.py), pytest.ini, given files (golden sets, recorded replies)
    solution/              passing solution, the same tests, pytest.ini and given files
  icode/                   runner scripts, the Python environment (python-env.mjs, with lock_check.py, which checks the installed versions against requirements.lock) and the engine pin (engine.json)
pyproject.toml             the course's libraries and tools, pinned exactly, and the ruff settings for the repository
requirements.lock          every Python package, pinned; `npm run setup` installs it into course/.venv
tests/                     the repository's own tests: pins, step shape, library behaviour and planted bugs
```

Learners see step numbers within each module (`0.1`, `1.1`): the number at the start of the module title, a dot, and the step's position in the module. Folder IDs are internal two-digit IDs, unique across the course.

The rule for folder IDs: a block per module, ascending, recap last; never reuse an ID a published course has used, so gaps are fine. Each module owns the block `M0`–`M9`, where M is its number (Module 1 owns `10`–`19`, Module 2 owns `20`–`29`). Its steps take IDs in ascending order, and its recap is the module's last step. A new course starts each block at its first ID, with Module 0 starting at `01`. Once a course is published, keep its step IDs. Step IDs rise in order within a module; only the recap may sit out of order. Never reuse an ID a published course has used. To add a step later, pick an unused ID that keeps the order. Numbering steps with spare IDs between them (for example `10`, `12`, `14`) leaves room. The engine keeps a learner's saved code, completion and recap answers under the step ID: renumbering a published step loses them, and reusing an old ID shows one step's saved work on another. Write a step as its learner number, such as step 1.2, and give the folder ID only where a path needs it.

### Reserved IDs

Every folder ID this course uses, with its learner number. Add a line when a step is added, and never take a line out: an ID stays reserved once a published course has used it.

| Folder ID | Step | Title |
|---|---|---|
| `01` | 0.1 | Start here: the goal, the terms and the path |
| `02` | 0.2 | A score that is not evidence yet |
| `09` | 0.3 | Recap: what we learned (Module 0) |
| `10` | 1.1 | From the customer's words to metrics |
| `12` | 1.2 | A case schema with slices |
| `14` | 1.3 | Cases from production, safely |
| `16` | 1.4 | A versioned set, checked against every prompt |
| `18` | 1.5 | How many cases: an interval, not a point |
| `19` | 1.6 | Recap: what we learned (Module 1) |
| `20` | 2.1 | A judge in Python, on recorded replies |
| `22` | 2.2 | Checking the judge against the customer's experts |
| `24` | 2.3 | The judge's own regression set |
| `26` | 2.4 | What a judge costs, and how to spend less |
| `29` | 2.5 | Recap: what we learned (Module 2) |
| `30` | 3.1 | The eval as a pytest suite |
| `32` | 3.2 | Against the baseline: a paired comparison |
| `34` | 3.3 | Flaky cases |
| `36` | 3.4 | The gate in GitHub Actions, and who may move the bar |
| `39` | 3.5 | Recap: what we learned (Module 3) |
| `40` | 4.1 | Spans from Python, tested in memory |
| `42` | 4.2 | Names everyone reads the same way |
| `44` | 4.3 | One trace across a service and a worker |
| `46` | 4.4 | What never leaves the customer |
| `48` | 4.5 | Sampling, and export to Langfuse |
| `49` | 4.6 | Recap: what we learned (Module 4) |
| `50` | 5.1 | Checks on every request |
| `52` | 5.2 | A judge on a sample, within a budget |
| `54` | 5.3 | A review queue |
| `56` | 5.4 | From a reviewed failure to a golden case |
| `59` | 5.5 | Recap: what we learned (Module 5) |
| `60` | 6.1 | Input drift: the mix of requests |
| `62` | 6.2 | Score drift |
| `64` | 6.3 | Cost and latency from spans |
| `66` | 6.4 | Burn-rate alerts |
| `68` | 6.5 | Alert rules as tested code |
| `69` | 6.6 | Recap: what we learned (Module 6) |
| `70` | 7.1 | The eval spec |
| `72` | 7.2 | The acceptance run and its report |
| `74` | 7.3 | Change control |
| `76` | 7.4 | Quality after go-live |
| `78` | 7.5 | What evals cannot promise |
| `79` | 7.6 | Recap: what we learned (Module 7) |
| `80` | 8.1 | The brief and the eval spec |
| `81` | 8.2 | Stress cases |
| `82` | 8.3 | One gate, several systems |
| `83` | 8.4 | The judge for hand-over notes |
| `84` | 8.5 | The gate in CI |
| `85` | 8.6 | Traces and live scores |
| `86` | 8.7 | Drift, cost and the dashboard data |
| `87` | 8.8 | The other capstones |
| `88` | 8.9 | Acceptance and handover |
| `89` | 8.10 | Recap: what we learned (Module 8) |

The free IDs `03`–`08`, `11`, `13`, `15`, `17`, `21`, `23`, `25`, `27`, `28`, `31`, `33`, `35`, `37`, `38`, `41`, `43`, `45`, `47`, `51`, `53`, `55`, `57`, `58`, `61`, `63`, `65`, `67`, `71`, `73`, `75` and `77` leave room for steps added later. Module 8 uses every ID from `80` to `89`, so a step added to it later takes a new ID only if a published ID is never reused.

## Plan the course

Write the plan before the lessons: problem, goal, main terms, before, lessons, ends with, next. [AGENTS.md](../AGENTS.md) has three worked examples and one to avoid, under "Plan a course from these examples".

## Write the opening first

Module 0 comes before every lesson. Its first step answers four questions for someone who has just arrived: what the course is for, what the main terms mean, how the lessons lead to the goal, and where the course sits on the path to becoming an AI engineer. Three paragraphs start with fixed words, which `npm test` looks for: **The goal.**, **The main terms.** and **Where this course fits.** Step 1.1 then starts by linking back to it.

The workshop also has a home page, which opens before any step. It shows `course/exercises/README.md` above the outline, and the `subtitle` from `course.json` under the title. Put the same three paragraphs there in short: one sentence, a small table and a numbered list of the path are enough.

[Prompt engineering with local models](https://github.com/IcodeNet/icode-course-prompt-engineering/blob/main/course/exercises/00/README.md) is a complete example.

## Add a module

1. Reserve a block of step IDs for it, with room to grow (for example `20`–`29` for Module 2).
2. Add the module to `modules` in `course/course.json`. Its title starts with its number: `"Module 2 · Evaluation"`.
3. Add its steps (below), ending with one recap.

## Add a step

1. Create `course/exercises/NN/` with:
   - `lab.json`: `schemaVersion` 1, `title`, `description`, `"runtime": "python"`, `"entry": "main.py"`, and an optional one-line `task`. The workshop runs `python3 -m pytest -q` in the step's folder, with `course/.venv` first on `PATH`.
   - `testTimeoutSeconds`, an optional field in `lab.json` (not a file), set only when a step's starter or solution needs more than the workshop's default limit, with room to spare. It says how long the step's tests may run before the workshop stops them, as a whole number of seconds from 1 to 600. Without it, a Python step's tests stop after 15 seconds. Measure both the step's starter and its solution, because `npm test` runs both under the same limit and needs the starter to finish as failed, not stopped; then set about twice the slower of the two, rounded up: step 2.1, a judge in Python on recorded replies, runs in up to 12 seconds on a busy computer and sets 30. `npm test` runs every step with its own limit, the one a learner gets. The field needs the engine at commit `a637631` ([Icode Workshop pull request 113](https://github.com/IcodeNet/Icode-workshop/pull/113)) or later, pinned in `course/icode/engine.json`; an older engine ignores it and keeps 15 seconds.
   - `README.md`: `# <title>`, then `## Concept`, `## Theory`, `## Check questions` (3–5 `question` blocks), `## Hands-on` and `## Recap and next`.
   - `problem/main.py`: every function to write raises `NotImplementedError("Not implemented: <name>")`.
   - `problem/test_main.py`: pytest tests that are the specification. They need no network, no key and no money: the model is played by recorded replies or replies made in the test (below).
   - Given data files, when the step needs them: a golden set as JSON Lines (`golden.jsonl`, one case per line), recorded outputs of the system under test, recorded judge verdicts, or recorded replies (`recorded.json`: each entry is `{"status": ..., "headers": {...}, "body": {...}}`, with the body in the exact shape the provider's API sends and synthetic ids such as `msg_acme_…`).
   - `problem/pytest.ini`: `[pytest]` with `addopts = --tb=short`.
   - `solution/`: the same files, with a passing `main.py`. Every other file is identical to `problem/`; `tests/test_steps.py` checks it.
2. List the step in its module in `course/course.json`, in ascending ID order, before the module's recap.
3. Check questions are fenced `question` blocks of YAML (`prompt`, optional `options`, `answer`, `explanation`, optional `id`). Quote a value that contains `: `, or rephrase it. Prefer the option text as the `answer`, and give each question a stable `id`.

## Play the model in a test

Every test plays the system under test and the judge; none calls a provider or a tracing server.

- **The system's outputs** are recorded: a file of what the system answered for each case, so an eval's code is tested on known answers, including the wrong ones.
- **A model called through an SDK**, such as a judge, is played as course 2 teaches ([step 0.2 of course 2](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/02/README.md)): an `httpx2.MockTransport` behind a client with a fake key and `max_retries=0`.
- **Traces** go to OpenTelemetry's `InMemorySpanExporter`, which the test reads. Langfuse is never needed by a test.

A lesson that shows a real model answer gives Ollama (`npm run local-model`) as the free way, and a paid key only as an extra, read from the environment, in a step marked `paid-optional`.

## Plant bugs

For each mistake a lesson warns about, add a case to `PLANTED` in `tests/test_planted_bugs.py`: the step, the mistake in a few words, a line of the solution's `main.py`, and the buggy line. The test copies the solution, plants the bug and expects the step's own tests to fail. If they pass, the specification has a gap: add a test to the step.

## Add a recap

Each module ends with exactly one recap step:

- `lab.json` has `"isRecap": true`, `"entry": "notes.md"`, a `task`, and no `testScript`.
- `problem/` and `solution/` each hold only `notes.md`, with the same content.
- `README.md` is titled `# Recap: what we learned` and has `## What each step solved` (the problem, our approach, and what changes in production, per step), `## Check questions` and `## Further reading`, and no `## Hands-on`.

## Mark a paid step

A step that can cost money declares `cost` in `lab.json`, and the workshop shows a notice in its header before anything is created:

```json
"cost": { "kind": "paid-optional", "note": "The live tests use cloud resources that cost money. The offline tests are free.", "link": "Cloud set-up and shutdown" }
```

`kind` is `paid` (the step itself uses paid resources) or `paid-optional` (only its live tests do). The lesson states what is created, how it is charged, how to shut it down and how to verify nothing remains. Set-up and shutdown scripts run as course actions in `course.json`, with a typed confirmation for anything destructive, and an indicator banner shows while resources exist (see the engine's `docs/course-operations.md`). A free course has none of these.

A paid **course** (one sold rather than free) is a separate matter: its repository is private and its `LICENSE` is replaced before anything is published.

## Microsoft Learn boxes (optional)

A step may list up to three Microsoft Learn pages in `learn` in its `lab.json`. `npm run learn:write` renders them as a "Learn alongside" box before the check questions, and `npm run test:tools` checks every list and box.

The box accepts Microsoft material only: pages on `learn.microsoft.com` and repositories in Microsoft's GitHub organisations (`HOSTS` in `course/icode/learn.mjs`). Link any other reading from the lesson text or the recap's Further reading. `RETIRED` in the same file lists retired Learn pages that still answer with status 200; keep it.

## Validate and test

```sh
npm run validate        # structure, manifests and check questions
npm run typecheck       # mypy --strict on each solution's code, then ruff check and ruff format --check
npm test                # starters fail on Not implemented, solutions pass, learner journey
npm run test:tools      # runner script unit tests, then the repository's own pytest
npm run test:browser    # the real workshop UI in a headless browser (npx playwright install chromium, once)
node --test ../scripts/check-links.test.mjs
node ../scripts/check-links.mjs --files exercises/NN/README.md   # links in one lesson
```

From the repository root, with the course's environment:

```sh
course/.venv/bin/python -m pytest       # the repository's own tests: pins, step shape, planted bugs
course/.venv/bin/ruff check .           # lint every starter and solution
course/.venv/bin/ruff format --check .
```

## Publish checklist

- [ ] The README has the course's own title, repository URL, licence, Codespaces badge and mission.
- [ ] No example step remains, and no lesson says "Example step".
- [ ] CI is green on `main`: `verify`, `course` and link health.
- [ ] Every step that can use a paid key declares `cost` with `"kind": "paid-optional"`, says what a call costs, and its tests pass without the key.
- [ ] No test and no CI step calls a provider.
- [ ] No secrets, personal data or real customer data; examples use synthetic data.
- [ ] Lessons are in the present tense.
- [ ] The learner review in [`learner-review-rubric.md`](learner-review-rubric.md) passes, with findings fixed or recorded.
- [ ] Free course: the repository is public and keeps the MIT licence. Paid course: the repository is private and carries its commercial licence.
