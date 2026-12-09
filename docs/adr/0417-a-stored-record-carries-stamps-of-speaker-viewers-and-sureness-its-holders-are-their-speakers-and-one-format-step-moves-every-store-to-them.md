# 417. A stored record carries stamps of speaker, viewers and sureness, its holders are their speakers, and one format step moves every store to them

- Status: Partially superseded by ADR-0419 (§6's table, the `Profile` row's *Carries* and *What goes into it* cells: one score over its parts, each field it sets a part carrying the score of the change that set it) and ADR-0422 (§4:10's *which are its holders*, §7:1 and §7:5, each in the addition alone: a stored record stores, beside its stamps, the speakers who withdrew from it by deleting, and its holders and a holder's slice leave them out) and ADR-0428 (§8:8's first limb, for §8:3's seven dropping stores alone: the upgrades those stores carried before the format step may leave the tree, and where a store's leave, its format step drops a file at any earlier label whole) and ADR-0433 (§6's table, the `StoryHeader` row's *What goes into it* cell, in *and of each write since, taken together*, for the length of the build: a later write narrows the header's privacy and adds no speaker) and ADR-0434 (§4:13 and the law §4's closing paragraph names for it, and §6's table, the `EpisodicMemory` row's *What goes into it* cell, in *Its parts' scores*, each for an episode, for the length of the build: a re-run episode takes in no stamp of a version its re-run replaced, and what a write adds while its work stands at none holds every person's stamp as Unknown) and ADR-0435 (§4:13, the law §4's closing paragraph names for it, and §6's table, the `EpisodicMemory` row's *What goes into it* cell, in *Its parts' scores*, each for an episode and in the addition alone, for the length of the build: a write of a re-run episode also leaves out every stamp of its first pass's run of recall, an episode takes a run of recall in from the first write at which the work's say, as the build counts it, takes in what that run showed, and at a write at which its work stands at none the score holds besides, for each person the stored episode's score holds, one stamp of that person at that person's lowest sureness with the write's own privacy as viewers, in place of keeping the stamps earlier writes stored) and ADR-0436 (§6's table, the `StoryHeader` row's *What goes into it* cell, for a split's new story when minted, for the length of the build: it takes the score of the story it is split from narrowed to the privacy of the score the split is given, and none of that score's speakers) and ADR-0438 (§6's table, in the *What goes into it* cells of the rows for `TranscriptMessage, NewMessage`, `StoryHeader`, `StoryNote, StoryFirstNote`, `ActivationEffect`, `ScheduledTask, TaskSpawn`, `ApprovalRequest` and `ProfileChange, Pin, StyleMark, PersonSuggestion`, each for a record a work writes and for the length of the build: beside the activation's score the record takes in the score the build gives it, its work's say and level converted at the build's privacy, a call run under a ticket's taking its work's beside its tapper's, never its tapper's alone; at a write at which its work stands at none the activation's persons' stamps are held as Unknown at their viewers; and a ticket's text keeps the build's score until the lane that builds its send's records) and ADR-0446 (§6:2, for a `channel_item` referent holding a text and stored with no score before the memory store's step that first requires one: it takes its trigger's stored score where its window came with that trigger, and otherwise its own understanding version's score taken together with its episode's stored score, a bound on its text's score and not that score)
- Date: 2026-12-06
- Scope: the first contract decision of the one build of ADR-0413, ADR-0414 and the permissions
  decision. It fixes the types and stored shapes that build needs and decides nothing about how the
  product behaves that ADR-0413 and ADR-0414 have not decided. It states its status and scope
  (§1); sureness (§2); speakers, viewers and one identifier scheme (§3); a stamp, a score and a
  CUB (§4); identities that are not people (§5); what each stored record carries (§6); holders in
  place of a home (§7); the format step (§8); a rule for the length of the build (§9); ADR-0393
  §2:3's refusals (§10); then worked examples (§11), the contract surface (§12), earlier decisions
  (§13), what building it would need (§14), what it leaves (§15), the questions for the owner (§16)
  and whose each point is (§17).
- Authorization: the owner's words to the coordinator on 2026-12-06 (UTC), "do the one build, no
  milestone needed, can you ratify when the permissions is done and work overnight": one build of
  ADR-0413, ADR-0414 and the permissions decision, under no milestone. The coordinator assigned
  0417 and ratifies this decision under the owner's standing delegation of 2026-10-21; the owner
  has not read it and is told what it accepted. The owner ruled none of its types or shapes:
  **every rule below that is not a quotation of a merged clause or of the owner is this
  decision's own** (§17), and §9 is the coordinator's ruling, written as this decision's own.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code, and builds, wipes and migrates nothing. It decides `core/types.py` values and functions,
  the stored shape of every store that holds a say, a level, a placement or a home, and members of
  `IdentityStore` and of the store Protocols that mint records (§12), so it takes the adversarial
  and the architecture review. Building it is a breaking contract change under golden rule 5,
  landed by later lanes, each a triad change where it touches a Protocol (§14).
- **Supersedes and amends nothing.** It writes no header note on any earlier ADR (§13).
- Partially superseded: 2026-12-06 by [ADR-0419](0419-the-profile-keeps-its-parts-each-field-it-sets-carries-the-score-of-the-change-that-set-it.md) — §6's table, the `Profile` row's *Carries* and *What goes into it* cells: the profile is a combined CUB whose parts are the fields it sets, each carrying the score of the `ProfileChange` that set its value, and its score is theirs with the hub's stamp (ADR-0419 §2). Every other clause, row and cell stands, §8:3 and §12 among them; ADR-0419 §4 also records that §6's rows for learning's records do not settle how a returned job stamps what it writes, and changes no cell of them. This replacement takes effect on ratification of ADR-0419. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-06 by [ADR-0422](0422-a-power-is-a-row-in-a-hub-commands-kind-whose-thing-a-command-acts-on-sorts-its-kind-changing-the-tables-is-a-kind-of-its-own-and-deleting-removes-only-ones-own-hold.md) — §4:10's *which are its holders*, §7:1 and §7:5, each in the addition alone: a stored record stores, beside its stamps, the list of speakers who withdrew from it by deleting, and its holders and a holder's slice leave them out (ADR-0422 §9:1, §9:3). `Stamp`, `Viewers`, `privacy_of` and `scores_together` stand untouched. §7:6's and §15's powers matters are answered by ADR-0422. Every other clause stands. This replacement takes effect on ratification of ADR-0422. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Restored in part: 2026-12-07 by [ADR-0426](0426-nothing-lapses-a-command-has-no-catch-all-kind-and-in-place-of-deleting-a-person-removes-themselves-as-a-viewer.md) — ADR-0422's addition to §4:10, §7:1 and §7:5 is itself replaced: those clauses stand again whole, a record's holders being the speakers of its stamps and a holder's slice every record carrying a stamp of theirs, a person who removed themselves as a viewer of the record included. The stored record keeps, beside its stamps, the list of people who removed themselves as viewers of it, which is neither its holders nor a home (ADR-0426 §4:2, §4:5). `Stamp`, `Viewers`, `privacy_of` and `scores_together` stand untouched. This takes effect on ratification of ADR-0426. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0428](0428-the-build-deploys-onto-a-fresh-data-directory-the-owners-hub-is-the-only-one-and-the-older-upgrades-of-the-seven-dropping-stores-may-leave-the-tree.md) — §8:8's first limb, "The format step removes no upgrade already in the tree", for memory, conversations, stories, plans, the person model, notifications and the outbox alone: on the owner's answers of 2026-12-07 (UTC) to §16's second, third and fourth questions, recorded on #3998, the upgrade steps those stores carried before the format step may be removed, all of a store's at once, and where they are, its format step drops every record of a file at any earlier label that store upgraded before, without running an earlier step, leaving the store as §8:3 leaves it (ADR-0428 §2, §3, §4). §8:8's second limb binds a store that keeps its older steps; Telegram intake and place settings keep every upgrade (§8:4), and §8:3 to §8:7, §8:9 and §9:5 stand. Every other clause stands. This replacement takes effect on ratification of ADR-0428. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0433](0433-for-the-length-of-the-build-a-later-write-to-a-stored-story-or-notification-narrows-its-privacy-and-adds-no-speaker.md) — §6's table, the `StoryHeader` row's *What goes into it* cell, in *and of each write since, taken together*, from the format step until a consumer lane builds that row whole, and at the latest until the last lane: a write to a stored header after it is minted adds, for each speaker its score already holds, one stamp of that speaker at its lowest sureness with the write's privacy as viewers, and takes none of the write's speakers; a note's write leaves the header as it is (ADR-0433 §2:1 to §2:3, §3:1). A header's score when minted, every other row and every other clause stand. This replacement takes effect on ratification of ADR-0433. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0434](0434-for-the-length-of-the-build-an-episodes-score-takes-in-no-stamp-of-a-version-its-re-run-replaced-and-no-persons-stamp-while-its-work-stands-at-none.md) — §4:13, the law §4's closing paragraph names for it, and §6's table, the `EpisodicMemory` row's *What goes into it* cell, in *Its parts' scores*, each for an episode, from the format step until a consumer lane builds §4:13 whole for the episode, and at the latest until the last lane: a write of a re-run episode takes in no stamp of a version of understanding its re-run replaced, nor of its referents, its privacy staying met with the first pass's on stamps of speakers it already holds; at a write at which its work stands at none, what the write adds from its parts holds every person's stamp as Unknown at the same viewers; and no write drops or re-holds a stamp an earlier write stored (ADR-0434 §2, §3, §4:1). Every other stamp of every part is in the episode's score, each part keeps its own score whole, and every other clause stands. This replacement takes effect on ratification of ADR-0434. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0435](0435-a-re-run-episode-leaves-out-its-first-passs-run-of-recall-too-and-a-write-at-none-keeps-each-stored-person-at-its-own-viewers.md) — §4:13, the law §4's closing paragraph names for it, and §6's table, the `EpisodicMemory` row's *What goes into it* cell, in *Its parts' scores*, each for an episode, in the addition alone, for as long as the ADR-0434 record above holds: they give way further, a write of a re-run episode taking into its score no stamp of its first pass's run of recall, an episode taking a run of recall in from the first write at which the work's say, as the build counts it, takes in what that run showed, and a write at which its work stands at none holding besides, for each person the stored episode's score holds, one stamp of that person at that person's lowest sureness in it with the write's own privacy as viewers, §4:3 adding the person where it forces it, in place of keeping whole the stamps earlier writes stored (ADR-0435 §2, §3). The record above of what a re-run episode leaves out and of no write dropping or re-holding a stored stamp reads with this one. Every other clause stands. This replacement takes effect on ratification of ADR-0435. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-07 by [ADR-0436](0436-for-the-length-of-the-build-a-narrowing-is-exact-by-a-hold-of-the-hubs-a-runs-score-is-its-works-say-and-level-with-its-shown-and-a-splits-new-story-keeps-its-sources-speakers.md) — §6's table, the `StoryHeader` row's *What goes into it* cell, for a split's new story when minted, from the format step until the last lane: the story a split mints takes the score of the story it is split from, narrowed to the privacy of the score the split is given by a stamp under each of that story's speakers and, where needed, a hold of the hub's, and none of that score's speakers (ADR-0436 §2, §4:1). The ADR-0433 record above, that a header's score when minted stands, reads with this one; a header `create` mints, every other row and every other clause stand. This replacement takes effect on ratification of ADR-0436. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0438](0438-for-the-length-of-the-build-a-works-writes-carry-the-activations-score-beside-the-one-the-build-gives-them-a-confirmed-calls-among-them.md) — §6's table, in the *What goes into it* cells of the rows for `TranscriptMessage, NewMessage`, `StoryHeader`, `StoryNote, StoryFirstNote`, `ActivationEffect`, `ScheduledTask, TaskSpawn`, `ApprovalRequest` and `ProfileChange, Pin, StyleMark, PersonSuggestion`, each for a record a work writes, from the writes lane until nothing reads a derived say, level, home or placement of that store's records, and at the latest until the last lane: such a record carries the activation's score as it stands at the write, the union of what the work's fold takes in at the moment it takes it in, taken together with the score the build gives that write, §9's conversion of the work's say and level at the privacy the build gives it, with the hub's stamp where the build adds it, and a call run under a ticket takes its work's say and level beside its tapper's voice at the tap's strength, never its tapper's voice alone; at a write at which its work stands at none (ADR-0434 §3:1) the activation's score is taken in with every person's stamp held as Unknown at that stamp's viewers; and a ticket's text, the `TranscriptMessage` a `send_text` call run under a ticket writes, keeps the build's score as built until PO builds ADR-0420 §5:4 for it (ADR-0438 §2, §3:1 to §3:4, §4). The rows for runs, the episode and a later write to a stored story stand as earlier records leave them, and every other clause stands. This replacement takes effect on ratification of ADR-0438. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-09 by [ADR-0446](0446-a-channel-items-referent-stored-without-its-score-takes-its-triggers-where-its-window-came-with-the-trigger-and-its-versions-with-its-episodes-otherwise.md) — §6:2, for a `channel_item` referent whose excerpt is not empty and which was stored with no score before the memory store's upgrade step that first requires one: that step, and any later one meeting such a referent, gives it its episode's stored trigger's score where it names an item that trigger supplied in its context, and otherwise the score of the understanding version holding it taken together with its episode's own stored score, a bound on its text's score and not that score (ADR-0446 §2). A referent written from that step on carries its text's own score as §6:2 has it, and no stored episode's own score moves (ADR-0446 §1:3, §4:2). Every other clause stands. This replacement takes effect on ratification of ADR-0446. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0413 states the authority rules: a voice is a speaker at a sureness or Unknown, a score is a
set of voices, and confirmed is never stored. ADR-0414 states the privacy rules on the same value:
every block a model is shown, a **CUB**, carries a **stamp** of speaker, viewers and sureness, a
record's privacy is whoever is in the viewers of every hold, and a record has holders in place of
a home. Both are decisions only. ADR-0413 §11 and ADR-0414 §20 name what building them would
change; ADR-0414 §1:3 makes the stored-shape change once, "for authority and privacy together, by
the build that builds this decision"; and ADR-0414 §1:4 leaves what becomes of stored data to the
owner when a build is planned.

The owner directed that build on 2026-12-06 (Authorization). Several lanes will implement it, and
each would otherwise invent a shape for the same values. This decision fixes those shapes once, so
the lanes implement one text.

**What is built today**, read at `main` `377934495`. In `core/types.py`: `Sureness`, a closed
ordered enum of `none`, `weak`, `normal` and `strong`; `InputSender`, a sender's person id or none,
at a `Sureness`, with a `links_unread` mark; `Say`, people by identity id with a `stranger` flag,
never empty; `AddsNoOne` and `LowersNothing`, one-member enums whose `ADDS_NO_ONE` and
`LOWERS_NOTHING` fill a `SayField` (`Say | AddsNoOne`) and a `LevelField`
(`Sureness | LowersNothing`); `said_taken_together`, the one fold of says and levels; `PeopleSet`,
anyone or named people and groups, with its meet `people_meet`; `Placement`, a record's score, a
`PeopleSet` reach with a setter and an instant; `RecordHome`, a person's, a group's or the shared
things' domain; `WorkFor`, whom a work is for; `PlaceSettings`, a place and its start level, a
`PeopleSet`. Identifiers are text of a kind and a name: `OWNER_PERSON_ID` is `person:owner`,
`ANYONE_GROUP_ID` is `group:anyone`, and the identity store mints `<kind>:<128-bit hex>`.
`IdentityStore` in `core/protocols.py` holds identities of persons alone, their links and the
lowerings of each link to a `Sureness`. ADR-0326 binds every store under the data directory, and
the required `upgrade` job of `.github/workflows/gate.yml` runs `scripts/upgrade_check.py`, whose
store list is `scripts/upgrade_stores.py`'s `STORES`.

**Words** are ADR-0413's and ADR-0414's: a voice, a speaker, sureness, a score, Unknown, a
requester; a CUB, a stamp, its hold and holder, viewers, a thing's privacy, a place's starting
viewers and audience, the common providers. The **check decision** and the **privacy-in-use
decision** are the later contract decisions of this build that implement ADR-0413 §3 to §7 and
ADR-0414 §6 to §11 and §15; the **permissions decision** is ADR-0413's and ADR-0414's term for
ADR-0415, which merged while this decision was drafted and which §13 reads beside it. The
**format step** is §8's; the **last lane** is the build's lane that removes what §9 keeps. A bare
section reference, such as §4:2, is to this decision. Examples name the owner and a second person.

## Decision

We will hold sureness as weak, normal or confirmed with confirmed never stored, name every person,
entity and group by one identifier scheme, give every stored record that is a CUB a score of
stamps and every part of one its own, read a record's holders from its stamps, step every store
that held a say, a level, a placement or a home once to that shape under the owner's recorded
ruling, and keep the built fields as values derived from the stamps until the build's last lane.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing: every stored shape
> stays as built until the format step (§8) lands, and that lane waits on the owner's recorded
> ruling (§8:6).

> **Normative.** This decision changes no rule of ADR-0413 or ADR-0414: where a type here would
> read a merged clause one way rather than another, the clause governs, and a type consumed by a
> later decision of this build is defined here and used as that decision rules.

### 2. Sureness

> **Normative.** `Sureness` is one closed, ordered `core` enum whose values at the build's end are
> `weak`, `normal` and `confirmed`, least to most (ADR-0413 §2:2).

> **Normative.** No stored field that says at what sureness a speaker spoke or a connection
> stands holds `confirmed`, a stamp's among them, so that no stored record carries it as a voice's
> (ADR-0413 §2:6); what a check reads it from is the check decision's.

A requirement is not a voice: a row's least sureness, which may be confirmed (ADR-0415 §4:1), is
a stored requirement, which §2:2 neither allows nor forbids; how a row stores its threshold is the
permissions decision's build.

> **Normative.** A built person at `none` is held as Unknown, and a built `strong` is read as
> `normal`, wherever §9's conversion meets one.

> **Normative.** Unknown is said by one value, `UNKNOWN`, the one member of a `core` enum
> `Unknown`, as `ADDS_NO_ONE` is said today; it is a speaker and never a sureness, and a stamp
> whose speaker is Unknown holds no sureness (ADR-0414 §2:2).

> **Normative.** Until the last lane, `none` and `strong` stay members of `Sureness` so that the
> built fields this decision does not move (§6's note) keep reading; no stamp holds either, and the
> last lane removes both.

> **Normative.** The lane that adds `confirmed` declares it after `strong`, so that while both
> stand `confirmed` ranks highest.

§2:3 rests on ADR-0413: a person at none is Unknown ("a person at none is anyone", ADR-0407 §2:2,
standing by ADR-0413 §10), and signals reach no further than normal (ADR-0413 §10's row on ADR-0366
§5:4). Nothing on `main` gives `strong` (ADR-0413 §11). §2:6 follows ADR-0413's set-aside
alternative: "confirmed takes its place at the top". A link's level becomes weak, normal or
Unknown (§5:5), so a connection's sureness, ADR-0414 §7:1's value, is the level of the link the
connection arrives by, as built, with `none` gone.

### 3. Speakers, viewers and one identifier scheme

> **Normative.** Every person, entity and group is named by one identifier scheme: a text
> `<kind>:<name>`, the kind one of `person`, `entity` and `group`, a closed `core` enum
> `IdentityKind`, as `OWNER_PERSON_ID` and `ANYONE_GROUP_ID` are spelled and the identity store
> mints today.

> **Normative.** A **speaker** is a person's or an entity's identifier, or Unknown: the `core`
> type `Speaker`. No group is a speaker.

> **Normative.** The hub is the entity `entity:hub`, a `core` constant `HUB_ENTITY_ID` (ADR-0414
> §3:6).

> **Normative.** **Viewers** are one `core` value, `Viewers`: anyone, or a named set of persons,
> entities and groups, each held once in one order (ADR-0414 §3:1).

> **Normative.** Viewers that are anyone name no one, and named viewers never name
> `group:anyone`, anyone being the value's own form, as `PeopleSet` refuses it today.

> **Normative.** `Speaker` and `Viewers` are two types, and no function reads one as the other.

> **Normative.** A stamp's viewers name no group: where the viewers a stamp is fixed from, a place's
> starting viewers or a store's, name a group, the code that fixes the stamp names that group's
> members at that moment in its place (ADR-0414 §2:6, §10:9).

Each kind rests on a merged clause: a person, on ADR-0366 §2:1's identity; an entity, a speaker
(ADR-0413 §6:1) with its own stable identity (ADR-0414 §3:5); the hub, an entity like any other
(ADR-0414 §3:6); a group, among viewers (ADR-0414 §3:1), with the built-in anyone group (ADR-0367
§2:3) and the common providers (ADR-0414 §6:7); anyone, a form of viewers (ADR-0414 §3:1); Unknown,
a voice (ADR-0413 §2:1) and a holder the same as anyone (ADR-0414 §3:2). §3:6 carries ADR-0395
§2:6's two-type rule from the say and the people set to the speaker and the viewers: a meet of
viewers never narrows who spoke.

§3:7 is where two merged clauses meet: a group denotes its members "when the record is read"
(ADR-0369 §7:2), and "a changed membership is a new set under the same name, and old records keep
the old set" (ADR-0414 §10:9). A group in a place's starting viewers or a kind's audience is read
for its members when a stamp is fixed from it, and the stamp keeps the set it was fixed with, so a
later change of membership re-labels no stored stamp. Resolving a group needs the identity store,
so it is the fixing code's, never a `core` function's, and every meet of stamps' viewers is then
exact by identifier.

The built types this replaces: `Say`, whose people and stranger become the speakers of a record's
stamps; `PeopleSet`, which `Viewers` replaces, adding entities; `Placement`, whose
reach becomes the viewers of each stamp and whose setter and instant have no successor (ADR-0414
§2:6, §2:7); and `InputSender`, whose person and level are a message's stamp's speaker and sureness.
`InputSender` itself moves with the check decision's lane, since its `links_unread` mark is no part
of a stamp (§6's note).

### 4. A stamp, a score and a CUB

> **Normative.** A **stamp** is one `core` value, `Stamp`: a speaker, viewers and a sureness,
> the sureness absent exactly where the speaker is Unknown (ADR-0414 §2:2).

> **Normative.** A stamp refuses a sureness other than `weak` or `normal`.

> **Normative.** A stamp whose speaker is not Unknown refuses viewers that are named and do not
> name that speaker (ADR-0414 §3:1).

> **Normative.** A **score** is one `core` value, `Score`: a non-empty set of stamps, each held
> once in one canonical order, so that two scores of the same stamps are equal and store alike
> (ADR-0414 §2:1, §2:2).

> **Normative.** Scores combine by one `core` function, `scores_together`, their union, for
> authority and privacy at once (ADR-0414 §2:2, §2:4).

> **Normative.** One `core` function, `lowest_sureness`, gives a speaker's sureness in a score:
> the lowest sureness among that speaker's stamps, and no sureness for Unknown (ADR-0414 §2:5,
> ADR-0413 §2:4).

> **Normative.** One `core` function, `viewers_meet`, meets two viewers: anyone met with any
> viewers is those viewers, and otherwise the meet names each person, entity and group both name,
> by identifier.

> **Normative.** One `core` function, `narrowest_viewers`, gives a speaker's hold in a score: the
> meet of the viewers of that speaker's stamps (ADR-0414 §2:5).

> **Normative.** One `core` function, `privacy_of`, gives a block's privacy: the meet of the
> viewers of every stamp in its score, a trusted entity's included (ADR-0414 §3:3, §3:9).

> **Normative.** One `core` function, `holders_of`, gives the speakers of a score's stamps, which
> are its holders (ADR-0414 §2:3).

> **Normative.** The hub's stamp is one `core` constant, `HUB_STAMP`: (`entity:hub`, anyone,
> `normal`), which replaces `ADDS_NO_ONE` and `LOWERS_NOTHING` as what code alone writes, as ADR-0414
> §3:6 amends ADR-0413 §6:10.

> **Normative.** A record that is one CUB carries one score; a record that is a combined CUB
> carries one score and gives every part it keeps a score of its own (ADR-0414 §4:1, §4:2).

> **Normative.** A combined CUB's score holds every stamp of each of its parts' scores (ADR-0414
> §2:4), and adds to them only what its write adds: ADR-0414 §5:4's extra stamp, or the hub's
> stamp where hub code writes it (ADR-0414 §3:6).

> **Normative.** A score a record takes from what it read is that score as it was read: a later
> widening of the record it was read from changes neither the record built from it nor the part
> that names it (ADR-0414 §10:5, §10:10).

The laws a test checks, each from the clause named: `scores_together` is commutative,
associative and idempotent, and keeps every stamp of each side (§4:5); `lowest_sureness` of a union
is the lower of the two sides' for a speaker both hold (§4:6); `viewers_meet` is commutative,
associative and idempotent, has anyone as identity, and never names what either side does not
(§4:7); `narrowest_viewers` and `privacy_of` of a union are the meet of the two sides' (§4:8,
§4:9); `holders_of` of a union is the union of the two sides' (§4:10); no stamp holds `confirmed`,
`none` or `strong`, and every stamp of a speaker other than Unknown has viewers of anyone or naming
it (§4:2, §4:3); `HUB_STAMP` is a valid stamp (§4:11); and a combined CUB's parts' stamps are all
in its score (§4:13). A stamp's viewers name no group (§3:7), so the meet of stamps' viewers is
exact; a meet of viewers that name a group, a place's starting viewers with a kind's audience, is
by identifier, may be narrower than who both denote and is never wider, as ADR-0369 §7:3's meet
already is.

What a model is shown that is not stored, the system prompt, the time, a tool's description or a
list of connections (ADR-0414 §2:1, §15:1), carries a `Score` when shown; which stamps each
carries is set by the lane that builds what a model is shown, under ADR-0414 §3:6 and §15:2. A
fixed-shape value code checked from an outside reply carries a stamp of the hub's voice and its
source's viewers (ADR-0414 §3:7), which by §4:3 names `entity:hub` among those viewers unless they
are anyone.

### 5. Identities that are not people

> **Normative.** The identity store holds an entity as an identity of kind `entity`, with its own
> stable identifier and links tying its connections' accounts to it, as it holds a person
> (ADR-0414 §3:5).

> **Normative.** The identity store holds the hub's entity, `entity:hub`, from when it is first
> created, as it holds the owner's identity.

> **Normative.** The identity store holds a group as an identity of kind `group` with its present
> members, persons and entities, each change of membership recorded with who made it and when, and
> no change re-labelling a stamp already fixed (ADR-0414 §10:9), as §3:7 fixes stamps.

> **Normative.** The identity store holds the common providers as the group
> `group:common-providers` from when it is first created, with no member until the owner rules
> its members (ADR-0414 §6:7).

> **Normative.** A link's lowering lowers it to `weak` or to Unknown, a link that then establishes
> no speaker, and never to a sureness of none (ADR-0413 §2:2, §2:5).

> **Normative.** The identity store holds a **trust mark** as a person's identifier, an entity's
> identifier, when it was made and when it was withdrawn, if it was; only a person makes one
> (ADR-0413 §6:4, §6:8).

> **Normative.** No trust mark is stored for the hub, which every requester trusts without one
> (ADR-0413 §6:11).

> **Normative.** `group:anyone` is not stored: anyone is a form of `Viewers`, and its membership
> cannot change (ADR-0367 §2:3).

The `IdentityStore` members this adds or changes, landed by one lane as a triad change with the
store's implementation (ADR-0137 §2): `identity` reads an identity of any kind by its identifier,
`Identity` gaining its `kind`; `create_entity` mints an entity's identity; `link` may tie an account
to an entity; `lower` takes `weak` or Unknown; `group` reads a group and its members;
`set_group_members` changes a group's members; `mark_trusted` and `withdraw_trust` write a
person's trust mark on an entity; `trusted_by` reads the entities a person has marked and not
withdrawn; and `export` carries entities, groups with their changes and trust marks.
`AssistantEngine.lower_link` takes `weak` or Unknown. Who may make each write, which providers
belong to the common providers, whether an outside contact has an identity, and which acts create
an entity or change a group are not decided here (§15, §16); every writing member records who made
the act, as `lower` does today.

### 6. What each stored record carries

> **Normative.** Each record type the table below names carries what its row says, as a required
> field with no default, and from the lane that moves its store, the format step (§8:1) or the
> identity store's own (§8:5), holds none of the built fields the row names, save where the row
> keeps one.

> **Normative.** Every element of an episode's processing record that holds a text the activation
> saw or wrote carries that text's score as one part, and an element that names a stored record by
> its identifier carries, beside the identifier, the score that record had when the activation read
> it (§4:14).

> **Normative.** A record type the table says carries none holds no stamp and, after the build, no
> home.

| Store | Record | Carries | What goes into it | Built fields it replaces |
| --- | --- | --- | --- | --- |
| Memory | `EpisodicMemory` | One score over its parts | Its parts' scores and the hub's stamp: the episode is written by hub code and carries everything the activation saw (ADR-0414 §5:6, §3:6, §4:1) | `home`, `say`, `level`, `placement` |
| Memory | `RecordedInputMessage`, within an episode | One score | Its sender's stamp, the speaker and sureness from the connection it came by and the viewers from the place when it arrived (ADR-0414 §2:6, ADR-0413 §2:5); and, where it holds words its sender did not write, a quote or relayed words, their writer's stamp where the medium establishes them and Unknown's otherwise, with the same viewers and, for an established writer, that writer added where they are named (§4:3, ADR-0414 §3:1), the sender's stamp unchanged (ADR-0413 §5:5, ADR-0407 §4:2, §4:3); a forward established as someone's is its own message, its writer's stamp its own, fixed the same way (ADR-0414 §4:2) | `say`, `level` |
| Memory | `RecordedChannelTrigger`, `JoinedInput`, within an episode | One score | Their messages' stamps where they record messages (ADR-0414 §2:4); where they record none, as the hub chat's trigger does, the scores of the stored transcript messages their payload joins, taken together, each message a part named by its position with its score as read (§6:2, §4:14); a task's firing, the score of the task's instruction (ADR-0414 §16:3, §10:11); an input no person sent, the stamp its connection gives (ADR-0414 §12:2, ADR-0413 §6:17) | `say`, `level`, `labels` |
| Memory | `ActivationUnderstanding`, `PlanningRound`, `ActivationDigest`, within an episode | One score | The activation's score when that pass ran (ADR-0414 §4:3, §5:1) | `shown` |
| Memory | `EpisodeProcessingRecord` | Its elements' scores, as §6:2 has them | — | `floor`, `mark`, into the episode's score |
| Memory | `Memory` | One score | Everything that went into it, with ADR-0414 §5:4's extra stamp where narrowed (ADR-0414 §4:3, §5:3, §5:4) | `home`, `say`, `level`, `placement` |
| Conversations | `TranscriptMessage`, `NewMessage` | One score | A person's message: its score, as a recorded message's; the hub's reply: the writing activation's score (ADR-0414 §2:6, §5:1) | `home`, `placement`, `say`, `level` |
| Conversations | `Conversation` | None | A place, not a CUB: its starting viewers are its place settings' (ADR-0414 §7), and who holds it is a power (ADR-0414 §7:5) | `home`, `placement`, kept stored as built until the lane that retires homes (§9:7) |
| Stories | `StoryHeader` | One score | The scores of the records it was made from and of each write since, taken together (ADR-0414 §5:3, §2:4) | `home`, `placement` |
| Stories | `StoryNote`, `StoryFirstNote` | One score | The writing activation's score, with ADR-0414 §5:4's extra stamp where narrowed (ADR-0414 §5:1, §5:4) | `placement`, `say`, `level` |
| Stories | `StorySummaryVersion`, `StorySummaryDraft` | One score | Everything its writer read (ADR-0414 §4:3, §5:3) | `placement`, `say`, `level` |
| Stories | `StoryLogLine` | None of its own | Read with the record it logs, as ADR-0393 §4:2's table has it | — |
| Plans | `ActivationEffect` | One score | The activation's score when the call was claimed, and the hub's stamp (ADR-0414 §5:3, §3:6) | `home`, `placement` |
| Plans | `ObservationRecord`, and each `ObservationFinding` in it | One score each | The record: everything its passes read, the episode, the profile and the memories among it, taken together across its attempts; a finding: everything it was written from (ADR-0414 §5:3) | `home`, `placement`, `say`, `level`; `ObservationFinding.supply` |
| Plans | `ScheduledTask`, `TaskSpawn` | One score on the instruction | The setting activation's score, with ADR-0414 §5:4's extra stamp where narrowed (ADR-0414 §5:1, §5:4, §16:3); its requesters are §7:3's | `placement`, `mark`, `say`, `level` |
| Plans | `ApprovalRequest` | One score | The asking activation's score when it asked (ADR-0414 §5:1, §5:9) | `placement`, `mark`, `say`, `level` |
| Notifications | `HeldNotification`, `NotificationCandidate`; an outbox entry through its candidate | One score | What its producer read, and the hub's stamp (ADR-0414 §5:3, §3:6, §12:2) | `home`, `placement`, `say`, `level` |
| Person model | `Profile` | One score | The scores of the changes that set its present values, taken together, and the hub's stamp alone where it sets none (ADR-0414 §14:4, §5:3, §3:6) | `placement`, `say`, `level` |
| Person model | `ProfileChange`, `Pin`, `StyleMark`, `PersonSuggestion` | One score | The score of the act or activation that wrote it (ADR-0414 §5:1, §5:3) | `placement`, `say`, `level` where held |
| Telegram intake | `TelegramUpdateLabel` | No stamp: viewers | The place's starting viewers when the update arrived (ADR-0414 §2:6) | `label` |
| Place settings | `PlaceSettings` | None: values | Its starting viewers, and its audience where one is set, inside them (ADR-0414 §7:1, §7:2) | `start_level` |
| Identities | `Identity`, `Link`, `Lowering`, a group, a trust mark | None | §5 | `Lowering.level`'s `none` |

The other stores, the audit trail, traces, grants, reads, connections, bookings, thing records,
permission lines and the device roster, carry none: no record of theirs is shown to a model as it
is stored, and a list of connections a model is shown is a CUB stamped when shown (ADR-0414
§15:1). A store not named here gains no stamp from this decision.

**What §6 does not move.** These built fields state who sent something or at what level a work or
a line stands, not what a stored text holds, and are the check decision's or the permissions
decision's to move, each in its own schema change (§8:9): `InputSender` and the senders of an
input; `WorkFacts`; a task's `person`, `author`, `author_person` and `setting_level`; an approval
request's `person` and its `ApprovalTap`; and the `bar` of a permission line, a default grant and a
check's outcome. Until then each keeps its built type, `none` and `strong` among its values (§2:5).

### 7. Holders in place of a home

> **Normative.** A record's holders are the speakers of the stamps in its score, and no record
> stores holders or a home beside its stamps (ADR-0414 §2:3, §14:1).

> **Normative.** `RecordHome`, its kinds and its functions retire with the home, and `WorkFor`
> retires with whom a work is for (ADR-0414 §14:3), each removed by the last lane.

> **Normative.** A work's and a task's **requesters** are stored as one `core` value: a non-empty
> set of speakers, each once in one order (ADR-0413 §5:2, §5:6; ADR-0414 §16:1).

> **Normative.** The check decision's lane stores requesters on an episode's processing record and
> on a task, in place of `WorkFacts`' whom-for and a task's author fields, and how they are found is
> the check decision's.

> **Normative.** A holder's **slice** is every stored record whose score holds a stamp of which
> that holder is the speaker, a part's stamp included (ADR-0414 §14:1).

> **Normative.** `AssistantEngine.export_domain`, which takes a home, becomes a member that takes
> one holder and exports that holder's slice, `DomainExport` naming the holder in place of the
> domain; who may call it, and deleting, are the powers decision's (ADR-0414 §14:2).

What `WorkFor` decided is decided as ADR-0414 §14:4 lists, a work's requesters taking whose
authority it carries. A slice can hold a record its holder cannot see (ADR-0414 §3:3); whether an
export shows such a record, and who exports Unknown's slice, which ADR-0414 §14:2 gives to "any one
of those who may see it", are the powers decision's. A bound that sees by home, `SightBound`'s
`domain`, retires with the home; how an activation's sight reads stamps is the privacy-in-use
decision's (ADR-0414 §8), and what the hub's own work reads and tends once a record has no home is
ADR-0416's (ADR-0416 §7:1).

### 8. The format step

> **Normative.** One format step, in one pull request, moves to §6's shapes every store that held
> a say, a level, a placement, a home or a people set: memory, conversations, stories, plans, the
> person model, notifications, the outbox, Telegram intake and place settings, each advancing its
> label once.

> **Normative.** Each of those labels advances to the next value above the one the step's base
> holds: `MEMORY_RECORD_FORMAT` and `CONVERSATION_RECORD_FORMAT` (`memory/_episode_format.py`),
> the story store's `user_version`, the plan store's `schema_version`,
> `PERSON_MODEL_SCHEMA_VERSION`, `NOTIFICATION_SCHEMA_VERSION`, `OUTBOX_SCHEMA_VERSION`, the
> Telegram intake store's `user_version` and `PLACE_SETTINGS_SCHEMA_VERSION`.

> **Normative.** In memory, conversations, stories, plans, the person model, notifications and
> the outbox, the step's upgrade drops every record the file holds and leaves the store at its new
> label as that store's code creates it when it is first created: the person model's owner kept,
> with a profile that sets no field and carries the hub's stamp, as code wrote it from nothing
> (ADR-0414 §3:6).

> **Normative.** In Telegram intake and place settings, the step's upgrade converts every record:
> a people set becomes viewers, anyone as anyone and named people as named persons, and a place's
> audience is left unset.

> **Normative.** The identity store is not part of the format step: its change is §5's lane's own
> schema change, whose upgrade converts every record, a lowering to none becoming a lowering to
> Unknown.

> **Normative.** The format step's lane does not merge before the owner's ruling, under ADR-0326
> §3:4 and §4:4, that its upgrade drops every record of §8:3's seven stores is recorded on a GitHub
> issue.

> **Normative.** That lane ships ADR-0326 §4:2's test for each store it steps, over a file the
> store's code at its base wrote: a dropping store is found open at its new label holding what a
> store first created holds and no other record, and taking a read and a write after a reopen, the
> owner's profile among them; and a converting store holding every record, converted.

> **Normative.** The format step removes no upgrade already in the tree, and each store's step runs
> after them, in order (ADR-0326 §4:5, §4:6).

> **Normative.** A later lane of this build that changes a stored shape again ships its own
> upgrade and test under ADR-0326 §4, whether or not a deploy lies between.

> **Normative.** Each lane of this build bumps `PROTOCOL_VERSION` exactly where ADR-0124 §9:2
> requires it, in that lane's change, and this decision fixes no count of bumps.

**ADR-0326, clause by clause.** The survey's judgement, that each store's upgrade drops every
record, was tested against each clause:

- **§4:1** asks an in-place upgrade in the same pull request. §8:3's drop is that upgrade, run at
  open before any read or write and complete or not at all (§4:3).
- **§4:4** carries every record, and "What a conversion cannot carry whole is not dropped or cut
  silently: dropping it takes the owner's ruling under §3:4, as a fresh directory does." A built
  record holds one fold of says and one level for all its speakers, one reach for all its holds,
  no parts, a setter and an instant, and a home that need not be among its speakers; a conversion
  would have to invent each stamp's viewers and every part, so none of these records is carried
  whole, and dropping them takes the ruling (§8:6). ADR-0353 §9:6 is a precedent for an upgrade
  dropping, on the owner's ruling, what it chose not to carry. A drop-all is therefore lawful under
  §4:4 once the ruling is recorded, and not before; the merged text does not forbid it.
- **§3:4** asks the ruling "for that hub and that deploy, recorded on a GitHub issue before the
  deploy". The drop is code, run by any person's hub that opens a file at the replaced labels, so
  the ruling has to name every such hub (§16). The owner's words of 2026-12-06, "wipe is fine",
  are direction for a fresh start; they are not that recorded ruling, which does not yet exist.
- **§4:6** forbids removing an upgrade unless the owner rules on an issue that no person's hub
  holds a file at the version it upgrades from; §8:8 removes none, and removing the older upgrades
  is a further ruling (§16).
- **§4:7** makes refusing an older label "a fresh data directory" on the same ruling. It is not
  used: §5:1 lets a store refuse only a newer, a pre-ADR-0309 or a damaged file, and §7:2's check
  "fails where any store refuses that directory", which the required `upgrade` job enforces.
- **§7:2** fails where the head "reads back other than what the base build wrote, carried as the
  head's upgrades carry it". `scripts/upgrade_stores.py` provides for exactly this: a pull request
  whose upgrade drops records "under the owner's ruling (ADR-0326 §4:4)" raises that store's shape
  and adds a carry from the old one. Each dropping store's carry restates the drop, to no records,
  and each converting store's restates its conversion.
- **§5:4**: after a deploy of the format step, undo is a later build that opens the directory, or
  the backup §6 took restored into a new path and served by the earlier build; never the earlier
  build on a directory the step's build has served.
- **§3:5**: if the owner instead rules a fresh data directory at the build's deploy, that deploy
  takes the backup of the directory it leaves and deletes nothing.

The stores §8:1 leaves out are those §6 gives no stamp; the identity store converts (§8:5), since
every identity, link and lowering it holds can be carried whole. A deploy onto a fresh data
directory, which the owner's "wipe is fine" points to, would leave every store empty whatever the
code's upgrades do; whether the build's deploy is that, or a carried directory on which §8:3's
drop runs, is the owner's ruling at the deploy (§16).

### 9. For the length of the build

> **Normative.** From the format step until the last lane, a record §6 gives a score or viewers
> stores its score and its parts' scores where §6 gives them, and none of `say`, `level`, `placement`, `home`,
> `mark`, `floor`, `labels` or `shown`.

> **Normative.** Until the last lane, each record type keeps those built fields as read-only values
> derived from its stamps by §9's derivations, never serialized, stored or sent on the wire.

> **Normative.** Until the last lane, a record type's constructor given a say, a level and a
> placement and no score converts them by §9's conversion, and given both refuses.

> **Normative.** No mode constant is added for this build.

> **Normative.** `main` is not deployed to a person's hub between the format step's merge and the
> last lane's.

> **Normative.** The last lane removes the derived values, the conversion, every type §12 retires,
> and `none` and `strong`.

> **Normative.** A record type §6 gives no stamp keeps its built `home` and `placement` stored as
> built, outside §9:1 to §9:3, until the lane that retires homes moves its readers and removes
> both, in a schema change of its own (§8:9).

> **Normative.** A constructor given less than a say, a level and a placement is outside §9:3:
> the format step's lane moves each site that constructs such a record, `ActivationUnderstanding`,
> `PlanningRound`, `ActivationDigest`, `RecordedInputMessage`, `RecordedChannelTrigger`,
> `JoinedInput`, `NotificationCandidate`, `ObservationFinding`, `StoryHeader`, `ActivationEffect`,
> `Pin`, `StyleMark`, `TelegramUpdateLabel` and `PlaceSettings` among them, to give its score or
> viewers as §6 has them, since no conversion recovers a speaker, a sureness or viewers its built fields do not hold.

**The derivations, stamps to built fields.** With the owner the one person admitted, every score
gives each built field:

- **say:** the persons among the speakers as its people, with a stranger where Unknown or an
  entity other than the hub speaks; `ADDS_NO_ONE` where the hub alone speaks.
- **level:** the lowest sureness of the persons' stamps; `none` where Unknown or an entity other
  than the hub speaks and no person does; `LOWERS_NOTHING` where the hub alone speaks. This is
  `said_taken_together`'s reading of the same texts.
- **placement:** a reach of the persons `privacy_of` names, or anyone where it is anyone, entities
  left out; setter `DERIVED` where narrower than anyone, and no setter and no instant
  otherwise.
- **home:** the owner's domain where the owner holds a stamp, and the shared things otherwise.
- **mark, floor, labels, shown:** each as a placement's reach is, from the score of the record or
  element that held it.

**The conversion, built fields to stamps.** For each person the say names, a stamp of that person,
the placement's reach as viewers with that person added where the reach is named and lacks them
(§4:3), at the level, `strong` read as `normal` and `LOWERS_NOTHING` as `normal`, ADR-0414 §2:8's
neutral value; a person at `none` as Unknown (§2:3); a stranger as Unknown with the reach as
viewers; `ADDS_NO_ONE` as the hub with the reach as viewers, `entity:hub` added where named. The
home is not converted, holders being the speakers (§7:1), and neither is a built mark, floor, label
or shown: each is derived from the score.

**Where it is total, and where not.** The derivations are total with one person: an entity other
than the hub has no say of its own and reads as a stranger, which lowers and never raises what a
built check allows, and an entity among viewers is left out of a derived reach, which
narrows and never widens. They are not total where a score's stamps name two or more persons: a
home is single-valued, so such a record has no home to derive. That cannot arise while one person
is admitted. The conversion is total with one person, and these built values do not come back
through it unchanged: the home of a record whose speakers do not include the owner (the owner's
domain comes back as the shared things); a placement's setter `OWNER_ACT` or `PROPOSED` and its
instant; `strong`; a person at `none` (it comes back a stranger); a person's reach of no one (it
comes back that person alone, §4:3 forcing the holder among the viewers); and `ADDS_NO_ONE` with a
level other than `LOWERS_NOTHING`. A test asserting one of those values is adapted by the lane
that moves its call site.

### 10. ADR-0393 §2:3's refusals

> **Normative.** From the format step, a writer judges every stamp and every viewers value it
> stores by one `core` function, `stamp_may_be_stored`, which admits any entity, anyone, and any
> group in viewers that are not a stamp's.

> **Normative.** `stamp_may_be_stored` refuses a stamp or viewers naming a person other than the
> owner, as ADR-0393 §2:3 refuses a people set and ADR-0395 §2:5 a say, until a later act or build
> gives a person other than the owner an identity, an outside contact among them.

> **Normative.** Until the last lane, `people_set_may_be_written`, `say_may_be_written` and
> `home_may_be_written` stay and judge the built values §9 derives.

ADR-0414 §19 reads ADR-0393 §2:3 as standing, "its writers' refusals until a build lifts them".
This build lifts the group limb, in the format step's lane, since ADR-0414 §6:7 puts the common
providers in a default chat's starting viewers and ADR-0414 §3:1 lets viewers name an entity; the
limb refusing a person other than the owner is not lifted, since neither ADR-0413 §1:4 nor ADR-0414
§1:5 admits a person, ADR-0415 §1:5 gives no contact an identity, and this build gives none. Once
one is given, ADR-0414 §10a:4's target gained by a confirmer's stamp can be a contact, and the limb
has to go with that act or build. Each derived value of §9 names only the owner, a
stranger, anyone or no one, so the built refusals of §10:3 admit all of them.

### 11. Worked examples

The owner's own chat starts at {the owner, the common providers} and stands at normal (ADR-0414
§18). `cp` stands for the common providers' members when the stamp was fixed, none until the
owner rules them (§5:4, §3:7); `owner` is `person:owner`; `hub` is `entity:hub`.

- **A message from the owner at normal in the owner's chat.** One stamp, (owner, {owner, cp},
  `normal`); its score is that stamp alone. Derived: say the owner, level `normal`, reach the
  owner, the common providers left out, home the owner's.
- **A web page's text read in an activation.** The page arrives by a connection that declares no
  voice and is public: (Unknown, anyone) (ADR-0413 §6:1, ADR-0414 §2's note). The search tool's
  description, a general tool, is (hub, anyone, `normal`) (ADR-0414 §15:2).
- **A note written from both.** A model wrote it, so it carries the activation's whole score
  (ADR-0414 §4:3), the hub's stamp coming from the general tools it was shown (ADR-0414 §15:4): {(owner, {owner, cp}, `normal`), (Unknown, anyone), (hub, anyone, `normal`)}.
  Its holders are the owner, Unknown and the hub; its privacy is {owner, cp}. Derived: say the
  owner with a stranger, level `normal`, reach the owner, home the owner's.
- **An episode with two CUBs.** The owner's message and the page's text, as the episode records
  them, are two parts, each with its own score; the episode's score holds both and the hub's stamp, {(owner, {owner, cp},
  `normal`), (Unknown, anyone), (hub, anyone, `normal`)}, and the parts keep which stamp came from
  which (ADR-0414 §4:1).
- **A task with stored requesters.** The owner, in their chat, sets a reminder: the instruction's
  score is the setting activation's, {(owner, {owner, cp}, `normal`), (hub, anyone, `normal`)},
  the hub's again from the tools it was shown, and the task's requesters are {owner} (ADR-0413
  §5:6). Set the same way in a work that read the
  page, its score also holds (Unknown, anyone) and its requesters stay {owner}; a task an Unknown
  requester's work set has requesters {Unknown}.

### 12. The contract surface

Every symbol is read on `main` at `377934495`. "Last lane" is §9:6's.

| `core` file | Symbol | Added, changed or retired | Replaces | By |
| --- | --- | --- | --- | --- |
| `types.py` | `Sureness` | Changed: `confirmed` added; `none` and `strong` retired by the last lane | Its four built values | §2 |
| `types.py` | `Unknown`, `UNKNOWN` | Added | A person at `none`; `Say.stranger` | §2:4 |
| `types.py` | `IdentityKind` | Added | — | §3:1 |
| `types.py` | `Speaker` | Added | `Say`'s people and stranger; `InputSender`'s person and level, for a stamp | §3:2 |
| `types.py` | `HUB_ENTITY_ID` | Added | — | §3:3 |
| `types.py` | `Viewers` | Added | `PeopleSet`, `PeopleSetKind` | §3:4, §3:5 |
| `types.py` | `Stamp` | Added | A text's `Say`, `Sureness` and `Placement` together | §4:1 to §4:3 |
| `types.py` | `Score` | Added | `SayField` with `LevelField`, and `Placement`, on a record | §4:4 |
| `types.py` | `scores_together` | Added | `said_taken_together`, `says_taken_together`, `Placement.folded_with`, `narrowest_of` | §4:5 |
| `types.py` | `lowest_sureness`, `narrowest_viewers` | Added | `level_field_of`, `say_field_of` | §4:6, §4:8 |
| `types.py` | `viewers_meet`, `privacy_of` | Added | `people_meet`, `labels_floor` | §4:7, §4:9 |
| `types.py` | `holders_of` | Added | `home_people`, `RecordHome.of_work` | §4:10, §7:1 |
| `types.py` | `HUB_STAMP` | Added | `ADDS_NO_ONE`, `LOWERS_NOTHING`, `AddsNoOne`, `LowersNothing` | §4:11 |
| `types.py` | `stamp_may_be_stored` | Added | `people_set_may_be_written`, `say_may_be_written`, `home_may_be_written` | §10 |
| `types.py` | A requesters value | Added | `WorkFor`; a task's `person`, `author`, `author_person`, as the check decision moves them | §7:3, §7:4 |
| `types.py` | `COMMON_PROVIDERS_GROUP_ID` | Added | — | §5:4 |
| `types.py` | `Identity` | Changed: gains `kind` | — | §5:1 |
| `types.py` | A group with its members; a trust mark | Added | — | §5:3, §5:6 |
| `types.py` | `Lowering` | Changed: lowers to `weak` or Unknown | Its `Sureness` level | §5:5 |
| `types.py` | `IdentityExport` | Changed: carries entities, groups, trust marks | — | §5 |
| `types.py` | Each record type of §6's table | Changed as its row says | Its `say`, `level`, `placement`, `home`, `mark`, `floor`, `labels`, `shown`, `label` | §6 |
| `types.py` | `PlaceSettings` | Changed: starting viewers, and an audience | `start_level` | §6 |
| `types.py` | `DomainExport` | Changed: names a holder | Its `domain` | §7:6 |
| `types.py` | `RecordHome`, `RecordHomeKind`, `owners_act_may_name`, `home_people` | Retired by the last lane | — | §7:2 |
| `types.py` | `WorkFor`, `WorkForKind` | Retired by the last lane | — | §7:2 |
| `types.py` | `Say`, `SayField`, `LevelField`, `AddsNoOne`, `LowersNothing`, `said_taken_together`, `say_of` | Retired by the last lane | — | §9:6 |
| `types.py` | `PeopleSet`, `PeopleSetKind`, `people_meet`, `Placement`, `PlacementSetter` | Retired by the last lane | — | §9:6 |
| `types.py` | `SightBound.domain` | Retired with the home | — | §7 |
| `protocols.py` | `IdentityStore.identity`, `link`, `lower`, `export` | Changed | Their person-only forms | §5 |
| `protocols.py` | `IdentityStore.create_entity`, `group`, `set_group_members`, `mark_trusted`, `withdraw_trust`, `trusted_by` | Added | — | §5 |
| `protocols.py` | `AssistantEngine.lower_link` | Changed: `weak` or Unknown | Its `Sureness` level | §5:5 |
| `protocols.py` | `AssistantEngine.export_domain` | Changed: takes one holder | Its `RecordHome` | §7:6 |
| `protocols.py` | `ConversationStore.start`, `mark_active`, `record_turn`; `StoryStore`'s `create`, `append_note`, `leave_flag`, `link`, `unlink`, `merge`, `split`, `move`; `NotificationStore`'s `admit`, `dismiss`, `reconsider`, `set_preferences`; `PersonModelStore`'s `set_field`, `add_pin`, `remove_pin`, `add_style_mark`, `remove_style_mark`, `record_suggestion`, `accept_suggestion`, `dismiss_suggestion` | Changed: each that mints or changes a record takes its `Score` | Their `home`, `placement`, `say` and `level` parameters | §6, §8 |
| `protocols.py` | `PlaceSettingsStore.set_start_level`, `AssistantEngine.set_start_level` | Changed: values become starting viewers | Their `PeopleSet` | §6 |
| `protocols.py` | `MemoryStore`, `MemoryWriter`, `PlanStore` | Their exchanged types change as §6 has them; no member's signature | — | §6 |

These rows are a breaking contract change under golden rule 5. A row that changes a Protocol lands
as a triad change, its conformance suite and canonical fake with it (ADR-0137 §3). Which acts set a
place's starting viewers and audience is the privacy-in-use decision's; the row on
`set_start_level` fixes only the value it carries. Every other name is the building lane's.

### 13. Relationship to earlier decisions

This decision supersedes and amends nothing, and writes no header note. ADR-0413 §1:3 and ADR-0414
§1:3 already provide that the build changes the stored shapes once; this decision names the types
that change does it with.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0413 §2:2 | Three surenesses, `none` and `strong` retired | §2:1, §2:3 |
| ADR-0413 §2:6 | `confirmed` never stored | §2:2 |
| ADR-0413 §2:5 | A connection at weak or normal, or no speaker: a link lowers to `weak` or Unknown | §5:5 |
| ADR-0413 §6:1, ADR-0414 §3:4, §3:5 | An entity a speaker, with its own identity | §3:2, §5:1 |
| ADR-0413 §6:4, §6:8, §6:11 | A trust mark a person's, the hub trusted without one | §5:6, §5:7 |
| ADR-0413 §6:10, as ADR-0414 §3:6 amends it | `HUB_STAMP` in place of `ADDS_NO_ONE` and `LOWERS_NOTHING` | §4:11 |
| ADR-0413 §5:2, §5:6; ADR-0414 §16:1 | Requesters stored as a set of speakers | §7:3 |
| ADR-0414 §2:1 to §2:6 | A stamp, a score, union, a speaker's lowest and narrowest | §4 |
| ADR-0414 §3:1, §3:2, §3:3 | Viewers; Unknown a speaker and anyone a form; privacy the meet | §3, §4:9 |
| ADR-0414 §4:1 to §4:3 | A combined CUB keeps its parts' scores; a model-written record one score | §4:12, §4:13, §6 |
| ADR-0414 §10:5, §10:10 | Widening a record changes nothing built from it, a part's score among it | §4:14 |
| ADR-0414 §5:1 to §5:6 | What each written record's score holds | §6 |
| ADR-0414 §6:7 | The common providers a stored group | §5:4 |
| ADR-0414 §7:1, §7:2 | A place's starting viewers and audience as values | §6 |
| ADR-0414 §10:9, with ADR-0369 §7:2 | A group resolved to its members when a stamp is fixed | §3:7, §5:3 |
| ADR-0414 §14:1, §14:3 | Holders read from stamps; home and `WorkFor` retire | §7 |
| ADR-0414 §19, on ADR-0393 §2:3 | The group limb lifted by this build; the person limb kept | §10 |
| ADR-0395 §2:5, §2:6 | The person refusal kept; speaker and viewers two types | §3:6, §10:2 |
| ADR-0326 §3:4, §3:5, §4:1 to §4:7, §5:1, §5:4, §7:2 | The format step's upgrade, test, ruling and undo | §8 |
| ADR-0124 §9:2 | `PROTOCOL_VERSION` bumped where it requires | §8:10 |
| ADR-0137 §2, §3; ADR-0015 §5 | Triad changes, after this merges | §1:1, §12 |
| ADR-0399 | Precedent for a rule that holds while a build is under way | §9 |
| ADR-0393 §8 | Precedent for one format step across stores | §8:1 |

**ADR-0415**, the permissions decision, merged while this decision was drafted, and was read
for conflict: it stores a row's least sureness, confirmed among its values (ADR-0415 §4:1), a
requirement §2:2 leaves alone; it counts an entity as a known speaker (ADR-0415 §4:8) and names a
row's speaker by stable identity, an outside contact's as a person's (ADR-0415 §4:13), which §3
gives; it gives no entity or contact an identity itself (ADR-0415 §1:5), as §5 leaves the acts
that do; and its hub's voice stands at normal, as its stamp has it (ADR-0415 §8:2), which is
`HUB_STAMP`. Nothing here changes a rule of it.

**ADR-0416**, which merged while this decision was in review, was read the same way: the jobs it
stops write none of the records §6 gives them while it stands (ADR-0416 §2:1), and §6 fixes their
shapes for the types that remain; the episode carries everything the activation saw (ADR-0416
§4:3), as §6's first row has it; and it is the decision ADR-0414 §14:5 waits on (ADR-0416 §7:1).
Nothing here changes a rule of it.

Read through and standing: ADR-0393 §4:1, §4:2, §5:3, §5:4 and §8:1, ADR-0395 §2:1 to §2:4 and
ADR-0407 §5, as the stored form until the format step (ADR-0413 §1:3, ADR-0414 §1:3); ADR-0326
whole; ADR-0353 §9:6, as a precedent only.

### 14. What building it would need

Named so the build can be scoped, each by what it delivers, and made by none of this decision.
Lanes that touch `core` never run together.

1. **The types.** §2 to §4's values and functions, §9's derivations and conversion, and §10's
   function, in `core/types.py`, with tests of §4's laws and §11's examples. No store, no Protocol,
   no behaviour. First, before every other.
2. **The identities.** §5 on `IdentityStore` as a triad change with the SQLite store and the
   canonical fake (ADR-0137 §2), its own schema change converting every record (§8:5). After 1.
3. **The format step.** §6 to §8 for the nine stores, the minting members taking a `Score`,
   `scripts/upgrade_stores.py`'s carries and ADR-0326's tests, every call site carried by §9's
   derivations, with no change in what the hub does. After 1, and after the owner's recorded ruling
   (§8:6). It and 2 are each a `core` lane, in either order.
4. **The consumers**, each a lane of its own, after 3: what an activation writes and its episode's
   parts (ADR-0414 §5, §4); stores that see by stamps and the slice (§7), the decision ADR-0414
   §14:5 waits on being ADR-0416 (ADR-0416 §7:1); and each lane the check decision and the
   privacy-in-use decision scope.
5. **The last lane.** §9:6's removals, after every consumer.

### 15. What this decision leaves to others

- **The check decision:** how requesters are found, what reads `confirmed`, `InputSender`,
  `WorkFacts`, a task's author fields, a request's addressees and its tap (§6's note).
- **The privacy-in-use decision:** a sight's reading of stamps, the acts that set starting viewers,
  audience and a connection's sureness, tool stamps, widening and vouching.
- **The permissions decision's build:** a line's and a grant's `bar`, every row, and a kind's
  audience, stored as `Viewers`.
- **The powers decision:** who may export and delete a slice, a record Unknown holds, and who may
  change a group or mark an entity trusted (ADR-0414 §14:2, §22).
- **Groups** beyond §5:3, and whether a group can be a speaker: ADR-0414 §10:7 speaks
  of a group as a requester and as a holder, and no clause says how a group speaks.
- **Leaving out a part** of a combined CUB (ADR-0414 §4:1, §22).
- **Giving a person other than the owner an identity**, which lifts §10:2's refusal.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 16. For the owner

1. Will you record, on a GitHub issue, the ruling ADR-0326 §3:4 and §4:4 ask for: that the format
   step's upgrade drops every record of memory, conversations, stories, plans, the person model,
   notifications and the outbox?
2. Is your own hub the only person's hub that will open those stores at their present labels, so
   that the ruling can name every hub it reaches?
3. At the build's deploy, do you want a fresh data directory (the wipe), or the carried directory
   with only those seven stores emptied?
4. May the older upgrades leave the tree once no person's hub holds a file at their versions
   (ADR-0326 §4:6)?
5. Which providers are the common providers? Until you say, the group has no member, so a default
   chat's searches ask.
6. Does this build give an outside contact an identity, a person's (ADR-0415 §4:13), so that a
   send's target can be named among viewers?
7. Who may change a group's membership, and mark an entity trusted?

### 17. Whose each point is

The owner's, verbatim: the build, "do the one build, no milestone needed, can you ratify when the
permissions is done and work overnight" (2026-12-06); and, of this build's stored data, "wipe is
fine" (2026-12-06, said to the coordinator as "for the 2 questions: 1. wipe is fine 2. shall we go
over it?"), which §8 reads as direction and not as the recorded ruling. Every rule ADR-0413 and
ADR-0414 state that this decision quotes keeps the owner's or those decisions' own provenance, as
their §13 and §23 record.

**The coordinator's ruling, written as this decision's own:** §9:1 to §9:6, that from the format
step a record stores stamps only, the built fields kept as derived read-only values with
constructors converting, no mode constant, and no deploy until the build's end.

**This decision's own, not an owner ruling:** every name and shape in §2 to §7; `confirmed`'s rank
while `strong` stands (§2:6); `UNKNOWN` as a one-member enum (§2:4); the identifier scheme (§3:1);
no group a speaker (§3:2); `entity:hub` and `group:common-providers` as names, under the owner's
delegation of names quoted in ADR-0414 §23; a stamp's viewers naming a group's members rather than the group (§3:7); the
functions and their laws (§4); the identity store's members, the hub's and the common providers'
identities created with the store, and the common providers having no member until ruled (§5);
every row of §6 and the elements of §6:2; the slice as stored records (§7:5); the stores stepped, those
dropped and those converted, and the identity store stepped apart (§8:1 to §8:5); the reading of
ADR-0326 in §8; the derivations and the conversion, and where they are total (§9's notes); lifting
the group limb and keeping the person limb (§10); §11 to §16; and every wording.

## Consequences

- One shape for every lane: a stamp, a score, viewers and a speaker each have one `core` type and
  one set of functions, and every store holds them the same way.
- A record's holders are read from its stamps; no record stores a home.
- The format step empties seven stores on any hub that carries its directory across it, and waits
  on the owner's recorded ruling; place settings and Telegram intake keep their records.
- While the build runs, every built call site keeps working on values derived from stamps, `main`
  is not deployed, and tests that assert a value §9 does not carry back are adapted lane by lane.
- `none` and `strong` live on until the last lane, readable only where the check and permissions
  decisions have not yet moved a field.
- Harder: the format step touches nine stores and every minting member at once, and the
  derivations are a second reading of every record for the length of the build.
- **Revisit** when a second person is admitted (§9's derivations and §10:2 stop holding), when a
  group needs to speak, and if the owner rules §16 otherwise than §5:4 or §8 assume.

## Alternatives considered

- **Convert every stored record instead of dropping.** A built record holds one fold and one reach
  for all its speakers and no parts, so a conversion would invent stamps; ADR-0326 §4:4 lets the
  owner rule a drop instead, and the owner's direction is a fresh start.
- **Refuse the older labels, a fresh directory under ADR-0326 §4:7.** It fails the required
  upgrade check (ADR-0326 §7:2) and §5:1's limits on a refusal.
- **Stamps beside the built fields, the built fields removed later.** It changes each stored shape
  twice; §9 keeps them as derived values instead, so the stored shape changes once (ADR-0414 §1:3).
- **A mode constant switching from the built reading to the new.** Not taken (§9:4): nothing is
  deployed between the format step and the end, so there is nothing to count.
- **A stamp's viewers naming a group by its identifier alone.** It would let a later membership
  change re-label old records, against ADR-0414 §10:9.
- **A stamp's viewers naming a group at a membership revision.** Two revisions of one group met by
  identifier lose the members both share, so a mixed history would fall short on privacy for
  nothing; naming the members when the stamp is fixed is exact (§3:7).
- **A separate enum for the sureness a check reads.** One `Sureness` with `confirmed` refused by
  every stored field states ADR-0413 §2:2's three values as one type.
- **A generic list of parts on every record.** An episode's processing record already records
  each input message, pass and shown text as an element of its own, so each element's score is its
  part (§6:2).
