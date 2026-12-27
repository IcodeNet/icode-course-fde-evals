# A versioned set, checked against every prompt

## Concept

Step 1.3 adds real requests to the golden set, and the set keeps changing: planners fix a label, engineers add the WhatsApp cases, a case that leaked into a prompt is moved out. Every change changes the exam. A score of 3 of 4 last week and 4 of 4 today means nothing if the cases are not the same cases, and step 0.2 shows a second danger: a case that is also a worked example in the prompt.

So the set gets a **version** that changes whenever its content changes, every score records the version it was measured on, and two scores are compared only when they share it. And every version of the set is checked against every version of the prompt.

## Theory

**A name and a fingerprint.** People name versions: `bookings-golden@v1`, `@v2`. Names are chosen by hand, so someone can edit a case and forget to change the name. A **content hash** cannot be forgotten: it is computed from the cases themselves, and any change to any case changes it. A score records both, and the pair is checked.

**Hash the content, not the file.** Moving two lines in the file, reformatting it, or writing a case's keys in another order changes no case, and must not change the version. So the hash is computed on a canonical form: the cases sorted by id, each written by `json.dumps` with sorted keys and no extra spaces, and non-ASCII text kept as written (`ensure_ascii=False`), joined with newlines and encoded as UTF-8 ([Python: json.dumps](https://docs.python.org/3/library/json.html#json.dumps)). SHA-256 of those bytes ([Python: hashlib](https://docs.python.org/3/library/hashlib.html)) is the fingerprint; its first 12 hex characters are plenty to tell versions apart in a report, as git does with short commit ids.

**Two kinds of mismatch.** When two scores name different versions, they were measured on different exams: compare each with a baseline on its own version instead. When they name the same version but have different hashes, someone edited the set without a new name. That is worse, because it looks comparable, and the right answer is to give the edited set a new version. `compare` refuses both with a reason, rather than returning a number that means nothing.

**A changelog.** Each version's entry says what changed and why: "v2: 12 WhatsApp cases from the week of 4 January, labelled by planners; BR-003 moved out of the prompt". The hash proves that something changed; the changelog says what, for the customer and for reviewers. Module 3 stores the baseline with its version and hash, and Module 7 puts the version into the eval spec.

**Leaks across prompt versions.** The prompt has versions too, and every new one is a chance for a golden case to become a worked example. Step 0.2 checks one prompt; here every set version is checked against every prompt version, after `normalise` folds case, punctuation and spacing. A leak names the case and the prompt version, so whoever edits either side can fix it. Duplicate ids never reach this check, because step 1.2's loader refuses them, and texts are compared after `normalise` only: two texts that look the same but use different Unicode forms of a character (an accented letter written as one character or as two) are not matched.

## Check questions

```question
id: hash-not-name
prompt: Why does a score record a content hash as well as the set's version name?
options:
  - Names are too long for reports
  - A name is set by hand and can stay the same after an edit; the hash changes with any edit to any case
  - The hash makes the eval run faster
answer: A name is set by hand and can stay the same after an edit; the hash changes with any edit to any case
explanation: >-
  The name is for people; the hash is the proof. When the names agree and the hashes do not, the set was edited
  without a new version, and compare says so.
```

```question
id: order-independent
prompt: An engineer sorts golden.jsonl by channel. No case changes. What happens to the set's hash?
options:
  - It changes, because the file changed
  - It stays the same, because the hash is computed on the cases sorted by id in a canonical form
answer: It stays the same, because the hash is computed on the cases sorted by id in a canonical form
explanation: >-
  A version that changed whenever someone reordered lines would force a new version and a new baseline for
  nothing. Only a change to a case's content changes the hash.
```

```question
id: compare-across-versions
prompt: The baseline scored 3 of 4 on bookings-golden@v1; a pull request scores 5 of 5 on bookings-golden@v2. What can you say?
options:
  - The pull request is better by two cases
  - Nothing about the change from these two numbers, because they are different exams; run the baseline on v2 or the pull request on v1
  - The pull request is worse, because v2 is harder
answer: Nothing about the change from these two numbers, because they are different exams; run the baseline on v2 or the pull request on v1
explanation: >-
  A difference in score mixes the change to the system with the change to the cases. Comparing on one set
  separates them. Module 3 runs the baseline again when the set version changes.
```

```question
id: leak-every-version
prompt: In your own words, why is the golden set checked against every prompt version, not only the one in use?
answer: >-
  A prompt version can be rolled back to, or compared in an experiment, and a case that is an example in it inflates
  that version's score. Checking them all means no score on any prompt version counts answers the prompt already
  holds.
explanation: >-
  Both the set and the prompt change over time, so a leak can appear from either side.
```

## Hands-on

`main.py` holds `Score` and `SetMismatch`, loaders for `golden.jsonl`, `prompts.json` (two prompt versions' worked examples) and `scores.json` (four eval runs), and `normalise`. Write three functions, and read `test_main.py` first:

- `set_hash(cases)` returns the first 12 hex characters of the SHA-256 of the canonical content.
- `leaks(cases, prompts)` names every case that is a worked example in a prompt version.
- `compare(baseline, candidate)` returns the difference in passes, or raises `SetMismatch` with its reason.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/16   # this step's folder: 16 is step 1.4
python main.py
```

It prints the set's hash, one leak into the newest prompt, and which runs can be compared with the baseline.

## Recap and next

The golden set now has a version that cannot drift from its content, and a score can only be compared with another on the same exam. **Next:** step 1.5 asks how much a score on that exam shows: an interval, not a single number, and how many cases a bar needs.
