# 462. A summary version is built on the version its run was shown, and what is pending is reckoned from the version a reader is given

- Status: Proposed
- Date: 2026-12-17
- Scope: which version of a story's summary a tidy-up's write is built on and scored with (§2); a
  tidy-up that would write a version its own sight does not hold (§3); how what a version was
  built on is known (§4); what is pending on a story for a reader, and what a write takes in (§5);
  the summary's checks (§6); why nothing is lost and nothing repeats (§7); what changes against
  `main` (§8); what the code lane builds (§9); earlier decisions (§10); what the rulings got wrong
  (§11); what this decision leaves (§12); and whose each point is (§13). Issue #4182 and its lane's
  draft PR #4187.
- Authorization: the coordinator's rulings of 2026-12-17, given to the lane that wrote this
  decision, which the coordinator assigned 0462, and given again on that lane's stop the same day
  (§11, §13). The work is owner-directed and under no milestone, by the owner's direction of
  2026-12-06 that the one build needs none. No owner sentence is quoted here and none was asked:
  **every rule below is the coordinator's ruling, and every wording this decision's own** (§13).
- **Contract-surface decision.** It adds one member to a wire-carried closed enumeration,
  `StorySummaryRefusalReason` (§3:1), and fixes part of the documented meaning of two `StoryStore`
  members, `write_summary` (§2, §3:1, §5:4) and `current_summary` (§5:1 to §5:3), with one change
  to the story store's stored shape (§5:5). It changes no member's signature and adds no field to
  any type. A breaking change under golden rule 5: it takes the architecture review, and nothing
  implements against it before it merges `Accepted`.
- **Partially supersedes**: ADR-0300 (§3:8, in what is pending and what a version takes in; §3:10,
  in *where the version it was built on is no longer the current one*) and ADR-0302 (§7:5, in *not
  pending at the draft's `as_of`*) (§10). It amends nothing else.

## Context

ADR-0452 §2:1 has a bound story store give back a story's current summary as the newest version
its sight holds, and §2:2 has every read of it answer a version it does not hold as one never
written. What is pending on a story is still one column per note and per activation member,
cleared by whichever version took the record in (ADR-0300 §3:8; `pending_since` in
`memory/story_store.py`). #4182 reports that a work whose sight holds an older version and not the
newest therefore reads, as no longer pending, what only the unheld version took in. #4187 mends
that read, and its lane stopped when it found what the mend does to the write.

**As read, evaluated and driven**, on `main` at `687427076` and on #4187's branch at `36f2a0402`.
*Read* means read in the code; *evaluated* means run on `core`'s functions or on a model of the
rules written for this decision, which reads no project code; *driven* means run through
`StoryTidyUp.run`, production code unedited, on the SQLite story store and the canonical fake
alike, with a scripted model. Nothing here was driven through the engine.

- **What a tidy-up writes from** (*read*). The run reads the story's current summary, its pending
  notes and its pending frozen episodes through the stores bound to its sight (`StoryTidyUp._run`),
  and its draft takes in exactly the pending notes and episodes it read (`_checked`). The draft's
  score is the score the build gives it from what the run read, taken together with the asking
  work's activation's score as it stands when the draft is written (`_summary_score`; ADR-0438
  §6:1).
- **What the store scores and clears** (*read*). `write_summary` takes in only what is pending
  store-wide at the draft's `as_of` (`_summary_writes`), and scores the version with the story's
  newest version store-wide, held or not (`_written_from`). `StoryStore.write_summary`'s
  documented meaning names "the story's current version, the one it replaces", which a bound
  store gives as the newest version its sight holds (ADR-0452 §2:1).
- **The check** (*read*). `summary_moved_on` refuses a write where any version of the story, held
  or not, is newer than the read's `as_of` (`_draft_refusal`): a revision check ADR-0383 §7:11 lets
  a write make over every record. Planning is told only that the tidy-up wrote nothing and the
  result's name (`StoryCalls._tidy`).
- **Case one** (*driven*). A story has a version of anyone and a newer one of the owner alone. The
  newer version took in a note and an episode of anyone, and a note of the owner's alone. An owner's
  work whose `covers` bound is anyone holds the older version.
  - On `main` it reads that version with nothing pending, and its tidy-up writes nothing.
  - With #4187's read alone, it reads the anyone note and episode as pending. Every tidy-up it asks
    for writes a version that takes in nothing and is scored at the owner alone, which the work
    never holds.
  - The owner's current summary becomes that run's text, written without the owner's note, and
    that note is then pending for no one.
- **Case two** (*driven*). The same story on `main`, with one more note of anyone pending. The
  work's tidy-up writes once, scored at the owner alone, and supersedes the owner's version for the
  owner without the owner's note. The work then reads its older version with nothing pending.
- **Case three** (*driven*). A work's sight carries a `covers` bound naming the owner and a provider
  entity, and its tidy-up runs on a story and a note.
  - The story and the note are at anyone, and the work's activation's score was converted at the
    owner alone (ADR-0449 §8's second source). Or the story and the note are at the work's own
    privacy, and `converted_score` reads them through a placement whose reach names persons
    alone.
  - Either way the version it writes is at the owner alone. Its own sight does not hold that
    version, though no version before it exists to score it narrower.
- **The sight** (*read*, `core`). A `person`, `entity`, `anyone` or `covers` bound sees a record by
  its privacy alone (`SightBound.sees_privacy`, `viewers_cover`; ADR-0420 §6:7). A version has no
  maker (ADR-0383 §7:4). The set of privacies each such bound sees is closed upward: whatever sees a
  privacy sees every wider one. It is also closed under the meet `privacy_of` takes of a union of
  scores. Export's one-domain bound tests a version by its story's derived home (ADR-0456 §2:1),
  which every version of one story shares, and export writes no version.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will build a tidy-up's version on the version its run was shown, and score it with that
version and never with a newer one its sight does not hold. A tidy-up writes no version its own
sight would not hold, so a work always holds what it writes, and what a version was built on then
follows from the stored scores alone. What is pending for a reader is reckoned from the summary
that reader is given and the versions it was built on, and a write takes in what was pending for
its own reader. The summary's checks stay as built.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §6 are the finished design's own, not the build's: each holds from the
> merge of the code lane §9 names until a decision provides otherwise.

### 2. What a version is built on

> **Normative.** A version a tidy-up writes is **built on** the version its run was shown as the
> story's current summary: the newest version of that story its sight held at the read the draft's
> `as_of` names, or none.

> **Normative.** A bound `StoryStore.write_summary` scores the version it writes with the draft's
> score taken together with the version it is built on, each note it takes in, and each summary
> version the draft names as read. It is never scored with a version its sight does not hold
> (ADR-0417 §6's `StorySummaryVersion` row, *everything its writer read*; ADR-0452 §2:2).

**Why it follows.** ADR-0417 §6's row gives a version the score of everything its writer read.
The run did not read a version its sight does not hold: for that sight it is one never written.
`write_summary`'s documented meaning already names "the story's current version, the one it
replaces", which ADR-0452 §2:1 gives a bound store as the newest it holds. `_written_from` reads
the newest version store-wide, which §2:2 corrects; nothing else moves.

**Nothing of a version not held is in the text** (*read*). Every read a run makes is through the
stores bound to its sight (`StoryTidyUp._bound`, ADR-0383 §7:7). That covers the summary, the
pending notes and episodes, the other stories' first lines (each through its own story's newest
held version) and the recorded decisions. A decision the run is shown is a log line, held with its
story; where its flag was raised by a version the sight does not hold, that is ADR-0452 §6:1's
case, which must be ruled before any deploy and which nothing here changes. So leaving such a
version's score out shows no one anything it did not already hold.

**A sight holding a version holds every version it was built on.** A version's score holds its
parent's, so its privacy is never wider than its parent's (ADR-0417 §4:9's law). Every bound sees
an upward-closed set of privacies. So any sight holding the child holds the parent, and by
induction the whole line, under each kind of bound a work, an owner's act or an export makes: a
`person`, an `entity`, an `anyone` bound (an unidentified sender's), a `covers` bound, and export's
one-domain bound by its story's home. Widening and vouching name no summary version (ADR-0420
§11:2), and a widening changes no record built from the one it widens (ADR-0420 §11:3), so
neither can break this. A widened note becomes held by sights that do not hold the version that took it in, and for
them it is pending (§5:1). A vouch is a new note, pending afresh.

### 3. A tidy-up writes no version its own sight would not hold

> **Normative.** A bound `StoryStore.write_summary` refuses a write whose version, scored as §2:2
> has it, its sight does not see by its stamps, read with no maker. The refusal is a new member of
> `StorySummaryRefusalReason`, `out_of_sight`, naming the story written. The check is made after
> every refusal the store makes today, and a refused write writes nothing. An unbound store never
> refuses so.

> **Normative.** A tidy-up does not start where the score its draft would carry is one its run's
> sight does not see: the score the build gives the draft from what the run read, taken together
> with the asking work's activation's score as it stands when the run judges it. It makes no
> completion, writes nothing, and answers a new `TidyUpResult` member, `out_of_sight`. A run whose
> write the store refuses `out_of_sight` answers the same.

> **Normative.** Planning is told of an `out_of_sight` run as of every result its call does not
> count done: that the tidy-up wrote nothing, with the result's name, and nothing else.

> **Normative.** What such a run read stays pending, for its own sight and for every other sight
> that holds it, until a tidy-up whose version its reader holds takes it in (§5).

**Why §3:1 sits at the store, and §3:2 in the run.** `StoryTidyUp` is the one caller of
`write_summary` in `src` (*read*). The rule is stated once at the store all the same, so that §2,
§4 and §7 hold of every version a bound store writes, whoever hands it the draft. The run's check
is the early answer, made before a completion is spent. Its activation's score can narrow while
the completion is out, so the run's check is not final, and the store's is. The version's other
parts are held: the version it is built on by §2:1, each note it takes in by ADR-0452 §2:3, and
each version it names as read by ADR-0452 §2:5. Each bound's set of privacies is closed under the
meet, so the version is held exactly where the draft's score is, and the run's check and the
store's agree but for that narrowing.

**It tells only of the work's own write.** The run's check reads what the run read and its own
activation's score. The store's check reads those and records its sight holds, scored under §2:2
and never with a version its sight does not hold. Under `_written_from` as built, a refusal would
have turned on an unheld newer version's score and told of it. §2:2 is what keeps it to the work's
own write.

**Why it is needed.** Without §3, case three's work writes a version it never holds. Under §5 what
it read then stays pending for it, and every tidy-up it asks for writes another version, taking the
same records in again. *Evaluated* on the model: with such a work among the readers, 1374 of 5000
random trials never end. ADR-0452 §4:1 is the precedent: a request or a task its writer's bounds
would not see is not written there.

**The routes known today; this list is not exhaustive.** Each is a work whose draft's score is
narrower than what its own sight sees:

- **ADR-0449 §8's second source.** A default-chat work with providers whose activation's score a
  converted block has narrowed to the owner alone. Driven as case three.
- **A placement that drops an entity.** A story or note at privacy naming an entity, whose
  conversion names persons alone (ADR-0449 §8's sixth source). Driven as case three.
- **ADR-0448 §3:1's fault.** A work whose privacy is no one after a block whose reading is missing.
  Read.
- **The owner's forward** on a line whose place's starting viewers leave the owner out, where the
  work's writes take in that stamp (ADR-0452 §4's table). Read.

### 4. What a version was built on is known from the stored scores

> **Normative.** The version a version was built on is the newest earlier version of its story
> whose privacy covers its own, or none where no earlier version's does. No field records it, and
> every reader of it derives it so.

> **Normative.** A version the story store holds from before the code lane §9 names is read by
> §4:1 as every other is, and so as built on the version before it. Nothing is upgraded, and no
> label or `PROTOCOL_VERSION` moves for it.

**Why it is exact.** Let a version V be written through a store bound to a sight S, built on P, the
newest version S held at the read.

- V's score holds P's, so P's privacy covers V's.
- S sees V's privacy (§3:1) and sees upward, so S holds every earlier version whose privacy covers
  V's.
- A version newer than P that covered V's privacy would therefore be one S held, newer than the
  newest S held, unless it was written after the read. `summary_moved_on` refuses exactly that
  case (§6:1).

So P is the newest earlier version whose privacy covers V's. An unbound writer holds every version
and builds on the newest, which covers its version's privacy.

Every version `main` and every earlier build wrote took the score of the newest version before it
(*read*, `_written_from`), so §4:1 derives the version before it. Before PI-a a story's versions
were held with the story, and that is the version its run was shown. A store written between PI-a
and the code lane may hold a version whose text was built on an older held version. §4:2 reads it
as built on the one before it, as its score says. Such a store was opened by no deploy: PI-a's
change (`f82b272ef`) is no ancestor of the live hub's build (*read*).

*Evaluated* on the model, 5000 random trials each, with new notes arriving:

| Trial | Versions whose derived parent differs from the recorded one |
| --- | --- |
| With §3 | 0 |
| Without §3 | 66,416 |

A recorded field would be exact where §3 is not, but it would leave case three's loop as it is.

### 5. What is pending for a reader, and what a write takes in

> **Normative.** A note or an activation member a reader's store holds is **pending** for that
> reader until a version took it in during its present stay on the story. That version must be the
> current summary the reader's sight gives (ADR-0452 §2:1), or a version that one was built on,
> directly or through others (§4:1).

> **Normative.** A record's present stay on a story begins when it came to that story. That is a
> note's writing or a member's link, or a merge, a split or a move that carried it there. A record
> that comes to a story again is pending there afresh, whatever a version took in on an earlier
> stay or on another story. A story that absorbs another reckons pending from its own versions
> alone, and the absorbed story's versions take nothing in for it.

> **Normative.** §5:1 is one rule for every reader. An unbound store's current summary is the
> story's newest version, so what is pending store-wide is reckoned from that version's line.

> **Normative.** A summary write takes in each note and episode its draft names that was pending,
> at the draft's `as_of`, for the sight of the store it is written through. That holds whatever a
> version on another line had already taken in. A name that was not pending for that sight is
> passed over and not recorded as taken in.

> **Normative.** The story store keeps, for each note and each activation member, where its present
> stay began, and a take-in does not clear it. The store's label advances, with ADR-0326 §4:1's
> upgrade and §4:2's test, and `scripts/upgrade_stores.py` carries the shape it replaces.
>
> - A record pending at the upgrade keeps the start its column holds.
> - A record a version had taken in is given a start before the newest version of its story that
>   names it, and after every other version of that story that names it.

**Why the upgrade's start is exact** (*read*). On `main` a record is named by a version only while
it is pending on that version's story, and a take-in clears it. So no two versions of one story
name one stay. A record coming to a story draws a new value from the store's one counter
(`_add`, `_carry_notes`), so a stay begins strictly after every version that named an earlier one.
The newest version naming a taken-in record therefore took in its present stay, and one below that
version's number lies after every earlier naming version.

**Merges** (*read*, `_merge_writes`):

- A merge carries the absorbed story's notes to the target, each pending there from the carry.
- It adds to the target each activation member the target did not hold, pending from the add.
- It leaves each member the target already held as it stood there.
- The absorbed story keeps its versions under its own id. §4:1 walks the target's versions alone,
  so what the absorbed story's versions took in is pending on the target until a version of the
  target takes it in. That is ADR-0300 §3:8's last sentence, unchanged.

**What differs from #4187's rule.** #4187 counts a record as taken in where any version its sight
holds took in its present stay. §5:1 counts only the version the reader is given and the versions
it was built on. The two differ exactly where a reader holds a version that a later one, built
beside it, superseded for that reader: the owner's version in case one.

### 6. The checks

> **Normative.** `summary_moved_on` and every other revision check of a summary write stay as built,
> read over every version (ADR-0383 §7:11). A write is refused where a version of its story, held or
> not by its sight, has been written since the read its draft was built on.

> **Normative.** Such a refusal is answered to planning as §3:3 answers every result its call does
> not count done. It names no version and counts none, and it is no exception to ADR-0420 §6:6.

**What it tells a work of a version it does not hold** (*read*). Planning is told "the tidy-up
wrote nothing: store_refused" (`StoryCalls._tidy`). That names nothing, counts nothing and labels
nothing, which is what ADR-0420 §6:6 asks of what a read shows. A work refused so, which then reads
the same summary as before, can infer that a version it does not hold was written while its run
was out. `main` tells the same work the same, and ADR-0452 §2's note reads the check so.
ADR-0452 §4:6 needed a record because those answers carry a waiting request's time and a count of
tasks. This answer carries neither, so this decision adds no exception to ADR-0420 §6:6.

**ADR-0300 §3:10's phrase.** ADR-0300 §3:10 refuses a write "where the version it was built on is no
longer the current one". Under §2:1 the version a bound write is built on is the newest its sight
holds. Read over every version as ADR-0383 §7:11 reads a revision check, the phrase would refuse
every write by a sight that does not hold the newest version: the refusal weighed and not taken
below. §6:1 states the check as built, and §10 records the phrase superseded.

### 7. Nothing is lost, and nothing repeats

The facts below follow from §2 to §5. Each case was *evaluated* on the model and is not driven: §2
to §5 are not built.

- **(a)** A reader R's write W is built on R's current summary. It takes in every record R held at
  the read that its line had not taken in, and R holds W (§3). So, with nothing new, nothing is
  pending for R afterwards.
- **(b)** A reader holding W holds W's whole line (§2's note), and what that line took in includes
  every record R held.

**One reader** that wrote last has nothing pending until a version newer than its own, which its
sight holds, becomes its current summary. With nothing new, its next tidy-up answers
`nothing_to_read`.

**Two readers, A and B, with nothing new arriving.** A writes W.

- **B does not hold W.** B's current summary and its pending are unchanged, so B writes only what
  was already pending for it, and then nothing.
- **B holds W, and nothing is pending for B against W.** B writes nothing.
- **B holds W, and something is pending for B against W.** By (b) that is a record B holds and A
  does not: what B's superseded line had taken in, the owner's note in case one. B's next tidy-up
  writes W′ on W, whose line takes in everything A and B hold. Then A writes nothing either way:
  - if A holds W′, nothing is pending for A against it;
  - if A does not, A's current summary is still W, and nothing is pending for A against W.

So, from any state, two readers make at most three writes in all. Each writes once for what was
pending for it, and one of them writes once more after the other's write supersedes its own. No
alternation goes on.

**What each costs.** A reader whose current summary a wider version supersedes, without what its
own line had taken in, spends one more tidy-up, with its one completion, and one more version.
*Evaluated* on 20,000 random trials over seven kinds of sight, every trial ended: two readers made
at most 3 writes, and seven made at most 27.

**Nothing is lost.** For every reader, every record it holds is either taken in by its current
summary's line or pending for it (§5:1), and its next tidy-up takes in what is pending (§5:4). In
case one, the owner's note becomes pending for the owner again, and the owner's next tidy-up takes
it in.

### 8. What changes against `main`

| Row | Case | `main` | From the code lane | How established |
| --- | --- | --- | --- | --- |
| P1 | A work whose sight holds an older version and not the newest, nothing else pending (case one) | Reads the older version with nothing pending; its tidy-up writes nothing | Reads the older version with what only the newer one took in as pending. Its tidy-up writes once, built on and scored with the older version, which the work holds. The owner's current summary becomes that version, and what only the owner's had taken in is pending for the owner until the owner's next tidy-up | `main` driven; from the code lane evaluated |
| P2 | The same with one more note pending store-wide (case two) | Its tidy-up writes once at the owner alone. The owner's summary loses the owner's note, which is pending for no one, and the work reads its older version with nothing pending | As P1: the version is at the work's privacy, and the owner's note is pending for the owner | `main` driven; from the code lane evaluated |
| P3 | A tidy-up whose draft's score its run's sight does not see (§3's routes) | Written at the narrower privacy, not held by the work, clearing what it took in store-wide | Not written: `out_of_sight`, no completion. What it read stays pending for every sight holding it | `main` driven; §3 not built |
| P4 | A matter's view, its count of changes and the links stage's newest pending notes, for a reader whose current summary was superseded without what its own line took in | Not pending, as taken in | Pending again, counted and shown, until its next tidy-up | Read; evaluated |
| P5 | A store read unbound | Pending as the column stands | Reckoned from the newest version's line (§5:3); the same wherever no version was written beside another | Read |
| P6 | `summary_moved_on`, a merge, a split, a move, an export, the flags, a note's `outside` mark, the kept summaries (ADR-0347) | As built | Unchanged: pending afresh on a carry; an export carries no pending and gains no field; the version a kept summary is read by is unchanged | Read |

**Row P3 is ADR-0449 §8's.** That table lists "A tidy-up's summary" among the sources scored at a
people set, and §8:4's test names "the summary a tidy-up it asked for wrote for a story". On `main`,
§8:1's outcome for that record is that it is written and not shown. From the code lane, such a
tidy-up writes nothing. This holds until §8:4's outcome ends for that record. Once the draft of a
default-chat work with providers is no longer scored at a people set, its score covers the work's
`covers` bound, and §3 no longer bites there. The fault route ends as ADR-0448 §3:5 ends §3:1. The
forward route has no merged ending.

No word of ADR-0449 §8:1, §8:3 or §8:4 becomes false:

- §8:1 says a record such a work wrote is not shown, and none is written.
- §8:3's tests pin §8:1's outcome as it stands.
- §8:4 names the test that ends it, which the summary passes once §3 no longer bites there.

So this decision records nothing on ADR-0449.

**PI-b3b's pin.** PR #4175's `test_row_u1_the_story_it_started_its_note_and_its_tidy_ups_summary`
(in `tests/orchestration/test_the_swap_default_chat_records.py`, *read* at `9e4b4054f`) writes "the
earlier tidy-up's summary" at the owner alone through the unbound store, as a stand-in for the
earlier default-chat work's tidy-up. Once the code lane merges first, no such tidy-up writes that
version. The case must then:

- drive the earlier work's tidy-up through `StoryTidyUp.run`, under that work's sight with its
  activation's score converted at the owner alone;
- assert that it answers `out_of_sight`, makes no completion and writes no version;
- assert that the later work's views, from either place, show no summary of the earlier work's.

The notes beside it stay as they are, and the case stays marked as holding until ADR-0449 §8:4's
test passes. Row X3's case in the same file hands its run no activation's score, and its draft is
at anyone, so it stands as written.

### 9. What the code lane builds

> **Normative.** The lane that closes #4182, PIx resuming draft PR #4187, builds §2 to §6 as one
> contract triad with its primary production implementation (ADR-0137 §2:1). It covers:
>
> - `StoryStore`'s documented meaning, its conformance suite and the canonical fake;
> - the SQLite story store, its upgrade, and the new `StorySummaryRefusalReason` member;
> - the consequences that member forces: `PROTOCOL_VERSION` (ADR-0124 §9:2) and the owner's
>   rendering of a summary refusal in `interfaces/story_inspection.py`.
>
> §3:2's early answer and §3:3 are the run's, in `orchestration/story_tidy_up.py`. They go in the
> same change only where the coordinator sanctions the second subsystem. Otherwise they land in an
> orchestration change that follows, and until it does such a run makes its completion and is
> answered `store_refused`.

> **Normative.** PI-b3b, PR #4175, does not merge before that lane.

ADR-0461's draft §1:4 orders PI-b3b after the change that closes #4182; it is a draft, and
nothing here rests on it.

**By condition, with the test each owes, on both stores through the conformance suite unless
named:**

1. **§2:2.** A store bound to case one's asking sight writes a version scored with the version it
   holds. The version holds no stamp of the newer one, and the same sight gives it back.
2. **§3:1.** A draft at the owner alone, through a store bound to a sight whose `covers` bound names
   the owner and an entity, is refused `out_of_sight`: nothing is written and nothing is taken in.
   The same draft through the unbound store is written.
3. **§3:2 and §3:3**, in `tests/orchestration/`. Case three, both variants, through
   `StoryTidyUp.run`: the run answers `out_of_sight`, its scripted model is never called, and no
   version is written. A store refusal `out_of_sight` is answered the same. Planning's call is told
   "the tidy-up wrote nothing: out_of_sight" and is not done.
4. **§4:1.** On a log written through stores bound to several sights under §2 and §3, each
   version's derived parent is the version its run was shown, and a version from before the lane
   derives the version before it.
5. **§5:1 to §5:3**, case one and case two:
   - the asking sight reads the older version with what only the newer took in as pending;
   - after its tidy-up, the owner's sight reads the owner's note as pending;
   - after the owner's tidy-up, nothing is pending for either sight;
   - a note moved out and back is pending afresh though an earlier version named it;
   - a merged-in note, and a member the target did not hold, are pending on the target;
   - an unbound read reckons from the newest version's line.
6. **§5:4.** Case one's version takes in the anyone note and episode, though the owner's version had
   taken them in.
7. **§5:5.** ADR-0326 §4:2's test over a file the previous release wrote: every record is pending
   exactly where it was, and every later take-in behaves as in 5.
8. **§7**, through the engine's story reads (`StoryReads`), in `tests/orchestration/`. Case one and
   case two each converge: once each reader has tidied, each matter's view shows nothing pending and
   a count of changes of none, and a second tidy-up of each answers `nothing_to_read`.

### 10. Relationship to earlier decisions

| Earlier decision | What changes | By |
| --- | --- | --- |
| ADR-0300 | §3:8, in what is pending and what a version takes in, partially superseded: a record is pending for a reader until the current summary that reader's sight gives, or a version that one was built on, took it in during its present stay, and a version takes in what was pending for its own reader among what its run read | §5:1 to §5:4 |
| ADR-0300 | §3:10, in *where the version it was built on is no longer the current one*, partially superseded: where a version of that story, held or not by the writer's sight, has been written since the read it was built on | §6:1 |
| ADR-0302 | §7:5, in *not pending at the draft's `as_of`*, partially superseded: not pending, at the draft's `as_of`, for the sight of the store it is written through | §5:4 |

Every clause the middle column does not name stands. Each record is a reciprocal header record
under ADR-0070 and ADR-0082, and no status line's parentheses carry a decision's number. Read and
not changed:

- **ADR-0303 §4:4** points at ADR-0300 §3:10.
- **ADR-0303 §5:8 and ADR-0300 §5:4.** A run that does not start under §3:2 makes no completion,
  as ADR-0303 §5:8's run does not, and ADR-0300 §5:4's one completion is a started run's.
- **ADR-0417 §6's row** is what §2:2 reads.
- **ADR-0438 §6:1 and ADR-0416 §4:5** say what a written summary carries, and §3 writes none they
  speak of.
- **ADR-0452 §2:1's** *its pending notes are those it holds* holds with pending read by §5:1. Its
  note on `_written_from` describes PI-a's head as read.
- **ADR-0347** keeps every summary, and its §4:2's read is of a bound store's newest held version
  at or below a position.
- **ADR-0449 §8** is read as §8 has it.

### 11. What the rulings got wrong

The coordinator's ruling S1 said that building a version on the version its run was shown means
"a work holds what it wrote". Driven, that did not hold on its own: a work whose own draft's score
its sight does not see writes a version it never holds, whatever that version is built on (case
three). §3, a ruling of its own, makes it hold. With §3, what a version was built on needs no field
(§4). The lane stopped on this before any rule was recorded, and the coordinator ruled §3 the same
day.

### 12. What this decision leaves

- **ADR-0452 §6:1's set-aside**, under which a held story's log lines may name a flag a version
  not held raised, stays as ADR-0452 has it, to be ruled before any deploy.
- **What a tidy-up's summary carries once the build stops scoring it** from what the run read, at a
  people set, stays with ADR-0449 §8's sources and ADR-0438 §1:2. §3 then bites only where a
  draft's own score is narrower than its sight.
- **What ADR-0461's draft says of pending** is that draft's.
- **Whether §3:2 and §3:3 travel with the triad** or follow it is the coordinator's (§9:1).

### 13. Whose each point is

**Every rule here is the coordinator's ruling, every wording this decision's own; no owner sentence
is quoted and none was asked.**

| Rulings | Where recorded |
| --- | --- |
| S1, a version built on and scored with the version its run was shown | §2 |
| R1, a tidy-up writes no version its own sight would not hold, at the store and in the run, with the outcome's name left to the lane | §3 |
| No field for what a version was built on | §4 |
| S2 and S3, with the stored-shape change, its label and its upgrade accepted as the least that is exact | §5 |
| S5 | §6 |
| S4 | §7 |
| S1 to S4 and R1 as the finished design's own | §1:2 |
| The records on ADR-0300 §3:8 and §3:10 and on ADR-0302 §7:5 | §10 |

## Consequences

**What gets easier.**

- A work whose sight holds an older version reads what is pending against the summary it is given,
  and its tidy-up converges: it holds what it writes.
- No reader's summary silently loses what its own line had taken in. A record is either in its line
  or pending for it.
- What a version was built on costs no field and no wire change.

**What gets harder, and what this leaves.**

- **A tidy-up in a default chat with providers** writes nothing once a converted block has narrowed
  its work's activation, where `main` wrote a version at the owner alone (row P3). What it read
  waits for a reader whose own write it is, the owner's work in a sensitive chat for one, until
  ADR-0449 §8's outcome ends for the summary.
- **A superseded reader pays once.** A reader whose summary a wider version supersedes spends one
  more tidy-up and one more version (§7).
- **Pending is no longer one column.** A read of what is pending walks the reader's line of
  versions. The store keeps where each stay began, at a new label, with an upgrade.

## Alternatives considered

- **Refuse the write where the story's newest version is one the sight does not hold.** This is the
  literal reading of ADR-0300 §3:10 over every version. A refusal would tell the work that a version
  it does not hold exists, or, answered as nothing to read, would leave it changes it can never
  clear. Not taken.
- **#4187's read alone.** Driven: every tidy-up the work asks for writes another version that takes
  nothing in, and the owner's note is then pending for no one (case one). Not taken.
- **Route 1 of #4187's lane without S2.** A bound write takes in what is pending for its sight and
  is scored with the newest version it holds. The work converges, but where the owner's version is
  superseded, the owner's note stays pending for no one, as case two shows on `main`. Not taken.
- **Record what a version was built on as a field.** Exact without §3, at the cost of a `core`
  field, an upgrade and a protocol step, and it leaves case three's loop. Not taken once §3 makes
  the field derivable.
- **Leave it as a listed exception before any deploy.** It would keep cases one to three as the
  hub's behaviour for the length of the build, a loop and a loss among them. Not taken.
