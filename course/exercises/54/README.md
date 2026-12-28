# A review queue

## Concept

Steps 5.1 and 5.2 score live traffic with code checks on every request and a judge on a sample. Both make mistakes, and the judge's worst ones are invisible to both. [Step 2.2](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/22/README.md) measures how often the judge passes a note that a planner fails, its **lenient rate**, on labels collected before release. After release nobody labels anything unless someone asks, and a lenient pass looks exactly like a good pass. REQ-1042, the lease papers, failed step 5.1's hand-over check, and a lenient judge passed it.

A **review queue** is the list of requests that a person, here a planner, should look at: which ones, why, who owns each review, by when, and what the reviewer may see. This step builds it as tested code.

## Theory

**Why each request is reviewed.** `reasons` gives each request a list of reasons, in a fixed order:

| Reason | When | Hours to review |
|---|---|---|
| `check failed` | Any of step 5.1's checks failed (a check that did not run is not a failure) | 8 |
| `judge failed` | Step 5.2's judge failed it | 24 |
| `disagreement` | The judge passed it while a check failed, or failed a booking while every check passed | 4 |
| `random` | Its trace id falls in a random 2% share, whatever its scores | 72 |

The hours are the **service level** agreed with the planners: how long the owning team has to review it. A request with several reasons takes the shortest. A disagreement comes first because one of the two is wrong, and when the judge is the one that passed, it is a lenient pass that nothing else will catch. When a check did not run, the checks cannot be said to agree, so a judge fail is then only a judge fail. The same holds for a hand-over: its one check, `hand-over-rules`, passes every hand-over, while the judge marks whether the note gives the planner a reason (step 5.2). The two measure different things, so neither says the other is wrong, and a judge fail on a hand-over is a `judge failed`, due in 24 hours.

The hours are clock hours, around the clock, weekends included: a disagreement queued at 17:00 on a Friday is due at 21:00 that evening, and it is on the overdue list all weekend if nobody looks. That is the agreement this step codes. A team whose planners work office hours only agrees a different one, with their working hours as data and the service level counted in those hours, and tests it across a weekend.

**Why a random share.** Reviewing only the low scores (failed checks and judge fails) never shows a lenient pass on a request whose checks are clean, because nothing about it is low. Those are found only by looking at requests the scores call good. The random share does that: 2% of all requests, whatever their scores, chosen by the lowest 64 bits of the trace id, as in steps 4.5 and 5.2, so the choice is the same in any process. The planners' verdicts on the random share also give a fresh, unbiased sample for re-checking the judge, as step 2.3 does with its frozen sample. At 2%, below step 4.5's rate of 10%, every request chosen at random also has its trace kept, so the reviewer can open it.

**An owner and a deadline.** A review that nobody owns is never done, so `review_queue` refuses a slice with no owning team in `OWNERS` instead of queueing the review for nobody. It checks every slice before it builds any task and names every missing one in a single error, so the whole run stops, and the nightly job that builds the queue fails like any other failed job, which alerts whoever runs it. One error names every gap, so one fix closes them all. Each task's due time is the moment it is queued plus its service level, and `overdue` lists, by owner, the reviews past due: a review due exactly now is not late yet. A growing overdue list is a signal like any other, and step 6.5's alert rules can watch it for its owner.

**Deadlines in UTC.** Due times are kept in UTC (Coordinated Universal Time, the world's reference clock, which never changes for summer time). The planners' own clock, Europe/London, is only for display. Python adds hours to a time in a named zone on the clock on the wall, not in real time: on Saturday 27 March 2027 at 23:00, the night the clocks go forward, 23:00 plus 4 hours is 03:00 BST (British Summer Time), only 3 real hours later. So `review_queue` converts `now` to UTC before it adds the hours, and refuses a `now` with no time zone at all, such as `datetime.now()` gives, because such a time cannot be compared with one that has a zone. `overdue` refuses it too.

**What the reviewer sees.** A planner reviewing a request needs its words, its booking and its scores, not the customer's contact details. `reviewer_view` passes the text through step 4.4's pattern for email addresses and a pattern for UK phone numbers. `PHONE` is shaped like a UK number, mobile or landline: a `+44`, `0044` or `44` prefix (with an optional `(0)`) or a `0`, an area or mobile code of 2 to 4 digits in optional brackets, then up to three groups of digits, with any run of spaces, dots, slashes or dashes between them, and `uk_phone` checks that it has 9 or 10 digits after its `0` or its `44`. So `07700-900123`, `0044 7700 900123`, `447700900123`, `0770 0900 123`, `024 7600 1234` and `+44 (0)7700 900123` are all caught. The code after the `0` is written with no separator, so a date and an hour such as `05.01.2027 09` or `05-01-2027 10-12` stay as they are, and the planner can still read the day the customer asked for. `replace_phones` replaces each number with explicit positions rather than `PHONE.sub`, so when `uk_phone` leaves the end of a match out, the scan goes on where the number ends, and a number written right after another (`07700 900123 / 024 7600 1234`) is found too. Then it replaces the contact's name, which the booking system knows. The name is split into parts on spaces and hyphens, so Siobhan O'Neill-Murphy has three parts. The full name goes first, with any spaces, line breaks or hyphens between its parts, then each part of two letters or more on its own (Jo of Jo Li counts), as whole words in any case. People sign a WhatsApp message "Thanks, Priya", so the first name alone matters most. A pattern cannot find a name (step 4.4), but a known name can be matched exactly. Three limits remain. A pattern catches the forms it was written for and the tests list, not every form: a number written in words, or an email address written to dodge filters (`priya at example dot com`) or a handle (`@priya_shah`), gets through. A part that is also an ordinary word, such as a contact called Will, is replaced wherever the word appears, which hides a little too much rather than too little. And the name of anyone else in the text ("ask for Tom at the gate") is not known to the booking system, so it is caught only by the reviewer's own care. The view keeps the trace id, so the reviewer can open the trace when it was kept.

**Queues in Langfuse.** Langfuse has [annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues): traces, observations or sessions added to a queue that domain experts score, with users assigned to it. Its documentation describes no due dates, so the owners and deadlines live in this code, in front of the queue. [Langfuse 101, lesson 16](https://github.com/IcodeNet/langfuse-101/tree/main/16-user-feedback-loop) builds that loop with Langfuse's SDK. The rules here, which requests go in, who owns them and by when, are the same whichever tool holds the queue, so they are written as code with tests.

## Check questions

```question
id: only-low-scores
prompt: The team reviews only failed checks and judge fails. Which mistakes do the planners never see?
options:
  - The judge's lenient passes on requests whose checks are clean, because nothing about them looks low
  - Failed postcodes
  - Hand-overs
answer: The judge's lenient passes on requests whose checks are clean, because nothing about them looks low
explanation: >-
  A lenient pass is a high score. Only a review of requests the scores call good, the random share, can find it.
```

```question
id: disagreement-first
prompt: Why does a disagreement get the shortest service level, 4 hours?
options:
  - Because disagreements are the most common reason
  - Because one of the two scores is wrong, and when the judge passed a request a check failed, it may be a lenient pass that nothing else will catch
  - Because the judge is always right
answer: Because one of the two scores is wrong, and when the judge passed a request a check failed, it may be a lenient pass that nothing else will catch
explanation: >-
  REQ-1042 is one: the hand-over check failed it and the judge passed it. A planner settles which is right, and a
  wrong booking can still be fixed before the delivery that afternoon.
```

```question
id: no-owner
prompt: A new slice, phone, has no owner in OWNERS. What does review_queue do with a phone request whose check failed?
options:
  - It queues the review for the planning desk
  - It drops the review
  - 'It raises ValueError("no owner for these slices: phone") before it queues any review, so the gap is fixed before reviews pile up unseen'
answer: 'It raises ValueError("no owner for these slices: phone") before it queues any review, so the gap is fixed before reviews pile up unseen'
explanation: >-
  Guessing an owner sends reviews to a team that never agreed to them; dropping them hides the slice. Refusing
  makes someone name the owner, and naming every missing slice at once means one fix, not one failed run per gap.
```

```question
id: what-reviewer-sees
prompt: In your own words, why does the reviewer see the request with the contact's name replaced, when the planner may know the customer anyway?
answer: >-
  A review needs the request's words, booking and scores, not the contact's details, and the queue may be read by
  people outside the customer's own team. Seeing no more than the review needs is the rule of step 4.4, applied to
  people as well as to tools.
explanation: >-
  The trace id stays, so a reviewer who needs more can open the trace in the customer's own tracing tool. The view
  replaces the known contact's name and each part of it; another person named in the text is not known to the
  booking system, so the reviewer still reads with care.
```

## Hands-on

`main.py` holds `RANDOM_SHARE`, `REASONS`, `SERVICE_LEVEL_HOURS`, `OWNERS`, `Item` (a scored request), `View`, `Task`, `load_items`, `PHONE`, `uk_phone` and `replace_phones` (UK phone numbers), and step 4.4's `redact_value`. Write four functions, and read `test_main.py` first:

- `reasons(item, share)` says why a request should be reviewed.
- `reviewer_view(item)` is what the reviewer sees, redacted.
- `review_queue(items, now, share, owners)` builds the queue, with an owner and a due time in UTC for each review.
- `overdue(tasks, now)` lists the late reviews by owner.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/54   # this step's folder: 54 is step 5.3
python main.py
```

It queues the day's scored requests in `items.jsonl` on Monday at 09:00, and prints each review's due time, owner, reasons and redacted text, then what is overdue on Tuesday at 11:00. REQ-1042's lease papers are first, a disagreement due at 13:00.

## Recap and next

The requests that need a planner now reach one, with a reason, an owner and a deadline, and the random share brings the judge's lenient passes into view. **Next:** step 5.4 turns a reviewed failure into a golden case, so the gate of Module 3 stops the same mistake before the fix ships.
