# 425. A chat is its person's own because it is theirs, and every chat the hub holds is the owner's

- Status: Partially superseded by ADR-0427 (§3:2's reading of a chat's person as the one person its audience names, §3:3, §6:1's reading through the audience, and the notes, table row, list items, credits, Consequences and alternatives the dated note below names: a place is its person's own because they have power over it, whoever may read or write there, read from the record of its connection, and a chat whose record names no one person, is missing or cannot be read is no person's own)
- Date: 2026-12-07
- Scope: an amending decision. On 2026-12-07 (UTC) the owner read ADR-0424 against what they
  meant and ruled on a question it left open: whose a chat is. It records the ruling (§2), what a
  person's own place then is (§3), what changes for each reader of one (§4), every merged clause it
  takes out or re-reads (§5), what the lanes build (§6), what it leaves (§7) and whose each point
  is (§8).
- Authorization: the owner's answer of 2026-12-07 (UTC), quoted verbatim in §8 as the
  coordinator's brief for this decision gives it; the work is owner-directed, part of the one build
  the owner directed on 2026-12-06 under no milestone ("do the one build, no milestone needed").
  The coordinator assigned 0425. **Every rule below that is not one of the owner's is the
  coordinator's or this decision's own** (§8).
- **A decision only.** It changes no Protocol, type, field, stored format, setting or code, and
  adds no stored field (§1:2). It changes which places the hub reads as a person's own, which
  ADR-0411 §2:3 and ADR-0418 §4:8's sorting read, and it takes the adversarial and the
  architecture review, as its dispatch asks.
- **Partially supersedes** ADR-0411 (§1:2's *or start level*, for a place whose audience names one
  person; §2:2's *and its start level (ADR-0372 §2:1) is that audience, not set wider*, with the
  sentence that serves it; §3:2's *one whose start level a person set to anyone among them*; and
  the notes, row, reading, Consequences and alternative §5 names) and ADR-0424 (§3's note "A
  person's own place", §7's last item, its Consequences item on a default chat whose audience is
  one person, and §8's credit of that note), each in the scope §5 gives. It amends nothing else.
- Partially superseded: 2026-12-07 by [ADR-0427](0427-a-place-is-its-persons-own-because-they-have-power-over-it-whoever-may-read-or-write-there.md) — §3:2's *and the hub reads that as the one person the chat's audience names, with no other person and no group (`_the_one_person` in `orchestration/place_acts.py`), an entity it names, a carrier or a provider, being no person, as ADR-0420 §3:6 reads a target's audience*; §3:3, whole; §6:1's *and names the one person a place's audience names, as `_the_one_person` reads it, an entity it names being no person and a place whose audience cannot be read being no person's own*; §3's notes, "Reading it on `main`"'s last sentence, "When the two can differ" and "Unreadable"; §4's table's last row and the sentence of its note "What stays as it is" on a chat whose audience names more than one person, a group or anyone; §5's row on ADR-0411 §2:2's second sentence and its note "ADR-0411's alternative, read.", as far as they read the audience; §7's first item's last sentence and its second item; §8's credits of those readings; the Consequences item *Whose a chat is, is still read through its audience* to its end, and the Revisit item's *when `set_place_audience` widens a chat's audience*; and the alternatives, as ADR-0427 §5 gives them. A place is a person's own because that person has power over it, and who may read it or write into it decides nothing (ADR-0427 §2); the hub reads the person a chat's connection is for from that connection's thing record, never from the chat's audience, and a chat whose record names no one person, is missing or cannot be read, or whose place names no connection, is no person's own (ADR-0427 §3:2, §3:3), a text that is no reply into one whose record is missing or cannot be read being a broken call (ADR-0427 §3:4); so a chat its person holds stays their own whatever its audience, and nothing of the check on the way out changes (ADR-0427 §4). §2, §3:1, §4:1 to §4:3, §6:2, §6:3, §7:1 and every other clause stand. This replacement takes effect on ratification of ADR-0427. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0411 §2:2 makes a place a person's own where its audience names that person alone "and its
start level (ADR-0372 §2:1) is that audience, not set wider". ADR-0424 §3:1 then starts every place
with no settings record with the common providers among its starting viewers, so its note "A
person's own place" found that a default chat is no person's own and that a `send_text` call into
the owner's own default chat sorts `to_household`, not `to_self` (ADR-0418 §4:8). Its §7 left
whether that should be so.

On 2026-12-07 the asking session put the question to the owner, and the owner answered that the
chats are theirs because they are theirs, not because of who will see them (§8). Nothing of
ADR-0424 §3 is built: `whose_own` in `orchestration/place_acts.py` still reads a place's start
level, and every place with no record still starts at its audience.

A **chat** is ADR-0424 §2:2's: a connection a text message may go into, each hub chat conversation
and the line's chat. A bare section reference, such as §3:1, is to this decision.

## Decision

We will read whose a chat is as a fact about the chat and never from its audience's width or its
starting viewers, so that every chat the hub holds is the owner's own, default chats included;
take ADR-0411 §2:2's start-level limb out; add no stored field while nothing can make a chat's
person differ from its connection's; and have PA build it.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing, adds no stored field,
> and changes nothing a running hub reads, allows, asks, sends or writes before its lane (§6) lands
> and is deployed.

### 2. Whose a chat is

> **Normative.** Whose a chat is, is a fact about the chat: it is read neither from how wide its
> audience is nor from its starting viewers.

> **Normative.** Each conversation place and each Telegram place the hub holds is the owner's.

> **Normative.** A person or an entity who joins the hub has places of their own.

§2:1 to §2:3 are the owner's answer (§8). "Joins" is read as joining the hub, not joining one of
the owner's chats; that reading is the asking session's and the coordinator's, not the owner's.
While the hub admits the owner alone nothing builds §2:3: it binds the decision that admits a
second person, or gives an entity a place, to give them places of their own rather than the
owner's.

### 3. A person's own place

> **Normative.** A place is **a person's own** where it is that person's (§2:1), in place of
> ADR-0411 §2:2's *and its start level (ADR-0372 §2:1) is that audience, not set wider* and of the
> sentence that serves it; neither its start level nor its starting viewers, the common providers
> among them (ADR-0424 §3:1), decide whose own it is.

> **Normative.** While no stored record says whose a place is (§7), a chat is the person's its
> connection is for, and the hub reads that as the one person the chat's audience names, with no
> other person and no group (`_the_one_person` in `orchestration/place_acts.py`), an entity it
> names, a carrier or a provider, being no person, as ADR-0420 §3:6 reads a target's audience;
> read when a text into it is authorized, as ADR-0396 §3:1 reads a message's audience.

> **Normative.** A chat whose audience names more than one person, a group or anyone, or whose
> audience cannot be read, is no person's own.

**Reading it on `main`.** Every chat is made for one person, the person its connection is for, and
that is who its audience names. A hub chat conversation's audience is the owner (ADR-0393 §3:2,
`kind_audience`), and its connection is the system's own chat, whose thing record names the owner
(ADR-0381 §2:1, §4:1). The line's chat is "a private Telegram chat between the owner's account and
a bot the owner connected" (`orchestration/telegram.py`), its kind declares a private audience, the
owner, and its connection's record names the owner. No command on `main` sets a place's audience:
`set_start_level` sets its start level alone. So §3:2 names the owner for every chat, as §2:2 has
it. Reading the fact through the audience is a way of reading it while the two coincide, not the
reason for it (§2:1).

**When the two can differ.** ADR-0420 §8:1's `set_place_audience`, which PA builds, sets a place's
audience apart from its kind's declaration, so from PA's build a chat's audience can name more than
the person its connection is for. A chat it sets to name more than one person, a group or anyone is
read under §3:3 as no person's own: that is the reading as built, and not a ruling of the owner's
on such a chat, whose a chat of several people is not having been asked (§7). It is not always the
stricter reading: at the starting rows it changes no outcome (§4's note), but where the owner has
set `to_self`'s rows stricter than `to_household`'s, a text into a chat whose audience was set to
the owner and a group of entities sorts `to_household` and may pass where `to_self` would ask. A command that makes a chat another person's, handing a place over or sharing it, is
ADR-0422 §9:13's, and the one build does not build it (ADR-0422 §1:3); ADR-0422 §9:12, whoever
connected a place holds it, stands and is unchanged here.

**Unreadable.** §3:3's last limb is this decision's own: it keeps ADR-0411 §2:2's failing closed for
what is still read. On `main` a chat's audience is its kind's declaration and is always read; once
PA reads a record's audience, a fault reading it reads the chat as no person's own.

### 4. What changes

> **Normative.** ADR-0424 §3's note "A person's own place", its §7's last item and its Consequences
> item on a default chat whose audience is one person no longer hold: the owner's default chat is
> the owner's own, a `send_text` call into it that is no reply sorts `to_self` (ADR-0418 §4:8,
> which stands as written, a reply sorting `reply` first), and ADR-0411 §2:3 covers a text into
> it.

> **Normative.** A chat its person made sensitive (ADR-0424 §3:3) is that person's own, as before,
> and so is one whose start level or starting viewers are set wider than any default chat's, up to
> anyone.

> **Normative.** ADR-0411 §2:4 and §2:5 stand: a text into a person's own place is still checked
> on the check of a send, and the place list and the message place check still decide where a
> text may go; nothing of ADR-0420 §3 or §4 changes.

**For the owner, case by case.** "Before" is `main`'s merged decisions with ADR-0424, sorted by
ADR-0418 §4:8 with ADR-0418 §3's starting rows, save in the row that says "as built", which is
`main`'s check today, ADR-0397's deciding under `SAY_CHECK_MODE`.

| A text that is no reply, in the owner's work, into | Before | After |
| --- | --- | --- |
| Their default chat | `to_household`, anyone (ADR-0424 §3's note) | `to_self`, anyone: the same outcome |
| A chat they made sensitive | `to_self`, anyone | The same |
| A chat set wider than any default chat, up to anyone | `to_household`, anyone: its audience is the owner | `to_self`, anyone: the same outcome |
| As built today, after a web search, a chat set to anyone | Asked on the first card for the line's chat; not sent, no card, for another conversation (ADR-0411 §8's fifth row, #3918) | Sent, no card, once PA lands; the check of a send still runs |
| A chat whose audience names more than one person, a group or anyone (once `set_place_audience` is built) | Sorted by its audience | The same (§3:3) |

`reply`, `to_self` and `to_household` start with the same rows, anyone (ADR-0418 §3's table), so at
the starting rows no merged outcome changes. They part only where the owner changes a kind's rows
or stated audience (ADR-0418 §9, ADR-0420 §3:9): then a text that is no reply into any of the
owner's chats takes `to_self`'s, and a reply keeps `reply`'s. The fourth row's change against the check as built is the one ADR-0415 §5:7 already
makes for a message to a household member, which a text into a chat set to anyone was until now,
so it adds no outcome the merged decisions did not have.

**What stays as it is.** A work that is no person's gains nothing, as ADR-0411 §3:1 has it. A chat
whose audience names more than one person, a group or anyone is no person's own (§3:3), so
ADR-0418 §4:8 sorts a text into it by its audience, as before, and this decision makes no such
chat any person's own. A chat's starting viewers, wider than its audience, are who what is said
there is for, not who perceives it (ADR-0420 §8:2, §8:3); a text written into it from a narrower
work keeps its own score and is not read there by a later turn at the chat's privacy (ADR-0420
§6:3, ADR-0424 §4).

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0411 and ADR-0424 and in a dated header note on each, atomically with this ADR under ADR-0070
> and ADR-0082, preserving their ratified bodies; the replacements take effect on this ADR's
> ratification.

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0411 §1:2's *or start level*, for a place whose audience names one person | Its bar is a person's own place's whatever its start level | §3:1 |
| ADR-0411 §2:2's *and its start level (ADR-0372 §2:1) is that audience, not set wider* | Gone: a place is a person's own where it is theirs | §3:1 |
| ADR-0411 §2:2's second sentence: *Both are read* as far as the start level, *a fault reading the start level reads the place as no person's own*, and *a hub with no store of place settings holds every place at its audience (ADR-0372 §2:2)*, as ADR-0424 §3:1 replaced it | Gone: the audience alone is read, then; a fault reading it reads the chat as no person's own | §3:1 to §3:3 |
| ADR-0411 §3:2's *one whose start level a person set to anyone among them* | Gone: such a chat is its person's own | §4:2 |
| ADR-0411 §3's note, *save a place the owner set to anyone, whose outcomes this decision leaves as they are* | Gone | §4:2 |
| ADR-0411 §5's note, *one into a conversation that is not the person's own, from a work holding anyone's voice* | No such conversation exists while every chat is the owner's | §2:2 |
| ADR-0411 §8's fifth row, a text into a chat set to anyone after a web search | Sent, no card: their own place | §4:2 |
| ADR-0411 §10's steps 1 and 3, in the start level and its fault | Built; PA changes them | §6:1 |
| ADR-0411 §12's reading of "a place whose audience is that person alone" as its audience and its start level both | Replaced by the owner's answer | §2:1, §3:1 |
| ADR-0411's Consequences: *§2:3 adds no text into a chat set to anyone* to the end of that item; and #3918's gap *met only by a text into a conversation the person set to anyone, or one the mark asks for* | No longer hold; the gap is met by a text the mark asks for | §4:2 |
| ADR-0411's alternative "Read a person's own place from its audience alone", not taken | Read as below | §3:1, §3:2 |
| ADR-0424 §3's note "A person's own place" | Overturned | §4:1 |
| ADR-0424 §7's last item, "A person's own default chat" | Answered | §4:1 |
| ADR-0424's Consequences item, *A default chat whose audience is one person is not that person's own place* to its end | No longer holds | §4:1 |
| ADR-0424 §8's *and a person's own place (§2's and §3's notes)* among that decision's own | Replaced by the owner's answer | §2 |
| ADR-0424 §5's *ADR-0411 §2:2's other limbs* among what stands | As §3:1 leaves them | §3:1 |

**ADR-0411's alternative, read.** It was not taken because "a chat the owner set to anyone would
take, unasked, a text a page steered from another chat", and because "an unknown sender's work there
is shown what was said there". What is read now is not the audience alone but whose the chat is
(§2:1), read through its audience only while the two coincide (§3:2). The first reason is already
the merged outcome: ADR-0415 §5:7 starts a message to a household member at anyone, so such a text
went unasked as `to_household` before this decision. The second is ADR-0420 §6:3's: a read returns
only a record whose privacy covers the activation's present privacy, and a text keeps the score it
was written with.

Read through and standing: ADR-0367 §6:1; ADR-0372 §2:1 and §2:2; ADR-0381 §2:1, §4:1 and §4:3;
ADR-0393 §3:2; ADR-0396 §3:1; ADR-0411 §2:1, §2:3 to §2:5 and §3:1; ADR-0412 §5:2 and §9:1 and
ADR-0413 §8:1, which name a person's own place and read it as §3 has it; ADR-0414 §7:5 and §18's
cases, which already speak of the owner's own chat as starting at the owner and the common
providers; ADR-0415 §5:7 and §5:8; ADR-0418 §3's table and §4:8; ADR-0420 §3:6, §3:9, §6:3,
§8:1 to §8:4 and §8:6; ADR-0422 §1:3, §9:12 and §9:13; and ADR-0424 §2:2, §3:1 to §3:5 and §4.

### 6. What building it would need

> **Normative.** PA builds §3 with ADR-0424 §3: `whose_own` reads no start level and no starting
> viewers, and names the one person a place's audience names, as `_the_one_person` reads it, an
> entity it names being no person and a place whose audience cannot be read being no person's own.

> **Normative.** Lane R builds ADR-0418 §4:8 as written and reads a person's own place through
> `whose_own`; nothing of R changes.

> **Normative.** Nothing already merged is undone by a lane of its own: what reads a person's own
> place on `main` changes with PA.

**What reads a person's own place on `main`.** `whose_own` in `orchestration/place_acts.py`, wired
once, by `AssistantEngine` (`attach_audiences` in `orchestration/engine.py`), over the store of
place settings; and through it `PhasePath._places_owned` in `orchestration/phase_path.py`, read in
two places:

- **The check.** `_messages_owned` reads it for each place a message of the round goes into when the
  round is authorized, handing the authorizer `RoundToAuthorize.own_places`
  (`orchestration/authorizer.py`), where ADR-0397's check, deciding, weighs a text in a person's
  work into that person's own place under its kind's line (ADR-0411 §2:3), and the count reads the
  same, idle while the check decides. After PA, every chat of the owner's is among them; under
  ADR-0424 §3 as it stood, PA would have taken every default chat out, and under the check as
  built a text from a work holding anyone's voice into another of the owner's default chats would
  have asked again.
- **What a work is offered.** At planning, in a person's work, each connection a text may go into
  (`_writable`) that is that person's own is weighed under its kind's line (`reply_lines`), which
  `connections_it_could_use` in `orchestration/could_use.py` reads for the Connections section,
  until PT replaces that filter (ADR-0424 §6:2).

Lane R's sorting reads the same `whose_own` for `to_self`. Two readers carry "own" in their names
and are not readers of a person's own place, and nothing here touches them: a work's own places,
those its inputs came from (`ActivationState.own_places` and `owns` in
`orchestration/activation_state.py`, and `_own_places` in `orchestration/phase_path.py`, ADR-0387
§2), and an input that is the person's own (`parties_are_persons_own` in `core/types.py`, ADR-0351
§5:2). Every reader asks of a place a text goes into, so whether a place that takes no text can be
a person's own is read by nothing (§7).

### 7. What this decision leaves to others

- **The stored record of whose a place is**, kept apart from its connection: owed before a second
  person is admitted, and with the first command that hands a place over or shares it (ADR-0422
  §9:13). Until it, a chat whose audience `set_place_audience` sets to name more than its person is
  read under §3:3 (§3's note).
- **Whose a chat of several people is.** Not asked of the owner on 2026-12-07, so a chat whose
  audience names more than one person or a group is no person's own, as built (§3:3). The second
  and third limbs of the pick the owner accepted on 2026-11-26 (§8) are not decided here.
- **A place that takes no text.** Whether the schedule, the approvals or an account can be a
  person's own; nothing on `main` reads it (§6's note).
- **A joining person's or entity's places** (§2:3): how they come to have them is the decision's
  that admits them.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

The owner's words are verbatim, as the coordinator's brief for this decision gives them.

| Point | The owner's words |
| --- | --- |
| Whose a chat is (§2:1 to §2:3) | 2026-12-07 (UTC), to the asking session's "Is a chat yours when you are the only person who will see it?", first "Is this about the conversation places?", then: "The conversation/telegram places that exist should be mine, not just because im the only person who will see it, but because they are mine, if another user/entity joins, then they should have their own, no?" |
| An earlier acceptance of the same direction | 2026-11-26, "Good on all of them.", to a list that held the asking session's pick: "whose a place is: recorded on the place, apart from whose its connection is. A chat with one person is theirs; with several, the group's where a group matches its members; otherwise the hub's shared things until someone holding the power assigns it." It was never written as a decision; it is quoted here as an earlier acceptance of the same direction, and nothing is built from its second and third limbs (§7). The asking session's record of that review, kept outside the repository, notes that a later answer of the owner's on what a group is replaced part of it. |
| The one build, under no milestone | 2026-12-06, "do the one build, no milestone needed", to the coordinator |

**The asking session's wording:** the question of 2026-12-07 and the pick of 2026-11-26, as quoted.

**The coordinator's, not the owner's:** "joins" read as joining the hub (§2's note); ADR-0411
§2:2's start-level limb going, with the sentence that serves it, and starting viewers deciding
nothing (§3:1); no stored field, a chat read as its connection's person through the one person its
audience names, and the stored record owed later (§1:2, §3:2, §7); a chat of several people no
person's own, as built (§3:3, §7); the consequences, ADR-0418 §4:8 and ADR-0411 §2:3 to §2:5
standing (§4); and which lane builds what (§6).

**This decision's own:** an entity a chat's audience names being no person (§3:2); a chat whose
audience cannot be read being no person's own (§3:3); reading `set_place_audience` as able to part
a chat's audience from its connection's person, and what that reading can cost (§3's note); a
chat set wider being its person's own too (§4:2), which follows from §2:2; the case table and the
readings of §4 and §5; the list of readers (§6's note); and every wording.

## Consequences

- Every chat the hub holds is the owner's own: a default chat, a sensitive chat and a chat set
  wider alike. A `send_text` call into any of them in the owner's work that is no reply sorts
  `to_self`, which at the starting rows has the same outcome as `to_household` had; a reply still
  sorts `reply`.
- PA no longer takes ADR-0411 §2:3 away from the owner's default chats, as ADR-0424 §3's note would
  have under the check as built.
- Against the check as built, one class changes once PA lands: in the owner's work holding anyone's
  voice, a text into a chat set to anyone is sent without a card, still checked on the check of a
  send. A page's words can so steer a text into it unasked, which ADR-0411's alternative weighed;
  the merged ADR-0415 §5:7 already allowed it as a message to a household member.
- Should the owner narrow `to_household`'s rows, a text that is no reply into any of their own
  chats keeps `to_self`'s.
- Whose a chat is, is still read through its audience: a chat whose audience a command widens past
  its person is read as no person's own until the stored record exists. That is the reading as
  built, not the owner's ruling on such a chat, and not always the stricter: where the owner has
  set `to_self`'s rows stricter than `to_household`'s, such a chat can take a text `to_self` would
  have asked about (§3's note).
- Nothing changes on `main` until PA lands.
- **Revisit** when a second person is admitted, when a command can hand a place over or share it,
  when `set_place_audience` widens a chat's audience, and if the owner rules otherwise a point §8
  lists as the coordinator's or this decision's own.

## Alternatives considered

- **Keep ADR-0424 §3's note, a default chat no person's own.** The owner ruled otherwise (§8).
- **Store whose a place is now**, apart from its connection. Not taken: nothing on `main` can make
  the two differ; a chat a later command widens is read under §3:3 until the record (§7).
- **Read whose a chat is from its connection's thing record** (ADR-0381) rather than its audience.
  Not taken, the coordinator's choice (§8): on `main` both name the owner for every chat, and at
  the starting rows both give every chat the same outcome; read through the audience, a chat whose
  audience a command widens is left with the chats of several people, whose the owner has not been
  asked, rather than given to its connection's person before they rule (§7).
- **Rule whose a chat of several people is.** Not asked of the owner (§7).
