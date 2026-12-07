# 429. A person in the owner's life with no access to the hub has an identity: the owner makes one by command and links their address, so a send to them names them

- Status: Accepted, the scope's and §11's account of the earlier clauses it touches amended by ADR-0430
- Date: 2026-12-07
- Scope: a contract decision of the one build of ADR-0413, ADR-0414 and ADR-0415. ADR-0417 §16
  asked the owner, as its sixth question, whether this build gives an outside contact an identity,
  "so that a send's target can be named among viewers". On 2026-12-07 (UTC) the owner said yes,
  and then yes to a narrow scope for it. This decision records both answers (§2) and decides the
  narrow build: what makes such a person (§3); what linking their address does and does not do
  (§4); what may then be stored (§5); what changes for a send to them (§6); what it does not do
  (§7); what it needs of the stores (§8); who builds it (§9); then the contract surface (§10),
  every earlier clause it touches (§11), what it leaves (§12) and whose each point is (§13).
- Authorization: the owner's two answers of 2026-12-07 (UTC), typed to the coordinator and quoted
  verbatim in §2 and §13. The work is owner-directed and under no milestone (the owner,
  2026-12-06: "do the one build, no milestone needed"). The coordinator assigned 0429. **Every
  rule below that is not one of the owner's two answers is the coordinator's or this decision's
  own** (§13).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code, and builds, wipes and migrates nothing. It decides one new member of `IdentityStore`, one
  new member of `AssistantEngine`, what two `core` functions admit, and how a send's target is
  read (§10), so it takes the adversarial and the architecture review. Building it is a breaking
  contract change under golden rule 5, landed by one later lane as a triad change (§9).
- **Partially supersedes** ADR-0373 (§6:1, for `AssistantEngine.create_person` alone) and ADR-0420
  (§8:7's last limb, for a link `create_person` makes; §5's note and §16's handoff table, where
  each says such a person's identity is given by no act of this build), in the scopes §11 gives.
- Amended: 2026-12-07 by [ADR-0430](0430-a-link-the-owners-command-makes-to-a-provider-or-to-a-person-with-no-access-is-recorded-against-the-bars-on-linking-it-crosses.md) — the scope's *every earlier clause it touches (§11)*, and §11's row on ADR-0366 §3:1 and §3:3, which reads `create_person`'s links as *the later decision ADR-0366 §3:3 waits on*, leave out ADR-0367 §1:5: it holds ADR-0366 §3:3 *as written* until ADR-0367 §1:4's conditions are met, and `create_person`'s links cross its *and only accounts to the owner's own identity*. ADR-0430 records that limb as replaced for a link `create_person` makes, *only the owner links* standing whole (ADR-0430 §4:1, §4:2). §3 stands as merged, every clause of this ADR stands, and no ratified text below is rewritten; this line's `Status` reads `Accepted`, so under ADR-0082 §1 and §2 the qualifier is written there as well. The amendment takes effect on ratification of ADR-0430.

## Context

ADR-0366 §2:1 makes every person the hub knows of, "admitted or merely mentioned", one identity,
and ADR-0415 §4:13 lets a row name "an outside contact's" identity. No act of the one build gives
one. ADR-0417 §10:2 has `stamp_may_be_stored` refuse a stamp or viewers naming a person other
than the owner "until a later act or build gives a person other than the owner an identity, an
outside contact among them". ADR-0420 §3:4 adds to a call's audience, "for an address or any
other target the identity store holds no identity for, unidentified", and its §5's note draws the
consequence: "in this build the identity of a person outside the household, where none is given
(ADR-0415 §1:5), is never gained, and an email's recipients never are". ADR-0420 §18 and
ADR-0428 §9 leave that identity to a later decision, and ADR-0428 §8 records the sixth question
"Answered 'Yes' on 2026-12-07, and owed a decision of its own". This is that decision.

**What is built**, read at `origin/main` `59966f32d`. `IdentityStore` (`core/protocols.py`) holds
identities of three kinds, `person`, `entity` and `group` (`IdentityKind`), each with
`created_at` and `created_by`; it mints an entity by `create_entity(*, by)` and no member adds a
person: its contract says "No member adds a person before a later decision provides for one". It
ties an account (`Account`: a kind and an identifier, held verbatim) to a person or an entity by
`link(identity_id, account, *, act)`, the act's `LinkActHow` being `configured` or `device`, and
lowers a link by `lower(link_id, level, *, by)` to `weak` or `UNKNOWN`, the owner or the person the
link identifies making it; `lower` refuses `not_a_lowering` where the level is not below the most
the link's kind declares, and a kind no declaration names, such as an email address, declares
none (`most_sureness` in `core/channel_validation.py`). Who sent an input is `sender_of` in
`orchestration/work_facts.py`: the person a standing link ties the account to, at that link's
level, a link lowered to Unknown read at none, "unidentified, whom the link names kept". The line
takes input only from the configured account's private chat with the bot (ADR-0323 §5:1, §5:2),
and no mail channel takes input (ADR-0368 §9:8). `AssistantEngine.lower_link` and
`withdraw_lowering` act on the owner's links alone (`orchestration/linked_accounts.py`).
`stamp_may_be_stored` is on `main`, with no caller there; its callers are the format step's.
`AssistantEngine.create_entity`, `link_entity` and `LinkActHow`'s `command` are ADR-0420 §8:8's,
built by its lane PA, and are not in the tree.

**Words** are those of ADR-0413 to ADR-0420. A **person with no access** is a person whose
identity `create_person` (§3:1) minted. **PN** is the lane of §9. A bare section reference, such
as §4:1, is to this decision. Examples name the owner and a person in the owner's life.

## Decision

We will let the owner make, by one command, the identity of a person in their life who has no
access to the hub, with their email or Telegram address linked to them and lowered to Unknown in
the same step, so that a send to that address names them as its target while input by it is
Unknown's; admit such a person in viewers and keep them out of every stamp's speaker; and build it
in one lane between PA and PO.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes and migrates nothing, admits no person and gives no
> person a way in.

### 2. The owner's two answers

> **Normative.** An identity is not only for a person who uses the hub: a person in the owner's
> life who has no access to it has one too, whether or not they have a way of interacting with it.

> **Normative.** In this build that is narrow: a command makes a person with no access; their email
> or Telegram address is linked to them; a message sent to them is recorded as going to that
> person; and no profile is made for them, and nothing new is put in memory about them.

§2:1 is the owner's first answer and §2:2 their second, each quoted in §13.

### 3. Making a person with no access

> **Normative.** One new member of the identity store, `IdentityStore.create_person(accounts, *,
> by)`, mints a person's identity under an identifier `person:<name>` that no identity the store
> holds carries, and in the same atomic step ties each account of `accounts` to it by a link from
> an act of `LinkActHow.command` made by `by` (ADR-0420 §8:8), records on each such link a
> lowering to Unknown made by `by`, and gives the identity `created_by` `by`, all at one reading of
> the store's clock.

> **Normative.** `create_person` takes one account at least, each of the kind `email`, its
> identifier an email address as the owner gives it, or `telegram`, its identifier a Telegram user
> id as the line reads one (`line_account` in `orchestration/work_facts.py`), an account named
> twice being taken once; and it raises `ValueError` before anything is read where `accounts` is
> empty or a `str`, an account is not a valid `Account` or is of another kind, or `by` is not a
> person's identifier.

> **Normative.** `create_person` answers `refused` with `unknown_person`, writing nothing, where
> the store holds no identity `by`; `refused` with `already_linked`, writing nothing, where a
> standing link ties any of the accounts to an identity; and otherwise `written`, its `record_id`
> the new person's identifier.

> **Normative.** One new member of the engine, `AssistantEngine.create_person(accounts)`, is the
> owner's command over it, calling it with `by` the owner's identity, gated and recorded as
> ADR-0420 §8:8 has `create_entity` (ADR-0422 §1:3), and answering as the store's member answers;
> the wire and the CLI carry it.

> **Normative.** A person with no access is outside the household, the household being the people
> the hub admits, which ADR-0418 §4's note reads as the owner alone.

A person with no access has no device and no role: no account of the hub chat's kind is linked to
them (§3:2), and no command gives them a role. The identity holds no name or relation (ADR-0366
§2:2), so the owner tells their people apart by the identifier the command answered and the
addresses they linked.

### 4. A target, not a voice

> **Normative.** A link `create_person` makes stands lowered to Unknown from its making, so it
> establishes no speaker (ADR-0417 §5:5): input arriving by its account is read as an unidentified
> sender's, its stamp's speaker Unknown, Unknown's row alone read for it (ADR-0418 §2:10), and its
> party unknown.

> **Normative.** No command lowers such a link further or withdraws its lowering:
> `AssistantEngine.lower_link` and `AssistantEngine.withdraw_lowering` stay acting on the owner's
> links alone, as built.

> **Normative.** A standing link names the identity it ties as whom a send to its account reaches,
> whatever its level: a link's level says whose voice input arriving by the account carries, and
> never whom a send to it reaches.

The lowering is recorded on every such link whatever its kind declares, so that a later
declaration of a most for the kind, a mail channel's under ADR-0368 §9:8, gives no voice to it
(ADR-0373 §2:5). `create_person` records it itself rather than through `lower`, which refuses
`not_a_lowering` on a kind that declares none, and in one step with the link, so that no reading
of the store ever finds such a link standing unlowered.

What a model is told of input arriving by such an account is what ADR-0375 §5 tells of a sender
linked to a person the system knows but does not serve: it counts the words as an unknown
sender's (ADR-0375 §5:5), as for a sender no link ties to anyone; the sender line names the link,
where for no link it says no one can be tied (`_sender_part` in
`orchestration/channel_kinds.py`). This decision changes no rule of ADR-0375. In this build no such
input reaches a work: the line takes input from the configured account's private chat alone
(ADR-0323 §5:1, §5:2), and no mail channel takes any (ADR-0368 §9:8). A stop sent from such an
account reads as one from a sender not identified, as an unlinked account's does today
(`sender.identified` in `orchestration/telegram.py`).

### 5. What may be stored

> **Normative.** From PN, `stamp_may_be_stored` admits viewers naming a person other than the
> owner, a stamp's viewers among them, and refuses a stamp whose speaker is a person other than the
> owner until a later decision gives such a person a voice.

> **Normative.** From PN, `people_set_may_be_written` admits a people set naming a person other than
> the owner, as §5:1 admits viewers, and `say_may_be_written` and `home_may_be_written` refuse as
> built.

> **Normative.** No viewers value naming a person the identity store holds no identity for is
> written: wherever viewers come from a command or a call's parameters, the code that takes them
> refuses such a person before anything is written.

`stamp_may_be_stored` tells the two cases apart from the value alone, with no store and no new
argument: a speaker and viewers are two fields of a stamp, of two types (ADR-0417 §3:6), so the
function reads in which a person stands. Whether a person viewers name is one the identity store
holds is settled where the viewers are composed: PO's look-up of a target's audience reads the
identity store (§6:1), a group's members are refused where the store holds none
(`set_group_members`' `unknown_person`), and every other source refuses such a person by §5:3.
§5:2 is needed because ADR-0417 §10:3 keeps `people_set_may_be_written` judging the built values
ADR-0417 §9 derives until the last lane, and a sent record whose confirmer's stamps gained such a
person (§6) derives a reach naming them; the derived say names no such person, who never speaks
(§4:1), so `say_may_be_written` keeps its refusal.

### 6. The send

> **Normative.** An address is a target the identity store holds an identity for where a standing
> link ties its account, of the kind `email` with the address exactly as the call names it, to a
> person, and its audience is then that person (§4:3); an address written otherwise than as linked
> stays unidentified.

> **Normative.** An email's target's audience is the persons its recipients' addresses name where
> every recipient's address is one §6:1 identifies, and unidentified where any is not.

> **Normative.** A person with no access whom a place's audience names, as the owner sets it by
> `set_place_audience` (ADR-0420 §8:1), is someone outside the household for ADR-0418 §4:8's sorting
> (ADR-0420 §3:6), the sorting's earlier limbs deciding first.

The merged check then applies unchanged. A call to such a target is covered where the activation's
privacy, with every named record's, covers that person, and is short otherwise, so it asks through
the one path (ADR-0420 §4:3, §4:5, §5:1); and on the yes the sent record's stamps whose speaker is
the confirmer gain that person, `stamp_may_be_stored` now admitting them (ADR-0420 §5:4, §5:6).
ADR-0420's cases that change, with the owner as the requester and a person in the owner's life
made by `create_person`:

| Case | Before this decision | After it |
| --- | --- | --- |
| An email to one address linked to them | The target unidentified: short wherever the privacy is not anyone; on the yes the sent record gains nothing for the target (ADR-0420 §3:5, §5:6) | The target's audience that person: covered where the privacy covers them, short otherwise; on the yes the confirmer's stamps on the sent record gain them |
| An email to them and to an address not linked | Unidentified | Unidentified, as before (§6:2) |
| A text into a chat whose audience the owner set to name them | Not possible: no identity, and a place's settings naming one refused by `stamp_may_be_stored` | Sorted by ADR-0418 §4:8, `to_contact` where it is neither a reply nor into a requester's own place; checked against that audience with its carrier; on the yes the sent record gains them |
| Input by their linked Telegram account | Unidentified; none reaches a work in this build | Unidentified, Unknown's; none reaches a work in this build (§4's note) |

Every chat the hub holds is the owner's own (ADR-0425 §2:2, ADR-0427 §2:1), so a text the owner's
work sends into one is `to_self` whoever its audience names; `to_contact` sorts such a text where no
requester's own place is its target, as in a work Unknown requested. The privacy check reads the
audience in every case. `send_email` asks on authority whatever its target (ADR-0415 §5:9), so the
privacy shortfall closes on the same one card. The card shows an email's recipients by the
addresses the call names (ADR-0420 §5:3), the identity holding no name.

### 7. What it does not do

> **Normative.** PN writes, for a person with no access, no profile or other person-model record,
> no memory, no row, no place and no membership of a group, and admits no one.

What a later decision may do with such a person is §12's. ADR-0366 §2:6 already keeps an identity
from being a person in the person model's sense, and ADR-0425 §2:3 binds whoever later gives such
a person a way in: they then have places of their own.

### 8. What it needs of the stores

> **Normative.** The identity store takes no schema change for this decision: a person's identity,
> a link from a `command` act and a lowering to Unknown are each a record its schema holds once PA
> has landed, and a build from PA on reads each (ADR-0326 §5:3, §5:4).

> **Normative.** No other store changes its stored shape for this decision.

The identity store's table of identities holds an identifier, when it was created and by whom,
its kind read from its identifier, so a second person is a row like the owner's; its links and
lowerings hold any identity and the level `unknown` already (`memory/_identity_upgrade.py`);
`LinkActHow.command` lands with PA's own schema change (ADR-0420 §15). Nothing stores that a
person has no access: in this build every person other than the owner is one `create_person`
made, since no other member adds a person.

### 9. Who builds it

> **Normative.** One lane, PN, builds this decision: `IdentityStore.create_person` as a triad change
> with the SQLite store and the canonical fake (ADR-0137 §2), `AssistantEngine.create_person` with
> its canonical fake, the wire and the CLI, §5:1's and §5:2's functions, and §5:3's refusals in the
> commands that take viewers.

> **Normative.** PN lands after PA and before PO, and never alongside another lane that touches
> `core`.

> **Normative.** PO builds §6:1 and §6:2 into its look-up of a target's audience and §6:3 into its
> sorting; PI reads a sender whose link is lowered to Unknown as not identified, with an `anyone`
> bound, as ADR-0420 §6:8 reads any sender not identified.

> **Normative.** PN bumps `PROTOCOL_VERSION` exactly where ADR-0124 §9:2 requires it.

§9:2 adds a predecessor to PO and narrows no limb of ADR-0420 §12:2; PI may land before or after
PN. At the build's deploy, after ADR-0420 §14's step 5 and before its step 6, the owner makes the
people they want by `create_person`, each with their addresses; a chat whose audience is to name
one is set at step 6.

### 10. The contract surface

Every symbol is read on `origin/main` at `59966f32d`, save `LinkActHow.command` and ADR-0420's
engine members, which PA lands.

| `core` file | Symbol | Added, changed or unchanged | What it refuses and records | By |
| --- | --- | --- | --- | --- |
| `protocols.py` | `IdentityStore.create_person(accounts: Collection[Account], *, by: str) -> LinkWrite` | Added | Refuses `unknown_person` and `already_linked`, writing nothing; raises `ValueError` on a malformed argument; records a person's identity, a `command` link per account and a lowering to Unknown on each, in one atomic step | §3:1 to §3:3 |
| `protocols.py` | `AssistantEngine.create_person(accounts: Collection[Account]) -> LinkWrite` | Added | The store's answer; the owner's command | §3:4 |
| `protocols.py` | `IdentityStore`'s other members | Unchanged; the contract's "No member adds a person" sentence gives way to `create_person` | — | §3:1 |
| `types.py` | `Account`, `LinkWrite`, `LinkRefusal`, `LinkAct`, `Lowering` | Unchanged in shape; `Account.kind` gains `email` as a kind a link holds; `LinkWrite.record_id` may name a person | — | §3:2, §3:3 |
| `types.py` | `stamp_may_be_stored` | Changed: admits viewers naming any person; refuses a person as a stamp's speaker other than the owner | — | §5:1 |
| `types.py` | `people_set_may_be_written` | Changed: admits a people set naming any person | — | §5:2 |

No new type is added and no member's signature changes. Both new members are a breaking contract
change under golden rule 5, each landing with its conformance suite and canonical fake (ADR-0137
§3).

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0373 and
> ADR-0420 and in a dated header note on each, atomically with this ADR under ADR-0070 and ADR-0082,
> preserving their ratified bodies; the replacements take effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0366 §2:1, §2:2, §2:6 | A person in the owner's life is one identity, holding no name and adding no person model | §2:1, §3:1, §7:1 |
| ADR-0366 §3:1, §3:3 | The owner, by their own act, links a person with no access's addresses: the later decision ADR-0366 §3:3 waits on, for these links | §3:4 |
| ADR-0373 §6:1 | Superseded for `create_person` alone, which makes links and adds account identifiers | §3:4 |
| ADR-0373 §6:2, §6:3 | `create_person` is a later act that makes a link; its links stand as ADR-0420 §8:8 has a `command` link stand | §3:1 |
| ADR-0373 §2:4, §2:5; ADR-0366 §5:5 | The owner's lowering stands whatever a kind later declares; no command lowers or withdraws on such a link | §4:2 |
| ADR-0375 §5:2 to §5:5 | Stand; such input counted as an unknown sender's | §4's note |
| ADR-0415 §1:5, §4:13, §5:8, §5:9 | Fulfilled: a later act gives a contact an identity; a row may name it; the sends' starting rows stand | §3, §6 |
| ADR-0417 §5:5 | A link lowered to Unknown establishes no speaker | §4:1 |
| ADR-0417 §10:1, §10:2 | Fulfilled for viewers, the person limb ending as ADR-0417 §10:2 says once an identity is given; a stamp's speaker other than the owner refused by this decision's own §5:1 | §5:1 |
| ADR-0417 §10:3 | Stands; the person limb of ADR-0393 §2:3 lifted for a people set, as ADR-0414 §19 and ADR-0417 §10's note provide | §5:2 |
| ADR-0417 §5's note, §15's last item, §16's sixth question | Answered | §2, §3 |
| ADR-0418 §2:10, §4:8 and §4's note | Unknown's row read for such input; such a person outside the household | §3:5, §4:1, §6:3 |
| ADR-0420 §3:4, §3:5, §3:6 | An address identified by its standing link; the sorting by persons | §6:1 to §6:3 |
| ADR-0420 §4:3, §5:4, §5:6 | Stand, now reaching such a person | §6's note |
| ADR-0420 §5's note, and its §16's handoff row on ADR-0417 §5's note | Superseded where each says such a person's identity is given by no act of this build | §3 |
| ADR-0420 §6:8 | Stands; such a sender is not identified | §9:3 |
| ADR-0420 §8:7 | Superseded in its last limb for a link `create_person` makes, which it lowers | §4:1 |
| ADR-0420 §8:8 | `command` links, made here by `create_person` | §3:1 |
| ADR-0420 §12:2, §14 | Narrowed in no limb: PN after PA and before PO; a deploy step after step 5 | §9:2, §9's note |
| ADR-0420 §18's second item | Answered | this decision |
| ADR-0422 §1:3 | `create_person` gated in the one build as ADR-0420 §8:8's members are | §3:4 |
| ADR-0425 §2:3 | Binds whoever later gives such a person a way in | §7's note |
| ADR-0428 §8's sixth list item, on ADR-0417 §16's sixth question, and its §9's second item | Answered | this decision |

ADR-0415, ADR-0417 and ADR-0366 take no header note: each clause of theirs that this decision
meets says what stands until a later act or decision gives a person other than the owner an
identity or says who links, and this decision is that act or decision; the prose in ADR-0415 §8's
note and §12, "the build gives neither an identity yet", describes the build as written then and
decides nothing.

### 12. What this decision leaves to others

- **A profile and memory** for a person with no access.
- **A voice for them**: what input arriving by their address is read as, and what a model is told
  of it, once a channel takes such input or a later decision admits them.
- **Rows naming them**, beyond what the row commands already allow the owner.
- **Removing such a person, unlinking an address, and linking a further address to a person
  already made**, none of which a merged member does.
- **Admitting such a person later**: giving them a way in and places of their own (ADR-0425
  §2:3).

None was asked of the owner.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 13. Whose each point is

**The owner's words**, both typed to the coordinator on 2026-12-07 (UTC).

The coordinator put, as one of four questions under "At the deploy, not before": "Whether an
outside contact gets an identity in this build." The owner's answer to it, the last sentence of a
longer reply, verbatim save one bracket:

> "Yes, the identity isnt just who uses a hub right, its also people in my life who dont have
> access to it, so knowing [two people in their life] regardless of if they have some way of
> interacting, right?"

The bracket replaces the two relations the owner named, which this decision does not write. No
other part of that reply is quoted. So §2:1 is the owner's.

The coordinator then put a scope, in these words: "The narrow version I'd take for this build: a
command that makes a person with no access; linking their email or Telegram address to them, so a
message you send them is recorded as going to that person. It would not include a profile for them
or anything new in memory about them." and asked: "Should I build that narrow version of identities
in this build: yes, narrow, or after the build?" The owner's answer:

> "Yes, narrow"

So §2:2, the scope as the owner accepted it, is the owner's; its wording is the coordinator's.

**The coordinator's:** that one new identity-store member mints such a person, with one engine
member and hub command over it, gated as `create_entity` is, and that such a person is outside the
household (§3:1, §3:4, §3:5); that linking gives a target and no voice, the link lowered to Unknown
in the same act and still naming its person as a target, read as an unidentified sender's (§4:1,
§4:3); that the refusal lifts for viewers and stays for a stamp's speaker, with no store in the
function (§5:1); that a target the identity store holds an identity for is identified, its
audience that person, sorted, checked and gained as merged, and an unlinked recipient unidentified
(§6); what it does not do (§7:1); that the schema change is the tree's to say (§8); and one lane
after PA and before PO (§9:1, §9:2).

**This decision's own:** that `create_person` links and lowers in its own atomic step rather than
through `link` and `lower`, and records the lowering whatever the kind declares (§3:1, §4's note);
the kinds `email` and `telegram`, one account at least, and the refusals (§3:2, §3:3); that no
command lowers or withdraws on such a link (§4:2); `people_set_may_be_written`'s lift and the
refusals at composition (§5:2, §5:3); exact matching of an address, and one unlinked recipient
leaving an email's target unidentified (§6:1, §6:2); that the earlier limbs of the sorting decide
first (§6:3); no schema change, as read from the tree (§8); what PO and PI read, and the bump
(§9:3, §9:4); the lane's name; and every wording.

## Consequences

- The owner can make the people in their life known to the hub by one command each, with their
  email address or Telegram account, and an email to them is checked against them and, on the yes,
  recorded as having gone to them.
- Nothing such a person sends steers anything: their linked account gives Unknown's voice, and in
  this build no input of theirs reaches a work.
- Records may now name a person other than the owner among their viewers; no record names one as
  its speaker.
- An email naming one address the owner has not linked, or linked in another spelling, is
  unidentified, as every email is today.
- Harder: a person once made cannot be removed and an address once linked cannot be unlinked or
  added to, until a later decision (§12).
- **Revisit** when a channel takes input from such a person's account, when a second person is
  admitted, or when the owner asks for a profile or memory of such a person.

## Alternatives considered

- **`create_person` minting alone, the engine member then calling `link` and `lower`.** Three
  writes in three steps: a fault or a concurrent read between `link` and `lower` would find a link
  standing at its kind's most, a voice for a person with no access, and `lower` refuses a lowering
  on a kind that declares none. One atomic member records the same three records with neither gap.
- **Reading every link to a person other than the owner as no speaker, with no lowering.** It
  would change ADR-0417 §6's row for a recorded message, whose stamp takes its speaker and sureness
  from the connection, and need a new rule where a merged lowering already says it.
- **Giving `stamp_may_be_stored` the persons the identity store holds as an argument.** Every store
  that judges a stamp would need an identity read on its write path; checking where viewers are
  composed keeps the function storeless and its signature as merged.
- **`link_entity` widened to persons.** It ties a connection's account to a provider's entity
  (ADR-0420 §8:8), takes no lowering, and would make a person's link a second meaning of one
  command.
