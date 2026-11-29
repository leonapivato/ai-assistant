# 393. Every place has an audience and a start level, every stored record its score, every work its floor and its mark, and a bound sees by score

- Status: Proposed
- Date: 2026-11-29
- Scope: decision D1 of milestone 23, "Every place has an audience, and sends are checked"
  (acceptance [#3798](https://github.com/leonapivato/ai-assistant/issues/3798)), the first of the
  two contract decisions for its audience half: what everything carries. For a hub that admits the
  owner alone, it decides one value for a set of people (§2); a place's audience and start level,
  derived or declared, where they are kept, each kind's, the lapse, and the acts (§3); the score on every
  stored record and how each write sets it (§4); the floor and the mark as values (§5); sight by
  score (§6); its count (§7); one format step for both halves (§8); and the places the two later
  decisions join (§9). §10 records what it does to earlier decisions, §11 the `core` changes, §12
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
  ADR-0298 (§5:1's table, in the addition alone), ADR-0370 (§2:3 and §2:4, each in its reach) and ADR-0390
  (§5:4, in its reach and in the addition alone), as §10 records.

## Context

ADR-0370 gives every place an audience (§2) and every work a floor (§3:1) and a mark (§4:1), which
a task and an approval request record (§4:6); ADR-0372 a start level (§2) and an audience label
(§3); ADR-0390 one score per stored record (§2, §3), by which a bound may see it (§5:4), which
ADR-0392 §7:3 withholds from memories and what names them. Each names the contract changes and
makes none (ADR-0370 §12, ADR-0372 §10, ADR-0390 §10). This decision makes those that say what each
thing carries; the send decision decides what code does with them, and the authority decision
the authority half (§9).

**The code today** (`origin/main` at `1cf4d39bd`). Three kinds declare `Audience.PRIVATE` on their
`ChannelKind`, and nothing reads it. No place has a record but a hub chat's `Conversation`. Every
`RecordEnvelope` carries a `Placement`, defaulting to `ANYONE`, and no other record does. The stores
withhold by home (`SIGHT_MODE` is `WITHHOLD`).

**Words.** A place, its audience, a work's floor, mark and ceiling, and a send are ADR-0370's; a
start level and an audience label ADR-0372's; a score and a stored record ADR-0390's; a home, a
sight, a bound and a bound store ADR-0383's; a link, and a link that cannot be read, ADR-0366's
and ADR-0374 §2:1's. A **place string** is `<channel type>:<instance id>` (ADR-0306 §6), or
`account:<reference>` for an account (ADR-0364 §3:6). A record's **home's people** are those
ADR-0369 §7:1 says `OWNER` denotes for it. The **send decision** is the second contract decision of
milestone 23's audience half and the **authority decision** its authority half's, both unwritten.
A bare section reference, such as §4:2, is to this decision.

## Decision

We will state every set of people in one value; derive a place's audience from who reaches it
where the hub controls that, and keep its start level, and any declaration, in one store; put a required score on every stored record, set by code at each
write; record a work's floor, and keep room for its mark; and have a bound see by score, counted
before it decides.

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

The owner, on 2026-11-29: "How cansomeone the hub cannot identify write into a private chat? If it
has a unidentfied connection, then the prblem is that it was considered a private chat, no?"; on
2026-11-26, "A guest writing in a chat means that chat was already opened to anyone, right?"; and
on 2026-11-27, "the authority should be minimal and I guess the audience would be determined by
the connection, could be really wide or narrow or somewhere in the middle".

> **Normative.** Where the hub controls who reaches a place, its audience is **derived** from who
> reaches it (§3:2); where it does not, its audience is **declared** by a person, or else it is
> anyone. The table gives each kind today's and is what code reads; `ChannelKind.audience`
> retires.

| Kind (place string) | Does the hub control who reaches it? | Its audience |
| --- | --- | --- |
| The hub chat (`conversation:<id>`) | Yes: only its ends write and read it (ADR-0298 §5) | Derived from its ends (§3:2) |
| The line (`telegram:<instance>`) | No: a Telegram chat may hold people the hub cannot see | Declared: the owner, by connecting it (ADR-0323 §12:1) |
| The task scheduler; approvals | Yes: only the owner's surfaces (ADR-0350 §2, ADR-0361 §3:2) | Derived: the owner |
| An email account, the search account, the forecast | Yes: only the owner's surfaces | Derived: the owner |
| A channel no kind declares, such as an informational event's | No | Anyone (ADR-0292 §9:6) |

> **Normative.** A conversation's audience is the people the links of its ends identify, as they
> stand when each message is taken in, and anyone wherever an end has no link. Whether an end has
> a link is read here from the owner's act that admits a device as theirs (ADR-0373 §6:2,
> ADR-0378 §5:2), so a device whose link write failed opens nothing, and where that cannot be read
> the audience is read as the owner alone and nothing changes.

> **Normative.** On a place whose audience is declared, the declaration lapses (ADR-0370 §2:4),
> and its audience and start level read as anyone until the owner sets them again, where a
> message arrives in it by no link or by the link of a person outside it, as code reads its sender
> when the hub first takes it in. A message whose links could not be read (ADR-0374 §2:1, §5:1)
> and a lowering of a link (ADR-0374 §4:1) lapse nothing, and no derived audience lapses.

> **Normative.** Code writes a lapse before it sets the label of the message that made it (§5:1),
> and in the same step admits one held notification to the owner through the notification store,
> from one code-owned producer, saying which place lapsed and that it reads as anyone until they set
> it again; its words are the build's and the next prompt review's.

§3:2 reads who can perceive a place and stands in for no one's link as a sender (ADR-0374 §2:3):
a faulted message's work is still an unidentified sender's (ADR-0374 §2:2). Who may write does not
change: a device with no link is an end only by the owner's act (§3:9), so a stranger writes only
into a chat already anyone's, and nothing lapses there. The line takes input only from its
configured account (ADR-0323 §5:1, §5:2), so its lapse is a safety net. An informational event's
place is revisited with the decision on a connection's own authority.

> **Normative.** No place's audience has a provider as a member: who can perceive a place is
> decided by its own medium, never by where a call's values travel.

The owner, on 2026-09-11: "these withholdings are about not leaking info to people using the
assistant themselves — a house assistant shouldn't repeat things to a roommate or house cleaner —
but I don't care whether that goes to a search provider, that's mostly anonymous and won't affect
my life." What a lookup returns is scored by §4; whether a call is a send, and a send's audience,
are the send decision's.

> **Normative.** Each place's settings are one record of a new store of place settings, keyed by
> its place string: its start level and, for a place whose audience is declared, that declaration
> and whether it has lapsed. A new Protocol states it, and its triad ships in one build lane. A
> place with no record has as its start level its audience (ADR-0372 §2:2) and no lapse.

> **Normative.** `AssistantEngine` gains two members: `places`, listing each place the store holds,
> each conversation and each connection, with its audience, whether derived or declared, its start
> level and any lapse; and `set_start_level`, taking a place string and a level, the place's own
> audience or anyone, which sets the level and, for a declared place, declares its audience again
> as the owner, ending any lapse.

> **Normative.** Both are owner's acts (ADR-0385 §3:6), on the wire as methods of the same names in
> ADR-0298 §5:1's command-or-query row, and on the command line as `assistant place list` and
> `assistant place set <place> --level own|anyone`. No tool a work is offered sets or declares a
> place.

> **Normative.** Naming a device with no link as a conversation's end, or taking the role of a
> device that stays an end, is the owner's own act and opens that conversation to anyone from then
> on (§3:2); the act's answer says so where its surface answers, and `places` shows it, in words
> that are the build's.

A level acts on what is said afterwards and changes no score (ADR-0372 §2:4, ADR-0390 §4:4); the
offer of ADR-0390 §7 is milestone 24's (#3798's third pick).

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

§4:1 keeps one field (ADR-0217 §1), which `_speakable` reads as today (§9); `guard` and `unguard`
stand. §4:4 keeps any deploy from writing a score wider than its work saw, a reply carrying a
private fetch included: one too narrow can be widened later, one too wide cannot be taken back.

### 5. The floor and the mark, as values

> **Normative.** Code fixes a message's audience label once, when the hub first takes it in, the
> hub chat's transcript write or the line's intake, from its place's audience and start level
> then, derived or declared, a lapse it makes included (§3:2 to §3:4); it is that message's score
> where the message is stored, and every later reader reads the recorded label, never the place
> as it stands.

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

§6:2 is narrower than ADR-0390 §5:4: whether a story, a pin or an observation names a memory, or
an episode that does, lies in another store, and no store reads another's (ADR-0289 §1:3). An
episode is judged by the kinds it names; a message it names has a score taking in the episode's
(ADR-0390 §5:5). The one-person promise (AUD-22): a stranger writes only from a device with no link
the owner made a conversation's end, so every message there carries anyone from then (§3:2, §5:1),
the owner's included. The stranger's work (ADR-0383 §6:4) sees by score what was said while a place
took in anyone, that conversation's among it, and nothing else of the owner's; its replies and
episodes join once §4:4 ends. A faulted message's work reads only its own, as milestone 22 built.

### 7. The count, and its mode

> **Normative.** Whether a bound store sees by score or only counts what it would is one new
> `core/types.py` value, beside `SightMode` and apart from it, fixed at construction by the
> composition root and read from no setting or running act; the build that adds sight by score
> counts, and a later build switches it.

> **Normative.** While it counts, a bound store sees by home alone, as built, and each read to
> which sight by score would have added a record writes one log event: the store, the member, the
> reader's kind and bounds as ADR-0383 §11:2 codes them, and how many it would have added, by
> record kind. Sight by score only adds, so no event of a work bound to the owner alone fires.

> **Normative.** The event carries no record's text, no person's words and no identifier, and goes
> to the hub's log alone, as ADR-0383 §11:3 has it. A store bound to the owner's sight writes none
> (ADR-0385 §3:5).

### 8. One format step for both halves

> **Normative.** Each store of §4's table steps its format once for this decision, writing the
> score and §5's fields, and reserves beside each score two names, the **say** and the **level**,
> which this decision writes nothing into and gives no meaning.

> **Normative.** The labels that advance once are `MEMORY_RECORD_FORMAT`, the story store's
> `user_version`, `CONVERSATION_RECORD_FORMAT`, the plan store's schema version, the person-model
> store's and the notification store's, each with ADR-0326 §4's upgrade and test; the store of
> place settings starts at its first label.

One step serves both halves only if both builds land in one release, which this decision does not
order; ADR-0326 binds whatever the authority decision writes there, and their type is its own.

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
> ADR-0298, ADR-0370 and ADR-0390 and in a dated header note on each, atomically with this ADR
> under ADR-0070 and ADR-0082, preserving their ratified bodies. They take effect on its
> ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0217 §3:2, when `DERIVED` is written | In the addition alone: also by a write's rule and the upgrade (§4:1, §4:6) |
| ADR-0217 §3:15's *never on a record already in the store*; §4:1's *no new model seam*; §4:5's *no proposal over records in the store* | In the addition alone: the seam of §4:7 narrows a block of its work's home, stored or not (ADR-0372 §3:6) |
| ADR-0298 §5:1's table | In the addition alone: `places` and `set_start_level` in the command-or-query row (§3:8) |
| ADR-0370 §2:3, a kind's private naming its connection's person | In its reach: a place whose audience is declared; one the hub controls who reaches is derived from who reaches it (§3:1, §3:2) |
| ADR-0370 §2:4, a declaration stopping where a person outside sends | In its reach: a declared place alone, by no link or another person's link; not a message whose links could not be read, nor a lowering (§3:3) |
| ADR-0390 §5:4, sight by score | In its reach: in this milestone, a message and an episode naming nothing but messages and episodes so seen; every other record by its home. In the addition alone: a conversation held with any message of it (§6:2, §6:3) |

Read through and standing: ADR-0370 §2:1, §2:2, §3:1, §4:6, §4:7; ADR-0372 §2, §3, §5:1;
ADR-0390 §2, §3, §5:5, §8; ADR-0392 §7; ADR-0383 §5:4, §6, §7:3, §8:3, §11; ADR-0385 §3:3, §3:5;
ADR-0217 §1:9, §1:10, §3:16, §3:17; ADR-0326 §4; ADR-0374 §2 to §5; ADR-0292 §9:4 to §9:6.

### 11. The `core` changes building it would need

Named so the build is scoped, and made by none of this decision; each is breaking (golden rule 5),
and every name the build's but §3:7's and §3:8's.

- **`core/types.py`:** the people set, its meet and §2:3's function (§2); a place's settings and the
  place string's type (§3:6); `Placement`'s reach as a people set and its required field on every
  type of §4's table, `RecordEnvelope`'s default removed (§4:1, §4:2); the audience label on
  `RecordedChannelTrigger` and `JoinedInput`, and the floor and mark on `EpisodeProcessingRecord`,
  `ScheduledTask` and `ApprovalRequest` (§5); `Sight`'s predicate taking the score, the mode of
  §7:1 and its count (§6, §7). `PlacementReach` retires into the people set.
- **`core/protocols.py`:** one new Protocol, the store of place settings, shipped as a triad
  (§3:6); `AssistantEngine.places` and `set_start_level` (§3:7); and on `MemoryStore`, `StoryStore`,
  `ConversationStore`, `PlanStore`, `PersonModelStore`, `NotificationStore` and `MemoryWriter`, every
  member that mints a record taking its score as a required field or input, and `bound`'s
  obligation to see by score (§6), each conformance suite gaining it.
- **Labels:** §8:2's, and `PROTOCOL_VERSION` once, in the lane that first puts a changed model on
  the wire (ADR-0124 §9:2).

### 12. A build cut

An outline, in order, with what each touches in `core`; the coordinator redraws it.
1. The people set and the place-settings triad (`types`: the set, the settings; `protocols`: the store).
2. The acts, the lapse and inputs' labels (`protocols`: `AssistantEngine`; `types`: the two inputs).
3. The score in memory, the floor and the mark (`types`: `RecordEnvelope`, `EpisodeProcessingRecord`).
4. The score in stories and conversations (`types`: their records; `protocols`: the minting members).
5. The score in plans, the person model and notifications, tasks' and requests' marks (the same).
6. The write sites and the model's seam, in `orchestration/` (no `core` change).
7. Sight by score, counting (`types`: `Sight`, the mode; `protocols`: each `bound`); deploy; switch.

### 13. What this decision leaves to others

- **The send decision:** each point §9 names but the say and the level.
- **The authority decision:** the say and the level, and every other point of the authority half.
- **Milestone 24:** groups, another person's places and records, a person's act on one score and
  the offer (ADR-0390 §4, §7).
- **The memory decision:** ADR-0392 §7 for memories and the records naming one.
- **The next prompt review:** the seam's name and words, and how a model is told a score or a level.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 14. Whose each point is

The owner's: the milestone's order, its drafting and its scope, in the words the Authorization
quotes, which accepted #3798's scope and seven picks and nothing more; and the 2026-09-11 sentence
of §3, with the three sentences of 2026-11-26, 2026-11-27 and 2026-11-29 opening it. **Everything
else is this decision's, the coordinator's proposal under delegated ratification, not an owner
ruling:** the people set and its refusal (§2); that the hub chat's audience is derived from its
ends, read from the owner's admitting act (§3:2, the coordinator's reading of the owner's
sentences, put to the owner beside the alternative of requiring a link to write); the table; the
lapse kept on a declared place alone, never by a fault, and its notice (§3:3, §3:4); that no
provider is an audience member (§3:5, read from the owner's sentence); the store and the acts and
their surfaces (§3:6 to §3:9); the score as `Placement` widened, its field, table, fallback,
upgrade and seam (§4); the floor's and mark's fields (§5); which records are seen by score (§6);
the mode and event (§7); the reserved names (§8); and §9 to §12.

## Consequences

- Every place has an audience and a start level; every stored record a score, its home's people's
  for every record from before.
- A hub chat is anyone's from the moment the owner makes a device with no link one of its ends;
  a stranger there is followed in that chat and reads nothing else of the owner's.
- **Revisit** when a second person or a group is admitted, or if the line's lapse ever fires.

## Alternatives considered

- **A new score field beside `Placement`.** Set aside: ADR-0390 §2:2 forbids a reach beside it.
- **Settings on each kind's own record.** Set aside: most places have none.
- **A kind's "private" names the owner for every place of it**, and a stranger's message lapses it.
  Set aside by the owner's sentence of 2026-11-29: such a chat was never private.
- **Require a link to write** (ADR-0298 §5's Writing row). Set aside: a change to `service/`; a
  browser device with no role could no longer write; and no stranger would remain to follow.
- **A fault lapses its place.** Set aside: it would turn the owner's own chat to anyone.
