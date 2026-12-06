# 419. The profile keeps its parts: each field it sets carries the score of the change that set it

- Status: Accepted
- Date: 2026-12-06
- Scope: a short amending decision of the one build of ADR-0413, ADR-0414 and the permissions
  decision. It replaces one row's two cells of ADR-0417 §6's table before any lane has built that
  row, and records one clarification. It states its status and scope (§1); the profile's parts
  (§2); what it does not decide (§3); the clarification (§4); then worked examples (§5), earlier
  decisions (§6) and whose each point is (§7).
- Authorization: the owner's words to the coordinator on 2026-12-06 (UTC), "do the one build, no
  milestone needed, can you ratify when the permissions is done and work overnight", the direction
  ADR-0417 was written under. The coordinator assigned 0419 and ratifies this decision under the
  owner's standing delegation of 2026-10-21; the owner has not read it. The owner ruled none of it:
  **every rule below that is not a quotation of a merged clause is this decision's own** (§7).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store or
  code, and builds, wipes and migrates nothing. It changes the stored shape ADR-0417 §6 fixes for
  `Profile` in `core/types.py`, so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0417 (§6's table, the `Profile` row's *Carries* and *What goes into
  it* cells), as §6 records.

## Context

ADR-0417 §6's table gives `Profile` "One score", made of "The scores of the changes that set its
present values, taken together, and the hub's stamp alone where it sets none". Code puts a
person's profile in front of the models of every activation that is that person's: "Code
assembles one **person block** for an activation's person, ... once per activation before
understanding" (ADR-0338 §7:1). ADR-0414 §14:4 has "whose profile a model is shown" decided by "the
profile's own stamp and the place's starting viewers". A default chat's starting viewers include
the common providers and "a sensitive chat starts without it" (ADR-0414 §6:7), so the owner's own
chat starts at {the owner, the common providers} and a sensitive chat at the owner alone.

With one score for the whole profile, two ordinary writes reach every activation:

- **A field set in a sensitive chat.** Its change carries the sensitive chat's viewers, so the
  profile's privacy, the meet of every stamp's viewers (ADR-0417 §4:9), becomes the owner alone:
  narrower than every default chat. There the whole profile is either not shown, or shown and
  narrowing the activation, which "starts at its place's privacy and narrows only when it reads
  something narrower" (ADR-0414 §8:2), so a search there asks where ADR-0414 §6:7 has it run
  unasked.
- **A field set by a confirmed call after a web search.** "A confirmation lets one exact call run,
  clears no voice and removes no stamp" (ADR-0414 §5:2), so the change carries the page's (Unknown,
  anyone), and so does the whole profile, into every activation it is shown in, until that field
  is set again.

ADR-0414 §4:1 keeps a combined CUB's parts "so that the mechanism exists to break it back into
them and leave out one part carrying an excessive stamp without losing the rest". The profile is
built from separate writes, each logged as its own `ProfileChange` with its own score (ADR-0338
§3:5; ADR-0417 §6's `ProfileChange` row), and is no text a model wrote whole (ADR-0414 §4:3): it is
a combined CUB, and one score over it loses which write narrowed it. The built reading already
counts the profile field by field: "A field that holds a value counts at the say and level its
latest logged change carries" (ADR-0400 §2:1), and the person block chooses each field at its
latest logged change (ADR-0410 §3:1, `field_said` in `orchestration/person_block.py`). ADR-0417
§6's rows are built by the format step (ADR-0417 §8:1), which this decision precedes.

A bare section reference, such as §2:2, is to this decision. Words are ADR-0413's, ADR-0414's and
ADR-0417's.

## Decision

We will hold the profile as a combined CUB whose parts are the values it presently sets, each part
carrying the score of the change that set it, and the profile's score their scores with the hub's
stamp, and change nothing else of ADR-0417.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** This decision replaces, in ADR-0417, only the *Carries* and *What goes into it*
> cells of §6's table's `Profile` row, and every other clause, row and cell of ADR-0417 stands as
> merged, §8:3 and §12 among them.

The row as it reads after this decision:

| Store | Record | Carries | What goes into it | Built fields it replaces |
| --- | --- | --- | --- | --- |
| Person model | `Profile` | One score over its parts | Each field it sets is a part, carrying the score of the `ProfileChange` that set the value it holds; the profile's score is its parts' scores and the hub's stamp, the hub's stamp alone where it sets none (§2; ADR-0414 §4:1, §3:6, §14:4) | `placement`, `say`, `level` |

ADR-0417 §12 needs no new wording: its row "Each record type of §6's table" reads "Changed as its
row says", and `PersonModelStore.set_field` already takes a `Score`, the change's, which is the
part's (§2:2). ADR-0417 §8:3's first-created profile, one "that sets no field and carries the hub's
stamp", stays true (§2:4).

### 2. The profile's parts

> **Normative.** A `Profile` is a combined CUB whose parts are the fields it presently sets, one
> part for each field holding a value and none for a field holding none (ADR-0417 §4:12,
> ADR-0414 §4:1).

> **Normative.** A part's score is the score of that field's latest logged `ProfileChange`, the
> change whose new value the field holds, as that change was logged (ADR-0417 §4:14).

> **Normative.** A profile stores each part's score with its field, a required value with no
> default (ADR-0417 §6:1), set in the same step as the change that sets the field and left unset
> when the field is cleared.

> **Normative.** A profile's score is its parts' scores and the hub's stamp taken together by
> `scores_together`, and holds no other stamp, so a profile that sets no field carries the hub's
> stamp alone (ADR-0417 §4:13, §8:3; ADR-0414 §3:6).

> **Normative.** No conversion gives a profile its parts: the format step's lane gives every site
> that constructs a profile, the person-model store's and its canonical fake's, the parts §2:2
> names, as ADR-0417 §9:8 has the sites it names given their scores.

Every change to a field is logged, the hub's seed among them (ADR-0338 §3:5), so every value a
profile sets has a change to take its part's score from, and the log "is kept until the person's
data is deleted" (ADR-0338 §3:5); §2:3 stores the part's score on the profile all the same, so the
profile is whole without its log. The hub's stamp is in every profile's score because hub code
assembles the profile from its parts, and "what hub code produces carries the hub's stamp ... on
top of the stamps of whatever went into it" (ADR-0414 §3:6). It narrows nothing, its viewers being
anyone, and lowers nothing, "Every requester trusts the hub" (ADR-0413 §6:11). §2:5 rests on
ADR-0417 §9:8's own reason: a built profile's say, level and placement are its fields' taken
together (ADR-0400 §2:2), from which no one field's can be recovered; ADR-0417 §9:3 is not changed.

### 3. What it does not decide

> **Normative.** This decision does not decide which fields of a profile a place or an activation
> is shown where a part's score is narrower than the place's starting viewers or holds Unknown, how
> a part is left out, or how ADR-0414 §14:4's "the profile's own stamp" is read against the parts;
> those are the privacy-in-use decision's and ADR-0414 §22's ("Leaving out a part"), and this
> decision may not be cited to settle them.

It keeps the parts so that they can be decided. Until they are, ADR-0410 §3:1 stands as built.
How a vouch of a profile entry (ADR-0414 §11:2) is logged, where ADR-0338 §3:3 has a write of the
value a field holds log nothing, is vouching's, which ADR-0417 §15 leaves to the privacy-in-use
decision; whatever change takes the vouched change's place gives the part its score by §2:2.

### 4. ADR-0417 §6's rows for learning's records

> **Normative.** ADR-0417 §6's rows for `Memory`, for `ObservationRecord` and each
> `ObservationFinding` in it, and for `StyleMark` and `PersonSuggestion`, which only the observer
> makes as built, state each type's stored shape and what goes into its score under ADR-0414 §5:3;
> they do not settle how a job that reads content stamps what it writes when it returns, which
> ADR-0416 §11 leaves to the memory decision, "how it stamps what it writes", and they may not be
> cited to settle it.

ADR-0416 §3:1 stops the observer, memory's one writer (ADR-0329 §2:1), and ADR-0414 §22 leaves
"The background memory step's stamps beyond §5:3". This changes no cell of those rows.

### 5. Worked examples

`cp` is the common providers' members when a stamp was fixed, none until the owner rules them;
`owner` is `person:owner`; `hub` is `entity:hub` (ADR-0417 §11). A change an activation writes
carries the activation's score, the hub's stamp in it from the general tools it was shown (ADR-0417
§11, ADR-0414 §15:4).

- **A field set in a sensitive chat.** In their own chat the owner sets their name: that part's
  score is {(owner, {owner, cp}, `normal`), (hub, anyone, `normal`)}. Later, in a sensitive chat
  starting at the owner alone, they set their time zone: that part's score is {(owner, {owner},
  `normal`), (hub, anyone, `normal`)}. The profile's score is the three stamps together, and its
  privacy is the owner alone. The name's part is still {owner, cp} and the time zone's {owner}, so
  the two can be told apart wherever the profile is shown; which a default chat is shown is §3's
  matter.
- **A field set by a confirmed call after a web search.** In their own chat the owner reads a page
  and, on a yes, has their language set: the change carries the activation's score, {(owner,
  {owner, cp}, `normal`), (Unknown, anyone), (hub, anyone, `normal`)} (ADR-0414 §5:2), and so does
  the language's part. The profile's score holds (Unknown, anyone); the name's and the time zone's
  parts do not. Whether the language is left out of an activation, so that the rest carries no
  Unknown, is §3's matter; the part is what lets it be.

### 6. Relationship to earlier decisions

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0417 §6's table, `Profile` row, *Carries* and *What goes into it* | Replaced: one score over its parts | §1:2, §2 |
| ADR-0417 §4:12, §4:13, §4:14 | Applied to the profile: its parts' scores, as logged, in its score | §2:1, §2:2, §2:4 |
| ADR-0417 §6:1 | A part's score is required with no default | §2:3 |
| ADR-0417 §8:3 | Stands: the first-created profile sets no field and carries the hub's stamp | §2:4 |
| ADR-0417 §9:3, §9:8 | Neither changed; §9:8's reason gives the profile's construction sites their parts | §2:5 |
| ADR-0417 §12 | Stands unchanged; the set field's `Score` is the part's | §1 |
| ADR-0417 §15, §15:1 | Leaving out a part stays left | §3:1 |
| ADR-0414 §4:1, §4:3 | The profile a combined CUB, no text a model wrote whole | §2:1 |
| ADR-0414 §3:6; ADR-0413 §6:11 | The hub's stamp on top of the parts, narrowing and lowering nothing | §2:4 |
| ADR-0414 §5:2, §6:7, §8:2, §14:4 | Why one score fails; §14:4 not read here | Context, §3:1 |
| ADR-0414 §22 | Leaving out a part; the background memory step's stamps | §3:1, §4:1 |
| ADR-0400 §2:1, §2:2; ADR-0410 §3:1; ADR-0338 §3:5, §7:1 | The built field-by-field reading, which the parts carry onto stamps | Context, §2 |
| ADR-0416 §3:1, §11; ADR-0329 §2:1 | How a returned job stamps is the memory decision's | §4:1 |

### 7. Whose each point is

The owner's, verbatim: the build, "do the one build, no milestone needed, can you ratify when the
permissions is done and work overnight" (2026-12-06). Every clause this decision quotes keeps its
own provenance.

**This decision's own, not an owner ruling:** the profile as a combined CUB with its present values
as parts (§2:1); a part's score as its latest logged change's (§2:2); storing it on the profile
(§2:3); the hub's stamp in every profile's score (§2:4); the construction sites given their parts
(§2:5); what §3 and §4 leave; the examples (§5); and every wording. The finding that one score
fails was the review session's read of ADR-0417, checked by the coordinator.

## Consequences

- A field set in a sensitive chat, or under a page's voice, no longer has to narrow or lower the
  whole profile once the privacy-in-use decision rules how a part is left out.
- The profile's score is unchanged in what it holds apart from the hub's stamp, now in it always;
  its privacy and its authority are as ADR-0417's row gave them.
- Harder: the format step's lane stores a score per set field on the profile and keeps it in step
  with the change log.
- **Revisit** if the privacy-in-use decision shows the profile whole and never leaves a part out;
  the parts then cost a stored score per field for nothing.

## Alternatives considered

- **Keep one score.** The two cases in Context reach every activation that is a person's, and
  nothing could take one write back out.
- **Read the parts from the change log at show time, storing nothing on the profile.** The log is
  kept, but a profile whose parts live elsewhere is not whole as a record, where ADR-0417 §4:12 has
  a combined CUB give "every part it keeps a score of its own".
- **Decide here which fields a place is shown.** That is the privacy-in-use decision's (§3), and
  deciding it in an amendment of a row would settle a rule ADR-0414 §22 leaves open.
