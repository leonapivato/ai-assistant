# 434. For the length of the build an episode's score takes in no stamp of a version its re-run replaced, and no person's stamp while its work stands at none

- Status: Partially superseded by ADR-0435 (§3:3, and §2:1 and §4:1, each in the addition alone, for as long as this decision holds: a write of a re-run episode also leaves out every stamp of its first pass's run of recall, an episode takes a run of recall in from the first write at which the work's say, as the build counts it, takes in what that run showed, and in place of §3:3, at a write at which its work stands at none the write's score is built as every write's is and holds besides, for each person the stored episode's score holds, one stamp of that person at that person's lowest sureness with the write's own privacy as viewers) and ADR-0436 (§8's confirmed reading that a narrowing under a record's one named speaker leaves that speaker among its viewers, so that a person's record narrowed to no one comes back that person alone, for the length of the build: withdrawn, a write that gives a record the meet of its score and other viewers keeping its privacy exactly that meet, by a hold of the hub's where the record's own speakers cannot carry it)
- Date: 2026-12-07
- Scope: one ruling for the episode in ADR-0417's format step (#4021), holding for the length of
  the build alone. It states its status and scope (§1); a re-run episode (§2); a work at none (§3);
  what follows, and the one case that comes back changed (§4); the cases (§5); earlier decisions
  (§6); what it leaves (§7); and whose each point is (§8).
- Authorization: the coordinator's rulings of 2026-12-07 on the format step's final review
  ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7495122718), points
  2 and 3), completed after this lane stopped on them
  ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7495364425)). The work
  is owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no milestone
  needed"). The coordinator assigned 0434. No owner sentence is quoted and none was asked: **every
  rule below is the coordinator's ruling, and every wording this decision's own** (§8).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code. It decides what an episode's stored score takes in, so it takes the adversarial and the
  architecture review.
- **Partially supersedes** ADR-0417 (§4:13 and the law §4's closing paragraph names for it, and
  §6's table, the `EpisodicMemory` row's *What goes into it* cell, in *Its parts' scores*, each for
  an episode), for the length of this decision, as §4 and §6 record.
- Partially superseded: 2026-12-07 by [ADR-0435](0435-a-re-run-episode-leaves-out-its-first-passs-run-of-recall-too-and-a-write-at-none-keeps-each-stored-person-at-its-own-viewers.md) — §3:3 is replaced, and §2:1 and §4:1 are completed: a write of a re-run episode takes into its score no stamp of anything its first pass's run was shown, that pass's run of recall among it, beside the versions its re-run replaced and their referents; an episode takes a run of recall in from the first write at which the work's say, as the build counts it, takes in what that run showed; and at a write at which its work stands at none the write's score is built as every write's is, §3:1 applied, and holds besides, for each person the stored episode's score holds, one stamp of that person at that person's lowest sureness in it with the write's own privacy as viewers, the person added where ADR-0417 §4:3 forces it; no write takes a person out of an episode's score or moves its derived home toward the shared things, and what viewers a write's stamps carry is as built for every write (ADR-0435 §2, §3). §4's one case stands for say, level and home, its privacy the build's at every write. Every other clause stands. This replacement takes effect on ratification of ADR-0435. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.
- Partially superseded: 2026-12-07 by [ADR-0436](0436-for-the-length-of-the-build-a-narrowing-is-exact-by-a-hold-of-the-hubs-a-runs-score-is-its-works-say-and-level-with-its-shown-and-a-splits-new-story-keeps-its-sources-speakers.md) — §8's confirmed reading, that a narrowing under a record's one named speaker leaves that speaker among its viewers so that a person's record narrowed to no one comes back that person alone, is withdrawn, from the format step until the last lane: where a write gives a record the meet of its score and other viewers (a reply, an acceptance's change and part, a replacing task, a fold's narrowing, a split's new story), it adds, for each speaker the record's score holds, one stamp of that speaker at that speaker's lowest sureness with the handed viewers, and, where the record's privacy would then name a speaker the meet does not, one stamp of the hub, (`entity:hub`, the handed viewers with `entity:hub` added where they are named, `normal`), so that its privacy is exactly the meet (ADR-0436 §2). ADR-0417 §9's list speaks of its conversion, not of a meet a write takes. §2 to §4, as ADR-0435 completes them, and every other clause stand. This replacement takes effect on ratification of ADR-0436. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; prior supersessions and the ratified body below are preserved.

## Context

These merged texts meet on a write of a work's episode:

- ADR-0417 §4:13: "A combined CUB's score holds every stamp of each of its parts' scores", and §6's
  `EpisodicMemory` row takes "Its parts' scores and the hub's stamp". Until the last lane an
  episode's say, level and home are derived from that score (ADR-0417 §9:2, §9's derivations).
- ADR-0404 §2:1 has a re-run episode take its second pass's say and level: "nothing its first pass's
  run was shown is met into any write of it". ADR-0395 §5:6 has every other write of an episode
  take its work's say and level, "met with what it already carries", so that it "never rises".
- ADR-0417 §14's third item has the format step change nothing in what the hub does, and §9's note
  has an entity read as a stranger, "which lowers and never raises what a built check allows". Both
  are unmarked and bind nothing (ADR-0089 §3); they are what the format step was scoped as.

As built, `ActivationState.episode_said` in `orchestration/activation_state.py` gives every write
of an episode its work's say and level (`said_now`) folded with what earlier writes held, and for a
re-run episode leaves the first pass's out (ADR-0404 §2:1). `_scored` in
`orchestration/activation_writer.py` meets the episode's placement with `first_pass_mark`, the mark
the first pass held when its re-run was found owed (ADR-0404 §4:2). A tap's outcome's input carries
`tap_said` in `orchestration/approvals.py`: its tapper's voice taken together with its request's, a
tapper at none adding anyone's voice and lowering no level, as ADR-0407 §5:2 folds texts ("a text
naming no person lowers no level"); its work stands at the tap's level (ADR-0402 §2:2).

On the format step's branch the episode takes every part's score in (§4:13), and its tests caught
two results. A re-run episode took in its replaced first pass's version and derived (the owner with
a stranger, weak) after a search, where ADR-0404 §2:1 and the tests hold (the owner, normal):
#3905's chain again. An episode whose work stands at none took in its input's score, the request's
owner at normal beside the tapper's Unknown, and derived (the owner with a stranger, normal) where
the build holds none, so a later work reading it is lowered less.

**Words** are ADR-0417's and ADR-0431's: the format step, the last lane, the build, a derived
value, a consumer lane (ADR-0417 §14's fourth item). A **re-run episode** is ADR-0404 §2:1's. A
work **stands at none** at a write where the level its state holds at that write is none: the
level `said_now` reads from the fold ADR-0395 §5:1 keeps, which takes the work's sureness, its
joined inputs' and a tap's in (ADR-0402 §2:2, §3:1) and which ADR-0417 §6's note leaves built. It
is not read from a union of stamps: an activation's union holding the owner at normal beside
Unknown derives normal (ADR-0417 §9) while its work stands at none. A bare section reference, such
as §2:1, is to this decision.

## Decision

We will hold, for the length of the build, that a re-run episode takes in no stamp of a version
its re-run replaced, and that what a write of an episode adds while its work stands at none holds
no person's stamp, and that no write drops a stamp an earlier write stored.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §4 hold from the format step until a consumer lane builds ADR-0417 §4:13
> whole for the episode, and at the latest until the last lane, and decide nothing about the
> finished design.

> **Normative.** A consumer lane builds ADR-0417 §4:13 whole for the episode only once nothing
> reads an episode's derived say, level or home (ADR-0417 §9:2).

### 2. A re-run episode

> **Normative.** A write of a re-run episode takes into its score no stamp of a version of
> understanding its re-run replaced, nor of a record that version names (its referents).

> **Normative.** A replaced version keeps its own score in the processing record (ADR-0404 §3:3,
> ADR-0417 §6:2).

> **Normative.** A re-run episode's privacy stays met with the first pass's, as built (ADR-0404
> §4:2), carried as viewers on stamps of speakers its score already holds, so it adds no speaker.

> **Normative.** Every other write of a work's episode is ADR-0404 §2:2's, as built.

### 3. A work at none

> **Normative.** At a write at which its work stands at none, the level its state holds at that
> write being none as the fold ADR-0395 §5:1 keeps it and never as a level derived from a union of
> stamps, what the write adds from the episode's parts holds every person's stamp as Unknown at that
> stamp's viewers (ADR-0417 §2:3, "A built person at `none` is held as Unknown").

> **Normative.** A work that is the hub's alone, whose state holds `LOWERS_NOTHING`, does not stand
> at none, and its episode takes its parts in whole.

> **Normative.** No write of an episode drops or re-holds a stamp an earlier write of it stored, and
> none moves its derived home toward the shared things (ADR-0417 §4:5, ADR-0414 §5:8, ADR-0431
> §2:4).

Holding a stamp as Unknown at the same viewers changes no viewers, so the parts' privacy still
narrows the episode (ADR-0417 §4:9). A person at none is anyone (ADR-0407 §2:2), and ADR-0417 §9
already lists "a person at `none` (it comes back a stranger)" among the built values that do not
come back unchanged.

### 4. What follows

> **Normative.** For as long as §2 and §3 hold, ADR-0417 §4:13 and §6's `EpisodicMemory` row give
> way, for an episode, in the stamps §2:1 leaves out and in the person's stamps §3:1 holds as
> Unknown, and in nothing else.

Every other stamp of every part is in the episode's score, and each part keeps its own score whole
(ADR-0417 §4:12, §6:2). An episode's derived say, level and home stay its work's, no write raises a
level, and no write moves a derived home but ADR-0431 §2:3's, which stands for a work not at none.

**What changes against the build.** A re-run episode: nothing. It derives its second pass's say
and level, as `episode_said` gives them, and its privacy is met with `first_pass_mark`, as `_scored`
meets it. A work at none from its start: its episode derives a stranger at none where the build
holds its people at none. That loss is ADR-0417 §9's, not this decision's: its list names "a person
at `none` (it comes back a stranger)", and the format step's conversion gives every record of such
a work the same. Shown to a later work, a block holding anyone's voice alone lowers no level
(ADR-0407 §5:2; `folded` in `orchestration/said.py`), where the build's, naming its people at none,
lowers that work to none. This decision adds nothing to that loss. It keeps the episode from
deriving a person at normal on top of it.

**The one case that comes back changed.** An episode whose work fell to none after a write that
stored a person's stamp derives that person with a stranger, at that person's lowest sureness, where
the build holds none. Every episode is first written when its work is admitted (ADR-0286 §2:1), so
this is what a join at none leaves (a tap at none taken in, ADR-0402 §3:1; or an input whose
identified sender stands at none, `joined` in `orchestration/work_facts.py`) wherever the episode's
earlier writes stored a person's stamp. It follows from three merged rules: a stamp holds no none
(ADR-0417 §4:2), a score only gains stamps (ADR-0417 §4:5, ADR-0431 §2's note), and no write moves
an episode toward the shared things (ADR-0431 §2:4). What stays: its say still holds the stranger,
nothing it held is dropped, and its home and privacy are the build's.

What either costs a later reader, exactly as `orchestration/say_check.py` has it, for a later work
carrying the owner's authority whose say and level take the episode's in. As built its level of
context falls to none, so its run for the owner reads Unknown's row (`_voice` in
`orchestration/permission_check.py` reads a person at none as Unknown), as its run for the stranger
does. Here the episode names the owner at normal, or no person, so the work's level stays as its
other steps leave it: its run for the owner reads the owner's row at that level, and the stranger
in its say still runs, not carried, on Unknown's row. A call Unknown's row
allows is allowed in both. A call Unknown's row does not allow, and the owner's row allows at that
level, is not done (Unknown having no row) or a first card on the level as built, and a first card
on another, asking the owner, here (`runs_for`, `_joined`). No call is allowed without a yes that
the build refused, but a refusal becomes a card: a lowering lost for a later reader. A work that
carries no person's authority is checked as anyone alone in both (ADR-0406 §4:1). On the voices'
ground, the say limb answers in both, since both hold a stranger; the level limb answers only as
built (`TakenCut.below_on` in `orchestration/cut.py`).

**Why it is safe for the build.** `main` is not deployed in it (ADR-0417 §9:5). §2 and §3 change no
viewers, so no record is read by anyone the build keeps it from; §2 leaves out what ADR-0404 §2:1
already keeps out, and §3:1 only lowers. The one case of §4 is the residue of a lowering three
merged rules keep the stamps from expressing, named so that its test asserts it.

### 5. The cases

| Case | ADR-0417 §4:13 read alone | During the build, by this decision | By |
| --- | --- | --- | --- |
| A re-run after a search | (the owner with a stranger, weak) | (the owner, normal), its privacy met with the first pass's, as built | §2:1, §2:3 |
| A tap at none, its own work | (the owner with a stranger, normal) | (a stranger, none): none, as built | §3:1 |
| A stranger's work that read a record of the owner's | (the owner with a stranger, normal), home the owner's domain | (a stranger, none), home the shared things | §3:1 |
| A work a tap at none joined after a write of its episode stored the owner's stamp | (the owner with a stranger, normal) | (the owner with a stranger, normal), home and privacy as built, nothing dropped: comes back changed, the build holding none | §3:3, §4 |
| A work a tap at none joined before any write of its episode stored a person's stamp | (the owner with a stranger, normal) | (a stranger, none): none, as built | §3:1 |

The third row reads ADR-0431 §2's example paragraph, which has a stranger's episode be "the shared
things until the work is shown something the owner said, and then the owner's": during the build a
stranger's episode stays in the shared things when its work is shown something the owner said.
ADR-0431 §2:3 is conditional and stands for a work not at none.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on ADR-0417's status line and in a
> dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0417 §4:13, the law §4's closing paragraph names for it, and §6's `EpisodicMemory` row, *Its parts' scores* | Give way for an episode, for the length of this decision | §4:1 |
| ADR-0417 §2:3, §4:2, §4:5, §4:9, §4:12, §6:2, §9:2, §9:5 and §9's list | Applied | §2, §3, §4 |
| ADR-0404 §2:1, §2:2, §3:3, §4:2 | Applied, as built | §2 |
| ADR-0395 §5:6 | Stands: an episode carries its work's say and level | §4 |
| ADR-0402 §2:2, §3:1; ADR-0407 §2:2, §5:2; ADR-0406 §4:1 | Read | §3, §4 |
| ADR-0414 §5:8 | Applied: no stored voice is taken out | §3:3 |
| ADR-0431 §2:3, §2:4, §2's note; its example paragraph | §2:3 and §2:4 stand whole; the example is read in §5 | §3:3, §5 |
| ADR-0420 §7's closing note on #3906 | Stands, as what the consumer lanes deliver | §7 |

ADR-0417 takes the record because a reader holding it alone would put a replaced version's stamps,
and a person's stamp a work at none takes in, into the episode's score during the build. Every
other row is a reading or an application, and no marked clause of those decisions becomes false
(ADR-0082 §1): ADR-0404 §2:1 already keeps the first pass out; ADR-0431 §2:3 only names a move,
under a condition §3 does not meet for a work at none, and its example paragraph is unmarked
(ADR-0089 §3); ADR-0420 §7's note is unmarked and speaks of the finished design.

### 7. What this decision leaves to others

- **The finished design**: an episode's score holding every part's stamps once a check reads the
  whole score (ADR-0417 §4:13, ADR-0420). Whether a re-run episode then holds its replaced first
  pass's voices, as ADR-0420 §7's note reads with ADR-0404 §2:1, is a later decision's; no merged
  clause names which, and it is parked as
  [#4059](https://github.com/leonapivato/ai-assistant/issues/4059).
- **Which consumer lane builds ADR-0417 §4:13 whole for the episode**, which no merged clause names
  beyond ADR-0417 §14's fourth item; §1:2 makes it the last lane's at the latest.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

The coordinator's rulings, 2026-12-07: §1:2 and §1:3 (how long it holds); §2:1 to §2:4 (a re-run
episode); §3:1 to §3:3 (a work at none, and no stored stamp dropped); §4:1 (the clauses give way);
the case that comes back changed (§4); and that a narrowing under a record's one named speaker
leaves that speaker among its viewers, so a person's record narrowed to no one comes back that
person alone, as ADR-0417 §9's list already says and ADR-0414 §3:1 requires (a confirmed reading,
nothing new).

**This decision's own, not a ruling:** every wording; that §2:3's privacy rides on stamps of
speakers the score already holds; the readings in §4's notes and the account of what the changed
case costs; §5's table; the record on ADR-0417 and the absence of any other (§6).

## Consequences

- The format step's episode can be finished against merged text: a re-run episode derives its
  second pass's say and level, and an episode of a work at none from its start derives none.
- An episode whose work fell to none after an earlier write derives its stored persons' lowest
  sureness, not none. A later reader of it, as of any record ADR-0417 §9 turns a person at none
  into a stranger in, is lowered less, a refusal there becoming a card asking the owner. Neither
  reaches a person's hub (ADR-0417 §9:5).
- Harder: the consumer lane that builds §4:13 whole for the episode must first end every read of
  an episode's derived say, level and home, and must have #4059 decided.
- **Revisit** if the build is deployed before its last lane, or if a second person is admitted
  (ADR-0417 §9's derivations stop holding).

## Alternatives considered

- **Take every part in whole, as the branch did.** It builds §4:13 now, but brings #3905's chain
  back and holds a work at none above none.
- **Re-hold the stored stamps as Unknown once the work falls to none.** It keeps the build's none,
  but drops a stored voice (ADR-0417 §4:5, ADR-0414 §5:8) and moves an episode toward the shared
  things (ADR-0431 §2:4): two more merged clauses for one case, while `main` is not deployed.
- **Leave an approval input's score out of the episode.** It covers the tap alone, not a stranger's
  work that read the owner's record, and drops a part's stamps the episode carries.
