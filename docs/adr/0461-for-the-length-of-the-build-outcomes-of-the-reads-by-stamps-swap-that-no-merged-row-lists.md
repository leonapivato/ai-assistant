# 461. For the length of the build, outcomes of the reads-by-stamps swap that no merged row lists

- Status: Proposed
- Date: 2026-12-15
- Scope: lane PI-b3b, the swap (ADR-0455 §2:3; ADR-0457), and outcomes of its change against
  `main` that no row of ADR-0442 §14, ADR-0449 §9, ADR-0452 §9, ADR-0454 §7, ADR-0455 §9 or ADR-0457
  §9 names, holding for the length of the build alone, each point until the moment §8 names for
  it. It states its status and scope (§1); a send after a look-up returns less (§2); a first pass
  in the owner's own chats (§3); the notice and a matter's summary (§4); the class, and how a case
  of it no row names is read (§5); what the coordinator owes (§6); what changes against `main`
  (§7); what ends when (§8); earlier decisions (§9); what it leaves (§10); and whose each point is
  (§11).
- Authorization: the coordinator's rulings of 2026-12-15, given to the lane that wrote this
  decision, which the coordinator assigned 0461: six with its brief, two of them given anew after
  that lane stopped on them, and the rest confirmed with the lane's findings (§11). The work is
  owner-directed and under no milestone, by the owner's direction of 2026-12-06 that the one build
  needs none. No owner sentence is quoted here and none was asked: **every rule below is the
  coordinator's ruling, and every wording this decision's own** (§11).
- **A decision only.** It changes no Protocol member, type, field, store, stored shape, wire frame
  or code, sets aside no merged clause and amends no text: it records outcomes of PI-b3b that move
  against `main` with no merged row, each as the merged clause it follows from has it, so that the
  lane building PI-b3b may pin each by a named test (§9).

## Context

ADR-0457 §9 records what PI-b3b changes that the earlier rows do not name. The worker building
PI-b3b (draft PR #4175) stopped on further cases no merged row names and listed them; two were a
reply and a card that `main` refuses and the swap sends. ADR-0457 §13:1 and the like clauses of
ADR-0442, ADR-0449, ADR-0452, ADR-0454 and ADR-0455 bar citing them for a case their rows do not
name, and a code lane may not settle such a case. The coordinator gave six rulings, T1 to T6, as
hypotheses; the lane writing this decision checked each against the merged text and the code of
both trees, found two that did not hold, stopped on them, and was given its readings back as
rulings (§11).

**As read**, on `main` at `3815572e6` and on the swap's branch, PR #4175's head, at
`ae02d918c`, which is not merged and is read here only for what it would do: a rebase of
`59ffb0944`, the head the worker's list was made on, with every commit unchanged (*read*, `git
range-diff`). Each fact is marked *read* (from the text or the code), *evaluated* (by running
`core`'s functions), or *not driven* (no run through the engine or the composition root
establishes it).

- **The send on `main`.** A fetch in a work with a sender is never kept back by the cut or the
  floor (`kept_back`: a block a fetch returned is not); only a work with no sender's fetches are
  held to its floor (`fetch_kept_back`). What a run is shown meets the work's mark
  (`ActivationState.mark`), and the check of a send reads that mark: a reply into a place whose
  audience the mark does not take in is not sent, a call that sends is asked about as beyond the
  mark (`send_outcome`; `AuthorizingStage._call_send`, `_message_sent` and `_ticket_text_sent`),
  and a card is held off the line's chat (`card_outcome`, `OFF_THE_LINE`). *Read.*
- **The swap.** A work's sight carries a `covers` bound made from `ActivationState.cut_privacy`,
  the starting privacy met with each join's, and none once understanding's ask has answered
  (`ActivationState._see`, `ActivationState.asked_narrower`); every store a look-up reads is bound to that sight,
  so a record whose privacy does not cover the bound is not returned, and the floor keeping's
  people limb and fetch floor are removed over what a bound store returns (ADR-0449 §5:2). *Read.*
- **What a work holding a record gives of one it does not hold.** A held memory gives its supports
  and track record entries whole, and planning renders values computed from them: "N for, M
  against, over K episodes, latest" an instant, the track record's counts, where a statement was
  said ("said elsewhere at" an instant for an episode not held) and the holders of its supports
  (`_Request._memory_judged`, `_Request._memory_holders` in `orchestration/planning.py`; ADR-0456
  §3:1). A held story gives its member entries whole: a related story's member count ("with N
  members", `_member_count`), a member count that fell (`_Request._notes_changed`) and
  `merged_into`'s label (ADR-0452 §6:1). A request's or a spawn's write through the writing sight's
  plan store answers `ALREADY_DONE`, an equal request waiting, or a pending or chain limit, over
  records the work's sight does not hold (ADR-0457 §4:7; ADR-0452 §4:6). *Read*, on both trees.
- **An owner's sight.** A `person` bound for the owner sees a record whose privacy is anyone or
  names the owner (`SightBound.sees_privacy`; ADR-0420 §6:7; ADR-0442's row A4, from PI-a). Run on
  `core`: it holds no record at privacy no one or naming only an entity; with a `covers` bound of
  the owner alone it holds every record it held without one; with one of the owner and an entity it
  no longer holds a record at the owner alone or at the owner and another person, and still holds
  one at anyone or naming both. A stored record's people are the persons its privacy names, or
  anyone (`people_of`, `derived_reach`). *Evaluated.*
- **The empty sections and the counts.** Where the keeping held something back of a section,
  planning and understanding say "Nothing is shown." (ADR-0353 §8:2; `_Request._recalled` on
  `recall_held_back`; the older history where its page is not whole); on the swap the people limb
  tests only the kinds no bound store returns, and the voices' keeping every kind, so those notes
  stay reachable by them. A matter's count of changes is its held pending notes and the pending
  episodes the bound memory store gives back (`StoryReads._story`); the older history's word that
  more is older reads a total of held episodes (`MemoryStore.channel_episodes`). *Read.*
- **A matter's summary.** On `main` a summary version the keeping refuses is rendered withheld
  (`_Request._story`, `withheld=True`); a bound story store's current summary is the newest
  version its sight holds (ADR-0452 §2:1), and its pending notes and episodes are those not yet
  taken into the newest version written (`pending_since`). *Read.*

**Words** are ADR-0420's, ADR-0442's, ADR-0449's, ADR-0455's and ADR-0457's: the `covers` bound,
the starting privacy, the cut's privacy, the floor keeping, the writing sight, a default chat with
providers, the build, the last lane; **PI-b3b** is ADR-0455 §2's. A **look-up** is a fetch
planning makes (ADR-0394 §2:4). **The record left out** is a stored record a look-up returns on
`main` and, from PI-b3b, does not return because its privacy does not cover the work's `covers`
bound. **The three set-asides** are ADR-0456 §3:1, ADR-0452 §6:1, and ADR-0457 §4:7 with ADR-0452
§4:6, each as merged. A bare section reference, such as §2:1, is to this decision.

## Decision

We will record, against `main`, the reply and card a work sends after a look-up returns less, and
what that reply can still hold; that a first pass in the owner's own chats moves no send and in a
default chat with providers only narrows; that the notice and a matter's withheld summary change as
the merged clauses have them; the class those sends belong to and how a case of it no row names is
read; and what the coordinator owes and when each point ends.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5), and PI-b3b does not merge before it.

> **Normative.** §2 to §5 hold from this decision's merge, each until the moment §8 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member's signature and adds no
> `core` type, field, value, member, stored shape or wire frame.

### 2. T1: a send after a look-up returns less

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:3's own
> outcome, that where a work with a sender (`has_a_sender`), before understanding's ask answers,
> makes a look-up that on `main` returns a record left out, and on `main` that record's people
> narrow the mark so that the check of a send refuses the work's reply, holds its card off the
> line's chat or asks about a call it makes, the look-up returns nothing, the mark is not met with
> the record, and the reply, the card and the call go out as the check then finds them.

> **Normative.** A reply, card or call §2:1 sends holds no text of the record left out, and holds
> of it only what the three set-asides already give a work that holds the memory or story
> concerned, each ending as its own set-aside ends; this decision sets aside no further part of
> ADR-0420 §6:6 or ADR-0369 §10:6.

> **Normative.** A route found later by which anything more of a record left out reaches the pass
> that writes such a reply, card or call is no case of §2:1: it is a stop for the lane that finds
> it, and the coordinator's to rule.

> **Normative.** PI-b3b pins §2:1 by a test named for row T1, in which an owner's work in a place
> whose starting viewers the owner set to anyone, on a fixture holding no memory or story that
> names the record, looks up a record at the owner alone: the look-up returns nothing, the mark is
> not narrowed, and the reply is sent and holds nothing of the record.

**The cases known, by condition; this list is not exhaustive** (*read*; not driven). An owner's
work in a place whose starting viewers the owner set to anyone or to name another person, looking
up a record at the owner alone through a memory search, `read_matter`, `list_tasks`, an episode
look-up or the older history; a task's firing whose author in advance is a person, where
`has_a_sender` counts it as a work with a sender, its instruction's privacy anyone, likewise. A
default chat with providers is not among them: a record a look-up there leaves out names the owner,
so its people never narrowed the owner's mark (row B2 of ADR-0442 §14 names that read). After the
ask answers the bound is left out and the record is returned, as on `main`.

**Why it is ADR-0420's own.** §6:3 has every look-up return only a record "whose privacy covers
the activation's present privacy", and ADR-0442 §6:1 has "nothing a fetch returns ... exempt from
that bound"; row B2 of ADR-0442 §14 names the read ("A read that returned a record returns none").
This names what follows it: the pass that writes the reply was never shown the record, so the mark
`main`'s check reads, and the score ADR-0420 §4:8's check will read from PO-d2, never take it in.
It cannot be closed record by record, since the bound is the read the finished design has (ADR-0414
§8:3). So it never ends by a lane, as ADR-0455's row X14 is ADR-0420 §7's.

**What the reply can still hold: the trace clause (§2:2).** Of the record left out, a work is given
nothing by the look-up; it can be given something by a record it does hold, through the three
set-asides alone. Known cases, by condition; this list is not exhaustive (*read*; not driven):

1. **A held memory supported by the record left out** (ADR-0456 §3:1): planning shows the memory's
   evidence, "over K episodes, latest" an instant, its track record's counts, "said elsewhere at"
   an instant, and the holders of its supports, each taking that episode in. Ends as ADR-0456 §3:3
   ends §3:1, and before any deploy.
2. **A held story whose member entries name the record left out** (ADR-0452 §6:1): a related
   story's "with N members", a member count that fell, and `merged_into`'s label, counting or
   naming it. Ends as ADR-0452 §6:3 ends §6:1, when #4145 is closed, and before any deploy.
3. **A request or a spawn whose write through the writing sight's plan store is answered over the
   record left out** (ADR-0457 §4:7; ADR-0452 §4:6): `ALREADY_DONE` for an effect the work's sight
   does not hold, an equal request waiting, a pending or chain limit. Ends as ADR-0457 §11 and
   ADR-0452 §4:4 end them.

**T1 adds a condition, not a kind of trace.** On `main` the same counts and names already reach a
reply `main` sends: a memory at anyone, held and shown in a place set to anyone, whose evidence
counts an episode at the owner alone, does not narrow the mark, since its people are anyone; the
reply goes out holding the count wherever no look-up showed the episode itself (*read*). T1 adds the
case where a look-up also returned that episode on `main`, which refused the reply. The first two
set-asides must have ended before any deploy, so at a deploy T1's reply carries neither; the third
is the safety refusals kept as a stated exception (ADR-0457 §4:7, §14). Beside them, #4179: a held
story with a story member the sight does not hold raises as its standing is built, and the model is
told the records could not be read; §10 leaves it.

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
at privacy no one or naming no person, its mark narrowing to no one and its reply refused. The
lane writing this decision established otherwise on `core` (the Context's *An owner's sight*): the
owner's sight has held no such record since PI-a (ADR-0442's row A4), so `main` shows none; a
`covers` bound of the owner alone, a sensitive chat's, leaves out no record that sight holds; and
the records a default chat's bound leaves out name the owner, so their people take the owner in and
never narrow the owner's mark. Beside it, none is the same case: ADR-0455's row X8 is a block whose
reading is missing, which no store returns; ADR-0454's row W5 is a profile part at privacy no one,
not held since PI-b2; ADR-0460's draft row K1 is a converted block whose people are no one, shed
from PO-d2, which no rule here rests on. *Evaluated*; the renderings *read*.

**T3, by condition.** A record that names the owner and not every provider, in a default chat with
providers: at the owner alone (ADR-0442's row B1; ADR-0454's row W1 for a profile part); naming the
group's members as resolved before a provider joined (ADR-0457's row Y3); and at the owner and
another person, which neither names. This list is not exhaustive (*evaluated*, the covering; the
renderings *read*).

### 4. T4: the notice, and a matter's summary

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0420 §6:6's own
> outcome, that a section a keeping emptied of stored records on `main`, there saying "Nothing is
> shown.", says what the store's answer gives it, the section's text for nothing found, where the
> store bound to the work's sight returns none of them.

> **Normative.** PI-b3b pins §4:1 by a test named for row T4, in which a first pass in a place set
> to anyone, recall finding only a record at the owner alone, says recall found nothing, and no
> stage says that anything was withheld.

> **Normative.** For the length of the build it is accepted, from PI-b3b, as ADR-0452 §2:1's own
> outcome, that where the newest version of a matter's summary is one the work's sight does not
> hold, the matter shows the newest version its sight holds, or no summary, where `main` renders
> the summary withheld.

**ADR-0353 §8:2 is not made false.** It reads "A note never says that anything was withheld from
the pass's audience ... Where withholding alone may have emptied a section, its note says only
that nothing is shown, which stays true." From PI-b3b a stage still withholds, by the voices'
keeping over every kind and the floor keeping over the three kinds and a task block's live part
(ADR-0457 §7:4), and there the note is as built. A record the bound store does not return is
withheld by no stage: the store answers as for a record never written (ADR-0383 §8:2), so §8:2 is
no longer reached for it. No other merged clause found has a stage say that something was withheld
of a record a bound store leaves out (searched: ADR-0353 §8, ADR-0394 §2, ADR-0412 §3, ADR-0420
§6, ADR-0442 §6, §14, ADR-0449 §5, ADR-0452 §2, §6, ADR-0455 §5).

**The counts.** A count shown to a work counts only what its sight holds, save the two merged
set-asides: a matter's count of changes, shown from PI-b3b wherever `main` left it out for a
record kept back, counts held pending notes and the pending episodes the bound memory store gives
back; the older history's word that more is older reads a total of held episodes; a timeline's
earlier episodes count those shown. A related story's member count and a held memory's evidence
count records the sight does not hold, as ADR-0452 §6:1 and ADR-0456 §3:1 have them; PR #4175 names
both as exceptions under ADR-0452 §6:4 and ADR-0456 §3:4. No other count was found (*read*, not
exhaustive).

**A matter's summary (§4:3, row T4b).** On `main` the tag tells the model a summary exists that it
is not shown, a trace ADR-0420 §6:6 does not allow. From PI-b3b the matter shows an older version
the sight holds as its summary, with the instant that version was written as when it was last
tidied, and its count of changes counts what is pending since the newest version was written. So
what the newest version took in, where not otherwise shown, is in neither the summary shown nor the
changes counted, and nothing says so: a model can read the matter as less changed than it is, in a
way `main`'s tag did not let it. ADR-0452 §2:1 speaks to it, "a story's current summary is the
newest version its sight holds", and §2:2 has a version not held answered "as one never written";
ADR-0452's first row of §9 names the newest held summary from PI-a. No merged clause is set aside:
it is that clause's own outcome, reached from PI-b3b for a version the `covers` bound leaves out
(*read*; not driven).

### 5. T5: the class, and a case of it no row names

> **Normative.** A case in which the `covers` bound leaves out a record that on `main` narrows a
> work's mark or its present privacy, so that what `main` refuses, holds back or asks about is sent
> or run unasked, and which no row of this decision or another merged decision names, is a stop for
> the lane building or reviewing PI-b3b and the coordinator's to rule; no row here is a licence for
> the class.

**Within §2:1's condition** (rows T5a to T5c; *read*, not driven). On `main` a stored record that
narrows the mark of a work with a sender reaches it only by a look-up: before the cut the floor
keeping holds back what the starting privacy does not admit (ADR-0412 §3:2), and in the owner's own
chats no held record narrows below the owner (§3). So every case found is §2:1's condition, with
§2:2's clause:

- **T5a, a call that sends.** A call `main`'s check asks about as beyond the mark (a `send_text`
  into a place, a `send_email`, a ticket's text) is checked against the mark not met with the
  record left out, and runs where it passes.
- **T5b, the line to planning and the fixed message.** ADR-0412 §4:6's line telling planning a
  place is no longer covered is not given for the place, and the fixed "couldn't finish" message
  is written into it (`PhasePath._covers`, `PhasePath._not_covered`).
- **T5c, the work's writes, and later works.** Each record the work writes at a privacy from its
  mark (`ActivationState.recorded_mark`, ADR-0438 §3:2: its episode, effects, a task it spawns, a
  request, a story it starts or links, a note, a ticketed change) is written at a privacy the
  record left out did not narrow, and holds nothing of it beyond §2:2's clause, since the pass that
  wrote it was not shown it. A work that starts from such a record (a task's firing from its
  instruction's score, an approve's work from its request's, ADR-0449 §8's note) starts wider, and
  a later work in a place set to anyone may be shown it; each may send what `main` would hold back.

**Not a send: row T5d, the person block in a place set to anyone.** ADR-0454's row W3 has an
owner's work there shown, from PI-b2, the profile's parts that cover its starting privacy, the
narrower ones left out by §2:2's start test and rendered "said nothing of" (ADR-0454 §4:1). From
PI-b3b the `covers` bound leaves those parts out of the sight, and each renders as not set
(ADR-0454 §4:2): the briefing says the person "has not set" the field. It is within those merged
clauses, as ADR-0457's row Y4 is for a default chat with providers; no rule here, a row for
visibility (*read*; not driven).

### 6. What the coordinator owes

Duties, not rules:

- **Told to the owner**, as outcomes they can overrule: row T1 with §2:2's clause, its three known
  routes and #4179; row T2, that it cannot occur; row T4 and row T4b; with ADR-0455's row X14,
  ADR-0457's row Y12, and ADR-0454 §4:2's rendering in a place set to anyone (row T5d).
- **Before any deploy**: row T1 re-checked once ADR-0452 §6:1 and ADR-0456 §3:1 have ended, so that
  T1's reply carries neither; #4179 fixed or ruled.
- **Points for PI-b3b's brief**, not rules: each row of §7 pinned by a test named for it, T1 to T4
  as §2:4, §3:2, §3:4 and §4:2 have them; that its pull request names §2:2's three set-asides as
  routes T1 leaves.
- **What ADR-0460's lane re-checks**: that row T1 persists under `check_privacy` from PO-d2, the
  score never taking in the record left out (ADR-0438 §2:2); and that its draft row K3 overlaps
  row T5b, the fixed message and the §4:6 line.
- **What PO-d2's brief re-checks**: rows T1 and T5a, the check of a send read from the score in
  place of the mark.

### 7. What changes against `main`

Each row is a case where what a model is shown, what a work does or writes, or what a person is
told, changes as PI-b3b lands, or does not though a reader might expect it to, in production
composition with one person admitted, against `main` at `3815572e6`. Marked with one of: *a send
`main` holds back goes out*; *only narrows what is shown*; *something is now shown that was not*;
*a work writes otherwise*; *no change against `main`*. "Listed" says whether a merged row lists it.

| Row | Case | `main` | From PI-b3b | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T1 | A work with a sender, before the ask answers, looks up a record left out whose people narrow its mark so that its reply is refused or its card held off the line (an owner's work in a place set to anyone; a task's firing with a person author; not exhaustive) | Returned; the mark narrowed; the reply not sent, the card held off the line | Not returned; the reply and card sent, holding no text of the record and of it only what §2:2's three set-asides give | A send `main` holds back goes out | §2; ADR-0420 §6:3; ADR-0442 §6:1 | ADR-0442's row B2 names the read; no row the send | Read, not driven |
| T2 | A first pass in the owner's own chats, and a stored record at privacy no one or naming no person | Not held: no such record is shown | The same | No change against `main`: cannot occur | §3:1; ADR-0420 §6:7; ADR-0442's row A4 | No | Evaluated |
| T3 | A default-chat work with providers, and a record naming the owner and not every provider (at the owner and another person; not exhaustive) | Shown; the mark not narrowed | Not shown | Only narrows what is shown | §3:3; ADR-0420 §6:3 | ADR-0442's B1 and ADR-0457's Y3 for their cases; no row for this one | Evaluated; renderings read |
| T4 | A section a keeping emptied of stored records, in a work whose starting privacy is wider than they (a place set to anyone before the ask answers; not exhaustive) | "Nothing is shown." | The section's text for nothing found | Only narrows what is shown: no trace of a record left out | §4:1; ADR-0420 §6:6; ADR-0383 §8:2 | No | Read; the code lane reports it driven on its branch |
| T4b | A matter whose summary's newest version the `covers` bound leaves out | Rendered withheld | The newest version the sight holds, older, or none; what the newest took in counted nowhere | Something is now shown that was not: an older summary, covering the bound | §4:3; ADR-0452 §2:1, §2:2 | ADR-0452's first row of §9, from PI-a, for the newest held | Read, not driven |
| T5a | Within T1: a call `main` asks about as beyond the mark | Asked about | Run where the check passes | A send `main` holds back goes out | §2:1; §5 | No | Read, not driven |
| T5b | Within T1: ADR-0412 §4:6's line, and the fixed message, for the place | Line given; message not written | Line not given; message written | A send `main` holds back goes out | §2:1; §5 | No; ADR-0460's draft K3 for PO-d2 | Read |
| T5c | Within T1: the work's writes, and a work starting from one (a task's firing, an approve's work; a later work shown it) | Written at a privacy the record narrowed | Written wider, holding nothing of the record beyond §2:2 | A work writes otherwise; a later send `main` holds back may go out | §2:1; §5; ADR-0438 §3:2 | No | Read, not driven |
| T5d | An owner's work in a place set to anyone, and a profile part narrower than anyone | Left out by the start test, rendered said nothing of (ADR-0454's W3, §4:1) | Not held, rendered not set (ADR-0454 §4:2) | Only narrows what is shown; a set field said to be not set | ADR-0454's W3, §4:2 | ADR-0454's W3 for the start test; ADR-0457's Y4 for a default chat | Read, not driven |

**Changes that move nothing shown:** a matter's count of changes and the older history's word that
more is older, each over what the sight holds (§4's note); the empty-section notes still given by a
stage's keeping.

### 8. What ends when

| Point | Ends |
| --- | --- |
| §2:1 and row T1, and rows T5a to T5c | Never by a lane of the build: ADR-0420 §6:3's own outcome; the owner may overrule it (§10) |
| §2:2's three routes | Each as its own set-aside ends: ADR-0456 §3:3 and ADR-0452 §6:3 before any deploy; ADR-0457 §4:7 and ADR-0452 §4:6 as ADR-0457 §11 and ADR-0452 §4:4 have them |
| §3 and rows T2, T3 | Row T2 never arises; row T3 with ADR-0420 §6:3, never by a lane of the build |
| §4:1, §4:2 and row T4 | Never by a lane of the build: ADR-0420 §6:6's own outcome |
| §4:3 and row T4b | With ADR-0452 §2:1, at the latest the last lane |
| Row T5d | As ADR-0457 §11 has row Y4: never by a lane of the build; for a part whose viewers cover the place, once it is so set |
| §5:1 | With PI-b3b's merge and review, and at the latest the last lane |

### 9. Relationship to earlier decisions

This decision writes no header record: no merged sentence becomes false and no marked clause is set
aside (ADR-0070, ADR-0082 §1; ADR-0089 §3).

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0420 §6:3, §6:6; ADR-0442 §6:1 and its row B2; ADR-0414 §8:3 | Applied: row T1 is §6:3's own outcome, B2's read followed to the send | §2 |
| ADR-0456 §3:1, §3:3, §3:4; ADR-0452 §6:1, §6:3, §6:4, §4:4, §4:6; ADR-0457 §4:7, §11, §14 | Read: the three routes of §2:2, each as merged; none widened | §2:2 |
| ADR-0369 §10:6; ADR-0420 §6:6 | Read: no further part set aside | §2:2 |
| ADR-0420 §6:1, §6:7; ADR-0442's row A4; ADR-0455's row X8; ADR-0454's row W5; ADR-0460's draft K1 | Read: row T2 cannot occur, and none of them is its case | §3 |
| ADR-0442's row B1; ADR-0457's row Y3; ADR-0454's row W1 | Read: row T3 beside them | §3 |
| ADR-0353 §8:1, §8:2; ADR-0383 §8:2; ADR-0449 §5 | Read: §8:2 not made false; no longer reached for a record a bound store leaves out | §4 |
| ADR-0452 §2:1, §2:2 and its §9's first row | Applied: row T4b is §2:1's own outcome | §4:3 |
| ADR-0412 §3:2, §4:6; ADR-0438 §3:2; ADR-0449 §8's note | Read: rows T5a to T5c within row T1 | §5 |
| ADR-0454's row W3, §4:1, §4:2; ADR-0457's row Y4 | Read: row T5d within them | §5 |
| ADR-0455's row X14; ADR-0455 §6's note and Consequences; ADR-0457 §8, §9, §13 and Consequences; ADR-0449's Consequences; ADR-0451's row V11 | Read: none says its rows are the whole of what PI-b3b sends; V11 speaks of the way out's swap | §2, §5 |

**Why no record.** ADR-0082 §1's test, clause by clause: a reader holding ADR-0442's row B2 alone
reads the read and nothing of the send, and its mark, *a read that returned a record returns none*,
stays true. ADR-0455's note on row X14 and its Consequence name PI-b3b's re-runs and say nothing of
a look-up, and claim no row is the only send. ADR-0457's §9 lists what changes, and its §13:1 bars
citing it for a case its rows do not name, which this decision obeys. ADR-0449's Consequence, "no
pass is shown what `main` keeps from it", stays true of row T4b: the older version is not one `main`
kept back, its current summary being the newest. ADR-0353 §8:2 is §4's note's. ADR-0452 §2:1 and
ADR-0454 §4:2 have rows T4b and T5d as they stand. **What was searched**: ADR-0420 §4, §6, §7;
ADR-0442 §6, §14; ADR-0449 §4, §5, §8, §9 and Consequences; ADR-0452 §2, §4, §6, §9; ADR-0454 §4,
§7; ADR-0455 §6, §7, §9 and Consequences; ADR-0456 §3; ADR-0457 §4, §5, §8, §9, §11 and
Consequences; ADR-0451's row V11; ADR-0353 §8; ADR-0394 §2; ADR-0412 §3, §4; ADR-0414 §8, §9;
ADR-0369 §10; ADR-0438 §2, §3.

### 10. What this decision leaves to others

- **The coordinator**: §6's duties.
- **PI-b3b's change**: every name, module and test, and §7's rows pinned by name.
- **#4179**, owed a fix or a ruling before any deploy: a held story with a story member the sight
  does not hold makes `_related` raise `StoryStoreError` as its standing is built, so the matters
  come back unreadable and a `read_matter` look-up answers that the records could not be read. It
  is on both trees; from PI-b3b the `covers` bound leaves more stories out, so it can be reached in
  a place set to anyone and a default chat with providers, where `main`'s sight held the member.
  Whether it is reached in production is not established: a later write narrows the story and
  every story holding it (ADR-0449 §8's list).
- **ADR-0460's lane and PO-d2's brief**: §6's re-checks.
- **The owner**, through the coordinator: rows T1, T2, T4, T4b and T5d, and ADR-0455's row X14 and
  ADR-0457's row Y12, as outcomes they can overrule.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 11. Whose each point is

**Every rule is the coordinator's ruling**, of 2026-12-15:

- Given with this decision's brief, as hypotheses, and checked by its lane against the merged text
  and both trees: T1 (§2:1), T4 (§4:1), T5's rule (§5:1) and T6 (§6).
- Given anew after the lane stopped on them: T1's trace clause (§2:2, §2:3), the lane having found
  the three set-asides' routes into the reply; and T2 and T3 (§3), the lane having found T2's
  `main` column wrong on `core`.
- Given with the lane's findings: row T4b (§4:3), row T5d, rows T5a to T5c within T1's condition,
  #4179 left (§10), and §6's points on ADR-0460's draft K3 and on `check_privacy`.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; the conditions and known cases; §7's rows and marks; §8's endings; and §9's account of
why no record is owed.

## Consequences

- PI-b3b can be briefed against merged text for every outcome its worker listed, each pinned by a
  named test.
- **What a person would see**, were `main` deployed between PI-b3b's merge and the end of ADR-0452
  §6:1 and ADR-0456 §3:1 (it is not, ADR-0417 §9:5): in a place the owner set to anyone, a reply
  that `main` would hold back after looking up something private, written without it, which may
  carry a held memory's count or a held story's member count that takes it in; and a briefing
  there that says the owner has not set a field the owner set. At a deploy, the first two routes
  have ended and T1's reply carries neither.
- **Revisit** if a route is found by which more of a record left out reaches a sent reply (§2:3),
  if #4179 is found reached in production, or if the owner overrules a row.

## Alternatives considered

- **T1's send held until ADR-0452 §6:1 and ADR-0456 §3:1 end, put to the owner as a bar on the
  build.** Nothing is deployed before they end (ADR-0452 §6:3, ADR-0456 §3:3), so it bars nothing a
  person would see, and the coordinator re-checks T1 before any deploy instead (§6).
- **A further set-aside of ADR-0420 §6:6 and ADR-0369 §10:6 for T1's reply.** ADR-0369 §10:6 rests
  on an owner's sentence (ADR-0369's Authorization), and the three merged set-asides already reach
  every route found; §2:2 relies on them alone.
- **T2 recorded as the code lane's list had it.** Its `main` column does not hold: the owner's
  sight holds no such record (§3's note); a row recording a send that cannot occur would pin a test
  of nothing.
- **Row T4b closed by showing a summary withheld where a newer version is not held.** That tells a
  model a record exists that it is not shown, against ADR-0420 §6:6 and ADR-0452 §2:2.
- **Rows T5a to T5c as rules of their own.** Each follows from the same mark §2:1 reads; a rule for
  each would decide nothing §2:1 does not.
