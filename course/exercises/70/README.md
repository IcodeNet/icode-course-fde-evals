# The eval spec

## Concept

**The goal of this step:** write down, once and with the customer, what "the booking reader works" means, in a file that code can check and the contract can name. **What you build:** `schema_problems`, which checks the file against its JSON Schema, `spec_problems`, which checks what a schema cannot (that every set version exists, that every criterion has an owner on each side), `spec_hash`, a fingerprint of the spec's content, and `sow_problems`, which checks that the statement of work names the spec as it is. **Why:** Modules 1 to 6 produce numbers, and each number rests on choices: which criteria, which golden set version, which bar, who accepts the result. Choices kept in an email thread are remembered differently by each side. The day the customer disputes an invoice, or a planner says the system is getting worse, both sides need the same page.

Modules 1 to 6 measure and watch: golden sets, a checked judge, a gate in CI, traces, live scores and alerts. Nothing yet says what was promised. Step 0.1 asks who on the customer's side accepts a criterion; step 2.2 decides on which slices the judge may count; step 4.4 keeps the postcode in traces on purpose; step 3.4 names who may move a bar. Each of those is a decision the customer has to agree to. This module writes them into the **eval spec**, the part of the contract that says what "it works" means and how both sides know it is kept. Its models are Pydantic models, as [course 1's step 2.1](https://github.com/IcodeNet/icode-course-fde-python/blob/main/course/exercises/20/README.md) teaches them, and [course 8, The field engagement capstone](https://github.com/IcodeNet/icode-course-fde-capstone), writes the same spec from the first meeting with a customer.

## Theory

**What the spec holds.** `spec.json` is acme-logistics' eval spec, version 1. A **statement of work** (SOW) is the part of a services contract that says what the supplier delivers and how it is accepted; acme-logistics' is `sow.md`, an extract. The spec is its appendix.

| Part | What it says | In version 1 |
|---|---|---|
| criteria | each success criterion with step 0.1's four parts: metric, golden set version, cases and bar, and an owner on each side | C2 postcodes, C3 legal documents, C4 windows, C6 partial postcodes, C7 hand-over notes, all on `bookings-golden@v3` |
| signatories | the two people who sign the spec and every new version of it | the Head of Operations, and the engagement lead of the team that builds the reader |
| model, judge | the system's pinned model, and the judge's pinned snapshot, rubric version and accepted slices (steps 2.1 to 2.3) | the judge counts on email and portal; planners mark WhatsApp and hazardous notes |
| on_failed_check | what happens to a booking that fails a live check (step 5.1 leaves it to the customer) | the booking stands, and a planner reviews it within 8 hours |
| data | every attribute that could leave the service in a trace, kept or redacted, and why (step 4.4) | the postcode is kept, because planners need the area; names, phone numbers, emails and free text are redacted |
| disputes | who settles a case the two sides disagree on, within how many working days, and what the gate does meanwhile | the planning desk lead with the evals engineer, within 5 working days |

**Two owners per criterion.** The customer's owner accepts the result; the supplier's owner answers for the system that produces it. They are never the same person: an engineer who accepts their own results is marking their own work, the problem step 0.1 names. `spec_problems` compares the two names without spaces at the ends and without case, so "Lead engineer" and " lead engineer " count as one person. An owner of only spaces is no owner, and a criterion id used twice is refused, because a report could not say which of the two it measured.

**Checked by a schema.** A **JSON Schema** is a JSON document that describes what another JSON document may hold: which fields, of which types, which are required. `EvalSpec` is a Pydantic model with `extra="forbid"`, and `schema_text` writes its schema with `model_json_schema`, which [Pydantic's JSON Schema guide](https://pydantic.dev/docs/validation/latest/concepts/json_schema/) says follows JSON Schema Draft 2020-12 and OpenAPI 3.1.0. The file `eval-spec.schema.json` is that schema, and a test checks it is exactly what the model writes, so the schema file always describes the model the code uses. The customer's team can check a spec with any JSON Schema tool, without Python. `schema_problems` validates with the model in strict mode and names every error at once, with its location. By default Pydantic converts what it can, so `"version": "1"` or `"cases": true` would load as numbers, while the schema says they are not; strict mode refuses them, as the schema does. Strict mode is a little stricter still: it also refuses `1.0` for a whole number, which JSON Schema accepts, so a spec writes whole numbers without a decimal point. A field the schema does not know, such as a `weight` someone added to a criterion, is an error, not a field nobody reads.

**What a schema cannot check.** A schema knows the shape of one file. It cannot know that `bookings-golden@v4` does not exist, because the set versions live in another file, the registry `sets.json`, with step 1.4's hash of each version and how many of its cases serve each criterion. A criterion that points at a set version that does not exist can never be measured: the acceptance run of step 7.2 would find no cases, or worse, someone would run it on whatever version is nearest. So `spec_problems` checks every criterion against the registry: the name and version are written as step 1.4 writes them, the version is in the registry, and the number of cases is the number the set holds for that criterion. It names every problem at once, as step 1.2's loader does, so one review fixes them all.

**Named by version and hash.** The statement of work names the spec as `eval spec booking-reader-spec version 1, SHA-256 9372d236…`, with the whole 64-digit hash. **SHA-256** is a hash function: it turns any text into 64 hex digits, and any change to the text, even one space, gives different digits; nobody knows a way to write a second text with the same digits. `spec_hash` hashes the spec's content as canonical JSON, keys sorted, no spaces, text outside ASCII written as it is, the same rule as step 1.4's `set_hash`, so the layout of the file does not change the hash and any change to a field does. `sow_problems` reads exactly 64 lower-case hex digits and no more, so a hash with a digit too many is not taken for this spec's hash because its first 64 digits match; a reference whose hash has too many or too few digits, or upper-case ones, or a token that is not hex at all, gets a message of its own that says so. The version number says which spec the contract means; the hash proves it is that spec. A bar edited in the file without a new version keeps the version number and changes the hash, and `sow_problems` catches it. A change to the spec goes through step 7.3's change control and becomes a new version, and the statement of work names the new one.

**How a dispute is settled.** Sooner or later a planner says the reader handled a case well and the golden set says it failed, or the other way round. Without a rule, the argument happens at acceptance, under a deadline. The spec's `disputes` section names who decides, within how many working days, and what the gate does meanwhile: here the case keeps its planner's label and counts as it stands, so a dispute never stops a release by itself. A decision that changes a label is a new set version, through step 5.4's loop.

## Check questions

```question
id: missing-set
prompt: Criterion C2 in a draft spec points at bookings-golden@v4, and the registry holds v2 and v3. The file matches the schema. Why does spec_problems still refuse it?
options:
  - Because a schema checks only the shape of one file, and a set version that does not exist can never be measured, so the acceptance run would find no cases or be run on another version
  - Because v4 is a larger number than the schema allows
  - It does not refuse it, because the file matches the schema
answer: Because a schema checks only the shape of one file, and a set version that does not exist can never be measured, so the acceptance run would find no cases or be run on another version
explanation: >-
  The registry lives in another file. Checks across files are code, as step 1.2's checks across fields are a
  model validator.
```

```question
id: same-owner
prompt: Why does the spec refuse a criterion whose customer owner and supplier owner are the same person?
options:
  - Because the customer's owner accepts the supplier's work, and someone who accepts their own results is marking their own work
  - Because names must be unique in JSON
  - Because the schema requires two different strings
answer: Because the customer's owner accepts the supplier's work, and someone who accepts their own results is marking their own work
explanation: >-
  Two owners means two people agree that the bar is met, and both have to agree when it changes (step 7.3).
```

```question
id: hash-and-version
prompt: Someone lowers C4's bar from 95% to 93% in spec.json and leaves the version at 1. What catches it, and how?
options:
  - sow_problems, because the statement of work names version 1 with the hash of the old content, and the edited spec's hash is different
  - spec_problems, because 93% is not a valid bar
  - Nothing, because the version is still 1
answer: sow_problems, because the statement of work names version 1 with the hash of the old content, and the edited spec's hash is different
explanation: >-
  The version says which spec the contract means; the hash proves it is that spec. Step 7.3 makes the same
  change properly, as version 2, signed by both owners.
```

```question
id: why-dispute-rule
prompt: In your own words, why does the spec say who settles a disputed case, and what the gate does meanwhile, before anyone disagrees?
answer: >-
  Because a disagreement about a case always comes, often at acceptance or after an incident, under pressure. If
  the rule is agreed in advance, the case goes to the named people within the agreed days, and the gate keeps
  working with the case as it stands, instead of the release waiting on an argument nobody owns.
explanation: >-
  A rule agreed before the dispute is fair to both sides because neither knows yet which way the case will go.
```

## Hands-on

`main.py` holds the `EvalSpec` model and its parts, `GoldenSet`, `SET_VERSION`, `REFERENCE`, `load_spec`, `load_sets` and `schema_text`. Beside it are `spec.json`, `sets.json`, `sow.md` and `eval-spec.schema.json`. Write four functions, and read `test_main.py` first:

- `schema_problems(text)` validates the text and names every error as "location: message".
- `spec_problems(spec, sets)` names everything that stops the spec from being signed, in the order of its docstring.
- `spec_hash(spec)` hashes the spec's canonical JSON with SHA-256.
- `sow_problems(sow, spec)` checks that the statement of work names this spec by its version and hash.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/70   # this step's folder: 70 is step 7.1
python main.py
```

It checks the spec against its schema and the registry, prints each criterion with its set, cases and bar, and prints the line the statement of work uses to name it.

## Recap and next

The promise is now one versioned file: criteria with owners on both sides, the judge's slices, the data that leaves the service and the rule for disputes, checked by a schema and across files, and named by the contract by version and hash. **Next:** step 7.2 runs the acceptance run on the agreed commit and set version, and writes the report the customer reads and signs.
