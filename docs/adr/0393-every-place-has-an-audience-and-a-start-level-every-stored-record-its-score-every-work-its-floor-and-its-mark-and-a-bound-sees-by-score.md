# 393. Every place has an audience and a start level, every stored record its score, every work its floor and its mark, and a bound sees by score

- Status: Partially superseded by ADR-0399 (§6:2, in its reach: in this milestone a bound sees by score a transcript message alone, with its conversation, and every episode by its home) and ADR-0412 (§4:3, in a message a work sends, *with that place's audience then*: its mark alone; §4:5, for an episode's freezing write: the mark at freezing, not met with its open writes') and ADR-0414 (§2:1, in the addition: viewers may also name an entity; §3:3: a provider is in the audience of what it is sent; §3:6, *the place's own audience or anyone*: any starting viewers that hold the place's audience; §4:7: retired; §5:5's last limb: widening a task's instruction widens what its work holds; §6:1's and §6:3's home limbs: a record is seen by its stamps) and ADR-0422 (§3:7's *owner's acts*, as who makes them: `places` and `set_start_level` are made by whoever a row on their kinds names) and ADR-0424 (§3:2's second sentence: a place with no settings record whose audience is not anyone starts as a default chat, its audience with its carrier and the common providers) and ADR-0444 (§4:4's *and its check of a send*, from the way out's swap: there is no check of a send, and §4:4 has ended wherever the cut's mode decides) and ADR-0458 (§5:1's *once* and §5:5's first limb, *No write widens a mark*, for a widening under its holders' tickets: it widens a message's label and a task's mark)
- Date: 2026-11-29
- Scope: decision D1 of milestone 23, "Every place has an audience, and sends are checked"
  (acceptance [#3798](https://github.com/leonapivato/ai-assistant/issues/3798)), the first of the
  two contract decisions for its audience half: what everything carries. For a hub that admits the
  owner alone, it decides one value for a set of people (§2); a place's audience and start level,
  where they are kept, each kind's, who perceives a conversation, and the acts that set them (§3);
  the score on every stored record and how each write sets it (§4); the floor and the mark as
  values (§5); sight by score (§6); its count (§7); one format step for both halves (§8); and the
  places the two later decisions join (§9). §10 records what it does to earlier decisions, §11 the `core` changes, §12
  the build cut, §13 what it leaves, and §14 whose each point is.
- Authorization: the owner's words, verbatim. On 2026-11-23, "Yes, scope milestone 1", to "Do you
  accept the five-milestone order for the build plan?"; the order is in #3798's first paragraph.
  On 2026-11-28, "Yes, draft it", to "Shall I draft milestone 23's scope now for you to agree?". On
  2026-11-29, "Yes, agreed", to "Do you agree this scope for milestone 23?", the scope being what
  #3798 records with seven picks of the coordinator's, which that answer accepted and nothing more.
  And their standing words of 2026-09-11, quoted in §3. The owner ruled nothing about the values,
  the stores or the seams: every rule below is **the coordinator's proposal under delegated
  ratification, not an owner ruling** (§14). The coordinator assigned 0393 and ratifies it, under
  the owner's delegation, once its reviews are green.
- **Contract-surface decision; a decision only.** This document changes no Protocol, type, field
  or code. It decides `core` types, one new Protocol, and members of `AssistantEngine` and seven store Protocols (§11), so it takes the
  adversarial and the architecture review. Building it is a breaking change under golden rule 5.
- **Partially supersedes** ADR-0217 (§3:2, §3:15, §4:1 and §4:5, each in the addition alone),
  ADR-0298 (§5:1's table, in the addition alone) and ADR-0390 (§5:4, in its reach and in the
  addition alone), as §10 records.
- Partially superseded: 2026-11-29 by [ADR-0399](0399-in-this-milestone-a-bound-sees-by-score-a-message-alone-and-an-episode-by-its-home.md) — §6:2, in its reach: in this milestone a bound sees by score one kind of record, a transcript message, a bound store holding its conversation wherever it holds a message of it; an episode is seen by its home alone, with every other stored record (§6:3), until the later decision on how a memory is written; the words "two kinds of record" and the limb from "; and an `EpisodicMemory`" to the clause's end are superseded (ADR-0399 §2). Every other clause stands. This replacement takes effect on ratification of ADR-0399. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-03 by [ADR-0412](0412-privacy-is-who-may-see-a-thing-and-audience-who-will-see-a-place-a-work-starts-at-its-places-privacy-only-its-own-models-make-it-more-private-and-it-writes-only-where-its-privacy-covers-the-audience.md) — §4:3, in a message a work sends, *with that place's audience then*: its mark alone, met with the records it names (ADR-0412 §6:1). §4:5, for an episode's freezing write alone: the mark at freezing, not met with the placeholder its open writes carry (ADR-0412 §6:1). Every other clause stands. This replacement takes effect on ratification of ADR-0412. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-05 by [ADR-0414](0414-every-block-a-model-is-shown-has-a-stamp-privacy-is-the-viewers-of-every-hold-widening-and-vouching-are-calls-and-a-record-has-holders-in-place-of-a-home.md) — §2:1, in the addition alone: viewers may also name an entity (ADR-0414 §3:1). §3:3: a provider, a carrier among them, is part of the audience of what it is sent (ADR-0414 §6:4). §3:6, in *the place's own audience or anyone*: any starting viewers that hold the place's audience (ADR-0414 §7:2). §4:7: the model's narrowing of a block it was shown retires with `keep_private`, and a model narrows only as it writes, by a field on the writing call (ADR-0414 §5:4, §5:7). §5:5's last limb, for a task: widening a task's instruction widens what its work holds (ADR-0414 §10:11). §6:1's and §6:3's limbs seeing a record by its home: every record is seen by its stamps (ADR-0414 §3:3), these limbs standing as built until the later decision on what the hub's own work may read (ADR-0414 §14:5). Every other clause stands. This replacement takes effect on ratification of ADR-0414. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-06 by [ADR-0422](0422-a-power-is-a-row-in-a-hub-commands-kind-whose-thing-a-command-acts-on-sorts-its-kind-changing-the-tables-is-a-kind-of-its-own-and-deleting-removes-only-ones-own-hold.md) — §3:7's *owner's acts*, as who makes them: `places` and `set_start_level` are made by whoever a row on their kinds names (ADR-0422 §3:3); their place in ADR-0298 §5:1's command-or-query row and on the command line stand. Every other clause stands. This replacement takes effect on ratification of ADR-0422. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-06 by [ADR-0424](0424-every-tool-is-the-hubs-and-shown-in-every-chat-for-now-and-every-place-starts-as-a-default-chat.md) — §3:2's second sentence, *A place with no record has that audience as its start level (ADR-0372 §2:2)*: a place with no settings record has as its starting viewers its audience with its carrier together with `group:common-providers`, so it is a default chat wherever its audience is not anyone (ADR-0424 §3:1, §3:4). §3:2's other sentences stand. Every other clause stands. This replacement takes effect on ratification of ADR-0424. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §4:4's *and its check of a send*: from the way out's swap there is no check of a send and no switch for one, `mark_recorded` answers by the cut's mode alone, and §4:4 has ended wherever that mode decides (ADR-0444 §12:5, §13:2). Every other clause stands. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the way out's swap, its PO-d (ADR-0444 §2:5); until then the clause stands as built. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-12 by [ADR-0458](0458-for-the-length-of-the-build-widening-and-vouching-are-cut-in-seven-and-read-what-adr-0420s-widening-and-vouching-leave-open.md) — for the length of the build alone. §5:1, in *Code fixes a message's audience label once*, and §5:5's first limb, in *No write widens a mark*, for a widening of a stored record under its holders' tickets alone: it is the one write that widens a message's derived label and a task's derived mark, a widened task's later firings reading it, and it changes no occurrence already pushed or running, no floor and no approval request's mark (ADR-0458 §5:8; ADR-0414 §2:7, §10:11). ADR-0414's record above superseded §5:5's last limb alone. Every other clause stands, the rest of §5:5 among them. This replacement takes effect on ratification of ADR-0458. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0370 gives every place an audience (§2) and every work a floor (§3:1) and a mark (§4:1), which
a task and an approval request record (§4:6); ADR-0372 a start level (§2) and an audience label
(§3); ADR-0390 one score per stored record (§2, §3), by which a bound may see it (§5:4), which
ADR-0392 §7:3 withholds from memories and what names them. Each names the contract changes and
makes none (ADR-0370 §12, ADR-0372 §10, ADR-0390 §10). This decision makes those that say what each
thing carries; the send decision decides what code does with them, and the authority decision
the authority half (§9).

**The code today** (`origin/main` at `1cf4d39bd`). The line, the task scheduler and approvals
declare `Audience.PRIVATE` on their `ChannelKind` (`orchestration/channel_kinds.py`), the hub chat
declares none, and nothing reads the field; `CONNECTION_KINDS` and `ACCOUNT_KINDS` list the seven
kinds of connection. No place has a record of its own but a hub chat's `Conversation`, which holds
times and a home. Every `RecordEnvelope` carries a `Placement`, defaulting to reach `ANYONE` with no
setter, and no other record does. The stores withhold by home (`SIGHT_MODE` is `WITHHOLD`).

**Words.** A place, its audience, a work's floor, mark and ceiling, and a send are ADR-0370's; a
start level and an audience label ADR-0372's; a score and a stored record ADR-0390's; a home, a
sight, a bound and a bound store ADR-0383's; a link, and a link that cannot be read, ADR-0366's
and ADR-0374 §2:1's. A **place string** is `<channel type>:<instance id>` (ADR-0306 §6), or
`account:<reference>` for an account (ADR-0364 §3:6). A record's **home's people** are those
ADR-0369 §7:1 says `OWNER` denotes for it. The **send decision** is the second contract decision of
milestone 23's audience half and the **authority decision** its authority half's, both unwritten.
A bare section reference, such as §4:2, is to this decision.

## Decision

We will state every set of people in one value; give each place its kind's audience and keep its
start level in one store of place settings; put a required score on every stored record, set by
code at each write; record a work's floor, and keep room for its mark; and have a bound see by
score, counted before it decides.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0383 §1:2). It admits
> no one, and a group or another person's place, record or bound is milestone 24's.

> **Normative.** Until the lanes it scopes have merged, nothing in it changes what the running hub
> stores, reads, shows, asks or sends; and until §7's switch, what a bound store gives back stays
> as milestone 22 built it.

### 2. One value for a set of people

> **Normative.** A place's audience, its start level, a score, a floor and a mark are each one
> value of one new `core/types.py` model, the **people set**: anyone, or named people and groups,
> each by its identity id, none, one or several.

> **Normative.** The people set's meet is ADR-0369 §7:3's, as one `core` function: anyone met with
> any set is that set; otherwise it names each group both name and each person both name, and a
> set naming no one is a value.

> **Normative.** In this milestone every writer refuses a people set naming a group, or any
> person but the owner, through one `core` function, as ADR-0383 §2:3 refuses a home; so the sets
> written are anyone, the owner, and no one.

A record's home's people are written by name: the owner, for the owner's domain and the hub's
shared things alike (ADR-0369 §7:1). Naming a group later changes no stored shape (ADR-0383 §2:2).

### 3. A place's audience and start level

> **Normative.** Each place's settings are one record of a new store of place settings, keyed by
> its place string, holding its start level alone. A new Protocol states it, and its triad ships
> in one build lane.

> **Normative.** A place's audience is what its kind declares for it (ADR-0370 §2:3; the table
> below), and nothing derives it. A place with no record has that audience as its start level
> (ADR-0372 §2:2). `ChannelKind.audience` stays the kind's declaration and is what this reads; a
> kind no `ChannelKind` declares reads as the table gives it.

| Kind (place string) | Who can perceive a place of it | Declared audience |
| --- | --- | --- |
| The hub chat (`conversation:<id>`) | The devices chosen for it (ADR-0292 §9:4) | Private: the owner |
| The line (`telegram:<instance>`) | The one chat the settings name (ADR-0323 §12:1) | Private: the owner |
| The task scheduler; approvals | No one but through the owner's surfaces (ADR-0350 §2, ADR-0361 §3:2) | Private: the owner |
| An email account, the search account, the forecast | The account's own pages, the person it belongs to (ADR-0381) | Private: the owner |
| A channel no kind declares, such as an informational event's | Not bounded (ADR-0292 §9:6) | Anyone |

> **Normative.** No place's audience has a provider as a member: who can perceive a place is
> decided by its own medium, never by where a call's values travel.

The owner, on 2026-09-11: "these withholdings are about not leaking info to people using the
assistant themselves — a house assistant shouldn't repeat things to a roommate or house cleaner —
but I don't care whether that goes to a search provider, that's mostly anonymous and won't affect
my life." So a search's query is perceived by no audience of the hub's, and what a lookup returns is
scored by §4. Whether any call is a send, and a send's audience, an email's addresses included, are
the send decision's.

The owner, on 2026-11-29, of a draft letting a message by no link open a private chat to anyone:
"How cansomeone the hub cannot identify write into a private chat? If it has a unidentfied
connection, then the prblem is that it was considered a private chat, no?" Then, told that a
browser device with no link can be made an end of a conversation and write there: "for simplicity
sake, maybe treat unlinked device as me, since we are probably going to change it, right?"

> **Normative.** A device the owner made an end of a conversation counts as the owner's for who
> can perceive that conversation, whatever link it has, as choosing it is the owner's statement
> that its screen is private, whatever the device (ADR-0293 §3:1 to §3:3): the owner's own act
> put it there (ADR-0385 §3:6), the assistant adds none (ADR-0293 §3:4), and the hub admits the
> owner alone (§1:2). This reads who can perceive the place and decides nothing of who is
> speaking: the sender of such a device's messages stays what milestone 20 built (ADR-0378 §5:2,
> ADR-0368 §3), until the decision that changes what links a device.

> **Normative.** No build of this milestone writes a lapse, and no fault changes a place's
> settings. ADR-0370 §2:4 stands as merged and has no case here: in the hub chat every end counts
> as the owner's (§3:4); the line takes in only the private chat of the account the owner named
> (ADR-0323 §5:1, §5:2, §12:1); and every other kind is reached only through the owner's surfaces.

> **Normative.** `AssistantEngine` gains two members: `places`, listing each place the store holds,
> each conversation and each connection, with its audience and start level; and
> `set_start_level`, taking a place string and a level, the place's own audience or anyone, which
> sets the level and nothing else.

> **Normative.** Both are owner's acts (ADR-0385 §3:6), on the wire as methods of the same names in
> ADR-0298 §5:1's command-or-query row, and on the command line as `assistant place list` and
> `assistant place set <place> --level own|anyone`. No tool a work is offered sets a level.

### 4. The score on every stored record

> **Normative.** A score is `Placement`, its reach widened from `PlacementReach` to the people
> set (ADR-0217 §1:9, §1:10, ADR-0390 §8): `ANYONE` becomes anyone and `OWNER` the home's people
> by name. Its setter and its instant stand as ADR-0217 §3 orders them, a score narrower than
> anyone set by a write's rule being `DERIVED`.

> **Normative.** The score is a required field with no default on each record type the table
> below names, so no write can leave it out (ADR-0383 §5:4); `RecordEnvelope`'s default of
> `ANYONE` is removed.

| Store (file) | Records carrying a score |
| --- | --- |
| Memory (`memory.db`) | `EpisodicMemory`, `Memory`, through `RecordEnvelope` |
| Stories (`stories.db`) | `StoryHeader`, each `StoryNote` and each `StorySummaryVersion`; a log line carries the score of the record it logs |
| Conversations (`conversations.db`) | `Conversation`, `TranscriptMessage` and `NewMessage` |
| Plans (`plans.db`) | `ActivationEffect`, `ObservationRecord`, `ScheduledTask`, `ApprovalRequest` |
| Person model (`person_model.db`) | The profile, each `Pin`, `StyleMark` and `PersonSuggestion`, and each `ProfileChange` |
| Notifications (`notifications.db`) | `HeldNotification` |

> **Normative.** Code sets each score at its write as ADR-0390 §3 has it: a message a person says
> takes its place's start level then, and a message no person sent the same (ADR-0372 §3:1); a
> message a work sends, its mark with that place's audience then (ADR-0372 §3:2); every other
> record a work writes, its mark then, its episode the mark at freezing and, while open, as it
> stands (ADR-0372 §3:3); a producer's or a run's record, the meet of the scores of what it was
> written from (ADR-0372 §3:4, ADR-0390 §3:3); and a record brought in outside any work, a
> `Conversation` a device starts among them, its home's people (ADR-0390 §3:4).

> **Normative.** Until the send decision's keeping of the mark and its check of a send are both
> built, a work's mark is not recorded, and every record a work writes, a message it sends
> included, is scored for the home's people of the record written, whatever §4:3 would give it.

> **Normative.** A write that changes or folds a record gives it the meet of the score it had and
> the score its own rule gives (ADR-0390 §3:2), `Placement.folded_with` and `narrowest_of` being
> that meet; and the store narrows each record naming one it narrows, in the same step, as ADR-0390
> §5:5 has it and ADR-0392 §7:1 leaves it.

> **Normative.** Each store's upgrade writes the home's people as the score of every record it
> holds (ADR-0390 §3:5): with the setter and instant it had where its reach was `OWNER`, and setter
> `DERIVED` with no instant otherwise. No record from before the upgrade is anyone's.

> **Normative.** A model of a work narrows a score through one seam: a built-in call planning is
> offered, naming one block it was shown by its label (ADR-0307 §7) or one record its work is
> writing, which narrows that block's score, setter `PROPOSED`, to the home's people (ADR-0372
> §3:6, §3:7). The call is allowed by a default grant at a bar of none, as narrowing is free
> (ADR-0390 §4:2).

> **Normative.** Code refuses that call, writing nothing, where the block is of a home other than
> the one its work's records land in, its label was not shown in that round, or the narrowing would
> leave the score where it is or widen it; and no model, instruction or input widens a score
> (ADR-0372 §3:8).

§4:1 keeps one field, ADR-0217 §1's own ground, which `_speakable` reads as today (§9); with every
pass's posture bounded, the upgrade changes nothing a pass is shown. `guard` and `unguard` stand,
ADR-0390 §8's acts on a memory's score. §4:4 keeps any deploy from writing a score wider than its
work saw, a reply carrying a private fetch into a chat set to anyone included: one too narrow a
person can widen later, one too wide cannot be taken back. The seam's words are the next prompt
review's; the observer's proposal (ADR-0217 §4) stands.

### 5. The floor and the mark, as values

> **Normative.** Code fixes a message's audience label once, when the hub first takes it in, the
> hub chat's transcript write or the line's intake, as its place's start level then; it is that
> message's score where the message is stored, and every later reader reads the recorded label,
> never the place's start level as it stands.

> **Normative.** Each input a work holds records its messages' labels, `RecordedChannelTrigger`
> and each `JoinedInput` gaining them, and its floor is their meet (ADR-0372 §5:1); an input no
> person sent records its place's start level when it arrived (ADR-0372 §3:1).

> **Normative.** `EpisodeProcessingRecord` gains the work's **floor**, the meet of its inputs'
> floors (ADR-0372 §5:1), written when its facts are first recorded and met again at each join;
> and its **mark**, absent until the send decision's keeping writes it.

> **Normative.** `ScheduledTask` and `ApprovalRequest` each gain a **mark**, beside their score:
> the mark the setting or asking work carried, or, while §4:4 holds, its home's people; and one
> written before the field is read as the person it is for (ADR-0370 §4:6, §4:7).

> **Normative.** No write widens a mark or a floor, and no model sets either (ADR-0370 §4:5); a
> person's act on a task's or a request's score, who may see the record, changes neither its mark,
> what its setting work saw, nor its floor.

### 6. Sight by score

> **Normative.** `Sight`'s one predicate (ADR-0383 §7:3) also takes a record's score, and a bound
> sees a record by its home or by its score, as ADR-0390 §5:4 rules: a person bound where they
> are named in the score or it is anyone; a no-one or an anyone bound where it is anyone; a group
> bound where it takes in each member; and a domain bound by its home alone. The owner's sight
> (ADR-0385 §3:3) sees by home alone.

> **Normative.** In this milestone a bound sees by score two kinds of record and no other: a
> `TranscriptMessage`, a bound store holding its `Conversation` wherever it holds a message of it;
> and an `EpisodicMemory` every record of whose names, by any of ADR-0383 §8:3's names, a story
> link or a shown record included, is a `TranscriptMessage` or an episode itself seen by score,
> which the memory store decides from the recorded kinds of those names and its own records alone.

> **Normative.** Every other stored record is seen by its home alone, those ADR-0392 §7:3 names
> among them, and each keeps its score, which still bounds where it may be sent (ADR-0390 §2:2).

§6:2 is narrower than ADR-0390 §5:4: whether a story, a note, a pin or an observation names a
memory, or names an episode that does, lies in another store's records, and no store reads
another's (ADR-0289 §1:3). An episode is judged by what kinds it names, so none seen by score names
a story, a memory or any record seen by home alone; a message it names is seen wherever it is, its
score taking in the episode's (ADR-0390 §5:5). Until §4:4 ends, every other record a work writes
is scored for its home's people, so seeing it by score would add nothing.

**The one-person promise (AUD-22) is not delivered by this decision.** With nothing derived and
no lapse, what a bound sees by score is what was said in a place while the owner had set its
start level to anyone (§5:1), and, once §4:4 ends, what works there wrote. A sender milestone 20
leaves unidentified, writing in a chat at the owner's level, still reads only its own, its chat's
earlier messages withheld, as milestone 22 built it (ADR-0383 §6:4). The promise waits for the
decision that changes what links a device, or for milestone 24.

### 7. The count, and its mode

> **Normative.** Whether a bound store sees by score or only counts what it would is one new
> `core/types.py` value, beside `SightMode` and apart from it, fixed at construction by the
> composition root and read from no setting or running act; the build that adds sight by score
> counts, and a later build switches it.

> **Normative.** While it counts, a bound store sees by home alone, as built, and each read to
> which sight by score would have added a record writes one log event: the store, the member, the
> reader's kind and bounds as ADR-0383 §11:2 codes them, and how many it would have added, by
> record kind.

> **Normative.** The event carries no record's text, no person's words and no identifier, and goes
> to the hub's log alone, as ADR-0383 §11:3 has it. A store bound to the owner's sight writes none
> (ADR-0385 §3:5).

Sight by score only adds: each bound sees by home or by score, so nothing is withheld that is not
today. The evidence before the switch is that no event of a work bound to the owner alone fires.

### 8. One format step for both halves

> **Normative.** Each store of §4's table steps its format once for this decision, writing the
> score and §5's fields, and reserves beside each score two names, the **say** and the **level**,
> which this decision writes nothing into and gives no meaning.

> **Normative.** The labels that advance once are `MEMORY_RECORD_FORMAT`, the story store's
> `user_version`, `CONVERSATION_RECORD_FORMAT`, the plan store's schema version, the person-model
> store's and the notification store's, each with ADR-0326 §4's upgrade and test; the store of
> place settings starts at its first label.

One step serves both halves only where the authority decision's build lands in the same release
as this one's, which this decision does not order. Otherwise the reserved names keep its records
beside the score, and ADR-0326 binds whatever it writes there, its own upgrade, test and refusal
of an earlier build included; their type, meaning and compatibility are wholly its own.

### 9. Where the two later decisions join

> **Normative.** This decision decides none of the following, each the send decision's but the
> last, the authority decision's, and each joins at the place named: how code keeps the mark, at
> §5:3's `mark` and §4:4's end; what becomes of the posture, `owner_records`,
> `admits_owner_placed` and `SummaryVisibility`, at §4:1's score; which calls are sends, a send's
> audience, the check and its card, at §3's settings and §5:4's marks; the re-run and its fields,
> at §5:3's record; the counts for sends and re-runs, beside §7; and the say and the level, at
> §8's names.

### 10. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0217,
> ADR-0298 and ADR-0390 and in a dated header note on each, atomically with this ADR
> under ADR-0070 and ADR-0082, preserving their ratified bodies. They take effect on its
> ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0217 §3:2, when `DERIVED` is written | In the addition alone: also by a write's rule and the upgrade (§4:1, §4:6) |
| ADR-0217 §3:15's *never on a record already in the store*; §4:1's *no new model seam*; §4:5's *no proposal over records in the store* | In the addition alone: the seam of §4:7 narrows a block of its work's home, stored or not (ADR-0372 §3:6) |
| ADR-0298 §5:1's table | In the addition alone: `places` and `set_start_level` in the command-or-query row (§3:7) |
| ADR-0390 §5:4, sight by score | In its reach: in this milestone, a message and an episode naming nothing but messages and episodes so seen; every other record by its home. In the addition alone: a conversation held with any message of it (§6:2, §6:3) |

Read through and standing: ADR-0370 §2:1 to §2:4, §3:1, §4:6, §4:7; ADR-0372 §2, §3, §5:1;
ADR-0390 §2, §3, §5:5, §8; ADR-0392 §7; ADR-0383 §5:4, §6, §7:3, §8:3, §11; ADR-0385 §3:3, §3:5;
ADR-0217 §1:9, §1:10, §3:16, §3:17; ADR-0326 §4; ADR-0374 §2 to §5; ADR-0199 §1:2, §1:4;
ADR-0292 §9:4 to §9:6; ADR-0293 §3; ADR-0323 §5:1, §5:2, §12:1; ADR-0368 §3; ADR-0378 §5:2.

### 11. The `core` changes building it would need

Named so the build is scoped, and made by none of this decision. Golden rule 5 makes each breaking.

- **`core/types.py`:** the people set, its meet and §2:3's function (§2); a place's settings and the
  place string's type (§3:1); `Placement`'s reach as a people set and its required field on every
  type of §4's table, `RecordEnvelope`'s default removed (§4:1, §4:2); the audience label on
  `RecordedChannelTrigger` and `JoinedInput`, and the floor and mark on `EpisodeProcessingRecord`,
  `ScheduledTask` and `ApprovalRequest` (§5); `Sight`'s predicate taking the score, the mode of
  §7:1 and its count (§6, §7). `PlacementReach` retires into the people set.
- **`core/protocols.py`:** one new Protocol, the store of place settings, shipped as a triad
  (§3:1); `AssistantEngine.places` and `set_start_level` (§3:6); and on `MemoryStore`, `StoryStore`,
  `ConversationStore`, `PlanStore`, `PersonModelStore`, `NotificationStore` and `MemoryWriter`, every
  member that mints a record taking its score as a required field or input, and `bound`'s
  obligation to see by score (§6), each conformance suite gaining it.
- **Labels:** §8:2's, and `PROTOCOL_VERSION` once, in the lane that first puts a changed model on
  the wire (ADR-0124 §9:2).

Every other name is the build's.

### 12. A build cut

An outline, in order, each with what it touches in `core`; the coordinator redraws it.

1. The people set and the place-settings triad (`types`: the set, the settings; `protocols`: the store).
2. The acts and inputs' labels (`protocols`: `AssistantEngine`; `types`: the two inputs).
3. The score in memory, the floor and the mark (`types`: `RecordEnvelope`, `EpisodeProcessingRecord`).
4. The score in stories and conversations (`types`: their records; `protocols`: the minting members).
5. The score in plans, the person model and notifications, tasks' and requests' marks (the same).
6. The write sites and the model's seam, in `orchestration/` (no `core` change).
7. Sight by score, counting (`types`: `Sight`, the mode; `protocols`: each `bound`); deploy; switch.

### 13. What this decision leaves to others

- **The send decision:** each point §9 names but the say and the level.
- **The authority decision:** the say and the level, and every other point of the authority half.
- **Milestone 24:** a group, another person's place or record, a person's act on one record's
  score, the offer when sharing changes (ADR-0390 §4, §7), and declaring an audience naming people.
- **The memory decision:** ADR-0392 §7 for memories and the records naming one.
- **The decision that changes what links a device:** what an end with no link is, §3:4 with it,
  and the one-person promise (§6).
- **The lapse** (ADR-0370 §2:4): built with the first place a person outside its audience can
  write in, with a notice to the owner (the coordinator's and the review session's pick, not ruled).
- **The next prompt review:** the seam's name and words, and how a model is told a score or a level.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 14. Whose each point is

The owner's: the milestone's order, its drafting and its scope, in the words the Authorization
quotes, which accepted #3798's scope and seven picks and nothing more; and §3's three sentences,
the last put as a question. **Everything else is this decision's, the coordinator's proposal
under delegated ratification, not an owner ruling:** the people set and its refusal (§2); the
store of place settings and its table; that no provider is an audience member (§3:3, read from
the 2026-09-11 sentence); §3:4's words, written from the last; that no lapse is built and no fault
changes a place's settings (§3:5, the latter the coordinator's ruling that a fault is not a person
arriving), and §13's line on the lapse; the acts and their surfaces (§3:6, §3:7); the score as
`Placement` widened, its required field, its table, the home's people until the mark is kept, the
upgrade, and the seam and its refusals (§4); the floor's and mark's fields, and a task's mark
beside its score (§5); which records are seen by score, and a conversation with its messages (§6);
the mode and the event (§7); the reserved members (§8); and §9 to §12.

## Consequences

- Every place has its kind's audience and a start level the owner lists and sets; one nobody sets
  is as today. Only the owner's own act opens a place to anyone.
- Every stored record says who may see it; every record from before is its home's people's.
- **Revisit** with the decision on what links a device, and when a second person is admitted.

## Alternatives considered

- **A new score field beside `Placement`.** Set aside: ADR-0390 §2:2 forbids a reach beside the
  score, and two fields invite writing one and not the other (ADR-0217 §1).
- **A place's settings on each kind's own record.** Set aside: the line's chat, the schedule,
  approvals and accounts have none, and `ThingRecord` is written once.
- **A conversation's audience derived from its ends' links.** Set aside: it reverses ADR-0199 §1:4
  and ADR-0292 §9:5, and the owner chose the simple rule until device links are redone (§3).
- **A link required to write.** Set aside: it changes who may write, milestone 20's (ADR-0378
  §5:2), and shuts out a browser the owner chose until it is given a roster role.
- **A fault or a stranger lapsing a place.** Not built here (§3:5, §13): a fault would turn the
  owner's own chat to anyone, and no place of this milestone lets a stranger in.
