# 453. For the length of the build, how tools shown's swap is read, and what it changes that ADR-0445's rows do not list

- Status: Partially superseded by ADR-0459 (§2:1, for the length of the build: PT-b is built as three changes, PT-b1, a chat's stamp and its classification read by nothing, which may merge before PI-b3; PT-b2, the swap; and PT-b3, the deletion of the pieces the swap leaves read by nothing but one another)
- Date: 2026-12-11
- Scope: lane PT-b, tools shown's swap (ADR-0445 §2:3), and what it does that ADR-0445 leaves
  open or §13's rows do not name, holding for the length of the build alone, each point until the
  moment §10 names for it. It states its status and scope (§1); the one change (§2); a stamp whose
  speaker the start holds only by a live read (§3); when a chat's stamp is kept, and a takeover
  (§4); what a chat's stamp is formed from, and a stamp that cannot be formed (§5); the test's
  arguments, and what PT-b removes (§6); what a model is told (§7); outcomes ADR-0445 §13 does
  not list (§8); what changes against `main` (§9); what ends when (§10); earlier decisions (§11);
  what it leaves (§12); and whose each point is (§13).
- Authorization: the coordinator's rulings of 2026-12-11, given to the lane that wrote this
  decision, which the coordinator assigned 0453; two of them given anew, and two corrected, after
  that lane stopped on its check of them; one given after it stopped on its first draft; and the
  rest given or withdrawn on a pre-review of the draft (§13). The work is owner-directed and under
  no milestone, by the owner's direction of 2026-12-06 that the one build needs none. No owner
  sentence is quoted here and none was asked: **every rule below is the coordinator's ruling, and
  every wording this decision's own** (§13).
- **A decision only; not a contract-surface decision.** It changes no Protocol, type, field,
  store, stored shape, wire frame or code, and fixes no Protocol member's documented meaning and
  no `core` type: every point is a reading of what PT-b builds in `orchestration/` and the
  composition root (§1:3).
- **Partially supersedes**, for the length of the build, ADR-0445 (§2:3, in *as a kept step where
  §10:4's test holds for it*, §4:1, and §6:2's second limb, each for a chat whose own stamp passes
  the test only because the start holds its speaker by a requester's live stamp: §3; and §6:2's
  first limb, in *at admission*, for a chat: §4) and ADR-0441 (§4:4, in *handed to no check but
  `check_authority`*, for a requester's live stamp read as part of the start by ADR-0420 §10:4's
  test and by ADR-0420 §9:5's test of a profile part: §3:3); and **amends** ADR-0445's unmarked Consequence
  *What changes for a person is little, and it is listed in §13* and its §13's row 7, in *runs
  where made* (§9), ADR-0452's unmarked §7, where it says the engine offers spawn only to a
  person's work, and ADR-0454's unmarked §7 lead and Consequence on where its outcomes are listed
  (§11). It amends nothing else.
- Partially superseded: 2026-12-15 by [ADR-0459](0459-for-the-length-of-the-build-tools-showns-swap-is-cut-in-three-and-what-its-brief-leaves-open-is-read.md) — for the length of the build alone. §2:1: PT-b is built as three changes, each one lane and one pull request leaving `main` working: PT-b1, a chat's own stamp and its classification as functions read by nothing, which merges after PI-b2 and may merge before PI-b3; PT-b2, the swap, every other rule of PT-b with §3 to §7 here, after PI-b3c; and PT-b3, the deletion of the pieces ADR-0445 §11:2 names and the built pieces §11:1 there has go whole, with what only they read, which PT-b2 leaves read by nothing but one another, after PT-b2 (ADR-0459 §2:1 to §2:5). §2's note and the alternative *Cutting PT-b into values first and the swap* rested on PI-b1 merging after PI-a; both have merged, so a first piece buys merge order as well as review size. Each "PT-b" of this decision reads as the three changes together, and each "from PT-b", "when PT-b merges" and the like as from or when the change that builds its clause merges: PT-b2 for every clause here, and PT-b3 for §10's row on §2 (ADR-0459 §2:6). This replacement takes effect on ratification of ADR-0459. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Amended: 2026-12-15 by [ADR-0459](0459-for-the-length-of-the-build-tools-showns-swap-is-cut-in-three-and-what-its-brief-leaves-open-is-read.md) — unmarked text a fact makes false. The Consequence *PT-b's reviewers read every outcome of its change in merged text: ADR-0445 §13's rows and §9's*: two outcomes of PT-b2 are in neither, ADR-0459's row Z1, a chat of the owner's whose viewers, its groups' present members named, do not cover a work's starting privacy in a case neither names, shown by the entry and not found by a search; and its row Z2, a listed chat of the owner's that `main` withholds because a text into it would be refused, or would need a yes no card can ask, at the work's rows, shown by its Connections entry alone, the text answered as on `main` and nothing sent `main` does not send (ADR-0459 §5, §6). §2's note, in *No other piece leaves `main` working and moves nothing*: PT-b3, the deletion of the pieces PT-b2 leaves read by nothing but one another, is such a piece (ADR-0459 §2:4). The amended text was unmarked and supplied no obligation (ADR-0089 §3:1), so no decision here changes: an amendment under ADR-0070 §1, recorded in this note alone, this line carrying the leading `Partially superseded by` token (ADR-0082 §1, §2). It takes effect on ratification of ADR-0459. The ratified body below is preserved.

## Context

ADR-0445 §2:3 gives lane PT-b "the rest: every chat's own stamp as ADR-0420 §10:2 and ADR-0424 §2:4
have it, as a kept step where §10:4's test holds for it; ADR-0420 §10:4's test over the stamps,
reusing the test PI-b builds for ADR-0420 §9:5 where it is the same test; §3 to §5 and §7 of this
decision; ADR-0420 §10:5 with §11; §8; and §9." PT-a has merged. A read-only survey of `main` for
PT-b, made before any of its code, found points the merged text leaves open and outcomes ADR-0445
§13 does not list; ADR-0445 §15:1 bars citing it for a case its rulings do not name. The
coordinator ruled each point; the lane writing this decision checked each ruling against the
merged text and the code, stopped on two, and on a third once drafted, and the coordinator ruled
them anew; a pre-review of the draft then corrected the rest (§13). ADR-0450, ADR-0451 and
ADR-0452 did the same for earlier lanes.

**As read**, on `main` at `e41d442b4`; on PI-b1's branch (orchestration/the-privacies-a-work-holds,
draft PR #4143), first at `e03b23e14` and then at `f989dffa8`, rebased on `e41d442b4` with
`start_check.py` and `ActivationState.start_score` unchanged; on PI-a's (core/the-sight-by-stamps,
draft PR #4115) at `bcad6af4e`; and on PO-d1's (orchestration/the-swaps-reads, draft PR #4147) at
`edbe57c05`, which merged into `main` as `a70db49e4` while this decision was in review. PI-b1 and
PI-a are not merged, and nothing below says that either is; nothing below rests on PO-d1. *Read*
means read in
the text or the code; *evaluated* means run by this lane on `main`'s `core` and `orchestration/`
functions and on PI-b1's branch text of its test, loaded beside `main`'s private skip rule; *not
driven* means no run through the engine or the composition root establishes it.

- **Where connections are listed.** Every planning round lists the work's connections afresh
  (`PhasePath._scheduled`, "every round of every work is shown its connections", ADR-0364 §3:1),
  through `Engine._shown_connections`, which reads the recent conversations through the store
  bound to the work's sight. Nothing lists them at admission. PT-a keeps the stamp of every
  connection that is no chat, which is listed the same way, from admission
  (`ShownSource.CONNECTIONS`, `_shown_at_admission`). *Read.*
- **A label once minted.** A `send_text` names a place by its `L` label from the work's label
  book (`PhasePath._text_place`), and a work that keeps no list may send into any labelled place
  that takes a text (`shown_places`, built from the book in `PhasePath._authorize`): a label from
  an earlier round resolves at a later one. *Read.*
- **The start test.** PI-b1's branch builds `start_check.changes_nothing_at_start(stamp, *, start,
  starting_privacy, requesters, trusted)`: the stamp's viewers cover the starting privacy, and its
  voice is skipped or its speaker is held in `start` at a lowest sureness no higher than the
  stamp's own. The `start` it is handed is `ActivationState.start_score`, the trigger's score
  taken together with a live stamp of each of the trigger's senders as the authority check reads
  them (ADR-0441 §4:2), so a requester found from a trigger's sender is held there whether or not
  the trigger's score holds a stamp of theirs; a task's firing and an approve's work hold no such
  read, and their start is their trigger's score. That the start holds those live stamps is the
  coordinator's ruling on PR #4143, which no merged decision recorded before §3:3. Its `trusted` must name each
  person requester and no one else, or it raises. *Read.*
- **Who the start holds.** ADR-0445 §6:1 has the start hold "the starting stamps ADR-0420 §6:2
  gives and the work's requesters"; a stored stamp holds no `strong` and no `confirmed` (`Sureness`'s
  documentation). *Read.*
- **A work whose trigger holds no stamp of its requester.** A person among a work's requesters
  whose inputs' scores hold no stamp of them is read as unidentified, at none (ADR-0439 §3:2), so
  such a work is no person's: *evaluated*, `derived_work_facts` gives the owner with an
  unidentified sender, at none, and `persons_work` gives none. A forward is not such a work: its
  score holds its sender's stamp beside Unknown's stamp for the forwarded words
  (`arrived_message_score`; ADR-0439 §4:1). *Read.*
- **An entity sender's message.** It is scored Unknown at none (`sender_said`), so every work whose
  requester is an entity holds Unknown's voice, and the authority check reads that voice beside
  the entity's live stamp (ADR-0441 §4:1). *Evaluated.*
- **Where a chat's stamp is read from.** One thing record serves the system's chat, whichever
  conversation (`place_connection` gives `OWN_CHAT_CONNECTION`); place settings are kept per place
  (`place_acts.starting_viewers_of`). *Read.*
- **The reads that swallow a fault.** `place_acts.starting_viewers_now` reads a fault reading the
  settings as viewers of no one and a fault reading the carrier as an unidentified carrier;
  `place_acts.viewers_resolved` reads a fault reading a group as no members. Each is narrower than
  the truth. *Read.*
- **What the phase holds.** `PhasePath` is given a table store and a thing record store and no
  identity store and no place settings store; its `tables` is read by `PhasePath._narrowed` and
  `PhasePath._tables_now` alone. *Read.*
- **The words.** Planning's judge refuses a call naming no offered capability with "no capability
  of that name was offered" (`RefusedCall` in `orchestration/planning.py`), and `_text_place`
  answers a label naming no connection with "names no connection you were shown" and the
  connections the work may name. *Read.*
- **An item's `where`.** `_Request._where` gives an item's place a label, and the Connections
  section an entry for it, where `PlanningInputs.shows` lets it; on `main` that is `CouldUse.shows`,
  which weighs the system's chat as one connection, by whether a `send_text` into it could run at
  the work's ceiling. *Read.*
- **Whom an entry reaches.** `_Request._entry` prints whom a connection reaches by
  `_Naming.reaches`, which gives a `P` label wherever the request's label book is set, and planning
  always sets it: in a work that is no person's, each entry names its person by a `P` label, as
  ADR-0364 §3:3 has it. *Read; evaluated.*
- **Test helpers.** PI-b1's tests import `tests/orchestration/test_phases_approval_outcome.py`,
  which imports `_DECLARED_BOOK` from `tests/orchestration/test_phases_could_use.py`; most test
  files that build a phase harness or an engine harness wire no thing record store (found by
  searching the test tree for `phases_harness(` and `Harness(` built with no `things=`). *Read.*

**Words** are ADR-0420's, ADR-0424's and ADR-0445's: a declaration, a connection, a **chat** and
**no chat** (ADR-0424 §2:2), a stamp, the start, the starting privacy, **the entry** (ADR-0445
§4:2), a work that is no person's, the build, the last lane. **The test** is ADR-0420 §10:4's,
over a stamp. A **live stamp** is a requester's stamp as ADR-0441 §4:2 has the authority check read
it. A chat's **classification** is whether it is kept at its own stamp, shown by the entry, or not
shown (ADR-0445 §7:2). **Shape A** is a work whose trigger's score holds no stamp of a speaker that
its requesters' live stamps hold; such a work is no person's (ADR-0439 §3:2). A bare section
reference, such as §3:1, is to this decision.

## Decision

We will build PT-b as one change; leave unkept, and show by the entry, a chat whose own stamp
passes the test only through a requester's live stamp, and keep from the start a profile part that
passes it so, recording the start's live stamps against ADR-0441 §4:4; keep and classify each chat's stamp at the
first round that shows it, once for the work, and give a taking work none of the stopped work's;
form a hub chat conversation's stamp from its own place's starting viewers, and read every fault in
forming it as a stamp not formed; hand the test the requesters' trust marks, or none; answer a
call naming what was not shown as one naming nothing; give an item's `where` an entry by the same
test; and record outcomes ADR-0445 §13 does not list. We will also say when each point ends and
what each changes against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge, each until the moment §10 names for it
> and at the latest until the last lane, describe what the hub does from PT-b's merge, and decide
> nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core` type,
> field, value, stored shape or wire frame.

§1:3 holds PT-b to no more than ADR-0445 §1:3 does. What PT-b adds to say where a chat's stamp
comes from, a `ShownSource` member and the place beside a kept step, is `orchestration/`'s and
held in memory, "stored by no record" (`ShownStamp`, *read*).

### 2. One change

> **Normative.** PT-b is built as the one change ADR-0445 §2:1 and §2:3 name, one lane and one
> pull request, and is not cut into a change of values read by nothing and a swap.

**Why.** The one cut the survey found is values first: each chat's stamp formed and classified by
the test, read by nothing, then the swap. It buys review size and not merge order: the first piece
imports PI-b1's test, and PI-b1 merges after PI-a (ADR-0449 §2:6). No other piece leaves `main`
working and moves nothing: §8 of ADR-0445 alone would refuse at the judge a call `main` hands to
the check, which records a refusal of its own (ADR-0368 §8:5), so it alters what a call does and
is bound by ADR-0445 §2:5's *after PI*. The one piece that moves no production outcome is the
branch `LookUps._connections_search` takes where `owner_records` is false, which production never
passes where the cut decides (`pass_owner_records`): one reader, not a part. *Read.*

**A reading.** ADR-0445 §2:3's bare "§11" is ADR-0445's own §11, by its rule that a bare section
reference is to that decision; PT-b builds nothing of ADR-0420 §11.

### 3. A stamp whose speaker the start holds only by a live read

> **Normative.** For the length of the build, where a chat's own stamp passes the test only because
> the start holds its speaker by a requester's live stamp, and the trigger's score holds no stamp
> of that speaker, the stamp is not kept and the chat is shown by the entry (ADR-0445 §4:2).

> **Normative.** §3:1 ends with a decision, made at the last lane at the latest, on what a
> requester's live stamp is in the finished design; this decision does not choose it.

> **Normative.** For the length of the build, and until the decision §3:2 names, a requester's live
> stamp may also be read, as part of the start, by ADR-0420 §10:4's test of a tool's or a
> connection's stamp and by ADR-0420 §9:5's test of a profile part; it is still stored nowhere, carried into no write, and changes neither the
> activation's score, nor any stored score, nor any write's carried score (ADR-0441 §4:4).

> **Normative.** For the length of the build, and until the decision §3:2 names, a part of a
> profile that passes ADR-0420 §9:5's test only because the start holds its speaker by a
> requester's live stamp, at all or at the sureness that lets it pass, is not put in front of the
> work at the start (ADR-0454 §2:2), and is shown only by a read a model makes, as ADR-0420 §9:5
> has for a part that fails.

**What it rests on, and §3:3.** §3:1's condition is defined over the start PI-b1 builds, which
holds the requesters' live stamps by the coordinator's ruling on PR #4143 (the Context); ADR-0445
§6:1 says only "the work's requesters". ADR-0441 §4:4 reads: "A live stamp's viewers are anyone,
and it is stored nowhere, carried into no write, handed to no check but `check_authority`, and
changes neither the activation's score, nor any stored score, nor any write's carried score." The
start test is a check a live stamp is then handed to, so §3:3 records that reading of the start,
and §11 the partial supersession of §4:4 in *handed to no check but `check_authority`*.

**How §4:4's last limb is kept.** A live stamp enters no score of itself: the test reads it and
keeps nothing. What the test passes can be kept, a chat's own stamp as a kept step (ADR-0445 §2:3),
so the limb holds only where no stamp passes the test by a live stamp alone and is then kept. For a
chat, §3:1 is exactly that rule: every chat's stamp is at `normal`, and a stored stamp holds no
sureness above `normal`, so where the trigger's score holds a stamp of the chat's speaker, at `weak`
or `normal`, the chat's stamp passes on that stamp alone, whatever live stamp stands beside it; a
chat's stamp passes by a live stamp alone only where the trigger's score holds no stamp of its
speaker, which §3:1 does not keep (*evaluated*, §3's note). For a tool and a connection that is
no chat, the stamp is `HUB_STAMP`, whose voice is skipped. For a part of a profile, §3:4 is the
same rule: a part's stamp may be at `weak`, so a live stamp at a sureness lower than the trigger's
stamp of the same speaker can let it pass where the trigger's stamp alone does not, and a part put
in front of a work enters the activation's score (ADR-0438 §2:3, ADR-0454 §3:3), which §3:4 does
not let happen. So no live stamp moves a score through either test.

**The case §3:4 was found on; this list is not exhaustive.** A person's work whose trigger's score
holds the owner at `normal` and whose live read of the owner's link is `weak`, the link having
fallen between arrival and take-in (ADR-0439 §8:2), and a part stamped (the owner, anyone, `weak`):
the part fails the test with no live read and with a live read at `normal`, passes it with the live
read at `weak`, and, put in front, would take the activation's `derived_level` from `normal` to
`weak` (*evaluated* on PI-b1's test at `f989dffa8` and on `main`'s `core`; the work a person's,
`persons_work` giving the owner). Whether a part is ever stamped at `weak` in production is **not
established**.

**What §3:1 and §3:4 come to.** Adding a stamp to the start can only let a stamp pass the test,
never make it fail: the viewers limb reads the starting privacy alone, and the voice limb a speaker
held at a lowest sureness that one more stamp can only lower. So a stamp passes against the start
without the live stamps exactly where it passes against the start with them and §3:1 or §3:4 lets
it count. The effect of the two rules is the test read against the start without the live stamps,
for anything that would be kept in the score or shown: a chat kept at its own stamp, a part put in
front at the start. The live stamps change no classification and no showing.

**Why it is a supersession, not a reading.** ADR-0445 §6:1 puts the work's requesters in the start,
so in shape A the speaker is held there, the test holds, and ADR-0445 §4:1 has the chat "shown ...
with its own stamp", a clause §1:2 there says does not end with the build; ADR-0445 §2:3 has PT-b
keep that stamp; and ADR-0445 §6:2's second limb has a chat enter "by its own stamp only where
§10:4's test holds for it and otherwise by the entry's `HUB_STAMP`", which reads as entering by its
own stamp where the test holds. §3:1 does none of these, so §11 records the three superseded in
part for the case.

**Why the stamp is not kept.** Kept, it would move the activation's derived values. *Evaluated* on
`main`'s `core`, a trigger's score of Unknown at a chat's viewers with `HUB_STAMP`, taken together
with that chat's own stamp (the owner, the same viewers, `normal`): `derived_say` goes from no
people to the owner, `derived_level` from none to `normal`, and `derived_home` from shared to the
owner's, while `privacy_of` does not move; the holders and the home of every write that takes in
the activation's score (ADR-0438 §3:1) would move with them (read, not driven), while no verdict
of the authority check would, the live stamp already holding the owner in the score it reads
(ADR-0441 §4:1). That held for a hub default chat with providers, a hub sensitive chat and a
sensitive line chat. Where the trigger's score holds a stamp of the speaker, at `weak` or `normal`,
a kept chat stamp moves no derived value (*evaluated*), so §3:1's condition is exactly the case
that moves. Not kept, the chat is shown by the entry, whose `HUB_STAMP` every activation's score
already holds from PT-a, so the score is `main`'s; ADR-0445 §6's note, "its speaker is held in the
start at a sureness no higher, so no lowest sureness moves", stays true of every stamp PT-b keeps;
and the survey's outcome N1 does not occur.

**Where it is reached.** Shape A is a work that is no person's (the Context; ADR-0441 §6:2's note
names it), so ADR-0445 §10 and rows R4 and R6 reach it too. **The routes known today; this list
is not exhaustive:**

| Route | How established |
| --- | --- |
| A hub chat message from a device linked to no one when it was written, its sender read as the owner when it was taken in | Read (PI-b1's own test builds it by `admit_channel`); the work no person's evaluated; not driven |

The owner's forward on the line is not a route: its score holds the forwarder's own stamp beside
the forwarded words' Unknown stamp (the Context), so the trigger's score holds the owner.

**What it costs.** Such a work is shown its chats by the entry where they would pass, so its search
does not return them (ADR-0445 §5:1: "never a chat for its entry alone"); a text into one is
offered and checked as ADR-0445 §3:1 and §5:2 have it. It only narrows what is shown.

### 4. When a chat's stamp is kept, and a takeover

> **Normative.** For the length of the build, a chat's own stamp is formed, tested and, where the
> test holds and §3:1 does not reach it, kept, at the first of planning's rounds that lists that
> chat, and not at admission; its classification is fixed then for the work, and no later round
> classifies it again.

> **Normative.** A chat first shown by a search's result or by an item's `where` is classified when
> it is first shown, as §4:1 has it, and fixed so.

> **Normative.** A work that takes another's inputs takes none of the stopped work's shown chat
> stamps: it lists and classifies its own chats as §4:1 has it.

**Why it is a supersession.** ADR-0445 §6:2 reads: "The stamps of what a work is shown at its start
enter the activation's score at admission, as kept steps that a re-run keeps". PT-a reads "what a
work is shown at its start" as taking in what planning's first round lists: it keeps every
connection that is no chat from admission, though such a connection is listed only at planning's
rounds (the Context). On that reading a chat listed at the first round is shown at the start, and
§4:1, which keeps its stamp at that round, makes the first limb false for a chat; so §11 records
it superseded in part, for a chat, in *at admission*.

**ADR-0420 §10:6, read.** "Every stamp a shown tool or connection carries is in the activation's
score from the start" reads, for a chat, as from the first round that shows it, as ADR-0445 §6:2's
second limb already reads it for a chat first shown later. **Why nothing differs.** A chat stamp
PT-b keeps changes no derived value and narrows no privacy: its viewers cover the starting
privacy, within which every later privacy of the work lies, and its speaker is held in the trigger's
score at a sureness no higher, since §3:1 keeps no other (§3's evaluation). So a write made between
admission and that round, the episode's admission write and what understanding writes among them,
carries the activation's score with PT-a's hub stamps and no chat stamp, and every derived value it
would have carried with the chat stamps; only its stamps differ, which the owner's inspection and
export print, a record's score being printed whole (ADR-0450 §4).

**Why a chat is classified once.** A kept step is never taken out. A chat made sensitive after the
round that classified it keeps its classification, and its label still resolves for a `send_text`,
which reaches the checks; on `main` a label once minted resolves at every later round too (the
Context). A later round lists the chat again and adds nothing.

**ADR-0445 §7, read.** §7:1 and §7:2 apply when a chat's stamp is formed. A fault reading the
chat's record after it was classified leaves it shown as classified; a text that is no reply into
it is then a broken call, as ADR-0445 §7:4 and ADR-0427 §3:4 have a chat whose record cannot be
read when the text is sorted.

**A re-run and a join.** A re-run keeps the kept steps (ADR-0445 §6:2) and classifies nothing
again. A join leaves the start as it was (ADR-0445 §6:1; PI-b1's `start_score` holds no joined
input's sender, *read*); a chat a join brings, such as the joined input's own place, is first
listed at a later round and classified then against that start. A join narrows the work's privacy
within the starting privacy, so a stamp whose viewers cover the starting privacy covers it still.

**A takeover (§4:3).** ADR-0445 §6's note left it to PT-b's brief. `ActivationState.take_inputs`
carries the stopped work's lowering alone (*read*); the stopped work's shown stamps are already on
its writes, and a stamp that passed its test might not pass the taking work's.

### 5. What a chat's stamp is formed from, and a stamp that cannot be formed

> **Normative.** A hub chat conversation's own stamp takes the starting viewers of that
> conversation's own place, and the line's chat's those of the line's place, each group they name
> resolved to its present members (ADR-0417 §3:7), and takes as its speaker the person the
> connection's thing record names.

> **Normative.** Where a read a chat's own stamp needs fails, of its place's settings, of a group
> its starting viewers name, of its carrier's link or of its thing record, the stamp is not formed,
> the fault is never read as viewers that cover, and the chat is shown as ADR-0445 §7:2 has it.

**§5:1, a reading.** ADR-0420 §10:2 stamps a connection with "the connection's starting viewers";
ADR-0424 §2:2 makes "each hub chat conversation" a chat, and ADR-0445 §7:1 asks whether a chat's
"settings cannot be read", which are per place (the Context). **The strongest objection:** the
stamp then takes its speaker per connection, from the one record of the system's chat, and its
viewers per place, two granularities in one stamp.

**§5:2, read with ADR-0445 §7.** ADR-0445 §7:1 reads: "A chat whose thing record is missing or
cannot be read, whose settings cannot be read, or whose starting viewers do not name the person its
record names, is not shown with a stamp of its own." §7:2: "Such a chat is shown by the entry
where it is the work's own origin, a place on the list of a work that keeps one, or a place where
an approval's request was asked, a text into it reaching the checks as on `main`; any other such
chat is shown by the entry only where it is the owner's own by a record that can be read, and is
otherwise not shown, a call through it answered as one through no such connection." So a fault
reading the settings, a group or the carrier's link, the record being readable, shows the chat by
the entry; a thing-record fault shows it by the entry only where it is the origin, a list place or
an asked place, and otherwise not at all. §5:2 adds the group and the carrier to §7:1's faults.

**Why the entry is the narrower outcome.** The entry and a chat shown at its own stamp are rendered
by the same `_Request._entry` (*read*); the entry holds nothing stored in the chat or written by a
person (ADR-0445 §4:2), and is never returned by `search_connections` (§5:1 there); a text into it
is offered and checked, and written only through the store bound to the work's sight (ADR-0445
§3:4). Read as the functions give it instead, a group or carrier fault would keep a stamp whose
viewers are narrower than the truth wherever they still cover the starting privacy: *evaluated*, an
owner's sensitive-chat work would keep a hub default chat at the owner alone. No fault makes
reachable a chat that would not be reachable without it: every listed chat of the owner's is shown
(ADR-0445 §3:1).

### 6. The test's arguments, and what PT-b removes

> **Normative.** PT-b's caller hands the test the requesters' trust marks as the authority check
> reads them; where it cannot read them, the phase that calls it holding no identity store or the
> read failing, it hands each person requester an empty set of trusted entities, and no one else.

> **Normative.** PT-b removes `PhasePath`'s `tables` parameter, which loses its last reader with
> `PhasePath._narrowed`, with the argument `app/composition.py` passes it, and keeps its `things`
> to read a chat's record, the authorizer's own table store, and the audience callable
> `PhasePath.attach_audiences` keeps.

**§6:1, evaluated** on PI-b1's branch text of the test. An empty mapping where a person requester
stands raises `ValueError`, so "none" is each person requester mapped to an empty set. Handed none,
the test answers as with the marks for `HUB_STAMP` (the hub is trusted by every requester,
ADR-0418 §6:4) and for the owner's chat stamp, and answers false for an entity's stamp the marks
would pass: none can only narrow. No chat's speaker is an entity in this build (the thing record
store refuses one, ADR-0381 §3:3) and every declaration and every connection that is no chat is at
`HUB_STAMP`, so no answer changes in this build.

**§6:2 and what PO-d2 removes.** ADR-0445 §2:5 and ADR-0451 §2:6 leave to whichever of PT-b and
PO-d2 merges second the readers the first left. By symbol: PT-b removes ADR-0445 §11:2's list and
`PhasePath._narrowed` with its read of `self._audience`; PO-d2 removes ADR-0451 §7:1's and the
send check's readers ADR-0444 §2:5 names; neither removes the callable, which `PhasePath._written`
reads for the sent score PO-e builds (ADR-0451 §12). `channel_kinds.asked_on_a_card` keeps a reader
in `channel_kinds.card_places` and is no one's to remove. *Read.* §6:2 removes one argument in
`app/`, as ADR-0445 §11's note foresaw (*"`PhasePath`'s `tables` reader goes as the offer's"*); what
`PhasePath` must newly be handed for §5:1 and §6:1 is §12's.

### 7. What a model is told

> **Normative.** A call naming a tool the work was not shown is answered in the words a call naming
> a capability the hub never offers is answered with, and a `send_text` naming a chat the work was
> not shown in the words a label never minted is answered with; nothing in either answer tells
> the two apart.

> **Normative.** Where an item's `where` names a conversation of the owner's that the hub's recent
> listing does not hold and the work's sight holds, read through the store bound to that sight
> (ADR-0387 §4:3), the conversation takes an entry and a label by §4:2 and ADR-0445 §7:2, and is
> a place a text may be sent into, within its list where a work keeps one (ADR-0445 §3:2), the
> text reaching the checks and written only through that store (ADR-0445 §3:4).

> **Normative.** Where an item's `where` names a conversation of the owner's that is none of the
> work's own places and that the work's sight does not hold, it takes no label and the
> conversation no entry; a work's own place, its origin or a joined or taken input's place, is
> named from the input as ADR-0387 §4:1 and §4:2 have it, whatever its sight holds.

**§7:1.** ADR-0420 §10:4's tail reads: "a tool not shown is not offered, a call naming it is
answered as a call naming no tool is, a call that would act through a connection not shown is
answered as one through no such connection, and `search_connections` returns only what §10:4 would
show." ADR-0445 §15 left the judge's words to PT's briefs; §7:1 settles them. A chat not shown has
no label (§7:2 gives one only to a chat shown), so its call already meets a label never minted.

**§7:2.** ADR-0364 §3:5 reads: "The section also shows the origin, every single-place connection,
and every connection an item elsewhere in the briefing names by `where`, so every `L` label the
briefing shows names an entry in it." With ADR-0445 §9:2, "takes a label where its place is shown
by §10:4's test or by the entry, and otherwise none", and §6:2's "a chat first shown later", such a
conversation is shown, at its own stamp or by the entry. Where its own stamp fails the test, it
shows an entry and a label that `search_connections` would not return; the entry holds nothing
stored (ADR-0445 §4:2), and the item whose `where` names it was already shown to the work. In a
work that keeps a list, a text into it off the list is refused, as on `main`
(`AuthorizingStage._message`). Row R8 of §9 states what it changes.

**§7:3, and why §7:2 is bounded by the sight.** ADR-0387 §4:1 names the Connections section a list,
"its Connections section (ADR-0364 §3:5)", the clause that puts every connection an item names by
`where` into it, and §4:3 there has "A place on a list that is not one of the work's own, a task's
suggested place or a recent conversation among them, is read through the bound store". ADR-0445
§3:4 reads: "a hub chat conversation a work's sight does not hold is not listed to it (ADR-0387
§4:1, §4:3)", and ADR-0447 §2:1 has "no write and no listing" built for one, §2:4 an informational
event's work "listed" no other. So a `where` entry is an entry on a list, and for a conversation
the sight does not hold, and that is none of the work's own places, §7:3 gives it none, as ADR-0445 §9:2's "otherwise none" has a place not
shown take no label. A work's own place is outside it: ADR-0387 §4:3 and ADR-0445 §3:4 speak of a
place "not one of the work's own", ADR-0387 §4:1 and §4:2 have an own place named from its input
and not from a read of the bound store, and ADR-0447 §2:2 keeps a stranger's reply into its own
origin, a conversation its sight need not hold. **What `main` does there today:** `_Request._where` gives the label where
`CouldUse.shows` lets the system's chat be shown, and `_Request._built_entry` builds the entry from
the place string alone, reading no bound store (*read*). **Whether a work is shown such an item is
not established**: an item the work's sight holds may name a conversation the sight holds through no
message, where that conversation's message was deleted, or where the item is no message, an
episode, a story or a task naming the place. Row R10 of §9 records it.

**Whom an entry reaches.** In a work that is no person's, every entry names its person by a `P`
label, on `main` and from PT-b alike (the Context; ADR-0364 §3:3); ADR-0445 §4:2 allows the entry
that or the hub's own words, and this decision changes neither. ADR-0445 §4's note, that such an
entry gives the name the owner's profile holds, rests on a premise `main` does not bear out
([#4150](https://github.com/leonapivato/ai-assistant/issues/4150)); row R5 records it.

### 8. Outcomes ADR-0445 §13 does not list

> **Normative.** From PT-b, rows R1 to R10 of §9, and from PI-b2 row R11, stand for the length of
> the build as outcomes of tools shown's swap and of §3:4, in production composition with one
> person admitted.

**The survey's N1 does not occur.** Under §3:1 a chat in shape A is shown by the entry, and the
activation's score is `main`'s (§3's evaluation). Row R1 records it.

**What a work that is no person's can in fact run (row R6).** ADR-0420 §10:5 reads: "From PT,
nothing filters what a work is offered or shown by authority: ... a work is offered every
declaration the hub offers save as ADR-0416 §6 has it, subject to §10:4 alone". Authority still
checks every call (`check_authority`, ADR-0418), and every text is checked on privacy (ADR-0445
§5:2). `main`'s ceiling for such a work reads Unknown's row where it reads a member of anyone
(`permission_check._voice`), and the check reads Unknown's voice in every such work's score, an
entity requester's among them (the Context), so a call the ceiling withheld for its row is refused
at the check; one it withheld as a person's work's alone, the Task Scheduler's calls and
`request_approval`, is refused by `PhasePath._not_here`; and an owner's voice short of its row in a
work that is no person's asks and is not done, no request raised (ADR-0441 §6:2). So such a work
runs what it ran on `main`. Unknown's starting rows (`STARTING_ROWS` in
`permissions/starting_tables.py`, *read*) let Unknown run the look-ups, a `send_text` sorted
`reply`, `to_self` or `to_household`, and a search or a forecast whose cost is entered; a search or
a forecast with no cost entered starts at `confirmed` with Unknown let in by none. On `main` a call
naming what the work was not offered reached the same check (ADR-0368 §8:5).

### 9. What changes against `main`

Each row is a case where PT-b gives a work otherwise than `main`, beyond ADR-0445 §13's rows, or
where a merged text says it does, and row R11 one where PI-b2 does under §3:4, in production composition with one person admitted, marked as
ADR-0445 §13 marks: *only narrows what is shown*; *something is now shown or offered that was not*;
*a refusal becomes an ask*; *test-only*; or — where nothing moves. "§13" says whether a row there
lists it.

| Row | Case | `main` | From PT-b | Mark | Rests on | §13 | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R1 | Shape A, a work that is no person's, and a chat of the owner's whose viewers cover its starting privacy | No chat stamp; the score holds Unknown and the hub, the owner only live; found by a search where its ceiling and sight let it | Shown by the entry; the score as on `main`; not found by a search | Only narrows what is shown | §3:1 | Not listed | Evaluated on `core`; the route read, not driven |
| R2 | An owner's work in the line's chat made sensitive (the owner and the carrier), and a hub chat whose viewers do not cover them, a sensitive one (the owner alone) among them | Shown; found by a search | Shown by the entry; not found | Only narrows what is shown | ADR-0445 §4:2, §5:1 | Not listed: rows 1 and 2 name a sensitive chat at the owner alone | Evaluated on PI-b1's test |
| R3 | Before the common providers' group has members, the line's carrier linked (ADR-0420 §14's deploy order): an owner's work in the line's chat (the owner and the carrier), and each hub chat conversation (the owner) | Shown; found | Shown by the entry; not found; the line's chat from a hub chat's work at its own stamp | Only narrows what is shown | ADR-0445 §4:2, §5:1 | Not listed | Evaluated on PI-b1's test |
| R4 | A work that is no person's whose start holds no stamp of the owner, an informational event's, a stranger's, an unidentified sender's and an entity requester's among them, or shape A, and `search_connections` | Finds what the ceiling and its sight allow | Finds no conversation: every chat of the owner's fails the test or is reached by §3:1, and a search returns none for its entry alone | Only narrows what is shown | ADR-0445 §5:1; §3:1 | Not listed: row 12 names a default chat's work | Evaluated on PI-b1's test |
| R5 | A work that is no person's, and whom each Connections entry reaches | A `P` label no person block explains | The same | — | ADR-0364 §3:3; ADR-0445 §4:2 | Listed only by ADR-0445 §4's note, which says the name (#4150) | Read; evaluated |
| R6 | A work that is no person's, and each declaration its ceiling withheld on `main`; this list is not exhaustive: the matter calls, the Task Scheduler's calls (`spawn_task`, `cancel_task`, `list_tasks`), `request_approval`, `stop_work`, `answer_offer`, `send_email`, the booking calls, the person model's calls, and a search or a forecast with no cost entered | Not offered | Offered; each call refused by `PhasePath._not_here` or at the check, or not done with no request raised | Something is now offered that was not; no call moves | ADR-0420 §10:5; §8's note | By ADR-0445 §10:3's condition, and row 5 for an event's work | Read |
| R7 | A chat whose group or carrier's link cannot be read when its stamp is formed, its record readable | Shown as the filter weighs it; a message intake stamps there takes the narrower viewers `starting_viewers_now` gives | Shown by the entry | Only narrows what is shown | §5:2 | Not listed: ADR-0445 §7:1 names a record's and a settings' fault | Read; the narrower viewers evaluated |
| R8 | An item's `where` naming a conversation of the owner's the recent listing does not hold and the work's sight holds, whose own stamp fails the test | An entry and a label where `CouldUse.shows` lets the system's chat be shown; otherwise no `where` | An entry and a label; a text into it reaching the checks and written only through the store bound to the work's sight | Something is now shown that was not; no send moves | §7:2; ADR-0364 §3:5; ADR-0445 §9:2 | Not listed | Read; the check evaluated |
| R9 | The line's carrier linked and no member of the common providers' group, which ADR-0420 §8:9's members exclude, reached only by `set_group_members` leaving it out: an owner's work in the line's chat, and each hub chat conversation whose viewers name no carrier | Shown; found | Shown by the entry; not found | Only narrows what is shown | ADR-0445 §4:2, §5:1 | Not listed | Read; the classification evaluated as R3's |
| R10 | An item's `where` naming a conversation of the owner's that is none of the work's own places and that the work's sight does not hold | An entry, built from the place string, and a label where `CouldUse.shows` lets the system's chat be shown | No label and no entry; a text naming it meets a label never minted | Only narrows what is shown | §7:3; ADR-0445 §3:4, §9:2; ADR-0387 §4:1, §4:3; ADR-0447 §2:1, §2:4 | Not listed | Read; whether a work is shown such an item not established (§7's note) |
| R11 | A person's work whose live read of its requester is lower than the trigger's stamp of them, and a part of the profile stamped at that lower sureness, which passes ADR-0420 §9:5's test only by the live stamp | As `ChosenBy` chooses | Not put in front at the start, in every reader ADR-0454 §3:1 names; shown by a read a model makes | Only narrows what is shown, against ADR-0454 §2:2 alone | §3:4; ADR-0454 §2:2, §3:1 | Not listed, here or in ADR-0454 §7 | Evaluated on PI-b1's test; whether a part is ever stamped at `weak` not established |

**Rows R3 and R9 against the ordinary deployed state.** Neither is it. ADR-0420 §8:9 makes the
carrier of the owner's own line chat a member of the common providers' group; with it a member, a
hub default chat's viewers cover a line work's starting privacy and both chats are shown at their
own stamps (*evaluated*, the survey's grid).

**Row R4's condition.** A work that is no person's because its requesters hold the owner beside
Unknown, in an input whose score holds the owner's stamp, is not R4's: there a chat whose viewers
cover its starting privacy passes the test and is kept (*evaluated* on PI-b1's test, a hub default
chat with providers), and a search may return it where the work's sight holds it, the search
reading through that sight (`scope.sight()` in `LookUps._connections_search`); whether that sight,
which holds an `anyone` bound for the unidentified sender, holds any such conversation is not
established.

**Row R8: what it shows, and why no send moves.** `CouldUse.shows` weighs the system's chat as one
connection, by whether a `send_text` into it could run at the work's ceiling. Where it could not,
`main` neither lists a conversation to the work nor lets it name one by a `where`; from PT-b the
work is shown an entry and a label for one its sight holds (§7:2). ADR-0445 §13's row 7 names, for an entity requester's work, a
call the ceiling withheld and the check could run. For a text it cannot: such a work's score holds
Unknown's voice (the Context), and `main`'s ceiling reads Unknown's row too, so wherever that row
leaves the system's chat out the check refuses the text. *Evaluated* with `check_authority` on
`main`, a score of an entity sender's message (Unknown at none), the entity's live stamp at
`normal` and `HUB_STAMP`, requesters the entity: under `to_household`'s and `to_contact`'s
starting rows the text passes; with either kind's default row at `weak` or `normal` and no row for
Unknown it is refused, `no_one_to_ask`, Unknown's voice short. So R8 newly shows an entry and a
label, and nothing is sent that `main` does not send. The same evaluation makes ADR-0445 §13's row
7's *runs where made* false wherever the ceiling withheld a call for its row: every entity
requester's work holds Unknown's voice, which the ceiling and the check read alike, so §11 amends
that row.

**Changes that move no call's outcome:**

- §2, §4:3, §5:1, §6 and §7:1 move nothing a call does; §7:1 fixes words a model reads.
- §4:1 and §4:2: a chat's classification is fixed for the work, and a label once minted resolves
  at every later round, as on `main`; the writes before planning's first round hold no chat stamp
  and no derived value of theirs moves (§4's note).
- No row is *a refusal becomes an ask*.

### 10. What ends when

| Point | Ends |
| --- | --- |
| §2 | When PT-b merges |
| §3:1, §3:3, §3:4, rows R1 and R11 | With the decision §3:2 names, at the latest at the last lane |
| §4, §5, §6:1 | At the latest the last lane |
| §6:2 | When PT-b merges |
| §7 | At the latest the last lane, or earlier with a decision that rules what a work is shown of a chat it may send into, or that admits a second person's chats as send targets (ADR-0445 §12's row on §3 and §4) |
| §8, rows R2 to R10 | At the latest the last lane; R3 when the common providers' group has members, and R5 with a decision on the words ADR-0375 §12 left open |

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0441 and ADR-0445 and in a dated header note on each, and its amendments in dated header notes on ADR-0445,
> ADR-0452 and ADR-0454 alone, atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified
> bodies; the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0445 §4:1 | **Partially superseded** for the length of the build, for a chat whose own stamp passes the test only because the start holds its speaker by a requester's live stamp and the trigger's score holds no stamp of that speaker: it is shown by the entry | §3:1 |
| ADR-0445 §2:3, in *as a kept step where §10:4's test holds for it*, and §6:2's second limb | **Partially superseded** for the same case: the stamp is not kept, and the chat enters by the entry's `HUB_STAMP` | §3:1 |
| ADR-0441 §4:4, in *handed to no check but `check_authority`* | **Partially superseded** for the length of the build, until §3:2's decision: a requester's live stamp is also read, as part of the start, by ADR-0420 §10:4's test and by ADR-0420 §9:5's test of a profile part; its other limbs stand, the last kept by §3:1 and §3:4 | §3:3, §3:4 |
| ADR-0454 §2:2 | Read: §3:4 adds a condition to its *only where*, which a further condition does not make false; no record | §3:4 |
| ADR-0454's §7 lead and its Consequence *PI-b2's reviewers read every outcome of its change in merged text: ADR-0442 §14's rows, ADR-0449 §9's, and §7's here* | **Amended**: row R11 here is an outcome of PI-b2's change that neither lists | §3:4, §9 |
| ADR-0445 §6:2's first limb, in *at admission* | **Partially superseded** for the length of the build, for a chat: its stamp is kept at the first of planning's rounds that lists it | §4:1 |
| ADR-0445's Consequence *What changes for a person is little, and it is listed in §13* | **Amended**: rows R1 to R4 and R6 to R10 are not in §13 | §8, §9 |
| ADR-0445 §13's row 7, in *runs where made* | **Amended**: a call such a work's ceiling withheld for its row is refused at the check, as on `main` | §9's note on R8 |
| ADR-0452 §7, *The engine offers spawn only to a person's work* and *so an entity requester's work is offered no spawn* | **Amended**: from PT-b every work is offered spawn with every declaration (ADR-0445 §10:4), and a work that is no person's has its spawn refused as not here; no production task carries an entity requester, as §7 says | §11's note |
| ADR-0420 §10:6 | Read: for a chat, from the first round that shows it; nothing derived differs | §4's note |
| ADR-0445 §6:1; ADR-0439 §3:2, §4:1; ADR-0441 §4:1, §4:2, §6:2 | Read: the start holds the requesters; shape A is no person's; a forward is not shape A | §3 |
| ADR-0445 §6's note | Stays true under §3:1; its takeover is left no longer | §3, §4:3 |
| ADR-0445 §7:1, §7:2, §7:4; ADR-0427 §3:4 | Applied, at the stamp's forming: a stamp not formed, the chat shown as §7:2 has it; a later record fault breaks a text that is no reply | §4's note, §5:2 |
| ADR-0420 §10:2; ADR-0424 §2:2; ADR-0417 §3:7, §4:3 | Read: a conversation's stamp takes its own place's viewers, groups resolved | §5:1 |
| ADR-0441 §4:2; ADR-0418 §6:3, §6:4; ADR-0381 §3:3 | Applied: the trust marks, or none | §6:1 |
| ADR-0445 §2:5, §11:2 and its note; ADR-0451 §2:6, §7:1, §12 | Applied: who removes what, by symbol | §6:2 |
| ADR-0420 §10:4's tail; ADR-0445 §8, §15 | Applied: the words | §7:1 |
| ADR-0364 §3:5; ADR-0445 §3:2, §3:4, §6:2, §9:2; ADR-0387 §4:1, §4:2, §4:3; ADR-0447 §2:1, §2:2, §2:4 | Applied: an item's `where`, within a work's list and its sight; none where the sight does not hold a conversation that is none of the work's own places; an own place named from its input | §7:2, §7:3 |
| ADR-0364 §3:3; ADR-0445 §4:2 and its note; ADR-0375 §12 | Read: an entry names its person by a `P` label; the note's premise is #4150's | §7's note |
| ADR-0420 §8:9, §10:5, §14; ADR-0418; ADR-0441 §6:2; ADR-0368 §8:5; ADR-0416 §6 | Applied: what a work that is no person's runs; the deployed group's members | §8's note, §9 |
| ADR-0445 §2:1, §2:3, §2:5; ADR-0449 §2:2, §2:6, §2:7 | Read: one change, its bare "§11" ADR-0445's own | §2 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause. A reader holding
ADR-0445 alone would show a shape A chat at its own stamp, keep it and have it enter by that stamp,
which §3:1 does not, and would keep each chat's stamp from admission, which §4:1 does not: §2:3,
§4:1 and §6:2 are marked, so each takes a partial supersession on the status line and in a dated
note. The Consequence that what changes for a person "is listed in §13", and §13's row 7's *runs
where made*, are unmarked text §9's rows and evaluation make false; ADR-0452 §7's account of the
engine's spawn offer is unmarked text ADR-0445 §10:4 makes false from PT-b. Each supplies no
obligation (ADR-0089 §3:1), so each is amended under ADR-0070 §1 in a dated note. Where the record
goes is ADR-0082's: §1 owes a status-line record only for a named clause a later decision amends or
supersedes, and unmarked text is no such clause; and on a line led by `Partially superseded by`
§2 puts every amendment in the note. So ADR-0445's amendments sit in its note, and ADR-0452's line,
which reads `Accepted`, takes no qualifier. §5 and §7 read ADR-0445 §7 and §9:2 and change neither;
ADR-0445 §15's items on the judge's words and a takeover's stamps are settled by this decision's own
clauses, a stacked addition, and take no record. ADR-0445 §4's note, whose premise #4150 records,
takes none here: no rule of this decision makes it false. ADR-0441 §4:4 is marked, and a reader
holding it alone would hand a live stamp to no test of what a model is shown, which §3:3 does, so it
takes a partial supersession; its line leads with `Partially superseded by`, which §3:3's pair
joins. ADR-0454 §2:2 puts a part in front "only where" the test passes, so §3:4's further condition
makes it false nowhere and takes no record; its §7 lead, that its rows are each case where what a
model is shown changes as PI-b2 lands, and its Consequence that PI-b2's reviewers read every
outcome in ADR-0442 §14's, ADR-0449 §9's and its own §7's rows, are unmarked text row R11 leaves
incomplete, so a dated note amends them, and its line, which reads `Accepted`, takes no qualifier
by the rule above.

### 12. What this decision leaves to others

- **PT-b's brief**, as points and not rules:
  - Every name, module and test.
  - **What `PhasePath` must be handed.** §5:1 needs each place's settings, each group's members and
    the carrier's link, and §6:1 the requesters' trust marks; `PhasePath` holds no place settings
    store and no identity store (the Context). PT-b hands the phase those reads, or has the engine
    form the stamps it lists, and its brief says which.
  - **The harness trap.** Most harnesses wire no thing record store (the Context), so from PT-b they
    hide every chat but the origin, a list place and an asked place (ADR-0445 §7:2), an outcome
    production does not have: production writes a record for every connection at every start
    (ADR-0381 §4:1). PT-b's fixtures wire one (`owners_things` in
    `tests/orchestration/phases_support.py`), with a member in the common providers' group and the
    line's carrier linked, or a default chat reads as a sensitive one and rows R2 and R3 cannot be
    told apart from ADR-0445's rows 1 and 2.
  - **The faults.** `place_acts.starting_viewers_now` and `place_acts.viewers_resolved` swallow the
    faults §5:2 needs, so PT-b reads each fault itself; a fault reading the trust marks gives each
    person requester an empty set (§6:1).
  - **The trust marks' shape** (§6:1): each person requester mapped to an empty set, never an empty
    mapping.
  - **Test helpers.** `_DECLARED_BOOK` stays importable where PI-b1's tests reach it through
    `test_phases_approval_outcome.py`; the helpers ADR-0451 §12 names are rewired by whichever of
    PT-b and PO-d2 merges second.
  - **A comment made false.** `Engine._scheduling`'s "spawn is offered only to a person's work".
  - **An item's `where`.** For a conversation that is none of the work's own places,
    `_Request._where` and `_Request._built_entry` read it through the store bound to the work's
    sight before giving a label or an entry (§7:2, §7:3); today they read none. A work's own place,
    the origin `_Request._connection_entries` adds among them, is named from its input as before
    (ADR-0387 §4:1, §4:2), so a stranger's reply into its own origin keeps its label (ADR-0447
    §2:2).
- **PI-b1's lane**: its pull request cites §3:3 for the live stamps `ActivationState.start_score`
  holds, and its test's documentation names it beside the coordinator's ruling on PR #4143.
- **PI-b2's lane**, which builds §3:4 (ADR-0449 §2:3), and its brief: a part that passes ADR-0420
  §9:5's test only because the start holds its speaker by a requester's live stamp is not put in
  front at the start, in every reader ADR-0454 §3:1 names; the test read against the start without
  the live stamps gives that answer (§3's note); a fixture for §3:4's case needs a link read at
  `weak` at take-in over a message that arrived at `normal`, and a part at `weak`.
- **The coordinator**: row R8 told to the owner, beside ADR-0445 §13's row 7, as a showing they can
  overrule.
- **The last lane**: what a requester's live stamp is in the finished design (§3:2).
- **A later change of wording**: the words ADR-0375 §12 left open for a `P` label in a work that is
  no person's (row R5, #4150).
- **The owner**, as earlier decisions left it and this decision does not touch: ADR-0445 §15,
  "whether a work that is no person's may raise a confirmation request (ADR-0441 §6:2 stands until
  then); and another person's chat as a send target, once a second person is admitted"; ADR-0451
  §12, ADR-0420 §19's fifth question, "Which other providers get an entity at deploy, the email
  account's among them?"; and ADR-0424 §7, "When a tool that reads a person's account exists, its
  stamp, that person's with the viewers they chose (ADR-0414 §15:2), comes back by its own
  decision."

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 13. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11:

- As first given and checked by this lane against the merged text and the code: the one change
  (§2); a takeover (§4:3); a conversation's own place's viewers (§5:1); the trust marks (§6:1); the
  smaller records (§6:2, §2's reading of "§11", §11's record on ADR-0452); the words (§7:1); an
  item's `where` (§7:2); the rows of §9; and the harness trap as a point for the brief.
- Given anew after this lane stopped on them: §3, first given as a reading, which ADR-0445 §4:1 and
  §6:1 make a partial supersession, now recorded with the reason and when it ends; and §5:2, first
  given as showing every chat whose stamp cannot be formed by the entry, which ADR-0445 §7:2 does
  not for a thing-record fault outside the origin, a list place or an asked place, now read with
  §7:2.
- Given after this lane stopped on it, on writing §7:2: row R8 stands, told to the owner beside
  ADR-0445 §13's row 7. It was given for a text such a work could send; the pre-review found, and
  this lane evaluated, that no such text is sent, so the ruling stands for what R8 shows, and the
  send it was given for does not occur.
- Given on a pre-review of the draft: the record on ADR-0445 §6:2, in its first limb for a chat and
  its second for §3:1's case, in place of the draft's reading of §4:1; the owner's forward on the
  line removed from §3's routes, the draft having taken it for one, and shape A stated as a work
  that is no person's; the draft's §7:3, that a work that is no person's names no person's profile
  name in an entry, withdrawn, `main` printing a `P` label there; row R8 marked as showing and
  sending nothing new, and ADR-0445 §13's row 7 amended; §7:2 bounded by a work's list, and, after
  this lane stopped on how "listed" reads, by the work's sight, with §7:3 and row R10; R4 stated
  by its condition; R6 stated by its condition and marked not exhaustive; R3 made single-valued,
  with R9; the reading of ADR-0445 §7 after a chat is classified; what `PhasePath` must be handed,
  and a trust-mark fault read as none; and what §3:1 rests on.
- Corrected on the lane's report: §7:2, whose entry a search would not return where the stamp fails
  the test.
- Corrected by this lane on the architecture review's round, applying the clauses §7:3 rests on:
  §7:3 reaches only a conversation that is none of the work's own places.
- Given after the architecture review's round, which found ADR-0441 §4:4 unreconciled: §3:3, the
  coordinator's ruling on PR #4143 that the start holds the requesters by their live stamps
  (ADR-0445 §6:1), recorded here because no merged decision held it, with ADR-0441 §4:4 superseded
  in part. Two readings were considered and not taken: reading §4:4's "no check" as the checks of
  a call alone, which leaves that unqualified text false; and building the start without live
  stamps, which reads ADR-0445 §6:1's "the work's requesters" out of the start for a requester no
  stamp of the trigger holds.
- Given after this lane stopped on the ruling's reach to ADR-0420 §9:5's test of a profile part,
  with the case §3's note gives: §3:4, §3:1's rule for a part, so that §3:3 reaches the part test
  with ADR-0441 §4:4's last limb kept; PI-b2 builds it.
- Accepted from the lane's report: §6:1's precision, an empty set per person requester; and the
  survey's objection to §5:1.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; the evaluations on `core`, on `check_authority` and on PI-b1's test; §9's rows and their
marks; the notes on rows R3, R8 and R9, and §7's on R10; §10's endings; and §11's account of the records.

## Consequences

- PT-b's reviewers read every outcome of its change in merged text: ADR-0445 §13's rows and §9's.
- A work in shape A, which is no person's, is shown its chats by the entry and its score moves
  nowhere; a hub chat message from a device linked to no one is the known route.
- A chat's classification is fixed for the work at the round that first shows it, and its stamp
  enters the score then, not at admission; a fault reading what its stamp needs leaves it shown by
  the entry, or not shown where ADR-0445 §7:2 says so.
- An entry in a work that is no person's names its person by a `P` label, as on `main`.
- One row shows an entry and a label a search would not return (R8), and sends nothing `main` does
  not; it is told to the owner beside ADR-0445 §13's row 7, whose *runs where made* does not occur.
- An item's `where` naming a conversation the work's sight does not hold takes no label and no
  entry (R10), where `main` builds one from the place string.
- A requester's live stamp is read by the start test and moves no score through it: a chat or a
  part that passes only by it is neither kept nor put in front (§3:1, §3:4).
- No `core` value, Protocol member or wire frame moves with PT-b.
- **Revisit** if a decision rules what a live requester stamp is (§3:2), if a route to shape A
  besides the hub chat message from a device linked to no one is found, if the words ADR-0375 §12
  left open are decided, or if the build is deployed before the last lane.

## Alternatives considered

- **Cutting PT-b into values first and the swap (for §2).** It buys review size and no merge
  order, the first piece needing PI-b1's test.
- **Keeping a shape A chat's stamp and recording the movement (for §3).** Every later write's
  holders and home would gain the owner where `main`'s hold a stranger alone, and ADR-0445 §6's
  note would be false, for a voice the start holds only by a read of a link.
- **Testing against the trigger's score alone (for §3).** It would read two starts where ADR-0445
  §6:1 has one, and hide a chat at its own stamp from every requester the trigger does not stamp.
- **Reading ADR-0441 §4:4's "no check" as the checks of a call (for §3:3).** It would leave that
  unqualified text false of the start test.
- **Putting in front a part that passes only by a live stamp (for §3:4).** Its stamp would enter
  the activation's score, moving its derived level, so ADR-0441 §4:4's last limb would not hold.
- **A start with no live stamps (for §3:3).** It reads ADR-0445 §6:1's "the work's requesters" out
  of the start for a requester no stamp of the trigger holds, and reverses the coordinator's ruling
  on PR #4143.
- **Listing a work's chats at admission (for §4).** It keeps ADR-0445 §6:2's first limb as written,
  at the price of a listing nothing shows before planning's first round.
- **Reading §4:1 as ADR-0445 §6:2's second limb, with no record (for §4).** PT-a keeps what planning
  lists from admission, so a chat listed at the first round is shown at the start on the merged
  reading.
- **Classifying a chat again at every round (for §4).** A kept step is never taken out, so a later
  round could show by the entry a chat whose own stamp the score already holds.
- **A takeover taking the stopped work's shown stamps (for §4:3).** A stamp that passed one work's
  test may not pass another's.
- **Reading a group or carrier fault as the functions give it (for §5:2).** It keeps a stamp known to
  be narrower than the truth.
- **A `where` entry for a conversation the sight does not hold (for §7:3)**, as `main` builds one:
  ADR-0445 §3:4 and ADR-0387 §4:1 and §4:3 keep such a conversation off every list a work is shown.
- **A distinct refusal for a tool or a chat not shown (for §7:1).** It would tell a model that the
  thing exists.
- **Only listed chats taking a `where` label (for §7:2).** ADR-0364 §3:5 shows every connection an
  item names, so every `L` label names an entry.
- **The hub's words in every entry of a work that is no person's (withdrawn from §7).** `main`
  prints a `P` label there, as ADR-0364 §3:3 has it; words in its place are the change of wording
  ADR-0375 §12 leaves open, not PT-b's.
