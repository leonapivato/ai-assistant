# 433. For the length of the build a later write to a stored story or notification narrows its privacy and adds no speaker

- Status: Partially superseded by ADR-0436 (§2's closing note, in *a split's new story among them*, for the length of the build: a split's new story takes the score of the story it is split from narrowed to the privacy of the score the split is given, and none of that score's speakers)
- Date: 2026-12-07
- Scope: one ruling for the story store's and the notification store's moves in ADR-0417's format
  step (#4021), holding for the length of the build alone. It states its status and scope (§1);
  what a later write does (§2); what follows (§3); the cases (§4); earlier decisions (§5); what it
  leaves (§6); and whose each point is (§7).
- Authorization: the coordinator's ruling of 2026-12-07 on the format step's final review, two of
  whose findings turn on where two merged texts meet
  ([#4021](https://github.com/leonapivato/ai-assistant/pull/4021#issuecomment-7492058242), items A7
  and A8). The work is owner-directed and under no milestone (the owner, 2026-12-06: "do the one
  build, no milestone needed"). The coordinator assigned 0433. No owner sentence is quoted and none
  was asked: **every rule below is the coordinator's ruling, and every wording this decision's own**
  (§7).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code. It decides what two stores write on a change to a stored record, so it takes the
  adversarial and the architecture review.
- **Partially supersedes** ADR-0417 (§6's table, the `StoryHeader` row's *What goes into it* cell,
  in *and of each write since, taken together*), for the length of this decision, as §3 and §5
  record.
- Partially superseded: 2026-12-07 by [ADR-0436](0436-for-the-length-of-the-build-a-narrowing-is-exact-by-a-hold-of-the-hubs-a-runs-score-is-its-works-say-and-level-with-its-shown-and-a-splits-new-story-keeps-its-sources-speakers.md) — §2's closing note, in *a split's new story among them*, from the format step until the last lane: the story a split mints takes the score of the story it is split from, narrowed to the privacy of the score the split is given by a stamp under each of that story's speakers and, where needed, a hold of the hub's, and none of that score's speakers (ADR-0436 §2, §4:1). A header's score when `create` mints it, a notification's when admitted, and every other clause stand. This replacement takes effect on ratification of ADR-0436. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

Three merged texts meet on a write to a story or a notification that is already stored:

- ADR-0417 §6's `StoryHeader` row gives a header "The scores of the records it was made from and of
  each write since, taken together". Taking a later write's score together adds that write's
  speakers.
- ADR-0417 §9 keeps a home derived from a score until the last lane: "the owner's domain where the
  owner holds a stamp, and the shared things otherwise", and "a home is single-valued". ADR-0431
  §2:3 has one write, an episode's, move a derived home, and says "no other write moves a derived
  home".
- ADR-0417 §14's third item names the format step "with no change in what the hub does". It is
  unmarked and binds nothing (ADR-0089 §3), but it is what the format step was scoped as.

As built, a later write to these records narrows their placement and changes nothing else. In
`memory/story_store.py` a story's home is written only when it is minted (and by an older upgrade);
`_narrow` gives a story `Placement.narrowest_of` of its placement and the write's, and passes that up
to every story holding it; it runs on link, unlink, merge, split, move, a flag decision and adding a
member story, and `append_note` does not call it. In `memory/notification_store.py` a dismissal and
a settings write's re-arming update the placement alone, and a reconsideration copies `home`, `say`
and `level` from the stored record, so a held notification's say, level and home never change
after admission. This is ADR-0393 §4:5, which stands: "A write that changes or folds a record gives
it the meet of the score it had and the score its own rule gives". Every score these writes are
handed names the owner: a home's people (`home_score`, ADR-0393 §4:4), each home's naming the
owner, or a stored story's, met only from those.

On the format step's branch both stores take the incoming score together with the stored one on
those writes (`scores_together`). Its final adversarial round showed that this moves a derived home:
a story of the shared things, linked from an activation that holds the owner's stamp, gains the
owner as a speaker, and so does every story holding it; a notification of the shared things
dismissed with the owner's stamps does the same.

**Words** are ADR-0417's and ADR-0431's: the format step, the last lane, the build, a derived
value, a consumer lane (ADR-0417 §14's fourth item). A **later write** is one to a stored story
header after it is minted, or to a stored notification after it is admitted. A bare section
reference, such as §2:1, is to this decision.

## Decision

We will hold, for the length of the build, that a later write to a stored story header or a stored
notification narrows its privacy as the build narrowed its placement and adds no speaker.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 and §3 hold for a store from the format step until a consumer lane builds
> ADR-0417 §6's row whole for that store, and at the latest until the last lane, and decide nothing
> about the finished design.

> **Normative.** A consumer lane builds a store's row whole only once nothing reads a derived home
> of that store's records (ADR-0417 §7:1, §9:2).

ADR-0420's Consequences stand as what those lanes deliver: "A story header's score is the union of
every write to it (ADR-0417 §6), so a story touched once from a sensitive chat is not read from a
default chat". This decision withdraws nothing of it; it holds the union back until a lane can build
it without moving a home.

### 2. A later write narrows and adds no speaker

> **Normative.** A later write adds to the record's stored score, for each speaker that score
> already holds, one stamp of that speaker, at that speaker's lowest sureness in it (none for
> Unknown), with the privacy the write is handed as viewers, that speaker added where ADR-0417
> §4:3 forces it; it adds no other stamp, and drops no stored stamp (ADR-0417 §4:5).

> **Normative.** For a story, the later writes are those that narrowed a header's placement as
> built, link, unlink, merge, split, move, a flag decision and adding a member story, each passed
> up to every story holding the one it changes, as built, each holder handed the privacy of the
> story it holds as narrowed; elsewhere the privacy handed is that of the score the write is given.

> **Normative.** A note's write leaves its story's header as it is, as built.

> **Normative.** For a notification, the later writes are a dismissal, a reconsideration and a
> settings write's re-arming.

That is ADR-0414 §5:5's shape, a stamp under each holder with its viewers holding it, and ADR-0393
§4:5's meet carried onto stamps. A header's score when it is minted, a split's new story among them,
and a notification's when it is admitted, are as ADR-0417 §6's rows give them; §2 does not touch
them.

**What changes against the build: nothing, for these writes.** The speakers stay the same set, and
each speaker's lowest sureness stays where it was, so the derived say, level and home are those the
build kept. The privacy becomes the stored privacy met with the handed one, a speaker added only
where ADR-0417 §4:3 forces it; the handed privacy names the owner as built, so with the owner the
one person admitted the derived placement is the meet `_narrow` and the notification store's `_met`
take.

**One confirmed reading, which §2:1's shape raises.** Where a record's only speaker is the hub,
ADR-0417 §4:3 forces `entity:hub` among any named viewers, so a narrowing leaves its privacy naming
`entity:hub` beside the viewers narrowed to and no one else. ADR-0417 §4's closing paragraph
already says so of a hub stamp carrying its source's viewers, and its §9 derivation leaves an entity
out of a derived reach, so the derived placement is the build's. Nothing new is decided.

**Why it is safe for the build.** It narrows exactly where the build narrowed and to the same
derived reach, so no record is read by anyone the build keeps it from, and `main` is not deployed
meanwhile (ADR-0417 §9:5). It is not the narrowing ADR-0414 §5:7 retires, a model's narrowing of
an earlier record or a person's `guard`: it is the meet code takes as a record takes in what goes
into it (ADR-0393 §4:5, ADR-0414 §5:3), no stored stamp's viewers change (ADR-0414 §2:7), and no
voice is taken out (ADR-0414 §5:8).

### 3. What follows

> **Normative.** For as long as §2 holds for the story store, ADR-0417 §6's `StoryHeader` row gives
> way in "and of each write since, taken together": a header takes a later write's privacy where
> §2:2 narrows it, and not its speakers.

So no later write moves a derived home in these stores. ADR-0431 §8 leaves the story store to
others, and whatever reach ADR-0431 §2:3's last limb has over these stores, nothing here relies on
it: no write §2 rules adds a speaker, so a home stays where it was minted or admitted and nothing
the build accepts is refused.

Two things are left as built, plainly:

- **A story stays wider than a private note written into it**, as built, until a consumer lane has
  a note's write narrow its story. No merged clause names which lane; §1:2 makes it the last lane's
  at the latest.
- **A header takes no later write's speakers** until nothing reads its derived home (§1:3). No
  merged clause names a lane before the last that ends every read of a story's home; `RecordHome`
  leaves with the last lane (ADR-0417 §7:2), so it falls to that lane at the latest.

### 4. The cases the final round raised

| Case | On the format step's branch | During the build, by this decision | By |
| --- | --- | --- | --- |
| A parent story of the shared things holding two stories of the shared things; one of them linked from an activation holding the owner's stamp | The linked story takes the owner's stamps, and its derived home moves to the owner's domain; passed up, so does the parent's, which then names a story of the shared things | Each of the two takes, for each speaker it holds, a stamp at the privacy it is handed; neither gains the owner as a speaker; both stay of the shared things, narrowed as built | §2:1, §2:2 |
| A notification of the shared things dismissed with the owner's stamps | It takes the owner's stamp, and its derived home moves to the owner's domain | Each speaker it holds, the hub's among them, takes a stamp at the owner's privacy; its home stays the shared things; where the hub is its only speaker its privacy names the owner and `entity:hub`, its derived placement the owner's, as built | §2:1, §2:4 |

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on ADR-0417's status line and in a
> dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving its
> ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0417 §6's table, `StoryHeader` row, *and of each write since, taken together* | Gives way for the length of this decision: a later write's privacy, not its speakers | §3:1 |
| ADR-0417 §6's `HeldNotification` row; §6:1 | Stand: they give a notification's score at admission and speak to no later write | §2 |
| ADR-0417 §4:3, §4:5, §4:6, §4:9; §4's closing paragraph | Applied: a speaker forced among its viewers; no stamp dropped; lowest sureness; privacy the meet | §2:1 |
| ADR-0417 §7:1, §7:2, §9:2, §9:5 and §9's notes | Applied: the home derived and single-valued until the last lane; no deploy | §1, §3 |
| ADR-0393 §4:4, §4:5 | Standing: the meet a changing write gives, passed up; carried onto stamps | §2 |
| ADR-0414 §2:7, §5:3, §5:5, §5:7, §5:8 | Read: §5:5's shape; not §5:7's narrowing; no stored viewers changed, no voice taken out | §2 |
| ADR-0431 §2:3, §8 | Not relied on; §8 leaves the story store, and no write here moves a home | §3 |
| ADR-0420's Consequences, the story header's union | Stands, as what the consumer lanes deliver | §1 |

ADR-0417 takes the record because a reader holding it alone would give a header a later write's
speakers during the build, which §3:1 withholds. Every other row is a reading or an application,
and no sentence of those decisions becomes false (ADR-0082 §1): §6's `HeldNotification` row names
what goes into a notification when admitted and nothing about a change to it, which ADR-0393 §4:5
rules; ADR-0431 §8's item is unmarked and leaves the story store to another decision; and ADR-0420's
Consequences are unmarked and stand.

### 6. What this decision leaves to others

- **The finished design**: a header taking every write's score, a note's write narrowing its
  story, and what a later write adds to a notification once §2 ends (ADR-0417 §6, ADR-0414 §5).
- **Which consumer lane builds each store's row whole**, which no merged clause names (§3).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 7. Whose each point is

The coordinator's rulings, 2026-12-07: §1:2 and §1:3 (how long it holds, and when a lane may build
the row whole); §2:1 to §2:4 (a later write narrows and adds no speaker, and which writes); §3:1
(the row gives way); the confirmed reading of a hub-only record (§2's note); and that ADR-0420's
Consequences stand.

**This decision's own, not a ruling:** every wording; the readings in §2's and §3's notes; §4's
table; the record on ADR-0417 and the absence of any other (§5).

## Consequences

- The format step's story and notification moves can be finished against merged text: a later
  write narrows as built, and no derived home moves.
- During the build a story stays wider than a private note in it, and a header holds only the
  speakers it was minted with, as built. Neither reaches a person's hub (ADR-0417 §9:5).
- Harder: the consumer lane that builds a store's row whole must first end every read of that
  store's derived home.
- **Revisit** if the build is deployed before its last lane, or if a second person is admitted
  (ADR-0417 §9's derivations stop holding).

## Alternatives considered

- **Take the later write's score together, as the branch does.** It builds §6's row whole now, but
  moves a derived home on a write ADR-0431 §2:3 does not name, while the home is still read.
- **Refuse a later write that would add a speaker.** It keeps the home still, but refuses links,
  merges and dismissals the build accepts.
- **Leave the score untouched on a later write.** It moves no home, but stops narrowing where the
  build narrowed, so a story or a notification would stay wider than as built.
