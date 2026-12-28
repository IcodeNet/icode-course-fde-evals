# Input drift: the mix of requests

## Concept

**The goal:** know when the requests reaching the booking reader no longer look like the requests it was measured on. **What you build:** `psi`, one number for how far this week's mix of slices has moved from a reference mix, `level`, which turns that number into words, and `drift`, a weekly report that also names every slice that is new or gone. **Why:** every score in this course is a score on some requests. When the mix moves, the score describes traffic that no longer exists.

Module 5 scores live traffic every day, and the gate of Module 3 measures the golden set before every release. Both scores are evidence only while the requests look like the ones measured. Step 0.2 found the gap the first time: 14.5% of a week's requests came by WhatsApp, and the golden set had not one WhatsApp case. Module 1 fixed that once, by hand. Nothing yet says when it happens again: when WhatsApp keeps growing, when a new channel opens, or when a quiet channel goes silent. That is **input drift**: the inputs moving, whether or not the system's answers get worse.

## Theory

**A mix of slices.** A **slice**, from step 1.2, is all the requests with one tag; here the tag is the channel. A **mix** is the count of requests in each slice, and a slice's **share** is its count divided by the total. `mixes.json` holds four invented mixes: the golden set's 48 cases, last month's 60,000 requests (from step 5.1's scores, which cover every request, not from the traces, which step 4.5's sampler thins), this week's 2,400 and a quiet week's 600.

| Slice | Golden set | Last month | This week |
|---|---|---|---|
| email | 54.2% | 62.0% | 53.8% |
| portal | 33.3% | 35.0% | 30.8% |
| whatsapp | 12.5% | 3.0% | 14.5% |
| phone | 0% | 0% | 1.0% |

**Two references, two questions.** Against **the golden set**, drift asks: does the gate still measure the traffic we have? Against **last month**, it asks: has the traffic changed, so the live scores of Module 5 now describe a different mix? A team watches both. This week, WhatsApp has nearly five times last month's share, while the golden set already gives it 12.5%; and phone, a channel that opened this week, has no golden case at all.

**One number: the population stability index.** Looking at every share by eye works for four slices and not for forty. The **population stability index** (PSI), from credit scoring, where it checks whether today's applicants look like the ones a model was built on, adds up how far each slice has moved:

`PSI = sum over the slices of (week share − reference share) × ln(week share ÷ reference share)`

`ln` is the natural logarithm. A worked example: a reference of 60% email and 40% portal, and a week of 40% email and 60% portal. Email gives (0.4 − 0.6) × ln(0.4 ÷ 0.6) = (−0.2) × (−0.405) = 0.081; portal gives (0.6 − 0.4) × ln(0.6 ÷ 0.4) = 0.2 × 0.405 = 0.081; the index is 0.162. Three things make it a good drift number. Each term is zero or more, because the change and the logarithm always have the same sign, so slices that move in opposite directions never cancel out. Swapping the two mixes gives the same index. And the logarithm weighs a slice by how much it changed relative to its size, so a slice going from 3% to 11% counts about ten times more than one going from 62% to 54%, though both moved by 8 points.

**Reading the number.** The usual rules of thumb, from credit scoring, are below 0.10 "little shift" and above 0.25 "significant shift, action required", as [Yurdakul's study of the index's statistical properties](https://scholarworks.wmich.edu/dissertations/3208/) records them; `level` calls the band between them, both ends included, a moderate shift. The same study points out that these thresholds were never derived from error rates: they are conventions. The planners treat a moderate shift against last month as a reason to look, and any shift against the golden set as a reason to check its coverage (step 1.2).

**A slice with no requests.** The logarithm of 0 does not exist, and a share of 0 in the reference makes the ratio a division by zero. A slice new this week (phone) has a reference share of 0; a slice gone this week has a week share of 0. So `psi` raises every share below `FLOOR`, 1 in 10,000, to the floor first, on both sides. This is a convention too: a different floor gives a different index for the new slice. With this floor, phone adds (0.0096 − 0.0001) × ln(96), about 0.04, to this week's index against last month. That is why `drift` lists new and gone slices by name as well: a new channel with 1% of the traffic and no golden case barely moves the index, and it is exactly what the gate cannot see. Against the golden set, this week's index is 0.048, "little shift", and phone is still named as new. Leaving a new slice out of the index, or out of the list, hides it twice.

**Too few requests.** In a quiet week, the week between Christmas and the new year in `mixes.json` with 600 requests, shares move by chance alone. So `drift` gives no index for a week with fewer than `MIN_REQUESTS`, 1,000 requests, a number agreed with the planners: at 1,000 requests, a slice whose true share is 3% shows a share within about one point of it in 95 weeks out of 100. The rows, and the new and gone slices, are still reported: a new kind of request is news however quiet the week.

**What drift does not say.** Input drift says the requests moved, not that the answers got worse. WhatsApp requests may be read as well as email ones, or worse. Step 6.2 watches the scores themselves, slice by slice.

## Check questions

```question
id: why-not-just-shares
prompt: Why does the index weigh each slice's change by a logarithm of its ratio, instead of adding up the changes in points?
options:
  - Because the logarithm makes the index smaller
  - Because a small slice that grows several times over matters more than a big slice that moves by the same number of points, and changes in opposite directions must not cancel out
  - Because points cannot be added up
answer: Because a small slice that grows several times over matters more than a big slice that moves by the same number of points, and changes in opposite directions must not cancel out
explanation: >-
  WhatsApp at 3% becoming 14.5% means the system now meets far more of a kind of request it saw rarely. Each term,
  the change times the log of the ratio, is zero or more, so a slice that falls cannot hide one that rises.
```

```question
id: why-floor
prompt: Phone has no requests last month and 23 this week. What would psi do without the floor?
options:
  - Leave phone out, which is fine because it is small
  - Divide by zero, or take the logarithm of zero, because phone's share last month is 0
  - Give an index of 0
answer: Divide by zero, or take the logarithm of zero, because phone's share last month is 0
explanation: >-
  The ratio of shares has 0 below the line. The floor of 1 in 10,000 makes the term finite, and drift lists phone as
  new by name, because a floored term is a convention, not a measurement.
```

```question
id: quiet-week
prompt: The quiet week has 600 requests, and WhatsApp's share looks the same as last month's. What does drift report?
options:
  - A little shift, because the shares are close
  - No index, because 600 is below the 1,000 requests a week needs, with the rows and any new or gone slices still listed
  - An error
answer: No index, because 600 is below the 1,000 requests a week needs, with the rows and any new or gone slices still listed
explanation: >-
  With few requests, the shares move by chance, so an index would raise or calm the alarm on noise. A new slice is
  still worth naming in a quiet week.
```

```question
id: two-references
prompt: In your own words, why compare this week with both the golden set and last month?
answer: >-
  Against the golden set, drift says whether the gate still measures the traffic the system meets, so whether its
  pass rate is still evidence. Against last month, it says whether the traffic itself has changed, so whether the
  live scores of Module 5 now describe a different mix. This week the golden set covers WhatsApp but not phone,
  while last month had little WhatsApp: the two answers differ.
explanation: >-
  A golden set fixed at one version and a month of live traffic are different references, and each one answers a
  different question for a different owner: the set's owners, and the team that watches live quality.
```

## Hands-on

`main.py` holds `FLOOR`, `LITTLE`, `SIGNIFICANT`, `MIN_REQUESTS`, the `Row` and `Drift` models, `load_mixes` and `shares`. Write three functions, and read `test_main.py` first:

- `psi(reference, week)` works out the population stability index over every slice of either mix, with the floor.
- `level(index)` turns the index into "little shift", "moderate shift" or "significant shift".
- `drift(reference, week, minimum)` builds the weekly report: the rows, the index when the week is big enough, and the new and gone slices.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/60   # this step's folder: 60 is step 6.1
python main.py
```

It compares this week and the quiet week with the golden set and with last month, and prints each slice's share, the index and its level, and the new and gone slices.

## Recap and next

The mix of requests is now measured every week against the golden set and last month, with new and gone slices named. **Next:** step 6.2 watches the scores themselves: a rolling pass rate per slice, with an alert only when the evidence says it is worse than the baseline.
