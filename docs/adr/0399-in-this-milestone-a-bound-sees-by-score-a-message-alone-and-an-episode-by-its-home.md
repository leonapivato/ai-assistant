# 399. In this milestone a bound sees by score a message alone, and an episode by its home

- Status: Partially superseded by ADR-0414 (§2:1 to §2:3, in what they rule by a home: every record is seen by its stamps)
- Date: 2026-11-29
- Scope: an amending decision of milestone 23, "Every place has an audience, and sends are
  checked" (acceptance [#3798](https://github.com/leonapivato/ai-assistant/issues/3798)), on
  [ADR-0393](0393-every-place-has-an-audience-and-a-start-level-every-stored-record-its-score-every-work-its-floor-and-its-mark-and-a-bound-sees-by-score.md)
  §6:2: which records a bound sees by score in this milestone (§2), why (§3), what a person would
  see (§4), earlier decisions (§5), a citation (§6), what it leaves (§7) and whose each point is
  (§8).
- Authorization: the owner's words, verbatim, on 2026-11-29: "continue through m23 without me, im
  going to sleep, use you best judgment". Under that delegation the coordinator ratifies this
  decision without showing it first. The owner ruled nothing it decides: every rule below is **the
  coordinator's proposal under delegated ratification, not an owner ruling** (§8). The coordinator
  assigned 0399.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code. It
  narrows what ADR-0393 §11 has `bound` on `MemoryStore` and `MemoryWriter` owe, so it takes the
  adversarial and the architecture review.
- **Partially supersedes** ADR-0393 (§6:2, in its reach alone), as §5 records.
- Partially superseded: 2026-12-05 by [ADR-0414](0414-every-block-a-model-is-shown-has-a-stamp-privacy-is-the-viewers-of-every-hold-widening-and-vouching-are-calls-and-a-record-has-holders-in-place-of-a-home.md) — §2:1 to §2:3, in what they rule by a home or by a record's kind: every record is seen by its stamps (ADR-0414 §3:3); they stand as built until the later decision on what the hub's own work may read (ADR-0414 §14:5). Every other clause stands. This replacement takes effect on ratification of ADR-0414. This reciprocal header record accompanies the numbered draft under ADR-0070 and ADR-0082; the ratified body below is preserved.

## Context

ADR-0393 §6:2 has a bound see by score two kinds of record in this milestone: a transcript
message, with its conversation, and an episode whose every name is a message or an episode itself
seen by score. The lane building sight by score (the last step of ADR-0393 §12) stopped at its
pre-flight on that second limb; §3 gives what it found, each fact checked against `main` at
`fd8157427`. **Words** are ADR-0393's; a **memory** is ADR-0392's, the
memory store's `Memory` as against its episodes; the **memory decision** is the later decision on
how a memory is written that ADR-0392 §7:1 names. A bare section reference, such as §2:1, is to
this decision.

## Decision

We will have a bound see by score, in this milestone, a transcript message alone, with its
conversation, and every episode by its home, until the memory decision.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision rules a hub that admits the owner alone (ADR-0393 §1:2). It only
> narrows what ADR-0393 §7's switch would add, and withholds nothing a bound sees today.

### 2. What a bound sees by score

> **Normative.** In this milestone a bound sees by score one kind of record and no other: a
> `TranscriptMessage`, a bound store holding its `Conversation` wherever it holds a message of it.

> **Normative.** Until the memory decision, an `EpisodicMemory` is seen by its home alone, with
> every other stored record (ADR-0393 §6:3), and keeps its score, which still bounds where it may
> be sent (ADR-0390 §2:2).

> **Normative.** ADR-0393 §6:1, §6:3 and §7 stand as written, and the record kinds by which
> §7:2's event counts are a message and a conversation.

Of ADR-0393 §6:2, these words stand: "In this milestone a bound sees by score", "and no other: a
`TranscriptMessage`, a bound store holding its `Conversation` wherever it holds a message of it".
These are superseded: "two kinds of record", which reads "one kind of record"; and the limb from
"; and an `EpisodicMemory`" to the clause's end, "its own records alone". ADR-0393 §10's row on
ADR-0390 §5:4 reads with it, its "and an episode naming nothing but messages and episodes so
seen" reaching nothing, and ADR-0393 §6's prose on episodes has no subject. The score along names
(ADR-0393 §4:5, ADR-0390 §5:5) stands: an episode's score is still set and narrowed as written.

### 3. Why

- **Which names count reads two ways.** A frozen episode names, beside messages and episodes, the
  person its work is for and the places it reaches, as planning labels of kinds person and place;
  call results inside itself; supplied channel items; and memories, stories, notes, tasks and
  approved actions, by label or shown record (`EpisodeProcessingRecord.labels`,
  `ChannelContextItem`, `ShownRecord`). If every name counts, an episode whose planning was shown
  any person, connection or result is never seen by score. If only names of stored records with a
  home count, a hub chat's place label still names a `Conversation` (`conversation:<id>`), neither
  a message nor an episode.
- **"An episode itself seen by score" reads two ways:** the rule applied again to the named
  episode's recorded kinds, or the named episode seen by this sight's score. The first is safe only
  where ADR-0390 §5:5 holds between episodes, and no store narrows one episode along another's
  name. Lineage names are often mutual (`taken_over_by` and `JoinedInput.taken_over_from`), so the
  names form cycles.
- **It cannot be counted before it is switched.** While ADR-0393 §4:4 holds, every episode is
  scored for its home's people, so §7:2's count reads zero for episodes on every hub under either
  reading, and the first evidence would come after the switch.
- **It needs a format step the memory decision would redraw.** The memory store keeps a record's
  home in columns and applies the sight in its query before it pages (ADR-0383 §7:2, §7:3); its
  score has no column, and deciding an episode by its names there needs a score column and a table
  of each episode's names and their kinds.
- **It is where the owner's review put memories.** ADR-0392 §7:3: "Until that decision, a reader
  sees by its home alone (ADR-0383 §6:2), not by its score (ADR-0390 §5:4), a memory, every stored
  record that names a memory, and every stored record that names a record seen so, so no record a
  reader is shown names a record the reader does not see (ADR-0383 §8:3)." The owner deferred
  memories, not episodes (ADR-0392 §12); that an episode joins them here is this decision's.

### 4. What a person would see

Nothing changes while the build counts (ADR-0393 §7:2). After the switch, a work with an anyone
bound, an unidentified sender's in a chat the owner set to anyone, is shown what was said there
while the chat stood at anyone, and is not shown earlier works' episodes from there by score; it
still holds its own (ADR-0383 §7:4). #3798's row "In a chat the owner set to anyone, a sender the hub
cannot identify has a work that is shown what was said there" is met by messages alone, and its
next line keeps a memory, and any record that names one, by its home.

### 5. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacement on the status line of ADR-0393 and
> in a dated header note on it, atomically with this ADR under ADR-0070 and ADR-0082, preserving
> its ratified body. It takes effect on this ADR's ratification.

| Clause | Becomes |
| --- | --- |
| ADR-0393 §6:2, sight by score in this milestone | In its reach alone: a transcript message, with its conversation; no episode (§2:1, §2:2) |

Read through and standing: ADR-0393 §4, §6:1, §6:3, §7, §10 and §11, as §2 reads them; ADR-0390
§2:2, §5:4, §5:5; ADR-0392 §7; ADR-0383 §7:2 to §7:4, §8:3. ADR-0390 §5:4's reach in this
milestone is ADR-0393 §6:2 as narrowed here.

### 6. A citation

ADR-0393 §4:7 cites ADR-0307 §7 for a block's label; ADR-0307's labels are its §5, and its §7 is
the tidy-up. §4:7 is read as citing ADR-0307 §5.

### 7. What this decision leaves

- **The memory decision, before milestone 24:** which names of an episode bound its sight, and
  whether an episode is seen by score at all, with ADR-0392 §7 for memories.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

The owner's: the delegation the Authorization quotes, and nothing else. **Everything else is this
decision's, the coordinator's proposal under delegated ratification, not an owner ruling:** the
narrowing and what stands of ADR-0393 §6:2 (§2), the reasons (§3), the reading of #3798 (§4), §5
to §7.

## Consequences

- In this milestone sight by score adds messages, with their conversations, and nothing else: the
  memory store's `bound` sees by home alone, as built. **Revisit** with the memory decision.

## Alternatives considered

- **Build §6:2's second limb on one reading.** Set aside: either reading picks a rule for names
  the memory decision owns, needs a format step it would redraw, and cannot be counted first.
- **Every name counts.** Set aside: it sees by score no episode whose planning was shown a person,
  a connection or a result, at the cost of the whole format step.
