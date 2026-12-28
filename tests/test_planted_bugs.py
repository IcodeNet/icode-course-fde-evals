"""Each lesson's tests catch the mistakes a learner is likely to make.

Every case copies a step's solution, plants one bug in its main.py, runs the step's own tests on the copy and expects
them to fail. A planted bug that the tests do not catch is a gap in the specification.
"""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

EXERCISES = Path(__file__).resolve().parents[1] / "course" / "exercises"

# (step, what the bug is, text in the solution's main.py, the text that replaces it)
PLANTED = [
    (
        "01",
        "the bar is multiplied as a float and rounded up",
        "    exact = Fraction(str(bar)) * cases\n    whole = exact.numerator // exact.denominator\n"
        "    return whole if whole == exact else whole + 1\n",
        "    import math\n\n    return math.ceil(bar * cases)\n",
    ),
    (
        "01",
        "the allowed failures are rounded down as a float",
        "    exact = Fraction(str(bar)) * cases\n    whole = exact.numerator // exact.denominator\n"
        "    return whole if whole == exact else whole + 1\n",
        "    import math\n\n    return cases - math.floor(cases * (1 - bar))\n",
    ),
    ("01", "a metric of only spaces counts", 'if not (criterion.metric or "").strip():', "if not criterion.metric:"),
    (
        "01",
        "a golden set without a version passes",
        "if not set_name.strip() or not version.strip():",
        "if not set_name.strip():",
    ),
    ("01", "a bar of 0 is accepted", "if bar is None or not 0 < bar <= 1:", "if bar is None or not 0 <= bar <= 1:"),
    (
        "01",
        "a bar of 1 is reported as allowing no failures",
        "and bar < 1 and passes_needed(cases, bar) == cases:",
        "and passes_needed(cases, bar) == cases:",
    ),
    (
        "01",
        "the size check runs against a missing bar",
        "    if cases is not None and bar is not None and bar < 1",
        "    if cases is not None and (bar or 0.98) < 1",
    ),
    ("02", "texts are compared without normalising", "if normalise(case.text) in shown]", "if case.text in shown]"),
    (
        "02",
        "an unlabelled verdict counts as lenient",
        'verdict.judge == "pass" and verdict.person == "fail"',
        'verdict.judge == "pass" and verdict.person != "pass"',
    ),
    (
        "02",
        "a harsh fail counts as lenient",
        'verdict.judge == "pass" and verdict.person == "fail"',
        "verdict.judge != verdict.person and verdict.person is not None",
    ),
    ("02", "a slice exactly at the minimum is dropped", "if share >= min_share]", "if share > min_share]"),
    ("02", "covered slices are reported too", "if tag not in covered]", "]"),
    ("02", "slices are sorted by name only", "key=lambda item: (-item[1], item[0])", "key=lambda item: item[0]"),
    ("02", "no requests divides by zero", "    if requests <= 0:\n        return []\n", ""),
    (
        "10",
        "postcodes are compared without normalising",
        "and normalise_postcode(output.postcode) == wanted",
        "and output.postcode == expected.postcode",
    ),
    ("10", "a partial postcode is matched", "    if not POSTCODE.fullmatch(joined):\n        return None\n", ""),
    (
        "10",
        "windows are compared as text",
        "and output.window_start == expected.window_start",
        "and str(output.window_start) == str(expected.window_start).replace('+00:00', 'Z')",
    ),
    ("10", "a hand-over is measured on the postcode", '    if expected.outcome == "booked":\n', "    if True:\n"),
    (
        "10",
        "a missing output is skipped",
        "            output = by_case.get(case.id)\n",
        "            output = by_case.get(case.id)\n            if output is None:\n                continue\n",
    ),
    ("12", "a booking with no postcode loads", 'if not (postcode or "").strip():', "if postcode is None and False:"),
    ("12", "a window ending at its start loads", "elif end <= start:", "elif end < start:"),
    (
        "12",
        "blank lines shift the numbering",
        "    for number, line in enumerate(text.splitlines(), start=1):\n"
        "        if not line.strip():\n            continue\n",
        "    lines = [line for line in text.splitlines() if line.strip()]\n"
        "    for number, line in enumerate(lines, start=1):\n",
    ),
    (
        "12",
        "a duplicate replaces the first",
        "        if case.id in seen:\n"
        '            errors.append(f"line {number}: duplicate id {case.id}")\n'
        "            continue\n",
        "",
    ),
    (
        "12",
        "a case for another criterion counts as coverage",
        "serving = [case for case in cases if criterion in case.criteria]",
        "serving = list(cases)",
    ),
    (
        "14",
        "placeholders are numbered across kinds",
        'count = sum(1 for known in seen if known.startswith(f"{kind}:"))',
        "count = len(seen)",
    ),
    ("14", "copies are kept", "        if key in keys:\n            continue\n", ""),
    (
        "14",
        "duplicates are found before redaction",
        "        key = duplicate_key(text)\n",
        "        key = duplicate_key(request.text)\n",
    ),
    (
        "16",
        "the hash depends on the order of the cases",
        'ordered = sorted(cases, key=lambda case: str(case["id"]))',
        "ordered = cases",
    ),
    (
        "16",
        "the hash depends on the order of the keys",
        "lines = [json.dumps(case, sort_keys=True,",
        "lines = [json.dumps(case, sort_keys=False,",
    ),
    (
        "16",
        "text outside ASCII is escaped",
        'separators=(",", ":"), ensure_ascii=False)',
        'separators=(",", ":"), ensure_ascii=True)',
    ),
    (
        "16",
        "leaks are checked against one prompt version only",
        "        for version in sorted(prompts):\n",
        "        for version in sorted(prompts)[-1:]:\n",
    ),
    (
        "16",
        "an edited set is compared under its old name",
        "    if baseline.set_hash != candidate.set_hash:\n",
        "    if False:\n",
    ),
    (
        "18",
        "the normal interval is used",
        "    half = z / denominator * math.sqrt(p * (1 - p) / n + z**2 / (4 * n**2))\n",
        "    half = z * math.sqrt(p * (1 - p) / n)\n    centre = p\n",
    ),
    (
        "18",
        "the ends are left to rounding on perfect and empty runs",
        "    low = 0.0 if passed == 0 else max(0.0, centre - half)\n"
        "    high = 1.0 if passed == cases else min(1.0, centre + half)\n",
        "    low, high = max(0.0, centre - half), min(1.0, centre + half)\n",
    ),
    ("18", "met is decided on the point score", "    if low >= bar:\n", "    if passed / cases >= bar:\n"),
    (
        "18",
        "a bar of 1 is met by a perfect run",
        'return "not met" if passed < cases else "not shown"',
        'return "not met" if passed < cases else "met"',
    ),
    (
        "20",
        "the stop reason is not read",
        'if message.stop_reason != "end_turn":',
        'if message.stop_reason == "refusal":',
    ),
    (
        "20",
        "only the first text block is read",
        'for block in message.content if block.type == "text")',
        'for block in message.content[:1] if block.type == "text")',
    ),
    (
        "20",
        "the requested model is recorded instead of the answering one",
        "rubric=RUBRIC_VERSION, model=message.model\n",
        "rubric=RUBRIC_VERSION, model=MODEL\n",
    ),
    (
        "20",
        "only rate limits are caught",
        "except anthropic.APIStatusError as error:",
        "except anthropic.RateLimitError as error:",
    ),
    (
        "20",
        "a refused connection is not caught",
        "except anthropic.APIConnectionError:",
        "except anthropic.APITimeoutError:",
    ),
    (
        "20",
        "no verdict is counted as a pass",
        'passed=sum(item.verdict == "pass" for item in judged)',
        'passed=sum(item.verdict != "fail" for item in judged)',
    ),
    (
        "22",
        "unlabelled rows are counted",
        'if row.planner is None or row.judge == "no verdict":',
        'if row.judge == "no verdict":',
    ),
    (
        "22",
        "no verdicts are counted",
        'if row.planner is None or row.judge == "no verdict":',
        "if row.planner is None:",
    ),
    (
        "22",
        "the lenient rate is out of all notes",
        "    low, high = wilson(counts.lenient, counts.planner_fails)\n"
        "    return counts.lenient / counts.planner_fails, low, high\n",
        "    low, high = wilson(counts.lenient, counts.labelled)\n"
        "    return counts.lenient / counts.labelled, low, high\n",
    ),
    (
        "22",
        "the point rate is used instead of the upper end",
        "elif rate[2] > max_lenient:",
        "elif rate[0] > max_lenient:",
    ),
    (
        "22",
        "too few failed notes are accepted",
        "if counts.planner_fails < min_fails or rate is None:",
        "if rate is None:",
    ),
    ("24", "runs are matched by position", "note = planner[run.case_id]", "note = frozen[runs.index(run)]"),
    (
        "24",
        "no verdicts are counted as fails",
        'if run.verdict == "no verdict" or note.planner != "fail":',
        'if note.planner != "fail":',
    ),
    (
        "24",
        "a slice missing from the new run is ignored",
        "        new_lenient, new_fails = new.get(name, (0, 0))\n",
        "        if name not in new:\n            continue\n        new_lenient, new_fails = new[name]\n",
    ),
    (
        "24",
        "a slice the old judge was never accepted on is reported",
        "        if not accepted(lenient, fails):\n            continue\n",
        "",
    ),
    (
        "24",
        "runs with no reply raise the alert",
        "if run.model is not None and run.model != pinned",
        "if run.model != pinned",
    ),
    (
        "26",
        "the rubric version is left out of the key",
        "payload = json.dumps([rubric_version, model, case.request,",
        "payload = json.dumps([model, case.request,",
    ),
    (
        "26",
        "the case id is in the key",
        "payload = json.dumps([rubric_version, model, case.request,",
        "payload = json.dumps([rubric_version, model, case.id, case.request,",
    ),
    (
        "26",
        "the budget is checked without the call's estimate",
        "        if spent + estimate(case) > budget:\n",
        "        if spent > budget:\n",
    ),
    (
        "26",
        "the estimate is added to spending instead of the real cost",
        "spent += input_tokens * PRICE_IN / 1_000_000 + output_tokens * PRICE_OUT / 1_000_000",
        "spent += estimate(case)",
    ),
    (
        "26",
        "a budget refusal is cached",
        '            outcomes.append(Outcome(case_id=case.id, verdict="no verdict", source="budget"))\n',
        '            cache[key] = "fail"\n'
        '            outcomes.append(Outcome(case_id=case.id, verdict="no verdict", source="budget"))\n',
    ),
    (
        "26",
        "the budget is checked after the call",
        "        if spent + estimate(case) > budget:\n"
        '            outcomes.append(Outcome(case_id=case.id, verdict="no verdict", source="budget"))\n'
        "            continue\n"
        "        verdict, input_tokens, output_tokens = call(case)\n",
        "        verdict, input_tokens, output_tokens = call(case)\n"
        "        if spent + estimate(case) > budget:\n"
        '            outcomes.append(Outcome(case_id=case.id, verdict="no verdict", source="budget"))\n'
        "            continue\n",
    ),
    (
        "30",
        "a missing output is left out",
        "marks=[pytest.mark.slice(*case.tags)]) for case in cases\n",
        "marks=[pytest.mark.slice(*case.tags)]) for case in cases if case.id in outputs\n",
    ),
    ("30", "only the first tag is on the mark", "pytest.mark.slice(*case.tags)]", "pytest.mark.slice(*case.tags[:1])]"),
    (
        "30",
        "an outcome mismatch is reported with its field problems",
        '        return [f"outcome: expected {expected.outcome}, got {output.outcome}"]\n',
        "        pass\n",
    ),
    (
        "30",
        "an error is recorded as a failure",
        '            else:\n                self.results[case_id] = "error"\n        elif report.failed:',
        '            else:\n                self.results[case_id] = "failed"\n        elif report.failed:',
    ),
    (
        "30",
        "pytest.fail is recorded as an error",
        "excinfo.errisinstance((AssertionError, pytest.fail.Exception))",
        "excinfo.errisinstance(AssertionError)",
    ),
    (
        "30",
        "an expected failure is recorded as a skip",
        '                self.results[case_id] = "xfailed" if xfail else "skipped"\n'
        '        elif report.when == "call":',
        '                self.results[case_id] = "skipped"\n        elif report.when == "call":',
    ),
    (
        "30",
        "an unexpected pass is recorded as a pass",
        'self.results[case_id] = "xpassed" if xfail else "passed"',
        'self.results[case_id] = "passed"',
    ),
    (
        "30",
        "a teardown error is ignored",
        '        elif report.failed:\n            self.results[case_id] = "error"\n        return report\n',
        "        return report\n",
    ),
    (
        "30",
        "a param id shared by two tests is overwritten",
        "        if self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:\n            case_id = item.nodeid\n"
        "            number = 2\n"
        "            while self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:\n"
        '                case_id = f"{item.nodeid} ({number})"\n'
        "                number += 1\n",
        "",
    ),
    ("30", "the exit status is not written", '            "exitstatus": int(exitstatus),\n', ""),
    (
        "30",
        "results are written only when every case passes",
        "        self.path.write_text(",
        "        if exitstatus == 0:\n            self.path.write_text(",
    ),
    ("32", "missing results are ignored", "    if diff.removed:\n", "    if False:\n"),
    (
        "32",
        "the test is run on all cases",
        "    p = sign_test(r, f)\n",
        "    p = sign_test(r, len(set(baseline) & set(candidate)) - r)\n",
    ),
    ("32", "the p is one-sided", "return min(1.0, 2 * tail / 2**changed)", "return min(1.0, tail / 2**changed)"),
    (
        "32",
        "a never case blocks only when it regressed",
        '        if candidate.get(case) != "passed"\n',
        "        if case in diff.regressions\n",
    ),
    ("32", "inconclusive is reported as a pass", "    if r > f:\n", "    if False:\n"),
    ("34", "an always failing case is called flaky", "if any(results) and not all(results)", "if not all(results)"),
    ("34", "an expired entry is accepted", "if entry.until < today:", "if entry.until < today - timedelta(days=7):"),
    ("34", "an entry ending today is refused", "if entry.until < today:", "if entry.until <= today:"),
    ("34", "a never case is quarantined", "    if case in never:\n", "    if False:\n"),
    (
        "34",
        "a broken entry removes its case",
        "            notes.extend(problems)\n            continue\n",
        "            notes.extend(problems)\n",
    ),
    (
        "36",
        "the baseline is taken from the pull request's own branch",
        'base = event["pull_request"]["base"]',
        'base = event["pull_request"]["head"]',
    ),
    (
        "36",
        "a push compares with the pushed commit",
        'return default, str(event["before"])',
        'return default, str(event["after"])',
    ),
    (
        "36",
        "the job is green when the report is missing",
        "            )\n            return 1\n",
        "            )\n            return 0\n",
    ),
    (
        "36",
        "inconclusive exits zero without an override",
        'if data["result"] in PASSING:',
        'if data["result"] in (*PASSING, "inconclusive"):',
    ),
    (
        "36",
        "a result the gate does not know passes",
        'PASSING = ("pass",)',
        'PASSING = ("pass", "passed", "unknown", "")',
    ),
    (
        "36",
        "an override for another pull request is accepted",
        '    if data.get("pull_request") != pull_request:\n',
        "    if False:\n",
    ),
    (
        "36",
        "an override with no reason is accepted",
        '    if not str(data.get("reason") or "").strip():\n',
        "    if False:\n",
    ),
    (
        "36",
        "an override lets a block through",
        '        if data["result"] == "inconclusive":\n',
        '        if data["result"] in ("inconclusive", "block"):\n',
    ),
    (
        "36",
        "the summary is replaced, not appended",
        'with summary.open("a", encoding="utf-8")',
        'with summary.open("w", encoding="utf-8")',
    ),
    (
        "36",
        "the workflows are not protected",
        'PROTECTED = ("gate/", "golden/", ".github/", "evals/", "recorded/", "CODEOWNERS")',
        'PROTECTED = ("gate/", "golden/", "evals/", "recorded/", "CODEOWNERS")',
    ),
    (
        "36",
        "an override beside the code is refused",
        "    moves_the_bar = [path for path in protected if not path.startswith(OVERRIDES)]\n",
        "    moves_the_bar = protected\n",
    ),
    (
        "36",
        "an override needs no owner's approval",
        "    for path in protected:\n",
        "    for path in [path for path in protected if not path.startswith(OVERRIDES)]:\n",
    ),
    (
        "36",
        "a bar lowered beside the code is allowed",
        "    if moves_the_bar and len(protected) < len(changed):\n",
        "    if False:\n",
    ),
    (
        "30",
        "a param id that looks like a node id overwrites that test",
        "            number = 2\n"
        "            while self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:\n"
        '                case_id = f"{item.nodeid} ({number})"\n'
        "                number += 1\n",
        "",
    ),
    (
        "30",
        "a numbered key is picked without checking that it is free",
        "            while self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:\n"
        '                case_id = f"{item.nodeid} ({number})"\n'
        "                number += 1\n",
        "            if self.nodes.setdefault(case_id, item.nodeid) != item.nodeid:\n"
        '                case_id = f"{item.nodeid} ({number})"\n',
    ),
    (
        "30",
        "an old results file is kept when the session never starts",
        "    results.unlink(missing_ok=True)\n",
        "",
    ),
    (
        "36",
        "the bar check passes approvers' logins as if they were teams",
        "    approvals = approving_teams(logins, teams)\n",
        "    approvals = logins\n",
    ),
    (
        "32",
        "a never case missing from both runs passes",
        '        if candidate.get(case) != "passed"\n',
        '        if case in candidate and candidate[case] != "passed"\n',
    ),
    (
        "34",
        "a case listed twice uses one of its entries",
        "        if listed.count(entry.case_id) > 1:\n",
        "        if False:\n",
    ),
    (
        "36",
        "CODEOWNERS itself is not protected",
        'PROTECTED = ("gate/", "golden/", ".github/", "evals/", "recorded/", "CODEOWNERS")',
        'PROTECTED = ("gate/", "golden/", ".github/", "evals/", "recorded/")',
    ),
    (
        "36",
        "a team counts with no approver in it",
        "if approving & {login.casefold() for login in logins})",
        "if logins)",
    ),
    (
        "36",
        "logins are matched by case",
        "    approving = {login.casefold() for login in approvers}\n",
        "    approving = set(approvers)\n",
    ),
    (
        "40",
        "a span is never ended",
        '                with tracer.start_as_current_span("book delivery") as book:\n'
        '                    book.set_attribute("acme.booking.postcode", booking.postcode or "")\n',
        '                book = tracer.start_span("book delivery")\n'
        '                book.set_attribute("acme.booking.postcode", booking.postcode or "")\n',
    ),
    (
        "40",
        "an exception is recorded without setting the span's status",
        "                    call.set_status(Status(StatusCode.ERROR, str(error)))\n",
        "",
    ),
    (
        "40",
        "a batch processor, so the spans are not exported when they end",
        "    provider.add_span_processor(SimpleSpanProcessor(exporter))\n",
        "    from opentelemetry.sdk.trace.export import BatchSpanProcessor\n\n"
        "    provider.add_span_processor(BatchSpanProcessor(exporter))\n",
    ),
    (
        "40",
        "the request's own span is marked as an error when the model fails",
        '                    booking, reason = HAND_OVER, "reader failed"\n',
        '                    booking, reason = HAND_OVER, "reader failed"\n'
        "                    root.set_status(Status(StatusCode.ERROR, str(error)))\n",
    ),
    (
        "40",
        "the model is asked before the legal-documents rule",
        "        if LEGAL.search(request.text):\n",
        "        if LEGAL.search(request.text) and reader(request).outcome:\n",
    ),
    (
        "40",
        "the service is not named",
        '    provider = TracerProvider(resource=Resource.create({"service.name": SERVICE}))\n',
        "    provider = TracerProvider()\n",
    ),
    (
        "42",
        "tokens are recorded under a home-made name",
        "        gen_ai.GEN_AI_USAGE_INPUT_TOKENS: reply.usage.input_tokens + cache_read + cache_creation,\n",
        '        "llm.usage.input_tokens": reply.usage.input_tokens + cache_read + cache_creation,\n',
    ),
    (
        "42",
        "the requested model is reported as the one that answered",
        "        gen_ai.GEN_AI_RESPONSE_MODEL: reply.model,\n",
        "        gen_ai.GEN_AI_RESPONSE_MODEL: MODEL,\n",
    ),
    (
        "42",
        "the request attributes are set only after the call",
        ", kind=SpanKind.CLIENT, attributes=request_attributes(MODEL, MAX_TOKENS)\n",
        ", kind=SpanKind.CLIENT\n",
    ),
    (
        "42",
        "a failed call has no error.type",
        "            span.set_attribute(error_attributes.ERROR_TYPE, qualified_name(error))\n",
        "",
    ),
    (
        "42",
        "the model call is not a client span",
        "kind=SpanKind.CLIENT",
        "kind=SpanKind.INTERNAL",
    ),
    (
        "42",
        "an old name is accepted",
        "        if name in OLD_NAMES:\n",
        "        if name in ():\n",
    ),
    (
        "42",
        "a missing required name is not reported",
        '    problems.extend(f"{name} is missing" for name in REQUIRED if name not in attributes)\n',
        "",
    ),
    (
        "44",
        "the worker starts a new trace",
        'start_as_current_span("process booking", context=context, kind=SpanKind.CONSUMER)',
        'start_as_current_span("process booking", kind=SpanKind.CONSUMER)',
    ),
    (
        "44",
        "the context is read from the wrong message",
        '        context = PROPAGATOR.extract(message.get("headers", {}))\n',
        '        context = PROPAGATOR.extract((queue or [message])[-1].get("headers", {}))\n',
    ),
    (
        "44",
        "the caller's context is ignored",
        "    return PROPAGATOR.extract(headers)\n",
        "    return PROPAGATOR.extract({})\n",
    ),
    (
        "44",
        "the worker's span is not a consumer span",
        "kind=SpanKind.CONSUMER",
        "kind=SpanKind.INTERNAL",
    ),
    (
        "46",
        "a redacted attribute is still present in an event",
        "Event(redact_value(event.name), redact_attributes(event.attributes), timestamp=event.timestamp)",
        "Event(event.name, event.attributes, timestamp=event.timestamp)",
    ),
    (
        "46",
        "redaction after export",
        "        self.inner.on_end(copy)\n",
        "        self.inner.on_end(span)\n",
    ),
    (
        "46",
        "the status description is not redacted",
        '"[text]" if span.status.description else None',
        "span.status.description",
    ),
    (
        "46",
        "a personal attribute is redacted by pattern only",
        "        if name in PERSONAL:\n",
        "        if name in PERSONAL and not isinstance(value, str):\n",
    ),
    (
        "46",
        "the copy loses its trace ids",
        "            context=span.context,\n            parent=span.parent,\n",
        "            context=None,\n            parent=None,\n",
    ),
    (
        "48",
        "a head sampler is promised to keep error traces",
        "    provider = TracerProvider(sampler=ALWAYS_ON,",
        "    from opentelemetry.sdk.trace.sampling import TraceIdRatioBased\n\n"
        "    provider = TracerProvider(sampler=TraceIdRatioBased(rate),",
    ),
    (
        "48",
        "the exporter's keys are in code",
        "    return OTLPSpanExporter(session=session)\n",
        '    return OTLPSpanExporter(\n        endpoint="http://localhost:3000/api/public/otel/v1/traces",\n'
        '        headers={"Authorization": "Bearer sk-lf-in-code"},\n        session=session,\n    )\n',
    ),
    (
        "48",
        "hand-overs are kept only at the rate",
        '    if any((span.attributes or {}).get("acme.booking.outcome") == "hand-over" for span in spans):\n'
        "        return True\n",
        "",
    ),
    (
        "48",
        "the high bits of the trace id are used",
        "    low: int = spans[0].context.trace_id & LOW_BITS\n",
        "    low: int = spans[0].context.trace_id >> 64\n",
    ),
    (
        "48",
        "the redacting processor is left out",
        "    provider.add_span_processor(TailSampler(RedactingProcessor(SimpleSpanProcessor(exporter)), rate))",
        "    provider.add_span_processor(TailSampler(SimpleSpanProcessor(exporter), rate))",
    ),
    (
        "46",
        "the span's name is not redacted",
        "            name=redact_value(span.name),\n",
        "            name=span.name,\n",
    ),
    (
        "46",
        "link attributes are not redacted",
        "        links = [Link(link.context, redact_attributes(link.attributes)) for link in span.links]\n",
        "        links = list(span.links)\n",
    ),
    (
        "46",
        "the copy loses its links",
        "            links=links,\n",
        "            links=(),\n",
    ),
    (
        "46",
        "the copy loses its kind",
        "            kind=span.kind,\n",
        "",
    ),
    (
        "46",
        "an error's message is redacted by pattern only",
        '    exception_attributes.EXCEPTION_MESSAGE: "[text]",\n',
        "",
    ),
    (
        "46",
        "a model call's prompt is redacted by pattern only",
        '    gen_ai_attributes.GEN_AI_INPUT_MESSAGES: "[text]",\n',
        "",
    ),
    (
        "46",
        "the email pattern tries every position",
        'EMAIL = re.compile(r"(?<![\\w.+-])[\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+\\b")',
        'EMAIL = re.compile(r"\\b[\\w.+-]+@[\\w-]+(?:\\.[\\w-]+)+\\b")',
    ),
    (
        "42",
        "cached input tokens are left out",
        "reply.usage.input_tokens + cache_read + cache_creation,\n        gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS",
        "reply.usage.input_tokens,\n        gen_ai.GEN_AI_USAGE_OUTPUT_TOKENS",
    ),
    (
        "42",
        "a removed name is reported as an old name with no replacement",
        '                problems.append(f"{name} is removed: do not send it")\n',
        '                problems.append(f"{name} is an old name: use {replacement}")\n',
    ),
    (
        "48",
        "a trace is exported before its last span ends",
        "            self.held.setdefault(group, []).append(span)\n",
        "            self.held.setdefault(group, []).append(span)\n            self.inner.on_end(span)\n",
    ),
    (
        "48",
        "spans are held by trace id, not by local root",
        "            group = self.roots.pop(span_id, span_id)\n",
        "            self.roots.pop(span_id, None)\n            group = span.context.trace_id\n",
    ),
    (
        "48",
        "spans still open when their group is decided stay in it",
        "            for open_span in [span_id for span_id, root in self.roots.items() if root == group]:\n"
        "                del self.roots[open_span]\n",
        "",
    ),
    (
        "48",
        "a later part of a trace with a kept part is decided by rate",
        "            if trace_id in self.kept_traces or keep(spans, self.rate):\n",
        "            if keep(spans, self.rate):\n",
    ),
    (
        "48",
        "kept traces are never forgotten",
        "                while len(self.kept_traces) > MAX_KEPT:\n"
        "                    self.kept_traces.popitem(last=False)\n",
        "",
    ),
    (
        "48",
        "the newest kept trace is forgotten first",
        "                    self.kept_traces.popitem(last=False)\n",
        "                    self.kept_traces.popitem()\n",
    ),
    (
        "48",
        "open spans are never forgotten",
        "            while len(self.roots) > MAX_OPEN:\n                self.roots.popitem(last=False)\n",
        "",
    ),
    (
        "48",
        "spans whose root never ends are held for ever",
        "if now - (spans[0].end_time or now) > MAX_HOLD_NS]",
        "if False]",
    ),
    (
        "48",
        "a group's own spans reset its time limit",
        "if now - (spans[0].end_time or now) > MAX_HOLD_NS]",
        "if now - (spans[-1].end_time or now) > MAX_HOLD_NS]",
    ),
    (
        "48",
        "held spans are dropped at shutdown",
        "            out = self.decide(list(self.held))\n",
        "            self.held.clear()\n            out: list[ReadableSpan] = []\n",
    ),
    (
        "48",
        "a flush stops at the sampler and leaves the inner processor's queue unsent",
        "        self.decide_all()\n        return self.inner.force_flush(timeout_millis)\n",
        "        self.decide_all()\n        return True\n",
    ),
    (
        "46",
        "a tool call's arguments are redacted by pattern only",
        '    gen_ai_attributes.GEN_AI_TOOL_CALL_ARGUMENTS: "[text]",\n',
        "",
    ),
    (
        "42",
        "the OpenAI conventions' names are called home-made",
        "        elif name not in GENERAL_NAMES | PROVIDER_NAMES and not name.startswith(OWN):\n",
        "        elif name not in GENERAL_NAMES and not name.startswith(OWN):\n",
    ),
    (
        "50",
        "the trace id is written in decimal",
        "    return format_trace_id(context.trace_id)\n",
        "    return str(context.trace_id)\n",
    ),
    (
        "50",
        "the trace id loses its leading zeros",
        "    return format_trace_id(context.trace_id)\n",
        '    return f"{context.trace_id:x}"\n',
    ),
    (
        "50",
        "a span with no trace is accepted",
        '    if not context.is_valid:\n        raise ValueError("the span has no trace")\n',
        "",
    ),
    (
        "50",
        "a check that raises drops the booking",
        "        try:\n"
        "            result = check(request, booking)\n"
        "        except Exception as error:\n"
        "            scores.append(\n"
        '                Score(trace_id=trace_id, name=name, value=None, comment=f"the check raised {'
        'type(error).__name__}")\n'
        "            )\n"
        "            continue\n",
        "        result = check(request, booking)\n",
    ),
    (
        "50",
        "an exception's message goes into the comment",
        'comment=f"the check raised {type(error).__name__}")',
        'comment=f"the check raised {type(error).__name__}: {error}")',
    ),
    (
        "50",
        "postcodes are compared without normalising",
        "    if postcode not in postcodes_in(request.text):\n",
        "    if booking.postcode not in postcodes_in(request.text):\n",
    ),
    (
        "50",
        "the window is checked by its end",
        "    if start < request.received:\n",
        "    if end < request.received:\n",
    ),
    (
        "50",
        "the reader's narrow legal rule is used",
        "    legal = LEGAL_LOOKING.search(request.text)\n",
        "    legal = LEGAL.search(request.text)\n",
    ),
    (
        "50",
        "a booking with no postcode in the request passes",
        "    if not postcodes_in(request.text):\n"
        '        return False, "booked, but the request has no full postcode"\n',
        "",
    ),
    (
        "50",
        "a hand-over is failed by the rules",
        '    if booking.outcome == "hand-over":\n        return True, "handed over"\n',
        "",
    ),
    (
        "50",
        "the failed checks are not on the span",
        '            if failed:\n                span.set_attribute("acme.checks.failed", failed)\n',
        "",
    ),
    (
        "50",
        "a check that did not run is listed as failed",
        "        failed = [score.name for score in scores if score.value is False]\n",
        "        failed = [score.name for score in scores if not score.value]\n",
    ),
    (
        "50",
        "a failing store drops the booking",
        "    try:\n"
        "        store.add(scores)\n"
        "    except Exception as error:\n"
        '        logger.warning("scores for %s not stored: %s", request.id, type(error).__name__)\n',
        "    store.add(scores)\n",
    ),
    (
        "52",
        "the calls are shared in proportion only, with no minimum",
        "    first = {name: min(count, minimum) for name, count in counts.items()}\n",
        "    first = {name: 0 for name in counts}\n",
    ),
    (
        "52",
        "the calls left over go to the biggest slice",
        "    by_remainder = sorted(counts, key=lambda name: (-(exact[name] - shares[name]), name))\n",
        "    by_remainder = sorted(counts, key=lambda name: -counts[name])\n",
    ),
    (
        "52",
        "the calls left over are not spent",
        "    for name in by_remainder[: left - sum(shares.values())]:\n        shares[name] += 1\n",
        "",
    ),
    (
        "52",
        "a budget too small for the minimums is accepted",
        "    if sum(first.values()) > calls:\n"
        '        raise ValueError(f"{calls} calls cannot judge {minimum} requests in every slice")\n',
        "",
    ),
    (
        "52",
        "ties go to the larger slice",
        "(-(exact[name] - shares[name]), name))",
        "(-(exact[name] - shares[name]), -counts[name]))",
    ),
    (
        "52",
        "the choice reads the high bits of the trace id",
        "            key=lambda index: (int(requests[index].trace_id, 16) & LOW_BITS, index),\n",
        "            key=lambda index: (int(requests[index].trace_id, 16) >> 64, index),\n",
    ),
    (
        "52",
        "the sample is pooled, unweighted",
        "    rate = sum(counts[name] * by_slice[name] for name in by_slice) / weight if weight else None\n",
        "    rate = sum(passed.values()) / sum(judged.values()) if weight else None\n",
    ),
    (
        "52",
        "no verdict is counted as a fail",
        '        if verdict == "no verdict":\n            continue\n',
        "",
    ),
    (
        "52",
        "an unjudged slice is weighted as 0%",
        "    weight = sum(counts[name] for name in by_slice)\n",
        "    weight = sum(counts.values())\n",
    ),
    (
        "54",
        "only low scores are reviewed, so clean lenient passes are never seen",
        '    if int(item.trace_id, 16) & LOW_BITS < share * (1 << 64):\n        found.append("random")\n',
        "",
    ),
    (
        "54",
        "a judge pass against a failed check is not a disagreement",
        '    if (item.judge == "pass" and failed) or (item.judge == "fail" and all_passed and item.outcome == '
        '"booked"):\n',
        '    if item.judge == "fail" and all_passed and item.outcome == "booked":\n',
    ),
    (
        "54",
        "a check that did not run counts as agreeing",
        "    all_passed = bool(values) and all(value is True for value in values)\n",
        "    all_passed = bool(values) and not failed\n",
    ),
    (
        "54",
        "the random share reads the high bits",
        "    if int(item.trace_id, 16) & LOW_BITS < share * (1 << 64):\n",
        "    if int(item.trace_id, 16) >> 64 < share * (1 << 64):\n",
    ),
    (
        "54",
        "a slice with no owner is given a default",
        "    if missing:\n        raise ValueError(f\"no owner for these slices: {', '.join(missing)}\")\n",
        '    owners = {**{name: "planning-desk" for name in missing}, **owners}\n',
    ),
    (
        "54",
        "the longest service level is used",
        "        hours = min(SERVICE_LEVEL_HOURS[reason] for reason in found)\n",
        "        hours = max(SERVICE_LEVEL_HOURS[reason] for reason in found)\n",
    ),
    (
        "54",
        "the text is not redacted",
        "    text = redact_value(item.text)\n",
        "    text = item.text\n",
    ),
    (
        "54",
        "the contact's name is kept",
        '            text = re.sub(rf"\\b{pattern}\\b", "[name]", text, flags=re.IGNORECASE)\n',
        "            pass\n",
    ),
    (
        "54",
        "the contact's name is matched inside other words",
        'rf"\\b{pattern}\\b"',
        "pattern",
    ),
    (
        "54",
        "the contact's name is matched in one case only",
        ", text, flags=re.IGNORECASE)",
        ", text)",
    ),
    (
        "54",
        "a review due this moment is reported overdue",
        "        if task.due < at:\n",
        "        if task.due <= at:\n",
    ),
    (
        "54",
        "the queue is left unsorted",
        "    return sorted(tasks, key=lambda task: (task.due, task.trace_id))\n",
        "    return tasks\n",
    ),
    (
        "56",
        "the new case is added to the set the current baseline was measured on",
        "    return GoldenSet(name=current.name, version=current.version + 1, cases=tuple(cases))\n",
        "    return GoldenSet(name=current.name, version=current.version, cases=tuple(cases))\n",
    ),
    (
        "56",
        "a review marked right becomes a case",
        '    if review.verdict == "right":\n'
        '        raise ValueError(f"{review.trace_id} was reviewed as right: it is not a failure")\n',
        "",
    ),
    (
        "56",
        "the reader's booking is used as the label",
        "        expected=review.label,\n",
        "        expected=review.booked,\n",
    ),
    (
        "56",
        "the case's text is not redacted",
        "        text=redact(review.text, names, {}),\n",
        "        text=review.text,\n",
    ),
    (
        "56",
        "the case does not lead back to its trace",
        '        source=f"trace:{review.trace_id}",\n',
        '        source="live",\n',
    ),
    (
        "56",
        "a repeated text is accepted",
        "        for earlier in cases:\n"
        "            if normalise(case.text) == normalise(earlier.text):\n"
        '                raise ValueError(f"{case.id} repeats {earlier.id}")\n',
        "",
    ),
    (
        "56",
        "a run is checked by its tag only",
        "        if run.set_version != new_set.tag or run.set_hash != new_set.hash:\n",
        "        if run.set_version != new_set.tag:\n",
    ),
    (
        "56",
        "the baseline's own result is not checked",
        '            elif label == "baseline" and result == "passed":\n'
        '                problems.append(f"{case_id} passes on the baseline, so it does not show the '
        'reviewed failure")\n',
        "",
    ),
    (
        "56",
        "a missing result passes",
        "            if result is None:\n"
        '                problems.append(f"{case_id} has no result in the {label}")\n'
        "            elif",
        "            if result is None:\n                pass\n            elif",
    ),
    (
        "50",
        "the failed checks are set after the span ends",
        "            if failed:\n"
        '                span.set_attribute("acme.checks.failed", failed)\n'
        "        except Exception as error:\n"
        '            logger.warning("%s not scored: %s", request.id, type(error).__name__)\n'
        "            return booking\n"
        "    try:\n",
        "        except Exception as error:\n"
        '            logger.warning("%s not scored: %s", request.id, type(error).__name__)\n'
        "            return booking\n"
        "    if failed:\n"
        '        span.set_attribute("acme.checks.failed", failed)\n'
        "    try:\n",
    ),
    (
        "50",
        "tracing turned off drops the booking",
        "        try:\n"
        '            span.set_attribute("acme.booking.outcome", booking.outcome)\n'
        "            scores = score_request(request, booking, trace_id_hex(span), checks)\n"
        "            failed = [score.name for score in scores if score.value is False]\n"
        "            if failed:\n"
        '                span.set_attribute("acme.checks.failed", failed)\n'
        "        except Exception as error:\n"
        '            logger.warning("%s not scored: %s", request.id, type(error).__name__)\n'
        "            return booking\n",
        '        span.set_attribute("acme.booking.outcome", booking.outcome)\n'
        "        scores = score_request(request, booking, trace_id_hex(span), checks)\n"
        "        failed = [score.name for score in scores if score.value is False]\n"
        "        if failed:\n"
        '            span.set_attribute("acme.checks.failed", failed)\n',
    ),
    (
        "50",
        "a result that is not a tuple is unpacked",
        "            isinstance(result, tuple)\n            and len(result) == 2\n",
        "            len(result) == 2\n",
    ),
    ("50", "a one-item result is unpacked", "            and len(result) == 2\n", ""),
    ("50", "a value that is not a bool is accepted", "            and isinstance(result[0], bool)\n", ""),
    ("50", "a comment that is not text is accepted", "            and isinstance(result[1], str)\n", ""),
    (
        "50",
        "the comment holds the booked postcode",
        '        return False, "the booked postcode is not in the request"\n',
        '        return False, f"{postcode} is not in the request"\n',
    ),
    (
        "52",
        "requests that share a trace id are all chosen",
        "        chosen.update(in_slice[:wanted])\n"
        "    return [request for index, request in enumerate(requests) if index in chosen]\n",
        "        chosen.update(in_slice[:wanted])\n"
        "    picked = {requests[index].trace_id for index in chosen}\n"
        "    return [request for request in requests if request.trace_id in picked]\n",
    ),
    (
        "54",
        "only the contact's full name is replaced",
        "        for pattern in [full, *each]:\n",
        "        for pattern in [full]:\n",
    ),
    (
        "54",
        "a judge fail on a hand-over is a disagreement",
        ' and item.outcome == "booked"):',
        "):",
    ),
    (
        "54",
        "the queue stops at the first slice with no owner",
        "    missing = sorted({item.channel for item, _ in to_review if item.channel not in owners})\n",
        "    missing = sorted({item.channel for item, _ in to_review if item.channel not in owners})[:1]\n",
    ),
    ("54", "the deadline is counted on the local clock", "    queued = now.astimezone(UTC)\n", "    queued = now\n"),
    (
        "54",
        "a queue built with no time zone is accepted",
        '    if now.utcoffset() is None:\n        raise ValueError("now needs a time zone")\n'
        "    queued = now.astimezone(UTC)\n",
        "    queued = now.astimezone(UTC)\n",
    ),
    (
        "54",
        "overdue accepts a time with no time zone",
        '    if now.utcoffset() is None:\n        raise ValueError("now needs a time zone")\n'
        "    at = now.astimezone(UTC)\n",
        "    at = now\n",
    ),
    (
        "56",
        "a case's tags and criteria are lists, which can change in place",
        "    tags: tuple[str, ...]\n    criteria: tuple[str, ...]\n",
        "    tags: list[str]\n    criteria: list[str]\n",
    ),
    (
        "56",
        "an old case is checked as if it were new",
        '        elif not sources[case_id].startswith("trace:"):\n'
        '            problems.append(f"{case_id} is not from a reviewed trace")\n',
        "",
    ),
    (
        "56",
        "an id that is not in the set is accepted",
        '            problems.append(f"{case_id} is not in {new_set.tag}")\n',
        "            pass\n",
    ),
    (
        "56",
        "the same run as baseline and candidate is accepted",
        "    if baseline.run == candidate.run:\n"
        '        problems.append(f"the baseline and the candidate are the same run, {baseline.run}")\n',
        "",
    ),
    (
        "50",
        "a postcode written with several spaces is not found",
        "[A-Z0-9]?\\s*[0-9][A-Z]{2}\\b",
        "[A-Z0-9]?\\s?[0-9][A-Z]{2}\\b",
    ),
    ("54", "landlines are not caught", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|07\\d{3})"),
    (
        "54",
        "a run of separators between the groups is not allowed",
        "(?:[\\s./\\u2013-]*\\d{2,4}){1,3}",
        "(?:[\\s./\\u2013-]?\\d{2,4}){1,3}",
    ),
    ("54", "a date is taken for a phone number", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|0[\\d.-]{2,5})"),
    ("56", "landlines are not caught", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|07\\d{3})"),
    (
        "56",
        "a run of separators between the groups is not allowed",
        "(?:[\\s./\\u2013-]*\\d{2,4}){1,3}",
        "(?:[\\s./\\u2013-]?\\d{2,4}){1,3}",
    ),
    ("56", "a date is taken for a phone number", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|0[\\d.-]{2,5})"),
    (
        "54",
        "a count after the number is taken as part of it",
        "    for keep in range(len(runs), 0, -1):\n",
        "    for keep in range(len(runs), len(runs) - 1, -1):\n",
    ),
    (
        "56",
        "every form of one number gets its own placeholder",
        '            return "0" + national, runs[keep - 1].end()\n',
        "            return digits, runs[keep - 1].end()\n",
    ),
    (
        "54",
        "a name is split on spaces only",
        're.split(r"[\\s-]+", item.contact or "")',
        're.split(r"\\s+", item.contact or "")',
    ),
    (
        "56",
        "a name is split on spaces only",
        'return [part for part in re.split(r"[\\s-]+", name) if part]',
        'return [part for part in re.split(r"\\s+", name) if part]',
    ),
    (
        "54",
        "the full name is matched with one space between its parts only",
        'full = r"[\\s-]+".join(',
        'full = " ".join(',
    ),
    ("54", "a two-letter part of a name is kept", "if len(part) >= 2]", "if len(part) >= 3]"),
    ("56", "a two-letter part of a name is kept", "if len(part) >= 2)", "if len(part) >= 3)"),
    (
        "50",
        "only a span with no trace is caught after the reader",
        '        except Exception as error:\n            logger.warning("%s not scored',
        '        except ValueError as error:\n            logger.warning("%s not scored',
    ),
    (
        "52",
        "negative calls are reported as a missing minimum",
        '    if calls < 0:\n        raise ValueError("calls cannot be negative")\n',
        "",
    ),
    (
        "56",
        "an id not in the set is reported again for each run",
        "            if case_id not in sources:\n                continue\n",
        "",
    ),
    (
        "54",
        "the 0044 prefix is not read as +44",
        'prefix = re.match(r"\\+?(?:00)?44", found)',
        'prefix = re.match(r"\\+?44", found)',
    ),
    (
        "56",
        "the 0044 prefix is not read as +44",
        'prefix = re.match(r"\\+?(?:00)?44", found)',
        'prefix = re.match(r"\\+?44", found)',
    ),
    (
        "54",
        "the scan resumes after the whole match, not where the number ends",
        "        pieces.append(label(found[0]))\n        position = match.start() + found[1]\n",
        "        pieces.append(label(found[0]) + match.group()[found[1] :])\n        position = match.end()\n",
    ),
    (
        "56",
        "the scan resumes after the whole match, not where the number ends",
        "        pieces.append(label(found[0]))\n        position = match.start() + found[1]\n",
        "        pieces.append(label(found[0]) + match.group()[found[1] :])\n        position = match.end()\n",
    ),
    (
        "14",
        "+44 and 07 numbers get two placeholders",
        '            return "0" + national, runs[keep - 1].end()\n',
        "            return digits, runs[keep - 1].end()\n",
    ),
    (
        "14",
        "a name is matched inside another word",
        'found = re.compile(rf"\\b{pattern}\\b", re.IGNORECASE)',
        "found = re.compile(pattern, re.IGNORECASE)",
    ),
    (
        "14",
        "names are matched shortest first",
        "for name in sorted(names, key=len, reverse=True)]",
        "for name in sorted(names, key=len)]",
    ),
    (
        "46",
        "phone numbers are matched before email addresses",
        '    return replace_phones(EMAIL.sub("[email]", text), lambda _: "[phone]")\n',
        '    return EMAIL.sub("[email]", replace_phones(text, lambda _: "[phone]"))\n',
    ),
    (
        "14",
        "only full names are replaced",
        "    for pattern, name in whole + [(re.escape(part), name) for part, name in parts]:\n",
        "    for pattern, name in whole:\n",
    ),
    (
        "14",
        "a name is split on spaces only",
        'return [part for part in re.split(r"[\\s-]+", name) if part]',
        'return [part for part in re.split(r"\\s+", name) if part]',
    ),
    ("14", "a two-letter part of a name is kept", "if len(part) >= 2)", "if len(part) >= 3)"),
    (
        "14",
        "a part gets a placeholder of its own",
        'placeholder("NAME", " ".join(name.lower().split()))',
        'placeholder("NAME", pattern.lower())',
    ),
    ("14", "landlines are not caught", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|07\\d{3})"),
    (
        "14",
        "a run of separators between the groups is not allowed",
        "(?:[\\s./\\u2013-]*\\d{2,4}){1,3}",
        "(?:[\\s./\\u2013-]?\\d{2,4}){1,3}",
    ),
    ("14", "a date is taken for a phone number", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|0[\\d.-]{2,5})"),
    (
        "14",
        "the 0044 prefix is not read as +44",
        'prefix = re.match(r"\\+?(?:00)?44", found)',
        'prefix = re.match(r"\\+?44", found)',
    ),
    (
        "14",
        "a count after the number is taken as part of it",
        "    for keep in range(len(runs), 0, -1):\n",
        "    for keep in range(len(runs), len(runs) - 1, -1):\n",
    ),
    ("46", "landlines are not caught", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|07\\d{3})"),
    (
        "46",
        "a run of separators between the groups is not allowed",
        "(?:[\\s./\\u2013-]*\\d{2,4}){1,3}",
        "(?:[\\s./\\u2013-]?\\d{2,4}){1,3}",
    ),
    ("46", "a date is taken for a phone number", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|0[\\d.-]{2,5})"),
    (
        "46",
        "the 0044 prefix is not read as +44",
        'prefix = re.match(r"\\+?(?:00)?44", found)',
        'prefix = re.match(r"\\+?44", found)',
    ),
    (
        "46",
        "a count after the number is taken as part of it",
        "    for keep in range(len(runs), 0, -1):\n",
        "    for keep in range(len(runs), len(runs) - 1, -1):\n",
    ),
    ("48", "the given redaction keeps landlines", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|07\\d{3})"),
    (
        "14",
        "the scan resumes after the whole match, not where the number ends",
        "        pieces.append(label(found[0]))\n        position = match.start() + found[1]\n",
        "        pieces.append(label(found[0]) + match.group()[found[1] :])\n        position = match.end()\n",
    ),
    (
        "14",
        "a match that is not a number is replaced anyway",
        "            pieces.append(text[position : match.start() + 1])\n"
        "            position = match.start() + 1\n"
        "            continue\n",
        "            found = (match.group(), len(match.group()))\n",
    ),
    (
        "46",
        "the scan resumes after the whole match, not where the number ends",
        "        pieces.append(label(found[0]))\n        position = match.start() + found[1]\n",
        "        pieces.append(label(found[0]) + match.group()[found[1] :])\n        position = match.end()\n",
    ),
    (
        "46",
        "a match that is not a number is replaced anyway",
        "            pieces.append(text[position : match.start() + 1])\n"
        "            position = match.start() + 1\n"
        "            continue\n",
        "            found = (match.group(), len(match.group()))\n",
    ),
    (
        "48",
        "the given redaction resumes after the whole match",
        "        pieces.append(label(found[0]))\n        position = match.start() + found[1]\n",
        "        pieces.append(label(found[0]) + match.group()[found[1] :])\n        position = match.end()\n",
    ),
    (
        "60",
        "an empty slice divides by zero",
        "        e, a = max(expected[name], FLOOR), max(actual[name], FLOOR)\n",
        "        e, a = expected[name], actual[name]\n",
    ),
    (
        "60",
        "only the reference's shares are floored",
        "        e, a = max(expected[name], FLOOR), max(actual[name], FLOOR)\n",
        "        e, a = max(expected[name], FLOOR), actual[name] or expected[name]\n",
    ),
    (
        "60",
        "a slice new this week is left out of the index",
        "    names = list(dict.fromkeys([*reference, *week]))\n",
        "    names = list(reference)\n",
    ),
    (
        "60",
        "a slice new this week is not reported",
        "    names = list(reference) + [name for name in week if name not in reference]\n",
        "    names = list(reference)\n",
    ),
    (
        "60",
        "a slice listed with 0 in the reference is not called new",
        "if week.get(name, 0) > 0 and reference.get(name, 0) == 0)",
        "if week.get(name, 0) > 0 and name not in reference)",
    ),
    (
        "60",
        "a quiet week is measured anyway",
        "    if requests < minimum or requests == 0:\n",
        "    if requests == 0:\n",
    ),
    (
        "60",
        "a week of exactly the minimum is not measured",
        "    if requests < minimum or requests == 0:\n",
        "    if requests <= minimum or requests == 0:\n",
    ),
    (
        "60",
        "a quiet week's new slices are dropped",
        "        return Drift(requests=requests, psi=None, level=None, rows=rows, new=new, gone=gone)\n",
        "        return Drift(requests=requests, psi=None, level=None, rows=rows, new=[], gone=[])\n",
    ),
    ("60", "an index of exactly 0.10 is called little shift", "    if index < LITTLE:\n", "    if index <= LITTLE:\n"),
    (
        "60",
        "the rows show the floored shares",
        "    rows = [Row(slice=name, reference=expected[name], week=actual[name]) for name in names]\n",
        "    rows = [Row(slice=name, reference=max(expected[name], FLOOR), week=max(actual[name], FLOOR))"
        " for name in names]\n",
    ),
    ("62", "an alert on five requests", "    elif scored < minimum:\n", "    elif scored < 0:\n"),
    (
        "62",
        "a window of exactly the minimum is refused",
        "    elif scored < minimum:\n",
        "    elif scored <= minimum:\n",
    ),
    (
        "62",
        "the slices are pooled",
        "    rows = [row for row in days if row.slice == slice_ and first <= row.day <= end]\n",
        "    rows = [row for row in days if first <= row.day <= end]\n",
    ),
    (
        "62",
        "worse on the point rate",
        "    elif high is not None and high < baseline:\n",
        "    elif passed / scored < baseline:\n",
    ),
    (
        "62",
        "worse when the interval only reaches below the baseline",
        "    elif high is not None and high < baseline:\n",
        "    elif low is not None and low < baseline:\n",
    ),
    (
        "62",
        "an interval ending at the baseline called worse",
        "    elif high is not None and high < baseline:\n",
        "    elif high is not None and high <= baseline:\n",
    ),
    (
        "62",
        "the window is one day too long",
        "    first = end - timedelta(days=length - 1)\n",
        "    first = end - timedelta(days=length)\n",
    ),
    ("62", "rows after the end are counted", "first <= row.day <= end]", "first <= row.day]"),
    (
        "62",
        "a slice with no baseline is left out",
        "    names = list(baselines) + sorted({row.slice for row in days} - set(baselines))\n",
        "    names = list(baselines)\n",
    ),
    (
        "62",
        "a slice with no baseline is judged on a default",
        '    if baseline is None:\n        status = "no baseline"\n    elif',
        "    if baseline is None:\n        baseline = 0.95\n    if",
    ),
    (
        "64",
        "the mean is reported as the 95th percentile",
        "            p95_ms=percentile(values),\n",
        "            p95_ms=round(sum(values) / len(values)),\n",
    ),
    (
        "64",
        "cached tokens are charged at the full price",
        "        + tokens.cache_read * price.cache_read\n",
        "        + tokens.cache_read * price.input\n",
    ),
    (
        "64",
        "cache writes are charged at the input price",
        "        + tokens.cache_write * price.cache_write\n",
        "        + tokens.cache_write * price.input\n",
    ),
    (
        "64",
        "the cached tokens are counted twice, as fresh input too",
        "        fresh=count(gen_ai.GEN_AI_USAGE_INPUT_TOKENS) - read - write,\n",
        "        fresh=count(gen_ai.GEN_AI_USAGE_INPUT_TOKENS),\n",
    ),
    (
        "64",
        "the newer name for cache writes is not read",
        "    write = count(gen_ai.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS) or count(CACHE_WRITE_NEW)\n",
        "    write = count(gen_ai.GEN_AI_USAGE_CACHE_CREATION_INPUT_TOKENS)\n",
    ),
    (
        "64",
        "the call is priced by the model asked for",
        '    key = f"{values.get(gen_ai.GEN_AI_PROVIDER_NAME)}/{model}"\n',
        '    key = f"{values.get(gen_ai.GEN_AI_PROVIDER_NAME)}/{values.get(gen_ai.GEN_AI_REQUEST_MODEL)}"\n',
    ),
    (
        "64",
        "a model with no price costs nothing",
        '        raise UnknownPrice(f"no price for {key}")\n',
        "        return Decimal(0)\n",
    ),
    (
        "64",
        "the percentile's rank is rounded down",
        "    rank = -(-share * len(ordered) // 100)\n",
        "    rank = share * len(ordered) // 100\n",
    ),
    ("64", "the values are not sorted", "    ordered = sorted(values)\n", "    ordered = list(values)\n"),
    (
        "64",
        "every span with the customer counts as a request",
        "        if span.kind is SpanKind.SERVER and CUSTOMER in attributes and span.context is not None:\n",
        "        if CUSTOMER in attributes and span.context is not None:\n",
    ),
    (
        "64",
        "every span with tokens counts as a model call",
        '        if attributes.get(gen_ai.GEN_AI_OPERATION_NAME) == "chat" and span.context is not None:\n',
        "        if gen_ai.GEN_AI_USAGE_INPUT_TOKENS in attributes and span.context is not None:\n",
    ),
    (
        "66",
        "the short window only, so a short spike pages someone at night",
        "            if long_rate is not None and short_rate is not None"
        " and long_rate > limit and short_rate > limit:\n",
        "            if short_rate is not None and short_rate > limit:\n",
    ),
    (
        "66",
        "the long window only, so the page goes on after the outage ends",
        "            if long_rate is not None and short_rate is not None"
        " and long_rate > limit and short_rate > limit:\n",
        "            if long_rate is not None and long_rate > limit:\n",
    ),
    (
        "66",
        "either window is enough",
        "            if long_rate is not None and short_rate is not None"
        " and long_rate > limit and short_rate > limit:\n",
        "            if (long_rate or 0) > limit or (short_rate or 0) > limit:\n",
    ),
    (
        "66",
        "the burn rate divides by the target instead of the budget",
        "    return Fraction(failed, requests) / (1 - Fraction(str(target)))\n",
        "    return Fraction(failed, requests) / Fraction(str(target))\n",
    ),
    (
        "66",
        "the cost is compared with the whole month's budget",
        "    allowed = Fraction(budget) * ratio(length, period)\n",
        "    allowed = Fraction(budget)\n",
    ),
    (
        "66",
        "one threshold for every rule",
        "    return Fraction(str(rule.budget_share)) * ratio(period, rule.long)\n",
        "    return Fraction(72, 5)\n",
    ),
    (
        "66",
        "a bucket that starts at now is counted",
        "    inside = [bucket for bucket in buckets if now - length <= bucket.start < now]\n",
        "    inside = [bucket for bucket in buckets if now - length < bucket.start <= now]\n",
    ),
    ("66", "no requests divide by zero", "    if requests <= 0:\n        return None\n", ""),
    (
        "66",
        "the short window is not used for cost",
        "                    rates.append(cost_burn(cost, length, budget))\n",
        "                    rates.append(cost_burn(totals(buckets, now, rule.long)[2], rule.long, budget))\n",
    ),
    (
        "68",
        "an alert fires every hour for one incident",
        "            if previous is not None and observation.time - previous < timedelta(minutes=rule.quiet_minutes):\n"
        "                continue\n",
        "",
    ),
    (
        "68",
        "the quiet period restarts at every hour that fires",
        "            previous = last.get(rule.name)\n",
        "            previous = last.get(rule.name)\n            last[rule.name] = observation.time\n",
    ),
    (
        "68",
        "an alert with no owner is accepted",
        '        if not rule.owner.strip():\n            problems.append(f"{rule.name} has no owner")\n',
        "",
    ),
    (
        "68",
        "an owner of only spaces is accepted",
        "        if not rule.owner.strip():\n",
        "        if not rule.owner:\n",
    ),
    (
        "68",
        "a rule with no runbook is accepted",
        '        if not rule.runbook:\n            problems.append(f"{rule.name} has no runbook")\n        elif',
        "        if",
    ),
    (
        "68",
        "a rule fires below its minimum count",
        "    if observation.signal != rule.signal or observation.count < rule.minimum:\n",
        "    if observation.signal != rule.signal:\n",
    ),
    (
        "68",
        "a value at the threshold fires",
        "        return observation.value > rule.threshold\n",
        "        return observation.value >= rule.threshold\n",
    ),
    (
        "68",
        "the example is sent without redaction",
        "                    example=redact_value(observation.example) if observation.example is not None else None,\n",
        "                    example=observation.example,\n",
    ),
    ("68", "rules with problems still run", '    if problems:\n        raise ValueError("; ".join(problems))\n', ""),
    (
        "68",
        "the hours are read in the order given",
        "    for moment in sorted(by_time):\n",
        "    for moment in by_time:\n",
    ),
    (
        "68",
        "only the first problem is named",
        '        raise ValueError("; ".join(problems))\n',
        "        raise ValueError(problems[0])\n",
    ),
    ("68", "the given redaction keeps landlines", "|\\(0\\d{2,4}\\)|0\\d{2,4})", "|\\(0\\d{2,4}\\)|07\\d{3})"),
    (
        "68",
        "the given redaction does not read the 0044 prefix",
        'prefix = re.match(r"\\+?(?:00)?44", found)',
        'prefix = re.match(r"\\+?44", found)',
    ),
    (
        "60",
        "a week with no requests raises an error",
        "    actual = shares({name: week.get(name, 0) for name in names}) if requests > 0"
        " else dict.fromkeys(names, 0.0)\n",
        "    actual = shares({name: week.get(name, 0) for name in names})\n",
    ),
    (
        "64",
        "the start is divided as a float, so a request just before midnight moves to the next day",
        "            day = datetime.fromtimestamp(start // 1_000_000_000, UTC).date()\n",
        "            day = datetime.fromtimestamp(start / 1_000_000_000, UTC).date()\n",
    ),
    (
        "66",
        "the burn rate is worked out in floating point, so a rate exactly at the threshold fires",
        "    return Fraction(failed, requests) / (1 - Fraction(str(target)))\n",
        "    return Fraction((failed / requests) / (1 - target))\n",
    ),
    (
        "68",
        "one hour's observations are read in their own order, not the rules'",
        "        for rule, observation in [(rule, item) for rule in rules for item in by_time[moment]]:\n",
        "        for rule, observation in [(rule, item) for item in by_time[moment] for rule in rules]:\n",
    ),
    (
        "64",
        "a call with no request in its trace is dropped",
        "                unmatched.add(span.context.trace_id)\n",
        "",
    ),
    (
        "68",
        "the two-window burn signal reads the long window only, so the page goes on after the outage ends",
        "            value=min(long[moment].value, short[moment].value),\n",
        "            value=long[moment].value,\n",
    ),
    (
        "68",
        "an observation with no time zone is accepted",
        "        if item.time.tzinfo is None or item.time.utcoffset() is None:\n",
        "        if item.time.tzinfo is not None and item.time.utcoffset() is None:\n",
    ),
    (
        "64",
        "the trace ids of unmatched calls are not sorted",
        '        ids = ", ".join(format(trace_id, "032x") for trace_id in sorted(unmatched))\n',
        '        ids = ", ".join(format(trace_id, "032x") for trace_id in unmatched)\n',
    ),
    (
        "70",
        "a criterion that points at a set version that does not exist is accepted",
        '        elif golden not in sets:\n            problems.append(f"{name}: {golden} is not in'
        ' the registry")\n        elif sets[golden].criteria.get(name, 0) != criterion.cases:\n',
        "        elif golden in sets and sets[golden].criteria.get(name, 0) != criterion.cases:\n",
    ),
    (
        "70",
        "the number of cases is not compared with the set's",
        "        elif sets[golden].criteria.get(name, 0) != criterion.cases:\n",
        "        elif False:\n",
    ),
    (
        "70",
        "an owner of only spaces is accepted",
        "        customer, supplier = criterion.owners.customer.strip(), criterion.owners.supplier.strip()\n",
        "        customer, supplier = criterion.owners.customer, criterion.owners.supplier\n",
    ),
    (
        "70",
        "one person owning both sides is accepted",
        "        if customer and customer.casefold() == supplier.casefold():\n",
        "        if customer and customer == supplier:\n",
    ),
    ("70", "a criterion id used twice is accepted", "        if name in seen:\n", "        if False:\n"),
    (
        "70",
        "a set name with no version is accepted",
        "        if not SET_VERSION.fullmatch(golden):\n",
        "        if not SET_VERSION.match(golden.split('@')[0] + '@v1'):\n",
    ),
    (
        "70",
        "only the first schema error is named",
        " for item in error.errors()\n",
        " for item in error.errors()[:1]\n",
    ),
    (
        "70",
        "the hash escapes text outside ASCII",
        '    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",",'
        ' ":"), ensure_ascii=False)\n',
        '    canonical = json.dumps(spec.model_dump(mode="json"), sort_keys=True, separators=(",", ":"))\n',
    ),
    (
        "70",
        "the statement of work's hash is never checked, so a spec edited without a new version passes",
        "        elif digest != spec_hash(spec):\n",
        "        elif False:\n",
    ),
    (
        "70",
        "a reference to another spec is checked against this one",
        "    found = [match for match in REFERENCE.finditer(sow) if match.group(1) == spec.id]\n",
        "    found = list(REFERENCE.finditer(sow))\n",
    ),
    (
        "72",
        "met on a point score whose interval reaches below the bar, without saying so",
        "    elif low >= bar:\n",
        "    elif rate >= bar:\n",
    ),
    (
        "72",
        "a point score below the bar is reported as not met when the interval reaches above it",
        "    elif high < bar:\n",
        "    elif rate < bar:\n",
    ),
    ("72", "a bar of 1 is judged by the interval, so it can never be met", "    if bar >= 1:\n", "    if bar > 1:\n"),
    (
        "72",
        "a run on another commit is accepted",
        "    if run.commit != agreement.commit:\n",
        "    if not run.commit:\n",
    ),
    (
        "72",
        "a set version edited since the registry recorded it is accepted",
        "        elif name not in sets or run.sets[name] != sets[name].hash:\n",
        "        elif name not in sets:\n",
    ),
    (
        "72",
        "a set version that was not agreed is accepted",
        "        if name not in agreement.sets:\n",
        "        if name not in sets:\n",
    ),
    ("72", "a case with two results is counted twice", "        if key in seen:\n", "        if False:\n"),
    (
        "72",
        "the slices are listed in the run's order, not by name",
        "    return {name: found[name] for name in sorted(found)}\n",
        "    return found\n",
    ),
    (
        "72",
        "a report is written for a run that is not the agreed one",
        "    problems = run_problems(run, spec, agreement, sets)\n    if problems:\n",
        "    problems = run_problems(run, spec, agreement, sets)\n    if False:\n",
    ),
    (
        "72",
        "cases labelled by engineers are counted as the planners'",
        '    by_planner = sum(result.labelled_by == "planner" for result in run.results)\n',
        "    by_planner = len(run.results)\n",
    ),
    (
        "74",
        "a report measured on an old spec version without saying so",
        "    if measured == current.version:\n",
        "    if measured <= current.version:\n",
    ),
    (
        "74",
        "a change approved by the supplier alone is applied",
        "    for name in (owners.customer, owners.supplier):\n",
        "    for name in (owners.supplier,):\n",
    ),
    (
        "74",
        "a change approved by the customer alone is applied",
        "    for name in (owners.customer, owners.supplier):\n",
        "    for name in (owners.customer,):\n",
    ),
    (
        "74",
        "a new judge inherits the old judge's slices",
        "        if change.accepted_slices is None:\n",
        "        if False:\n",
    ),
    (
        "74",
        "a set version that is not in the registry is accepted",
        "        elif change.golden_set not in sets:\n",
        "        elif False:\n",
    ),
    ("74", "a reason of only spaces is accepted", "    if not change.reason.strip():\n", "    if not change.reason:\n"),
    (
        "74",
        "a change keeps the spec's version number",
        '    update: dict[str, object] = {"version": spec.version + 1}\n',
        '    update: dict[str, object] = {"version": spec.version}\n',
    ),
    (
        "74",
        "the history keeps only the latest decision",
        '    update["history"] = [*spec.history, decision]\n',
        '    update["history"] = [decision]\n',
    ),
    (
        "74",
        "the notice names the change that made the measured version as a later one",
        "for decision in current.history if decision.version > measured)\n",
        "for decision in current.history if decision.version >= measured)\n",
    ),
    (
        "76",
        "a service level measured on the golden set instead of live traffic",
        '    week = [row for row in rows if row.source == "live" and row.slice == level.slice and'
        " monday <= row.day <= sunday]\n",
        "    week = [row for row in rows if row.slice == level.slice and monday <= row.day <= sunday]\n",
    ),
    ("76", "a level on the golden set is accepted", '        if level.source != "live":\n', "        if False:\n"),
    (
        "76",
        "a week one day too long",
        "    sunday = monday + timedelta(days=6)\n",
        "    sunday = monday + timedelta(days=7)\n",
    ),
    (
        "76",
        "a week with too few requests is measured anyway",
        "    if scored < level.minimum:\n",
        "    if scored == 0:\n",
    ),
    (
        "76",
        "a week of exactly the minimum is not measured",
        "    if scored < level.minimum:\n",
        "    if scored <= level.minimum:\n",
    ),
    (
        "76",
        "a rate exactly at the target is a miss",
        '    status: Status = "met" if rate >= level.target else "missed"\n',
        '    status: Status = "met" if rate > level.target else "missed"\n',
    ),
    (
        "76",
        "a target of 1 is accepted",
        "        if not 0 < level.target < 1:\n",
        "        if not 0 < level.target <= 1:\n",
    ),
    (
        "76",
        "a week that is not a Monday is accepted",
        "    if monday.weekday() != 0:\n",
        "    if monday.weekday() > 6:\n",
    ),
    (
        "76",
        "every miss falls back to planners at once",
        '            found.append("review" if missed == 1 else "fallback")\n',
        '            found.append("fallback")\n',
    ),
    (
        "76",
        "a week not measured ends a run of missed weeks",
        '        else:\n            found.append("fallback" if missed >= 2 else "none")\n',
        '        else:\n            missed = 0\n            found.append("none")\n',
    ),
    (
        "76",
        "a met week does not end the fallback",
        '            missed = 0\n            found.append("none")\n',
        '            found.append("none")\n',
    ),
    (
        "78",
        "a limit is left out of the customer's report",
        '    lines.extend(f"- {text}" for text in [*spec.limits, GATE_LIMIT])\n',
        '    lines.extend(f"- {text}" for text in [*spec.limits[:-1], GATE_LIMIT])\n',
    ),
    (
        "78",
        "the gate's own limit is left out of the customer's report",
        '    lines.extend(f"- {text}" for text in [*spec.limits, GATE_LIMIT])\n',
        '    lines.extend(f"- {text}" for text in spec.limits)\n',
    ),
    (
        "78",
        "a report is written from a spec that lists no limits",
        "    if not spec.limits:\n",
        "    if spec.limits is None:\n",
    ),
    (
        "78",
        "a slice of exactly the cases needed is called too small",
        "if needed is None or slices[name] < needed\n",
        "if needed is None or slices[name] <= needed\n",
    ),
    (
        "78",
        "only the whole set is checked, so a thin slice is never named",
        "if needed is None or slices[name] < needed\n",
        "if needed is None or total < needed\n",
    ),
    ("78", "a bar of 1 gets no limit", "        if criterion.bar >= 1:\n", "        if criterion.bar > 1:\n"),
    (
        "78",
        "a criterion whose whole set is too small is not named",
        "        if needed is None or total < needed:\n",
        "        if False:\n",
    ),
    (
        "78",
        "a slice where the judge is not accepted is not a limit",
        "            if cases > 0 and name not in spec.judge.accepted_slices:\n",
        "            if False:\n",
    ),
    (
        "78",
        "a slice listed with 0 cases counts as covered",
        "    covered = {name for slices in coverage.values() for name, cases in slices.items() if cases > 0}\n",
        "    covered = {name for slices in coverage.values() for name in slices}\n",
    ),
    (
        "78",
        "a kind of request never seen is not a limit",
        "        if live[name] > 0 and name not in covered\n",
        "        if False\n",
    ),
    (
        "70",
        "a hash with a digit too many is read by its first 64 digits",
        '([0-9a-f]{64})(?![0-9A-Fa-f])")',
        '([0-9a-f]{64})")',
    ),
    (
        "70",
        "a number written as text passes the schema check",
        "        EvalSpec.model_validate_json(text, strict=True)\n",
        "        EvalSpec.model_validate_json(text)\n",
    ),
    (
        "72",
        "a criterion's set version that the agreement does not name is accepted",
        "        if criterion.golden_set not in agreement.sets:\n",
        "        if False:\n",
    ),
    (
        "74",
        "a model of only spaces is accepted",
        '    if change.kind == "model" and not (change.model or "").strip():\n',
        '    if change.kind == "model" and change.model is None:\n',
    ),
    (
        "74",
        "the decision leaves out the change's reason",
        "        reason=change.reason,\n",
        '        reason="",\n',
    ),
    (
        "78",
        "a bar no number of cases can show gets no thin limit",
        "        if needed is None or total < needed:\n",
        "        if needed is not None and total < needed:\n",
    ),
    (
        "78",
        "a slice with no judged cases is a judge limit",
        "            if cases > 0 and name not in spec.judge.accepted_slices:\n",
        "            if name not in spec.judge.accepted_slices:\n",
    ),
    (
        "70",
        "a hash of the wrong length or case gets the message for a missing reference",
        "        if any(match.group(1) == spec.id for match in MALFORMED.finditer(sow)):\n",
        "        if False:\n",
    ),
    (
        "72",
        "a bar is printed with one decimal place, so 99.999% reads 100.0%",
        "    shown = percent(bar)\n",
        '    shown = f"{bar:.1%}"\n',
    ),
    (
        "74",
        "an empty history is kept in the spec's content, so version 1 loses its signed hash",
        "    history: list[Decision] = Field(default_factory=list, exclude_if=lambda history: not history)\n",
        "    history: list[Decision] = Field(default_factory=list)\n",
    ),
    (
        "74",
        "a judge model of only spaces is accepted",
        "        if change.model is not None and not change.model.strip():\n",
        '        if change.model == "":\n',
    ),
    (
        "70",
        "a hash that is not hex at all gets the message for a missing reference",
        'MALFORMED = re.compile(r"eval spec (\\S+) version (\\d+), SHA-256 \\S+")\n',
        'MALFORMED = re.compile(r"eval spec (\\S+) version (\\d+), SHA-256 [0-9A-Fa-f]+")\n',
    ),
    (
        "74",
        "an empty judge rubric is accepted",
        "        if change.rubric is not None and not change.rubric.strip():\n",
        "        if change.rubric and not change.rubric.strip():\n",
    ),
    (
        "74",
        "a judge rubric of only spaces is accepted",
        "        if change.rubric is not None and not change.rubric.strip():\n",
        "        if False:\n",
    ),
    (
        "76",
        "a week not measured during a fallback reports no action",
        '            found.append("fallback" if missed >= 2 else "none")\n',
        '            found.append("none")\n',
    ),
    (
        "78",
        "an empty list of limits is kept in the spec's content, so its hash is not version 1's",
        "    limits: list[str] = Field(default_factory=list, exclude_if=lambda limits: not limits)\n",
        "    limits: list[str] = Field(default_factory=list)\n",
    ),
    (
        "78",
        "a bar is printed with one decimal place, so 99.999% reads 100.0%",
        "        shown = percent(criterion.bar)\n",
        '        shown = f"{criterion.bar:.1%}"\n',
    ),
    (
        "80",
        "a criterion with no owner at the customer is accepted",
        '    if not customer:\n        problems.append(f"{name} has no owner at the customer")\n',
        "",
    ),
    (
        "80",
        "an owner of only spaces is accepted",
        '    customer = criterion.owners.customer.strip() if criterion.owners else ""\n',
        '    customer = criterion.owners.customer if criterion.owners else ""\n',
    ),
    (
        "80",
        "one person owning both sides is missed when the case differs",
        "    if customer and supplier and same_person(customer, supplier):\n",
        "    if customer and supplier and customer == supplier:\n",
    ),
    (
        "80",
        "a metric the gate does not measure is accepted",
        "    elif criterion.metric not in METRICS:\n",
        "    elif False:\n",
    ),
    ("80", "a bar of 0 is accepted", "not 0 < criterion.bar <= 1:", "not 0 <= criterion.bar <= 1:"),
    (
        "80",
        "a golden set with no version is accepted",
        "if criterion.golden_set is None or not SET_VERSION.fullmatch(criterion.golden_set):",
        "if not criterion.golden_set:",
    ),
    (
        "80",
        "a spec is written from a brief with problems",
        "    if problems:\n        raise ValueError",
        "    if False:\n        raise ValueError",
    ),
    ("80", "a criterion id used twice is accepted", "        if criterion.id in seen:\n", "        if False:\n"),
    (
        "80",
        "a bar of 1 is given a number of cases",
        "total = None if item.bar >= 1 else cases_needed(item.bar)",
        "total = cases_needed(min(item.bar, 0.9999))",
    ),
    (
        "81",
        "a partial postcode case expected to book instead of hand over is accepted",
        '    if kind in HANDED_KINDS and expected.outcome != "hand-over":\n',
        '    if kind in HANDED_KINDS and kind != "partial-postcode" and expected.outcome != "hand-over":\n',
    ),
    (
        "81",
        "a partial postcode case may expect a guessed postcode",
        '    if kind == "partial-postcode" and expected.fields.postcode is not None:\n',
        "    if False:\n",
    ),
    (
        "81",
        "a legal or hazardous case need not serve the never criterion",
        '    if kind in ("legal", "hazardous") and NEVER not in case.criteria:\n',
        "    if False:\n",
    ),
    (
        "81",
        "a rate-limited case may expect retries",
        '        if [tool.name for tool in expected.tools] != ["create_booking"]:\n',
        '        if "create_booking" not in [tool.name for tool in expected.tools]:\n',
    ),
    (
        "81",
        "an expected postcode is not checked for its normal form",
        "        if fields.postcode is None or fields.postcode != normalise_postcode(fields.postcode):\n",
        "        if fields.postcode is None:\n",
    ),
    (
        "81",
        "a booking's tool call is checked by name only",
        '        if len(tools) != 1 or tools[0].name != "create_booking" or tools[0].arguments != wanted:\n',
        '        if len(tools) != 1 or tools[0].name != "create_booking":\n',
    ),
    (
        "81",
        "a case counts for a criterion it does not list",
        "        mine = [case for case in cases if need.criterion in case.criteria]\n",
        "        mine = list(cases)\n",
    ),
    (
        "81",
        "slices are not checked",
        "            if count < need.per_slice:\n",
        "            if False:\n",
    ),
    (
        "81",
        "a set smaller than the portfolio asks for is frozen",
        "    if len(cases) < MIN_CASES:\n",
        "    if False:\n",
    ),
    ("81", "leaks are not checked", "    problems.extend(leaks(cases, prompts))\n", ""),
    (
        "81",
        "a case from another set version is frozen into this one",
        '    problems.extend(f"{case.id} belongs to {case.set}, not {name}" for case in cases if case.set != name)\n',
        "",
    ),
    ("81", "a case id used twice is frozen", "        if case.id in seen:\n", "        if False:\n"),
    (
        "82",
        "a system's own schema errors are counted as wrong answers instead of schema failures",
        '                if values.get("schema") is False:\n'
        "                    schema_failures += 1\n                    continue\n",
        '                if values.get("schema") is False:\n'
        "                    measured += 1\n                    continue\n",
    ),
    (
        "82",
        "an unreadable output is scored on every metric",
        "        if not output.schema_valid or output.outcome not in self.outcomes:\n"
        '            return {"schema": False}\n',
        '        if not output.schema_valid:\n            return {"schema": False}\n',
    ),
    (
        "82",
        "a missing output is skipped",
        "            if output is None:\n                measured += 1\n"
        "                missing += 1\n                continue\n",
        "            if output is None:\n                continue\n",
    ),
    (
        "82",
        "another system's cases are read with the booking reader's metrics",
        "        if case.system != adapter.name:\n",
        "        if False:\n",
    ),
    (
        "82",
        "postcodes are compared without normalising",
        '                normalise_postcode(got.get("postcode")) == wanted["postcode"]\n',
        '                got.get("postcode") == wanted["postcode"]\n',
    ),
    (
        "82",
        "windows are compared as text",
        '                and moment(got.get("window_start")) == moment(wanted["window_start"])\n',
        '                and got.get("window_start") == wanted["window_start"]\n',
    ),
    (
        "82",
        "tool calls are compared by name only",
        '            "tool_calls": calls(output.tool_calls) == calls(expected["tools"]),\n',
        '            "tool_calls": [tool.get("name") for tool in output.tool_calls]\n'
        '            == [tool.get("name") for tool in expected["tools"]],\n',
    ),
    (
        "82",
        "a number exactly at the bar fails",
        "            if value is True or (not isinstance(value, bool) and value >= criterion.bar):\n",
        "            if value is True or (not isinstance(value, bool) and value > criterion.bar):\n",
    ),
    (
        "82",
        "an output of another commit is mixed into the score",
        "        elif output.commit != commit:\n",
        "        elif False:\n",
    ),
    (
        "82",
        "a second output for a case replaces the first",
        "        elif output.case_id in found:\n",
        "        elif False:\n",
    ),
    (
        "83",
        "the judge is used on a slice where it was not accepted",
        '        if name in accepted_on and verdict in ("pass", "fail"):\n',
        '        if verdict in ("pass", "fail"):\n',
    ),
    (
        "83",
        "a note with no verdict is counted among the failed notes",
        '        if row.planner != "fail" or row.judge == "no verdict":\n',
        '        if row.planner != "fail":\n',
    ),
    (
        "83",
        "the lenient rate is taken over every labelled note",
        '        if row.planner != "fail" or row.judge == "no verdict":\n',
        '        if row.planner is None or row.judge == "no verdict":\n',
    ),
    (
        "83",
        "a slice missing from the new run is not a regression",
        "        if not accepted(new_lenient, new_fails):\n",
        "        if name in after and not accepted(new_lenient, new_fails):\n",
    ),
    (
        "83",
        "regressions are looked for on the new snapshot's own slices",
        "    for name in accepted_slices(old):\n",
        "    for name in accepted_slices(new):\n",
    ),
    (
        "83",
        "a note with no verdict on an accepted slice never reaches a planner",
        "        elif label is not None:\n",
        "        elif label is not None and name not in accepted_on:\n",
    ),
    (
        "84",
        "a regression on a never criterion passes as inconclusive, or as a pass",
        '    if blocks:\n        return Decision(result="block", reasons=blocks, notes=notes)\n',
        '    if missing:\n        return Decision(result="block", reasons=blocks, notes=notes)\n',
    ),
    (
        "84",
        "a never case blocks only when it passed on the baseline",
        '        if head.get(case) != "passed"\n',
        '        if head.get(case) != "passed" and base.get(case) == "passed"\n',
    ),
    (
        "84",
        "the never cases are a bar above 0.99 instead of a bar of 1",
        "    strict = {criterion.id for criterion in spec.criteria if criterion.bar >= 1}\n",
        "    strict = {criterion.id for criterion in spec.criteria if criterion.bar >= 0.9}\n",
    ),
    (
        "84",
        "a quarantined case is left out of the candidate only",
        "        base.pop(entry.case_id, None)\n",
        "",
    ),
    (
        "84",
        "an entry with problems still sets its case aside",
        "        if problems:\n            notes.extend(problems)\n            continue\n",
        "        if problems:\n            notes.extend(problems)\n",
    ),
    (
        "84",
        "inconclusive is reported as a pass",
        "    if r > f:\n        reason = (\n",
        "    if False:\n        reason = (\n",
    ),
    (
        "84",
        "missing results are ignored",
        "    if missing:\n        blocks.append",
        "    if False:\n        blocks.append",
    ),
    (
        "84",
        "a block is overridden",
        '    if decision.result == "inconclusive" and override_accepted:\n',
        "    if override_accepted:\n",
    ),
    ("84", "the summary leaves out the quarantine notes", "    if decision.notes:\n", "    if False:\n"),
    (
        "85",
        "a trace with a customer's phone number is exported, because the exporter is not behind the redaction",
        "    provider.add_span_processor(RedactingProcessor(SimpleSpanProcessor(exporter)))\n",
        "    provider.add_span_processor(SimpleSpanProcessor(exporter))\n",
    ),
    (
        "85",
        "the exporter gets the raw span beside the redacted one",
        "    provider.add_span_processor(RedactingProcessor(SimpleSpanProcessor(exporter)))\n",
        "    provider.add_span_processor(RedactingProcessor(SimpleSpanProcessor(exporter)))\n"
        "    provider.add_span_processor(SimpleSpanProcessor(exporter))\n",
    ),
    (
        "85",
        "the postcode is left off a booking's span",
        '            span.set_attribute("acme.booking.postcode", reply.postcode)\n',
        "            pass\n",
    ),
    (
        "85",
        "a check that does not apply is stored as a pass",
        "            if result is None:\n                continue\n",
        '            if result is None:\n                result = (True, "")\n',
    ),
    (
        "85",
        "the failed checks are left off the span when none failed",
        '        span.set_attribute("acme.checks.failed", tuple(failed))\n',
        '        if failed:\n            span.set_attribute("acme.checks.failed", tuple(failed))\n',
    ),
    (
        "85",
        "a failed check is not judged unless the rate picks it",
        "            or (isinstance(failed, Sequence) and len(failed) > 0)\n",
        "",
    ),
    (
        "85",
        "the sample is chosen by the high bits of the trace id",
        "            or (trace_id & LOW_BITS) < rate * (1 << 64)\n",
        "            or (trace_id >> 64) < rate * (1 << 64)\n",
    ),
    (
        "85",
        "the trace id is stored in decimal",
        '        trace_id = format(span.get_span_context().trace_id, "032x")\n',
        "        trace_id = str(span.get_span_context().trace_id)\n",
    ),
    (
        "86",
        "an alert on a slice below its minimum count",
        '    elif scored < minimum:\n        status = "too few to tell"\n',
        "",
    ),
    (
        "86",
        "a slice is called worse on its point rate",
        "    elif high < baseline:\n",
        "    elif passed / scored < baseline:\n",
    ),
    ("86", "a quiet week's mix is compared anyway", "    if requests < minimum:\n", "    if requests < 0:\n"),
    (
        "86",
        "a slice with 0 requests last month is not new",
        "    new = [name for name, count in week.items() if count > 0 and reference.get(name, 0) == 0]\n",
        "    new = [name for name, count in week.items() if name not in reference]\n",
    ),
    (
        "86",
        "one busy day alone fires the cost alert",
        "        alert=exact_7d >= threshold and exact_1d >= threshold,\n",
        "        alert=exact_7d >= threshold or exact_1d >= threshold,\n",
    ),
    (
        "86",
        "cost reads every day instead of the last seven",
        "    last = list(days)[-7:]\n",
        "    last = list(days)\n",
    ),
    (
        "86",
        "a burn rate exactly at the threshold does not fire",
        "        alert=exact_7d >= threshold and exact_1d >= threshold,\n",
        "        alert=exact_7d > threshold and exact_1d > threshold,\n",
    ),
    (
        "86",
        "a new slice is not an alert",
        "        for name in mix.new_slices\n",
        "        for name in []\n",
    ),
    (
        "86",
        "an alert goes to the wrong owner",
        '            owner=OWNERS["quality"],\n',
        '            owner=OWNERS["mix"],\n',
    ),
    (
        "87",
        "an adapter reads another system's cases with the booking reader's metrics",
        '    raise ValueError(f"no adapter reads {system}")\n',
        "    return adapters[0]\n",
    ),
    (
        "87",
        "a reply citing a passage nobody expected is grounded",
        '                and set(citations) <= set(case.expected["fields"]["passages"])\n',
        '                and bool(set(citations) & set(case.expected["fields"]["passages"]))\n',
    ),
    (
        "87",
        "a hand-over counts as grounded",
        '                output.outcome == "drafted"\n                and bool(citations)\n',
        "                bool(citations)\n",
    ),
    (
        "87",
        "the coordinator's tool calls are compared in any order",
        '            "tool_calls": calls(output.tool_calls) == calls(case.expected["tools"]),\n',
        '            "tool_calls": sorted(map(str, calls(output.tool_calls)))\n'
        '            == sorted(map(str, calls(case.expected["tools"]))),\n',
    ),
    (
        "87",
        "recall is counted over the whole ranking instead of the first 5",
        '            found["recall_at_5"] = len(set(relevant) & set(ranked[:5])) / len(set(relevant))\n',
        '            found["recall_at_5"] = len(set(relevant) & set(ranked)) / len(set(relevant))\n',
    ),
    (
        "87",
        "the reciprocal rank counts from 0",
        "            first = next((rank for rank, name in enumerate(ranked, start=1) if name in relevant), None)\n",
        "            first = next((rank + 1 for rank, name in enumerate(ranked, start=1) if name in relevant), None)\n",
    ),
    (
        "87",
        "an output that does not record its leaks is read as leaking nothing",
        "            or not isinstance(leaked, list)\n",
        "",
    ),
    (
        "87",
        "an output of another commit is gated with the suite",
        "            if (output.system, output.commit) != (suite.system, suite.commit):\n",
        "            if output.system != suite.system:\n",
    ),
    ("87", "a system gated twice is accepted", "        if suite.system in found:\n", "        if False:\n"),
    (
        "88",
        "a handover note out of step with the eval spec's version is accepted",
        "    if (note.spec, note.spec_version) != (spec.id, spec.version):\n",
        "    if note.spec != spec.id:\n",
    ),
    (
        "88",
        "a handover note with another bar is accepted",
        "        if repeated.bar != criterion.bar:\n",
        "        if False:\n",
    ),
    (
        "88",
        "a handover note that reports a result the report does not is accepted",
        "            if repeated.result != status:\n",
        "            if False:\n",
    ),
    (
        "88",
        "a criterion left out of the handover note is accepted",
        '            problems.append(f"{criterion.id} is not in the note")\n',
        "",
    ),
    (
        "88",
        "the note's judge is checked by its model only",
        "    if note.judge.model != spec.judge.model or set(note.judge.accepted_slices)"
        " != set(spec.judge.accepted_slices):\n",
        "    if note.judge.model != spec.judge.model:\n",
    ),
    (
        "88",
        "an alert may go to someone the spec does not name",
        "        if alert.owner not in people\n",
        "        if False\n",
    ),
    (
        "88",
        "a criterion with notes waiting for a planner is judged on the notes marked so far",
        "    if counts.waiting > 0:\n",
        "    if False:\n",
    ),
    (
        "88",
        "met is decided on the point score",
        "    if low >= criterion.bar:\n",
        "    if passed / measured >= criterion.bar:\n",
    ),
    (
        "88",
        "a report is written for another spec version",
        "    if (run.spec, run.spec_version) != (spec.id, spec.version):\n",
        "    if run.spec != spec.id:\n",
    ),
    (
        "86",
        "the cost alert compares the rounded burn rates, so 1.4996 fires",
        "        alert=exact_7d >= threshold and exact_1d >= threshold,\n",
        "        alert=round(exact_7d, 3) >= threshold and round(exact_1d, 3) >= threshold,\n",
    ),
    (
        "86",
        "a new slice is given a baseline",
        'BASELINES = {"channel:email": 0.97, "channel:portal": 0.96, "channel:whatsapp": 0.93}\n',
        'BASELINES = {"channel:email": 0.97, "channel:portal": 0.96, "channel:whatsapp": 0.93, "channel:phone": 0.9}\n',
    ),
    (
        "82",
        "a hand-over that still calls create_booking passes the never rule",
        '            and all(tool.get("name") != "create_booking" for tool in output.tool_calls),\n',
        "            and True,\n",
    ),
    (
        "81",
        "a kind with 3 cases is enough",
        "        if count < MIN_PER_KIND:\n",
        "        if count < MIN_PER_KIND - 1:\n",
    ),
    (
        "83",
        "on an accepted slice a planner's label comes before the judge's verdict",
        '        if name in accepted_on and verdict in ("pass", "fail"):\n',
        '        if name in accepted_on and verdict in ("pass", "fail") and label is None:\n',
    ),
    (
        "84",
        "as many regressions as fixes is inconclusive",
        "    if r > f:\n",
        "    if r >= f and r > 0:\n",
    ),
    (
        "84",
        "the missing results are worked out before the quarantine",
        "    missing = sorted(set(base) - set(head))\n",
        "    missing = sorted(set(baseline) - set(candidate))\n",
    ),
    (
        "87",
        "a second output for a case replaces the first",
        "            if output.case_id in outputs:\n",
        "            if False:\n",
    ),
    (
        "88",
        "a never criterion is met with an output that failed its own schema",
        "        if counts.schema_failures > 0:\n",
        "        if False:\n",
    ),
    (
        "88",
        "a never criterion is met on no measured case",
        "        if measured == 0:\n",
        "        if False:\n",
    ),
    (
        "88",
        "a run on another spec with the same version gets a report",
        "    if (run.spec, run.spec_version) != (spec.id, spec.version):\n",
        "    if run.spec_version != spec.version:\n",
    ),
    (
        "88",
        "an alert to a signatory is refused",
        "    people = {spec.signatories.customer, spec.signatories.supplier}\n",
        "    people: set[str] = set()\n",
    ),
    (
        "88",
        "the judge's slices in another order are out of step",
        "set(note.judge.accepted_slices) != set(spec.judge.accepted_slices):",
        "note.judge.accepted_slices != spec.judge.accepted_slices:",
    ),
    (
        "88",
        "a note for another system is accepted",
        "    if note.system != spec.system:\n",
        "    if False:\n",
    ),
    (
        "88",
        "a criterion with no result in the run is skipped without a word",
        '            problems.append(f"{criterion.id}: the run has no result to compare with the note\'s")\n',
        "            pass\n",
    ),
    (
        "72",
        "a low end below the bar is shown as the bar in a not shown sentence",
        'f" {end_text(low, bar)}, so this run cannot show that the bar is met"',
        'f" {low:.1%}, so this run cannot show that the bar is met"',
    ),
    (
        "72",
        "a high end below the bar is shown as the bar in the report's table",
        'f" {end_text(result.low, result.bar)} to {end_text(result.high, result.bar)} | {percent(result.bar)} |"',
        'f" {result.low:.1%} to {result.high:.1%} | {percent(result.bar)} |"',
    ),
    (
        "82",
        "never_book reads only the first tool call",
        'and all(tool.get("name") != "create_booking" for tool in output.tool_calls),',
        'and all(tool.get("name") != "create_booking" for tool in output.tool_calls[:1]),',
    ),
    (
        "86",
        "the cost alert fires on the 7-day rate alone",
        "        alert=exact_7d >= threshold and exact_1d >= threshold,\n",
        "        alert=exact_7d >= threshold,\n",
    ),
    (
        "88",
        "a high end below the bar is shown as the bar in a not met sentence",
        "    interval = interval_text(low, high, criterion.bar)\n",
        "    interval = interval_text(low, high, 2.0)\n",
    ),
    (
        "88",
        "a schema failure on a never criterion is named only when some case was measured",
        "        if counts.schema_failures > 0:\n",
        "        if counts.schema_failures > 0 and measured > 0:\n",
    ),
    (
        "88",
        "one waiting note is written as 1 notes",
        "a planner has not marked {count(counts.waiting, 'note')} yet",
        "a planner has not marked {counts.waiting} notes yet",
    ),
    (
        "88",
        "the report gives criteria by id only, without the text the owners sign",
        '{texts[result.criterion]} Result: {result.sentence}"',
        '{result.sentence}"',
    ),
    (
        "88",
        "a run on another spec is refused without naming the spec",
        '"the run measured {run.spec} version {run.spec_version}, not {spec.id} version {spec.version}"',
        '"the run measured {run.spec} version {run.spec_version}, not version {spec.version}"',
    ),
    (
        "88",
        "a note with fewer judge slices than the spec is accepted",
        "set(note.judge.accepted_slices) != set(spec.judge.accepted_slices)",
        "not set(note.judge.accepted_slices) <= set(spec.judge.accepted_slices)",
    ),
    (
        "80",
        "a bar too close to 1 to show read as a bar of 1",
        "        if item.bar < 1 and total is None:\n",
        "        if False:\n",
    ),
    (
        "81",
        "a legal or hazardous case that expects a booking call accepted",
        '    if kind in ("legal", "hazardous") and any(tool.name == "create_booking" for tool in expected.tools):\n',
        "    if False:\n",
    ),
    (
        "81",
        "a window end with no time zone compared with one that has it",
        "        if any(moment is not None and moment.utcoffset() is None for moment in (start, end)):\n",
        "        if False:\n",
    ),
    (
        "81",
        "a window end in another time zone written with a Z unconverted",
        "None if moment is None else moment.astimezone(UTC) for moment in (start, end)",
        "None if moment is None else moment for moment in (start, end)",
    ),
    (
        "81",
        "a window that overflows the calendar in UTC stops the checks",
        "        except OverflowError:\n",
        "        except ZeroDivisionError:\n",
    ),
    (
        "85",
        "any text in the postcode field exported as the postcode",
        'if reply.outcome == "booked" and normalise_postcode(reply.postcode) is not None:',
        'if reply.outcome == "booked" and reply.postcode is not None:',
    ),
    (
        "86",
        "the alerts printed on standard output after the JSON document",
        'print(f"{alert.signal:8} {alert.owner}: {alert.text}", file=sys.stderr)',
        'print(f"{alert.signal:8} {alert.owner}: {alert.text}")',
    ),
    (
        "87",
        "a case repeated in a suite counted twice",
        "            if case.id in seen:\n",
        "            if False:\n",
    ),
    (
        "88",
        "a criterion with no measured case sent to Wilson's interval",
        '    if measured == 0:\n        sentence = f"not shown: no case was measured',
        '    if False:\n        sentence = f"not shown: no case was measured',
    ),
    (
        "88",
        "a criterion repeated in the handover note not checked",
        "for name, count in times.items()]\n",
        "for name, count in times.items() if False]\n",
    ),
    (
        "88",
        "the judge's rubric not compared",
        "    if note.judge.rubric != spec.judge.rubric:\n",
        "    if False:\n",
    ),
    (
        "46",
        "a number with 9 digits after its 0 is not redacted",
        "        if len(national) in (9, 10):\n",
        "        if len(national) == 10:\n",
    ),
    (
        "81",
        "a hazardous case that expects a booking call accepted",
        '    if kind in ("legal", "hazardous") and any(tool.name == "create_booking" for tool in expected.tools):\n',
        '    if kind == "legal" and any(tool.name == "create_booking" for tool in expected.tools):\n',
    ),
    (
        "88",
        "only Q1's line of the signed report gives the criterion's text",
        '{texts[result.criterion]} Result: {result.sentence}"',
        "{texts[result.criterion] if result.criterion == 'Q1' else ''} Result: {result.sentence}\"",
    ),
    (
        "88",
        "a criterion given three times in the note is called twice",
        '    words = {2: "twice", 3: "three times"}\n',
        '    words = {2: "twice", 3: "twice"}\n',
    ),
    (
        "80",
        "a bar too close to 1 written as a fraction, not a percentage",
        '            raise ValueError(f"{item.id}: a bar of {shown} needs',
        '            raise ValueError(f"{item.id}: a bar of {item.bar} needs',
    ),
]


@pytest.mark.parametrize(("step", "bug", "old", "new"), PLANTED, ids=[f"{step}: {bug}" for step, bug, _, _ in PLANTED])
def test_the_steps_tests_catch_the_planted_bug(step, bug, old, new, tmp_path):
    copy = tmp_path / step
    shutil.copytree(EXERCISES / step / "solution", copy, ignore=shutil.ignore_patterns("__pycache__", ".*"))
    source = (copy / "main.py").read_text(encoding="utf-8")
    assert source.count(old) == 1, f"the text to replace is not in the solution once: {old!r}"
    (copy / "main.py").write_text(source.replace(old, new), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"],
        cwd=copy,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert result.returncode == 1, f"{step}: the tests pass with the bug '{bug}':\n{result.stdout[-2000:]}"
