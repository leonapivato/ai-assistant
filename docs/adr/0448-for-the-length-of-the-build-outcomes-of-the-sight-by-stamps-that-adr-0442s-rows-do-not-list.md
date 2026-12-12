# 448. For the length of the build, outcomes of the sight by stamps that ADR-0442's rows do not list

- Status: Partially superseded by ADR-0456 (§4:1, in *by its `Person` and also by its stamps and derived home*, until the last lane: under the one-domain bound a `ProfileChange`, `Pin`, `StyleMark` or `PersonSuggestion` is placed by its `Person`'s domain, and by its own stamps against the owner's `person` bound)
- Date: 2026-12-09
- Scope: lane PI-a, the sight by stamps (ADR-0442 §3:2; draft PR #4115), and what its change does
  that ADR-0442 §14's rows do not name, holding for the length of the build alone, each outcome
  until the moment it names. It states its status and scope (§1); an event's work and the story it
  started (§2); the fail-closed fallbacks (§3); what an export places by (§4); the rows (§5);
  earlier decisions (§6); what it leaves (§7); and whose each point is (§8).
- Authorization: the coordinator's rulings of 2026-12-09, given to the lane that wrote this
  decision, which the coordinator assigned 0448; §2, part of §3 and §4, §3:3 and §3:4 given anew
  after that lane stopped on them or after a pre-review of its draft (§8). The work is
  owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no milestone
  needed"). No other owner sentence is quoted, and none was asked: **every rule below is the
  coordinator's ruling, and every wording this decision's own** (§8).
- **A decision only.** It changes no Protocol, type, field, store, stored shape, wire frame or
  code, and adds no rule to the sight PI-a builds: it records what follows from that sight, so
  that PI-a's reviewers read merged text, and orders PI-a's merge after one other change (§3:4).
- **Supersedes nothing and amends nothing** (§6). No header record is written on any earlier ADR.
- Amended: 2026-12-11 by [ADR-0452](0452-for-the-length-of-the-build-the-sights-outcomes-beyond-the-rows-a-storys-notes-held-by-their-own-stamps-and-a-converted-join.md) — §4's note *A task with no stamp of the owner's moves which export holds it*, where it says *an entity requester's work may spawn a task on `spawn_task`'s starting default row*: the engine offers spawn only to a person's work (`Engine._scheduling`), and a work with a sender that is no person is no person's work (`persons_work`), so no entity requester's work spawns a task and no production task carries an entity requester (ADR-0452 §7). The note's other limb, a person's work standing at none where a row lets its call run, stands, and so do §4:1 and §5's row on a task with no stamp of the owner's. The amended text was unmarked and supplied no obligation (ADR-0089 §3:1), so no decision here changes: an amendment under ADR-0070 §1 (ADR-0082 §1). It takes effect on ratification of ADR-0452. The ratified body below is preserved.
- Partially superseded: 2026-12-12 by [ADR-0456](0456-for-the-length-of-the-build-what-the-sight-by-stamps-lets-a-work-write-a-storys-notes-in-an-export-and-a-memorys-supports.md) — until the last lane. §4:1, in *by its `Person` and also by its stamps and derived home*: under `export_domain`'s sight a `ProfileChange`, `Pin`, `StyleMark` or `PersonSuggestion` is tested against the one-domain bound by its `Person`'s domain and against the owner's `person` bound by its own stamps, so a record of the owner's `Person` with no stamp of the owner's is exported with that person and not by neither domain (ADR-0456 §2:1). §4:1's other limbs stand. This replacement takes effect on ratification of ADR-0456. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-12 by [ADR-0456](0456-for-the-length-of-the-build-what-the-sight-by-stamps-lets-a-work-write-a-storys-notes-in-an-export-and-a-memorys-supports.md) — unmarked text a fact makes false. §4's note *A person-model record with no stamp of the owner's cannot occur in production today*, and §5's row on it, *Cannot occur: no production writer*: the hub's seed of the owner's time zone writes a `ProfileChange` at the hub's stamp alone when the person-model file is created, so such a record occurs wherever a seed zone is set, and from PI-a's head it is exported by neither domain until ADR-0456 §2:1 is built (ADR-0456 §2's note). §7's item *A bound person-model store's `clear` reaching records its sight does not hold: no decision is behind it*: ADR-0456 §7:1 is that decision, a bound `clear` leaving whole a person who keeps a record its sight does not hold. The Consequence *no person-model record is lost in production today* does not hold from PI-a's head until ADR-0456 §2:1 is built, the seed's change being exported by neither domain there. No marked clause changes by this note: an amendment under ADR-0070 §1, recorded in this note alone (ADR-0082 §1, §2). It takes effect on ratification of ADR-0456.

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
  build's score is at the work's mark (ADR-0438 §9's `StoryHeader` row;
  `ActivationState.score_for`), and at the home's people of the record where the work's mark is not
  recorded (`ActivationState.score_at`). The mark is recorded where the cut's mode and the send
  check's both decide (`mark_recorded`), as the composition root builds the engine (`CUT_MODE`,
  `SEND_CHECK_MODE` in `app/composition.py`); an engine built otherwise, as the phase harness's
  default (`CutMode.COUNT`), records none.
- **An event's label and mark.** An input no person sent records its place's start level when it
  arrived (ADR-0393 §5:2), read as `start_level_now` in `orchestration/place_acts.py`; an
  `informational_event` place with no record has its kind's declared audience, anyone (ADR-0420
  §8:2, `audience_of`). No command writes an event place's settings: `set_starting_viewers` and
  `set_audience` refuse a place the hub does not hold as a connection or a hub chat conversation
  (`_hub_has`, over `held_places` of the composition root's `held_things`), and an event's place is
  neither. The work's mark is its label met with what its runs were shown.
- **A label read when the settings cannot be.** `start_level_now` reads a fault reading the place's
  settings as no one; `starting_viewers_now`, which fixes a hub chat message's and a line update's
  stamps, does the same. A message's stamp takes its speaker among its viewers where they name
  others and not that speaker (`speakers_under`, ADR-0417 §4:3), so an identified person's message
  fixed at viewers no one has that person as its privacy; an input whose every speaker is Unknown
  keeps privacy no one.
- **An unread block.** A block whose reading is missing contributes ADR-0417 §9's conversion of
  the people and the say the build gives it (ADR-0438 §2:3): a result built from records and shown
  raw, or one of a capability no ruling places, is no one's (`cut._raw_result_people`; "count as
  unread", `cut._raw_result_said`); a view of another work whose `built_from` is unset is
  `BuiltFrom((Recorded.unread(),))` (`planning._built`), no one's.
- **`export_domain` from PI-a.** It reads by the owner's `person` bound, which sees a record whose
  privacy is anyone or names the owner, and a one-domain bound that sees a record where
  `derived_home` gives its score that domain (ADR-0442 §8:4). A `Person` is held by its person's
  domain, a `Profile` with its `Person`, and a `ProfileChange`, `Pin`, `StyleMark` or
  `PersonSuggestion` with its `Person` and also by its own stamps (ADR-0442 §9:1, §9:3, §9:4;
  `_seen_own` in `memory/person_model_store.py`); a task by its stamps alone and an approval
  request by its stamps or its asker (`_tasks_seen`, `_requests_seen` in
  `planning/sqlite_store.py`). On `main` a person-model record was homed by its person's domain,
  and a task and a request by their `person`.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will record three outcomes of PI-a beyond ADR-0442 §14's rows: an event's work refused a later
note on a story it started wherever that story's privacy is not anyone, which production reaches
only on a fault; a work's records seen by no other sight after a fail-closed fallback, an
unreadable place's settings for an input no person sent among them; and an export placing a task
and a request by stamps and derived home, not by the person each is for. We will also order PI-a's
merge after the change that closes #4126.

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
  privacy is anyone, the `anyone` bound holds it, and the note is written. In production every
  event place is at its declared audience, since no command sets its settings (Context).
- **In production it is reached only on a fault reading the event's label** (§3:3), and only
  where the kinds' rows let the event's Unknown requester call `start_matter` and `note_matter`,
  which, by reading, the starting rows do not (`STARTING_ROWS` in
  `permissions/starting_tables.py`: the matter calls start at `weak` with Unknown may not), so a
  row the owner's commands set is needed as well.
- **In an engine whose mark is not recorded**, which tests alone build, the story is stored for its
  home's people, the owner, and the note is refused at every place.
- **In every case** the story is started and the event's episode written; only the note is refused.

**Why not ADR-0438 §3:4.** Where the label is not anyone, the trigger's own stamp is Unknown at the
label's viewers, so once §3:1 takes the activation's score alone the story's privacy is still not
anyone, and the `anyone` bound still does not hold it. Whether a work should hold a story it made
is a question of the design, left open (§7).

**Each engine, as run.** Each row was verified by a run of a probe on the tree of PI-a's branch at
`ac855b127`, driving the scripted event of `test_an_event_remembers_starts_a_story_and_notes_it`
(a `remember_fact` and a `start_matter`, then a `note_matter` on the story), the tables open to
anyone as that test's harness hands them. The probe is no test on that branch.

| Engine | Story's privacy | The note | Else |
| --- | --- | --- | --- |
| The phase harness's default: mark not recorded (`CutMode.COUNT`, send check counting) | The owner | Refused: "'S1' names nothing you were shown" | The story started; the episode written |
| Production's modes (both deciding, recall wired), the event's place at its declared audience | Anyone | Written (`done`), as on `main` | The same |
| Production's modes, the place's audience and starting viewers written as the owner alone straight into the fake settings store: a store state no command makes, so test-only | The owner | Refused | `remember_fact` and `start_matter` succeeded; the episode written |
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
> from PI-a, where that input is an event's or an unidentified sender's, the work's episode and
> whatever it writes are then seen by no sight but the writing activation's own, where a store
> records it as that record's maker.

> **Normative.** PI-a merges after the change that closes #4126, pull request #4127.

> **Normative.** §3:1 holds for each source until a lane gives the shape that source is rendered
> from the score its reader read (ADR-0438 §2:4), and §3:1 to §3:3 at the latest until the last
> lane.

The blocks §3:1 covers are named by what makes them, an unread view, and not by a list of
functions: on PI-a's branch, a result built from records shown raw, a raw result of a capability
no ruling places, and a view of another work whose reading is missing. On `main` the records such
a work wrote were held by their derived home, and the same fault left the work unable to send
under the deciding send check, its mark no one. From PI-a no other sight sees them, the owner's
work and the owner's act included, and `export_domain` exports them by neither domain: its
`person` bound does not see privacy no one. That export loss is this decision's outcome, not
ADR-0442 §14's row A4's, which names only a place or a connection whose starting viewers the
owner's commands set without the owner.

**A label that cannot be read.** §3:3 states what the code does today: `start_level_now` in
`orchestration/place_acts.py` reads a fault reading the place's settings as no one,
`_arrived_labels` in `orchestration/engine.py` gives an event's label of no one where that read
misses the event's deadline, and `starting_viewers_now` gives a hub chat message's and a line
update's stamps viewers no one on the same fault. No merged clause stated it. The comment in
`_arrived_labels` cites ADR-0420 §8:1 for it, and §8:1 does not say it: it says who sets a place's
starting viewers and audience. ADR-0393 §3:5's "no fault changes a place's settings" stands beside
§3:3 and is not its source. On the line, a fault in the intake record leaves an update not
admitted (`_line_labels_fixed`: "an input whose labels cannot be fixed is not admitted"), while a
fault reading the place's settings admits it with a label of no one. **An identified person's input
moves nothing:** its stamp takes its speaker among its viewers (`speakers_under`, ADR-0417 §4:3),
so its privacy is that person alone, and their sight sees what the work writes, as on `main`. The
last row of §2's table runs §3:3 for an event: its episode and the story it started are seen by no
other sight, the owner's act's included. For an unidentified sender's input it follows by reading,
not driven. On `main` such records were held by their derived home.

**What the guard shows, and no more.** `tests/app/test_composition_records_built_guard.py` on
PI-a's branch drives four of the capabilities whose results are built from records,
`search_memories`, `search_episodes`, `list_tasks` and `spawn_task`, through the production root,
and finds that they do not feed a raw result there: the owner's sight sees every record the work
wrote, and none has privacy no one. It shows nothing of the other capabilities built from records.

**A defect fixed at its source, and why §3:4 orders the merge.** On PI-a's branch an answer to an
offer builds its view from the offering work's entry read after the take's stop record, and an open
offer's block from an entry read afresh; each is unread where the offering work has ended, a
withdrawn answer among them (#4126), which is ordinary running. Pull request #4127, at its head
`9a8aa7223`, builds an answer's view and an open offer's block from the entry kept with the offer,
read when the offer was made. §3:1's outcome is *reached only on a fault* only once that change has
merged, so its row rests on §3:4.

### 4. What an export places by

> **Normative.** From PI-a until the last lane, `export_domain` places a record as ADR-0442 §8:4 and
> §9 have it: a `Person` and a `Profile` by the person's domain, a `ProfileChange`, `Pin`,
> `StyleMark` and `PersonSuggestion` by its `Person` and also by its stamps and derived home, and a
> task and an approval request by their stamps and derived home and not by the person each is for.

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
§14) where a place or a connection the owner's commands set gives it, and §3's where a fault does.

### 5. The rows

Each row is a case where PI-a decides otherwise than `main`, marked with one of: *only narrows what
a work may write to*; *only narrows; reached only on a fault*; *cannot occur*; *moves which export
holds it; nothing is lost*; *test-only*. "ADR-0420's own" says whether ADR-0420's text lists the
change; such rows are listed so they are seen, not ruled here.

| Case | `main` | PI-a | Mark | Rests on | ADR-0420's own | Pinned on PI-a's branch |
| --- | --- | --- | --- | --- | --- | --- |
| An event's work, and a later note on a story it started whose privacy is not anyone | Written: its sight the owner's (`_its_owner`), the story held by its derived home | Refused; the story started and the episode written | Only narrows what a work may write to; in production reached only on a fault reading the label (§3:3), and only with rows the owner's commands set letting Unknown call the matter calls; at every place in an engine whose mark is not recorded, which is test-only | §2; ADR-0420 §6:8; ADR-0438 §3:1, §3:2; ADR-0393 §5:2 | No: it follows from row A2 | The engine whose mark is not recorded: `test_engine_phases.py::test_an_event_remembers_starts_a_story_and_notes_it`, and `test_pi_a_outcomes.py::test_ruled_an_events_work_is_refused_a_note_on_the_story_it_started` over a fake story store and a score such an engine makes. Production's modes: none; §2's table |
| A work shown a block whose reading is missing, and every record it writes afterwards | Held by its derived home, and exported by it; the work unable to send, its mark no one | Seen by no sight but its own activation's, where a store records it as maker; exported by neither domain | Only narrows; reached only on a fault, once the change §3:4 names has merged | §3:1, §3:4; ADR-0438 §2:3; ADR-0420 §6:7 | No | `test_pi_a_outcomes.py::test_ruled_a_records_built_result_shown_raw_leaves_the_works_records_seen_by_none`; the guard, `tests/app/test_composition_records_built_guard.py` (§3's note) |
| An event's or an unidentified sender's input whose place's settings cannot be read when it arrives, and the work's episode and every record it writes | Held by its derived home, and exported by it | Seen by no sight but its own activation's, where a store records it as maker; exported by neither domain | Only narrows; reached only on a fault | §3:3; ADR-0393 §5:2 | No | None; §2's table, its last row |
| A person-model record with no stamp of the owner's, under `export_domain` | Exported by its person's domain | Exported by neither domain | Cannot occur: no production writer (§4) | §4:1; ADR-0442 §8:4, §9:3, §9:4 | No: ADR-0442's | None |
| A task with no stamp of the owner's, for the owner, whose privacy names the owner or anyone, under `export_domain` | Exported by the owner's domain, by its `person` | Exported by the shared domain | Moves which export holds it; nothing is lost; by reading | §4:1; ADR-0442 §8:4 | No: ADR-0442's | None |

**Changes that move no outcome here:**

- An event's work at its place's declared audience: its note is written, as on `main` (§2).
- An identified person's input whose place's settings cannot be read: its privacy is that person
  alone, and what the work writes is seen by their sight, as on `main` (§3's note).
- An event's work and the owner's hub chat conversations: recorded already, by ADR-0445 §13's row
  21.
- A record whose privacy names neither the owner nor anyone, given by a place or a connection whose
  starting viewers the owner's commands set without the owner: row A4 of ADR-0442 §14.

### 6. Relationship to earlier decisions

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0442 §14, its §3 note and its Consequences | Shown incomplete in unmarked text; read as rows this decision adds to | §5 |
| ADR-0442 §16:1 | Stands: this decision names the cases | Context |
| ADR-0442 §8:4, §9:1, §9:3, §9:4; §14's rows A2 and A4 | Applied and restated | §2, §4 |
| ADR-0420 §6:7, §6:8, §8:2 | Applied | §2, §3 |
| ADR-0420 §8:1 | Does not state §3:3, which the code's comment cites it for | §3:3 |
| ADR-0383 §7:4 | Applied: a store records an activation's episode, effects and requests as its own, and no story | §2:1, §3:1 |
| ADR-0438 §2:3, §2:4, §3:1 to §3:4; its §9's rows | Applied; §3:4 is not §2's ending | §2, §3, §4 |
| ADR-0417 §4:3 | Applied: a stamp takes its speaker among named viewers | §3:3 |
| ADR-0393 §5:2 | Applied: an event's label | §2, §3:3 |
| ADR-0393 §3:5 | Stands beside §3:3, and is not its source | §3:3 |
| ADR-0393 §5:1; ADR-0414 §2:6; ADR-0420 §6:2 | Read: they fix a label or an arriving stamp from its place, and say nothing of a place whose settings cannot be read, which §3:3 fills | §3:3 |
| ADR-0445 §7's note and §13's row 16 | Read: they record the same reading of `starting_viewers_now` for a chat as a fact of the code | §3:3 |
| ADR-0443 §5:1; ADR-0439 §9; ADR-0441 §12 | Applied: who writes a person-model record, and an entity requester's row | §4 |
| ADR-0445 §13's row 21 | Cited, not restated | §5 |

Of the related text §3:3 fills, ADR-0393 §5:1 and §3:5, ADR-0414 §2:6, ADR-0420 §6:2 and §8, and
ADR-0445 §7 and its row 16 were read, and none contradicts it; nothing else was searched for one.

**Why no header record on ADR-0442.** ADR-0082 §1's test: would a reader holding ADR-0442 alone
act differently, or read one of its clauses more widely than it now holds? Its unmarked text is
shown incomplete: its §3 note's "which only a place or a connection whose starting viewers the
owner's commands set without the owner can give", §14's "save row A4: every other stored privacy is
anyone or names the owner", and its Consequences' "PI-a changes nothing an owner's work is shown but
a record no place of the owner's gives unless the owner's commands set it so (A4)" each leave out
§3's faults. Under ADR-0089 §3:1 unmarked text supplies no obligation, so none of those sentences
binds a reader to act otherwise, and no marked clause of ADR-0442 becomes false: §2 and §3:1 follow
from ADR-0420 §6:7 and §6:8 and ADR-0442 §8 and §9 as merged, §4:1 restates ADR-0442 §8:4 and §9,
and §3:3 is a reading of the intake code that no clause of ADR-0442 speaks to. This decision is a
stacked addition, recorded here alone, as ADR-0445 §13's row 21 recorded an outcome of PI-a without
a record on ADR-0442. No marked clause of another decision becomes false.

### 7. What this decision leaves to others

- **An open point of the design**: whether a work holds a story it made, which would end §2. The
  coordinator's to bring to the owner if a use needs it.
- **The last lane**: the finished design's answer to what a place whose settings cannot be read
  should do (§3:3).
- **Whoever admits a writer of a person-model record with no stamp of the owner's**, where such a
  record would be exported by neither domain (§4): a tap at none (ADR-0438 §8's third row), a work
  writing a `StyleMark` or a `PersonSuggestion`, or a second person, each left to the lane or the
  decision that would admit it.
- **PI-a's changes**: every name, test and docstring, a test of §2's rows in production's modes
  among them.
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
  task is exported by neither is row A4's where a place the owner's commands set gives it.
- Given after this lane stopped a second time, on finding no merged clause behind it: §3:3, a
  label of no one where a place's settings cannot be read, as the coordinator's reading for the
  length of the build; and the starting rows of the matter calls as a further condition of §2 in
  production, accepted from this lane's reading.
- Given on a pre-review of this decision's draft: §3:4, the merge order; §3:3 narrowed to an
  event's and an unidentified sender's input; §4:1 restating ADR-0442 §8:4 and §9 whole; §2 in
  production reached only on a fault, no command setting an event place; the export by neither
  domain named in §3's rows; and §3:5's ending.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context, §2's
note, §3's notes and §4's notes, the line's intake among them; §2's table, run by this lane; §5's
rows and their marks; and §6's account of what was read and why no header record is owed.

## Consequences

- PI-a's reviewers read every outcome of its change in merged text: ADR-0442 §14's rows, ADR-0445
  §13's row 21, and §5's rows.
- An event's work cannot note again a story it started only after a fault reading its place's
  settings, and only where rows let it call the matter calls at all; at its declared audience,
  nothing changes.
- A fault that makes a work unread, or a place's settings that cannot be read when an event's or an
  unidentified sender's input arrives, leaves what it wrote seen by no one else and exported by
  neither domain; such a fault fed in ordinary running is a defect at its source (§3:2).
- PI-a waits for #4127 to merge (§3:4).
- An export of the shared domain may hold a task for the owner; no task is lost by it, and no
  person-model record is lost in production today.
- **Revisit** if a decision lets a work hold a story it made (§2:2), if a command comes to set an
  event place's settings, if a second person is admitted (§4), or if the build is deployed before
  the last lane.

## Alternatives considered

- **The first form of §2**: the story stored for its home's people in every engine and the note
  refused at every place, ending with ADR-0438 §3:4. Production's engine records the mark, so at an
  event place's declared audience the note is written, and where the label is not anyone the story
  stays so after §3:4 (§2's note).
- **An exception in the sight for a story a work made**: a rule beyond the rulings, and a design
  choice for a decision of its own (§7).
- **Widening a sight to hold records of privacy no one**: it would show a record no stamp lets
  anyone see; §3:2 fixes such a path at its source.
- **Marking §3:1's row "reached by an answer to an offer until #4127 merges"** in place of §3:4's
  order: it would let PI-a merge with an ordinary path to records no one sees.
- **An export placing a task by person, as on `main`**: it reads a record's home, which ADR-0442
  §8:4 keeps for the domain bound alone until the last lane.
