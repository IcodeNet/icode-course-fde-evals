"""Step 5.1: code checks on every live booking, kept as scores under the request's trace id, never blocking it.

On live traffic there is no expected booking to compare with, so each check asks something the request itself can
answer: is the booked postcode in the request, does the window start after the request arrived, and does a booking
break a hand-over rule. Each result is a score that names its trace by the trace id, so it can be read next to the
trace in a tracing tool. A check that fails, one that raises, a check that returns something malformed, a store that
is down or tracing that is turned off never changes the booking or stops it. Nothing calls
a model: the booking reader's answers are recorded in replies.json, and spans stay in memory. Every request is
invented. Run it with `python main.py`.
"""

import json
import logging
import re
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Literal

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from opentelemetry.trace import Tracer, format_trace_id
from pydantic import BaseModel, ConfigDict, Field, field_validator

HERE = Path(__file__).parent
logger = logging.getLogger("booking-reader.scores")

# Step 4.1's rule, which the booking reader runs before it asks the model: these words only.
LEGAL = re.compile(r"\b(court|legal|solicitors?|tribunal)\b", re.IGNORECASE)
# The check's wider list, agreed with the planners. A false alarm costs a planner a minute of review; a legal delivery
# booked without a planner costs a missed court date, so the check flags more than the reader's rule hands over.
LEGAL_LOOKING = re.compile(
    r"\b(court|legal|solicitors?|tribunal|lease|deeds?|contracts?|conveyancers?|probate)\b", re.IGNORECASE
)
# A full UK-shaped postcode with the space taken out, as in step 1.1.
POSTCODE = re.compile(r"[A-Z]{1,2}[0-9][A-Z0-9]?[0-9][A-Z]{2}")
# The same shape inside a request's text, written with no space, one space or several between its two parts.
POSTCODE_IN_TEXT = re.compile(r"\b[A-Z]{1,2}[0-9][A-Z0-9]?\s*[0-9][A-Z]{2}\b", re.IGNORECASE)


class Request(BaseModel):
    """One live delivery request, with when it arrived. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    channel: Literal["email", "portal", "whatsapp"]
    received: datetime
    text: str


class Booking(BaseModel):
    """What the booking reader decided: a booking with its postcode and window, or a hand-over to a planner. Given."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    outcome: Literal["booked", "hand-over"]
    postcode: str | None = None
    window_start: datetime | None = None
    window_end: datetime | None = None


class Score(BaseModel):
    """One check's result on one request, named by the trace it belongs to. Given: nothing to write.

    `trace_id` is the trace id as 32 lower-case hexadecimal digits, the way the W3C `traceparent` header of step 4.3
    writes it; all zeros is not a trace. `value` is True for a pass, False for a fail, and None when the check raised
    and so did not run, or gave something other than (passed, comment). `comment` says why, in words, with no customer
    data in it: not even the booked postcode, which a planner reads in the trace when they need it.
    """

    model_config = ConfigDict(extra="forbid", frozen=True)

    trace_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    name: str
    value: bool | None
    comment: str

    @field_validator("trace_id")
    @classmethod
    def not_all_zeros(cls, value: str) -> str:
        if set(value) == {"0"}:
            raise ValueError("an all-zero trace id is not a trace")
        return value


class ScoreStore:
    """Where scores go. Here a list in memory; in production a table, or a tracing tool's scores API. Given."""

    def __init__(self) -> None:
        self.scores: list[Score] = []

    def add(self, scores: list[Score]) -> None:
        self.scores.extend(scores)


# A check reads the request and the booking and gives (passed, comment), or None when it does not apply.
Check = Callable[[Request, Booking], tuple[bool, str] | None]
Reader = Callable[[Request], Booking]


def normalise_postcode(text: str | None) -> str | None:
    """Step 1.1's normalise_postcode: "CV9 4ZX" for "cv94zx", None when not a full postcode. Given."""
    if text is None:
        return None
    joined = re.sub(r"\s+", "", text).upper()
    if not POSTCODE.fullmatch(joined):
        return None
    return f"{joined[:-3]} {joined[-3:]}"


def postcodes_in(text: str) -> set[str]:
    """Every full postcode written in `text`, normalised. Given: nothing to write."""
    found = (normalise_postcode(match.group()) for match in POSTCODE_IN_TEXT.finditer(text))
    return {postcode for postcode in found if postcode is not None}


def load_requests() -> list[Request]:
    """The requests in requests.jsonl. Given: nothing to write."""
    lines = (HERE / "requests.jsonl").read_text(encoding="utf-8").splitlines()
    return [Request.model_validate_json(line) for line in lines if line.strip()]


def recorded_reader() -> Reader:
    """The booking reader, played from replies.json: the recorded booking for the request's id. Given."""
    replies = json.loads((HERE / "replies.json").read_text(encoding="utf-8"))
    return lambda request: Booking.model_validate(replies[request.id])


def check_postcode(request: Request, booking: Booking) -> tuple[bool, str] | None:
    """Does the booked postcode appear in the request?

    - Only for a booking: None for a hand-over.
    - Fail with "the booking has no full postcode" when normalise_postcode(booking.postcode) is None.
    - Fail with "the booked postcode is not in the request" when the normalised postcode is not in
      postcodes_in(request.text). The comment does not hold the postcode: a score's comment holds no customer data.
    - Otherwise pass, with the comment "".
    """
    if booking.outcome != "booked":
        return None
    postcode = normalise_postcode(booking.postcode)
    if postcode is None:
        return False, "the booking has no full postcode"
    if postcode not in postcodes_in(request.text):
        return False, "the booked postcode is not in the request"
    return True, ""


def check_window(request: Request, booking: Booking) -> tuple[bool, str] | None:
    """Is the booked window a real window that starts no earlier than the request arrived?

    - Only for a booking: None for a hand-over.
    - Fail with "the booking has no window" when its start or its end is missing.
    - Fail with "the window ends before it starts" when the end is not after the start.
    - Fail with "the window starts before the request arrived" when the start is before request.received. A start
      at the very moment the request arrived passes.
    - Otherwise pass, with the comment "".
    """
    if booking.outcome != "booked":
        return None
    start, end = booking.window_start, booking.window_end
    if start is None or end is None:
        return False, "the booking has no window"
    if end <= start:
        return False, "the window ends before it starts"
    if start < request.received:
        return False, "the window starts before the request arrived"
    return True, ""


def check_hand_over(request: Request, booking: Booking) -> tuple[bool, str] | None:
    """Does a booking break a hand-over rule? It applies to every request.

    - A hand-over passes, with the comment "handed over": handing over is never against these rules.
    - A booking fails with "booked, but it looks like a legal delivery (<word>)" when LEGAL_LOOKING finds a word in
      the request; <word> is the first word found, in lower case.
    - A booking fails with "booked, but the request has no full postcode" when postcodes_in(request.text) is empty.
    - Otherwise pass, with the comment "".
    """
    if booking.outcome == "hand-over":
        return True, "handed over"
    legal = LEGAL_LOOKING.search(request.text)
    if legal:
        return False, f"booked, but it looks like a legal delivery ({legal.group().lower()})"
    if not postcodes_in(request.text):
        return False, "booked, but the request has no full postcode"
    return True, ""


# The checks every live request gets, by score name.
CHECKS: dict[str, Check] = {"postcode": check_postcode, "window": check_window, "hand-over-rules": check_hand_over}


def score_request(
    request: Request, booking: Booking, trace_id: str, checks: Mapping[str, Check] = CHECKS
) -> list[Score]:
    """One Score per check that applies, in the order of `checks`, each with `trace_id`.

    - A check that returns None does not apply, and gives no score.
    - A check that raises any Exception gives Score(value=None) with the comment "the check raised <type name>",
      such as "the check raised KeyError", and the checks after it still run. Only the type: an exception's message
      can hold the customer's words.
    - A check that returns anything but None or a pair of a bool and a str, such as True, (True,), ("yes", "") or
      (False, None), gives Score(value=None) with the comment "the check returned something other than (passed,
      comment)", and the checks after it still run. Test with isinstance: Pydantic would turn "yes" or 1 into True.
    Nothing a check does is raised to the caller.
    """
    scores = []
    for name, check in checks.items():
        try:
            result = check(request, booking)
        except Exception as error:
            scores.append(
                Score(trace_id=trace_id, name=name, value=None, comment=f"the check raised {type(error).__name__}")
            )
            continue
        if result is None:
            continue
        if not (
            isinstance(result, tuple)
            and len(result) == 2
            and isinstance(result[0], bool)
            and isinstance(result[1], str)
        ):
            malformed = "the check returned something other than (passed, comment)"
            scores.append(Score(trace_id=trace_id, name=name, value=None, comment=malformed))
            continue
        scores.append(Score(trace_id=trace_id, name=name, value=result[0], comment=result[1]))
    return scores


def trace_id_hex(span: trace.Span) -> str:
    """The span's trace id as 32 lower-case hexadecimal digits, with its leading zeros, as format_trace_id writes it.

    Raise ValueError("the span has no trace") when the span's context is not valid, such as trace.INVALID_SPAN,
    the span that trace.get_current_span() returns when no span is current: a score must name a real trace.
    """
    context = span.get_span_context()
    if not context.is_valid:
        raise ValueError("the span has no trace")
    return format_trace_id(context.trace_id)


def handle_and_score(
    request: Request, tracer: Tracer, reader: Reader, store: ScoreStore, checks: Mapping[str, Check] = CHECKS
) -> Booking:
    """Handle one request in a "booking request" span, score it, and return the reader's booking unchanged.

    - Inside the span: set "acme.request.id" and "acme.request.channel", call `reader`, set "acme.booking.outcome",
      then score the booking with score_request and the span's trace id (trace_id_hex).
    - Still inside the span, when any score's value is False, set "acme.checks.failed" to the list of their names,
      in score order. A check that did not run (value None) is not a failure, so it is not listed.
    - When anything after the reader raises any Exception inside the span, such as trace_id_hex when tracing is
      turned off (OTEL_SDK_DISABLED=true, or no tracer provider set, gives a span with no trace), log a warning with
      logger.warning naming the request id and the error's type, and return the booking with no scores stored.
    - After the span ends, store.add(scores). When the store raises any Exception, log a warning the same way, and
      still return the booking.
    An error in `reader` itself is not caught: with no booking there is nothing to return.
    """
    with tracer.start_as_current_span("booking request") as span:
        span.set_attribute("acme.request.id", request.id)
        span.set_attribute("acme.request.channel", request.channel)
        booking = reader(request)
        try:
            span.set_attribute("acme.booking.outcome", booking.outcome)
            scores = score_request(request, booking, trace_id_hex(span), checks)
            failed = [score.name for score in scores if score.value is False]
            if failed:
                span.set_attribute("acme.checks.failed", failed)
        except Exception as error:
            logger.warning("%s not scored: %s", request.id, type(error).__name__)
            return booking
    try:
        store.add(scores)
    except Exception as error:
        logger.warning("scores for %s not stored: %s", request.id, type(error).__name__)
    return booking


if __name__ == "__main__":
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    tracer = provider.get_tracer("booking-reader")
    store, reader = ScoreStore(), recorded_reader()
    requests = load_requests()
    for request in requests:
        booking = handle_and_score(request, tracer, reader, store)
        span = exporter.get_finished_spans()[-1]
        failed = (span.attributes or {}).get("acme.checks.failed")
        print(f"{request.id} ({request.channel}) {booking.outcome}, trace {format_trace_id(span.context.trace_id)}")
        for score in (score for score in store.scores if score.trace_id == format_trace_id(span.context.trace_id)):
            mark = {True: "pass", False: "FAIL", None: "not run"}[score.value]
            note = f": {score.comment}" if score.comment else ""
            print(f"    {score.name:<16} {mark}{note}")
        if failed:
            print(f"    acme.checks.failed = {failed}")
