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
  decision, which the coordinator assigned 0462, and given again on that lane's stop and on a
  pre-review the same day (§13). The work is owner-directed and under no milestone, by the owner's
  direction of 2026-12-06 that the one build needs none. No owner sentence is quoted here and none
  was asked: **every rule below is the coordinator's ruling, and every wording this decision's
  own** (§13).
- **Contract-surface decision.** It fixes part of the documented meaning of two `StoryStore`
  members, `write_summary` (§2:2, §3:1, §5:4) and `current_summary` (§5:1 to §5:3), and changes the
  story store's stored shape (§5:5). It changes no member's signature, adds no type, field or
  enumeration member, and moves no wire frame. A breaking change under golden rule 5: it takes the
  architecture review, and nothing implements against it before it merges `Accepted`.
- **Partially supersedes**: ADR-0300 (§3:8, in what is pending and what a version takes in; §3:10,
  in *where the version it was built on is no longer the current one*), ADR-0302 (§7:5, in *not
  pending at the draft's `as_of`*) and ADR-0383 (§7:2, for a summary write, in the addition alone:
  a bound store refuses a draft its sight does not see) (§10). It amends nothing else.

## Context

ADR-0452 §2:1 has a bound story store give back a story's current summary as the newest version
its sight holds, and §2:2 has every read of it answer a version it does not hold as one never
written. What is pending on a story is still one column per note and per activation member,
cleared by whichever version took the record in (ADR-0300 §3:8; `pending_since` in
`memory/story_store.py`). #4182 reports that a work whose sight holds an older version and not the
newest therefore reads, as no longer pending, what only the unheld version took in.

*Read* means read in the code; *evaluated* means run on `core`'s functions or on a model of the
rules, which reads no project code; *driven* means run through `StoryTidyUp.run`, production code
unedited, on the SQLite story store and the canonical fake alike, with a scripted model, on `main`
at `687427076` and on #4187's branch at `36f2a0402`. Nothing was driven through the engine.

- **The tidy-up** (*read*). The run reads the story's current summary, its pending notes and its
  pending frozen episodes through the stores bound to its sight, and its draft takes in exactly
  the pending notes and episodes it read (`_checked`). The draft's score is the score the build
  gives it from what the run read, taken together with the asking work's activation's score as it
  stands when the draft is written (`_summary_score`; ADR-0438 §6:1).
- **The store** (*read*). `write_summary` takes in only what is pending store-wide at the draft's
  `as_of`, and scores the version with the story's newest version store-wide, held or not
  (`_written_from`). `summary_moved_on` refuses a write where any version of the story is newer
  than the read's `as_of`, a revision check ADR-0383 §7:11 lets a write make over every record.
  Planning is told only that the tidy-up wrote nothing, and the result's name (`StoryCalls._tidy`).
  `StoryTidyUp` is the one caller of `write_summary` in `src`.
- **Case one** (*driven*). A story has a version of anyone and a newer one of the owner alone. The
  newer took in a note and an episode of anyone, and a note of the owner's alone. An owner's work
  whose `covers` bound is anyone holds the older version.
  - On `main` it reads the older version with nothing pending, and its tidy-up writes nothing.
  - With #4187's read alone, it reads the anyone note and episode as pending, and every tidy-up it
    asks for writes a version that takes in nothing, at the owner alone, which it never holds.
  - The owner's current summary becomes that run's text, written without the owner's note, which
    is then pending for no one.
- **Case two** (*driven*). The same story on `main` with one more note of anyone pending: the work's
  tidy-up writes once, at the owner alone, and supersedes the owner's version for the owner without
  the owner's note.
- **Case three** (*driven*). A work's sight carries a `covers` bound naming the owner and a provider
  entity. Its tidy-up writes a version at the owner alone, which its own sight does not hold,
  though no version before it exists to score it narrower. That happens in two variants:
  - the story and note are at anyone, and the work's activation's score was converted at the owner
    alone;
  - the story and note are at the work's privacy, and the build's conversion names persons alone.
- **The sight** (*read*, `core`). A `person`, `entity`, `anyone` or `covers` bound sees a record by
  its privacy alone (`SightBound.sees_privacy`, `viewers_cover`; ADR-0420 §6:7), and a version has
  no maker (ADR-0383 §7:4). The privacies each such bound sees are closed upward and closed under
  the meet `privacy_of` takes of a union of scores. Export's one-domain bound tests a version by
  its story's home, which every version of one story shares (ADR-0456 §2:1).

A bare section reference, such as §2:1, is to this decision.

## Decision

We will build a tidy-up's version on the version its run was shown, and score it with that
version, never with a newer one its sight does not hold. A tidy-up writes no version its own
sight would not hold, so a work holds what it writes, and what a version was built on follows from
the stored scores alone. What is pending for a reader is reckoned from the summary that reader is
given and the versions it was built on, and a write takes in what was pending for its own reader.
The summary's checks stay as built.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §6 are the finished design's own, not the build's: each holds from the
> merge of the code lane §9 names until a decision provides otherwise.

### 2. What a version is built on

> **Normative.** A version a tidy-up writes is **built on** the version its run was shown as the
> story's current summary: the newest version of that story its sight held at the read the draft's
> `as_of` names, or none.

> **Normative.** A bound `StoryStore.write_summary` builds the version on the newest version of the
> story its own sight holds, and scores it with the draft's score taken together with that
> version's, with each note the draft names that the story holds, and with each summary version
> the draft names as read. It never scores it with a version its sight does not hold.

**Why.** ADR-0417 §6's row gives a version the score of everything its writer read, and the run did
not read a version its sight does not hold. Scored with one, as `_written_from` does today, the
version is one its writer never holds, which is case one's loop. The version the store takes is the
one the run was shown, because `summary_moved_on` refuses a write once any version has been written
since the read (§6:1). The notes are those the draft names, as built: a named note moved away and
back while the run was out is passed over under §5:4, but its words are in the text, so its score
stays. `write_summary`'s documented meaning already names "the story's current version, the one it
replaces", which a bound store gives as the newest it holds (ADR-0452 §2:1).

**Nothing of a version not held is in the text** (*read*). Every read the run makes is through
the stores bound to its sight (ADR-0383 §7:7): the summary, the pending notes and episodes, the
other stories' first lines and the recorded decisions. A decision is a log line held with its
story; where its flag was raised by a version the sight does not hold, that is ADR-0452 §6:1's
case, which must be ruled before any deploy and which nothing here changes.

**A sight holding a version holds its whole line.** A version's score holds its parent's, so its
privacy is never wider than its parent's (ADR-0417 §4:9's law). Every bound sees upward, so a sight
holding the child holds the parent, and by induction every version the child was built on, under
each kind of bound: a `person`, an `entity`, an `anyone` bound (an unidentified sender's), a
`covers` bound, and export's one-domain bound. Widening and vouching name no summary version
(ADR-0420 §11:2), and a widening changes no record built from the one it widens (ADR-0420 §11:3),
so neither breaks this.

### 3. A tidy-up writes no version its own sight would not hold

> **Normative.** A bound `StoryStore.write_summary` handed a draft whose score its sight does not
> see by its stamps, read with no maker, raises `ValueError` before any refusal and writes nothing.
> An unbound store never raises so.

> **Normative.** A tidy-up does not start where the score its draft would carry is one its run's
> sight does not see: the score the build gives the draft from what the run read, taken together
> with the asking work's activation's score as it stands then. It judges this after it would
> answer `nothing_to_read` or `outside_only` and before its completion. It makes no completion,
> writes nothing, and answers a new `TidyUpResult` member, `out_of_sight`.

> **Normative.** A run whose draft, once built, carries a score its sight does not see writes
> nothing and answers `out_of_sight`.

> **Normative.** Planning is told of an `out_of_sight` run as of every other result its call does
> not count done: that the tidy-up wrote nothing, with the result's name, and nothing else.

**Why §3:1 is a caller's error, and exact.** The version's score is the draft's taken together
with parts the store's sight holds:

- the version it is built on (§2:2);
- the notes it takes in, which ADR-0452 §2:3 refuses where not held;
- the versions it names as read, which ADR-0452 §2:5 answers as never written where not held.

Each bound's set of privacies is closed under the meet and upward. So the sight holds the version
exactly where it sees the draft's score, and the store can judge it from the draft alone, before it
reads anything.

A tidy-up never hands such a draft: its run is bound to the same `Sight` value its stores are bound
to (`StoryTidyUp._bound`, `BoundStores.stories`), a frozen value that does not move between its
check and its write. §3:3 then checks the draft's own score, fixed once `_checked` reads the
activation's score. So §3:1 is a caller's error, raised as the store already raises for a draft
naming a version its story's log does not hold (ADR-0303 §4:2). Because it stands at the store,
§2, §4 and §7 hold of every version a bound store writes, whoever hands it the draft. It needs no
refusal member: none is sent on any wire path, and none moves `PROTOCOL_VERSION`.

**Why the run checks twice.** §3:2 is the early answer, made before a completion is spent. The
asking work runs on while its tidy-up's completion is out, and its activation's score can narrow
meanwhile. The draft then takes that narrower score in, as ADR-0438 §6:1 has it, so §3:3 checks the
built draft once more.

**It tells only of the work's own write.** Both checks read what the run read and the work's own
activation's score, and the store's reads only the draft. None turns on a version the sight does
not hold; under `_written_from` as built, a refusal would have turned on one.

**Why it is needed** (*evaluated*). Without §3, case three's work writes a version it never holds.
Under §5, what it read then stays pending for it, and every tidy-up it asks for writes another
version, taking the same records in again: with such a work among the readers, 1374 of 5000
random trials never end. ADR-0452 §4:1 is the precedent: a request or a task its writer's bounds
would not see is not written.

**Why the summary does not follow ADR-0452 §4:3.** That clause reads a request's and a task's
write check against the work's bounds by requester and by sender alone, never its `covers` bound,
so that a default-chat work with providers can still write them. A summary cannot be read so. The
run reads the story through the whole sight, `covers` bound included. A version held only by the
bounds by requester and by sender is never that work's current summary, so what it took in stays
pending for the work, and case three's loop returns.

**The routes known today; this list is not exhaustive.** Each is a work whose draft's score is
narrower than its own sight:

- **ADR-0449 §8's second and sixth sources** (driven as case three). A default-chat work with
  providers whose activation a converted block has narrowed, or whose read records the conversion
  narrows.
- **ADR-0448 §3:1's fault** (read). A work at privacy no one after a block whose reading is
  missing.
- **The owner's forward** (read). On a line whose place's starting viewers leave the owner out,
  ADR-0452 §4's table.

### 4. What a version was built on is known from the stored scores

> **Normative.** The version a version was built on is the newest earlier version of its story
> whose privacy covers its own, or none where no earlier version's does. No field records it.

> **Normative.** A version the story store holds from before the code lane §9 names is read by
> §4:1 as every other is.

**Why it is exact.** Let V be written through a store bound to sight S, built on P, the newest
version S held.

- V's score holds P's, so P's privacy covers V's.
- S sees V's privacy (§3:1) and sees upward, so S holds every earlier version whose privacy covers
  V's.
- A newer one than P that covered V's privacy would be held by S, which contradicts P being the
  newest S held. The only escape is that it was written after the read, and §6:1 refuses that
  write.

An unbound writer builds on the newest version, which covers its version's privacy.

*Evaluated* on 5000 random trials each, with new notes arriving:

| Trial | Versions whose derived parent differs from the recorded one |
| --- | --- |
| With §3 | 0 |
| Without §3 | 66,416 |

A recorded field would be exact without §3, but would leave case three's loop.

**Stored versions.** Every version `main` and every earlier build wrote took the score of the
version before it (*read*, `_written_from`), so §4:1 derives the version before it. That is the
version its run was shown for every version written before PI-a, when a story's versions were held
with the story. A store written between PI-a's change (`f82b272ef`) and the code lane may hold a
version whose text was built on an older version. It keeps case two's loss after the code lane,
and that loss is accepted.

No deployed store holds such a version (*read*): neither `f82b272ef` nor the story store's format
step (`_migrate_10`, from `489ec12b5`) is an ancestor of the live hub's build, and that step drops
every story table when the one build first opens a store. So §4:2 needs no upgrade, no label and
no `PROTOCOL_VERSION` step.

### 5. What is pending for a reader, and what a write takes in

> **Normative.** A note or an activation member a reader's store holds is **pending** for that
> reader until a version took it in during its present stay on the story. That version must be the
> current summary the reader's sight gives (ADR-0452 §2:1), or a version that one was built on,
> directly or through others (§4:1).

> **Normative.** A record's present stay on a story begins when it came to that story: a note's
> writing, a member's link, or a merge, split or move that carried it there. A record that comes to
> a story again is pending there afresh. A story that absorbs another reckons pending from its own
> versions alone.

> **Normative.** An unbound store reads by §5:1 with the story's newest version as its current
> summary.

> **Normative.** A summary write takes in each note and episode its draft names that was pending,
> at the draft's `as_of`, for the sight of the store it is written through, whatever a version on
> another line had already taken in, and passes over every other name.

> **Normative.** The story store keeps where each note's and each activation member's present stay
> began in `pending_since`. A take-in no longer clears that column, and every arrival sets it. The
> store's label advances, with ADR-0326 §4:1's upgrade and §4:2's test, and
> `scripts/upgrade_stores.py` carries the shape it replaces. The upgrade fills a cleared column for
> each note and activation member:
>
> - one that no version of its story names gets the store's counter as it stands at the upgrade,
>   so that it is pending for every reader until a version takes it in;
> - every other gets one less than the number of the newest version of its story that names it.

**Why `pending_since`, and why the upgrade is exact** (*read*). Nothing else reads the column: it is
in no index, and outside the story store's own writes only `current_summary` reads it, which §5:1
to §5:3 change anyway. So leaving it uncleared changes no other read. A member's position and the
log's sequence draw from counters other than the versions', so a stay cannot be derived without it.

On `main` a version names a record only while it is pending on that version's story, and a take-in
clears the column. Every arrival draws a fresh value from the store's one counter (`_add`,
`_carry_notes`). So the newest version naming a cleared record took in its present stay. One less
than its number lies after every earlier version that named that record, since an arrival falls
between the two.

A cleared row that no version names should not occur, as `main` writes none. The upgrade fails
closed: it holds such a row pending, so it is shown and taken in again rather than lost. A story
member has no stay and is never pending.

**Merges** (*read*, `_merge_writes`). A merge carries the absorbed story's notes to the target,
each pending there from the carry. It adds each activation member the target did not hold, pending
from the add, and leaves a member the target already held as it stood. The absorbed story keeps its
versions under its own id, and §4:1 walks the target's alone. So what the absorbed story's versions
took in is pending on the target until a version of the target takes it in, which is ADR-0300
§3:8's last sentence, unchanged.

**What differs from #4187's rule.** #4187 counts a record as taken in where any version its sight
holds took in its present stay. §5:1 counts only the reader's current summary and that summary's
line. They differ exactly where a version built beside the reader's superseded it: the owner's
version in case one.

### 6. The checks

> **Normative.** `summary_moved_on` and every other revision check of a summary write stay as
> built, read over every version (ADR-0383 §7:11): a write is refused where a version of its story,
> held or not by its sight, has been written since the read its draft was built on.

**What a refusal tells a work** (*read*). Planning is told "the tidy-up wrote nothing:
store_refused": no version named, none counted, none labelled. A work refused so, which then reads
the same summary, can infer that a version it does not hold was written while its run was out.
`main` tells the same work the same, and ADR-0452 §2's note reads the check so. ADR-0452 §4:6
needed a record because those answers carry a request's time and a count of tasks. This one
carries neither, and is no exception to ADR-0420 §6:6.

**ADR-0300 §3:10's phrase.** It refuses a write "where the version it was built on is no longer
the current one". Under §2:1 that version is the newest the writer's sight holds. Read over every
version, as ADR-0383 §7:11 reads a revision check, the phrase would refuse every write by a sight
that does not hold the newest version. §6:1 states the check as built, and §10 records the phrase.

### 7. Nothing is lost, and nothing repeats

What follows is reasoned from §2 to §5 and *evaluated* on two independent models, the author's and
the pre-review's. None of it is driven, since §2 to §5 are not built. Below, "what R can take in"
means the notes R holds and the frozen episodes R's memory store gives back.

- **(a)** A reader R's write W is built on R's current summary and takes in everything R can take
  in that its line had not, and R holds W (§3). So, with nothing new, nothing R can take in is
  pending for R afterwards.
- **(b)** A reader that holds W holds W's whole line (§2), and that line took in everything R could
  take in.

An activation member whose episode R's memory store does not give back (open, of another home, not
held or forgotten) stays pending for R, as on `main`. It is counted in no view, because the count
of changes counts only the episodes that store gives back (ADR-0452 §6:2).

**One reader** that wrote last has nothing pending until a newer version its sight holds becomes
its current summary. With nothing new, its next tidy-up answers `nothing_to_read`.

**Two readers, A and B, with nothing new arriving; A writes W.**

1. **B does not hold W.** B's current summary and pending are unchanged, and B writes at most once,
   W″, for what was already pending for it. If A does not hold W″, A writes nothing. If A holds W″,
   what is pending for A against it is, by (b), what A can take in and B cannot. A writes once on
   W″, and that line has taken in what both can take in. B then writes nothing: if B holds A's
   write nothing is pending for it there, and if not, its current summary is still W″.
2. **B holds W, and nothing is pending for B against it.** B writes nothing.
3. **B holds W, and something is pending for B against it.** By (b), that is what B can take in and
   A cannot: in case one, the owner's note. B writes W′ on W, whose line has taken in what both can
   take in. Then A writes nothing: if A holds W′ nothing is pending for it there, and if not, A's
   current summary is still W.

So two readers make at most three writes in all: the pre-review's exhaustive search found 3.

**What it costs.** A reader whose current summary is superseded, by a version without what its own
line had taken in, pays one more tidy-up, with its completion, and one more version, each time that
happens. With more readers it can happen more than once. On exhaustive search with nothing new, the
pre-review's model found at most 7 writes for three readers and 9 for four. On 20,000 random trials
over seven kinds of sight, the author's found at most 27 for seven. Every trial of both ended.

**Nothing is lost.** For every reader, every record it holds is either taken in by its current
summary's line or pending for it (§5:1), and its next tidy-up takes in what it can of what is
pending (§5:4). In case one the owner's note is pending for the owner again, and the owner's next
tidy-up takes it in.

### 8. What changes against `main`

| Row | Case | `main` | From the code lane | How established |
| --- | --- | --- | --- | --- |
| P1 | A work whose sight holds an older version and not the newest, nothing else pending (case one) | Reads the older version with nothing pending; its tidy-up writes nothing | Reads the older version with what only the newer took in as pending; its tidy-up writes once, built on and scored with the older version, and holds it; the owner's current summary becomes that version, and what only the owner's had taken in is pending for the owner until the owner's next tidy-up | `main` driven; from the code lane evaluated |
| P2 | The same with one more note pending store-wide (case two) | Writes once at the owner alone; the owner's note is lost to the owner's summary and pending for no one | As P1 | `main` driven; from the code lane evaluated |
| P3 | A tidy-up whose draft's score its own sight does not see (§3's routes) | Written at the narrower privacy, never held by the work, clearing what it took in store-wide | Not written: `out_of_sight`, no completion; what it read stays pending for every sight holding it | `main` driven; from the code lane read |
| P4 | A matter's view, its count of changes and the links stage's newest pending notes, for a reader whose current summary was superseded without what its own line took in | Taken in | Pending, counted and shown, until its next tidy-up | Read; evaluated |
| P5 | An unbound read | Pending as the column stands | Reckoned from the newest version's line (§5:3), the same wherever no two versions were written on different lines | Read |
| P6 | A merge, a split, a move, an export, the flags, a note's `outside` mark, the kept summaries (ADR-0347), `summary_moved_on` | As built | Unchanged: pending afresh on a carry; an export carries no pending and gains no field | Read |

**Row P3 is ADR-0449 §8's.** Its table lists "A tidy-up's summary" among the sources scored at a
people set, and §8:4's test names "the summary a tidy-up it asked for wrote for a story". On `main`,
§8:1's outcome for that record is that it is written and not shown. From the code lane, such a
tidy-up writes nothing. This holds until §8:4's outcome ends for that record: once a default-chat
work's draft is no longer scored at a people set, its score covers the work's `covers` bound, and
§3 no longer bites there. The fault route ends as ADR-0448 §3:5 ends §3:1. The forward route has no
merged ending.

No word of ADR-0449 §8:1, §8:3 or §8:4 becomes false:

- §8:1 says such a record is not shown, and none is written.
- §8:3's tests pin §8:1's outcome as it stands.
- §8:4 names the test that ends it, which the summary passes once §3 no longer bites there.

So this decision records nothing on ADR-0449.

**PI-b3b's pin.** In PR #4175 (*read* at `9e4b4054f`), the case
`test_row_u1_the_story_it_started_its_note_and_its_tidy_ups_summary` writes "the earlier tidy-up's
summary" at the owner alone through the unbound store, standing for the earlier default-chat work's
tidy-up. Once the code lane merges, no such tidy-up writes that version. The case then:

- drives the earlier work's tidy-up through `StoryTidyUp.run`, under that work's sight with its
  activation's score converted at the owner alone;
- asserts that it answers `out_of_sight`, makes no completion and writes no version;
- asserts that the later work's views, from either place, show no summary of the earlier work's.

Its notes stay, and the case stays marked as holding until ADR-0449 §8:4's test passes. Row X3's
case hands its run no activation's score, and its draft is at anyone, so it stands as written.

### 9. What the code lane builds

> **Normative.** The lane that closes #4182, PIx resuming draft PR #4187, builds §2 to §6 in one
> change. That change holds the contract triad with its primary production implementation
> (ADR-0137 §2:1): `StoryStore`'s documented meaning, its conformance suite, the canonical fake,
> and the SQLite story store with its upgrade. It also holds §3:2 to §3:4 in
> `orchestration/story_tidy_up.py`, which are adaptation under ADR-0137 §1:2.

> **Normative.** That change corrects the documentation this decision makes false:
>
> - `StorySummaryRefusalReason.SUMMARY_MOVED_ON`'s docstring, and `StoryStore.write_summary`'s
>   *so the version the summary was built on is no longer the current one* and *pending on the
>   story at `as_of`*;
> - `write_summary`'s account of the version it replaces;
> - `StorySummaryVersion`'s *the version it replaced*, and `_written_from`'s docstring;
> - `StorySummaryState`'s and `StoryStore.current_summary`'s account of pending notes;
> - the story store's module docstring, *cleared when a version takes it in*;
> - `FakeStoryStore`'s account of pending.

> **Normative.** PI-b3b, PR #4175, does not merge before that change.

ADR-0461's draft §1:4 orders PI-b3b after the change that closes #4182; it is a draft, and nothing
here rests on it.

**The tests each rule owes.** Each runs on both stores through the conformance suite unless named,
and each could fail were the rule broken:

1. **§2:2.** Case one, with the anyone version carrying a stamp the draft does not, such as the
   owner's at weak. The version the asking sight writes holds that stamp and no stamp of the newer
   version, and the asking sight gives it back.
2. **§2:2, the notes.** A note the draft names, moved away and back while the run was out, is passed
   over, and its score is in the version's.
3. **§3:1.** A draft at the owner alone, through a store bound to a sight whose `covers` bound names
   the owner and an entity, raises `ValueError` and writes nothing, even where the draft would
   otherwise be refused. The unbound store writes it.
4. **§3:2 to §3:4** (`tests/orchestration/`). For both variants of case three, the run answers
   `out_of_sight`, its scripted model is never called, and no version is written. An activation's
   score that narrows while the completion is out answers `out_of_sight` and writes nothing.
   Planning's call is told "the tidy-up wrote nothing: out_of_sight".
5. **§4:1.** A history whose derivation skips a version: case one, whose third version derives the
   first and not the second. A version written before the lane derives the version before it.
6. **§5:1 to §5:3.** In cases one and two:
   - the asking sight reads what only the newer version took in as pending;
   - after its tidy-up the owner's sight reads the owner's note as pending;
   - after the owner's, nothing is pending for either;
   - a held note that only a version the sight does not hold took in is pending for that sight, as
     a widened note will be;
   - a note moved out and back is pending afresh, though an earlier version named it;
   - a merge's carried note, and a member the target did not hold, are pending on the target;
   - a member both stories held keeps its stay;
   - an unbound read reckons from the newest version's line.
7. **§5:4.** Case one's version takes in the anyone note and episode, though the owner's version had
   taken them in; a name that arrived after `as_of` is passed over.
8. **§5:5.** ADR-0326 §4:2's test over a file the previous release wrote. For an unbound read, and
   for a sight holding the newest version, every record is pending exactly where it was. A cleared
   row that no version names is pending.
9. **§6:1.** A write is refused `summary_moved_on` where a version the writing sight does not hold
   was written since its read.
10. **§7** (`tests/orchestration/`, through `StoryReads`). Cases one and two run until no tidy-up
    writes. Then each matter's view shows nothing pending and no changes, and each reader's next
    tidy-up answers `nothing_to_read`.

### 10. Relationship to earlier decisions

| Earlier decision | What changes | By |
| --- | --- | --- |
| ADR-0300 | §3:8, in what is pending and what a version takes in, partially superseded: a record is pending for a reader until the current summary that reader's sight gives, or a version that one was built on, took it in during its present stay, and a version takes in what was pending for its own reader among what its run read | §5:1 to §5:4 |
| ADR-0300 | §3:10, in *where the version it was built on is no longer the current one*, partially superseded: where a version of that story, held or not by the writer's sight, has been written since the read it was built on | §6:1 |
| ADR-0302 | §7:5, in *not pending at the draft's `as_of`*, partially superseded: not pending, at the draft's `as_of`, for the sight of the store it is written through | §5:4 |
| ADR-0383 | §7:2, for `StoryStore.write_summary`, in the addition alone: a bound store also raises where its sight does not see the draft's score, which a store holding only the records that sight sees would write | §3:1 |

Every clause the middle column does not name stands. Each record is a reciprocal header record
under ADR-0070 and ADR-0082. These were read and are not changed:

- **ADR-0303 §4:4** points at ADR-0300 §3:10.
- **ADR-0303 §5:8 and ADR-0300 §5:4.** A run that does not start under §3:2 makes no completion,
  as ADR-0303 §5:8's run does not, and ADR-0300 §5:4's one completion is a started run's.
- **ADR-0438 §6:1.** §2:2 keeps both scores it names, the activation's and the one the build gives
  from what the run read. It drops only a newer version the sight does not hold, which the store
  took in as built.
- **ADR-0416 §4:5.** Its writes carry the activation's score, as §3's do where they write.
- **ADR-0452 §2:1's** *its pending notes are those it holds* holds with pending read by §5:1, and
  its §2 note describes PI-a's head as read.
- **ADR-0347.** Its kept summaries are unchanged.
- **ADR-0449 §8**, as §8 above reads it.

### 11. What the rulings got wrong

The coordinator's ruling S1 said that building a version on the version its run was shown means
"a work holds what it wrote". Driven, that did not hold on its own: case three's work never holds
its write. §3 is a ruling of its own, and it is what makes S1's consequence hold.

### 12. What this decision leaves

- **ADR-0452 §6:1's set-aside** stays as ADR-0452 has it, to be ruled before any deploy.
- **What a tidy-up's summary carries once the build stops scoring it** at a people set stays with
  ADR-0449 §8 and ADR-0438 §1:2.
- **How ADR-0461's draft words pending** is that draft's.

### 13. Whose each point is

**Every rule here is the coordinator's ruling, every wording this decision's own; no owner sentence
is quoted and none was asked.** S1 is §2; R1, with no field, is §3 and §4; S2 and S3, with the
stored-shape change, are §5; S5 is §6; S4 is §7. The pre-review's findings are taken throughout:
the store's caller's error in place of a refusal member, and §3:2 to §3:4 travelling with the
triad, are the coordinator's rulings on it.

## Consequences

**What gets easier.**

- A work whose sight holds an older version reads what is pending against the summary it is given,
  and its tidy-up converges: it holds what it writes.
- No reader's summary silently loses what its own line took in.
- What a version was built on costs no field, no refusal member and no wire step.

**What gets harder.**

- **A default chat with providers no longer tidies its matters.** Once a converted block narrows a
  default-chat work's activation, its tidy-up writes nothing, where `main` wrote a version at the
  owner alone (row P3). The owner's work elsewhere, a sensitive chat's for one, takes those records
  in at the owner alone, which the default chat's sight does not hold. So, for the default chat
  itself, what waits stays pending, shown and counted in its matter views, and grows with every
  note. Every tidy-up it asks for answers `out_of_sight` until ADR-0449 §8's outcome ends for the
  summary. This is stated plainly here so that it can be told to the owner.
- **A superseded reader pays each time.** It pays one more tidy-up and one more version per
  supersession (§7).
- **Pending is no longer one column read alone.** A read walks the reader's line of versions, and
  the store keeps where each stay began, at a new label, with an upgrade.

## Alternatives considered

- **Refuse the write where the story's newest version is one the sight does not hold**, the literal
  reading of ADR-0300 §3:10 over every version. The refusal would tell the work such a version
  exists, or, answered as nothing to read, leave it changes it can never clear. Not taken.
- **#4187's read alone.** Driven: every tidy-up the work asks for writes another version taking
  nothing in, and the owner's note is pending for no one. Not taken.
- **Route 1 of #4187's lane without S2.** The work converges, but the owner's note stays pending for
  no one once the owner's version is superseded. Not taken.
- **Record what a version was built on as a field.** Exact without §3, at the cost of a `core` field,
  an upgrade and a protocol step, and it leaves case three's loop. Not taken.
- **A refusal member, `out_of_sight`, in place of §3:1's caller's error.** A member that no wire path
  sends, at the cost of a `PROTOCOL_VERSION` step, for a case no caller in `src` reaches. Not taken.
- **The run alone checks, and the store not at all.** §4's derivation and §7 would then rest on
  every future writer making the check. Not taken.
- **Leave it as a listed exception before any deploy.** It keeps a loop and a loss as the hub's
  behaviour. Not taken.
