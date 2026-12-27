# Recap: what we learned

Module 1 turns the customer's success criteria into a golden set that can be trusted: metrics that two people apply the same way, cases that are checked when they are loaded, cases from real traffic with people's details taken out, a version that cannot drift from its content, and scores reported as the range they show. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 1.1 · From the customer's words to metrics

- **The problem.** "Postcodes are read correctly" leaves choices that change the score: spelling, time zones, what a hand-over counts as, and what to do when nothing was recorded.
- **Our approach.** A metric per field: postcodes normalised to one way of writing them, windows compared as moments, the outcome compared directly. Metrics that do not apply to a case are left out; a missing output is measured as a failure and counted as missing.
- **In production?** Yes. The metric code is reviewed with the customer and versioned with the golden set, because changing a metric changes every score as much as changing the cases does.

### 1.2 · A case schema with slices

- **The problem.** A golden set is edited by hand and has bugs: missing answers, impossible windows, misspelt tags, duplicate ids. Whole slices can have no case.
- **Our approach.** JSON Lines and a Pydantic schema with a check across fields; one error per problem with its line and location; duplicates refused; each criterion checked for cases in every slice it needs.
- **In production?** Yes. The loader runs in CI on every pull request that touches the set, before any eval, so a broken case never reaches a score.

### 1.3 · Cases from production, safely

- **The problem.** Real requests are the best cases and carry names, phone numbers and email addresses, and copies of one request.
- **Our approach.** Consistent placeholders for each person across a batch, matched in a normal form; copies found after redaction; the source of each case kept; a person reviews and labels every candidate.
- **In production?** Yes, with more: the customer agrees what may be copied and where it is kept, patterns are added as reviewers find what slipped through, and the placeholder mapping is never stored with the set.

### 1.4 · A versioned set, checked against every prompt

- **The problem.** The set and the prompt both change, so scores stop being comparable and cases can leak into prompts.
- **Our approach.** A version name and a content hash on canonical JSON, a changelog, a refusal to compare scores across sets with the reason, and a leak check of every set version against every prompt version.
- **In production?** Yes. The baseline in CI records the set's version and hash (Module 3), and the eval spec names the set version the customer accepted (Module 7).

### 1.5 · How many cases: an interval, not a point

- **The problem.** 118 of 120 is above a 98% bar, and 120 cases cannot show a true rate of 98%.
- **Our approach.** Wilson's 95% interval, three verdicts (met, not met, not shown), and the number of cases a perfect run needs to show a bar.
- **In production?** Yes. Reports give the interval beside the score, the set is sized for its bars before the acceptance run, and "never" criteria are held by rules that every case checks.

## Check questions

```question
id: recap-missing-output
prompt: A change makes the booking reader time out on 6 of 120 cases. A report that leaves those cases out says 114 of 114 passed. What does Module 1's scoring say instead?
options:
  - 114 of 114, the same
  - 114 of 120, with 6 missing
  - 120 of 120, because timeouts are not wrong answers
answer: 114 of 120, with 6 missing
explanation: >-
  A missing output is a failure for the customer, so it is measured; counting it as missing tells the team why.
  Leaving it out turns a worse system into a perfect score.
```

```question
id: recap-same-exam
prompt: Last week's run scored 117 of 120 on bookings-golden@v2; this week's scores 125 of 128 on bookings-golden@v3. Which statement is right?
options:
  - The reader improved, because it passed 8 more cases
  - The scores are on different sets, so the change in the reader is not shown until both versions are run on one set
  - The reader is the same, because both failed 3 cases
answer: The scores are on different sets, so the change in the reader is not shown until both versions are run on one set
explanation: >-
  The difference mixes eight new cases with any change to the reader. Comparing on one set version separates them.
```

```question
id: recap-whatsapp
prompt: In your own words, how does Module 1 close step 0.2's finding that 14.5% of live requests come by WhatsApp and the golden set has none?
answer: >-
  REQUIRED names WhatsApp as a slice the postcode criterion needs, so coverage_gaps reports it. Real WhatsApp
  requests are turned into candidates with people's details taken out and copies removed, planners label them, they
  join a new set version with a changelog entry, and the set is sized so the criterion's interval can show its bar.
explanation: >-
  Each step does one part: the schema finds the gap, production cases fill it, the version records it, and the
  interval says how much the new cases show.
```

## Further reading

- [JSON Lines](https://jsonlines.org/), the one-object-per-line format
- [Pydantic: validators](https://docs.pydantic.dev/latest/concepts/validators/), including model validators that check several fields
- [UK GDPR, Article 5](https://www.legislation.gov.uk/eur/2016/679/article/5), the principles, among them data minimisation
- [Python: hashlib](https://docs.python.org/3/library/hashlib.html), SHA-256 and other secure hashes
- [Binomial proportion confidence intervals](https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval#Wilson_score_interval), with Wilson's score interval and why the simple interval fails near 0 and 100%
- Robert G. Newcombe, ["Two-sided confidence intervals for the single proportion: comparison of seven methods"](https://doi.org/10.1002/%28SICI%291097-0258%2819980430%2917%3A8%3C857%3A%3AAID-SIM777%3E3.0.CO%3B2-E), *Statistics in Medicine* 17(8), 1998, pages 857 to 872

**Next:** Module 2 marks what code cannot, the planner hand-over note, with an LLM judge played by recorded replies and checked against the planners slice by slice.
