# 412. Privacy is who may see a thing and audience who will see a place: a work starts at its place's privacy, only its own models make it more private, and it writes only where its privacy covers the audience

- Status: Partially superseded by ADR-0414 (§2:1, read from stamps; §3:4: a privacy ground of the re-run returns; §5:2, §5:4's *or a yes*, §5:5: a send short on privacy requires confirmed, asked of the requesters who could make it at confirmed; §8a:1 and §8a:4: every call is checked against its kind's audience; §6:1, in the addition; §7:4: a task may be widened; §8:3: widening requires confirmed and every holder's ticket; §8:4: `keep_private` retires; §8a:2: a provider is in the audience) and ADR-0442 (§3:2, in *and what a fetch returned*; §4:1, in *a fetch planning makes*; §4:2, in *as built*: for the length of the build a fetch, as every look-up, returns only a record within the ceiling and the bounds by sender whose privacy covers the activation's present privacy) and ADR-0444 (§12:3's *`SEND_CHECK_MODE`*, from the way out's swap: that mode is removed)
- Date: 2026-12-03
- Scope: an amending decision of milestone 23's audience half (acceptance
  [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)), writing the model the owner
  described on 2026-12-03 after checking the live design by scenario. It states its scope (§1),
  the two words (§2), where a work starts (§3), how it becomes more private (§4), where it may
  write (§5), what it writes (§6), a task's privacy (§7), what a model may and may not change
  (§8), every tool that shows content to people (§8a), the authority half (§9), the cases a person meets (§10), old records and stored formats
  (§11), the `core` changes and the switch (§12), a build cut (§13), its relationships (§14),
  what it leaves (§15) and whose each point is (§16).
- Authorization: the owner's words of 2026-12-03, quoted verbatim in §16, and their "Yes" to the
  coordinator's question "Shall I write this up as the decision, using privacy and audience, with
  the planner deciding when to narrow?", with four rulings after it the same morning. Everything
  else is **this decision's own, the coordinator's, not an owner ruling** (§16), and it is not
  ratified until the owner has answered the questions its pull request puts. The coordinator
  assigned 0412.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, code,
  stored format or label. Building it adds one field to one `core/types.py` model that no store
  holds (§12), so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0369 (§5:3, §7:7), ADR-0390 (§3:1, §3:2), ADR-0372 (§2:3, §3:2, §6:1, §6:2, §6:4),
  ADR-0393 (§4:3, §4:5), ADR-0394 (§2:2, §4:1, §4:3, §4:7), ADR-0396 (§4:8, §8:3), ADR-0397
  (§3:6), ADR-0398 (§4:6), ADR-0407 (§9:1), ADR-0408 (§2:4) and ADR-0410 (§2:7), each in the scope
  §14 gives.
- Note (2026-12-03): the Context's bullet on a round's own message, and the *As built* cells of §10's third and fourth rows, describe the build at `20121506b` wrongly on one point. Production makes no round's own message: a round writes none (ADR-0356 §7:3), `PlannedRound.message` in `orchestration/planning.py` is always `None`, and every message planning writes is a `send_text` call. A `send_text` the check of a send held already came back to planning, as a call that makes a further round due (`ROUND_DUE`), its outcome in the next report. And the place did not see nothing: it got "I couldn't finish this." (`COULDNT_FINISH` in `orchestration/chat.py`, ADR-0317 §3), written there with no check of a send where the planner then wrote nothing, and again at the round limit. Found by the build lane of [#3969](https://github.com/leonapivato/ai-assistant/pull/3969) on 2026-12-03, whose build makes that message pass the check of a send (§5:4). No clause of this decision changes, and the ratified body below is preserved.
- Partially superseded: 2026-12-05 by [ADR-0414](0414-every-block-a-model-is-shown-has-a-stamp-privacy-is-the-viewers-of-every-hold-widening-and-vouching-are-calls-and-a-record-has-holders-in-place-of-a-home.md) — §2:1: a thing's privacy is read from its stamps, whoever is in the viewers of every hold on it, and a place's privacy is its starting viewers (ADR-0414 §3:3, §7:2). §3:4: the re-run also triggers on an earlier block that would narrow the request's privacy (ADR-0414 §9:2). §5:2, §5:4's *or a yes* and §5:5: a send short on privacy is not done and the model is told why; it then writes where its privacy covers, or the send requires confirmed, and goes on one confirmation request on that exact send to the requesters who could make it at confirmed (ADR-0413 §4), and when it runs the confirmer's own stamps on the CUB it sent hold the target, and no other holder's stamps change (ADR-0414 §6:8, §10a). §8a:1 and §8a:4: every call is checked on the activation's whole score against its kind's audience, a kind reached over a connection holding at least its provider (ADR-0414 §6:2, §6:9, §6:12). §6:1, in the addition alone: a record also carries the stamp a writing call's field adds, and a stored CUB passed on unchanged keeps its own stamps and is checked on the whole score (ADR-0414 §5:4, §6:9). §7:4: a task's instruction may be widened (ADR-0414 §10:11); narrowing stays deferred. §8:3: a widening call requires confirmed and a ticket from every holder whose stamp lacks the new viewer, the requester's first (ADR-0414 §10:2, §10:3, §10:8). §8:4: `keep_private` retires (ADR-0414 §5:7). §8a:2: a provider is part of the audience of what it is sent (ADR-0414 §6:4). Every other clause stands. This replacement takes effect on ratification of ADR-0414. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-08 by [ADR-0442](0442-for-the-length-of-the-build-the-way-in-is-cut-in-three-and-reads-what-adr-0420s-way-in-leaves-open.md) — for the length of the build alone. §3:2, in *and what a fetch returned*: what a fetch returned is bounded as every read is. §4:1, in *a fetch planning makes*: a work becomes more private through understanding's ask or an input that joins it, and no fetch returns a record narrower than its present privacy. §4:2, in *as built*: a fetch returns nothing beyond the work's limit, and of what is within it only a record within the ceiling and the work's bounds by sender whose privacy covers the activation's present privacy (ADR-0442 §6:1, §6:2; ADR-0420 §6:3; ADR-0414 §8:3). §4:2's limb on a work with no sender and every other clause stand. This replacement takes effect on ratification of ADR-0442. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-11 by [ADR-0449](0449-for-the-length-of-the-build-the-reads-by-stamps-are-cut-in-three-and-bound-by-a-works-starting-privacy-and-a-default-chat-with-providers-does-not-recall-what-default-chats-wrote.md) — the record above says, of §4:1, that *a work becomes more private through understanding's ask or an input that joins it*. That does not hold for a fetched block: a view a bound store returns whose contribution is converted with entities left out (`read_matter`'s view or standing, `list_tasks`'s listing; ADR-0438 §2:3), and a block no bound store returns, which ADR-0394 §2:4 does not keep back for being below the cut (a result, a peer view), each narrow the work's score, and the latter its mark where its people are narrower. §4:1's remaining *It becomes more private only by what one of the work's own models chose to read* stays true, a fetch being such a read, and so do ADR-0442 §6:1 and §6:2, which the record cites: no fetch returns a record narrower than the present privacy, and what a work reads is bounded by its starting privacy met with each join's (ADR-0449 §4:1, §5). No clause of this decision changes by this note: an amendment under ADR-0070 §1 (ADR-0082 §1, §2). It takes effect on ratification of ADR-0449.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §12:3's *`SEND_CHECK_MODE`*: from the way out's swap that mode is removed with the check of a send (ADR-0420 §4:10); the decision decides under `CUT_MODE` alone. §5:1 and §5:3 stand, their rules being ADR-0420 §4:3's and §4:8's (ADR-0444 §13). Every other clause stands. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the way out's swap, its PO-d (ADR-0444 §2:5); until then the clause stands as built. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

On 2026-12-03 the owner checked milestone 23's audience half by scenario and described a different
model for it (§16): a work tries the widest audience first and gets narrower only when necessary;
the narrowing is the models' choice, not code's; and a work that has read something private may no
longer write where people who may not see it will read it, so it asks a yes on a card or answers
the person in their own chat. They asked whether a chat has two axes, who *can* see and who *will*
see. The coordinator answered that it is one axis, sets of people, with two kinds of thing measured
on it, and restated the model as four rules, which the owner accepted.

**What is built** (main `20121506b`, live; `CUT_MODE`, `SEND_CHECK_MODE` and `SAY_CHECK_MODE` all
decide). Read from the code for this decision; the scenarios on a copy of the live data that the
coordinator calls SCEN-M23A saw the same.

- A work's **floor** is the meet of its inputs' audience labels (`ActivationState.floor` in
  `orchestration/activation_state.py`), each fixed as its place's start level when the message
  arrived (`start_level_now` in `orchestration/place_acts.py`, ADR-0393 §5:1).
- A work with a sender is put in front of everything its sight admits on its **first pass**,
  unbounded by its floor (`keeping` in `orchestration/cut.py` returns no keeping before the cut,
  ADR-0394 §2:2). Code then takes its **cut**, the floor met with the audience of each story the
  first pass linked (ADR-0394 §4:1), and **re-runs** the work once where the first pass was shown a
  block below it (`rerun_due`, ADR-0394 §4:3). So a request in a chat the owner set to anyone is
  first shown the owner's records, then re-runs without them; and a request there that continues
  an owner's story is cut at the owner and shown them (SCEN-M23A).
- What a work is shown without asking, its profile and pinned memories among it, is put in front of
  the first pass unbounded by the floor too (ADR-0410 §2:7), so in a chat set to anyone every
  request of the owner's re-runs on it ([#3955](https://github.com/leonapivato/ai-assistant/issues/3955)).
- The **mark** starts at the floor and meets the people of every block a run hands its model; a
  fetch's result meets it when shown (ADR-0394 §3:1). A fetch is bounded by the work's sight alone,
  and sight by score already gives a person's work what that person may see and an unidentified
  sender's work what anyone may see (ADR-0393 §6:1, `Sight.of_work` in `core/types.py`). A work
  with no sender fetches only what its floor admits (ADR-0394 §2:4).
- The **check of a send** compares the mark with the audience of the place, never its start level
  (`send_outcome` in `orchestration/send_check.py`, ADR-0396 §3:1).
- A message a work sends is scored the **meet of its mark and the place's audience**
  (`ActivationState.sent_score`, ADR-0396 §8:3). In a hub chat set to anyone, whose audience is the
  owner, every reply is therefore scored the owner, the narrowest the place allows, whatever the work
  read. So [#3964](https://github.com/leonapivato/ai-assistant/issues/3964)'s worry that a private
  reply "carries the wider label" does not hold for the work's own messages; what carries the start
  level is the person's own message there (§6:2). The real defect runs the other way: an ordinary
  reply in such a chat is scored narrower than the chat, so a later request there that is bounded by
  its floor would not be shown its own conversation.
- An **episode** is never scored wider than its home's people: each open write meets them (the
  `EpisodicMemory` validator of ADR-0286 §1:3 holds an open episode narrower than anyone) and the
  freezing write meets the open writes (`_scored` in `orchestration/activation_writer.py`,
  ADR-0393 §4:5; #3906).
- A **round's own message** the check holds is not written, and where the round made no other call
  no further round is due (`ROUND_DUE` in `ControllerRule`), so the person sees nothing and the
  planner is never told (ADR-0397 §3:6's second sentence).
- A **task's occurrence** is labelled with the schedule's start level when it arrives (`_admit_task`
  in `orchestration/engine.py`), not with the mark its task records, which reaches the work only as
  the people of its lineage block. ADR-0370 §3:1 and ADR-0394 §2:1 have the occurrence's floor be the
  task's mark; the code differs. An approval's outcome is the same: its trigger carries the
  approvals' start level and its ticket block the request's mark. For the owner alone the values
  agree.
- **`keep_private`** (`orchestration/narrowing.py`, ADR-0393 §4:7, §4:8) narrows one memory the
  planner was shown by its `M` label, a record that may well predate the work, to its home's people,
  setter `PROPOSED`; it is refused for a memory of another home than the work's, one already that
  narrow, and one whose setter a meet cannot override (`OWNER_ACT`, `DERIVED`). Its default grant is
  at none, so any voice may call it (ADR-0407 §8:1). In a work for no one, an unidentified sender's
  among them, the work's home is the hub's shared things, whose people are the owner (`home_people`),
  so such a work can narrow only a shared memory, to the owner.
- A text asked on a card into a conversation of the system's own chat is never written, since that
  chat is never the only place of its kind (ADR-0408 §3:6, §3:7,
  [#3918](https://github.com/leonapivato/ai-assistant/issues/3918)).
- No place shared with another person exists, and the coordinator reports that no live place is
  set wider than its audience; this decision did not contact the hub to check.

**Words.** A **work**, its **models** (understanding, planning, a digest), a **fetch**, the
**mark**, the **floor**, the **cut**, a **card**, a **ticket**, a work's **sight** and its
**voices** are the corpus's, as ADR-0394 and ADR-0407 use them. A **place** is ADR-0349 §2's. A
**people set** is ADR-0393 §2:1's, and *A takes in B* means every person in B is in A, anyone taking
in every set. A bare section reference, such as §3:2, is to this decision.

## Decision

We will name two things measured in sets of people, **privacy** (who may see a thing) and
**audience** (who will see what is written in a place); start each work at the privacy its place
gives it and put nothing more private in front of it unasked; let it become more private only by
what one of its own models chooses to read, never beyond its person's limit; let it write into a
place only where its privacy covers that place's audience, the planner choosing a card or another
place otherwise; and give everything it writes the privacy it had when it wrote it.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0393 §1:2) and decides
> what must be built before a place shared with another person exists. It admits no one: a group's
> place, another person's place, record or work, and the bar of a place shared by several people are
> milestone 24's.

> **Normative.** Nothing in it changes what the running hub reads, shows, allows, asks, sends or
> writes before its build is deployed, and it dispatches no build: what is built from it, and when,
> is the coordinator's planning.

### 2. The two words

> **Normative.** A thing's **privacy** is the people set who may see it: of a stored record, its
> score; of a message as it arrives, its audience label; of a work, its mark; of a task or an
> approval request, the mark it records. A place's **audience** is the people set who will see what
> is written there, as its kind declares it (ADR-0393 §3:2). A place's **privacy** is its start level
> (ADR-0372 §2:1): the privacy a work there starts with and that a person's own words there carry.

> **Normative.** The two words name what the merged decisions already store and compute. No name in
> `core`, on the wire, in a store or in a log event changes for them, and each merged term reads as
> the table below maps it.

*More private* is a smaller people set: a work becomes more private as its privacy takes in fewer
people, and may then be shown more of a person's private records. One rule decides every comparison
below, in two directions. A work's privacy **covers** a place's audience where the privacy takes
in everyone in the audience: everyone who will see the message may see what the work read. A
work's starting privacy **admits** a block where the block's privacy takes in everyone in the
starting privacy: everyone the work starts for may see the block, ADR-0394 §2:3's test, which
`below` in `orchestration/cut.py` reads. So a work starting at anyone is admitted only blocks
anyone may see, and a work starting at the owner every block the owner may see.

| Merged term | In the two words | Its rule here |
| --- | --- | --- |
| A place's audience (ADR-0393 §3:2) | The place's audience | Unchanged |
| A place's start level (ADR-0372 §2) | The place's privacy | Unchanged; still the owner's setting, still read for a person's words there (§6:2), never by the check of a send (§5:1) |
| A message's audience label (ADR-0372 §3:1, ADR-0393 §5:1) | The message's privacy as it arrives | Unchanged |
| A stored record's score (ADR-0390, `Placement`) | The record's privacy | Unchanged for every record but a work's sent message and its episode (§6:1) |
| A work's floor (ADR-0370 §3:1) | The work's starting privacy | Bounds what is put in front on every pass, its first included (§3:2); a task's occurrence takes its task's privacy (§7:2) |
| A work's mark (ADR-0370 §4) | The work's privacy | Kept as built; it can now narrow only by its own models' choice (§4:1) |
| The cut (ADR-0372 §6:2, ADR-0394 §4:1) | What may be put in front | On the audience's side, the starting privacy, or after understanding asks, the work's limit (§3:3, §4:3); a story link no longer narrows it |
| A story's audience (ADR-0372 §6:3) | The thread's privacy | No longer read for what is put in front |
| The re-run (ADR-0372 §6, ADR-0394 §4) | Understanding's second look, wider-seeing | Its audience's ground retires (§3:4); understanding's ask is a ground (§4:3); the voices' ground is untouched (§9) |
| The check of a send (ADR-0396 §4) | Whether a work's privacy covers the place's audience | Unchanged; a round's own message it holds now comes back (§5:3) |
| Sight by score (ADR-0393 §6) | The limit on a fetch | Unchanged (§4:2) |
| A task's or a request's mark (ADR-0370 §4:6) | Its privacy | The privacy its work starts with (§7) |
| `keep_private` (ADR-0393 §4:7) | A model making an earlier record more private | Left as built, with forgetting (§8:4) |

A later tidy-up could rename, as a leaf and never as part of a decision: `mark` to privacy on
`ActivationState`; `floor` to starting privacy; `start_level` on `PlaceView` and `set_start_level`
to privacy, with `assistant place set --level` as `--privacy`; and `SendCheckOutcome.BEYOND_THE_MARK`
to too private. The stored fields named `mark` (`EpisodeProcessingRecord`, `ScheduledTask`,
`ApprovalRequest`), the floor on `EpisodeProcessingRecord`, `Placement` and the store of place
settings' level keep their names, since renaming any of them is a stored format change.

### 3. Rule 1: where a work starts

> **Normative.** A work's starting privacy is its floor: the meet of its inputs' privacies, each a
> message's as its place's privacy gave it when it arrived (ADR-0393 §5:1, §5:2), a task's
> occurrence's its task's privacy (§7:2) and an approval's outcome's its request's (§7:3); an input
> that joins the work meets it, as built (ADR-0372 §6:6).

> **Normative.** Every stage that renders for a model of a work, on its first pass as on every later
> run, puts in front of it only blocks its starting privacy admits (ADR-0394 §2:3's test, read
> against that privacy), deciding record by record before it renders. A work's own inputs, and what
> a fetch returned, are never kept back for it; and a work whose understanding asked to look narrower
> is put in front, from its second pass, as §4:3 has it.

> **Normative.** On the audience's side, what may be put in front of a work after its first pass is
> its starting privacy, met with each later join, and nothing a story link names narrows it: code
> reads no story's or linked episode's privacy for it.

> **Normative.** No work re-runs for having been shown, on its first pass, a block its starting
> privacy does not admit; the audience's ground of the re-run retires. A work re-runs on the voices'
> ground (§9) and on understanding's ask (§4:3) alone, at most once whichever apply.

> **Normative.** What a work is shown without asking (ADR-0410 §2:1) is put in front only where both
> the work's starting privacy (§3:2) and ADR-0410 §2:2's choice by the voices of its own inputs admit
> it.

Rule 1 restores what ADR-0370 §3:2 first said, that what is put in front of a work is only what
everyone in its floor may see, which ADR-0372 widened for the first pass so that understanding could
find the story a request continues. The owner's words replace that: the work starts at the widest
audience and its models choose to look narrower (§4). §3:5 is the remedy #3955 weighed: an item
below the floor is no longer shown and then taken back by a re-run. In a person's own private chat
at its default privacy the starting privacy is that person, which admits everything the person's
work may see, so nothing there changes (§10).

### 4. Rule 2: only the work's own models make it more private

> **Normative.** A work's privacy is its mark, kept as built (ADR-0394 §3): it starts at its starting
> privacy and meets the privacy of everything a model of the work is shown, and nothing widens it. It
> becomes more private only by what one of the work's own models chose to read: a fetch planning
> makes, understanding's ask (§4:3), or an input that joins the work.

> **Normative.** A fetch returns nothing beyond the work's **limit**, as built (ADR-0369 §10:1,
> §10:2, ADR-0393 §6:1): in a person's work, what that person may see; in a work with an
> unidentified sender, what anyone may see; and a work with no sender (ADR-0394 §2:4, ADR-0398 §5:3:
> the assistant's own task's, an approval's outcome's, a signal's, upkeep's) fetches only what its
> starting privacy admits, so it never becomes more private than it starts.

> **Normative.** On its first run, understanding may answer that what it was shown is not enough to
> understand the input and that the work should look narrower. In a person's work whose starting
> privacy is anyone or names a person other than that person, code then makes the work re-run once
> (`rerun_due`): recall's first run and understanding run again, each put in front of what the
> work's sight admits with no bound from its starting privacy, as ADR-0394 §2:2 put the first pass
> before this decision; and every later stage of the work is put in front so. Anywhere else the ask
> is read and nothing re-runs.

> **Normative.** The ask is understanding's choice that makes the work more private: the mark meets
> what the second pass and every later stage is shown, as it meets every run's (ADR-0372 §6:8). The
> second pass goes straight to the work's limit, not by steps, and understanding asks on its first
> run alone.

> **Normative.** Where the voices' ground also applies, the one re-run serves both: its second pass
> keeps back what that ground keeps back (§9) and nothing for the work's starting privacy.

> **Normative.** After the work's privacy stops covering the audience of a place it may write into,
> its own places (ADR-0387 §2) and, in a task's or an approval's work, those on its place list, each
> later planning round is told so for that place by a line code sets, carrying no voice. Its words
> are the owner's prompt review's.

Understanding's ask reuses what the re-run built: `rerun_due`'s row, the second pass of recall and
understanding, `EpisodeProcessingRecord.rerun`, and the first pass's versions recorded as replaced
(ADR-0394 §4:3 to §4:6). Only its direction turns round: the first pass is now the bounded one, and
the second, when understanding asks, sees as wide as the limit. On the second pass understanding is
shown the more private threads and may link them (`story_links`), as it links any thread it is shown.
Straight to the limit, because with one person or a few, a step between is rarely a different set,
and each step would be a further pass.

### 5. Rule 3: a work writes only where its privacy covers the audience

> **Normative.** A message a work writes, a `send_text` call or a round's own message, goes into a
> place only where the work's privacy as it stands when the message is authorized covers that
> place's audience: the check of a send as built (ADR-0396 §3:1, §4:3), which reads the place's
> audience and never its privacy.

> **Normative.** Where it does not, the message is not sent, and which way the work then goes is the
> planner's: ask its person's yes on a card for a `send_text` (ADR-0396 §4:4, ADR-0408), where a card
> can name the place; write into another place its privacy covers, its person's own place among them
> (ADR-0411 §2:3); or neither.

> **Normative.** A round's own message the check of a send holds is not dropped: it comes back to
> planning as not sent, with the reason, and planning runs a further round, as after a round whose
> calls have finished (`ROUND_DUE`), within the round limit. A round's own message is still never
> asked about on a card, since no card can carry it.

> **Normative.** Nothing is written into a place on a work's behalf but the messages that pass §5:1
> or a yes: the place's audience sees nothing of a work that does not write there.

> **Normative.** A yes on a card sends that one message, once (ADR-0396 §6:1); the message takes the
> place's audience as its privacy (ADR-0396 §8:3's last limb), and the work's privacy and the privacy
> of every record it came from stay as they were.

A message the planner writes before a fetch narrows the work, "let me check" among them, is
authorized against the privacy the work had then, so it goes. A later message into a wider place is
held, a content-free one included: the check compares sets of people and does not read what a
message says.

### 6. Rule 4: what a work writes keeps the work's privacy

A message the assistant writes follows the same rule as a person's: it starts from the privacy its
work started with, which its place gave it as a person's message there takes its place's, and gets
more private by what the work read. That is the work's privacy when it writes (§4:1).

> **Normative.** Every record a work writes takes the work's privacy when it writes it, its starting
> privacy made more private as §4:1 has it: a message it
> sends, its privacy then, met with the score of each stored record the message names (ADR-0390
> §5:5), and not met with the place's audience; its episode, its privacy at freezing, which the
> freezing write sets in place of the placeholder its open writes carry (ADR-0286 §1:3) rather than
> meeting it (ADR-0390 §3:2); and a memory, a note, a task and an
> approval request, as built (ADR-0393 §4:3, ADR-0394 §3:5). ADR-0394 §5:1's row on a supply the
> channel's audience withheld stands.

> **Normative.** A message a person says in a place, and an input no person sent that arrives in one,
> carries the place's privacy when it arrives, as built (ADR-0372 §3:1, ADR-0393 §5:1).

> **Normative.** No rule compares a work's privacy with a place's privacy: the check of a send needs
> the place's audience alone (§5:1), and §6:1 keeps a private message private wherever it is said.

> **Normative.** §6:1 acts on what is written from its build's deploy on. It re-labels no record,
> and no write narrows or widens one written before.

§6:1 is what answers #3964: private content said in a chat set to anyone keeps its privacy, the
work's, which the chat's own wider privacy does not reach; and an ordinary reply there carries the
work's privacy, anyone, so a later request there is shown its own conversation (§3:2). An episode
of a work that stayed at anyone is anyone at last; while open it stays as ADR-0286 §1:3 holds it,
since no work is shown an open episode's content.

### 7. A task's privacy, and an approval's

> **Normative.** A task carries a privacy set on it, and its default is the privacy of the work that
> set it, as that work stood at the moment it set the task: the mark the task records, written when
> acting runs the call that sets it (ADR-0370 §4:6, ADR-0394 §3:5).

> **Normative.** A task's occurrence arrives with its task's privacy as its privacy, not its place's,
> so the work it starts begins there (§3:1); and a task's work whose author is a person may become
> more private as any person's work does (§4).

> **Normative.** An approval's outcome arrives with its request's privacy, the mark it records
> (ADR-0370 §4:6), and its work, one with no sender, stays there (§4:2).

> **Normative.** Changing a task's privacy after it is written is changing an earlier record's
> privacy, and is deferred with it (§15); until then nothing changes a task's privacy once it is
> written (ADR-0393 §5:5 stands).

§7:2 needs no stored field: the occurrence's privacy is read from `ScheduledTask.mark`, which every
task already holds (ADR-0393 §5:4), and only `_admit_task`'s label changes, from the schedule's
start level to it. So the code comes to agree with ADR-0370 §3:1 and ADR-0394 §2:1, which already
say so. A task's listing may show its privacy; that is display, not a rule of this decision.

### 8. A model only makes things more private

> **Normative.** No model's choice, call or output makes anything less private. Making a thing less
> private is always a person's act: their own act outside any work, a place's privacy, a record's
> score or a line on it, or their yes on a card for one message or one call.

> **Normative.** Under this decision a model's choice changes the privacy of its own work alone: the
> work, its episode and what is written from the work, its messages and the memories, notes, tasks
> and requests that come off it; and never makes any of it more private than the work's limit, so the
> person who started a work always sees all it wrote.

> **Normative.** A call a work makes that would make a record, a line or a place less private, where
> one is ever offered, needs its person's yes on a card every time, whatever bar its grant has; no
> grant lets it run unasked.

> **Normative.** What a model may do to the privacy of a record that existed before its work is not
> this decision's: it is left with forgetting (§15), and `keep_private`, which narrows such a memory,
> stays as built until that decision.

Checked against the merged decisions and the code, one row each:

| Point | As merged and built | After |
| --- | --- | --- |
| A work's privacy only narrows within the work | Holds: the mark only meets (ADR-0370 §4:2), and no model sets it (ADR-0394 §3:6) | Holds (§4:1); what narrows it is now only its models' choice (§3:2) |
| What a work writes takes its privacy | Holds for every record but a sent message (met with the place's audience) and an episode (met with its home's people) | Holds for every record (§6:1) |
| A producer's record takes the most private of what it rests on | Holds: the observer (`observer/placement.py`, `observer/writing.py`), a story's tidy-up and the matters pass meet their sources' scores (`Placement.narrowest_of`, ADR-0372 §3:4, ADR-0393 §4:3) | Unchanged |
| `keep_private` | Narrows a memory that may predate the work, of the work's own home, to its home's people; a work for no one narrows a shared memory to the owner; any voice, no card | Unchanged; an earlier record's privacy is left with forgetting (§8:4) |
| A place's privacy | Only the owner's own act sets it (ADR-0393 §3:7: no tool a work is offered sets a level); ADR-0372 §2:3 would have a work's call widen it at a bar of normal, and nothing builds such a call | A work's call to widen needs the yes every time (§8:3) |
| A record's score | `guard` and `unguard` are owner's acts on the wire alone (`AssistantEngine`); no tool widens a score; ADR-0369 §5:3 and §7:7 would have a work's call make a widening line at normal, and nothing builds one | As the row above (§8:3) |
| A sharing rule | No tool makes one; ADR-0369 §5:3's default grant at normal is unbuilt | As the row above (§8:3) |
| A yes on a card | Sends that one message at the place's audience; the work's privacy and every source record keep theirs (ADR-0396 §6:1, §8:3) | Unchanged (§5:5) |

No built path lets a model's call make anything less private. Two merged clauses would allow one
once built, ADR-0369 §5:3 (and §7:7 with it) and ADR-0372 §2:3's widening limb, each at a bar of
normal with no card; §8:3 closes them before anything builds them.

### 8a. Every tool that shows content to people

The owner: "all tools should have a privacy/audience check. Not just the ones that write to a chat."

> **Normative.** The check of rule 3 is not special to a message into a place: every call that shows
> content to people is checked the same way, the work's privacy covering the audience of whoever will
> see what the call sends, or the call takes that person's yes, or is not done, as ADR-0396 §4:4 and
> §4:5 have a send.

> **Normative.** A provider a call's values travel to is not an audience (ADR-0393 §3:3, ADR-0396
> §2:3), and a call that writes only the hub's own records shows nothing to anyone by writing it:
> what it writes keeps the work's privacy (§6:1) and is shown later only as §3 and §4 allow.

> **Normative.** This section builds nothing. A call that falls short of §8a:1 today is a gap a later
> lane closes (§13), and nothing changes before.

> **Normative.** A call in the world through a connection whose kind declares neither that it takes a
> text nor that it reaches the addresses a call names is, as merged, no send (ADR-0396 §2:4), so its
> audience is never read; whether such a call is checked as reaching anyone, failing closed, is left
> to a later decision (§15).

As built, read from the code (`orchestration/send_check.py`, `AuthorizingStage._call_send`,
`_card_checked` and `_message_sent` in `orchestration/authorizer.py`, and each tool's declaration),
one row per tool the hub declares:

| Tool | Who sees what the call sends | Audience check today | Meets §8a:1 |
| --- | --- | --- | --- |
| `send_text`, and a round's own message | The place's audience | The check of a send (ADR-0396 §2:1, §3:1) | Yes |
| `send_email` | Each named recipient, so anyone (ADR-0396 §3:2) | The check of a send, through `reaches_named_addresses` | Yes |
| `request_approval` | Its card: the work's person on the panel, and the line's chat's audience where posted | The check of a send on the card (ADR-0396 §3:3, §5:3) | Yes |
| `book_stay` | The booking provider, and the business booked through it | None: in the world through no connection, so no send (ADR-0396 §2:3); its grant is at normal | Yes, as merged: a provider is no audience (§8a:2) |
| `search_web`, `read_forecast`, `booking_availability` | A search, forecast or booking provider, which gets the query | None: no effect on the world, no send | Yes, as merged (§8a:2) |
| `spawn_task`, `cancel_task` | No one: the hub's own task record, at the work's privacy; a firing's later sends are checked when it sends | None needed | Yes |
| `remember_fact`, `set_profile_field`, `pin_memory`, `unpin_memory` | No one: the hub's own records, at the work's privacy (`score_for`) | None needed | Yes |
| `start_matter`, `note_matter`, `add_to_matter`, `remove_from_matter`, `tidy_matter`, `move_to_matter`, `merge_matters`, `split_matter`, `group_matters` | No one: the hub's own story records, at the work's privacy, a fold at the most private of both | None needed | Yes |
| `stop_work`, `answer_offer` | No one: a running work of the same author; an offer taken joins this input to it, making it as private (§4:1) | None needed | Yes |
| `keep_private` | No one: narrows a memory's privacy | None needed | Yes |
| `note_reliance`, `report_current_time` | No one: no effect | None needed | Yes |
| `search_memories`, `read_matter`, `reread_result`, `search_episodes`, `read_episode`, `read_origin_history`, `search_connections`, `list_tasks` | No one: reads, bounded by the work's sight (§4:2) | None needed | Yes |

So every tool declared today meets §8a:1, given §8a:2; the one gap is §8a:4's, for a tool not yet
built. The sent message's and the episode's privacy (§6:1) are rule 4's, not a tool's.

### 9. The authority half

> **Normative.** Nothing here changes a voice, a work's voices, the check, the first card, the say's
> and the level's grounds as ADR-0407, ADR-0409 and ADR-0410 leave them, the voices' ground of the
> re-run, what a work is shown without asking as ADR-0410 §2:2 chooses it, or a person's own place
> (ADR-0411).

ADR-0410's choice and rule 1 are two conjuncts on one item: the voices of the work's own inputs and
the work's starting privacy must each admit it (§3:5), and neither lifts what the other keeps back,
as ADR-0394 §5:2 has the posture and the cut. ADR-0411 is the "your private chat" of the owner's
example: a person's work, however private, may always write into that person's own place.

### 10. The cases a person meets

"As built" is main `20121506b` with the switches deciding; the milestone 24 rows read it as it would
run for a group. The owner's example: a group chat of the owner, friends and the assistant, the
owner asking "do you remember the outcome of my doctors appointment".

| Case | As built | After | By |
| --- | --- | --- | --- |
| The owner's example, step 1: the request arrives | First pass shown the owner's records, the appointment among them; the cut is the group; it re-runs without them | Starts at the group's privacy; first pass shown only what the group may see | §3:1, §3:2 |
| Step 2: the assistant needs the appointment | Second pass is not shown it; planning may look it up | Understanding asks to look narrower, or planning looks it up; either makes the work the owner's | §4:1, §4:3 |
| Step 3: it answers | A round's message into the group is held and dropped unseen; a `send_text` there needs a yes | Not sent there; the planner is told and chooses a card, the owner's own chat, or nothing | §5:2, §5:3 |
| Step 4: what the group sees | Nothing | Nothing, unless a message is sent there | §5:4 |
| A friend asks the same in the group | The friend's work cannot read the owner's record (sight) | The same: the friend's limit is what the friend may see | §4:2 |
| The owner's next message in the group | Linked to the private thread, cut at the owner, shown it, and its reply checked against the group | A new work at the group's privacy; the private thread reaches it only by its own models' choice | §3:3, §4 |
| The owner's own private chat | Floor the owner; nothing below it; no re-run | The same: the starting privacy is the owner, the limit; an ask re-runs nothing | §3:2, §4:3 |
| A private chat set to start wider, an ordinary request | Shown the profile and earlier episodes, re-runs without them (#3955, #3906); its reply scored the owner | No re-run; shown what anyone may see, the conversation's earlier anyone-messages included; its reply anyone | §3, §6:1 |
| The same chat, a private request | Answered there; its reply scored the owner | Understanding or planning looks narrower; answered there, its audience being the owner; its reply stays the owner's | §4, §5:1, §6:1 |
| A stranger in a chat | Its sight is anyone's; its first pass unbounded within it | Starts at the place's privacy; fetches only what anyone may see; it never asks to look narrower | §4:2, §4:3 |
| "Let me check" in the group before the look-up | Sent | Sent: the work was still at the group's privacy | §5 |
| A task's firing | Labelled with the schedule's privacy; its mark meets the task's when its lineage is shown | Starts at the task's privacy, the setting work's at the moment it set the task | §7:1, §7:2 |
| An approval's outcome's work | Labelled with the approvals' privacy; its mark meets the request's | Starts at the request's privacy and stays there | §7:3 |
| A tap | Its ticket's call passes the mark where its person answered (ADR-0396 §4:7) | The same; the message takes the place's audience, the source records keep theirs | §5:5 |

Every row but the private chat at its default privacy changes something only where a place is set
wider than its own, or shared; and no such place is live (§11).

### 11. Old records and stored formats

> **Normative.** No record is re-labelled and no store takes a step for this decision: every privacy
> already stored stays as written, and the build changes only what is written, and what is put in
> front, from its deploy on.

> **Normative.** No rule of it needs a stored format an earlier build cannot read: a message or an
> episode scored anyone, a task's occurrence labelled with its task's mark and a re-run recorded in
> `EpisodeProcessingRecord.rerun` are each values the stored types already admit.

Where a place is first set wider than its audience, what was said there before keeps the privacy it
was written with (ADR-0372 §2:4), and earlier replies there, scored the owner, are not put in front of
a later work at the wider privacy unless its models look narrower. Where a place is first shared with
another person, nothing earlier was said to them there.

### 12. The `core` changes, the counts and the switch

> **Normative.** Building this decision changes nothing in `core/protocols.py`. In `core/types.py` it
> adds one field, the ask of §4:3, a yes or no that understanding sets and that is no by default, to
> `ProposedActivationUnderstanding` alone. The field is not copied onto `ActivationUnderstanding`,
> nothing stores it, and which ground made a work re-run goes to the log alone, as ADR-0398 §4:7 has
> it.

> **Normative.** `ControllerRule.ROUND_DUE` and `ControllerRule.RERUN_DUE` keep their values, and only
> their documented conditions take §5:3's and §4:3's cases.

> **Normative.** This decision adds no mode and no count: it decides from its build's deploy, under
> the modes that already decide (`CUT_MODE`, `SEND_CHECK_MODE`), and its events are those
> already written, `reading_grounds_reran` naming the ask among the grounds it reports.

> **Normative.** Before its build is deployed, the coordinator reads the live place settings
> (`assistant place list`) on a copy and runs the cases of §10 there with a place set wider; where a
> live place is set wider than its audience, the deploy waits for the coordinator's planning.

No count is owed, because nothing in the owner's own chats at their default privacy changes:
their starting privacy is the owner, which admits every record the owner's work may be shown;
the owner's own work has no wider place to write into; a reply's and an episode's privacy, the owner
met with the owner's place, is the owner either way; and a task's mark and the schedule's privacy are
both the owner. The ask re-runs nothing there (§4:3).

### 13. A build cut

One subsystem per lane, in order; the coordinator redraws it. Lanes 1 to 4 must land before a place
shared with another person exists (milestone 24).

1. **`core`**: the ask's field on `ProposedActivationUnderstanding`, and the two documented
   conditions of §12:2. Both lenses.
2. **`orchestration/`, rule 1 and the ask**: `keeping` bounds every run by the starting privacy and
   after an ask by sight alone; `take_cut` reads no link's privacy; `rerun_due` answers on the
   voices' ground and the ask; understanding's prompt offers the ask (its words, the owner's prompt
   review); the person block chooses by the starting privacy as well; a task's and an approval's
   occurrence are labelled with their recorded mark. Tests: §10's rows.
3. **`orchestration/`, rule 3**: a round's own message held by the check of a send makes a further
   round due; the planner's line of §4:6.
4. **`orchestration/`, rule 4**: `sent_score` takes the mark alone; `_scored` freezes at the mark.
5. **`orchestration/`, later, §8a's gap**: a call in the world whose audience code cannot read is
   checked as reaching anyone, failing closed, once a decision rules it (§8a:4).

What may wait: lane 5, the card for a text into one of several conversations (#3918), and every
rename §2 lists.

### 14. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0369,
> ADR-0390, ADR-0372, ADR-0393, ADR-0394, ADR-0396, ADR-0397, ADR-0398, ADR-0407, ADR-0408 and ADR-0410 and in
> a dated header note on each, atomically with this ADR under ADR-0070 and ADR-0082, preserving their
> ratified bodies. The replacements take effect on this ADR's ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0369 §5:3, and §7:7's last sentence, a widening made by a work's call at a bar of normal | Needs its person's yes on a card every time (§8:3) |
| ADR-0390 §3:1, in a message a work sends, *its mark with that place's audience* | Its mark alone, met with the records it names (§6:1) |
| ADR-0390 §3:2, for the write that freezes an episode | It sets the mark at freezing in place of the open placeholder, not meeting it; every other write stands (§6:1) |
| ADR-0372 §2:3, a call that widens a start level checked at a bar of normal | The same (§8:3); the owner's own act stands |
| ADR-0372 §3:2, a work's message carrying its mark with the place's audience | Its privacy alone, met with the records it names (§6:1) |
| ADR-0372 §6:1, the first pass shown whatever the stages put in front | Only what its starting privacy admits (§3:2) |
| ADR-0372 §6:2, the cut met with each linked story's audience | On the audience's side, the starting privacy; links read for none (§3:3) |
| ADR-0372 §6:4, the re-run on a block below the cut | Not on the audience's ground (§3:4); its mechanics stand for the voices' ground and the ask |
| ADR-0393 §4:3, a sent message's score with that place's audience | The work's privacy (§6:1) |
| ADR-0393 §4:5, for an episode's freezing write | Its privacy at freezing, not met with its open placeholder (§6:1) |
| ADR-0394 §2:2, the first pass unbounded by the floor | Bounded by it (§3:2) |
| ADR-0394 §4:1, the cut met with each link's audience or score | On the audience's side, the floor (§3:3) |
| ADR-0394 §4:3, `rerun_due` on any ground | The voices' ground and the ask (§3:4, §4:3) |
| ADR-0394 §4:7, an episode placed by the meet of every write's score | By the work's privacy at freezing (§6:1) |
| ADR-0396 §4:8, the round's own message never asked about, not sent | Still never asked about; it comes back to planning (§5:3) |
| ADR-0396 §8:3, a message's score with that place's audience | The mark alone, met with the records it names (§6:1); on a yes, as it stands |
| ADR-0397 §3:6's second sentence, for a message the check of a send holds | It comes back to planning (§5:3); for every other ground it stands |
| ADR-0398 §4:6, `rerun_due` on any of the grounds | The voices' ground and the ask (§3:4) |
| ADR-0407 §9:1, the re-run on the audience's ground | Retires (§3:4); the voices' ground stands |
| ADR-0408 §2:4's first limb, for a message the check of a send holds | As ADR-0397 §3:6 above (§5:3) |
| ADR-0410 §2:7, an item put in front of the first pass unbounded by the floor | Only where the starting privacy admits it too (§3:5) |

Read through and standing: ADR-0370 §3:1, §4, §5; ADR-0372 §2:1, §2:2, §2:4, §3:1, §3:3, §3:8,
§6:5 to §6:11; ADR-0383 §6; ADR-0390 §2, §3:3 to §3:5, §4, §5; ADR-0393 §3, §5, §6; ADR-0394 §2:3, §2:4, §3, §4:4 to
§4:6; ADR-0396 §3, §4:3 to §4:7, §6; ADR-0398 §5; ADR-0404; ADR-0407 §3, §7, §8; ADR-0408 §3;
ADR-0409; ADR-0410 §2:2; ADR-0411.

### 15. What this decision leaves to others

- **Forgetting, which the owner has deferred:** what may change the privacy of a record that existed
  before the work, a task's privacy after it is written (§7:4) and `keep_private` (§8:4) among it.
- **A later decision:** checking a call in the world whose audience code cannot read as reaching
  anyone (§8a:4).
- **The owner's prompt review:** the words understanding is offered for the ask (§4:3) and the line
  that tells planning where it may no longer write (§4:6).
- **Milestone 24:** a group's place and another person's, the bar of a place shared by several,
  whose people the hub's shared things are once others are admitted (`home_people` gives the owner
  today), and the card for a text into one of several conversations (#3918).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 16. Whose each point is

The owner's words, verbatim, from 2026-12-03, as the coordinator's record holds them:

| Point | The owner's words |
| --- | --- |
| Their expectation | "let's say there's a group chat with my friends and my assistant. I say in the group chat do you remember the outcome of my doctors appointment. I would expect the assistant to see that message, it reads the narrow memory and now can no longer write in the group chat, so it either sends a card to write in the group chat, or responds to you in your private chat." |
| The ceiling | "I think we talked about an audience ceiling at one point. Where it tries to work with the widest audience first, and gets narrower when necessary. And that audience ceiling is just that user. Does that work/make sense?" |
| What the group sees | "The group doesn't see anything special, it sees nothing if the assistant doesn't reply there, and something of it does." |
| A private reply or a card | "This can be planners judgement, no?" |
| When a work narrows | "Planner decides", answering the coordinator's pick "the planner looking something up; nothing narrows a work automatically, and recall never puts a private record in front of a group request" |
| The words | "Is there maybe 2 axes here instead of 1. Instead of just the audience for a chat, there is the audience of the chat and the privacy of ua message. So the privacy setting of a chat is who can see this, and the audience is who will see this? So maybe the where a work starts is the privacy of it. Whether it may write in a place is whether the privacy is wide enough for the audience. How far a message it wrote may be shown later is then just the privacy of that message. Or maybe it isnt another axis, is just different vocabulary?" |
| This decision | "Yes and does it confirm what I said for scenario 2", answering "Shall I write this up as the decision, using privacy and audience, with the planner deciding when to narrow?", put after the coordinator's four rules: (1) a work starts with the privacy its place gives it, by default the place's audience, and a place may be set to start wider; (2) reading something more private makes the work that private, never more private than its person alone; (3) a work may write in a place only if its privacy covers the place's audience; (4) a message keeps the privacy the work had when it wrote it |
| A task's privacy (about 05:25 UTC) | "Scheduled tasks will have to have a privacy level set to them." |
| Its default (about 05:30 UTC) | "I guess the scheduled tasks can also take on the privacy of what it is in the moment it's set" |
| Understanding, too (about 05:30 UTC) | "It's fine if understanding does it too, when I said planner decides, I mostly meant the models decides when it does the work" |
| Never less private (about 05:35 UTC) | "Another think, the models should be able to make something more private, but never less private, right?", to which the coordinator answered yes |
| Its own work only (about 05:40 UTC) | "Well the model would only be able to change the privacy of its own episode and things that come off the episode right? It wouldn't change the past, so it wouldn't ever take a thing away from the person that started it, as long that it can never get more private than the ceiling. Right?", to which the coordinator answered yes |
| Earlier records (about 05:45 UTC) | "I think we shouldn't worry about changing past records here, it seems similar to a forgetting mechanism that I've defferws" |
| A task's privacy afterwards (about 05:50 UTC) | "what do you mean a task, is that the same as a work, didn't we say changing past stuff is deferred, only changing the current ones we should worry about? Does this relate", answering "a task's privacy is shown on the task, and you can change it afterwards"; the coordinator answered that it relates, a task being a stored record |
| What is shown without asking (about 05:50 UTC) | "good", answering "in a wider place, what the assistant knows of the owner without asking (profile, pinned and style memories) is not shown unless a model chooses to look narrower" |
| After a private exchange (about 05:50 UTC) | "yes", answering "after a private exchange in a chat set wider, the next ordinary request there starts wide again and does not see the private reply" |
| A message into the owner's private chat (about 05:50 UTC) | "it should follow the same rules as the user message, no? With the starting point then getting more private depending on what it reads, right?", answering "a message the assistant writes into the owner's private chat takes the work's privacy"; the coordinator read it as that and told the owner so |
| Every tool (about 05:50 UTC) | "all tools should have a privacy/audience check. Not just the ones that write to a chat. Not sure if it's already built this way or not, doesn't have to be done now." |

So the owner's are: the two words and what each measures (§2:1); a work starting at its place's
privacy and trying the widest audience first (§3:1); a work becoming more private only by its models'
choice when they do the work, understanding's included, never beyond its person (§4:1, §4:3); writing
only where the privacy covers the audience, a card or the person's own chat being the planner's
choice (§5:1, §5:2); the group seeing nothing unless written to (§5:4); a message keeping the
privacy its work had (§6:1's message limb); a task carrying a privacy, by default its setting work's
at that moment (§7:1), and changing it afterwards deferred with earlier records (§7:4); what is shown
without asking left out of a wider place unless a model looks narrower (§3:5), and a request after a
private exchange in a chat set wider starting wide again (§3:2); a model never making anything less
private and changing only its own work (§8:1, §8:2); changing an earlier record's privacy left with
forgetting (§8:4); and every tool whose call shows content to people being checked (§8a's
principle).

**Everything else is this decision's own, the coordinator's, not an owner ruling:** the mapping of
every merged term and the decision to rename nothing (§2:2); bounding what is shown without asking by
the starting privacy (§3:5); a joined input making a work more private (§4:1); the limit of a work
with no sender (§4:2); how understanding asks, in whose work, straight to the limit (§4:3, §4:4); the
planner's line (§4:6); a held round's message coming back (§5:3); an episode taking its privacy at
freezing (§6:1's episode limb); a task's occurrence and an approval's outcome starting at their
recorded mark (§7:2, §7:3); reading the owner's "the same rules as the user message" as the work's
starting privacy made more private by what it read (§6:1); showing a task's privacy in its listing
(§7, display only); a widening call needing a card every time (§8:3); reading "all tools" as every
tool whose call shows content to people, the tools table and its gap (§8a); adding no mode or count
(§12); the build cut (§13); and every wording.

## Consequences

- A request in a wider place is no longer shown a person's private records first and re-run without
  them: it starts at the place's privacy, and its models choose when to look narrower. The re-run
  this decision keeps serves the voices' ground and understanding's ask.
- A work that has read something private answers in the person's own chat, or on a card where one
  can name the place; it never says it into a wider place unasked, and the planner, not code, picks
  the route. A held reply comes back to it rather than vanishing.
- What a work writes carries what it read: in a chat set to anyone, an ordinary reply is anyone's
  and a private one stays the person's, so the chat's own wider privacy reaches neither.
- Understanding gains a choice and a model output, and a request that needs a private thread in a
  wider place costs one further pass of recall and understanding.
- Nothing in the owner's own chats at their default privacy changes, so the build can deploy without
  a count; the cost shows only once a place is set wider or shared.
- **Revisit** when milestone 24 admits another person, and if understanding's ask proves too eager
  or too shy in practice, which its log events will show.

## Alternatives considered

- **Keep the re-run by story** (ADR-0372 §6): a request continuing a private thread is cut at it and
  shown it. Set aside by the owner's words: nothing narrows a work unless one of its models chooses.
- **Put what is in front at the work's privacy as it stands**, so that after a fetch narrows the work
  every later round is shown anything as private as it now is. Not taken: it brings content in front
  that no model asked for, which the owner's words leave to the models' choice; a further fetch gets
  the same content when wanted.
- **Let understanding ask by steps**, each a narrower set. Not taken (§4:4): with the people one hub
  holds, a step is rarely a different set, and each costs a pass.
- **Record the ask on the understanding version.** Not taken: `ActivationUnderstanding` forbids
  unknown fields, so a field there is a stored format an earlier build could not read; the re-run is
  recorded already, and its ground goes to the log as ADR-0398 §4:7's grounds do.
- **Score a sent message the meet of the work's privacy and the place's privacy**, so that whatever
  is said in a private chat stays private. Not taken, as the owner's fourth rule has a message keep
  its work's privacy; it is a question for the owner in this decision's pull request, since a person
  could notice it.
- **Compare a message with the place's privacy as well as its audience** (#3964's first remedy). Not
  taken: who *will* see a message is the audience, and a message keeps its own privacy wherever it is
  said (§6:1), so the place's privacy has nothing to bound.
