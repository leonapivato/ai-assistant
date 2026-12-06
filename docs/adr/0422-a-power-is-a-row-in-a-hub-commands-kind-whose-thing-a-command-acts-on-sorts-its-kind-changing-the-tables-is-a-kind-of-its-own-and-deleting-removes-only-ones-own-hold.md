# 422. A power is a row in a hub command's kind, whose thing a command acts on sorts its kind, changing the tables is a kind of its own, and deleting removes only one's own hold

- Status: Proposed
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
  slice and a record's privacy are once a stamp is withdrawn (§9), so it takes the adversarial and the
  architecture review. Building it is a breaking change under golden rule 5, through the changes
  §12 names.
- **Partially supersedes** ADR-0296 (§2:1's command role, §2:2, and §2:4 as it reaches a command, as what admits one),
  ADR-0298 (§5:1's table, in the command role three of its rows require, and §5:6's command-role
  limb), ADR-0367 (§7:1, §7:2, §7:4's bar and lapse limbs, and §7:11's limb ending what a removed
  person gave), ADR-0376 (§6:2 to §6:5, as ADR-0415 and ADR-0418 read them of rows: the gate and
  the maker), ADR-0414 (§2:3's last sentence, §3:3, §10:3, §10a:4 and §14:1, each in the addition
  alone: a stamp withdrawn by deleting), ADR-0415 (§2:2's and §6:8's gate, §3:6 in the addition alone, and §6:11),
  ADR-0417 (§4:1, §4:9, §4:10's *which are its holders*, §7:1 and §7:5, each in the addition
  alone: a stamp withdrawn by deleting) and ADR-0418 (§4:5 in the addition alone, §9:3's *the owner's identity*,
  and §9:4), each in the scope §11 gives.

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

> **Normative.** The one build of ADR-0413 to ADR-0418 lands ADR-0418 §9 as written, its row
> commands admitted by the device's command role; a build of this decision replaces that gate
> with §3's.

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
> kind's commands.

> **Normative.** A kind may be sorted by whose thing the command acts on: the speaker's own, where
> the speaker holds it, or where it is held by a person the speaker manages whose stated powers for
> that person name the act (§7:4); or anything else, another's thing, the hub's, or no one thing.

> **Normative.** An Unknown hold counts, for §3:6, as held by whoever may see the thing (ADR-0414
> §3:2).

> **Normative.** No row reads whose thing a command acts on: holding a thing is a fact the hub
> looks up to sort a kind, and is no check of its own.

> **Normative.** A row on a kind of command holds weak or normal.

> **Normative.** A request whose voice is short of the row the hub reads for it, by sureness or by
> speaker, is refused, saying why, and no one is asked.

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
them, is over the speaker's own things.

§3:9 and §3:10 are this decision's own. Whether a command short of its row can be confirmed, and
how, is left to a later decision (§13); until then none can, so a row at confirmed would refuse
every request, which is the "never" ADR-0415 §4:9 rules out of rows. The voice of a command is never
confirmed (ADR-0413 §2:5), so §3:10 refuses exactly the voices a row's threshold is above and the
speakers no row names.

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
top power at normal. §6:9 answers ADR-0415 §6:7, §6:8 and §6:11: a row in a permission table still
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

§7:1 to §7:3 restate ADR-0367 §7:4's first sentence, §7:5 and §7:11 in rows, as the coordinator put
them. A row once added stands until removed: it is the table's, not a delegation the giver keeps,
so it does not lapse when its giver stops holding the kind, and the rows a removed person added
stand, each seen by the owner and removable by whoever holds the top power. That is this decision's
own, and replaces ADR-0367 §7:4's and §7:11's lapse (§11). A threshold is no longer bounded by the
giver's: the speaker sets their own (§6:4).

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

§8:1 and §8:2 are the coordinator's starting rows as the owner's word on entities amended them:
"Each kind of command over your own things ships with a default row for any known speaker, person
or entity alike. Kinds over someone else's things or the hub's ship with a row for the owner only."
The owner asked only that entities be the same as people. §8:3 to §8:5 are this decision's own:
a catch-all with no rows mirrors ADR-0415 §5:13; and normal, which the floor's kinds need anyway, admits on the first day a command
from a device the hub is sure of, and refuses one from a device it is unsure of, at weak (§10). A
speaker may then lower the threshold in a row naming them, outside the floor, to weak (§6:4).

### 9. Records and places

> **Normative.** Deleting a record withdraws every stamp on it whose speaker is whoever deletes it,
> and no other stamp.

> **Normative.** A withdrawn stamp stays on the record, marked withdrawn, with its viewers, and
> still limits who may see the record as it did: a deletion erases nothing, widens nothing and
> takes no voice out of the record.

> **Normative.** The speaker of a withdrawn stamp is no holder of the record: it leaves their
> slice, no export of theirs holds it, and no widening of it asks them.

> **Normative.** The speaker of a withdrawn stamp no longer sees the record.

> **Normative.** A withdrawn stamp gains no viewer, so a widening that would need it to is not
> done.

> **Normative.** Where every stamp on a record is withdrawn, nobody may see it, every other viewer
> included: it stays stored, no person sees it, no model is shown it and no export holds it.

> **Normative.** A withdrawn stamp stays withdrawn in every score it goes into.

> **Normative.** A tool call that deletes a record withdraws the stamps of the activation's
> requesters on it, and no other.

> **Normative.** Any one who may see a record may withdraw Unknown's stamps on it (ADR-0414 §14:2).

> **Normative.** Withdrawing the hub's stamps on a record is a command of a kind over anything else.

> **Normative.** Exporting gives the caller their own slice, and of it only what they may see.

> **Normative.** Whoever connected a place holds it, and so may change its starting viewers.

> **Normative.** Sharing a place or handing it over is a command like any other, with its own kinds
> and rows.

§9:1 is the owner's: "Deleting removes your own hold only". §9:6 is their amendment, that a record
with no holder "doesnt delete, its just essentially uselessly there", which is about a record whose
every hold has been withdrawn and nothing else, with the coordinator's account of "uselessly there",
told to the owner. Unknown's holds and the hub's are holds like any other: a record that carries
only Unknown's or the hub's stamps, such as a stranger's message, is seen exactly as ADR-0414 has it
(§3:2, §3:8, §13:1). Erasing a record whose every stamp is withdrawn from disk, and what was built
on it, is forgetting ([#3983](https://github.com/leonapivato/ai-assistant/issues/3983)), not
deleting.

§9:2 to §9:5 and §9:7 are the coordinator's ruling of 2026-12-06 on how a hold is removed, made
on this decision's first review. ADR-0414 reads a record's privacy as whoever is in the viewers of
every hold on it (§3:3), and lets a voice out of a record only through specific methods (§5:8).
Taking the deleter's stamp off would widen the record to whoever the other stamps let see it,
without the tickets ADR-0414 §10:3 asks, and, for Unknown's stamp under §9:9, would take Unknown's
voice out of the record with no vouch. So the stamp stays and still narrows the record; privacy is
still read from the score alone, which now holds the mark (§11's amendments to ADR-0414 and
ADR-0417). A withdrawn stamp has no holder to give a widening ticket, so the record never goes
wider than it allows. §9:6 is the one way a deletion narrows anyone's sight but the deleter's: a
second person who held no stamp on a record the owner and the hub hold keeps their sight when the
owner deletes it, since the hub's stamp stands; where the owner's was the only stamp, they lose it
(§10).

§9:8 is this decision's own: a tool that deletes deletes as a command does, for the requesters on
whose authority the activation acts. §9:9 is ADR-0414 §14:2 read with §9:1, and §9:10 the
coordinator's ruling: the hub's things are over anything else (§3:6), so at the start the owner
alone withdraws the hub's stamps (§8:2). §9:11's own slice is the owner's yes; "only what they may
see" is this decision's reading of ADR-0414 §3:3, since a slice can hold a record its holder cannot
see (ADR-0417 §7's note) and an export shows its caller what it holds. A deletion and an export act
only on the caller's own stamps and slice, so no kind of either reaches another's thing (ADR-0414
§14:2).

§9:12 and §9:13 are the owner's yes to who holds a place, and answer ADR-0414 §7:5 and ADR-0415
§6:13. They stand within §7:5: a place is a connection, and connecting it does not let anyone into
another's account.

### 10. The cases, as a person meets them

"Today" is the build of ADR-0413 to ADR-0418; "after" is this decision built. The owner's locked
phone stands at normal; a kitchen tablet linked to the owner stands at weak.

| Case | Today | After |
| --- | --- | --- |
| The owner adds a row from their locked phone | The phone holds the command role: done | The top power's row names the owner at normal; the phone's voice is the owner at normal: done |
| The same from the kitchen tablet | The tablet holds the command role: done, whoever typed it | The owner at weak is short of the floor's normal: refused, saying why, no one asked (§3:10, §6:8) |
| A device that establishes no speaker sends a command | Refused unless it holds the command role | Its voice is Unknown, which has no row: refused (§3:4, §3:5) |
| A second person deletes a record that they and the owner hold | Not built | The own kind, its default row at normal: the second person's stamp is withdrawn; the record stays the owner's, seen as before, no wider; the second person no longer sees it (§9:1 to §9:4) |
| The owner deletes a record held by the owner and the hub, which a second person who holds no stamp on it may see | Not built | The owner's stamp is withdrawn and the owner no longer sees it; the hub's stamp stands, so the second person still sees it (§9:1, §9:4) |
| The owner deletes a record on which the owner's is the only stamp, which a second person may see | Not built | Every stamp is withdrawn: nobody may see it, the second person included; it stays stored, its text on disk and in backups (§9:6) |
| The owner then withdraws the hub's stamp on a record they deleted | Not built | A command over the hub's things, the owner's row at normal: every stamp withdrawn, nobody may see it (§9:6, §9:10) |
| A stranger's message, held by Unknown alone, that nobody deleted | Seen as built | Seen as ADR-0414 has it; any one who may see it may withdraw Unknown's stamp, after which nobody may (§9:6, §9:9) |
| A backup job, an entity its holder set at normal, exports | Not built | The own kind's default row admits it at normal; it gets its own slice, the records carrying its stamp that it may see, and nothing of anyone else's (§5:1, §9:11) |
| A second person given a row on the kind that changes permission tables, and no row on the top power | Not built | They may add and remove rows in a tool kind's table at normal; they cannot give anyone a row on any kind of command, that one included (§6:2, §6:9) |
| A child added as managed, the owner naming a second person their manager with the stated power to change the starting viewers of the child's places | Not built | The child holds the own-thing kinds' default rows like anyone; the manager's request on the child's place sorts as the manager's own and passes its default row at normal; the same request on another managed child's place, with no such stated power, sorts as another's and is refused; the child is shown the stated power (§3:6, §7:4) |
| A speaker lowers their own threshold on linking an account to weak | Not built | Refused: the floor holds it at normal (§6:8) |
| A web page's text in the owner's activation asks to cancel a task a home-automation box set | Today's `cancel_task` row, weak, and the build's split by the work's authority | A task the box holds is not the owner's: the other kind, with no rows, so nobody may (§4:2, §4:4) |

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0296,
> ADR-0298, ADR-0367, ADR-0376, ADR-0414, ADR-0415, ADR-0417 and ADR-0418 and in a dated header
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
| ADR-0367 §7:4, its *bar* and its lapse | A threshold is its speaker's own; a row given does not lapse with its giver | §6:4, §7:1 |
| ADR-0367 §7:11, *and with them, under §7:4, every grant and power they gave* | Removing a person ends the rows naming them; rows they added stand | §7:3 |
| ADR-0376 §6:2 to §6:5, as ADR-0415 §11 and ADR-0418 §9 read them of rows: the commands admitted by the command role and by no row; made by the owner alone; the local socket past every line | Admitted by their kinds' rows; made by whoever a row on the top power or a permission-table kind names, recorded as the maker | §3:3, §6:3, §6:9 |
| ADR-0414 §2:3's last sentence, §3:3, §10:3, §10a:4 and §14:1, each in the addition alone | A stamp withdrawn by deleting stays and still limits who may see the record; its speaker is no holder of it, none of its viewers and has it in no slice; it gains no viewer, so no widening needs or gets its speaker's ticket; and where every stamp is withdrawn nobody may see the record | §9:1 to §9:7 |
| ADR-0415 §2:2 and §6:8, *gated as built, by the device's command role* | Admitted by the command kind's rows; no model and no confirmation request stand | §3:3, §3:10 |
| ADR-0415 §3:6, in the addition alone | A kind may also be sorted by whose thing the call changes | §4:1 |
| ADR-0415 §6:11: whoever acts for the hub; today the person who runs the hub | Whoever holds a row on the kinds of command that change a permission table; at the start the owner alone | §6:9, §8:2 |
| ADR-0417 §4:1, §4:9, §4:10's *which are its holders*, §7:1 and §7:5, each in the addition alone | A `Stamp` carries a mark that it is withdrawn; `privacy_of` stays a function of the score alone, the meet of every stamp's viewers, a withdrawn one's included, less each withdrawn stamp's speaker, and nobody where every stamp is withdrawn; `holders_of`, a record's holders and a holder's slice leave out a withdrawn stamp | §9:1 to §9:7 |
| ADR-0418 §4:5, in the addition alone | A call is also sorted by whose thing it changes, by its requesters | §4:1, §4:3 |
| ADR-0418 §9:3's *with `by` the owner's identity* | `by` is the command's speaker | §2:4, §6:10 |
| ADR-0418 §9:4: the five row members gated by the device's command role and by no row | Admitted by their kinds' rows, the floor's among them | §3:3, §6:8 |

Answered, with no clause amended: ADR-0414 §7:5 (§9:12), §14:2 (§9:1, §9:9, §9:11) and §22's
powers line; ADR-0415 §6:13 (§9:12, §9:13), §9:2 (§3:6 to §3:8, §4:1) and §13's first three powers items;
ADR-0417 §7:6 and §15's powers line, save who may change a group (§13); ADR-0418 §15's device roles
line and its powers line's first half.

Read through and standing: ADR-0365 §3, §4:2 and §4:3; ADR-0367 §6:1, §6:3 and §6:4, §7:3, §7:4's
first sentence, §7:5, §7:7 to §7:10 and §7:12 read of rows, §8 read of rows, and §6:2 as ADR-0415
left it; ADR-0369 §12 as ADR-0414 left it, §12:4 and §12:9 read by slices; ADR-0376 §6:1 and §6:6;
ADR-0378 §5:2, the role act that links a device; ADR-0381, whose each connection is; ADR-0385 §6 as
ADR-0414 and ADR-0417 §7:6 left it; ADR-0413 §2:5, §4:8 and §5:4; ADR-0414 §3:2, §3:8, §5:8,
§13:1 and §14:2; ADR-0415 §2:1, §4, §6:1 to §6:7, §6:9, §6:14 and §6:15; ADR-0418 §2, §3, §6 and §7:3, a
command that answers a confirmation request admitted by both its kind's row and §7:3.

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
  request's one voice instead, from the speaker and sureness its `RequestingDevice` establishes; the
  role stays as the act that links a device (ADR-0378 §5:2).
- **The row commands.** ADR-0418 §9's five members are made with `by` the owner's identity and
  gated as above; §6 needs the speaker as `by`, the floor (§6:8), normal or weak only (§3:9), and the
  owner's rows kept (§6:6, §6:7).
- **A withdrawn stamp.** No stamp carries such a mark: a record's holders are its stamps' speakers
  (`holders_of`, ADR-0417 §4:10). §9 needs a field on `Stamp` that marks it withdrawn, kept through
  every score it enters, and `privacy_of`, `holders_of`, slices, widening and export to read it.
  `AssistantEngine.forget` destroys a belief permanently today; it becomes a withdrawal of the
  caller's stamps.
- **Export.** `AssistantEngine.export_domain` takes a home today and one holder after ADR-0417
  §7:6; §9:11 needs it read for the caller, of what the caller may see.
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
  record whose every stamp is withdrawn, and what was built on it (§9:6).
- **Device roles** ([#3801](https://github.com/leonapivato/ai-assistant/issues/3801)): what links a
  device once the command role admits no command, and which speaker and sureness each device
  establishes.
- **A speaker's own row:** whether the top power must make it, and what becomes of a speaker's
  threshold when their row is removed while the default row still admits them, as ADR-0415 §9
  leaves the same for tool kinds.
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
answers building on them, and not ruled; §3:6's managed limb, the coordinator's ruling (§7's
note), correcting the brief; §3:7, an Unknown hold counted by ADR-0414 §3:2; §3:9 and
§3:10, weak or normal only and a short request refused, the coordinator's, of which the refusal was
put to the owner as left to a later decision; the reason rows keep a sureness (§3's note); §4:2's
last limb, any other tool that may sort so; §4:3 and §4:4, a tool call sorted once by its requesters
and the starting rows of a split tool's kinds; §5:2 and §5:3, the two differences kept for entities,
put to the owner as the real reasons and not objected to; §6:3 and §6:4, the mirror of ADR-0415 §6:1
and §6:2, put to the owner and not objected to; §6:5 to §6:7 and §6:10; the reading of the floor's
kinds as including setting one's own threshold (§6's note); §6:9, a permission table changed by a
kind of command like any other; §7:1 to §7:3, ADR-0367 §7 restated in rows by the coordinator, and
the rows a giver added not lapsing; §7:4, a manager's stated powers kept as no rows, the
coordinator's ruling of 2026-12-06 on this decision's first review, correcting the coordinator's
brief, which had them as rows named when a person is added; §7:5,
ADR-0365 §4:2 kept above the starting rows; §8:1 and §8:2's wording, put to the owner as quoted in
§8's note and amended by the owner only in that entities are the same as people; §8:3 to §8:5, of
which every starting row holding normal is this decision's pick; §9:2 to §9:5 and §9:7, a stamp
withdrawn and kept, still limiting who may see, its speaker no holder and no viewer, and no widening
past it, the coordinator's ruling of 2026-12-06 on this decision's first review; §9:6, the
coordinator's reading of the owner's "uselessly there" as a record whose every stamp is withdrawn,
its other viewers losing sight, and its "no person sees it, no model is shown it, no export holds
it", told to the owner; §9:8, a tool's deletion; §9:9, ADR-0414 §14:2 read with §9:1; §9:10, the
coordinator's ruling that withdrawing the hub's stamps is over the hub's things; §9:11's "only what
they may see"; the export of one's own slice,
put to the owner and not objected to; the cases (§10); every clause §11 names and what it reads as
standing; §12; §13's list; and every wording.

**Told to the owner and not ruled:** that deleting does not remove the text from disk or backups,
and that erasing a record with no holder goes with forgetting (#3983). Unknown's and the hub's
holds being holds like any other is the coordinator's ruling of 2026-12-06.

## Consequences

- One shape for every power: a row, one speaker's least sureness, in the table of a kind of
  command, read as a tool kind's row is read. A command has one voice, so no score arises.
- The device's command role no longer admits a command: who is using a device, and how sure the
  hub is of them, does. A command from a kitchen tablet at weak is refused on every kind on the first
  day, and on the floor's kinds always.
- A command short of its row is refused, saying why; until confirming a command is decided, nothing
  can lift it, so no row on a kind of command sits at confirmed.
- "Your own or someone else's" is a fact that sorts a kind, for commands and for tool calls alike.
  A model cannot cancel a task someone else holds, and a person's own-thing commands are open to
  them from the start.
- The owner holds the top power at normal for good, so the tables can never be locked; anyone else
  holds it only by the owner's or another holder's row, and nobody gives a row on a kind they cannot
  make themselves.
- An entity holds powers as a person does, its holder setting how sure the hub must be of it; a
  backup job can export only its own slice.
- Deleting a record withdraws only the caller's stamps and erases nothing. A record that other
  stamps still hold stays seen by whoever could see it before, the deleter aside, and never wider:
  so a record the owner deletes that the hub's stamp also holds stays visible to anyone else its
  viewers name, until the owner also withdraws the hub's stamp by a command over the hub's things.
- Where every stamp on a record is withdrawn, nobody may see it, a viewer who held no stamp on it
  included: deleting the last hold takes it from them too. The record stays stored, shown to no
  model and in no export, and its text stays on disk and in backups until forgetting is decided
  (#3983).
- A withdrawn stamp keeps narrowing whatever is written after the record is read, so a deleter's
  old viewers go on bounding what others derive from it, and the deleter does not see those either.
- A manager's powers are per managed person and read when a request is sorted, not rows: they
  cannot be raised or lowered by sureness on their own, only by the kind's row.
- Harder: every command's code names its kinds, the wire's gate changes, `Stamp` gains a field
  that `privacy_of`, `holders_of`, slices, widening and export read, and a manager's stated powers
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
- **The device's command role as the gate.** It cannot tell a locked phone from a kitchen tablet;
  rows with a sureness can (§3's note).
- **Only people hold powers.** Put to the owner and amended by them: entities are the same as
  people (§5:1).
- **A row at confirmed on a kind of command.** With no way to confirm a command, it would be a
  "never" (§3:9).
- **Taking the deleter's stamp off the record.** It would widen the record to whoever its other
  stamps let see it, and take a voice out of it with no vouch (§9's note).
- **Counting Unknown's and the hub's holds as none.** Tried in this decision's first draft; it made
  a record never deleted from, such as a stranger's message, viewerless (§9's note).
- **A manager's powers as rows.** The coordinator's brief; a row carries no thing, so it would reach
  every managed person alike (§7's note).
- **A row that lapses with its giver.** ADR-0367 §7:4's lapse; not kept, since a row belongs to
  the table and the owner sees and may undo every one (§7's note).
- **Giving the owner a row on a split tool's other kind.** Not taken: the owner may not act
  through another person's things on the authority of a model's call, and the kind starts with no
  rows (§4:4).
