# Names everyone reads the same way

## Concept

Step 4.1's trace shows which path a request took, but its model-call span says nothing about the call itself: not which model was asked, not which one answered, not how many tokens it used. [Course 2's step 5.6](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/58/README.md) writes those facts as one log line per call, under names the team chose. A tracing tool cannot read names it does not know. If one service writes `model` and another `llm.model_name`, no dashboard can count tokens by model across both, and when the customer moves from one tool to another, every chart has to be rebuilt.

OpenTelemetry's **semantic conventions** fix the names: an agreed list of attribute names, with what each one means, that every tool reading OpenTelemetry understands. For generative AI there is a set of its own, the **GenAI conventions**: `gen_ai.request.model` for the model asked for, `gen_ai.usage.input_tokens` for the input tokens, and so on. This step gives the booking reader's model call those names, and checks that a span uses no other.

## Theory

**The names for a model call.** The pinned package, [opentelemetry-semantic-conventions 0.67b2](https://pypi.org/project/opentelemetry-semantic-conventions/0.67b2/), holds every name as a constant, so code never types one by hand:

| Name | What it holds | Here |
|---|---|---|
| `gen_ai.operation.name` | What kind of call | `chat` |
| `gen_ai.provider.name` | Whose API | `anthropic` |
| `gen_ai.request.model` | The model asked for | `claude-haiku-5-5`, an alias |
| `gen_ai.request.max_tokens` | The most tokens the reply may use | 60 |
| `gen_ai.response.model` | The model that answered | `claude-haiku-5-5-20261201`, a snapshot |
| `gen_ai.response.id` | The reply's id | `msg_acme_reader_01` |
| `gen_ai.response.finish_reasons` | Why the reply stopped, as a list | `["end_turn"]`, or `["max_tokens"]` when it was cut off |
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | Tokens in and out | 412 and 38 |
| `error.type` | The kind of error, when the call fails | `anthropic.RateLimitError` |

**Asked for, and answered.** The booking reader asks for an **alias**, a name the provider points at its latest snapshot, and the reply names the **snapshot** that answered, a fixed version with a date. When the provider moves the alias, the requested model stays the same and the answering model changes: that is how a trace shows a provider's update, the cause [step 2.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/24/README.md) watches for in the judge. Writing the requested model under `gen_ai.response.model` hides exactly that change.

**The span itself.** The conventions name the span `"<operation> <model asked for>"`, here `chat claude-haiku-5-5`, and give it the kind `CLIENT`, a call to another service; OpenTelemetry's own GenAI helper package, opentelemetry-util-genai, makes its spans the same way. The request attributes go on when the span starts, so a call that fails still says what was asked. A failed call adds `error.type`, the error's type with its module, the same name the exception event records, and the error leaves the span, so OpenTelemetry sets its status to `ERROR`. A reply cut off at `max_tokens` is not an error: the call worked, and `finish_reasons` says why the answer is short, so a dashboard can count cut-off replies.

**Development names.** In the pinned release every GenAI name sits in the package's `_incubating` module, OpenTelemetry's place for names still in development, and each one's description says it has moved to its own repository, the [OpenTelemetry GenAI semantic conventions](https://github.com/open-telemetry/semantic-conventions-genai). Development names can still change. Some already have: `gen_ai.system` is replaced by `gen_ai.provider.name`, and `gen_ai.usage.prompt_tokens` and `gen_ai.usage.completion_tokens` by `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`. So the code takes every name from the pinned package, the package is pinned exactly, and `naming_problems` checks a span's names against the pinned list: when a new release renames one, the tests say so on the day the pin moves. The names the team needs that no convention covers, such as the request's id, go under its own prefix, `acme.`, so they can never clash with a convention name.

## Check questions

```question
id: why-conventions
prompt: Why use the GenAI convention names instead of names the team chooses?
options:
  - Because OpenTelemetry refuses other names
  - Because every tool that reads OpenTelemetry knows them, so dashboards and alerts work across services and tools without being rebuilt
  - Because they are shorter
answer: Because every tool that reads OpenTelemetry knows them, so dashboards and alerts work across services and tools without being rebuilt
explanation: >-
  OpenTelemetry accepts any name; only names that tools agree on can be read the same way everywhere.
```

```question
id: request-vs-response-model
prompt: The booking reader asks for claude-haiku-5-5, and the reply says claude-haiku-5-5-20261201. What goes under gen_ai.response.model?
options:
  - claude-haiku-5-5, because that is the model in the code
  - claude-haiku-5-5-20261201, the snapshot that answered, so a trace shows when the provider moves the alias to a new snapshot
  - Both, joined by a comma
answer: claude-haiku-5-5-20261201, the snapshot that answered, so a trace shows when the provider moves the alias to a new snapshot
explanation: >-
  The requested model goes under gen_ai.request.model. Only the reply knows which snapshot answered.
```

```question
id: cut-off-not-error
prompt: A reply stops at max_tokens. What does its span show?
options:
  - Status ERROR, because the answer is incomplete
  - Status unset, with gen_ai.response.finish_reasons ["max_tokens"], because the call worked and the reason says why the answer is short
  - Nothing, because cut-off replies are dropped
answer: Status unset, with gen_ai.response.finish_reasons ["max_tokens"], because the call worked and the reason says why the answer is short
explanation: >-
  The error status is for calls that failed. A cut-off reply is a quality problem, which a dashboard counts from
  the finish reason.
```

```question
id: development-names
prompt: In your own words, why does the code take every GenAI name from the pinned package and check spans against it, instead of typing the names?
answer: >-
  The GenAI names are still in development and some have already been replaced. Taking them from the pinned package
  and checking spans against its list means a renamed attribute shows up in the tests when the pin changes, instead
  of a dashboard quietly going empty.
explanation: >-
  A typed name that the conventions replace keeps working in the code and stops working in every tool.
```

## Hands-on

`main.py` holds `MODEL`, `MAX_TOKENS`, the name lists `GEN_AI_NAMES`, `OLD_NAMES`, `GENERAL_NAMES` and `REQUIRED`, `recorded_client`, which plays the model from `recorded.json`, `ask`, the booking reader's call, and `qualified_name`. Write four functions, and read `test_main.py` first:

- `request_attributes(model, max_tokens)` returns what is known before the call.
- `response_attributes(reply)` returns what the reply says.
- `traced_call(tracer, client, text)` makes one model call in its own span.
- `naming_problems(attributes)` returns why a span's names would not read the same way in every tool.

Press **Run tests**. Red at the start is normal; the test of the given `qualified_name` passes from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/42   # this step's folder: 42 is step 4.2
python main.py
```

It makes three calls, a booking, a cut-off reply and a rate-limited call, prints each span's attributes, and lists the problems with a span that uses old and home-made names.

## Recap and next

The model call's span now says which model was asked, which answered, why it stopped and how many tokens it used, in names every tool reads. **Next:** step 4.3 follows one request from course 1's FastAPI service into a worker that reads a queue, so the request stays one trace.
