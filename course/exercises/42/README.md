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
| `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` | Tokens in and out; input counts every input token, cached or not | 412 and 38 |
| `gen_ai.usage.cache_read.input_tokens`, `gen_ai.usage.cache_creation.input_tokens` | Input tokens read from the provider's prompt cache, and written to it | 0 and 0; 388 and 0 for the `cached` reply |
| `error.type` | The kind of error, when the call fails | `anthropic.RateLimitError` |

**Asked for, and answered.** The booking reader asks for an **alias**, a name the provider points at its latest snapshot, and the reply names the **snapshot** that answered, a fixed version with a date. When the provider moves the alias, the requested model stays the same and the answering model changes: that is how a trace shows a provider's update, the cause [step 2.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/24/README.md) watches for in the judge. Writing the requested model under `gen_ai.response.model` hides exactly that change.

**The span itself.** The conventions name the span `"<operation> <model asked for>"`, here `chat claude-haiku-5-5`, and give it the kind `CLIENT`, a call to another service; OpenTelemetry's own GenAI helper package, [opentelemetry-util-genai](https://pypi.org/project/opentelemetry-util-genai/), names and marks its spans the same way. The name holds the model and never the request's id: tools group spans by name, so a name must take few different values (step 4.1's cardinality), and an id in the name would make every call a group of one. The request attributes go on when the span starts, so a call that fails still says what was asked. A failed call adds `error.type`, the error's type with its module, the same name the exception event records, and the error leaves the span, so OpenTelemetry sets its status to `ERROR`. A reply cut off at `max_tokens` is not an error: the call worked, and `finish_reasons` says why the answer is short, so a dashboard can count cut-off replies.

**Cached tokens.** Anthropic's reply counts input tokens three ways: `usage.input_tokens` for the tokens it read fresh, `usage.cache_read_input_tokens` for those it read from its prompt cache, and `usage.cache_creation_input_tokens` for those it wrote to it. The conventions' `gen_ai.usage.input_tokens` counts them all, so the span holds the sum, and each cache count also goes under its own name. Module 6 prices tokens from these spans, and cached tokens cost less, so it needs both numbers. For the `cached` reply, Anthropic says 24 input tokens and 388 read from the cache: the span says 412 input tokens, 388 of them cached.

**The prompt and the reply are opt-in.** The conventions also name the messages themselves: `gen_ai.input.messages`, `gen_ai.output.messages` and `gen_ai.system_instructions`. They mark them **opt-in**: an instrumentation records them only when someone turns it on, because they hold whatever the customer wrote. The booking reader does not record them. A team turns them on only with the customer's agreement, for a reason such as debugging one release, and step 4.4 still replaces them whole before export.

**Development names.** In the pinned release every GenAI name sits in the package's `_incubating` module, OpenTelemetry's place for names in **development**, its word for experimental: a development name can change or go away in a later release. Each one's description says it has moved to its own repository, the [OpenTelemetry GenAI semantic conventions](https://github.com/open-telemetry/semantic-conventions-genai). The package marks the deprecated ones in each name's description: `gen_ai.system` is "Replaced by `gen_ai.provider.name`", `gen_ai.usage.prompt_tokens` and `gen_ai.usage.completion_tokens` by `gen_ai.usage.input_tokens` and `gen_ai.usage.output_tokens`, five `gen_ai.openai.*` names by others, and `gen_ai.prompt` and `gen_ai.completion`, which carried the prompt and reply text, are "Removed". `deprecation_notes` reads those descriptions from the package's own source, so `OLD_NAMES` holds every replaced and removed name, and `GEN_AI_NAMES` only the current ones. `naming_problems` refuses both kinds of old name. When the pin moves to a release that marks another name as replaced or removed, `OLD_NAMES` has it, and the step's own test that a traced call has no naming problems fails if the code still uses it. The names the team needs that no convention covers, such as the request's id, go under its own prefix, `acme.`, so they can never clash with a convention name.

## Check questions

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
  The GenAI names are still in development, and the pinned release marks some as replaced or removed. Taking them from the
  pinned package, and the old names from the package's own notes, means a name a new release replaces shows up in
  the tests when the pin changes, instead of a dashboard quietly going empty.
explanation: >-
  A typed name that the conventions replace keeps working in the code and stops working in every tool.
```

```question
id: span-name-cardinality
prompt: Why is the model call's span named chat claude-haiku-5-5 and not chat REQ-1042?
options:
  - Because span names cannot hold digits
  - Because tools group and count spans by name, so a name must take few different values; the request's id belongs in an attribute
  - Because the conventions forbid hyphens in names
answer: Because tools group and count spans by name, so a name must take few different values; the request's id belongs in an attribute
explanation: >-
  A name with an id in it makes every call a group of one, and no chart can show calls by model any more. The id
  goes under acme.request.id.
```

```question
id: messages-opt-in
prompt: Should the booking reader record gen_ai.input.messages, the prompt it sent, on every span?
options:
  - Yes, because the conventions define it
  - No, because the conventions make message content opt-in; it is turned on only with the customer's agreement, and step 4.4 still replaces it before export
  - Yes, but only for failed calls
answer: No, because the conventions make message content opt-in; it is turned on only with the customer's agreement, and step 4.4 still replaces it before export
explanation: >-
  The prompt holds what the customer wrote. Tokens, models and stop reasons are enough to run the service; the text
  is for a debugging session the customer agreed to.
```

## Hands-on

`main.py` holds `MODEL`, `MAX_TOKENS`, `deprecation_notes`, the name lists `GEN_AI_NAMES`, `OLD_NAMES`, `GENERAL_NAMES`, `PROVIDER_NAMES` (the OpenAI conventions' own names) and `REQUIRED`, `recorded_client`, which plays the model from `recorded.json`, `ask`, the booking reader's call, and `qualified_name`. Write four functions, and read `test_main.py` first:

- `request_attributes(model, max_tokens)` returns what is known before the call.
- `response_attributes(reply)` returns what the reply says.
- `traced_call(tracer, client, text)` makes one model call in its own span.
- `naming_problems(attributes)` returns why a span's names would not read the same way in every tool.

Press **Run tests**. Red at the start is normal; the tests of the given `qualified_name` and `OLD_NAMES` pass from the start.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/42   # this step's folder: 42 is step 4.2
python main.py
```

It makes four calls, a booking, a booking with a cached prompt, a cut-off reply and a rate-limited call, prints each span's attributes, and lists the problems with a span that uses old and home-made names.

## Recap and next

The model call's span now says which model was asked, which answered, why it stopped and how many tokens it used, in names every tool reads. **Next:** step 4.3 follows one request from course 1's FastAPI service into a worker that reads a queue, so the request stays one trace.
