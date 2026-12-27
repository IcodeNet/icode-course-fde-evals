# How many cases: an interval, not a point

## Concept

Step 1.4 makes every score comparable: the same cases, the same version. One question is left: how much does a score show? acme-logistics' postcode criterion has a bar of 98%, and the reader passes 118 of 120 cases: 98.3%. Step 0.1's count says the bar is met, because 120 cases at 98% allow two failures. But 120 cases are a sample of the requests the reader will meet. Another 120 requests of the same kinds could give 115 or 120. Is the reader's true rate at least 98%?

This step answers with an **interval**: the range of true pass rates that fit the result. If the whole range is above the bar, the result shows the bar is met; if the whole range is below, it shows the bar is not met; if it reaches both sides, the result does not show either, and that is what the report says. [AI Agents and Evals, step 3.3](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/32/README.md) warns that small sets are noisy; this step puts a number on how noisy.

## Theory

**A pass rate is an estimate.** Each case passes or fails, and the cases stand for many more requests than the set holds. The measured rate p = passed / cases is the best single guess at the true rate, and the guess is rougher the fewer cases there are. A **95% confidence interval** is built so that, over many sets, 95% of the intervals built this way contain the true rate. It is not "a 95% chance the reader is good": the true rate is fixed, and the interval is what varies from set to set.

**Why not the textbook formula.** The simplest interval is p ± z × √(p(1 − p) / n), with z = 1.96 for 95%. It fails exactly where evals live: near 100%. On a perfect run p(1 − p) is 0, so the interval is the single point 100%, claiming certainty from ten cases. **Wilson's score interval** does not:

```text
centre = (p + z²/(2n)) / (1 + z²/n)
half   = z / (1 + z²/n) × √( p(1 − p)/n + z²/(4n²) )
interval = centre − half  to  centre + half
```

On a perfect run of n cases its lower end is n / (n + z²): 72% for 10 cases, 94% for 60. Newcombe's 1998 comparison of seven methods for one proportion recommends it over the simple formula, and its worked examples are this step's tests (Newcombe, R. G. (1998), "Two-sided confidence intervals for the single proportion: comparison of seven methods", *Statistics in Medicine* 17(8), 857–872, DOI `10.1002/(SICI)1097-0258(19980430)17:8<857::AID-SIM777>3.0.CO;2-E`) ([background: binomial proportion confidence intervals](https://en.wikipedia.org/wiki/Binomial_proportion_confidence_interval#Wilson_score_interval)).

**Three answers, not two.**

| Result | Interval | Against its bar |
|---|---|---|
| 118 of 120, bar 98% | 94.1% to 99.5% | Not shown: it reaches below the bar |
| 497 of 500, bar 98% | 98.3% to 99.8% | Met |
| 7 of 12, bar 90% | 32.0% to 80.7% | Not met |

"Not shown" is an honest result, and the fix is more cases, not a lower bar. Module 3 uses the same idea for comparing a change with the baseline, and Module 7 puts intervals into the customer's acceptance report.

**How many cases a bar needs.** The best possible result is a perfect run, and even that only shows the bar once n / (n + z²) reaches it. For a 98% bar that is 189 cases with no failures; for 99%, 381. `cases_needed` counts up until a perfect run is met. A bar of 1 ("never fails") is never shown by any sample. Step 0.1 writes such criteria as rules in code that the cases check, such as "legal documents always go to a planner", and the eval spec in Module 7 says so.

## Check questions

```question
id: interval-meaning
prompt: A run's 95% interval is 91% to 97%. Which statement is right?
options:
  - There is a 95% chance that the true pass rate is between 91% and 97%
  - Intervals built this way contain the true pass rate for 95% of sets, and this one fits true rates from 91% to 97%
  - 95% of the cases passed
answer: Intervals built this way contain the true pass rate for 95% of sets, and this one fits true rates from 91% to 97%
explanation: >-
  The true rate is fixed; the interval changes with the sample. The 95% describes the method, not a probability
  about this one interval. In a report, "the result fits a true rate between 91% and 97%" is a fair plain reading.
```

```question
id: perfect-run
prompt: The reader passes 10 of 10 cases. What does the simple formula p ± 1.96 × √(p(1 − p)/n) say, and why is it wrong?
options:
  - 100% to 100%, which claims certainty from ten cases
  - 72% to 100%, which is right
  - 0% to 100%, which says nothing
answer: 100% to 100%, which claims certainty from ten cases
explanation: >-
  With p = 1, p(1 − p) is 0 and the interval has no width. Wilson's interval gives about 72% to 100%: ten perfect
  cases fit a reader that fails one request in four.
```

```question
id: not-shown-fix
prompt: The postcode criterion scores 118 of 120 against a bar of 98%, and the verdict is "not shown". What is the right next step?
options:
  - Lower the bar to 94%, the interval's lower end
  - Report it as met, because 98.3% is above 98%
  - Add cases, labelled by planners, until the interval is on one side of the bar, and report "not shown" until then
answer: Add cases, labelled by planners, until the interval is on one side of the bar, and report "not shown" until then
explanation: >-
  The bar is the customer's; changing it to fit a result is the reverse of evidence. More cases narrow the interval.
  With no failures, 189 cases show 98%.
```

```question
id: bar-of-one
prompt: In your own words, why can no number of cases show that a criterion with a bar of 1 is met?
answer: >-
  However many cases pass, the true rate could still be a little below 100%, so the interval's lower end never
  reaches 1. "Never" is held by a rule in code and by every case passing, not by a measured rate.
explanation: >-
  That is why step 0.1 keeps "never" criteria such as legal documents as rules, and the eval checks that every case
  follows the rule.
```

## Hands-on

`main.py` holds `Z95` and `RESULTS`, acme-logistics' latest four results. Write three functions, and read `test_main.py` first:

- `wilson(passed, cases, z)` returns Wilson's interval, clipped to 0 and 1, and refuses a result that cannot happen.
- `verdict(passed, cases, bar, z)` returns `"met"`, `"not met"` or `"not shown"`.
- `cases_needed(bar, z, limit)` returns the fewest cases for which a perfect run is met, or `None`.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/18   # this step's folder: 18 is step 1.5
python main.py
```

It prints each criterion's interval and verdict, then how many cases each bar needs.

## Recap and next

A score is now reported as the range it shows, with three honest verdicts, and a golden set can be sized for its bar. **Next:** the recap of Module 1. Then Module 2 marks what code cannot, with an LLM judge checked against the planners.
