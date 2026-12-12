# 458. For the length of the build, widening and vouching are cut in seven and read what ADR-0420's widening and vouching leave open

- Status: Proposed
- Date: 2026-12-12
- Scope: the readings lane PW, ADR-0420's widening and vouching (ADR-0420 §11, the rows of its
  §15 marked PW, its §17:5), is built on, holding for the length of the build alone, each ending
  where §12 says. It states its status and scope (§1); the cut (§2); the shapes ADR-0420 §15 does
  not list (§3); `holder_ticket` (§4); widening (§5); vouching (§6); the stores (§7); what a vouch
  leaves out (§8); the declarations (§9); the owner's open questions (§10); what changes against
  `main` (§11); what ends when (§12); earlier decisions (§13); what it leaves (§14); and whose each
  point is (§15).
- Authorization: the coordinator's rulings of 2026-12-12 on a rulings table the lane that wrote
  this decision drew from a survey of `main` at `9d55f2b57`; the coordinator assigned 0458. The
  work is owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no
  milestone needed"). No other owner sentence is quoted, and none was asked: **every rule is the
  coordinator's ruling and every wording this decision's own** (§15), for the coordinator to
  ratify or turn back. Three product questions are with the owner and open (§10).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It decides how the build of ADR-0420 §11 is cut, the `core`
  shapes and Protocol members building it needs beyond ADR-0420 §15 (§3), and readings where
  ADR-0420 §11 is silent, so it takes the adversarial and the architecture review.
- **Partially supersedes**, in the scope §13 gives: ADR-0307 (§5:1, in the addition alone);
  ADR-0383 (§6:1, in the addition alone); ADR-0393 (§5:1's *once* and §5:5's first limb, for a
  widening); ADR-0418 (§6:5 and §6:6, in the addition alone); ADR-0420 (§11:4, in *a third fixed
  ground*); ADR-0444 (§2:9, in *PW after PO-e*, for five of PW's changes). **Amends** ADR-0418 (§6's
  note), ADR-0420 (§11's note, §15's `StoryFirstNote` row, §16's and §21's wording of the ground)
  and ADR-0438 (a Consequence). It amends nothing else.

## Context

ADR-0420 §11 rules widening and vouching in nine clauses over the owner's design (ADR-0414 §10,
§11), under ADR-0415 §5:10 and §7:3 and ADR-0418 §3's table. Nothing of it is on `main`. A survey of
`main` at `9d55f2b57` found what a builder would otherwise guess: no label names a hub chat
message (`LabelKind`); no label names an entity, a group or a person other than the owner and the
work's own person (`_Stimulus.person` in `orchestration/planning.py`); ADR-0420 §15 lists no
answer of `add_viewers` or of a vouch, no storage for a message's vouch, no way for a sight to know
whose vouches apply, and no export of them; ADR-0420 §11:4 calls `holder_ticket` "a third fixed
ground" beside ADR-0415 §7:1's "Exactly two"; ADR-0393 §5:5's standing first limb forbids the
widening of a task's mark that ADR-0414 §10:11 needs; and §11:7's "every copy of it an episode holds
as a part" meets a build with no way to show an episode without one part (ADR-0414 §4's note).
Golden rule 5 wants every shape in a merged record before a lane builds it.

PW is also large: the survey sized it at 9,000 to 14,000 lines touched with tests, past one review
window, and lane PI-b3a (#4166, unmerged) changes the same three stores' bound members, their suites
and fakes, and `Sight`.

## Decision

We will record the coordinator's rulings for lane PW: PW built as seven changes, four that add what
nothing reads, then the reads that leave a vouched original out, then each tool; the shapes they
need and their merged record; `holder_ticket` as the member carrying ADR-0415 §7:3's rule;
widening by a connection's audience, the holders the owner's ticket covers, and a widened task's
mark; a vouch's record field by field; a message's vouch held beside its transcript; what a vouch
leaves out, held in the bound stores by a work's sight; the declarations; and the owner's three
open questions with the build's defaults. We will also say what changes against `main` and when
each ruling ends.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §9 hold from this decision's merge, each until the moment §12 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision adds no Protocol member, changes no member's
> signature, and adds no `core` type, field, value, stored shape or wire frame, beyond those
> ADR-0420 §15 gives lane PW and those §3 adds.

### 2. The cut

> **Normative.** PW is built as seven changes, PW-a0, PW-a1, PW-a2, PW-a3, PW-b, PW-c1 and PW-c2,
> each one lane and one pull request, each leaving `main` working and each bumping
> `PROTOCOL_VERSION` where ADR-0124 §9:2 requires it (ADR-0420 §12:5).

> **Normative.** PW-a0 builds the `core` values, read by nothing: `FixedGround.holder_ticket` (§4)
> with the memory store's schema change; §3's `LabelKind` member, `vouched`, `Sight`'s two values
> and `WORDED_CAPABILITIES`'s two capabilities; and it bumps `PROTOCOL_VERSION`, a stored and
> carried `RecordedCall.authority` naming the new ground and an episode's processing record
> carrying `PlanningLabel`s of the new kind.

> **Normative.** PW-a1, PW-a2 and PW-a3 each build one store's triad change, read by nothing: the
> conversation, story and plan store, in that order, each with `add_viewers` (ADR-0420 §11:3), its
> vouch member (§11:6 there: `vouch_message`, `append_note`'s `vouched_from`, `vouch_task`),
> `vouched_from` on its type, §3's answers and members for it, §7's rules for it, and its own schema
> change.

> **Normative.** PW-b builds ADR-0420 §11:7 as §8 has it, in the three stores' bound members and
> the memory store's, each a triad change, and the code that makes a work's sight.

> **Normative.** PW-c1 builds the widening tool (§5, §9) with its kind's starting rows, and hands
> `holder_ticket` to `check_authority` beside the grounds lane PO-d2 hands (ADR-0451 §5:1); PW-c2
> builds the vouching tool (§6, §9) with its kind's starting rows.

> **Normative.** PW-a0 merges after PI-b3a; PW-a1 after PW-a0; PW-a2 and PW-a3 after PW-a1, one at a
> time; PW-b after PW-a1, PW-a2, PW-a3 and PI-b3b; PW-c1 after PO-e, PW-a0, PW-a1, PW-a2 and PW-a3;
> and PW-c2 after PO-e and PW-b.

> **Normative.** ADR-0444 §2:9's *§12:2's PW after PO as after PO-e* binds PW-c1 and PW-c2 alone;
> PW-a0 to PW-a3 and PW-b may merge before PO-e.

> **Normative.** Each "from PW" of a merged clause, ADR-0442 §6:2's among them, reads as from
> PW-c1's merge, the change from which a widening can make a record wider; each "PW" ADR-0420
> §15 names for a shape reads as the change §2 gives it to.

ADR-0444's note on its §2 reads an "after" of ADR-0420 §12:2 as ordering a change that alters what
a call does, what is sent or what a model is shown. PW-a0 to PW-a3 add what nothing reads, and
PW-b's leaving-out moves no read until a vouch exists, which only PW-c2 can write; so neither
alters any of those before PO-e, and ADR-0420 §12:2 takes no record (as ADR-0444 §16 found for its
own reading). PW-c2 waits for PW-b so that no vouch is ever written whose original a read still
shows the voucher. PW-a0 waits for PI-b3a, which adds `Sight.of_unminted_work` (ADR-0455 §3:1), one
of the two constructors that set `Sight`'s new values (§8:2); PW-a1 to PW-a3 wait for it as it rewrites the same bound
members, suites and fakes (ADR-0455 §2:2). ADR-0420 §17's "Lanes that touch `core` never run
together" is unmarked; the coordinator orders the merges.

### 3. The shapes ADR-0420 §15 does not list

The names are this decision's; a lane may take better ones, recorded in its pull request.

| `core` file | Symbol | Added or changed | By | Change |
| --- | --- | --- | --- | --- |
| `types.py` | `LabelKind`: a member for a hub chat message, its prefix, `_LABEL_SHAPE` | Added | §5:7 | PW-a0 |
| `types.py` | `vouched(score, voucher)` | Added: a score with every stamp whose speaker is not `voucher` made `voucher`'s at `normal`, viewers unchanged (ADR-0414 §11:3); raises where a stamp's named viewers lack `voucher` | §6:1 | PW-a0 |
| `types.py` | `Sight.person_requesters`, `Sight.episodes_left_out` | Added: §8:2 | §8 | PW-a0 |
| `types.py` | `WORDED_CAPABILITIES` | Changed: the widening's and vouching's capabilities added; `RequestedCall`'s validator words name no memory | §9:3 | PW-a0 |
| `types.py` | `ViewersAdded`, `ViewersAddedKind` (`changed`, `already_held`, `refused`), `ViewersRefusal` (`no_such_record`, `no_holder_named`) | Added: `add_viewers`' answer on all three stores | §7:2 | PW-a1 |
| `types.py` | `MessageVouch`, `VouchRefusal` (`no_such_record`, `already_vouched`, `a_vouch`, `no_longer_due`) | Added: `vouch_message`'s answer, the vouch and what refused it; `VouchRefusal` shared by the three vouch members | §6, §7 | PW-a1 |
| `protocols.py` | `ConversationStore.vouches(voucher)` | Added: every message vouch `voucher` wrote, each with the activations whose episodes hold its original's copy (§8:4) | §8:4 | PW-a1 |
| `types.py` | `ConversationExport` | Changed: carries the vouches (§7:5) | §7:5 | PW-a1 |
| `types.py` | `StorySummaryRefusal` | Changed: `append_note`'s refusals of a vouch, as `VouchRefusal`'s first three members | §6:4 | PW-a2 |
| `types.py` | `TaskVouch` | Added: `vouch_task`'s answer: the task as minted, a refusal, or the claim's three outcomes as `write_scheduled_task` answers them | §6:5 | PW-a3 |

> **Normative.** This decision is the merged record golden rule 5 and ADR-0015 §5 ask for before
> the change §3's table names adds each shape there beside ADR-0420 §15's rows.

> **Normative.** `ViewersAdded`, `MessageVouch`, `TaskVouch` and `ConversationStore.vouches` are
> not carried on the wire in this build; `ConversationExport` is, under the bump of PW-a1.

### 4. `holder_ticket`

> **Normative.** `FixedGround.holder_ticket` carries ADR-0415 §7:3's rule, the widening tool's
> tickets from the holders of the record it widens, and is none of ADR-0415 §7:1's grounds, which
> stay two: it is found by the widening tool's code alone wherever the widening needs a ticket of a
> holder and the call holds none, it is no threshold, and no one lowers it.

> **Normative.** Handed to `check_authority`, `holder_ticket` makes the call ask whatever its row
> says and is answered by a ticket, as ADR-0418 §6:5 and §6:9 have the other members do, and
> `FixedGround`'s documentation, from PW-a0, says each member is a ground or a tool's own rule on
> which a call asks whatever its row says, naming which ADR-0415 §7:1 counts.

> **Normative.** PW-a0 replaces the value `"holder_ticket"` that
> `test_a_fixed_ground_that_is_none_of_the_enums_is_refused` in
> `tests/orchestration/test_authority_check.py` passes as no member with a value that is still no
> member.

ADR-0415 holds both "Exactly two grounds on which a call requires confirmed are not rows" (§7:1)
and "The widening tool's tickets from the holders of the block it widens (ADR-0414 §10:3) are that
tool's own rule and no threshold" (§7:3), so by its own text the holders' tickets are not one of
§7:1's grounds; what reads otherwise is ADR-0420 §11:4's "a third fixed ground" and `FixedGround`'s
docstring, "A ground on which a call requires `confirmed` of every voice it checks". No code counts
the members or treats every member as §7:1's: `check_authority` takes any subset of them
(`orchestration/authority_check.py`), and `AuthorityCheck` reads only whether any was found.

### 5. Widening

> **Normative.** A widening call names its record by its label and its viewers by one `L` label, a
> connection the work is shown, and adds that connection's audience as the hub looks a target's
> audience up for a send (ADR-0420 §3:4), its carrier with it and each group it names resolved to
> its present members (ADR-0417 §3:7).

> **Normative.** Where that audience cannot be read, is an unidentified target or names an
> unresolved provider, the call is not run and not done, and it is never read as no one or anyone
> (as ADR-0444 §5:2 and ADR-0451 §3:1 have it); where it is anyone, the call is not done (§10's O3).

> **Normative.** The viewers are resolved when the asking call is checked, filled into the
> requested call as a value the hub fills in, and shown on its card with the record's exact text
> (§9:3) and the connection by the name ADR-0408 §4:1 gives it; the ticket's call adds exactly
> those viewers and reads the connection's audience again for nothing, so it never adds a viewer
> the card did not show.

> **Normative.** The holders a widening needs are read when the asking call is checked and again
> when its ticket's call runs, the run's reading deciding; with one person admitted the owner's
> ticket covers every holder of a stamp that lacks the new viewers: the owner's, Unknown's
> (ADR-0414 §10:4), the hub's narrower than anyone (ADR-0414 §3:8) and an entity's whose
> `Identity.created_by` is the owner (ADR-0414 §3:4), and the speakers handed to `add_viewers` are
> every holder so covered, the hub among them.

> **Normative.** A holder whose ticket the widening needs and that no addressee or, under a ticket,
> its confirmer can give, an entity whose maker is none and that is not the hub, and one whose maker
> is another person, among them, leaves the call not done, saying another holder would be asked
> (ADR-0420 §11:4).

> **Normative.** A fault reading a record's holders, an entity's maker or the connection's audience
> leaves the call not run and not done, never read as the owner holding it or as no holder (as
> ADR-0451 §3:2).

> **Normative.** A hub chat message takes a label of §3's new kind wherever a work is shown it from
> a stored `TranscriptMessage`, in the place's window and its older history, and `named_records`
> reads its score through the work's sight; a line message takes none (ADR-0420 §11's note).

> **Normative.** For ADR-0393 §5:1 and §5:5, a widening under its holders' tickets is the one write
> that widens a stored record's derived label and mark: a widened task's mark, derived from its
> score, widens with it, and later firings read it (ADR-0414 §10:11); it changes no occurrence
> already pushed or running, and no floor or approval request.

> **Normative.** A widening names its "caller" (ADR-0420 §11:4) as the call's person requester
> among ADR-0418 §6:8's addressees, and under a ticket its confirmer.

The widening's and vouching's stated audience is no one (ADR-0420 §11:1), so `check_privacy` never
finds either short (ADR-0444 §6:3); the gate on whom a widening lets see is the holders' tickets and
the row. With one person admitted every widening that changes anything asks once, the owner's
card, `holder_ticket` being found whatever the row says. An `L` label names "any connection
planning is shown" (`LabelKind.PLACE`); the build's uses of the tool, a task's instruction reporting
into a wider place (ADR-0414 §10:11) and a place joined "with history" (ADR-0414 §7:3), are each a
place's audience. Evaluated on `main`: a reply narrowed to an owner-only message holds the hub's
stamp `(entity:hub, {entity:hub, person:owner})`; widening the owner's stamps alone to
`entity:search` leaves its privacy the owner, and the owner's and the hub's together give
`{entity:search, person:owner}`. A task widened to anyone derives the mark anyone; to an entity,
its mark is unchanged, the reach reading persons.

### 6. Vouching

> **Normative.** A vouch's record is the named record with every field copied save its own
> identifier where its type has one, its score, which is `vouched(score, voucher)`, its
> `vouched_from`, and §6:2 to §6:5's fields; it carries no stamp but the voucher's, the hub's none
> among them (ADR-0420 §11:8), and takes no build's conversion (ADR-0438 §3:1 reaching no site of
> PW's).

> **Normative.** A message's vouch keeps the original's position, written instant, author and
> device fields, and its `vouched_from` is the original's position in the same conversation.

> **Normative.** A note's vouch is written by `append_note` in the story that holds the original
> now, with `author` `owner`, no activation, `outside` false and the store's clock, and its
> `vouched_from` is the original's note id; it ends with the build, `StoryNoteAuthor` naming no
> person but the owner.

> **Normative.** `append_note` refuses a vouch, writing nothing, where the story holds no note
> `vouched_from` names, where the named note's own `vouched_from` is set, and where a note it holds
> already names that note.

> **Normative.** `vouch_task` is one atomic step, as `write_scheduled_task` is: it claims the
> call's effect and spends its ticket as that member's first and last steps do; refuses, writing
> nothing, where the store holds no such task, where it has no pending occurrence, where its own
> `vouched_from` is set, and where a task it holds already names it; and otherwise ends its pending
> occurrences `cancelled`, as `cancel_scheduled_task` does, and mints the vouch: a new id, the
> voucher alone as requesters, `outside_content` false, `set_at` the store's clock, and its first
> occurrence due at the original's pending occurrence's `due_at`, or waiting on the same tasks.

> **Normative.** `vouch_task` checks neither the chain nor the pending limit, its vouch taking the
> original's lineage place and pending occurrence, and the store computes no rule instant for it.

> **Normative.** `vouch_message` refuses, writing nothing, where the conversation holds no standing
> message at the position named (ADR-0420 §11:6) and where that message already has a vouch.

> **Normative.** A vouch's record and a widening of a note are each a write to a stored story only
> where they write a story's note, and ADR-0456 §4:1 reaches both: a work it guards writes neither,
> answered in the words `main` answers `note_matter` with.

A vouch's record copies the named record's words and lineage so that it can take its place
(ADR-0414 §11:2). `outside` false and no activation on a note's vouch is the one shape ADR-0303 §3:1
leaves unmarked; a marked vouch would count as outside content wherever read (ADR-0303 §3:6), and so
cure nothing. A vouch is no spawn, so ADR-0350 §3:8's mark does not reach a task's vouch. A vouch of
a vouch is refused because, with one person, every stamp of a vouch is already the voucher's at
`normal`. `vouch_task`'s mint is a new task under ADR-0452 §4:1, and always seen there, every stamp
being the voucher's and ADR-0420 §11:5 refusing a record the voucher may not see. A task shown in a
listing contributes ADR-0438 §2:3's conversion, so its Unknown voice is in the score and a vouch of
it still asks (ADR-0423 §2's note); an entity's voice there reads lower, which only lowers.

### 7. The stores

> **Normative.** A message's vouch is no entry of its transcript: the conversation store keeps it
> beside its messages, keyed by the original's conversation and position, writes no change for it
> (ADR-0293 §5:10), and returns it from no `transcript`, `changes`, device or window read, save
> through a bound read §8 gives and through `vouches` and the export.

> **Normative.** `add_viewers` keys a message by its conversation and position, a note by its note
> id, and a task by its id; a bound store answers `no_such_record` for a record its sight does not
> hold, a note among them whose story it does not hold (ADR-0452 §2:1), and the plan store for an
> id naming no task; viewers naming a group, and viewers or a speaker `stamp_may_be_stored`
> refuses, are the caller's error and no refusal.

> **Normative.** `add_viewers` takes `by`, a person's identifier, records it nowhere and keeps no
> earlier viewers: the record of a widening is the audit trail's record of its call.

> **Normative.** From the change that builds each store's triad, a bound read of it leaves out a
> name a record carries of a record its sight does not hold, a reply's `replies_to` and a task's
> wait's named tasks among them (this list is not exhaustive), as ADR-0420 §6:6 and ADR-0414
> §10:15 have it.

> **Normative.** `ConversationExport` carries the vouches; deleting a message deletes its vouch in
> the same step; `stamp_deleted` and `drop_if_eligible` drop a conversation's vouches with it; and
> neither a widening nor a vouch writes a change row.

> **Normative.** `vouched_from` is carried wherever its record is, and shown to no model.

> **Normative.** Each store's schema change advances its label with an upgrade and ADR-0326 §4:2's
> test, and `scripts/upgrade_check.py`'s coverage: the plan store's for `vouched_from` in its task
> record; the story store's for a `vouched_from` column, which `notes_never_rewritten` covers; the
> conversation store's for §7:1's vouches; and the memory store's, in PW-a0, for `holder_ticket` and
> §3's `LabelKind` member in a stored episode.

> **Normative.** Each triad corrects the documentation `add_viewers` makes false: `StoryNote`'s
> *fixed after*, `ScheduledTask`'s *none changes the score*, and `TranscriptMessage`'s *One entry of
> a conversation's transcript* and its home's *no write changes it*.

> **Normative.** ADR-0420 §11:2's "a `StoryNote` or `StoryFirstNote`" names one stored type, a
> story's note, the first note being stored and read as a `StoryNote`, and `StoryFirstNote` takes
> no `vouched_from`.

ADR-0293 stays true. §5:1 and §5:2 speak of a transcript's entries, and a vouch is none. §5:8,
"Deleting a message deletes it alone: a reply to it stays", speaks of messages, and a vouch is no
message; deleting its original with it leaves no copy of words the person deleted. §5:10's changes
to the chat space, "a message added, a message deleted, a conversation started or deleted, a device
added or removed", hold none of a vouch's or a widening's, and §5:12's marker carries no text since
the vouch goes with it. So no record is written on ADR-0293. ADR-0420 §15's paragraph, that
`add_viewers` "writes stamps a record already holds", is why `by` is stored nowhere: a log of
widenings would be a stored shape §15 says none takes.

### 8. What a vouch leaves out

> **Normative.** ADR-0420 §11:7's reads are the reads made through a work's sight whose
> `person_requesters` include the voucher; a sight made for an owner's act, a producer or a run, and
> the devices' reads, are not reached (§10's O2).

> **Normative.** `Sight.person_requesters` holds the persons among the requesters a work's sight is
> made from, and `Sight.episodes_left_out` the activations whose episodes §8:3 leaves out; only
> `Sight.of_work`, and `Sight.of_unminted_work` (ADR-0455 §3:1, lane PI-b3a's), set them, each
> empty on every other sight; a sight made again keeps them, a meet holding the persons both sides
> hold and every activation either side names; and neither changes any store's answer until PW-b.

> **Normative.** From PW-b, each of the conversation, story and plan stores, bound to a sight whose
> `person_requesters` include a vouch's voucher, answers as though that vouch's original were not
> held and the vouch were held in its place, at the original's place in the read's order and not at
> its own; and the memory store, so bound, answers as though no episode `episodes_left_out` names
> were held.

> **Normative.** The code that makes a work's sight gives `episodes_left_out` the activations
> `ConversationStore.vouches` names for each of its person requesters: the activation that took in
> a vouched user's message, and the one whose effect wrote a vouched assistant's message, each
> episode being left out whole; no copy of a note or a task's instruction is left out, no stored
> link making an episode hold one as a part.

> **Normative.** A vouch reaches the reads of a work whose sight is made after it was written; the
> work that wrote it keeps what it saw.

ADR-0383 §6:1 has a sight be "a non-empty set of bounds, and, where it is a work's, that work's
activation", so §8:2's values are a partial supersession of it in the addition alone (§13). Only
persons vouch (ADR-0420 §11:5), so the sight carries its person requesters rather than every
requester, the smaller value. The episode is left out whole because the build has no way to show an
episode without one part, and that is the one way its copy is shown nowhere; its score then enters
no later work's score. **The cost, for the coordinator to tell the owner:** the voucher's later works
recall nothing of that exchange, the assistant's reply in it included. A reader whose work the
voucher does not request sees the original and, for a note, the vouch at its own place, the story's
end, and never a message's vouch. Not left out (this list is not exhaustive): a summary version that
took a note in, a memory whose supports point at a left-out episode (ADR-0456's case), and a task's
earlier firings' episodes, each keeping the original's words and stamps (ADR-0417 §4:14).

### 9. The declarations

> **Normative.** Each tool is declared as the person calls are (`_declared` in
> `orchestration/person_calls.py`), its one kind `SOLE_KIND`, `safe_to_repeat` true, its
> idempotency natural and its reversibility irreversible, and is offered only in a work one of
> whose requesters is a person.

> **Normative.** Each kind's starting rows are written in the change that registers its
> declaration, at ADR-0418 §3's table's `confirmed` (ADR-0418 §3:2, §3:14).

> **Normative.** A widening's and a vouch's card shows the named record's exact text by
> `RequestedCall.wording`, as the store held it in the asking round (ADR-0420 §5:3, ADR-0414
> §11:1).

> **Normative.** Each not-done names its condition in words of its change, naming no holder, viewer
> or record left out (ADR-0420 §6:6), and `holder_ticket` takes a reason of its own beside PO-d2's.

A second widening answers `already_held` and a second vouch is refused, so neither is a deliberate
repeat, which ADR-0420 §11:9's "as they reach any call" allows. The rows land with the declarations
because a kind is written once and, with no value, with no rows.

### 10. The owner's open questions

Put to the owner by the coordinator on 2026-12-12 and unanswered; the build holds each default,
and an answer otherwise takes a decision.

| | Question | The build's default | If the owner says otherwise |
| --- | --- | --- | --- |
| O1 | What vouching reaches | A note, a task's instruction and a hub chat message alone (ADR-0420 §11:2); a pin, a profile field, a memory, a story header and a line message stay lowered or narrow | A decision settling each further type's vouch (ADR-0420 §18), before deploy; ADR-0438's amended Consequence rewritten |
| O2 | What the owner's devices show of a vouched message | The original (§7:1, §8:1) | A change for vouches, device frames, and an owner's act's sight leaving the original out, with a record on ADR-0293 §5:10 |
| O3 | Whether a widening may reach anyone | People and entities, not anyone (§5:2) | Anyone admitted: a model may then propose making a record anyone's on one card |

### 11. What changes against `main`

| # | From | What changes |
| --- | --- | --- |
| 1 | PW-a0 to PW-a3 | Nothing a person meets: the stores' and episodes' labels advance and `PROTOCOL_VERSION` with them |
| 2 | PW-b | Nothing until a vouch exists |
| 3 | PW-c1 | A widening is offered in a person's work and asks one card to the owner whatever its row; on the yes the record's stamps gain the connection's audience, and every sight its new viewers meet then holds it |
| 4 | PW-c1 | A widened task's later firings start at its wider privacy, so their reports into the wider place pass (ADR-0414 §10:11) |
| 5 | PW-c1 | A widened reply no longer names, to its new viewers, the message it replies to where they do not see it |
| 6 | PW-c2 | Vouching is offered; on the yes the voucher's later works read the vouch where the original was, a message's episode left out whole, and a vouched task's original shows as cancelled to the Task Manager |
| 7 | PW-c2 | The owner's devices still show the original message (O2) |

### 12. What ends when

| Clause | Ends |
| --- | --- |
| §2 | When PW-c2 merges |
| §3 | When the change building each shape merges; the shapes stay as built |
| §4 | Does not end: `FixedGround`'s member stays, and so does ADR-0415 §7:1's count |
| §5:1 to §5:3 | At the latest the last lane, or a decision on naming a widening's viewers |
| §5:4, §5:5 | When a second person is admitted |
| §6:3 | With the build's built marks, and at the latest the last lane |
| §8 | With a decision on leaving out a part of an episode, and at the latest the last lane |
| §10 | At each answer of the owner's |
| Every other clause | At the latest the last lane |

### 13. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0307, ADR-0383, ADR-0393, ADR-0418, ADR-0420 and ADR-0444 and in a dated header note on each,
> and its amendments in a dated header note on ADR-0418, ADR-0420 and ADR-0438, atomically with this
> ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the changes take effect on this
> ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0307 §5:1 | **Partially superseded**, in the addition alone: a hub chat message's label | §3, §5:7 |
| ADR-0383 §6:1 | **Partially superseded**, in the addition alone: a work's sight also holds its person requesters and the episodes it leaves out | §8:2 |
| ADR-0393 §5:1, in *once*; §5:5's first limb, in *No write widens a mark* | **Partially superseded** for a widening under its holders' tickets | §5:8 |
| ADR-0418 §6:5, §6:6 | **Partially superseded**, in the addition alone: `holder_ticket`, ADR-0415 §7:3's rule | §4 |
| ADR-0418 §6's note, *The fixed grounds are ADR-0415 §7:1's two* | **Amended**: the member §4 adds is no ground of §7:1's | §4 |
| ADR-0420 §11:4, in *a third fixed ground* | **Partially superseded**: the member carries ADR-0415 §7:3's rule | §4:1 |
| ADR-0420 §11's note on *a third fixed ground* and the requirement it makes; §16's row on ADR-0418 §6:5; §21's ruling 13; §15's `StoryFirstNote` row | **Amended** | §4, §7:9 |
| ADR-0444 §2:9, in *§12:2's PW after PO as after PO-e*; its §17's bullet on PW | **Partially superseded**: binds PW-c1 and PW-c2 alone | §2:7 |
| ADR-0438's Consequence, *until vouching is built* | **Amended**: holds for a note, a task's instruction and a hub chat message alone | §10's O1 |
| ADR-0415 §7:1, §7:3 | Read: both stand; the holders' tickets are no ground of §7:1's | §4 |
| ADR-0293 §5:1, §5:2, §5:8, §5:10, §5:12 | Read: stay true; a vouch is no entry | §7 |
| ADR-0420 §12:2; ADR-0444 §2's note | Read: "after" binds PW-c1 and PW-c2 | §2 |
| ADR-0442 §6:2 | Read: "from PW" is PW-c1's | §2:8 |
| ADR-0420 §15; golden rule 5; ADR-0015 §5 | Applied: the shapes §15 does not list, recorded here | §3 |
| ADR-0414 §3:4, §3:8, §10:3, §10:4, §10:11, §10:15, §11:1 to §11:6 | Applied | §5, §6, §7:4 |
| ADR-0417 §3:7, §4:13, §4:14 | Applied | §5:1, §8 |
| ADR-0420 §5:3, §6:6, §11:1 to §11:9 | Applied | §5 to §9 |
| ADR-0451 §3:1, §3:2, §5:1; ADR-0444 §5:2 | Applied by likeness: a fault is not done | §5:2, §5:6 |
| ADR-0452 §2:1, §4:1; ADR-0456 §4:1; ADR-0438 §3:1, §9's table | Applied | §6, §7:2 |
| ADR-0303 §3:1, §3:6; ADR-0350 §3:8 | Applied: a vouch carries no built outside mark | §6:3, §6:5 |
| ADR-0326 §4:2; ADR-0124 §9:2; ADR-0418 §3:2, §3:14 | Applied | §2:2, §7:7, §9:2 |
| ADR-0070 §1; ADR-0082 §1, §2 | Applied: each clause tested, recorded on its header | this section |

ADR-0307 takes a record because §5:1 lists the label kinds and a new one makes that false, as
ADR-0321, ADR-0350 and ADR-0364 recorded theirs. ADR-0383 takes one because §6:1 says what a sight
holds. ADR-0393 takes one because a reader holding §5:1 or §5:5 alone would refuse the widening of a
message's label or a task's mark that ADR-0414 §10:11 needs; ADR-0414 superseded §5:5's last limb
alone. ADR-0418 takes one because §6:5 names `FixedGround`'s members, as ADR-0444 recorded a seventh
`RowRefusal` against §3:9, and its §6 note counts them as ADR-0415 §7:1's. ADR-0420 takes one because
§11:4 calls the member a third ground, which ADR-0415 §7 does not hold, and §1:2 has a merged clause
govern; and its unmarked note, rows and ruling repeat the word, and §15's row gives `StoryFirstNote`
a field this decision does not add. ADR-0444 takes one because a reader holding §2:9 alone would hold
five of PW's changes after PO-e. ADR-0438's Consequence is unmarked and made false for three types.
ADR-0415 takes none: its §7:1 and §7:3 stay true as written. ADR-0293, ADR-0420 §12:2 and ADR-0442
§6:2 take none (§7's note, §2's note). No other sentence becomes false (ADR-0082 §1).

### 14. What this decision leaves to others

- **PW's briefs**: every name, module and test; §3's names if a lane finds better ones; the
  label's prefix; the not-done words; how the code beside the tools reads the holders and the
  connection's audience.
- **ADR-0420 §5:3 for every other tool's card** that names a stored record, which no lane of PO
  built: [#4169](https://github.com/leonapivato/ai-assistant/issues/4169).
- **The owner** (§10): O1 to O3; and, for the coordinator to bring to the owner, ADR-0415 §7's note
  that its §7:3, on which `holder_ticket` rests, departs from a reading of the owner's widening
  sentence that was never put to the owner in those words.
- **A decision on leaving out a part** of an episode, which ends §8's whole-episode leaving-out.
- **A second person**: widening with another holder's ticket (ADR-0420 §18), a vouch of a vouch, a
  note's vouch by a person other than the owner, and §5:4's holders.
- **A build of ADR-0422**: the remover list on a widening and a vouch (ADR-0422 §9:4, §9:7; ADR-0426
  §4:4 to §4:6), and the maker of an entity (ADR-0420's header).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rulings do not name.

### 15. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling**, given on 2026-12-12 on
the lane's rulings table: the cut and its order (§2), on the lane's proposal of seven changes over
the brief's three; the shapes (§3); `holder_ticket` read as ADR-0415 §7:3's rule with no record on
ADR-0415 (§4), given anew over the lane's proposal of a record there; the widening's viewers by a
connection, on the lane's dispute of the brief's new label, with what the card shows (§5:1 to §5:3);
the message's vouch held beside its transcript with no record on ADR-0293 (§7:1); the leaving-out in
the bound stores by a work's sight (§8), with the whole episode left out and its cost told to the
owner; and every other reading and pick of §5 to §9, as the lane's table had them.

**This decision's own:** every wording and name; the sorting of the rulings into clauses; §6's and
§8's notes; §11's rows; §12's endings; and the records of §13.

## Consequences

- PW's seven changes can each be reviewed against merged text; five of them can merge before PO-e,
  and none moves what a person meets before PW-c1.
- A widening is one card to the owner, adding the people and entities a shown connection reaches;
  a task's instruction set in a private chat can be let report into a wider place.
- A vouch makes the owner's later works read the owner's own words where a lowered record was,
  curing a note, a task and a hub chat message confirmed after outside content.
- Harder: a vouched hub chat message's episode is lost from the voucher's recall whole; the
  owner's devices still show the original; a pin, a profile field and a line message have no cure
  in this build (O1); and `Sight` gains two values a later decision on parts may retire.
- **Revisit** if a second person is admitted, if a decision rules on leaving out a part, if the
  owner answers O1 to O3 otherwise, or if the build is deployed before PW-c2.

## Alternatives considered

- **PW as three changes, storage, reads and tools (for §2).** The tools alone were sized at 2,500
  to 4,000 lines, past one review window, and ADR-0418 §3's table lets widening and vouching land
  apart; and the `core` values in their own change keep each store's triad free of another
  store's file.
- **A record on ADR-0415 §7:1 (for §4).** ADR-0415 is the owner's permissions design, and its own
  §7:3 already sets the holders' tickets beside §7:1's two grounds; what read otherwise was
  ADR-0420's wording and the build's docstring.
- **A new label for people, entities and groups (for §5:1).** A `core` kind and a minting rule for
  every identity a work might name, where the build's uses each name a place; an `L` label names
  every connection a work is shown.
- **The leaving-out as a list of reads in orchestration (for §8).** A closed list: a read added
  later would show the original. The bound stores reach every read through the sight.
- **Every requester on the sight (for §8:2).** Only a person vouches, so the person requesters are
  the smaller value and say all §11:7 needs.
- **An episode shown with its copy's words left out (for §8:4).** It needs a way to show an episode
  without one part, which ADR-0414 §4 leaves undecided, and cures nothing on the voices side: the
  episode's score holds every part's stamps (ADR-0417 §4:13), the reply's among them.
- **A message's vouch as a new transcript entry (for §7:1).** ADR-0420 §11:6 forbids "a new message
  of the place", and devices would show it.
- **A log of widenings with `by` (for §7:3).** A stored shape ADR-0420 §15 says `add_viewers` does
  not take; the audit trail already records the call.
