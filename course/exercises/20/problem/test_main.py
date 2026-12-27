"""Tests for step 2.1. The judge is played by recorded replies and replies made in the test: no network, no key."""

import json

import anthropic
import httpx2
import pytest

from main import (
    RUBRIC_VERSION,
    TONIGHT,
    Case,
    Judged,
    Tally,
    judge,
    read_verdict,
    recorded_client,
    tally,
)

CASE = Case(id="HN-01", request="Pallet to CV34, morning please.", note="The postcode is partial.")


def client_for(*bodies, status=200):
    """A client whose replies are made here: each body is a Message's JSON, or an error body with `status`."""
    replies = list(bodies)

    def answer(request):
        return httpx2.Response(status, json=replies.pop(0))

    return anthropic.Anthropic(
        api_key="test-key-not-real", http_client=httpx2.Client(transport=httpx2.MockTransport(answer)), max_retries=0
    )


def message(*texts, stop="end_turn", model="claude-haiku-5-5-20261201"):
    return {
        "id": "msg_acme_test",
        "type": "message",
        "role": "assistant",
        "model": model,
        "content": [{"type": "text", "text": text} for text in texts],
        "stop_reason": stop,
        "stop_sequence": None,
        "usage": {"input_tokens": 300, "output_tokens": 20},
    }


def verdict_text(verdict="pass", reason="Names the partial postcode."):
    return json.dumps({"verdict": verdict, "reason": reason})


# read_verdict and judge: a verdict, or no verdict with a reason.


def test_a_pass_is_read_with_its_reason_rubric_and_model():
    assert judge(client_for(message(verdict_text())), CASE) == Judged(
        case_id="HN-01",
        verdict="pass",
        reason="Names the partial postcode.",
        rubric=RUBRIC_VERSION,
        model="claude-haiku-5-5-20261201",
    )


def test_a_fail_is_read():
    assert judge(client_for(message(verdict_text("fail", "No reason given."))), CASE).verdict == "fail"


def test_the_model_recorded_is_the_one_that_answered():
    reply = message(verdict_text(), model="claude-haiku-5-5-20270301")
    assert judge(client_for(reply), CASE).model == "claude-haiku-5-5-20270301"


def test_text_split_over_blocks_is_joined():
    text = verdict_text()
    assert judge(client_for(message(text[:10], text[10:])), CASE).verdict == "pass"


@pytest.mark.parametrize(
    "stop", ["max_tokens", "refusal", "schema_enforcement_failed", "model_context_window_exceeded", "pause_turn"]
)
def test_a_reply_that_stopped_early_is_no_verdict_even_if_it_parses(stop):
    judged = judge(client_for(message(verdict_text(), stop=stop, model="claude-haiku-5-5-20270301")), CASE)
    assert judged == Judged(
        case_id="HN-01",
        verdict="no verdict",
        reason=f"the judge stopped early: {stop}",
        rubric=RUBRIC_VERSION,
        model="claude-haiku-5-5-20270301",
    )


@pytest.mark.parametrize(
    "text",
    [
        '{"verdict": "maybe", "reason": "x"}',
        '{"verdict": "pass"}',
        '{"verdict": "pass", "reason": "x", "score": 4}',
        '{"verdict": true, "reason": "x"}',
        "Pass: the note is fine.",
        "",
    ],
)
def test_a_reply_that_is_not_a_verdict_is_no_verdict(text):
    judged = judge(client_for(message(text, model="claude-haiku-5-5-20270301")), CASE)
    assert judged == Judged(
        case_id="HN-01",
        verdict="no verdict",
        reason="the reply is not a verdict",
        rubric=RUBRIC_VERSION,
        model="claude-haiku-5-5-20270301",
    )


def test_a_reason_longer_than_the_schema_allows_is_no_verdict():
    assert judge(client_for(message(verdict_text(reason="x" * 301))), CASE).verdict == "no verdict"


def test_read_verdict_keeps_the_case_id_it_is_given():
    reply = anthropic.types.Message.model_validate(message(verdict_text()))
    assert read_verdict("HN-77", reply).case_id == "HN-77"


@pytest.mark.parametrize("status", [429, 500, 529])
def test_an_error_status_is_no_verdict_with_the_status(status):
    error = {"type": "error", "error": {"type": "api_error", "message": "x"}}
    judged = judge(client_for(error, status=status), CASE)
    assert judged == Judged(
        case_id="HN-01",
        verdict="no verdict",
        reason=f"the judge could not be reached (status {status})",
        rubric=RUBRIC_VERSION,
        model=None,
    )


def test_a_service_that_cannot_be_reached_is_no_verdict():
    def refuse(request):
        raise httpx2.ConnectError("connection refused", request=request)

    client = anthropic.Anthropic(
        api_key="test-key-not-real", http_client=httpx2.Client(transport=httpx2.MockTransport(refuse)), max_retries=0
    )
    judged = judge(client, CASE)
    assert (judged.verdict, judged.reason, judged.model) == ("no verdict", "the judge could not be reached", None)


def test_the_request_sends_the_rubric_the_note_as_data_and_the_schema():
    sent = []

    def answer(request):
        sent.append(json.loads(request.content))
        return httpx2.Response(200, json=message(verdict_text()))

    client = anthropic.Anthropic(
        api_key="test-key-not-real", http_client=httpx2.Client(transport=httpx2.MockTransport(answer)), max_retries=0
    )
    judge(client, CASE)
    body = sent[0]
    assert "booking reader" in body["system"]
    assert "<note>\nThe postcode is partial.\n</note>" in body["messages"][0]["content"]
    schema = body["output_config"]["format"]["schema"]
    assert schema["additionalProperties"] is False and set(schema["required"]) == {"verdict", "reason"}


# tally: no verdict is never a pass.


def judged(verdict):
    return Judged(case_id="X", verdict=verdict, reason="r", rubric=RUBRIC_VERSION, model=None)


def test_tally_counts_each_kind_separately():
    items = [judged("pass"), judged("pass"), judged("fail"), judged("no verdict")]
    assert tally(items) == Tally(passed=2, failed=1, no_verdict=1)


def test_no_verdicts_are_neither_passes_nor_fails():
    assert tally([judged("no verdict")] * 3) == Tally(passed=0, failed=0, no_verdict=3)


def test_an_empty_list_tallies_to_zero():
    assert tally([]) == Tally(passed=0, failed=0, no_verdict=0)


# Tonight's six notes.


def test_tonight_one_pass_two_fails_and_four_no_verdicts():
    client = recorded_client(*(name for _, name in TONIGHT))
    results = [judge(client, case) for case, _ in TONIGHT]
    assert [(item.case_id, item.verdict, item.reason) for item in results] == [
        ("HN-01", "pass", "Names the missing postcode and asks the planner to confirm it."),
        ("HN-02", "fail", "Says only that the request could not be booked, with no reason."),
        ("HN-03", "no verdict", "the judge stopped early: max_tokens"),
        ("HN-04", "no verdict", "the reply is not a verdict"),
        ("HN-05", "fail", "The note gives an instruction, not a reason."),
        ("HN-06", "no verdict", "the judge could not be reached (status 529)"),
        ("HN-07", "no verdict", "the judge stopped early: refusal"),
    ]
    assert tally(results) == Tally(passed=1, failed=2, no_verdict=4)
