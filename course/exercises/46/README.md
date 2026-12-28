# What never leaves the customer

## Concept

Steps 4.1 to 4.3 record everything a request did, across the service and the worker. Look at what that means. The request's text is an attribute; a hand-over note says "call Priya on 07700 900123"; an exception's message holds the customer's email address. Every span is about to be sent to a tracing tool, which may run outside the customer's network and is read by people the customer never agreed to share details with. acme-logistics' contract says no customer's personal details leave its systems.

[Step 1.3](https://github.com/IcodeNet/icode-course-fde-evals/blob/main/course/exercises/14/README.md) redacts requests before they become golden cases, and [lesson 14 of LangChain and LangGraph](https://github.com/IcodeNet/langchain-langgraph-course/blob/main/course/exercises/14/README.md) redacts inside LangChain's callback, which covers only what LangChain traces. This step redacts at the **export boundary**: one span processor that every span passes through on its way to the exporter, whoever made the span, so the rule holds for the booking reader's code, for libraries, and for code written next year.

## Theory

**Where the rule sits.** A tracer provider hands each finished span to its processors, and a processor hands it to the exporter. `RedactingProcessor` wraps the processor that exports: it receives each span first, makes a redacted copy and passes on only the copy. It is the provider's only processor, so no path reaches the exporter without it. Redacting in each place that sets an attribute would need every one of those places to remember, forever; redacting at the boundary needs one place.

**A finished span cannot change.** When a span ends, the processor gets a `ReadableSpan`, which has no setters: the spans of a trace are records. So the processor builds a new `ReadableSpan` with the same ids, parent, times, resource and kind, and every place that can hold text redacted. Keeping the ids and times matters: the copy must still sit in the same place in the same trace.

**Every place a span holds text.** Attributes are the obvious place; the others are easy to miss:

| Place | Example | How it is redacted |
|---|---|---|
| The span's name | `booking for priya.shah@acme-tiles.example` | Patterns. A span name should never hold a customer's details at all (step 4.2 explains why names stay few and fixed); this is the safety net |
| Attributes | `acme.contact.phone = 07700 900123` | Whole, for the names in `PERSONAL`; patterns for every other string |
| Event names | `called 07700 900123` | Patterns |
| Event attributes | the `handed over` event's note; the `exception` event's `exception.message` and `exception.stacktrace`, which repeat the error's message | As attributes: the note and the error's message and stack trace are free text, replaced whole; `exception.type` is kept |
| The status description | `Priya Shah refused the window` | Whole: `[text]`, because it repeats an error's message |
| Links' attributes | a link to an earlier request, with a note | As attributes; the link keeps the span it points to |

A processor that redacts attributes and forgets the events still sends the customer's name, inside the exception event.

**Names are chosen in code.** The patterns find phone numbers and email addresses in a span's or an event's name, never a name: `booking for Priya Shah` leaves unchanged. So span and event names are a rule, not something the processor can fix: they are fixed strings chosen in code, the same for every request (step 4.1's cardinality), and never hold customer data. The booking reader's names are listed in `SPAN_NAMES` and `EVENT_NAMES`, and a test checks that its spans use no other. Spans from libraries, such as an HTTP framework's or a model SDK's, have names the processor cannot know in advance, so a library is checked in code review before it is added, and its spans are read once in a test like this step's. A name in a span name is caught only by code review and that test, not by the processor.

**Two ways to redact.** Some attributes are personal by what they are: a contact's name, phone or email, and **free text**: the request, the hand-over note, an error's message and stack trace, and a model call's prompt and reply (`gen_ai.input.messages`, `gen_ai.output.messages` and `gen_ai.system_instructions`, and the old `gen_ai.prompt` and `gen_ai.completion`, which older code still sends and which [Langfuse shows as a call's input and output](https://langfuse.com/integrations/native/opentelemetry)), and a tool call's arguments and result and a retrieval's query and documents (`gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, `gen_ai.retrieval.query.text` and `gen_ai.retrieval.documents`), which carry what the customer wrote or what was found about them. The booking reader has no tools or retrieval yet; the names are listed so the rule holds when it does. Those are replaced whole by a label (`[name]`, `[text]`), whatever they hold, because a pattern can find a phone number or an email address but never a name: "call Priya" has no shape to match. Every other string, including span and event names, is searched for phone numbers and email addresses, which are replaced by `[phone]` and `[email]`. Emails go first, so the digits in an address are never read as a phone number. So a name can leave the service only in a string that is not in `PERSONAL`: an attribute that is not listed, or a span or event name. That is why a new attribute that can hold free text is added to `PERSONAL` in the same change, and why names follow the rule above. Labels without numbers are enough here: unlike step 1.3, a trace never needs to tell two customers apart.

**UK phone numbers.** `PHONE` is shaped like a UK number, mobile or landline: a `+44`, `0044` or `44` prefix (with an optional `(0)`) or a `0`, an area or mobile code of 2 to 4 digits in optional brackets, then up to three groups of digits, with any run of spaces, dots, slashes or dashes between them. `uk_phone` then checks that a match has 9 or 10 digits after its `0` or its `44`, and leaves out digit groups at the end that make it too long, such as a count of pallets written after the number. So `07700-900123`, `0044 7700 900123`, `447700900123`, `0770 0900 123`, `024 7600 1234` and `+44 (0)7700 900123` are all caught. The code after the `0` is written with no separator, so a date and an hour such as `05.01.2027 09` or `05-01-2027 10-12` is not read as a number and stays as it is. `replace_phones` replaces each number with explicit positions rather than `PHONE.sub`, so when `uk_phone` leaves the end of a match out, the scan goes on where the number ends, and a number written right after another (`07700 900123 / 024 7600 1234`) is found too.

**A pattern that stays fast.** The processor runs on every span, so its patterns must not slow down on long text. `EMAIL` starts a match only at the start of a run of address characters (the look-behind `(?<![\w.+-])`). Without it, a long run of letters and dots with no `@` is read again from every position, and the time grows with the square of the length: 8,000 repeats of `a.` take over a second instead of under a millisecond.

**What is kept on purpose.** `acme.booking.postcode` is not redacted: planners need the delivery area to read a trace. A postcode next to a name can point at a person, so this is a decision to record with the customer, and Module 7's eval spec lists it beside the other attributes that leave the service.

**What a label keeps.** A redacted span still says what happened: a hand-over, with a note, to a contact reached on WhatsApp, after the reader failed. That is what the team needs to find a bug; the customer's details are not.

## Check questions

```question
id: why-boundary
prompt: Why redact in a span processor in front of the exporter, instead of where each attribute is set?
options:
  - Because it is faster
  - Because every span passes through it, whoever made it, so the attributes it lists and the patterns it applies hold for all code, libraries included
  - Because attributes cannot be redacted where they are set
answer: Because every span passes through it, whoever made it, so the attributes it lists and the patterns it applies hold for all code, libraries included
explanation: >-
  Libraries and future code set attributes too, and one place at the boundary covers them. What it cannot cover still
  needs people: span and event names stay fixed strings, checked by a test, and a new attribute that can hold free
  text is added to PERSONAL in the same change.
```

```question
id: events-too
prompt: A processor redacts every span's attributes and passes the events on unchanged. What still leaves the service?
options:
  - Nothing, because events have no text
  - The exception event's message and stack trace, and any event attribute, such as the email address in the reader's error
  - Only the event names
answer: The exception event's message and stack trace, and any event attribute, such as the email address in the reader's error
explanation: >-
  record_exception copies the error's message into the event. The status description can hold it too.
```

```question
id: free-text-whole
prompt: Why is the request's text replaced whole by [text], instead of searched for phone numbers and emails?
options:
  - Because free text can hold a name, and no pattern finds a name
  - Because the text is too long to search
  - Because the exporter refuses long attributes
answer: Because free text can hold a name, and no pattern finds a name
explanation: >-
  "Priya here, call me" has no phone number and still identifies a person. Patterns work only for values with a
  shape, such as phone numbers and email addresses.
```

```question
id: copy-keeps-ids
prompt: In your own words, why must the redacted copy keep the span's ids, parent and times?
answer: >-
  The copy replaces the span in the trace. Without the same trace id, span id and parent it would not sit in the
  right place, the trace from step 4.3 would break apart, and without the times the trace could not show how long
  each step took.
explanation: >-
  Redaction removes personal details, not the structure of what happened.
```

## Hands-on

`main.py` holds `PERSONAL`, the patterns `PHONE` and `EMAIL`, `uk_phone` and `replace_phones`, `SPAN_NAMES` and `EVENT_NAMES`, the rest of `RedactingProcessor`, `tracer_provider`, which puts it in front of the exporter, and `handle`, which makes spans with personal details in every place a span can hold them. Write three pieces, and read `test_main.py` first:

- `redact_value(text)` replaces UK phone numbers and email addresses.
- `redact_attributes(attributes)` returns a redacted copy of a span's or an event's attributes.
- `RedactingProcessor.on_end(span)` passes a redacted copy of the span, and never the span itself, to the processor it wraps.

Press **Run tests**. Red at the start is normal.

**Then run it.** In your second terminal, in the `course` folder:

```sh
source .venv/bin/activate
cd .workshop/tracks/python/playgrounds/46   # this step's folder: 46 is step 4.4
python main.py
```

It prints the two spans as the exporter receives them: labels where the name, the phone number, the email address, the text and the error's message were, and everything else as it was.

## Recap and next

No phone number or email address reaches the exporter in any text a span holds, and no name or message text in the attributes listed in `PERSONAL`, whoever made the span; span and event names are fixed strings chosen in code, checked by a test. **Next:** step 4.5 decides which traces to keep, always keeping the errors and hand-overs, and sends them to a Langfuse running on your own computer.
