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
        "placeholders are numbered across kinds",
        'count = sum(1 for known in seen if known.startswith(f"{kind}:"))',
        "count = len(seen)",
    ),
    (
        "14",
        "names are matched shortest first",
        "for name in sorted(names, key=len, reverse=True)]",
        "for name in sorted(names, key=len)]",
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
        "phone numbers are matched before email addresses",
        '    return replace_phones(EMAIL.sub("[email]", text), lambda _: "[phone]")\n',
        '    return EMAIL.sub("[email]", replace_phones(text, lambda _: "[phone]"))\n',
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
