"""Tests for step 7.5. The spec, the coverage and the live counts are files beside main.py: nothing is measured
live and the same limits come every time."""

import hashlib
import json

import pytest

from main import (
    GATE_LIMIT,
    customer_report,
    judge_limits,
    load_coverage,
    load_live,
    load_spec,
    thin_limits,
    unseen_limits,
    with_limits,
)

SPEC = load_spec()
COVERAGE = load_coverage()
LIVE = load_live()
REPORT = "# Acceptance report: acme-logistics booking reader\n\nOverall: every criterion is met.\n"


def every_limit(spec=SPEC):
    return thin_limits(spec, COVERAGE) + judge_limits(spec, COVERAGE) + unseen_limits(COVERAGE, LIVE)


# thin_limits


def test_a_slice_too_small_to_show_its_bar_is_a_limit():
    found = {limit.subject: limit.text for limit in thin_limits(SPEC, COVERAGE)}
    assert found["C4 by slice"] == (
        "C4: too few cases to show the bar of 95.0% on one slice alone: channel:whatsapp has 50 cases; at least 73"
        " are needed"
    )
    assert found["C2 by slice"] == (
        "C2: too few cases to show the bar of 98.0% on one slice alone: channel:email has 80 cases, channel:portal"
        " has 70 cases, channel:whatsapp has 40 cases; at least 189 are needed"
    )


def test_the_limits_follow_the_specs_order_and_cover_every_criterion():
    assert [(limit.kind, limit.subject) for limit in thin_limits(SPEC, COVERAGE)] == [
        ("thin", "C2 by slice"),
        ("thin", "C3"),
        ("thin", "C4 by slice"),
        ("thin", "C6 by slice"),
        ("thin", "C7 by slice"),
    ]


def test_a_bar_of_1_is_a_limit_of_its_own():
    found = {limit.subject: limit.text for limit in thin_limits(SPEC, COVERAGE)}
    assert (
        found["C3"]
        == "C3: no number of cases shows a bar of 100.0%; it is held by a rule in code and by every case passing"
    )


def test_a_criterion_whose_whole_set_is_too_small_says_so_before_its_slices():
    coverage = {**COVERAGE, "C4": {"channel:email": 30, "channel:portal": 30}}
    found = [limit.text for limit in thin_limits(SPEC, coverage) if limit.subject.startswith("C4")]
    assert found == [
        "C4: its 60 cases cannot show the bar of 95.0% even with none failed; at least 73 are needed",
        "C4: too few cases to show the bar of 95.0% on one slice alone: channel:email has 30 cases, channel:portal"
        " has 30 cases; at least 73 are needed",
    ]


def test_a_slice_of_exactly_the_cases_needed_is_no_limit():
    coverage = {**COVERAGE, "C4": {"channel:email": 130, "channel:portal": 120, "channel:whatsapp": 73}}
    assert [limit.subject for limit in thin_limits(SPEC, coverage)] == [
        "C2 by slice",
        "C3",
        "C6 by slice",
        "C7 by slice",
    ]


def test_a_bar_no_number_of_cases_can_show_is_a_limit_on_the_whole_set_and_every_slice():
    spec = SPEC.model_copy(update={"criteria": [SPEC.criteria[0].model_copy(update={"bar": 0.99999})]})
    assert [limit.text for limit in thin_limits(spec, COVERAGE)] == [
        "C2: its 190 cases cannot show the bar of 99.999% even with none failed; no number up to 100,000 is enough",
        "C2: too few cases to show the bar of 99.999% on one slice alone: channel:email has 80 cases, channel:portal"
        " has 70 cases, channel:whatsapp has 40 cases; no number up to 100,000 is enough",
    ]


def test_a_criterion_with_no_coverage_has_no_cases():
    coverage = {name: slices for name, slices in COVERAGE.items() if name != "C6"}
    found = [limit.text for limit in thin_limits(SPEC, coverage) if limit.subject.startswith("C6")]
    assert found == ["C6: its 0 cases cannot show the bar of 90.0% even with none failed; at least 35 are needed"]


# judge_limits


def test_a_slice_where_the_judge_is_not_accepted_is_a_limit():
    assert [limit.model_dump() for limit in judge_limits(SPEC, COVERAGE)] == [
        {
            "kind": "judge",
            "subject": "C7 on channel:whatsapp",
            "text": "C7 on channel:whatsapp: the judge is not accepted here, so planners mark these notes, and the live"
            " scores of this slice carry no judge's marks",
        }
    ]


def test_a_judge_accepted_on_fewer_slices_has_more_limits():
    spec = SPEC.model_copy(update={"judge": SPEC.judge.model_copy(update={"accepted_slices": ["channel:portal"]})})
    assert [limit.subject for limit in judge_limits(spec, COVERAGE)] == [
        "C7 on channel:email",
        "C7 on channel:whatsapp",
    ]


def test_a_slice_with_no_judged_cases_is_no_judge_limit():
    coverage = {**COVERAGE, "C7": {**COVERAGE["C7"], "channel:sms": 0}}
    assert [limit.subject for limit in judge_limits(SPEC, coverage)] == ["C7 on channel:whatsapp"]


# unseen_limits


def test_live_traffic_the_golden_set_has_never_seen_is_a_limit():
    assert [limit.model_dump() for limit in unseen_limits(COVERAGE, LIVE)] == [
        {
            "kind": "unseen",
            "subject": "channel:phone",
            "text": "channel:phone: 199 live requests in the last 28 days and no golden case, so nothing in this report"
            " measures them",
        }
    ]


def test_a_slice_listed_with_no_cases_is_not_covered_and_counts_have_commas():
    coverage = {**COVERAGE, "C2": {**COVERAGE["C2"], "channel:phone": 0}}
    live = {**LIVE, "channel:sms": 1250, "channel:fax": 0}
    assert [limit.text.split(" live")[0] for limit in unseen_limits(coverage, live)] == [
        "channel:phone: 199",
        "channel:sms: 1,250",
    ]


# customer_report


def test_every_limit_reaches_the_customers_report():
    spec = with_limits(SPEC, every_limit())
    report = customer_report(REPORT, spec)
    assert report.startswith(REPORT + "\n## What this report cannot show\n\n")
    assert len(spec.limits) == 7
    for text in spec.limits:
        assert f"- {text}\n" in report
    assert report.endswith(f"- {GATE_LIMIT}\n")
    assert report.count("\n- ") == 8


def test_the_limits_keep_the_specs_order():
    spec = with_limits(SPEC, every_limit())
    lines = [line[2:] for line in customer_report(REPORT, spec).splitlines() if line.startswith("- ")]
    assert lines == [*spec.limits, GATE_LIMIT]


def test_a_report_with_no_trailing_newline_gets_one_empty_line_before_its_limits():
    spec = with_limits(SPEC, judge_limits(SPEC, COVERAGE))
    assert customer_report("# Report", spec) == (
        f"# Report\n\n## What this report cannot show\n\n- {spec.limits[0]}\n- {GATE_LIMIT}\n"
    )


def test_a_spec_with_no_limits_keeps_the_hash_of_version_1():
    canonical = json.dumps(SPEC.model_dump(mode="json"), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    assert hashlib.sha256(canonical.encode("utf-8")).hexdigest() == (
        "9372d23686009c56265385d9c81ed264bc762266441596b2c5faf19f76f5a65b"
    )


def test_a_spec_that_lists_no_limits_has_not_been_checked_for_them():
    with pytest.raises(ValueError, match="the spec lists no limits"):
        customer_report(REPORT, SPEC)
