# 415. A permission is a row: a tool sorts each call into a kind whose table holds each speaker's least sureness and its audience, and every tool is the hub's for now

- Status: Partially superseded by ADR-0422 (§2:2's and §6:8's *gated as built, by the device's command role*: a command is admitted by its kind's rows; §3:6, in the addition alone: a kind may also be sorted by whose thing a call changes; §6:11: whoever holds a row on the kinds of command that change a permission table acts for the hub, at the start the owner alone) and ADR-0423 (§3:4; §5:11's *a catch-all save as §5:13 gives*; §5:13 and its table's row for `send_text`'s catch-all; the *a catch-all among them* of §11's row on ADR-0380 §4:1 and §4:2 and of §12: no tool has a catch-all kind)
- Date: 2026-12-06
- Scope: the owner's permissions design, settled in design walks on 2026-12-04, 2026-12-05 and
  2026-12-06,
  the third part after ADR-0413 and ADR-0414. It states its status and scope (§1), what
  permissions are for (§2), kinds (§3), rows and a kind's table (§4), the starting rows (§5), who
  may change what (§6), what stands beside the table (§7), the hub and entities (§8) and what is
  parked (§9); then the cases a person meets (§10), every clause it amends (§11), what building
  it would need (§12), what it leaves (§13) and whose each point is (§14).
- Authorization: the owner's words of 2026-12-04 to 2026-12-06 (UTC), quoted verbatim in §14
  from the coordinator's record of 2026-12-04 and the review session's record of the privacy and
  permissions walks. §14 marks every point that is **this decision's own, not an owner ruling**.
  The coordinator assigned 0415. The owner's instruction to the coordinator of 2026-12-06, "do
  the one build, no milestone needed, can you ratify when the permissions is done and work
  overnight", given before they had read this text, is the ground of its ratification (§1:6).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code. It
  decides what a permission is (§3, §4), which replaces the line `core/types.py` stores and the
  default grant a tool's declaration carries, and what a tool's declaration names (§3:1), so it
  takes the adversarial and the architecture review. Building it is a breaking change under
  golden rule 5, through the changes §12 names.
- **Partially supersedes** ADR-0021 (§5's floors, as ADR-0413 left them), ADR-0329 (§5:2, as
  ADR-0413 left it), ADR-0364 (§7:5, as ADR-0413 left it), ADR-0367 (§3:1 to §3:4, §3:5's route
  by a work's call, §4:2's limit limb, §4:3, §4:4, §4:6's last sentence, §5:2, §6:2 in lines,
  §7:6, §7:7's last sentence, §7:11's second sentence, §9:4 and §12:1), ADR-0376 (§2:1 to §2:7,
  §3:1 to §3:5), ADR-0379 (§2, §3:1's outcome for a limit), ADR-0380 (§4:1, §4:2), ADR-0397
  (§6:1, §6:2), ADR-0413 (§2:8; §3:5 and §3:6 in the register's, the policy's and *confirm*'s
  limbs; §6:16's last limb) and ADR-0414 (§10:2's and §11:1's *requires confirmed*), and amends
  ADR-0407 (§13's direction), each in the scope §11 gives.
- Partially superseded: 2026-12-06 by [ADR-0422](0422-a-power-is-a-row-in-a-hub-commands-kind-whose-thing-a-command-acts-on-sorts-its-kind-changing-the-tables-is-a-kind-of-its-own-and-deleting-removes-only-ones-own-hold.md) — §2:2's *stays gated as built, by the device's command role* and §6:8's *a command is gated as built, by the device's command role and by no row*: a command is admitted by the rows of its kind, read for its one voice; no model changes a row, and no confirmation request is asked (ADR-0422 §2:2, §3:3, §3:10). §3:6, in the addition alone: a tool's kinds may also be sorted by whose thing its call changes or removes, by the activation's requesters (ADR-0422 §4:1, §4:3). §6:11: whoever holds a row on the kinds of command that change a permission table acts for the hub, at the start the owner alone (ADR-0422 §6:9, §8:2). §6:13 and §9:2 are answered, and stand. Every other clause stands. This replacement takes effect on ratification of ADR-0422. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-06 by [ADR-0423](0423-three-rules-go-authority-reads-the-activations-score-alone-every-call-falls-into-one-of-its-tools-kinds-and-the-policys-two-refusal-settings-retire.md) — §3:4: no tool has a catch-all kind; a tool's kinds cover every call it accepts, and a call its code cannot sort is a broken call, coming back not done before any table is read (ADR-0423 §3:1 to §3:3); a tool with one kind keeps it under the name `any` (ADR-0423 §3:4). §5:11's *a catch-all save as §5:13 gives*, §5:13, and its table's row for `send_text`'s catch-all: gone, no starting table being written for a catch-all (ADR-0423 §3:5). The *a catch-all among them* of §11's row on ADR-0380 §4:1 and §4:2 and of §12: every declaration names its kinds and no other (ADR-0423 §3:1). §3:5 stands. Every other clause stands. This replacement takes effect on ratification of ADR-0423. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0413 recorded the owner's authority rules and ADR-0414 their privacy design. Both left the
same thing to "the permissions decision": what a permission is, each tool's rows, what replaces
limits, how a speaker chooses a higher sureness for themselves and which permissions the hub
holds (ADR-0413 §12), which voices may send, whether an entity counts as a known speaker, who
writes a kind's audience and the table that holds it, and whether the requirement a shortfall on
privacy sets can become adjustable (ADR-0414 §22).

As built, a permission is a **line** (ADR-0367 §3:1, ADR-0376 §2): a grant or a limit, naming
the owner or anyone, one tool's capability, at most one connection as its thing, how it allows,
a bar and at most one connection as its condition. Each tool's code declares a default line for
anyone (ADR-0376 §3:1, ADR-0380 §4:1), which no member changes or removes (ADR-0376 §3:4), and
each kind of place that takes a text declares a reply line (ADR-0397 §6:1). Beside the lines,
four mechanisms make a call ask: a register of tools whose every call asks (ADR-0364 §7:5), the
action policy's floors and rules (ADR-0021 §5), a `remember` call with *confirm* set (ADR-0329
§5:2) and a deliberate repeat (ADR-0321 §6:1). ADR-0413 §3:5 made each of those a statement of
which calls require confirmed, and left which calls they pick unchanged (ADR-0413 §3:6).

On 2026-12-04 the owner walked permissions with the coordinator, and on 2026-12-05 and
2026-12-06 with the review session, with the coordinator checking each step. This decision states the result in the
corpus's clauses and names every merged clause it changes. It builds nothing.

**Words.** ADR-0413's and ADR-0414's words stand: voice, speaker, sureness (weak, normal,
confirmed), Unknown, requester, activation, confirmation request, ticket, stamp, viewers,
audience, holder and entity. New here, the owner's words save where marked:

- A **kind** (of call) is one of the named sorts a tool puts each of its calls into (§3:1).
- A **row** is one speaker's least sureness for one kind (§4:1). The **default row** is the row
  for any known speaker, the sessions' term for the owner's "a any know speaker row"; **Unknown's
  row** is the row for Unknown. A **known speaker** is any
  speaker, a person or an entity (§4:8), the hub among them (§8:1).
- A kind's **table** is its rows and its audience (§4:2).
- A row's **threshold** is the sureness in it.
- A kind's **starting rows** are what its table holds as it ships, before anyone changes it: the
  sessions' term, which the owner asked about ("what does starting row mean?").

How the merged words map: a row is what a grant was, a line that allows, for one speaker and one
kind (ADR-0367 §3:1); its threshold is a grant's **bar**; the default row and Unknown's row
together are what a tool's **default line** to anyone was (ADR-0376 §3:1); "Unknown may" is a
default line at a bar of none, and "Unknown may not" with a default row is a default line at weak
or above; a kind is what a line's action, a capability, and its thing, a connection, were
together (ADR-0376 §2:2, §2:3); and a **limit** has no counterpart (§4:10).

A bare section reference, such as §4:2, is to this decision. Examples name the owner, a second
person, a contact, a child, a weather service and a doorbell.

## Decision

We will make a permission a row in a kind's table: each tool sorts every call into one named
kind, each kind's table holds at most one least sureness per speaker, a default row and Unknown's
row, beside its audience; the hub reads a speaker's own row, else the default row, else Unknown's;
the holder of a tool decides who has a row and each speaker the threshold in their own; the
build's ways of asking become starting rows, save the disclosure floor, which retires, and two
grounds that stay fixed; and, for now, every tool is the hub's and a row
changes only by a hub command.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** Nothing is built from this decision until a build is agreed under the
> coordinator's planning, and nothing in it changes what the running hub reads, shows, offers,
> allows, asks, sends or writes before that build is deployed.

> **Normative.** The owner directed, on 2026-12-06, one build of ADR-0413, ADR-0414 and this
> decision, with no milestone (§1:6's quote); the stored shape changes once, for authority and
> privacy together (ADR-0413 §1:3, ADR-0414 §1:3).

> **Normative.** This decision wipes, migrates and re-labels no stored record and no line.

> **Normative.** This decision admits no person, gives no entity or contact an identity, and adds,
> changes or removes no row: each is a later act or a later build.

> **Normative.** This decision is ratified by the coordinator once its required reviews are green,
> on the owner's word of 2026-12-06, "do the one build, no milestone needed, can you ratify when
> the permissions is done and work overnight", given before they had read it; an independent read
> of the text against the records of the owner's words stands in for theirs.

### 2. What permissions are for

> **Normative.** Permissions cover the tool calls a model makes, and nothing else.

> **Normative.** A hub command a person runs is outside permissions, and stays gated as built, by
> the device's command role (ADR-0376 §6:2, §6:5).

> **Normative.** The hub's own upkeep code is outside permissions: an upkeep job's own calls,
> which its code lists and no model chooses (ADR-0368 §3:7), are no tool call a model makes, and
> stay as ADR-0368 §7:5 has them.

> **Normative.** A `request_approval` call is ruled by the call it asks about alone and is never
> itself asked about (ADR-0361 §2:9, ADR-0397 §5:4), and a `run_approved` call by its ticket's call,
> checked at confirmed (ADR-0413 §4:4): neither has a kind or rows of its own, and the card a
> request shows is checked on privacy as a send onto its connection (ADR-0414 §6:3).

§2:3 matches the build: tending a domain makes no call the check runs (`orchestration/upkeep.py`).
§2:4 keeps a confirmation request from needing one: were `request_approval` a kind with rows, a
speaker who set their own row for it at confirmed could never be asked anything.
A tool call a model makes in an activation the hub requests is a permission's matter, read as
§8:1 gives.

### 3. Kinds

> **Normative.** A tool sorts every call into exactly one named **kind**. The tool's own code
> decides which, from the call's parameters and from the facts §3:6 names.

> **Normative.** There is one table per kind, and nothing is combined in a table: a row is about
> one kind, never about a combination of kinds or a parameter's values.

> **Normative.** A tool with one kind is configured per tool, its one kind being the tool's.

> **Normative.** Every tool has a **catch-all kind**, into which its code puts a call it cannot
> sort; a tool's one kind is its catch-all.

> **Normative.** A kind with no rows is one nobody may call.

> **Normative.** A kind may be sorted by facts the hub looks up about the call's named target
> (ADR-0414 §6:13): who it reaches, so that a message to a household member is one kind and a
> message to an outside contact another; and whether it is a place an input of the activation
> came from (ADR-0397 §6:3), so that a reply is a kind of its own. No value a model wrote, beyond
> the call's parameters, sorts a call.

> **Normative.** Of a kind's audience, in the owner's words, "The holder of the tool with the
> power writes it", as its rows are set (§6:1); who holds which power is the powers work (§13).

A kind states its audience beside its rows, and every call is checked on privacy against it:
ADR-0414 §6:2 and §6:12 to §6:14, which this decision does not restate. Kinds are the owner's
answer to rules over a call's parameters (ADR-0413 §12's last item, ADR-0407 §13's direction):
the few named facts a tool defines take the place of conditions a rule would read. Who is in the
household, which §3:6's sorting needs, is the groups work (§13); today the household is one
person. §3:4 to §3:6 are this decision's own (§14).

### 4. Rows and a kind's table

> **Normative.** A **row** is one speaker's least sureness for one kind: weak, normal or confirmed
> (ADR-0413 §3:1).

> **Normative.** A kind's **table** holds its audience and its rows: at most one row naming each
> speaker, at most one **default row**, for any known speaker, and at most one row for Unknown.

> **Normative.** For a voice of a known speaker, the hub reads that speaker's own row; where they
> have none, the default row; where there is none, Unknown's row. For Unknown, it reads Unknown's
> row alone.

> **Normative.** Where the hub reads no row, the speaker may not make the call (ADR-0367 §4:2,
> ADR-0413 §3:1).

> **Normative.** Unknown's row is only may or may not: it carries no sureness.

> **Normative.** The default row is never stricter than Unknown's: where Unknown may, every known
> speaker without a row of their own may, and the default row, where there is one, is then at
> weak.

> **Normative.** Only a speaker's own row can hold that speaker to more than the default row or
> Unknown's row gives, and above what Unknown may only by that speaker's own choice (ADR-0413
> §2:3, §6:2).

> **Normative.** An entity counts as a known speaker.

> **Normative.** No requirement is "never".

> **Normative.** There are no limits: no row refuses a speaker what Unknown may do, save that
> speaker's own row (§4:7).

> **Normative.** A row carries no condition: no connection a request came by, no time window and
> no end date.

> **Normative.** A named speaker's row may sit above or below the default row.

> **Normative.** A row names its speaker by that speaker's stable identity: a person's, an outside
> contact's among them (ADR-0366 §2:1), or an entity's (ADR-0414 §3:5). The default row and
> Unknown's row name no one.

§4:3 is two sentences of the owner's and one merged clause, put together by the two sessions
(§14). §4:4, §4:5 and
§4:6 restate merged rules for rows: no grant means no (ADR-0367 §4:2), Unknown's requirement is
only may or may not (ADR-0413 §3:1), and Unknown is the lowest voice (ADR-0413 §2:3), from which
the coordinator derived §4:6. A speaker who has chosen a threshold above what Unknown may, for
themselves, has put themselves below Unknown on that kind, which ADR-0413 §2:3 allows them alone.
§4:10 retires limits, which ADR-0413 §2:8 left standing until this decision.

Each voice of an activation's score is checked against the row the hub reads for its speaker, as
ADR-0413 §3:2 checks every voice against its speaker's requirement, and a voice short by sureness
or by speaker takes the confirmation request ADR-0413 §4 gives. A requirement is the threshold of
the row the hub reads; ADR-0413 §3:1's "its tool and its values together" is the call's kind.

### 5. The starting rows

> **Normative.** Each kind of a tool the register of tools whose every call asks names (ADR-0364
> §7:5), `send_email` and the person model's three calls, and each kind of a tool the default
> policy's rules by risk and by reversibility pick at the thresholds the hub ships (ADR-0021 §5),
> starts with its default row at confirmed and Unknown may not.

> **Normative.** The default policy's floor for personal data going out (ADR-0021 §5's disclosure
> floor) retires: the privacy check on a kind's audience (ADR-0414 §6:2) does its job.

> **Normative.** A `remember` call with *confirm* set is a kind of its own beside the call without
> it, and starts with its default row at confirmed and Unknown may not.

> **Normative.** The unknown-cost floor is no longer a rule: a kind of a tool with no cost entered
> starts with its default row at confirmed and Unknown may not.

> **Normative.** The deliberate repeat (ADR-0321 §6:1) is not a row: it stands beside the table as
> a fixed ground (§7:1).

> **Normative.** Read as starting rows, the build's levels map so: a default line at a bar of none
> becomes Unknown may, a default line at weak or normal a default row at that sureness with
> Unknown may not, and strong has no place.

> **Normative.** Of the kinds of `send_text`, a reply into the place the request came from, a
> message to oneself in one's own place and a message to a household member each start with
> Unknown may.

> **Normative.** A message to an outside contact starts with its default row at normal and Unknown
> may not.

> **Normative.** An email starts with its default row at confirmed and Unknown may not.

> **Normative.** The widening call (ADR-0414 §10:2) and vouching (ADR-0414 §11:1) are each one
> kind, starting with its default row at confirmed and Unknown may not.

> **Normative.** Every other kind, a catch-all save as §5:13 gives, starts at what its tool's
> default line has today, read as §5:6 reads it; a reply and an ordinary look-up stay open to
> anyone.

> **Normative.** A one-off task and a task set to fall due again and again, by `spawn_task`'s
> `rule`, are two kinds, each starting with its default row at weak and Unknown may not.

> **Normative.** A catch-all kind of a tool with several kinds starts with no rows.

> **Normative.** `keep_private` gets no row: ADR-0414 §5:7 retires it.

> **Normative.** What the owner's design does not speak of stays as built and is no row: a task's
> own list of the places its work may speak in (ADR-0350 §6:7, ADR-0364 §9:4); an approval's
> work's list of places (ADR-0361 §6:7); and whether a tool is present on a hub at all, by its
> configuration.

The starting rows, against the build at `377934495`. "Weak", "normal" and "confirmed" are a
default row at that sureness with Unknown may not; "anyone" is Unknown may, the default row at
weak (§4:6). Capabilities are named as a line names them (ADR-0376 §2:2).

| Tool, and kind | The build today | Starting rows |
| --- | --- | --- |
| `send_text`: a reply into the place the request came from | The reply line at none, for the system's own chat and the line's chat (ADR-0397 §6:1) | Anyone, the same |
| `send_text`: a message to oneself, in one's own place | The reply line's bar, in a work that is that person's (ADR-0411) | Anyone, the same |
| `send_text`: a message to a household member | The default line at weak: Unknown's voice falls short and a requester is asked | Anyone: looser |
| `send_text`: a message to an outside contact | The default line at weak | Normal: stricter |
| `send_text`: its catch-all | None | No rows |
| `send_email` | The default line at normal; the register; the policy (high risk, irreversible, discloses) | Confirmed: the same effect |
| `search_web`, `read_forecast` | The default line at none; the unknown-cost floor where no cost is configured | Anyone; confirmed where no cost is entered |
| `booking_availability` | The default line at normal | Normal |
| `book_stay` | The default line at normal; the policy (high risk, irreversible) | Confirmed |
| `remember_fact`, without *confirm* | The default line at weak | Weak |
| `remember_fact`, with *confirm* | The default line at weak; *confirm* asks | Confirmed |
| `set_profile_field`, `pin_memory`, `unpin_memory` | The default line at weak; the register | Confirmed |
| The nine matter calls, `stop_work`, `answer_offer`, `cancel_task` | The default line at weak | Weak |
| `spawn_task`: a one-off task; a task with a `rule` | The default line at weak, a `rule` refused in a work that carries no person's authority | Weak, each |
| The look-ups, `list_tasks`, `note_reliance` | The default line at none | Anyone |
| `request_approval` | The default line at none; never itself asked about; the call it asks about checked as itself | No kind of its own: the call it asks about checked as its own kind; its card checked on privacy as a send (§2:4) |
| `run_approved` | Its ticket's call, checked for its tapper | No kind of its own: its ticket's call, checked at confirmed (§2:4) |
| `keep_private` | The default line at none | No row: retired (ADR-0414 §5:7) |
| Widening; vouching | Not built | Confirmed (ADR-0414 §10:2, §11:1) |
| `report_current_time`, never offered to a model | The default line at none | Anyone |

A deliberate repeat asks beside any row (§7:1), so every call it reaches today keeps asking on
it. Of the build's rules that ask,
the register, the policy's rules by risk and by reversibility and `remember` with *confirm* each
still ask on the first day for every call they ask for today; the disclosure floor's job passes to
the privacy check (§5:2), and the unknown-cost floor's to a starting row (§5:4). The one place
the first day asks less than today is §5:7's message to a household member, which in a work
carrying Unknown's voice asks today and does not under its starting row. `spawn_task` with a
`rule` passes its row at weak, but ADR-0340 §4:1 still refuses a rule for a task whose author is
not the person, so nothing refuses less there (§9). A message to an outside
contact asks more, since a known speaker at weak falls short where today they did not. An email's
row changes nothing on the first day: today it asks by the register and the policy. Today the
household is the owner alone, so a message to a household member is a message to the owner.
§5:7 to §5:9 answer ADR-0414 §10:13, which left which voices may send to this decision; §5:6's
last limb restates ADR-0413 §2:2.

### 6. Who may change what

> **Normative.** **Access**, whether a speaker may make a kind's calls at all, by a row naming
> them, the default row or Unknown's row, is the tool's holder's to decide: the holder adds and
> removes rows.

> **Normative.** A speaker's **own sureness**, the threshold in a row naming them, is that
> speaker's own to change; an entity's is its holder's.

> **Normative.** The one thing a speaker adjusts is the threshold in their own row.

> **Normative.** Access and a kind's audience are the holder's, and no speaker adjusts either.

> **Normative.** The default row and Unknown's row belong to no one speaker, so they are the
> holder's: the holder sets the default row's threshold and whether Unknown may, within §4:6.

> **Normative.** A row the holder adds for a speaker starts at the default row's threshold, or at
> weak where the kind has no default row; its threshold is then its speaker's to change (§6:2).

> **Normative.** For now, a row is added, changed or removed only by a hub command.

> **Normative.** No model adds, changes or removes a row, and a change to a row involves no
> confirmation request: a command is gated as built, by the device's command role and by no row
> (ADR-0376 §6:2, §6:5).

> **Normative.** For now, every tool is held by the hub.

> **Normative.** §6:9 is about who holds a tool's table, and leaves ADR-0414 §15:2 standing: what
> a model is shown about a tool tied to one person's account still carries that person's stamp.

> **Normative.** Whoever acts for the hub adds and removes its tables' rows, sets its default rows
> and Unknown's rows and writes its kinds' audiences; today that is the person who runs the hub.

> **Normative.** A kind's first values are what ships with the hub: its table's starting rows and
> its audience, held in the table and not in the tool's declaration.

> **Normative.** Handing a thing over, or sharing it, is the powers work (§13). Until then, whoever
> sets up a thing other than a tool holds it.

> **Normative.** Every change to a table is recorded, with who made it and when, and kept.

> **Normative.** A table can be listed, by the same commands that change it.

§6:1 and §6:2 are the owner's two powers: a holder decides whether a speaker may use a kind, and a
speaker how sure the hub must be that it is them, for what they may already use. A speaker can so
lower their own threshold on a tool they do not hold, down to weak; the holder's only lever is
access. The command's gate does not tell whose row a command changes, so whoever can run
commands can change any speaker's row (Consequences); today that is one person. Rows still name
people with every tool the hub's: a row "the owner at normal, nobody else"
is one the hub holds. §6:3 makes the two fixed grounds beside the table (§7:1) nothing a speaker
adjusts, so ADR-0414 §10a:6 stands. ADR-0414 §23 recorded §10a:6 as against the owner's lean
that "the authority sureness levels" be "user adjustable for every tool kind"; the review
session's reading, told to the owner, is that the lean was about authority levels, which §6:3
gives for every row, so §10a:6 no longer stands against it. Under §6:8 the card question, whether lowering one's own threshold
needs a yes, falls away.

### 7. Beside the table

> **Normative.** Exactly two grounds on which a call requires confirmed are not rows: a shortfall
> on privacy (ADR-0414 §10a:1), and a deliberate repeat that matches an effect whose outcome is
> unknown or not yet written (ADR-0321 §6:1).

> **Normative.** Neither ground of §7:1 is a threshold, and no one lowers either, for themselves or
> anyone else.

> **Normative.** The widening tool's tickets from the holders of the block it widens (ADR-0414
> §10:3) are that tool's own rule and no threshold: a speaker who lowers their own widening row
> is still asked, as a holder, wherever the widening needs a ticket of theirs.

§7:3 is why lowering the widening row changes little: widening takes a yes from every holder of
the block whose stamp lacks the new viewer, whatever the row says. For vouching the row is the
whole of it (ADR-0414 §11:1), and ADR-0414 §11:1's *shows the exact text* holds wherever a
confirmation request is asked. §7:3 is this decision's own, and departs from the review session's
reading of 2026-12-05 of the owner's widening sentence, "a person who lowers their own requirement
for this tool has chosen to be assumed without a card": were a lowered row to widen a block with no
card, a model could widen a private block and then send it with no tap, and ADR-0414 §10a:6, under
which nobody lowers the privacy confirmation for themselves, would mean nothing. It has not been
put to the owner in those words; they were shown only that widening's row is half of it.

### 8. The hub and entities

> **Normative.** The hub has no rows of its own: as a requester it may do what the default row lets
> any known speaker do, at its own sureness.

> **Normative.** The hub's voice stands at normal, as its stamp has it (ADR-0414 §3:6).

> **Normative.** The hub never confirms: no confirmation mechanism serves it (ADR-0413 §5:4), so a
> call of which the hub's voice falls short is not done where the hub is the only requester.

> **Normative.** An entity acts on the default row as any known speaker does, at its own sureness,
> which its holder sets.

> **Normative.** A row naming an entity is added by whoever acts for the hub (§6:11).

§8:1 is the decision ADR-0413 §6:16 waits on. Where the hub is not the requester its voice is
skipped (ADR-0413 §6:10, §6:11), and as a requester it is not (ADR-0413 §6:15). An entity's
sureness is meant in two senses, and the owner's "Yes" of 2026-12-04, to whoever holds an entity
setting its sureness, does not say which. In §8:4 it is the entity's **voice**, standing at the
sureness its connection stands at, weak or normal (ADR-0413 §2:5), which its holder sets: normal in
every example so far, the sense the owner was told with "Yes, as is", and the sense in which
holding one entity back is its holder setting it to weak, with no new rule. In §6:2's last limb it
is the **threshold** in a row naming the entity, also its holder's to change, a reading of this
decision's own: in that sense holding an entity back is raising its row. Either way an entity not
trusted that far is turned down by its holder. Only relayed text, Unknown's, is held back as
Unknown. An entity has its own stable
identity (ADR-0414 §3:5), and an outside contact is a person, with a stable identity (ADR-0366
§2:1), so rows name either (§4:13); the build gives neither an identity yet (§12).

### 9. What is parked, and what brings each back

> **Normative.** Looking narrower (ADR-0414 §8:3) and looking for a tool (ADR-0414 §15:3) are given
> no rows now; when either exists, it is a kind with rows like any other.

> **Normative.** No row reads whose thing a call changes: a row cannot say "only your own task" or
> "only a note you hold", and that is the powers work (ADR-0414 §14:2).

- **Looking narrower and looking for a tool** come back when a place is wider than something its
  person holds, or a tool exists that is not shown everywhere; their starting rows are chosen then.
- **"For now"** in §6:7 and §6:9 comes back when a second person is admitted or a tool is added by
  someone. For a tool someone adds, the owner's two sentences of 2026-12-04 stand: who fills in a
  table the first time is whoever a tool is connected to, through domains, to be gone over after
  audience; and the table, not the tool, holds the defaults, in a row for any known speaker (§14).
  A tool may then suggest values that become ordinary rows once its holder accepts them; that is
  this decision's own, a direction and no rule.
- **Whose thing a call changes** (§9:2) comes back with powers. The build's split of the task
  calls by whose authority a work carries (a work without it may not set a repeating task or
  cancel a task it did not set) is covered for its first half where the work holds Unknown's
  voice, which falls short on any kind Unknown may not call; elsewhere the row lets the call pass
  on permissions, and ADR-0340 §4:1 still refuses a rule for a task whose author is not the person
  (`TaskRefusal.ASSISTANTS_RULE` in `orchestration/task_manager.py`), so nothing refuses less
  there. Its second half waits on powers.
- **One tool with several holders, and a thing held by several people**, are set aside by §6:9.
- **A speaker's own row.** That a speaker may hold themselves above what Unknown may is the
  owner's (§4:7: "Its my choice to do that"). Open: whether the holder must be the one to make
  that row, the owner having said "creating the row or not isnt the power of the person"; whether
  the holder may make a row that holds a speaker to more than §6:6 starts it at, and if so whether
  that speaker may lower through it; and what becomes of a speaker's own threshold when the holder
  removes their row while the default row still lets them in. With every tool the hub's and one
  person acting for it, no case arises; each comes back when a second person is admitted.

### 10. The cases, as a person meets them

For the owner, whose own chat starts at {the owner, the common providers} and stands at normal.
"Today" is the build at `377934495` and, where the build has no such thing, the merged decisions,
ADR-0413 and ADR-0414 among them; "after" is the three decisions built. Every case also passes
the privacy check against its kind's audience (ADR-0414 §6:2), or asks as ADR-0414 §10a has it.

| Case | Today | After |
| --- | --- | --- |
| A reply into the owner's own chat | The reply line at none: anyone may | The reply kind starts open to anyone: the same |
| A text to oneself, the owner's work into the owner's own chat | The reply line's bar: anyone may | Open to anyone: the same |
| A text to a contact, from the owner's own chat | The default line at weak: the owner at normal passes; the send beyond the chat's privacy asks the owner's yes on a card (ADR-0396 §4:4) | The outside-contact kind at normal: the owner passes on authority; the contact is not among the chat's viewers, so the send requires confirmed and takes one card. After a web search, Unknown's voice falls short by speaker on the same one card; on a weak connection, the owner falls short by sureness, on the same one card |
| An email | The default line at normal; the register and the policy each make it ask, on a card | The email kind at confirmed: one confirmation request, one card where the privacy check is short as well |
| A web search, in a default chat and in a private one | The default line at none: runs unasked in both | Open to anyone: in a default chat the common providers are among its starting viewers and it runs unasked; in a private chat the provider is not, so it requires confirmed and takes one card (ADR-0414 §6:7) |
| A note after a web search | The page's voice is anyone's: the note falls short and asks the first card (ADR-0407 §3:4) | The note's kind at weak, Unknown may not: the page's voice falls short by speaker and asks one confirmation request; the note carries the page's stamp (ADR-0414 §5:2) |
| The owner raises their own threshold for web search to confirmed | Not possible: no member changes a default line (ADR-0376 §3:4), and a grant to the owner at a higher bar holds nothing back while the default line to anyone allows (ADR-0379 §2:3) | One hub command makes the owner's own row confirmed; each search the owner's voice is checked for takes one confirmation request; Unknown may still search, and no one else's row moves (§6:2, ADR-0413 §2:3) |
| A doorbell's notice into a household's shared chat, its holder having set it at normal and set it up as a standing rule's requester | Not built: an input no person sent carries its rule's author's authority; under ADR-0413 and ADR-0414, the doorbell is the requester, checked on what a grant to anyone gives it | The doorbell is a known speaker at normal on the default row (§8:4); the message to household members is open to anyone, so it goes on authority, and on privacy where the doorbell's viewers, which its holder sets, cover the chat's audience (ADR-0414 §3:4, §6:1) |

The last row reads a chat whose people are all household members as a message to household
members, the kind §3:6 sorts by the target's audience; that reading is this decision's own. It
needs the doorbell to exist as an entity, which the build does not have (§12).

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0021,
> ADR-0329, ADR-0364, ADR-0367, ADR-0376, ADR-0379, ADR-0380, ADR-0397, ADR-0413 and ADR-0414 and
> in a dated header note on each, and its amendment in a dated header note on ADR-0407, atomically
> with this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies. The replacements
> take effect on this ADR's ratification.

This decision is the permissions decision that ADR-0413 §2:3, §2:8, §6:16 and §12 and ADR-0414
§6:2, §10:13, §10a:6 and §22 leave to it. Replaced, narrowed or amended:

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0021 §5's disclosure floor, as ADR-0413 §3:5 left it | Retired: the privacy check on a kind's audience does its job | §5:2 |
| ADR-0021 §5's unknown-cost floor, as ADR-0413 §3:5 left it | No longer a rule: a kind of a tool with no cost entered starts at confirmed | §5:4 |
| ADR-0021 §5's rules by risk and by reversibility, as ADR-0413 §3:5 left them | Each kind they pick starts at confirmed, a row like any other | §5:1, §6:2 |
| ADR-0329 §5:2, as ADR-0413 §3:5 left it: a candidate marked *confirm* requires confirmed | A kind of its own, starting at confirmed, a row like any other | §5:3, §6:2 |
| ADR-0364 §7:5, as ADR-0413 §3:5 left it: the register, which calls require confirmed | Each kind it names starts at confirmed, a row like any other | §5:1, §6:2 |
| ADR-0367 §3:1, a grant: who, what on a thing, how, bar, conditions, who set it | A row: one speaker, the default or Unknown, for one kind, at one threshold, with no how, no thing and no condition; who made it is recorded | §3:2, §4:1, §4:11, §6:14 |
| ADR-0367 §3:2, a limit | Retired | §4:10 |
| ADR-0367 §3:3, a line's conditions | None | §4:11 |
| ADR-0367 §3:4, every later kind of line has a grant's or a limit's shape | A permission is a row | §4:1 |
| ADR-0367 §3:5, *or by a call a work makes on a person's authority that the check allows* | For now only by a hub command; no model changes a row | §6:7, §6:8 |
| ADR-0367 §4:2, *or that a limit covers* | Retired with limits; no row means may not | §4:4, §4:10 |
| ADR-0367 §4:3, §4:4: every tool declares a default grant, its bar set where the tool is declared and in presets | Every tool sorts its calls into kinds; each kind's first values ship in its table, not in the declaration | §3:1, §3:4, §6:12 |
| ADR-0367 §4:6's last sentence: the disclosure floor still sends a disclosing call a default grant allows to approval | Retired | §5:2 |
| ADR-0367 §5:2: a grant to a named person or group applies only where they are identified at weak or above; at none only grants to anyone | The speaker's own row, else the default row, else Unknown's; Unknown reads Unknown's row alone | §4:3 |
| ADR-0367 §6:2, in lines: a person makes lines about their own things | For now every table is the hub's; a speaker changes the threshold in their own row | §6:2, §6:9 |
| ADR-0367 §7:6, which line holds where lines conflict, a limit over a grant | A speaker's own row is read first; no limits | §4:3, §4:10 |
| ADR-0367 §7:7's last sentence; §7:11's second sentence, in its limits; §9:4, a shipped limit | Retired with limits | §4:10 |
| ADR-0367 §12:1, for a person in the household: messaging them in their own chat is a default grant to anyone at normal in their profile | A message to a household member starts open to anyone, in the hub's table for now | §5:7, §6:9 |
| ADR-0376 §2:1 to §2:7: a line's who, action, thing and condition, and what it covers | A row names a speaker by identity, the default or Unknown, for one kind; a kind in place of a capability and a thing; no condition; the hub reads as §4:3 gives | §3:1, §3:6, §4:3, §4:11, §4:13 |
| ADR-0376 §3:1 to §3:5: a tool's default grant, held by its declaration, changed or removed by no member; no default limit | A kind's default row and Unknown's row, in its table, set by whoever acts for the hub; no limits | §4:10, §6:5, §6:11, §6:12 |
| ADR-0379 §2, which line decides, and §3:1's *not done: a limit covers it* | The row the hub reads for each voice decides; limits retired | §4:3, §4:10 |
| ADR-0380 §4:1, §4:2: every declaration carries a default grant, and a test holds it so | Every declaration names its kinds, a catch-all among them; the test holds that | §3:1, §3:4 |
| ADR-0397 §6:1, §6:2: a reply line each kind of connection declares, a default line held by its kind | A reply is a kind of `send_text` whose starting rows let anyone, in the hub's table | §5:7, §6:12 |
| ADR-0407 §13's direction, rules over a call's parameters (amended; §13:1 untouched) | Answered: a tool's own kinds, never a condition over parameters | §3:1, §3:2 |
| ADR-0413 §2:8: limits stand until the permissions decision replaces them | Retired | §4:10 |
| ADR-0413 §3:5 and §3:6, in the register's, the policy's and *confirm*'s limbs: which calls require confirmed, which calls they pick unchanged | Each a kind's starting row at confirmed, which its speaker may change; the disclosure floor retired; the unknown-cost floor a starting row; the deliberate repeat stays a fixed ground | §5:1 to §5:5, §6:2, §7:1 |
| ADR-0413 §6:16's last limb: the hub's own calls stay an upkeep job's until a decision on the hub's permissions | The hub has no rows, and acts on the default row as any known speaker at normal, never confirming; an upkeep job's own calls stay as ADR-0368 §7:5 has them | §2:3, §8:1 to §8:3 |
| ADR-0414 §10:2's and §11:1's *requires confirmed* | Each kind starts at confirmed, a row like any other: a reading of the owner's "I thought the only thing adjustable is the sureness threshold, no?", told to them in so many words and not ruled; §11:1's *shows the exact text* stands wherever a confirmation request is asked; the widening tool's tickets from holders stand | §5:10, §6:2, §7:3 |

Read through and standing: ADR-0021 §2 and the rest of §5 as ADR-0413 left them; ADR-0321 §6:1,
a fixed ground (§7:1); ADR-0340 §4:1 and §9:1, a rule only for a task whose author is the
person; ADR-0350 §6:7 and ADR-0361 §6:7, a work's list of places (§5:15);
ADR-0361 §2:9, ADR-0364 §7:7 and ADR-0397 §5:4, a request never itself asked about (§2:4);
ADR-0364 §9:4; ADR-0366 §2:1, a contact a person with an identity; ADR-0367 §3:6 and §3:7 read
of rows, §4:1, §4:5, §5:1 read of a row's threshold, §6:1, §6:3 and §6:4, §7:1 to §7:5, §7:8 to
§7:10, §7:12, §9:1 to §9:3 read of rows, §10 and §11; ADR-0368 §3:7 and §7:5, an upkeep job's
own calls (§2:3); ADR-0376 §4 and §5 as the commands' shape until a build names its own, and §6
whole, the commands' gate (§6:8); ADR-0379 §3:2, §3:3 and §4 read of rows; ADR-0392 §3:3, which
reaches nothing once ADR-0367 §4:6's last sentence retires; ADR-0397 §6:3 to §6:8 read of the
reply kind; ADR-0407 §13:1; ADR-0413 §2:2, §2:3, §3:1 to §3:4, §3:5 and §3:6 in their other
limbs, §4, §5:4, §6:10, §6:11, §6:15; ADR-0414 §3:4, §3:5, §6:2, §6:12 to §6:14, §10:3, §10a,
§14:2 and §15:2.

Each built piece the permissions machinery holds, and what becomes of it:

| Built piece | Where | Becomes |
| --- | --- | --- |
| A line: grant or limit, who, one capability, a thing, how, a bar, a condition | `PermissionLine` in `core/types.py`, `permissions/lines.py` | Replaced by a row (§4) |
| Defaults held in each tool's code, which nobody changes | `default_grant` on each declaration (`DefaultGrant`) | Replaced: first values ship in each kind's table (§6:12) |
| A reply line per kind of connection | `reply_bar` on `ConnectionKind`, `orchestration/channel_kinds.py` | Replaced by the reply kind's rows (§5:7) |
| Limits | `orchestration/permission_check.py`, `orchestration/could_use.py` | Retired (§4:10) |
| The register of tools whose every call asks | `ALWAYS_NEEDS_APPROVAL` in `orchestration/approval_rules.py` | Replaced by starting rows at confirmed (§5:1) |
| The action policy's floors and its rules by risk and by reversibility | `permissions/policy.py` | Replaced: the disclosure floor retired, the unknown-cost floor and the rules starting rows (§5:1, §5:2, §5:4) |
| `remember` with *confirm* | `orchestration/authorizer.py` | Replaced by a kind of its own (§5:3) |
| The deliberate repeat | `orchestration/planning.py`, `orchestration/authorizer.py` | Kept, a fixed ground (§7:1) |
| The order of the check | `orchestration/permission_check.py` | Replaced by the read of §4:3 |
| The tool offer narrowed by authority | `orchestration/could_use.py` | Already replaced by ADR-0414 §15; nothing here |
| The four line commands, gated by the device's command role and by no line | `AssistantEngine` in `core/protocols.py`, `wire/routes.py`, `interfaces/cli.py` | Kept as the gate; what they make becomes rows (§6:7, §6:8) |
| The store of made lines | `permissions/lines.py` | Replaced by the store of tables, every change recorded (§6:14) |
| A task's and an approval's work's list of places | `orchestration/task_scheduler.py`, `orchestration/approvals.py` | Left as built (§5:15) |

### 12. What building it would need

Named so a build can be scoped, each read on `main` at `377934495`, and made by none of this
decision. Golden rule 5 makes each `core` change breaking. ADR-0413 §11's and ADR-0414 §20's
lists are not built either, and the stored shape changes once, for authority and privacy
together (§1:3).

Which of this decision's own parts need stamps on stored blocks, a reading that is this decision's
own: kinds, rows, the read order (§4:3), Unknown's row, the commands that change a row (§6:7) and
the mapping of the build's ways of asking (§5:1 to §5:6) need none; a kind's audience and the check
against it (§3:7, ADR-0414 §6:2), the ground of a shortfall on privacy (§7:1), and a row or a voice
for an entity that is not a person (§4:13, §8:4) need ADR-0414's stamps.

- **A table per kind in place of lines and defaults in code.** `PermissionLine` and its parts
  (`LineParts`: a kind of grant or limit, `who`, `action`, `thing`, `how`, `bar`, `condition`) in
  `core/types.py`, stored by `permissions/lines.py`, and `DefaultGrant` (`how`, `bar`) on
  `ToolDefinition.default_grant`, give way to a table per kind of rows and an audience, held by the
  hub, and a store that records every change (§6:14).
- **Each tool's code naming its kinds.** No tool names a kind today. Three already tell calls
  apart: `send_text` by where the text goes, `remember_fact` by its `confirm` argument
  (`CONFIRM_ARGUMENT` in `orchestration/remembering.py`), and `spawn_task` by its `rule` argument
  (`RULE_ARGUMENT`). Every declaration needs its kinds, a catch-all among them (§3:4), and the
  test ADR-0380 §4:2 made holds that instead.
- **Rows naming a speaker by identity.** A line's `who` is the owner's identity or anyone only
  (`LineWho`, ADR-0376 §2:1). A row names any person, an outside contact among them, or an entity,
  or is the default row or Unknown's.
- **The read and the check.** `orchestration/permission_check.py` decides by limit, then grants
  that allow, then grants that ask, then a shortfall, then no grant (ADR-0379 §2). §4:3 needs the
  speaker's own row, else the default row, else Unknown's, read for each voice; the register
  (`ALWAYS_NEEDS_APPROVAL`, read through `_needs_you_by_rule` in `orchestration/authorizer.py`),
  the policy's `_DISCLOSURE_FLOOR` and `_UNKNOWN_COST_FLOOR` and its `confirm_at_risk` and
  `confirm_at_reversibility` rules in `permissions/policy.py`, and the candidate's *confirm* leave
  the check, read instead as starting rows. Retiring the policy's outcomes changes a Protocol's
  meaning, as ADR-0413 §11 records.
- **The commands.** `permission_lines`, `make_grant`, `make_limit` and `remove_line` on
  `AssistantEngine` (`core/protocols.py`), served in `wire/routes.py` and run by `assistant
  permissions` in `interfaces/cli.py`, make and list lines. Commands that add and remove rows,
  change a row's threshold, set a default row and Unknown's row, write an audience and list a
  table replace them, gated as the four are (§6:8).
- **Identities for entities and contacts.** No type names an entity, and the build gives an
  outside contact no identity (ADR-0413 §11, ADR-0414 §20).

### 13. What this decision leaves to others

- **Powers:** who acts for the hub, beyond today's person who runs it (§6:11); handing a thing
  over or sharing it (§6:13); whose thing a call changes (§9:2); one tool with several holders.
- **Groups:** who is in the household (§3:6); a table held by several people.
- **Asking someone else:** a card there to protect a holder rather than the speaker; ADR-0367
  §6:3 and §11 stand until it is decided.
- **Spending limits.**
- **A tool someone adds**, how it is installed, connected to domains and given its first values
  (§9).
- **Conditions on a row** (§4:11), and the open points on a speaker's own row (§9).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 14. Whose each point is

The owner's words are verbatim, from the coordinator's records of the permissions walk of
2026-12-04 and of 2026-12-06, and the review session's record of 2026-12-05 and 2026-12-06 (UTC). A sentence of the
owner's that names a person is cited and its words are not reproduced.

| Point | The owner's words |
| --- | --- |
| One build of the three decisions, no milestone; ratified by the coordinator (§1:3, §1:6) | "do the one build, no milestone needed, can you ratify when the permissions is done and work overnight", 2026-12-06, to the coordinator, to "Switch the routine jobs off for now and build the whole design as one: 'Yes, one build', or 'Two stages instead'?", given before they had read this text |
| Permissions cover tool calls only; hub commands outside (§2:1, §2:2) | "Let's leave permissions to just tools.", 2026-12-04, said to the question whether hub commands were in |
| A tool sorts each call into one kind, its code deciding from the parameters; one table per kind; nothing combined; one kind per tool where it has one (§3:1 to §3:3) | "Looks good.", 2026-12-04, to the rule as put; and "I like the few named facts per tool, defined by the tool.", the same day, as the answer to rules over a call's parameters |
| Who writes a kind's audience (§3:7) | "The holder of the tool with the power writes it, same as the authority right?", 2026-12-06, asked of a tool kind's audience |
| The read order: own row, else the default, else Unknown's (§4:3) | Two sentences of the owner's and one merged clause, put together by the two sessions: "Maybe the tool shouldnt define these defaults then, the table does with a any know speaker row?", 2026-12-04; "people can still lower/raise sureness even if theres a unknown row right. So I could still have a row that requires a card always for web search even though an unknown doesnt, right? Its my choice to do that", 2026-12-04; and Unknown the bottom, ADR-0413 §2:3 |
| Only a speaker's own row holds them to more (§4:7) | "Its my choice to do that", in the sentence above; the default row never stricter than Unknown's (§4:6) is the coordinator's derivation from ADR-0413 §2:3 |
| An entity a known speaker (§4:8) | "yes right, does that work?", 2026-12-05, in the scenario test, to an entity as a known speaker |
| No "never" (§4:9) | "No, no never, when did I say that?", 2026-12-04, when "never" was put as one more requirement |
| No limits (§4:10) | "Btw limits don't make sense because unknown has to be the bottom", 2026-12-04 |
| No condition on a row (§4:11) | "leave out until needed.", 2026-12-04, to a row's conditions: the connection a request came by, time windows, end dates |
| A named speaker above or below the default (§4:12) | "also a named speaker can be above or below than the for a known speaker, right?", 2026-12-04 |
| Where the build's ways of asking go (§5:1 to §5:5) | "Yes", 2026-12-06, to "Do the old 'ask' rules become rows at confirmed, with only a privacy shortfall and a risky repeat staying fixed?", the mapping put to them as a table in the sessions' wording |
| The starting rows for sending (§5:7 to §5:9) | "yes", 2026-12-06, to "Do these starting rows for sending look right?", after asking what a starting row is; their direction for it, 2026-12-05: "What if specific kinds of sends are open to unknown, so people in family, or I allow the assistant to text me when ever, not every contact I have being open to unknown. Does that work?" |
| Widening and vouching start at confirmed (§5:10) | Through ADR-0414 §10:2 and §11:1, whose §23 gives the owner's words: for widening, "I guess it can be 1 kind, at confirmed, to a ticket says whether the request can even go, then if it needs to request to you, then it just assumes it. Does that work?", 2026-12-05; for vouching, words that name a person, not reproduced. That vouching is one kind, and Unknown may not for either, are this decision's own |
| Access the holder's, own sureness the speaker's (§6:1, §6:2) | "I think creating the row or not isnt the power of the person, but changing the sureness column is, does that make senes, they dont control if they an use it, they control how sure it needs to be to use it for them", 2026-12-04; then "Looks good" to the two powers as put |
| An entity's sureness its holder's (§6:2's last limb, §8:4) | "Yes", 2026-12-04, to "whoever holds an entity sets its sureness", which does not say in which sense (§8's note) |
| The one thing adjustable (§6:3) | "I thought the only thing adjustable is the sureness threshold, no?", 2026-12-06, to "Are all rows adjustable, with a privacy shortfall and a risky repeat staying fixed?" |
| The owner's lean, not a ruling (§6's note) | "Im still leaning for the strict check to keep the rule consistent, and for the authority sureness levels to be user adjustable for every tool kind", 2026-12-06 |
| For now, a threshold changed only by a command (§6:7) | "changing the sureness should be for now only via a command, that makes it simple right?", 2026-12-06, to whether lowering one's own threshold should need a card while raising it takes effect at once |
| For now, every tool the hub's (§6:9) | "Lets just say for now that all tools are the hubs, is that the simplest?", 2026-12-06, which replaced the same day's narrower "For now, lets say the core tools that exist are all owned by the hub, does that work?" |
| Handing over is the powers work (§6:13) | "yes hand it over to the powers work", 2026-12-06, to the pick put: whoever sets a thing up holds it, and handing over and sharing is the powers work |
| Two fixed grounds (§7:1) | The "Yes" of §5's row, whose question named exactly these two as staying fixed |
| The hub's permissions (§8:1, §8:3) | "Yes", 2026-12-06, to "Does the hub get no rows of its own, acting as any known speaker would?", put with: it may do what the default row lets any known speaker do; it can never confirm; where it is not the requester its voice is trusted and skipped |
| An entity on the default row (§8:4) | "Yes, as is", 2026-12-06, to "May an entity's own words do whatever any known speaker may do at normal: yes, as is, or hold entities lower?", told with it that whoever holds an entity sets its sureness, so holding one back is setting it to weak |
| An entity's own identity (§4:13) | "yes", 2026-12-04, to "Do you agree that an entity gets its own identity, like a person?" |
| An outside contact a person with an identity (§4:13) | The owner's words of 2026-12-06, not reproduced because they name a person |
| Looking narrower and for a tool parked (§9:1) | "do we have to build these tools now, There isnt really anywhere to look right?", 2026-12-06, to whether they should start at normal |
| A tool someone adds (§9) | "Tools will have to be connected to domains somehow, so I think thats who fills it in, well go over it more when audience is done", 2026-12-04, to who fills in a table the first time; and the 2026-12-04 sentence quoted for §4:3 |

**This decision's own, not an owner ruling:** §2:2's "stays gated as built"; §2:3, upkeep outside
because it makes no tool call a model makes, the coordinator's inference; §2:4, a request and a
ticket's run with no kind of their own, from ADR-0361 §2:9; §3:1's last limb, "and from the facts
§3:6 names"; §3:4 and §3:5, a catch-all kind and a kind with no rows, the sessions'; §3:6, a kind
sorted by facts the hub looks up about its named target, its audience and whether an input came
from it, from the owner's §5:7 ruling, ADR-0414 §6:13 and ADR-0397 §6:3; §4:6's derivation, the
coordinator's; §4:13's naming of rows by identity, the sessions'; the wording of the mapping in
§5:1 to §5:5, the sessions', which the owner said yes to; §5:6's wording, of which none becoming
Unknown may and strong having no place restate ADR-0413 §2:2; in §5:10, vouching being one kind,
and Unknown may not for widening and for vouching; §5:11 to §5:15, every other kind as built, the
two task kinds, a catch-all with no rows, `keep_private` with none and what stays as built, the
sessions'; §6:2's last limb read as the threshold in a row naming an entity (§8's note); §6:4,
access and an audience not a speaker's, the review session's reading of the owner's §6:3, told to
them; §6:5, the default row and Unknown's row the holder's, the coordinator's note of 2026-12-04,
unruled; §6:6, a holder's row starting at the default's, this decision's, unruled; in §6:7, a row
also added or removed only by a command, the owner having spoken of changing the sureness; §6:8,
no model and no card, and the gate as built, which the review session's record writes as following
("So ...") once it had answered the owner's §6:7 question yes; §6:10 and §6:11, what "every tool
the hub's" gives, the review session's readings, told to the owner; §6:12's "a kind's first values
are what ships", the review session's reading, which the record does not show was told to the
owner, its "held in the table and not in the tool's declaration" being the owner's sentence
quoted for §4:3; §6:13's last sentence, whoever sets up a thing holding it, a reading of the
owner's answer there; §6:14 and §6:15, every change recorded and a table listed, the sessions';
§7:2, neither ground a threshold, the review session's reading of the owner's §6:3, told to them;
§7:3, the widening tool's tickets, which departs from the review session's reading of 2026-12-05
and was not put to the owner in its own words (§7's note); §8:2, the hub's voice at normal, from
ADR-0414 §3:6's stamp; §8:5, an entity's row added for the hub, the sessions'; §9:1's "when either
exists, it is a kind with rows like any other", the review session's; §9:2 and §9's notes on whose
thing, the task split, several holders and a speaker's own row, and a tool's suggested values, the
sessions'; the reading of widening and vouching rows as rows a speaker may change (§11's row on
ADR-0414), from the owner's §6:3, the review session's, told to the owner in so many words, "the
widening and vouching thresholds are rows, so a speaker may change their own", and not ruled; the
reading that the owner's lean was about authority levels (§6's note), the review session's, told
to them; and, as this decision's: the cases (§10) and their reading of a household's shared chat;
§12's passage on which parts need stamps; every clause §11 names and what it reads as standing;
§12; §13's list; the consequence of a lowered vouching row; and every wording.

**Shown to the owner on 2026-12-06 and not ruled:** where §5:7 and §5:8 differ from the build;
that widening's row is only half of it, §7:3's ground, §7:3 itself not being put in its own words;
§5:15's reading that a task keeps its own list of places; and the two points for when a
second person is admitted that Consequences states.

## Consequences

- One shape for every permission: a row, one speaker's least sureness for one kind, in a table
  that also states the kind's audience. A tool's own code sorts each call into a kind, so no rule
  reads a call's parameters.
- The hub reads a speaker's own row, else the default row, else Unknown's. No limits and no
  "never": nobody else can hold a speaker below what Unknown may, and a speaker may hold
  themselves to more.
- The register, the policy's rules by risk and by reversibility and `remember` with *confirm*
  become starting rows at confirmed, and each still asks on the first day for every call it asks
  for today; the disclosure floor retires, its job passing to the privacy check; the unknown-cost
  floor becomes a starting row; and two grounds stay fixed, a shortfall on privacy and a
  deliberate repeat. The one place the first day asks less than today is a message to a household
  member in a work carrying Unknown's voice (§5's note).
- From a place that already includes them, a page that fools a model can get a message sent to the
  person or a household member with no card. It cannot reach an outside contact that way, and the
  privacy check still applies.
- Lowering the email row changes little: an email to an outside address is short on privacy almost
  every time, and that ground is fixed.
- Lowering the row for remembering with *confirm* tells the hub not to ask even when the model is
  unsure.
- A speaker can lower their own threshold on a tool they do not hold, down to weak; the holder's
  only lever is access. Where a card is there to protect the holder, it is asking someone else.
- An entity's own words carry what the default row gives any known speaker at the entity's
  sureness, which its holder sets and which is normal in every example so far; only relayed text,
  Unknown's, is held back. An entity not trusted that far is turned down by its holder.
- The hub as a requester does what any known speaker may at normal and never confirms.
- For now every table is the hub's and changes only by a hub command, run by the person who runs
  the hub.
- Harder: every tool's declaration, the line store, the check's order, the register, the policy
  and the commands change when this is built (§12).

This decision's own, and not shown to the owner:

- A speaker who lowers their own vouching row lets a model vouch on their voice with no card
  wherever every voice in the score passes its row. Text that holds Unknown's voice still asks,
  since Unknown may not vouch (§5:10), so taking Unknown's voice out always shows a card; a trusted
  entity's voice, which authority skips (ADR-0413 §6:4), can be vouched out with no card where the
  vouching row is lowered. Lowered
  to weak, words heard at weak could be vouched up with no card, which is why the row starts at
  confirmed.

Shown to the owner on 2026-12-06 as for when a second person is admitted, nothing to decide now,
and not ruled:

- With limits retired and a threshold its speaker's own, keeping one known speaker, a child say,
  from what the default row gives everyone means dropping the default row for that kind and naming
  everyone else.
- A command is gated by the device's command role and by no row, so whoever can run commands can
  change any speaker's row; today that is the same person.

**Revisit** when a second person is admitted, when a tool is added by someone, when the powers,
groups and asking-someone-else decisions land, when looking narrower or looking for a tool is
built, and if the owner rules any point §14 lists as this decision's own otherwise.

## Alternatives considered

- **One place, everything a line.** The coordinator's first pick: defaults as ordinary lines the
  owner can change, the ways of asking as lines at confirmed, and rules over a call's values as
  part of a line's *what*. Not taken as put: kinds in place of conditions over values (§3), and
  rows in place of lines (§4).
- **Rules over a call's parameters** (ADR-0407 §13's direction). Set aside by the owner for a few
  named facts per tool, defined by the tool (§3).
- **A default the tool defines for each kind, replaced per kind by the household.** Set aside by
  the owner: the table holds the default, in a row for any known speaker (§4:3).
- **"Never" as one more requirement, and limits.** Ruled out by the owner (§4:9, §4:10).
- **Conditions on a row,** the connection a request came by, a time window, an end date. Left out
  by the owner until needed (§4:11).
- **The holder setting every row, a speaker's own threshold included.** The coordinator's earlier
  answer; replaced by the owner's two powers (§6:1, §6:2).
- **A card to lower one's own threshold, raising it at once.** Fallen away: for now a row changes
  only by a command (§6:7).
- **The unknown-cost floor as a third fixed ground.** Not taken: a tool with no cost entered starts
  at confirmed, a row like any other (§5:4).
- **Entities held lower, starting at weak.** Put to the owner and not taken: an entity is a known
  speaker, and its holder turns it down where it is not trusted (§8:4).
- **A row's first values supplied by each tool.** For now the tables' first values are what ships
  with the hub (§6:12); a tool's suggested values are a direction for a tool someone adds (§9).
