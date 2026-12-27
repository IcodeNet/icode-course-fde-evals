# Recap: what we learned

Module 0 sets the goal of the course and shows the problem it solves: a system can score well and still not be shown to work, because the score describes another version, cases the system has already seen, a judge nobody checked, or traffic that is not the traffic it will meet. This recap goes back over each step: the problem, our approach, and what a team does at work.

There is no hands-on in this step. `notes.md` is yours to fill in.

## What each step solved

### 0.1 · Start here: the goal, the terms and the path

- **The problem.** A customer says what "it works" means in their own words ("accurate", "nearly every time", "faster than the team"), and no test can check those words. The terms for what comes next (golden set, check, judge, gate, trace, live score, drift, alert, eval spec) are easy to mix up.
- **Our approach.** One table of terms with an example of each, and how they differ: a check marks one answer, a golden set is the cases, a criterion is the bar and its owner; a check is code, a judge is a model that is checked first; a gate runs before release, live scores after. A criterion is ready when it names a metric, a versioned golden set and its number of cases, a bar and an owner, and when its bar makes sense for that many cases, counted exactly in whole cases.
- **In production?** Yes. The engineer writes the criteria with the customer before building, not after, and keeps them in a file both sides can read. A bar that allows no failures is fine when the customer means "never": then it is written as 1, and it usually goes with a rule in code, such as "legal documents always go to a planner", rather than with a model.

### 0.2 · A score that is not evidence yet

- **The problem.** The team reports 92%. It was measured on another commit, two of its twelve cases are examples in the prompt, its judge passed two replies a planner failed, and two live slices, WhatsApp (14.5%) and hazardous goods (4.3%), have no golden case.
- **Our approach.** Read the files behind the number: find golden cases that are also prompt examples after normalising the text, find the judge's lenient passes where a person has labelled the reply, and find live slices above a minimum share that no golden case covers. Report each finding with the module that fixes it.
- **In production?** Yes, and automatically. A regression gate runs the eval on the commit being released (Module 3), a golden set is checked against every prompt version (Module 1), a judge is checked against the customer's experts before its marks count (Module 2), and the mix of live traffic is compared with the golden set every day (Modules 5 and 6).

## Check questions

```question
id: recap-four-parts
prompt: Which criterion is ready to become an eval?
options:
  - '"The booking reader is accurate", owned by the Head of Operations'
  - '"The postcode equals the expected one on at least 98% of the 120 cases of bookings-golden@v1", owned by the Head of Operations'
  - '"The postcode equals the expected one on at least 98% of the golden set"'
answer: '"The postcode equals the expected one on at least 98% of the 120 cases of bookings-golden@v1", owned by the Head of Operations'
explanation: >-
  It names a metric, a versioned golden set and its number of cases, a bar that allows two failures on 120 cases,
  and an owner. The first has no metric, set or bar; the third has no version, no number of cases and no owner.
```

```question
id: recap-fix-the-leak
prompt: Two golden cases are also examples in the prompt. What is the right fix?
options:
  - Delete the two cases from the golden set and say nothing
  - Keep the cases, choose other examples for the prompt or move the two cases out of the golden set, publish a new set version, and say which version each score was measured on
  - Keep everything, because the cases are good ones
answer: Keep the cases, choose other examples for the prompt or move the two cases out of the golden set, publish a new set version, and say which version each score was measured on
explanation: >-
  The prompt and the golden set must not share cases, and either side can change. Whichever changes, the golden set's
  version records it, so a score on v1 is never compared with a score on v2 as if they were the same exam.
```

```question
id: recap-score-limits
prompt: In your own words, what does a score on a golden set prove, and what does it not?
answer: >-
  It proves how one version of the system did on those cases, as marked by those checks or that judge. It does not
  prove how another version does, how the system does on kinds of request the set lacks, or that a judge's marks are
  right unless the judge has been checked against people.
explanation: >-
  Every finding in step 0.2 is one of those limits. The course removes them one by one: a gate on every commit, sets
  that cover the live slices, a checked judge, and live scores after release.
```

## Further reading

- [Python tutorial: floating-point arithmetic, its issues and limitations](https://docs.python.org/3/tutorial/floatingpoint.html), why `10 * (1 - 0.9)` is not 1
- [Python: the fractions module](https://docs.python.org/3/library/fractions.html), exact arithmetic with rational numbers
- [AI Agents and Evals, step 3.1: golden sets and checks](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/30/README.md), the ideas this course builds on
- [Anthropic: define success criteria and build evaluations](https://platform.claude.com/docs/en/test-and-evaluate/develop-tests), a provider's own guide to writing criteria that tests can check

**Next:** Module 1 turns the customer's criteria into golden sets: a case schema with slices, cases taken safely from production, a version for every change, and a size that the bar needs.
