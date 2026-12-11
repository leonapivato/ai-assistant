# 449. For the length of the build, the reads by stamps are cut in three, and a default chat with providers recalls what default chats wrote only from the last lane

- Status: Proposed
- Date: 2026-12-11
- Scope: lane PI-b, the reads by stamps (ADR-0442 §3:3), and what its change does that ADR-0442
  §14's rows do not name, holding for the length of the build alone, each point until the moment
  §10 names for it. It states its status and scope (§1); the cut (§2); an approve's work's
  starting privacy (§3); when the `covers` bound is made, and the privacy ground's reach (§4); the
  keeping that stays (§5); the ask (§6); two small cases (§7); a write scored at the mark (§8);
  what changes against `main` (§9); what ends when (§10); earlier decisions (§11); what it leaves
  (§12); and whose each point is (§13).
- Authorization: the coordinator's rulings of 2026-12-09 and 2026-12-11, given to the lane that
  wrote this decision, which the coordinator assigned 0449; four of them given anew after that
  lane stopped on them (§13). The work is owner-directed and under no milestone, by the owner's
  direction of 2026-12-06 that the one build needs none. No owner sentence is quoted here and
  none was asked: **every rule below is the coordinator's ruling, and every wording this
  decision's own** (§13).
- **A decision only.** It changes no Protocol, type, field, store, stored shape, wire frame or
  code. It cuts PI-b into three changes, reads what ADR-0420's way in and ADR-0442 leave open for
  them, and records the outcomes that follow, so that PI-b's changes and their reviewers read
  merged text.
- **Partially supersedes** ADR-0442 (§3:1, in *three changes, PI-a, PI-b and PI-c*: for the length
  of the build PI is five changes, PI-b built as three), and **amends** ADR-0442's unmarked text
  in §3's note, §12's table and note, and §14's row B3 (§11). It amends nothing else.

## Context

ADR-0442 §3:3 gives lane PI-b the `covers` bound of ADR-0420 §6:8 and its leaving out once the
ask has answered, ADR-0420 §6:1 to §6:6, §6:11, §4:12, §7 and §9:4 to §9:6, and, in the same
change, the replacement of the floor keeping the bound duplicates. A survey of PI-a's tree, made
for PI-b before any of its code, found a change the size of PI-a, readings the merged text leaves
open or two-sided, and outcomes ADR-0442 §14 does not list. ADR-0442 §16:1 bars citing it for a
case its rulings do not name. The coordinator ruled each point; the lane writing this decision
stopped on four of them, finding that they read against merged clauses or rested on facts the
code does not bear out, and the coordinator gave them anew on the lane's readings (§13).
ADR-0444, ADR-0445 and ADR-0448 did the same for PO, PT and PI-a.

**As read**, on `main` at `89aaa7be6` and on PI-a's branch (draft PR #4115) at `48f679cad`. Each
fact is marked *read* (from the text or the code) or *evaluated* (by running `core`'s and
`orchestration/cut.py`'s pure functions on `main`; no engine was driven).

- **The floor keeping.** `keeping` in `orchestration/cut.py` gives a stage's `Keeping`: before
  the cut, the work's floor; after it, the cut; once understanding's ask has answered, a bound of
  no one. The floor is `labels_floor` of the inputs' labels, each `derived_reach` of a score,
  entities left out. A work's own input and what a fetch returned are never kept back
  (`kept_back`), save a work with no sender's fetches (`fetch_kept_back`). `Keeping.said` holds
  the voices' ground's per-run keeping (ADR-0398 §4:6, ADR-0409 §2:5). *Read.*
- **The first pass in the owner's own chats.** `keeping` returns no keeping before the cut where
  a person's work's limit, that person, is not below its floor. In an owner's default chat or
  sensitive chat the floor is the owner alone, entities left out, so `main` keeps nothing back
  from the first pass there, and keeps back after the cut what is below the owner. *Read;
  `below(PeopleSet.owner(), PeopleSet.owner())` evaluated False.*
- **Present privacy.** No code reads `privacy_of` the activation's score. The score
  (`ActivationState.activation_score`) holds the trigger's score, each join's and each counted
  run's block contributions (ADR-0438 §2:2). *Read.*
- **A converted block.** A block rendered from a `ShortView`, an `InProgressEntry`, a `Ticket`, a
  `BuiltFrom`, `Findings` or a `RawResult` contributes ADR-0417 §9's conversion of the people the
  build gives it (ADR-0438 §2:3, `score_of_block`), and those people leave entities out. An
  owner's view or entry converts to the stamp (the owner, the owner): its privacy is the owner
  alone, which does not cover a default chat's privacy when that names the common providers'
  entities. *Evaluated (`converted_contribution`, `viewers_cover`).*
- **What a work writes.** A §3 write of ADR-0438 carries the activation's score taken together
  with the build's score at the work's mark (ADR-0438 §3:1, §3:2), the mark a people set with no
  entity. An episode is written as built (ADR-0438 §7:1, its §9's `EpisodicMemory` row): `_scored`
  in `orchestration/activation_writer.py` converts the work's say and level at the mark into every
  write of it. *Read.*
- **The ask.** `ask_answers` answers where the mode decides, in a person's work
  (`persons_work`) with a sender (`has_a_sender`), whose floor is below that person. An approval's
  outcome's work and a task's work the assistant authored are works with no sender. *Read.*
- **An approve's work's trigger.** `_admit_approval` admits it with its request's mark as its
  label, and `_arrived_score` gives the trigger `said_score` of the request's say and level, or the
  tap's, with that label as its reach: not the request's score. *Read.*

**Words** are ADR-0420's and ADR-0442's: the ceiling, starting privacy, present privacy, the cut's
privacy, the `covers` bound, the floor keeping, the build, the last lane. A **default chat with
providers** is a default chat whose starting viewers resolve to the common providers' entities
beside the owner: the group has members, or the line's carrier is linked. A block **no read of
ADR-0420 §6:3 brings** is one of the kinds `work` (another work's in-progress entry, or an offer's
view), `result`, `evidence` and `ticket` (`BlockKind` in `orchestration/cut.py`). A bare section
reference, such as §5:1, is to this decision.

## Decision

We will build PI-b as three changes, values first, the profile's parts second and the swap last;
hold an approve's work's starting privacy as its request's; make the `covers` bound at the start,
at each join and when the ask answers; keep, on every run, the built keeping over what no read of
ADR-0420 §6:3 brings; keep the ask's sender limb; add the `covers` bound where a live work borrows
a producer's sight; leave `owner_records` to PT-b; and accept, until the last lane, that a record a
default-chat work wrote is not shown to a later default-chat work once providers are in the group.
We will also say when each ends and what each changes against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge, each until the moment §10 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member's signature and adds no
> `core` type, field, stored shape or wire frame beyond those ADR-0420 §15 gives lane PI, as
> ADR-0442 §1:3 has it.

### 2. The cut

> **Normative.** PI-b is built as three changes, PI-b1, PI-b2 and PI-b3, each one lane and one
> pull request, each leaving `main` working and each bumping `PROTOCOL_VERSION` where ADR-0124
> §9:2 requires it (ADR-0420 §12:5).

> **Normative.** PI-b1 adds values read by nothing: a work's present privacy, starting privacy and
> the cut's privacy as `Viewers` the engine holds; the ask of ADR-0420 §6:5 as §6 reads it, as a
> function; and ADR-0420 §10:4's test as a function in `orchestration/` that PT-b and PO-d can
> import; it swaps nothing and moves no outcome.

> **Normative.** PI-b2 builds ADR-0420 §9:4 to §9:6 with ADR-0442 §11 and §14's row B4: the
> person-model store reads each part of a profile on its own score through the work's sight, and
> the person block applies §10:4's test beside `ChosenBy`; it adds a filter and replaces nothing.

> **Normative.** PI-b2 is a triad change for `PersonModelStore`: its `bound` member's documented
> meaning, its conformance suite and its canonical fake change together, with no signature
> changing.

> **Normative.** PI-b3 builds the swap: ADR-0420 §6:8's `covers` bound and its leaving out once
> the ask has answered, with ADR-0442 §5 and this decision's §4; ADR-0420 §6:1 to §6:6, §6:11,
> §4:12 and §7, with ADR-0442 §4, §6, §7 and §12:2; ADR-0442 §10:2's documentation of the `covers`
> bound in the seven members, each with its conformance suite and canonical fake; and, in the same
> change, the replacement of the floor keeping over the reads ADR-0420 §6:3 lists, with §5 and §6
> of this decision.

> **Normative.** PI-b2 and PI-b3 each merge after PI-b1, and PI-b3 after PI-b2.

> **Normative.** Each "PI-b" a merged clause names, ADR-0442 §3:3 and §3:6, ADR-0444 §2:8 and
> ADR-0445 §2:5 among them, reads as the three changes together, and "after PI-b" as after the
> last of them to merge; each "from PI-b" reads as from the change that builds its clause: ADR-0442
> §9:4's from PI-b2, and ADR-0442 §9:1's and §10:2's from PI-b3.

> **Normative.** PO-d and PT-b may be built against PI-b1's values before PI-b3 merges, and merge
> only as ADR-0444 §2:8 and ADR-0445 §2:5 order them.

ADR-0442 §3:1 counted PI as three changes, and §3:3 gave PI-b its whole list in one; §11 records
§3:1's count superseded for the build. ADR-0442 §3:3's "in the same change" is kept whole inside
PI-b3: the `covers` bound and the replacement of the floor keeping it duplicates land together.
What can be peeled off, each leaving `main` working, is what nothing reads yet (PI-b1) and a filter
that replaces nothing (PI-b2), as PO-a to PO-c were peeled off PO's swap (ADR-0444 §2:7). §7's
ground and the ask could be cut further in principle, each reading PI-b1's values; nothing requires
it.

**Why PI-b3 after PI-b2.** PI-b3 removes `_profile_kept` in `orchestration/planning.py`, the floor
keeping over the person block, whose replacement for that block is PI-b2's read of each part on its
own score; landing PI-b2 first lets PI-b3 swap it whole (ADR-0420 §12:1).

**The contract surface.** No Protocol member's signature changes, no stored shape changes and no
wire frame carries a `Sight` (nothing in `wire/` or `interfaces/` names it; *read*). `Sight.of_work`
takes present privacy and whether the ask has answered (ADR-0420 §6:8), which ADR-0420 §15's row on
it gives PI. The documented meaning of `PersonModelStore.bound` changes in PI-b2 (ADR-0442 §9:4,
§10:1) and that of the seven members ADR-0442 §10 names in PI-b3 (§10:2 there); ADR-0442 §10:3 is
the merged record golden rule 5 and ADR-0015 §5 ask for before both, reading its "PI-b" as §2:7
here reads it. §10:4's test lives in `orchestration/` because ADR-0442 §1:3 bars a `core` type beyond
ADR-0420 §15's for PI, and the test reads an activation's start.

### 3. An approve's work's starting privacy

> **Normative.** PI-b1 holds an approve's work's starting privacy as the privacy of its request's
> score (ADR-0420 §6:2, ADR-0414 §5:9), read from the request in hand when the work is admitted,
> and not from its trigger's score.

The built trigger converts the request's mark, a people set, with the request's say and level or
the tap's (`_arrived_score`); its privacy is the request's wherever the mark is anyone or names a
person: in a default chat, a sensitive chat and a place at anyone the two are equal (*evaluated*).
They differ where the request's mark is no one, which a request reaches only on a fault (ADR-0448
§3:1, §3:3): its privacy is no one, while the trigger's is the request's speaker alone, since a
converted stamp names its speaker among named viewers (ADR-0417 §4:3; *evaluated*). What the work
is shown does not move: its ceiling is the confirmer's, and within it a `covers` bound of no one
and one of the owner alone see the same records. Its writes are scored as on `main`, from its
activation's score, whose trigger is unchanged. The value is held on the work's state in
`orchestration/`, so it needs nothing ADR-0442 §1:3 bars.

### 4. When the `covers` bound is made, and the privacy ground's reach

> **Normative.** PI-b3 makes a work's sight, its `covers` bound with it, at the work's start, at
> each join and when understanding's ask answers, and not at each read.

> **Normative.** ADR-0420 §7:1's privacy ground is read over the blocks no read of ADR-0420 §6:3
> brings, and a block such a read returned is not tested again by it.

ADR-0442 §5:2 asks for the sight at least at the start and at each join, and its note leaves making
the bound at each read to PI-b; §4:1 takes the least. ADR-0442 §12's note says that "every block a
read of §6:3 hands it covers it". That is false for a view built from covering records: a story's
view, a matter's standing or a task listing contributes the conversion of the people the build gives
it (ADR-0438 §2:3), entities left out, and in a default chat with providers that does not cover the
present privacy (*evaluated*). §11 amends the note. Read over every block's contribution, the ground
would re-run every default-chat work shown a story; §4:2 confines it to the blocks no such read
brings. `ticket` is among them since a ticket renders from the work's own held input
(`_Request._tickets` in `orchestration/planning.py`), not from a read; a fact a reader minted
(`memory`, a `SemanticMemory`) is anyone's and covers every privacy.

**What still narrows the present privacy.** A converted block shown, a story's view among them,
narrows the present privacy to the owner alone in a default chat with providers. A sight made at a
later join takes its `covers` bound from that narrowed privacy (ADR-0442 §5:1), so from that join
the work is shown records whose privacy is the owner alone, as `main` shows them (§9's row U3).
Before a join, the bound made at the start, wider, returns fewer records, never one ADR-0420 §6:3
does not return (ADR-0442 §5's note).

### 5. The keeping that stays

> **Normative.** On every run of a work, its first pass included, PI-b3 keeps back each block no
> read of ADR-0420 §6:3 brings exactly as the built floor keeping keeps it back, by the built test
> on people sets against the floor before the cut and the cut after it, with its exemptions as
> built save the fetch floor, which PI-b3 removes (ADR-0442 §6:1).

> **Normative.** PI-b3 removes the floor keeping's people limb over the blocks the reads of
> ADR-0420 §6:3 bring, and keeps the voices' ground's keeping (`Keeping.said`) under whatever name
> the lane gives it.

ADR-0412 §3:2 stands, save its fetch limb, which ADR-0442 superseded: "Every stage that renders for
a model of a work, on its first pass as on every later run, puts in front of it only blocks its
starting privacy admits". ADR-0420 §7's note reads it so: "Every run is bounded by §6:3 and by
ADR-0412 §3:2, which stands". The `covers` bound duplicates the floor keeping only over what a
bound store returns (ADR-0442 §3:3); over another work's entry, an offer's view, findings, a result
and a ticket, nothing but the floor keeping bounds a run. So §5:1 leaves no block that `main` keeps
from a pass shown to that pass, at the first pass or after the cut, and moves nothing against
`main` for those blocks. The built test is kept unchanged rather than read as covering the cut's
privacy: by covering, every converted block in a default chat with providers would be kept back,
another work's entry and a digest's findings among them, where `main` shows them (§4's note).

ADR-0442 §12's table marks `keeping` and `Keeping` "PI-b replaces: removed", and its second row the
keeping the stages and look-ups read; the table is unmarked, and §5:2 reads both rows as removed
over the reads of ADR-0420 §6:3 and kept over the rest. ADR-0442 §12:2 already keeps every reader
of `CutMode` whose mechanism PI-b does not replace, with the one value production passes. §11
amends the table.

**Whether a block reaches a pass at all.** An in-progress entry reaches understanding only through
`in_progress` in `orchestration/matters.py`, which admits an entry under the viewer's audience
posture (`admitted_to_understanding` in `orchestration/disclosure.py`). That posture was not traced
for this decision; it can only keep back more.

### 6. The ask

> **Normative.** The ask by stamps answers only where the built ask's sender limb holds
> (`has_a_sender`), the work's one requester, read from its stored requesters, is a person, and its
> starting privacy is anyone or names a person other than that requester, an entity named counting
> as no person.

ADR-0420 §6:5's "answers only in" is a necessary condition, and §6:1 meets it while keeping the
sender limb. ADR-0412 §4:2's last limb stands: "a work with no sender (... the assistant's own
task's, an approval's outcome's ...) fetches only what its starting privacy admits, so it never
becomes more private than it starts", and the ask makes a work more private (ADR-0412 §4:4).
Without the limb, the ask would answer in an approve's work, whose one requester is its confirmer
(ADR-0418 §5:1), where its request's privacy is anyone, and in a task's work the assistant
authored whose one stored requester is a person and whose instruction's privacy is anyone; each
second pass would then read past the `covers` bound. ADR-0442 §12's table removes `has_a_sender`
only "where it decides the floor's keeping and the fetch floor".

**"One requester" from the stored requesters.** It differs from `persons_work`, which reads whom
the work is for, only for works with no sender (an event's, whose requester is Unknown) or no
person's (an entity's sender, never `identified`); a task set by a work whose requesters hold the
owner beside Unknown is not set before PT-b and refused from it (ADR-0440 §3:1, ADR-0445 §10:4). No
production work was found where §6:1 moves an outcome, and ADR-0442 §14's note that the ask
"answers where the built `ask_answers` does" stays true.

### 7. Two small cases

> **Normative.** Where a live work whose activation's identifier was not minted reads by a
> producer's sight (`ActivationState._see`), PI-b3 adds the `covers` bound to the sight made for
> that work, and a producer's own sight (`Sight.of_producer`) stays without one.

> **Normative.** No change of PI-b removes the `owner_records` gate; PT-b removes it from
> `search_connections` (ADR-0445 §9:1), and every other reader keeps it with the one value
> production passes until the last lane (ADR-0442 §12:2).

ADR-0442 §8:2 is marked: a producer's sight is the bounds by requester and by sender "with no
activation and no `covers` bound". Its note is unmarked: the live work's "reads are a work's, so
ADR-0420 §6:3 bounds them by covering, and PI-b gives that sight the `covers` bound too". §7:1
keeps both: the producer's sight is unchanged, and the work that borrows it, on a fault path, is
bounded as a work.

### 8. A write scored at the mark

> **Normative.** For the length of the build, no change of how a work's write or its episode is
> scored is made before the last lane, and PI-b3 shows a record only as ADR-0420 §6:3 and its
> `covers` bound find it, whatever that hides of default-chat works' records (§9's rows U1, U2 and
> U8).

> **Normative.** Each of U1, U2 and U8 ends, for a record, only when all three of these have ended:
> ADR-0438 §3:4, for that record's store; ADR-0438 §2:4, for every converted source the writing work
> was shown; and, for an episode, ADR-0438 §7:1's as-built episode write.

> **Normative.** The last lane is the change after which a default chat with providers recalls
> what default chats wrote, and its brief must end all three of §8:2's conditions.

> **Normative.** PI-b3 pins U1, U2 and U8 by tests on a fixture whose common providers' group has
> a member and whose line's carrier is linked, a §3 write of ADR-0438 and an episode each among the
> records pinned, each test marked as holding until the last lane.

ADR-0438 §3:2 scores a §3 write at the work's mark, a people set that names no entity, so in a
default chat with providers that write's privacy is the owner alone, which does not cover a later
default-chat work's present privacy (*evaluated*). ADR-0438 §3:4 ending for a store does not end
it: the activation's score alone covers only where the writing work was shown no converted block,
and a work shown a story's view, another work's entry or a digest's findings carries their
conversion, the owner alone (*evaluated*), until ADR-0438 §2:4 ends for that source. An episode is
not a §3 write: it is written as built (ADR-0438 §7:1), and `_scored` converts the mark into it
(*read; its privacy the owner alone, evaluated*). Each of the three ends at the latest at the last
lane, and no lane before it is given any of them (ADR-0445 §2:4 leaves ADR-0438 §2:4's
conversion to a lane of its own).

Every one of these shows fewer records, never more, and nothing is deployed before the last lane
(ADR-0417 §9:5, ADR-0420 §12:4). Amending ADR-0438 for the build would change a rule a lane built
and tested, every stored score in a default chat, and the writes lane's tests, for an outcome no
deploy sees. Every test fixture starts the common providers with no member
(`testing/identities.py`), and there present privacy is the owner alone and nothing in §8 shows;
§8:4 is why the fixture must be set.

### 9. What changes against `main`

Each row is a case where what a model is shown, or what a work does, changes as one of PI-b's
changes lands, marked with one of: *only narrows what is shown*; *something is now shown that was
not*; *as `main` shows it*; *a re-run where `main` had none*; *cannot occur*; *test-only*.
"ADR-0442 §14" says whether a row there lists it. Every row is PI-b3's save U9, which is PI-b1's
and moves nothing shown.

| Row | Case | `main` | After | Mark | Rests on | ADR-0442 §14 | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| U1 | A default-chat work with providers, and a record an earlier default-chat work wrote: its episode (recall, an episode look-up, the line window's person messages), its reply in the hub chat, its effects, a story or note it started, a task it spawned, a ticketed profile change or pin | Shown | Not shown | Only narrows what is shown | §8; ADR-0438 §2:3, §3:2, §7:1; ADR-0420 §6:3 | No | Evaluated on `core`; the engine's scoring sites read |
| U2 | Within one such work, a later note on a story it started, and the listing of a task it spawned | Written; listed | Refused as naming nothing shown; not listed. Its episode, effects and requests stay its own (ADR-0383 §7:4) | Only narrows what is shown | §8; ADR-0448 §2's reason | No | Read; the store's test evaluated |
| U8 | The hub's own lines in the owner's default line chat with providers, read from their effect records (`PlanStore.place_messages`) | Shown | Not shown: each effect carries the build's score at the mark at the claim | Only narrows what is shown | §8; ADR-0438 §9's effect rows; ADR-0420 §6:12 | No: row C1's condition is unmet there | Evaluated on `core` |
| U3 | A work shown a converted block before a join, and a record whose privacy is the owner alone, from that join | Shown | Shown again: the join's `covers` bound is made from the narrowed present privacy | As `main` shows it; row B1 undone for that work | §4; ADR-0442 §5:1 | No | Evaluated on `core` |
| U4 | A default-chat work with providers whose first pass is shown another running work's entry | Shown to both passes | The work re-runs once and its second pass is not shown it | Only narrows what is shown | §4:2; ADR-0420 §7 | B3 lists the case, not that it reaches every entry in such a chat | Evaluated on `core` |
| U5 | In the owner's own chats, another work's entry narrower by persons (privacy no one) | Shown to the first pass, kept back from the second: the floor is the owner, so the first pass keeps nothing | Shown to the first pass; the work re-runs and its second pass is not shown it | A re-run where `main` had none; nothing newly shown | §5:1, §4:2; ADR-0420 §7:1, §7:3 | No: B3's `main` column holds for an entry narrower by entities alone | Read; `admitted_to_understanding` not traced |
| U5b | The same entry where the work's floor is wider than the owner, at either pass | Kept back by the floor keeping | Kept back as built | Cannot occur as a change | §5:1; ADR-0412 §3:2 | No | Read |
| U6 | In the owner's own chats, a block whose reading is missing (ADR-0448 §3:1) met at the first pass's understanding | Shown; the work's later writes at privacy no one | Shed by the ground; the re-run counts afresh (ADR-0438 §2:6), so its later writes are at its own score and seen | Something is now shown that was not: the work's own later writes. A block first met at planning is not cured | §4:2; ADR-0420 §7 | No | Read |
| U7 | An engine built in the counting mode | Nothing kept back | The `covers` bound and §10:4's test decide whatever the mode | Test-only: production passes `CUT_MODE`, deciding (`app/composition.py`) | ADR-0420 §12:1 | No | Read |
| U9 | An approve's work whose request's mark is no one | No starting privacy is held; its trigger's privacy is the request's speaker alone | Starting privacy no one | Moves nothing shown; its writes scored as on `main`; reached only on a fault | §3; ADR-0420 §6:2 | No | Evaluated on `core` |

**Changes that move nothing shown:**

- The ask (§6): it answers where the built `ask_answers` does.
- What a run is shown of blocks no read of ADR-0420 §6:3 brings, after the cut and, where the floor
  is wider than the owner, at the first pass: as built (§5:1).
- The voices' ground's keeping and the re-run on it (§5:2).
- A producer's sight, and a live work that borrows one on a fault path, which is bounded as a work
  (§7:1).
- `owner_records` through PI-b (§7:2).
- Every default chat in a test fixture whose common providers have no member: its present privacy
  is the owner alone, and U1 to U4 and U8 do not arise.

### 10. What ends when

| Point | Ends |
| --- | --- |
| §2 | When PI-b3 merges |
| §3 | At the latest the last lane |
| §4, §5, §6, §7 | At the latest the last lane |
| §8:1, §8:4 | The last lane |
| §8:2, §8:3; rows U1, U2, U8 | For a record, when ADR-0438 §3:4 for its store, ADR-0438 §2:4 for every converted source its writing work was shown and, for an episode, ADR-0438 §7:1's as-built episode write have all ended; in practice, the last lane |
| Row U3 | As U1, U2 and U8 end, and with the last converted source ADR-0438 §2:4 holds |
| Rows U4, U5, U6 | With ADR-0438 §2:4 for the source, and at the latest the last lane |
| Rows U7, U9 | At the latest the last lane |

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession and its amendment on the
> status line of ADR-0442 and in dated header notes there, atomically with this ADR under ADR-0070
> and ADR-0082, preserving its ratified body; the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0442 §3:1, in *three changes, PI-a, PI-b and PI-c* | **Partially superseded** for the length of the build: PI is five changes | §2 |
| ADR-0442 §3's note, *PI-b the floor keeping for the `covers` bound*; §12's table, its first two rows' *PI-b replaces: removed*; §12's note, *every block a read of §6:3 hands it covers it*; §14's row B3's `main` column | **Amended** (unmarked text made or shown false): the floor keeping is replaced over the reads of ADR-0420 §6:3 alone; a converted view need not cover; B3's `main` column holds for an entry narrower by entities alone | §4, §5, §9 |
| ADR-0442 §3:3, §3:5, §3:6, §5:2, §9:1, §9:4, §10:2, §10:3; ADR-0444 §2:8; ADR-0445 §2:3, §2:5 | Read: "PI-b" as its three changes; "from PI-b" by the change that builds the clause | §2 |
| ADR-0420 §6:2; ADR-0414 §5:9 | Applied: an approve's work's starting privacy, its request's | §3 |
| ADR-0442 §5:1, §5:2 and its note, §16 | Applied: the bound's frequency, left to PI-b | §4:1 |
| ADR-0420 §7 and its note | Applied: the ground's reach | §4:2 |
| ADR-0412 §3:2, §3:3; ADR-0420 §7's note | Applied: the built keeping stays over what no read of ADR-0420 §6:3 brings | §5 |
| ADR-0442 §12:2 | Applied: `Keeping.said` and the remaining keeping keep `CutMode` with its one value | §5:2 |
| ADR-0398 §4:6; ADR-0409 §2:5 | Stand: the voices' keeping | §5:2 |
| ADR-0420 §6:5; ADR-0412 §4:2's last limb, §4:3, §4:4; ADR-0418 §5:1 | Applied: the sender limb kept, the requesters stored | §6 |
| ADR-0442 §8:2 and its note | Applied, both | §7:1 |
| ADR-0445 §9:1; ADR-0442 §12's row on `owner_records` | Applied: PT-b removes it | §7:2 |
| ADR-0438 §2:3, §2:4, §2:6, §3:1, §3:2, §3:4, §7:1 and its §9's rows | Applied and left standing; no ending of theirs ends §8 alone | §8, §9 |
| ADR-0448 §2, §3:1 | Applied: U2 reaches its §2's reason for every default-chat work; U6 cures its §3:1 on one path | §9 |

**Why ADR-0442 takes a record, and no other decision does.** A reader holding ADR-0442 §3:1 alone
would brief PI-b as one change. A reader holding its §12's table or §3's note alone would remove
the keeping over every block, showing a first pass what `main` keeps from it, against ADR-0412
§3:2; one holding its §12's note alone would read the privacy ground over every block a read
brought, re-running every default-chat work shown a story; and B3's `main` column says "shown to
both passes" of an entry `main` keeps from one. Those are unmarked, so under ADR-0089 §3:1 they bind
nothing, and the record amends them under ADR-0070 §1 as text a fact makes false. ADR-0412 §3:2 and
§4:2, ADR-0420 §6:5 and §7, ADR-0438 and ADR-0448 stay true as merged and are read, not changed;
ADR-0444 §2:8 and ADR-0445 §2:5 stay true with "PI-b" read as §2:7 reads it. No other sentence
becomes false (ADR-0082 §1).

### 12. What this decision leaves to others

- **PI-b's changes**: every name, module and test; where §10:4's test sits in `orchestration/`;
  how each `Sight.of_work` caller passes present privacy and the ask; the record keys a first-pass
  block needs for ADR-0420 §7:1's link exemption; and what §10:4's test needs at the person block.
- **The last lane**: ending ADR-0438 §3:4, §2:4 and §7:1's as-built episode write (§8:3); the
  keeping §5 leaves and `CutMode` (ADR-0442 §12:2).
- **PT-b**: the `owner_records` gate on `search_connections` (§7:2).
- **The owner**: ADR-0420 §19's sixth question, which ADR-0442 §11:2 keeps open; and whether a work
  holds a story it made, which ADR-0448 §7 leaves to be brought to the owner if a use needs it, and
  which U2 reaches for every default-chat work with providers until the last lane.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 13. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling**:

- As first given, on 2026-12-09: the cut (§2), the bound's frequency and the ground's reach (§4),
  the voices' keeping (§5:2), a producer's sight (§7:1) and `owner_records` (§7:2).
- Given anew on 2026-12-11, after this decision's lane stopped on them:
  - §8, first given with each row ending where ADR-0438 §3:4 ends for its store; the lane found
    that a work shown a converted block still writes at the owner alone after §3:4, and that an
    episode is written as built under ADR-0438 §7:1, outside §3:4.
  - §5:1, first given as a keeping by covering the cut's privacy after the cut alone; the lane found
    that ADR-0412 §3:2 binds the first pass too, that the survey's `main` column for U5 is wrong in
    the owner's own chats, and that covering would keep back every converted block in a default
    chat with providers.
  - §6, first given with no sender limb; the lane found that ADR-0412 §4:2's last limb stands and
    that without the limb the ask would newly answer in an approve's work and a task's work the
    assistant authored.
  - §3, first given as a check of the built trigger; the lane found the trigger differs from the
    request's privacy where the request's mark is no one.
- Given with the lane's corrections, on 2026-12-11: the ground's block kinds (`ticket` added), and
  U3 at a join as a row (§4's note, §9).

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and the
notes; the "Why PI-b3 after PI-b2" and contract-surface notes; §9's rows and their marks; §10's
endings; and §11's account of what was read and why one decision takes a record.

## Consequences

- PI-b's three changes can each be reviewed against merged text, each knowing what it builds and
  what it moves.
- **What a person would see on `main` between PI-b3's merge and the last lane, were it deployed
  with providers in the group** (it is not, ADR-0417 §9:5): a default chat that does not recall what
  default chats wrote. Recall, episode look-ups, the hub chat's assistant side, the line window's
  assistant side, story candidates and task listings in every default chat show nothing an earlier
  default-chat work wrote; within one work, a story it started cannot be noted. Sensitive chats at
  the owner alone are not affected.
- The floor keeping stays over what no read brings, so no first pass is shown what `main` keeps from
  it; the privacy ground adds re-runs where `main` had none.
- An approve's work starts at its request's privacy; nothing it is shown moves.
- Seven Protocol members' documented meaning changes in PI-b3, and `PersonModelStore.bound`'s in
  PI-b2, with no signature changing.
- **Revisit** if the build is deployed before the last lane, if a lane before it ends ADR-0438 §2:4
  for a source or §7:1's episode write, or if the owner answers ADR-0420 §19's sixth question.

## Alternatives considered

- **PI-b as one change (for §2).** The survey sized it with PI-a, the build's largest; values and
  a filter that replace nothing can land first and stop alone.
- **Ending U1, U2 and U8 with ADR-0438 §3:4 (for §8).** It does not end them: a converted block and
  an episode's as-built write each keep the owner alone.
- **Amending ADR-0438 for the build before PI-b3 (for §8).** A new rule in a decision already built
  and tested, changing every stored score in a default chat, for an outcome no deploy sees.
- **Keeping by covering the cut's privacy (for §5).** It keeps back every converted block in a
  default chat with providers, a digest's findings among them, where `main` shows them.
- **Removing the keeping at the first pass (for §5).** It shows a first pass, where the floor is
  wider than the owner, what `main` keeps from it, against ADR-0412 §3:2.
- **Dropping the ask's sender limb (for §6).** It answers the ask in works with no sender, which
  ADR-0412 §4:2 keeps from becoming more private.
- **The built trigger as an approve's work's starting privacy (for §3).** It reads otherwise than
  ADR-0420 §6:2 where the request's mark is no one.
