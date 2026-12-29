# Eval gates and production monitoring

An AI system that works in a demo still has to be shown to work before it is released, and kept working after, while the prompt is edited, the provider updates the model and customers start writing in ways nobody tested. Nothing crashes when the answers get worse. This course teaches the engineering that turns "it works" into a number the customer agreed to, checked on every change and watched every day in production.

**The goal:** prove that an AI system works and keep proving it, in Python: turn a customer's success criteria into versioned golden sets, score answers with code checks and with an LLM judge checked against the customer's own experts, block a change in CI when it makes the system worse, trace every request in production with [OpenTelemetry](https://opentelemetry.io/docs/languages/python/) (and [Langfuse](https://langfuse.com/self-hosting), self-hosted and optional), score live traffic, raise alerts when inputs drift or cost climbs, and write it all into the contract with the customer.

**Who it is for:** people who have finished [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python) and [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), courses 1 and 2 of the track, or who already work the way they teach, and who know the ideas of evals from [AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals). This course uses those and links back to them rather than teaching them again.

**What you build:** the acme-logistics AI quality gate, the capstone. acme-logistics is an invented freight company; its booking reader turns a customer's delivery request into a booking, or hands it to a planner. By the end, every change to it, and to the other AI systems of the track's capstones, runs through one gate: versioned golden sets, a checked judge, a regression gate in GitHub Actions, traces and live scores in production, drift and cost alerts, and an eval spec the customer signs. It is the first version of [Logistics 5, icode-logistics-quality-gate](https://github.com/IcodeNet/icode-logistics-quality-gate) in iCode's logistics portfolio.

**Why:** a customer cannot tell whether a change made its AI system worse until complaints arrive. At the end you can show an employer or a customer a gate, with numbers they agreed to, that stops a bad change before release.

**Free and offline.** There is no account, no API key and no charge. In every test the system under test and the judge are played by recorded replies, so the tests run offline, give the same answer every time and cost nothing; traces go to OpenTelemetry's in-memory exporter, and CI never calls a provider or a tracing server. Trying a real model as a judge is optional: free with Ollama on your own computer, or with your own Anthropic or OpenAI key in a step marked **paid-optional**, read from the environment and never committed. Every customer, request, consignment and postcode is made up. `npm run setup` installs the packages the lessons use into the course's own Python environment, at the versions pinned in [`pyproject.toml`](pyproject.toml) and [`requirements.lock`](requirements.lock).

Every lesson connects a concept, the theory with links to official sources, check questions with explained answers, and a coding task with tests, in [Icode Workshop](https://github.com/IcodeNet/Icode-workshop), the course engine. The plan of the whole course is [`docs/course-plan.md`](docs/course-plan.md).

## The lessons

| # | Lesson | The idea | You build | Status |
|---|---|---|---|---|
| 0.1 | Start here | The goal, the main terms and the path, and what makes a success criterion checkable | A check of the customer's criteria that counts bars in whole cases, exactly | Written |
| 0.2 | A score that is not evidence yet | A true 92% can describe another commit, cases the prompt already holds, an unchecked judge, and traffic the set never tries | An audit of the team's report from the files behind it | Written |
| 0.3 | Recap | What Module 0 solved | | Written |
| 1.1 | From the customer's words to metrics | A metric per field, normalised before it is compared, and a missing output counted as a failure | Field metrics for the booking reader and a score per criterion | Written |
| 1.2 | A case schema with slices | A golden set is data with bugs: refuse each broken case when it is loaded, and check every criterion has cases in its slices | A JSON Lines loader with a Pydantic schema, and a coverage check | Written |
| 1.3 | Cases from production, safely | Real requests make the best cases once people's details are out and copies are gone | Consistent redaction, a duplicate key, and candidates with their source | Written |
| 1.4 | A versioned set, checked against every prompt | A content hash that changes with any case, and no comparing scores across sets | A canonical set hash, a leak check across prompt versions, and a guarded comparison | Written |
| 1.5 | How many cases: an interval, not a point | Wilson's interval: met, not met, or not shown, and the cases a bar needs | An interval, a verdict and a set size | Written |
| 1.6 | Recap | What Module 1 solved | | Written |
| 2.1 | A judge in Python, on recorded replies | A structured verdict with its rubric version and answering model; every failed judge call is "no verdict", never a pass | A judge through the Anthropic SDK, played by recorded replies, and a tally | Written |
| 2.2 | Checking the judge against the customer's experts | The lenient rate on the planners' failed notes, slice by slice, with an interval and a rule agreed in advance | Per-slice counts, a lenient rate and a written decision per slice | Written |
| 2.3 | The judge's own regression set | Catch the provider moving the model alias, replay the frozen sample, and refuse a judge that regresses on any slice | A model alert, lenient counts per slice and a regression check | Written |
| 2.4 | What a judge costs, and how to spend less | Code checks first, a cache keyed by rubric, model and text, and a budget checked before the call | A cache key, a cheap check and a budgeted judge run | Written |
| 2.5 | Recap | What Module 2 solved | | Written |
| 3.1 | The eval as a pytest suite | One test per golden case with its slices, failures kept apart from a broken eval, and every result written to a file | Parametrised cases, failure messages and a pytest plugin that records results | Written |
| 3.2 | Against the baseline: a paired comparison | Case by case against main, the exact sign test on the changed cases, and an honest "inconclusive" | A sign test and a gate that passes, blocks or says inconclusive | Written |
| 3.3 | Flaky cases | Cases a real model passes only sometimes, set aside with an owner and an end date, never a "never" case | Flaky-case detection and a checked quarantine list | Written |
| 3.4 | The gate in GitHub Actions, and who may move the bar | The baseline from a push run on the base branch, the decision in the step summary, inconclusive decided by a named owner, and the gate, golden sets, workflows, eval code and recorded outputs changed only by their owners, on their own | A baseline choice, an override check, the gate's exit code and a protected-change check | Written |
| 3.5 | Recap | What Module 3 solved | | Written |
| 4.1 | Spans from Python, tested in memory | A trace of every request, with a span for the request, the model call and the booking, and a caught failure marked on its own span | A tracer provider and a traced request handler, read through an in-memory exporter | Written |
| 4.2 | Names everyone reads the same way | The model call under the GenAI convention names: the model asked for and the one that answered, why it stopped, its tokens and the error | Request and response attributes, a traced model call and a naming check | Written |
| 4.3 | One trace across a service and a worker | The W3C `traceparent` from the caller through the FastAPI service and a queue to the worker | Context read from HTTP headers, written into messages and continued in the worker | Written |
| 4.4 | What never leaves the customer | Every span redacted at the export boundary: names, contact details and free text replaced, in attributes, events and the status | A redacting span processor | Written |
| 4.5 | Sampling, and export to Langfuse | Every error and hand-over kept and a share of the rest, decided when the trace ends; the kept traces sent over OTLP with the key in the environment | A tail sampler and an OTLP exporter for Langfuse | Written |
| 4.6 | Recap | What Module 4 solved | | Written |
| 5.1 | Checks on every request | Checks that need no answer key, kept as scores under the trace id, that never change or stop a booking | Three live checks, scores that survive a broken check, a store that is down or tracing turned off, and the failed checks on the span | Written |
| 5.2 | A judge on a sample, within a budget | Every slice judged enough, the rest in proportion, chosen by trace id, and the rates weighted back to the day | A stratified allocation, a reproducible choice and a weighted estimate | Written |
| 5.3 | A review queue | Failed checks, judge fails, disagreements and a random share, each with an owner, a deadline and a redacted view | Review reasons, a queue with owners and deadlines in UTC, and an overdue list | Written |
| 5.4 | From a reviewed failure to a golden case | A reviewed failure becomes a case in a new set version, and the fix is measured against it before the gate | A case from a review, the next set version and the checks before the gate | Written |
| 5.5 | Recap | What Module 5 solved | | Written |
| 6.1 | Input drift: the mix of requests | This week's share of each slice against the golden set and last month, as the population stability index, with every new or gone slice named and no index in a quiet week | An index, its level and a weekly drift report | Written |
| 6.2 | Score drift | Each slice's pass rate over a rolling week, worse only when the whole of Wilson's interval is below its own baseline, on enough requests | A rolling window, a status per slice and a report that never pools slices | Written |
| 6.3 | Cost and latency from spans | Tokens from the GenAI convention names, priced by the model that answered with cached tokens at their own price, and the 95th percentile beside the mean | Token counts, a call's cost, a nearest-rank percentile and a report per customer and day | Written |
| 6.4 | Burn-rate alerts | An error budget and a cost budget, and the Google SRE workbook's rules on how fast each is used, over a long and a short window together | Thresholds, windows, two burn rates and the rules that fire | Written |
| 6.5 | Alert rules as tested code | Rules with a threshold, a minimum count, a quiet period, an owner and a runbook, checked when loaded and run on recorded hours, with examples redacted | A rule check, a firing test and an evaluator that sends at most one message per quiet period, counted from the last message, reminders included | Written |
| 6.6 | Recap | What Module 6 solved | | Written |
| 7.1 | The eval spec | The criteria, set versions, bars, owners on both sides, the judge's slices, the data that leaves the service and the rule for disputes, in one versioned file named by the statement of work | A schema check, checks across files, a SHA-256 of the spec and a check of the statement of work | Written |
| 7.2 | The acceptance run and its report | One run on the agreed commit and set version, and a report with each criterion's interval, bar and met, not met or not shown in words, and every failure by slice | A check of the run, a result per criterion, failures by slice and the report the customer signs | Written |
| 7.3 | Change control | A new bar, set version, model or judge approved by both owners and applied as a new spec version, with every report saying which version it measured | A change check, the next spec version with its decision, and the report's first line | Written |
| 7.4 | Quality after go-live | Service levels per slice on live traffic, never the golden set, measured each week, with a review after a missed week and the slice handed to planners after two | A level check, a week's result, the agreed actions and a weekly report | Written |
| 7.5 | What evals cannot promise | The limits of the evidence, in the spec and in every report: thin slices, a bar of 1, slices where the judge does not count, requests never seen, and what a passing gate does not say | Four kinds of limit and the customer's report with every one of them | Written |
| 7.6 | Recap | What Module 7 solved | | Written |
| 8.1 | The brief and the eval spec | The customer's brief as criteria with a metric, a versioned set, a bar, slices and an owner on each side, written into the spec whole or not at all | A criterion check, version 1 of the gate's spec and the cases each criterion needs | Written |
| 8.2 | Stress cases | 96 logistics stress cases, each expecting what its kind demands: a partial postcode handed over, a rate-limited booking tried once | A case check, a coverage check and a set frozen by its hash | Written |
| 8.3 | One gate, several systems | Recorded outputs read through an adapter per system, a missing output failed and a schema failure never a wrong answer | The booking reader's adapter, an outputs reader and a score per criterion | Written |
| 8.4 | The judge for hand-over notes | The judge accepted slice by slice, a newer snapshot checked first, and its marks used only where it is accepted | Lenience per slice, accepted slices, judge regressions and the notes' marks | Written |
| 8.5 | The gate in CI | "Never" read from the spec and checked before any count, quarantine with owners, the sign test and the job's summary | A never list, the gate, the step summary and the exit status | Written |
| 8.6 | Traces and live scores | Redaction as the only way to the exporter, checks under the trace id, and a judged sample by outcome and trace id | A tracer provider, a traced and scored request, and the judge's sample | Written |
| 8.7 | Drift, cost and the dashboard data | The mix, each slice above its minimum count, the budget's burn over two windows, and one document with every alert and its owner | A mix status, a slice status, a cost status and the dashboard's data | Written |
| 8.8 | The other capstones | The same gate on the guest message assistant, the depot coordinator and council search, each through its own adapter | Three adapters, the adapter for a system and a gate over every suite | Written |
| 8.9 | Acceptance and handover | Met, not met or not shown on the agreed run, and a handover note that agrees with the spec in every promise it repeats | A result per criterion, the acceptance report and a handover check | Written |
| 8.10 | Recap | What Module 8 solved |  | Written |

The # column is the step number that the workshop shows: the module, a dot, and the step's place in the module.

## Where this course fits

It is course 5 of the **forward deployed AI engineer** track. A forward deployed engineer works inside a customer's organisation: they find the problem, build a working AI system, take it into production and stay until the customer's team has adopted it.

1. [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python): the engineering under every AI system.
2. [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models): calling hosted models safely.
3. [MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents).
4. [Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval).
5. **This course:** proving the system works before release, and watching it after. Its capstone builds the first version of the AI quality gate, [icode-logistics-quality-gate](https://github.com/IcodeNet/icode-logistics-quality-gate), a project in iCode's logistics portfolio.
6. [Data pipelines for AI](https://github.com/IcodeNet/icode-course-fde-data).
7. [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship).
8. [The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone).

The ideas this course builds on are taught elsewhere, and linked from each lesson: golden sets, checks, pass rates, judges, calibration, judge bias and traces in [AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals); a first test and trace of an agent in lessons 13 and 14 of [LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course); and the Langfuse product in [Langfuse 101](https://github.com/IcodeNet/langfuse-101).

## What you need

- **Python 3.12 or later**, from [python.org](https://www.python.org/downloads/).
- **Node.js 22.13 or later**, with npm. You write Python; Node.js runs Icode Workshop.
- **Git.**
- **Optional: [Ollama](https://ollama.com/download)**, to try a judge on a real model for free. `npm run local-model` checks it and prepares the course's model. No test needs it.

## Start

```sh
git clone https://github.com/IcodeNet/icode-course-fde-evals.git
cd icode-course-fde-evals/course
npm run help     # shows the set-up step by step; it only looks, so run it whenever you are unsure
npm run setup    # installs the course engine and a private Python environment in course/.venv
npm run doctor   # checks the engine, Node.js, Python, the packages, and whether Ollama runs (optional)
npm start        # opens the workshop at http://127.0.0.1:5173
```

Run every `npm` command in the `course` folder. `npm run setup` installs the exact package versions from `requirements.lock` into a virtual environment, a private folder of Python packages, so nothing is installed system-wide. It then checks that the installed versions are the ones the lock pins (`icode/lock_check.py`); pip checks a package's hash, its fingerprint in the lock, only when it downloads it, so to reinstall everything from the lock, delete `course/.venv` and run `npm run setup` again.

Pick a lesson, edit **Your code**, then choose **Run tests**. Your work is saved in `course/.workshop/`, which git ignores. **Reset your code to the starter** brings the starter back and keeps a backup.

Each lesson has commands to run yourself, in the step's own folder:

```sh
cd course
source .venv/bin/activate                          # Windows: .venv\Scripts\activate
cd .workshop/tracks/python/playgrounds/02          # the step's folder: 02 for step 0.2
python main.py
```

The folder is the step's ID; [`docs/authoring.md`](docs/authoring.md#reserved-ids) lists every ID with its step number.

### Run it in the cloud (GitHub Codespaces)

[![Open in GitHub Codespaces](https://github.com/codespaces/badge.svg)](https://codespaces.new/IcodeNet/icode-course-fde-evals)

The dev container comes with Node.js 22, Python 3.12 and Git. When the codespace is created it runs `cd course && npm run setup`; each time a client attaches, the workshop starts and opens in a browser tab (port 5173). Keep the forwarded ports private, the default. A codespace runs under your own GitHub account and uses its monthly allowance ([how Codespaces use is measured](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces)). Stop it when you take a break. Your progress in `course/.workshop/` lives in the codespace, not in git, so pushing does not save it, and deleting the codespace deletes your progress. Before you delete it, download that folder or copy the files you want to keep.

## Course commands

From `course/`:

| Command | What it does |
|---|---|
| `npm run help` | A set-up tutorial in the terminal: shows what is done, explains each step and gives the next command. It changes nothing |
| `npm run setup` | Installs the engine and the Python environment, with Pydantic, packaging, the Anthropic SDK and httpx2, FastAPI, the OpenTelemetry SDK and its OTLP exporter, pytest, uv, ruff and mypy |
| `npm run doctor` | Checks the engine, Node.js, Python, the packages and the uv, ruff and mypy commands, and says whether Ollama runs |
| `npm run local-model` | Optional: checks Ollama, starts it, and downloads the course's free model, llama3.2. It installs no program itself |
| `npm start` | Starts the workshop |
| `npm run validate` | Checks the course structure and the check questions |
| `npm run typecheck` | mypy in strict mode on each solution's code, then `ruff check` and `ruff format --check` |
| `npm test` | Checks that every starter fails, every solution passes, and the learner journey works. Each step runs within its own time limit, the one a learner gets: 15 seconds, or the `testTimeoutSeconds` in its `lab.json` |
| `npm run test:tools` | Unit tests for the course's runner scripts, then the repository's own tests |
| `npm run test:browser` | The learner journey in the real workshop, in a headless browser (`npx playwright install chromium` once first) |
| `npm run certificate -- --name "Your name"` | Issues a certificate once every coding task passes |

The repository's own tests, in [`tests/`](tests/), check that the pins agree, that every step has the same tests and given files in its starter and solution, that no file holds anything that looks like a key, that a step which could reach a paid service says so, and that each lesson's tests catch the bugs planted in copies of its solution.

## Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push and pull request: the link checker's unit tests and a JSON check of the manifests (`verify`), then set-up, the doctor, `typecheck`, the tooling and repository tests, `validate`, the engine acceptance and the browser acceptance (`course`). No step needs provider access, an API key, Ollama or Langfuse. Set-up and the browser install (`npx playwright install --with-deps chromium`) download packages, so they need the network; the tests after them do not. [`.github/workflows/links.yml`](.github/workflows/links.yml) checks external links in changed Markdown files on pull requests, and every link every night.

## Reporting a problem

In the workshop, the flag in each step header (**Report a problem with this step**) opens a new issue with the step and versions filled in. You can also open one from [Issues](https://github.com/IcodeNet/icode-course-fde-evals/issues/new/choose). Never include keys, tokens or personal data.

## Licence

[MIT](LICENSE), copyright iCode.net Limited.
