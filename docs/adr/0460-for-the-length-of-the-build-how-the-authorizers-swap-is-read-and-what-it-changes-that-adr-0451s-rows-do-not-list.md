# 460. For the length of the build, how the authorizer's swap is read, and what it changes that ADR-0451's rows do not list

- Status: Proposed
- Date: 2026-12-15
- Scope: lane PO-d2, the swap at the authorizer (ADR-0451 §2:3), and what it does that ADR-0444
  §15's, ADR-0451 §9's and ADR-0455 §9's rows do not name, holding for the length of the build
  alone, each point until the moment §8 names for it. It states its status and scope (§1); why
  the swap is not cut (§2); the end of the privacy ground's withholding (§3); clauses that name the
  check of a send (§4); the reason words (§5); what a builder would otherwise guess (§6); what
  changes against `main` (§7); what ends when (§8); earlier decisions (§9); what it leaves (§10);
  and whose each point is (§11).
- Authorization: the coordinator's rulings of 2026-12-15, given to the lane that wrote this
  decision, which the coordinator assigned 0460 (§11). The work is owner-directed and under no
  milestone, by the owner's direction of 2026-12-06 that the one build needs none. No owner
  sentence is quoted here and none was asked: **every rule below is the coordinator's ruling, and
  every wording this decision's own** (§11).
- **A decision only.** It changes no Protocol member, type, field, store, stored shape, wire frame
  or code. It reads what ADR-0420's way out, ADR-0444, ADR-0451 and ADR-0455 leave open for the
  change that swaps the check of a send for `check_privacy`, so it takes the architecture review.
- **Partially supersedes**, for the length of the build: ADR-0456 (§5:1, in *and the send's
  check*, from PO-d2's merge). It **amends** the unmarked text of ADR-0451 (row V11's and its
  note's *the one row that sends where `main` refuses*, and the Consequence *One row sends where
  `main` refuses*), ADR-0444 (its header record from ADR-0451, in *the one row where the swap
  sends what `main` refuses*), ADR-0455 (the Consequence *A first-pass block at people no one never
  causes a re-run on its own ground*, and §11's row on ADR-0449's rows U5 and U6), ADR-0449 (its
  header record from ADR-0455 on rows U5 and U6) and ADR-0444 (§15's bullet *An email*, and the
  Consequence *What changes for a person is §15's rows* as ADR-0451's record leaves it) (§9). It
  amends nothing else.

## Context

ADR-0451 §2:3 gives PO-d2 the swap: the authorizer calls `check_privacy`, supplied with PO-d1's
reads, and hands the ground, with ADR-0420 §4:8, §4:9 and §4:11, the sorting, every removal ADR-0420
§4:10 lists with every other reader of what it removes, and the rest. A brief for PO-d2 was drafted
on `main` at `34b8d1716`, before PI-b3b and PI-b3c, with notes naming clause pairs that seem to pull
apart for it, an outcome that may move with no row, a list of what a builder would have to guess,
and a size beyond one external review window. ADR-0444 §17:1, ADR-0451 §12:1 and ADR-0455 §12:1 bar
citing them for a case their rows do not name. The coordinator ruled each point; the lane writing
this decision checked each ruling against the merged text and the code and reports where one did
not hold (§11). ADR-0451 and ADR-0455 did the same for PO-d and PI-b3.

**As read**, on `main` at `80a270534`, and at `b503c9bcc` for ADR-0457 and ADR-0459, merged since
by decision files alone. Lanes PI-b3b, PI-b3c, PT-b, PO-e and PW are not built; nothing below says
that an unbuilt lane is merged. Each fact is marked *read* (from the text or
the code), *evaluated* (by running `core`'s and `orchestration/`'s pure functions, or the import
graph, on `main`), or *not driven* (no run through the engine or the composition root establishes
it).

- **What the mark meets.** `ActivationState.mark` is the work's floor (`ActivationState.floor`, its
  trigger's labels met with each joined input's) met with the shown of every run that counts
  (`counted_runs`), each run's shown the meet of its blocks' people (`RunBlocks.shown`,
  `people_of`). A label is `derived_reach` of its input's score, and a stored record's people are
  its placement's reach, `derived_reach` of its score (`DerivesLabels.labels`,
  `DerivesPlacement.placement`). A block rendered from no score contributes the conversion of its
  people (`converted_contribution`), whose persons are those people, or no one where the
  conversion fails (`_UNCONVERTED`). *Read; the conversion evaluated for people anyone, no one and
  the owner, at a say of nothing, unread and unruled.*
- **What the activation's score leaves out.** `ActivationState.activation_score` takes the
  trigger, each join and each block of every run that counts for the say (`counts_for_said`,
  every run but a digest's), from the first run a re-run did not discount, with the lowering's and
  the start's kept stamps, whose viewers are anyone. A re-run discounts the same runs from the mark
  (`rerun_mark`, `_runs_discounted`). A relay mark is in neither: the mark meets no relay mark, and
  `checked_score` adds Unknown's live stamp at viewers anyone for it. *Read.*
- **The check of a send's test.** `send_outcome` and `card_outcome` compare the mark, a people set
  of persons, with a place's audience as its kind declares it (`audience_of`), through
  `inside_the_mark`; `PhasePath._covers` reads the same for `_not_covered` and `_couldnt_finish`.
  *Read.* A reply into a place whose declared audience is the owner, from a work whose mark names
  another person alone, is `no_persons_work` in a stranger's work and `for_outside_the_mark` in the
  owner's, and a card's panel likewise; `audience_covered` of that person's privacy and a target
  audience naming that person alone is true, and so is that of an entity's privacy and a target
  audience naming that entity alone. *Evaluated.* A place's audience and starting viewers may name
  persons, entities and groups, and the place commands refuse only a person the hub does not hold
  or an audience the starting viewers do not cover (`place_viewers_arguments`, `set_audience`,
  `set_starting_viewers` in `orchestration/place_acts.py`). *Read.*
- **An email.** On `main` an email's audience is anyone wherever it names a recipient
  (`email_audience`), so it is `beyond_the_mark` in a person's work whatever its row. After the
  swap its target is the persons its recipients' addresses are linked to (ADR-0429 §6:1, §6:2) and
  its provider the entity linked to its account (ADR-0420 §3:3): a privacy of the owner and that
  entity covers an email to the owner's own linked address. *Evaluated.* `send_email` is registered
  in production only where the deployment configures an account (`settings.send_email_connection`
  and `send_email_endpoint`, `build_send_email_integration` in `app/composition.py`), and a row
  changes only by a hub command (ADR-0415 §6:7; `AssistantEngine.set_row_threshold`). *Read.*
- **The swap's surface in the tests.** `mypy` checks `tests` strictly (`pyproject.toml`). Fifteen
  test files outside `tests/orchestration/test_send_check.py` import `SendCheckMode` or pass a
  `send_check` argument, 357,008 bytes as files; `orchestration/send_check.py` is 11,007 bytes and
  `tests/orchestration/test_send_check.py`, which tests its functions alone, 9,113. *Read; counted
  by `git grep` and `wc -c`.*
- **The seam.** The independence contract *the phase modules are independent of each other* lists
  `orchestration.authorizer`. `named_records` reaches `acting` and `planning`, and `call_audience`
  reaches `recall`, `understanding`, `acting`, `planning`, `digesting` and `authorizer` through
  `place_acts`, `telegram` and `phase_path`; both reach `held_results`, which *only acting and
  digesting reach the held results* forbids the authorizer; `privacy_check` reaches no phase module. *Evaluated by
  the import graph (`grimp`).* `PhasePath.attach_audiences` hands the authorizer's round the
  declared audience callable and `card_line`, `kind_audience` of the line's channel type, from
  `Engine.__init__`. *Read.*
- **What the round carries.** `RoundToAuthorize.score` is `checked_score()`, the activation's score
  with the live stamps, and the round carries no score without them. A message's audience is its
  place's declared one, set by `PhasePath._heard`. The tables and the trust marks are read for each
  call's check and, after a read fails, not read again in the round: that call and every later call
  are not done (`AuthorizingStage._tables_now`, `_trusted`). *Read.*
- **A kind with no table.** For an owner's call of a kind with no table, `check_authority` given no
  table and given a table of that kind holding no row each refuse `no_one_to_ask`, the owner's
  voice short by speaker. *Evaluated.*
- **The tests that name readers.** PI-b1's named test, as PI-b2 left it, is
  `test_only_the_person_block_reads_the_values_or_the_start_test` in
  `tests/orchestration/test_the_privacies_a_work_holds.py`, not the name ADR-0455 §12 gives; it
  fails on a reader of `present_privacy` it does not name. PO-d1's
  `test_the_phases_audience_callable_stays` asserts that `attach_audiences` keeps both `audience`
  and `card_line`. *Read.*

**Words** are ADR-0420's, ADR-0444's, ADR-0451's and ADR-0455's: the check of a send, the mark, a
first-pass block, its people, the privacy ground, covered and short, the build, the last lane.
**PO-d2** is ADR-0451 §2's. **The withholding** is ADR-0455 §6:1's: the privacy ground not given
for a first-pass block whose people are no one, which PI-b3c builds. A bare section reference, such
as §3:1, is to this decision.

## Decision

We will build PO-d2 as the one change ADR-0451 §2:3 names; have it end the privacy ground's
withholding in the same change; read the merged clauses that name the check of a send as naming
`check_privacy` from its merge; settle its reason words; read four points a builder would otherwise
guess; and record four outcomes no merged row lists. We will also say when each point ends and what
each changes against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §3, §5 and §6 hold from this decision's merge, each until the moment §8 names for
> it and at the latest until the last lane, and decide nothing about the finished design; §4 holds
> from PO-d2's merge and does not end with the build.

> **Normative.** A lane building this decision changes no Protocol member and adds no `core` type,
> field, value, stored shape or wire frame.

### 2. The swap is not cut

PO-d2 stays one change, as ADR-0451 §2:1 and §2:3 have it; this decision records no cut and
supersedes nothing of ADR-0451 §2.

**Why.** A cut into the swap and a later removal of what it leaves with no reader can be made
without leaving a reader outside the removed module, an unused import or a clause breached between
the merges: once the swap has removed every reader ADR-0420 §4:10 names, `orchestration/send_check.py`
is read by its own test alone, as `check_privacy` was between PO-c and PO-d2. But the removal can
then hold that module and `tests/orchestration/test_send_check.py` alone, 20,120 bytes (*counted*).
Every other test that names the mechanism passes the authorizer's `send_check` argument or imports
`SendCheckMode`, which the swap removes as readers ADR-0420 §4:10 lists, so `mypy` fails it until it
changes, or it asserts an outcome of the mark's check, which the swap moves; each changes in the
swap's own change. So a cut leaves the swap's size as it is, less one module and its test, and adds
records on ADR-0451 §2:1, §2:3 and §2's note for that alone. How a change that one external review
window cannot read is reviewed is the coordinator's, under the review rule in force, not this
decision's (§10).

### 3. The end of the privacy ground's withholding

> **Normative.** PO-d2 removes the withholding, wherever PI-b3c builds it, in the change that
> replaces the check of a send against the mark with `check_privacy`, so that from PO-d2's merge
> ADR-0420 §7:1's privacy ground is given for a first-pass block whose people are no one as for
> every other block that ADR-0449 §4:2 does not except, where the cut's mode decides.

> **Normative.** From PO-d2's merge, row K1 of §7 stands for the length of the build as ADR-0420
> §7's own outcome arriving with the withholding's end, and no lane of the build ends it.

**Why it follows.** ADR-0455 §6:2 ends §6:1 "when the check of a send against the mark is replaced
by `check_privacy`", and ADR-0455 §6's note gives the reason: the mark is what `main`'s check of a
send reads, and once `check_privacy` reads the activation's score in its place, a re-run counting
that score afresh is ADR-0420's own design. Left in the code past that merge, the withholding would
answer no ground where ADR-0420 §7:1, as ADR-0449 §4:2 alone then supersedes it, gives one. It is no
reader of the mark (it reads a block's people, *not built, so not read*), so ADR-0420 §12:1 does not
by itself put it in PO-d2; ADR-0455 §6:2's moment does, and the change that makes that moment is
PO-d2. ADR-0451 §2:3 lists what PO-d2 builds and says nothing it would make false by one more
removal another merged clause already times to its merge: a stacked addition (ADR-0082 §1), with no
record on ADR-0451.

**What then moves (row K1).** A first-pass block whose people are no one and whose privacy does not
cover the cut's privacy is shed, the work re-runs once, its second pass is not shown the block
(ADR-0420 §7:3), the block is held and kept back from every later run (ADR-0455 §6:3), and the score
is counted afresh (ADR-0438 §2:6), so `check_privacy` reads a score the shed block is not in
(ADR-0420 §4:2): where it covers their place, a reply and a card `main` refuses as outside a mark of
no one are sent. ADR-0449's rows U5 and U6 occur as written on that block's own ground: a re-run
where `main` had none, and the work's later writes at its own score (§9 records the notes that said
otherwise).

**Tested against the finished design.** ADR-0414 §9:1, "the CUB's voice and its hold go together",
§9:2's re-run on an earlier CUB that would narrow the privacy and that the request does not
continue, ADR-0420 §7:3 and ADR-0394 §4:4 have the pass that replies not shown the block, its mark
met afresh. ADR-0420 §4:2 and §4:3 cover a call where the score the second pass holds covers its
audience. Nothing the finished design refuses is sent: it refuses a reply checked against a score
that holds the block, and the reply K1 sends is made by a pass not shown it (ADR-0394 §4:5: nothing
the first pass found or wrote is shown to the second), from a score that does not hold it. It is
ADR-0455's row X14 in kind; X14's *From* names PI-b3b and PI-b3c, so K1 is a row of its own.

**Row V11's reach (ADR-0451 §9).** V11's fault route is "a work of the owner's holding a block whose
reading is missing (ADR-0448 §3:1, #4091), which narrows its privacy and mark to no one". From PO-d2,
such a block met at the first pass and not excepted is shed and the work re-runs, so the route stays
for a block the ground does not shed: one first met after the first pass's understanding (at
planning, as ADR-0449's row U6 says, or in the second pass), one ADR-0449 §4:2 excepts, and one a
first-pass link names; this list is not exhaustive (*read*). V11 states its case by its condition, "a
work whose privacy is no one", and its route by "holding" such a block, so no sentence of ADR-0451
becomes false by this, and none takes a record for it; §9 records V11's *the one row*, which K1 and
K2 make false.

### 4. Clauses that name the check of a send

> **Normative.** From PO-d2's merge, a merged clause that names the check of a send, or a send's
> check, as a check a call, a text or a card passes reads as naming the privacy check, `check_privacy`
> against the call's audience as ADR-0420 §3 and §4 find it, and a clause that names the mark as
> what such a check reads reads as naming the activation's score; `ActivationState.mark` stays, read
> by the writes and the episode's record of it, and a clause naming it there reads as before.

**The clauses found**, among those of decisions merged after ADR-0444 §13's table, by a sweep of
their marked clauses for the check of a send, the mark and their symbols. This list is not
exhaustive.

| Clause | How it reads | Record |
| --- | --- | --- |
| ADR-0456 §5:1, *where the authority check and the send's check pass the call* | From PO-d2, where the authority check and the privacy check pass it | **Partially superseded** in that limb (§9) |
| ADR-0455 §6:2, *when the check of a send against the mark is replaced by `check_privacy`* | Names the moment; true as written | None |
| ADR-0454 §3:3, *contributes to the activation's score, and so to its mark* | The mark stays (§4:1); true as written | None |
| ADR-0441 §7:1, ADR-0444 §10:1, §12:5, §13; ADR-0451 §7:1 | Already name PO-d's removal or what follows it | None |

**Why ADR-0456 §5:1 takes a record.** ADR-0082 §1's test reads the earlier decision alone: a reader
holding §5:1 alone would expect, from PO-d2, a text into such a conversation stopped by the check
of a send against the mark, which the hub no longer runs; ADR-0444 §13 recorded clauses of that
kind for the same reason. Read with §4:1, nothing in it is false; a record is owed all the same,
because §4:1 is a later decision's.

### 5. The reason words

> **Normative.** Each reason PO-d2 gives for a call short on privacy in a person's work, alone or
> beside another condition that makes it need a yes, and for ADR-0451 §3:1's and §3:2's faults,
> states its condition
> and names no holder, count, name, record or audience; a call needing a yes on more than one
> condition gives each condition's words; a fixed ground PO-d2 does not hand, `holder_ticket` among
> them (ADR-0458 §9:5), is worded as neither the repeat nor the privacy shortfall.

The words, the coordinator's, which PO-d2's lane may better and record in its pull request:

| Condition | Words |
| --- | --- |
| A call short on privacy, in a person's work | "this call needs the person's yes: it would be seen more widely than what this work has taken in, or what the call names, allows" |
| Its voices short as well | "this call needs the person's yes: this work is not sure enough of them, and it would be seen more widely than what this work has taken in, or what the call names, allows" |
| A deliberate repeat as well | the repeat's words as `main` gives them, then "; it would also be seen more widely than what this work has taken in, or what the call names, allows" |
| ADR-0451 §3:1: who would see the call could not be read | "who would see this call could not be read, so it is not done" |
| ADR-0451 §3:2: a named record's score could not be read | "what this call names could not be read, so it is not done" |

**Why these.** `main` words a call needing a yes as "this call needs the person's yes: " and its
condition (`_NOT_SURE_ENOUGH`), and a check that could not run as what could not be read and "so it
is not done" (`_CHECK_UNREAD`); the words keep both forms. A privacy shortfall reaches a provider, a
target or a stated audience, and an unresolved provider or an unidentified target, so "seen more
widely" is true of each and names none; the privacy compared also holds the scores of the stored
records the call names (ADR-0420 §4:2), which the work has not taken in, so the words name both. A
call short on privacy in a work that is no person's is not done and asks no one (ADR-0444 §9:5),
told `main`'s words for a call no one is asked about (`_NO_ONE_ASKED`), which §5:1 does not
reach. ADR-0451 §3:2 has its call not done "as §3:1 has it":
read as §3:1's outcome, with a reason true of its own fault, since "who would see the call" is not
what failed. The card's and a held message's words, ADR-0420 §4:9's "saying that no place can show
its card" and §4:8's, are PO-d2's lane's in the same forms.

### 6. What a builder would otherwise guess

> **Normative.** The connection a call of `search_web` or `read_forecast` reaches is read from the
> account connections registered on the hub for its account kind (ADR-0420 §3:3), never narrowed by
> which connections a work is shown or offered.

> **Normative.** A read a call's check needs, its look-up (ADR-0451 §3:1), a named record's score
> (§3:2 there) or the sorting's read of its place (ADR-0451's row V10), follows the build's habit
> for the tables and the trust marks, as ADR-0451 §3's note has §3:1 follow it: it is made for each
> call that needs it, and after its first fault in a round that call and every later call of the
> round whose check needs a read from the same store are not done, the read not made again.

> **Normative.** A kind with no table is handed to `check_authority` with no table; a table built
> only so the look-up can read a stated audience of no one (ADR-0451 §4:3) goes to the look-up
> alone.

> **Normative.** Each test ADR-0451 §8:2 has PO-d2 mark as holding asserts the row's outcome as it
> stands and passes on it, its docstring saying it holds until ADR-0451 §8:3's test passes and that
> the lane making that test pass turns it; none is an expected failure.

**Why each is ruled.** §6:1: ADR-0420 §3:3 says "registered"; the round's connections section lists
every account registered on `main` (*read*), and a lane narrowing what a work is offered would,
read the other way, make a provider unresolved by what a work was shown. §6:2: ADR-0451 §3:1 binds
"the call", and its note says it "follows the build's habit for tables and trust", whose code reads
for each call's check and, after the first fault in a round, stops that call and every later one
without reading again (`_tables_now`, `_trusted`); §6:2 takes the note's reading, scoped to the
calls that need the store that failed, and so writes no record on ADR-0451. **A known limit, not a
rule**: where the fault passes, a later call whose own reads would all have succeeded is not done
where the finished design would run it (*read*). §6:3: the evaluation in the Context shows an empty table
gives the same check today; the rule keeps it so whatever a later table's default holds. §6:4: "marked
as holding" reads as a docstring or as an expected failure; an expected failure passes whether or
not the row holds. ADR-0457 §7:2 reads ADR-0449 §8:3's pins the same way.

**The lane's, each pinned by its own test (no rule).**

- The seam: the authorizer imports neither `named_records` nor `call_audience` (the Context), so
  `PhasePath` hands it what they read, as `attach_audiences` hands the audience callable, the
  engine attaching the stores; the form is the lane's. The round's activation score with no live
  stamp is a value of its own beside `RoundToAuthorize.score` (ADR-0444 §6:1). Where the line's
  place string comes from is the lane's.
- Whether a fixed ground's ask is met after the policy, as `_repeated` is, or with the voices'
  (ADR-0444 §17, ADR-0451 §12): tests show a short call never runs unconfirmed and a deny still
  refuses.
- PI-b1's named test, under the name the Context gives, names PO-d2's reader of `present_privacy`
  (ADR-0420 §4:11); PO-c's `test_nothing_in_src_calls_the_check_or_the_look_up`, PO-d1's
  `test_swap_reads_unwired.py` and `test_the_phases_audience_callable_stays` (its `card_line`
  limb) turn with the swap, `attach_audiences`' `audience` callable staying (ADR-0451 §12).
- What `RoundMessage.audience` becomes: the sorting reads `sorting_audience`, never the declared
  audience `_heard` sets (ADR-0451 §6:1), and a read that fails reaches the sorting so that a text
  that is no reply and into no requester's own place is a broken call and a reply or a text into a
  requester's own place sorts as before (row V10).
- `_not_covered` and `_couldnt_finish` read `place_target_audience`, so a place that cannot be read
  is covered only where the present privacy is anyone (ADR-0444 §5:4).

### 7. What changes against `main`

Each row is a case where what a call, a message or a card does changes as PO-d2 lands and no merged
row lists it, in production composition with one person admitted. Marked with one of: *only
lowers*; *a send can now go out*; *a refusal becomes an ask*; *test-only*.

| Row | Case | `main` | From PO-d2 | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| K1 | A first-pass block, not the work's own input, whose people are no one, whose privacy does not cover the cut's privacy, that no first-pass link names and ADR-0449 §4:2 does not except, where the cut's mode decides. Known cases, not exhaustive: a block whose reading is missing (ADR-0448 §3:1, #4091) that ADR-0449 §4:2 does not except (*read*); another work's entry at people no one whose say holds a stranger, adds no one, was not read or is the owner's (*evaluated* by ADR-0455 on `core`) | One pass (ADR-0455's rows X8, X9); reply and card refused as outside a mark of no one | Shed; the work re-runs; the score is counted afresh; the reply and card are sent where that score covers their place | A send can now go out; the pass that replies was not shown the block | §3; ADR-0420 §7:1, §7:3; ADR-0438 §2:6; ADR-0394 §4:4; ADR-0414 §9:1; ADR-0455 §6:2 | No: X14 names PI-b3b's and PI-b3c's re-runs; ADR-0449's U5, U6 by what is shown | Route read; the sends read, not driven |
| K2 | A send into a place whose audience, as the owner's commands set it and every group resolved, does not name the owner and is not no one, from a work whose privacy covers that audience and whose mark leaves the owner out; a card onto the panel where the approvals place's audience is so set; and the card onto the line where the line's chat's audience, with its carrier, is so set. Known cases, not exhaustive: persons alone (a stranger's reply in a hub chat conversation whose starting viewers and audience the owner set to name a person `create_person` made); entities alone (the common providers' group once it has members, or one entity) | Not done: the declared audience, the owner, is outside the mark (`no_persons_work`, `for_outside_the_mark`); the card likewise, and held off the line, whose `card_line` is the declared audience | Covered: the reply is sent where its row passes; the card covers the panel and a request is written; it goes onto the line where that surface is covered | A send can now go out; reached only by the owner's commands | ADR-0420 §4:3, §4:9, §8:2, §8:4; ADR-0451's V11 for an audience of no one | No: V11 names an audience of no one; ADR-0444's row 5 one set wider | Outcomes evaluated for a person and for an entity; route read, not driven |
| K3 | "Couldn't finish", and planning's ADR-0412 §4:6 line, for a place the present privacy covers whose declared audience the mark does not hold. Known cases, not exhaustive: a digest's run that narrowed the mark before its findings are shown (timing not verified); a work after K1's re-run; a place whose audience is set as K2's or V11's | Held: not written; listed as not covered | Written; not listed | A send can now go out: the fixed message, listing the effects that happened | ADR-0420 §4:11; ADR-0438 §2:2; ADR-0444 §6's note on row 9; §3; K2; ADR-0451's V11 | No: ADR-0444's row 9 and K1, K2 and V11 name sends, and ADR-0444's row 8 marks §4:11 as only lowering | Read |
| K4 | A `send_email` call whose provider, the entity linked to its account, and whose target, the persons its recipients' addresses are linked to, the work's privacy covers, its kind's row lowered by the owner's command so that its voices pass. Known case, not exhaustive: an email to the owner's own linked address from a default-chat work whose privacy names the email account's entity among the common providers | Asks: each recipient reads as anyone (`email_audience`), beyond the mark, whatever its row | Covered: runs unasked where its row passes | A send can now go out: a call `main` asks about runs unasked; reached only by the owner's commands, in a deployment that registers `send_email` | ADR-0429 §6:1, §6:2 and its note; ADR-0420 §3:3, §4:3; ADR-0415 §5:9, §6:7 | No: ADR-0444 §15's bullet *An email* says it asks either way (§9 amends it) | Outcomes evaluated; registration read; route read, not driven |

**What else the mark meets, against the score.** Each of ADR-0438 §2:5's and §2:6's leavings out,
as its §7's note lists them: a digest's run before its findings are shown is in the mark and not in
the score (ADR-0444's row 9; K3); a re-run's first pass is out of both (`rerun_mark`), so nothing
moves by it; a relay mark is in neither, its live stamp at viewers anyone; a level with no stamp is
no part of a people set. The floor, each join's label and each run's shown name the persons of the
scores the activation's score takes (the Context), so they move nothing either; the score's
privacy also names entities, which ADR-0444's rows 1, 3 and 4 list where it lowers, and K2 and K4
where it covers what `main` refused or asked about.

**Who reads what K2 sends, and what it can hold.** The chat's page and every device in that chat
read such a reply, as for any reply `main` passes there; the place's audience is the owner's own
statement of who will (ADR-0451's note on V11, *read*). A stranger's reply holds only its own input,
what the work itself made and records at anyone, its ceiling (ADR-0420 §6:1; ADR-0383 §7:4;
*read*). An owner's work is covered only where every stamp in its score names every member of the
set audience (`viewers_cover`, ADR-0420 §2:1; *evaluated*), so nothing the owner stamped narrower
reaches the place; a digest's run, the one intake the score leaves out, reaches planning only as
findings, which the score then takes (ADR-0438 §2:2's note; *read*).

**Changes that move no call's outcome:** §2; §4; §5's words, which a later model reads where
planning's full view shows a needs-you reason (ADR-0451 §5's note); §6:1, where every account
registered is listed, as on `main`; §6:3, the evaluation in the Context; §6:4, test-only.

### 8. What ends when

| Point | Ends |
| --- | --- |
| §3:1 | When PO-d2 merges, the withholding removed |
| §3:2 and row K1 | Never by a lane of the build: ADR-0420 §7's own outcome against `main`; the owner may overrule it (§10) |
| §4 | Does not end: a reading of merged text after a mechanism it names is removed |
| §5, §6 | At the latest the last lane |
| Row K2 | Never by a lane of the build: ADR-0420 §4:3's covering, as V11 is |
| Row K3 | Its digest's run's case with ADR-0438's leaving out of a digest's run (its §2:2, which its §7's note groups with §2:5 and §2:6), at the latest the last lane; its other cases never by a lane of the build, as K1, K2 and V11 |
| Row K4 | Never by a lane of the build: ADR-0429 §6's own outcome |

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession on the status line of
> ADR-0456 and in a dated header note there, and its amendments in dated header notes on ADR-0451,
> ADR-0444, ADR-0455 and ADR-0449, with a qualifier on the status line of ADR-0451, atomically with
> this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; the changes take effect
> on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0456 §5:1, in *and the send's check* | **Partially superseded** from PO-d2's merge, for the length of the build: the privacy check | §4:1 |
| ADR-0451 §9's row V11, *The one row that sends where `main` refuses*, its note's heading, and the Consequence *One row sends where `main` refuses (V11)* | **Amended**: from PO-d2, rows K1, K2 and K3 also send what `main` refuses or holds back, and row K4 runs unasked what `main` asks about | §3, §7 |
| ADR-0444's header record from ADR-0451, in *the one row where the swap sends what `main` refuses*; ADR-0444's Consequence *What changes for a person is §15's rows*, as that record leaves it | **Amended**, as above | §7 |
| ADR-0444 §15's bullet *An email*, in *it asks either way, whatever its row or its kind's audience* | **Amended**: covered where the work's privacy covers its linked provider and linked recipients, then decided by its row, which the owner's command may lower | §7, row K4 |
| ADR-0455's Consequence *A first-pass block at people no one never causes a re-run on its own ground*, and §11's row on ADR-0449's rows U5 and U6 | **Amended**: from PO-d2's merge such a block causes one | §3 |
| ADR-0449's header record from ADR-0455, *Rows U5 and U6 do not occur on the ground of a block whose people are no one* | **Amended**: from PO-d2's merge they occur as written on that ground | §3 |
| ADR-0451 §2:1, §2:3 and §2's note | Applied: PO-d2 is one change; §3:1 a stacked addition | §2, §3 |
| ADR-0455 §6:1, §6:2, §6:3, §6:5, §6:6; ADR-0420 §7, §12:1; ADR-0449 §4:2 | Applied: the withholding ends at PO-d2's merge, in PO-d2 | §3:1 |
| ADR-0414 §9:1, §9:2; ADR-0420 §4:2, §4:3; ADR-0438 §2:6; ADR-0394 §4:4, §4:5 | Stand: K1 is their outcome | §3:2 |
| ADR-0451's row V11 and its fault route; ADR-0449's row U6 | Read: the route stays for a block the ground does not shed | §3's note |
| ADR-0454 §3:3; ADR-0455 §6:2; ADR-0441 §7:1; ADR-0444 §10:1, §12:5, §13 | Read: true as written | §4 |
| ADR-0451 §3:1, §3:2, §5's note; ADR-0444 §9:5; ADR-0458 §9:5 | Applied: the reason words' conditions | §5 |
| ADR-0420 §3:3; ADR-0451 §3:1 and its note; ADR-0441 §10:1; ADR-0451 §4:3, §8:2; ADR-0457 §7:2 | Read, each where it leaves two readings | §6 |
| ADR-0444 §6's note on row 9, §15's rows 8 and 9; ADR-0438 §2:2, §2:5, §2:6 | Read: what the mark meets that the score leaves out | §7 |
| ADR-0429 §6:1, §6:2 and its note; ADR-0415 §5:9, §6:7; ADR-0420 §2:1, §6:1, §8:2, §8:4 | Applied: rows K2 and K4, the covering as written | §7 |
| ADR-0451 §12; ADR-0459 §2:6 | Read: which change rewires the shared test helpers | §10 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause. A reader holding
ADR-0456 §5:1 alone would expect a text stopped by the check of a send (§4's note): a partial
supersession, recorded on its status line and in a dated note. ADR-0451's three sentences calling
V11 the one row that sends where `main` refuses, and the record ADR-0451 wrote on ADR-0444 saying
the same of the swap, are false from PO-d2's merge by K1, K2 and K3; ADR-0444's Consequence on what
changes for a person, as that record leaves it, is false by K1 to K4, and ADR-0444 §15's bullet on
an email by K4; ADR-0455's Consequence and §11's
row, and the record ADR-0455 wrote on ADR-0449, say without an end that a block at people no one
causes no re-run, false from the same merge. Each is unmarked and binds nothing (ADR-0089 §3:1), so
each is amended in a dated note under ADR-0070 §1. ADR-0449's, ADR-0444's and ADR-0455's status
lines lead with `Partially superseded by`, so their notes carry the whole record (ADR-0082 §2);
ADR-0451's reads `Accepted`, so it takes a qualifier beside its note. ADR-0420's record from
ADR-0455 on §7:1 states its end, "until the check of a send against the mark is replaced by
`check_privacy`", and stays true; ADR-0451 §2:3 stays true beside §3:1 (§3's note); ADR-0455 §6:2
and §10 time §6:1's end and stay true. **What was searched**: ADR-0451 and ADR-0444 whole; ADR-0455
§2, §6, §9 to §12 and its Consequences; ADR-0449 §4, §5, §8, §9 and its header; ADR-0456 §4, §5
and its rows; ADR-0420 §2 to §4, §7 and §12; ADR-0438 §2 and §7; ADR-0394 §4; ADR-0414 §9;
ADR-0418 §6; ADR-0429 §6; ADR-0441 §7, §8 and §10; ADR-0450 §3; ADR-0457's header and §7;
ADR-0458 §2 and §9; ADR-0459 §2; and every marked clause of ADR-0445 to ADR-0459 for the check of
a send and the mark. A sentence not read may still name the check of a send as present; §4:1 reads
it.

### 10. What this decision leaves to others

- **The coordinator**, as duties owed and not rules: telling the owner rows K1, K2, K3 and K4,
  with ADR-0455's row X14 and ADR-0451's row V11, as outcomes they can overrule, and naming each in
  the list owed before any deploy, K4 with whether the deployment registers `send_email` and links
  its account; how a change larger than one external review window, PO-d2 among them, is reviewed,
  which is the review rule's in force and not this decision's (§2); and, when PI-b3b and PI-b3c
  merge, re-checking
  where the withholding lives and in which modules, so PO-d2's fence holds them; X14's tests and
  ADR-0455 §8's fixture for reuse; PI-b1's named test as PI-b3b leaves it; which sight `authorize`
  is handed once the `covers` bound is built (ADR-0451 §3:2's reads go through it); and whether
  PW-a0's `holder_ticket` has merged (ADR-0458 §2:2), which PO-d2's fixed-ground outcome then meets
  and words as neither of its own grounds (§5:1).
- **PO-d2's brief**: every name, module and test; the points §6's last list names; the fixed-ground
  outcome's shape (ADR-0444 §17); a test for each of rows K1 to K4 where one can be made, K1 on
  PI-b3c's fixture; the change committed clause by clause, so it can be reviewed in parts, and the
  diff's size (`git diff origin/main...HEAD | wc -c`) in every report; and the shared test helpers
  (ADR-0451 §12): `tests/orchestration/say_support.py` imports `test_authorizer_send_check.py`'s
  helpers and is imported by five test files, and six files import those helpers. ADR-0459 §2:6
  reads ADR-0451 §12's *whichever of PO-d2 and PT-b merges second* as PT-b2 for what the swap
  rewires and as PT-b3 for a helper that reads a piece, so whichever of PO-d2 and PT-b2 merges
  second rewires what the swaps change in them, and PT-b3 makes `say_support.py` and
  `test_authorizer_say_check_decides.py` read no `WouldCarry` in step with PO-d2's use of
  `say_support.py`; whichever of PO-d2 and PT-b3 merges second rewires the other's part.
- **The owner**, as the merged decisions already leave to them: ADR-0420 §19's fifth question,
  "Which other providers get an entity at deploy, the email account's among them?" (ADR-0444 §17,
  ADR-0451 §12), on which row K4's known case turns.
- **The finished design**, as ADR-0451 §12 leaves to it: whether a place that takes text may be
  set to an audience of no one (row V11); and, this decision's own addition, whether it may be set
  to an audience that names neither the owner nor no one (row K2).
- **The last lane**: ADR-0438 §2:2's digest's run (row K3) and the endings §8 names.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 11. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-15, as given
to this decision's lane:

- §3, that PO-d2 ends the withholding in the change that replaces the check, with row K1 by its
  condition and its known cases those of ADR-0455's rows X8 and X9; the lane found the withholding
  no reader of the mark and §3:1 a stacked addition, so ADR-0451 takes no record for it.
- §3's note on row V11's reach; §4's reading and the record it owes, the lane finding the record
  owed by ADR-0082 §1's test where the ruling had it only where a sentence read so is false; §5's
  conditions and words, the lane putting the privacy ground's words in `main`'s form for a call that
  needs a yes and adding §3:2's; §6, the lane ruling four points as readings and leaving the rest to
  PO-d2's lane; and §10's duties.
- §7's search for what the mark meets that the score leaves out, which found K3; the lane found K2
  by the same class.
- Given on 2026-12-16 after a pre-review of this decision's draft: K2 by its condition, entities
  alone among its cases, the line's card and who reads it; K4 and the record on ADR-0444's bullet
  on an email; K3 by its condition; §6:2 following the latch as built, as ADR-0451 §3's note has
  §3:1 follow it, with no record on ADR-0451; §5's words naming what the call names, and §5:1
  limited to a person's work; the conditions in the records on ADR-0451 and ADR-0455; ADR-0444's
  Consequence recorded; and §10's attribution.
- Given anew on 2026-12-15, after this decision's lane stopped on it: §2, first given as a cut of
  PO-d2 into the swap and a later removal of what it leaves with no reader; the lane found that the
  removal could hold one module and its test, 20,120 bytes, every other test naming the mechanism
  changing with the swap, and the coordinator ruled that PO-d2 stays one change, the measurement
  kept under Alternatives considered, and how a change beyond one review window is reviewed left
  to the review rule in force (§10).

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and the
notes; §7's rows and their marks; §8's endings; and §9's account of why each record is owed and in
which form.

## Consequences

- PO-d2's lane builds against merged text: where the withholding goes, which clauses name the
  check it replaces, its reason words, four readings, and every outcome that moves.
- **What a person would see**, were `main` deployed after PO-d2 (it is not, ADR-0417 §9:5): a work
  shown another work's entry or a block whose reading is missing, at people no one, re-runs and
  then replies where `main` held its reply back; a reply into a chat whose audience the owner set to
  name only someone else, or only entities, is sent; "couldn't finish" written where `main` held it;
  and, once the owner has linked and lowered as K4 says, an email to a linked address sent unasked.
- Rows K1 to K4 send what `main` refuses, holds back or asks about, beside ADR-0451's V11 and
  ADR-0455's X14, each told to the owner as one they can overrule.
- No `core` value, Protocol member or wire frame moves.
- **Revisit** if PI-b3c builds the withholding in a
  form that a change removing it cannot keep within PO-d2's fence, or if a send not in §7 is found
  to move against `main` with the swap.

## Alternatives considered

- **PO-d2 cut into the swap and a later removal (for §2).** Measured on `main`: the removal could
  hold only `orchestration/send_check.py` (11,007 bytes) and `tests/orchestration/test_send_check.py`
  (9,113 bytes), 20,120 bytes, by `wc -c`; the fifteen other test files that name the mechanism,
  found by `git grep -l -E "SendCheckMode|send_check="` over `tests` and 357,008 bytes as files,
  pass the `send_check` argument or import `SendCheckMode`, which the swap removes and strict
  `mypy` over `tests` then refuses, or assert an outcome of the mark's check, which the swap moves,
  so each changes with the swap (§2's note). Of some 377,000 bytes of files the change touches in
  its tests and the removed module, a cut would move about 20,000 out of the swap, and owe three
  records on ADR-0451 (§2:1, §2:3 and §2's note) for it.
- **ADR-0420 §4:11's covering first (for §2).** `PhasePath._covers`, `_not_covered` and
  `_couldnt_finish` moved to the present privacy ahead of the authorizer's swap: it alters what is
  sent before the swap, needs an interim row for "couldn't finish" and planning's line decided by
  the privacy while calls are decided by the mark, and takes some hundreds of lines out of the swap.
- **The withholding kept past PO-d2's merge (for §3:1).** It would answer no ground where ADR-0420
  §7:1 gives one once ADR-0455 §6:2 has ended §6:1, and keep the mark's refusal alive in a hub that
  no longer reads the mark.
- **The withholding removed by a later lane (for §3:1).** Between PO-d2's merge and that lane the
  code would breach ADR-0420 §7:1 as ADR-0449 §4:2 leaves it.
- **A record on ADR-0451 §2:3 for §3:1.** No sentence of ADR-0451 becomes false: §2:3 lists what
  PO-d2 builds, and ADR-0455 §6:2 already times the removal to its merge (ADR-0082 §1's stacked
  addition).
- **Reading the clauses that name the check of a send with no record (for §4).** A reader holding
  ADR-0456 §5:1 alone would expect the mark's check; ADR-0444 §13 recorded the same kind of limb.
- **A fault stopping only the call it was read for (for §6:2).** It departs from the habit ADR-0451
  §3's note has §3:1 follow; ruled against. The latch's cost is §6:2's known limit.
- **The hand-off to the authorizer's round first, read by nothing (for §2).** As PO-d1 landed the
  reads: the engine attaching the stores and `PhasePath` handing the round its activation score and
  the reads' callables, with no reader. Measured against today's hand-off of the check of a send
  (`attach_audiences` and `_heard` in `phase_path.py`, the four fields' documentation on
  `RoundToAuthorize`: 55 lines, 3,139 bytes, by `wc`), PO-d2's, with five reads, would run to a few
  hundred lines with its test, some 10,000 to 25,000 bytes (an estimate), against tests that alone
  touch 357,008 bytes of files: not a material part of the swap's diff, so not taken.
- **A fault latched for the rest of the round whatever the call needs (for §6:2).** It would leave
  not done a later call
  that needs no such read, against ADR-0451 §3:1's *the call*.
- **Pins as expected failures (for §6:4).** An expected failure passes whether the row holds or not.
