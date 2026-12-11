# 441. For the length of the build, the check's swap is cut in three and reads what ADR-0418's check leaves open

- Status: Partially superseded by ADR-0444 (§11's row for §7, for its limb on a `request_approval` naming a call the check passes: that limb holds until the last lane, and only the limb on the send's yes beyond its mark ends with the way out's swap) and ADR-0453 (§4:4, in *handed to no check but `check_authority`*, for the length of the build: a requester's live stamp is also read, as part of the start, by the test of whether a tool's, a connection's or a profile part's stamp changes nothing about a work as it starts; it is still stored nowhere, carried into no write and moves no score)
- Date: 2026-12-08
- Scope: the readings lane Q's second half (ADR-0418 §6, §7 and §10:3's swap, lane Q2) is built
  on, holding for the length of the build alone, each ending where §11 says. It states its status
  and scope (§1); the cut (§2); a request's person (§3); the score the check is handed (§4); a
  requester with no stamp (§5); an ask in a work that is no person's (§6); a request for a call the
  check passes (§7); the mode (§8); the offer's weighing (§9); three small cases (§10); what ends
  when (§11); what changes against `main` (§12); earlier decisions (§13); what it leaves (§14);
  and whose each point is (§15).
- Authorization: the coordinator's rulings of 2026-12-08 on gaps a survey of `main` at
  `3953781f2` found in ADR-0418 §6, §7 and §10:3, given to the lane that wrote this decision,
  which the coordinator assigned 0441, with one ruling (§6) withdrawn and given anew after that
  lane stopped on it. The work is owner-directed and under no milestone (the owner, 2026-12-06:
  "do the one build, no milestone needed"). No owner sentence is quoted beyond that one, and none
  was asked: **every rule is the coordinator's ruling and every wording this decision's own**
  (§15), for the coordinator to ratify or turn back.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It decides how the build of ADR-0418 §6 and §7 is cut, what
  `check_authority` is handed, what a confirmation request's person reads, and which readers of the
  built check stay until a later lane, so it takes the adversarial and the architecture review.
- **Partially supersedes**, each for the length of the build and in the scope §13 gives: ADR-0418
  (§6:1, in *the activation's score*; §7:1, in *the asking call's addressees as §6:8 found them*,
  between Q2b and Q2c; §10:1, in *leaving no reader of it*, and §10:3, in *no caller reads ...
  `tap_runs_for` or `check_call`*, each for the readers §9 names); ADR-0423 (§2:1, in *a call is
  checked for authority on the activation's score*); and ADR-0439 (§2:1; §2:3; §11:1's last limb,
  *Q2's check reading the stored requesters and the activation's score as ADR-0418 §6 has it*). It
  amends nothing else.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §11's row for §7, *With the audience decision's lane for the send's yes*, read with §1:2: from the way out's swap only §7:1's limb *the yes the check of a send asks beyond its mark* ends, that yes being a privacy shortfall `check_authority` asks on with ADR-0418 §6:8's addressees; the limb for a `request_approval` naming a call `check_authority` passes, with §7:2 and §7:3 as they reach it, holds until the last lane (ADR-0444 §10). Every other clause stands. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the way out's swap, its PO-d (ADR-0444 §2:5). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-11 by [ADR-0453](0453-for-the-length-of-the-build-how-tools-showns-swap-is-read-and-what-it-changes-that-adr-0445s-rows-do-not-list.md) — for the length of the build alone, until a decision, made at the last lane at the latest, on what a requester's live stamp is in the finished design. §4:4, in *handed to no check but `check_authority`*: a requester's live stamp (§4:2) may also be read, as part of the start, by ADR-0420 §10:4's test of whether a tool's or a connection's stamp changes nothing about the work as it starts, and by ADR-0420 §9:5's test of a profile part, the start holding the work's requesters (ADR-0445 §6:1) by their live stamps. The rest of §4:4 stands: the live stamp's viewers are anyone, and it is stored nowhere, carried into no write, and changes neither the activation's score, nor any stored score, nor any write's carried score; ADR-0453 §3:1 keeps no chat stamp, and §3:4 puts in front no profile part, that passes either test by a live stamp alone, so no live stamp moves a score through them (ADR-0453 §3:3, §3:4). Every other clause stands. This replacement takes effect on ratification of ADR-0453. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0418 §6 decides authority by one pure function, `check_authority`, over the call's kind, its
table, the activation's score, its requesters, their trusted entities and the fixed grounds; §7
gives a confirmation request its addressees in place of its person and a tap its speaker and
sureness; and §10:3 has lane Q swap the built check for the new one. ADR-0439 cut Q in two (§2:1
there): Q1, ADR-0418 §5, merged as `3953781f2` (#4092), and Q2, ADR-0418 §6 and §7 with §10:3's
swap. A survey of `main` at `3953781f2`, made for Q2 before any of its code, found cases the
merged text does not settle. The coordinator ruled each, and one ruling was withdrawn and given
anew when the lane writing this decision found it could not be built (§15). This decision records
them so Q2's changes and their reviewers read merged text.

**As built**, read at `main` `3953781f2`, and what ADR-0429's lane then changed (`IdentityStore`)
re-read at `e37cfc6ce`:

- **The check.** `AuthorizingStage` decides by the worked-out check (`say_check_facts`,
  `runs_for`, `worked_out` in `orchestration/say_check.py`, over `check_call` in
  `orchestration/permission_check.py`) while its mode decides, and by its counting arm
  (`checked`, `check_runs_for`) while it counts. The composition root passes the deciding mode
  (`SAY_CHECK_MODE` in `app/composition.py`); a stage built by hand counts. A ticket's call is
  checked for the person `tap_runs_for` reads, by R's interim `check_confirmed` in
  `orchestration/permission_check.py`. Absent from `src/`: `check_authority`, `AuthorityCheck`,
  `VoiceCheck`, `VoiceOutcome`, `CheckVerdict`, `RefusalGround`, `FixedGround`,
  `RecordedCall.authority`, `ApprovalRequest.addressees`, `ApprovalTap.speaker`.
- **The activation's score.** `ActivationState.activation_score` is ADR-0438 §2's union, and holds
  no relay mark and no sureness read when an input is taken in (§2:5 there). The live work keeps
  each line and hub chat sender as its reader read the link when the input was taken in
  (`SenderReads`, `LinkRead` in `orchestration/channel_kinds.py`), and its level is bounded by them
  (`ActivationState._standing`, ADR-0439 §8:2). A model's relay mark is kept on the state
  (`ActivationState._relayed`) and reaches the built check through the work's say.
- **A request's person.** `ApprovalRequest.person` is read by: the plan store's homes and its
  bound store's holding (`planning/store.py`, `planning/sqlite_store.py`, `testing/planning.py`),
  the duplicate step and `person_approval_requests` (`planning/approvals.py`,
  `testing/_approvals.py`), the acting write (`ApprovalCalls.run_claiming`, `_writing` in
  `orchestration/approval_calls.py`), the authorizer (`_ticket_held`, `_waiting_on_a_card`,
  `_text_on_a_card` in `orchestration/authorizer.py`), the person model's calls
  (`orchestration/person_calls.py`), the engine's tickets shown and panel tap
  (`orchestration/engine.py`) and the line card's tap (`TelegramCards.tap` in
  `orchestration/telegram.py`); and four Protocol docstrings name it (`PlanStore`'s home and bound
  store, `write_approval_request`'s duplicate, `person_approval_requests`) with two of
  `AssistantEngine` (`approvals`, `tap_approval`). ADR-0418 §12 lists none of these.
- **Who may ask.** A work no person's (`persons_work` in `orchestration/work_facts.py`, ADR-0368
  §9:5) is offered no `request_approval` (`PhasePath._not_here`, `_NO_ONE_TO_ASK`), has no asker
  (`PhasePath._asker`), and its sight, holding an anyone bound for an unidentified sender
  (`Sight.of_work`), sees no person's home, so a request written into one is not made
  (`ApprovalCalls._writing`, ADR-0388 §6:2). A work whose requesters hold a person beside Unknown
  is such a work (ADR-0440 §3:1).
- **The offer.** `could_use`'s weighing reads `check_call`, `checked` and `tap_runs_for`
  (`orchestration/could_use.py`), and the deciding offer's subject is the module function `_ceiling`'s in
  `orchestration/phase_path.py`, `ceiling_subject` over `would_carry` (`orchestration/say_check.py`).
- **People.** The hub admits one person, the owner (`_ADMITTED` in `orchestration/work_facts.py`).
  The one `IdentityStore` member that adds a person, `create_person`, makes a person with no
  access to the hub, whose link stands lowered to Unknown from its making (ADR-0429 §4:1).

**Words** are ADR-0418's and ADR-0439's: requesters, the build, the built check, Unknown's row, a
voice, addressees, the last lane. **Q2** is lane Q's second half (ADR-0439 §2:1), and **Q2a**,
**Q2b** and **Q2c** its three changes (§2:1). **A work that is no person's** is one for which
`persons_work` gives no person, the reading ADR-0440 names "whose work a work is". **A live
stamp** is a stamp §4 has the caller build and store nowhere. **PT** is ADR-0420 §15's lane. A bare
section reference, such as §4:2, is to this decision.

## Decision

We will record the coordinator's rulings for lane Q2: Q2 built as three changes; a request's
person kept as a value derived from its addressees; the check handed the activation's score taken
together with live stamps for each sender as taken in and for a relay mark; a requester with no
stamp refused as an argument; an ask in a work that is no person's raising no request; a request
for a call the check passes asked of §6:8's addressees; the counting mode removed from the check
alone; the offer's weighing left on the built pieces until PT; and three small cases. We will also
say when each ends and what each changes against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §10 hold from Q2a's merge, each until the moment §11 names for it and at
> the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core`
> type, field, stored shape or wire frame beyond those ADR-0418 §12 gives lane Q, save the derived
> value of §3:1.

### 2. The cut

> **Normative.** Q2 is built as three changes, in the order Q2a, Q2b, Q2c, each leaving `main`
> working.

> **Normative.** Q2a builds the six `core` types of ADR-0418 §12's row for them (`FixedGround`,
> §6:5; `AuthorityCheck`, `CheckVerdict`, `VoiceCheck`, `VoiceOutcome`, §6:11 and §6:12;
> `RefusalGround`, §6:13), `RecordedCall.authority` optional and written by nothing, with the
> memory store's label step it owes (ADR-0417 §8:9), and the pure `check_authority` and §6:9's
> `check_confirmed` in a module of their own, held by tests against ADR-0418 §6:1 to §6:14 and
> called by nothing; R's interim function named `check_confirmed` stays where it is until Q2c, and
> nothing decides differently.

> **Normative.** Q2b builds ADR-0418 §7:1, §7:2, §7:3's gate and §7:5's upgrade, and until Q2c
> writes a request's addressees as the one person the build asks today.

> **Normative.** Q2c builds ADR-0418 §7:4 and §10:3's swap, with §3:4 and §4 to §10 of this
> decision.

> **Normative.** ADR-0418's "from Q" reads from the change that builds its clause: §6:16's new
> field from Q2a and its *no record writes `RecordedCall.check`* from Q2c; §7:1 and §7:2 from
> Q2b; §10:3 from Q2c.

> **Normative.** Q2 merges when Q2c merges: every "when Q2 merges", "with Q2" and "until Q2" of
> ADR-0439 and ADR-0440 reads as Q2c, and Q2a and Q2b end none of the readings those decisions
> give.

ADR-0418 §14 is not marked ("made by none of this decision"), so the cut binds through ADR-0439
§2:1 alone, which it replaces. §10:1's swap holds for Q2c: Q2a adds values nothing calls, as T
did (ADR-0418 §14's first item), and Q2b reshapes the stored request and tap whole, each reader of
them adapted in the same change. Nothing is deployed between the three (ADR-0417 §9:5, ADR-0420
§12:4). Each change bumps `PROTOCOL_VERSION` where ADR-0124 §9:2 requires (ADR-0418 §10:7). Q2b's
interim addressees are the one person `PhasePath._asker` names, the person the built check's card
asks, which §3:1 derives back as the request's person, so no reader of a request moves before Q2c.

### 3. A request's person

> **Normative.** For the length of the build `ApprovalRequest` keeps `person` as a read-only value
> derived from its addressees, the first of them, as ADR-0418 §5:7 keeps a task's `person`, never
> serialized or sent on the wire.

> **Normative.** Every built reader of a request's person reads that derived value: its home, the
> bound store's holding, the duplicate step, `PlanStore.person_approval_requests`, the engine's
> listing and panel, the ticket's "its person" checks (ADR-0361 §5:3, ADR-0396 §4:7) and every
> other reader the Context names.

> **Normative.** An answer settles a request by ADR-0418 §7:3, its speaker among the addressees
> and at `normal`, and never by the derived person.

> **Normative.** Where the built code reads the work's person to find, hold or write a request,
> Q2c reads in its place the derived person of the request concerned, for a request being raised
> the first of the addressees it is raised to.

ADR-0418 §7:1 puts `addressees` in place of the stored `person` and §12 lists no Protocol row for
§7, while four `PlanStore` docstrings and two of `AssistantEngine` name a request's person. Keeping
the person derived keeps each of them true, so no Protocol member's signature or documented meaning
changes beyond §12's rows. ADR-0418 §6:8 gives addressees in the requesters' order, so the first is
a fixed one. With one person admitted every request's addressees are that person and no outcome
moves. **Nothing on `main` admits a second person requester**: `_ADMITTED` holds the owner alone,
and a person `IdentityStore.create_person` makes is never a requester, since its link "stands
lowered to Unknown from its making" and input arriving by its account is "read as an unidentified
sender's, its stamp's speaker Unknown" (ADR-0429 §4:1). What a request with several person addressees is, whose home and whose panel, is left
to the decision that admits a second person (§14).

### 4. The score the check is handed

> **Normative.** Q2c's caller hands `check_authority`, as the score of ADR-0418 §6:1 and §6:2, the
> activation's score (ADR-0438 §2) taken together with the live stamps of §4:2 and §4:3, by
> `scores_together`.

> **Normative.** For each sender of each input the work took in whom the live work holds as read
> when the input was taken in (`SenderReads`), a live stamp of the speaker that sender was read
> as, at the sureness read then by ADR-0417 §2:3's conversion, `strong` read as `normal`, and
> Unknown's stamp where it was read as Unknown.

> **Normative.** One live stamp of Unknown where a relay mark stands in the work (ADR-0407 §4:3,
> kept by ADR-0413 §7:7 and §8:1).

> **Normative.** A live stamp's viewers are anyone, and it is stored nowhere, carried into no
> write, handed to no check but `check_authority`, and changes neither the activation's score, nor
> any stored score, nor any write's carried score.

> **Normative.** `check_authority` keeps ADR-0418 §6:1's arguments, the score among them, and is
> given no stored record's score beside it (ADR-0423 §2:1).

§4:2 keeps ADR-0439 §8:2's bound for the check: a sender's voice is read at the lower of its
stamps in its inputs' scores and its live stamp, so it never stands above how it was read when its
input was taken in. It also gives every requester found when the work started a stamp in the score
the check reads, since the requesters are the senders as taken in (`found_requesters` over the
trigger's senders, `ActivationState`'s start), which closes the case of a link changed between a
message's arrival and its take-in. The live work holds such reads for a line and a hub chat input;
for any other input a sender is the speaker of a stamp its input's score already holds (ADR-0418
§5:2), so this limb adds nothing there. §4:3 keeps the relay mark's voice, which ADR-0438 §2:5
keeps out of the activation's score, in the check: ADR-0407 §4:3 stands by ADR-0413 §7:7 and
§8:1, and ADR-0418 §1:2 has a merged clause of ADR-0413 govern where a type here would read it
otherwise.

**Viewers.** A stamp must hold viewers (ADR-0417 §4:1). `check_authority` reads a voice's speaker
and sureness alone (ADR-0418 §6:2), and a live stamp reaches no write and no privacy check, so its
viewers are read by nothing; anyone is written because it narrows nothing, as ADR-0418 §8:3's
lowering stamps carry anyone.

**How it stands with the merged text.** ADR-0418 §6:1 has the check decide on "the activation's
score", which ADR-0438 §7:2 identifies with ADR-0438 §2's score, and ADR-0423 §2:1 has a call
"checked for authority on the activation's score". Handing that score taken together with live
stamps replaces those words for the length of the build, and §13 records it. ADR-0423 §2:1's
second limb stands: a live stamp is no stored record's score. ADR-0438 §2:5, §7:2 and §7:3 stand:
the activation's score is unchanged, a later lane may rely on it as before, and no stamp is added
to it, so §7:3's kept step is not engaged. ADR-0418 §5:6, a sender's sureness "stored nowhere
else", stands: a live stamp is stored nowhere. ADR-0439 §11's row ending §8:2 "as the built check
reads the level" stands as written; ADR-0439 §11:1's last limb, which says what Q2's check reads,
is replaced by §4:1.

### 5. A requester with no stamp

> **Normative.** A requester of whom the score §4:1 hands holds no stamp is ADR-0418 §6:2's refused
> argument, and the call is not done.

After §4, a requester found from an input's senders holds a stamp: a line or hub chat sender has
§4:2's, and any other sender its input's score's. Of the other requesters `found_requesters`
gives, an informational event's work's Unknown holds the Unknown stamp its trigger is scored with
from its say (`_arrived_score` in `orchestration/activation_state.py`), a tap's outcome's
confirmer the tapper's stamp in its trigger's score (ADR-0439 §6), and a task's work's requesters
the stamps of its instruction's score. That last fails where a task's requesters hold a person and
its instruction's score holds that person's stamps as Unknown's: a task set at none, as ADR-0440
§3:2 has it. **What was verified**: the requesters and scores above, read in the code. ADR-0440 §3
establishes that the Task Manager, the one production writer of a task, sets no task for a work
whose requesters hold a person beside Unknown; a work a raised link leaves standing at none
(ADR-0439 §3:2) is likewise no person's work and offered no spawn (`PhasePath._not_here`), so this
decision found no production path to such a task. **What was not verified**: no test shows the
raised-link case end to end, and none shows that no other path writes a task at none with a person
among its requesters. The case is listed as test-only (§12).

### 6. An ask in a work that is no person's

> **Normative.** `check_authority` gives ADR-0418 §6:7's verdict and §6:8's addressees whatever the
> work is, and the call's `AuthorityCheck` records them.

> **Normative.** Where the verdict is `asks` in a work that is no person's, the caller raises no
> request and the call is not done, with no one asked (ADR-0368 §7:4).

§6:2 is the general case: a work whose requesters hold a person beside Unknown (ADR-0440 §3:1),
and a work whose person requester's inputs' scores hold no stamp of them, read as unidentified
(ADR-0439 §3:2), whose live stamp (§4:2) can make the person's voice short where Unknown's meets
its row. In each the check finds the person among the addressees and so asks. The build cannot
raise that ask: ADR-0368 §7:4 holds such a work to asking for none "until a further decision rules
how it asks and from whom"; ADR-0361 §2:5 refuses it `request_approval`; ADR-0420 §5:1 has the
request raised by that call, "no other mechanism raises one"; and ADR-0388 §6:2 makes no write the
store checks for an equal waiting record where the writer's sight does not see the home it lands
in, which for a request is its person's (§3:1) and which such a work's sight does not see
(ADR-0440 §3:1). ADR-0418 §6's note has "What the caller does with an outcome that asks stays as
built". So no request is raised, as on `main`, the record saying the check asked; and where `main`
allowed the call, reading the person at none against Unknown's row (ADR-0439 §3:1), while the
check finds the person short of a row of their own, the call is now not done, which §12 lists as
only lowering. What such a work is shown and offered stays as built until the lane ADR-0440 §2:4 names.

### 7. A request for a call the check passes

> **Normative.** Where the build raises a confirmation request for a call `check_authority`
> passes, a `request_approval` naming a call that would run freely (ADR-0361 §2:3) or the yes the
> check of a send asks beyond its mark (kept by ADR-0413 §3:7 until the audience decision), its
> addressees are found by ADR-0418 §6:8's rule, the person requesters for whom `read_row` gives a
> row, in the requesters' order.

> **Normative.** `AuthorityCheck.addressees` stays not empty exactly where the check asks (ADR-0418
> §6:11).

> **Normative.** Where §7:1's addressees are empty, the request is not raised and the call is not
> done.

**Such a request is raised only in a person's work, as the build has it**: a work that is no
person's is offered no `request_approval` (ADR-0361 §2:5), and its send beyond its mark is not done
(`send_outcome` in `orchestration/send_check.py`), and §6:2 leaves both as built. In a person's
work a passing call's person requester reads a row, since a requester's voice is never skipped
(ADR-0418 §6:3) and a voice that reads no row falls short (§2:11 there), so §7:3 is reached in no
work where the build raises a request. ADR-0420 §5:2's "those `check_authority` finds ... whichever
grounds it was short on" speaks of a call that fell short; ADR-0418 §7:1's "at least one" holds
under §7:1 here.

### 8. The mode

> **Normative.** Q2c removes the authorizer's counting arm and every reading of `SayCheckMode` that
> feeds the check or the facts it read (ADR-0439 §10:2), each collapsing to its deciding limb.

> **Normative.** Every other reader of `SayCheckMode` keeps it, with the one value production
> passes, until the last lane.

Each reader on `main`, by which side of §8:1's line it falls:

| Reader | What it reads the mode for | Side |
| --- | --- | --- |
| `AuthorizingStage.__init__`'s `say_check`, `_authorized`'s branch, and every count the branch reaches (`_say_counted`, `stand_in_count.py`, `_message_checked`'s exemption) | Which arm decides | Feeds the check: removed |
| `ActivationState.worked_out_facts` | The facts the count reads | Feeds the check: collapses |
| `start` in `orchestration/activation_state.py` (`record_started(decides=)`, `tapped_facts`), `ActivationState.tap_lowers`, `ActivationState._kept_join_facts`; `started`, `_carries_its_authors` in `orchestration/work_facts.py` | A tap's outcome's facts and a forward's authority (ADR-0439 §10:2) | Facts it read: collapse |
| `PhaseWorking._decides` (`PhaseWorking.check_subject`), `PhaseWorking._input_carries` (`PhaseWorking.authority`, `persons_authority(decides=)`) | Whom the count runs for, and a forward's authority (ADR-0439 §10:2) | Facts it read: collapse (FLAG below) |
| `has_a_sender`, `keeping`, `ask_answers`, the understanding cut's `grounds_decide` and `ChosenBy.decides` in `orchestration/cut.py`; `people_keeps`, `attach_cut_mode` in `orchestration/phase_path.py` | The cut's keeping and what a work is shown (ADR-0398 §5:1, §6:1) | The cut's: keep |
| `ActivationState.call_said` | What a call under a ticket writes | Others' (a write): keep |
| The deciding offer's ceiling, which `PhasePath` reads with `decides` and fixes by the module function `_ceiling` | What a work is offered | Others' (§9): keep |
| `ActivationState.check_decides`, the engine's `_say_check` and `_check_decides`, `PhasePath.say_check_mode`, `AuthorizingStage.say_check`, `SAY_CHECK_MODE`, the enum itself | The one reading every work takes, and where it comes from | Others': keep (FLAG below) |

Two readers do not place cleanly, and Q2c takes either reading, each the same in production:
`PhaseWorking.authority` is read by the check's subject and also by the stop call and a set task's
author, so its mode reading is a fact the check read and also another's; collapsing it gives every
reader the deciding limb production already reads. And the mode's source is the authorizer's
`say_check` today: once the counting arm goes, Q2c may keep the stage carrying the one value for
the cut and the engine, reading neither arm, or have the composition root hand it to them
directly. #3915 and #3945 close with the counting arm.

### 9. The offer's weighing

> **Normative.** Until PT, `could_use`'s weighing and the offer's ceiling go on reading the built
> pieces they read today (`check_call`, `checked`, `tap_runs_for`, `would_carry`,
> `ceiling_subject` and what those need), adapted only where ADR-0418 §7:2 reshapes the tap.

> **Normative.** ADR-0418 §10:3's *no caller reads* binds, until PT, the callers that decide a
> call, and §10:1's *leaving no reader of it* leaves those readers until PT.

PT removes the weighing's authority filter whole (ADR-0420 §10:5, §15; ADR-0418 §6:21), so
rewiring it to the new check first builds what the next lane deletes. **Until PT, what a work is
offered and what the check decides can differ, in the rows of §12 marked as changing a check's
outcome**: a call the check newly passes runs only where the offer, weighing as built, offers it,
and a call the offer offers that the check now refuses comes back not done. `main` is not deployed
in between (ADR-0417 §9:5, ADR-0420 §12:4). #3959 sits on the weighing and is left to PT.

### 10. Three small cases

> **Normative.** Where the identity store cannot be read when the caller reads a person requester's
> trusted entities by `IdentityStore.trusted_by`, the check is not run and the call is not done,
> as the build has it where the tables cannot be read (`AuthorizingStage._tables_now`).

> **Normative.** Under a fixed ground, each voice the check reads a row for is recorded
> `short_by_sureness` with the threshold `confirmed`, a voice that reads no row
> `short_by_speaker`, and a skipped voice `skipped`; the ground is recorded among the check's
> fixed grounds, and the verdict and addressees are ADR-0418 §6:7's and §6:8's.

> **Normative.** A ticket whose confirmer is Unknown is refused by `check_confirmed` with the
> ground `short_under_a_ticket`.

§10:2 reads ADR-0418 §6:5's "requires `confirmed` of every voice it checks": no sureness a voice
carries reaches `confirmed`, so every voice that reads a row falls short of it. §6:12's wording
holds Unknown so: its sureness none, its outcome `short_by_sureness`, the row read Unknown's, and
the threshold `confirmed`, which a `VoiceCheck` records "where it falls short by sureness".

§10:3 reads ADR-0418 §6:9 by §1:2 there. §6:9 checks "the one voice (the confirmer,
`confirmed`)", and Unknown carries no sureness (ADR-0413 §2:2; ADR-0417 §4:1), so that voice cannot
be formed for Unknown; ADR-0413 §4:4 checks an approve's call "for (the confirmer, confirmed)
alone", and §6:8 says no confirmation mechanism serves Unknown. §6:9's "passes where `read_row`
gives the confirmer a row" would pass Unknown where Unknown's row stands, and ADR-0413 governs. The
case cannot occur on a hub carried through ADR-0417's format step: only a stored tap with no
recorded level converts to Unknown (ADR-0418 §7:5), such taps were written at plan store labels up
to 20 (`_LAST_UNTAPPED_LABEL` in `planning/sqlite_store.py`), and the format step drops a file at
26 or below (`_LAST_BUILT_LABEL`); and §7:3 lets no Unknown answer settle a request.

### 11. What ends when

| Clause | Ends |
| --- | --- |
| §2 | When Q2c merges |
| §3 | With the decision that admits a second person, and at the latest the last lane |
| §4 | When a lane gives the activation's score the relay mark and the take-in sureness as kept steps (ADR-0438 §7:3), or makes the check read them otherwise, and at the latest the last lane |
| §5 | With §4, since it reads §4's score |
| §6 | With the lane ADR-0440 §2:4 names, which decides what a work is shown and offered by its requesters, and at the latest the last lane |
| §7 | With the audience decision's lane for the send's yes (ADR-0413 §3:7, ADR-0420 §5), and at the latest the last lane |
| §8 | The last lane |
| §9 | PT |
| §10 | The last lane |

### 12. What changes against `main`

Each row is a case where Q2c's check, by ADR-0418 §6 and this decision, decides otherwise than
`main`, marked with one of: *only lowers*; *a call can now run*; *a refusal becomes an ask*;
*cannot occur*; *test-only*. "ADR-0418's own" says whether ADR-0418's text, or ADR-0439's for it,
lists the change; such rows are listed so they are seen, not ruled here.

| Case | `main` | Q2c | Mark | Rests on | ADR-0418's own |
| --- | --- | --- | --- | --- | --- |
| An entity requester, on a kind whose default row its sureness meets and where Unknown may not | Read as unidentified, against Unknown's row: refused | Its voice against the default row at its sureness: passes | A call can now run | ADR-0418 §6:2; ADR-0415 §8:4 | Yes: ADR-0418 §11's fifth example; ADR-0439 §11's row ending §5:3's reading |
| A trusted entity's voice at `normal`, not a requester | Checked as a stranger in the say | Skipped | A call can now run | ADR-0418 §6:3, §6:4 | Yes: ADR-0418 §11's fifth example. This decision found no path on `main` that puts such a stamp in an activation's score but the hub's, which the built check did not count either |
| A task whose requesters are Unknown | Checked for no one: refused | Unknown's voice against Unknown's row | A call can now run; test-only | ADR-0418 §6:2 | Yes: ADR-0418 §10's note. This decision found no production writer of such a task |
| A requester of whom the score holds no stamp | The person at none, against Unknown's row (ADR-0440 §3:2) | Refused as an argument: not done | Only lowers; test-only | §5 | No |
| An informational event's work whose activation's score holds a person's stamp below a row that person has | Run for anyone alone (ADR-0406 §4:1) | That person's voice short; no addressee: refused | Only lowers | ADR-0418 §6:2, §6:7 | No; the starting tables hold no such row, only a row made by command can (ADR-0439 §3's note) |
| A work whose sender's link was lowered to Unknown between its message's arrival and its take-in | Its requester Unknown, checked as anyone alone | The arrival's stamp of the person, kept in the activation's score, beside Unknown's live stamp, each against its row; where the person falls short, no person requester to ask: refused | Only lowers | §4:1, §4:2; ADR-0418 §6:2, §6:7 | No; it reaches only a kind where that person holds a row stricter than their arrival stamp meets, which only a row made by command can be |
| A work whose requesters hold a person beside Unknown, where that person holds a row of their own stricter than their stamp meets and Unknown's row stands | At none (ADR-0439 §3:1), the person and the unidentified sender each read against Unknown's row: allowed | The person's voice at its own sureness against their row: asks, and no request is raised (§6:2): not done | Only lowers | ADR-0418 §6:2, §6:7; §6:2 | No; it reaches only a row made by command |
| A work a raised link leaves standing at none (ADR-0439 §3:2) | The person at none and an unidentified sender, against Unknown's row | The person at its take-in sureness and Unknown, each against its row; where short, not done (§6:2) | Only lowers | §4:2, §6:2 | No |

**Changes that move no call's outcome:**

- A work whose requesters hold a person beside Unknown, a call that `main` leaves not done: not
  done with no one asked, as on `main`; its record says the check asked (§6). Where `main` allows
  it, the row above can lower it.
- A relayed input, and a link lowered between arrival and take-in to a sureness above Unknown:
  checked with Unknown's voice and at the take-in sureness, as on `main` (§4).
- A forward, a tap's outcome, and whom a person's work asks: as ADR-0439 §4 and §6:1 and the
  build give them, the person requesters with a row being the one person.
- A `request_approval` on a passing call, and the send's yes beyond its mark: raised to the same
  one person (§7).
- A deliberate repeat in a work that is no person's: not done on both, `main` reading it as needing
  a yes no one can give, Q2c refusing it `no_one_to_ask` or recording an ask it does not raise.
- A ticket's call: checked for its confirmer at `confirmed`; on `main` every surface refuses a tap
  by anyone but the request's person and below `normal` (ADR-0439 §9).
- `rests_on` in a several-voice work: the earliest-made speaker's row (ADR-0418 §6:14), where
  `main` named one run's or anyone's run's; no verdict moves.
- Each call's record carries an `AuthorityCheck` (ADR-0418 §6:16); a request carries addressees
  and a tap a speaker and sureness (§7:1, §7:2), the request's person derived (§3).

No row here is "a refusal becomes an ask": the one case the survey found of it is §6's, which
raises no request. Until PT, a row marked *a call can now run* runs only where the offer offers it
(§9).

### 13. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0418, ADR-0423 and ADR-0439 and in a dated header note on each, atomically with this ADR
> under ADR-0070 and ADR-0082, preserving their ratified bodies; the replacements take effect on
> this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0418 §6:1, in *the activation's score* | **Partially superseded** for the length of the build: the score handed is the activation's score taken together with §4's live stamps | §4:1 |
| ADR-0418 §7:1, in *the asking call's addressees as §6:8 found them* | **Partially superseded** between Q2b and Q2c: the one person the build asks | §2:3 |
| ADR-0418 §10:1, in *leaving no reader of it*; §10:3, in *no caller reads ... `tap_runs_for` or `check_call`* | **Partially superseded** until PT, for `could_use`'s weighing and the offer's ceiling | §9 |
| ADR-0423 §2:1, in *a call is checked for authority on the activation's score* | **Partially superseded** for the length of the build, as ADR-0418 §6:1; its *no stored record's score beside it* stands | §4 |
| ADR-0439 §2:1 | **Superseded** for its length: three changes, not two | §2:1 |
| ADR-0439 §2:3 | **Superseded** for its length: Q2c replaces the built check whole save the readers §9 names | §2:4, §9 |
| ADR-0439 §11:1's last limb | **Superseded** for its length: Q2's check reads §4:1's score | §4 |
| ADR-0439 §2:2, §10:2, §11's table; ADR-0440 §3:3 | Read: "Q2" is its three changes, and each ending at Q2 ends at Q2c | §2:5, §2:6 |
| ADR-0418 §6:2, §6:3 to §6:8, §6:11, §6:12 | Applied | §5 to §7, §10:2 |
| ADR-0418 §6:9 | Read by §1:2 there, with ADR-0413 §2:2 and §4:4: an Unknown confirmer refused | §10:3 |
| ADR-0418 §6:16, §7:2, §7:3, §7:5 | Applied; their "from Q" mapped | §2:5, §3:3 |
| ADR-0418 §5:7 | Applied by analogy: a request's person derived as a task's is | §3:1 |
| ADR-0418 §6's note, *What the caller does with an outcome that asks stays as built* | Applied | §6:2 |
| ADR-0368 §7:4; ADR-0361 §2:5; ADR-0388 §6:2; ADR-0420 §5:1; ADR-0440 §3:1 | Stand: a work that is no person's raises no request | §6 |
| ADR-0361 §2:3; ADR-0413 §3:7; ADR-0420 §5:2 | Applied: a request for a passing call | §7 |
| ADR-0361 §5:3; ADR-0396 §4:7 | Stand, read of the derived person | §3:2 |
| ADR-0407 §4:3; ADR-0413 §7:7, §8:1; ADR-0418 §1:2 | Stand: the relay mark's voice reaches the check | §4:3 |
| ADR-0438 §2:5, §7:2, §7:3 | Stand: the activation's score unchanged, no kept step added | §4:4 |
| ADR-0439 §8:2; ADR-0418 §5:6; ADR-0417 §2:3, §4:1 | Applied: the take-in sureness kept live and stored nowhere | §4:2, §4:4 |
| ADR-0439 §10:2; ADR-0397 §7:6; ADR-0398 §5:1, §6:1 | Applied: the count's readings go, the cut's stay | §8 |
| ADR-0418 §6:21; ADR-0420 §10:5, §15; ADR-0392 §8 | Applied: the weighing until PT | §9 |
| ADR-0417 §8:9, §9:5; ADR-0420 §12:4; ADR-0418 §10:7 | Applied: each change's upgrade and bump; no deploy between | §2 |

ADR-0418 takes a record because a reader holding §6:1 alone would hand the check the activation's
score and nothing beside it, dropping the relay mark's voice and the take-in bound; holding §7:1
alone would write §6:8's addressees in Q2b, before any code finds them; and holding §10:1 and
§10:3 alone would rewire or remove the offer's weighing in Q2c. ADR-0423 §2:1 takes one for the
same words as ADR-0418 §6:1. ADR-0439 takes one because §2:1 says two changes, §2:3 has Q2 replace
the built check whole, and §11:1's last limb says what Q2's check reads. §3's derived person is a
value §7:1 does not hold or forbid: §7:1 stays true of what a request stores, so it takes no
record. §6, §7 and §10 read clauses that do not settle their cases, and the clauses stay true. No
other sentence becomes false (ADR-0082 §1).

### 14. What this decision leaves to others

- **A second person admitted**: what a request with several person addressees is, whose home and
  whose panel (§3), and ADR-0418 §5's derivations.
- **The lane ADR-0440 §2:4 names**: whether and how a work that is no person's asks (§6), with
  what it is shown and offered.
- **PT**: the offer's weighing, and #3959 (§9).
- **The audience decision's lanes**: the send's yes beyond its mark (§7), and `privacy_shortfall`
  (ADR-0418 §6:6).
- **The last lane**: `SayCheckMode` and its remaining readers (§8), the derived values (§3), and
  `RecordedCall.check` (ADR-0418 §10:6).
- **Q2's lanes**: every name, module and test, the mode's source (§8's note), and how §7:1's
  addressees are computed.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rulings do not name.

### 15. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling**, given on 2026-12-08:

- In the lane's brief: the cut (§2:1 to §2:4); the request's derived person (§3); the score handed
  the check, its live stamps and their relation to ADR-0423 §2:1 and ADR-0439 §11 (§4); a requester
  with no stamp (§5); the request for a passing call (§7); the mode (§8); the offer's weighing
  (§9); and the three small cases (§10).
- Withdrawn and given anew after the lane stopped on it: the brief had a work whose requesters
  hold a person beside Unknown ask that person. The lane found that the build cannot raise that
  ask (ADR-0361 §2:5, ADR-0388 §6:2, ADR-0420 §5:1, ADR-0440 §3:1), and the coordinator ruled §6 as
  written, for every `asks` verdict in a work that is no person's.
- Accepted from the lane's report on the same stop: the "from Q" mapping and the reading of "Q2"
  as Q2c (§2:5, §2:6); §4 recorded as partial supersessions of ADR-0418 §6:1, ADR-0423 §2:1 and
  ADR-0439 §11:1, a live stamp's viewers anyone and `strong` read as `normal`; ADR-0361 §2:3 in
  place of the brief's citation for a request on a passing call, and that such a request is raised
  only in a person's work (§7); and the Unknown confirmer refused by ADR-0418 §1:2 with ADR-0413
  §2:2 and §4:4 (§10:3).

**This decision's own:** every wording; the sorting of the rulings into clauses; the "As built"
account; §4:2's limit to the senders the live work holds reads of, with its note that other
senders' stamps are their inputs' scores'; §5's account of what was and was not verified; §8's
table and its two flagged readers; §11's endings for §4, §5, §7 and §10; §12's rows; and the
records of §13.

## Consequences

- Q2's three changes can be reviewed against merged text, each knowing what it builds and which
  readings of ADR-0439 and ADR-0440 end with the last of them.
- **No call's outcome moves against `main` save §12's rows**: three let a call run that `main`
  refused, each ADR-0418's own (an entity requester, a trusted entity's voice skipped, a task whose
  requesters are Unknown), and five only lower. None turns a refusal into an ask.
- The check keeps the relay mark's voice and the take-in bound without the activation's score
  changing, so ADR-0438's writes are untouched.
- A work that is no person's still asks no one; its record now says when the check would have
  asked.
- Until PT the offer and the check can disagree (§9); nothing is deployed in that window.
- No Protocol's documented meaning changes, a request's person living on as a derived value.
- **Revisit** if a second person is admitted, if a production path comes to write a task at none
  with a person among its requesters (§5), if the activation's score comes to hold the relay mark
  or the take-in sureness (§4), or if the build is deployed before PT.

## Alternatives considered

- **Q2 as one change (for §2).** The survey sized it at some 2,500 to 3,500 lines touched across
  `core`, the authorizer, the plan and memory stores and the surfaces; Q1 as one change stopped
  five times. Three changes each leave `main` working and each can stop alone.
- **Read every reader of a request's person as "among the addressees" (for §3).** It changes the
  documented meaning of four `PlanStore` members and two of `AssistantEngine` and the plan store's
  conformance suite, which golden rule 5 and ADR-0015 §5 put behind a contract decision of its own,
  for no outcome while one person is admitted.
- **Let the relay mark and the take-in bound leave the check (for §4).** A relayed input's work
  would newly run calls Unknown's voice stops, against ADR-0407 §4:3 as ADR-0413 §8:1 keeps it, and
  a sender lowered between arrival and take-in would be checked above how it was read.
- **Put them in the activation's score (for §4).** As kept steps under ADR-0438 §7:3, they would
  reach every write the score is carried into (ADR-0438 §3:1), changing every write's score to give
  the check two voices it reads alone.
- **Let a work that is no person's ask (for §6).** Offering it `request_approval`, finding its
  asker from the check's addressees, and writing the request into the person's home from a sight
  that does not see it would turn the refusal into an ask. It is privacy ground: a work holding an
  unidentified sender's words would write into a person's home and panel, past ADR-0388 §6:2 and
  ADR-0440 §3:1, which is wider than this decision and belongs to the lane ADR-0440 §2:4 names.
- **Keep the brief's first ruling, a short call in such a work asking (for §6, as first given).**
  The check would say ask, the model would be told it needs a yes, and no request could be raised,
  so the call would still not run while the model was told something it cannot act on.
- **No addressees for a passing call's request (for §7).** No request could be written, so a
  `request_approval` that narrows what runs freely (ADR-0361 §2:3) and the send's yes beyond its
  mark would newly be unaskable.
- **Rewire the offer's weighing to the new check now (for §9).** It builds what PT deletes, and
  leaves open which score and requesters the offer weighs at its ceiling (ADR-0392 §8).
- **Retire `SayCheckMode` everywhere in Q2c (for §8).** It reaches the cut's keeping, ADR-0398's,
  which is not the check's and has its own switch, for no outcome in production.
