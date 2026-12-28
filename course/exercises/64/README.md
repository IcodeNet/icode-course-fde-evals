# Cost and latency from spans

## Concept

**The goal:** say what each customer's requests cost yesterday, and how slow the slowest of them were, from the traces the system already writes. **What you build:** `token_counts`, a model call's tokens of each kind from its span, `call_cost`, its price from course 2's price file, `percentile`, the 95th percentile of a list of times, and `summarise`, one row per customer and day. **Why:** quality is not the only thing that drifts. A prompt change that doubles the input, a cache that stops working, or a fallback model that answers more often raises the bill without a single failed check, and an average latency hides the customers who wait nine seconds.

Steps 6.1 and 6.2 watch the requests and the scores. The two other numbers a customer asks about are money and waiting time. [Course 2's step 6.2](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/62/README.md) built a cost ledger from each reply's `usage`, inside the code that makes the call. In production that code may be several services, in more than one language, and the record that every service already writes is the trace of Module 4. [Step 4.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/42/README.md) put the tokens on each model call's span under the GenAI convention names, so cost can be read from the spans, with no change to any service. [AI Agents and Evals, step 5.2](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/51/README.md) adds up cost and latency for an eval run, as ideas; this step does it for live traffic, per customer and per day.

## Theory

**Four kinds of token, from the span.** A provider charges input read fresh, input written to its prompt cache, input read from the cache and output, each at its own price (course 2, step 6.2). The span holds them under these names:

| Kind | Span attribute | What it holds |
|---|---|---|
| all input | `gen_ai.usage.input_tokens` | every input token, cached or not |
| read from the cache | `gen_ai.usage.cache_read.input_tokens` | part of the input |
| written to the cache | `gen_ai.usage.cache_creation.input_tokens` | part of the input |
| output | `gen_ai.usage.output_tokens` | the reply's tokens |

The [GenAI conventions' attribute registry](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/registry/README.md) says the input count "SHOULD include cached tokens", and its page for Anthropic says to compute it as `input_tokens + cache_read_input_tokens + cache_creation_input_tokens`, which is what step 4.2 does. So `token_counts` takes the fresh input as the input minus both cache counts. Pricing all 412 input tokens of step 4.2's cached reply at the input price charges 388 cached tokens at ten times their price; adding the cache counts on top of the input counts them twice. Both mistakes give a bill that is wrong every day, quietly. [Langfuse's cost tracking](https://langfuse.com/docs/observability/features/token-and-cost-tracking) reads OpenTelemetry's `gen_ai.usage.*` attributes the same way: cache reads and writes are subtracted from the input.

**One name has changed.** Version 0.1.0 of the [GenAI conventions repository](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/CHANGELOG.md), the first release since the conventions moved there, renames `gen_ai.usage.cache_creation.input_tokens` to `gen_ai.usage.cache_write.input_tokens`. The package pinned in this course, which step 4.2 uses, still has the old name. A service on a newer instrumentation sends the new one, and the recorded day has one such call, so `token_counts` reads either. When the course moves its pin, step 4.2's naming check reports the old name, and this fallback is what keeps old traces priced.

**The price of the model that answered.** `call_cost` looks up `<provider>/<model>` in `prices.json`, course 2's invented price file in credits, with the model from `gen_ai.response.model`: the snapshot that answered, not the alias asked for (step 4.2), and sometimes another model altogether: the recorded day has a few calls answered by claude-sonnet-5-6, as when the system falls back to a second model ([course 2's step 5.5](https://github.com/IcodeNet/icode-course-fde-models/blob/main/course/exercises/56/README.md)), and it costs three times as much. The file lists the snapshot under its own name for that reason. A model the file does not name raises `UnknownPrice`: priced at zero, it would hide a model nobody meant to use. A call that failed, such as a rate-limited first try before a retry, has no response model and no tokens, and costs nothing. The money is a `Decimal`, so millions of tiny costs add up exactly.

**Which spans.** A request is the `SERVER` span that the service starts for it (step 4.1), carrying the customer under `acme.customer.id`; its latency is its end time minus its start time, which includes every retry. A model call is a span whose `gen_ai.operation.name` is `chat`, and it belongs to the request in the same trace. Other spans can carry the customer, such as the booking's own span, or tokens, such as an embedding call: counting them as requests or as chat calls would change the numbers, so `summarise` reads only these two kinds. A model call whose trace has no request span, such as step 5.2's judge in a trace of its own, a batch job, or a request whose span arrived in another export batch, belongs to no customer in this report. Dropping its cost would make the day look cheaper than it was, so `summarise` raises `UnmatchedCalls`, naming every such trace id, for whoever runs the report to route those calls to a total of their own.

**The 95th percentile, not the mean.** The **95th percentile** of a day's latencies is the time that 95 requests in 100 stay under: the experience of the slowest one in twenty. `percentile` uses the **nearest-rank** method: sort the values and take the one at rank ⌈95 × n ÷ 100⌉, counting from 1, so the answer is always a latency that really happened. On 26 January, hinckley-fields-retail's 20 requests average 2,113 ms, and the 95th percentile is 8,896 ms: one slow request in twenty, which the mean hides. With 8 requests, the rank is ⌈7.6⌉ = 8, the slowest one: on a small day, the 95th percentile is the maximum.

**Before the sampler.** Step 4.5's tail sampler keeps every error and hand-over and only a share of the rest, so the kept traces are not the day's traffic: a cost added up from them is too low, and a latency from them describes the errors and hand-overs more than the day. The [GenAI conventions' note on adding up token usage](https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/README.md#how-to-aggregate-token-usage) says the same and points to metrics, which sampling does not touch. In this course the cost is read from every span, in a span processor placed before the sampler, or from the spans of an exporter that sees them all, as the tests do.

## Check questions

```question
id: cached-at-full-price
prompt: A call's span says 412 input tokens, 388 of them read from the cache. How many are priced at the input price?
options:
  - 412
  - 24, because the 388 cached tokens are part of the 412 and have their own, lower price
  - 800, the input and the cache together
answer: 24, because the 388 cached tokens are part of the 412 and have their own, lower price
explanation: >-
  The conventions count every input token in gen_ai.usage.input_tokens, cached or not. The fresh input is the input
  minus the cache reads and writes; charging all 412 at the input price overcharges the cached ones tenfold here.
```

```question
id: answering-model
prompt: Why does call_cost price a call by gen_ai.response.model and not gen_ai.request.model?
options:
  - Because the request model is not recorded
  - Because the model that answered is what the provider charges for, and it can be a snapshot or a fallback model with a different price from the alias asked for
  - Because the response model is shorter
answer: Because the model that answered is what the provider charges for, and it can be a snapshot or a fallback model with a different price from the alias asked for
explanation: >-
  The request asks for claude-haiku-5-5; a reply can come from a dated snapshot, or from a second model at three times
  the price. The bill follows the answer.
```

```question
id: mean-not-p95
prompt: A customer's day averages 2,113 ms, and the 95th percentile is 8,896 ms. What does the 95th percentile say that the mean does not?
options:
  - That one request in twenty took about nine seconds or more, which the mean of the many fast ones hides
  - That the mean is wrong
  - That every request took about nine seconds
answer: That one request in twenty took about nine seconds or more, which the mean of the many fast ones hides
explanation: >-
  A few slow requests barely move an average over many fast ones. The customer remembers the slow ones, so a service
  level for latency is written on a high percentile.
```

```question
id: before-the-sampler
prompt: In your own words, why must cost be added up from every span and not from the traces step 4.5 keeps?
answer: >-
  Because the tail sampler keeps every error and hand-over and only a share of the other traces, so the kept traces
  are not the day's traffic: their cost is too low and their latency leans towards the errors and hand-overs. The cost has to be read before the
  sampler, from a processor or exporter that sees every span, or from metrics, which sampling does not touch.
explanation: >-
  The GenAI conventions make the same point and recommend token metrics for totals. A bill worked out from sampled
  traces is wrong by however much the sampler drops.
```

## Hands-on

`main.py` holds `CACHE_WRITE_NEW`, `CUSTOMER`, `PERCENTILE`, `UnknownPrice`, `UnmatchedCalls`, the `Price`, `Prices`, `Tokens` and `Row` models, `load_prices`, and `record`, which makes the recorded day's spans from `calls.jsonl` into an in-memory exporter. Write four functions, and read `test_main.py` first:

- `token_counts(attributes)` reads one model call's fresh input, cache writes, cache reads and output.
- `call_cost(attributes, prices)` prices the call by the model that answered.
- `percentile(values, share)` gives the nearest-rank percentile.
- `summarise(spans, prices)` gives each customer's day: requests, cost, the 95th percentile of latency and the mean, and names any model call with no request in its trace.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/64   # this step's folder: 64 is step 6.3
python main.py
```

It prints each customer's day on 26 and 27 January: requests, cost in credits, and the 95th percentile of latency beside the mean.

## Recap and next

Cost and latency now come from the spans every service writes, priced by the model that answered with cached tokens at their own price, per customer and per day. **Next:** step 6.4 sets a monthly budget for cost and an error budget for quality, and raises an alert on how fast each is being used.
