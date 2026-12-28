# From a reviewed failure to a golden case

## Concept

Step 5.3's queue brings REQ-1042, the lease papers, to a planner, who marks the booking wrong: it should have been handed over. The team widens the reader's legal-documents rule. How do they know the fix works, and that the same mistake never comes back? Module 3's gate stops a change that makes the system worse on the golden set, but the golden set has never seen a lease. The gate cannot protect what the set does not hold.

A reviewed live failure is the best golden case there is: a real request, in a customer's own words, that the system got wrong, with the right answer written down by the customer's expert. This step closes the loop: the review becomes a case, the case goes into a new version of the set, and the fix is measured against it before it ships.

## Theory

**From a review to a case.** `to_case` builds a golden case of [step 1.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/12/README.md)'s shape from a review, and refuses what is not one:

| The review | What `to_case` does |
|---|---|
| Marked right | Refuses: a right booking is not a failure. (A right answer from the random share can still serve to re-check the judge, as step 2.3 does.) |
| Marked wrong with no label | Refuses: the case needs the right booking, written by a planner, not what the reader booked |
| Naming no criterion | Refuses: every case serves a criterion, so the gate knows which bar it counts against |
| Marked wrong, labelled, with a criterion | The text redacted with [step 1.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/14/README.md)'s `redact`, the planner's label as the expected booking, the channel as its slice, the planner as `labelled_by`, and `source` set to `trace:<trace id>` |

The source matters. A case that leads back to its trace can be explained ("this is the WhatsApp request of 15 January"), and a team can count how many cases came from production. The trace id is not personal data, so it stays when the text is redacted.

The `redact` given here is step 1.3's, with gaps closed that live traffic shows. A contact's name is split into parts on spaces and hyphens, matched in full, with any spaces, line breaks or hyphens between its parts, and then each part of two letters or more on its own, so "Thanks, Priya", "Ms Shah" and "Ms Murphy" (of O'Neill-Murphy) are caught; a part takes its full name's placeholder, so Priya and Priya Shah are both `[NAME-1]`. Phone numbers use the same pattern as step 5.3's view, landlines included. `PHONE` is shaped like a UK number, mobile or landline: a `+44`, `0044` or `44` prefix (with an optional `(0)`) or a `0`, an area or mobile code of 2 to 4 digits in optional brackets, then up to three groups of digits, with any run of spaces, dots, slashes or dashes between them, and `uk_phone` checks that it has 9 or 10 digits after its `0` or its `44`. So `07700-900123`, `0044 7700 900123`, `447700900123`, `0770 0900 123`, `024 7600 1234` and `+44 (0)7700 900123` are all caught. The code after the `0` is written with no separator, so a date and an hour such as `05.01.2027 09` or `05-01-2027 10-12` stay as they are, and the planner can still read the day the customer asked for. `replace_phones` replaces each number with explicit positions rather than `PHONE.sub`, so when `uk_phone` leaves the end of a match out, the scan goes on where the number ends, and a number written right after another (`07700 900123 / 024 7600 1234`) is found too. Each number is kept in one normal form, `0` and its national digits, so every way of writing one number gets one placeholder. A case is committed to the golden set, so a name or number that gets through here stays in the repository. A pattern catches the forms it was written for, not every form (a number in words, an email address written as `priya at example dot com`), so the set's owners in `CODEOWNERS` read a new case's text before it is merged, as they do for every change to the set.

**A new version, never an edit.** [Step 1.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/16/README.md) gives every set a version and a content hash, and refuses to compare scores measured on different contents. Main's last run was measured on `bookings-golden@v3`. Adding the lease case to v3 would make that run describe a set that no longer exists, under the same name. So `next_version` leaves v3 as it is and makes v4: the same cases, then the new ones. The two versions share those case objects, so nothing in a case may change in place: a `Case` is frozen, and its `tags` and `criteria` are tuples, not lists. A frozen Pydantic model stops a field from being replaced, but a list inside it can still be appended to, and one `append` on a v4 case would change v3 and its hash with it. In the repository each version is its own file, `golden-v3.jsonl` and then `golden-v4.jsonl`, with its version and hash recorded beside it as step 1.4 does, so appending a line to a version's file changes its hash and `ship_problems` catches it; here `load_set` reads one file and is told its version. `next_version` refuses an id that is already used (`next_id` counts on from the highest id in the latest version, which only grows, so a removed id such as BR-004 is never handed out again; a set whose owners remove cases records the highest id ever used in its changelog), and a text that repeats an earlier case once normalised, because a copy counts the same failure twice. Before v4 is used, step 1.4's leak check runs on it as on every version, so the new case is not also a worked example in the prompt.

**Measured on the new version, both sides.** `ship_problems` says what stops the fix from reaching step 3.2's gate. It refuses an empty list of new case ids, because with nothing new to check, "ready" would mean nothing. It reports a baseline and a candidate that are the same run, which cannot both show the failure and show the fix, and a new id that is not in v4, or whose case does not come from a reviewed trace, such as a written case from v3. Then:

- **The baseline and the fix must both be measured on v4.** Main's result on v3 cannot be compared with the fix's result on v4, as step 1.4 says, so main is run again on v4 first. The check reads the hash as well as the tag, so a run that calls its set v4 but measured other content is caught.
- **The new case must fail on the baseline.** It is the reviewed failure, so main should get it wrong. If it passes, the case does not show the failure: the label may be wrong, or the failure depended on something else, such as a model that answers differently each time, which is step 3.3's flaky case. Either way a planner looks again before the case can prove a fix.
- **The new case must pass with the fix.** Otherwise the fix does not fix it.

Then step 3.2's gate runs as always, on v4, and catches whatever the fix broke elsewhere. Whether the new case joins the "never" cases that block on any failure, as the court bundle and the signed contracts (BR-003 and BR-005) do, is decided by the criterion it serves: C3, legal documents always go to a planner, has a bar of 1, which means every C3 case must pass, and changing the set is for its owners in `CODEOWNERS` ([step 3.4](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/36/README.md)), not for the engineer who wrote the fix.

**The loop.** A live request is checked and scored (steps 5.1 and 5.2), reviewed (5.3), turned into a case (5.4), and the gate then holds the fix in place for every later change. [Langfuse 101, lesson 16](https://github.com/IcodeNet/langfuse-101/tree/main/16-user-feedback-loop) builds the same loop inside Langfuse, from user feedback to datasets and experiments; here each step is plain code with tests, so it runs the same with any tracing tool.

## Check questions

```question
id: why-new-version
prompt: Why does next_version make bookings-golden@v4 instead of adding the lease case to v3?
options:
  - Because v3 is full
  - Because main's last run was measured on v3, and changing v3 would make that run describe a set that no longer exists under the same name
  - Because a set can only hold cases from one channel
answer: Because main's last run was measured on v3, and changing v3 would make that run describe a set that no longer exists under the same name
explanation: >-
  A version is a promise that its content never changes, which is what makes two runs on it comparable. Step 1.4's
  hash makes the promise checkable.
```

```question
id: fails-on-baseline
prompt: The new case BR-010 passes on main, run again on v4. What does that say?
options:
  - That the fix is already on main
  - That the case does not show the reviewed failure, so the label or the case needs a planner's second look before it can prove a fix
  - Nothing, because new cases are always skipped on the baseline
answer: That the case does not show the reviewed failure, so the label or the case needs a planner's second look before it can prove a fix
explanation: >-
  A case that guards against a failure must reproduce it first, as a failing test does before a bug fix. If it
  passes, it cannot tell a fixed system from an unfixed one.
```

```question
id: baseline-on-old-set
prompt: The fix is measured on v4 and main's last run is on v3. Why can the gate not compare them?
options:
  - Because the gate only compares runs from the same day
  - Because the two runs were measured on different sets, so their difference mixes the change in the system with the change in the cases
  - Because v3 has fewer cases, so its pass rate is always higher
answer: Because the two runs were measured on different sets, so their difference mixes the change in the system with the change in the cases
explanation: >-
  Step 3.2 compares case by case. Main is run again on v4, so both runs answer the same cases, and the new case
  counts against both.
```

```question
id: the-loop
prompt: In your own words, why is a reviewed live failure a better golden case than one an engineer writes?
answer: >-
  It is a request a real customer sent, in their own words, that the system got wrong, and a planner wrote the
  right answer. An engineer writes cases they can imagine; production sends the ones nobody imagined, such as lease
  papers that the legal rule's words miss.
explanation: >-
  That is why step 1.3 takes cases from production, and why this module ends by feeding its failures back to the
  gate.
```

## Hands-on

`main.py` holds `Booking`, `Review`, `Case`, `GoldenSet` (with its `tag`, such as `bookings-golden@v3`, and its `hash`), `Run`, step 1.4's `set_hash` and `normalise`, `PHONE`, `uk_phone` and `replace_phones` (UK phone numbers, as in step 5.3), step 1.3's `redact`, the loaders, and `next_id`. The set is in `golden.jsonl`, the week's reviews in `reviews.jsonl`, the contacts' names in `contacts.json` and three eval runs in `runs.json`. Write three functions, and read `test_main.py` first:

- `to_case(review, case_id, names)` turns a reviewed failure into a golden case.
- `next_version(current, new_cases)` makes the next version of the set, leaving the current one as it is.
- `ship_problems(new_set, baseline, candidate, new_ids)` says what stops the fix from going to the gate.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/56   # this step's folder: 56 is step 5.4
python main.py
```

It turns the week's two wrong bookings into BR-010 and BR-011, makes `bookings-golden@v4`, and checks the fix, `pr-112`, against main's run on v3 (main must be run again) and on v4 (ready for the gate).

## Recap and next

A reviewed live failure is now a golden case in a new version of the set, and the fix ships only when the case fails on main and passes with it. **Next:** the recap of Module 5. Then Module 6 watches the live scores over time: drift in the requests and in the scores, cost and latency from the spans, and alerts with owners.
