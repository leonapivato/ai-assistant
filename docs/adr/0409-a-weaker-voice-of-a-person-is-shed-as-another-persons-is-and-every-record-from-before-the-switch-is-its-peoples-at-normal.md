# 409. A weaker voice of a person is shed as another person's is, and every record from before the switch is its people's at normal

- Status: Partially superseded by ADR-0410 (§3:1, in *and the first pass is not narrowed for either*; §11's first item, in what is left out of what a work is shown) and ADR-0406 (§2:1, where the cut's voices hold anyone's voice: no block is then below it on any limb) and ADR-0413 (§2:1: a trusted voice is skipped on every limb, and a block of skipped voices alone is below no cut)
- Date: 2026-12-02
- Scope: an amending decision of milestone 23's authority half (acceptance
  [#3798](https://github.com/leonapivato/ai-assistant/issues/3798), batch
  [#3800](https://github.com/leonapivato/ai-assistant/issues/3800)), answering the count of
  [#3948](https://github.com/leonapivato/ai-assistant/issues/3948) on
  [ADR-0407](0407-a-works-authority-is-the-set-of-voices-whose-words-it-holds-each-checked-at-its-own-strength-a-fetch-is-an-ordinary-call-and-the-audience-alone-bounds-what-a-work-sees.md),
  which is built on `main` and not deployed. It decides the re-run's ground for a weaker voice
  (§2), puts what a work is shown without asking under it as any block (§3), adds the cases a
  person meets (§4), replaces the rule for records from before the switch (§5), and states the
  step's labels (§6), the counts (§7), the `core` changes (§8), its relationships (§9), a build
  cut (§10), what it leaves (§11) and whose each point is (§12).
- Authorization: the owner's rulings ADR-0407 §21 records, of which §12 quotes the two this
  decision rests on. Everything else is **this decision's own, the coordinator's under the owner's
  standing delegation, not an owner ruling** (§12), shown to the owner after. The coordinator
  assigned 0409.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code. It
  decides what the re-run sheds (§2) and what each store's step writes (§5), so it takes the
  adversarial and the architecture review.
- **Partially supersedes** ADR-0407 (§9:1, in *never strengths* and its last sentence; §11:2;
  §11:3; §15's table, in the rows §4 adds; §16:3, in the level's ground; and §17's rows for
  ADR-0398 §4:1, §4:3, §4:4 to §4:6 and §6:3), in the scope §9 gives.
- Partially superseded: 2026-12-02 by [ADR-0410](0410-what-a-work-is-shown-without-asking-is-chosen-by-the-voices-of-its-own-inputs-and-anyone-may-note-what-it-relied-on.md) — §3:1, in *and the first pass is not narrowed for either (ADR-0394 §2:2 stands whole)*: what a work is shown without asking, its profile field by field, its kept-in-mind memories, its pending suggestions and the name of the person whose place it is, is put in front of it only where it is below none of the voices of the work's own inputs, chosen once, so it costs no re-run (ADR-0410 §2, §3); *no block is exempt from either limb* stands. §11's first item, in whether such an item is left out of what a work is shown: ruled by the owner (ADR-0410 §2, §11). Every other clause stands. This replacement takes effect on ratification of ADR-0410. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-03 by [ADR-0406](0406-a-work-sheds-only-what-would-lower-it-anyones-voice-is-the-lowest-and-a-work-that-is-no-persons-is-checked-as-anyone-alone.md) — §2:1, where the cut's voices hold anyone's voice: no block is then below the cut on any of its three limbs, and the work does not re-run on the voices' ground (ADR-0406 §2:1, §2:3). Where they hold none, §2:1 stands whole, and §2:2 to §2:6 stand. Every other clause stands. This replacement takes effect on ratification of ADR-0406. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.
- Partially superseded: 2026-12-04 by [ADR-0413](0413-a-voice-is-a-speaker-at-a-sureness-always-ask-is-the-same-check-at-confirmed-a-trusted-entitys-voice-is-skipped-and-a-model-may-lower-its-requester.md) — §2:1: a trusted entity's voice at normal is skipped on every limb of the voices' ground, as wherever authority is read, and a block whose every voice is skipped is below no cut (ADR-0413 §6:9, §6:15). Every other clause stands. This replacement takes effect on ratification of ADR-0413. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

ADR-0407 is the voice model: a work holds every voice whose words it holds, each a person at a
strength or anyone, and each call is checked for each voice at its own strength. A count on a copy
of the live store with it built (#3948, target `9276f659f`) found **every work of the owner's at
weak: 30 of 30, each episode stored weak**, where the count before the redo (COUNT-M23E, #3869) had
10 of 10 at normal. Nothing failed; the level fell and stayed. Two of ADR-0407's clauses cause it,
and ADR-0407 §21's last paragraph names both as the coordinator's, not the owner's: "§11:2's
reading of 'an unknown sender', §11:3" and "the level's ground gone (§9:1)".

1. **Old records.** §11:2 keeps an old input at the strength it arrived with, and §11:3 folds an
   episode's inputs into it. The step as built (`memory/_voices_upgrade.py`) keeps a hub chat's and
   an approval's message as written (`_PARTY_APART`) and an input recording no messages as it
   holds, so an episode whose trigger arrived below normal stays below normal. On the copy that was
   one message through the hub device, one task's occurrence and one approval's input, as #3948
   reports.
2. **No weaker text is shed.** §9:1 took the level's ground (ADR-0398 §4:1, §4:3) out of the
   re-run (commit `decf77cd3`). An episode naming the owner at weak in the window in front of a
   work whose own inputs are the owner's at normal is not shed, §5:2 folds the owner's voice to
   weak, §4:5 writes the new episode at weak, and that episode sits in the next work's window. It
   never clears. After the switch, one text arriving at weak would hold every later work of that
   person at weak for good.

The owner's model already answers the second: "a (me, weak) is effectively a different user than
(me, normal)" (§12). A block holding another person is shed by the voices' ground; a block holding
the same person at a weaker strength is, in that model, another voice, and is shed the same way.

**Why the ground went, and why what made it costly is gone.** The level's ground was removed
because, under the model before ADR-0407, it shed what an ordinary work needed. COUNT-M23E's
finding 1 (#3869) was (a) a work's own recall digest's evidence kept from its planning in a work
at normal, since a digest's findings carried weak whatever they read (ADR-0395 §3's digest row),
and (b) every memory the observer wrote stored weak, since a producer's record took the lowest of
everything it read. ADR-0407 has since changed both: findings carry the voices of what they were
written from (§4:4), a producer's record those of the records it rests on (§4:6), and anyone's
voice lowers no level (§5:2). So in the owner's own chats with nothing weak arrived, every block
naming a person names the owner at normal or lowers nothing, and the restored ground sheds nothing
there (§2's note shows the case).

## Decision

We will shed, on a work's one re-run, a block holding a person at a strength below that person's
strength in its cut, as a block holding a person its cut does not hold is shed; and we will give
every record from before the switch its people at normal, keeping anyone's voice for words no
person was established for.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0407 §1:2), and
> changes nothing the running hub reads, shows, offers, allows, asks or sends before the switch
> ADR-0407 §16:1 names.

### 2. A weaker voice is shed

> **Normative.** The voices' ground of ADR-0407 §9:1 compares voices, a person's strength among
> them: a block is below a work's cut on it where it names a person the cut's voices do not, holds
> anyone's voice where the cut's do not, or names a person at a strength below that person's
> strength in the cut.

> **Normative.** The cut's voices are ADR-0398 §4:2's say and §4:3's level read through ADR-0407
> §5:2: the work's own inputs' voices folded with its sureness, taken together with each member
> its first pass's `story_links` names, read as ADR-0398 §4:4 reads a member; and a later join
> takes in the joined input's voices, lowers the cut's strength with that input's and the sureness
> its facts record, and makes nothing re-run (ADR-0398 §4:5).

> **Normative.** A block naming no person is below no strength: anyone's voice alone, which holds
> `Sureness.NONE` (ADR-0407 §5:1), is below a cut by its people alone; and a block carrying no
> voice, or naming a person at a level that lowers nothing (ADR-0407 §5:3), is below no strength.
> Where the cut's voices give its people no strength, as where every text of its own inputs, its
> sureness and its links lowers nothing, no block is below it on strength.

> **Normative.** While no writer records a strength per person (ADR-0407 §5:4), code reads the
> strength limb of §2:1 as ADR-0398 §4:1 reads the level: a block naming a person, whose level is a
> strength below the cut's level.

> **Normative.** The work's own inputs and what a fetch returned are below no cut on any ground
> (ADR-0394 §2:3, §2:4); a work re-runs once whichever grounds apply (ADR-0407 §9:1, ADR-0398 §4:6),
> and its second pass and every later stage are put in front of no block below its cut on any of
> them.

> **Normative.** The second pass's voices are counted afresh (ADR-0395 §5:5), and the episode of a
> work that re-ran carries its second pass's (ADR-0404 §2), so a work that shed a weaker text holds,
> and writes, its own strength.

This brings back the ground ADR-0407 §9:1 removed, as ADR-0398 §4:1 and §4:3 had it, read through
ADR-0407 §5:2. Two things differ from the code `decf77cd3` removed. A block holding anyone's voice
alone is no longer at `Sureness.NONE` below every person's strength: it is the people limb's, by
its stranger. And a cut whose level lowers nothing has nothing below it on strength, where
`level_below` had every level below it; under §5:3 such a cut's person has the strength the work's
sureness gives, and where that is none they count as anyone (ADR-0407 §2:2), so nothing it holds
has a strength to be below.

**The owner's own chats, nothing weak arrived** (the case COUNT-M23E's blocker was). After §5's
step every old record names the owner at normal, lowers nothing, or holds anyone's voice; every
input from the hub chat and the line arrives at normal (`_MOST_SURENESS` in
`core/channel_validation.py` gives no kind weak or strong); a work's records take its voices
(ADR-0407 §4:5), findings the voices of what they read (§4:4) and a producer's record those of
what it rests on (§4:6). So no block names the owner below normal, and the strength limb sheds
nothing. A recall digest's findings in such a work fold what it was handed, all at normal, and
after the cut it is handed nothing below the cut (ADR-0394 §2:3), so its findings are never below
it on strength. What the voices' ground already sheds there, a stranger's block, it sheds as
built.

**Strong.** No kind gives strong (ADR-0366 §5:4), so in this milestone normal is the highest
strength and a block naming the owner at normal is below no cut. Once a kind gives strong, a work
at strong sheds the same person's normal blocks it does not continue; §11 leaves that to the
decision that first gives a kind strong.

### 3. What a work is shown without asking

> **Normative.** What a work is shown without asking, its profile, the memories its kept-in-mind
> slot shows, a pending suggestion and a pinned memory among it, is below a cut on §2:1's strength
> limb as any other block is, as ADR-0407 §9:2 already puts it under §9:1 for the people limb: no
> block is exempt from either limb, and the first pass is not narrowed for either (ADR-0394 §2:2
> stands whole).

That is **the coordinator's ruling, not the owner's**, for four reasons. (a) ADR-0407 §9:2 already
puts these blocks under the voices' ground, and the owner kept what a work is shown without asking
for their prompt review ("What a work is shown without asking is something I'll go over in a prompt
review run, not now", ADR-0407 §21, 05:36). (b) The same cost exists on the people limb as built:
such an item holding anyone's voice is shed, with a re-run, from every work that does not continue
it; the profile can carry anyone's voice that way, and the slot and the suggestions shown are
narrower only because they leave out what rests on outside content (ADR-0338 §6:4), which a weak
message does not. A remedy for the strength limb alone would make the two limbs differ. (c) A link
is at weak only where the owner lowered it (ADR-0366 §5:5; `_MOST_SURENESS` in
`core/channel_validation.py` gives no kind weak), so nothing in this milestone's ordinary use writes
such a block at weak. (d) Exempting these blocks from the strength limb is rejected: it lets words
that came by a link the owner marked weak steer every later work at normal, which is what a strength
is for.

**How one write leaves such a block weak**, from the stores and the stages as built on `main`:

- **A style-marked memory.** The observer frames each memory it writes and, where framing says it
  states how the person wants to be spoken to, records a style mark on it with no person's act
  (`add_style_mark` in `orchestration/observer/stage.py`, ADR-0338 §9:4). The memory carries the
  voices of the part it rests on (ADR-0407 §4:6), so one written from the owner's message that
  arrived at weak names the owner at weak, and the person block shows every style-marked memory in
  the kept-in-mind slot (`person_block.py`, ADR-0338 §6) to every work of the owner's.
- **A pending suggestion.** A field or pin suggestion carries the voices of what it rests on
  (`_suggestion_said`, `_pinned_said`, ADR-0407 §4:6), and the person block shows pending ones
  resting on no outside content to every work, up to a count, until the person decides it.
- **The profile.** It counts at the lowest of its fields' (ADR-0400 §2:2), each at its latest
  change. A field the owner accepts from a suggestion carries the suggestion's voices (ADR-0395
  §3:6, standing by ADR-0400 §4:1), and a field a work's `set_profile_field` sets under a ticket
  carries the tapper at the tap's strength (ADR-0407 §10:2), so one such field puts the whole
  profile, one block, at that strength until the field is changed again.
- **A pinned memory** written at weak, a remembered fact in a work holding the owner at weak, is
  shown in the slot the same way once pinned.

**What a person would notice.** After a person lowers a link to weak and one message of theirs
arrives by it: every later request of theirs at normal takes a second understanding pass, slower
each time (COUNT-M23E saw 12 to 16 s for a re-run turn against 11.6 s); and the assistant does not
use what it learnt from that message, a preference of how they want to be spoken to, or a profile
field such as their name once they accept it, with nothing telling them why, until they change it
on their panel, which is their own act (ADR-0407 §5:3). Under ADR-0407 as built the same block
instead holds every later work at weak (#3948's fault).

**The stories' summaries, a related fold.** A summary version folds the version it replaces
(`story_store.py`, ADR-0407 §5:2), so once one version of a story is weak every later version is.
That is not shown without asking, and this section does not rule it: a work continuing the story
whose link still reaches the weak episode has its cut at weak and sheds nothing; one whose link no
longer reaches it, past the cut's walk, sheds that story's summary each time.

### 4. What a person meets

For the owner in their own chat at normal, rows added to ADR-0407 §15's table. "As built" is
ADR-0407 on `main`; "after" is this decision built.

| Case | As built | After |
| --- | --- | --- |
| A message of theirs arrived at weak (by a lowered link); then a plain request of theirs at normal that does not continue it | The weak message and the reply to it sit in the window; the request's work is the owner at weak; a call at a bar of normal asks the first card; its episode is written at weak, and so is every later work's | Its first pass was shown them, below its cut's strength: it re-runs once without them, and runs and writes at normal; nothing asks |
| The same, then a request that continues it (its story links the weak episode) | The work is the owner at weak; a call at a bar of normal asks the first card | The same: the link lowers the cut to weak, nothing is shed, the work is the owner at weak, and a call at a bar of normal asks the first card (ADR-0407 §10) |
| A look-up that fetches a record naming the owner at weak | Not shed; the work then holds the owner at weak, and so does every later work shown its episode | A fetch stays a fetch and is not shed; the work then holds the owner at weak, a call at a bar of normal asks the first card, and its episode is written at weak; a later request that does not continue it sheds it |
| A chat's history from before the switch | A message sent by a weaker link, a task's occurrence set by a weaker work and an approval's input from a weaker request stay below normal, and every work shown one falls to weak (#3948) | Every old record is its people's at normal, anyone's voice kept for words no person was established for (§5); works run at normal |

### 5. Records from before the switch

> **Normative.** ADR-0407 §11:1's step gives every record written before the switch's build first
> starts, an input and each message in it among them, the people it names at normal, keeping
> anyone's voice beside them where it holds anyone's for words no person was established for; no
> old record keeps a person's strength below normal, and an old record at strong is given normal.

> **Normative.** A message whose words no person was established for is given anyone's voice
> alone, at none: one its medium marks forwarded or quoted, one whose sender's party is outside or
> unknown, a source's report, and one whose sender was recorded at none (ADR-0407 §2:2). Two kinds
> of message are read by their stored say and level alone, never by their party: a hub chat's,
> whose party is read when it is taken in and whose say and level when it was written, so that
> they are what arrived; and an approval's outcome's, which carries no one's words (ADR-0361 §3:6)
> and whose people are its request's (ADR-0395 §3). Each is given the people its say names at
> normal, save a hub chat's message recorded at none or naming no person, which is anyone's.

> **Normative.** An input that records messages takes their voices as §5:1 and §5:2 give them,
> folded by ADR-0407 §5:2; an input that records none, a task's occurrence and an approval's input
> among them, takes the people it names at normal with anyone's voice where it holds one, save a
> source's report, which is anyone's.

> **Normative.** An episode takes its home's people at normal together with its trigger's and
> each joined input's voices as §5:3 gives them, and anyone's voice where its record marks one of
> its inputs relayed (ADR-0351 §5:10); nothing else it was shown, called, digested or recalled adds
> to it.

> **Normative.** A request's answer, its tap (ADR-0402 §2:1), names its tapper at normal where it
> names a person, whatever level it records and where it records none (ADR-0377 §4:3); a tap
> naming no one keeps anyone's voice.

> **Normative.** ADR-0407 §11:1's rule for every other record, §11:2's last limb on a held
> notification or outbox entry, and §11:4's event stand.

What each store's step keeps today, and what changes:

| Store (label) | Keeps below normal today | After |
| --- | --- | --- |
| Memory (32 to 33) | A message of an input from the hub chat or an approval as written (`_PARTY_APART`), and any other message `rederives` does not give anyone's, at the strength it holds; an input recording no messages (a task's occurrence) as it holds; an episode folded with those | A message naming a person: that person at normal, save §5:2's; an input recording none: its people at normal; an episode: its home's people at normal with those, and anyone's where an input was relayed |
| Conversations (18 to 19) | A user's message at the strength it arrived with | That person at normal, or anyone's at none where §5:2 gives it |
| Plans (24 to 25) | A request's tap at the level it recorded, or none where it recorded none | The tapper at normal where the tap names a person |
| Stories (9 to 10), person model (3 to 4) | Nothing: every note, summary version, suggestion and change is its home's people at normal, the profile at its fields' | The same |

The memory store tells each kind apart as it is stored: a message's level is its sender's, read at
arrival (ADR-0368 §2:6), and an approval's, a task occurrence's and a source's report's input by
its channel type, as `_PARTY_APART` and `_A_SOURCES_REPORT` already read them; a hub chat's
message whose party was read unknown after its words arrived with the owner's say (`_chat_recorded`
in `orchestration/engine.py`) keeps the owner's, at normal. So no old record is
both "no person established" and "a person at a lower strength". An episode recorded before
understanding versions carried a relay mark (ADR-0351 §9:6) records none, and is the owner's at
normal.

### 6. The step and the label

> **Normative.** §5's rule is written into ADR-0401 §3:1's one step, as ADR-0407 §11 and §18
> already rewrote it, in place and at the same labels: memory 33, stories 10, conversations 19,
> plans 25 and person model 4; a further label only where a deployed build has reached its label
> (ADR-0326 §5:3).

The live build, `65820ac1b`, holds memory 32, stories 9, conversations 18, plans 24 and person
model 3, the labels before the step's, so no deployed build has reached any of them and none
moves. `main` holds plans at 26, ADR-0408's label after the step's (ADR-0408 §7), which this does
not touch.

### 7. The counts

> **Normative.** While the ground counts, `reading_grounds_cut_counted` carries the cut's level
> (`cut_level`) and how many blocks of the first pass were below the cut's strength, by kind
> (`level_below`), and its `rerun_beyond_audience` answers on either ground;
> `reading_grounds_run_counted` carries how many of a run's blocks the strength limb would keep,
> by kind (`level_kept`), its `kept` counting either ground; and where the ground decides,
> `reading_grounds_reran` names `level` among its grounds and carries `cut_level` (ADR-0398 §6:3,
> §4:7).

> **Normative.** `SAY_CHECK_MODE` stays the one switch (ADR-0407 §16:1): the ground decides where
> it and `CUT_MODE` decide (ADR-0398 §6:1), and counts otherwise; ADR-0407 §16:2's count on a copy
> before any deploy stands.

### 8. The `core` changes building it would need

None. No Protocol, type, field or value changes: `Say`, `Sureness`, `SayField`, `LevelField`,
`ApprovalTap` and `said_taken_together` serve as they stand. The ground, its events and
`RerunGround` are `orchestration/`'s (`cut.py`, `activation_state.py`), the steps `memory/`'s and
`planning/`'s. The removal this restores, `decf77cd3`, touched no file under `core/`, and §3 adds
no rule a build must make.

### 9. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status line of ADR-0407 and in
> a dated header note on it, and a dated header note on ADR-0398 recording which of its clauses
> stand again, atomically with this ADR under ADR-0070 and ADR-0082, preserving their ratified
> bodies. The replacements take effect on this ADR's ratification.

| Clause | Whose | Becomes |
| --- | --- | --- |
| ADR-0407 §9:1, *which compares people and anyone and never strengths. No block is below a work's cut for its level.* | ADR-0407's own (§21) | The voices' ground compares voices, a person's strength among them (§2) |
| ADR-0407 §11:2, an input keeps the strength it arrived with | ADR-0407's own (§21) | §5:1 to §5:3, §5:5 |
| ADR-0407 §11:3, an episode with its inputs' voices | ADR-0407's own (§21) | §5:4 |
| ADR-0407 §15's table | ADR-0407's own | Four rows added (§4) |
| ADR-0407 §16:3, *and the level's ground leaves …* | ADR-0407's own | The level's counts come back (§7:1); `capped_sight_counted` stays unwritten |
| ADR-0407 §17's rows for ADR-0398 §4:1, §4:3 (gone), §4:4 to §4:6 (two grounds) and §6:3 (not written) | ADR-0407's own | ADR-0398 §4:1 and §4:3 stand, as §2:2 and §2:4 read them; §4:4 to §4:6 stand whole, a member's level and the join's lowering among them; §6:3's level counts are written (§7:1) |

Read through and standing: ADR-0407 §2, §3, §4, §5, §7, §8, §9:2, §10, §11:1,
§11:4, §16:1, §16:2, §16:4; ADR-0398 §4:2, §4:7, §6:1, §6:2; ADR-0394 §2:2 (§3), §2:3,
§2:4, §4; ADR-0395 §3:6, §5:5; ADR-0400 §2; ADR-0401 §3:1; ADR-0402 §2:1; ADR-0404 §2; ADR-0326 §5:3.

### 10. A build cut

Three lanes, each its own PR, run side by side once this decision merges; then the count. The
coordinator redraws it.

1. `orchestration/`: the strength limb back in `cut.py` and on the activation's state (the cut's
   level beside its say, `TakenCut.linked` a say and a level, `RerunGround.LEVEL`, `below_on` and
   `Keeping`), read through ADR-0407 §5:2 as §2:3 has it, not as `level_below` was; and the counts
   of §7. The composition tests `decf77cd3` inverted (OUT-09) come back.
   §3 needs nothing more: these blocks go through the same `Keeping` and `below_on` as any other.
2. `memory/`: the step to §5, in the memory store (`memory/sqlite_store.py`'s `_upgrade_to_voices`
   and `memory/_voices_upgrade.py`: messages, inputs and an episode's relay) and in the
   conversation store, whose step lives in `memory/` too (`memory/conversation_store.py`'s
   `_upgrade_to_voices`: a user's message).
3. `planning/`: the step's tap (§5:5), in `planning/_says_upgrade.py`'s `voiced_record`.
4. After all three, a count on a copy (ADR-0407 §16:2), then the switch's deploy.

### 11. What this decision leaves to others

- **The owner's prompt review** ([#3951](https://github.com/leonapivato/ai-assistant/issues/3951),
  ADR-0407 §9:2): whether a block shown without asking that is below a cut on either limb is left
  out of the first pass, so it costs no re-run, and whether the panel says which items carry a
  voice a request does not hold; and the stories' summaries' fold (§3). This decision rules none
  of it.
- **The decision that first gives a kind strong** (ADR-0366 §5:4): whether a work at strong sheds
  the same person's normal blocks it does not continue. That decision must rule what a work at
  strong sheds, and may not inherit §2:1 for it unread.
- **Milestone 24:** a strength per person in a stored text (ADR-0407 §5:4), which §2:4's reading
  then gives way to.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 12. Whose each point is

The owner's words, verbatim, as ADR-0407 §21 records them from the walk of 2026-12-02:

| Point | The owner's words | When |
| --- | --- | --- |
| A weaker voice is another voice (§2) | "What if we don't drop it, but we count it as one axis by a combined (user, strength), this way a (me, weak) is effectively a different user than (me, normal) what do you think?" | 04:53 |
| Old records (§5) | "I like all of your picks", answering among others the coordinator's question 3: old records all the owner's at normal, save what arrived from an unknown sender, old web-derived memories counting as the owner's | 05:19 |

**Everything else is this decision's own, the coordinator's under the owner's standing delegation,
not an owner ruling:** reading the 04:53 words as a re-run ground (§2); the cut's voices, a block
naming no person and a cut with no strength (§2:2, §2:3); the stored shape's reading (§2:4); §3,
the coordinator's ruling, and its finding; §4's rows; reading "an unknown sender" as words no
person was established for, a sender at none, a relayed input and a tap naming no one among them,
and an approval's message as its request's people (§5); §6 to §11; and every wording. It is shown
to the owner after.

## Consequences

- One text arriving at a weaker strength no longer holds every later work of that person at weak:
  the next request that does not continue it re-runs once without it and runs at the person's own
  strength.
- A request that continues it holds the weaker strength, and asks a card for a call at a higher
  bar, as ADR-0407 §10 has it.
- The live store's history becomes the owner's at normal, as the owner ruled, so the first works
  after the switch run at normal.
- A re-run costs a second understanding pass each time a weaker block sits in front of a request
  that does not continue it.
- After a person lowers a link to weak and a profile field, a kept-in-mind memory or a suggestion
  is written from a message that came by it, each later request of theirs at normal re-runs once
  and is not shown that item until it is re-set (§3).
- **Revisit** when a kind first gives strong, and when a second person is admitted (§11).

## Alternatives considered

- **Keep ADR-0407 §9:1 as built** and rely on the old-records step alone. Rejected: #3948's second
  cause is general; after the switch one weak arrival holds every later work at weak.
- **Restore `level_below` as `decf77cd3` removed it.** Rejected: it put anyone's voice alone, at
  none, below every person's strength, and every level below a cut that lowers nothing; §2:3 reads
  both through ADR-0407 §5:2.
- **Let a weaker voice lower the work and clear it some other way** (an expiry on a weak episode,
  or not writing the work's level onto its episode). Rejected: the owner's model makes a weaker
  voice another voice, and the voices' ground already sheds another voice once.
- **Leave a block shown without asking out of the first pass where it is below the cut** (this
  lane's first pick for §3), so it costs no re-run. Not taken here: done for the strength limb
  alone it would make the two limbs differ, and for both it narrows ADR-0394 §2:2 over what the
  owner kept for their prompt review; it is left there, for both limbs (§11,
  [#3951](https://github.com/leonapivato/ai-assistant/issues/3951)).
- **Exempt what a work is shown without asking from the strength limb.** Rejected (§3): words that
  came by a link the owner marked weak would steer every later work at normal.
- **Old records kept as arrived** (ADR-0407 §11:2 as built). Rejected: the owner ruled old records
  the owner's at normal, save what arrived from an unknown sender, and a weak link's message is no
  unknown sender's.
