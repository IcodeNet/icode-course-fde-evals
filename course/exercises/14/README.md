# Cases from production, safely

## Concept

Step 1.2 finds the slices the golden set is missing: WhatsApp requests for the postcode criterion, and any case at all for hazardous goods. Engineers who write those cases by hand write them the way they imagine customers write. Real WhatsApp requests look different: "pallet to le19 8qq tmrw am pls, ring 07700900456". The best source of cases is real traffic.

Real traffic carries people. Customers sign their names, leave phone numbers and email addresses, and send the same request twice. A golden set is copied into repositories, CI logs, pull requests and reports, and read by many more people than the bookings inbox. So a request becomes a candidate case only after the details that identify a person are taken out, copies are removed, and its source is recorded. A planner then labels it, as step 1.2's `labelled_by` records.

[Lesson 14 of LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/14/README.md) redacts secrets in an agent's traces with fixed labels. A golden set needs more than a label: the same person must get the same placeholder in every case, so a case such as "same as yesterday" still makes sense, and copies must still be found after redaction.

## Theory

**What is taken out, and what stays.** The booking reader needs the postcode, the goods and the time; it never needs who asked. So email addresses, UK mobile numbers and the names of contacts from acme-logistics' customer records are replaced. Postcodes and times stay: the metrics in step 1.1 compare them. Keeping only what the eval needs is the data minimisation principle of UK GDPR, [Article 5(1)(c)](https://www.legislation.gov.uk/eur/2016/679/article/5).

**Consistent placeholders.** Each value gets a placeholder numbered by kind in the order it is first met: `[NAME-1]`, `[PHONE-1]`, `[EMAIL-1]`. `seen` keeps the mapping for the whole batch, so Dana Whitfield is `[NAME-1]` on Monday and on Tuesday. Values are matched in a normal form first: an email in lower case, a phone number as its digits with a leading `44` written as `0` (so `+44 7700 900789` and `07700 900 789` are one number), a name in lower case. The mapping itself identifies people, so it is used during the run and never saved with the set.

**Order matters.** Email addresses are replaced before phone numbers, because an address can contain digits that look like a number. Names are matched as whole words, ignoring case, so "Sam Okaforth" is not cut in half.

**Patterns are a net, not a guarantee.** A regular expression finds the shapes it is written for. A name not in the customer records, a landline, a house number next to a postcode, or a number written in words gets through. That is why a person reviews every candidate before it joins the set, and why the set is kept with the same care as the requests it came from: replacing details with placeholders is pseudonymisation, not anonymisation. Every name, number and address in this step is invented; the email addresses use `example.com`, a domain reserved for examples ([RFC 2606](https://www.rfc-editor.org/rfc/rfc2606)).

**Copies.** Customers resend a request, and two copies count twice in the score. Copies rarely match exactly: a double space, a "!" for a ".", the phone number written `07700 900789` once and `+44 7700 900789` the next time. `duplicate_key` works on the redacted text and keeps only what two copies share: lower case, letters, digits, hyphens and brackets, single spaces. Because one person's number gets one placeholder however it is written, their two copies match; because two people get different placeholders, the same words from two customers stay two requests.

**Where it came from.** Each candidate keeps the request id and the date it arrived, and its channel as a tag. An auditor can trace a case to its source, and step 1.4's version history can say which week's traffic a set version added.

## Check questions

```question
id: why-same-placeholder
prompt: Why does the same customer get the same placeholder in every request of the batch?
options:
  - It makes the file smaller
  - Requests refer to each other ("same as yesterday"), and the same placeholder keeps that link without naming the person
  - The metrics compare names
answer: Requests refer to each other ("same as yesterday"), and the same placeholder keeps that link without naming the person
explanation: >-
  Fixed labels such as [redacted] lose who is who. Numbered placeholders keep the structure of the conversation;
  the mapping back to real people is never saved with the set.
```

```question
id: keep-postcode
prompt: Why does redaction keep the postcode?
options:
  - Postcodes are never personal data
  - The metrics compare postcodes, so the case is useless without one, and acme-logistics' postcodes are invented
  - Removing it is too hard
answer: The metrics compare postcodes, so the case is useless without one, and acme-logistics' postcodes are invented
explanation: >-
  Redaction keeps what the eval needs and takes out what it does not. With real data, a full postcode next to a
  house number can point at one home, which is why a person reviews every candidate.
```

```question
id: dedupe-after-redact
prompt: Why is the duplicate key worked out after redaction?
options:
  - So that copies from one person still match, and the key holds no personal details
  - Because redaction is slow
  - Because duplicate keys must be numbers
answer: So that copies from one person still match, and the key holds no personal details
explanation: >-
  One person's number written two ways becomes the same [PHONE-1] after redaction, so spacing and punctuation are
  the only differences left, and the key normalises those away. Two people keep different placeholders, so their
  requests are not merged.
```

```question
id: patterns-not-enough
prompt: In your own words, why does a person still review every candidate after redaction?
answer: >-
  Patterns only find the shapes they are written for. A name missing from the customer records, a landline, an
  address or a number written in words gets through, and only a person reading the case catches it. The planner also
  has to label the expected answer.
explanation: >-
  Automatic redaction lowers the risk; it does not remove it. Module 5 sends live failures through the same review
  before they become cases.
```

## Hands-on

`main.py` holds `Request` and `Candidate`, loaders for `requests.jsonl` (six invented requests from one week) and `contacts.json` (the contacts' names), and the patterns `EMAIL`, `PHONE` and `PLACEHOLDER`. Write three functions, and read `test_main.py` first:

- `redact(text, names, seen)` replaces emails, phone numbers and names with consistent placeholders, updating `seen`.
- `duplicate_key(text)` returns what two copies of one request share.
- `candidates(requests, names)` redacts the batch with one shared `seen`, leaves out copies, and keeps each source.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/14   # this step's folder: 14 is step 1.3
python main.py
```

It prints five candidates from six requests, with no name, number or address left.

## Recap and next

Real requests can now become golden cases without carrying the people who sent them, and copies no longer count twice. **Next:** step 1.4 gives the set a version that changes with its content, and checks it against every prompt so no case leaks into one.
