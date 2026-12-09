# 448. For the length of the build, outcomes of the sight by stamps that ADR-0442's rows do not list

- Status: Proposed
- Date: 2026-12-09
- Scope: lane PI-a, the sight by stamps (ADR-0442 §3:2; draft PR #4115), and what its change does
  that ADR-0442 §14's rows do not name, holding for the length of the build alone, each outcome
  until the moment it names. It states its status and scope (§1); an event's work and the story it
  started (§2); the fail-closed fallbacks (§3); what an export places by (§4); the rows (§5);
  earlier decisions (§6); what it leaves (§7); and whose each point is (§8).
- Authorization: the coordinator's rulings of 2026-12-09, given to the lane that wrote this
  decision, which the coordinator assigned 0448; §2, part of §3 and §4, and §3:3 given anew
  after that lane stopped on them (§8). The work is owner-directed and under no milestone
  (the owner, 2026-12-06: "do the one build, no milestone needed"). No other owner sentence is
  quoted, and none was asked: **every rule below is the coordinator's ruling, and every wording
  this decision's own** (§8).
- **A decision only.** It changes no Protocol, type, field, store, stored shape, wire frame or
  code, and adds no rule to the sight PI-a builds: it records what follows from that sight, so
  that PI-a's reviewers read merged text.
- **Supersedes nothing and amends nothing** (§6). No header record is written on any earlier ADR.

## Context

ADR-0442 §14 lists, in rows, each case where what a model is shown changes as one of PI's changes
lands, and its Consequences say what a model is shown changes "only by §14's rows". Building PI-a
found outcomes those rows do not name. The coordinator ruled each while the lane built, and they
stood in that pull request's tests and description alone. ADR-0442 §16:1 bars citing it for "any
case its rulings do not name". This decision names them.

**As read**, on PI-a's branch at `ac855b127` (merge base with `main` `1eee9be8a`) and on `main` at
`0288cb18a`:

- **A work's sight from PI-a.** `Sight.sees` sees a stamped record where every bound sees it by its
  stamps, or where the store records it as made by the sight's activation (ADR-0383 §7:4: "that
  activation's episode, its effects, and the approval requests it asked"). A work an event starts
  has Unknown as its one requester and no sender, so its sight is one `anyone` bound (ADR-0420
  §6:8; ADR-0442 §14's row A2), which sees a record whose privacy is anyone and no other.
- **What a work writes.** A record a work writes carries the activation's score taken together
  with the build's score for that write (ADR-0438 §3:1, §3:2). For a story a call starts, the
  build's score is at the work's mark (ADR-0438 §9's `StoryHeader` row; `ActivationState.score_for`),
  and at the home's people of the record where the work's mark is not recorded
  (`ActivationState.score_at`). The mark is recorded where the cut's mode and the send check's
  both decide (`mark_recorded`), as the composition root builds the engine (`CUT_MODE`,
  `SEND_CHECK_MODE` in `app/composition.py`); an engine built otherwise, as the phase harness's
  default (`CutMode.COUNT`), records none.
- **An event's mark.** An input no person sent records its place's start level when it arrived
  (ADR-0393 §5:2), read as `start_level_now` in `orchestration/place_acts.py`; an
  `informational_event` place with no record has its kind's declared audience, anyone (ADR-0420
  §8:2, `audience_of`). The work's mark is that label met with what its runs were shown.
- **An unread block.** A block whose reading is missing contributes ADR-0417 §9's conversion of
  the people and the say the build gives it (ADR-0438 §2:3): a result built from records and shown
  raw, or one of a capability no ruling places, is no one's (`cut._raw_result_people`; "count as
  unread", `cut._raw_result_said`); a view of another work whose `built_from` is unset is
  `BuiltFrom((Recorded.unread(),))` (`planning._built`), no one's.
- **`export_domain` from PI-a.** It reads by the owner's `person` bound and a one-domain bound that
  sees a record where `derived_home` gives its score that domain (ADR-0442 §8:4); a `Person` is
  held by its person's domain, and a `ProfileChange`, `Pin`, `StyleMark` or `PersonSuggestion` with
  its `Person` and also by its own stamps (ADR-0442 §9:3, §9:4; `_seen_own` in
  `memory/person_model_store.py`); a task and an approval request by their stamps alone
  (`_tasks_seen`, `_requests_seen` in `planning/sqlite_store.py`). On `main` a person-model record
  was homed by its person's domain, and a task and a request by their `person`.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will record three outcomes of PI-a beyond ADR-0442 §14's rows: an event's work refused a later
note on a story it started wherever that story's privacy is not anyone; a work's records seen by no
other sight after a fail-closed fallback, a place's settings that cannot be read among them; and an
export placing a person-model record, a task and a request by stamps and derived home, not by
person.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §4 bind PI-a's lane and hold from this decision's merge for the length of
> the build, each until the moment it names, and decide nothing about the finished design.

> **Normative.** This decision adds no bound, exception or widening to the sight ADR-0420 §6:7 to
> §6:10 and ADR-0442 §8 and §9 give PI-a.

### 2. An event's work and the story it started

> **Normative.** From PI-a, an event's work is refused a later note on a story it started wherever
> that story's privacy is not anyone: its sight is an `anyone` bound for its Unknown requester
> (ADR-0420 §6:8), and no store records a story as made by an activation (ADR-0383 §7:4).

> **Normative.** That outcome holds until a decision provides that a work holds a story it made;
> it does not end with ADR-0438 §3:4, nor with any lane of this build unless the last lane's own
> decision says so.

The story carries the activation's score with the build's score at the work's mark (ADR-0438
§3:1, §3:2), whose privacy is the event's label met with what its runs were shown. So:

- **At an event place's declared audience, anyone, nothing moves against `main`:** the story's
  privacy is anyone, the `anyone` bound holds it, and the note is written.
- **In production it is reached only** where the owner's commands set the event place's audience
  or starting viewers narrower than anyone (ADR-0420 §8:1), or on a fault reading its label. It
  also needs the kinds' rows to let the event's Unknown requester call `start_matter` and
  `note_matter`, which, by reading, the starting rows do not (`STARTING_ROWS` in
  `permissions/starting_tables.py`: the matter calls start at `weak` with Unknown may not), so a
  row the owner's commands set is needed as well.
- **In an engine whose mark is not recorded**, which tests alone build, the story is stored for its
  home's people, the owner, and the note is refused at every place.
- **In every case** the story is started and the event's episode written; only the note is refused.

**Why not ADR-0438 §3:4.** Where the label names the owner, the trigger's own stamp is Unknown at
the owner, so once §3:1 takes the activation's score alone the story is still the owner's alone,
and the `anyone` bound still does not hold it. Whether a work should hold a story it made is a
question of the design, left open (§7).

**Each engine, as run.** Each row was verified by a run of a probe on the tree of PI-a's branch at
`ac855b127`, driving the scripted event of `test_an_event_remembers_starts_a_story_and_notes_it`
(a `remember_fact` and a `start_matter`, then a `note_matter` on the story), the tables open to
anyone as that test's harness hands them. The probe is no test on that branch.

| Engine | Story's privacy | The note | Else |
| --- | --- | --- | --- |
| The phase harness's default: mark not recorded (`CutMode.COUNT`, send check counting) | The owner | Refused: "'S1' names nothing you were shown" | The story started; the episode written |
| Production's modes (both deciding, recall wired), the event's place at its declared audience | Anyone | Written (`done`), as on `main` | The same |
| Production's modes, the place's audience and starting viewers set to the owner alone | The owner | Refused | `remember_fact` and `start_matter` succeeded; the episode written |
| Production's modes, the place-settings store failing the label's read (`start_level_unread`) | No one | Refused | The story started; the episode written; neither the episode nor the story seen by `Sight.of_owners_act(None)` |

The last row's label of no one is §3:3's.

### 3. The fail-closed fallbacks

> **Normative.** From PI-a, where a work is shown a block whose reading is missing, which ADR-0438
> §2:3's conversion gives Unknown with viewers no one, every record the work writes afterwards
> carries privacy no one and is seen by no sight but the writing activation's own, where a store
> records it as that record's maker (ADR-0383 §7:4, `Sight.sees`).

> **Normative.** A path found to feed such a block in ordinary running is a defect fixed at its
> source, and not by widening a sight.

> **Normative.** Where a place's settings cannot be read when an input arrives, the label the
> input starts with, where it is admitted, is no one, so that a fault never widens who may see;
> from PI-a, the work's episode and whatever it writes are then seen by no sight but the writing
> activation's own, where a store records it as that record's maker.

The blocks §3:1 covers are named by what makes them, an unread view, and not by a list of
functions: on PI-a's branch, a result built from records shown raw, a raw result of a capability
no ruling places, and a view of another work whose reading is missing. On `main` the records such
a work wrote were held by their derived home, and the same fault left the work unable to send
under the deciding send check, its mark no one. From PI-a no other sight sees them, the owner's
work and the owner's act included.

**What the guard shows, and no more.** `tests/app/test_composition_records_built_guard.py` on
PI-a's branch drives four of the capabilities whose results are built from records,
`search_memories`, `search_episodes`, `list_tasks` and `spawn_task`, through the production root,
and finds that they do not feed a raw result there: the owner's sight sees every record the work
wrote, and none has privacy no one. It shows nothing of the other capabilities built from records.

**A label that cannot be read.** §3:3 states what the code does today: `start_level_now` in
`orchestration/place_acts.py` reads a fault reading the place's settings as no one, and
`_arrived_labels` in `orchestration/engine.py` gives an event's label of no one where that read
misses the event's deadline. No merged clause stated it. The comment in `_arrived_labels` cites
ADR-0420 §8:1 for it, and §8:1 does not say it: it says who sets a place's starting viewers and
audience. ADR-0393 §3:5's "no fault changes a place's settings" stands beside §3:3 and is not its
source. A line's update whose labels cannot be fixed is not admitted (`_line_labels_fixed`), so it
starts with no label at all. The last row of §2's table runs §3:3 for an event: its episode and the
story it started are seen by no other sight, the owner's act's included. On `main` they were held
by their derived home.

**A defect fixed at its source.** A view shown by an answer to an offer was read after the offering
work's stop record and so held unread, including where the offering work had already ended. Pull
request #4127 reads it before the stop.

### 4. What an export places by

> **Normative.** From PI-a until the last lane, `export_domain` places a person-model record, a
> task and an approval request as ADR-0442 §8:4, §9:3 and §9:4 have it, by its stamps and its
> score's derived home, and not by the person it is of or for.

**A person-model record with no stamp of the owner's cannot occur in production today.** A
command writes at the owner's score: the owner at `normal`, with viewers anyone or naming the owner
(ADR-0443 §5:1; `command_score` in `orchestration/command_viewers.py`). A work writes one only
under a ticket (`PersonModelCalls.run`), only as a person's work whose sight holds that `Person`
(ADR-0442 §9:3), with its tapper's voice (ADR-0438 §3:2), and no surface takes a tap below
`normal` (ADR-0439 §9's note). No production code writes a `StyleMark` or a `PersonSuggestion`
outside the person-model store. Were one written, it would be exported by neither domain: the
owner's export holds its `Person` and not its stamps, the shared export its stamps and not its
`Person`.

**A task with no stamp of the owner's moves which export holds it; nothing is lost.** By reading,
not driven: an entity requester's work may spawn a task on `spawn_task`'s starting default row
(ADR-0441 §12's first row; `STARTING_ROWS`), and a person's work standing at none holds every
person's stamp as Unknown (ADR-0438 §3:3) where a row lets its call run. Such a task, the owner's,
was exported by the owner's export on `main`, and from PI-a by the shared export where its privacy
names the owner or anyone. Whether a request is written with no stamp of the owner's is not
established. A task whose privacy names neither the owner nor anyone is row A4's kind (ADR-0442
§14).

### 5. The rows

Each row is a case where PI-a decides otherwise than `main`, marked with one of: *only narrows what
a work may write to*; *only narrows; reached only on a fault*; *cannot occur*; *moves which export
holds it; nothing is lost*. "ADR-0420's own" says whether ADR-0420's text lists the change; such
rows are listed so they are seen, not ruled here.

| Case | `main` | PI-a | Mark | Rests on | ADR-0420's own | Pinned on PI-a's branch |
| --- | --- | --- | --- | --- | --- | --- |
| An event's work, and a later note on a story it started whose privacy is not anyone | Written: its sight the owner's (`_its_owner`), the story held by its derived home | Refused; the story started and the episode written | Only narrows what a work may write to; in production only at an event place set narrower than anyone, or on a label read fault, and with rows letting Unknown call the matter calls | §2; ADR-0420 §6:8; ADR-0438 §3:1, §3:2; ADR-0393 §5:2 | No: it follows from row A2 | For an engine whose mark is not recorded: `test_engine_phases.py::test_an_event_remembers_starts_a_story_and_notes_it`, `test_pi_a_outcomes.py::test_ruled_an_events_work_is_refused_a_note_on_the_story_it_started`. Production's modes: none; §2's table |
| A work shown a block whose reading is missing, and every record it writes afterwards | Held by its derived home; the work unable to send, its mark no one | Seen by no sight but its own activation's, where a store records it as maker | Only narrows; reached only on a fault | §3; ADR-0438 §2:3; ADR-0420 §6:7 | No | `test_pi_a_outcomes.py::test_ruled_a_records_built_result_shown_raw_leaves_the_works_records_seen_by_none`; the guard, `tests/app/test_composition_records_built_guard.py` (§3's note) |
| An input whose place's settings cannot be read when it arrives, and the work's episode and every record it writes | Held by its derived home | Seen by no sight but its own activation's, where a store records it as maker | Only narrows; reached only on a fault | §3:3; ADR-0393 §5:2 | No | None; §2's table, its last row |
| A person-model record with no stamp of the owner's, under `export_domain` | Exported by its person's domain | Exported by neither domain | Cannot occur: no production writer (§4) | §4:1; ADR-0442 §8:4, §9:3, §9:4 | No: ADR-0442's | None |
| A task with no stamp of the owner's, for the owner, whose privacy names the owner or anyone, under `export_domain` | Exported by the owner's domain, by its `person` | Exported by the shared domain | Moves which export holds it; nothing is lost; by reading | §4:1; ADR-0442 §8:4 | No: ADR-0442's | None |

**Changes that move no outcome here:**

- An event's work at its place's declared audience: its note is written, as on `main` (§2).
- An event's work and the owner's hub chat conversations: recorded already, by ADR-0445 §13's row
  21.
- A task whose privacy names neither the owner nor anyone, and every other record of that kind:
  row A4 of ADR-0442 §14.

### 6. Relationship to earlier decisions

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0442 §14 and its Consequences | Read as rows this decision adds to | §5 |
| ADR-0442 §16:1 | Stands: this decision names the cases | Context |
| ADR-0442 §8:4, §9:3, §9:4; §14's rows A2 and A4 | Applied | §2, §4 |
| ADR-0420 §6:7, §6:8, §8:1, §8:2 | Applied | §2, §3 |
| ADR-0383 §7:4 | Applied: a store records an activation's episode, effects and requests as its own, and no story | §2:1, §3:1 |
| ADR-0438 §2:3, §3:1 to §3:4; its §9's rows | Applied; §3:4 is not §2's ending | §2, §3, §4 |
| ADR-0393 §5:2 | Applied: an event's label | §2, §3:3 |
| ADR-0393 §3:5 | Stands beside §3:3, and is not its source | §3:3 |
| ADR-0420 §8:1 | Does not state §3:3, which the code's comment cites it for | §3:3 |
| ADR-0443 §5:1; ADR-0439 §9; ADR-0441 §12 | Applied: who writes a person-model record, and an entity requester's row | §4 |
| ADR-0445 §13's row 21 | Cited, not restated | §5 |

**Why no header record on ADR-0442.** ADR-0082 §1's test: would a reader holding ADR-0442 alone
act differently, or read one of its clauses more widely than it now holds? Every clause of
ADR-0442 stays true: §2 to §4 follow from its §8 and §9 and from ADR-0420 §6:7 and §6:8 as merged,
and change none of them. §14's opening and its Consequences sentence that what a model is shown
changes "only by §14's rows" are unmarked, and under ADR-0089 §3:1 supply no obligation; this
decision is a stacked addition, recorded here alone, as ADR-0445 §13's row 21 recorded an outcome
of PI-a without a record on ADR-0442. No other decision's sentence becomes false.

### 7. What this decision leaves to others

- **An open point of the design**: whether a work holds a story it made, which would end §2. The
  coordinator's to bring to the owner if a use needs it.
- **The last lane**: the finished design's answer to what a place whose settings cannot be read
  should do (§3:3).
- **Whoever admits a writer of a person-model record with no stamp of the owner's**, where such a
  record would be exported by neither domain (§4): a tap at none (ADR-0438 §8's third row), a work
  writing a `StyleMark` or a `PersonSuggestion`, or a second person, each left to the lane or the
  decision that would admit it.
- **PI-a's changes**: every name and test, a test of §2's rows in production's modes among them.
- **A bound person-model store's `clear`** reaching records its sight does not hold: no decision is
  behind it and no production code calls it; left to an issue.
- **The owner**: nothing.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 8. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-09:

- As first given: §3:1 and §3:2, and §4:1 with the reading that a task moves to the shared export.
- Given anew after this lane stopped, on its finding that production's engine records the mark:
  §2, which first had the story stored for its home's people in every engine and ending with
  ADR-0438 §3:4; that a raw result of a capability no ruling places is in §3:1's class; that §3:1's
  records are seen by the writing activation's own sight; that a person-model record with no stamp
  of the owner's cannot occur and would be exported by neither domain; and that the case where a
  task is exported by neither is row A4's.
- Given after this lane stopped a second time, on finding no merged clause behind it: §3:3, a
  label of no one where a place's settings cannot be read, as the coordinator's reading for the
  length of the build; and the starting rows of the matter calls as a further condition of §2 in
  production, accepted from this lane's reading.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context, §2's
note, §3's notes and §4's notes, the line's intake among them; that the matter calls' starting
rows are a further condition of §2 in production, which the coordinator then accepted; §2's table, run by this lane; §5's rows and their marks; and §6's account of why
no header record is owed.

## Consequences

- PI-a's reviewers read every outcome of its change in merged text: ADR-0442 §14's rows, ADR-0445
  §13's row 21, and §5's rows.
- An event's work that starts a story in a place the owner set narrower than anyone cannot note it
  again; at its declared audience, nothing changes.
- A fault that makes a work unread, or a place's settings that cannot be read when its input
  arrives, leaves what it wrote seen by no one else; such a fault fed in ordinary running is a
  defect at its source (§3:2).
- An export of the shared domain may hold a task for the owner; no task is lost by it, and no
  person-model record is lost in production today.
- **Revisit** if a decision lets a work hold a story it made (§2:2), if a second person is admitted
  (§4), or if the build is deployed before the last lane.

## Alternatives considered

- **The first form of §2**: the story stored for its home's people in every engine and the note
  refused at every place, ending with ADR-0438 §3:4. Production's engine records the mark, so at an
  event place's declared audience the note is written, and where the label names the owner the
  story stays the owner's after §3:4 (§2's note).
- **An exception in the sight for a story a work made**: a rule beyond the rulings, and a design
  choice for a decision of its own (§7).
- **Widening a sight to hold records of privacy no one**: it would show a record no stamp lets
  anyone see; §3:2 fixes such a path at its source.
- **An export placing by person, as on `main`**: it reads a record's home, which ADR-0442 §8:4 keeps
  for the domain bound alone until the last lane.
