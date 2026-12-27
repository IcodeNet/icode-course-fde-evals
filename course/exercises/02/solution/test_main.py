"""Tests for step 0.2. They read the recorded files beside main.py and cases made in the test: no network, no model."""

import pytest

from main import (
    Case,
    Verdict,
    audit,
    leaked_cases,
    lenient_passes,
    load_examples,
    load_golden,
    load_live,
    load_report,
    load_verdicts,
    unseen_slices,
)


def case(id, text="Deliver one pallet to CV9 4ZX on Tuesday.", tags=("channel:email",)):
    return Case(id=id, text=text, tags=list(tags))


# The report on its own looks good.


def test_the_report_says_eleven_of_twelve():
    report = load_report()
    assert (report.passed, report.cases) == (11, 12)
    assert round(report.passed / report.cases, 2) == 0.92


# leaked_cases: golden cases the prompt already shows the model.


def test_a_case_that_is_a_prompt_example_word_for_word_is_leaked():
    assert leaked_cases(
        [case("A1", "Deliver to B12 0ZZ."), case("A2", "Collect from LE1 6ZZ.")], ["Deliver to B12 0ZZ."]
    ) == ["A1"]


def test_case_spaces_and_the_final_full_stop_do_not_hide_a_leak():
    golden = [case("A1", "Court bundle to DE1 9XX by 4pm Friday.")]
    assert leaked_cases(golden, ["court bundle to  DE1 9XX\nby 4pm friday!"]) == ["A1"]


def test_a_different_request_is_not_leaked():
    golden = [case("A1", "Court bundle to DE1 9XX by 4pm Friday.")]
    assert leaked_cases(golden, ["Court bundle to DE1 9XX by 4pm Thursday."]) == []


def test_leaked_cases_keep_the_golden_order():
    golden = [case("A1", "one"), case("A2", "two"), case("A3", "three")]
    assert leaked_cases(golden, ["three", "one"]) == ["A1", "A3"]


def test_two_golden_cases_are_examples_in_the_prompt():
    assert leaked_cases(load_golden(), load_examples()) == ["G01", "G03"]


# lenient_passes: the judge passed what a person failed.


def test_a_judge_pass_on_a_reply_a_person_failed_is_lenient():
    verdicts = [
        Verdict(id="V1", judge="pass", person="fail"),
        Verdict(id="V2", judge="pass", person="pass"),
        Verdict(id="V3", judge="fail", person="fail"),
    ]
    assert lenient_passes(verdicts) == ["V1"]


def test_a_judge_fail_on_a_reply_a_person_passed_is_harsh_not_lenient():
    assert lenient_passes([Verdict(id="V1", judge="fail", person="pass")]) == []


def test_a_verdict_no_person_labelled_is_skipped():
    assert lenient_passes([Verdict(id="V1", judge="pass", person=None)]) == []


def test_the_judge_passed_two_replies_a_person_failed():
    assert lenient_passes(load_verdicts()) == ["G05", "G08"]


# unseen_slices: live traffic the golden set has no case for.


def test_a_live_tag_with_no_golden_case_is_unseen():
    golden = [case("A1", tags=["channel:email"])]
    assert unseen_slices(golden, 100, {"channel:email": 70, "channel:whatsapp": 30}) == [("channel:whatsapp", 0.3)]


def test_a_tag_below_the_minimum_share_is_left_out():
    golden = [case("A1", tags=["channel:email"])]
    assert unseen_slices(golden, 1000, {"channel:email": 990, "channel:fax": 10}, min_share=0.02) == []


def test_a_tag_exactly_at_the_minimum_share_is_kept():
    golden = [case("A1", tags=["channel:email"])]
    assert unseen_slices(golden, 100, {"channel:fax": 2}, min_share=0.02) == [("channel:fax", 0.02)]


def test_unseen_slices_are_sorted_by_share_then_by_name():
    golden = [case("A1", tags=["channel:email"])]
    live = {"service:timed": 10, "channel:whatsapp": 30, "channel:sms": 10, "channel:email": 50}
    assert unseen_slices(golden, 100, live) == [
        ("channel:whatsapp", 0.3),
        ("channel:sms", 0.1),
        ("service:timed", 0.1),
    ]


def test_a_tag_on_any_golden_case_counts_as_covered():
    golden = [case("A1", tags=["channel:email"]), case("A2", tags=["channel:portal", "service:timed"])]
    assert unseen_slices(golden, 100, {"service:timed": 40, "channel:portal": 60}) == []


def test_no_requests_means_no_shares():
    assert unseen_slices([case("A1")], 0, {"channel:whatsapp": 0}) == []


def test_whatsapp_and_hazardous_goods_have_no_golden_case():
    requests, live = load_live()
    found = unseen_slices(load_golden(), requests, live)
    assert [tag for tag, _ in found] == ["channel:whatsapp", "service:hazardous"]
    assert found[0][1] == pytest.approx(347 / 2400)


# audit: the whole claim.


def files():
    requests, live = load_live()
    return load_report(), load_golden(), load_examples(), load_verdicts(), requests, live


def test_the_ninety_two_percent_has_five_reasons_to_doubt_it():
    assert audit(*files()) == [
        "Measured on commit 3f2a1c0, and the release is commit 9b7e4d2: run the eval on the commit you release"
        " (Module 3).",
        "2 of 12 golden cases are also examples in the prompt (G01, G03): the score counts answers the prompt"
        " already holds (Module 1).",
        "The judge passed 2 replies that a person failed (G05, G08): its passes are not evidence until it is"
        " checked (Module 2).",
        "channel:whatsapp is 14.5% of live requests and has no golden case (Modules 1, 5 and 6).",
        "service:hazardous is 4.3% of live requests and has no golden case (Modules 1, 5 and 6).",
    ]


def test_a_clean_claim_has_no_findings():
    report, golden, _, _, _, _ = files()
    tags = {tag for item in golden for tag in item.tags}
    assert audit(report, golden, [], [], 10, dict.fromkeys(tags, 1), current_commit=report.commit) == []
