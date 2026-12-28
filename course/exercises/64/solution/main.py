"""Step 6.3: cost and latency, per customer and per day, read from the spans that Module 4 records.

Every model call's span already says which model answered and how many tokens it used, under the GenAI convention
names of step 4.2, and every request's span says how long the request took. This step prices each call from course
2's price file, with cached tokens at their own prices, and reports each customer's day: its requests, what they
cost and the 95th percentile of their latency, the time that 95 requests in 100 stay under. The spans are made from
recorded calls and kept in OpenTelemetry's in-memory exporter; nothing calls a model. Every customer, request and
price is invented. Run it with `python main.py`.
"""

import json
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from opentelemetry import trace
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes as gen_ai
from opentelemetry.semconv.attributes import error_attributes
from opentelemetry.trace import SpanKind
from opentelemetry.util.types import Attributes
from pydantic import BaseModel, ConfigDict

HERE = Path(__file__).parent
PER = Decimal(1_000_000)
# The name that version 0.1.0 of the GenAI conventions repository gives to the input tokens written to the prompt
# cache. The pinned package, which step 4.2 uses, calls them gen_ai.usage.cache_creation.input_tokens; a service on a
# newer instrumentation sends this name instead, so the cost reads either.
CACHE_WRITE_NEW = "gen_ai.usage.cache_write.input_tokens"
# The team's own attributes on the request's span (step 4.2's acme. prefix).
CUSTOMER = "acme.customer.id"
REQUEST_ID = "acme.request.id"
# The share of requests the latency report stays above: the 95th percentile.
PERCENTILE = 95


class UnknownPrice(Exception):
    """A model the price file does not name. Priced at zero, it would hide a model nobody meant to use."""


class UnmatchedCalls(Exception):
    """Model calls whose trace has no request span. Given.

    A batch job or a judge in a trace of its own makes calls outside any customer's request, and a request's span can
    arrive in another export batch. Their cost belongs to nobody in this report, and dropping it would make the day
    look cheaper than it was, so summarise stops and names the traces, for whoever runs it to route them.
    """


class Price(BaseModel):
    """What one model charges per million tokens of each kind, in credits. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input: Decimal
    cache_write: Decimal
    cache_read: Decimal
    output: Decimal


class Prices(BaseModel):
    """Course 2's price file. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    currency: str
    per_million_tokens: dict[str, Price]


class Tokens(BaseModel):
    """One call's tokens, each kind once: input read fresh, written to the cache, read from it, and output. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    fresh: int
    cache_write: int
    cache_read: int
    output: int


class Row(BaseModel):
    """One customer's day. Given: nothing to write.

    `cost` is in credits; `p95_ms` and `mean_ms` are the requests' latencies in milliseconds.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    customer: str
    day: date
    requests: int
    cost: Decimal
    p95_ms: int
    mean_ms: float


def load_prices(path: Path = HERE / "prices.json") -> Prices:
    """The price file; its "_about" note is not a price. Given."""
    raw = json.loads(path.read_text(encoding="utf-8"))
    return Prices.model_validate({key: value for key, value in raw.items() if not key.startswith("_")})


def nanoseconds(moment: datetime) -> int:
    """A time as OpenTelemetry stores it: nanoseconds since 1 January 1970, UTC. Given."""
    return int(moment.timestamp()) * 1_000_000_000 + moment.microsecond * 1000


def call_attributes(call: Mapping[str, Any]) -> dict[str, str | int]:
    """A recorded model call's span attributes, as step 4.2's traced_call writes them: the tokens only when the call
    answered, input counting every input token, cached or not. Given."""
    attributes: dict[str, str | int] = {
        gen_ai.GEN_AI_OPERATION_NAME: "chat",
        gen_ai.GEN_AI_PROVIDER_NAME: "anthropic",
        gen_ai.GEN_AI_REQUEST_MODEL: "claude-haiku-5-5",
    }
    if "error" in call:
        attributes[error_attributes.ERROR_TYPE] = call["error"]
        return attributes
    write_name = CACHE_WRITE_NEW if call.get("instrumentation") else gen_ai.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS
    attributes |= {
        gen_ai.GEN_AI_RESPONSE_MODEL: call["model"],
        gen_ai.GEN_AI_USAGE_INPUT_TOKENS: call["fresh"] + call["cache_read"] + call["cache_write"],
        gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS: call["output"],
        gen_ai.GEN_AI_USAGE_CACHE_READ_INPUT_TOKENS: call["cache_read"],
        write_name: call["cache_write"],
    }
    return attributes


def record(path: Path = HERE / "calls.jsonl") -> list[ReadableSpan]:
    """The recorded day as spans, in an InMemorySpanExporter: for each request a SERVER span with the customer, and
    a CLIENT span for each model call inside it, with the times the request and calls took. Given."""
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("acme.booking-reader")
    for line in path.read_text(encoding="utf-8").splitlines():
        request = json.loads(line)
        start = nanoseconds(datetime.fromisoformat(request["start"]))
        attributes = {CUSTOMER: request["customer"], REQUEST_ID: request["id"]}
        span = tracer.start_span("booking request", kind=SpanKind.SERVER, attributes=attributes, start_time=start)
        context = trace.set_span_in_context(span)
        moment = start + 20_000_000
        for call in request["calls"]:
            child = tracer.start_span(
                "chat claude-haiku-5-5",
                context=context,
                kind=SpanKind.CLIENT,
                attributes=call_attributes(call),
                start_time=moment,
            )
            moment += call["ms"] * 1_000_000
            child.end(end_time=moment)
        span.end(end_time=start + request["ms"] * 1_000_000)
    provider.shutdown()
    return list(exporter.get_finished_spans())


def token_counts(attributes: Attributes) -> Tokens:
    """One model call's tokens, each kind once, from its span's attributes.

    - gen_ai.usage.input_tokens counts every input token, cached or not (step 4.2), so the fresh input is it minus
      the tokens read from the cache (gen_ai.usage.cache_read.input_tokens) and the tokens written to it.
    - The tokens written to the cache are under gen_ai.usage.cache_creation.input_tokens, the pinned package's name,
      or under CACHE_WRITE_NEW, the newer name; read whichever is there.
    - output is gen_ai.usage.output_tokens. A count that is missing is 0: a call that failed has no tokens.
    """
    values = attributes or {}

    def count(name: str) -> int:
        value = values.get(name, 0)
        return value if isinstance(value, int) else 0

    read = count(gen_ai.GEN_AI_USAGE_CACHE_READ_INPUT_TOKENS)
    write = count(gen_ai.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS) or count(CACHE_WRITE_NEW)
    return Tokens(
        fresh=count(gen_ai.GEN_AI_USAGE_INPUT_TOKENS) - read - write,
        cache_write=write,
        cache_read=read,
        output=count(gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS),
    )


def call_cost(attributes: Attributes, prices: Prices) -> Decimal:
    """What one model call cost, in credits, exactly.

    - A call with no gen_ai.response.model did not answer, and costs Decimal(0).
    - The price is prices.per_million_tokens["<gen_ai.provider.name>/<gen_ai.response.model>"]: the model that
      answered, not the alias asked for. A model the file does not name raises UnknownPrice("no price for <key>").
    - The cost is each kind of token from token_counts times its own price, divided by PER: fresh input at the input
      price, cache writes and reads at theirs, and output at the output price.
    """
    values = attributes or {}
    model = values.get(gen_ai.GEN_AI_RESPONSE_MODEL)
    if model is None:
        return Decimal(0)
    key = f"{values.get(gen_ai.GEN_AI_PROVIDER_NAME)}/{model}"
    if key not in prices.per_million_tokens:
        raise UnknownPrice(f"no price for {key}")
    price = prices.per_million_tokens[key]
    tokens = token_counts(values)
    return (
        tokens.fresh * price.input
        + tokens.cache_write * price.cache_write
        + tokens.cache_read * price.cache_read
        + tokens.output * price.output
    ) / PER


def percentile(values: Sequence[int], share: int = PERCENTILE) -> int:
    """The nearest-rank percentile: the smallest of the values that at least `share` in 100 of them are at or below.

    Sort the values; the rank is the smallest whole number at or above share * len(values) / 100, worked out in
    whole numbers, and the answer is the value at that rank, counting from 1. Raise ValueError for no values. It is
    always one of the values, never the mean.
    """
    if not values:
        raise ValueError("no values have no percentile")
    ordered = sorted(values)
    rank = -(-share * len(ordered) // 100)
    return ordered[max(rank, 1) - 1]


def summarise(spans: Sequence[ReadableSpan], prices: Prices) -> list[Row]:
    """One Row per customer and day, sorted by day and then customer.

    - A request is a SERVER span with CUSTOMER among its attributes; its day is the UTC date its span starts on (its
      start in whole seconds, start // 1_000_000_000, so no rounding moves a request across midnight), and
      its latency the span's end minus its start, in whole milliseconds.
    - A model call is a span whose gen_ai.operation.name is "chat"; it belongs to the request in the same trace (the
      same trace id), and its call_cost is added to that request's customer and day.
    - A model call whose trace has no request span is never dropped or guessed at: after reading every span, raise
      UnmatchedCalls("model calls with no request span, in traces: <ids>"), the trace ids as 32 lower-case hex
      digits (format(trace_id, "032x")), sorted, each once, joined by ", ".
    - `requests` counts the requests, `p95_ms` is percentile() of their latencies, and `mean_ms` their mean.
    """
    requests: dict[int, tuple[str, date, int]] = {}
    for span in spans:
        attributes = span.attributes or {}
        if span.kind is SpanKind.SERVER and CUSTOMER in attributes and span.context is not None:
            start, end = span.start_time or 0, span.end_time or 0
            day = datetime.fromtimestamp(start // 1_000_000_000, UTC).date()
            requests[span.context.trace_id] = (str(attributes[CUSTOMER]), day, (end - start) // 1_000_000)
    costs: dict[tuple[str, date], Decimal] = {}
    latencies: dict[tuple[str, date], list[int]] = {}
    for customer, day, latency in requests.values():
        latencies.setdefault((customer, day), []).append(latency)
        costs.setdefault((customer, day), Decimal(0))
    unmatched: set[int] = set()
    for span in spans:
        attributes = span.attributes or {}
        if attributes.get(gen_ai.GEN_AI_OPERATION_NAME) == "chat" and span.context is not None:
            if span.context.trace_id not in requests:
                unmatched.add(span.context.trace_id)
                continue
            customer, day, _ = requests[span.context.trace_id]
            costs[(customer, day)] += call_cost(attributes, prices)
    if unmatched:
        ids = ", ".join(format(trace_id, "032x") for trace_id in sorted(unmatched))
        raise UnmatchedCalls(f"model calls with no request span, in traces: {ids}")
    return [
        Row(
            customer=customer,
            day=day,
            requests=len(values),
            cost=costs[(customer, day)],
            p95_ms=percentile(values),
            mean_ms=sum(values) / len(values),
        )
        for (customer, day), values in sorted(latencies.items(), key=lambda item: (item[0][1], item[0][0]))
    ]


if __name__ == "__main__":
    prices = load_prices()
    for row in summarise(record(), prices):
        print(
            f"{row.day} {row.customer:<23} {row.requests:>3} requests, {row.cost:.6f} {prices.currency},"
            f" latency p95 {row.p95_ms} ms (mean {row.mean_ms:.0f} ms)"
        )
