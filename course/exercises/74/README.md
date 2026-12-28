# Change control

## Concept

**The goal of this step:** let the eval spec change after it is signed, without either side ever being surprised by what the numbers now mean. **What you build:** `change_problems`, which checks a change request, `apply_change`, which turns an approved request into the next version of the spec with its decision recorded, and `spec_notice`, the line every report opens with to say which version it measured. **Why:** the spec of step 7.1 is signed in February, and by March the provider retires the model snapshot, the judge's regression set (step 2.3) catches the new snapshot passing notes the planners fail, and a criterion that was not met tempts someone to lower its bar. Each of those changes what a pass rate means. Made quietly, they turn last month's report into a comparison of two different things.

Step 7.2's acceptance report says C2 is not shown on 190 cases and C6 is not met. Both lead to a change: more cases for C2, and, the supplier hopes, a lower bar for C6. Step 3.4 already decides, inside the repository, who may move a bar: `CODEOWNERS` names the owners of `/golden/` and `/gate/`, and a bar never changes in the same pull request as the code it judges. This step does the same between the two companies, in the spec itself.

## Theory

**Four kinds of change.** `changes.json` holds acme-logistics' requests after version 1 was signed, in the order they were decided. Each `ChangeRequest` has an id, a kind, what it changes, a reason, the written approvals and the day it takes effect.

| Kind | What it changes | Who must approve |
|---|---|---|
| bar | one criterion's bar | that criterion's two owners |
| set | one criterion's golden set version and its number of cases | that criterion's two owners |
| model | the system's pinned model | the spec's two signatories |
| judge | the judge's pinned snapshot or rubric, and the slices where it is accepted | the spec's two signatories |

A bar or a set touches one criterion, so its two owners, one at the customer and one at the supplier (step 7.1), decide. The model and the judge touch every criterion, so the two signatories decide. `change_problems` requires an approval from each of the two, compared without case and spaces at the ends as step 7.1 compares owners: two approvals from the customer's side are still not the supplier's.

**What happens to each request.**

- **CHG-001** lowers C6's bar from 90% to 85%, approved by the supplier's lead engineer alone. It is refused: "CHG-001 is not approved by Bookings team lead, acme-logistics". A lower bar is never something the supplier grants itself. The customer may agree to it, for a reason it writes down, but the request needs its owner's approval like any other.
- **CHG-002** moves C2 to `bookings-golden@v4`, with 240 cases, 50 of them new postcode cases from step 5.4's loop. Both of C2's owners approve, and `change_problems` checks the new version against the registry, as step 7.1 does: it exists, and it holds 240 cases for C2.
- **CHG-003** pins the new model snapshot, approved by both signatories after the gate passes on it.
- **CHG-004** moves the judge to the new snapshot, with `accepted_slices` of `channel:portal` only, because step 2.3 found it more lenient on email. A new judge is a new instrument: it is accepted slice by slice again, and never inherits the old judge's slices. A judge change without `accepted_slices` is refused.

A model change with no model name, or a name of only spaces, is refused. So is a judge change whose model or rubric is given but empty or only spaces, and a request with no reason, or a reason of only spaces: the history must say why, for the person who reads it in a year.

**A new version, never an edit.** `apply_change` refuses a request with problems, and otherwise returns a copy of the spec with its version one higher, the change made, and a `Decision` appended to `history`: the version it made, the request's id and kind, a summary such as "C2 bookings-golden@v3 (190 cases) to bookings-golden@v4 (240 cases)", the request's reason, who approved it and when it took effect. The spec it was given is not changed. The history keeps every decision, so the spec explains its own past: version 4 says what versions 2, 3 and 4 changed. An empty history is left out of the spec's content, so version 1, which has none, keeps the SHA-256 it was signed with in step 7.1; `spec_hash` is given here and a test checks it. Each new version gets a new SHA-256, and the statement of work's clause names the new version, so step 7.1's `sow_problems` agrees again only once the contract is updated.

**Every report says which spec it measured.** A report from February measured version 1; read in March, its bars and sets are not the ones in force. The mistake is not measuring against an old version, which is sometimes the point, such as comparing with last quarter. The mistake is a report that does not say so. `spec_notice` writes the line a report opens with: "Measured against eval spec booking-reader-spec version 4, the version in force", or, for an older version, which version is in force, since when, and which changes came after the one measured: "…not the version in force: version 4 has been in force since 2027-03-10, after CHG-003, CHG-004. This report does not measure its bars and sets." A version below 1 or above the current one never existed, and is an error. Step 7.2's acceptance report and step 7.4's weekly report each name the spec version they measured in their first lines.

**In the repository.** The spec is a file, so a change request is a pull request that changes it, and step 3.4's `CODEOWNERS` can list both owners' teams for it. The decision record is what the pull request cannot hold: the approvals of people at another company, which may not have accounts on the supplier's GitHub. Here they are in the spec's own history, signed outside and recorded inside.

## Check questions

```question
id: lower-bar
prompt: CHG-001 lowers C6's bar after C6 is not met, approved by the supplier's lead engineer. Why is it refused?
options:
  - Because a bar is changed only with the approval of both of its criterion's owners, and the customer's owner has not approved it
  - Because a bar can never be lowered
  - Because C6 has too few cases
answer: Because a bar is changed only with the approval of both of its criterion's owners, and the customer's owner has not approved it
explanation: >-
  A bar can be lowered, for a reason both sides accept. What can never happen is the supplier lowering the bar it
  is measured against on its own.
```

```question
id: judge-slices
prompt: CHG-004 moves the judge to a new model snapshot. Why must the request list the slices where the new judge is accepted, instead of keeping the old judge's list?
options:
  - Because a new snapshot can mark differently, as step 2.3 shows on email, so each slice is accepted again from its regression set, and a slice the new judge has not earned goes to planners
  - Because the old list is deleted when the model changes
  - Because the schema requires the field
answer: Because a new snapshot can mark differently, as step 2.3 shows on email, so each slice is accepted again from its regression set, and a slice the new judge has not earned goes to planners
explanation: >-
  The old judge's acceptance was evidence about the old judge. Keeping it would count the new judge's marks on a
  slice where nobody has checked them.
```

```question
id: old-version
prompt: A report measured against version 2 is read after version 4 is in force. What does its first line say?
options:
  - That it measured version 2, not the version in force; that version 4 has been in force since 2027-03-10, after CHG-003 and CHG-004; and that it does not measure version 4's bars and sets
  - Nothing, because a report is about the run, not the spec
  - That version 2 is in force
answer: That it measured version 2, not the version in force; that version 4 has been in force since 2027-03-10, after CHG-003 and CHG-004; and that it does not measure version 4's bars and sets
explanation: >-
  Measuring against an old version is sometimes what you want. A report that does not say so is the mistake.
```

```question
id: why-history
prompt: In your own words, why does the spec keep every decision in its history instead of keeping only its latest version?
answer: >-
  So that anyone can see why a bar, a set, the model or the judge is what it is, who agreed and when, and can
  read an old report against the version it measured. Without the history, a number from last quarter cannot be
  compared with today's, because nobody knows what changed in between.
explanation: >-
  The history is the audit trail of the promise. Each version's hash in the statement of work ties the contract
  to one point in it.
```

## Hands-on

`main.py` holds step 7.1's models, with `history` and `Decision` added to `EvalSpec`, the `Approval` and `ChangeRequest` models, `load_changes`, `same_person` and `approvers`, which says who must approve each kind of change. Beside it are `spec.json` (version 1, as step 7.1 signs it), `sets.json` and `changes.json`. Write three functions, and read `test_main.py` first:

- `change_problems(change, spec, sets)` names everything that stops a change, in the order of its docstring.
- `apply_change(spec, change, sets)` returns the next version, with the change made and its decision recorded.
- `spec_notice(measured, current)` writes the line that says which version a report measured.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/74   # this step's folder: 74 is step 7.3
python main.py
```

It applies the four requests in order: CHG-001 is refused, the other three make versions 2, 3 and 4, and it prints the notice for a report that measured version 2.

## Recap and next

Every change to the spec is now a request with a reason and both owners' approval, applied as a new version with its decision in the history, and every report says which version it measured. **Next:** step 7.4 turns Module 6's live scores into service levels for quality after go-live, with a weekly report and what happens when a level is missed.
