# 454. For the length of the build, a profile's parts are read through the sight as it stands and tested at the start, and a write over a part the sight does not hold replaces it

- Status: Accepted
- Date: 2026-12-11
- Scope: lane PI-b2, the profile's parts (ADR-0449 §2:3, §2:4), and what its change does that
  ADR-0442 §14's rows and ADR-0449 §9's do not name, holding for the length of the build alone,
  each point until the moment §8 names for it. It states its status and scope (§1); where
  covering comes from, and the start test (§2); which readers take the test, and after the ask
  (§3); how a part left out renders (§4); a write over a part the sight does not hold (§5); the
  keeping over a profile with parts left out (§6); what changes against `main` (§7); what ends
  when (§8); earlier decisions (§9); what it leaves (§10); and whose each point is (§11).
- Authorization: the coordinator's rulings of 2026-12-11, given to the lane that wrote this
  decision, which the coordinator assigned 0454; two of them given anew, and two given with that
  lane's reading, after that lane stopped on them (§11). The work is owner-directed and under no
  milestone, by the owner's direction of 2026-12-06 that the one build needs none. No owner
  sentence is quoted here and none was asked: **every rule below is the coordinator's ruling, and
  every wording this decision's own** (§11).
- **Contract-surface decision; a decision only.** It changes no Protocol member's signature, type,
  field, store, stored shape, wire frame or code. It fixes part of one Protocol member's documented
  meaning, `PersonModelStore.bound`'s, in what §5 says a bound person-model store answers, logs
  and replaces where a write names a field whose part its sight does not hold, which PI-b2
  documents with its conformance suite and canonical fake (§1:4), so it takes the architecture
  review.
- **Partially supersedes**, each for the length of the build: for a profile field alone, ADR-0383
  (§7:5, in *is refused as a write to one the store does not hold*) and ADR-0452 (§3:1, in
  *changes nothing*); and, from PI-b3's merge, for a re-run on understanding's ask alone, ADR-0338
  (§7:1, in *once per activation*) and ADR-0410 (§2:3, in *An item is chosen once: a person
  block's as the block is assembled* and *every run of the work reads that choice, a second
  pass's ... included*) (§9). It amends nothing.
- Amended: 2026-12-11 by [ADR-0453](0453-for-the-length-of-the-build-how-tools-showns-swap-is-read-and-what-it-changes-that-adr-0445s-rows-do-not-list.md) — §7's lead, that each row is a case where what a model is shown changes as PI-b2 lands, and the Consequence *PI-b2's reviewers read every outcome of its change in merged text: ADR-0442 §14's rows, ADR-0449 §9's, and §7's here*, leave out one outcome: for the length of the build, a part of the profile that passes ADR-0420 §9:5's test only because the work's start holds its speaker by a requester's live stamp, at all or at the sureness that lets it pass, is not put in front of the work at the start and is shown only by a read a model makes, in every reader §3:1 names (ADR-0453 §3:4, its row R11). §2:2's *only where* stands, a further condition making it false nowhere. The amended text was unmarked and supplied no obligation (ADR-0089 §3:1), so no decision here changes: an amendment under ADR-0070 §1 (ADR-0082 §1). It takes effect on ratification of ADR-0453. The ratified body below is preserved.
- Amended: 2026-12-12 by [ADR-0457](0457-for-the-length-of-the-build-how-the-swap-is-read-the-counts-the-writing-sight-of-an-unminted-work-a-tasks-zone-the-links-stage-and-the-rows-it-owes.md) — unmarked text a fact makes false, for the length of the build. §3's note, *the person's zone a task's times are read and rendered in (`PersonZones.of`, through the work's sight*, and §10's point, *PI-b3's change: ... and row W10 at the spawn*; and §7's note on row W10, *From PI-b3, where a part is left out by its viewers, the `covers` bound leaves it out of the sight too, and the spawn agrees with the briefing*, and §8's row W10, *PI-b3 ends it at the spawn for a part left out by its viewers*: from PI-b3b the Task Manager reads the person's zone through the writing sight, as an exception for that one read, which carries no `covers` bound, so a task's times stay in the person's zone as on `main` (ADR-0340 §6:1) and the disagreement with the briefing stays for a part left out by its viewers too, the task's times shown as bare local times in a zone the briefing says is not set, no rendering naming it where the work's sight does not hold the part (ADR-0457 §5:3 to §5:5, row Y1); the owner's word of 2026-12-15 leaves what a chat infers from it to the configuration of the zone's viewers (ADR-0457 §5's note). No marked clause changes by this note: an amendment under ADR-0070 §1, recorded in this note alone (ADR-0082 §1, §2). It takes effect on ratification of ADR-0457.

## Context

ADR-0449 §2:3 gives lane PI-b2 ADR-0420 §9:4 to §9:6 with ADR-0442 §11 and §14's row B4: "the
person-model store reads each part of a profile on its own score through the work's sight, and
the person block applies §10:4's test beside `ChosenBy`; it adds a filter and replaces nothing";
§2:4 makes it a triad change for `PersonModelStore`. A read-only survey made for PI-b2 before any
of its code found points the merged text leaves open, outcomes neither ADR-0442 §14 nor ADR-0449
§9 lists, two of them widenings against `main`, and that the B1 outcome for profile parts arrives
in PI-b2 through §9:5's test and not in PI-b3 through the `covers` bound. ADR-0449 §12:1 bars
citing it for a case its rows do not name. The coordinator ruled each point; the lane writing
this decision checked each ruling against the merged text and the code and stopped on two, which
the coordinator gave anew (§11). ADR-0448, ADR-0449, ADR-0451 and ADR-0452 did the same for
earlier lanes.

**As read**, on `main` at `e41d442b4`; on PI-a's branch (core/the-sight-by-stamps) at
`bcad6af4e`; and on PI-b1's branch (orchestration/the-privacies-a-work-holds) at `f989dffa8`,
each based on `e41d442b4` and merging with the other cleanly (*evaluated*, `git merge-tree`).
Neither branch is merged, and nothing below says that either is. *Read* means read in the code;
*evaluated* means run by this lane on PI-b1's tree's pure functions (`changes_nothing_at_start`,
`viewers_cover`, `privacy_of`, `derived_reach`, `below`); *not driven* means no run through the
engine or the composition root establishes it.

- **The profile's parts.** One `ProfilePart` per field holding a value (ADR-0419 §2:1). In the
  SQLite store each set field is one row of `fields`, keyed by person and field, holding its value
  and its part's score; `persons.score` holds the profile's score, its parts' with `HUB_STAMP`,
  which `_profile_from` checks a read against (the `Profile` validator, `profile_score`); each
  change is one row of `changes`, which is written by insert alone. *Read.*
- **PI-a's person-model store.** A bound store holds a `Person` where every bound by requester and
  by sender is a `person` bound for that person (`Sight.holds_person`, ADR-0442 §9:3), and the
  profile whole with it; each change, pin, mark and suggestion also by its own stamps
  (`_seen_own`). A write of a field decides on the value held over every row: `_write_field`
  reads `old` by `_held_value`, answers `unchanged` where it equals the value written, and
  otherwise logs a `ProfileChange` holding that `old` and writes the row over. A pin the store does
  not hold neither stops a new pin nor is named (`_pin`). *Read.*
- **PI-b1's start test.** `changes_nothing_at_start` in `orchestration/start_check.py` takes one
  stamp, the work's start (`ActivationState.start_score`), its starting privacy
  (`ActivationState.starting_privacy`), its requesters and each person requester's trust marks,
  and raises unless the marks name each person requester (`voice_skipped`). *Read.* In a default
  chat with one provider, a part at the owner alone fails it; a part at the owner and the provider,
  one at anyone and the hub's seed pass it; a part holding Unknown fails it at a start that holds
  no Unknown; an entity's stamp at `normal` passes where the requester trusts the entity and fails
  where it does not. *Evaluated.*
- **The person block.** Assembled once per activation (`Engine._person_block`,
  `person_block_assembled`), its profile chosen field by field by `chosen_profile` and `ChosenBy`;
  the built keeping reads the profile whole by its score: understanding's `Shown.person` keeps the
  whole block back, its pinned memories with it, where the profile is below the floor or the cut,
  and planning's `_profile_kept` and its naming do the same; a pinned memory of a shown block is
  then kept one by one (`Shown.person`; planning's `_keeps(BlockKind.MEMORY, ...)`). *Read.*

**Words** are ADR-0420's, ADR-0442's and ADR-0449's: the ceiling, starting privacy, present
privacy, the cut's privacy, the `covers` bound, the floor keeping, the build, the last lane, a
default chat with providers. **§9:5's test** is ADR-0420 §9:5's test of a part, ADR-0420 §10:4's
test applied to it. A part the sight **does not hold** is one a store bound to that sight does not
give back. A bare section reference, such as §5:1, is to this decision.

## Decision

We will have PI-b2 read each part of a profile through the work's sight as it stands and test it
at the start by every stamp, at every reader of the chosen profile, until understanding's ask
answers, and from PI-b3 read the block once more when the ask has answered; render a part the
test leaves out as withheld and one the sight does not hold as never
written; decide a write over a part the sight does not hold as a write over a field holding no
value; and let the keeping as built read the profile PI-b2 leaves, recording the two widenings
that follow. We will also say when each point ends and what each changes against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §6 hold from this decision's merge, each until the moment §8 names for it
> and at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member's signature and adds no
> `core` type, field, value, stored shape, wire frame or label, as ADR-0449 §1:3 has it.

> **Normative.** PI-b2 documents §5:1 to §5:3 in `PersonModelStore.bound`'s documented meaning,
> with its conformance suite and its canonical fake, in the one triad change ADR-0449 §2:4 names;
> this decision, beside ADR-0442 §10:3 as ADR-0449 §2:8 reads it, is the merged record golden rule
> 5 and ADR-0015 §5 ask for before it does.

ADR-0442 §10:3 is the merged record for `PersonModelStore.bound`'s meaning changing from a home to
stamps, and from PI-b2 for each part on its own score (ADR-0442 §9:4, §10:1). What a bound write
answers and logs where it names a field whose part its sight does not hold is more than that
record covers, so §1:4 records it here, as ADR-0452 §1:4 did for `StoryStore.bound`. §4 fixes no
member's meaning: a part the sight does not hold is answered as never written by ADR-0383 §7:2 and
§8:2 already. **No `PROTOCOL_VERSION` bump is owed** as ADR-0124 §9:2 reads: a profile frame still
means what the sight holds, and a write's answer frame keeps its values. Were a frame found to be
read differently, ADR-0124 §9:2 puts the bump on whoever makes that change, in the same change.

### 2. Where covering comes from, and the start test

> **Normative.** From PI-b2, a person-model store bound to a work's sight holds each part of a
> profile with its `Person` and also by its own score, through the sight as it stands: its ceiling
> and its bounds by requester and by sender, and, from PI-b3, the `covers` bound ADR-0449 §4:1
> makes; PI-b2 tests no part against the cut's privacy at any read.

> **Normative.** PI-b2 puts a part of the profile in front of a work at the start only where
> ADR-0420 §10:4's test passes for every stamp of the part's score, against the work's start, its
> starting privacy, its requesters and their trust marks, and `ChosenBy` puts it in front
> (ADR-0442 §11:1).

> **Normative.** §2:2 reaches the profile's parts alone: pins, style marks and suggestions are read
> as PI-a leaves them.

> **Normative.** The trust marks §2:2 reads are each person requester's, read from the identity
> store as the authority check reads them where the caller that hands §2:2 its arguments holds
> that store, as the engine does; where it holds none, or the read fails, each person requester is
> given no trusted entity, and a work with no person requester is given none at all.

> **Normative.** §2:2 decides whatever the mode the engine was built in; `ChosenBy` counts in the
> counting mode as built (ADR-0410 §2:8), leaving nothing out; and the person-model store's sight
> mode is read by nothing from PI-a.

**Why covering comes from the sight.** ADR-0449 §2:3 has the store read each part "through the
work's sight", §2:5 gives the `covers` bound to PI-b3, and §4's note reads ADR-0420 §9:4 so: "a
part is read through the work's sight, whose bound §4:1 makes". Until PI-b3 that sight is PI-a's,
a ceiling and bounds by requester and by sender, so §9:4's covering limb reaches a read through
the sight from PI-b3, and at the start §9:5's test reaches it first, its viewers limb being whether
the part's viewers cover the starting privacy. A test at each read against the cut's privacy
would be a `covers` bound built in PI-b2 by another road, which no clause gives it; what it would
cure between the two changes is row W10's.

**Why every stamp.** ADR-0420 §9:5 shows a part "only where its stamps would change nothing";
ADR-0420 §10:4's test is written for one stamp. Read for each stamp, the viewers limb answers as
the part's privacy would, a meet covering a privacy exactly where each viewers it meets covers it;
and the voice limb answers as the lowest sureness a speaker holds in the part would
(*evaluated*: a part of two stamps, one at the owner and the provider and one at the owner alone,
fails either way; one of the first and one at anyone passes either way).

**Why the parts alone.** ADR-0420 §9:5 speaks of "A part of a profile" and ADR-0442 §11:1 of "a
profile part". A pin puts its memory in front where that memory's own privacy covers the place
(ADR-0420 §9's note, §6:3), which the memory store bound to the work's sight decides from PI-b3.

**Why no trusted entity where none can be read.** `voice_skipped` raises unless the marks name
each person requester and no one else, and every requester trusts the hub whatever the marks hold,
so a person requester with no trusted entity is the narrowest answer: an entity's stamp is then
shown only where the start already holds that entity at no higher a sureness (*evaluated*). The
engine holds the identity store (`Engine`'s identities) and so reads the marks for the block's
assembly and understanding's place name; `PhasePath` holds none (*read*), so planning's place name
and its re-read take the narrowest answer. Readers can therefore differ only where one is handed
marks and another none, and the one handed none then leaves out at least what the other does,
the start and the starting privacy being the same. No outcome differs in this build: the survey
made for this lane found that only `HUB_STAMP` speaks as an entity in a part a production writer
makes, and the hub is skipped whatever the marks hold.

**Why §2:5.** ADR-0420 §12:1 has "No mode constant is added for this decision", and ADR-0449's row U7
has its `covers` bound and §10:4's test "decide whatever the mode". ADR-0410 §2:8 has every item
handed as built "Where the voices' ground counts", which stays `ChosenBy`'s. PI-a's bound
person-model store "withholds, whatever mode it was built in" (`bound`, *read*).

### 3. Which readers take the test, and after the ask

> **Normative.** Every reader of the chosen profile applies §2:2 where the profile is chosen
> (`chosen_profile`), against the same start, so the person block's assembly, the name of the
> person whose place a work that is no person's is at (`place_named`), and planning's re-read for
> news (`PhasePath._person_now`) each leave out every part the start test fails, no later reader
> shows a part the assembly left out, and no part the start left out is told as news.

> **Normative.** §2:2 holds until understanding's ask answers for the work (ADR-0420 §6:5); from
> then its later passes and its re-reads are shown each part its sight holds, and no part is left
> out by §2:2. Its verdict is held on the one block the work assembles (ADR-0338 §7:1) and lifted
> there, and `ChosenBy`'s choice stays as made (ADR-0410 §2:3).

> **Normative.** At every run, before the ask answers and after it, the person block contributes
> to the activation's score, and so to its mark, the profile that run is shown, no more and no
> less (ADR-0438 §2:2, §2:3).

> **Normative.** From PI-b3, once understanding's ask has answered for a work, the person block's
> reads, its profile, its slot's memories and its suggestions, are made once more, at the start of
> the work's re-run, through the sight that re-run carries, and are chosen by the same voices
> `ChosenBy` holds, fixed on the work's state (ADR-0410 §2:2), with §2:2's test not applied; every
> later run and planning round of the re-run reads that block, less what ADR-0338 §7:10 drops.

> **Normative.** At PI-b2 §3:4 asks nothing of the code: the sight carries no `covers` bound, the
> block assembled once holds every part its sight holds, and §3:2's lifting of the verdict shows
> the second pass what its sight admits. §3:4's re-read is PI-b3's to build.

**The readers, verified in the code (*read*).** Each holds the work's `ActivationState` at the call,
so each can hand §2:2 its start: `PersonBlocks.assemble` and its assembly, called by
`Engine._person_block`; `place_named`, called by the engine's understanding and by `PhasePath`'s
planning; and `PhasePath._person_now`. **This list is not exhaustive.** Readers of a profile that
do not go through the chosen profile, and so take no test here: the person's zone a task's times
are read and rendered in (`PersonZones.of`, through the work's sight, and `PersonZones.outside_a_work`,
unbound, for the Task Scheduler's push; row W10); the notifications' zone; the owner's panel and
the export, through the owner's sight; and the writes of §5.

**Why the re-read takes it.** `PhasePath._person_now` re-reads the profile with `chosen_profile`
alone, and planning's news tells a field it puts in front that the exchange did not show. Were the
test applied at the assembly alone, a part §2:2 left out would be told as news on a later round,
shown with no read a model made. With §3:1 a part left out stays out; where it changes since, its
new part is tested as any part is.

**Why the ask lifts it.** ADR-0420 §9:5 shows a part "at the start" and has it come in "only by a
read a model makes". Understanding's ask is a field a model returns that reads past ADR-0420 §6:3
(§6:4 there), and where it answers, "the second pass and every later stage read within the
ceiling and the work's bounds by sender ..., with no bound from its present privacy" (§6:5 there);
ADR-0420 §9's note: "save in a work understanding's ask has made narrower, where what that work's
sight then admits is shown as any record is". The built ask answers only in a person's work with a
sender whose starting privacy is anyone or names another person (`ask_answers`, ADR-0449 §6:1),
and there `main` shows the whole block after it answers, the keeping's bound being no one; so
after the ask a work is shown what `main` shows it. ADR-0338 §7:1 has "The same block reaches
every planning round", and ADR-0410 §2:3 has an item "chosen once": until PI-b3, §3:2 keeps both,
holding the test's verdict on the one block, as the keeping is held beside it, and lifting the
verdict as the keeping's bound is lifted; from PI-b3, §3:4 reads the block once more.

**Why §3:4, from PI-b3.** From PI-b3 the block is assembled through a sight that carries the
`covers` bound (ADR-0449 §4:1), so a part, a pinned or marked memory or a suggestion that bound
leaves out never enters it: in an owner's work in a place at anyone, every record whose privacy is
not anyone. ADR-0420 §6:8 leaves that bound out once the ask has answered, so the second pass's
sight admits them, and ADR-0420 §6:5 has the second pass "read within the ceiling and the work's
bounds by sender ..., with no bound from its present privacy". A block assembled once, before
understanding (ADR-0338 §7:1; `Engine._person_block`, `person_block_assembled`, *read*), would show
the second pass only what the first pass's sight held, so lifting §2:2's verdict would not suffice.
§3:4 reads the block once more at the re-run's start, through the sight the re-run carries, which
holds no `covers` bound. The choice is ADR-0410 §2:2's by the voices already fixed on the state,
so an item the voices left out at the assembly is left out again where its say and level are the
same; what is new is what the lifted bound now admits. §2:2's test is not applied, as §3:2 has it.
**What "the same block" then means**: within the first pass and within the re-run, every run and
planning round reads one block, less what ADR-0338 §7:10 drops and with ADR-0360's news beside it;
across the re-run on the ask, the re-run's block is the one §3:4 reads. §3:3 holds of each: every
run contributes the profile it is shown. §9 records ADR-0338 §7:1's *once per activation* and
ADR-0410 §2:3's *chosen once ... as the block is assembled* superseded in part, for a re-run on
the ask from PI-b3's merge; ADR-0360 had already relaxed §7:1's *The same block reaches every
planning round* for the news a later round is told. ADR-0410 §2:3's *neither a later join nor a
story link adds an item back* stands: the ask is neither.

**Why both limbs lift.** ADR-0420 §9:5 names one way in for a part the test leaves out, "a read a
model makes", for the test whole, viewers and voice alike, and the ask is such a read. The voices
are still bounded after the ask by what stays: `ChosenBy`'s choice as made (ADR-0410 §2:3), which
leaves out a part below the work's own inputs' voices, a part holding Unknown in a work that holds
none among them, and the cut's voices' keeping, which the second pass keeps (ADR-0412 §4:5,
`Keeping.said`). So lifting the voice limb shows no voice below what those two admit (*read*).

**Why §3:3.** Understanding scores the block from the profile it renders
(`understanding_blocks`, which lists `person.profile` as a `PROFILE` block) and planning likewise
(`_profile_lines`, which holds `person.profile` by `_hold`), and a `Profile`'s contribution is its
own score (ADR-0438 §2:3; `score_of_block`) (*read*). With one block holding `ChosenBy`'s view and
§2:2's verdict, a stage that scored the view whole before the ask would narrow the activation's
score by parts it did not show, against row W8; and one that scored the masked view after it would
leave the score and the mark wider than what that pass read, so a later send would be checked
against a privacy the work had read past. §3:3 has PI-b2 hand those two sites, and the zone and
naming readers beside them, the profile each run is shown: the view with §2:2's parts cleared
before the ask, the view whole after it. That holds with one block assembled once.

### 4. How a part left out renders

> **Normative.** A part §2:2 leaves out renders as ADR-0410 §2:6 renders a field the voices leave
> out: said nothing of, and never said to be not set.

> **Normative.** A part the store's sight does not hold is answered as never written (ADR-0383
> §7:2, §8:2; ADR-0420 §9:4), so a stage renders its field as one not set.

**Why two renderings.** ADR-0442 §11:1 applies §9:5's test "beside" `ChosenBy`, whose leaving out
ADR-0410 §2:6 renders; the block holds `ChosenBy`'s view of the profile the store gave, each field
it leaves out cleared (`chosen_profile`, `Profile.without`), and the set of fields left out. A
part the sight does not hold never reaches the block: the store answers "exactly what naming a
record never written gives" (ADR-0383 §8:2), and ADR-0420 §9:4 leaves it out "as §6:6 leaves a
record out", with no trace. So the briefing says, of a part the sight does not hold, that the
person "has not set" that field (`_profile_lines` in `orchestration/understanding.py` and its
planning counterpart, *read*), where it is set and unseen. A model may then ask the person for
it; a write of it is §5's case.

**Where §4:2 is reached.** At PI-b2 a person's work holds a `Person` only where each of its
bounds by requester and by sender is that person's, so its sight holds every part whose privacy is
anyone or names the person, and leaves out only a part whose privacy is neither: a part at privacy
no one after ADR-0448 §3:1's fault, and a part a ticket wrote in a work whose activation's score
leaves the owner out, by §5's second route, which needs no fault (*read*). From PI-b3 the `covers` bound also leaves out
of a default-chat work with providers each part of row B1's kind, a part whose privacy is the owner
alone, so there such a field renders as not set, where at PI-b2 it renders as withheld (§4:1).
**This list is not exhaustive.** One case the fault reaches: where a part's earlier change is held
and its later one, at privacy no one, is not, the owner's panel shows the earlier change in the log
while the profile reads the field as unset.

### 5. A write over a part the sight does not hold

> **Normative.** For the length of the build, where a write through a bound person-model store
> names a field whose part its sight does not hold, it is decided as for a field holding no value:
> no value is read from that part for the write's check or its change's `old`; setting a value
> answers `written`, logs a change holding no `old` at the score the write carries as built and
> replaces the field's value and part with that value and score; and clearing the field answers
> `unchanged` and changes nothing.

> **Normative.** Accepting a field suggestion is decided as §5:1 has it, its change and part taking
> the score ADR-0443 §4:2 gives them, and the check of whether the profile already holds a
> suggestion's value reads no part the sight does not hold.

> **Normative.** No value of a part a writer's sight does not hold enters a change's `old` or any
> answer, and the changes that wrote it stay in the log, each under its own stamps.

> **Normative.** A part the owner's sight does not hold, which the owner can then neither view,
> export nor clear, is among the outcomes ADR-0452 §3:3 has ruled, by the owner's word or by a
> decision, before any deploy.

**What each act answers and logs, on a field whose part the writer's sight does not hold** (*read*:
`person_panel.set_profile_field`, `PersonModelCalls._set` and its words, the store's
`_write_field`):

| Act | `main` and PI-a | From PI-b2 |
| --- | --- | --- |
| The owner's `set_profile_field`, or a ticketed `set_profile`, of a value equal to the hidden one | `unchanged`; the call says "already so"; nothing logged | `written`; the call says "set"; a change with no `old` at the write's score; the row's part replaced |
| The same, of another value | `written`; "set"; a change whose `old` is the hidden value, at the write's score, which the writer's sight then sees | `written`; "set"; a change with no `old`; the row's value and part replaced |
| The same, clearing the field | `written`; "cleared"; a change whose `old` is the hidden value | `unchanged`; "already so"; nothing logged; the hidden part stays |
| `accept_person_suggestion` of a field suggestion | As the set above, its value the suggestion's, at ADR-0443 §4:2's score | As the set above, at the same score |
| A suggestion recorded for a value equal to the hidden one | `unchanged` | Recorded, as for a field holding no value |

**Why it follows, and what it supersedes.** ADR-0420 §9:4 reads each part "as a record". ADR-0383
§8:2 has a write that names a record its reader does not see give "exactly what naming a record
never written gives", and ADR-0383 §7:11's checks, made over every record, are a stop record, an
identifier and a revision, of which an equal value is none. A field holding no value is written
over. But a profile holds one row per field, so the write that §8:2 calls for changes the part the
store does not give back, and ADR-0383 §7:5 has "a write that changes a record the bound store does
not give back is refused as a write to one the store does not hold"; and ADR-0452 §3:1 has an
owner's act on a record the owner's sight does not hold answer "as for a record never written and
changes nothing". §9 records §7:5 superseded in part, and ADR-0452 §3:1 in *changes nothing*, each
for a profile field alone: the write is not refused, and it replaces the part. A pin, a mark and a
suggestion are rows of their own, so PI-a already writes a new pin beside one it does not hold, and
nothing changes for them.

**Why this reading, and not the others.**

- **Refusing the write**, as §7:5 has it, would tell the writer that a field it cannot see is set,
  a trace ADR-0383 §8:2 and ADR-0420 §6:6 forbid; and it needs a refusal for a field, where
  `PersonModelRefusal`'s `UNKNOWN_RECORD` is documented for "The pin, the mark or the suggestion
  named", so a `core` value's documented meaning would change too, which no ruling gives.
- **Keeping the hidden part beside the new one** needs two rows for one field, a stored shape
  ADR-0449 §1:3 bars.
- **Deciding over every row, as `main` does**, puts the hidden value in the logged change's `old`,
  where the writer's sight reads it.
- **Answering `written` and changing nothing** loses the writer's own write: the owner, setting a
  field they cannot see, would be told it was set and read it unset.

Under §5:1 nothing is destroyed: every change that wrote the hidden value stays in the append-only
log under its own stamps, held by any sight that held it; only the field's current value moves to
the writer's.

**ADR-0338 §3:3 and §3:5, and `set_field`'s documented meaning.** ADR-0338 §3:3 reads "A write
that sets a field to the value it already holds changes nothing and logs nothing", and §3:5 "Every
change to a field is logged with the field, the old value, the new value". PI-a's `set_field`
says the same of a value equal to the one held. ADR-0383 §12:2 has every earlier clause on what a
store holds "hold of a bound store as written, read over the records that bound store holds", and
under §5:1 the bound store holds no value for that field: the write sets a value it does not hold,
and logs as its old value the one it holds, none. So both clauses stand, read so, and take no
record; PI-b2 corrects `set_field`'s docstring to say it of the value the store, as bound, holds.

**Where §5 is reached, by its condition.** A writer whose sight does not hold the part of the field
it writes. **The routes known today; this list is not exhaustive.**

| Route | Writer | How established |
| --- | --- | --- |
| A part at privacy no one, written after ADR-0448 §3:1's fault, by a ticketed `set_profile` of a work shown a block whose reading is missing | The owner's act, whose one `person` bound does not see privacy no one; any owner's work | Read; the privacy evaluated by ADR-0452's lane |
| A part a ticket wrote in a work whose activation's score leaves the owner out with no fault: the owner's forward on the line, where the owner's own command set the place's starting viewers without the owner, is stamped Unknown at those viewers (ADR-0452 §4's second route), and joins a work that asked for a yes before it joined, so its request was written (ADR-0452 §4:1 refuses one asked after); the ticket then runs there and the part takes that score | The owner's act; any owner's work | Read: ADR-0452 §4's route and `PersonModelCalls._set`, which writes through the work's sight holding the owner's `Person`; not driven |
| From PI-b3, a part whose privacy does not cover the `covers` bound of the work that runs a ticket: row B1's kind, a part at the owner alone, for a ticket run from a default chat with providers once that work's bound names the providers | That work | Read, not driven: what follows |

So, at PI-b2, §5 is reached on ADR-0448 §3:1's fault, or where the owner's own command set a line
place's starting viewers without the owner and a forward there joined a work that had asked for a
yes; no other route is known.

**From PI-b3, a ticketed set of a field from a default chat with providers** (*read, not driven*).
A ticket is run once by an activation holding the approval's input (`approvals`'s `Ticket`): the
asking work once its tap outcome joins it, or the approve's work its outcome starts. While the
build converts the request and the tap outcome at a people set, which names no entity, each one's
`covers` bound is the owner alone (ADR-0452 §8:1, its table's first and third routes), so a part at
the owner alone is held, §5:1 is not reached, and the write is the ordinary one: an equal value
answers "already so", another is logged with its held `old`. The part a yes writes takes the
activation's score with the build's score at the work's mark (`ActivationState.score_for`;
ADR-0438 §3:2), so its privacy is the owner alone and a later default-chat work with providers
still does not hold it: its block renders the field as not set (§4:2), and its model may ask the
owner again, each ask taking the owner's yes. **The owner leaves this** by setting the field by
command with viewers that name the common providers (ADR-0420 §9:2, §14's step 7, §19's first
question), whose part such a work holds; **nothing is lost**, the owner's sight holding every part
and change whose privacy names the owner (ADR-0420 §6:9). Where those conversions have ended, at
the latest at the last lane, the work that runs the ticket has a bound naming the providers, does
not hold a part at the owner alone, and §5:1 writes the field at its own score, which later
default-chat works hold, the earlier change staying in the log, held by the owner's sight; and a
ticketed clear there answers "already so" and leaves the field set, as the owner's panel and every
work whose sight holds the part still show it. That later outcome holds only while §5 does, which
ends at the latest at the last lane too, so it rests on the decision §10 owes before the last lane
is briefed. Row W14 records it.

**§5:4.** ADR-0452 §3:3 has §3:1 and §3:2 "ruled, by the owner's word or by a decision, before any
deploy", and §3's lists are "not exhaustive". A part the owner's sight does not hold is one more
such record: the owner's panel does not show it, `export_domain` holds it by neither domain, and
clearing it changes nothing (§5:1). §5:4 adds it to what that ruling reaches; §10 carries it among
the coordinator's duties.

### 6. The keeping over a profile with parts left out

> **Normative.** From PI-b2, the keeping as built, the floor before the cut and the cut after it,
> reads the profile PI-b2 leaves, after the store's read of each part and §2:2's test, at every
> site that reads it. The bound a part or a pin shown at PI-b2 is held to, which this decision
> calls **the work's bound**, is that keeping and the work's sight as PI-a leaves it.

> **Normative.** For the length of the build it is accepted that, wherever `main`'s keeping keeps a
> whole profile back for one narrower part and PI-b2 shows the block with the parts that cover the
> work's starting privacy, in any person's work and on any pass or round of it, the block is shown,
> each of its pins, style memories and suggestions then kept one by one by that keeping: rows W3
> and W5 of §7, with the pin cases W3p and W5p.

**What it changes.** The built keeping reads a profile whole, by its score: one part narrower than
the floor or the cut keeps the whole block back, its pins with it (the Context). PI-b2's two
filters take such a part out before the keeping reads the profile, so where `main` kept the block
back because of one part, the block is shown with its other parts, and its pins are then kept one
by one by the same keeping. Every part shown has passed §2:2's viewers limb, so its viewers cover
the starting privacy; after the ask, §3:2's, the work is shown what `main` shows it.

**Where §6:2 is reached, by its condition.** A person's work whose keeping, at some pass or round,
holds the profile below its floor or its cut for one part narrower than the rest. `keeping` skips
the first pass's keeping only for a person's work with a sender whose starting privacy takes in no
one but that person, so a work with no sender, a task's firing or an approve's work, is held to its
floor from its first pass, the floor read from its trigger's score (*read*: `keeping`,
`DerivesLabels.labels`, which a `RecordedChannelTrigger` holds). **The works known today; this list is not exhaustive:**

- an owner's work in a place whose starting viewers the owner's commands set to anyone or to name
  another person, on every pass and round where the ask does not answer, since the cut is that floor
  met with each join (W3);
- a task's firing of a task set in such a place, and an approve's work of a request asked there,
  each starting at that privacy and held to that floor from its first pass (W3); both are a
  person's works, their facts being for the person the task or request is for (`started`'s
  `_its_owner`, *read*);
- an owner's work in the owner's own chats after the cut, and a task's firing or an approve's work
  of the owner's own chats from its first pass, where the profile holds a part at privacy no one
  after ADR-0448 §3:1's fault (W5).

In each, every part shown has passed §2:2 against that work's own start: *evaluated* at starting
privacies of anyone, of the owner and another person, of those two and a provider, and of the
owner alone, every part shown covers it and the hub's seed is shown.

**The pins.** A pin is kept by the keeping's test on people sets, which leave entities out. Where a
work's starting viewers name an entity the persons in them do not cover, a pin whose memory's
privacy names those persons alone is kept although its viewers do not cover the starting privacy:
*evaluated*, a memory at the owner alone is below nothing at a cut of the owner alone, and does not
cover a privacy of the owner and a provider. **The cases known today; this list is not
exhaustive:**

- **W5's**, in a default chat with providers after the cut, a pin at the owner alone, reached only
  on a fault: `main` shows the same pin to that work's first pass. *Read.*
- **W3's**, where the owner's commands set a place's starting viewers to the owner, another person
  and the common providers, a pin at those two persons: `main` shows the same memory to that work
  through recall, its floor keeping nothing back of it. *Read, not driven.*

Each is row B1's kind for a pin, a record whose privacy names the persons and leaves out a
provider, which `main` already shows in such a place; each ends with PI-b3's `covers` bound on the
memory store bound to the work's sight, which the pin's memory is read through. A task's firing or
an approve's work of such a place reaches the same cases from its first pass. The block's style
memories and pending suggestions are shown and kept one by one alike (planning's
`_kept_in_mind`, `_suggestion`, *read*); neither has a production writer today (ADR-0416 §3:1,
ADR-0448 §4).

**Why one rule for both.** The survey's alternative was a keeping that reads the profile as it
stood before PI-b2's filters, so that PI-b2 only narrows. It can be built for W3, whose part §2:2
leaves out in `orchestration/`, which holds the model before the test: the block, the re-read and
the place name would carry that profile for the keeping, read in `orchestration/understanding.py`
and `orchestration/planning.py`, and PI-b3 would delete it. It cannot be built for W5, whose part
the store's own read leaves out (ADR-0449 §2:3): a keeping that read its score needs the bound store
to give back a flag or a score reflecting a record it does not hold, which ADR-0383 §7:2 and §8:1
bar ("No total, count, page size, ... or flag a bound store gives back counts or reflects a record
it does not hold"), and §8:4 has what a rendering gives a reader made "from what the reader's bound
stores gave back". Taking it for W3 alone would leave
two rules for one keeping, for code PI-b3 removes; §6:1 takes the one ADR-0420 §9:4 intends, each
part on its own score, earlier than ADR-0449 expected it. ADR-0449 §2:3's "adds a filter and
replaces nothing" stays true: the keeping is not replaced, and reads what it is handed. ADR-0449 §5
speaks of blocks no bound store returns, of which the person block is not one.

### 7. What changes against `main`

Each row is a case where what a model is shown, or what a write does, changes as PI-b2 lands, in
production composition with one person admitted, marked with one of: *only narrows what is shown*;
*something is now shown that was not*; *a write changes otherwise*; *the briefing and a task can
disagree*; *moves nothing*. "Listed" says whether ADR-0442 §14 or ADR-0449 §9 lists it.

| Row | Case | `main` | From PI-b2 | Mark | Rests on | Listed | Fact |
| --- | --- | --- | --- | --- | --- | --- | --- |
| W1 | An owner's work in a default chat with providers, and a part whose viewers do not cover its starting privacy: a part at the owner alone a command wrote; a part a yes wrote, while the build converts at a people set naming no entity; a part written before a provider joined the group (not exhaustive) | Shown | Left out at the start: the name, the assistant's name, the address and the language render as withheld (§4:1); the zone, in understanding and planning, is the system's | Only narrows what is shown | §2:2; ADR-0420 §9:5 | In substance: ADR-0442 §14's B1, as PI-b's by the `covers` bound, not as PI-b2's by §9:5 | Evaluated (the test); renderings read |
| W2 | The same, in the line chat, where the line's carrier is linked and is no member of the common providers, and a part named with the group as resolved when written | Shown | Left out in the line chat, shown in the hub's default chats | Only narrows what is shown | §2:2 | No | Read; production makes the carrier a member at ADR-0420 §14's step 5 |
| W3 | A person's work whose floor or cut is wider than a part, because its starting privacy is anyone or names another person (by the owner's commands), and a profile holding a part narrower than that: an owner's work in such a place on every pass and round where the ask does not answer, and a task's firing of a task set there or an approve's work of a request asked there from its first pass (not exhaustive) | The keeping keeps the whole profile back: in understanding no block and no pins, in planning no profile lines and the system's zone | §2:2 leaves the narrower parts out; the rest passes the keeping, so the block is shown with them, its pins, style memories and suggestions kept one by one; where the hub's zone seed is among them, planning's times move to the person's zone | Something is now shown that was not: every part shown covers the starting privacy | §6; ADR-0420 §9:4 | No | Evaluated (the test); the keeping read; not driven |
| W3p | W3, where the starting privacy names another person and the common providers, and a pin at those two persons | Not shown as a pin; the memory shown through recall | Shown as a pin | Something is now shown that was not | §6's note | No | Read, not driven |
| W4 | The place of W3, after understanding's ask answers | The whole block shown | The whole block shown (§3:2) | Moves nothing | §3:2; ADR-0420 §6:5 | No | Read |
| W5 | A person's work whose profile holds a part at privacy no one beside other parts: an owner's work in the owner's own chats after the cut; a task's firing or an approve's work of those chats from its first pass (not exhaustive) | An owner's work: shown whole at the first pass, the whole profile kept back after the cut; a task's firing or an approve's work: kept back from the first pass; where kept back, no profile lines and the system's zone | The part not held by the sight, so left out everywhere; where `main` kept the block back, its siblings §2:2 shows, and the block, are shown | Narrows the part; something is now shown that was not, its siblings; reached only on a fault | §2:1, §6; ADR-0448 §3:1 | No | Read; the sight's verdict evaluated by the survey on PI-a |
| W5p | W5 in a default chat with providers, where the block is kept back on `main`, and a pin at the owner alone | An owner's work: shown to the first pass, kept back after the cut with the block; a task's firing or an approve's work: kept back from the first pass | Shown after the cut | Something is now shown that was not; reached only on a fault | §6's note | No | Read |
| W6 | The owner's acts on a part the owner's sight does not hold: the panel, the export, a set, a clear | Shown, exported; a set of an equal value unchanged, of another logged with the hidden `old`; a clear logged with it | Not shown, not exported; a set written with no `old`, replacing the part; a clear changing nothing | A write changes otherwise; at PI-b2 reached on a fault or by §5's second route | §5; ADR-0452 §3:3 | No | Read |
| W7 | A ticketed `set_profile` over a part the work's sight does not hold, setting or clearing it | As W6's set and clear: "set" or "cleared" | As W6's: "set", or "already so" with the part left | A write changes otherwise; at PI-b2 reached on a fault or by §5's second route | §5 | No | Read |
| W8 | The present privacy of a work in a default chat with providers shown the profile | Narrowed by a part at the owner alone, the block's contribution being the profile's own score (`score_of_block`) | Not narrowed by the block, whose parts each cover the starting privacy; what a later check reads of it moves with it | Moves nothing shown at PI-b2; what PO-d's check and PI-b3's privacy ground later read changes | §2:2; ADR-0438 §2:2 | No | Read |
| W10 | A work whose block leaves the time zone out while its sight holds its part, and a task it spawns or lists | The same disagreement wherever the voices' filter leaves the zone out | The briefing's times are in the system's zone, and the task's times are read and rendered in the person's zone through the sight, a rule's read-back naming it | The briefing and a task can disagree | §2:2; ADR-0340 §3:3 | No | Read, not driven |
| W11 | A part holding Unknown, at the start of a work that holds no Unknown | Left out where the voices' ground decides | Left out by both filters | Only narrows what is shown, if at all | §2:2; ADR-0442 §11:1 | Yes: ADR-0442 §14's B4 | Evaluated |
| W14 | From PI-b3, a ticketed set or clear of a field from a default chat with providers, and a later default-chat work | Shown (`main`'s floor is the owner alone); a clear clears it | While the build converts at a people set, the field is written at the owner alone and renders as not set in later default-chat works, which may ask again; once the conversions end, and while §5 holds, a set writes it at the work's own score, and a clear over a part at the owner alone answers "already so" and leaves it set | Only narrows what is shown; the owner leaves it by a command naming the providers, and sees the field set on the panel | §5's note; ADR-0452 §8:1 | No | Read, not driven |

**Row W10.** Where the block leaves the zone out, planning's briefing says the time is in the
system's zone and leaves out the sentence saying the person set none (`_zone_withheld`), while the
Task Manager reads a spawn's local time, computes a rule's first occurrence and renders every listed
time in the person's zone through the store bound to the work's sight (`TaskManager.zone_of`,
`PersonZones.of`), whose part that sight holds; a rule that follows the person's zone says so in its
read-back with the zone's name. So the model may state a time meaning the system's zone that the
task reads in the person's. On `main` the same holds wherever `ChosenBy` leaves the zone out. From
PI-b3, where a part is left out by its viewers, the `covers` bound leaves it out of the sight too,
and the spawn agrees with the briefing; where it is left out by its voices alone it does not, and
the Task Scheduler's push computes a rule's later occurrences in the person's zone read unbound
(`PersonZones.outside_a_work`, ADR-0383 §7:8) whatever the work saw. **No merged clause ends it**;
§10 leaves it to the coordinator before any deploy, and
[#4151](https://github.com/leonapivato/ai-assistant/issues/4151) records it.

**Changes that move nothing shown:**

- Every reader of the chosen profile leaves out the same parts (§3:1), so no news tells a part the
  start left out.
- A sensitive chat at the owner alone; a default chat without providers, every test fixture's; a
  task's firing or an approve's work whose starting privacy takes in the owner alone and whose
  profile holds no part at privacy no one, the approve's work whose request's mark is no one among
  them; the hub's seed anywhere; a part at anyone or naming the providers as resolved
  (*evaluated*). A task's firing or an approve's work of a place at anyone or naming another
  person, or with a part at privacy no one, is W3's or W5's.
- A work that is no person's (an event's, an unidentified sender's, a stranger's, one whose
  requesters hold the owner beside Unknown, one whose facts were not recorded): it is given no
  block (`persons_work`), and from PI-a its sight holds no `Person` (`Sight.holds_person`, *read*),
  so `place_named` reads none before PI-b2 does anything.
- §2:5's counting mode, test-only: production passes the deciding mode.

### 8. What ends when

| Point | Ends |
| --- | --- |
| §2:1, in *as it stands* | With PI-b3's `covers` bound (ADR-0449 §4:1); the rest at the latest the last lane |
| §2:2 to §2:5, §3, §4 | At the latest the last lane; §3:4 binds from PI-b3's merge |
| §5 | At the latest the last lane; ADR-0452 §3:3's ruling before any deploy reaches §5:4's outcome |
| §6 and rows W3, W5 | §6's reading ends with PI-b3's replacement of the floor keeping over the person block (ADR-0449 §2:5). The outcome does not end: from PI-b3 a block shown with the parts each work's sight holds and §9:5 admits is ADR-0420 §9:4 to §9:6's own, and in W3 it stays; in W5 the part at privacy no one stays unheld, its siblings shown |
| Rows W3p, W5p | With PI-b3's `covers` bound on the memory store bound to the work's sight |
| Rows W1, W2 | Never by a lane of the build: ADR-0420 §9:5's own outcome. W1's part a yes wrote reaches a default chat once the build scores such a write at the activation's score alone (ADR-0438 §3:4), at the latest the last lane |
| Row W11 | As ADR-0442 §11 ends (its §13): with an answer to ADR-0420 §19's sixth question, and at the latest the last lane |
| Rows W6, W7 | With §5; what a write over such a part does after the build is the decision §10 owes |
| Row W8 | Does not end: ADR-0420 §9:5's own outcome |
| Row W10 | No merged clause ends it (§7's note); PI-b3 ends it at the spawn for a part left out by its viewers |
| Row W14 | Its first limb with the conversions of ADR-0449 §8's list that score a request, a tap outcome and a ticketed write at a people set, at the latest the last lane; its later limb with §5, as the decision §10 owes rules |

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersessions on the status lines of
> ADR-0338, ADR-0383, ADR-0410 and ADR-0452 and in a dated header note on each, atomically with this ADR under
> ADR-0070 and ADR-0082, preserving their ratified bodies; the changes take effect on this ADR's
> ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0383 §7:5, in *is refused as a write to one the store does not hold* | **Partially superseded** for the length of the build, for a profile field alone: a write naming a field whose part the bound store does not give back is decided as for a field holding no value and replaces that part | §5 |
| ADR-0452 §3:1, in *changes nothing* | **Partially superseded** for the length of the build, for a profile field alone: the owner's set of a field whose part the owner's sight does not hold replaces it, as §5:1 has it; a clear changes nothing | §5 |
| ADR-0452 §3:3 and §3's lists | Applied: a part the owner's sight does not hold is among what its ruling before any deploy reaches; a stacked addition | §5:4 |
| ADR-0383 §7:2, §7:11, §8:1, §8:2, §8:4; ADR-0420 §9:4, §6:6 | Applied | §4, §5, §6 |
| ADR-0338 §3:3, §3:5; ADR-0383 §12:2 | Read: each stands, read over the records the bound store holds, so a write over a part it does not hold sets a value it does not hold and logs as its old value none; no record | §5's note |
| ADR-0443 §4:2 | Applied: an accepted suggestion's change and part take its score | §5:2 |
| ADR-0438 §2:2, §2:3; ADR-0412 §4:5 | Applied: the block contributes what each run is shown; the voices' keeping after the ask | §3:3, §3's note |
| ADR-0452 §11 | Followed: a decision owed before the last lane is briefed, as for its §4:6 | §10 |
| ADR-0338 §7:1, in *once per activation* | **Partially superseded** for the length of the build, from PI-b3's merge, for a re-run on understanding's ask alone: the block's reads are made once more at the re-run's start, through the sight it carries | §3:4 |
| ADR-0410 §2:3, in *An item is chosen once: a person block's as the block is assembled* and *every run of the work reads that choice, a second pass's ... included* | **Partially superseded** for the length of the build, from PI-b3's merge, for a re-run on understanding's ask alone: the re-read block is chosen again, by the same voices fixed on the state; *neither a later join nor a story link adds an item back* stands | §3:4 |
| ADR-0338 §7:2, §7:3, §7:10; ADR-0360's record on ADR-0338 §7:1; ADR-0410 §2:2, §2:4, §2:5 | Read: each stands of the re-read block, the news, the drop of a forgotten memory and the cut deciding each item as built | §3:4 |
| ADR-0420 §6:5, §6:8 | Applied: the second pass after the ask reads within the ceiling and the bounds by sender | §3:4 |
| ADR-0449 §2:3, §2:4, §2:5, §2:8, §4's note, §1:3; ADR-0442 §9:3, §9:4, §10:1, §10:3 | Applied: the parts read through the sight as it stands; the triad; the record for `bound` | §1, §2 |
| ADR-0420 §9:5, §10:4, §12:1; ADR-0442 §11:1; ADR-0410 §2:8 | Applied: the start test by every stamp, beside `ChosenBy`, whatever the mode | §2 |
| ADR-0420 §6:4, §6:5 and §9's note; ADR-0338 §7:1; ADR-0410 §2:3, §2:6 | Applied: the test lifted at the ask, on one block; the withheld rendering | §3, §4 |
| ADR-0449 §5, §12:1; ADR-0442 §14's row B1 | Read: §5 does not reach the person block; the rows here are this decision's own; the pin cases are B1's kind | §6, §7 |
| ADR-0420 §14's step 7 and §19's first and sixth questions; ADR-0438 §3:2; ADR-0452 §8:1 | Applied and left standing | §5's note, §10 |

**Why these records, and no others.** ADR-0082 §1's test, clause by clause:

- A reader holding ADR-0383 alone would refuse a write naming a field whose part the store does not
  give back, which §5:1 writes.
- A reader holding ADR-0452 alone would expect the owner's set of such a field to change nothing,
  which §5:1 has replace the part.
- A reader holding ADR-0338 alone would assemble the block once per activation, and one holding
  ADR-0410 alone would have the second pass read the assembly's choice, so from PI-b3 neither
  would show the second pass after the ask what its sight admits, which §3:4 does.

Each is a marked clause made false in a case, so each takes a partial supersession on its status
line and in a dated note. ADR-0452's §3 lists are unmarked and "not exhaustive", and §5:4 adds to
what its §3:3 reaches without making a sentence of it false. ADR-0449 §2:3's "adds a filter and
replaces nothing" and its note on why PI-b3 follows PI-b2 stay true (§6's note); its §9 lists its
own rows, and ADR-0442 §14's unmarked statements that its rows are the changes are shown incomplete,
as ADR-0448 §6 found them, and read as rows this decision adds to. ADR-0420 §9's note, "A part
narrower than the place is not shown there", stays true: every part W3 shows covers the place's
starting privacy. No other sentence was found false.

### 10. What this decision leaves to others

- **The coordinator**, as duties owed and not rules:
  - before any deploy: a command setting a profile field with the viewers the owner names (ADR-0420
    §14's step 7), whose default is the owner's to give (§19's first question); a composition
    test, on a fixture whose common providers' group has a member, that a default chat with
    providers shows the owner's name and time zone where each was set with viewers that cover it;
    and ADR-0452 §3:3's ruling, reaching a part the owner's sight does not hold (§5:4);
  - before the last lane is briefed: a decision on what a write over a profile part the writer's
    sight does not hold does in the finished design, ADR-0383 §7:5's refusal, which needs a `core`
    value documented for a field and tells the writer that a field it cannot see is set, or §5:1's
    rule kept, as ADR-0452 §11 owes one for its §4:6; row W14's later limb and rows W6 and W7 rest
    on it, and this decision chooses neither;
  - before any deploy: weighing row W10, which no merged clause ends
    ([#4151](https://github.com/leonapivato/ai-assistant/issues/4151));
  - telling the owner, as outcomes they can overrule, rows W3 and W5 and the pin cases W3p and W5p:
    a profile block shown, with every part shown covering the place, where `main` kept it back.
- **PI-b2's change**: every name, module and test. Points for its brief, not rules:
  - SQLite's `_profile_from` checks the stored `persons.score` against the parts read, so a read
    that leaves parts out recomputes the score from the parts it holds (`Profile.without`), while
    `_profile_score_now` still stores the score of every row;
  - the export's `fields` are held by their person today (`_seen("person_id")`), and become held
    by each part's score as well;
  - `_held_value` in `_write_field` and in the suggestion check reads only a part the store holds
    (§5);
  - its base: PI-a's tree for the store half, PI-b1's for the block half;
  - the block is assembled once (`person_block_assembled`), so §3:2's verdict is held on the block
    and lifted at the ask; `PhasePath._person_now` and `place_named` take the same start;
    `PhasePath` holds no identity store (§2:4);
  - the harness: the fake identity store starts the common providers' group empty, so no fixture's
    default chat has providers; a fixture that links the line's carrier without putting it in the
    group makes row W2; a hub chat state admitted with no senders has Unknown as its requester, and
    every owner part then fails the test; `start_score` holds the senders' reads only once the
    engine's turn sets them; the fakes hold no seed, where production seeds the zone at `HUB_STAMP`;
    on `main` the stores default their sight mode to counting; engines built in the counting mode
    change what `ChosenBy` does; a stamp cannot name viewers of no one alone, so a part at no one is
    built as the meet of two stamps; `place_named`'s tests read with the owner's sight, which holds
    the `Person` where no production no-person's sight does; the conformance suite writes parts
    with scores no command makes; `voice_skipped` raises where the marks are an empty mapping and a
    person requester stands; `PersonBlocks` built with no holder builds its own.
- **PI-b3's change**: §3:4's re-read of the block at the start of a re-run on understanding's ask,
  through the sight the re-run carries, chosen by the voices fixed on the state and with §2:2's
  test not applied, scored by §3:3; the floor keeping over the person block, with §6; that a field of row B1's
  kind renders as not set from then (§4's note); and row W10 at the spawn.
- **The last lane**: the conversions that end row W14 (ADR-0449 §8's list).
- **The owner**: ADR-0420 §19's first question, the default viewers of a command's write, and its
  sixth, whether a part holding outside text is left out of every activation that does not hold
  it, which ADR-0442 §11:2 keeps open; nothing here answers either.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 11. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11:

- As first given, and verified by this decision's lane against the merged text and the code: §2:1,
  §2:2's every stamp, §2:3, §3, §4, and rows W1, W2, W8 and W11.
- Given anew after this lane stopped on them:
  - §5, first given as a write treated as never recorded under ADR-0383 §7:5 and §8:2; the lane
    found that §7:5 refuses such a write, that ADR-0452 §3:1 has the owner's act change nothing, and
    that a field has one row. §5 now replaces the part, with §7:5 and ADR-0452 §3:1 recorded
    superseded in part for a profile field, and the reach from PI-b3 stated.
  - §6, first given with a check that every part and every pin shown covers the work's bound; the
    lane found pins the people-set keeping holds whose viewers do not cover a starting privacy that
    names an entity, and that the survey's alternative is barred for W5. §6 now reads the work's
    bound at PI-b2 as the keeping as built, with the pin cases recorded.
- Given with this lane's reading: §2:4's narrowest answer on a fault reading trust; §2:5's wording.
- Given on the lane's report: row W10 as a row, with #4151.
- Given after the architecture review's round, which found that from PI-b3 a block assembled once
  through a sight with the `covers` bound cannot show the second pass after the ask what its sight
  admits: §3:4 and §3:5, with ADR-0338 §7:1 and ADR-0410 §2:3 recorded superseded in part.
- Given after a pre-review of this decision's draft: §6:2 stated by its condition, a task's firing
  and an approve's work among its works, with W3p and W5p; §3:3; §10's duty on what follows §5;
  §5's second route, the ticketed clear and an accepted suggestion's score; and the readings of
  ADR-0338 §3:3 and §3:5, of the trust marks at each reader and of why both limbs lift at the ask.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and in
each section's notes; the reasons for every stamp, for two renderings and for one keeping; the
table of acts in §5; §7's rows and their marks; §8's endings; and §9's account of why each record
is owed and in which form.

## Consequences

- PI-b2's reviewers read every outcome of its change in merged text: ADR-0442 §14's rows,
  ADR-0449 §9's, and §7's here.
- **What a person would see**, were `main` deployed between PI-b2 and PI-b3 with providers in the
  group (it is not, ADR-0417 §9:5): in a default chat, the assistant not using a name, a time zone
  or a preference the owner set for themselves alone, and saying nothing of them; in a place the
  owner set to anyone, the parts set for anyone shown where `main` showed none.
- A field the owner cannot see is written over by their own set of it, and every value it held
  stays in the log.
- A briefing's zone and a task's times can disagree where the block leaves the zone out (W10).
- `PersonModelStore.bound`'s documented meaning changes in PI-b2 by ADR-0442 §10:3 and by §5 here,
  with no signature changing.
- **Revisit** if a route to a part a writer's sight does not hold is found that is not a fault
  before PI-b3, if the owner answers ADR-0420 §19's first or sixth question, or if the build is
  deployed before PI-b3.

## Alternatives considered

- **Covering tested at each read against the cut's privacy (for §2:1).** It builds a `covers` bound
  in PI-b2 by another road, which ADR-0449 §2:5 gives PI-b3.
- **The test at the assembly alone (for §3:1).** Planning's news then tells as news a part the
  start left out.
- **The test kept after the ask (for §3:2).** It leaves out of a work the ask made narrower what
  ADR-0420 §6:5 and its §9's note show it, where `main` shows it.
- **One rendering for both filters (for §4).** As withheld, a part the store does not give back
  would be named by its absence from what the stage says; as not set, a field the voices or the
  test leave out would be said to be unset, against ADR-0410 §2:6.
- **Refusing, keeping beside, deciding over every row, or answering `written` and changing nothing
  (for §5).** §5's note: a `core` enum's meaning and a trace; a stored shape; a leak through `old`;
  the writer's own write lost.
- **One assembly kept from PI-b3, the second pass after the ask shown what the first pass's sight
  held (for §3:4).** It keeps ADR-0338 §7:1 whole, but it needs ADR-0420 §6:5 and its §9's note
  recorded superseded in part for the person block, and it narrows what an owner's work in a place
  at anyone or naming another person is shown after the ask, its name, zone and pins among it,
  against `main`, with no lane of the build ending it.
- **The keeping reading the profile before PI-b2's filters (for §6).** Buildable for W3 alone,
  barred for W5 by ADR-0383 §8:4 and §7:2, and code PI-b3 removes.
- **§9:5's viewers limb applied to pins too (for §6).** It only narrows, but it is a rule beyond
  ADR-0420 §9:5, which speaks of a part of a profile.
