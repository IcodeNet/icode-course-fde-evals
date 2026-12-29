# Alert rules as tested code

## Concept

**The goal:** every alert is a rule that someone reviewed and a test has run, which tells a named team at most once per quiet period, counted from its last message, links the page that says what to do, and never carries a customer's phone number into a chat channel. **What you build:** `rule_problems`, which names everything wrong with a set of rules at once, `fires`, which says whether one observation breaks a rule, and `evaluate`, which runs the rules over recorded hours and returns the messages they would send. **Why:** an alert rule typed into a dashboard has no review and no test. It fires every hour for one incident until the team mutes it, it tells a team that has never heard of it, or it never fires at all, and nobody finds out until the night it should have.

Steps 6.1 to 6.4 each work out a signal: a mix that moved, a slice that is worse, a slow percentile, a budget burning fast. A signal on its own tells nobody. An **alert** is the rule that turns a signal into a message to a team, and the rules are code in all but name: a wrong one wakes the wrong person or no one. This step writes them as data beside the code, checks them when they are loaded, and tests them on recorded days, the way Module 3 tests the booking reader on its golden set.

## Theory

**Six parts of a rule.** `rules.json` holds acme-logistics' three rules, one per signal. Each `AlertRule` has:

| Part | What it says | In `slow-requests` |
|---|---|---|
| signal, comparison, threshold | which number, and which side of which line is bad | the hour's 95th percentile of latency (step 6.3), above 8,000 ms |
| minimum | the fewest requests the number must rest on | 50 requests in the hour |
| quiet period | after a message, how long the rule stays silent | 240 minutes |
| owner | the team that is told, and that answers for the rule | platform-team |
| runbook | the page that says what to check and do first | an https address |

`quality-fast-burn`, owned by the planning desk, is step 6.4's first rule: its signal, `quality.burn.1h_5m`, is the smaller of the one-hour and the five-minute burn rates, which `load_hours` works out from the two recorded rates, so "above 14.4" means both windows are above, and the page stops as soon as the last five minutes are clean. A rule on the one-hour rate alone would be step 6.4's "long window only" mistake: after the outage of 02:00 to 02:20, the hour still burns at about 16.7 until 03:00, so such a rule stays in alarm for 40 minutes after the outage has ended, firing 9 times against the real rule's once, and the dashboard shows red for a problem already fixed. With this rule's 60-minute quiet period, it still sends one message, at 02:20; with any quiet period under 40 minutes it pages the planning desk again, and with 30 minutes it pages at 02:50. `whatsapp-quality`, owned by the WhatsApp pilot team, is a fast rule of its own, not step 6.2's method: it reads WhatsApp's pass rate over the last 24 hours, about 50 requests, as a point rate, and fires below 85%. It accepts more noise on purpose, to say within a day what step 6.2's weekly check says surely two days later. The recorded hours follow the same WhatsApp drop as step 6.2, which starts on 25 January, so on the 26th the last 24 hours are already all after it: the first reading, 0.76 on 50 requests at 00:00, has a Wilson interval of 62.6% to 85.7%, which reaches above the 85% line, so chance could explain it, so its threshold sits well below WhatsApp's 93% baseline, its quiet period is long, and its runbook starts by reading step 6.2's status. The runbook addresses are on `example.org`, a domain reserved for examples by [RFC 2606](https://www.rfc-editor.org/info/rfc2606/), so they lead nowhere: a team puts its own runbook pages there.

**Checked when loaded.** `AlertRule` uses plain types, so a broken rule still loads, and `rule_problems` names every problem of every rule at once, as step 1.2's loader does for cases: a rule with no owner, or an owner of only spaces, because an alert nobody owns is read by nobody; no runbook, or one that is not an https address, because the person woken at 3 a.m. needs the first steps in front of them, not a search; a minimum below 1 and a quiet period below 1 minute; and a name used twice. `evaluate` refuses to run any rule until every rule passes, so a broken rule cannot hide behind the good ones. Because the rules are a file in the repository, step 3.4's `CODEOWNERS` can name their owners, and a change to a threshold is a reviewed pull request, not a click.

**The minimum count.** A rule fires only on a value worked out on at least `minimum` requests. At 03:00 on 26 January, the 95th percentile of latency is 8,753 ms, above the line, on 20 requests: two slow requests among twenty, at night, and no message. Step 6.2 gives the reasons: a handful of requests is often one piece of evidence, and an alert that is often wrong is soon ignored.

**At most one message per quiet period.** A rule that breaks at 10:00 and stays broken all day fires every hour. Sending a message every hour for one incident is the fastest way to have the rule muted. So after a rule sends a message, it stays quiet for `quiet_minutes`, counted from that message, whether or not it is still firing: one message when the incident starts, then one reminder per quiet period while it lasts. The quiet period belongs to the rule, not to the incident: a second incident that starts within it, after the first has ended, sends no message of its own, so a quiet period is kept shorter than the time a team can leave a new incident unseen. Within one hour, the messages follow the order of the rules, whatever order the observations arrive in, so the same hours always give the same messages. WhatsApp's pass rate is below 85% in all 48 recorded hours; with a quiet period of 12 hours, the WhatsApp team gets four messages, at midnight and midday each day, not 48. Over the 48 hours, the three rules fire 51 times and send six messages.

**Tested on recorded days.** `hours.jsonl` holds 48 recorded hours of the signals, 26 and 27 January 2027, with the burn rates every five minutes through the outage of 02:00 to 02:20 on the 26th, each with its value and the number of requests behind it. The tests run the team's own rules on them and check the exact messages, so a change to a rule shows up as a change in a test, before it reaches anyone's phone. A new rule comes with a recorded hour on which it fires and one on which it does not.

**Nothing personal in a message.** A message goes to a chat channel or a phone, outside the customer's systems, and the best messages carry an example: one of the requests behind the signal. The example is the customer's own text, with their phone numbers and email addresses in it. `evaluate` passes it through `redact_value`, the function of steps 4.4 and 5.3, built on the UK phone pattern that step 1.3 introduced and every redacting step shares, given here unchanged, so a number written as `0044 7700 900123` or `07700-900456`, or a landline, is replaced, and a date such as `05.01.2027 09` is kept. One pattern across the course means one place to fix when a new way of writing a number turns up.

## Check questions

```question
id: quiet-period
prompt: WhatsApp's pass rate stays below 85% for all 48 recorded hours. Why does the WhatsApp team get four messages and not 48?
options:
  - Because after each message the rule stays quiet for its 12-hour quiet period, counted from that message, so it sends at most one message, reminders included, every 12 hours
  - Because the rule fires only at midnight and midday
  - Because 48 is below the minimum count
answer: Because after each message the rule stays quiet for its 12-hour quiet period, counted from that message, so it sends at most one message, reminders included, every 12 hours
explanation: >-
  The rule still fires every hour; the quiet period decides how often it speaks. A message every hour for one
  incident is how an alert gets muted.
```

```question
id: no-owner
prompt: A new rule in rules.json has no owner. What happens, and why?
options:
  - It runs and sends its messages to everyone
  - rule_problems names it, and evaluate runs no rule at all until it is fixed, because an alert nobody owns is read by nobody
  - It is skipped and the others run
answer: rule_problems names it, and evaluate runs no rule at all until it is fixed, because an alert nobody owns is read by nobody
explanation: >-
  Refusing all the rules makes the problem impossible to miss in CI. Skipping only the broken rule would hide a
  missing alert behind the ones that still work.
```

```question
id: minimum-count
prompt: At 03:00 the hour's 95th percentile of latency is 8,753 ms, above the 8,000 ms line, on 20 requests. Why is no message sent?
options:
  - Because the rule's minimum is 50 requests, and the percentile of 20 requests at night rests on two slow ones
  - Because it is night
  - Because 8,753 is close to 8,000
answer: Because the rule's minimum is 50 requests, and the percentile of 20 requests at night rests on two slow ones
explanation: >-
  With 20 values, the 95th percentile is the second slowest of them (step 6.3). A message about two requests at
  3 a.m. would be wrong most nights.
```

```question
id: why-redact
prompt: In your own words, why does evaluate redact the example request with the same function as steps 4.4 and 5.3, on step 1.3's phone pattern?
answer: >-
  Because the message leaves the customer's systems, into a chat channel or onto a phone, and the example is the
  customer's own text with their phone number and email address in it. Using one pattern everywhere means every
  place that redacts catches the same forms of a UK number, keeps dates, and is fixed in one place when a new form
  turns up.
explanation: >-
  Step 4.4 keeps personal data out of exported traces; an alert is one more export. A message with an example and no
  phone number is as useful to the person on call.
```

## Hands-on

`main.py` holds the `AlertRule`, `Observation` and `Notification` models, `load_rules`, `load_hours` (which adds the two-window burn signal), the `BURN_` signal names, and step 5.3's `PHONE`, `EMAIL`, `uk_phone`, `replace_phones` and `redact_value`, unchanged. Write three functions, and read `test_main.py` first:

- `rule_problems(rules)` names every problem of every rule, in order.
- `fires(rule, observation)` says whether one observation breaks one rule.
- `evaluate(rules, hours)` refuses an observation time with no time zone, runs the rules over the hours, with the quiet period, and returns the messages, each with its runbook and a redacted example.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/68   # this step's folder: 68 is step 6.5
python main.py
```

It checks the team's three rules, runs them on the 48 recorded hours, and prints the six messages, each with its owner, runbook and example.

## Recap and next

Every alert is now a rule with a threshold, a minimum count, a quiet period, an owner and a runbook, checked when it is loaded and tested on recorded hours, and its messages carry no customer's contact details. **Next:** the recap of Module 6 goes back over the four signals and the rules that watch them.
