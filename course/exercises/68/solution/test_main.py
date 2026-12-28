"""Tests for step 6.5. The rules are rules.json and the hours are recorded in hours.jsonl: no network, no chat
channel, and the same result every time."""

from datetime import UTC, datetime, timedelta

import pytest

from main import AlertRule, Observation, evaluate, fires, load_hours, load_rules, rule_problems

RULES = load_rules()
HOURS = load_hours()


def rule(**changes):
    fields = {
        "name": "slow-requests",
        "signal": "latency.p95_ms.1h",
        "comparison": "above",
        "threshold": 8000,
        "minimum": 50,
        "quiet_minutes": 240,
        "owner": "platform-team",
        "runbook": "https://runbooks.example.org/acme/slow-requests",
    }
    return AlertRule(**(fields | changes))


def seen(hour, value, count=300, signal="latency.p95_ms.1h", example=None):
    return Observation(
        time=datetime(2027, 1, 27, tzinfo=UTC) + timedelta(hours=hour),
        signal=signal,
        value=value,
        count=count,
        example=example,
    )


# rule_problems


def test_the_teams_rules_have_no_problems():
    assert rule_problems(RULES) == []
    assert [item.name for item in RULES] == ["whatsapp-quality", "quality-fast-burn", "slow-requests"]


def test_a_rule_with_no_owner_is_refused():
    assert rule_problems([rule(owner="")]) == ["slow-requests has no owner"]
    assert rule_problems([rule(owner="   ")]) == ["slow-requests has no owner"]


def test_every_rule_links_its_runbook_over_https():
    assert rule_problems([rule(runbook="")]) == ["slow-requests has no runbook"]
    assert rule_problems([rule(runbook="http://runbooks.example.org/acme/slow")]) == [
        "slow-requests's runbook is not an https address"
    ]


def test_a_minimum_and_a_quiet_period_are_required():
    assert rule_problems([rule(minimum=0, quiet_minutes=0)]) == [
        "slow-requests needs a minimum of at least 1 request",
        "slow-requests needs a quiet period",
    ]


def test_every_problem_of_every_rule_is_named_at_once_in_order():
    rules = [rule(owner="", runbook=""), rule(name="burn", minimum=0), rule(name="burn")]
    assert rule_problems(rules) == [
        "slow-requests has no owner",
        "slow-requests has no runbook",
        "burn needs a minimum of at least 1 request",
        "burn is used by two rules",
    ]


# fires


def test_a_rule_fires_past_its_threshold_in_its_direction_and_not_at_it():
    assert fires(rule(), seen(0, 9400))
    assert not fires(rule(), seen(0, 8000))
    below = rule(signal="whatsapp.pass_rate.24h", comparison="below", threshold=0.85, minimum=30)
    assert fires(below, seen(0, 0.8, 50, "whatsapp.pass_rate.24h"))
    assert not fires(below, seen(0, 0.85, 50, "whatsapp.pass_rate.24h"))
    assert not fires(below, seen(0, 0.9, 50, "whatsapp.pass_rate.24h"))


def test_a_rule_does_not_fire_below_its_minimum_count():
    # At 03:00 the 95th percentile of 20 requests rests on two slow ones: no message.
    assert not fires(rule(), seen(3, 8753, count=20))
    assert fires(rule(), seen(3, 8753, count=50))


def test_a_rule_reads_only_its_own_signal():
    assert not fires(rule(), seen(0, 9400, signal="quality.burn.1h"))


# evaluate


def test_rules_with_problems_never_run():
    with pytest.raises(ValueError, match="slow-requests has no owner; slow-requests has no runbook"):
        evaluate([rule(owner="", runbook="")], HOURS)


def test_one_incident_sends_one_message_and_a_reminder_per_quiet_period():
    hours = [seen(hour, 9400) for hour in range(10)]
    sent = evaluate([rule()], hours)
    # Ten slow hours, a quiet period of four: messages at 00:00, 04:00 and 08:00, not one an hour.
    assert [message.time.hour for message in sent] == [0, 4, 8]


def test_the_quiet_period_counts_from_the_last_message_even_when_the_rule_stopped_firing():
    hours = [seen(0, 9400), seen(1, 2000), seen(2, 9400), seen(4, 9400)]
    assert [message.time.hour for message in evaluate([rule()], hours)] == [0, 4]


def test_the_recorded_days_send_six_messages_to_three_teams():
    sent = evaluate(RULES, HOURS)
    assert [(message.time.strftime("%d %H:%M"), message.rule, message.owner) for message in sent] == [
        ("26 00:00", "whatsapp-quality", "whatsapp-pilot"),
        ("26 02:20", "quality-fast-burn", "planning-desk"),
        ("26 12:00", "whatsapp-quality", "whatsapp-pilot"),
        ("27 00:00", "whatsapp-quality", "whatsapp-pilot"),
        ("27 12:00", "whatsapp-quality", "whatsapp-pilot"),
        ("27 14:00", "slow-requests", "platform-team"),
    ]
    firings = sum(1 for observation in HOURS for item in RULES if fires(item, observation))
    # 48 hours of WhatsApp below its line, one fast burn and two slow hours: 51 firings, six messages.
    assert firings == 51


def test_every_message_carries_its_rule_its_value_and_its_runbook():
    first, burn = evaluate(RULES, HOURS)[:2]
    assert first.text == "whatsapp-quality: whatsapp.pass_rate.24h is 0.76 (below 0.85) on 50 requests"
    assert first.runbook == "https://runbooks.example.org/acme/whatsapp-quality"
    assert burn.text == "quality-fast-burn: quality.burn.1h_5m is 16.67 (above 14.4) on 288 requests"
    assert burn.runbook == "https://runbooks.example.org/acme/quality-fast-burn"
    assert burn.example is None


def test_the_example_request_is_sent_with_its_phone_numbers_and_email_addresses_replaced():
    examples = [message.example for message in evaluate(RULES, HOURS) if message.example]
    assert examples[:3] == [
        "hi, 2 pallets to NN4 7PB tmrw am pls, call [phone] if any probs",
        "need collection from unit 4 asap ring me on [phone] or [email]",
        "same as last wk but 3 not 2, [phone]",
    ]
    assert not any("07700" in text or "@" in text for text in examples)


def test_the_example_uses_the_shared_phone_pattern_with_dates_kept():
    text = "moved to 05.01.2027 09, call 0044 7700 900123 / 07700-900456 or the depot on 0116 496 0123, 12 pallets"
    sent = evaluate([rule()], [seen(0, 9400, example=text)])
    assert sent[0].example == "moved to 05.01.2027 09, call [phone] / [phone] or the depot on [phone], 12 pallets"


def test_messages_come_in_time_order_whatever_the_order_of_the_hours():
    shuffled = list(reversed(HOURS))
    assert evaluate(RULES, shuffled) == evaluate(RULES, HOURS)


def test_two_rules_that_fire_in_one_hour_send_in_the_order_of_the_rules():
    fast = rule(name="fast", threshold=5000, owner="platform-team")
    slow = rule(name="slower", threshold=9000, owner="on-call")
    sent = evaluate([slow, fast], [seen(0, 9400)])
    assert [message.rule for message in sent] == ["slower", "fast"]


def test_messages_at_one_hour_follow_the_rules_order_whatever_the_order_of_the_observations():
    burn = rule(name="quality-fast-burn", signal="quality.burn.1h", threshold=14.4, minimum=100, owner="planning-desk")
    slow = rule()
    hour = [seen(0, 9400), seen(0, 16.7, signal="quality.burn.1h")]
    for observations in (hour, list(reversed(hour))):
        assert [message.rule for message in evaluate([burn, slow], observations)] == [
            "quality-fast-burn",
            "slow-requests",
        ]
        assert [message.rule for message in evaluate([slow, burn], observations)] == [
            "slow-requests",
            "quality-fast-burn",
        ]


def test_the_fast_burn_page_stops_once_the_last_five_minutes_are_clean():
    # Step 6.4's outage: every request fails from 02:00 to 02:20. The hour still burns at about 16.7 until 03:00,
    # but the five-minute window is clean from 02:25, so the two-window signal is 0 and nobody is paged again.
    burns = [item for item in HOURS if item.signal == "quality.burn.1h_5m"]
    fast = next(item for item in RULES if item.name == "quality-fast-burn")
    assert fast.signal == "quality.burn.1h_5m"
    after = [item for item in burns if datetime(2027, 1, 26, 2, 25, tzinfo=UTC) <= item.time]
    assert after and all(item.value < 14.4 for item in after)
    hour = next(
        item for item in HOURS if item.signal == "quality.burn.1h" and item.time.hour == 3 and item.time.day == 26
    )
    assert hour.value > 14.4
    sent = [message for message in evaluate([fast], HOURS)]
    assert [message.time for message in sent] == [datetime(2027, 1, 26, 2, 20, tzinfo=UTC)]


def test_an_observation_with_no_time_zone_is_refused():
    naive = Observation(time=datetime(2027, 1, 27, 9), signal="latency.p95_ms.1h", value=9400, count=300)
    with pytest.raises(ValueError, match="an observation at 2027-01-27 09:00:00 has no time zone"):
        evaluate([rule()], [seen(0, 2000), naive])


def test_a_rule_on_the_one_hour_rate_alone_stays_in_alarm_after_the_outage():
    # Step 6.4's "long window only" mistake: the hour remembers the outage of 02:00 to 02:20 until 03:00.
    fast = next(item for item in RULES if item.name == "quality-fast-burn")
    long_only = fast.model_copy(update={"signal": "quality.burn.1h", "quiet_minutes": 30})
    night = [item for item in HOURS if item.time < datetime(2027, 1, 26, 4, tzinfo=UTC)]
    assert sum(fires(long_only, item) for item in night) == 9
    assert [message.time.strftime("%H:%M") for message in evaluate([long_only], night)] == ["02:20", "02:50"]
    # The two-window rule fires once and sends once, whatever its quiet period.
    both = fast.model_copy(update={"quiet_minutes": 30})
    assert sum(fires(both, item) for item in night) == 1
    assert [message.time.strftime("%H:%M") for message in evaluate([both], night)] == ["02:20"]
