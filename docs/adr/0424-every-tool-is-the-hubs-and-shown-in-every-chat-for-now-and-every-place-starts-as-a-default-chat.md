# 424. Every tool is the hub's and shown in every chat for now, and every place starts with the common providers among its viewers

- Status: Partially superseded by ADR-0425 (§3's note "A person's own place", §7's last item, the Consequences item on a default chat whose audience is one person, and §8's credit of that note: a default chat whose audience names one person is that person's own, and a `send_text` call into the owner's that is no reply sorts `to_self`) and ADR-0445 (§2:4's first limb and its gate on a chat as a send target, §7's first item, and the alternative of showing a chat as a send target everywhere, for a chat that is the owner's own: the owner was asked and answered, and such a chat is offered to every work as a send target)
- Date: 2026-12-06
- Scope: an amending decision. On 2026-12-06 the owner read where ADR-0420 (privacy in use)
  differs from what they meant and changed two of its rules. It records the two changes (§2, §3),
  three passages of ADR-0420 read with no rule changed (§4), every merged clause each change takes
  out or re-reads (§5), what ADR-0420's lanes PA and PT then build (§6), what it leaves (§7) and
  whose each point is (§8).
- Authorization: the owner's answers of 2026-12-06 (UTC), quoted verbatim in §8 as the
  coordinator's brief for this decision gives them; the work is the one build the owner directed
  on 2026-12-06, under no milestone ("do the one build, no milestone needed"). The coordinator
  assigned 0424. **Every rule below that is not one of the owner's answers is the coordinator's
  or this decision's own** (§8).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, setting or
  code. It decides which stamp what a model is shown about a tool or a connection carries (§2)
  and what a place with no settings record starts at (§3), which ADR-0420's PT and PA build
  against the contract that decision fixes, so it takes the adversarial and the architecture
  review.
- **Partially supersedes** ADR-0372 (§2:2's first sentence), ADR-0393 (§3:2's second sentence),
  ADR-0411 (§2:2's *and a hub with no store of place settings holds every place at its audience
  (ADR-0372 §2:2)*) and ADR-0420 (§8:5; §8:6's *and a place becomes one only by
  `set_starting_viewers` naming that group*; §10:1's first limb; §10:2 for a connection that is no
  chat; and the notes, steps, rows, ruling and Consequences §5 names), each in the scope §5 gives.
  It amends nothing else.
- Partially superseded: 2026-12-07 by [ADR-0425](0425-a-chat-is-its-persons-own-because-it-is-theirs-and-every-chat-the-hub-holds-is-the-owners.md) — §3's note "A person's own place", §7's last item "A person's own default chat", the Consequences item *A default chat whose audience is one person is not that person's own place* to its end, and §8's *and a person's own place (§2's and §3's notes)* among this decision's own: whose a chat is, is a fact about the chat, read from neither how wide its audience is nor its starting viewers, and each conversation place and each Telegram place the hub holds is the owner's (ADR-0425 §2), so a default chat whose audience names one person is that person's own, a `send_text` call into the owner's that is no reply sorts `to_self` (ADR-0418 §4:8, as written, a reply sorting `reply` first) and ADR-0411 §2:3 covers a text into it (ADR-0425 §4:1). §5's *ADR-0411 §2:2's other limbs* among what stands is read as ADR-0425 §3:1 leaves them. §3:1 to §3:5 and every other clause stand. This replacement takes effect on ratification of ADR-0425. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-09 by [ADR-0445](0445-for-the-length-of-the-build-tools-shown-is-cut-in-two-and-reads-what-adr-0420s-tools-shown-leaves-open-and-every-chat-of-the-owners-is-a-place-any-work-may-send-into.md) — §2:4's first limb (*A chat is shown stamped as ADR-0420 §10:2 has it*) and *as a send target it is gated by ADR-0420 §10:4 as ADR-0420 §21's ruling 17 has it ...*, §7's first item, *A chat as a send target shown everywhere ... was not asked of the owner: ruling 17 stands*, and the alternative *Show a chat as a send target everywhere as well. Not asked of the owner; ruling 17 stands*, each for a chat that is the owner's own: the point was asked of the owner. On 2026-12-07 they ruled it "Keep as merged", a ruling no decision recorded; on 2026-12-08 they were asked "May a work started by an event, a stranger or a shared chat send a message into your own chat?" and answered on 2026-12-09 "Yes, checked", and, asked whether that yes replaces their 2026-12-07 "Keep as merged" for a shared chat, "Yes, replace it". From tools shown's swap every such chat the hub lists to a work is offered to it as a send target, a hub chat conversation the work's sight does not hold being neither listed nor written as before (ADR-0445 §3:4), shown by its own stamp where that changes nothing and otherwise by an entry stamped `HUB_STAMP` that holds nothing private, its history staying hidden (ADR-0445 §3 to §5, §16). §8's credit of §2:4 to the coordinator records who ruled when, and stands. Every other clause stands. This replacement takes effect on ratification of ADR-0445 and binds from the merge of tools shown's swap, its PT-b (ADR-0445 §2:3). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0420 stamps what a model is shown about a tool acting through an account with the person
the account's thing record names and that account connection's starting viewers (its §10:1),
and every connection in a model's Connections section likewise (§10:2), its coordinator's
ruling 10. ADR-0381 §4:1 writes a record naming the owner for every connection at every start,
so ADR-0420's §10's note found that a default chat is shown no account, no schedule and no
approvals until the deploy sets their starting viewers. And ADR-0420 §8:5 starts a place with no
settings record at its audience with its carrier, as ADR-0372 §2:2 starts a place's level, so a
new hub chat conversation is a sensitive chat until set. ADR-0420 §19 put both to the owner (its
second, third and fourth questions).

On 2026-12-06 the asking session put the two questions to the owner, each with its reading
beside it, and the owner changed both rules (§8). Nothing of ADR-0420 §8 or §10 is built:
`set_starting_viewers` is on no tree, and `capabilities_it_could_use` and
`connections_it_could_use` in `orchestration/could_use.py` still filter by authority, as PT
removes.

A bare section reference, such as §3:1, is to this decision.

## Decision

We will show every declaration the running hub makes, and every connection that is no chat,
stamped `HUB_STAMP`, so that every tool and the schedule, the approvals and each account are
shown in every chat; start every place with no settings record with the common providers among its viewers, so that
every new chat is a default chat; change nothing
of how a call is checked when it is made; and have PT and PA build the two.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing, and changes nothing a
> running hub reads, allows, asks, sends or writes before its lanes (§6) land and are deployed.

> **Normative.** Nothing of ADR-0420 §3, §4 or §5 changes: every call is checked when it is made
> as ADR-0420 has it, a call through an account still adding that account's provider to its
> audience (ADR-0420 §3:3).

### 2. Every tool is the hub's and shown in every chat, for now

> **Normative.** Every declaration the running hub makes is the hub's text and is shown stamped
> `HUB_STAMP`, in place of ADR-0420 §10:1's first limb, and `ToolDefinition` gains no stamp field.

> **Normative.** A **chat** is a connection a text message may go into, as its kind declares
> (ADR-0364 §9:2): each hub chat conversation and the line's chat. Every other connection the hub
> holds or shows is **no chat**: the schedule, the approvals, each account connection, and a place
> of a channel no kind declares.

> **Normative.** A connection that is no chat is shown in a model's Connections section stamped
> `HUB_STAMP`, in place of ADR-0420 §10:2 for it.

> **Normative.** A chat is shown stamped as ADR-0420 §10:2 has it, with the person its thing record
> names, its starting viewers and `normal`, and as a send target it is gated by ADR-0420 §10:4 as
> ADR-0420 §21's ruling 17 has it: a chat whose starting viewers do not cover the activation's
> starting privacy is not shown there and cannot be sent into from there.

> **Normative.** ADR-0420 §8:10 stands: `set_starting_viewers` still sets the starting viewers of
> the schedule, the approvals and each account connection, and those viewers decide nothing a
> model is shown.

**What is shown.** `HUB_STAMP` is (`entity:hub`, anyone, `normal`): its viewers cover every
starting privacy, and its voice is one authority skips (ADR-0414 §15:8, ADR-0413 §6:11), so
ADR-0420 §10:4 shows every declaration and every connection that is no chat in every activation.
In a default chat with nothing set, `search_web`, `read_forecast`, `send_email`, the schedule and
the approvals are offered and reachable, so a task can be set and a yes asked for there. A call
through one is still checked when it is made (§1:3): a search adds its provider, which is covered
in a default chat once the deploy makes that provider a common provider (ADR-0420 §8:9, §14), and
an email adds its recipients, unidentified, so from a conversation whose privacy is not anyone it
is short and asks (ADR-0420 §3:5, §5:1). A call through a tool that was not offered before §2:1 is
offered now and checked as any call is; that is the whole of what §2 changes on the way out.

**The line between chats and the rest** is the one the build draws. `ConnectionKind.takes_text` in
`orchestration/channel_kinds.py` is true for the `conversation` and `telegram` kinds alone and
false for the schedule, the approvals and every account kind; a channel no kind declares
(`connection_kind`) "takes no message"; and `_text_place` in `orchestration/phase_path.py`
refuses a `send_text` call whose place does not take a text message. So a `send_text` call can
target a chat and nothing else, and every connection `held_places` in
`orchestration/place_acts.py` lists, the line's chat, the schedule, the approvals and each
account, falls on one side: the system's own chat is one connection whose places are its
conversations, each of them a chat.

**The score at the start.** ADR-0420 §10:6 stands: every stamp a shown tool or connection carries
is in the activation's score from the start. That is now the hub's stamp for every tool and every
connection that is no chat, and a chat's own stamp as ADR-0420 §10:2 has it. Neither check at the
start reads anything different: the owner's stamp a tool or an account carried under ADR-0420
§10:1 was shown only where its viewers covered the starting privacy and its voice added none
(§10:4), so it narrowed nothing and added no voice, and the hub's stamp narrows nothing and adds
no voice either. What a model then writes carries (`entity:hub`, anyone, `normal`) from a tool or
such a connection where it would have carried the owner's stamp with that connection's starting
viewers, as ADR-0417 §11's examples already have a general tool's description add it.

**ADR-0414 §15:2 and ADR-0415 §6:10, read.** ADR-0414 §15:2: "A general tool is (the hub,
anyone, normal); a tool tied to one person's account is that person's, with the viewers they
chose." ADR-0415 §6:10 keeps it standing beside "For now, every tool is held by the hub" (§6:9).
Each stands, and for now its second limb reaches no declaration of this build: every account
connection the hub registers was configured into it, and its thing record names the owner
because the start writes one for every connection it holds (ADR-0381 §4:1), "Nothing asks the
owner to set up, confirm or name whose any thing is" (ADR-0381 §4:3); no person tied a tool to
their account or chose its viewers. ADR-0420 §10:1 read that record as making the account one
person's; §2:1 takes that reading out, by the owner's answer (§8). A tool tied to a person's
account comes back with a tool that reads one (§7).

**What else reads a connection's starting viewers.** No clause of ADR-0420 reads the starting
viewers of the schedule, the approvals or an account other than §10:1, §10:2 and §10:4, which §2
takes off them, and §8:4 and §8:11, which keep them covering their audience. Each start that
might have read them reads something else, and stands: a task's firing starts at its
instruction's score, and an approve's work at its request's (ADR-0420 §6:2, ADR-0414 §5:9); a card
on the approvals panel is shown by that surface's audience (ADR-0420 §4:9); no input arrives at an
account in this build; and a place of a channel no kind declares, which an informational event
arrives at, is no connection the hub holds (`held_places`), so `set_starting_viewers` does not
reach it, and its starting viewers, its audience of anyone where it has no record, are read when
the event arrives (ADR-0420 §6:2) as before.

### 3. Every place starts with the common providers

> **Normative.** A place with no settings record has as its starting viewers its audience with its
> carrier together with `group:common-providers`, in place of ADR-0420 §8:5, of ADR-0372 §2:2's
> first sentence, of ADR-0393 §3:2's second sentence and of ADR-0411 §2:2's last limb.

> **Normative.** ADR-0420 §8:6's definition stands, a **default chat** being a place whose
> starting viewers name `group:common-providers`, so a place with no record whose audience is not
> anyone is a default chat; its *and a place becomes one only by `set_starting_viewers` naming that
> group* goes.

> **Normative.** A place is made a **sensitive chat** by `set_starting_viewers` with viewers that
> leave `group:common-providers` out, which ADR-0420 §8:4 allows wherever they cover the place's
> audience with its carrier.

> **Normative.** A place with no record whose audience is anyone starts at anyone, which names no one
> (ADR-0417 §3:5): it is no default chat, and is wider than every one.

> **Normative.** ADR-0372 §2:2's second sentence stands, as ADR-0420 §8:11 reads it.

**One rule for every place.** For each kind of place, with its audience as ADR-0420 §8:2 gives it
(`kind_audience` in `orchestration/place_acts.py`: the owner for the hub chat, the line, the
schedule, the approvals and every account; anyone for a channel no kind declares):

| Place | Starts at | What reads it |
| --- | --- | --- |
| A hub chat conversation | The owner and the common providers: a default chat, where ADR-0420 §8:5 made it a sensitive one | Every message's stamp there (ADR-0414 §2:6), its window and its sends |
| The line's chat | The owner, its carrier and the common providers, its carrier being one of them (ADR-0420 §8:9) | The same |
| The schedule, the approvals | The owner and the common providers | Nothing beyond §8:4 and §8:11: a firing and an approve's work start elsewhere (§2's note) |
| An account connection | The owner and the common providers | Nothing beyond §8:4 and §8:11, once §2 holds |
| A place of a channel no kind declares | Anyone, as before, which names no group (§3:4) | An event's stamp, as before |

So §3:1 changes what a record starts at in the two kinds of chat alone. It changes nothing a fired
task, a tap or a command starts at: a firing and an approve's work start as §2's note says, and a
command's write carries the viewers the act names (ADR-0420 §9:1, §9:2).

**A record ADR-0417's format step converted.** §3:1 reaches a place with no settings record. A
place whose record the format step converted from a built start level (ADR-0417 §8:4) keeps the
viewers it converted to, with no group: at its audience it is a sensitive chat, at anyone wider
than any default chat. On a carried data directory, ADR-0420 §14's step 6 makes a default chat,
by `set_starting_viewers` naming the group, any such place the owner wants one; on a fresh one
there is no such record.

**Before the group has members.** `group:common-providers` is resolved when a stamp is fixed, by
the code that fixes it (ADR-0417 §3:7, ADR-0420 §2:2), and has no member until the deploy's step 5
gives it some (ADR-0417 §5:4). A record written in a place with no record before then is stamped
with that place's audience with its carrier and no provider, so once the group has members it
does not cover a default chat's present privacy and is never read there (ADR-0420 §6:3), as
ADR-0420 §8's note has every earlier default-chat record when a common provider is added. A record
written after step 5 and before step 6 in a place step 6 makes sensitive carries the common
providers, wider than that place then starts. The deploy's discipline in ADR-0420 §14's last
paragraph stands, the owner sending nothing, on the line or in the hub chat, from before step 1
until step 6 is done; its sentence "A record written before step 6 is done is stamped without the
common providers, a place with no record starting at its audience (§8:5)" is read as these two
sentences say.

**A person's own place.** ADR-0411 §2:2 makes a place a person's own where its audience names that
person alone and "its start level (ADR-0372 §2:1) is that audience, not set wider". Under §3:1 a
place with no record starts wider than its audience, so it is no person's own, as a place ADR-0420
§14's step 6 made a default chat already was. ADR-0418 §4:8 then sorts a `send_text` call into the
owner's own default chat as `to_household` rather than `to_self`; the two kinds start with the same
rows, anyone (ADR-0418 §3's table), so no call's outcome changes at the start (§7).

### 4. Three passages of ADR-0420, read with no rule changed

**"Level with where they went."** ADR-0420 §5's note says that on a confirmed send "the
confirmer's own words are level with where they went", and its §6's note, on ruling 16, that "the
sent text sits level with where it went". Both are said of the audience the call was checked
against, "the whole audience the check compared" (§5's note), which for a place is the place's
audience with its carrier (ADR-0420 §3:4, §8:2, §8:3), never its starting viewers. So a text sent
from a narrower chat into a default chat, as merged, is checked against that place's audience
alone (ADR-0420 §4:3, which stands): it is covered wherever the narrower privacy covers that
audience, is posted unasked, and its record keeps the sending activation's score. A later turn in
the default chat, whose present privacy is the chat's starting viewers, does not read it (ADR-0420
§6:3), the text being narrower than the chat. The owner's sentence on it is O3 (§8). It is a strict
effect, for a test of [#4016](https://github.com/leonapivato/ai-assistant/issues/4016).

**ADR-0420 §19's fifth question.** It says that "a call ... into a place whose carrier has none, is
short wherever the activation's privacy is not anyone, so it asks (§3:3, §3:5, §8:3)". That holds
of a `send_text` call, closed by ADR-0420 §5:1. A round's own message into such a place is no call:
"A round's own message is no call a model addresses to a connection, and is checked by §4:8 alone"
(ADR-0420 §10's note). ADR-0420 §4:8 governs it: short, it is not sent and comes back to planning,
never asked about on a card.

**ADR-0420 §3:5 and §8:3 beside ADR-0423 §3:2.** ADR-0423 §3:2's broken call is one with "a target
it cannot read or an audience it cannot look up"; ADR-0420 §8:3's place carried from outside "to
whose connection no entity is linked" is neither: its audience is read (ADR-0420 §8:2), its carrier
is looked up and found unlinked, and the call's target's audience is then the value unidentified
(ADR-0420 §3:5, §3:7), while ADR-0418 §4:8's sorting reads only the persons of that audience
(ADR-0420 §3:6), which are read. So such a call is sorted and reaches the privacy check, short
unless the privacy is anyone; ADR-0420 §8:3 stands.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0372, ADR-0393, ADR-0411 and ADR-0420 and in a dated header note on each, atomically with this
> ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the replacements take effect on
> this ADR's ratification.

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0372 §2:2's first sentence, a place's start level its audience until set | A place with no record starts with the common providers | §3:1, §3:4 |
| ADR-0393 §3:2's second sentence, "A place with no record has that audience as its start level (ADR-0372 §2:2)" | The same | §3:1 |
| ADR-0411 §2:2's *and a hub with no store of place settings holds every place at its audience (ADR-0372 §2:2)* | The same | §3:1 |
| ADR-0420 §8:5 | The same | §3:1 |
| ADR-0420 §8:6's *and a place becomes one only by `set_starting_viewers` naming that group* | Gone; a place with no record whose audience is not anyone is one, and one is made sensitive by command | §3:2, §3:3 |
| ADR-0420 §8's note, *§8:5 restates ADR-0372 §2:2 ...* to the end of that paragraph | Gone | §3:1 |
| ADR-0420 §10:1's first limb, a declaration acting through one person's account stamped with that person and the account's starting viewers; *the stamp being read from the account* | Every declaration at `HUB_STAMP` | §2:1 |
| ADR-0420 §10:2, for a connection that is no chat | `HUB_STAMP` | §2:3 |
| ADR-0420 §10's note on §10:1, and its note "What a default chat can use before anything is set" | Gone | §2:1, §2:3 |
| ADR-0420 §14's step 6, but for the places the owner names made sensitive and, on a carried data directory, a converted place the owner wants a default chat | Gone | §2:3, §3:1 |
| ADR-0420 §14's last paragraph, *a place with no record starting at its audience (§8:5)* | Read as §3's note | §3:1 |
| ADR-0420 §16's row on ADR-0372 §2:2, "A place with no record is a sensitive chat" | A place with no record is a default chat where its audience is not anyone | §3:1, §3:4 |
| ADR-0420 §19's second, third and fourth questions | Answered | §2, §3 |
| ADR-0420 §20's credit of §10:1 to ruling 10, and §21's ruling 10's first limb | Replaced by the owner's answer; its last limb, on §10:4, stands | §2:1 |
| ADR-0420's Consequences: a default chat shown no account, schedule or approvals until set; a new hub chat conversation a sensitive chat until set; *a tool acting through a person's account exactly where that account is shown* | No longer hold | §2, §3 |
| ADR-0420's alternative "Every place without a record a default chat" | Taken | §3:1 |

Of ADR-0420 §19 after this decision, its second, third and fourth questions are answered, and its
first, fifth, sixth and seventh are still the owner's.

Read through and standing: ADR-0364 §9:2; ADR-0365 §3:1 (Consequences); ADR-0372 §2:1, §2:2's
second sentence and §2:3; ADR-0381 §3:2, §4:1 and §4:3; ADR-0393 §3:2's first and third sentences;
ADR-0411 §2:2's other limbs and §2:3; ADR-0413 §6:11; ADR-0414 §2:6, §2:7, §5:9, §6:7, §15:2 and
§15:8; ADR-0415 §6:9 and §6:10; ADR-0417 §3:7, §5:4, §8:4 and §11; ADR-0418 §3's table and §4:8;
ADR-0420 §2:2, §3, §4, §5, §6:2, §6:3, §8:2 to §8:4, §8:6's definition, §8:9 to §8:11, §9:1, §9:2,
§10:3 to §10:6, §14's other steps and its discipline, and §21's rulings 16 and 17; and ADR-0423 §3:2.

### 6. What the lanes build

> **Normative.** PA builds §3: a place with no settings record read at its audience with its
> carrier together with `group:common-providers`, in `PlaceView`, in every stamp fixed from a
> place's starting viewers, and in the refusals of ADR-0420 §8:4 and the reading of §8:11; nothing
> new on the members ADR-0420 §15 gives PA.

> **Normative.** PT builds §2: every declaration and every connection that is no chat shown stamped
> `HUB_STAMP`, a chat stamped as ADR-0420 §10:2 has it, and ADR-0420 §10:4 over those stamps.

> **Normative.** Nothing already merged is undone by a lane of its own: what reads against §2 and
> §3 on `main` changes with PT and PA.

What on `main` reads against §3, all of it inside PA's ground (ADR-0420 §15): `start_level_now`,
`_view`, `listing` and `whose_own` in `orchestration/place_acts.py`, each reading a place with no
record at its audience, and so the label a message, an event and a line update fix when they
arrive (ADR-0393 §5:1, §5:2). What reads against §2, inside PT's: `capabilities_it_could_use`
and `connections_it_could_use` in `orchestration/could_use.py`, which filter by authority and
stamp nothing. Nothing of ADR-0420 §8 or §10 is built.

### 7. What this decision leaves to others

- **A chat as a send target shown everywhere.** Whether a chat should also be shown in every
  activation, so that a model could send from a wider place into a narrower one, was not asked of
  the owner: ruling 17 stands (§2:4).
- **A personal account's own stamp.** When a tool that reads a person's account exists, its stamp,
  that person's with the viewers they chose (ADR-0414 §15:2), comes back by its own decision.
- **A place made default again "with history".** A place made sensitive, or every default chat
  once a provider joins the group later (ADR-0420 §8's note), keeps what was said before at the
  viewers it was said with (ADR-0414 §2:7); how a place is made default again with its history is
  a later decision's.
- **A person's own default chat.** Whether ADR-0411 §2:2's "not set wider" should read past the
  common providers, so that a default chat whose audience is one person is that person's own and
  `send_text` into it sorts `to_self` (§3's note), is for lane R's sorting or a later decision.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

The owner's words are verbatim, all of 2026-12-06 (UTC), each an answer to a question the asking
session put with its reading beside it.

| Point | The owner's words |
| --- | --- |
| O1, every tool the hub's and shown in every chat (§2:1, §2:3) | "Yes, all the hub's", to "Are all tools the hub's and shown in every chat for now: yes, all the hub's, or keep as merged?"; the question rested on the owner's sentence of the same day, "Lets just say for now that all tools are the hubs, is that the simplest?", as ADR-0415 §14 records it for its §6:9 |
| O2, every new chat a default chat (§3:1) | "Yes, start default", to "Should every new chat start as a default chat: yes, start default, or start sensitive?", put with its cost: what is said in a new chat is treated as visible to search, forecast and the line's carrier from its first message |
| O3, a text into a wider chat (§4) | "it doesnt have to be as wide as the chat allows, it just has to pass the lowest bar, then that means whatever its currently at is valid, no?", on a text sent from a narrower chat into a default chat, checked against that place's audience alone; it changes no rule, and ADR-0420 §4:3 stands |
| The one build, under no milestone | "do the one build, no milestone needed", to the coordinator |

**The asking session's wording, adopted by the coordinator:** what was put with O1, that every
declaration is the hub's text at `HUB_STAMP`, that the account connections, the schedule and the
approvals are shown at `HUB_STAMP`, ADR-0420 §10:2's reading of their thing records going, and that
a call is still checked when it is made (§1:3, §2:1, §2:3); and what was put with O2, that every
place starts as a default chat and the owner makes one sensitive by command, one rule for all places
(§3:1 to §3:3).

**The coordinator's, not the owner's:** a chat as a send target staying as ADR-0420 §10:2, §10:4
and ruling 17 have it, not having been asked (§2:4, §7); ADR-0420 §8:10 standing with the viewers it
sets deciding nothing shown (§2:5); "default", for a place whose audience is not the owner alone,
stated as its audience, its carrier and the common providers (§3:1); the three readings of §4; and
which lane builds what (§6).

**This decision's own:** where the line between a chat and the rest is drawn (§2:2); the readings of
ADR-0414 §15:2, ADR-0415 §6:10 and ADR-0420 §10:6 (§2's notes); what else reads a connection's
starting viewers, a converted record, a record written before the group has members, and a person's
own place (§2's and §3's notes); the record on ADR-0393 and ADR-0411 (§5); §5's table; and every
wording.

## Consequences

- **The cost, first.** From its first message a new chat's records are stamped as visible to the
  common providers, once the deploy has given the group its members, so a search or a forecast from
  it runs unasked and what is said there can reach them. For something sensitive the owner makes the
  chat sensitive first (§3:3): what was said before keeps the viewers it was said with (ADR-0414
  §2:7). Least privilege, the owner's standing principle and ADR-0365 §3:1's "each grant is as
  narrow as its need", points the other way, which is why ADR-0372 §2's note started a place at its
  audience; the owner chose this with the cost put to them (§8).
- Every chat is offered search, forecast, email, the schedule and the approvals with nothing set.
  A call through them is checked when made: a search from a default chat runs unasked once its
  provider is a common provider, and asks before; an email to an address asks wherever the privacy
  is not anyone.
- A tool or a connection that was not offered in an activation, for want of the owner's voice in its
  start or in a place whose starting viewers are anyone, is offered now, and a call through it is
  checked as any call is.
- A text sent from a narrower chat into a default chat is posted unasked where it covers that
  place's audience, and is not read there by a later turn (§4).
- A default chat whose audience is one person is not that person's own place (ADR-0411 §2:2), since
  it starts wider than its audience. So a `send_text` into the owner's own default chat is sorted
  as `to_household`, not `to_self` (ADR-0418 §4:8). The two kinds start with the same rows, anyone,
  so nothing changes at the start; they would part only if the owner changed one kind's rows (§7).
- §3:1 reaches only a place with no settings record: a place the owner had already set keeps what
  was set, a place whose record ADR-0417's format step converted among them. The deploy's step 6
  keeps only making sensitive the places the owner names and, on a carried data directory, making
  a default chat of any converted place the owner wants one (§3's note).
- Nothing changes on `main` until PA and PT land.
- **Revisit** when a tool reads a person's account (§7), when a second person is admitted, and if
  the owner rules otherwise a point §8 lists as the coordinator's or this decision's own.

## Alternatives considered

- **Keep ADR-0420 §10:1 and §10:2 as merged.** The owner chose "Yes, all the hub's" (§8).
- **Keep a place with no record at its audience.** The owner chose "Yes, start default" (§8).
- **Show a chat as a send target everywhere as well.** Not asked of the owner; ruling 17 stands (§7).
- **Retire `set_starting_viewers` on a connection that is no chat.** Not taken: ADR-0420 §8:10
  stands, and the viewers it sets decide nothing shown (§2:5).
