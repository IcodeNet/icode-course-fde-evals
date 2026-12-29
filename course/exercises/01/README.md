# Start here: the goal, the terms and the path

## Concept

An AI system that works in a demo still has to be released, and someone has to decide that it is good enough. Without evidence, that decision is a feeling: "it looked fine on the examples we tried". After release the system keeps changing under you. The prompt is edited, the model is updated by the provider, and customers start writing in ways nobody tested, and nothing crashes when the answers get worse. This course teaches the engineering that turns "it works" into a number the customer agreed to, checked on every change and watched every day in production.

**The goal.** By the end of this course, you prove that an AI system works and keep proving it, in Python: you turn a customer's success criteria into versioned golden sets, score answers with code checks and with an LLM judge that you have checked against the customer's own experts, block a change in CI when it makes the system worse, trace every request in production with OpenTelemetry, score live traffic, raise alerts when the inputs drift or the cost climbs, and write all of it into the contract with the customer. Every test runs offline on recorded replies, at no cost. The capstone is the acme-logistics AI quality gate: one gate, run on every change, for a synthetic freight company's AI systems, and the first version of [icode-logistics-quality-gate](https://github.com/IcodeNet/icode-logistics-quality-gate). Why: nothing crashes when answers get worse, so a customer needs numbers it agreed to; at the end you can show a gate that produces them.

**Who it is for.** You write production Python and call models from it: you have finished [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python) and [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models), courses 1 and 2 of the track, or you already work the way they teach (uv, ruff, mypy, Pydantic, pytest with fakes, FastAPI, and model calls played by recorded replies). You also know what an eval is: a fixed set of cases, a check for each, and a pass rate. [AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals) teaches those ideas, in TypeScript. This course uses them and links back to them rather than teaching them again. You need no API key and no knowledge of how models work inside.

**How it runs.** Every example follows acme-logistics, an invented freight company with depots in the English Midlands. Its first AI system is the **booking reader**: it reads a customer's delivery request ("4 pallets to CV9 4ZX on Tuesday between 9 and 12") and fills in a booking, or hands the request to a planner, a person in the bookings team. Every customer, request, consignment and postcode is made up. `npm run setup` installs the course's packages into its own Python environment. In every test the system and the judge are played by **recorded replies**: answers saved once as files and read back, so the tests run offline, give the same answer every time and cost nothing.

```text
Module 0   start here: the goal, the terms, and a score that is not evidence yet
Module 1   success criteria as golden sets: from the customer's words to versioned cases
Module 2   LLM judges you have checked: a judge in Python, checked against the customer's experts
Module 3   regression gates in CI: pytest as the gate, a baseline, flaky cases, and who may move the bar
Module 4   tracing in production with OpenTelemetry: spans, names, context, redaction, sampling, Langfuse
Module 5   scoring live traffic: checks on every request, a judge on a sample, a review queue, new cases
Module 6   drift and cost alerts: inputs and scores that move, cost and latency, alerts that are tested
Module 7   evals as the contract: the eval spec, the acceptance run, change control, quality after go-live
Module 8   capstone (advanced): the acme-logistics AI quality gate
```

Modules 0 to 8 are written, and [the course plan](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/docs/course-plan.md) describes each one. Each module starts with what the module before it leaves unsolved.

**New to Icode Workshop?** Watch how it works before you go on: the [short video](https://cdn.jsdelivr.net/gh/IcodeNet/Icode-workshop@bd0797be1fec09676fd2e42664b6fc4026d1062d/docs/video/workshop-how-it-works-90s.mp4) (1 minute 24 seconds) or the [full tour](https://cdn.jsdelivr.net/gh/IcodeNet/Icode-workshop@bd0797be1fec09676fd2e42664b6fc4026d1062d/docs/video/workshop-how-it-works-3min.mp4) (3 minutes 20 seconds). Both show how to read a lesson, run the tests, reset your code and compare it with the solution. They are filmed in another iCode course, so the lessons look different and the buttons are the same. The voice is AI-generated, and [captions](https://github.com/IcodeNet/Icode-workshop/tree/main/docs/video) are available.

## Theory

**The main terms.** These come up in every module.

| Term | What it means | At acme-logistics |
|---|---|---|
| Success criterion | One thing the customer needs the system to do, written so that a test can check it: what is checked on each case (the metric), on which cases (the golden set), how many must pass (the bar), and who accepts the result (the owner) | "The postcode is read correctly in at least 98% of the 120 cases of bookings-golden@v1", accepted by the Head of Operations |
| Golden set | A fixed, versioned set of cases chosen on purpose, each with its input and what a good answer is. "Golden" means trusted, not large | 120 delivery requests, each with the booking a planner would make |
| Check | Code that marks one answer pass or fail, the same way every time | The booked postcode equals the expected one, after both are written the same way |
| LLM judge | A second model that marks what a check cannot, such as whether a hand-over note to a planner says why. Its marks are evidence only once they agree with the customer's experts | A judge reads the note and says pass or fail, with a reason |
| Regression gate | A rule, run in CI on every change, that compares the change's results with the last accepted ones (the baseline) and blocks the change when it makes the system worse | A prompt edit that breaks two legal-document cases cannot be merged |
| Trace and span | A trace records one request through the system in production. Each step inside it, such as a model call, is a span with its timing, tokens and outcome. OpenTelemetry is the open standard for both | One trace per delivery request, with a span for the model call and one for the booking |
| Live score | A check or a judge's mark attached to a real request's trace after release, so quality is measured on real traffic, not only on the golden set | Every booking is checked for a valid postcode; one in fifty is sent to the judge |
| Drift | The live inputs or scores moving away from what the golden set and the baseline describe | Requests by WhatsApp grow from nothing to one in seven |
| Alert | A rule on live scores, drift, cost or latency that tells a named person when it is broken | The on-call engineer is told when the share of hand-overs doubles in a day |
| Eval spec | The criteria, golden sets, bars and owners written down and agreed with the customer: the part of the contract that says what "it works" means | An appendix to the statement of work, signed by both sides |

How they differ:

- A **check** marks one answer; a **golden set** is the cases it marks; a **success criterion** is the bar that the results must meet, and who says so.
- A **check** is code, so it is tested like any other code; a **judge** is a model, and is checked against people before its marks count. [Module 4 of AI Agents and Evals](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md) teaches the idea of calibration; Module 2 here applies it to a customer's experts.
- A **regression gate** runs **before** release, on the golden set. A **live score** runs **after** release, on real traffic. **Drift** is what tells you that the golden set no longer looks like real traffic.
- A **trace** is the record of what happened; a **live score** is a judgement about it; an **alert** is the rule that wakes someone up.
- The **eval spec** is a promise to the customer. Everything else in the course is how you keep it.

**Where this course fits.** It is course 5 of the **forward deployed AI engineer** track: engineers who build AI systems inside a customer's organisation and stay until the customer's team runs them.

| Course | What it adds | Status |
|---|---|---|
| 1. [Production Python for AI engineers](https://github.com/IcodeNet/icode-course-fde-python) | Projects, checks, validation, tests, calls to other systems and a service | Written |
| 2. [Calling frontier models in production](https://github.com/IcodeNet/icode-course-fde-models) | Calling hosted models safely, tested on recorded replies | Written |
| 3. [MCP servers and agent skills for customer systems](https://github.com/IcodeNet/icode-course-fde-agents) | Giving agents safe access to a customer's systems | Written |
| 4. [Retrieval in the enterprise](https://github.com/IcodeNet/icode-course-fde-retrieval) | Finding the right passage in a customer's own documents | Written |
| **5. Eval gates and production monitoring (this course)** | Proving the system works before release, and watching it after | Written |
| 6. [Data pipelines for AI](https://github.com/IcodeNet/icode-course-fde-data) | Moving and preparing a customer's data for AI | Modules 0 to 6 written; Modules 7 and 8 coming soon, [its plan](https://github.com/IcodeNet/icode-course-fde-data/blob/main/docs/course-plan.md) |
| 7. [Ship it in the customer's environment](https://github.com/IcodeNet/icode-course-fde-ship) | Containers and deployment where the customer runs things | Written |
| 8. [The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone) | A whole engagement, from first meeting to handover | Written |

Between courses 2 and 3 the track runs through [LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course), whose lessons 13 (testing and evaluation) and 14 (observability) are where you first test and trace an agent; this course takes those ideas into production for a customer. [Langfuse 101](https://github.com/IcodeNet/langfuse-101) teaches the Langfuse product in depth; this course uses Langfuse only as one place to send traces, and never needs it. After this course, [course 6, Data pipelines for AI](https://github.com/IcodeNet/icode-course-fde-data) feeds the same systems with a customer's data, and [course 8, The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone) writes its success criteria as evals from the first meeting.

**What it costs: nothing.** No step needs an API key, a cloud account or a running server. A step that *can* use a key, for a learner who wants to see a paid model judge real answers, is marked **paid-optional**: its lesson says what a call costs, its tests still run without a key, and it reads the key from the environment, never from a file in the repository. Langfuse, where a lesson shows it, runs self-hosted on your own computer and is optional.

**Try a real model for free (optional).** [Ollama](https://ollama.com/download) is a free program that runs open models on your own computer. No test needs it. To try a lesson's judge on a real model at no cost, install it, then run `npm run local-model` in the `course` folder: it checks that Ollama runs, starts it if it is installed and stopped, and downloads the course's model, llama3.2 (about 2 GB, once). If Ollama is missing, it prints how to install it, and installs nothing itself. Module 2 is the first to use it.

**A step.** Each step is a folder with a lesson (this page), a starter (`problem/`, shown as **Starter**), tests and a reference solution (`solution/`, shown as **Solution**). You edit your own copy of the starter in **Your code**, and the tests run with **Run tests**. A starter fails with `Not implemented: <function>` until you write the function. The tests are the specification: read them before you write code. [Step 0.1 of course 1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/01/README.md) explains the workshop's buttons in full.

**A criterion a test can check.** The exercise below reads what acme-logistics' Head of Operations wrote. Two things make a criterion checkable. First, it names all four parts: a metric, a versioned golden set and its number of cases, a bar, and an owner. "The assistant should be accurate" names none of them. Second, its bar makes sense for its number of cases. Results come in whole cases, so a bar is really a number of cases that must pass. With 20 cases, one failure scores 19 / 20 = 95%, so a bar of 98% on 20 cases allows no failures at all. That may be what the customer means ("never"), and then the bar is 1; or it may not, and then the set needs more cases. Module 1 sizes golden sets properly, with the uncertainty that a small set carries.

Count in whole cases, and count exactly. A float cannot hold most decimals exactly: in Python, `10 * (1 - 0.9)` is `0.9999999999999998`, so code that rounds it down decides that 10 cases at a bar of 90% allow no failures, when they allow one. `fractions.Fraction(str(0.9))` reads the bar as the decimal the customer wrote, `9/10`, and multiplies it exactly ([Python's own explanation](https://docs.python.org/3/tutorial/floatingpoint.html)).

## Check questions

```question
id: check-or-judge
prompt: The customer wants the hand-over note to a planner to say why the booking reader could not book a request. What marks each note?
options:
  - A check, because a note is text and text can be compared with an expected string
  - An LLM judge, checked against the planners' own marks before its marks count
  - Nothing, because a note cannot be tested
answer: An LLM judge, checked against the planners' own marks before its marks count
explanation: >-
  Two good notes can use different words, so comparing text marks good notes as failures. A judge can mark whether
  the note gives a reason, but it is a model and can be wrong, so its marks are compared with the planners' first.
  Module 2 builds and checks it.
```

```question
id: gate-or-live
prompt: Which runs before a change is released, and which after?
options:
  - The regression gate runs before release on the golden set; live scores run after release on real traffic
  - Both run after release, on real traffic
  - The regression gate runs after release; live scores run before
answer: The regression gate runs before release on the golden set; live scores run after release on real traffic
explanation: >-
  The gate stops a change that makes the known cases worse. Live scores catch what the golden set does not hold:
  new kinds of requests, a provider's model update, a new channel. Module 3 builds the gate; Module 5 scores live
  traffic.
```

```question
id: bar-on-few-cases
prompt: A criterion says "at least 98% of 20 cases pass". What does that bar allow?
options:
  - One failure, because 98% of 20 is 19.6
  - No failures, because one failure scores 95%, which is below 98%
  - Two failures, because the bar is rounded
answer: No failures, because one failure scores 95%, which is below 98%
explanation: >-
  Results come in whole cases. 19 of 20 is 95%, so only 20 of 20 meets the bar. If the customer means "never", write
  the bar as 1; if not, the set needs more cases. With 50 cases, one failure scores 98% and meets the bar.
```

```question
id: why-owner
prompt: In your own words, why does a success criterion name an owner on the customer's side?
answer: >-
  Someone has to accept that the bar is met, and later agree when the bar, the set or the system changes. If nobody
  on the customer's side owns the criterion, the engineer is marking their own work, and a disagreement at release
  has nobody to settle it.
explanation: >-
  An eval is a promise between two sides. Module 7 writes the criteria, their owners and how changes are agreed into
  the eval spec.
```

## Hands-on

Before the lessons, check acme-logistics' criteria. `main.py` holds `Criterion`, a Pydantic model with the four parts of a criterion, and `CRITERIA`, what the Head of Operations wrote with what the engineer has filled in so far. Write two functions, and read `test_main.py` first:

- `passes_needed(cases, bar)` returns the fewest passing cases that meet the bar, counted exactly with `Fraction(str(bar))`.
- `criterion_problems(criterion)` returns one line for each problem, in the order of its docstring, and an empty list for a criterion that is ready to become an eval. It uses `passes_needed` to find a bar that allows no failures on its number of cases.

Press **Run tests**. Red at the start is normal.

**Then run it.** Leave the terminal that runs `npm start` open. Open a second one, go to the `course` folder in it, and run:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/01   # this step's folder: 01 is step 0.1
python main.py
```

On Windows, activate with `.venv\Scripts\activate`. Two of the Head of Operations' five criteria are ready: the postcodes and the legal documents. The other three show what to ask the customer next.

## Recap and next

You know the goal of the course, its main terms and how they differ, where it sits on the forward deployed AI engineer track, that it costs nothing, and how to tell a criterion a test can check from one it cannot. **Next:** step 0.2, a report that says the booking reader scores 92%, and four reasons it is not yet evidence.
