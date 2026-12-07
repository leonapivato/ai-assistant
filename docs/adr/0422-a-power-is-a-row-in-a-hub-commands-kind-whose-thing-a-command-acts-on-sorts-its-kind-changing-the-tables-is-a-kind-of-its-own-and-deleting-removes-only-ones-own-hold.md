# 422. A power is a row in a hub command's kind, whose thing a command acts on sorts its kind, changing the tables is a kind of its own, and deleting removes only one's own hold

- Status: Partially superseded by ADR-0426 (§3:2 and §8:3: no command has a catch-all kind; §7:7 and §7:8: no row lapses; §9:1, §9:3, §9:4, §9:6 and §9:8 to §9:10: no deleting for now, anyone who may see a record removing themselves as a viewer of it, a remover who is a speaker staying a holder; and §11's rows that re-read three earlier decisions for a lapse or for a withdrawn speaker, as the dated note below names them)
- Date: 2026-12-06
- Scope: the owner's powers design, settled in a design walk with the coordinator on 2026-12-06,
  the mirror for hub commands of ADR-0415's permissions for tool calls. It states its status and
  scope (§1), what a power is (§2), kinds, rows and tables (§3), whose thing a tool call changes
  (§4), entities (§5), changing the tables and the floor (§6), giving rows and managed people
  (§7), the starting rows (§8) and records and places (§9); then the cases a person meets (§10),
  every clause it amends (§11), what building it would need (§12), what it leaves (§13) and whose
  each point is (§14).
- Authorization: the owner's words of 2026-12-06 (UTC), and one ruling of 2026-11-22, quoted
  verbatim in §14 from the coordinator's record of the powers walk. §14 marks every point that is
  **this decision's own, not an owner ruling**. The coordinator assigned 0422. It stands
  `Proposed` until the coordinator has read it against those records.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code. It
  decides what admits a request to `AssistantEngine`'s commands in place of the device's command
  role (§3, §6), a fact a tool's code sorts a call by (§4), and what a record's holders, a holder's
  slice and every sight are once a speaker withdraws from a record (§9), so it takes the
  adversarial and the architecture review. Building it is a breaking change under golden rule 5, through the changes
  §12 names.
- **Partially supersedes** ADR-0292 (§12:5's *on a device that may send commands*, as what admits a
  command), ADR-0295 (§1:4, as what admits a stop), ADR-0296 (§2:1's command role, §2:2, and §2:4 as
  it reaches a command, as what admits one), ADR-0298 (§5:1's table, in the command role three of
  its rows require, and §5:6's command-role limb), ADR-0302 (§9:1, as what admits a request),
  ADR-0367 (§7:1, §7:2 and §7:4's bar limb), ADR-0373 (§4:2 to §4:5, as what admits a request and
  who makes it), ADR-0376 (§6:2 to §6:5, as ADR-0415 and ADR-0418 read them of rows: the gate and
  the maker), ADR-0377 (§6:1, as what admits a stop), ADR-0385 (§7:2 and §7:3, as what admits a
  request and who makes it), ADR-0393 (§3:7's *owner's acts*, as who makes them), ADR-0414 (§2:3's
  last sentence, §8:1, §10:3 and §14:1, each in the addition alone: a speaker withdrawn from a
  record by deleting), ADR-0415 (§2:2's and §6:8's gate, §3:6 in the addition alone, and §6:11),
  ADR-0417 (§4:10's *which are its holders*, §7:1 and §7:5, each in the addition alone: a speaker
  withdrawn from a record by deleting), ADR-0418 (§4:5 in the addition alone, §9:3's *the owner's
  identity*, and §9:4) and ADR-0420 (§3:9's, §8:1's, §8:8's and §8:12's gate and maker, and §9:1's
  maker and sureness), each in the scope §11 gives.
- Partially superseded: 2026-12-07 by [ADR-0426](0426-nothing-lapses-a-command-has-no-catch-all-kind-and-in-place-of-deleting-a-person-removes-themselves-as-a-viewer.md) — §7:7 and §7:8, with the sentences of §7's note that serve them: no row lapses because its giver stops holding a row or is removed; a row stands on its own and records who gave it, and whoever removes a row naming a person, or removes a person, is shown every row that person gave and may remove any of them in the same step, where a row they hold lets them (ADR-0426 §2). §3:2 and §8:3, with §8's note's catch-all sentence: no command has a catch-all kind; a request its command's code cannot sort, or sorts into a kind the command does not name, is a broken request, refused as bad input before any table is read, and a command with one kind keeps it with ordinary rows (ADR-0426 §3). §9:1, §9:3, §9:4, §9:6 and §9:8 to §9:10: there is no deleting for now; anyone who may see a record may remove themselves as a viewer of it, the stored record listing them and nothing else about it changing; a remover may not see the record in any sight or export, and no widening may ask them; a remover who is a speaker of the record stays a holder of it, the record in their slice; a record nobody may see stays stored and is shown to no one; no act withdraws a holder, Unknown or the hub; and what a tool call that deletes does is left to a later decision (ADR-0426 §4). §9:2, §9:5, §9:7 and §9:11 to §9:15 stand, read of a person who removed themselves as a viewer. §11's rows on ADR-0367 §7:4, ADR-0414 and ADR-0417 read as ADR-0426 §6 gives. Every other clause stands. This replacement takes effect on ratification of ADR-0426. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0415 made a permission a row in the table of a kind of tool call, and left hub commands
outside it: "A hub command a person runs is outside permissions, and stays gated as built, by the
device's command role" (ADR-0415 §2:2). It left to "the powers work" who acts for the hub beyond
the person who runs it (§6:11), handing a thing over or sharing it (§6:13), whose thing a call
changes (§9:2) and one tool with several holders (§13). ADR-0414 left to "the powers decision"
deleting and exporting, which only a holder can have (§14:2), who holds a place and may change its
starting viewers (§7:5), and how a power is given (§22). ADR-0417 left it who may export and delete
a slice and a record Unknown holds (§7:6, §15), and ADR-0418 who acts for the hub and who may run
the row commands (§15).

As built, every command and query on the hub's surface is admitted by one role of the device it
comes from, the role of source of commands and queries (ADR-0296 §2, ADR-0298 §5:1, §5:6), and by
nothing about who is using that device. ADR-0367 §7 decided, before rows, that each power is its
own grant scoped to one group or one thing, handed on in part, never beyond what the giver holds.

On 2026-12-06 the owner walked powers with the coordinator, designing on what the build of
ADR-0413 to ADR-0418 gives rather than on the running hub. This decision states the result in the
corpus's clauses and names every merged clause it changes. It builds nothing.

**Words.** ADR-0413's to ADR-0418's words stand: voice, speaker, sureness (weak, normal,
confirmed), Unknown, requester, activation, confirmation request, stamp, viewers, holder, slice,
entity, kind, row, default row, table and threshold. New here:

- A **command** is an act a person or an entity makes on the hub directly, with no model (§2:1).
- A **power** is a row in the table of a kind of command (§2:3).
- The **top power** is the kind of command that changes the tables of the kinds of command (§6:1).
- A kind is **over one's own things** or **over anything else** by §3:6's sort.

How ADR-0367 §7's words map: a power that was "its own grant, scoped to one group or one thing"
is a row on a kind of command, the sort of §3:6 standing in for the thing; a **line** is a row, as
ADR-0415 already reads it; **handing a power on** is adding a row naming another, which only a row
on the top power lets anyone do (§6:3); the power "to set lines" is a row on a kind that changes a
permission table (§6:9); and the power "to add and remove people", to link and to admit, is a row
on a kind over anything else, under the floor (§6:8).

A bare section reference, such as §3:2, is to this decision. Examples name the owner, a second
person, a child, a backup job and a home-automation box.

## Decision

We will make a power a row in the table of a kind of hub command, read as a tool kind's row is
read; give a command the one voice its device or connection establishes; sort a kind, of a command
and of a tool call alike, by whose thing it acts on; let Unknown hold no power and treat entities as
people; make changing the tables a kind of its own, the owner's at the start and never below
normal, beside the kinds that link and admit; start every kind over one's own things open to any
known speaker and every other with the owner alone; and make deleting remove the caller's own hold
and erase nothing.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** Nothing is built from this decision until a build is agreed with the owner under
> the coordinator's planning, and nothing in it changes what the running hub reads, shows, offers,
> allows, asks, sends or writes before that build is deployed.

> **Normative.** The one build of ADR-0413 to ADR-0418 and ADR-0420 lands ADR-0418 §9 and
> ADR-0420's commands as written, admitted by the device's command role and their records stamped
> as ADR-0420 §9:1 has it; a build of this decision replaces that gate with §3's, and that stamp
> as §11 gives.

> **Normative.** This decision wipes, migrates and re-labels no stored record, line or row.

> **Normative.** This decision admits no person, adds no managed person, gives no entity an
> identity, and adds, changes or removes no row: each is a later act or a later build.

> **Normative.** This decision lists no command, creates none and says how none is made; a
> command it names is an example.

§1:3 is so that this decision's ratification does not reach a lane of the one build in flight:
the build is designed on ADR-0418 as merged, and this decision on what that build gives.

### 2. What a power is

> **Normative.** A **command** is an act a person or an entity makes on the hub directly, with no
> model; an input that starts an activation is no command.

> **Normative.** No model runs a command: what a model does is a tool call, under permissions
> (ADR-0415 §2:1), and no command is one.

> **Normative.** A **power** is a row in the table of a kind of command: powers say who may make
> which commands, and how sure the hub must be, as permissions say it for the tool calls a model
> makes.

> **Normative.** A command has one voice: the speaker its device or connection establishes, at the
> sureness that device or connection stands at, or Unknown where it establishes none.

§2:3 is the owner's: "powers are about who can do which hub commands and how. Honestly similar to
permissions say who's activation can do which hub tools and how." §2:2 keeps the two tables from
overlapping: what a model does is in a tool kind's table, what a person does directly in a command
kind's, and ADR-0376 §6:1, that no tool, model, task or upkeep calls a command, stands. Under §2:4
no score of several voices arises, since a command carries no text a model wrote and no activation
holds it; which speaker and sureness a device or connection establishes is as built (ADR-0413 §2:5,
§6:1, ADR-0414 §7:1), and what links a device is device roles'
([#3801](https://github.com/leonapivato/ai-assistant/issues/3801)).

A query, a request in ADR-0298 §5:1's command-or-query row that only reads, is a command under
§2:1, as §11 reads that whole row: it is a direct act on the hub with no model, and ADR-0292 §1:3
and ADR-0350 §10:1 already class commands and queries together. What a device reads by that
table's other rows, a conversation by its ends, many conversations and the notification poll, is
no command, and those rows stand as built (§11). That reading is this decision's own.

### 3. Kinds, rows and tables

> **Normative.** A command sorts every request into exactly one named kind, its own code deciding
> which from the request's arguments and the facts §3:6 names.

> **Normative.** Every command has a catch-all kind, into which its code puts a request it cannot
> sort; a command with one kind has its catch-all alone.

> **Normative.** A kind of command's table holds at most one row naming each speaker and at most
> one default row, each a least sureness, and the hub reads a speaker's own row, else the default
> row (ADR-0415 §4:1 to §4:3, §4:12, §4:13).

> **Normative.** Unknown has no row in any kind of command's table.

> **Normative.** A speaker for whom the hub reads no row on a kind of command may not make that
> kind's commands, save as §3:11 gives.

> **Normative.** A kind may be sorted by whose thing the command acts on: the speaker's own, where
> the speaker holds it, or where it is held by a person the speaker manages whose stated powers for
> that person name the act (§7:4); or anything else, another's thing, the hub's, or no one thing.

> **Normative.** An Unknown hold counts, for §3:6, as held by whoever may see the thing (ADR-0414
> §3:2).

> **Normative.** No row reads whose thing a command acts on: holding a thing is a fact the hub
> looks up to sort a kind, and is no check of its own.

> **Normative.** A row on a kind of command holds weak or normal.

> **Normative.** A request whose voice is short of the row the hub reads for it, by sureness or by
> speaker, is refused, saying why, and no one is asked, save as §3:11 gives.

> **Normative.** A request the hub's own machine makes, on the local socket with no `acting_for`
> or from inside the hub's own process, passes outside every row of every kind of command, as it
> passes every check ADR-0298 §5 lists (ADR-0298 §3:2).

§3:1 to §3:5 are kinds and rows as ADR-0415 §3 and §4 make them for a tool, put to the owner as
"Commands sort into kinds, with rows, exactly as tools do. A row names a person and the least
sureness. No row means no. The device's command role (#3801) retires into this." The owner never
objected to it through three further messages, and their later answers build on it; it is not
ruled (§14). A row keeps its sureness, which the owner allowed ("I guess it doesnt hurt to have
it?"), for the reason ADR-0414 §7's note gives: "a locked phone is sure it is the owner and only the
owner sees it; a kitchen tablet is unsure who types and anyone in the room sees it". A row is what
tells the two apart where the command role could not, which is why the role retires (§11).

§3:6 and §3:8 are the owner's answer to "your own or someone else's" (§14): a row cannot say "only
your own task", so a request on one's own thing and one on someone else's are two kinds with
different rows, as ADR-0415 §3:6 already lets a kind be sorted by a fact the hub looks up about its
target. Holders stay as plain facts. A request whose thing has several holders, the speaker among
them, is over the speaker's own things, save an erase (§9:14).

§3:9 and §3:10 are this decision's own. Whether a command short of its row can be confirmed, and
how, is left to a later decision (§13); until then none can, so a row at confirmed would refuse
every request, which is the "never" ADR-0415 §4:9 rules out of rows. The voice of a command is never
confirmed (ADR-0413 §2:5), so §3:10 refuses exactly the voices a row's threshold is above and the
speakers no row names.

§3:11 is the coordinator's ruling of 2026-12-06 on this decision's fifth review, and this
decision's own: ADR-0298 §3:2 stands as built, as a stated exception and not a supersession. It
gives the hub's own machine, "as the requesting device of a request on the local socket with no
`acting_for`, or of a caller inside the hub's own process", that "it passes every check §5 lists,
every end of every conversation included". Whoever can use the hub's own machine is the person who
runs it, nothing the owner said removes that door, and it is a second thing, beside the owner's row
on the top power (§6:6), that keeps the tables from ever being locked. Which speaker and sureness
the hub's own machine establishes, and what a device is and which roles it holds, are device
roles' (§13).

### 4. Whose thing a tool call changes

> **Normative.** A tool's kinds may be sorted, beside the facts ADR-0415 §3:6 names, by whose thing
> its call changes or removes: the requesters' own, where every requester holds it, an Unknown
> hold counting as §3:7 gives, or anything else.

> **Normative.** `cancel_task`'s calls are sorted so, and any other tool whose call changes or
> removes a thing someone holds may sort its calls so.

> **Normative.** A tool call is sorted so once, by the activation's requesters, and every voice of
> the score is checked against that one kind's table as ADR-0418 §6:2 checks it.

> **Normative.** Of a tool's kinds sorted so, the kind over the requesters' own things starts with
> the rows the tool's undivided kind starts with under ADR-0415 §5 and ADR-0418 §3, and the other
> with no rows.

§4:1 is the owner's yes to using "the same answer for the tool calls permissions left open (cancel
a task, delete a note)" (§14), and answers ADR-0415 §9:2 for tool calls: a row still reads no
target, and the kind does. §4:3 and §4:4 are this decision's own. Sorting by the requesters, rather
than by each voice, keeps ADR-0418's check whole: one call has one kind, and each voice is read
against that kind's table as before. So a web page's text in the owner's activation asking to cancel
the owner's task is the own kind: the owner meets its row and the page's voice, Unknown's, falls
short as on any other kind. ADR-0415 §9's note left the build's second half of the task split,
cancelling a task the work did not set, to powers: it is §4:2's other kind, starting with no rows.

### 5. Entities

> **Normative.** A row names a person or an entity alike, and the hub reads an entity's rows as it
> reads a person's.

> **Normative.** The threshold in a row naming an entity is its holder's to set (ADR-0415 §6:2).

> **Normative.** Where a later decision lets a command short of its row be confirmed, an entity
> confirms one only where a confirmation mechanism serves it (ADR-0413 §5:4).

§5:1 is the owner's: entities "the same as users unless there is a real reason not to". §5:2 and
§5:3 are the two differences permissions already keeps, applied here by this decision and put to the
owner as the real reasons, not objected to.

### 6. Changing the tables, and the floor

> **Normative.** Changing the tables of the kinds of command is itself a kind of command, the
> **top power**, with its own rows.

> **Normative.** A row on any kind other than the top power lets its speaker make that kind's
> commands, and give no one a row on a kind of command.

> **Normative.** Whoever holds a row on the top power decides whether a speaker has a row on a kind
> of command: they add and remove rows naming speakers, and set each kind's default row.

> **Normative.** The threshold in a row naming a speaker is that speaker's own to set, an entity's
> its holder's (§5:2), and no one else's.

> **Normative.** A row the top power adds starts at the kind's default row's threshold, or at
> normal where the kind has no default row.

> **Normative.** The owner's row on the top power is never removed.

> **Normative.** No one but the owner adds, changes or removes a row naming the owner.

> **Normative.** The floor: every row on a kind of command that changes a table, links an account
> or admits a person holds normal, whoever lowers their own sureness.

> **Normative.** Adding or removing a row in a permission table, setting a threshold in one,
> setting a tool kind's default row or Unknown's row, and writing a kind's audience are kinds of
> command with rows like any other.

> **Normative.** Every change to a kind of command's table is recorded, with who made it and when,
> and kept, and a table is listed by a command of a kind of its own.

§6:1 and §6:2 are the owner's "yes" to the top power as put to them (§14): giving someone a row on
some other kind does not let them give it onward; only a row on this kind does. §6:8 is the owner's
ruling of 2026-11-22, which no merged decision records, that changing grants, linking and admitting
are normal and never lowerable to weak, confirmed to stand on 2026-12-06. With §3:9 a row under the
floor holds normal exactly. That setting one's own threshold, on a tool kind or a kind of command,
is itself a kind that changes a table is this decision's reading of "the kinds that change who may
do what", the stricter of the two; so a lowered sureness is always set from a normal device.

§6:3 and §6:4 are ADR-0415 §6:1 and §6:2 mirrored, put to the owner and not objected to: whoever
holds the top power decides access, and a speaker how sure the hub must be that it is them. §6:5
mirrors ADR-0415 §6:6. §6:6 and §6:7 are this decision's own and restate ADR-0365 §4:2 and
ADR-0367 §7:8: the owner may admit, limit and remove a person, and no power handed on reaches the
owner's own rows; they also keep the tables from being locked, since the owner always holds the
top power at normal; §3:11 keeps them unlocked too, the hub's own machine passing outside every
row. §6:9 answers ADR-0415 §6:7, §6:8 and §6:11: a row in a permission table still
changes only by a hub command, and whoever holds a row on that kind of command is who acts for the
hub. §6:10 is ADR-0415 §6:14 and §6:15 for command tables.

### 7. Giving rows, and managed people

> **Normative.** Nobody gives more than they hold: a row naming another is added only on a kind on
> which the hub reads a row for whoever adds it.

> **Normative.** The owner sees every row of every table, and may remove any row given over the
> hub's things.

> **Normative.** Removing a person ends every row naming them.

> **Normative.** A manager's stated powers are no rows: they stay on the managed person's record,
> per person, named when that person is added and changed and shown to them as ADR-0367 §8 has it,
> and §3:6 reads them.

> **Normative.** No row lets its speaker act through, or read, another independent person's
> accounts or records without that person's grant (ADR-0365 §4:2, ADR-0367 §6:3, §7:7), and a row
> on a kind over anything else reaches only what that leaves.

> **Normative.** A row naming a speaker records who gave it: a starting row the hub writes
> (ADR-0418 §3:2) has no giver, and a row its speaker remakes at a new threshold keeps the giver of
> the row it replaces.

> **Normative.** A row lapses as far as its giver stops holding the kind that let them give it:
> where the hub no longer reads a row on that kind for its giver, the row lapses.

> **Normative.** A row lapses when its giver is removed.

§7:1 to §7:3 and §7:6 to §7:8 restate ADR-0367 §7:4, §7:5 and §7:11 in rows, as the coordinator
put them and, for the lapse, as the coordinator ruled on 2026-12-06 on this decision's second
review: the lapse is merged, ADR-0367's own there (ADR-0367 §18), nothing the owner said on
2026-12-06 removes it, and what their words leave out stays as it is. Who gave a row is already kept, every change to a table
being recorded with who made it (ADR-0415 §6:14, ADR-0418 §2:5). A row a speaker remakes to change
their own threshold (ADR-0418 §2:7) keeps its giver, so changing one's sureness never frees a row
from its lapse; and the starting rows, which no one gave, lapse by neither rule, so the owner's row
on the top power stands (§6:6). Lapse runs on: a row a lapsed row's speaker gave lapses in turn. Of
ADR-0367 §7:4 only the bar is replaced: a threshold is no longer bounded by the giver's, the speaker
setting their own (§6:4).

§7:4 and §3:6's managed limb are the coordinator's ruling of 2026-12-06, made on this decision's
first review, which corrects the coordinator's brief: the brief had a manager's powers as rows
named when the person is added, but a row carries no thing (ADR-0415 §4:11), so a manager's row
would reach every managed person alike and lose the powers stated for each. The stated powers stay
where ADR-0365 §4:3 and ADR-0367 §8:2 put them, per person, and sorting reads them: a command on a
managed person's thing is over the manager's own things exactly where the manager's stated powers
for that person name the act, and over anything else otherwise. So a person who manages two people,
with a power over one person's places alone, has that request sorted as their own for the one and
as another's for the other. ADR-0367 §8:1, §8:3 and §8:4 stand: making a managed person independent
ends their manager's stated powers, so no request of the manager's on that person's things sorts as
the manager's own again, and a manager's stated powers change only by a person holding a row on
the kind that adds and removes people over the managed person, each change shown to them.

§7:5 keeps ADR-0365 §4:2 above §8:2's starting rows: the owner's row on a kind over anything else
lets the owner admit, limit and remove, and does not let the owner into another person's accounts
or records.

### 8. The starting rows

> **Normative.** Each kind of command over the speaker's own things starts with a default row, for
> any known speaker, person or entity alike.

> **Normative.** Each kind of command over anything else starts with one row, naming the owner.

> **Normative.** The catch-all kind of a command with several kinds starts with no rows.

> **Normative.** Every starting row of a kind of command holds normal.

> **Normative.** A kind of command's first values are what ships with the hub, held in its table
> and not in the command's code.

> **Normative.** The kinds of command that stop an activation start at weak, the one exception to
> §8:4: the kind over the speaker's own things with its default row at weak, and the kind over
> anything else with the owner's row at weak.

§8:1 and §8:2 are the coordinator's starting rows as the owner's word on entities amended them:
"Each kind of command over your own things ships with a default row for any known speaker, person
or entity alike. Kinds over someone else's things or the hub's ship with a row for the owner only."
The owner asked only that entities be the same as people. §8:3 to §8:5 are this decision's own:
a catch-all with no rows mirrors ADR-0415 §5:13; and normal, which the floor's kinds need anyway, admits on the first day a command
from a device the hub is sure of, and refuses one from a device it is unsure of, at weak (§10). A
speaker may then lower the threshold in a row naming them, outside the floor, to weak (§6:4).

§8:6 is the coordinator's ruling of 2026-12-06 on this decision's sixth review, and this
decision's own: a stop must stay easy. On the first day any known speaker at weak stops what is
theirs, and the owner at weak stops anything else. What changes from ADR-0377 §6:1 as built is only
that a device which establishes no speaker cannot stop, save the hub's own machine (§3:11).

### 9. Records and places

> **Normative.** Deleting a record withdraws whoever deletes it from that record, and no one else:
> the stored record lists them among the speakers who have withdrawn from it.

> **Normative.** Withdrawing erases nothing: the record's text and every stamp on it stay, and its
> privacy is read from its score as before, so a withdrawal widens nothing and takes no voice out
> of the record.

> **Normative.** A speaker a record lists as withdrawn is no holder of it: it is out of their
> slice, their export and their recall, and no widening of it asks them.

> **Normative.** A widening that would need the ticket of a speaker the record lists as withdrawn
> is not done.

> **Normative.** Every sight counts a record as one that a speaker it lists as withdrawn may not
> see.

> **Normative.** A record that lists every one of its holders as withdrawn, Unknown and the hub
> among them, is shown to no activation and held in no export, as a rule on the stored record.

> **Normative.** A vouch makes the voucher's new record without the list of the record vouched for
> (ADR-0414 §11:2).

> **Normative.** A tool call that deletes a record withdraws the activation's requesters from it,
> and no one else.

> **Normative.** Any one who may see a record may withdraw Unknown from it (ADR-0414 §14:2).

> **Normative.** Withdrawing the hub from a record is a command of a kind over anything else.

> **Normative.** Exporting gives the caller their own slice, and of it only what they may see
> (§9:15).

> **Normative.** Whoever connected a place holds it, and so may change its starting viewers.

> **Normative.** Sharing a place or handing it over is a command like any other, with its own kinds
> and rows.

> **Normative.** Deleting is no erase: `AssistantEngine.forget`, and
> every other built act that erases a record, stays as built until the forgetting decision
> ([#3983](https://github.com/leonapivato/ai-assistant/issues/3983)), each a command sorted into a
> kind over anything else, whoever holds the record.

> **Normative.** This decision does not say whose sight a command's reads and writes go through.
> Until a later decision does, every command reads and writes through the owner's sight as built,
> and ADR-0385 §3:1 and §3:3 and ADR-0420 §6:9 stand; and a command whose speaker is not the owner
> is served, of what that sight returns, only what its speaker may see.

§9:1 is the owner's: "Deleting removes your own hold only". §9:6 is their amendment, that a record
with no holder "doesnt delete, its just essentially uselessly there", which is about a record whose
every hold has been withdrawn and nothing else. Unknown's holds and the hub's are holds like any
other: a record that carries only Unknown's or the hub's stamps, such as a stranger's message, is
seen exactly as ADR-0414 has it (§3:2, §3:8, §13:1), until someone who may see it withdraws
Unknown (§9:9). Erasing a record every holder has withdrawn from, from disk, and what was built on
it, is forgetting ([#3983](https://github.com/leonapivato/ai-assistant/issues/3983)), not deleting.

§9:1 to §9:7 are the coordinator's rulings of 2026-12-06, made on this decision's first and second
reviews, and are this decision's own; only §9:1's sentence and §9:6's amendment are the owner's.
ADR-0414 reads a record's privacy as whoever is in the viewers of every hold on it (§3:3), and lets
a voice out of a record only through specific methods (§5:8). Taking the deleter's stamp off would
widen the record to whoever the other stamps let see it, without the tickets ADR-0414 §10:3 asks,
and, for Unknown under §9:9, would take Unknown's voice out of the record with no vouch. A mark on
each stamp would not do either: no `Viewers` value (ADR-0417 §3:4) can say "anyone but the
deleter", and a record whose every stamp is withdrawn would have its sight brought back by joining
its score with another. So the stamps stay and `privacy_of` stays as ADR-0417 §4:9 has it; the
withdrawal is a list on the stored record, which slices, recall, export, widening and every sight
read, and §9:6 binds the stored record, not a score. A record never goes wider than it was, since a
widening that would need a withdrawer's ticket is not done. §9:6 is the one way a deletion narrows
anyone's sight but the deleter's: a second person who held no stamp on a record the owner and the
hub hold keeps their sight when the owner deletes it, since the hub is still its holder; where the
owner's was the only stamp, they lose it (§10). §9:7 keeps the list on the record vouched for: the
voucher's new record is theirs, as words they could have pasted as their own are (ADR-0414 §11's
note).

§9:8 is this decision's own: a tool that deletes deletes as a command does, for the requesters on
whose authority the activation acts. §9:9 is ADR-0414 §14:2 read with §9:1, and §9:10 the
coordinator's ruling: the hub's things are over anything else (§3:6), so at the start the owner
alone withdraws the hub (§8:2). §9:11's own slice is the owner's yes; "only what they may see" is
this decision's reading of ADR-0414 §3:3, since a slice can hold a record its holder cannot see
(ADR-0417 §7's note) and an export shows its caller what it holds; until the sight decision
§9:15 leaves to others it is that clause's filter on what the owner's sight returns. For the owner
nothing differs; an entity's or a second person's export holds only records of their slice that
both the owner's sight returns and they may see, so a record only they may see is not served until
that decision, which is owed before a second person is admitted (§13). A deletion and an export act
only on the caller's own holds and slice, so no kind of either reaches another's thing (ADR-0414
§14:2).

§9:12 and §9:13 are the owner's yes to who holds a place, and answer ADR-0414 §7:5 and ADR-0415
§6:13. They stand within §7:5: a place is a connection, and connecting it does not let anyone into
another's account.

§9:14 is the coordinator's ruling of 2026-12-06 on this decision's third review, and this
decision's own. The owner's withdrawal and the built erase are two acts, and the owner's words
remove no erase they already have. `forget` is "`MemoryStore.delete`, relayed" (ADR-0073 §7), and
of an asserted belief "Destroying an assertion is permanent and is said to be" (ADR-0073 §5); at a
browser "the surface says that destroying an asserted belief is permanent" (ADR-0177 §5). Those
clauses stand beside §9: deleting withdraws and erases nothing, and erasing destroys, with its
ceremony and its warning, as built. An erase ends every holder's hold, not the caller's alone, so it
is over anything else and at the start the owner alone erases (§8:2), within §7:5; who may erase what, and whether a record every holder has withdrawn
from is erased, are the forgetting decision's.

§9:15 is the coordinator's ruling of 2026-12-06 on this decision's seventh review, and this
decision's own: whose sight a command reads and writes through is a design the owner has not
walked, it bites only once a second person is admitted, which this decision does not do (§1:5),
and a deferred area takes the simple rule. So the merged sight stands: "Every read and write an
owner's act makes of a record of a kind ADR-0383 §3 gives a home is made through its store bound,
by ADR-0383 §7:1's binding member, to the owner's sight" (ADR-0385 §3:1), "made by one `core`
constructor for an owner's own act" (ADR-0385 §3:3), and "`Sight.of_owners_act` makes one `person`
bound for the owner, so an owner's own act sees what the owner may see" (ADR-0420 §6:9). §9:3, §9:5
and §9:6 rest on no command's sight: a withdrawer's slice, export and recall, every sight's count
of a withdrawer and a record every holder has withdrawn from are rules on the stored record, read
by whichever sight is in use. The direction this decision expects is that a command acts as its
one voice (§2:4), reading and writing through its speaker's sight; it is a direction and no rule.

§9:15's last limb is the coordinator's ruling of 2026-12-06 on this decision's eighth review,
amending the seventh's, and this decision's own: the owner's sight alone would let an entity, which
needs no second person, export a record of its slice that only the owner may see (ADR-0414 §3:3),
so until the sight decision a command is served only what both the owner's sight returns and its
speaker may see, which never widens what either allows. On the write side the same holds as
simply: a command whose speaker is not the owner changes a record, a withdrawal included, only
where the record is one both the owner's sight gives back and the speaker may see, and a new record
it writes carries the command's own stamp (§11's reading of ADR-0420 §9:1) and changes no other.
The owner's own commands read and write as built; once the owner has withdrawn from a record, the
owner's sight no longer gives it back (§9:5), so a later command of theirs on it, withdrawing the
hub among them, is refused as ADR-0383 §7:5 refuses a write to a record the store does not hold,
and waits on the sight decision.

### 10. The cases, as a person meets them

"Today" is the build of ADR-0413 to ADR-0418; "after" is this decision built. The owner's locked
phone stands at normal; a kitchen tablet linked to the owner stands at weak.

| Case | Today | After |
| --- | --- | --- |
| The owner adds a row from their locked phone | The phone holds the command role: done | The top power's row names the owner at normal; the phone's voice is the owner at normal: done |
| The same from the kitchen tablet | The tablet holds the command role: done, whoever typed it | The owner at weak is short of the floor's normal: refused, saying why, no one asked (§3:10, §6:8) |
| A device that establishes no speaker, not the hub's own machine, sends a command | Refused unless it holds the command role | Its voice is Unknown, which has no row: refused (§3:4, §3:5) |
| Whoever is at the hub's own machine runs a command on the local socket | Passes every check (ADR-0298 §3:2) | Passes outside every row, as today (§3:11) |
| The owner stops their own activation from the kitchen tablet | The tablet holds the command role: done | The owner at weak meets the stop kind's default row at weak: done (§8:6) |
| A device that establishes no speaker, not the hub's own machine, stops an activation | Done if it holds the command role (ADR-0377 §6:1) | Its voice is Unknown, which has no row: refused; the hub's own machine still stops anything (§3:11, §8:6) |
| The owner, whose phone's link they lowered to weak, withdraws the lowering from that phone | Done: no level gates it (ADR-0373 §4:5) | The owner at weak is short of the floor's normal: refused, saying why; done from the hub's own machine or a device at normal (§3:11, §6:8) |
| A second person deletes a record that they and the owner hold | Not built | The own kind, its default row at normal: the second person is withdrawn from it; the record stays the owner's, seen as before, no wider; it is out of the second person's slice, export and recall, and nothing of theirs, activation or command, returns it (§9:1 to §9:5, §9:15) |
| The owner deletes a record held by the owner and the hub, which a second person who holds no stamp on it may see | Not built | The owner is withdrawn and no longer sees it; its privacy is unchanged and the hub is still its holder, so the second person still sees it (§9:1, §9:2, §9:5) |
| The owner withdraws the hub from a record held by the owner and the hub, then deletes it; a second person may see it | Not built | After the first, the owner still holds it and the second person still sees it; after the second, every holder is withdrawn: nobody may see it, the second person included; it stays stored, its text on disk and in backups. The other order cannot finish: once the owner has withdrawn, the owner's sight no longer gives the record back, so withdrawing the hub waits on the sight decision (§9:5, §9:6, §9:10, §9:15) |
| The owner deletes a record whose only holder is the owner, which a second person may see | Not built | Every holder is withdrawn: nobody may see it, the second person included (§9:6) |
| A stranger's message, held by Unknown alone, that nobody deleted | Seen as built | Seen as ADR-0414 has it; any one who may see it may withdraw Unknown, after which, the hub not being a holder, nobody may (§9:6, §9:9) |
| A backup job, an entity its holder set at normal, exports | Not built | The own kind's default row admits it at normal; it gets its own slice, the records carrying its stamp that both the owner's sight returns and it may see, and nothing of anyone else's; a record of its slice that only the owner may see is not in it (§5:1, §9:11, §9:15) |
| A second person given a row on the kind that changes permission tables, and no row on the top power | Not built | They may add and remove rows in a tool kind's table at normal; they cannot give anyone a row on any kind of command, that one included (§6:2, §6:9) |
| A child added as managed, the owner naming a second person their manager with the stated power to change the starting viewers of the child's places | Not built | The child holds the own-thing kinds' default rows like anyone; the manager's request on the child's place sorts as the manager's own and passes its default row at normal; the same request on another managed child's place, with no such stated power, sorts as another's and is refused; the child is shown the stated power (§3:6, §7:4) |
| A speaker lowers their own threshold on linking an account to weak | Not built | Refused: the floor holds it at normal (§6:8) |
| A web page's text in the owner's activation asks to cancel a task a home-automation box set | Today's `cancel_task` row, weak, and the build's split by the work's authority | A task the box holds is not the owner's: the other kind, with no rows, so nobody may (§4:2, §4:4) |

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0292,
> ADR-0295, ADR-0296, ADR-0298, ADR-0302, ADR-0367, ADR-0373, ADR-0376, ADR-0377, ADR-0385,
> ADR-0393, ADR-0414, ADR-0415, ADR-0417, ADR-0418 and ADR-0420 and in a dated header
> note on each, atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified
> bodies; the replacements take effect on this ADR's ratification.

This decision is the powers decision that ADR-0414 §7:5, §14:2 and §22, ADR-0415 §6:11, §6:13,
§9:2 and §13, ADR-0417 §7:6 and §15 and ADR-0418 §15 leave to it. Replaced, narrowed or amended:

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0296 §2:1, the command role's row, *commands and queries; changing "my devices" and a conversation's devices; assigning roles*, as what admits them; §2:2; §2:4, as it reaches a command | Each is a command, admitted by its kind's rows for its one voice; the role and the act that gives it stay for what links a device (ADR-0378 §5:2) until device roles decide | §2:4, §3:3, §3:5 |
| ADR-0298 §5:1's table, in the command role its command-or-query, setting-devices and forgetting rows require; §5:6's *the command role* | The kind's rows read for the request's one voice; the setting-devices row's known-device test and the forgetting row's end test stand | §3:3, §3:10 |
| ADR-0367 §7:1: each power its own grant, scoped to one group or one thing | A row on a kind of command, the sort of §3:6 in place of the thing; answering a group's cards goes with groups and asking someone else | §2:3, §3:6 |
| ADR-0367 §7:2: the owner every power over every group's things; each person every power over their own save adding and removing people | The starting rows: over one's own things a default row for any known speaker; over anything else the owner alone; groups' things left to groups | §8:1, §8:2 |
| ADR-0367 §7:4, its *bar* | A threshold is its speaker's own, not bounded by the giver's; the rest of §7:4 stands in rows, a row lapsing as far as its giver stops holding its kind | §6:4, §7:1, §7:6, §7:7 |
| ADR-0376 §6:2 to §6:5, as ADR-0415 §11 and ADR-0418 §9 read them of rows: the commands admitted by the command role and by no row; made by the owner alone | Admitted by their kinds' rows; made by whoever a row on the top power or a permission-table kind names, recorded as the maker; §6:5's last limb, the hub's own machine on the local socket, stands, outside every row | §3:3, §3:11, §6:3, §6:9 |
| ADR-0414 §2:3's last sentence, §8:1, §10:3 and §14:1, each in the addition alone | A stored record lists the speakers who withdrew from it by deleting; each stays a speaker of its stamps and is no holder of it, has it in no slice, export or recall, is asked for no widening of it, and cannot see it in any sight or ceiling; a widening that would need their ticket is not done; its privacy is unchanged | §9:1 to §9:5 |
| ADR-0415 §2:2 and §6:8, *gated as built, by the device's command role* | Admitted by the command kind's rows; no model and no confirmation request stand | §3:3, §3:10 |
| ADR-0415 §3:6, in the addition alone | A kind may also be sorted by whose thing the call changes | §4:1 |
| ADR-0415 §6:11: whoever acts for the hub; today the person who runs the hub | Whoever holds a row on the kinds of command that change a permission table; at the start the owner alone | §6:9, §8:2 |
| ADR-0417 §4:10's *which are its holders*, §7:1 and §7:5, each in the addition alone | A stored record stores, beside its stamps, the list of speakers who withdrew from it; its holders and a holder's slice leave them out; `Stamp`, `Viewers`, `privacy_of` and `scores_together` stand | §9:1 to §9:6 |
| ADR-0418 §4:5, in the addition alone | A call is also sorted by whose thing it changes, by its requesters | §4:1, §4:3 |
| ADR-0418 §9:3's *with `by` the owner's identity* | `by` is the command's speaker | §2:4, §6:10 |
| ADR-0418 §9:4: the five row members gated by the device's command role and by no row | Admitted by their kinds' rows, the floor's among them | §3:3, §6:8 |
| ADR-0292 §12:5's *on a device that may send commands*, and ADR-0295 §1:4: a stop accepted only from a device that may send commands, as what admits a command | Admitted by its kind's rows for its one voice; the structured act naming one operation, never words a model interprets, stands | §2:4, §3:3, §3:10, §3:11 |
| ADR-0302 §9:1, ADR-0373 §4:2 and ADR-0385 §7:2, each as what admits a request: the requesting device must hold the command role | Admitted by their kinds' rows for the one voice; each method's place in ADR-0298 §5:1's command-or-query row stands | §3:3, §3:10, §3:11 |
| ADR-0373 §4:3 to §4:5: the owner's own act, the owner recorded as the maker of a lowering, no one else, and no level, lowering or link gating the three members | Admitted by their kinds' rows for the one voice, its sureness read; made by whoever a row names, recorded as the maker; lowering a link and withdrawing a lowering are kinds that link an account, under the floor; §5:1, the hub's own machine reaching `linked_accounts` and `withdraw_lowering` whatever any level, stands | §3:3, §3:10, §3:11, §6:8 |
| ADR-0377 §6:1: every stop a device reaches through the command-or-query row, the row alone admitting it and no level or link gating it | Admitted by its kind's rows for its one voice, which start at weak; the hub's own machine outside them | §3:3, §3:11, §8:6 |
| ADR-0385 §7:3 and ADR-0393 §3:7's *owner's acts*, as who makes them: `export_domain`, each member ADR-0385 §4 and §5 name, `places` and `set_start_level` | Made by whoever a row on their kinds names; what each reads, exports and erases stands as §9:11 and §9:14 leave it | §3:3, §9:11, §9:14 |
| ADR-0420 §3:9's *with `by` the owner's identity, is gated as the row commands are*; §8:1's *gated as `set_start_level` is today, by the device's command role*; §8:8's and §8:12's *gated as §8:1's are*, *recording the owner as its maker* and *`by` the owner's identity* | Admitted by their kinds' rows for the one voice; `by` and the maker are the command's speaker, so a trust mark is its maker's own, as ADR-0417 §5 holds a mark per person | §2:4, §3:3, §6:10 |
| ADR-0420 §9:1's *its maker, the owner as built (ADR-0376 §6:3), at `normal`, the sureness of a command arriving by the wire from a device with the command role* | The command's own stamp is its one voice: its speaker at the sureness its device or connection establishes; a command of the hub's own machine keeps the stamp as built until device roles decide | §2:4, §3:11 |

Answered, with no clause amended: ADR-0414 §7:5 (§9:12), §14:2 (§9:1, §9:9, §9:11) and §22's powers
line; ADR-0415 §6:13 (§9:12, §9:13), §9:2 (§3:6 to §3:8, §4:1) and §13's first three powers items;
ADR-0417 §7:6 and §15's powers line, save who may change a group (§13); ADR-0418 §15's device roles
line and its powers line's first half.

Read through and standing: ADR-0073 §5 and §7, `forget` destroying a belief, with its ceremony and
its band's warning, and ADR-0177 §5, that ceremony and warning at a browser, the built erase beside
§9's withdrawal (§9:14); ADR-0298 §3:2, the hub's own machine, which "passes every check §5
lists", outside every row of a kind of command (§3:11), and ADR-0373 §5:1 with it;
ADR-0292 §1:3 and ADR-0350 §10:1, commands and queries one surface (§2's note), and ADR-0292 §4:1,
a device's roles assigned by the user, the command role now linking a device and admitting no
command; ADR-0365 §3, §4:2 and §4:3; ADR-0367 §6:1, §6:3 and §6:4, §7:3, §7:4 save
its bar, §7:5, §7:7 to §7:10, §7:11 save its limits and §7:12 read of rows (§7:1 to §7:3, §7:6 to
§7:8), §8 read of rows, and §6:2 as ADR-0415 left it; ADR-0369 §12 as ADR-0414 left it, §12:4 and
§12:9 read by slices; ADR-0376 §6:1, §6:5's last limb read by §3:11, and §6:6; ADR-0378 §5:2, the role act that links a device;
ADR-0381, whose each connection is; ADR-0385 §3:1 and §3:3 as ADR-0414 left them, every command's reads and writes "made through its store bound, by ADR-0383 §7:1's binding member, to the owner's sight", and ADR-0420 §6:9, "`Sight.of_owners_act` makes one `person` bound for the owner", until the sight decision, a command whose speaker is not the owner being served of that sight's answer only what its speaker may see, a filter on the answer and no change to the sight (§9:15); ADR-0385 §6 as ADR-0414 and ADR-0417 §7:6 left it; ADR-0413
§2:5, §4:8 and §5:4; ADR-0414 §3:2, §3:3, §3:8, §5:8, §10a:4, §11, §13:1 and §14:2; ADR-0417 §3:4,
§3:5, §4:1, §4:5 and §4:9; ADR-0415 §2:1, §4, §6:1 to §6:7, §6:9, §6:14 and §6:15; ADR-0418 §2, §3,
§6 and §7:3, a command that answers a confirmation request admitted by both its kind's row and §7:3.

ADR-0367 §7:6 and §9:4 are already superseded by ADR-0415, and its §7:11's limb on limits with
them.

### 12. What building it would need

Named so a build can be scoped, each read on `main` at `284620c91`, and made by none of this
decision. Golden rule 5 makes each `core` change breaking. ADR-0413's, ADR-0414's, ADR-0415's and
ADR-0418's lists are a separate build (§1:3).

- **Kinds for the commands.** 65 methods sit in the command-or-query row of `ROWS` in
  `wire/routes.py`, and `set_my_devices`, `set_conversation_devices` and `forget_conversation` in
  two more rows that need the command role. Each needs its kinds named and its requests sorted
  (§3:1, §3:6), and its kinds' starting tables written (§8). Whether ADR-0418's
  `PermissionTableStore`, which keys a kind by `CallKind`, a capability and a name, also holds a
  command's kinds is the contract decision's.
- **The gate.** `_ROLE_NEEDED` in `wire/routes.py` maps those three rows to `DeviceRole.COMMANDS`,
  checked by the wire server before dispatch (ADR-0298 §5:6). §3 needs the row read for the
  request's one voice instead, from the speaker and sureness its `RequestingDevice` establishes,
  save a request of the hub's own machine, which passes as today (§3:11); the role stays as the act
  that links a device (ADR-0378 §5:2).
- **The row commands.** ADR-0418 §9's five members are made with `by` the owner's identity and
  gated as above; §6 needs the speaker as `by`, the floor (§6:8), normal or weak only (§3:9), and the
  owner's rows kept (§6:6, §6:7).
- **ADR-0420's commands and stamp.** Once ADR-0420's build lands them, its members that set a
  place's starting viewers and audience, a kind's audience, a provider's identity and a trust mark
  need §3's gate and the speaker as `by`, and a record a command writes needs the command's voice
  as its stamp (§11).
- **The stop kinds.** `stop_activation` and every other stop need their kinds' starting rows at weak
  (§8:6).
- **A record's withdrawn speakers.** No record stores one: a record's holders are its stamps'
  speakers (`holders_of`, ADR-0417 §4:10). §9 needs each stored record to keep the list of
  speakers who withdrew from it, and slices, recall, export, widening, an activation's ceiling and
  every other sight to read it; `Stamp` and `privacy_of` are untouched. `AssistantEngine.forget`
  is no withdrawal and stays as built (§9:14).
- **Export.** `AssistantEngine.export_domain` takes a home today and one holder after ADR-0417
  §7:6; §9:11 needs it read for the caller, through the owner's sight and of what the caller may
  see, and every command of a speaker who is not the owner needs the same filter on what it
  returns and changes, until the sight decision (§9:15).
- **Places.** Whose each connection is lives in `ThingRecordStore` (ADR-0381), which the hub writes
  as the owner at every start; §9:12 needs whoever connected a place recorded there.
- **Managed people.** No type records a manager, a managed person or the powers stated for them
  (ADR-0367 §16's list is not built either); §3:6 needs sorting to read them.
- **`cancel_task`.** It declares one kind under ADR-0418 §3; §4:2 needs two, sorted by whether
  every requester holds the task.

### 13. What this decision leaves to others

- **Which commands exist, and how one is made,** and each command's kinds.
- **Confirming a command** short of its row, and how (§3:10, §5:3).
- **Asking someone else:** a confirmation request to one who is not a requester; ADR-0367 §6:3 and
  §11 stand until it is decided.
- **Groups:** who is in the household; a group's things and answering a group's cards; who may
  change a group.
- **Forgetting** ([#3983](https://github.com/leonapivato/ai-assistant/issues/3983)): erasing a
  record every holder has withdrawn from, and what was built on it (§9:6), and who may erase what.
  `AssistantEngine.forget`, and every other erase, stays as built until then (§9:14).
- **Device roles** ([#3801](https://github.com/leonapivato/ai-assistant/issues/3801)): what links a
  device once the command role admits no command, and which speaker and sureness each device
  establishes.
- **A speaker's own row:** whether the top power must make it, and what becomes of a speaker's
  threshold when their row is removed while the default row still admits them, as ADR-0415 §9
  leaves the same for tool kinds.
- **Whose sight a command reads and writes through** (§9:15), owed before a second person is
  admitted, with every other clause that speaks of the owner's act or the owner's sight, such as
  ADR-0385 §3:1, ADR-0420 §6:9 and ADR-0389 §2:1, a conversation store bound to a sight
  `Sight.of_owners_act` made; until then the owner's sight stands as built, with §9:15's filter
  for a speaker who is not the owner.
- **What becomes of a person's holds** when they leave or are removed.
- **One tool with several holders,** which §4 does not settle: §4 sorts by whose the call's target
  is, and every tool stays the hub's (ADR-0415 §6:9).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 14. Whose each point is

The owner's words are verbatim, from the coordinator's record of the powers walk of 2026-12-06
(UTC). Each point was put to the owner in the words this section gives with it.

| Point | The owner's words |
| --- | --- |
| A power is about hub commands, the mirror of permissions (§2:3) | "What I was thinking is that powers are about who can do which hub commands and how. Honestly similar to permissions say who's activation can do which hub tools and how.", 2026-12-06, replacing the coordinator's first frame, a power as holding a thing and a third check on every call |
| No command list (§1:6) | "What those exact commands are and which should exist are how they are made arent really needed here, right?", the same message |
| No model runs a command (§2:2) | "Correct, no model runs a command", 2026-12-06, to "**No model runs a command.** A command is a person's direct act. Anything a model does is a tool, under permissions. That keeps the two tables from overlapping." |
| Rows keep a sureness (§3:3, §3:9) | "do we need sureness here? I guess it doesnt hurt to have it?", 2026-12-06; the coordinator answered keep it, as the thing that tells a locked phone from a kitchen tablet and replaces the device's command role, and the owner did not object |
| Your own or someone else's sorts the kind (§3:6 to §3:8, §4:1) | "I think 2 is fine, right?", 2026-12-06, to "**'Your own or someone else's' sorts the kind.** A row cannot say 'only your own task'. Permissions already lets a kind be sorted by a fact the hub looks up about the target, so 'delete a record you hold' and 'delete a record someone else holds' are two kinds with different rows. Holders stay as plain facts and stop being a check of their own. I would use the same answer for the tool calls permissions left open (cancel a task, delete a note)." |
| Unknown has no rows; entities as people (§3:4, §5:1) | "I agree Unknon gets no rows, but maybe entities should be treated exactly the same as users, no?", 2026-12-06, to "**Entities and Unknown get no rows.** Only people hold powers."; and "for 3, I think for simplicity sake, just try to make entities the same as users unless there is a real reason not to", 2026-12-06 |
| The top power (§6:1, §6:2) | "yes to 1 and 2", 2026-12-06, point 1 put as "**The top power.** Changing these tables is itself a kind of command with its own rows. The owner holds it at the start. Giving someone a row on some other kind does not let them give it onward; only a row on this kind does." |
| The floor (§6:8) | The same "yes to 1 and 2", point 2 put as "**The floor.** Your 2026-11-22 ruling stays: the kinds that change who may do what, link an account or admit a person never go below normal, whoever lowers their own sureness."; the ruling it names is the owner's "yes to item 5", 2026-11-22, to default bars that included "changing grants/linking/admitting normal and never lowerable to weak", which no merged decision records |
| Deleting removes one's own hold; a record with no holder stays (§9:1, §9:6) | "what if we do this, but also do it when a record has no holder, it doesnt delete, its just essentially uselessly there", 2026-12-06, to "Deleting removes your own hold only, and the record goes when no holder is left. Exporting gives you your own slice." |
| Who holds a place (§9:12, §9:13) | "yes", 2026-12-06, to "**Who holds a place.** Whoever connected it holds it, and so may change its starting viewers. Sharing it or handing it over is a command like any other, with its own rows." |

**This decision's own, not an owner ruling:** §1:3, the one build landing ADR-0418 §9 as written;
§2:1's last limb, an input that starts an activation being no command; §2:4, a command's one voice;
§3:1 to §3:5, kinds and rows for commands and the retirement of the device's command role, put to
the owner in the words of §3's note and never objected to through three further messages, the later
answers building on them, and not ruled; §3:6's managed limb, the coordinator's ruling (§7's note),
correcting the brief; §3:7, an Unknown hold counted by ADR-0414 §3:2; §3:9 and §3:10, weak or normal
only and a short request refused, the coordinator's, of which the refusal was put to the owner as
left to a later decision; §3:11, ADR-0298 §3:2's hub's own machine passing outside every row, the
coordinator's ruling of 2026-12-06 on this decision's fifth review; the reason rows keep a sureness
(§3's note); §4:2's last limb, any other
tool that may sort so; §4:3 and §4:4, a tool call sorted once by its requesters and the starting
rows of a split tool's kinds; §5:2 and §5:3, the two differences kept for entities, put to the owner
as the real reasons and not objected to; §6:3 and §6:4, the mirror of ADR-0415 §6:1 and §6:2, put to
the owner and not objected to; §6:5 to §6:7 and §6:10; the reading of the floor's kinds as including
setting one's own threshold (§6's note); §6:9, a permission table changed by a kind of command like
any other; §7:1 to §7:3 and §7:6 to §7:8, ADR-0367 §7 restated in rows by the coordinator, the lapse
as the coordinator ruled on 2026-12-06 on this decision's second review, with a remade row keeping
its giver and the starting rows having none; §7:4, a manager's stated powers kept as no rows, the
coordinator's ruling of 2026-12-06 on this decision's first review, correcting the coordinator's
brief, which had them as rows named when a person is added; §7:5, ADR-0365 §4:2 kept above the
starting rows; §8:1 and §8:2's wording, put to the owner as quoted in §8's note and amended by the
owner only in that entities are the same as people; §8:3 to §8:5, of which every starting row
holding normal is this decision's pick; §8:6, a stop's kinds starting at weak, the coordinator's
ruling of 2026-12-06 on this decision's sixth review; the reading of a query in the command-or-query
row as a command (§2's note); the sweep of §11's rows for ADR-0292, ADR-0295, ADR-0302, ADR-0373,
ADR-0377, ADR-0385, ADR-0393 and ADR-0420, the coordinator's ruling of 2026-12-06 on the sixth
review, and within it, as this decision's readings, lowering a link and withdrawing a lowering as
kinds that link an account under the floor, a trust mark as its maker's own, and a command's stamp
as its one voice; §9:1's mechanism and §9:2 to §9:7, the withdrawal listed on
the stored record, its stamps and privacy untouched, a withdrawer no holder and no viewer, no
widening past them, a record every holder has withdrawn from shown to no one, and a vouch's new
record without the list, the coordinator's rulings of 2026-12-06 on this decision's first and second
reviews, unruled by the owner, whose F1 sentence alone is quoted for them; §9:6's "no person sees
it, no model is shown it, no export holds it", told to the owner; §9:8, a tool's deletion; §9:9,
ADR-0414 §14:2 read with §9:1; §9:10, the coordinator's ruling that withdrawing the hub is over the
hub's things; §9:15, the sight a command reads and writes through left to a later decision and the owner's sight standing until then, the coordinator's ruling of 2026-12-06 on this decision's seventh review, and §9:15's last limb, a non-owner's command served and changing only what both the owner's sight and its speaker allow, the coordinator's ruling of 2026-12-06 on this decision's eighth review, amending the seventh's, with §9:11's "only what they may see" as that filter; §9:14, the built erase standing beside the withdrawal and sorted over anything else,
the coordinator's ruling of 2026-12-06 on this decision's third review; §9:11's "only what they may
see"; the export of one's own slice, put to the owner and
not objected to; the cases (§10); every clause §11 names and what it reads as standing; §12; §13's
list; and every wording.

**Told to the owner and not ruled:** that deleting does not remove the text from disk or backups,
and that erasing a record with no holder goes with forgetting (#3983). Unknown's and the hub's
holds being holds like any other is the coordinator's ruling of 2026-12-06.

## Consequences

- One shape for every power: a row, one speaker's least sureness, in the table of a kind of
  command, read as a tool kind's row is read. A command has one voice, so no score arises.
- The device's command role no longer admits a command: who is using a device, and how sure the
  hub is of them, does. A command from a kitchen tablet at weak is refused on every kind but a
  stop's on the first day, and on the floor's kinds always; a query is a command, so the same holds
  for what such a device may read outside a conversation's own rows.
- A stop stays easy: its kinds start at weak, so any known speaker stops what is theirs from any
  device on the first day, and the owner anything. A device that establishes no speaker can no
  longer stop, save the hub's own machine.
- Every command, a link's lowering and its withdrawal and a stop among them, is gated by its kind's
  rows and the sureness of its one voice, where some were gated by no level before (ADR-0373 §4:5,
  ADR-0377 §6:1). A device at weak cannot raise its own link back: withdrawing a lowering is under
  the floor, and is done from a device at normal or from the hub's own machine.
- A record a command writes is stamped with the command's one voice, its speaker at its device's
  sureness, not the owner at normal whoever sent it (ADR-0420 §9:1).
- Whose sight a command reads and writes through is left to a later decision, owed before a second
  person is admitted; until then every command reads and writes through the owner's sight as
  built, and a command whose speaker is not the owner is served, and changes, only what both that
  sight and its speaker allow. For the owner nothing differs; an entity or a second person never
  receives or changes more than both allow, and a record only they may see is not served until
  that decision (§9:11, §9:15).
- The hub's own machine is outside powers: a request it makes on the local socket, or from inside
  the hub's own process, passes outside every row, as it passes every check today (ADR-0298 §3:2).
  What a device is and which roles it holds is device roles'
  ([#3801](https://github.com/leonapivato/ai-assistant/issues/3801)).
- A command short of its row is refused, saying why; until confirming a command is decided, nothing
  can lift it, so no row on a kind of command sits at confirmed.
- "Your own or someone else's" is a fact that sorts a kind, for commands and for tool calls alike.
  A model cannot cancel a task someone else holds, and a person's own-thing commands are open to
  them from the start.
- The owner holds the top power at normal for good, and the hub's own machine passes outside every
  row, so the tables can never be locked; anyone else
  holds it only by the owner's or another holder's row, and nobody gives a row on a kind they cannot
  make themselves.
- An entity holds powers as a person does, its holder setting how sure the hub must be of it; a
  backup job can export only its own slice.
- Deleting a record withdraws only the caller from it and erases nothing; its stamps and privacy
  stay. A record other holders still hold stays seen by whoever could see it before, the deleter
  aside, and never wider: so a record the owner deletes that the hub also holds stays visible to
  anyone else its viewers name, unless the owner withdrew the hub first, by a command over the
  hub's things. The hub can be withdrawn only while the owner still sees the record; after the
  owner's own withdrawal, that waits on the sight decision (§9:15).
- Where every holder of a record has withdrawn, nobody may see it, a viewer who held no stamp on it
  included: the last withdrawal takes it from them too. The record stays stored, shown to no model
  and in no export, and withdrawing does not take its text off disk or out of backups; whether and
  how such a record is erased is forgetting's (#3983).
- Deleting and erasing are two acts. The built `forget` still destroys a belief permanently, with
  its ceremony and its warning (ADR-0073 §5, ADR-0177 §5), and stays as built until forgetting is
  decided; at the start only the owner erases.
- A record someone else wrote from it afterwards still carries the deleter's stamp and can reach
  them: what was built on a record is forgetting's (#3983).
- A manager's powers are per managed person and read when a request is sorted, not rows: they
  cannot be raised or lowered by sureness on their own, only by the kind's row.
- Harder: every command's code names its kinds, the wire's gate changes, a stored record keeps
  the list of who withdrew from it, which slices, widening, export and every sight read, and a manager's stated powers
  are a new record (§12).

**Revisit** when a second person or a managed person is admitted, when confirming a command or
asking someone else is decided, when the groups or forgetting decisions land, when device roles
are decided, and if the owner rules any point §14 lists as this decision's own otherwise.

## Alternatives considered

- **A power as holding a thing, a third check on every call.** The coordinator's first frame;
  replaced by the owner's: powers are about who may make which hub commands, as permissions are
  about tool calls (§2:3).
- **Each power its own grant scoped to one thing** (ADR-0367 §7:1). A row carries no thing
  (ADR-0415 §4:11); whose thing a command acts on sorts its kind instead (§3:6).
- **Holders as a check of their own.** Put aside for a fact that sorts a kind (§3:8).
- **Superseding ADR-0298 §3:2 for commands.** Not taken: the hub's own machine is its runner's,
  and it keeps the tables from ever being locked (§3:11).
- **The device's command role as the gate.** It cannot tell a locked phone from a kitchen tablet;
  rows with a sureness can (§3's note).
- **Only people hold powers.** Put to the owner and amended by them: entities are the same as
  people (§5:1).
- **A row at confirmed on a kind of command.** With no way to confirm a command, it would be a
  "never" (§3:9).
- **Taking the deleter's stamp off the record.** It would widen the record to whoever its other
  stamps let see it, and take a voice out of it with no vouch (§9's note).
- **`forget` as a withdrawal of the caller.** This decision's third draft; it would take a
  permanent erase from the owner with no word of theirs, against ADR-0073 §5 and §7 and ADR-0177 §5
  (§9:14).
- **A withdrawn mark on the stamp.** The coordinator's ruling on the first review; no `Viewers`
  value says "anyone but the deleter", and joining scores would bring sight back (§9's note).
- **Counting Unknown's and the hub's holds as none.** Tried in this decision's first draft; it made
  a record never deleted from, such as a stranger's message, viewerless (§9's note).
- **A manager's powers as rows.** The coordinator's brief; a row carries no thing, so it would reach
  every managed person alike (§7's note).
- **A row that stands when its giver stops holding its kind.** This decision's first draft;
  replaced by ADR-0367 §7:4's and §7:11's merged lapse, restated in rows (§7's note).
- **Giving the owner a row on a split tool's other kind.** Not taken: the owner may not act
  through another person's things on the authority of a model's call, and the kind starts with no
  rows (§4:4).
