# 443. For the length of the build, a person's command names its viewers, stamps what it mints, and only narrows a story or a suggestion it changes

- Status: Proposed
- Date: 2026-12-08
- Scope: the readings lane PV, ADR-0420 §9:1 and §9:2 (the viewers a person's command names on
  what it writes), is built on, holding for the length of the build alone, each ending where §9
  says. It states its status and scope (§1); which members (§2); what a command writes (§3); a
  suggestion's decision (§4); the viewers a command names (§5); how the page and the CLI ask (§6);
  what stays (§7); the person-model store's documented meaning (§8); what ends when (§9); what
  changes against `main` (§10); earlier decisions (§11); what it leaves (§12); and whose each point
  is (§13).
- Authorization: the coordinator's rulings of 2026-12-08 for lane PV, given to the lane that wrote
  this decision, which the coordinator assigned 0443; two of them, the score of the story a split
  mints and the score of the field an acceptance writes, given anew after that lane stopped on them
  (§13). And the owner's ruling of 2026-12-08 on how the page asks (§6:1). The work is
  owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no milestone
  needed"). **§6:1 is the owner's; every other rule is the coordinator's ruling, and every wording
  this decision's own** (§13), for the coordinator to ratify or turn back.
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field, store,
  stored shape, wire frame or code. It decides the parameter thirteen `AssistantEngine` members
  gain (§2), what each writes (§3, §4), and the documented meaning of four `PersonModelStore`
  members a lane then changes (§8), so it takes the adversarial and the architecture review.
- **Partially supersedes** ADR-0420 (§9:1, in *adds to what it writes one stamp, the command's
  own*, for the length of the build: for a later write to a stored story, for the story a split
  mints, for a suggestion a command decides, and for the change and the part an accepted field
  suggestion writes), as §11 records. It amends nothing else.

## Context

ADR-0420 §9:1 has a person's command add to what it writes "one stamp, the command's own: its
maker, the owner as built (ADR-0376 §6:3), at `normal`, ... with the viewers the command names",
and §9:2 has each such `AssistantEngine` member take the viewers "as a required parameter, ... no
default is ruled, and none is filled in by code". ADR-0442 §2 makes that a lane of its own, PV.
Before PV can be briefed, four points need merged text:

- **Two members beyond the row.** `AssistantEngine.accept_person_suggestion` and
  `AssistantEngine.dismiss_person_suggestion` write a scored record by a person's command and are
  scored by the same built stamp as the panel's other writes, but ADR-0420 §15's row names eleven
  members and not them: a Protocol change no merged decision lists (golden rule 5).
- **A later write to a story.** ADR-0433 §2:1 has a later write to a stored story add "no other
  stamp" than one under each speaker it already holds, where ADR-0420 §9:1 has the command add its
  own; and ADR-0436 §4:1 gives the story a split mints "none of that score's speakers".
- **A suggestion's decision.** Issue
  [#4079](https://github.com/leonapivato/ai-assistant/issues/4079), a review blocker parked from
  the format step, finds that deciding a suggestion takes the decider's speakers into it.
- **How the page asks.** The owner has ruled it (§6:1).

**As built**, read at `main` `6eece1639`:

- **The person panel.** `panel_score` in `orchestration/person_panel.py` scores what the six
  person-model members write, by `PANEL_SAID` and the owner's home: the owner's stamp, the owner its
  viewers, at `normal`. The person-model store gives the change and the part an accepted field
  suggestion writes the suggestion's score narrowed to the acceptance's privacy
  (`narrowed_to_the_meet` in `SqlitePersonModelStore._accept_sync`), and no stamp of the
  accepter's; but each suggestion a write decides takes its score and the deciding write's
  together: `_dismiss_sync` by `_together_into`, and an acceptance, a field set to a pending
  suggestion's value and a pin of a pending pin suggestion's memory by `_accept_equal`, handed the
  deciding score (`_write_field`'s `taken_up`, `_pin`). The pin an accepted pin suggestion makes
  takes the panel's score.
- **The story members.** They score in the engine and its canonical fake, not through
  `panel_score`: `Engine.create_story` and `Engine.add_story_note` give the owner's say lowering
  nothing at the story's home's people (`converted_score(Say.owner(), LOWERS_NOTHING,
  home_score(...))`); `link_story`, `unlink_story`, `merge_stories` and `move_story_members` hand
  the store the hub's stamp at the home's people (`rule_score(home_score(header.home, ...))`),
  which the store's later write narrows by (ADR-0433 §2); and `split_story` hands
  `rule_score(Placement())`, the hub's stamp at anyone, which narrows nothing. A home's people are
  the owner for either home (`home_people`). The story store's `create` mints a header with the
  score it is handed alone, its members' scores not taken in.
- **The page.** Two of the page's sections save by these members: "About you" (`#about`), by
  `set_profile_field`, `unpin_memory`, `remove_style_mark`, `accept_person_suggestion` and
  `dismiss_person_suggestion`, and "What I believe" (`#beliefs`), by `pin_memory`. No story member
  is on the page; the wire and the CLI carry all thirteen. The CLI's place commands take a required
  `--viewers` option, read by `_viewers_typed` in `interfaces/cli.py`: `me`, `providers` for the
  common providers, `anyone` alone, or identifiers.
- **Other members a command reaches.** `dismiss_notification` hands a held notification's later
  write the hub's stamp at the owner (`rule_score`), and `set_notification_preferences`' re-arming
  does the same; `unguard` writes the owner's say into a memory only where its derived placement is
  not `DERIVED`, which no record reaches during the build (its docstring, ADR-0431 §4:1).

**Words** are ADR-0420's, ADR-0433's and ADR-0436's: the build, the last lane, a later write, a
narrowing. **The thirteen** are the members §2's table names. **A decision** on a suggestion is its
acceptance or its dismissal. **The command's own stamp** is ADR-0420 §9:1's. A bare section
reference, such as §3:2, is to this decision.

## Decision

We will record, for lane PV, that the thirteen members each take the viewers as a required
parameter; that a command's own stamp goes into what it mints and into a pin or mark it removes;
that a later write to a story, the story a split mints and a suggestion's decision only narrow by
those viewers and take in none of the command's speakers, an accepted field carrying the suggestion's score; how those
viewers are read; how the page and the CLI ask, as the owner ruled; and what stays. We will also
say when each ends and what each changes against `main`.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §8 hold from this decision's merge, each until the moment §9 names for it and
> at the latest until the last lane, and decide nothing about the finished design.

> **Normative.** A lane building this decision changes no Protocol member's signature but the
> thirteen §2:2 names, adds no `core` type, field or stored shape, and changes the documented
> meanings §8 names as §8 has them.

### 2. Which members

> **Normative.** PV builds ADR-0420 §9:1 and §9:2, as this decision reads them, for the eleven
> `AssistantEngine` members ADR-0420 §15's row names and for
> `AssistantEngine.accept_person_suggestion` and `AssistantEngine.dismiss_person_suggestion`.

> **Normative.** Each of the thirteen gains the parameter the table below gives it, keyword-only and
> required with no default, in one triad change with `AssistantEngine`'s conformance suite and its
> canonical fake, the wire and the CLI carrying it from the person, and that change bumps
> `PROTOCOL_VERSION` where ADR-0124 §9:2 requires it (ADR-0420 §12:5).

> **Normative.** This decision is the merged record golden rule 5 and ADR-0015 §5 ask for before PV
> changes the thirteen members' signatures.

| `AssistantEngine` member | Its signature on `main` | It gains |
| --- | --- | --- |
| `create_story` | `(self, members: Sequence[StoryMember]) -> StoryOutcome` | `*, viewers: Viewers` |
| `link_story` | `(self, story_id: Identifier, members: Sequence[StoryMember]) -> StoryOutcome` | `*, viewers: Viewers` |
| `unlink_story` | `(self, story_id: Identifier, members: Sequence[StoryMember]) -> StoryOutcome` | `*, viewers: Viewers` |
| `merge_stories` | `(self, story_id: Identifier, into: Identifier) -> StoryOutcome` | `*, viewers: Viewers` |
| `split_story` | `(self, story_id: Identifier, members: Sequence[StoryMember], *, notes: Sequence[StoryNoteId] = ()) -> StoryOutcome` | `viewers: Viewers`, keyword-only |
| `add_story_note` | `(self, story_id: Identifier, text: NonBlankEncodableText) -> StoryNoteOutcome` | `*, viewers: Viewers` |
| `move_story_members` | `(self, story_id: Identifier, to: Identifier, members: Sequence[StoryMember] = (), *, notes: Sequence[StoryNoteId] = ()) -> StoryOutcome` | `viewers: Viewers`, keyword-only |
| `set_profile_field` | `(self, person_id: NonBlankEncodableText, *, field: ProfileField, value: EncodableText \| None = None) -> PersonModelEdit` | `viewers: Viewers`, keyword-only |
| `pin_memory` | `(self, person_id: NonBlankEncodableText, *, memory_id: NonBlankEncodableText) -> PersonModelEdit` | `viewers: Viewers`, keyword-only |
| `unpin_memory` | `(self, person_id: NonBlankEncodableText, *, memory_id: NonBlankEncodableText) -> PersonModelEdit` | `viewers: Viewers`, keyword-only |
| `remove_style_mark` | `(self, person_id: NonBlankEncodableText, *, mark_id: NonBlankEncodableText) -> PersonModelEdit` | `viewers: Viewers`, keyword-only |
| `accept_person_suggestion` | `(self, person_id: NonBlankEncodableText, *, suggestion_id: NonBlankEncodableText) -> PersonModelEdit` | `viewers: Viewers`, keyword-only |
| `dismiss_person_suggestion` | `(self, person_id: NonBlankEncodableText, *, suggestion_id: NonBlankEncodableText) -> PersonModelEdit` | `viewers: Viewers`, keyword-only |

The parameter is spelled as `AssistantEngine.set_starting_viewers` spells it, `viewers: Viewers`,
keyword-only, the form PA gave the place commands (#4085). ADR-0420 §15's row is unmarked, so it
binds no list of members (ADR-0089 §3:1); §9:1's "among them" names its list as examples, and the
two suggestion members write a `ProfileChange`, a `Pin` or a `PersonSuggestion`, records ADR-0417
§6 gives a score, by a person's command. §15's "Replaces" cell, `panel_score` and `PANEL_SAID`, is
inexact for the six story members, which score in the engine and its canonical fake (Context);
PV replaces that scoring too (§7:2).

**Members not added.** Searched for in `orchestration/engine.py`, the canonical fake and the
person panel: every member that hands a store a score. Beyond the thirteen, `dismiss_notification`
and `set_notification_preferences`' re-arming hand a held notification a later write by a person's
command, and `unguard` writes a memory's score by one; none is PV's (§12). `TaskManager.replace` is
no `AssistantEngine` member and has no production caller (ADR-0439 §7:4 and its note).

### 3. What a command writes

> **Normative.** Where one of the thirteen mints a record, `set_profile_field`'s change and the
> part it sets, `pin_memory`'s pin, `add_story_note`'s note and `create_story`'s header, its score
> is ADR-0420 §9:1's: the command's own stamp, the owner at `normal` with the viewers the command
> names, taken together with every score ADR-0417 §6's row for that record gives it.

> **Normative.** `unpin_memory` and `remove_style_mark` each change a stored record, each pin it
> removes and the mark it removes, and that record takes its stored score and the command's own
> stamp together (ADR-0420 §9:1, ADR-0417 §4:5).

> **Normative.** `link_story`, `unlink_story`, `merge_stories` and `move_story_members`, adding a
> member story among them, and `split_story` on the story it splits, are later writes to a stored
> story under ADR-0433 §2:1 and §2:2: the privacy each is handed is the viewers the command names,
> each narrows as ADR-0433 §2:1 has it, passed up as §2:2 has it, and each adds no speaker.

> **Normative.** The story `split_story` mints takes ADR-0436 §4:1's score: the score of the story
> it is split from, narrowed to the viewers the command names, and none of the command's speakers.

> **Normative.** For the writes §3:3 and §3:4 name, ADR-0420 §9:1's "adds to what it writes one
> stamp, the command's own" gives way, for the length of the build.

Each of the thirteen against ADR-0417 §6's row for what it writes:

| Member | What it writes | Mints or changes | Row, as later decisions leave it | Its score |
| --- | --- | --- | --- | --- |
| `set_profile_field` | A `ProfileChange`, and the part it sets; a pending suggestion of that field and value, decided | Mints; decides | `ProfileChange`: "the act or activation that wrote it"; a part, its change's (ADR-0419 §2:2) | §3:1; the suggestion §4:1 |
| `pin_memory` | A `Pin`; a pending pin suggestion of that memory, decided | Mints; decides | `Pin`: "the act or activation that wrote it" | §3:1; the suggestion §4:1 |
| `unpin_memory` | Each standing pin showing the memory, marked removed | Changes | `Pin`; ADR-0417 §4:5 | §3:2 |
| `remove_style_mark` | The `StyleMark`, removed | Changes | `StyleMark`; ADR-0417 §4:5 | §3:2 |
| `accept_person_suggestion` | The suggestion, decided; for a field, a `ProfileChange` and the part; for a pin, a `Pin` | Decides; mints | `PersonSuggestion`; ADR-0436 §2:1; ADR-0395 §3:6 | §4:1, §4:2, §4:3 |
| `dismiss_person_suggestion` | The suggestion, decided | Decides | `PersonSuggestion`; ADR-0436 §2:1 | §4:1 |
| `add_story_note` | A `StoryNote`; its story's header left as it is (ADR-0433 §2:3) | Mints | `StoryNote`: "the writing activation's score", a command's own stamp in its place (ADR-0420 §9:1) | §3:1 |
| `create_story` | A `StoryHeader` | Mints | `StoryHeader`: "the scores of the records it was made from" | §3:1 |
| `link_story` | The story, and every story holding it | Later write | ADR-0433 §2:2 | §3:3 |
| `unlink_story` | The same | Later write | ADR-0433 §2:2 | §3:3 |
| `merge_stories` | Both stories, and every story holding them | Later write | ADR-0433 §2:2 | §3:3 |
| `move_story_members` | Both stories, and every story holding them; the notes moved keep their scores | Later write | ADR-0433 §2:2 | §3:3 |
| `split_story` | The story split, and every story holding it; a new `StoryHeader` | Later write; mints | ADR-0433 §2:2; ADR-0436 §4:1 | §3:3, §3:4 |

**Why the story's later writes add no speaker.** A story header's derived home is still read
until the last lane, and a later write that took the command's stamp would give a story of the
shared things the owner as a speaker and move its home (ADR-0433's Context); ADR-0433 §2 holds the
union back for every later write, a command's among them. ADR-0433 §2:2 already hands "the privacy
of the score the write is given" where the write is not passed up; §3:3 says that privacy is the
command's viewers. The story a split mints is minted, not a later write (ADR-0436 §2's note), and
ADR-0436 §4:1 already gives it none of the writing score's speakers. So §3:3 and §3:4 read ADR-0433
and ADR-0436 as they stand, and only ADR-0420 §9:1 gives way (§3:5).

**`create_story`'s header.** ADR-0420 §9:1 takes the command's stamp together with "every score
ADR-0417 §6's row for that record has go into it, a story's records' ... among them", and the
`StoryHeader` row gives a header minted "the scores of the records it was made from": the member
episodes' scores. ADR-0433 §3:1 withholds only the row's "and of each write since"; a header's
score when minted is the row's (ADR-0433 §2's note). The store's `create` takes no member's score
on `main`, so this changes what is stored (§10's row S9). Its derived home stays the owner's domain,
since the command's stamp names the owner (ADR-0417 §9's derivations), which is the home `main`
gives a story the owner creates.

### 4. A suggestion's decision

> **Normative.** A decision on a suggestion by a person's command, by
> `accept_person_suggestion` or `dismiss_person_suggestion`, or by `set_profile_field` or
> `pin_memory` where it accepts a pending suggestion in the same write, narrows the suggestion's
> privacy to the viewers the command names as ADR-0436 §2:1 and §2:2 have it, and adds no stamp
> of the command's: only §2:1's stamps under the suggestion's own speakers and, where those cannot
> carry that privacy, §2:2's hold of the hub's, so the suggestion's persons, Unknown and their
> sureness are what they were before the decision.

> **Normative.** The change and the part an accepted field suggestion writes take the suggestion's
> score narrowed to the viewers the command names (ADR-0436 §2:1, §2:2) and no stamp of the
> command's, accepting being no review (ADR-0395 §3:6); for them ADR-0420 §9:1's "adds to what it
> writes one stamp, the command's own" gives way, for the length of the build.

> **Normative.** The pin an accepted pin suggestion makes is a pin `pin_memory` makes, scored by
> §3:1.

> **Normative.** For the suggestion a decision of §4:1 writes, ADR-0420 §9:1's "adds to what it
> writes one stamp, the command's own" gives way, for the length of the build.

**§4:1 is a reading of ADR-0437, and amends none of it.** It needs §4:4's record on ADR-0420
§9:1, under which a command adds its own stamp to every record it writes, a suggestion it decides
among them; ADR-0437 reads ADR-0436 §2:3 and does not withdraw that stamp. ADR-0437 §1:2 lets a narrowing write take in
"what its own row of ADR-0417 §6 or ADR-0395 §3 gives it, as built", and §1:3 has a write whose
rule gives it no other score take "none of the other record's speakers". Its Context says what was
built of an acceptance: "the suggestion's say and level stay, its state and instant being values
code sets". A decision sets values code sets, and such a write "added no one and lowered nothing"
(ADR-0395 §3:5, as `rule_score`'s documentation reads it), so it is no write that "by its own rule,
also takes a score in". That settles the open point issue #4079 names and closes the issue: the
store's decision, its canonical fake and the shared contract that requires the union are changed
to §4:1 (§8).

**§4:2 and §4:3, verified.** ADR-0395 §3:6, which stands, gives "a profile field the owner accepts
from a suggestion" the suggestion's say and level; ADR-0436 §2:1 names "an acceptance's change and
part and the suggestion" among the writes that narrow; and §2:3, as ADR-0437 §1 leaves it, lets them
take in none of the accepting score's speakers. ADR-0419 §2:2 gives the part its change's score.
Neither ADR-0395 §3:6 nor ADR-0436 §2:1 names a pin: §3:6 speaks of a profile field, and the
`Pin` row gives a pin "the score of the act or activation that wrote it". So the pin an accepted pin
suggestion makes takes the command's own stamp, as a pin `pin_memory` makes does, and as `main`
gives it the panel's score; the pin suggestion itself narrows by §4:1. §4:2 is what `main` builds,
`narrowed_to_the_meet` over the suggestion's score, save that the privacy handed is the command's
viewers in place of the owner alone.

**What this leaves true.** A field accepted from a suggestion only a stranger spoke carries the
suggestion's stamps alone: its derived say is a stranger's and its derived level none (ADR-0395
§3:6, `derived_level`), whatever the owner's viewers. It is shown or left out as ADR-0420 §9:5 has a
part holding Unknown: from PI-b, at the start of an activation only where that activation already
holds Unknown, and otherwise only by a read a model makes; before PI-b, as `ChosenBy.puts_in_front`
leaves out an item whose say holds a stranger the work's own inputs do not (ADR-0442 §11:1).

**Setting a field and accepting one differ, and the page offers both.** Setting a field by
`set_profile_field` is the owner's own act on the value, a review: its change and part carry the
command's own stamp alone (§3:1), whoever suggested the value, and a pending suggestion of that
value is decided by §4:1. Accepting a suggestion is no review: the field carries the suggestion's
voices, narrowed to the owner's viewers (§4:2). Setting a field to the value it already holds
changes and logs nothing (ADR-0338 §3:3), so it does not turn an accepted field into a reviewed
one, as ADR-0420 §9's note says of a field after a web page.

### 5. The viewers a command names

> **Normative.** The viewers a command names are anyone, or named viewers that, with each group
> resolved by §5:2, name the command's maker, the owner as built; named viewers that leave the maker
> out are refused before anything is written (ADR-0417 §4:3), and the maker is not added.

> **Normative.** A group the viewers name is resolved to its present members by the command's code
> when it fixes the stamp, so the stamp names no group (ADR-0417 §3:7), and a member added to the
> group later is not among an earlier write's viewers.

> **Normative.** A person the identity store holds no identity for is refused before anything is
> written (ADR-0429 §5:3), and a person `create_person` made may be named (ADR-0429 §5:1).

ADR-0417 §4:3 has a stamp whose speaker is not Unknown refuse "viewers that are named and do not
name that speaker". ADR-0433 §2:1's "that speaker added where ADR-0417 §4:3 forces it" speaks of a
narrowing stamp code builds under a record's own speakers, not of the viewers a person names on a
command. So "only me" is the owner alone, and "me and the common providers" the owner with
`group:common-providers`' present members (§6:2); a command naming that group alone, with no
owner, is refused. A group with no member when the command runs resolves to no one, so the owner
with that group is the owner alone. §5:2 is ADR-0420 §2:2's reading for a place's starting viewers,
applied to a command's stamp, as §2:2's last limb has it: "as ADR-0417 §3:7 has the code that fixes
a stamp resolve one".

### 6. How the page and the CLI ask

> **Normative.** Each section of the hub's page that saves something by a command gets one choice,
> "Who can see what I save here", of three: only me; me and the common providers; anyone; with
> nothing preselected, the section's save controls disabled until one is picked, and the pick
> applying to every save in that section until it is changed. The owner, 2026-12-08, to this
> proposal put against asking on every save: "Yes that works".

> **Normative.** On the page and in the CLI, "only me" is the owner alone, "me and the common
> providers" is the owner with `group:common-providers` resolved as §5:2 has it, and "anyone" is
> anyone.

> **Normative.** The page holds each section's pick on the device and sends it with each command;
> the hub stores no pick and fills none in (ADR-0420 §9:2).

> **Normative.** The CLI's command for each of the thirteen takes a required `--viewers` option,
> with no default, in the form the CLI's place commands take it from #4085: `me`, `providers`,
> `anyone` alone, or identifiers, comma-separated.

§6:1 is the owner's; §6:2 to §6:4 are the coordinator's readings beside it (§13). On `main` the two
sections that save by these commands are "About you" and "What I believe" (Context); no story member
is on the page, so the story commands are asked for viewers by the CLI and the wire alone. This
answers ADR-0420 §19's first question only as far as §6:1 goes: no default is ruled, and a section
with no pick saves nothing. A pick held on one device is not held on another, and the hub, which
stores none, cannot tell a pick from one typed for the one save.

### 7. What stays

> **Normative.** ADR-0420 §9:3's values, a place's setting, a row and a kind's audience, take no
> viewers from PV.

> **Normative.** From PV, `panel_score` and `PANEL_SAID` are read by none of the thirteen, and none
> of them scores what it writes from a home's people (`home_score`), in the engine or in its
> canonical fake.

> **Normative.** The deploy's seventh step (ADR-0420 §14) sets the profile name again by
> `set_profile_field` with the viewers the owner names at that step.

PV lands before the last lane, on either side of PI's changes, PO, PT and PW, as ADR-0442 §2:3
has it; this decision leaves that order as it is. ADR-0442 §2:4 holds until PV: what a command
writes from the page keeps `panel_score`'s stamp until then.

### 8. The person-model store's documented meaning

> **Normative.** From the change that builds §4, the documented meaning of each `PersonModelStore`
> member in the table below changes as §4 has it: a suggestion the member decides narrows to the
> privacy of the score it is handed, as ADR-0436 §2:1 and §2:2 have it, and takes in no stamp of
> that score, and, for `accept_suggestion`,
> the change and the part a field suggestion writes are as §4:2 gives them; each with its
> conformance suite and its canonical fake, in one triad change with the store, and no member's
> signature changes.

> **Normative.** This decision is the merged record golden rule 5 and ADR-0015 §5 ask for before
> that change.

| Protocol member | Its documented meaning on `main`, quoted |
| --- | --- |
| `PersonModelStore.set_field` | "every pending field suggestion of that field and value is marked accepted (§8:9), each taking its score and ``score`` together" |
| `PersonModelStore.add_pin` | "A pin marks every pending pin suggestion of that memory accepted in the same step (§8:9), each taking its score and ``score`` together (ADR-0417 §4:5)." |
| `PersonModelStore.accept_suggestion` | "Either marks the suggestion, and every pending one equal to it, accepted (§8:9), each taking its score and ``score`` together (ADR-0417 §4:5)" |
| `PersonModelStore.dismiss_suggestion` | "The suggestion dismissed takes its score and ``score`` together (ADR-0417 §4:5)." |

`accept_suggestion`'s change and part already read as §4:2 has them ("no speaker but the hub is
added to it"); what changes there is the suggestions it decides. The store cannot tell a
command's decision from a work's: a field a work sets on a yes, by `set_field`, also decides a
pending suggestion of its value. §8:1 gives the store the one reading for every write that decides
a suggestion, since ADR-0436 §2:1 names "an acceptance's ... suggestion" whoever accepts it and
ADR-0437's Context reads the built acceptance so; for a work's write that is the same reading, not
a ruling of its own (§13). Where §4 is built, in PV's engine change or a change of its own beside
it, is PV's brief's (§12).

### 9. What ends when

| Clause | Ends |
| --- | --- |
| §2:1, §2:3 | When PV's change to the thirteen merges; the signatures stay as changed |
| §2:2 | The same; the parameter stays |
| §3:1, §3:2 | With a build of ADR-0422, for the maker and the sureness (ADR-0422 §1:3), and at the latest the last lane |
| §3:3, §3:5 for the later writes | With ADR-0433 §2 for the story store (ADR-0433 §1:2), and at the latest the last lane |
| §3:4, §3:5 for a split's new story | With ADR-0436 §4, at the latest the last lane |
| §4:1, §4:2, §4:4 | With ADR-0436 §2, at the latest the last lane |
| §4:3 | With §3:1 |
| §5 | With a build of ADR-0422, for the maker, and at the latest the last lane |
| §6 | When PV merges, for what it builds; the page and the CLI stay as built until a decision changes them, a default given by the owner among them |
| §7:1 | At the latest the last lane |
| §7:2 | When PV merges; what it removed stays removed |
| §7:3 | With the deploy |
| §8 | When the change that builds §4 merges, for what it documents; the documented meanings stay as changed |

### 10. What changes against `main`

Each row is a case where a stored score, or what a model is shown, changes as PV lands, marked with
one of: *only narrows what is shown*; *something is now shown that was not*; *a read that returned
a record returns none*; *cannot occur*; *test-only*; *moves nothing shown*. "ADR-0420's own" says
whether ADR-0420's text lists the change; such rows are listed so they are seen, not ruled here.

**Writing.** O is the owner's stamp at the owner alone, `normal`, what `panel_score` gives; C(v)
the command's own stamp with the viewers v; "me" the owner alone, "me and the providers" the owner
with the common providers' members when the command runs, "anyone" anyone. Where a privacy "covers"
or a record is "shown", it is from PI-b, by ADR-0420 §6:3; before PI-b every one of these records
is shown to an owner's work in a default chat or a sensitive one alike (ADR-0442 §14's row B1's
`main` column), and, chosen "anyone", from PI-a to a work with an unidentified sender too (ADR-0442
§14's row A1).

| Row | Member: what it writes | `main` | After PV: only me | Me and the common providers | Anyone | Mark | Rests on | ADR-0420's own |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| S1 | `set_profile_field`: the change and the part | O | C(me), the same as O | C(me and the providers) | C(anyone) | Only me: moves nothing shown. The others: something is now shown that was not, in a default chat from PI-b, and chosen anyone in every place within the ceiling | §3:1 | Yes: §9:1 |
| S2 | `pin_memory`: the pin | O | C(me) | C(me and the providers) | C(anyone) | As S1, the pinned memory still shown only where its own privacy covers (ADR-0420 §9's note) | §3:1 | Yes: §9:1 |
| S3 | `unpin_memory`: each pin removed | Its score and O | Its score and C(me) | Its score and C(me and the providers) | Its score and C(anyone) | Moves nothing shown: a removed pin is shown nowhere (ADR-0338 §4:7) | §3:2 | Yes: §9:1 |
| S4 | `remove_style_mark`: the mark | Its score and O | Its score and C(me) | Its score and C(me and the providers) | Its score and C(anyone) | Moves nothing shown: a removed mark marks nothing | §3:2 | Yes: §9:1 |
| S5 | Every decision of §4:1: the suggestion | Its score and the deciding score together: the owner added as a speaker, so a suggestion only a stranger spoke derives `normal` (#4079) | Narrowed to the owner alone, no stamp of the command's, a hold of the hub's where the suggestion's speakers cannot carry it | Narrowed to the owner and the providers, the same | Its privacy as it stood, nothing added | Moves nothing shown: a decided suggestion is read outside the store by the domain export alone; its derived say and level stay the suggestion's | §4:1, §4:4; §8 | No: §9:1 would add C(v); superseded for it (§4:4) |
| S6 | `accept_person_suggestion`, a field: the change and the part | The suggestion's score narrowed to the owner alone, no accepter's stamp | The same | The suggestion's score narrowed to the owner and the providers | The suggestion's score, unnarrowed | Only me: moves nothing shown. The others: something is now shown that was not, where the suggestion's privacy is wider than the owner alone | §4:2 | No: §9:1 would add O; superseded for it |
| S7 | `accept_person_suggestion`, a pin: the pin | O | C(me) | C(me and the providers) | C(anyone) | As S2 | §4:3 | Yes: §9:1 |
| S8 | `add_story_note`: the note | O | C(me) | C(me and the providers) | C(anyone) | As S1; the story's header is left as it is (ADR-0433 §2:3), so a note wider than its story is reached only through that story where the story is held | §3:1 | Yes: §9:1 |
| S9 | `create_story`: the header | O alone | C(me) and each member episode's score | C(me and the providers) and each member episode's score | C(anyone) and each member episode's score | Only me: only narrows what is shown, where a member's privacy names fewer than the owner. The others: something is now shown that was not, up to the narrowest member's privacy; the header also takes its members' speakers, its derived home staying the owner's domain | §3:1 | Yes: §9:1's "a story's records'" and ADR-0417 §6's `StoryHeader` row |
| S10 | `link_story`, `unlink_story`, `merge_stories`, `move_story_members`: each story changed and each holding it | Narrowed to the hub's stamp at the owner (`rule_score`), no speaker added | Narrowed to the owner alone, no speaker added | Narrowed to the owner and the providers | Not narrowed | Only me: moves nothing shown, the derived reach the same. The others: something is now shown that was not, where the story was wider than the owner alone | §3:3 | No: §9:1 would add C(v); superseded for them |
| S11 | `split_story`: the story split, each holding it, and the new story | Narrowed to anyone: nothing narrows; the new story its source's score | Each narrowed to the owner alone, the new story the source's so narrowed; no speaker added | Narrowed to the owner and the providers | As `main` | Only me, and me and the providers: only narrows what is shown. Anyone: moves nothing shown | §3:3, §3:4 | No: §9:1 would add C(v); superseded for them |

**What a default chat is shown of a page save**, a profile field or a pin saved on the page. A
default chat's present privacy names the common providers' present members beside the owner, and a
line chat's its carrier (ADR-0420 §8:6, ADR-0424 §3:1); a hub chat has no carrier (ADR-0420 §8:3).
The column "After PV, before PI-b" occurs only where PV merges before PI-b.

| Row | The section's pick | Before PV | After PV, before PI-b | After PI-b | Mark against `main` and PI-b | Rests on |
| --- | --- | --- | --- | --- | --- | --- |
| D1 | Only me | Shown until PI-b, every page save being the owner's alone (ADR-0442 §2:4, row B1); not shown after it | Shown | Not shown; shown in a sensitive chat at the owner alone and in a work the ask made narrower | As ADR-0442's row B1 has it: only narrows what is shown, at PI-b | §6:2; ADR-0420 §6:3 |
| D2 | Me and the common providers | As D1 | Shown | Shown where the present privacy names no one the save's viewers do not: in a hub chat made a default chat, and in a line chat whose carrier is among the common providers (ADR-0420 §14's fifth step), while the group's members are those it had when the save was made; a provider added since hides it there (ADR-0420 §19's fifth question), a sensitive chat still reading it | Something is now shown that was not, against PI-b without PV | §5:2, §6:2; ADR-0420 §6:3 |
| D3 | Anyone | As D1 | Shown | Shown, within the ceiling and the work's bounds by sender | Something is now shown that was not, against PI-b without PV | §6:2; ADR-0420 §6:3, §6:7 |

**Changes that move nothing shown:**

- Every choice before PI-b and PI-a, for an owner's work: the sight sees by home before PI-a, and a
  record holding the owner's stamp is of the owner's domain (ADR-0417 §9's derivations), as every
  page save on `main` is; the floor keeping leaves entities out, so the providers in a privacy
  change no floor.
- A record a work writes: §3 and §4 touch a person's command alone, and a work's writes keep what
  ADR-0438 gives them, save the suggestion a work's write decides (S5, §8's note).
- A story's notes moved by `move_story_members`: each keeps its score, as built.
- A place's setting, a row and a kind's audience (§7:1).

### 11. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession on ADR-0420's status line and
> in a dated header note there, atomically with this ADR under ADR-0070 and ADR-0082, preserving
> its ratified body; the replacement takes effect on this ADR's ratification.

| Clause | How this decision reads or changes it | Where |
| --- | --- | --- |
| ADR-0420 §9:1, in *adds to what it writes one stamp, the command's own* | **Partially superseded** for the length of the build: for a later write to a stored story, the story a split mints, a suggestion a command decides, and the change and part an accepted field suggestion writes | §3:5, §4:2, §4:4 |
| ADR-0420 §9:1's other limbs; §9:2 | Applied: the thirteen take the viewers, required, with no default; the maker the owner, at `normal` | §2, §3:1, §3:2, §6 |
| ADR-0420 §9:3 | Stands | §7:1 |
| ADR-0420 §15's row and its "Replaces" cell; §17's first item | Read: unmarked; two members beyond the row; the story members' scoring | §2's note |
| ADR-0420 §14's seventh step | Applied | §7:3 |
| ADR-0420 §19's first question; ADR-0424's note on §19 | Answered as far as the owner's sentence goes: no default ruled | §6 |
| ADR-0420 §2:2; ADR-0417 §3:7, §4:3; ADR-0429 §5:1, §5:3 | Applied: groups resolved, the maker named, unheld persons refused | §5 |
| ADR-0433 §2:1, §2:2, §2:3 | Applied: the command's viewers are the privacy a later write is handed | §3:3 |
| ADR-0436 §4:1 | Applied: a split's new story | §3:4 |
| ADR-0436 §2:1 to §2:3; ADR-0437 §1; ADR-0395 §3:5, §3:6 | Applied and read; they stand | §4, §8 |
| ADR-0417 §6's rows, §4:5; ADR-0419 §2:2 | Applied | §3's table, §4:2 |
| ADR-0442 §2 | Stands until PV, as its §13 has it | §7's note |
| ADR-0422 §1:3 | Stands, reading ADR-0420 §9:1 as its status line records it | §9 |
| ADR-0376 §6:3 | Applied: the maker the owner | §3:1 |
| ADR-0439 §7:4 | Stands: `TaskManager.replace` is not PV's | §2's note |
| ADR-0414 §2:6 | Read through ADR-0420 §9's note: a command arrives in no place, so it names its viewers | §5 |

ADR-0420 takes the record because a reader holding §9:1 alone would give a later write to a story,
a split's new story, a decided suggestion and an accepted field the command's own stamp, which
§3:5, §4:4 and §4:2 withhold.
No other sentence becomes false (ADR-0082 §1). ADR-0433 §2, ADR-0436 §2 and §4, ADR-0437 §1 and
ADR-0395 §3:6 are what §3 and §4 apply, and they gain nothing and lose nothing. ADR-0422 §1:3 cites
§9:1, and a citation reads a clause with the decisions that replace it (ADR-0070 §4). ADR-0442 §2:4
holds until PV. ADR-0420 §15's row is unmarked (ADR-0089 §3:1), so adding two members to it makes
none of its sentences false.

### 12. What this decision leaves to others

- **PV's brief**: how PV is cut, the engine's triad and §8's store triad in one change or two; every
  name, module and test; the page's wording and layout of the choice, and where the device holds a
  pick (§6:3).
- **The owner**: a default for the viewers a command names, which ADR-0420 §19's first question
  still asks (§6's note).
- **The last lane, for a notification's later write.** `dismiss_notification` and
  `set_notification_preferences`' re-arming are not PV's and take no viewers: each stays a later
  write under ADR-0433 §2:4, scored as built, until the last lane. As the coordinator's reading for
  that lane, and no clause for PV: when the last lane retires the types that score is built from,
  such a write is handed the notification's own privacy, so it narrows nothing and adds no speaker.
- **`unguard`**: it writes nothing during the build (ADR-0431 §4:1) and is not PV's; what it
  becomes over stamps is ADR-0431 §8's later decision.
- **A build of ADR-0422**: a command's maker and sureness by its rows (ADR-0422 §1:3), which ends
  §3:1, §3:2 and §5 for the maker.
- **The finished design**: a header taking every write's speakers, a split's new story, a note's
  write narrowing its story, and a suggestion's decision once ADR-0436 §2 ends (ADR-0433 §6,
  ADR-0436, ADR-0417 §6).
- **A profile vouch, and re-reviewing an accepted field**: parked (ADR-0420 §18); setting a field
  to the value it holds logs nothing (§4's note).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rulings do not name.

### 13. Whose each point is

**The owner's**, verbatim: how the page asks, "Yes that works" (2026-12-08, to the coordinator's
proposal: each section that saves by a command gets one choice, "Who can see what I save here", of
three, nothing preselected, the save controls disabled until one is picked, the pick applying to
every save in that section until changed; the alternative put being to ask on every save), which
§6:1 records; and the build, "do the one build, no milestone needed" (2026-12-06).

**The coordinator's rulings**, 2026-12-08:

- In the lane's brief: the thirteen members and their required parameter as one triad change (§2:1,
  §2:2); the later writes to a story adding no speaker and the record on ADR-0420 §9:1 (§3:3, §3:5);
  a suggestion's decision as a reading of ADR-0437, closing #4079 (§4:1); the viewers a command
  names (§5); the readings beside the owner's ruling (§6:2 to §6:4); and what stays (§7).
- Withdrawn and given anew after the lane stopped on them: the brief put "a split's new story"
  among the records a command mints with its own stamp, against ADR-0436 §4:1, and gave the part an
  accepted field suggestion writes the command's own stamp, against ADR-0395 §3:6 and ADR-0436 §2:3
  as ADR-0437 §1 leaves it. The lane proposed and the coordinator ruled: all of `split_story` adds
  no speaker (§3:3, §3:4); the command's own stamp goes into the four mints §3:1 names and into
  `unpin_memory`'s and `remove_style_mark`'s changes (§3:1, §3:2), as the lane placed them; and the
  accepted field carries the suggestion's score narrowed, no stamp of the command's (§4:2), with §4's
  note on what it leaves true and on setting against accepting.
- On the lane's report: viewers leaving the maker out refused, not added to (§5:1); the members
  beyond the thirteen and the last lane's reading for a notification (§12); and the story members'
  scoring and ADR-0420 §15's inexact cell (§2's note).

**Found by the first review round**, and recorded as what the rulings already require, not a ruling
of its own: §4:1's wording, which lets ADR-0436 §2:2's hold of the hub's in, and §4:4, the record on
ADR-0420 §9:1 for a decided suggestion, without which §4:1 and §9:1 would conflict.

**This decision's own:** every wording; the "As built" account; the parameter's spelling and place
(§2's table); the table of each member against its row (§3); the reading of `create_story`'s header
(§3's note); §4:3 and the verification beside it; §5's note on an empty group; the reach of §8:1 to
a work's decision of a suggestion, a reading of ADR-0436 §2:1 and ADR-0437 for every write; §8's
table; §9's endings; §10's rows; and the record of §11.

## Consequences

- PV can be briefed and reviewed against merged text: which thirteen members change, what each
  writes, and what the page and the CLI ask.
- **What a person decides on the page now reaches the default chats.** From PV with PI-b, a field or
  a pin saved "me and the common providers" or "anyone" is shown in a default chat, where every page
  save until PV is the owner's alone and shown there only until PI-b (§10's rows D1 to D3).
- A suggestion the owner decides keeps its own voices, so deciding no longer raises a stranger's
  suggestion to `normal` (#4079), and a field accepted from it stays a stranger's: shown only where
  ADR-0420 §9:5 lets a part holding Unknown in. To give a field the owner's own voice the owner sets
  it, not accepts it.
- A story the owner links, moves, merges, unlinks or splits narrows to the viewers named and gains
  no speaker; a story the owner creates takes its members' scores.
- Harder: thirteen signatures change at once, with the wire, the CLI and the page, and four
  documented meanings of the person-model store.
- **Revisit** if a second person is admitted (§5, ADR-0417 §9's derivations), if the owner gives a
  default (ADR-0420 §19), with a build of ADR-0422, or if the build is deployed before the last
  lane.

## Alternatives considered

- **Leave the two suggestion members on the built stamp until the last lane (for §2).** The page
  would ask for viewers on every save but a decision, which would keep `panel_score` read past PV
  and keep #4079's union, a stranger's suggestion deriving `normal` once decided.
- **The command's own stamp on every write (for §3).** It reads ADR-0420 §9:1 whole, but gives a
  story of the shared things the owner as a speaker on a link and moves its derived home while that
  home is still read (ADR-0433's Context), and gives a split's new story the speaker ADR-0436 §4:1
  withholds.
- **Taking the decider in, as built (for §4).** The suggestion takes the owner's stamp, so its
  derived level rises from none to `normal` (#4079), against ADR-0437's reading of the built
  acceptance; and taking it into the accepted field as well would make accepting a review, against
  ADR-0395 §3:6.
- **Asking on every save (for §6).** Put to the owner beside the per-section choice, which the
  owner took.
