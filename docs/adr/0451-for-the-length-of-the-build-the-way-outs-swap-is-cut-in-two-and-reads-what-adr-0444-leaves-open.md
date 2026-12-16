# 451. For the length of the build, the way out's swap is cut in two and reads what ADR-0444 leaves open

- Status: Accepted, §9's row V11's *The one row that sends where `main` refuses*, the heading of its note and a Consequence amended by ADR-0460
- Date: 2026-12-11
- Scope: lane PO-d, the way out's swap (ADR-0444 §2:5), and what it does that ADR-0444 §15's rows
  do not name, holding for the length of the build alone, each point until the moment §10 names
  for it. It states its status and scope (§1); the cut (§2); what cannot be read (§3); what a
  named thing supplies, and a kind with no table (§4); the ground (§5); the sorting (§6); a
  function left with no reader (§7); outcomes ADR-0444 §15 does not list (§8); what changes
  against `main` (§9); what ends when (§10); earlier decisions (§11); what it leaves (§12); and
  whose each point is (§13).
- Authorization: the coordinator's rulings of 2026-12-11, given to the lane that wrote this
  decision, which the coordinator assigned 0451; two of them given anew, and two corrected, after
  that lane stopped on them (§13). The work is owner-directed and under no milestone, by the
  owner's direction of 2026-12-06 that the one build needs none. No owner sentence is quoted here
  and none was asked: **every rule below is the coordinator's ruling, and every wording this
  decision's own** (§13).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It cuts PO-d into two changes, reads what ADR-0420's way out
  and ADR-0444 leave open for them, and reads ADR-0444 §1:3's bar on `core` types against the
  `CallAudience` PO-c built (§1:4); so it takes the architecture review.
- **Partially supersedes**, for the length of the build, ADR-0444 (§2:1, in *five changes, PO-a to
  PO-e*; §2:8, in *binds PO-d*, for PO-d1 alone); and **amends** ADR-0444's unmarked text in its
  title, the places that count PO's changes or say which can merge before PI, §2's note, the
  Consequences and Alternatives that §11 names, §15's lead, its rows 3, 4, 12 and 13 and two of its
  bullets, and ADR-0420's unmarked note on `reaches_named_addresses` in §4 (§11). It amends nothing
  else.
- Amended: 2026-12-15 by [ADR-0460](0460-for-the-length-of-the-build-how-the-authorizers-swap-is-read-and-what-it-changes-that-adr-0451s-rows-do-not-list.md) — unmarked text a later decision makes false, for the length of the build. §9's row V11, *The one row that sends where `main` refuses*, the heading of §9's note on it, *Row V11, the one row that sends where `main` refuses*, and the Consequence *One row sends where `main` refuses (V11)*: from PO-d2's merge, ADR-0460's rows K1, K2 and K3 also send what `main` refuses or holds back, and its row K4 runs unasked what `main` asks about, each told to the owner as one they can overrule. Once PO-d2 has removed the withholding ADR-0455 §6:1 has PI-b3c build, a first-pass block whose people are no one and whose privacy does not cover the cut's privacy is shed by the privacy ground and the work re-runs, so a reply and a card `main` refuses for that block are sent where the re-run's score covers their place (ADR-0460 §3, row K1). A send into a place whose audience, as the owner's commands set it, names neither the owner nor no one, from a work whose privacy covers that audience, is covered, as V11's audience of no one is (row K2). "Couldn't finish" is written into a place the present privacy covers whose declared audience the mark does not hold (row K3). And an email whose linked provider and linked recipients the work's privacy covers runs unasked once the owner's command lowers its row (row K4). V11's own case, routes and ending stand. No marked clause changes by this note: an amendment under ADR-0070 §1, recorded in this note and on the status line (ADR-0082 §1, §2). It takes effect on ratification of ADR-0460.

## Context

ADR-0444 §2:5 gives lane PO-d the swap: "the authorizer calls `check_privacy` and hands the
ground (ADR-0420 §4:5), ADR-0420 §4:8, §4:9 and §4:11, §3:6's sorting by the audience a place's
settings give (with ADR-0429 §6:3), and every removal §4:10 lists with every other reader of what
it removes, with §6:2, §7 to §10 and §12:5 of this decision". PO-a, PO-b and PO-c have merged:
`check_privacy` and the look-up `call_audience` are on `main`, called by nothing. A read-only
survey of `main` for PO-d, made before any of its code, found a change the size of PI-a, points the
merged text leaves open and outcomes ADR-0444 §15 does not list or lists only by a row's general
wording. ADR-0444 §17:1 bars citing it for a case its rulings do not name. The coordinator ruled
each point; the lane writing this decision checked each ruling against the merged text and the
code, stopped on two, and the coordinator gave them anew (§13). ADR-0441, ADR-0442, ADR-0444,
ADR-0445 and ADR-0449 did the same for earlier lanes.

**As read**, on `main` at `eb1d79202` (`main` then moved to `cfabeed04` by decision files
alone), on PI-a's branch (core/the-sight-by-stamps) and on PT-a's
(orchestration/the-hubs-stamps). Each fact is marked *read* (from the text or the code) or
*evaluated* (by running `core`'s and `orchestration/`'s pure functions on `main`: `check_privacy`,
`privacy_of`, `score_of_block`, `said_score`, `scores_together`, `derived_reach`, `send_outcome`,
`card_outcome`, `check_authority`, `text_kind`; no engine was driven).

- **The check of a send is one mechanism.** `send_outcome` and `card_outcome` in
  `orchestration/send_check.py`, read against the work's mark (`_Round.mark`, from `_marked`), are
  what `AuthorizingStage._call_sent`, `_text_ruled`, `_message_sent`, `_card_checked`,
  `_ticket_sent` and `_ticket_text_sent` decide by. Calls, texts, the round's own message and cards
  share it, so it is swapped whole or not at all (ADR-0420 §12:1, ADR-0444 §2:7). *Read.*
- **What PO-c left.** `CallAudience`, `PrivacyCheck`, `PrivacyVerdict`, `RecordedCall.privacy`
  and `FixedGround.PRIVACY_SHORTFALL` are `core`'s; `PROTOCOL_VERSION` 172 already carries
  `RecordedCall.privacy` on every frame that carries a call's entry. `RecordedCall`'s validator
  ties a `PrivacyCheck` to its `AuthorityCheck` by kind and by ticket, not by ground
  (`RecordedCall._privacy_beside_its_authority`). *Read.*
- **What PO-d reads through.** `PlaceSettingsStore.settings`, `IdentityStore.find_link` and
  `group`, `PermissionTableStore.tables`, and the bound memory, story and plan stores
  (`MemoryStore.get`, `StoryStore.header` and `notes`, `PlanStore.scheduled_tasks`) are on `main`;
  PO-d needs no member they lack. *Read.*
- **The look-up's fault.** `call_audience` answers `AUDIENCE_UNREAD` where the members of a group
  the kind's stated audience names cannot be read (a stated audience naming a group with no
  identity store wired among them), where the link of the provider's connection cannot be read,
  and where the link of an email address cannot be read; `check_privacy` refuses it as an
  argument. Its module text says that what a caller does then is decided by no merged decision.
  *Read.*
- **What a call names.** A held result, which `reread_result`'s R names, is never saved
  (`orchestration/held_results.py`). A running work's episode is written open by its admission,
  before any of its processing runs (`ActivationWriter.admit`), and an `EpisodicMemory` stores one
  score; a work whose admission write was not made has none. *Read.*
- **A kind with no table.** `table_of` gives none for it, and `check_authority` then refuses
  `no_one_to_ask`, with no fixed ground and with `PRIVACY_SHORTFALL` alike; a stated audience of no
  one, with no provider and no target, is covered by any privacy. *Evaluated.*
- **The sorting on `main`.** A text's audience is its place's declared one (`audience_of`), and
  only a hub chat conversation and the line's chat take a text (`CONNECTION_KINDS`), each
  declaring the owner; so every text that is no reply and into no requester's own place sorts
  `to_household`. *Read; `text_kind` evaluated.*
- **`reaches_named_addresses`.** Read by `AuthorizingStage._call_send` alone, on `main`, on PI-a's
  branch and on PT-a's, beside its own tests; `RoundToAuthorize.reaching_named` feeds only
  `_call_send`; `ConnectionKind.reaches_named` is also read by `orchestration/planning.py`.
  *Read.*
- **The round's own message.** `PlannedRound.message` is documented "Always `None`", and its one
  construction, in `orchestration/planning.py`, sets none. *Read.*
- **The reason words.** Planning shows the round after a call that needs a yes by
  `_ASK_BY_REQUEST` whatever its reason (`_needs_you` in `orchestration/planning.py`); but the
  reason is kept in the call's `RecordedCall.reason` (`CallOutcome` in
  `orchestration/phase_path.py`), and planning's full view of an episode (`_full_call`) shows "it
  needed approval" followed by it to a later work, so the words a later model is shown move with
  them. *Read.*
- **PI-a's stores.** PI-a rewrites the stores PO-d1's reads go through, the memory, story,
  conversation and plan stores in `memory/` and `planning/`, and their members' documented meaning;
  it leaves `orchestration/bound_stores.py` as it is. Every Protocol member's signature in
  `core/protocols.py` at PI-a's head equals its signature at PI-a's base, as ADR-0442 §10:1 has it.
  *Read (the source diff's files); evaluated: the 360 members' arguments and returns compared.*

- **A place whose audience is no one.** `set_place_audience` takes an audience of no one for a
  place the hub carries itself, a hub chat conversation or the approvals, which has no carrier, and
  `set_starting_viewers` then takes starting viewers of no one (`set_audience`,
  `set_starting_viewers` and `starting_viewers_of` in `orchestration/place_acts.py`). A stranger's
  message in such a chat is stamped Unknown with viewers of no one, so its work's privacy and mark
  are no one (`message_said`, `speakers_under`, `derived_reach`); `main` refuses its reply into
  that chat (`send_outcome` gives `no_persons_work`), where `check_privacy` covers it. An owner's
  work holding a block whose reading is missing (ADR-0448 §3:1) has privacy and mark no one too:
  `main` refuses its reply and its card (`for_outside_the_mark`), where `check_privacy` covers the
  reply and the panel's audience covers the card. *Read; each outcome evaluated.* A stranger's
  activation is never absorbed by, or offered to, an owner's: absorbing and offering read two
  activations as the same person's first (`_same_matter` in `orchestration/matters.py`). *Read.*

**Words** are ADR-0420's, ADR-0444's and ADR-0449's: a call's audience, a stated audience, a
provider, a target, covered and short, the build, the last lane, a default chat with providers.
**PO-d1** and **PO-d2** are §2's. The works §8 and §9 name: **t**, a task's firing; **a**, an
approve's work, each where the task was set, or the request asked, in a default chat with
providers; **n**, a default-chat work with providers whose activation's score a converted block
has narrowed (ADR-0438 §2:3); **u**, a stranger's work, from an unlinked device in an owner's hub
chat that is a sensitive chat; **e**, a default-chat work in a hub chat conversation before the
common providers' group has members. A bare section reference, such as §3:1, is to this decision.

## Decision

We will build PO-d as two changes, the reads first and read by nothing, the swap second; hold a
call whose audience or named record cannot be read not done; read a held result and a running work
as their records are; read a kind with no table at the starting audience; tie the privacy ground to
a short verdict in the code alone; sort a text by its place's set audience with each group
resolved; remove a function the swap leaves with no reader; and record four outcomes of the build
that ADR-0444 §15 does not list, with the test, a case for every source, that will show them ended,
and two that are not the build's. We will also say when each point ends and what each changes
against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge, each until the moment §10 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core` type,
> field, value, stored shape or wire frame.

> **Normative.** ADR-0444 §1:3's *those ADR-0420 §15 gives lane PO* reads as including
> `CallAudience`, which ADR-0420 §4:4 makes every `PrivacyCheck` hold whole.

ADR-0420 §15's table gives PO `PrivacyCheck` and does not name `CallAudience`; ADR-0420 §3:8 names
it a `core` record, §4:4 has a `PrivacyCheck` hold "the call's `CallAudience`, whole", and ADR-0444
§2:4 orders PO-c to build it. A `PrivacyCheck` cannot be added without the record it holds, and
§15 is unmarked and binds nothing (ADR-0089 §3:1), so what ADR-0420 gives PO is what its marked
clauses give. §1:4 is a reading: no sentence of ADR-0444 becomes false, and PO-c added nothing §1:3
bars. §1:3 here holds PO-d to no more than ADR-0444 §1:3 does: the Context's reads show it needs
none.

### 2. The cut

> **Normative.** PO-d is built as two changes, PO-d1 and PO-d2, each one lane and one pull request,
> each leaving `main` working and each bumping `PROTOCOL_VERSION` where ADR-0124 §9:2 requires it.

> **Normative.** PO-d1 builds what nothing reads: the code beside each declaration whose call names
> a stored record that names those records and reads their scores through the work's sight
> (ADR-0444 §6:2, with §3:2's read, §4:1 and §4:2 of this decision); the reads §6's sorting and a
> card's surfaces (ADR-0444 §8:1) need; and slots for a `PrivacyCheck` on `CallVerdict`,
> `MessageVerdict` and `_Checked`, each `None` by default; it calls no check, removes nothing and
> moves no outcome.

> **Normative.** PO-d2 builds the rest of ADR-0444 §2:5: the authorizer calls `check_privacy`,
> supplied with PO-d1's reads, and hands the ground, with ADR-0420 §4:8, §4:9 and §4:11, §3:6's
> sorting, every removal §4:10 lists with every other reader of what it removes, ADR-0444 §7 to
> §10 and §12:5, and §3, §4:3 and §5 to §8 of this decision.

> **Normative.** PO-d1 merges after PO-a and PO-c and may merge before PI.

> **Normative.** PO-d2 merges after PO-d1 and after the last of PI-a, PI-b's three changes and PI-c,
> and may be built against PI-b1's values before PI-b3 merges.

> **Normative.** Each "PO-d" a merged clause names for what is checked, removed or changed reads as
> PO-d2, and each "after PO-d", "from PO-d" and "at PO-d's merge" as after, from or at PO-d2's
> merge; ADR-0444 §2:5's list reads as the two changes together, PO-d1 building §6:2's code and the
> reads, and PO-d2 the rest.

**Why PO-d1 may merge before PI.** ADR-0444 §2's note gives the reason PO-a to PO-c may: an
"after" of ADR-0420 §12:2 "orders a change that alters what a call does, what is sent or what a
model is shown behind the lanes whose mechanism it reads". PO-d1 is read by nothing and alters none
of those. ADR-0444 §2:8, which binds "PO-d" after PI, would hold PO-d1 there under §2:6's reading,
so §11 records it superseded in part, for PO-d1 alone. ADR-0449 §2:7 merges PO-d "only as ADR-0444
§2:8 and ADR-0445 §2:5 order them", so it follows §2:8 as recorded and takes no record of its own.
ADR-0420 §12:2's *PO after PI*, read as ADR-0442 §3:6 reads "after PI", is the reading §2:8 made
for PO-a to PO-c, and it holds for PO-d1 the same way. PO-d2 keeps every ordering ADR-0444 §2:8
and ADR-0449 §2:7 give PO-d, and §2:7's building against PI-b1's values.

**PO-d1 and PI-a.** PO-d1's reads go through the stores PI-a rewrites, bound to a work's sight by
`BoundStores`, which PI-a leaves as it is, and the members ADR-0442 §10 names. No member's
signature changes there (ADR-0442 §10:1; the Context's comparison), so code written against
`main`'s signatures compiles against PI-a's; what a read returns changes from a record seen by its
home to one seen by its stamps, which PO-d1's code does not depend on, being read by nothing.
Whichever of PO-d1 and PI-a merges second rebases on the other; the coordinator picks the order and
handles the rebase.

**Why the swap is not cut further.** The check of a send is one mechanism (the Context), which
ADR-0420 §12:1 and ADR-0444 §2:7 swap whole; PO-d2 carries every removal with the check that
replaces it, as PI-b3 carries the `covers` bound with the keeping it duplicates (ADR-0449 §2).

**Where §2:6 reaches.** ADR-0444 §1:2's *§13 holds from PO-d's merge*, §2:7's *until PO-d*, §2:8's
*PO-e after PO-d*, §6:2's *PO-d's caller*, §10:1's *From PO-d*, §12:5's *at PO-d*, §13:1's *At
PO-d's merge*, §13:2's *from PO-d*, §15's column *From PO-d* and its bullets, §16's rows *from
PO-d*; the header records ADR-0444 wrote on ADR-0361, ADR-0370, ADR-0382, ADR-0391, ADR-0392,
ADR-0393, ADR-0396, ADR-0397, ADR-0405, ADR-0411, ADR-0412 and ADR-0441, and the one on ADR-0420,
each binding "from the merge of the way out's swap, its PO-d"; ADR-0445 §2:5's *No clause orders
PT-b and PO-d*; and ADR-0447's and ADR-0449's notes naming PO-d's check. Each stays true read so:
the swap is PO-d2. ADR-0444 §2:8's *PO-d after PO-a and PO-c* reads as both, PO-d1 by §2:4 and
PO-d2 by §2:5.

**The contract surface.** No Protocol member, `core` type, field, value, stored shape or wire frame
is added or changed by either change (the Context's reads), so no `PROTOCOL_VERSION` bump is owed
as ADR-0124 §9:2 reads: a frame either peer sends reads as it did. A reviewer who finds a frame
read differently owes the bump in the change that makes it.

### 3. What cannot be read

> **Normative.** Where `call_audience` answers `AUDIENCE_UNREAD`, the call is not run and not done,
> neither the privacy check nor the authority check runs for it or is kept, and its reason is
> one true of that fault, saying that who would see the call could not be read; no such fault is
> read as an unresolved provider, an unidentified target, no one or anyone.

> **Normative.** Where reading the score of a stored record a call names, through the work's sight,
> fails, the call is not run and not done as §3:1 has it, and the fault is never read as no such
> record.

§3:1 is this decision's own clause. ADR-0444 §5:2 reads a *place's* audience that cannot be read
as an unidentified target, and ADR-0441 §10:1 a fault reading trust marks as the check not run;
each decision bars its use for a case it does not name (ADR-0444 §17:1, ADR-0441 §14:1), and
neither names a group in a stated audience, a provider's link or an address's link. §3:1 follows
the build's habit for tables and trust (`AuthorizingStage._tables_now`, `_trusted`) and keeps
ADR-0444 §9:2's tie: a call not done before the checks carries no `PrivacyCheck`. Its reason is
not `_CHECK_UNREAD`'s words, which say the permissions could not be read: PO-d2's brief words one
true of an identity-store fault.

**Why §3:1's faults are no broken call.** ADR-0423 §3:2 reads: "A call the code beside its tool's
declaration cannot sort, a target it cannot read or an audience it cannot look up among them, is a
**broken call**: it comes back not done, as a call its tool's own checks stop comes back (ADR-0364
§6:2), before any table is read or any ruling sought, and it is never run." ADR-0444 §5:1 reads that
broken call as "the call whose sorting cannot read what it needs". The look-up's three faults are
not the sorting's. A group a stated audience names is read from the table of the kind the call has
already been sorted into, after a table is read, which ADR-0423 §3:2's call never reaches; and a
provider's link and an address's link belong to `search_web`, `read_forecast` and `send_email`,
each with one kind, which the code beside the declaration gives without reading anything
(`_name` in `orchestration/call_kinds.py`, *read*). The call is sorted; the look-up reads the
audience the check compares, not the kind. So §3:1's call is not a broken call: it comes back not
done with §3:1's reason rather than as a call its tool's checks stop, and it is not run, as a
broken call is not. A read the sorting itself needs, of a place's settings or a group's members,
is ADR-0423 §3:2's case (§6's note, row V10).

**What it costs.** An informational event's work, whose privacy is anyone, would under a fold of a
provider's fault into unresolved run a search, anyone covering it; under §3:1 a fault reading the
provider's link leaves it not done, and its record loses the `AuthorityCheck` that would have
passed. On `main` such a work reads no identity store for that call (`_trusted` reads nothing for a
work with no person requester), so §3:1 lowers only on a store fault.

**Why a stated audience is not folded either way.** A group a stated audience names and that
cannot be read folded into no one is covered by every privacy, so the fault would pass a call the
group's members might not cover. Folded into anyone, the call is short and asks, and on the yes
ADR-0420 §5:6's *or anyone where that known part is anyone* would widen the confirmer's stamp on
the sent record to anyone, on a fault.

§3:2 reaches a store fault alone. ADR-0420 §4:12 answers a record the sight does not see as no such
record; a bound store answers so where its sight does not see a record, and raises where it cannot
read. Read as no such record, a fault would drop a narrower score: no verdict moves while the kind
keeps its starting audience (ADR-0444 §6:3), but a nested call's card's surfaces (§8:2 there) and
`PrivacyCheck.privacy` would widen.

### 4. What a named thing supplies, and a kind with no table

> **Normative.** A held result, which `reread_result`'s R names, supplies no score to the check.

> **Normative.** A running work an E label names supplies its stored open episode's score where the
> work's sight sees that episode, and a work whose admission write was not made supplies none.

> **Normative.** Where the table store holds no table for a call's kind, `check_privacy` reads its
> stated audience as no one, the starting value (ADR-0420 §3:2), and its `PrivacyCheck` is kept
> beside the authority check that refuses it (ADR-0444 §9:2).

ADR-0444 §6:2 reaches "a stored record"; its §6 table (unmarked) lists `reread_result`'s R and
`read_episode`'s, `stop_work`'s and `answer_offer`'s E, "an episode or a running work". A held
result is never saved, so it is no stored record. A running work's episode is (the Context), and
its score is read as any named record's is, through the work's sight. §4:3 reaches a declaration
registered after the engine wrote the starting tables, or a test: the engine writes every
registered declaration's kinds as it starts. The call is refused either way (*evaluated*); only
the record differs.

### 5. The ground

> **Normative.** PO-d2 hands `FixedGround.PRIVACY_SHORTFALL` to `check_authority` for a call under
> no ticket exactly where `check_privacy` answers it short, so a kept `AuthorityCheck` holds that
> ground exactly where the `PrivacyCheck` kept beside it is short, and pins both directions by its
> own tests (ADR-0420 §4:5).

> **Normative.** No validator tying a `PrivacyCheck`'s verdict to an `AuthorityCheck`'s grounds is
> added to `RecordedCall`.

PO-c has merged, and §1:3 adds no `core` value; the tie is the caller's duty ADR-0420 §4:5 states
("nothing else sets that ground"), kept in `orchestration/`. A call under a ticket is answered by
it and hands no ground (§4:6 there), which PO-c's validator already holds.

**The reason words.** ADR-0444 §15's bullet *A privacy shortfall's reason words are the authority
check's* is unmarked, and the authority check's asking reason ("this work is not sure enough of
them") is untrue of a privacy shortfall. PO-d2's brief gives each ground its own reason, the
repeat's, the privacy shortfall's and one for both, the privacy one naming no audience; §11 amends
the bullet. No outcome moves, but the words do: a needs-you reason is kept in
`RecordedCall.reason` and planning's full view of an episode shows it to a later work (the
Context), so a later model reads the privacy reason where `main` showed the check of a send's.

### 6. The sorting

> **Normative.** From PO-d2, ADR-0420 §3:6's sorting reads a place's audience by a read of its own
> of the place's settings, its kind's declared audience where they set none, each group it names
> resolved to its present members (ADR-0420 §2:2), adding no carrier, and sorts by the persons that
> audience names.

> **Normative.** A place carried from outside to whose connection no entity is linked is sorted by
> its audience so read, and is no fault (ADR-0444 §5:3).

The sorting cannot read a `CallAudience`: that needs the kind's table, which needs the sorting, and
`place_target_audience` folds a place carried with no carrier into unidentified, which §6:2 reads.
So the sorting reads the place itself. A read of the settings or of a group that fails leaves a
text that is no reply and into no requester's own place a broken call, not done and never run, as
ADR-0423 §3:2 has an audience the sorting cannot look up (row V10). ADR-0444 §11:3's *§3:6's
sorting reads the resolved persons alone* holds from ADR-0444's merge (§1:2 there), so it binds the
sorting PO-d2 builds, though §11 is otherwise PO-e's; this reads ADR-0444 §2:6 and changes nothing
of it.

**What moves against `main`.** On `main` every place that takes a text declares the owner as its
audience (the Context), so every text that is no reply and into no requester's own place sorts
`to_household`. From PO-d2 an audience set to name the common providers' group resolves to its
entities, persons none, or to the owner beside them, and still sorts `to_household` (*evaluated*).
The sorting moves only where a set audience is anyone or names a person with no access (ADR-0429
§6:3), to `to_contact`: ADR-0444 §15's row 5, listed, and towards stricter at the starting rows,
since `to_contact` starts at `normal` with Unknown not let in, where `to_household` starts as
anyone (`STARTING_ROWS` in `permissions/starting_tables.py`, *read*); only the owner's row commands
could make `to_contact` the looser of the two.

### 7. A function left with no reader

> **Normative.** PO-d2 removes `reaches_named_addresses` in `orchestration/send_check.py` and
> `RoundToAuthorize.reaching_named` with `_call_send`, their one reader (ADR-0420 §12:1), and keeps
> `ConnectionKind.reaches_named`, which planning reads.

ADR-0420 §4's note says "`reaches_named_addresses` is kept: ADR-0418's sorting and the email kind's
target read the addresses it reads". Neither calls it: the sorting reads a place, and PO-c's look-up
reads `to`, `cc` and `bcc` itself (*read*). The note is unmarked; §11 amends it.

### 8. Outcomes ADR-0444 §15 does not list

> **Normative.** From PO-d2, rows V1 to V4 of §9 stand for the length of the build as outcomes of
> the build's scoring, in production composition with providers among the common providers' group
> and the line's carrier linked.

> **Normative.** PO-d2 pins each of rows V1 to V4 by a test on a fixture whose common providers'
> group has a member, whose line's carrier is linked and whose search and forecast accounts are
> linked, each marked as holding until §8:3's test passes, and the lane that makes that test pass
> turns them.

> **Normative.** Rows V1 to V4 have ended when ADR-0449 §8:4's test passes and, on the same
> fixture, these cases pass: a reminder set in a default chat with providers texts the line and
> searches at its firing with no card; a search asked in the owner's line chat with providers, its
> kind's row set by the owner's command to ask for a yes, confirmed by a tap, is answered into the
> line with no second card, and the approve's work searches again with no card; and, for each
> source §8:4 reaches, a default-chat work with providers shown a block of that source searches,
> reads a forecast and replies on the line with no card.

> **Normative.** §8:3's last case is made once for every source whose conversion narrows a
> default-chat work's score, those known today listed below, and a source found later adds a case
> to the test.

> **Normative.** The coordinator briefs no lane of this build to end, for rows V1 to V4, a scoring
> or a conversion ADR-0449 §8's list names ahead of the lanes the merged decisions already name for
> it.

**The sources known today. This list is not exhaustive.** A story's view, a matter's standing, a
task listing, a ticket and a line window's message, each rendered from records a store bound to the
work's sight returned (ADR-0449 §4:2), and another work's entry (ADR-0449 §8:4), each contributing
ADR-0438 §2:3's conversion of the people the build gives it. ADR-0438 §2:4 ends the conversion for
one source at a time, so a test of one source does not show the others ended; §8:4 is ADR-0449
§8:5's counterpart for that reason. Where no merged clause ends a source, the coordinator owes a
decision (§12).

**Why they occur.** ADR-0444 §6:1 compares `privacy_of` the activation's score, which holds the
build's conversions and its scores at a people set narrower than anyone (ADR-0438 §2:3, §3:2;
ADR-0449 §8's list). A task's firing starts from its instruction's score, a §3 write scored at the
setting work's mark; an approve's work's trigger converts its request's mark (`_arrived_score`); and
a converted block narrows a default-chat work's score to the owner alone. Each leaves the work's
privacy the owner alone, which covers neither a provider's entity nor the line's carrier
(*evaluated*). The second case of §8:3 needs a cause for the tap that is none of V1 to V4: in the
line chat with providers a search whose cost is entered runs unasked, so the fixture sets the
search kind's row to ask. ADR-0449 §8:2 binds the same scorings for §8:1's records there; §8:5
binds them for these rows, and every one of them lowers.

**What V1 to V3 do not reach.** A task set, or a request asked, in a sensitive chat starts at the
owner alone by ADR-0420's own design: a task's firing at its instruction's score and an approve's
work at its request's (ADR-0420 §6:2). Its search, forecast and text into the line keep asking
after the build, as ADR-0444 §15's rows 1 and 4 have it for a sensitive chat; they take no case and
have no end in the build.

**Two rows that are not the build's.** Row V5, a stranger's text from a sensitive hub chat into the
owner's line chat, is not done: its privacy is the sensitive chat's, the owner alone, which does not
cover the line's carrier (ADR-0420 §4:3), and its work is no person's (ADR-0444 §9:5). It is
ADR-0420's own outcome, not the build's; ADR-0444 §15's row 4 names it only by its wording, saying
"asks"; it takes no test case and has no end. Row V6, a default-chat work in a hub chat texting the
line before the common providers' group has members, asks because the group resolves to no one: it
follows from the deploy's order (ADR-0420 §14's step 5), and ADR-0444 §17 leaves to the owner
ADR-0420 §19's fifth question, "Which other providers get an entity at deploy, the email account's
among them?". It ends when the group has members and is not added to §8:3's test. §8:1's premise
is stated for V1 to V4 alone.

### 9. What changes against `main`

Each row is a case where what a call does changes as one of PO-d's changes lands, in production
composition with one person admitted, marked with one of: *only lowers*; *a send can now go out*;
*a refusal becomes an ask*; *test-only*. `main` is the authority check with the check of a send.
"ADR-0444 §15" says whether a row there lists it. Every row is PO-d2's: PO-d1 moves nothing.

| Row | Case | `main` | From PO-d2 | Mark | Rests on | ADR-0444 §15 | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| V1 | t, a reminder the owner set in a default chat with providers, texts the owner's line chat | Sent: the mark, the owner, holds the line's declared audience | Short: asks, its card on the panel alone | Only lowers | §8; ADR-0444 §6:1, §8:1 | No | Evaluated |
| V2 | t's `search_web` or `read_forecast`, at every firing | Runs where its row passes | Short: asks | Only lowers | §8; ADR-0420 §3:3 | Row 1 by its condition, not its cases | Evaluated |
| V3 | a's reply into the line chat its request was asked from; a's search under no ticket | Sent; runs | Short: asks, a second card after the tap, on the panel alone; the search asks, and under a ticket is answered by it | Only lowers | §8; `_arrived_score`, ADR-0449 §8's last row | No; row 1 by its condition | Evaluated |
| V4 | n's `search_web`, `read_forecast` and text into the line | Runs; sent | Short: asks, its card on the panel alone | Only lowers | §8; ADR-0438 §2:3 | No: its first "moves no outcome" bullet says "runs, as on `main`" | Evaluated |
| V5 | u texts the owner's line chat, carrier linked | Sent: `to_household` lets Unknown in, and the mark holds the declared audience | Short: not done, no request | Only lowers | ADR-0420 §4:3; ADR-0444 §9:5 | Row 4 by its wording, saying "asks" | Evaluated; Unknown's row read |
| V6 | e texts the owner's line chat | Sent | Short: asks, its card on the panel alone; or, no carrier linked, as row 3 | Only lowers | ADR-0420 §14, §8:3 | Row 4 names a sensitive chat alone | Evaluated |
| V7 | A call whose audience the look-up cannot read (§3:1) | Runs, or asks on its row | Not done | Only lowers; reached only on a store fault | §3:1 | No | Read |
| V8 | A call naming a stored record whose score cannot be read (§3:2) | Runs, or asks on its row | Not done | Only lowers; reached only on a store fault | §3:2 | No | Read |
| V9 | A round's own message short on privacy: row 13, and row 3's message limb | — | Held, back to planning | Test-only: planning writes no round's own message | ADR-0444 §7; the Context | Rows 3, 13, marked otherwise | Read |
| V10 | A text that is no reply and into no requester's own place, where the sorting's read of the place's settings or of a group's members fails | Sent where its checks pass: the sorting reads the declared audience, which cannot fail | A broken call: not done, never run | Only lowers; reached only on a store fault | §6's note; ADR-0423 §3:2 | No | Read |
| V11 | **The one row that sends where `main` refuses.** A reply into a hub chat conversation whose audience the owner set to no one, from a work whose privacy is no one; and, where the approvals place's audience is set to no one, a card from such a work | Not done: the declared audience, the owner, is outside the mark of no one; the card likewise | Covered: the reply is sent where its row passes; the card covers the panel, and a request is written | A send can now go out | ADR-0420 §4:3 with §2:1; §9's note on V11 | Row 12, for the fault route; otherwise no | Evaluated |

**Row V11, the one row that sends where `main` refuses.** It is ADR-0420's covering applied as
written: a call is covered where its privacy covers its target's audience (§4:3 there), and
`viewers_cover` of any privacy and an audience of no one is true, since no one names nothing
(§2:1 there). No build rule refuses it: the covering is the design's. It is reached two ways.

- **With no fault**: two owner commands, a hub chat conversation's audience and then its starting
  viewers each set to no one, as ADR-0420 §8:4 lets them be, and a stranger writing in that chat
  from an unlinked device. Its work is no person's, so a reply into its own origin is all it can
  send there unasked. What the reply can hold is bounded by its ceiling: with Unknown among its
  requesters, a record is within it only where its privacy is anyone (ADR-0420 §6:1), so the reply
  is built from the work's own input, what the work itself made (ADR-0383 §7:4) and records at
  anyone; PI-a's `Sight.of_work` gives such a work an `anyone` bound (*read*).
- **With a fault**: the audience command, on that chat or on the approvals place, and a work of the
  owner's holding a block whose reading is missing (ADR-0448 §3:1, #4091), which narrows its
  privacy and mark to no one. Its ceiling is the owner's, so its reply can hold anything the owner
  may see, sensitive-chat records among them, and the request it writes can carry the same.

Who in fact reads such a reply is the owner on the hub chat's page and every device in that chat,
the same as for any reply `main` passes there; the place's audience of no one is the owner's own
statement that no one will. ADR-0444 §15's row 12 says a work whose privacy names no one writes no
request; on the fault route with the approvals place set to no one it writes one, and §11 amends
that row.

**Changes that move no call's outcome:**

- §1:4, §2, §4:1, §4:2, §5:2, §6:2 and §7 move nothing a call does.
- §4:3: the call is refused either way.
- §5:1 records the ground ADR-0420 §4:5 already orders; the reason words a later model reads move
  (§5's note).
- §6:1, where a set audience names the common providers' group or the owner: `to_household`, as on
  `main` (§6's note).
- Every default chat in a test fixture whose common providers have no member is row V6, not V4,
  where it is a hub chat conversation, or the line's chat with no carrier linked: its privacy is
  then the owner alone from the start. The line's chat with its carrier linked starts at the owner
  and its carrier, and its reply into itself is covered, as on `main`.

### 10. What ends when

| Point | Ends |
| --- | --- |
| §1:4 | Does not end: a reading of merged text |
| §2 | When PO-d2 merges |
| §3 to §7 | At the latest the last lane |
| §8 and rows V1 to V4 | When §8:3's test passes, a case for every source §8:4 reaches among it; ADR-0449 §8's list says, for each source known today, which merged clause ends it and where none does |
| A task set, or a request asked, in a sensitive chat | Never by a lane of the build: ADR-0420's own outcome (§8's note) |
| Row V5 | Never by a lane of the build: ADR-0420's own outcome |
| Row V6 | When the common providers' group has members |
| Rows V7, V8 | With §3 |
| Row V9 | With a decision that has planning write a round's own message |
| Row V10 | With §6 |
| Row V11 | Never by a lane of the build: ADR-0420's covering. Its fault route goes when #4091's fault is fixed |

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status line of
> ADR-0444 and in a dated header note there, and its amendments in dated header notes on ADR-0444
> and ADR-0420 alone, atomically with this ADR under ADR-0070 and ADR-0082, preserving their
> ratified bodies; the changes take effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0444 §2:1, in *five changes, PO-a to PO-e* | **Partially superseded** for the length of the build: PO is six changes, PO-d built as two | §2:1 |
| ADR-0444 §2:8, in *binds PO-d* | **Partially superseded** for the length of the build, for PO-d1 alone: it merges after PO-a and PO-c and may merge before PI | §2:4 |
| ADR-0449 §2:7, in *and merge only as ADR-0444 §2:8 and ADR-0445 §2:5 order them* | Read: it merges PO-d as ADR-0444 §2:8 orders it, so PO-d1 as §2:4 leaves §2:8; no record | §2:4 |
| ADR-0420 §12:2's *PO after PI*; ADR-0442 §3:6 | Read: "after PI" binds a change that alters what a call does, what is sent or what a model is shown, as ADR-0444 §2:8 read it for PO-a to PO-c, so not PO-d1 | §2:4 |
| ADR-0444's title, the Words' *PO's five changes*, the Decision's *PO built as five changes, three that add what nothing reads*, §2's note *Nothing is deployed between the five*, the Consequences *PO's five changes* and *three of them can merge before PI*, and the Alternatives' *Five changes each leave `main` working* | **Amended**, read with §2's cut: six changes, four of which add what nothing reads and may merge before PI | §2 |
| ADR-0444's Consequence *What changes for a person is §15's rows* and §15's lead *Rows 1, 3, 4 and 7 are the ones a person will notice* | **Amended**: rows V1 to V4 change what a person sees too | §8, §9 |
| ADR-0444 §15's first bullet under *Changes that move no call's outcome* | **Amended**: false for rows V1 to V4 | §8, §9 |
| ADR-0444 §15's bullet *A privacy shortfall's reason words are the authority check's* | **Amended**: a reason per ground, and the words a later model reads move | §5's note |
| ADR-0444 §15's row 13's mark and row 3's *the round's message is held* | **Amended**: test-only | §9's row V9 |
| ADR-0444 §15's row 4's *asks* | **Amended**: in a work that is no person's, not done | §9's row V5 |
| ADR-0444 §15's row 12's *no request* | **Amended**: where the approvals place's audience is set to no one, a request is written, and a reply into a place whose audience is no one is sent | §9's row V11 |
| ADR-0420 §4's note, *`reaches_named_addresses` is kept* | **Amended**: no reader is left, and PO-d2 removes it | §7 |
| ADR-0444 §1:3; ADR-0420 §3:8, §4:4, §15; ADR-0444 §2:4 | Read: `CallAudience` is among what ADR-0420 gives PO | §1:4 |
| ADR-0444 §1:2, §2:5, §2:7, §6:2, §10:1, §12:5, §13:1, §13:2, §15, §16 and its header records; ADR-0445 §2:5 | Read: "PO-d" as §2:6 reads it | §2:6 |
| ADR-0449 §2:7's building against PI-b1's values; ADR-0442 §10:1 | Applied: PO-d2 may be built so; PO-d1 reads through members whose signatures PI-a keeps | §2:5, §2's note |
| ADR-0444 §5:2, §17:1; ADR-0441 §10:1, §14:1; ADR-0420 §4:12 | Read as not reaching §3's cases, which §3 decides | §3 |
| ADR-0444 §6:2 and its table | Applied: a held result supplies nothing, a running work its stored episode's score | §4:1, §4:2 |
| ADR-0420 §3:2; ADR-0444 §6:3, §9:2 | Applied: a kind with no table at its starting audience | §4:3 |
| ADR-0420 §4:5, §4:6; ADR-0444 §1:3 | Applied: the ground tied in the caller's code | §5 |
| ADR-0420 §2:2, §3:6; ADR-0429 §6:3; ADR-0444 §5:3, §11:3, §2:6; ADR-0423 §3:2 and its record on ADR-0420 | Applied; §11:3's sorting limb binds the sorting PO-d2 builds | §6 |
| ADR-0420 §12:1 | Applied: the function left with no reader goes | §7 |
| ADR-0449 §8:2, §8:4, §8:5, §12; ADR-0438 §2:3, §2:4, §3:2 | Applied and left standing; §8:3 to §8:5 add cases and a rule by this decision's own clauses | §8 |
| ADR-0420 §4:3, §6:2, §14, §19; ADR-0444 §9:5, §17 | Applied: a sensitive chat's task or request, and rows V5 and V6 | §8's notes |
| ADR-0420 §2:1, §4:3, §6:1, §8:1, §8:4; ADR-0383 §7:4; ADR-0448 §3:1 | Applied: row V11, the covering as written | §9's note on V11 |
| ADR-0423 §3:2; ADR-0444 §5:1 | Read: §3:1's faults are not the sorting's, so not a broken call | §3's note |

**Why these records, and no others.** A reader holding ADR-0444 §2:1 alone would brief PO-d as one
change, and one holding ADR-0444 §2:8 alone would hold PO-d1 behind PI, which §2:4 does not; those
take records (ADR-0082 §1). ADR-0449 §2:7 takes none: it merges PO-d "only as ADR-0444 §2:8 and
ADR-0445 §2:5 order them", and §2:8 carries its record, so a reader following §2:7 reaches §2:8 as
recorded;
ADR-0420 §12:2 and ADR-0442 §3:6 take none for the reason ADR-0444 §16 gave for its own reading of
them. The ADR-0444 sentences §11's table marks **Amended** are each made or shown false by the
cut, by rows V1 to V5, V9 or V11, or by §5's note, and ADR-0420 §4's note that
`reaches_named_addresses` is kept is false once §7 removes it. Those are unmarked, so under
ADR-0089 §3:1 they bind nothing, and the records amend them under ADR-0070 §1 as text a fact makes
false; the status line carries the partial supersessions alone and the amendments sit in the dated
notes (ADR-0082 §2). ADR-0420's status line already carries the `Partially superseded by` token,
so it gains no qualifier.

**What was searched.** For the records, this decision's lane read ADR-0444 whole, every sentence
of ADR-0420, ADR-0441, ADR-0445, ADR-0447 and ADR-0449 that names PO-d, the header records
ADR-0444 wrote, and ADR-0420 §3, §4, §5, §12, §14, §15 and §19; it found the sentences the table
names false and the rest true as read: ADR-0444 §1:3, §2:5, §2:6, §11:3 and every clause §2:6
reads; ADR-0449 §8, whose own test §8:3 extends by this decision's clause; and ADR-0445, ADR-0447
and the header records naming PO-d, with "PO-d" read as §2:6 reads it. A sentence it did not read
may still describe PO as one swap; §2:6 reads it.

### 12. What this decision leaves to others

- **The coordinator**: which of PO-d1 and PI-a merges first, and the rebase (§2's note); and, as
  ADR-0449 §12 has it, that the test §8:3 names passes through the real composition before the
  deploy, a case added for every source found later (§8:4), and a decision for any source no
  merged clause ends; #4091 fixed or ruled before any deploy, for row V11's fault route; and row
  V11 told to the owner as one they can overrule.
- **PO-d's briefs**: every name, module and test; the fixed-ground hand-off's shape, rebuilt for
  more than the repeat (ADR-0444 §17); the reason words (§3:1, §5's note); how the code beside each
  declaration names its records (ADR-0444 §6:2); and these harness traps. Every fixture's common
  providers' group is empty and links no carrier and no provider account (`testing/identities.py`),
  so a fixture's default chat is row V6 and shows none of V1 to V4. `AuthorizingStage` counts by
  default (`send_check=SendCheckMode.COUNT`) where production decides, so a harness that passes
  none lets every send run on `main` and flips from PO-d2. PO-d must not remove the audience
  callable `PhasePath.attach_audiences` keeps, which PT-b's offer and PO-e's sent score read; PO-d2
  removes its own readers alone. `tests/orchestration/test_authorizer_send_check.py`'s helpers are
  imported by six other test files and `say_support.py` by five, PT-b's among them, so whichever of
  PO-d2 and PT-b merges second rewires what the first left. `place_target_audience` must not feed
  the sorting (§6's note).
- **The finished design**: whether a place that takes text may be set to an audience of no one.
  ADR-0420 §8:1 has `set_place_audience` set a place's audience, and §8:4 refuses only "an audience
  that, with the carrier, its starting viewers do not cover", which no one never is (row V11).
- **The last lane**: what replaces each conversion in the finished design (ADR-0417 §9:6), and the
  endings ADR-0449 §8's list names.
- **A decision on a request's surfaces**: which surfaces a request may be shown on (ADR-0444 §17),
  which would move rows V1, V3, V4 and V6's cards.
- **The owner**: ADR-0420 §19's fifth question, which ADR-0444 §17 leaves to the owner: "Which
  other providers get an entity at deploy, the email account's among them?" (row V6, and rows 1
  and 3 of ADR-0444 §15).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 13. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling**:

- As first given, on 2026-12-11: what cannot be read (§3); a kind with no table (§4:3); the ground
  (§5); the sorting (§6), its example corrected below; the function left with no reader (§7); the
  reason words (§5's note); the rows that cannot occur (row V9); and `CallAudience` (§1:4).
- Given anew on 2026-12-11, after this decision's lane stopped on them:
  - §2, first given with PO-d1 merging before PI and each "PO-d" read as the two changes together;
    the lane found that ADR-0444 §2:8 and ADR-0449 §2:7 would then hold PO-d1 behind PI, neither
    set aside. §2:4 now records both superseded in part, for PO-d1 alone, and §2:6 reads "PO-d" as
    PO-d2 for what is checked, removed or changed.
  - §8, first given with six rows, each following from the build's conversions on a fixture with
    providers and each ending with ADR-0449 §8:4's test; the lane found that two of them follow from
    neither (*evaluated*). Rows V1 to V4 now stand as given; V5 is ADR-0420's own outcome, and V6
    follows from the deploy's order.
- Corrected on 2026-12-11 on the lane's report: §4:2, first given as a running work supplying no
  score; the lane found that its open episode is stored. §6's note, first given with a set audience
  naming the common providers' group as a case the sorting moves against `main`; the lane found it
  sorts `to_household` either way.
- Given on 2026-12-11 after a pre-review of this decision's draft: §8:3 to §8:5, a case for every
  source whose conversion narrows a default-chat work's score in place of one source, the list
  marked not exhaustive, and V1 to V4's own rule of dispatch; V1 to V3 limited to a task set, or a
  request asked, in a default chat with providers; the reason words a later model reads (§5's
  note); the ADR-0444 sentences §11 amends beyond the first draft's; §4:3 given to PO-d2; row V10;
  and ADR-0449 §2:7 read, not recorded, the pre-review finding its record not owed.
- Given on 2026-12-11 after the lane stopped on two of the pre-review's rulings: row V11, first
  given as a fault route alone; the lane found a route that needs no fault, and the coordinator
  ruled the row with both routes, their ceilings, and what is owed. Row V10's broken call, first
  given as not a broken call; the lane found ADR-0423 §3:2 makes it one, and the coordinator
  withdrew that limb and had §3's note read §3:1 against the same clause.
- Accepted from the lane's report: §1:4 as a reading with no record, and §2's note on PI-a.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
the notes; §1:3's form; the reach of §2:6; row V10's outcome as ADR-0423 §3:2 has it, and §3's
reading of why §3:1's faults are no broken call; §9's rows
and their marks; §10's endings; and §11's account of what was read and why these decisions take
records.

## Consequences

- PO-d's two changes can each be reviewed against merged text, each knowing what it builds and what
  it moves; PO-d1 can land before PI.
- **What a person would see on `main` between PO-d2's merge and the test of §8:3 passing, were it
  deployed with providers in the group** (it is not, ADR-0417 §9:5): a reminder set in a default
  chat that asks before it texts the line; a search or a forecast such a task runs that asks at
  every firing; a search confirmed from a default chat that asks again before its answer goes into
  the line, its second card on the panel alone; and a default chat that, once shown a story's
  view, a matter's standing, a task listing, a ticket, an entry or a line message, asks before it
  searches or texts the line. Sensitive chats behave as ADR-0444 §15 says, a task or request from
  one asking as it always will, and a stranger's text from one into the line is not done.
- A fault reading a call's audience, a named record's score or what the sorting needs leaves the
  call not done, never run on a guessed audience.
- One row sends where `main` refuses (V11): a reply into a place whose audience the owner set to
  no one, from a work whose privacy is no one, and on a fault a card onto a panel set so; it is
  told to the owner as overrulable.
- No `core` value, Protocol member or wire frame moves with PO-d.
- **Revisit** if the build is deployed before §8:3's test passes, if a source not in §8:4's list is
  found to narrow a default-chat work's score (it adds a case), or if a decision says on which
  surfaces a request may be shown.

## Alternatives considered

- **PO-d as one change (for §2).** The survey sized it with PI-a, the build's largest; the reads
  that nothing uses can land first and stop alone.
- **PO-d1 after PI-a (for §2:4).** It saves PI-a a rebase over PO-d1's readers, but no merged
  reason holds a change that alters nothing behind PI; the coordinator orders the two instead.
- **Cutting the swap further (for §2).** Calls, texts, the round's own message and cards share one
  mechanism, which ADR-0420 §12:1 swaps whole.
- **Folding a look-up fault into unresolved, unidentified, no one or anyone (for §3:1).** A stated
  audience's fold is unsafe either way (§3's note); a provider's or an address's fold would ask
  where the hub cannot say who would see the call.
- **Reading a named record's fault as no such record (for §3:2).** It drops a narrower score from
  the card's surfaces and the record.
- **The tie in `RecordedCall`'s validator (for §5).** PO-c has merged, and §1:3 adds no `core`
  value; the duty is the caller's (ADR-0420 §4:5).
- **Sorting by the call's `CallAudience` (for §6).** It needs the kind's table, which needs the
  sorting, and folds a place carried with no carrier into unidentified.
- **Keeping `reaches_named_addresses` (for §7).** `send_check.py` would hold one function with no
  reader beside module text describing a removed check, against ADR-0420 §12:1.
- **Superseding ADR-0444 §6:1 for the build, comparing the starting privacy (for §8).** It cures
  only row V4: a task's firing and an approve's work start at the owner alone.
- **Ending rows V5 and V6 with §8:3's test (for §8).** Neither follows from the build's scoring.
- **Ending V4 by one source's case (for §8:3).** ADR-0438 §2:4 ends each source's conversion apart,
  so one source's case passing shows nothing of the others.
