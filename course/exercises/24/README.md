# The judge's own regression set

## Concept

Step 2.2 accepts the judge on email and portal notes, by its agreement with the planners. That decision is about one judge: one rubric, one model. The rubric is in the team's hands and has a version. The model is not. The request names an alias, `claude-haiku-5-5`, and the provider can move that alias to a newer snapshot on its own schedule. Nothing in acme-logistics' code changes, and the judge behind every score is different.

[AI Agents and Evals, step 4.2](https://github.com/IcodeNet/icode-course-agents-evals/blob/main/course/exercises/41/README.md) advises measuring agreement again whenever the rubric, the judge model or the traffic changes. This step does the part a production team needs: notice the provider's change from the replies themselves, replay the planners' labelled sample through the new judge, and refuse it on any slice where it got worse, even when its overall agreement looks better.

## Theory

**Noticing.** Step 2.1 records the model each reply names. The judge was accepted with snapshot `claude-haiku-5-5-20261201`, now pinned in settings. When a reply names anything else, `model_alert` raises a line for the team: the judge has changed, and its verdicts should not count until it has been checked. Pinning a snapshot in the request is the other half: where a provider offers dated snapshots, naming one in the request means the model changes only when the team chooses. An alias is still common, because it is how a team gets fixes; the alert is what makes the alias safe to use.

**The judge's own regression set.** The email and portal rows of step 2.2's sample, the slices where the judge is accepted, are frozen (renumbered FZ-001 to FZ-150): their notes and the planners' marks do not change. The WhatsApp and hazardous-goods rows are left out by the same rule: the judge does not count on those slices, so there is no accepted judgement for a new judge to keep. It is to the judge what the golden set is to the booking reader. Whenever the judge might have changed, the whole frozen sample is replayed through it (in this step, the replays are recorded in `old.jsonl` and `new.jsonl`), and step 2.2's rule is applied to each slice again.

**Overall agreement is the wrong test.** The new snapshot is less harsh: it stops failing good notes. Its overall agreement with the planners goes up, from 144 of 150 to 145 of 149. It also passes 4 of the 40 email notes the planners failed, where the old judge passed 1. By step 2.2's rule, email was accepted and is not any more. A team that upgrades on overall agreement ships a gate that lets more bad notes through.

**A regression is "accepted before, not accepted now".** For every slice the old judge was accepted on, the new one must still be accepted, by the same rule, on the same frozen sample. A slice the new run has no failed notes for cannot show it is safe, so it counts as a regression too. A slice the old judge was never accepted on is not a regression: it was never counted, so no score changes. A team that keeps such slices in its frozen sample, to see whether a new judge earns a place there, reads them as possible new acceptances, not as regressions.

**What happens next.** Until the regressions are fixed, the team either pins the old snapshot or stops counting the judge on the regressed slices and sends those notes to planners. The decision goes into the change record that Module 7 keeps with the customer.

## Check questions

```question
id: alias-changes
prompt: acme-logistics changes no code, and the judge's verdicts change. What is the most likely cause, and how does this step catch it?
options:
  - The golden set changed; the hash in step 1.4 catches it
  - The provider moved the model alias to a new snapshot; the model named in each reply no longer matches the pinned snapshot
  - The rubric changed; its version catches it
answer: The provider moved the model alias to a new snapshot; the model named in each reply no longer matches the pinned snapshot
explanation: >-
  The set and the rubric are versioned by the team. The model behind an alias is changed by the provider, and the
  reply's model field is how the team finds out.
```

```question
id: overall-up
prompt: The new judge agrees with the planners on 97.3% of notes, up from 96.0%. Why is it refused on email?
options:
  - Because any change to the judge is refused
  - Because on email it passes 4 of 40 notes the planners failed, up from 1, and step 2.2's rule no longer accepts it there
  - Because it gave one no verdict
answer: Because on email it passes 4 of 40 notes the planners failed, up from 1, and step 2.2's rule no longer accepts it there
explanation: >-
  Its gain comes from fewer harsh fails, which matter least. Its loss is more lenient passes, which matter most.
  Overall agreement adds the two together and hides the trade.
```

```question
id: not-a-regression
prompt: Another team keeps an SMS slice in its frozen sample, where the old judge was never accepted. The new judge is worse there too. Is that a regression?
options:
  - Yes, because it got worse
  - No, because the judge never counted on that slice, so no score changes; it is still not accepted there
answer: No, because the judge never counted on that slice, so no score changes; it is still not accepted there
explanation: >-
  A regression is a slice where the judge's verdicts counted before and should not now. On a slice where it was
  never accepted, people mark the notes either way.
```

```question
id: why-frozen
prompt: In your own words, why is the labelled sample frozen rather than refreshed with new notes each time the judge is checked?
answer: >-
  A frozen sample makes the old and the new judge sit the same exam, so a difference in their verdicts comes from
  the judge, not from different notes. New labelled notes are added as a new version of the sample, as step 1.4 does
  for the golden set.
explanation: >-
  The judge's regression set follows the same rules as the system's golden set: fixed content, a version, and
  comparisons only on one version.
```

## Hands-on

`main.py` holds `Labelled` and `Run`, `load`, the pinned snapshot, step 2.2's rule as `accepted`, and `agreement`, the one overall number. Write three functions, and read `test_main.py` first:

- `model_alert(runs)` returns a line when any reply came from a model other than the pinned snapshot.
- `lenient_by_slice(runs, frozen)` counts lenient passes out of the planners' failed notes, slice by slice.
- `regressions(old, new)` names every slice accepted with the old judge and not with the new one.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/24   # this step's folder: 24 is step 2.3
python main.py
```

It raises the model alert, shows the new judge's higher overall agreement, and names the email slice as a regression.

## Recap and next

A change to the judge, even one made by the provider, is now noticed and checked on a frozen sample, slice by slice, before its verdicts count. **Next:** step 2.4 makes the judge affordable: code checks first, a cache, and a budget checked before every call.
