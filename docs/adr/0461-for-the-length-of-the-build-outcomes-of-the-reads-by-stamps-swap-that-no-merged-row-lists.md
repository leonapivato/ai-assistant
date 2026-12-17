# 461. For the length of the build, outcomes of the reads-by-stamps swap that no merged row lists

- Status: Proposed
- Date: 2026-12-15
- Scope: lane PI-b3b, the swap (ADR-0455 §2:3; ADR-0457), and outcomes of its change against
  `main` that no row of ADR-0442 §14, ADR-0449 §9, ADR-0452 §9, ADR-0454 §7, ADR-0455 §9 or ADR-0457
  §9 names, holding for the length of the build alone, each point until the moment §8 names for
  it. It states its status and scope (§1); a send after a look-up returns less (§2); a first pass
  in the owner's own chats (§3); the notice, a matter's summary and its count (§4); the class, and
  how a case of it no row names is read (§5); what the coordinator owes (§6); what changes against
  `main` (§7); what ends when (§8); earlier decisions (§9); what it leaves (§10); whose each
  point is (§11); and what was got wrong (§12).
- Authorization: the coordinator's rulings of 2026-12-15 to 2026-12-17, given to the lane that
  wrote this decision, which the coordinator assigned 0461: six with its brief, two of them given
  anew after that lane stopped on them, the rest confirmed with the lane's findings, and those given
  on a pre-review of its draft (§11). The work is owner-directed and under no milestone, by the
  owner's direction of 2026-12-06 that the one build needs none. No owner sentence is newly quoted
  and none was asked: **every rule below is the coordinator's ruling, and every wording this
  decision's own** (§11).
- **A decision only.** It changes no Protocol member, type, field, store, stored shape, wire frame
  or code. It records outcomes of PI-b3b that move against `main` with no merged row, each as the
  merged clause it follows from has it, so that the lane building PI-b3b may pin each by a named
  test, and orders PI-b3b after the change that closes #4182 (§1:4).
- **Partially supersedes**, for the length of the build: ADR-0304 (§4:2, in *and the reader is told
  that a summary was withheld*, for a summary version the reader's bound story store does not hold);
  and ADR-0457 (§7:5, its test, for PI-b3b) (§9). It **amends** the unmarked text of ADR-0457 (§7's
  note on §7:4, in its approve's work, and §9's row Y11's example) (§9). It sets aside no part of
  ADR-0420 §6:6 or ADR-0369 §10:6, and amends nothing else.

## Context

ADR-0457 §9 records what PI-b3b changes that the earlier rows do not name. The worker building
PI-b3b (draft PR #4175) stopped on further cases no merged row names and listed them; two were a
reply and a card that, as that list read the code, `main` refuses and the swap sends (§12 says
what driving it showed). ADR-0457 §13:1 and the like clauses of
ADR-0442, ADR-0449, ADR-0452, ADR-0454 and ADR-0455 bar citing them for a case their rows do not
name, and a code lane may not settle such a case. The coordinator gave six rulings, T1 to T6, as
hypotheses; the lane writing this decision checked each against the merged text and the code of
both trees, found two that did not hold, stopped on them, and was given its readings back as
rulings; a pre-review of the draft found two more routes and a merged sentence, ruled on (§11).

**As read**, on `main` at `687427076`, whose code is that of `3815572e6` (the commits since change
decisions alone), and on the swap's branch, PR #4175's head, at `9e4b4054f` (for row T7b and the
card's route, at `c15878c5d`), which is not merged
and is read here only for what it would do: first read at `ae02d918c`, its code since then mended
on pre-reviews of its own, each mending named where it moves a row (*read*, `git diff`). Each fact
is marked *read* (from the text or the code), *evaluated* (by running `core`'s functions), or *not
driven* (no run through the engine or the composition root establishes it); where the code lane
reports a row driven by a test on its branch, the row says so.

- **The send on `main`.** A fetch in a work with a sender is never kept back by the cut or the
  floor (`kept_back`); only a work with no sender's fetches are held to its floor
  (`fetch_kept_back`). What a run is shown meets the work's mark (`ActivationState.mark`), and the
  check of a send reads that mark against an audience (`send_outcome`, `card_outcome`;
  `AuthorizingStage._call_send`, `_message_sent` and `_ticket_text_sent`; `PhasePath._covers`).
  *Read.*
- **The audience the check reads.** For a reply, a `send_text`, a ticket's text, a card and the
  ADR-0412 §4:6 line, the check reads each place's audience as its kind declares it
  (`place_acts.audience_of`, `kind_audience`, attached by the engine through
  `PhasePath.attach_audiences`): the owner for a hub chat, the line's chat, the schedule and the
  approvals panel; anyone only for a kind no `ChannelKind` declares and §3's table does not give
  the owner. It does not read an audience the owner's command set (`set_audience` writes the
  place's settings, read by a place's view and from PO by ADR-0420 §8's checks); starting viewers
  are another command's (`set_starting_viewers`). For a call in the world through a connection that
  reaches named addresses, a `send_email` among them, the audience is anyone wherever it names a
  recipient (`email_audience`). Run on `core`: a mark of the owner and a mark of anyone each pass an
  audience of the owner, and a card onto the line with the panel the owner's; an audience of anyone
  passes a mark of anyone and is beyond a mark of the owner. *Read; evaluated.*
- **The swap.** A work's sight carries a `covers` bound made from `ActivationState.cut_privacy`,
  and none once understanding's ask has answered (`ActivationState._see`,
  `ActivationState.asked_narrower`); every store a look-up reads is bound to that sight, and the
  floor keeping's people limb and fetch floor are removed over what a bound store returns
  (ADR-0449 §5:2). *Read.*
- **What a work holding a record gives of one it does not hold.** A held memory's evidence, track
  record, "said elsewhere at" an instant and its supports' holders take in a support naming an
  episode not held (`_Request._memory_judged`, `_Request._memory_holders` in
  `orchestration/planning.py`; ADR-0456 §3:1). A held story's related story's member count, a
  member count that fell and `merged_into`'s label count or name a member not held
  (`_member_count`, `_Request._notes_changed`; ADR-0452 §6:1). A request's or a spawn's write
  through the writing sight's plan store answers `ALREADY_DONE`, an equal request waiting, or a
  pending or chain limit, over records the work's sight does not hold (ADR-0457 §4:7; ADR-0452
  §4:6). A task's times are computed in the person's zone read through the writing sight and shown
  with no zone named where the work's sight does not hold the zone's part (`TaskManager.zone_of`;
  ADR-0457 §5:3 to §5:5). *Read*, on both trees.
- **An owner's sight, by its bounds.** A `person` bound for the owner sees a record whose privacy
  is anyone or names the owner (`SightBound.sees_privacy`; ADR-0420 §6:7; ADR-0442's row A4).
  Run on `core`: those bounds hold no record at privacy no one or naming only an entity; with a
  `covers` bound of the owner alone they hold every record they held without one; with one of the
  owner and an entity they no longer hold a record at the owner alone or at the owner and another
  person. A stored record's people are the persons its privacy names, or anyone (`people_of`,
  `derived_reach`). *Evaluated.* A work's sight also holds its own activation's records by their
  maker (`Sight.sees`, ADR-0383 §7:4), on both trees alike.
- **The empty sections and the counts.** Where a keeping held something back of a section, planning
  and understanding say "Nothing is shown." (ADR-0353 §8:2; `_Request._recalled`; the older
  history where its page is not whole); on the swap the people limb tests only the kinds no bound
  store returns, and the voices' keeping every kind. A matter's count of changes is its held pending
  notes and the pending episodes the bound memory store gives back (`StoryReads._story`); on `main`
  it is not shown where the keeping kept back anything of the matter's view (`_Request._story_whole`,
  `PlanningStory.standing_whole`), and on the swap that test no longer reads a standing left out.
  The older history's word that more is older reads a total of held episodes
  (`MemoryStore.channel_episodes`). *Read.*
- **A matter's summary.** On `main` a summary version the keeping refuses is rendered withheld
  (`_Request._story`, `withheld=True`, implementing ADR-0304 §4:2). A bound story store's current
  summary is the newest version its sight holds (ADR-0452 §2:1), but what is pending on the story is
  read store-wide: `pending_since`, cleared by whichever version took a note or an episode in, held
  or not (`_current_summary_sync` in `memory/story_store.py`). A full view lists the held notes not
  pending as taken in (`StoryReads._older`), each rendered with its instant and `taken_in`, beside a
  `last_tidied` that is the held version's (`_Request._note`). *Read*; #4182.

**Words** are ADR-0420's, ADR-0442's, ADR-0449's, ADR-0455's and ADR-0457's: the `covers` bound,
the starting privacy, the cut's privacy, the floor keeping, the writing sight, a default chat with
providers, the build, the last lane; **PI-b3b** is ADR-0455 §2's. A **look-up** is a fetch
planning makes (ADR-0394 §2:4). **The record left out** is a stored record a look-up returns on
`main` and, from PI-b3b, does not return because its privacy does not cover the work's `covers`
bound. **The four merged routes** are ADR-0456 §3:1, ADR-0452 §6:1, ADR-0457 §4:7 with ADR-0452
§4:6, and ADR-0457 §5:3 to §5:5, each as merged. A bare section reference, such as §2:1, is to
this decision.

## Decision

We will record, against `main`, the reply and card a work sends after a look-up returns less, and
what that reply can still hold; that a first pass in the owner's own chats moves no send and in a
default chat with providers only narrows; the notice, a matter's summary and its count of changes;
the class those sends belong to and how a case of it no row names is read; what a task's firing and
a link to an episode the sight does not hold no longer show; that PI-b3b follows the mending of
#4182; how ADR-0457 §7:4 is pinned; and what the coordinator owes and when each point ends.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5), and PI-b3b does not merge before it.

> **Normative.** §2 to §5 hold from this decision's merge, each until the moment §8 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member's signature and adds no
> `core` type, field, value, member, stored shape or wire frame.

> **Normative.** PI-b3b does not merge before #4182 is closed by a change to the story store that
> mends what a bound story store gives as pending on a story whose newest summary version its sight
> does not hold, so that no read of it tells the reader of a version it does not hold.

### 2. T1: a send after a look-up returns less

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:3's own
> outcome, that where a work with a sender (`has_a_sender`), before understanding's ask answers,
> makes a look-up that on `main` returns a record left out, the look-up returns nothing, the mark
> is not met with the record, and every reply, card and call of the work is checked against that
> mark as the check then finds it: so the check of a send is no longer a ground for asking about a
> call whose audience the mark not met with the record covers, and such a call runs unasked where no
> other check asks about it.

> **Normative.** A reply, card or call §2:1 sends holds no text of the record left out, and no
> count, label or name of it, save what the four merged routes give a work that holds the memory,
> story, request or task concerned, each ending as its own clause ends it.

> **Normative.** A route found later by which anything more of a record left out reaches the pass
> that writes such a reply, card or call is no case of §2:1: it is a stop for the lane that finds
> it, and the coordinator's to rule; until #4182 is closed by a change, its route is such a stop,
> and so, until PI-b3b's own change mends each, is every route by which a window message, a card,
> an approval's context or an older-history message carries a label or a link for an episode the
> memory store bound to the work's sight does not return (ADR-0420 §6:6, §6:12).

> **Normative.** PI-b3b pins §2:1 by a test named for row T1, in which an owner's work in a place
> whose starting viewers the owner set to anyone, on a fixture holding no memory, story, request or
> task that names the record, looks up a record at the owner alone: the look-up returns nothing,
> the mark is not narrowed, and the reply is sent on both trees and holds nothing of the record;
> and by a test named for row T5a, in which such a work then makes a `send_email` naming a
> recipient: with the email's row as the hub starts it, asked about on both trees; and with that
> row set by the owner's command to a level the work's voices meet, asked about on `main` as beyond
> the mark and run unasked from PI-b3b.

**§2:3's routes, on the swap's head** (*read* at `9e4b4054f`). Mended there: a hub chat's window
message, an approval's context and the older history carry no label or link for an episode the
bound memory store does not return (`chat._held_links`, `Engine._approval_link`,
`EpisodeLookUpReads._medium`; row T7). And at the head `c15878c5d`, the line's window's cards: a
card is shown, and linked to its asking activation, only where the memory store bound to the work's
sight returns that activation's episode, whether its words are the process's own or read from the
episode's entry, and a failed read shows no card (`TelegramCards.on_line`; rows T7 and T7b). No
known route is left a stop at that head. **A task's firing's zone**,
not a route of §2:3's: its input and window are computed in the zone its push read and name it only
where the zone's part's privacy covers the task's (`Engine._zone_told`, `zone_said`). That is not
always the firing's own sight's answer: where no requester is a person (an assistant-set task, an
entity's), the firing's sight holds no person and so reads the hub's zone, while the person's zone is
named where its part covers the task's privacy, as on `main`. The coordinator ruled it kept: it is
ADR-0457 §5:5 by its words, which compare the work's sight's zone with §5:4's read, both the hub's
there, and it names only what the task's whole audience may see.

**The condition, and the cases known; this list is not exhaustive** (*read*; *evaluated* on
`core`; the code lane reports T1's reply driven on both trees through the production root). The
record left out arises where a work's starting privacy is wider than a record the work's sight
holds: an owner's work in a place whose starting viewers the owner set to anyone or to name another
person, looking up a record at the owner alone through a memory search, `read_matter`,
`list_tasks`, an episode look-up or the older history; a task's firing whose author in advance is a
person, where `has_a_sender` counts it as a work with a sender, its instruction's privacy anyone.
A default chat with providers is not among them: a record a look-up there leaves out names the
owner, so its people never narrowed the owner's mark (ADR-0442's row B2 names that read). After the
ask answers the bound is left out and the record is returned, as on `main`.

**What moves, and what does not.** In an owner's work such a record names the owner, so on `main`
it narrows the mark to the owner, or to the owner and whom the floor names besides; it never narrows
it past the owner. **Under the audiences the check of a send reads, every place's as its kind
declares it, no reply, card, `send_text` or ticket's text of an owner's work that `main` holds back
goes out on T1's ground**: each such audience is the owner's, which a mark of the owner covers, so
each is sent on both trees (row T1). A work whose sender is identified as an entity is the exception
found: a record it looks up may name that entity alone, whose people are no one, and there `main`'s
mark narrows to no one and its reply is not sent, where from PI-b3b it is (row T3b).
What moves is what planning is shown; the mark; and what follows from the mark: for a call naming
a recipient through a connection that reaches named addresses (`send_email` alone today), whose
audience is anyone, the check of a send is no longer a ground for asking where the starting privacy
is anyone and nothing else narrows the mark; the email's own row still asks on both trees as the
hub starts it, so the call runs unasked from PI-b3b only where the owner's command has set the email's row below `confirmed`, to a level the work's voices meet (row T5a); and the privacy each write of the work is
scored at, with what later works start from or are shown (row T5c). An audience the owner's command
set (`set_audience`) is not read by `main`'s check, so setting one moves nothing here; from PO-d2
ADR-0420 §8's audience and the score are read instead, and the score never takes the record in
(§6's re-check for ADR-0460's lane).

**Why it is ADR-0420's own.** §6:3 has every look-up return only a record "whose privacy covers the
activation's present privacy", and ADR-0442 §6:1 has "nothing a fetch returns ... exempt from that
bound"; ADR-0442's row B2 names the read. This names what follows: the pass that writes the reply
was never shown the record, so neither the mark `main`'s check reads nor the score `check_privacy`
reads from PO-d2 (ADR-0420 §4:2, §4:8) takes it in. The bound is the finished design's read
(ADR-0414 §8:3), so it never ends by a lane, as ADR-0455's row X14 is ADR-0420 §7's.

**What the reply can still hold (§2:2).** The look-up gives nothing of the record left out; a record
the work does hold can give something of it, through the four merged routes alone. Known cases, by
condition; this list is not exhaustive (*read*; not driven):

1. **A held memory supported by the record left out** (ADR-0456 §3:1): its evidence, "over K
   episodes, latest" an instant, its track record's counts, "said elsewhere at" an instant, and its
   supports' holders. Ends as ADR-0456 §3:3 ends §3:1, before any deploy.
2. **A held story whose member entries name the record left out** (ADR-0452 §6:1): a related
   story's "with N members", a member count that fell, and `merged_into`'s label. Ends as ADR-0452
   §6:3 ends §6:1, when #4145 is closed, before any deploy. #4179 is within it as to what it tells
   (§10).
3. **A request or a spawn written through the writing sight's plan store** (ADR-0457 §4:7; ADR-0452
   §4:6): `ALREADY_DONE` for an effect the work's sight does not hold, an equal request waiting, a
   pending or chain limit. Ends as ADR-0457 §11 and ADR-0452 §4:4 end them.
4. **A task's times where the work's sight does not hold the zone's part** (ADR-0457 §5:3 to
   §5:5): computed in the person's zone and shown as bare local times, from which "a reader can work
   out roughly which zone the person is in" (ADR-0457 §5's note), left to configuration on the
   owner's word ADR-0457 §14 quotes. Ends as ADR-0457 §11 has §5:3 to §5:6.

**T1 adds a condition, not a kind of trace.** On `main` the same values already reach what `main`
sends: a memory at anyone, held and shown in a place set to anyone, whose evidence counts an
episode at the owner alone, does not narrow the mark, since its people are anyone; the reply, and a
call to named addresses, go out holding the count wherever no look-up showed the episode itself
(*read*). T1 adds the case where a look-up also returned that episode on `main`: there the reply,
into a place whose audience is the owner's, was written by a pass shown the episode and was sent,
and a call to named addresses was asked about on the mark's ground too; from PI-b3b the reply is
written without it, and that call is asked about on its row's ground alone, running unasked only
where the owner lowered its row (row T5a), each holding at most what the routes give. The first two routes
must have ended before any deploy, so at a deploy T1's reply carries neither; the third and fourth
are a safety refusal and a zone's times the owner's word of 2026-12-15 answered (ADR-0457 §4:7,
§5's note, §14).

### 3. T2 and T3: a first pass in the owner's own chats

> **Normative.** It is recorded that a first pass in the owner's own chats shown on `main` a stored
> record whose people meet the owner's mark to no one, which PI-b3b would stop showing so that a
> reply `main` refuses is sent, cannot occur: from PI-b3b a first pass there is shown, and sends,
> as on `main`, save as §3:3 and the merged rows name.

> **Normative.** PI-b3b pins §3:1 by a test named for row T2, in which a first pass of an owner's
> work in a sensitive chat at the owner alone is shown the same stored records on both trees and
> its reply is sent on both.

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:3's own
> outcome, that a default-chat work with providers is not shown a stored record whose privacy names
> the owner and does not name every member of the common providers' group, and that this only
> narrows what is shown.

> **Normative.** PI-b3b pins §3:3 by a test named for row T3, in which a default-chat work with
> providers is not shown a record at the owner and another person, and its reply is sent.

**Why T2 cannot occur.** The list the code lane made had `main` showing such a first pass a record
at privacy no one or naming no person, its mark narrowing to no one and its reply refused. The lane
writing this decision established otherwise on `core` (the Context's *An owner's sight, by its
bounds*): the owner's bounds have held no such record since PI-a, so `main` shows none; a `covers`
bound of the owner alone leaves out no record they hold; and the records a default chat's bound
leaves out name the owner, so their people never narrow the owner's mark. A record the work's own
activation made is held by its maker on both trees alike. None of these is T2's case: ADR-0455's
row X8, a block whose reading is missing, which no store returns; ADR-0454's row W5, a profile part
at privacy no one, not held since PI-b2; ADR-0460's row K1, a converted block whose people
are no one, shed from PO-d2, on which no rule here rests. *Evaluated*; the code lane reports T2
driven on its branch.

**T3, by condition.** A record that names the owner and not every provider, in a default chat with
providers: at the owner alone (ADR-0442's row B1; ADR-0454's row W1 for a profile part); naming the
group's members as resolved before a provider joined (ADR-0457's row Y3); at the owner and another
person, which neither names. This list is not exhaustive.

**T3b, a work whose sender is identified as an entity** (ADR-0442's row A3: "Held where its other
bounds see it"). From PI-b3b the `covers` bound is one of those bounds, so such a work holds a record
naming that entity only where the record's privacy covers its starting privacy. Run on `core`, for an
entity bound E and records at anyone, at E alone, at the owner and E, and at E and another entity:
with no `covers` bound, as on `main` since PI-a, all four are held; with a starting privacy of
anyone, only the one at anyone; of E alone, all four; of the owner and E, the ones at anyone and at
the owner and E; of E and another entity, the ones at anyone and at those two (*evaluated*; the code
lane drives a work in a new conversation at anyone on its branch, `test_pi_a_outcomes.py`). Against
`main` before PI-a it is no change; against `main` as it stands, it is ADR-0420 §6:3's own outcome,
by condition:

- **What a run is shown without a look-up: no change.** A record naming entities alone has people
  no one (`derived_people`), below every floor but no one, so `main`'s floor keeping already keeps
  it from every run where the starting privacy is wider than the entity, and where it is the entity
  alone both trees show it (*evaluated*).
- **A look-up: a send `main` holds back goes out.** Such a work has a sender (`has_a_sender`), so a
  look-up's record is not kept back on `main`; a look-up starts with its row at anyone (ADR-0415
  §5:11), so it is offered. On `main` the record narrows the mark to no one, and the work's reply
  into its place, whose audience as its kind declares it is the owner's, is not sent: it is no
  person's work, outside the mark (`send_outcome`, `NO_PERSONS_WORK`). From PI-b3b the record is not
  returned, the mark stays as the starting privacy gives it, and the reply is sent. It is §2:1's
  case, with §2:2's clause. **Driven on both trees** by the code lane, in a test named for row T3b
  (`test_composition_the_swaps_sends.py`, on the swap's head and on `main`'s tree): an entity
  sender's work in a hub chat set to anyone looks up a memory at the entity alone; on `main` the
  look-up is offered and returns the record, the mark becomes a named set of no people and no
  groups, and the reply is refused as no person's work; from PI-b3b it is offered and returns
  nothing, its answer equal to a hub's that never held the record, the mark stays anyone, the reply
  is sent, and every input understanding and planning are given equals the never-held hub's.

ADR-0442's row A3 is not made false: its *Held where its other bounds see it* holds with the `covers`
bound among them, so row T3b is for visibility, as T5d is, and takes no record.

### 4. T4: the notice, a matter's summary and its count

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:6's own
> outcome, that a section a keeping emptied of stored records on `main`, there saying "Nothing is
> shown.", says what the store's answer gives it, the section's text for nothing found, where the
> store bound to the work's sight returns none of them.

> **Normative.** PI-b3b pins §4:1 by a test named for row T4, in which a first pass in a place set
> to anyone, recall finding only a record at the owner alone, says recall found nothing, and no
> stage says that anything was withheld.

> **Normative.** For the length of the build it is accepted, from PI-b3b and once #4182 is closed by
> a change, as ADR-0452 §2:1's and §2:2's own outcome, that where the newest version of a matter's
> summary is one the work's sight does not hold, the matter shows the newest version its sight
> holds, or no summary, with what is then pending for that sight as the story store answers it,
> where `main` renders the summary withheld; and that no stage tells the reader that a summary was
> withheld, or that a note or an episode was taken in by a version the reader's sight does not
> hold.

**ADR-0353 §8:2 is not made false.** It reads "A note never says that anything was withheld from
the pass's audience ... Where withholding alone may have emptied a section, its note says only that
nothing is shown, which stays true." From PI-b3b a stage still withholds, by the voices' keeping
over every kind and the floor keeping over the three kinds and a task block's live part (ADR-0457
§7:4), and there the note is as built. A record the bound store does not return is withheld by no
stage: the store answers as for a record never written (ADR-0383 §8:2), so §8:2 is not reached for
it.

**A matter's summary (§4:3, row T4b), graded.** *Before #4182 is mended* the route is §2:3's stop:
a full view shows notes the unheld version took in as taken in at instants after the held
version's `last_tidied`, or under a summary "written: not yet", and counts changes from the unheld
version, so a model can read that a newer summary exists, against ADR-0452 §2:2 ("so it leaves no
gap, no count") in merged code. Where no newer version than the one held exists, nothing of it
arises (*read*; #4182). *Once mended*, the work is shown the older version as the summary, with
what is then pending for its sight as the story store answers it; how that is reckoned is not this
decision's, and the newer summary's words are not shown. What stays, and what the mending does not
cure:

- a superseded summary is shown as current, and nothing says a newer one exists, where `main`'s tag
  told the model a summary was withheld (ADR-0304 §4:2, which §9 records superseded in that part);
- within T1, a reply `main` sent stating the newest summary, which its look-up returned, goes out
  stating the older one, and a call to named addresses whose row the owner lowered runs unasked
  stating it (row T5a); in a briefing with no look-up, a reply `main` sent knowing a summary was withheld goes
  out stating the older one;
- a note or a flag may be written against the older version; a flag's decision and a draft naming a
  version not held answer as never written (ADR-0452 §2:5); whether a tidy-up's draft replacing the
  older version is accepted, and what it then supersedes, was not traced.

**A matter's count of changes (row T4c).** From PI-b3b it is shown wherever `main` left it out for
something of the view kept back, counting what the sight holds; once #4182 is mended, counted from
the newest held version. A related story's member count and a held memory's evidence count records
the sight does not hold, as routes 1 and 2 of §2:2 have them; PR #4175 names both as exceptions
under ADR-0452 §6:4 and ADR-0456 §3:4. No other count was found (*read*, not exhaustive).

### 5. T5: the class, and a case of it no row names

> **Normative.** A case in which the `covers` bound leaves out a record that on `main` narrows a
> work's mark or its present privacy, so that what `main` refuses, holds back or asks about is sent
> or run unasked, and which no row of this decision or another merged decision names, is a stop for
> the lane building or reviewing PI-b3b and the coordinator's to rule; no row here is a licence for
> the class.

**Within §2:1's condition** (rows T5a to T5c; *read*; the audiences *evaluated*). On `main` a stored record that
narrows the mark of a work with a sender reaches it only by a look-up: before the cut the floor
keeping holds back what the starting privacy does not admit (ADR-0412 §3:2), and in the owner's own
chats no record the bounds hold narrows below the owner (§3). So every case found is §2:1's
condition, with §2:2's clause:

- **T5a, a call to named addresses.** The check of a send is one of two grounds on which such a
  call asks; the call's own row is the other, and where both ask the call is asked about under the
  row's reason (`AuthorizingStage._call_sent`). A call naming a recipient through a connection that
  reaches named addresses has an audience of anyone (`email_audience`), which a mark of the owner
  does not cover. What is no longer a ground for asking, from PI-b3b: the check of a send, where the
  starting privacy is anyone and nothing else narrows the mark. When the call in fact runs unasked:
  only where, besides, its row passes it. The one such kind today is `send_email`: only an email
  account's connection reaches named addresses (`ACCOUNT_KINDS`), `book_stay` goes through no
  connection and is no send, and a `send_text` is checked as a message into its place. ADR-0415
  §5:9 starts the email's row at `confirmed`, and no voice is at `confirmed` when a call is
  authorized (`Sureness`: no stored or sent level holds it), so at the rows a hub starts with the
  email is asked about on both trees; it runs unasked from PI-b3b only where the owner's command has set the email's row below `confirmed`, to a level the work's voices meet. Where the floor names the owner and another person, the mark does not
  cover anyone on either tree, and nothing moves. This needs no audience the owner set. A
  `send_text` and a ticket's text are checked against their place's audience as its kind declares
  it, the owner's, and do not move. Driven on both trees by the code lane
  (`test_composition_the_swaps_sends.py`, row T5a, the row lowered and the starting row): `main`
  asks in both; from PI-b3b the email runs unasked with the row lowered and is asked about at the
  starting row. ADR-0460's row K4, from PO-d2, is the same call where the score covers its provider
  and target.
- **T5b, the line to planning and the fixed message: no move.** ADR-0412 §4:6's line and the fixed
  "couldn't finish" message, where ADR-0317 §3:2 to §3:4 name a case, read the place's audience as
  its kind declares it (`PhasePath._covers`, `PhasePath._not_covered`), the owner's, which a mark of
  the owner covers: given and written alike on both trees. An audience the owner set is read from PO
  (ADR-0460's row K3).
- **T5c, the work's writes, and later works.** Each record the work writes at a privacy from its
  mark (`ActivationState.recorded_mark`, ADR-0438 §3:2: its episode, effects, a task it spawns, a
  request, a story it starts or links, a note, a ticketed change) is written at a privacy the
  record left out did not narrow. It holds no text of that record; what the four merged routes put
  into the work's reply is written into its episode at that wider privacy, where `main` wrote it at
  the narrowed mark, so a later work in a place set to anyone, or one that starts from such a
  record (a task's firing from its instruction's score, an approve's work from its request's,
  ADR-0449 §8's note), may be shown it; such a work's own replies go to audiences of the owner on
  both trees, and a call it makes to named addresses is no longer asked about on the mark's ground,
  running unasked where its row was lowered, as in row T5a. Routes 1 and 2 end
  before any deploy, so by then no new write carries them; what earlier writes hold stays as
  written. Routes 3 and 4 end, as clauses of the build, at the latest with the last lane; what
  follows them at a deploy is not ruled here.

**Not a send** (rows T5d and T5e; *read*, not driven):

- **T5d, the person block in a place set to anyone.** ADR-0454's row W3 has an owner's work there
  shown, from PI-b2, the profile's parts that cover its starting privacy, the narrower ones left out
  by §2:2's start test and rendered said nothing of (ADR-0454 §4:1). From PI-b3b the `covers` bound
  leaves those parts out of the sight, and each renders as not set (ADR-0454 §4:2). Within those
  merged clauses, as ADR-0457's row Y4 is for a default chat with providers.
- **T5e, a task's times in a place set to anyone.** Where the zone's part is narrower than anyone,
  a listing's times name the zone on `main` and are shown as bare local times from PI-b3b, ADR-0457
  §5:5's own outcome by its condition; ADR-0457's row Y1 names only a default chat with providers.

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:3's and
> §6:6's own outcome, that a task's firing, on its first pass and on every pass where understanding's
> ask does not answer, is shown no start line, no run time and no episode link for a lineage step,
> and no link to its parent's or a waited-on task's episode, where its sight does not hold the
> episode or the task concerned; and no start line where the starting activation is still running
> or the memory store cannot be read.

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:3's and
> §6:6's own outcome, that a hub chat's window message, an approval's context and the older history
> carry no label and no link for an episode the memory store bound to the work's sight does not
> return, and that a later work is then offered no label by which to continue a story through it.

**T6, a task's firing** (*read* at `9e4b4054f`; not driven). The firing's sight carries the `covers`
bound of its starting privacy, its task's instruction's (ADR-0420 §6:2); its lineage, its parent and
its waited-on tasks are read through the plan and memory stores bound to that sight (`Engine._lineage`,
and again at a re-run's start after the ask, `_TaskPass.lineage_again`). Where a lineage task, or a
lineage, parent or waited-on episode, does not cover the task's privacy: the start line is left
out where the starting activation's episode is not returned (`lineage_steps`), where `main` gave it
or said "Start: an activation whose episode is not to be read". The start line is also left out
where the starting activation is still running, its open episode being dropped
(`without_open_episodes`), and where the memory store cannot be read; in both `main` said its
episode was not to be read; an ancestor step whose run's episode
is not returned is told without its run's start time and episode link; a lineage task not returned
is not a step; and the parent's and waited-on tasks' episodes are not linked. Known cases, not
exhaustive: a task set at anyone from a place set to anyone whose lineage began in the owner's
sensitive chat, on every pass where its ask does not answer, an assistant-set task's on every pass,
its work having no ask. A person's task at that person alone leaves out nothing the person's bounds
hold, so nothing moves there. Only narrows what is shown.

**T7, a link to an episode the sight does not hold** (*read* at `9e4b4054f`; not driven). A hub
chat's window message is linked to the activation that took it in or wrote it, and named by its
episode's label, only where the memory store bound to the work's sight returns that episode
(`chat._held_links`; a failed read links nothing); an approval's context only where the approve's
work's sight holds the asking episode (`Engine._approval_link`); an older-history message only where
the bound store returned its episode (`EpisodeLookUpReads._medium`). `main` kept every link its
bookkeeping and effect records gave. The condition is any label or link to an episode the bound
store does not return; the routes known, not exhaustive, are those three and the line's window's
card linked to its asking episode, mended at `c15878c5d` by leaving out the card itself (row T7b).
**What reads the link**: understanding gives a linked message
its episode's identifier, so the episode window's record of the same exchange is rendered with it
under its label (ADR-0276 §3; `understanding._ChannelItem`), and a label so shown is what a work
cites to continue a story through that exchange, which the links stage then joins; planning renders
the message's episode label. No flag was found reading it (*read*, not exhaustive). **What
follows**: a later work in a chat set to anyone is offered no label for an earlier turn whose episode
is the owner's alone, so it continues no story by it, where `main` linked an episode it was not shown
(the code lane's `test_composition_audience_decides::test_a_request_continuing_a_story_is_not_shown_its_more_private_part_unasked`,
its expectation inverted). **The same branch** drops a link to an episode never written, and to one
not live or expired, which `get_many` does not return either way; an open episode is returned where
the sight holds it and linked as on `main`. Only narrows what is shown.

**T7b, a card whose asking episode the sight does not hold** (*read* at `c15878c5d`; *driven* by
the code lane's pin, `test_the_swap_card_links`, at that head, and by this decision's lane against
the `src` of `9e4b4054f` and of `main`). A card is its asking activation's message, recorded by
that episode's call entry (ADR-0361 §4:3), and shows what its request does not record. From PI-b3b
`TelegramCards.on_line` shows a card in the line work's window, and links it, only where the memory
store bound to the work's sight returns its asking activation's episode with its processing record,
whether the words are this process's own or read from the entry; where the read fails, no card is
shown. **On `main`, driven** (the pin from `c15878c5d` and from `0bb8090a2` run against `main`'s
`src` in a `git archive` copy, three of its cases failing; the code lane's account by stage, in the
pin's docstring at `0bb8090a2`, agrees): with the asking episode never written, the card this
process posted is shown, in planning's place window and to understanding, and after a restart it is
not shown; with the asking episode at the owner alone, on both paths, the card is shown to
understanding and not in planning's place window, the reader's unbound refresh having filled the
words' cache before a restart's window. On the head before the mending, the card this process
posted was shown and linked on both paths. So **the card itself is not in the line work's window**
where its asking episode is not returned, where `main` showed it to understanding, and in the
cached never-written case to planning too. **Unchanged, driven on both trees**: an ordinary card,
on the owner's own line at the owner alone, the asking work still open or ended, cached or after a
restart, is shown to planning, linked to the asking work by its label, and to understanding, on
both; and with the line's carrier and a provider linked, such a card is left out, as ADR-0455's
row X2 and ADR-0449 §8 already have it, which takes no new row. Known cases, not exhaustive: an
episode narrowed after the ask; one never written; one expired; one open at a score the sight does
not hold. It only narrows what is shown, as ADR-0420 §6:3's and §6:6's own outcome. **ADR-0442
§12:1** has the cards "shown as built (`TelegramCards.on_line`)", and `on_line`'s documented meaning,
the same on `main` since before ADR-0442 was written, already says that "a request, or the episode its
card's words are read from, that the sight does not see is no card here (§8:3)"; the code did not
meet those words for a card whose words were cached. The mending makes the code meet what §12:1
adopted, so §12:1 is not made false and takes no record (as the code lane reads it). **Unchanged**: the tap, the approvals panel, which lists and taps every request by the
owner's sight, and the card as posted in the chat.

**T8 and T9, after the ask** (*read* at `9e4b4054f`; not driven). Row X6 of ADR-0455 has the
windows read again "bounded to what the first reads could have held", fewer than a window's size
where records arrived since. Two further narrowings arise, neither of them X6's words:

- **T8.** The second read of a channel window admits nothing past the input's last position, on the
  hub chat as on the line, so a hub's line, a line message or a card written between the input and
  the first read, which the first read held, is not in it. ADR-0455 §5:2 admits "nothing written,
  frozen, ended or asked after its first read"; reading less is within its bound. It needs a row of
  its own, only narrowing.
- **T9.** A task's firing whose input and window were told with no zone named stays so after the
  ask: the input is not read again, and its window is read again in the zone the push gave it,
  though the re-run's sight then holds the part. Neither X6 nor ADR-0455 §5:2 speaks of naming; it is
  ADR-0457 §5:5's rendering at the firing's admission carried past the ask. A row of its own, only
  narrowing.

### 6. What the coordinator owes

Duties, not rules:

- **Told to the owner**, as outcomes they can overrule: row T1 with §2:2's clause, its four known
  routes and #4179; row T2, that it cannot occur; row T3b, an entity
  sender's reply sent after a look-up returns less, driven on both trees; rows T4, T4b graded as §4's note grades it (a
  superseded summary shown as current, within T1 a reply stating it, and a call to named addresses
  whose row the owner lowered run unasked stating it), T4c, T5a (the check of a send no longer a
  ground for asking; the email unasked only where its row was lowered), T5d and T5e; that under the audiences the check of a send reads,
  no reply or card `main` holds back goes out on T1's ground; with ADR-0455's row X14, ADR-0457's row Y12, and that what the routes put into a sent reply
  is written into its work's episode at the wider privacy (T5c).
- **Rows T6 to T9, T7b among them**, with T7's story continued by no label; and that ADR-0455's row X14
  remains told as not driven: the code lane attempted it, did not drive it, and reads it as unable to
  occur on today's routes, which is read and not established.
- **Before PI-b3b merges**: #4182 closed by a change in the story store, dispatched as its own lane
  (§1:4).
- **Before any deploy**: row T1 re-checked once ADR-0452 §6:1 and ADR-0456 §3:1 have ended, so that
  T1's reply carries neither; #4179 fixed or ruled with #4145; and what routes 3 and 4 leave in
  writes made before then.
- **Points for PI-b3b's brief**, not rules: each row of §7 pinned by a test named for it, T1 to T4
  as §2:4, §3:2, §3:4 and §4:2 have them, §2:4's second test for row T5a among them (a
  `send_email` driven with the email's row lowered by the owner's command, asked about on `main` and
  run unasked from PI-b3b, so the difference is visible; and one case at the starting row, asked
  about on both trees), which the code lane's T1 pin at the audiences a hub starts with does not
  cover; no pin is owed for a place whose audience the
  owner set, which `main`'s check does not read; that its pull request names §2:2's four routes as
  routes T1 leaves.
- **What PO-d2's brief re-checks**, against ADR-0460 as merged: rows T1, T3b and T5a, the check of
  a send read from the score in place of the mark, which never takes in the record left out
  (ADR-0438 §2:2); that from PO-d2 an audience the owner set is read (ADR-0460's row K2), so a reply
  of T1's condition into a place whose audience the owner set wider is checked on that score; that
  ADR-0460's row K3 is the case row T5b finds no move for before PO-d2; and that row T5a, with the
  email's row lowered, meets ADR-0460's row K4.

### 7. What changes against `main`

Each row is a case where what a model is shown, what a work does or writes, or what a person is
told, changes as PI-b3b lands, or does not though a reader might expect it to, in production
composition with one person admitted, against `main` at `687427076`. Marked with one of: *a send
`main` holds back goes out*; *only narrows what is shown*; *something is now shown that was not*;
*a work writes otherwise*; *no change against `main`*. "Listed" says whether a merged row lists it.

| Row | Case | `main` | From PI-b3b | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T1 | A work with a sender, before the ask answers, looks up a record left out (an owner's work in a place whose starting viewers the owner set to anyone or to name another person; a task's firing with a person author; not exhaustive), and its reply and card into places whose audience, as their kind declares it, is the owner's | Returned and shown; the mark narrowed to the owner, which covers those audiences: the reply and card sent | Not returned; the mark not narrowed; the reply and card sent, written without the record, holding no text, count, label or name of it save what §2:2's four routes give | Only narrows what is shown: no reply or card `main` holds back goes out | §2; ADR-0420 §6:3; ADR-0442 §6:1 | ADR-0442's row B2 names the read | Read; the audiences evaluated; the code lane reports it driven on both trees |
| T2 | A first pass in the owner's own chats, and a stored record at privacy no one or naming no person | Not held by the bounds: not shown | The same | No change against `main`: cannot occur | §3:1; ADR-0420 §6:7; ADR-0442's row A4 | No | Evaluated; the code lane reports it driven |
| T3 | A default-chat work with providers, and a record naming the owner and not every provider (at the owner and another person; not exhaustive) | Shown; the mark not narrowed | Not shown | Only narrows what is shown | §3:3; ADR-0420 §6:3 | ADR-0442's B1 and ADR-0457's Y3 for their cases; no row for this one | Evaluated |
| T3b | A work whose sender is identified as an entity, its starting privacy naming more than that entity (a new conversation at anyone; not exhaustive), and a record naming the entity that does not cover that privacy (at the entity alone) | Held (ADR-0442's A3); kept back from every run by the floor keeping; returned by a look-up, narrowing the mark to no one, the reply not sent | Not held: not shown, not returned; the reply sent | Only narrows what is shown, save a look-up's: there a send `main` holds back goes out | §3's note; §2:1; ADR-0420 §6:3; ADR-0442's A3 | ADR-0442's A3, by its *other bounds* | Holding evaluated; the code lane drives it at anyone; the look-up's send driven on both trees by the code lane |
| T4 | A section a keeping emptied of stored records, in a work whose starting privacy is wider than they (a place set to anyone before the ask answers; not exhaustive) | "Nothing is shown." | The section's text for nothing found | Only narrows what is shown: no trace of a record left out | §4:1; ADR-0420 §6:6; ADR-0383 §8:2 | No | Read; the code lane reports it driven |
| T4b | A matter whose summary's newest version the `covers` bound leaves out | Rendered withheld, the reader told so; within T1, the newest returned by the look-up | Until #4182 is mended, a stop (§2:3); then the newest version the sight holds, older, or none, with what is then pending for that sight as the story store answers it; no one told a summary was withheld or a note taken in by a version not held | Something is now shown that was not: a superseded summary as current; within T1, a reply states it, and a call to named addresses run unasked (row T5a) may | §4:3; ADR-0452 §2:1, §2:2; ADR-0304 §4:2 as §9 records it | ADR-0452's first row of §9, from PI-a, for the newest held | Read, not driven |
| T4c | A matter's count of changes where `main`'s keeping kept back something of its view | Not shown | Shown, counting what the sight holds | Something is now shown that was not | §4's note; ADR-0452 §6:2 | No | Read |
| T5a | Within T1, the starting privacy anyone and nothing else narrowing the mark: a call naming a recipient through a connection that reaches named addresses (`send_email` alone today), its audience anyone | Asked about: beyond a mark of the owner, and on its row where the row asks | The check of a send no longer a ground: asked about on its row where the row asks, as at the starting row (ADR-0415 §5:9); run unasked where the owner's command lowered the row to a level the work's voices meet | At the starting rows, no change against `main`; where the row was lowered, a send `main` holds back goes out | §2:1; §5; `email_audience`; ADR-0415 §5:9 | No | Read; the check evaluated; the code lane reports both cases driven on both trees |
| T5b | Within T1: ADR-0412 §4:6's line, and, where ADR-0317 §3:2 to §3:4 name a case, the fixed message, for a place whose audience, as its kind declares it, is the owner's | Line not given; message written: a mark of the owner covers the owner | The same | No change against `main` | §5; ADR-0317 §3 | ADR-0460's draft K3 for PO-d2 | Read; the check evaluated |
| T5c | Within T1: the work's writes, and a work starting from one or shown it later | Written at a privacy the record narrowed | Written wider, holding no text of the record and what §2:2's routes put into the reply; a later work's call to named addresses is no longer asked about on the mark's ground, as in T5a | A work writes otherwise; a later call whose row was lowered may run unasked | §2:1; §5; ADR-0438 §3:2 | No | Read, not driven |
| T5d | An owner's work in a place set to anyone, and a profile part narrower than anyone | Left out by the start test, rendered said nothing of | Not held, rendered not set | Only narrows what is shown; a set field said to be not set | ADR-0454's W3, §4:1, §4:2 | ADR-0454's W3 for the start test; ADR-0457's Y4 for a default chat | Read, not driven |
| T5e | An owner's work in a place set to anyone, the zone's part narrower than anyone, and a task's times | The zone named | Bare local times in the person's zone | Only narrows what is shown | ADR-0457 §5:5 | ADR-0457's Y1 for a default chat | Read, not driven |
| T6 | A task's firing, before the ask answers, and a lineage task, or a lineage, parent or waited-on episode, that does not cover its task's privacy (a task set at anyone whose lineage began in a sensitive chat; not exhaustive); and, for the start line alone, a starting activation still running or a memory store that cannot be read | Shown: the start line, each step's run time and episode link, the parent's and waited-on episodes linked | Left out: no start line, a step without its run time and link, no such links | Only narrows what is shown | §5:2; ADR-0420 §6:3, §6:6 | No | Read; the code lane reports its pin |
| T7 | A hub chat's window message, an approval's context or an older-history message linked to an episode the memory store bound to the work's sight does not return (a later turn in a chat set to anyone, its earlier turn's episode the owner's alone; an episode never written or not live; the line's card linked to its asking episode (row T7b); not exhaustive) | Linked and labelled; a later work may continue a story by it | No link and no label; no story continued by it | Only narrows what is shown | §5:3; ADR-0420 §6:6, §6:12 | No | Read; the code lane reports its pins and the story case driven |
| T7b | A card in the line work's window whose asking activation's episode the memory store bound to the work's sight does not return (an episode narrowed after the ask, never written, expired, or open at a score the sight does not hold; not exhaustive) | Never written: the card this process posted shown, in planning's place window and to understanding; after a restart not shown. At the owner alone, both paths: shown to understanding, not in planning's place window | Not shown and not linked, whoever's words; a failed read shows no card | Only narrows what is shown; the tap, the panel and the card in the chat unchanged | §5's note on T7b; ADR-0420 §6:3, §6:6; ADR-0442 §12:1 | No | Driven: the pin `test_the_swap_card_links` passes at `c15878c5d` and fails three of six on `main`'s and `9e4b4054f`'s `src`; the stages as the code lane drove them on `main`; an ordinary card driven alike on both trees |
| T8 | After understanding's ask, the second read of a channel window, and a hub's line, a line message or a card written between the input and the first read | Shown whole, the keeping's bound no one | Not in the second read, which admits nothing past the input's last position | Only narrows what is shown | §5's note on T8 and T9; ADR-0455 §5:2 | No: X6 names records arriving since the first read | Read |
| T9 | A task's firing whose input and window were told with no zone named (ADR-0457 §5:5), after understanding's ask answers | The zone named | Still no zone named, the input and the re-read window told as on the first pass, though the re-run's sight holds the part | Only narrows what is shown | §5's note on T8 and T9; ADR-0457 §5:5 | No: X6 speaks of what is read again, not of naming | Read |

**Changes that move nothing shown:** the older history's word that more is older, over what the
sight holds; the empty-section notes still given by a stage's keeping.

### 8. What ends when

| Point | Ends |
| --- | --- |
| §1:4 | When #4182 is closed by a change |
| §2:1 and row T1, and rows T5a to T5c | Never by a lane of the build: ADR-0420 §6:3's own outcome; the owner may overrule it (§10) |
| §2:2's four routes | Each as its own clause ends: ADR-0456 §3:3 and ADR-0452 §6:3 before any deploy; ADR-0457 §4:7 and ADR-0452 §4:6 as ADR-0457 §11 and ADR-0452 §4:4 have them; ADR-0457 §5:3 to §5:5 as ADR-0457 §11 has them |
| §3 and rows T2, T3, T3b | Row T2 never arises; rows T3 and T3b with ADR-0420 §6:3, never by a lane of the build |
| §4:1, §4:2 and rows T4, T4c | Never by a lane of the build: ADR-0420 §6:6's own outcome |
| §4:3, row T4b and §9's record on ADR-0304 §4:2 | With ADR-0452 §2:1, at the latest the last lane |
| Rows T5d, T5e | As ADR-0457 §11 has rows Y4 and Y1 |
| §5:2, §5:3 and rows T6, T7, T7b | Never by a lane of the build: ADR-0420 §6:3's and §6:6's own outcome |
| Rows T8, T9 | With ADR-0455 §5:2 and ADR-0457 §5:5, at the latest the last lane |
| §9:2 | With ADR-0457 §7:4, at the latest the last lane |
| §5:1 | With PI-b3b's merge and review, and at the latest the last lane |

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0304 and ADR-0457 and in a dated header note on each, and its amendment in a dated header note
> on ADR-0457, atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies;
> the changes take effect on this ADR's ratification.

> **Normative.** PI-b3b pins ADR-0457 §7:4, in place of the test §7:5 names, by a test that
> `listings_scored` hands on the live part of a listing and a stop's account where production
> computes it, and by the planning stage's test that a stop's account below a work's floor is kept
> back as nothing set up; and the case §7:5 describes, a work with no sender shown a stop's account
> whose running or starting activation is below its floor, is recorded as one no route reaches
> today, which the floor keeping §7:4 keeps still guards.

**Why §9:2.** ADR-0457 §7:5 asks for "a test in which a work with no sender stops a running work and
is not shown its account where an activation running from that work's tasks is below its floor". No
production route gives a work with no sender such an account (*read*, at both trees; not exhaustive):
a stop's account of what is still live is given only to a viewer whose input's author is
established (`Matters.still_live`, `_viewer_person`: "none where its author is not set"), and an
approve's work's input has none, so it carries no account; an assistant-set task's firing has no
author either, and is shown no running work (`sees_running`); a person's task's firing carries that
person's authority in advance and is a work with a sender (`has_a_sender`), so no fetch floor holds
its fetches; an event's work carries no authority, and no stop is offered to it. The code lane
found the same in building the test (PR #4175's body), and pins §7:4 by the two tests on its
branch (`test_listing_people`'s test for ADR-0457 §7:4, `test_planning_floor`'s for a stop's set-up
below the floor). §7:4 stands: the keeping stays over a task
block's live part, which the two tests pin at the unit that computes it and at the stage that keeps
it; row Y11 is then an outcome no route reaches today, guarded by that keeping. ADR-0457 §7:5's test
is superseded in that part, and §7's note, which has an approve's work's stop's account held to its
floor on `main`, and row Y11's example, an approve's work's stop, are amended.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0304 §4:2, in *and the reader is told that a summary was withheld* | **Partially superseded** for the length of the build, for a summary version the reader's bound story store does not hold: answered as never written, so no stage withholds it and none tells the reader of it | §4:3 |
| ADR-0420 §6:3, §6:6; ADR-0442 §6:1 and its row B2; ADR-0414 §8:3 | Applied | §2 |
| ADR-0456 §3:1; ADR-0452 §6:1, §4:6; ADR-0457 §4:7, §5:3 to §5:5; ADR-0369 §10:6 | Read: §2:2's four routes, each as merged, none widened; nothing further set aside | §2:2 |
| ADR-0452 §2:1, §2:2, §2:5 | Applied once #4182 is mended; contradicted in merged code until then | §1:4, §4:3 |
| ADR-0353 §8:2; ADR-0383 §8:2 | Read: §8:2 not reached for a record a bound store leaves out | §4 |
| ADR-0454's row W3, §4:1, §4:2; ADR-0457's rows Y1, Y4, §5:5; ADR-0317 §3 | Read: rows T5b, T5d, T5e within them | §5 |
| ADR-0457 §7:5 | **Partially superseded** for the length of the build, for PI-b3b: its test replaced by the two §9:2 names, the case recorded as reached by no route today | §9:2 |
| ADR-0457 §7's note on §7:4, in *an approve's work carries its tapper's authority now and is a work with no sender, so its stop's account was held to its floor on `main`*; §9's row Y11, its example *an approve's work's stop* | **Amended**: an approve's work is shown no stop's account; row Y11 is an outcome no route reaches today, which the keeping guards | §9:2 |
| ADR-0460's rows K1 to K4 | Read: none is a row of this decision's; PO-d2's brief re-checks rows T1, T3b, T5a and T5b against them | §6 |

**Why a record on ADR-0304 §4:2, and none elsewhere.** ADR-0082 §1's test, clause by clause:

- ADR-0304 §4:2 reads "Where a summary may not be shown to a reader, none of it is shown, and the
  reader is told that a summary was withheld", and ADR-0394 §5's table, unmarked, has "ADR-0304 §4:2
  stands". A summary version a bound story store's sight does not hold is answered as never written
  (ADR-0452 §2:1, §2:2; ADR-0383 §8:2), and ADR-0420 §6:6 leaves no trace of it, so no stage tells
  the reader of it: a reader holding §4:2 alone would expect the tag. No merged record on ADR-0304
  says so; ADR-0452 records none, though the case is reached from PI-a by a version's own stamps.
  So the status line takes a partial supersession in that limb, for such a version alone. §4:2
  stands where a stage withholds a version the store returns, by the voices' keeping or the
  posture. ADR-0394's table describes its own change, and the record on ADR-0304's own status line
  is where a reader of §4:2 looks; it takes none.
- ADR-0442's row B2 reads the read, and its mark stays true. ADR-0455's note on row X14, its
  Consequences, ADR-0457 §9 and §13, ADR-0449's Consequences and ADR-0451's row V11 claim no row is
  the only send of PI-b3b. ADR-0449's "no pass is shown what `main` keeps from it" stays true of row
  T4b: the older version is not one `main` kept back. ADR-0452 §2:2 is a marked clause the merged
  code contradicts, mended by #4182 before PI-b3b merges (§1:4); it is not set aside.

**What was searched**: ADR-0420 §4, §6, §7; ADR-0442 §6, §14; ADR-0449 §4, §5, §8, §9 and
Consequences; ADR-0452 §2, §4, §6, §9; ADR-0454 §4, §7; ADR-0455 §6, §7, §9 and Consequences;
ADR-0456 §3; ADR-0457 §4, §5, §8, §9, §11 and Consequences; ADR-0451's row V11; ADR-0304 §4 and
every record on it; ADR-0394 §2, §5; ADR-0353 §8; ADR-0317 §3; ADR-0412 §3, §4; ADR-0414 §8, §9;
ADR-0369 §10; ADR-0438 §2, §3.

### 10. What this decision leaves to others

- **The coordinator**: §6's duties, and #4182's lane.
- **PI-b3b's change**: every name, module and test, and §7's rows pinned by name.
- **#4182**, a change in the story store before PI-b3b merges (§1:4): what a bound store gives as
  pending on a story whose newest version its sight does not hold; how it is reckoned for a reader
  is not this decision's. On `main` it is reached only where a sight
  does not hold the newest version by its stamps (a version at privacy no one after ADR-0448 §3:1's
  fault, or another person's); from PI-b3b wherever the `covers` bound leaves the newest out.
- **#4179**, owed a fix or a ruling before any deploy, with #4145: a held story with a story member
  the sight does not hold makes `_related` raise `StoryStoreError`, so the matters come back
  unreadable and a `read_matter` look-up answers that the records could not be read. As to what it
  tells, that the read failed, it tells less than a member entry ADR-0452 §6:1 accepts would, and
  is within that set-aside; as to what it does, it is a fault, a read failing where `main` showed
  the record. From PI-b3b the `covers` bound leaves more stories out, so it can be reached in a
  place set to anyone and a default chat with providers, where `main`'s sight held the member;
  whether production reaches it is not established (ADR-0449 §8's list narrows every story holding
  a story a write narrows).
- **ADR-0460's lane and PO-d2's brief**: §6's re-checks.
- **The owner**, through the coordinator: the rows §6 names, as outcomes they can overrule.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 11. Whose each point is

**Every rule is the coordinator's ruling**:

- Of 2026-12-15, given with this decision's brief as hypotheses and checked by its lane against the
  merged text and both trees: T1 (§2:1), T4 (§4:1), T5's rule (§5:1) and T6 (§6).
- Of 2026-12-15, given anew after the lane stopped on them: T1's clause on what the reply can hold
  (§2:2, §2:3), the lane having found the set-asides' routes into the reply; and T2 and T3 (§3), the
  lane having found T2's `main` column wrong on `core`.
- Of 2026-12-15, with the lane's findings: row T4b, rows T5a to T5d and §6's points on ADR-0460's
  draft K3 and on `check_privacy`.
- Of 2026-12-16, on a pre-review of the draft: #4182 a defect to mend before PI-b3b merges, not a
  row and not a set-aside (§1:4, §4:3); the record on ADR-0304 §4:2 where no merged record covered
  it (§9); the zone as a fourth merged route, and §2:2 in ADR-0420 §6:6's terms (§2:2); #4179 within
  ADR-0452 §6:1 as to what it tells (§10); T4b graded (§4's note, §6); rows T4c and T5e; T5b's
  condition; and T5c's account of what the routes leave in a work's writes.
- Of 2026-12-16, on the code lane's driving of row T1: T1 restated by the audience the check of a
  send reads (§2:1, §2's note), row T5a's test (§2:4), and T5b found to move nothing (§5), the lane
  having established the audiences on `main`'s code and `core`; and, on a further precision, T5a
  stated by its full condition, the email's own row still asking at the rows a hub starts with
  (§5, §2:4, §6), verified by the lane on `AuthorizingStage._call_sent` and the starting tables.
- Of 2026-12-16, on the pre-review of the code lane's tests: row T3b, given as only narrowing what
  is shown, the lane finding a look-up's send within §2:1 beside it (§3's note); and the code lane's
  mendings of a window message's link and a task's firing's zone named in §2:3.
- Of 2026-12-17, on the code lane's report: row T3b's look-up case accepted as driven; rows T6 and
  T7 (§5:2, §5:3), as hypotheses the lane verified on the swap's head; ADR-0457 §7:5 superseded in
  part and its note and row Y11 amended (§9:2), as a hypothesis the lane verified; row X14 left as
  merged and told as not driven (§6).
- Of 2026-12-17, on an independent second read of the swap's fixes: the line's card as a route of
  T7 and §2:3's stop; the firing's zone kept as ADR-0457 §5:5 by its words; T6's start line widened;
  rows T8 and T9 after the ask.
- Of 2026-12-17, on the code lane's mending of the card route: row T7b, the card itself left out
  where its asking episode is not returned, and §2:3's note with no known route left a stop.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; the conditions and known cases; §7's rows and marks; §8's endings; and §9's account of
why each record is owed or not.

### 12. What was got wrong

- **T1's send was first read, not driven.** The draft, and the pre-review of it, read from the code
  that on `main` the record left out narrows the mark so that the reply and card are refused, and
  recorded a reply and card `main` holds back going out. The code lane then drove T1 through the
  production root on both trees and found the reply sent on both. Driving was right: the check of a
  send reads each place's audience as its kind declares it, the owner's for every place a person's
  work replies into, and a mark the record narrows to the owner still covers it (the Context, *The
  audience the check reads*, read and evaluated). What driving changed: row T1 is marked only
  narrowing what is shown; the one send that can move is a call to named addresses (row T5a), and
  only where the owner lowered its row, since its own row still asks as the hub starts it (a
  further precision, from the coordinator, verified on the code); §2:4 adds its test; row T5b moves nothing; and T4b's and §6's grading follow.
- **T2's `main` column**, in the code lane's list, had `main` showing a record its bounds do not
  hold (§3's note).
- **Row T3b was ruled to the code lane as "no change against `main`"**, which holds against `main`
  before PI-a and not against `main` as it stands since PI-a's row A3; and the draft's claim that no
  reply `main` holds back goes out on T1's ground held for an owner's work alone, an entity
  sender's look-up being the exception found (§3's note on T3b). That exception was first
  evaluated on `core` and not driven; the code lane then drove it on both trees, and the result
  agreed.
- **Row T7b's `main` column was first read, not driven**: it said a card read after a restart was
  already left out where the bound store did not return its episode, and rested §12:1's standing on
  that. Driven, at the owner alone such a card was shown to understanding on both paths, though
  not in planning's place window, and only one whose asking episode was never written stayed
  hidden after a restart; §12:1 stands instead
  on `on_line`'s documented meaning (§5's note on T7b).
- **ADR-0457 §7:5 named a test no route can build**, and §7's note and row Y11 an approve's work's
  stop's account that no production route gives; the code lane found it in building the test
  (§9:2).

## Consequences

- PI-b3b can be briefed against merged text for every outcome its worker listed, each pinned by a
  named test, and merges after #4182's change.
- **What a person would see**, were `main` deployed between PI-b3b's merge and the end of ADR-0452
  §6:1 and ADR-0456 §3:1 (it is not, ADR-0417 §9:5): in a place whose starting viewers the owner set to
  anyone, a reply written without something private a look-up found on `main`, which may carry a
  held memory's count or a held story's member count that takes it in, or an older summary of a
  matter stated as current, sent as on `main`; an email `main` would have asked about sent unasked, where the owner lowered the email's row; and a briefing there that says the owner has not set a field the owner
  set, beside task times with no zone named; a scheduled task that tells less of how its lineage
  began; and a later turn there that cannot continue a story through an earlier private turn.
- **Revisit** if a route is found by which more of a record left out reaches a sent reply (§2:3),
  if #4179 is found reached in production, or if the owner overrules a row.

## Alternatives considered

- **T1's send held until ADR-0452 §6:1 and ADR-0456 §3:1 end, put to the owner as a bar on the
  build.** Nothing is deployed before they end (ADR-0452 §6:3, ADR-0456 §3:3), so it bars nothing a
  person would see; the coordinator re-checks T1 before any deploy instead (§6).
- **A further set-aside of ADR-0420 §6:6 and ADR-0369 §10:6, for T1's reply or for #4182's route.**
  ADR-0369 §10:6 rests on an owner's sentence (ADR-0369's Authorization); the four merged routes
  reach every route found but #4182's, which contradicts ADR-0452 §2:2 in merged code and is mended
  instead (§1:4).
- **T4b accepted as ADR-0452 §2:1's outcome as the store now reads it.** The store's pending read
  leaves a gap and a count ADR-0452 §2:2 does not allow; the row is stated as it stands once mended.
- **ADR-0304 §4:2 read as not reached, with no record.** Its words, "the reader is told that a
  summary was withheld", are what `main` renders and what a reader expects; no merged record says a
  version not held is outside them.
- **T2 recorded as the code lane's list had it.** Its `main` column does not hold (§3's note); a
  row recording a send that cannot occur would pin a test of nothing.
- **Rows T5a to T5c as rules of their own.** Each follows from the same mark §2:1 reads.
