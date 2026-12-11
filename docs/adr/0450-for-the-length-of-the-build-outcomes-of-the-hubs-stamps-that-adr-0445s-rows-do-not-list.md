# 450. For the length of the build, outcomes of the hub's stamps that ADR-0445's rows do not list

- Status: Proposed
- Date: 2026-12-11
- Scope: lane PT-a, the hub's stamps (ADR-0445 §2:2; draft PR #4134), and what its change does
  that ADR-0445 §2's note and §13's rows 17 and 18 do not name, holding for the length of the build
  alone. It states its status and scope (§1); a story narrowed after it was started (§2); the
  reason an approval's work is told where its asking could not be read (§3); what the owner's
  inspection and export print (§4); the rows (§5); earlier decisions (§6); what it leaves (§7);
  and whose each point is (§8).
- Authorization: the coordinator's rulings of 2026-12-11, given to lane PT-a after a pre-review of
  its draft and to the lane that wrote this decision, which the coordinator assigned 0450 (§8). The
  work is owner-directed and under no milestone. No owner sentence is quoted and none was asked:
  **every rule below is the coordinator's ruling, and every wording this decision's own** (§8).
- **A decision only.** It changes no Protocol, type, field, store, stored shape, wire frame or
  code, and adds no rule to what PT-a builds: it records what follows from it, so that PT-a's
  reviewers read merged text.
- **Partially supersedes** ADR-0445 (§2:2's *and nothing is shown or offered differently* and
  §2:6's *PT-a adds values that move no outcome*, §6), and amends its unmarked text: §2's note
  *What PT-a changes* and §13's rows 17 and 18 (§6).

## Context

ADR-0445 §2:2 has PT-a add the hub's stamp, `HUB_STAMP`, to every activation's score as kept
steps, and says "nothing is shown or offered differently"; §2:6 says "PT-a adds values that move no
outcome"; §2's note ends "That is the whole of it, so PT-a alters nothing a call does, what is sent
or what a model is shown"; §13's row 17 marks the check's added voice "Test-only (a record's
content)", and row 18 says of every write's score "no derived value moves; holders gain
`entity:hub`". A pre-review of PT-a's draft found three outcomes those sentences do not cover. The
coordinator ruled each; this decision names them.

**As read**, on PT-a's branch at `a5047635c` (three commits on `main` `89aaa7be6`) and on `main` at
`6a387e860`:

- **The change.** `ActivationState.activation_score` takes in `HUBS_SHOWN`, one kept step at
  `HUB_STAMP` for each source ADR-0445 §2:2 and §6:3 name, from admission. Every activation's score
  already holds a stamp of another speaker, its trigger's. `authorizer._unknown_alone` reads a voice
  the check skipped as no other. Nothing else in `src/` changes.
- **The narrowing.** `narrowed_to` takes, for each speaker a score holds, a stamp of that speaker
  with the viewers narrowed to (`speakers_under`), and a stamp whose speaker is not Unknown "refuses
  viewers that are named and do not name that speaker" (ADR-0417 §4:3). So where a score's one
  speaker is not Unknown, the narrowed privacy keeps that speaker; where it has two or more, or
  Unknown among them, it is the exact meet. `SqliteStoryStore._narrow` narrows a stored header so
  for ADR-0433 §2:2's later writes. The other narrowings of a stored record take
  `narrowed_to_the_meet`, which gives the exact meet with or without the hub's stamp: memory's
  `taken_with`, a conversation reply, the person model's two, a replacing task and a split's new
  story. A notification is admitted outside any work at `rule_score`, which holds the hub, so its
  `narrowed_to` is as on `main`. An episode's write at none (`ActivationState.episode_score`) keeps
  `privacy_of` of what it is built from, which the hub's stamp does not move.
- **The check.** `check_authority` skips a voice that is an entity's, not a requester's, at
  `normal`, and trusted by every requester (ADR-0418 §6:3); a requester trusts the hub whatever it
  is, and Unknown and an entity trust no other entity (§6:4). So the hub's voice is skipped in every
  check, and with Unknown the only requester it is the one voice that can be. A person's own voice
  is never skipped.
- **The reason.** ADR-0382 §4:4 says that where the asking activation can be read neither by its
  running state nor by its episode, a text the place list allows is not done, "its reason saying
  that where the request was asked could not be read". The authorizer tells that reason only where
  the call was refused as `_NOT_GRANTED`, `_unknown_alone` holds and `_asked_unread` holds; planning's
  next round is shown it (ADR-0306 §4:9).
- **What a person reads.** `assistant episodes show` prints each check's voices
  (`episode_inspection._authority_lines`) and then the record as JSON; `assistant export` writes the
  export's JSON projection, each record with its score. The page renders no check, score or stamp
  (`app.js`'s holders are a belief's supports), and the trace store holds neither.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will record three outcomes of PT-a beyond ADR-0445 §2's note and §13's rows: a story the
owner's work started, narrowed later to viewers that leave the owner out, loses the owner from its
privacy; an approval's work whose asking could not be read is told why in every round; and the
owner's inspection and export print the hub's stamp. Each narrows or changes only words, and none
makes a record visible to anyone its stamps exclude or turns a refusal into an ask.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §4 bind PT-a's lane, hold from this decision's merge for the length of the
> build and at the latest until the last lane, describe what the hub does from PT-a's merge, and
> decide nothing about the finished design.

> **Normative.** This decision adds no rule to what ADR-0445 §2:2 has PT-a build, and changes
> neither `narrowed_to`, the story store nor the check.

### 2. A story narrowed after it was started

> **Normative.** From PT-a, a later write that narrows a stored story (ADR-0433 §2:2) to viewers
> that leave the owner out gives a story whose header holds the owner and the hub's stamp alone the
> meet of its privacy and those viewers, no one where they are no one, where `main` gives a story
> whose header holds the owner alone the owner (ADR-0417 §4:3); that outcome is accepted, a
> narrowing that never widens who may see the story.

**Why it follows.** Every story a work starts takes in the activation's score (ADR-0438 §3:1), so
from PT-a its header holds `HUB_STAMP` beside its starter's stamps, and `narrowed_to` keeps no lone
speaker among the viewers (Context). `main` already narrows so a story whose starting work had been
shown a block the hub holds; PT-a makes it uniform. Evaluated: through the real story store, by
PT-a's `test_a_story_narrowed_later_to_viewers_leaving_the_owner_out_keeps_no_one` (`main`'s
header: privacy the owner; PT-a's: no one); and, by this lane, `narrowed_to` and
`narrowed_to_the_meet` from `core` on `main`, for a score of the owner alone, of the owner beside
`HUB_STAMP`, of Unknown alone and of an entity alone, each narrowed to no one, to an entity, to
another person, to the owner and to anyone: `narrowed_to` differs only where the score's one
speaker is not Unknown, and `narrowed_to_the_meet` never differs.

**Where it is reached.** It needs a narrowing whose viewers leave the owner out. A command's own
record cannot hand a story such viewers (`command_score`, ADR-0443 §5:1). It is reached on two
routes, each read and neither driven:

- **ADR-0448 §3:1's fault:** an owner's work shown a block whose reading is missing has a mark of
  no one, and its link into its own story narrows that story to no one.
- **Until PI-a merges, an owner's work shown a record whose privacy names neither the owner nor
  anyone** (ADR-0442 §14's row A4). Such a record exists only where the owner's own command has set
  a place's or a connection's starting viewers to leave the owner out (`set_starting_viewers` asks
  only that they cover the place's audience with its carrier). On `main` the owner's sight holds it
  by its derived home, the shared things (`SightBound.homes_seen`), a fetch of it is kept back by no
  cut in a work with a sender (`cut.kept_back`), and its reach is no one (`derived_reach` leaves
  entities out), so the work's mark is no one with no fault. The route closes when PI-a merges,
  since from then the owner's sight does not hold such a record (row A4).

**This decision's own readings, not rulings:**

- **ADR-0448 §3:3's fault**, an input admitted where its place's settings could not be read, does
  not reach a story of the owner's through a link: for an event's work, PT-a's root test shows the
  link refused as of another home before the store is asked
  (`story_links._Writes._of_another_home`). Whether that fault reaches such a story otherwise is
  not established.
- **A story an entity's work starts** already narrows exactly on `main`: it holds Unknown beside
  the entity, an entity's say being a stranger's (`sender_said`, converted as Unknown by ADR-0417
  §9).

**What was not reached.** PT-a's lane did not reach the difference through the composition root on
the two routes it tried: an event admitted at no one has its link refused as above, and on the
root's ordinary route a story's header already holds the hub's stamp on `main`, the turn that
starts it having been shown an earlier turn. No path to a header holding the owner alone was
shown in production; this decision claims none.

**When it ends.** With the last lane at the latest, or earlier with a decision on whether the hub
counts as a speaker for ADR-0417 §4:3's rule (§7).

### 3. The reason an approval's work is told where its asking could not be read

> **Normative.** From PT-a, `authorizer._unknown_alone` reads a voice the check skipped as no other
> voice (ADR-0418 §6:3), so an approval's work whose asking activation could not be read, refused a
> text its place list allows, is told ADR-0382 §4:4's reason in every round, where `main` told it
> "nothing allows it for whom this work acts for" in a round whose check held the hub's voice.

**Why it follows.** Every check from PT-a holds the hub's voice, skipped, so `main`'s predicate,
Unknown's voice and no other, would never hold, and ADR-0382 §4:4's reason would be told in no
round. On `main` a round after such a work was shown an own-outcome result, a ticket or a task
listing already held the hub's voice, and was told "nothing allows it"; from PT-a it is told "where
the request was asked could not be read, so this message is not sent". Evaluated by the pre-review
of PT-a on `main`'s build, an expiry at none shown a result that held nothing; PT-a's
`test_an_approvals_work_with_its_asking_unread_still_says_so` fails without the reading.

**It widens nothing.** No verdict moves: the reading is consulted only after the call was refused.
With Unknown the only requester, the one voice a check can skip is the hub's (ADR-0418 §6:4); a
person's own voice is never skipped and is not Unknown, so with a person among the requesters the
predicate is false on `main` and from PT-a alike; an entity requester's voice is checked and is not
Unknown. **When it ends:** with the last lane at the latest.

### 4. What the owner's inspection and export print

> **Normative.** From PT-a, the owner's `assistant episodes show` prints in every check a line for
> the hub's voice, skipped, and the record as JSON with the hub's stamp in its score and its checks,
> and `assistant export` writes the hub's stamp in the score of each record a work wrote; that is
> accepted.

**Why it follows.** `_authority_lines` prints every voice the record holds, `_voice_text` renders
the hub's as `Voice of "entity:hub", at normal: skipped, a trusted entity's`, and both JSON
projections print a record whole. Nothing derived from a score moves (ADR-0445 §2's note), so no
other line moves. Read, not run. **When it ends:** with the last lane at the latest.

### 5. The rows

Each row is a case where PT-a gives otherwise than `main`, beyond ADR-0445 §13's rows 17 and 18, in
production composition with one person admitted. No row makes a record visible to anyone its
stamps exclude, and no row turns a refusal into an ask.

| Case | `main` | PT-a | Mark | Reached | Rests on | Read or evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| A stored story whose header holds the owner alone on `main`, narrowed later to viewers that leave the owner out | Its privacy the owner | The meet: no one where the viewers are no one | Only narrows | On ADR-0448 §3:1's fault; until PI-a merges, also by an owner's work shown a row-A4 record, which needs the owner's own command to have set viewers that leave the owner out; both read, not driven; not through the root on the two routes PT-a's lane tried | §2; ADR-0417 §4:3; ADR-0433 §2:1, §2:2; ADR-0438 §3:1 | Evaluated through the real story store and in `core`; the reach read |
| An approval's work whose asking activation could not be read, a text its place list allows refused, in a round whose check holds the hub's voice | Told "nothing allows it for whom this work acts for" | Told "where the request was asked could not be read, so this message is not sent" | Something a model is shown moves, on the asked-unread fault path alone; no verdict moves | On that fault path | §3; ADR-0382 §4:4; ADR-0418 §6:3, §6:4 | Evaluated by the pre-review; read here |
| `assistant episodes show`, each check | The start's voices | One more line, the hub's voice, skipped; the JSON's score and checks hold the hub | Something a person is shown moves; nothing derived moves | Every check, every record a work wrote | §4; ADR-0445 §13's row 17 | Read |
| `assistant export`, each record a work wrote | Its score | Its score with the hub's stamp | Something a person is shown moves; nothing derived moves | Every such record | §4; ADR-0445 §13's row 18 | Read |

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession on ADR-0445's status line
> and in a dated header note there, and its amendment in a dated header note alone, atomically with
> this ADR under ADR-0070 and ADR-0082, preserving ADR-0445's ratified body; both take effect on
> this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0445 §2:2's *and nothing is shown or offered differently* | Partially superseded: a model is shown a different reason on the asked-unread fault path (§3). Read with §2's note, "shown" is what a work is shown and offered, so §4's lines for a person do not make it false | §3 |
| ADR-0445 §2:6's *PT-a adds values that move no outcome* | Partially superseded: a later-narrowed story's privacy and a work's reason move (§2, §3) | §2, §3 |
| ADR-0445 §2's note *What PT-a changes*, its *That is the whole of it ... what a model is shown*; §13's row 17's mark *Test-only (a record's content)*; row 18's *no derived value moves* | Amended: unmarked text (ADR-0089 §3:1) that §2 to §4 make false or incomplete; §5's rows stand beside them | §5 |
| ADR-0445 §2:2's other limbs, §2:3 to §2:5, §6, §12 and every other row of §13 | Stand | — |
| ADR-0417 §4:3; ADR-0433 §2:1, §2:2; ADR-0436 §2 | Applied, unchanged: `narrowed_to` and `narrowed_to_the_meet` as merged | §2 |
| ADR-0438 §3:1 | Applied: a story a work starts takes in the activation's score | §2 |
| ADR-0448 §3:1, §3:3; ADR-0442 §14's row A4 | Applied: where a mark leaves the owner out | §2 |
| ADR-0382 §4:4; ADR-0418 §6:3, §6:4 | Applied: §3's reading brings the reason to §4:4's text | §3 |
| ADR-0443 §5:1 | Applied: a command's own score takes the owner in | §2 |

**Why ADR-0445 takes a record, and in which form.** ADR-0082 §1's test: a reader holding ADR-0445
alone would hold PT-a to showing nothing differently and moving no outcome, which §2:2 and §2:6 state
in marked clauses, and §3 and §2 make each false in a case, so they are partially superseded in that
case alone. §2's note and rows 17 and 18 are unmarked and supply no obligation (ADR-0089 §3:1); they
state as fact what PT-a changes, and §2 to §4 make that statement false, so they are amended under
ADR-0070 §1, changing no decision. The line takes the leading `Partially superseded by` token, so
under ADR-0082 §2 the amendment is recorded in the dated note alone, and the qualifier the line
carried for ADR-0447's amendment moves off it into that ADR's dated note, which already records it
whole. No marked clause of another decision becomes false: ADR-0417 §4:3 and ADR-0433 §2 are what
gives §2's outcome, ADR-0382 §4:4 is what §3 now meets, and ADR-0433's note that a story's handed
privacy names the owner "as built" is unmarked and was written of placement by home.

### 7. What this decision leaves to others

- **The design**: whether, in the finished design, the hub counts as a speaker for ADR-0417 §4:3's
  rule, since with the hub's stamp in every score that rule never keeps a person among a narrowed
  record's viewers. The coordinator's to bring to the design before a second person is admitted.
- **PT-a's changes**: every name, test and docstring.
- **The owner**: nothing.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 8. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11, given
on the pre-review of PT-a's draft: §2's outcome accepted, holding for the length of the build;
§3's reading standing, recorded as a row; §4's lines accepted, as a row; and §7's first item.
Given anew after this lane stopped on it: where §2 is reached, which the first ruling had as the
fault paths of ADR-0448 §3:1 and §3:3 alone, recorded as §2's note has it, ADR-0448 §3:1's fault
and, until PI-a merges, an owner's work shown a row-A4 record, on this lane's reading; and §4's
JSON and export beside the check's lines, accepted from this lane's report.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
§2 to §4's notes; the reading of the code behind where §2 is reached, and §2's two readings
marked as this decision's own; the evaluation of `narrowed_to` and `narrowed_to_the_meet` in
`core`; §5's rows and their marks; and §6's account of the records.

## Consequences

- PT-a's reviewers read every outcome of its change in merged text: ADR-0445 §13's rows and §5's.
- A story the owner's work started may lose the owner from its privacy after a later narrowing
  that leaves the owner out: a later work's cut may then keep it back, and from PI-a the owner's
  sight does not hold it. It narrows only.
- An approval's work whose asking could not be read is told so in every round, as ADR-0382 §4:4
  says.
- The owner's episode inspection gains a line per check, and the inspection's and the export's JSON
  hold the hub's stamp.
- **Revisit** if a decision rules whether the hub counts as a speaker for ADR-0417 §4:3 (§7), if a
  path to a header holding the owner alone is found in ordinary running, or if the build is deployed
  before the last lane.

## Alternatives considered

- **Changing `narrowed_to` or the story store so a later narrowing keeps the owner**: a rule beyond
  the rulings, in another subsystem than PT-a's, and a choice for the design (§7).
- **Dropping `_unknown_alone`'s reading**: ADR-0382 §4:4's reason would be told in no round from
  PT-a, against that clause's text.
- **Leaving ADR-0445 unrecorded, as ADR-0448 left ADR-0442**: there the unmarked text was
  incomplete and no marked clause became false; here §2:2 and §2:6 are marked and become false in a
  case.
