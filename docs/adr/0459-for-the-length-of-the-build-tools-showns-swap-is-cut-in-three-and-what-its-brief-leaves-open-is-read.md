# 459. For the length of the build, tools shown's swap is cut in three, and what its brief leaves open is read

- Status: Proposed
- Date: 2026-12-15
- Scope: lane PT-b, tools shown's swap (ADR-0445 §2:3, as ADR-0453 reads it), holding for the
  length of the build alone, each point until the moment §7 names for it. It states its status and
  scope (§1); the cut (§2); what the phase is handed to form a chat's stamp (§3); what the merged
  text already settles for PT-b's builders (§4); two outcomes no merged row lists (§5); what
  changes against `main` (§6); what ends when (§7); earlier decisions (§8); what it leaves (§9);
  and whose each point is (§10).
- Authorization: the coordinator's rulings of 2026-12-15, given to the lane that wrote this
  decision, which the coordinator assigned 0459, on a draft brief for PT-b and its drafter's notes
  of 2026-12-12; one limb of one ruling recorded as this lane read it, a reading the coordinator
  then accepted; and more given on a pre-review of the draft (§10). The work is owner-directed and
  under no milestone, by the owner's direction of 2026-12-06 that the one build needs none. No
  owner sentence is quoted here and none was asked: **every rule below is the coordinator's
  ruling, and every wording this decision's own** (§10).
- **A decision only; not a contract-surface decision.** It changes no Protocol, type, field,
  store, stored shape, wire frame or code, and fixes no Protocol member's documented meaning: it
  cuts a lane that builds in `orchestration/` and the composition root, and reads what the merged
  text leaves to that lane's brief.
- **Partially supersedes**, for the length of the build, ADR-0453 (§2:1) and ADR-0445 (§2:1, in
  *two changes, PT-a and PT-b*; and §2:5, in *PT-b merges after PT-a and after the last of PI-a,
  PI-b and PI-c*, for PT-b1 alone); and **amends** ADR-0453's unmarked Consequence *PT-b's
  reviewers read every outcome of its change in merged text* and its §2 note, in *No other piece
  leaves `main` working and moves nothing*, ADR-0445's unmarked Consequence *What changes for a
  person is little, and it is listed in §13* as ADR-0453 amended it, and ADR-0455's unmarked §2
  note, in *PT-b and PO-d2 follow the last of PI-b's changes*, and its §12 point, in *PO-d2 and
  PT-b merging after PI-b3c* (§8). It amends nothing else.

## Context

ADR-0445 §2:3 gives lane PT-b "the rest" of tools shown, and ADR-0453 §2:1 holds it to one change,
"not cut into a change of values read by nothing and a swap", for the reason its §2 note gives: "It
buys review size and not merge order: the first piece imports PI-b1's test, and PI-b1 merges after
PI-a." A brief for PT-b was drafted on 2026-12-12 against `main` at `34b8d1716`, with notes that
size the change at 5,000 to 7,500 lines and name a cut, a pick the brief made, pairs of clauses
that seem to pull apart, outcomes with no row and points a builder would guess. The coordinator
ruled them; the lane writing this decision checked each ruling against the merged text and the
code, and a pre-review of the draft brought more rulings (§10). ADR-0451 and ADR-0455 did the same
for PO-d and PI-b3.

**As read**, on `main` at `34b8d1716`, at `80a270534` for ADR-0458 and at `de48028eb` for
ADR-0457, each merged since; nothing below rests on ADR-0457. *Read* means read in the text or
the code; *evaluated* means run by this lane on `main`'s `core` and `orchestration/` functions, or
counted on its tree; *not driven* means no run through the engine or the composition root
establishes it.

- **What a first piece imports is merged.** PI-a, PI-b1, PI-b2 and PI-c are on `main`
  (`start_check.py`, `StartTest`, `PlanStore.place_messages`). ADR-0420 §10:4's test is
  `changes_nothing_at_start` and `score_changes_nothing_at_start` in
  `orchestration/start_check.py`, and PI-b2's `StartTest` in `orchestration/person_block.py` tests
  a score against the work's start and against its trigger's score both (`StartTest.shows`), which
  is ADR-0453 §3's note's "test read against the start without the live stamps".
  `person_block.start_test` returns none once `looks_narrower` holds (ADR-0454 §3:2). PI-b1's named
  test, `test_only_the_person_block_reads_the_values_or_the_start_test`, watches imports of
  `start_check` and five attribute names, none of them `StartTest`'s. *Read.*
- **The filter's pieces and their readers.** `orchestration/could_use.py` has one importer in
  `src`, `orchestration/phase_path.py`. The ceiling in `orchestration/say_check.py` (`would_carry`,
  `CeilingOffer`, `ceiling_subject`, `ceiling_offer`, `ceiling_offer_counted`) is read in `src` by
  `phase_path.py` and by itself; `CheckSubject` by `phase_path.py`, `say_check.py`, `could_use.py`
  and `checked`; `check_call` and `checked` in `orchestration/permission_check.py` by
  `could_use.py`, and that module's `check_confirmed` by `checked`; `tap_runs_for` in
  `orchestration/work_facts.py` by `could_use.py` alone, and `check_runs_for` by
  `PhaseWorking.check_subject` alone; `CHECK_NEEDS_A_YES`, outside `core`, by `could_use.py` alone.
  Beside them, what only they read: `WouldCarry`, `_authored`, `_ADMITTED`, `_AUTHORED`,
  `_level_code`, `_ceiling_runs` and `CEILING_OFFER_COUNTED` in `say_check.py`, `_voice` and
  `_allowed` in `permission_check.py`, and `_admitted` in `work_facts.py`, with imports of each
  module that nothing else there reads. In `phase_path.py`, `PhasePath._narrowed` and the members
  only it reads (`_ceiling`, `PhaseWorking.check_subject`, `ceiling`, `could_show`, `tables_read`,
  `texts_offered`, `_records`, `_tables_now`, `_owner_of`, `had_connections`) read the pieces, as
  `PlanningInputs.could_use`, `plan()`'s narrowing, `PlanningInputs.shows` and `LookUpScope.shows`
  read the filter's answer. No piece reads a symbol ADR-0420 §4:10 or ADR-0451 §7:1 has PO-d2
  remove. *Read, by `git grep` on the tree.*
- **The tests that read them.** Of a piece alone: `test_could_use.py` (815 lines) and
  `test_say_check_ceiling_offer.py` (326) whole; parts of `test_permission_check.py`,
  `test_say_check.py` and `test_work_facts_check.py`; assertions on `check_runs_for` or
  `tap_runs_for` in `test_facts_and_sight_decide.py`, `test_q1_outcomes.py`,
  `test_tap_carries_authority.py` and `tests/world/test_household_who_is_speaking.py`; and
  `WouldCarry` as a test value in `tests/orchestration/say_support.py` and
  `test_authorizer_say_check_decides.py`. Of what PT-b2 removes or the outcomes it moves:
  `test_offer_at_the_ceiling.py` (736), `test_planning_could_use.py` (111), the parts of
  `test_phases_check.py` and `test_facts_and_sight_decide.py` that read `check_subject` and
  `had_connections`, the ceiling's counted event in `tests/app/test_composition_authority_switch.py`,
  and `test_a_persons_own_place.py`'s account of `could_use`. *Read, by `git grep`.*
- **What PT-b3 then takes.** In `src`, about 1,200 lines (`could_use.py` whole, 823, and 188, 120
  and 67 lines of the named symbols and what only they read in the other three); in tests, the two
  whole files of 1,141 lines and parts of the others: about 2,600 to 3,300 lines in all, nearly
  every one a removal, the rest the two helpers that read `WouldCarry` made to read none. The
  drafter's 2,800 is that order. *Evaluated* by counting the files and the symbols' spans; which
  test functions go is the lane's.
- **The reads a chat's stamp needs.** `place_acts.starting_viewers_now` reads a fault reading a
  place's settings as viewers of no one and one reading its carrier as an unidentified carrier, and
  `place_acts.viewers_resolved` reads a fault reading a group as no members; `starting_viewers_of`
  is pure, and `carrier_of` and `resolved_strictly` raise on a fault. `place_acts.whose_own`, which
  the engine attaches to the phase (`PhasePath.attach_audiences`), answers `HOLDER_UNREAD` for a
  missing record and for a fault alike, `None` for a record naming no person, and the person
  otherwise. `PhasePath._records`, the one reader of the phase's own `things`, goes with
  `PhasePath._narrowed`. The engine holds the place settings store and the identity store; the phase
  holds neither. `Engine._shown_connections` lists the recent conversations, the origin among them
  where it is a conversation, the line's chat, the schedule, the approvals and the accounts.
  *Read.*
- **An entity's message.** `arrived_message_score` scores a message by `message_said`, and
  `sender_said` gives every sender but the owner, an entity among them, a stranger's say at none,
  so an entity requester's work's score holds Unknown's voice, which the authority check reads
  (ADR-0453's Context, *evaluated* there). The matter calls' starting rows are the default row at
  `weak` and none for Unknown (`STARTING_ROWS` in `permissions/starting_tables.py`). *Read.*
- **A starting privacy and a group's members.** A work's starting privacy is the privacy of the
  stamps of the inputs that started it, and an approve's work's is its request's
  (`ActivationState.starting_privacy`); it is never read again. A hub chat message's stamp takes
  its place's starting viewers, each group resolved to its members, at the transcript write
  (`Engine`'s write path, `viewers_resolved`), before the chat's reader takes it in; a line
  update's label is fixed at its first intake and kept when the intake is retried
  (`Engine._line_labels_fixed`). ADR-0453 §5:1 resolves a chat's viewers to the group's present
  members when its stamp is formed. `viewers_cover` of a default chat's viewers over a starting
  privacy that names a provider since removed from the group is false, and over a starting privacy
  of anyone, or of the owner and another person, is false. *Evaluated* on `main`'s `core`.
- **What `main` withholds.** `ConnectionSearch.search` returns connections (`ConnectionsFound` of
  `ConnectionShown`: a place, its kind, its state), no record a chat holds. `main`'s
  `CouldUse.shows` withholds a place that takes a text where a `send_text` into it could not run at
  the work's rows, a text needing a yes being one only where a card could ask about it, never in a
  work that is no person's (`_a_card_could_ask`); nothing is weighed where the tables cannot be
  read; and `CouldUse.finds` withholds the requester's own place where a text to oneself could not
  run. *Evaluated*, through `could_allow` and `connections_it_could_use` over the starting tables:
  for a work that is no person's, a stranger's and one whose requesters hold the owner beside
  Unknown, the line's chat and a hub chat conversation are shown under the starting rows and
  withheld once Unknown's row on `to_household` is removed; an owner's work is shown both either
  way.

**Words** are ADR-0420's, ADR-0445's and ADR-0453's: the test, the start, the starting privacy, the
entry, a chat's classification, the build, the last lane. **PT-b1**, **PT-b2** and **PT-b3** are
§2's. **The pieces** are what ADR-0445 §11:2 names and the built pieces §11:1 there has go whole
(ADR-0441 §9:1's "and what those need"), with every symbol, import and test that only they read;
the Context lists the known ones, not exhaustively. A bare section reference, such as §2:3, is to
this decision.

## Decision

We will build PT-b as three changes: a chat's stamp and its classification as functions read by
nothing, which may merge before PI-b3; the swap, after PI-b3c; and the deletion of the pieces the
swap leaves read by nothing but one another, after it. We will have the phase form a chat's stamp
from its record, through its own `things`, and from one reader the engine attaches that answers a
fault as a fault; record two outcomes of the swap that no merged row lists; and say what the
merged text already settles for PT-b's builders, when each point ends and what each changes
against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2, §3 and §5 hold from this decision's merge, each until the moment §7 names for
> it and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core` type,
> field, value, stored shape or wire frame.

### 2. The cut

> **Normative.** PT-b is built as three changes, PT-b1, PT-b2 and PT-b3, each one lane and one pull
> request, each leaving `main` working and each bumping `PROTOCOL_VERSION` where ADR-0124 §9:2
> requires it.

> **Normative.** PT-b1 builds what nothing reads: a chat's own stamp formed from the values
> ADR-0453 §5:1 names, or not formed where a read §5:2 there names failed, and the chat's
> classification by ADR-0420 §10:4's test as PI-b built it, with ADR-0445 §7:2 and ADR-0453 §3:1,
> each a function of its arguments alone in `orchestration/`, with its tests and a named test that
> fails where any module in `src` reads them; it attaches, keeps, offers and shows nothing.

> **Normative.** PT-b2 builds the swap, every other rule ADR-0445 §2:3 gives PT-b, with ADR-0453 §3
> to §7, §3 here and the rows ADR-0445 §13, ADR-0453 §9 and §6 here give it; it removes every
> reader in `src` of the pieces, and `PhasePath._narrowed` with each member of
> `orchestration/phase_path.py` that only it reads and `PhasePath`'s `tables` parameter (ADR-0453
> §6:2); it rewrites PT-b1's named test to name PT-b2's readers; and it writes a named test that
> fails where any module in `src` but the pieces reads one of them.

> **Normative.** PT-b3 deletes the pieces and the tests that read them, makes each test helper that
> reads one read none, changes nothing else but text that names them, and moves no outcome; it
> makes PT-b2's named test fail where any module in `src` names a piece.

> **Normative.** PT-b1 merges after PI-b2 and may merge before PI-b3; PT-b2 merges after PI-b3c,
> as ADR-0445 §2:5's first limb has it; and PT-b3 merges after PT-b2.

> **Normative.** Each "PT-b" a merged clause names reads as the three changes together, ADR-0445
> §2:3 and §11:2 among them; each "from PT-b", "before PT-b", "at PT-b", "after PT-b", "until PT"
> and "when PT-b merges", and ADR-0445 §2:6's *PT-b's merge*, reads as from, before, at, after,
> until or when the change that builds its clause merges, as §2's table names it, which is PT-b2
> for every clause but those the table gives PT-b1 or PT-b3; and ADR-0445 §2:5's *whichever merges
> second* and ADR-0451 §12's *whichever of PO-d2 and PT-b merges second* read as PT-b2 for what
> the swap rewires and as PT-b3 for a helper that reads a piece.

**Which change builds which clause.**

| Clause | Change |
| --- | --- |
| ADR-0453 §5:1's stamp and §5:2's *the stamp is not formed*, over values read by others; ADR-0445 §7:1 and §7:2's classification, with ADR-0453 §3:1; ADR-0420 §10:4's test applied to a chat's stamp | PT-b1 |
| ADR-0420 §10:5's *nothing filters what a work is offered or shown by authority*, its offer and `LookUpScope.shows`; every other rule ADR-0445 §2:3 lists, ADR-0445 §11:1 save the limbs below among them; ADR-0453 §3 to §7; §3 here; the readers of the pieces removed; ADR-0445 §13's rows 1 to 16 and 18 to 20, ADR-0453 §9's R1 to R10, and rows Z1 and Z2 here; ADR-0445 §15's *closable when PT-b merges* for #4050 and #3959 | PT-b2 |
| ADR-0445 §11:1's *go with `orchestration/could_use.py`*, *go whole* and *ADR-0418 §10:1 and §10:3 bind from then*, §11:2's deletions and §11:4's *loses its last reader at PT-b*; ADR-0420 §10:5's *`capabilities_it_could_use`, `connections_it_could_use`, `records_it_needs` ... read no row and no line*; ADR-0441 §9's *until PT* and ADR-0441's record on ADR-0418 §10:1 and §10:3, *until the lane that removes the authority filter* | PT-b3 |

**Why the cut meets ADR-0420 §12:1.** §12:1 reads "each lane swaps the mechanism it replaces whole,
leaving no reader of it". Its lane is ADR-0420's PT, and ADR-0445 §2:6 has it met by PT-b for the
authority filter, which §2:6 here reads as the change that swaps it, PT-b2. PT-b2 alone leaves no
reader of what it replaces outside the filter it removes: from it nothing in `src` reads the
filter's answer or any piece but the pieces themselves, which §2:3's named test enforces, so
nothing is offered or shown by authority. What stands after it is the removed mechanism's own code,
run by nothing, `could_use.py` reading `check_call`, `checked`, `CheckSubject` and `tap_runs_for`
(the Context), which PT-b3 deletes as ADR-0445 §11:2 has it. No clause in force between the two is
breached: each limb that speaks of the pieces themselves, that they go, that no caller reads them
or that they read no row, is PT-b3's by §2's table, and ADR-0441's record on ADR-0418 §10:1 and
§10:3 keeps them "until the lane that removes the authority filter", read the same way. ADR-0441
took that record because live code read a swapped mechanism's pieces; here none does. ADR-0451 kept
PO-d's removals in its swap by its own §2 note, which binds no other lane. PT-b3 is removals and the
helpers made to read none, so the cut is in three and not in two. *Read*; the readers found by `git
grep`.

**Why PT-b1 may merge now.** ADR-0453 §2:1's reason was merge order: the first piece imports PI-b1's
test, then unmerged. PI-a, PI-b1 and PI-b2 have merged, so a first piece buys merge order as well as
review size. It moves nothing: no module in `src` reads it, and it keeps no step, so `HUBS_SHOWN`
and every score are as on `main`. ADR-0445 §2:5 orders PT-b after PI by ADR-0420 §12:2 as ADR-0442
§3:6 reads it, and lets PT-a merge before PI on ADR-0444 §2's reason, that an "after" orders a
change that alters what a call does, what is sent or what a model is shown; PT-b1 alters none, so
§8 records §2:5 superseded in part for it, as ADR-0451 recorded ADR-0444 §2:8 for PO-d1. ADR-0449
§2:7 merges PT-b "only as ADR-0444 §2:8 and ADR-0445 §2:5 order them", so it follows that record
and takes none; ADR-0420 §12:2's *PT after PI* is read for PT-b1 as ADR-0445 §2:5 read it for
PT-a.

**What each touches.** PT-b1 is a new module and its tests, no file PI-b3b, PI-b3c or PO-d2
touches, where it reads the test through `StartTest`: a module importing `start_check` must be
named in PI-b1's named test, which PI-b3b may change (§9). PT-b2 is the swap ADR-0453 sized, and
shares `phase_path.py`, `planning.py`, `lookups.py`, `engine.py` and `activation_state.py` with
PI-b3b and PO-d2. PT-b3 touches the four modules of the pieces and the tests that read them, among
them `tests/orchestration/say_support.py`, which ADR-0451 §12 names among the helpers whichever of
PO-d2 and PT-b merges second rewires: §2:6 reads that as PT-b3 for its `WouldCarry`. **Sizes**:
PT-b3 as the Context counts; PT-b1 and PT-b2 are not written, and the drafter's estimates for them,
600 to 1,000 and 2,500 to 4,000 lines, are not checked here.

### 3. What the phase is handed to form a chat's stamp

> **Normative.** PT-b2 forms a chat's own stamp in the phase: its speaker from the chat's thing
> record, read through `PhasePath`'s own `things` (ADR-0453 §6:2), and its viewers from one reader
> the engine attaches, built on its own place settings and identity stores, which answers a place's
> starting viewers with each group they name resolved to its present members, or raises on every
> fault ADR-0453 §5:2 names but the record's, and never answers a fault with viewers.

**Why.** ADR-0453 §12 leaves to PT-b's brief whether the phase is handed the reads or "has the
engine form the stamps it lists". ADR-0453 §6:2 keeps the phase's `things` "to read a chat's
record", whose one other reader goes with `_narrowed` (the Context); and the engine does not list a
list's place, an asked place, a search's result or an item's `where`, each of which the phase must
also classify (ADR-0445 §7:2, ADR-0453 §4:2). So the phase forms every chat's stamp and is handed
what it cannot read, as it is handed `whose_own` and the audience. **The faults.**
`starting_viewers_now` and `viewers_resolved` read a fault as narrower viewers, which ADR-0453 §5:2
forbids, so the reader is built on reads that raise, such as `starting_viewers_of` with
`carrier_of` and `resolved_strictly` (the Context). A record that is missing and one that cannot be
read are one case for ADR-0445 §7:1 and §7:2, as `whose_own`'s `HOLDER_UNREAD` already holds them;
§3:1 reads the record through `things` because ADR-0453 §6:2 says so. **Trust marks.** ADR-0453
§6:1 already rules them: the marks where the phase can read them, and an empty set for each person
requester where it holds no identity store; with §3:1 it holds none, unless PT-b2 also attaches a
reader of the marks, and its note found that no answer changes in this build either way.

### 4. What the merged text already settles

Points a builder would otherwise guess. Each is read in the merged text or the code, which leaves
one reading, so none is a rule here.

- **No lift after understanding's ask.** ADR-0454 §3:2 lifts ADR-0454 §2:2, the part test, once
  the ask answers; nothing lifts ADR-0420 §10:4 for a chat, and ADR-0453 §4:1 and §4:2 classify a
  chat once, when it is first shown, "and no later round classifies it again". So a chat first
  shown after the ask is tested against the start as one shown before it, and `start_test`'s none
  after the ask is the person block's answer, not a chat's: PT-b2 builds the test from the work's
  state, or holds the first pass's, and its reader is named in PI-b1's named test where it reads
  what that test watches.
- **Where a classification is held.** ADR-0453 §4:1 fixes it "for the work", §4's note has a re-run
  classify nothing again, and §4:3 has a taking work take none: it is held beside the kept steps on
  the work's state, kept across the work's passes and not carried by `take_inputs`. Pinned by a
  re-run, a join and a takeover.
- **An item's `where`.** ADR-0453 §7:2 and §7:3 read a conversation outside the recent listing
  through the store bound to the work's sight before it takes a label or an entry, and ADR-0453
  §12 puts that read in `_Request._where` and `_Request._built_entry`. Both are synchronous and
  render from `PlanningInputs`, whose `shows` is a synchronous callable and which holds no store
  (`orchestration/planning.py`), so the phase reads every such place before planning renders and
  hands planning the answer. Pinned by rows R8 and R10 and a stranger's reply into its own origin.
- **`HUBS_SHOWN`.** It is built from every `ShownSource` member and holds every work's steps from
  admission; ADR-0453 §4:1 keeps a chat's stamp "not at admission", so a member that marks a chat's
  stamp stays out of it. Pinned by `tests/orchestration/test_the_hubs_stamps.py`.
- **ADR-0453 §6:2 and §12.** §3 settles their pair.
- **ADR-0453's row R6 and ADR-0456 §4's note.** R6 offers a work that is no person's every
  declaration with "no call moves"; ADR-0456 §4's note has an entity's voice pass the matter calls'
  default row, evaluated through a harness ruling that allowed the call. They agree on `main`: an
  entity requester's work holds Unknown's voice and the matter calls give Unknown no row (the
  Context), and the check reads every voice the score holds, so such a call is refused at the check,
  as a call naming what was not offered reached the same check on `main` (ADR-0368 §8:5); and where
  a row the owner's commands set lets it pass, ADR-0456 §4:1 has it write nothing, in `main`'s words.

### 5. Two outcomes no merged row lists

> **Normative.** From PT-b2, rows Z1 and Z2 of §6 stand for the length of the build as outcomes of
> tools shown's swap, in production composition with one person admitted.

**Row Z1, found.** ADR-0445 §13's row 13 names "A task set before a common provider was removed".
The same holds of every work whose starting privacy names a provider removed since: its starting
privacy was fixed from stamps resolved when each input was written or first taken in, while a
chat's viewers are resolved when its stamp is formed (the Context). The class is wider than
providers: a place whose starting viewers the owner's command set to anyone, or to the owner and a
person `create_person` made (ADR-0429 §5:3), neither of which ADR-0420 §8:4 refuses, starts a work
whose starting privacy no default or sensitive chat's viewers cover. Z1 records the class by its
condition.

**Row Z2, found.** ADR-0445 §3:1 offers every listed chat of the owner's "whatever its start holds";
`main` withholds one wherever a text into it would be refused, or would need a yes that no card can
ask, at the work's rows (the Context). Where that, and not the chat's stamp, was the reason, the
work is shown the chat from PT-b2 and the text is answered as on `main`. ADR-0445 §13's row 8 names
a hub chat conversation needing a yes in a person's work, and rows 3 and 4 a text that passes; the
case of a work that is no person's under rows the owner's commands made stricter is named by none.
**What the work is shown**: the chat's Connections entry alone, by the entry where its stamp fails
the test and at its own stamp where it passes, both rendered by `_Request._entry`, never anything
the chat holds (ADR-0445 §4:2, §5:1). **What is sent**: nothing `main` does not send; the text is
refused at the check, or not done with no request raised (ADR-0441 §6:2), as ADR-0453 §9's note on
R8 evaluated for Unknown's voice short of its row.

**A chat first met by a search or an item's `where` whose own stamp passes, where `main` withheld
it.** In a person's work, `main` withholds such a chat only where a text into it could not run at
rows the owner's commands made stricter, where the tables cannot be read, or, for the requester's
own place a search reaches, where a text to oneself could not run (the Context); ADR-0445 §13's
row 8 names the first by its condition, "rows made stricter by command", row 9 the second, and
§13's *Changes that move nothing a call does* the third (#3959). In a work that is no person's,
Z2's condition holds it. What a search returns is a connection, not what the chat holds, so a search
finding it is a showing those rows name. A cause none of them names is a case PT-b2's lane stops
on.

### 6. What changes against `main`

Marked as ADR-0445 §13 marks. "Listed" says whether a merged row lists it.

| Row | Case | `main` | From PT-b2 | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Z1 | A work, and a chat of the owner's whose viewers, its groups' present members named, do not cover the work's starting privacy, in a case ADR-0445 §13's rows 1, 3, 4, 13 and 21 and ADR-0453 §9's R1 to R4 and R9 do not name. Known cases, not exhaustive: a work that is no task's firing whose starting privacy names a common provider `set_group_members` removed after the stamps it reads were fixed (a hub chat message written before the removal and taken in after it; a line update whose intake fixed its label before the removal and is retried after it; a removal between a work's admission and the round that first lists the chat; an approve's work whose request was asked before it); and a person's work in a place whose starting viewers the owner's command set to anyone, or to the owner and a person `create_person` made | Shown; found by a search where its ceiling and its sight let it | Shown by the entry; not found by a search; a text into it offered and checked as on `main` | Only narrows what is shown | ADR-0445 §4:2, §5:1; ADR-0453 §5:1 | No: row 13 names a task alone | The coverings evaluated on `core`; the routes read, not driven |
| Z2 | A work, and a chat of the owner's the hub lists to it, that `main` withholds because a text into it would be refused, or would need a yes no card can ask, at the work's rows, and not because of the chat's stamp. Known cases, not exhaustive: a work that is no person's (a stranger's, an event's, or one whose requesters hold the owner beside Unknown) and the line's chat, or for the last a hub chat conversation its sight holds, under rows the owner's commands made stricter, such as Unknown's row on `to_household` removed | Not shown; a text naming it meets no label | Shown, its Connections entry alone; a text into it offered and refused at the check, or not done with no request raised, as a call naming it reached the check on `main`; nothing sent `main` does not send | Something is now shown that was not; the refusal stays | ADR-0445 §3:1, §4:2, §5:1, §5:2; ADR-0420 §10:5 | No: row 8 names a hub chat conversation in a person's work | `main`'s withholding evaluated through `could_allow` and `connections_it_could_use`; the check's refusal as ADR-0453 §9's note on R8 evaluated it; not driven |

**Changes that move nothing shown:** PT-b1 (§2:2); PT-b3 (§2:4); §3, against ADR-0453 §12's other
option; and §2:6's readings.

### 7. What ends when

| Point | Ends |
| --- | --- |
| §2 | When PT-b3 merges |
| §3 | At the latest the last lane, with ADR-0453 §5 and §6:1 |
| §5 and rows Z1 and Z2 | At the latest the last lane, as ADR-0453 §8; Z2 also with a decision that rules what a work is shown of a chat it may send into (ADR-0445 §12's row on §3 and §4) |

### 8. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0453 and ADR-0445 and in a dated header note on each, and its amendments in dated header notes
> on ADR-0453, ADR-0445 and ADR-0455 alone, atomically with this ADR under ADR-0070 and ADR-0082,
> preserving their ratified bodies; the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0453 §2:1 | **Partially superseded** for the length of the build: PT-b is three changes, the first a change of values read by nothing | §2:1, §2:2 |
| ADR-0445 §2:1, in *two changes, PT-a and PT-b* | **Partially superseded** for the length of the build: PT is four changes, PT-b built as three | §2:1 |
| ADR-0445 §2:5, in *PT-b merges after PT-a and after the last of PI-a, PI-b and PI-c* | **Partially superseded** for the length of the build, for PT-b1 alone: it may merge before PI-b3 | §2:5 |
| ADR-0453's Consequence *PT-b's reviewers read every outcome of its change in merged text: ADR-0445 §13's rows and §9's*; ADR-0445's Consequence *What changes for a person is little, and it is listed in §13*, as ADR-0453 amended it | **Amended**: rows Z1 and Z2 are in neither | §5, §6 |
| ADR-0453 §2's note, in *No other piece leaves `main` working and moves nothing* | **Amended**: PT-b3 is such a piece | §2:4 |
| ADR-0455 §2's note, in *PT-b and PO-d2 follow the last of PI-b's changes (ADR-0445 §2:5, ADR-0451 §2:5), so PI-b3c*; §12's point, in *PO-d2 and PT-b merging after PI-b3c* | **Amended**: PT-b1 may merge before PI-b3 | §2:5 |
| Each "PT-b" of a merged clause: ADR-0445 §1:2, §2:3, §2:6, §3:1, §8:1, §9:1, §10:3, §10:4, §11:1, §11:2, §11:4, §12, §14:1 and §15; ADR-0453 §1:2, §6:2, §8:1 and §10; ADR-0449 §2:2, §2:7 and §7:2; ADR-0447 §2:1; ADR-0451 §2's note and §12; ADR-0452's and ADR-0456's notes; ADR-0441 §9 and its record on ADR-0418; the header records ADR-0445 wrote | Read by §2:6 | §2 |
| ADR-0420 §10:5, §12:1, §12:2; ADR-0418 §10:1, §10:3; ADR-0441 §9; ADR-0444 §2's note; ADR-0451 §2:4 | Applied: the swap whole in PT-b2, the pieces gone in PT-b3, PT-b1 before PI-b3 | §2's notes |
| ADR-0453 §5, §6:1, §6:2, §12; ADR-0445 §7:1, §7:2 | Applied: what the phase is handed | §3 |
| ADR-0454 §2:2, §3:2; ADR-0453 §4, §7, §12; ADR-0456 §4; ADR-0368 §8:5 | Read: what the merged text settles | §4 |
| ADR-0445 §3:1, §13's rows 3, 4, 8, 9 and 13 and its *Changes that move nothing a call does*; ADR-0420 §8:4; ADR-0429 §5:3; ADR-0441 §6:2 | Read: what rows Z1 and Z2 add, and what the merged rows already hold | §5 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause. A reader holding
ADR-0453 §2:1 alone would brief PT-b as one change; one holding ADR-0445 §2:1 alone would brief PT
as two; and one holding ADR-0445 §2:5 alone would hold PT-b1 behind PI-b3c, which §2:5 here does
not. Those three are marked, so each takes a partial supersession on its status line and in a dated
note. ADR-0453 §2's note and its alternative *Cutting PT-b into values first and the swap* give the
reason §2:1 rested on, and the record on §2:1 says why it no longer holds. The two Consequences,
ADR-0453 §2's note's *No other piece*, ADR-0455's note and its point are unmarked text §2, §2:5 and
rows Z1 and Z2 make false, which supplies no obligation (ADR-0089 §3:1), so each is amended under
ADR-0070 §1 in a dated note; on ADR-0453's, ADR-0445's and ADR-0455's lines, each led by
`Partially superseded by`, the amendment sits in the note alone (ADR-0082 §1, §2). Every other
clause naming PT-b, or PT's *until*, stays true read by §2:6, and ADR-0449 §2:7 follows ADR-0445 §2:5 as recorded. **What was searched**: every ADR that
names PT-b, by `grep`: ADR-0309, ADR-0368, ADR-0414, ADR-0420, ADR-0424 and ADR-0440 (each in a
header record ADR-0445 wrote), ADR-0445, ADR-0447, ADR-0449, ADR-0451, ADR-0452, ADR-0453, ADR-0455,
ADR-0456 and ADR-0457 (§3:1's *until PT-b ends it there*); and ADR-0441 and ADR-0418 for *until PT*.

### 9. What this decision leaves to others

- **The coordinator**, as duties owed and not rules:
  - Rows Z1 and Z2 told to the owner: Z1 as an outcome that only narrows what a work is shown, Z2
    as one that shows a work that is no person's a chat's entry and sends nothing new.
  - The order beyond §2:5: PT-b2 in either order with PO-d2. A change that merges between PT-b2 and
    PT-b3 and changes any symbol the pieces import, such as `text_kind`, `takes_text`,
    `asked_on_a_card`, `sorted_kind`, `BROKEN`, `EMAIL_ACCOUNT_KIND`, the approvals' and the Task
    Scheduler's capability sets, `current_name`, `call_thing`, `table_of`, `place_connection`,
    `ConnectionShown`, `Ticket`, `ApprovalTap`, `WorkFacts`, the audience callable's shape, or the
    members of `ActivationState` the ceiling reads (`work_facts`, `trigger`, `joined`, `sureness`;
    `activation_state.py` is shared with PI-b3b and PO-d2), must keep the pieces compiling; merging
    PT-b3 straight after PT-b2 avoids it.
  - Before PT-b2 is briefed, once PI-b3b and PI-b3c merge: the base and every symbol its brief
    names; `StartTest`, `start_test` and `ActivationState.start_score` as PI-b3b leaves them, and
    PT-b1's reader of them where PT-b1 has merged; `PhasePath`'s look-ups scope call and
    `LookUpScope`, whose `keeps` PI-b3b changes and whose `shows` PT-b2 does; PI-b1's named test's
    text; that PI-b3c's privacy ground reads run blocks and not a kept chat stamp; what ADR-0457
    §3:1 keeps of `owner_records`, at every reader until PT-b ends it on `search_connections`; and
    which of PO-d2 and PT-b2 merges second.
- **PT-b1's brief**: every name, module and test; reading the test through `StartTest`, so that
  no module but the person block imports `start_check`; each fault ADR-0453 §5:2 names, and viewers
  not naming the record's person (ADR-0445 §7:1), given as "not formed"; its named test.
- **PT-b2's brief**: the draft brief of 2026-12-12 less PT-b1's and PT-b3's parts, with §3 and §4
  here; the harness traps ADR-0453 §12 names; §2:3's two named tests; rows Z1 and Z2 pinned by tests
  named for them, Z2 on a fixture whose rows the owner's command made stricter.
- **PT-b3's brief**: the pieces by their condition, the Context's lists as known cases; the tests
  that read them; `say_support.py` and `test_authorizer_say_check_decides.py` made to read no
  `WouldCarry`, in step with PO-d2's use of `say_support.py`; and the named test; nothing else.
- **ADR-0458** (merged): its §9:1 offers its declarations "to every work as ADR-0420 §10:5 and
  ADR-0445 §10:3 have it", so the offer PT-b2 builds holds them as it holds every declaration; the
  draft's limit to a work one of whose requesters is a person did not survive into it.
- **ADR-0457** (merged): its §3:1 keeps `owner_records` at every reader, `search_connections`
  among them until PT-b ends it there, which §2:6 reads as PT-b2; nothing here rests on it.
- **The owner**, as the merged decisions already leave to them: ADR-0445 §15's and ADR-0453 §12's
  items, which this decision does not touch.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 10. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-15:

- As given and checked by this lane against the merged text and the code: the cut in three, its
  order and the named tests (§2:1 to §2:5), with PT-b3's size counted and ADR-0420 §12:1 tested
  against it; what the phase is handed (§3:1); row Z1's first known case (§5, §6); and the duties
  and points of §9.
- Recorded as this lane read it, then accepted by the coordinator: the ruling read each "from PT-b"
  as from PT-b2, which would have put ADR-0445 §11:1's *go* limbs, its §11:2 deletions and ADR-0418
  §10:1 and §10:3, as §11:1 binds them, in PT-b2, against the ruling's own PT-b3; §2:6 reads each as
  from the change that builds its clause. The ruling's "order against PO-d2 in ADR-0451 §2:5" is
  ADR-0445 §2:5's second sentence and ADR-0451 §12's point: ADR-0451 §2:5 orders PO-d2 after PI
  alone.
- Given on a pre-review of the draft: the pieces by their condition, with what only they read and
  the helpers PT-b3 may change (§2:4 and the Words); §2:6's gloss stated as §2's table states it,
  each limb PT-b3 builds listed; row Z2, by its condition, told to the owner with Z1; the ground for
  ADR-0420 §12:1 laid on PT-b2 alone; and the corrections to the Context's facts and the minor
  readings.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and the
notes; the account of what the merged text settles (§4), the pairs of clauses among it; row Z1's
second known case, the class it is stated by, and Z1's and Z2's marks; §7's endings; and §8's
account of the records.

## Consequences

- PT-b1 can be built, reviewed and merged now, moving nothing; PT-b2 is the swap, reviewed against
  ADR-0445 §13's rows, ADR-0453 §9's and rows Z1 and Z2; PT-b3 is removals, reviewable by "nothing
  reads it".
- Between PT-b2's merge and PT-b3's, `main` holds the filter's pieces, run by nothing.
- A chat's stamp is formed in the phase, and a fault reading its place's settings, a group or its
  carrier's link leaves it unformed, never narrower.
- Two outcomes no merged row lists are told to the owner: Z1, which only narrows what a work is
  shown, and Z2, which shows a work that is no person's a chat's entry and sends nothing new.
- **Revisit** if PT-b3 is found to need more than removals and the helpers made to read none (then
  PT-b is two changes, PT-b1 and a swap with the deletions), if a cause of `main` withholding a chat
  that §5's notes do not list is found, or if a route to row Z2 is found that shows what a chat holds
  or sends a text `main` refuses.

## Alternatives considered

- **PT-b as one change (for §2).** Some 5,000 to 7,500 lines reviewed at once, and nothing of it
  merged before PI-b3c.
- **PT-b in two, PT-b1 and a swap carrying the deletions (for §2).** About 2,600 lines more in the
  swap, nearly all removals, for nothing PT-b3's split leaves unmet; kept as the fallback the
  Consequences name.
- **Each "from PT-b" as from PT-b2 (for §2:6).** It puts ADR-0445 §11:1's *go* limbs and §11:2's
  deletions in the swap, which is the cut in two.
- **The pieces as ADR-0445 §11:2's list alone (for §2:4).** It leaves §11:1's *go whole* unmet and
  imports nothing reads, which the gate refuses.
- **The ground for ADR-0420 §12:1 as PT-b2 and PT-b3 together (for §2).** §2:1 makes each a lane;
  the ground is that PT-b2 alone leaves no reader outside the mechanism it removes.
- **The engine forming the stamps it lists (for §3).** ADR-0453 §12's other option: it leaves the
  phase's `things` with no reader, against ADR-0453 §6:2, and does not reach the chats the engine
  does not list.
- **The viewers read through `starting_viewers_now` and `viewers_resolved` (for §3).** A fault would
  give viewers narrower than the truth, against ADR-0453 §5:2.
- **Row 8 read by its parenthetical for every chat and every work (for §5).** It would stretch a row
  written for a person's hub chat conversation; Z2 states the case by its own condition.
