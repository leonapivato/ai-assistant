# 418. A call is sorted into a kind whose stored table each voice is read against, its requesters are stored, and a call short of its rows asks the requesters who could confirm

- Status: Partially superseded by ADR-0422 (§4:5, in the addition alone: a call is also sorted by whose thing it changes, by its requesters; §9:3's *with `by` the owner's identity*: `by` is the command's speaker; §9:4: the row members are admitted by their kinds' rows, the floor's among them, and not by the device's command role) and ADR-0423 (§2:2, §4:1's *`CATCH_ALL_KIND` among them*, §4:5's *and into `CATCH_ALL_KIND` where it cannot be sorted*, §4:8's last limb and §3's `any` entries with no rows: no catch-all kind, a call the sorting cannot read a broken call, the constant renamed `SOLE_KIND`; §6:19's *and its `deny_at_risk` and `deny_at_reversibility` rules stay as built*: retired; §6:22: gone) and ADR-0441 (§6:1, in *the activation's score*: the activation's score taken together with live stamps of each sender as taken in and of a relay mark; §7:1, in *the asking call's addressees as §6:8 found them*, between the second half's second and third changes: the one person the build asks; §10:1, in *leaving no reader of it*, and §10:3, in *no caller reads ... `tap_runs_for` or `check_call`*: the offer's weighing and its ceiling keep the built pieces until the lane that removes the authority filter) and ADR-0444 (§3:9, in the addition alone: `RowRefusal` also holds `unknown_viewer`, answered by the command that sets a kind's audience alone) and ADR-0458 (§6:5 and §6:6, in the addition alone: `FixedGround` also holds `holder_ticket`, carrying the widening tool's own rule on its holders' tickets and found by that tool's code alone)
- Date: 2026-12-06
- Scope: the second contract decision of the one build of ADR-0413, ADR-0414 and ADR-0415, the
  one ADR-0417 calls "the check decision". It fixes the types, Protocol members and stored shapes
  a build of the authority check and the permissions tables needs, and decides nothing about how
  the product behaves that ADR-0413, ADR-0414 and ADR-0415 have not decided. It states its status
  and scope (§1); a kind, a row and a table (§2); the table store (§3); a tool's kinds (§4);
  requesters (§5); the check (§6); the confirmation request (§7); a model lowering its requester
  (§8); the row commands (§9); a rule for the length of the build (§10); then worked examples
  (§11), the contract surface (§12), earlier decisions (§13), what building it would need (§14),
  what it leaves (§15), the questions for the owner (§16) and whose each point is (§17).
- Authorization: the owner's words to the coordinator on 2026-12-06 (UTC), "do the one build, no
  milestone needed, can you ratify when the permissions is done and work overnight": one build of
  ADR-0413, ADR-0414 and the permissions decision, under no milestone. The coordinator assigned
  0418 and ratifies this decision under that instruction and the owner's standing delegation of
  2026-10-21; the owner has not read it and is told what it accepted. The owner ruled none of its
  types, members or shapes: **every rule below that is not a quotation of a merged clause or of
  the owner is this decision's own** (§17).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code, and builds, wipes and migrates nothing. It decides `core/types.py` values and one function,
  a new Protocol and the retirement of another, members of `AssistantEngine`, the meaning of
  `ActionPolicy`'s obligations, and the stored shape of the line store's file, the plan store's
  tasks and requests and the episode's processing record (§12), so it takes the adversarial and
  the architecture review. Building it is a breaking contract change under golden rule 5, landed
  by later lanes, each a triad change where it touches a Protocol (§14).
- **Partially supersedes** ADR-0016 (§1's `ToolDefinition` field list, in the addition of a
  declaration's kinds alone, and its required-field clause in the application to that one field
  alone), in the scope §13 gives. It amends nothing else and supersedes nothing else.
- Partially superseded: 2026-12-06 by [ADR-0422](0422-a-power-is-a-row-in-a-hub-commands-kind-whose-thing-a-command-acts-on-sorts-its-kind-changing-the-tables-is-a-kind-of-its-own-and-deleting-removes-only-ones-own-hold.md) — §4:5, in the addition alone: a call is also sorted by whose thing it changes or removes, read once by the activation's requesters (ADR-0422 §4:1 to §4:4). §9:3's *with `by` the owner's identity*: `by` is the command's speaker (ADR-0422 §2:4, §6:10). §9:4: the row members are admitted by the rows of their kinds, read for each request's one voice and under the floor, and not by the device's command role (ADR-0422 §3:3, §3:10, §6:8). The one build of ADR-0413 to ADR-0418 lands §9 as written, and a build of ADR-0422 replaces its gate (ADR-0422 §1:3). Every other clause stands. This replacement takes effect on ratification of ADR-0422. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-06 by [ADR-0423](0423-three-rules-go-authority-reads-the-activations-score-alone-every-call-falls-into-one-of-its-tools-kinds-and-the-policys-two-refusal-settings-retire.md) — §2:2: no capability has a catch-all kind, and the `core` constant is renamed `SOLE_KIND`, the name of a one-kind tool's kind, its value `any` unchanged (ADR-0423 §3:1, §3:7). §4:1's *`CATCH_ALL_KIND` among them*, §4:5's *and into `CATCH_ALL_KIND` where it cannot be sorted* and §4:8's last limb: a declaration's `kinds` names the kinds its calls are sorted into and no other, and a call its sorting cannot read, or sorts into a kind its declaration does not name, is a broken call, coming back not done before any table is read (ADR-0423 §3:1 to §3:3). §3's table: the `any` entries with no rows for `send_text`, `remember_fact` and `spawn_task` go (ADR-0423 §3:5). §6:19's *and its `deny_at_risk` and `deny_at_reversibility` rules stay as built*, with §6's table row on them: both settings and their rules are retired (ADR-0423 §4:1, §4:2); §16's question 3 is answered, and its question 4 answered that §3:15 stands. §6:22: gone; a call is checked for authority on the activation's score alone, and §6:23 stands (ADR-0423 §2:1, §2:2). Every other clause stands. This replacement takes effect on ratification of ADR-0423. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0441](0441-for-the-length-of-the-build-the-checks-swap-is-cut-in-three-and-reads-what-adr-0418s-check-leaves-open.md) — for the length of the build alone. §6:1, in *the activation's score*: Q2c's caller hands `check_authority` the activation's score taken together with live stamps it stores nowhere, one for each sender as read when its input was taken in and one of Unknown where a relay mark stands, so the relay mark's voice and the take-in bound reach the check (ADR-0441 §4). §7:1, in *the asking call's addressees as §6:8 found them*: between lane Q's second half's second and third changes a request's addressees are the one person the build asks (ADR-0441 §2:3). §10:1, in *leaving no reader of it*, and §10:3, in *no caller reads ... `tap_runs_for` or `check_call`*: `could_use`'s weighing and the offer's ceiling keep reading the built pieces until ADR-0420's lane PT (ADR-0441 §9). Every other clause stands. This replacement takes effect on ratification of ADR-0441. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-08 by [ADR-0444](0444-for-the-length-of-the-build-the-way-out-is-cut-in-five-and-reads-what-adr-0420s-way-out-leaves-open.md) — §3:9, in the addition alone: `RowRefusal` also holds `unknown_viewer`, the identity store holding no identity for a person a viewers value names, answered by `AssistantEngine.set_kind_audience` alone and never by the store (ADR-0444 §3:3, §4:2). The six values §3:9 names stand. Every other clause stands. This replacement takes effect on ratification of ADR-0444 and binds from the merge of the change that adds the value, its PO-b (ADR-0444 §2:3). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-12 by [ADR-0458](0458-for-the-length-of-the-build-widening-and-vouching-are-cut-in-eight-and-read-what-adr-0420s-widening-and-vouching-leave-open.md) — §6:5 and §6:6, in the addition alone: `FixedGround` also holds `holder_ticket`, which carries ADR-0415 §7:3's rule, the widening tool's tickets from the holders of the record it widens, and is none of ADR-0415 §7:1's grounds, which stay two; it is found by the widening tool's code alone wherever the widening needs a holder's ticket and the call holds none, makes the call ask whatever its row says, and is answered by a ticket as the other two are (ADR-0458 §4:1, §4:2). The two members §6:5 names stand, and so does the rest of §6. Every other clause stands. This replacement takes effect on ratification of ADR-0458 and binds from the merge of the change that adds the member, its PW-a0 (ADR-0458 §2:2). This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Amended: 2026-12-12 by [ADR-0458](0458-for-the-length-of-the-build-widening-and-vouching-are-cut-in-eight-and-read-what-adr-0420s-widening-and-vouching-leave-open.md) — unmarked text a fact makes false. §6's note, *The fixed grounds are ADR-0415 §7:1's two*, reads with the record above: ADR-0415 §7:1's grounds are `FixedGround`'s first two members, and its third, `holder_ticket`, carries ADR-0415 §7:3's rule and is no ground of §7:1's (ADR-0458 §4). No marked clause or ratified text below is rewritten; this line's `Status` carries the leading `Partially superseded by` token, so under ADR-0082 §2 no qualifier for this amendment is written there. The amendment takes effect on ratification of ADR-0458.

## Context

ADR-0413 states the authority rules: every voice of a score is checked against the requirement
for its speaker, a trusted entity's voice is skipped, a call short of its requirement takes one
confirmation request to the requesters who could make it at confirmed, and a model may lower its
requester. ADR-0415 makes a permission a row in a kind's table, read in a fixed order, and makes
the build's ways of asking starting rows. ADR-0414 adds a shortfall on privacy as one more ground
on which a call requires confirmed. ADR-0417 fixes the stamp, the score, viewers, the speaker and
the requesters value, and leaves to "the check decision" how requesters are found, what reads
`confirmed`, `InputSender`, `WorkFacts`, a task's author fields, a request's addressees and its
tap (ADR-0417 §15), and to "the permissions decision's build" a line's and a grant's `bar`, every
row, and a kind's audience, stored as `Viewers`. This decision is both.

**What is built today**, read at `main` `c4af52864`. A permission is a **line**: `PermissionLine`
and `LineParts` in `core/types.py`, kept by `PermissionLineStore` in `core/protocols.py`,
implemented by `SqlitePermissionLineStore` in `permissions/lines.py` over `permission_lines.db`,
labelled `PERMISSION_LINES_SCHEMA_VERSION` = 1. Each tool's declaration carries a
`DefaultGrant` (`how`, a `GrantHow`, and `bar`, a `Sureness`) in `ToolDefinition.default_grant`,
which is optional by ADR-0380's exception to ADR-0016 §1. Each kind of connection that takes a
text declares a reply line, `ConnectionKind.reply_bar` in `orchestration/channel_kinds.py`.
`check_call` in `orchestration/permission_check.py` decides one of ADR-0379 §3:1's outcomes
(`CheckOutcome`, `CheckOutcomeKind`) for one `CheckedFor`; `runs_for` in
`orchestration/say_check.py` lists whom it runs for, and `worked_out` joins them, deciding since
`SAY_CHECK_MODE` is `DECIDE` in `app/composition.py`; each call's record keeps a `CallCheck` of
`CheckRun`s in `RecordedCall.check`. A work's facts are `WorkFacts` (`for_whom`, a `WorkFor`;
`authority`, a `WorkAuthority`; `level`), stored on `EpisodeProcessingRecord.facts` and
`JoinedInput.facts`, worked out in `orchestration/work_facts.py` by `_own_words`,
`_carries_its_authors`, `_authority`, `_in_advance` and `check_runs_for`; a message's sender is an
`InputSender` (`person`, `level`, `links_unread`). A task records `person`, `author` (a
`ScheduledTaskAuthor`), `author_person`, `setting_level` and `setting_connection`. An approval
request records `person` and its answer an `ApprovalTap` (`who`, `at`, `person`, `level`), and
`tap_runs_for` checks a ticket's call for the tapper at the tap's level. After the check,
`AuthorizingStage` asks `ActionPolicy.decide` and records the ruling in the audit trail
(`PermissionDecision`, which embeds the whole `ToolDefinition`, ADR-0021 §1); the default policy,
`ThresholdActionPolicy` in `permissions/policy.py`, returns `CONFIRM` on its `_DISCLOSURE_FLOOR`,
its `_UNKNOWN_COST_FLOOR` and its `confirm_at_risk` and `confirm_at_reversibility` rules, and
`DENY` on its `deny_at_risk` and `deny_at_reversibility` rules, which ship unset. The register is
`ALWAYS_NEEDS_APPROVAL` in `orchestration/approval_rules.py`, read through `approval_rule` by
`_needs_you_by_rule` in `orchestration/authorizer.py` and by planning's hint in
`orchestration/planning.py`. The audit trail resolves an `ALLOW`'s `authorised_by` against the
line store (`_resolve_line` in `permissions/audit.py`, ADR-0367 §4:6). A `send_text` call is
checked by `_text_ruled` and never ruled by the policy. The required `upgrade` job's store list,
`scripts/upgrade_stores.py`'s `STORES`, holds a `permission_lines` entry, and its coverage rule
fails on a file the head leaves unclaimed or a store the base wrote and the head does not check.

**Words** are ADR-0413's, ADR-0414's, ADR-0415's and ADR-0417's: a voice, a speaker, sureness,
a score, Unknown, a requester, a confirmation request, a ticket, a stamp, viewers, a kind, a row,
the default row, Unknown's row, a kind's table, a threshold, starting rows, a known speaker. The
**privacy-in-use decision** is the later contract decision of this build that implements ADR-0414
§6 to §11 and §15. The **last lane** is ADR-0417 §9:6's. The lanes this decision names are §14's:
**T** (the table store), **R** (rows decide), **Q** (the new check) and **M** (the model's
lowering). A bare section reference, such as §4:2, is to this decision. Examples name the owner,
a second person, a web page and a weather service.

## Decision

We will name a kind by its capability and a name, keep each kind's table of rows in a store that
records every change, read one row per voice in ADR-0415's order by one pure function, have each
declaration name its kinds and its code sort each call into one, store a work's and a task's
requesters, check every voice of the score that authority does not skip against its row with the
fixed grounds beside the table, ask the person requesters who could make the call at confirmed,
check a ticket's call for its confirmer at confirmed, let understanding lower its requesters by one
field, replace the four line commands with row commands, and land all of it in lanes that each
swap one mechanism whole.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision builds, wipes, migrates and re-labels nothing, and changes no rule
> of ADR-0413, ADR-0414, ADR-0415, ADR-0416 or ADR-0417: where a type here would read a merged
> clause one way rather than another, the clause governs.

> **Normative.** This decision decides nothing of privacy in use: where a type here is consumed by
> the check against a kind's audience, by widening, by vouching or by what a model is shown, it is
> defined here and used as the privacy-in-use decision rules.

### 2. A kind, a row and a table

> **Normative.** A **kind** is one `core` value, `CallKind`: a `capability` and a `name`, each a
> `VisibleIdentifier`, two kinds being equal exactly where both are; a kind belongs to its
> capability, so every declaration of one capability names the same kinds.

> **Normative.** Every capability's catch-all kind is named by one `core` constant,
> `CATCH_ALL_KIND`, whose value is `any`.

> **Normative.** A row names its speaker by one `core` value, `RowFor`: a person's or an entity's
> identifier under ADR-0417 §3:1's scheme; `ANY_KNOWN_SPEAKER`, the one member of a `core` enum
> `AnyKnownSpeaker`, for the default row; or ADR-0417's `UNKNOWN`, for Unknown's row.

> **Normative.** No `RowFor` names a group, and none names `HUB_ENTITY_ID`.

> **Normative.** A **row** is one `core` record, `Row`: an `id` the store mints and never reuses,
> its `kind`, its `subject` (a `RowFor`), its `threshold`, `made_by` and `made_at`, and
> `removed_by` and `removed_at`, set together exactly where it was removed.

> **Normative.** A row's threshold is `weak`, `normal` or `confirmed` where its subject is a
> speaker or the default row, and absent exactly where its subject is Unknown.

> **Normative.** A row never changes: a new threshold is the standing row removed and a new row
> made, in one step, so that an identifier names one threshold for as long as the store keeps it.

> **Normative.** Unknown's row stands for "Unknown may", and "Unknown may not" is the absence of
> a standing row for Unknown.

> **Normative.** A kind's standing rows are one `core` value, `KindTable`: its `kind` and its
> standing `rows`, at most one naming each speaker, at most one default row and at most one row for
> Unknown, each in one order, refusing a default row above `weak` while Unknown's row stands.

> **Normative.** One `core` function, `read_row`, gives the row the hub reads for a speaker on a
> kind: given a `KindTable` or none and a `Speaker`, a known speaker's own row, else the default
> row, else Unknown's row, else none; for Unknown, Unknown's row or none.

> **Normative.** A voice meets the row `read_row` gives where that row is Unknown's, or its
> threshold is at or below the voice's sureness; a voice falls short **by speaker** where no row is
> read, and **by sureness** where a row is read whose threshold is above the voice's sureness.

§2:1 to §2:11 rest on ADR-0415: a kind is one of the named sorts a tool puts each call into
(§3:1), what a line's action and its thing were together (ADR-0415's Words); a tool's one kind is
its catch-all (§3:4); a row is one speaker's least sureness for one kind (§4:1), naming its speaker
by stable identity (§4:13); the table holds at most one row per speaker, one default row and one
for Unknown (§4:2); Unknown's row is only may or may not (§4:5); the default row is never stricter
than Unknown's (§4:6); the read is ADR-0415 §4:3's, and no row read is may not (§4:4); a voice
short by sureness or by speaker is ADR-0413 §3:3's. A row naming the hub is refused because the
hub has no rows of its own (ADR-0415 §8:1), and a group because no group is a speaker (ADR-0417
§3:2). ADR-0415 §4:5's "may or may not" is held as presence and absence (§2:8) because both
readings of it give the same read for every speaker (ADR-0415 §4:3, §4:4); one meaning then has one
stored form. A row that never changes (§2:7) is ADR-0367 §3:6 read of rows, which ADR-0415 §11
lists as standing: each row under a stable identifier never reused, by which a ruling resting on
it names it; and it is ADR-0415 §6:14's record, every change kept with who made it and when.

`confirmed` is a value of a row's threshold, a stored requirement, which ADR-0417 §2:2 neither
allows nor forbids; it is never a voice's stored sureness (ADR-0413 §2:6). Until the last lane,
`Sureness` still holds `none` and `strong` (ADR-0417 §2:5); a threshold refuses both.

The laws a test checks: `read_row` is a function of its two arguments alone; Unknown reads
Unknown's row or none and never a speaker's or the default row; a known speaker with a standing
own row reads it, whatever the default row and Unknown's row say; a known speaker without one reads
the default row where it stands, else Unknown's row where it stands, else none; wherever Unknown
reads a row, every known speaker without an own row reads one it meets at `weak` (ADR-0415 §4:6,
ADR-0413 §2:3); a speaker's own row is the only one that can hold that speaker above what the
default row or Unknown's row gives (ADR-0415 §4:7); every voice meets a row at its own threshold
and at every sureness above; and `confirmed` meets every row read.

### 3. The table store

> **Normative.** A new Protocol, `PermissionTableStore`, keeps every kind's rows and every change
> to them, with these members: `tables`, every held kind's `KindTable`; `table`, one kind's, or
> none where the kind is not held; `row`, one row by its identifier, standing or removed;
> `history`, every row ever made for one kind, removed ones included, in the order made;
> `write_starting_tables`; `add_row`; `set_threshold`; `remove_row`; and `set_default_rows`.

> **Normative.** `write_starting_tables` takes a sequence of `StartingTable`s and, in one step,
> writes, made by `HUB_ENTITY_ID`, the starting rows of each kind the store has never held, and
> returns those kinds; a kind is held from the step that first writes its starting table, whatever
> its rows become, so no kind's table is written twice.

> **Normative.** A `StartingTable` is one `core` value: a `kind`, the default row's threshold or
> none, and whether Unknown may, refusing a pair §2:9 refuses.

> **Normative.** `add_row` makes a row naming a speaker on a held kind at the default row's
> threshold, or at `weak` where the kind has no default row, and makes none where one naming that
> speaker stands.

> **Normative.** `set_threshold` replaces the standing row naming a speaker on a kind by one at the
> threshold given, as §2:7 has it, and writes nothing where that row already holds it.

> **Normative.** `remove_row` removes the standing row naming a speaker on a kind.

> **Normative.** `set_default_rows` sets a kind's default row's threshold or none, and whether
> Unknown may, together, refusing a pair §2:9 refuses.

> **Normative.** Each writing member other than `write_starting_tables` takes `by`, the identifier of whoever made the change, records
> it with the store's clock's reading on every row it makes or removes, and answers one `core`
> value, `RowChange`: a `RowChangeKind` of `changed`, `unchanged` or `refused`, a `RowRefusal`
> exactly where refused, and the rows it made and removed.

> **Normative.** `RowRefusal` is a closed `core` enum whose members are `kind_not_held`,
> `not_a_rows_speaker`, `no_such_row`, `stricter_than_unknowns`, `unknown_kind` and
> `unknown_speaker`, the last two answered by the row commands alone (§9).

> **Normative.** Every member raises a new `core` error, `PermissionTableStoreError`, for a store
> fault, writes in one atomic step against every other writer, and returns detached snapshots, as
> `PermissionLineStore` does today.

> **Normative.** `PermissionTableStore` lands as a triad change with its conformance suite, its
> canonical fake in `ai_assistant.testing` and its SQLite implementation in `permissions/`
> (ADR-0137 §2), and its suite checks §2:10's and §2:11's laws through it.

> **Normative.** The table store is the line store's successor in its file: it keeps
> `permission_lines.db` and its entry `permission_lines` in `scripts/upgrade_stores.py`, and its
> schema change advances that file's label.

> **Normative.** The table store's upgrade of a file at the line store's label drops every line the
> file holds, standing or removed, and the lane that wires it does not merge before the owner's
> ruling, under ADR-0326 §3:4 and §4:4, that it drops them is recorded on a GitHub issue.

> **Normative.** The starting rows of every kind are one table of values in `permissions/`, in no
> tool's declaration, as §3's table below gives them.

> **Normative.** A kind of a tool whose declaration's cost basis is `unknown` when its starting
> table is first written starts with its default row at `confirmed` and Unknown may not, whatever
> §3's table gives it.

> **Normative.** The composition root hands `write_starting_tables`, each time the hub starts, the
> starting table of every kind a declaration it registers names, and a kind no value covers is
> written with no rows.

**ADR-0326 for the line store.** A made line cannot be carried whole into rows. A line allows
where any grant covering the call applies (ADR-0379 §2:3), while a row is read own row first
(ADR-0415 §4:3), so a grant to the owner at `normal` beside a default line at `weak` lets the owner
in at `weak` as a line and not as a row; a limit has no counterpart (ADR-0415 §4:10), nor a thing,
a condition or a `with_approval` how as such (ADR-0415 §4:11, §11's row on ADR-0367 §3:1); and a
line names a capability, which may now have several kinds. ADR-0326 §4:4 forbids dropping what a
conversion cannot carry whole without the owner's ruling under §3:4, so §3:13 waits on it, as
ADR-0417 §8:6 waits for its stores. A retired file is no way out: the head's coverage in
`scripts/upgrade_check.py` fails on a file no store claims and on a store the base wrote that the
head does not check (ADR-0326 §7:2), so the table store steps the line store's own file in place
(§3:12) and its entry's carry restates the drop, to no lines and the starting tables. Nothing
already stored needs a line to stand: the audit trail resolves `authorised_by` against the line
store when it appends a decision (`_resolve_line`), never when it reads one, so a decision recorded
naming a line reads unchanged.

The starting rows, each from ADR-0415 §5 and its table. "Anyone" is the default row at `weak` and
Unknown's row standing; "weak", "normal" and "confirmed" are the default row at that threshold and
no row for Unknown; "none" is no rows (ADR-0415 §5:13).

| Capability | Kind, by name: starting rows | ADR-0415 |
| --- | --- | --- |
| `send_text` | `reply`: anyone; `to_self`: anyone; `to_household`: anyone; `to_contact`: normal; `any`: none | §5:7, §5:8, §5:13 |
| `send_email` | `any`: confirmed | §5:1, §5:9 |
| `search_web`, `read_forecast` | `any`: anyone, and confirmed under §3:15 | §5:4, §5:11 |
| `booking_availability` | `any`: normal | §5:11 |
| `book_stay` | `any`: confirmed | §5:1 |
| `remember_fact` | `without_confirm`: weak; `with_confirm`: confirmed; `any`: none | §5:3, §5:11, §5:13 |
| `set_profile_field`, `pin_memory`, `unpin_memory` | `any`: confirmed | §5:1 |
| The nine matter calls, `stop_work`, `answer_offer`, `cancel_task` | `any`: weak | §5:11 |
| `spawn_task` | `one_off`: weak; `with_rule`: weak; `any`: none | §5:12, §5:13 |
| `read_episode`, `read_matter`, `read_origin_history`, `reread_result`, `search_connections`, `search_episodes`, `search_memories`, `list_tasks`, `note_reliance`, `report_current_time` | `any`: anyone | §5:11 |
| `request_approval` | No kind (§4:3) | §2:4 |
| The widening call; vouching | `any`: confirmed, written by the lane that builds each | §5:10 |

`send_text` is declared `irreversible` and would be picked by the policy's rule by reversibility
at the threshold the hub ships, but no `send_text` call is ruled by the policy today (`_text_ruled`
asks it nothing), so that rule picks none of its calls and ADR-0415 §5:7 and §5:8 give its kinds'
rows. `keep_private` is no longer declared on `main` (ADR-0414 §5:7, ADR-0415 §5:14). §3:15 is
ADR-0415 §5:4 read at the moment a table is first written; a cost entered later changes no row,
since a row changes only by a hub command (ADR-0415 §6:7), and §16 asks the owner about it.

### 4. A tool names its kinds

> **Normative.** `ToolDefinition` gains `kinds`, the names of the kinds its capability's calls are
> sorted into, each once, `CATCH_ALL_KIND` among them; optional and absent by default, excluded
> from a dump where absent, so a declaration encoded before it decodes unchanged.

> **Normative.** Every declaration the running hub makes names its kinds and carries no default
> grant, save `request_approval`'s, which names none, and the lane that adds the field ships a test
> that fails where any declaration does otherwise.

> **Normative.** A declaration that names no kinds has no table, so a call through it is one nobody
> may make; `request_approval` alone is never checked on its own kinds, its nested call being
> checked as its own kind (ADR-0415 §2:4, ADR-0361 §2:9).

> **Normative.** `ToolDefinition.default_grant`, `DefaultGrant` and `GrantHow` are kept so that a
> declaration a store holds by value decodes unchanged, and no declaration made from R on sets it.

> **Normative.** A call is sorted by code beside its tool's declaration into exactly one of the
> kinds it names, from the call's parameters and the facts §4:6 to §4:8 name and from nothing a
> model wrote beside them, and into `CATCH_ALL_KIND` where it cannot be sorted.

> **Normative.** A `remember_fact` call is `with_confirm` where its `confirm` argument
> (`CONFIRM_ARGUMENT`) is true and `without_confirm` where it is false.

> **Normative.** A `spawn_task` call is `with_rule` where it states a `rule` argument
> (`RULE_ARGUMENT`) and `one_off` where it states none.

> **Normative.** A `send_text` call is sorted by its target place, the first that holds deciding:
> `reply` where the place is one ADR-0397 §6:3, §6:6 and ADR-0407 §8:5 make a reply's;
> `to_self` where it is the own place of a person among the activation's requesters (ADR-0411
> §2:3); `to_household` where the place's audience, as the hub looks it up, is not anyone and names
> no one outside the household; `to_contact` where it is anyone or names someone outside the
> household; and `CATCH_ALL_KIND` where the target cannot be read or its audience looked up.

§4:1 and §4:2 are ADR-0415 §11's row on ADR-0380 §4:1 and §4:2: every declaration names its kinds,
a catch-all among them, and the test holds that. ADR-0415 §3:3's "configured per tool" is a tool
with the one kind `any`. §4:1 is an exception to ADR-0016 §1's required-field clause on ADR-0380
§2's own ground: absence fails closed (§4:3), so it can cost a refusal and never allow a call, and
it is what keeps every `PermissionDecision` the audit trail already holds readable, since each
embeds its declaration verbatim (ADR-0021 §1) and a required field would refuse it. §4:4 keeps
those same records readable for the field going the other way; ADR-0380 §3:3 holds, the check
reading the running declaration and never an earlier record's. §4:5 is ADR-0415 §3:1, §3:4 and
§3:6: kinds sort by parameters and by facts the hub looks up about the call's named target, who it
reaches and whether it is a place an input of the activation came from. The places §4:8 reads as a
reply's are those ADR-0415 §11 reads ADR-0397 §6:3 to §6:8 for, read of the reply kind, by
`places_inputs_came_from` as built. "Who is in the household ... is the groups work (§13); today the
household is one person" (ADR-0415 §3's note): until the groups decision says otherwise, the
household §4:8 reads is the owner alone. How the hub looks a target's audience up is ADR-0414
§6:13's and the privacy-in-use decision's; until its lane, §4:8 reads a place's audience as built.
ADR-0415 §10's last row reads a chat whose people are all household members as a message to
household members, which §4:8 restates. A tool someone adds with several kinds needs a seam this
decision does not make (ADR-0415 §13).

### 5. Requesters

> **Normative.** An activation's requesters are found once, when it starts, as ADR-0417 §7:3's
> value: the speakers who sent the input that started it, by its connection, whatever it holds
> (ADR-0413 §5:5); for a task's work, the task's stored requesters; for a work an approve starts, its
> confirmer, as §7:4 names it (ADR-0402 §2:2); for upkeep run as a work, the hub (ADR-0413 §6:15); and for an
> input no person sent whose connection declares no voice, Unknown (ADR-0413 §6:17).

> **Normative.** A sender is the speaker of the stamp the connection its message came by gives
> (ADR-0417 §6's row on `RecordedInputMessage`), Unknown where that connection establishes no
> speaker, and the writer of words inside it is never a requester for being their writer.

> **Normative.** A task's requesters are the setting activation's, or its confirmer's alone where
> a confirmed call set it (ADR-0413 §5:6), and a standing rule's are whoever it is set up with,
> else the person who set it (ADR-0414 §16:1, §16:4).

> **Normative.** Requesters are stored on `EpisodeProcessingRecord.requesters`, required with no
> default, written when the work starts and never changed, a join adding none (ADR-0368 §2:5).

> **Normative.** Requesters are stored on `ScheduledTask.requesters` and `TaskSpawn.requesters`,
> required with no default, written once when the task is set.

> **Normative.** From Q, `InputSender` holds `speaker`, a `Speaker`, in place of `person` and
> `level`, and keeps `links_unread`; a sender's sureness is read from its message's score by
> `lowest_sureness` and is stored nowhere else.

> **Normative.** From Q, no record stores `WorkFacts`, `WorkAuthority`, a task's `person`,
> `author`, `author_person` or `setting_level`, and until the last lane each record keeps those as
> read-only values derived from its requesters and score, never serialized or sent on the wire.

> **Normative.** ADR-0340 §4:1's "its author is the person" reads, from Q, that a person is among
> the task's requesters.

> **Normative.** Q's upgrades convert every record Q reshapes, each with ADR-0326 §4:2's test
> exercising its conversion: in the plan store, each stored task's `author` of `person`, with its
> `author_person`, to that person as its requesters, and its `author` of `assistant` to Unknown;
> and in the memory store, each stored processing record's facts to the requesters its authority
> names, an unidentified sender's as Unknown and an authority of none, or no facts, as Unknown,
> and each stored `InputSender`'s `person` and `level` to its `speaker`, a person at `none` read as
> Unknown (ADR-0417 §2:3).

The derivations, with the owner the one person admitted (ADR-0417 §9's manner), each a value the
built validators admit: `for_whom` is the owner, every work being the owner's while one person is
admitted. For a task's work, `authority` is in advance with the person where a person is among the
task's requesters, at the lowest sureness of that person's stamps in the instruction's score, and
none at `none` otherwise, as `_in_advance` reads a task with no author. For every other work,
`authority` is of its senders, its persons the persons among the requesters and unidentified where
Unknown or an entity other than the hub is among them, and none at `none` where the hub alone
requests; its `level` is `none` where it is unidentified or names no person, and otherwise the
lowest sureness of those persons' stamps in the record's score, as a work at the lowest of its
senders' levels with an unidentified sender at `none` is built (ADR-0368 §4:1). A task's `person` is the owner, its `author` the person where a
person is among its requesters and the assistant otherwise, its `author_person` that person, and its
`setting_level` the lowest sureness of that person's stamps in the instruction's score. Each is
total with one person, as ADR-0417 §9's are.

§5:1 to §5:3 restate ADR-0413 §5:2, §5:5, §5:6, §6:15 and §6:17 and ADR-0414 §16 as ADR-0417
§7:3's value, and say nothing new. Requesters are found once (§5:4) because ADR-0368 §2:5 stands
(ADR-0414 §19's read-through): a join never adds to the authority a work carries, so the requesters
ADR-0368 §2:4 would record again at a join are the ones already stored. `JoinedInput.facts` so has
no successor field. A standing rule set up with requesters other than its setter's needs an act no
build has; until one exists every stored task is a task under ADR-0413 §5:6. §5:6 is ADR-0417 §3's
note: `InputSender` moves with this decision's lane because its `links_unread` mark is no stamp's.
§5:9 converts every stored value whole: `assistant`, an authority of none and no recorded facts
each meant no person's authority, and Unknown, the lowest voice, lets a converted task or work do no
more than Unknown may (ADR-0413 §2:3); a joined input's facts repeat the record's (ADR-0368 §2:5),
so the record's requesters carry them; the plan store and
the episodes the format step leaves hold only records no person's hub has opened (ADR-0417 §9:5),
and Q's step still ships its upgrade and test (ADR-0417 §8:9). A task's `setting_connection`, read
by nothing once a row carries no condition (ADR-0415 §4:11), stays stored as built.

§5:8 does not change ADR-0340's rule; it says what its author reads once a task stores requesters.
ADR-0350 §3:7 made the author the person "where that input carries the person's authority", and a
task's requesters are the speakers whose authority the setting work carried, so the person is the
author exactly where a person is among them. While one person is admitted that person is the owner.

### 6. The check

> **Normative.** From Q, a call's authority is decided by one function, `check_authority`, in
> `orchestration/`, of the call's `CallKind`, that kind's `KindTable` or none, the activation's
> score, its requesters, each person requester's trusted entities as `IdentityStore.trusted_by` reads them,
> and the fixed grounds found for the call, with no store, clock or model of its own.

> **Normative.** `check_authority` checks one voice for each speaker of the score's stamps, at that
> speaker's `lowest_sureness`, Unknown carrying none, against the row `read_row` gives it, and
> refuses as an argument a score that holds no stamp of one of the requesters.

> **Normative.** A voice is skipped, recorded and checked against no row, where its speaker is an
> entity, is not among the requesters, has `normal` as its lowest sureness, and is trusted by every
> requester.

> **Normative.** A requester trusts the hub whatever it is; a person requester trusts the entities
> they have marked trusted and not withdrawn; Unknown and an entity trust no other entity.

> **Normative.** The fixed grounds are one closed `core` enum, `FixedGround`, of
> `deliberate_repeat` and `privacy_shortfall`; each makes the call one that requires `confirmed`
> of every voice it checks, and the check reads them from its caller alone.

> **Normative.** The caller finds `deliberate_repeat` as the authorizer finds an unmatched repeat
> today (ADR-0321 §6:1), and finds `privacy_shortfall` only as the privacy-in-use decision rules,
> setting it nowhere before that decision's lane.

> **Normative.** A call passes where no voice falls short and no fixed ground was found; otherwise
> it asks where its addressees are not empty, and is refused, with the ground `no_one_to_ask`,
> where they are.

> **Normative.** A call's **addressees** are the person requesters for whom `read_row` gives a row,
> in the requesters' order: each could make the call at `confirmed`, and no confirmation mechanism
> serves the hub, an entity or Unknown.

> **Normative.** A call run under a ticket is checked by one function, `check_confirmed`, of its
> `CallKind`, that kind's `KindTable` or none and the ticket's confirmer alone, for the one voice
> (the confirmer, `confirmed`):
> it passes where `read_row` gives the confirmer a row, and is refused, with the ground
> `short_under_a_ticket`, where it gives none, the fixed grounds being answered by the ticket.

> **Normative.** `confirmed` is read nowhere but in §6:9's voice, built by the check from the
> ticket's confirmer and stored by no record, the outcome of §6:9 recording its confirmer and
> no voice.

> **Normative.** The outcome is one `core` record, `AuthorityCheck`: the `kind`, the `CallKind` the
> function was given, of which any `KindTable` given with it is; a `CheckVerdict`
> of `passes`, `asks` or `refuses`; one `VoiceCheck` per voice §6:2 checks, none for a call
> under a ticket; `confirmer`, the ticket's confirmer exactly for a call under a ticket; the fixed
> grounds found; the `addressees`, not empty exactly where it asks; a `RefusalGround` exactly where
> it refuses; and `rests_on`, a row's identifier or none.

> **Normative.** A `VoiceCheck` holds the `speaker`, its `sureness`, `weak` or `normal`, or none
> for Unknown, a
> `VoiceOutcome` of `allowed_on_no_row`, `allowed_on_a_speakers_row`, `short_by_sureness`,
> `short_by_speaker` or `skipped`, the identifier of the row read where one was, and the threshold
> it falls short of where it falls short by sureness.

> **Normative.** `RefusalGround` is a closed `core` enum of `no_one_to_ask` and
> `short_under_a_ticket`.

> **Normative.** A call that passes rests on a row where a voice it checks is allowed on a
> speaker's row: the earliest made of those rows, of two made at one instant the one whose
> identifier sorts first; and on none otherwise, the default row and Unknown's row never being named.

> **Normative.** `ActionRequest.rests_on` names the row a passing call rests on, a policy's
> `ALLOW` on it names that row in `PermissionRuling.authorised_by`, and the audit trail resolves it
> against `PermissionTableStore.row`, as it resolves a line today.

> **Normative.** Each call's record keeps its whole `AuthorityCheck` in a new field,
> `RecordedCall.authority`, optional and absent by default, and from Q no record writes
> `RecordedCall.check`.

> **Normative.** `ActionPolicy` stays the ruling every call the check does not refuse is recorded
> under; from R its `decide` returns `ALLOW` or `DENY` and never `CONFIRM`, and its two
> conformance obligations that off-device disclosure and an unknown cost are never auto-granted
> retire.

> **Normative.** `PermissionOutcome` keeps its three members, so that every decision the audit
> trail holds reads unchanged, and no decision recorded from R carries `CONFIRM`.

> **Normative.** From R the default policy's disclosure floor, unknown-cost floor and
> `confirm_at_risk` and `confirm_at_reversibility` rules fire on no request, and its
> `deny_at_risk` and `deny_at_reversibility` rules stay as built.

> **Normative.** From R, `ALWAYS_NEEDS_APPROVAL` and `approval_rule`, every `ConnectionKind`'s
> `reply_bar`, `reply_bar` and `with_reply_line` in `orchestration/say_check.py`, and a `remember`
> call's *confirm* read as asking, are removed; the deliberate repeat and the spend gate stay as
> built.

> **Normative.** From R, `could_use`'s weighing of a call reads rows through the check as it reads
> lines today, and its filter by authority is removed by the lane that builds ADR-0414 §15:3 and
> §15:6 under the privacy-in-use decision.

> **Normative.** A call that names a stored record is checked for authority on the activation's
> score taken together with that record's score, by `scores_together`, whether or not the
> activation was shown the record: `check_authority` is also given the scores of the stored
> records the call names, as its tool's code reads them from its parameters, and §6:2's voices are
> those of the union.

> **Normative.** The privacy check is given the same named records' scores as part of what it
> checks, and how it reads them is the privacy-in-use decision's.

What each built piece becomes, with the clause that says so:

| Built piece | Becomes | Clause |
| --- | --- | --- |
| `ActionPolicy` | Kept in part: it still rules and is recorded; `CONFIRM` is no outcome of its own | ADR-0413 §3:5; ADR-0021 §1, §3, §4 standing |
| `PermissionOutcome` | Kept whole as stored values; `CONFIRM` newly written by nothing | ADR-0326 §2:3; ADR-0413 §3:5 |
| The disclosure floor | Retired | ADR-0415 §5:2 |
| The unknown-cost floor | A starting row (§3:15) | ADR-0415 §5:4 |
| `confirm_at_risk`, `confirm_at_reversibility` | Starting rows at the thresholds the hub ships (§3's table) | ADR-0415 §5:1 |
| `deny_at_risk`, `deny_at_reversibility` | Kept as built, shipping unset; §16 asks | No merged clause names them |
| Route (c), the configured provider (ADR-0247 §2, ADR-0260 §6) | Kept as built; it discharges the disclosure floor alone, so no request reaches it once that floor retires | ADR-0415 §5:2 |
| `ActionPolicy.resolve`, route (a) | Kept as built; reached by no decision recorded from R | ADR-0021 §3 standing |
| The register, `ALWAYS_NEEDS_APPROVAL`, and planning's hint read from it | Retired; each kind it named starts at confirmed | ADR-0415 §5:1 |
| `remember` with *confirm*, read in `orchestration/authorizer.py` | Retired as a rule; a kind of its own | ADR-0415 §5:3 |
| The reply lines, `ConnectionKind.reply_bar` | Retired; the reply kind's rows | ADR-0415 §5:7; §11's row on ADR-0397 §6:1, §6:2 |
| `could_use`'s authority filter | Kept in part, read of rows, until the privacy-in-use decision's lane removes it | ADR-0414 §15:6; ADR-0415 §11's last table |
| The deliberate repeat | Kept, a fixed ground | ADR-0415 §5:5, §7:1 |
| The spend gate, `SpendGate` | Kept as built | ADR-0415 §13's "Spending limits" |
| The audit trail | Kept; its resolution reads rows | ADR-0367 §4:6, read of rows |

§6:1 to §6:8 restate ADR-0413 §3:1 to §3:3, §4:2 and §6:3 to §6:11 and ADR-0415 §7:1 as one
function. §6:2's refusal is ADR-0413 §6's note, "Every activation therefore holds its requester's
voice, and a requester's voice is never skipped": a score lacking a requester's stamp is no
activation's, and checking it could let a call pass with every voice skipped, against ADR-0415
§3:5. A voice is a speaker at its lowest sureness (ADR-0413 §2:4, ADR-0417 §4:6). The skip is
ADR-0413 §6:4 (a trusted entity's voice at normal, in an activation it did not request, never
restricts or authorizes), §6:5 (as a requester it is not skipped), §6:6 (only at normal), §6:7
(only where every requester trusts it), §6:8 (only a person's mark counts; Unknown and an entity
trust none but the hub) and §6:11 (every requester trusts the hub), so the hub's voice, an entity
at normal that no requester is, is skipped wherever the hub does not request, as ADR-0413 §6:10's
note has it; trust is a person's mark in the identity store (ADR-0417 §5:6) and reaches authority
alone (ADR-0414 §3:9). The fixed grounds are ADR-0415 §7:1's two and requiring confirmed of every
voice is ADR-0413 §3:6's reading of a call any of §3:5's picks requires confirmed of. The
addressees are ADR-0413 §4:2 and §5:1: a request goes only to the requesters who could make the
call at confirmed, and any one is enough; an entity no mechanism serves never confirms (ADR-0413
§5:4), the hub never confirms (ADR-0415 §8:3), and Unknown cannot answer, answering requiring its
confirmer at `normal` (ADR-0413 §4:8) and Unknown carrying no sureness (ADR-0413 §2:2). The card
serves persons alone because it is the one confirmation mechanism (ADR-0413 §4:3) and no type names
an entity's chat. `no_one_to_ask` is ADR-0413 §4:2's "where none could, the call is not done,
saying why, and no one is asked", which is also ADR-0415 §8:3's hub alone and ADR-0413 §9's doorbell
at confirmed; `short_under_a_ticket` is ADR-0413 §4:4 and §4:7, an approve's call checked for (the
confirmer, confirmed) alone and checked again when it runs, which a confirmer whose row was removed
meanwhile then fails. The ticket answers both fixed grounds: the deliberate repeat by ADR-0413
§3:5 and §4:4, and the privacy shortfall by ADR-0414 §10a:3.

The outcome is ADR-0379 §3:1 read of rows, as ADR-0415 §11 reads ADR-0379 §3:2, §3:3 and §4: allowed
on no row is "allowed, on no line"; allowed on a speaker's row is "allowed, resting on a made
grant", carrying its identifier; short by sureness is "needs a yes: a shortfall", carrying the
threshold; short by speaker is "not done: no grant covers it" for that voice. Its limit outcome
retired (ADR-0415 §4:10), and "needs a yes: a grant allows with approval" is never reached, a row
having no how (ADR-0413 §3:6). §6:14 carries ADR-0379 §2:8's choice of one line to rows, as this
decision's own, since ADR-0415 superseded ADR-0379 §2; ADR-0379 §4:2 read of rows names neither the
default row nor Unknown's, ADR-0415's Words mapping the two to a tool's default line. §6:15 is
ADR-0367 §4:6's first sentence, which ADR-0415 did not supersede, read of rows. What the caller does
with an outcome that asks stays as built: a round's own message that asks is not sent and asks no
one (ADR-0397 §6:8), and whether the request is raised by the call that fell short or by a following
`request_approval` call is #3988's second point, which this decision leaves open; the outcome
carries what either needs.

§6:22 and §6:23 are this decision's own and were not shown to the owner. Authority checks "every
voice in a score" (ADR-0413 §3:2) and the privacy check "reads the activation's whole score ... on
everything the activation has seen" (ADR-0414 §6:9); a call can name a stored record the
activation was never shown, an identifier in a note or a name in a list, whose stamps are then in
no score either check reads. Without §6:22 a lowered vouching row could take Unknown's voice out
of a record with no confirmation request, where ADR-0415's Consequences say taking Unknown's voice
out always shows one, and ADR-0414 §11:1 lets a person vouch only for what they may see. No merged
clause gives a named record's stamps to the check, and none forbids it. Whether a vouch always
shows a confirmation request whatever its row is being put to the owner; this decision decides
nothing of it, ADR-0415 §5:10 and §7 standing as merged, and `FixedGround` is a closed enum added to
and never renamed, so a later decision may add a ground on which a call asks whatever its row says
without changing `AuthorityCheck`'s shape.

§6:16 adds a field, as ADR-0379 added `RecordedCall.check`, so every entry recorded before reads
unchanged and the field asks nothing of Q's memory upgrade, which converts what §5:9 names. §6:17 to
§6:20 are what ADR-0413 §11 meant by "retiring the outcome changes a Protocol's meaning and ADR-0021
§5's conformance obligations": the two obligations are ADR-0021 §5's disclosure floor and
unknown-cost floor, which ADR-0415 superseded; monotonicity stays. `PermissionOutcome` keeps
`CONFIRM` because the audit trail stores it and dropping a member a stored value names is a schema
change with nothing to convert to (ADR-0326 §2:3). The deny thresholds are kept because no merged
clause of ADR-0413 to ADR-0415 names them, ADR-0413 §3:5 naming only the policy's `CONFIRM`
outcome "its floors and its rules by risk and by reversibility among it"; whether ADR-0415 §4:9's
"no never" reaches a setting that refuses a tool for everyone is the owner's (§16).

### 7. The confirmation request

> **Normative.** From Q, `ApprovalRequest` holds `addressees`, the asking call's addressees as
> §6:8 found them, at least one, in place of `person`.

> **Normative.** From Q, `ApprovalTap` holds `speaker`, a `Speaker`, and `sureness`, the sureness
> the answer arrived at or none for Unknown, in place of `person` and `level`, and refuses
> `confirmed`.

> **Normative.** An answer settles a request only where its speaker is among the request's
> addressees and it arrived at `normal`; any other answer settles nothing.

> **Normative.** A ticket's confirmer is the speaker of the approve that settled its request, and
> its call is checked by `check_confirmed` (§6:9), in place of `tap_runs_for`.

> **Normative.** Q's upgrade of the plan store converts each stored request's `person` to that
> person as its addressees, and each stored tap's person and level to a speaker and a sureness by
> ADR-0417 §2:3, a person at `none` or at no recorded level becoming Unknown.

§7:1 is ADR-0413 §4:2 with ADR-0414 §14:4: whom a card asks is decided by the requesters who could
make the call, in place of whom a work is for. §7:2 is ADR-0413 §4:5 and §4:8 with ADR-0417 §2:2:
the approve is recorded at the sureness it arrived at, which for an answer that counts is `normal`,
and no stored record holds `confirmed`. §7:3 is ADR-0413 §4:4 (the first reply settles it), §4:8
(answering requires the confirmer at normal, read when it lands) and §4:2 (the request goes only to
its addressees). §7:4 is ADR-0413 §4:4 and §4:7. Where a request may be shown, under ADR-0413 §4:8
and ADR-0414 §6:3, and what its card shows, under ADR-0414 §10a:2, are the privacy-in-use
decision's and as built. How an approve reaches the run stays as built (ADR-0413 §4:7).

**The issues this area holds.** [#3944](https://github.com/leonapivato/ai-assistant/issues/3944)
records that a ticket's text and a card's confirmation take the tapper's voice alone: nothing here
gives a write the confirmer's voice alone, ADR-0414 §5:2 has a confirmed call write the
activation's score, and the observer's limb goes with ADR-0416, so the issue ends with the lane
that makes writes carry the activation's score (ADR-0417 §14's fourth item) and the observer's removal.
[#3915](https://github.com/leonapivato/ai-assistant/issues/3915) records that a stage built with
`SayCheckMode.COUNT` lets a bound call over outside content run unasked: Q swaps the built check
whole (§10:2), so no counting arm of the authorizer is left for it to reach, and it ends with Q.
[#3906](https://github.com/leonapivato/ai-assistant/issues/3906) records that a re-run keeps its
first pass's mark in its episode's score: it is the re-run's and the episode's score's matter, ADR-0414
§9 and ADR-0417 §6, and remains, with
[#3978](https://github.com/leonapivato/ai-assistant/issues/3978), for the privacy-in-use decision.

### 8. A model lowers its requester

> **Normative.** `ProposedActivationUnderstanding` gains `unsure_of_requester`, a closed `core`
> enum `RequesterDoubt` of `none`, `weak` and `unknown`, defaulting to `none`.

> **Normative.** `ActivationUnderstanding` records the reply's `unsure_of_requester`, defaulting to
> `none`, so a version recorded before the field validates unchanged.

> **Normative.** Where a version records `weak`, code adds to the activation's score the stamp
> (r, anyone, `weak`) for each requester r that is a person or an entity, and where it records
> `unknown`, the stamp (Unknown, anyone); `none` adds nothing, and no model's value adds any other
> stamp.

> **Normative.** The check reads a lowering only through the activation's score (§6:2), and the
> prompt's wording that asks for it is the owner's.

§8 is ADR-0413 §7 with ADR-0414 §2:8: understanding is the model that lowers (§7:4), it lowers by
adding (the requester, weak) or Unknown and never up (§7:2), the requester stays the requester,
the lowering is held on the activation (§7:5) and sets no link's or input's level (§7:6), and the
stamps it adds carry viewers anyone, so authority lowers and privacy does not move. ADR-0414 §5:2
replaced ADR-0413 §7:3: a confirmed call's writes carry the activation's score, the added stamp
included. Lowering each person or entity requester where several request is this decision's own:
a reply names no requester, and lowering only takes power away (ADR-0413 §7's note), so it is the
safe reading; it comes back when a second person is admitted. The relay mark (`relayed`) stays its
own (ADR-0413 §7:7). Understanding's prompt changes; the wording goes to the owner (§16).

### 9. The row commands

> **Normative.** From R, `AssistantEngine.permission_lines`, `make_grant`, `make_limit` and
> `remove_line` are replaced by `permission_tables`, `add_row`, `set_row_threshold`, `remove_row`
> and `set_default_rows`, each served on the wire and run by `assistant permissions`.

> **Normative.** `permission_tables` lists every held kind's `KindTable`, not paged and never
> truncated, as `permission_lines` is.

> **Normative.** `add_row`, `set_row_threshold`, `remove_row` and `set_default_rows` take a kind
> and, where they name one, a speaker, call the table store's member of the same intent with `by`
> the owner's identity, and answer its `RowChange`, refusing first with `unknown_kind` where no
> declaration the running hub makes names the kind and `unknown_speaker` where the identity store
> holds no identity for the speaker.

> **Normative.** The five members are gated as the four are today, by the device's command role
> and by no row, level or lowering (ADR-0376 §6:2, §6:5, ADR-0415 §6:8).

> **Normative.** A kind's audience is written by a member the lane that adds `KindTable.audience`
> adds, under the privacy-in-use decision.

§9 is ADR-0415 §6:7 (for now a row is added, changed or removed only by a hub command), §6:8 (no
model and no card; the gate as built), §6:11 (whoever acts for the hub adds and removes rows and
sets the default and Unknown's rows), §6:15 (a table is listed by the same commands) and §12's
commands. The owner's identity as the maker is ADR-0376 §6:3, which stands as the commands' shape
until a build names its own (ADR-0415 §11's read-through), and today the person who runs the hub
is the owner (ADR-0415 §6:11). `set_row_threshold` changes any speaker's row, since "whoever can
run commands can change any speaker's row" (ADR-0415's Consequences). Who may call commands is
[#3801](https://github.com/leonapivato/ai-assistant/issues/3801)'s open question on device roles;
this decision decides nothing of it. ADR-0417 §15 gives a kind's audience to this decision as
`Viewers`; §9:5, §10:5 and §12 fix its field and leave its values and its writing to the
privacy-in-use decision, which alone reads it.

### 10. For the length of the build

> **Normative.** No mode constant is added for this decision, and each lane swaps the mechanism it
> replaces whole, leaving no reader of it.

> **Normative.** R swaps lines for rows inside the built check: from R, `check_call` reads, for each
> `CheckedFor`, the row `read_row` gives a person at the run's level, a person at `none` read as
> Unknown and `strong` as `normal`, or Unknown for a member of anyone, and no row for no one, and
> maps the result onto `CheckOutcomeKind` by §6's table of ADR-0379 §3:1's outcomes, a shortfall's
> `CheckOutcome.bar` admitting `confirmed` from R, widened in R's own memory schema change, whose
> upgrade is empty and which ships ADR-0326 §4:2's test; and a call under a ticket is decided as
> §6:9 has it, for the person `tap_runs_for` reads at `confirmed`, a tapper read as anyone or no one
> reading no row, its run recorded at the level the tap came by.

> **Normative.** Q swaps the built check for `check_authority` and `check_confirmed`: from Q no
> caller reads `runs_for`, `worked_out`, `check_runs_for`, `tap_runs_for` or `check_call`, and the
> authorizer keeps no counting arm.

> **Normative.** The lanes land in this order: T after ADR-0417's types lane; R after T, with the
> owner's ruling of §3:13 recorded; Q after R, ADR-0417's format step and identities lane, and the
> lane that makes writes carry the activation's score; M after that writes lane, before or after
> Q; and the privacy-in-use decision's lanes, of which the one adding `KindTable.audience` lands
> after T.

> **Normative.** `KindTable.audience` and `StartingTable.audience`, each a `Viewers`, required with
> no default, land with the privacy-in-use decision's lane that first checks a call against a
> kind's audience, in a schema change of the table store's own that writes each held kind's
> starting audience as that decision states (ADR-0417 §8:9).

> **Normative.** The last lane removes, with ADR-0417 §9:6's removals, `RecordedCall.check`,
> `CallCheck`, `CallCheckKind`, `CheckRun`, `CheckedFor`, `CheckedForKind`, `CheckOutcome`,
> `CheckOutcomeKind`, `WorkFacts`, `WorkAuthority`, `AuthorityKind` and `ScheduledTaskAuthor`, and
> gives `DefaultGrant.bar` a type that reads the four built levels, so the declarations the audit
> trail holds decode unchanged once `none` and `strong` leave `Sureness`.

> **Normative.** Each lane of this decision bumps `PROTOCOL_VERSION` exactly where ADR-0124 §9:2
> requires it, in that lane's change.

§10:1 is ADR-0417 §9:4 carried to this decision: nothing is deployed between ADR-0417's format
step and the last lane (ADR-0417 §9:5), so no count is wanted. R before Q lets the table store, the
kinds, the commands and the retirements land before stamps exist: §10:2 is total, since every
`CheckedFor` the built check runs maps onto one voice or none and every row read onto one built
outcome. It stores two things the built check did not: `CheckOutcome.line` names a row's
identifier from R, and `CheckOutcome.bar` may hold `confirmed`, the threshold of a row read, which
is a stored requirement (ADR-0415 §4:1) and not a voice's sureness. ADR-0417 §2:2's note leaves a
requirement to the permissions decision's build and its §6 note gives the move of a check's
outcome's `bar` to this decision, "each in its own schema change (§8:9)"; no stored value changes,
so R's memory step's upgrade is empty. A
built work that carries no authority is checked for no one and is refused as built until Q gives
it Unknown as its requester (ADR-0413 §5:6), so R refuses nothing the build allows today save as
ADR-0415's starting rows do. A ticket's call is decided at `confirmed` from R because ADR-0413
§4:4 already rules it and a row may require `confirmed`: checked at the tap's level as built, an
approved email, whose default row starts at `confirmed`, could never run between R and Q. Its run is
recorded at the tap's level because `CheckedFor.level` refuses `confirmed` (ADR-0417 §2:2). The
audience lands apart (§10:5) because only the privacy check reads
it and its starting values are the privacy-in-use decision's (ADR-0414 §6:2, §6:12 to §6:14). The
last lane's removal of `RecordedCall.check` drops a stored value Q's records no longer write; its
memory step owes ADR-0326 §4:4's ruling, which §16 asks for with the format step's.

### 11. Worked examples

The owner's own chat starts at {the owner, the common providers} and stands at normal (ADR-0414
§18). `owner` is `person:owner`, `hub` is `entity:hub`, and `cp` the common providers' members when
a stamp was fixed (ADR-0417 §11). Requesters are {owner} throughout unless said.

- **The owner at normal asks for a search in their chat.** Score {(owner, {owner, cp}, `normal`),
  (hub, anyone, `normal`)}; kind `search_web/any`, a cost entered, so its table is the default row
  at `weak` and Unknown's row. The owner reads the default row and meets it: `allowed_on_no_row`.
  The hub is an entity, not a requester, at normal, trusted by every requester: `skipped`. The call
  passes, resting on no row. With no cost entered, the default row is `confirmed`: the owner is
  `short_by_sureness` of `confirmed`, the addressees are {owner}, and it asks.
- **A web page's text asks for an email.** Score {(owner, {owner, cp}, `normal`), (Unknown,
  anyone), (hub, anyone, `normal`)}; kind `send_email/any`, default row `confirmed`, Unknown may
  not. The owner is `short_by_sureness` of `confirmed`; Unknown reads no row, `short_by_speaker`;
  the hub is skipped. The owner reads a row, so the addressees are {owner}, and the call asks one
  confirmation request. The owner approves in their chat at `normal`; the ticket's call is checked
  for (owner, `confirmed`), which meets the default row, and passes.
- **A task the owner set fires and texts a household member.** The task's requesters are {owner},
  so the work's are; the score holds the instruction's stamps. The target's audience names only the
  owner, the household today, so the call is `send_text/to_household` (or `to_self` where the place
  is the owner's own), whose table is anyone: the owner meets the default row and the call passes.
- **A row that asks for confirmed, and the tap.** The owner has raised their own row for
  `search_web/any` to `confirmed` by `set_row_threshold`. The owner reads their own row and is
  `short_by_sureness` of `confirmed`, whatever the default row and Unknown's row say; the addressees
  are {owner}. A tap that arrives at `weak` settles nothing (§7:3); an approve at `normal` settles
  it, the ticket's call is checked for (owner, `confirmed`), meets the owner's row and passes,
  resting on that row, whose identifier the policy's `ALLOW` names.
- **A trusted entity's voice in the score.** The owner has marked the weather service trusted; its
  connection stands at normal. A note after a forecast: score {(owner, …, `normal`), (weather,
  anyone, `normal`), (hub, anyone, `normal`)}, kind `remember_fact/without_confirm`, default row
  `weak`. The weather service and the hub are skipped; the owner meets the default row; the call
  passes. Not marked trusted, the weather service is a known speaker reading the default row
  (ADR-0415 §8:4) and meets it at normal. Were the owner one of two requesters and the second
  person not to trust it, it would not be skipped (ADR-0413 §6:7).

### 12. The contract surface

Every symbol is read on `main` at `c4af52864`. "T", "R", "Q", "M" and the privacy lane are §10:4's.

| `core` file | Symbol | Added, changed or retired | Replaces | By | Lane |
| --- | --- | --- | --- | --- | --- |
| `types.py` | `CallKind`, `CATCH_ALL_KIND` | Added | A line's `action` and `thing` together | §2:1, §2:2 | T |
| `types.py` | `AnyKnownSpeaker`, `ANY_KNOWN_SPEAKER`, `RowFor` | Added | `LineWho`, `LINE_WHO`, `ANYONE_GROUP_ID` as a line's who | §2:3, §2:4 | T |
| `types.py` | `Row` | Added | `PermissionLine`, `PermissionLineKind`, `LineParts` | §2:5 to §2:8 | T |
| `types.py` | `KindTable` | Added | The standing lines and a default line, as the check read them | §2:9 | T |
| `types.py` | `read_row` | Added | `check_call`'s weighing of lines (ADR-0379 §2) | §2:10, §2:11 | T |
| `types.py` | `StartingTable` | Added | `DefaultGrant` as a tool's first values | §3:3 | T |
| `types.py` | `RowChange`, `RowChangeKind`, `RowRefusal` | Added | `LineMaking`, `LineMakingKind`, `LineRemoval`, `LineRemovalKind`, `MakeLineOutcome`, `MakeLineResult`, `RemoveLineResult` | §3:8, §3:9 | T |
| `errors.py` | `PermissionTableStoreError` | Added | `PermissionLineStoreError` | §3:10 | T |
| `protocols.py` | `PermissionTableStore` | Added | `PermissionLineStore` | §3:1 to §3:11 | T |
| `types.py` | `ToolDefinition.kinds` | Added | `ToolDefinition.default_grant` as what a declaration states | §4:1 to §4:3 | R |
| `types.py` | `ToolDefinition.default_grant`, `DefaultGrant`, `GrantHow` | Changed: decoded only | — | §4:4, §10:6 | R |
| `protocols.py` | `PermissionLineStore` | Retired | — | §3:12 | R |
| `types.py` | `PermissionLine`, `LineParts`, `PermissionLineKind`, `LineWho`, `LINE_WHO`, `LineMaking`, `LineMakingKind`, `LineRemoval`, `LineRemovalKind`, `PermissionLineEntry`, `LineDeclarer`, `LineDeclarerKind`, `MakeLineOutcome`, `MakeLineResult`, `RemoveLineResult` | Retired | — | §3:12, §9:1 | R |
| `errors.py` | `PermissionLineStoreError` | Retired | — | §3:10 | R |
| `protocols.py` | `AssistantEngine.permission_lines`, `make_grant`, `make_limit`, `remove_line` | Retired | — | §9:1 | R |
| `protocols.py` | `AssistantEngine.permission_tables`, `add_row`, `set_row_threshold`, `remove_row`, `set_default_rows` | Added | The four line members | §9:1 to §9:4 | R |
| `protocols.py` | `ActionPolicy` | Changed: `decide` never returns `CONFIRM`; two obligations retire | Its `CONFIRM` rules and floors | §6:17 | R |
| `types.py` | `PermissionOutcome` | Kept: `CONFIRM` newly written by nothing | — | §6:18 | R |
| `types.py` | `ActionRequest.rests_on`, `PermissionRuling.authorised_by` | Changed: name a row | A made grant's identifier | §6:15 | R |
| `types.py` | `CheckOutcome.line` | Changed: names a row until the last lane | A line's identifier | §10:2 | R |
| `types.py` | `CheckOutcome.bar` | Changed: admits `confirmed`, a row's threshold | Its `BuiltSureness` | §10:2 | R |
| `types.py` | `FixedGround`, `CheckVerdict`, `VoiceOutcome`, `VoiceCheck`, `RefusalGround`, `AuthorityCheck` | Added | `CheckOutcome`, `CheckOutcomeKind`, `CheckedFor`, `CheckRun`, `CallCheck`, `CallCheckKind` | §6:5, §6:11 to §6:13 | Q |
| `types.py` | `RecordedCall.authority` | Added | `RecordedCall.check` | §6:16 | Q |
| `types.py` | `EpisodeProcessingRecord.requesters` | Added | `WorkFacts`' `authority`; `JoinedInput.facts` | §5:4 | Q |
| `types.py` | `ScheduledTask.requesters`, `TaskSpawn.requesters` | Added | `person`, `author`, `author_person`, `setting_level` | §5:5 | Q |
| `types.py` | `WorkFacts`, `WorkAuthority`, `AuthorityKind`, a task's four author fields | Changed: derived, never stored | — | §5:7 | Q |
| `types.py` | `InputSender` | Changed: `speaker` in place of `person` and `level` | — | §5:6 | Q |
| `types.py` | `ApprovalRequest.addressees` | Added | `ApprovalRequest.person` | §7:1 | Q |
| `types.py` | `ApprovalTap.speaker`, `ApprovalTap.sureness` | Changed | `person`, `level`, `level_read` | §7:2 | Q |
| `types.py` | `RequesterDoubt`; `ProposedActivationUnderstanding.unsure_of_requester`; `ActivationUnderstanding.unsure_of_requester` | Added | — | §8:1, §8:2 | M |
| `types.py` | `KindTable.audience`, `StartingTable.audience` | Added | A place's declared audience, for a kind | §10:5 | Privacy lane |
| `protocols.py` | A member that writes a kind's audience, on the store and on `AssistantEngine` | Added | — | §9:5 | Privacy lane |
| `types.py` | `CallCheck`, `CallCheckKind`, `CheckRun`, `CheckedFor`, `CheckedForKind`, `CheckOutcome`, `CheckOutcomeKind`, `WorkFacts`, `WorkAuthority`, `AuthorityKind`, `ScheduledTaskAuthor`, `RecordedCall.check` | Retired | — | §10:6 | Last lane |

These rows are a breaking contract change under golden rule 5. A row that changes a Protocol
lands as a triad change, its conformance suite and canonical fake with it (ADR-0137 §3). The
functions `check_authority` and `check_confirmed` (§6:1, §6:9) are `orchestration/`'s and no
`core` symbol. ADR-0417's types (`Speaker`, `UNKNOWN`, `Viewers`, `Score`, `HUB_ENTITY_ID`,
`lowest_sureness`, its requesters value) are used here as ADR-0417 names them, under whatever name
its lane gives a value it leaves unnamed. Every other name is the building lane's.

### 13. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession on ADR-0016's status line and
> in a dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving
> its ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0016 §1, `ToolDefinition`'s field list and its required-field clause | **Partially superseded** in one scope: the addition of `kinds`, optional, absent meaning the declaration names no kind, a seventh recorded exception taken on ADR-0380 §2's fail-closed ground | §4:1 |
| ADR-0413 §2:4, §3:1 to §3:3, §3:6, §6:3 to §6:11 | One voice per speaker at its lowest sureness, read against its row; the skip | §6:2 to §6:4 |
| ADR-0413 §4:2, §4:4, §4:5, §4:7, §4:8, §5:1, §5:4 | Addressees; the ticket's call at confirmed; an answer at normal | §6:8, §6:9, §7 |
| ADR-0413 §5:2, §5:5, §5:6, §6:15, §6:17; ADR-0414 §16 | Requesters found and stored | §5:1 to §5:5 |
| ADR-0413 §7, with ADR-0414 §2:8 and §5:2 | The lowering as one field, read through the score | §8 |
| ADR-0413 §3:5, ADR-0413 §11 | The policy's `CONFIRM` no outcome of its own; its obligations | §6:17 to §6:19 |
| ADR-0414 §10a:1, §10a:3 | A privacy shortfall a fixed ground, answered by the ticket; computed by no one here | §6:5, §6:6, §6:9 |
| ADR-0414 §14:4 | Whom a card asks, the requesters who could | §7:1 |
| ADR-0414 §15:6 | `could_use`'s authority filter removed by the lane building §15 | §6:21 |
| ADR-0415 §3:1 to §3:6, §4:1 to §4:13, §5, §6:6 to §6:15, §7:1, §8:1 | Kinds, rows, the table, the read, starting rows, the commands | §2 to §4, §9 |
| ADR-0417 §2:2, §3, §4:6, §7:3, §7:4, §8:9, §9, §15 | Confirmed read only on a ticket; requesters stored; each later shape change ships its upgrade | §5, §6:10, §10 |
| ADR-0379 §3:1 to §3:3 and §4, read of rows | The outcome per voice and the row a ruling names | §6:11 to §6:15 |
| ADR-0367 §3:6, §4:6's first sentence, read of rows | A row under a stable identifier, named by a ruling resting on it | §2:7, §6:15 |
| ADR-0380 §2, §3 | Kept for the decoded `default_grant`; mirrored for `kinds` | §4:1, §4:4 |
| ADR-0368 §2:4, §2:5 | Requesters found once, a join adding none | §5:4 |
| ADR-0340 §4:1 | Stands; its author reads from the requesters | §5:8 |
| ADR-0326 §3:4, §4:1, §4:2, §4:4, §7:2 | The line store's drop and its ruling; each later step's upgrade | §3:12, §3:13, §10 |
| ADR-0376 §6:2, §6:3, §6:5 | The commands' gate and maker as built | §9:3, §9:4 |
| ADR-0137 §2; ADR-0015 §5; ADR-0124 §9:2 | Triad lanes, after this merges; protocol bumps | §1:1, §3:11, §10:7 |

**ADR-0416** was read for conflict: it stops jobs that read content, writes no rule on the check,
and its `remember` not being offered leaves the kinds of `remember_fact` declared, each with its
starting table. Nothing here changes a rule of it, nor of ADR-0413, ADR-0414, ADR-0415 or
ADR-0417. Read through and standing: ADR-0021 §1, §3 and §4; ADR-0321 §6:1; ADR-0361 §2:9 and
§5:1; ADR-0397 §6:3 to §6:8, read of the reply kind; ADR-0402 §2:2; ADR-0407 §8:5; ADR-0411 §2:3;
ADR-0194, the spend gate.

### 14. What building it would need

Named so the build can be scoped, each by what it delivers, and made by none of this decision.
Lanes that touch `core` never run together.

1. **T, the table store.** §2's types and `read_row`, §3's Protocol as a triad with its SQLite
   store over `permission_lines.db`'s file creating its tables on a new file, its conformance suite
   checking §2's laws, and its fake. Not wired into the composition. After ADR-0417's types lane.
2. **R, rows decide.** `ToolDefinition.kinds` and the sorting beside each declaration (§4), the
   starting values and their writing at start (§3:14 to §3:16), the table store wired in its file
   with its upgrade dropping the lines and its carry (§3:12, §3:13), the interim reading (§10:2),
   the policy, register, reply-line, *confirm* and audit changes (§6:15, §6:17 to §6:21), the row
   commands on the engine, the wire and the CLI (§9), the audit trail's test against a file the
   previous release wrote (ADR-0380 §3:2's manner), and `CheckOutcome.bar` widened to admit
   `confirmed` (§10:2) with its memory step and test, the readers that carry it outward taking it:
   `_check_outcome` in `interfaces/episode_inspection.py`, which renders it, and the wire, which
   carries it in `EpisodicMemory.processing_record` (`wire/envelope.py`) under ADR-0124 §9:2.
   After T and the owner's ruling (§3:13).
3. **Q, the new check.** Requesters stored and their conversions (§5), `check_authority` and
   `check_confirmed` (§6), `RecordedCall.authority`, the request's addressees and the tap (§7), each
   store step with its upgrade and test (ADR-0417 §8:9). After R, ADR-0417's format step and
   identities lane, and the lane that makes writes carry the activation's score.
4. **M, the lowering.** §8's field, its stamps and understanding's prompt, its wording the owner's.
   After the writes lane.
5. **The privacy-in-use decision's lanes**, the audience among them (§10:5).
6. **The last lane's removals** (§10:6), with ADR-0417 §9:6's.

### 15. What this decision leaves to others

- **The privacy-in-use decision:** how a privacy shortfall is found and shown, a kind's audience
  and its starting values, where a request may be shown, how a target's audience is looked up, and
  the tool filter's replacement (§6:6, §6:21, §9:5, §10:5).
- **#3988:** whether a confirmation request is raised by the call that fell short or by a following
  `request_approval` call, and what the sent record stores (§6's notes).
- **Device roles** ([#3801](https://github.com/leonapivato/ai-assistant/issues/3801)): who may run
  the row commands (§9:4).
- **The groups work:** who is in the household (§4:8).
- **The powers work:** who acts for the hub beyond its person, and whether a holder must make a
  speaker's own row (ADR-0415 §9, §13).
- **A tool someone adds:** a seam for a tool outside `orchestration/` with several kinds (§4).
- **A second person admitted:** which requester a lowering names, and the derivations of §5.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 16. For the owner

1. Will you record, on a GitHub issue, the ruling ADR-0326 §3:4 and §4:4 ask for: that the table
   store's step drops every permission line you made, standing or removed, on every person's hub
   that holds them? Your made lines stop counting either way; rows start from ADR-0415's starting
   rows, and you can re-make any as a row by command.
2. Will that ruling, or the format step's, also cover the last lane dropping each episode's stored
   record of the built check, which the new check replaces and nothing can convert?
3. The policy's two settings that refuse a tool's every call by its risk or reversibility
   (`deny_at_risk`, `deny_at_reversibility`) ship unset and no merged clause names them: keep them,
   or retire them as a "never"?
4. A search or forecast with no cost entered starts at confirmed; entering a cost later changes no
   row. Should a kind whose table nobody has changed follow the cost instead?
5. Understanding's prompt gains the question whether it is unsure who it is talking to, and
   planning loses the hint "Always needs approval first": both wordings are yours.

### 17. Whose each point is

The owner's, verbatim: the build, "do the one build, no milestone needed, can you ratify when the
permissions is done and work overnight" (2026-12-06, to the coordinator). Every rule ADR-0413 to
ADR-0417 state that this decision quotes or restates keeps those decisions' own provenance, as
their own whose-each-point sections record.

**This decision's own, not an owner ruling:** every name and shape in §2 to §9; `CATCH_ALL_KIND`'s
value and every kind's name; Unknown's row held as presence (§2:8); a row that never changes (§2:7);
the table store as the line store's successor in its file, and its drop of the lines (§3:12, §3:13);
the starting values held in `permissions/` and written at start, and §3:15 read when a table is
first written; `kinds` optional, the exception to ADR-0016 §1, and `default_grant` kept for decoding
(§4:1, §4:4); `send_text`'s order and the household read as the owner alone (§4:8); requesters found
once, and every derivation and conversion of §5; addressees as persons (§6:8); §6:14's choice of
row; `RecordedCall.authority` beside `check` (§6:16); the policy, `PermissionOutcome`, the deny
thresholds, route (c) and `resolve` kept (§6:17 to §6:19); an answer settling only from an addressee
at normal (§7:3); lowering every person or entity requester (§8:3); the lanes, their order, the
interim reading and the audience landing apart (§10); `CheckOutcome.bar` widened to admit
`confirmed` in R's own memory step, the correction of §10's note on what R stores, and §12's row
for it (§10:2, §12), ruled by the coordinator on 2026-12-06; §11 to §16; and every wording.

**This decision's own and not shown to the owner:** §6:22 and §6:23, a call that names a stored
record checked on the activation's score taken together with that record's, raised by the review
session and checked by the coordinator against the merged text on 2026-12-06.

## Consequences

- One shape for every permission: a kind's table of rows, each row a fixed record with an
  identifier, one function reading it, and every change kept.
- A tool's declaration names its kinds and its code sorts each call; a declaration that names none
  can be called by nobody, so a forgotten field fails closed.
- Every made line is dropped once, on the owner's recorded ruling; the hub starts from ADR-0415's
  starting rows.
- The policy keeps its place as the ruling the audit trail records, without its asking rules; its
  stored `CONFIRM`s read unchanged.
- One function decides authority from the score, the requesters and the table; a short call asks
  the person requesters who could confirm, and a ticket's call is checked for its confirmer at
  confirmed alone.
- A work's and a task's requesters are stored; the built facts and author fields live on as derived
  values until the last lane.
- Harder: the build swaps the check twice, lines for rows inside the built check (R) and then the
  check itself (Q), and three stores change shape in Q.
- **Revisit** when a second person is admitted (§5's derivations, §8:3, §6:8's persons), when an
  entity gets a confirmation mechanism, when the groups or powers decisions land, and if the owner
  rules §16 otherwise than §3, §6:19 or §3:15 assume.

## Alternatives considered

- **Carry made lines into rows.** A line allows by union and a row is read own row first, so a
  converted line can refuse what it allowed; limits, things and conditions have no row (§3's note).
- **Retire `permission_lines.db` and open a new file.** The required upgrade check fails on the
  file the head no longer claims (ADR-0326 §7:2).
- **Keep made lines unread in the file.** Their types hold `none`, which the last lane removes, so
  they could not be read back; and nothing would read them.
- **A required `kinds` field.** Every decision the audit trail holds embeds a declaration without
  it, and rewriting them breaks ADR-0021 §1's verbatim record.
- **A row whose threshold changes in place.** A ruling naming the row would then name a threshold
  it never rested on (ADR-0367 §3:6).
- **Retiring `ActionPolicy` with its rules.** The audit trail's record of each ruling, and the deny
  thresholds no clause names, rest on it (ADR-0021 §1, §4).
- **One lane swapping lines for the new check at once.** The new check needs stamps and requesters,
  which wait on ADR-0417's format step; R lets the tables, kinds and commands land first.
- **A mode constant between the two checks.** Not taken, as ADR-0417 §9:4 has it.
