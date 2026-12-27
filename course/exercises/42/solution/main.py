"""Step 4.2: the booking reader's model call as a span with the names of OpenTelemetry's GenAI conventions.

Every tracing tool that reads OpenTelemetry knows names such as gen_ai.request.model and gen_ai.usage.input_tokens.
A span that uses them shows up in any of those tools with its model and its tokens; a span with names of its own does
not. No call leaves this computer: `recorded_client` plays the model with the replies saved in recorded.json,
through httpx2's MockTransport, and the spans go to an InMemorySpanExporter. Every request is invented. Run it with
`python main.py`.
"""

import inspect
import json
import re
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
from opentelemetry.semconv._incubating.attributes import openai_attributes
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


def deprecation_notes() -> dict[str, str | None]:
    """Every GenAI name the pinned package marks as replaced or removed, read from the package's own notes (the text
    under each name in its source): the name that replaces it, or None when it is removed with no replacement. Names
    whose only note is that they have moved to the GenAI conventions repository are still current. Given: nothing to
    write."""
    source = Path(inspect.getfile(gen_ai)).read_text(encoding="utf-8")
    notes: dict[str, str | None] = {}
    for name, note in re.findall(r'^GEN_AI_\w+: Final = "([^"]+)"\n"""\n(.*?)\n"""', source, re.MULTILINE | re.DOTALL):
        replaced = re.search(r"Replaced by `([^`]+)`", note)
        if replaced:
            notes[name] = replaced.group(1)
        elif "Removed" in note:
            notes[name] = None
    return notes


# Deprecated names, from the package: each replaced name with the name that replaces it, each removed one with None.
OLD_NAMES = deprecation_notes()
# Every current GenAI name in the pinned release: all of the package's names but the old ones. A new release that
# marks a name replaced or removed moves it to OLD_NAMES when the pin moves.
GEN_AI_NAMES = frozenset(
    value for name, value in vars(gen_ai).items() if name.startswith("GEN_AI_") and isinstance(value, str)
) - set(OLD_NAMES)
# Names from OpenTelemetry's general conventions that a model call may carry. These are stable.
GENERAL_NAMES = frozenset(
    {error_attributes.ERROR_TYPE, server_attributes.SERVER_ADDRESS, server_attributes.SERVER_PORT}
)
# The OpenAI conventions' own names (openai.*), which three replaced gen_ai.openai.* names point to.
PROVIDER_NAMES = frozenset(
    value for name, value in vars(openai_attributes).items() if name.startswith("OPENAI_") and isinstance(value, str)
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
    return {
        gen_ai.GEN_AI_OPERATION_NAME: OPERATION,
        gen_ai.GEN_AI_PROVIDER_NAME: PROVIDER,
        gen_ai.GEN_AI_REQUEST_MODEL: model,
        gen_ai.GEN_AI_REQUEST_MAX_TOKENS: max_tokens,
    }


def response_attributes(reply: Message) -> dict[str, AttributeValue]:
    """What the reply says: the model that answered (reply.model, a snapshot, not the alias that was asked for), the
    reply's id, why it stopped as a list of one (reply.stop_reason, such as "end_turn" or "max_tokens"), and its
    tokens, under gen_ai.response.model, gen_ai.response.id, gen_ai.response.finish_reasons, gen_ai.usage.input_tokens,
    gen_ai.usage.output_tokens, gen_ai.usage.cache_read.input_tokens and gen_ai.usage.cache_creation.input_tokens.

    A stop reason of None is left out of the list. The conventions count every input token in input_tokens, cached
    or not; Anthropic's usage.input_tokens leaves out the tokens read from its prompt cache
    (usage.cache_read_input_tokens) and the tokens written to it (usage.cache_creation_input_tokens), so
    gen_ai.usage.input_tokens is the sum of the three, and each cache count also goes under its own name. A cache
    count of None is 0.
    """
    cache_read = reply.usage.cache_read_input_tokens or 0
    cache_creation = reply.usage.cache_creation_input_tokens or 0
    return {
        gen_ai.GEN_AI_RESPONSE_MODEL: reply.model,
        gen_ai.GEN_AI_RESPONSE_ID: reply.id,
        gen_ai.GEN_AI_RESPONSE_FINISH_REASONS: [reply.stop_reason] if reply.stop_reason else [],
        gen_ai.GEN_AI_USAGE_INPUT_TOKENS: reply.usage.input_tokens + cache_read + cache_creation,
        gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS: reply.usage.output_tokens,
        gen_ai.GEN_AI_USAGE_CACHE_READ_INPUT_TOKENS: cache_read,
        gen_ai.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS: cache_creation,
    }


def traced_call(tracer: Tracer, client: anthropic.Anthropic, text: str) -> Message:
    """One model call in its own span, named as the conventions name it: "<operation> <model asked for>", here
    "chat claude-haiku-5-5", with kind CLIENT (a call to another service).

    - The span starts with request_attributes(MODEL, MAX_TOKENS), so a call that fails still says what was asked.
    - After the call, it adds response_attributes(reply), and returns the reply.
    - When the call raises anthropic.APIError, the span gets error.type (error_attributes.ERROR_TYPE) set to
      qualified_name(error), and the error is raised again: it leaves the `with` block, so OpenTelemetry records it
      and sets the span's status to ERROR.
    """
    with tracer.start_as_current_span(
        f"{OPERATION} {MODEL}", kind=SpanKind.CLIENT, attributes=request_attributes(MODEL, MAX_TOKENS)
    ) as span:
        try:
            reply = ask(client, text)
        except anthropic.APIError as error:
            span.set_attribute(error_attributes.ERROR_TYPE, qualified_name(error))
            raise
        span.set_attributes(response_attributes(reply))
        return reply


def naming_problems(attributes: Mapping[str, object]) -> list[str]:
    """Why a model call's attributes would not read the same way in every tool, one line per problem, in this order:

    - for each name, sorted:
      - a removed name (OLD_NAMES[name] is None): "<name> is removed: do not send it";
      - a replaced name: "<name> is an old name: use <OLD_NAMES[name]>";
      - another gen_ai. name that is not in GEN_AI_NAMES: "<name> is not a GenAI convention name";
      - a name that is not gen_ai., not in GENERAL_NAMES or PROVIDER_NAMES, and does not start with OWN: "<name> is a
        home-made name: use a convention name, or the acme. prefix for our own";
    - then, for each name in REQUIRED that is missing, in REQUIRED's order: "<name> is missing".

    An empty list means every name is one the conventions define, or one of the team's own under acme.
    """
    problems = []
    for name in sorted(attributes):
        if name in OLD_NAMES:
            replacement = OLD_NAMES[name]
            if replacement is None:
                problems.append(f"{name} is removed: do not send it")
            else:
                problems.append(f"{name} is an old name: use {replacement}")
        elif name.startswith("gen_ai."):
            if name not in GEN_AI_NAMES:
                problems.append(f"{name} is not a GenAI convention name")
        elif name not in GENERAL_NAMES | PROVIDER_NAMES and not name.startswith(OWN):
            problems.append(f"{name} is a home-made name: use a convention name, or the acme. prefix for our own")
    problems.extend(f"{name} is missing" for name in REQUIRED if name not in attributes)
    return problems


if __name__ == "__main__":
    exporter = InMemorySpanExporter()
    provider = TracerProvider(resource=Resource.create({"service.name": "booking-reader"}))
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("booking-reader")
    client = recorded_client("booked", "cached", "cut_off", "rate_limited")
    texts = (
        "Three pallets to LE10 3JA, Monday 18 January, 8 to 11.",
        "Two cages to LE19 1WD.",
        "Six cages to NN4 7PB.",
        "Two crates.",
    )
    for text in texts:
        try:
            traced_call(tracer, client, text)
        except anthropic.APIError:
            pass
    for span in exporter.get_finished_spans():
        print(span.name, span.status.status_code.name)
        for name, value in sorted((span.attributes or {}).items()):
            print(f"  {name} = {value!s}")
    print(naming_problems({"gen_ai.system": "anthropic", "llm.tokens": 450, "gen_ai.request.model": MODEL}))
