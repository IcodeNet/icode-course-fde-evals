"""Step 4.2: the booking reader's model call as a span with the names of OpenTelemetry's GenAI conventions.

Every tracing tool that reads OpenTelemetry knows names such as gen_ai.request.model and gen_ai.usage.input_tokens.
A span that uses them shows up in any of those tools with its model and its tokens; a span with names of its own does
not. No call leaves this computer: `recorded_client` plays the model with the replies saved in recorded.json,
through httpx2's MockTransport, and the spans go to an InMemorySpanExporter. Every request is invented. Run it with
`python main.py`.
"""

import json
from collections.abc import Mapping, Sequence
from pathlib import Path

import anthropic
import httpx2
from anthropic.types import Message
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.semconv._incubating.attributes import gen_ai_attributes as gen_ai
from opentelemetry.semconv.attributes import error_attributes, server_attributes
from opentelemetry.trace import SpanKind, Tracer

HERE = Path(__file__).parent
RECORDED = HERE / "recorded.json"
# The model named in each request: an alias. The reply says which snapshot answered.
MODEL = "claude-haiku-5-5"
MAX_TOKENS = 60
PROVIDER = "anthropic"
OPERATION = "chat"
AttributeValue = str | bool | int | float | Sequence[str] | Sequence[int]
# Every GenAI name the pinned conventions define, from the package itself, so a new release that renames one shows
# up when the pin changes.
GEN_AI_NAMES = frozenset(
    value for name, value in vars(gen_ai).items() if name.startswith("GEN_AI_") and isinstance(value, str)
)
# Old names, and the names that replace them in the pinned release.
OLD_NAMES = {
    gen_ai.GEN_AI_SYSTEM: gen_ai.GEN_AI_PROVIDER_NAME,
    gen_ai.GEN_AI_USAGE_PROMPT_TOKENS: gen_ai.GEN_AI_USAGE_INPUT_TOKENS,
    gen_ai.GEN_AI_USAGE_COMPLETION_TOKENS: gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS,
}
# Names from OpenTelemetry's general conventions that a model call may carry. These are stable.
GENERAL_NAMES = frozenset(
    {error_attributes.ERROR_TYPE, server_attributes.SERVER_ADDRESS, server_attributes.SERVER_PORT}
)
# The names every model call's span must carry.
REQUIRED = (gen_ai.GEN_AI_OPERATION_NAME, gen_ai.GEN_AI_PROVIDER_NAME, gen_ai.GEN_AI_REQUEST_MODEL)
# The prefix for this team's own names: anything the conventions do not cover, such as the request's id.
OWN = "acme."


def recorded_client(*names: str) -> anthropic.Anthropic:
    """An Anthropic client that sends nothing over the network: each request gets the next named reply from
    recorded.json. Given: nothing to write."""
    recorded = json.loads(RECORDED.read_text(encoding="utf-8"))
    replies = [recorded[name] for name in names]
    sent: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        sent.append(request)
        reply = replies[min(len(sent), len(replies)) - 1]
        return httpx2.Response(reply["status"], headers=reply.get("headers", {}), json=reply["body"])

    return anthropic.Anthropic(
        api_key="test-key-not-real",
        http_client=httpx2.Client(transport=httpx2.MockTransport(answer)),
        max_retries=0,
    )


def ask(client: anthropic.Anthropic, text: str) -> Message:
    """The booking reader's model call. Given: nothing to write."""
    return client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system="Read the delivery request and answer with the booking as JSON, or a hand-over.",
        messages=[{"role": "user", "content": f"<request>\n{text}\n</request>"}],
    )


def qualified_name(error: BaseException) -> str:
    """The error's type with its module, as the exception event names it: "anthropic.RateLimitError" for a rate
    limit, and the bare name for a built-in error such as "ValueError". Given: nothing to write."""
    kind = type(error)
    return kind.__qualname__ if kind.__module__ == "builtins" else f"{kind.__module__}.{kind.__qualname__}"


def request_attributes(model: str, max_tokens: int) -> dict[str, AttributeValue]:
    """What is known before the call: the operation (OPERATION), the provider (PROVIDER), the model asked for and the
    most tokens the reply may use, under gen_ai.operation.name, gen_ai.provider.name, gen_ai.request.model and
    gen_ai.request.max_tokens. Use the constants in `gen_ai`, not strings typed by hand."""
    raise NotImplementedError("Not implemented: request_attributes")


def response_attributes(reply: Message) -> dict[str, AttributeValue]:
    """What the reply says: the model that answered (reply.model, a snapshot, not the alias that was asked for), the
    reply's id, why it stopped as a list of one (reply.stop_reason, such as "end_turn" or "max_tokens"), and its input
    and output tokens, under gen_ai.response.model, gen_ai.response.id, gen_ai.response.finish_reasons,
    gen_ai.usage.input_tokens and gen_ai.usage.output_tokens. A stop reason of None is left out of the list."""
    raise NotImplementedError("Not implemented: response_attributes")


def traced_call(tracer: Tracer, client: anthropic.Anthropic, text: str) -> Message:
    """One model call in its own span, named as the conventions name it: "<operation> <model asked for>", here
    "chat claude-haiku-5-5", with kind CLIENT (a call to another service).

    - The span starts with request_attributes(MODEL, MAX_TOKENS), so a call that fails still says what was asked.
    - After the call, it adds response_attributes(reply), and returns the reply.
    - When the call raises anthropic.APIError, the span gets error.type (error_attributes.ERROR_TYPE) set to
      qualified_name(error), and the error is raised again: it leaves the `with` block, so OpenTelemetry records it
      and sets the span's status to ERROR.
    """
    raise NotImplementedError("Not implemented: traced_call")


def naming_problems(attributes: Mapping[str, object]) -> list[str]:
    """Why a model call's attributes would not read the same way in every tool, one line per problem, in this order:

    - for each name, sorted:
      - an old name: "<name> is an old name: use <OLD_NAMES[name]>";
      - another gen_ai. name that is not in GEN_AI_NAMES: "<name> is not a GenAI convention name";
      - a name that is not gen_ai., not in GENERAL_NAMES and does not start with OWN: "<name> is a home-made name:
        use a convention name, or the acme. prefix for our own";
    - then, for each name in REQUIRED that is missing, in REQUIRED's order: "<name> is missing".

    An empty list means every name is one the conventions define, or one of the team's own under acme.
    """
    raise NotImplementedError("Not implemented: naming_problems")


if __name__ == "__main__":
    exporter = InMemorySpanExporter()
    provider = TracerProvider(resource=Resource.create({"service.name": "booking-reader"}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("booking-reader")
    client = recorded_client("booked", "cut_off", "rate_limited")
    for text in ("Three pallets to LE10 3JA, Monday 18 January, 8 to 11.", "Six cages to NN4 7PB.", "Two crates."):
        try:
            traced_call(tracer, client, text)
        except anthropic.APIError:
            pass
    for span in exporter.get_finished_spans():
        print(span.name, span.status.status_code.name)
        for name, value in sorted((span.attributes or {}).items()):
            print(f"  {name} = {value!s}")
    print(naming_problems({"gen_ai.system": "anthropic", "llm.tokens": 450, "gen_ai.request.model": MODEL}))
