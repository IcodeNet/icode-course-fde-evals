# Recap: what we learned

Module 5 measures quality on real requests after release: code checks on every request, each kept as a score under its trace id and never changing or stopping the booking, even when a check is broken, the store is down or tracing is turned off; a judge on a sample that fits the day's budget, with every slice judged enough and the rates weighted back to the day; a review queue of failed checks, judge fails, disagreements and a random share, each with an owner and a deadline in UTC, and the known contact's name, its parts and their contact details redacted; and a reviewed failure turned into a golden case in a new version of the set, which the baseline and the fix are both measured on before the gate. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 5.1 · Checks on every request

- **The problem.** A wrong booking with no error and no hand-over, such as REQ-1042's lease papers, looks like any other trace, and live traffic has no expected answer to compare it with.
- **Our approach.** Reference-free checks that the request itself can answer: the booked postcode is in the request, the window starts after the request arrived, and no booking breaks a hand-over rule, with a wider list of legal-looking words than the reader's rule. Each result is a score under the trace id, written as 32 hexadecimal digits; a check that raises or returns something malformed becomes a score that did not run, and a score's comment holds no customer data; tracing turned off or a store that is down loses the scores, never the booking; the failed checks' names go on the request's span before it ends.
- **In production?** Yes, with the scores sent through a queue so a slow store never slows a request, a count of checks that did not run watched like any error, and a third rule in the tail sampler that keeps every trace with a failed check.

### 5.2 · A judge on a sample, within a budget

- **The problem.** A judge call costs money, so only a sample is judged, and a sample in proportion to traffic gives a small slice like WhatsApp too few verdicts to say anything.
- **Our approach.** A minimum of 30 verdicts per slice, the rest shared by the largest remainder method so the shares add up to the calls the budget pays for, requests chosen by the trace id's lowest 64 bits, one call per request even when requests share a trace id, and each slice's rate weighted by its share of the day; "no verdict" and unjudged slices kept apart.
- **In production?** Yes. The counts per slice come from the checks of step 5.1, which see every request, and the budget is still checked before each call, as step 2.4 does.

### 5.3 · A review queue

- **The problem.** The judge's lenient passes look like good passes, so reviewing only low scores never finds them, and a review nobody owns is never done.
- **Our approach.** Reasons for review in a fixed order (a failed check, a judge fail, a disagreement between them on a booking, and a random 2% share of all requests by trace id), the shortest service level of an item's reasons as its deadline, counted in clock hours and kept in UTC so a clock change cannot shorten it, an owning team per slice with no default and every missing owner named at once, and a view with UK phone numbers in the forms the tests list, email addresses, and the known contact's full name and each part of it replaced, while dates and times stay readable. Another person named in the text is caught only by the reviewer's care.
- **In production?** Yes, in whichever tool holds the queue, such as Langfuse's annotation queues, with these rules as tested code in front of it and overdue reviews alerting their owner through an alert rule like step 6.5's.

### 5.4 · From a reviewed failure to a golden case

- **The problem.** The gate protects only what the golden set holds, and the set has never seen the failures that production finds.
- **Our approach.** A reviewed failure becomes a redacted case labelled by the planner, leading back to its trace, with the contact's name and each part of it, and the UK phone numbers written in the forms the tests list, replaced, and the set's owners reading each new case before it is merged, because a pattern does not catch every form; it goes into a new version of the set, never into the old one, and a case's tags and criteria are tuples, so no version can change in place; and the fix goes to the gate only when the baseline and the fix are both measured on the new version, with the case failing on the baseline and passing with the fix.
- **In production?** Yes, with the set's owners in `CODEOWNERS` deciding what goes in, step 1.4's leak check run on each new version, and the cases from production counted, so the team can see the set learning from live traffic.

## Check questions

```question
id: recap-the-loop
prompt: In which order does a wrong live booking travel through this module?
options:
  - Golden case, then review, then check, then judge
  - Checked on every request and judged on a sample, reviewed by a planner from the queue, then turned into a golden case that the fix must pass before it ships
  - Reviewed first, then checked
answer: Checked on every request and judged on a sample, reviewed by a planner from the queue, then turned into a golden case that the fix must pass before it ships
explanation: >-
  Checks and the judge are cheap enough to run first and find what to review; people are scarce, so they look only
  at what the scores send them; the gate then keeps the lesson for every later change.
```

```question
id: recap-never-blocking
prompt: A live check finds that a booking looks like a legal delivery. Why does handle_and_score still return the booking as the reader made it?
options:
  - Because checks are always wrong
  - Because the scores measure the system, and acting on them, such as holding a booking back, is the customer's decision, written in the eval spec, not a side effect of measuring
  - Because the booking has already been delivered
answer: Because the scores measure the system, and acting on them, such as holding a booking back, is the customer's decision, written in the eval spec, not a side effect of measuring
explanation: >-
  The check sends the request to a planner at once, through the review queue's 4-hour service level for a
  disagreement or 8 hours for a failed check. Module 7 writes down what the customer wants done with a flagged
  booking.
```

```question
id: recap-random-share
prompt: In your own words, why do steps 5.2 and 5.3 both choose requests by the trace id's lowest 64 bits?
answer: >-
  Because the choice is then the same on every run and in every process, so it can be tested and audited, and
  because it lines up with step 4.5's sampler: the requests chosen first are the ones whose traces it keeps by rate,
  so the judged and reviewed requests overlap with the kept traces as much as they can. It is not a promise that
  every one has a trace: step 5.2 judges 32 WhatsApp requests while a 10% rate keeps about 6 of their traces, so the
  review queue shows the request itself, whether or not its trace was kept.
explanation: >-
  The choice is a fair sample only when the bits it reads are random. They are when the SDK makes the trace id,
  and in the rightmost 56 bits when an upstream system sets the W3C random flag. A trace id that arrives from an
  upstream system without that promise may not be random in those bits: step 5.2 explains what to check.
```

## Further reading

- [Langfuse: custom scores](https://langfuse.com/docs/evaluation/evaluation-methods/scores-via-sdk), a score's name, value, trace id and comment
- [Langfuse: annotation queues](https://langfuse.com/docs/evaluation/evaluation-methods/annotation-queues), review queues for domain experts inside Langfuse
- [Langfuse 101, lesson 12](https://github.com/IcodeNet/langfuse-101/tree/main/12-evaluations-scores), [lesson 14](https://github.com/IcodeNet/langfuse-101/tree/main/14-evaluation) and [lesson 16](https://github.com/IcodeNet/langfuse-101/tree/main/16-user-feedback-loop): scores, evaluators and the feedback loop with Langfuse's SDK
- [W3C: Trace Context](https://www.w3.org/TR/trace-context/), the trace id every score names, and [Trace Context Level 2](https://www.w3.org/TR/trace-context-2/), whose random flag says which of its bits are random
- [AI Agents and Evals, step 5.1](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/50/README.md), traces, observations and scores as ideas

**Next:** Module 6 watches the live scores over time: the mix of requests drifting away from the golden set, scores drifting per slice, cost and latency from the spans, and burn-rate alerts with owners. It starts with [step 6.1, input drift](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/60/README.md).
