# 450. For the length of the build, outcomes of the hub's stamps that ADR-0445's rows do not list

- Status: Proposed
- Date: 2026-12-11
- Scope: lane PT-a, the hub's stamps (ADR-0445 §2:2; draft PR #4134), and what its change does
  that ADR-0445 §2's note and §13's rows 17 and 18 do not name, holding for the length of the build
  alone. It states its status and scope (§1); a story narrowed after it was started (§2); a reading
  of the check that cannot occur in production (§3); what the owner's inspection and export print
  (§4); the rows (§5); earlier decisions (§6); what it leaves (§7); and whose each point is (§8).
- Authorization: the coordinator's rulings of 2026-12-11, given to lane PT-a after a pre-review of
  its draft, and to the lane that wrote this decision, which the coordinator assigned 0450, part of
  them given anew after that lane stopped and after a pre-review of this decision's draft (§8). The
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

**As read**, on PT-a's branch, the one PR #4134 heads (named orchestration/the-hubs-stamps),
first at `a5047635c` (four commits on `main` `89aaa7be6`) and since rebased to `094fe642d` (four
commits on `eb1d79202`) with the same `src/` diff, compared; and on `main` at `eb1d79202`:

- **The change.** `ActivationState.activation_score` takes in `HUBS_SHOWN`, one kept step at
  `HUB_STAMP` for each source ADR-0445 §2:2 and §6:3 name, from admission. Every activation's score
  already holds a stamp of another speaker, its trigger's. `authorizer._unknown_alone` reads a voice
  the check skipped as no other. Nothing else in `src/` changes.
- **The narrowing.** `narrowed_to` takes, for each speaker a score holds, a stamp of that speaker
  with the viewers narrowed to (`speakers_under`), and a stamp whose speaker is not Unknown "refuses
  viewers that are named and do not name that speaker" (ADR-0417 §4:3). So where a score's one
  speaker is not Unknown, the narrowed privacy keeps that speaker; where it has two or more, or
  Unknown among them, it is the exact meet. `SqliteStoryStore._narrow` narrows a stored header so
  for ADR-0433 §2:2's later writes, adding a member story and a merge among them, and passes the
  narrowed privacy on to every story holding the one it narrows. The other narrowings of a stored
  record take `narrowed_to_the_meet`, whose result is the same with or without the hub's stamp:
  memory's `taken_with`, a conversation reply, the person model's two, a replacing task and a
  split's new story. A notification is admitted outside any work at `rule_score`, which holds the
  hub, so its `narrowed_to` is as on `main`. An episode's write at none
  (`ActivationState.episode_score`) keeps `privacy_of` of what it is built from, which the hub's
  stamp does not move.
- **The check.** `check_authority` skips a voice that is an entity's, not a requester's, at
  `normal`, and trusted by every requester (ADR-0418 §6:3); a requester trusts the hub whatever it
  is, and Unknown and an entity trust no other entity (§6:4). So the hub's voice is skipped in every
  check that records voices, and with Unknown the only requester it is the one voice that can be. A
  person's own voice is never skipped. A check under a ticket records its confirmer and no voice.
- **What a person reads.** `assistant episode <id>` prints each recorded check's voices
  (`episode_inspection._authority_lines`) and then the record as JSON, and with `--json` the
  canonical JSON alone; `assistant export` writes the export's JSON projection, each record with its
  score. The page renders no check, score or stamp (`app.js`'s holders are a belief's supports), and
  the trace store holds neither.

A bare section reference, such as §2:1, is to this decision.

## Decision

We will record three outcomes of PT-a beyond ADR-0445 §2's note and §13's rows: a story whose
header holds the hub's stamp, narrowed later to viewers that leave its starter out, loses its starter
from its privacy, and so does every story the narrowing passes on to; `_unknown_alone`'s reading of
a skipped voice, which no production work reaches; and the hub's stamp printed by the owner's
inspection and export. Each narrows or changes only what a record holds, and none makes a record
visible to anyone its stamps exclude or turns a refusal into an ask.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** §2 to §4 bind PT-a's lane, hold from this decision's merge for the length of the
> build and at the latest until the last lane, describe what the hub does from PT-a's merge, and
> decide nothing about the finished design.

> **Normative.** This decision adds no rule to what ADR-0445 §2:2 has PT-a build, and changes
> neither `narrowed_to`, the story store nor the check.

### 2. A story narrowed after it was started

> **Normative.** From PT-a, where a stored story whose header holds the hub's stamp is narrowed, by a
> later write (ADR-0433 §2:2), by a member story added to it, by a merge into it, or through a story
> it holds, to viewers that leave its starter out, its privacy is the meet of its privacy and those
> viewers, where `main`, for a header whose one speaker is its starter, keeps the starter (ADR-0417
> §4:3). Every story the narrowing is passed on to is handed that privacy and narrowed to it under
> its own speakers (ADR-0433 §2:1): one whose header holds two speakers or more, or Unknown, takes
> the meet, where `main`, handing it the starter's, keeps the starter; one whose header holds one
> speaker that is not Unknown, a story the owner's command created among them, keeps that speaker,
> as on `main`. That outcome is accepted: it narrows who may see each story and never widens it.

**Why it follows.** Every story a work starts takes in the activation's score (ADR-0438 §3:1), so
from PT-a its header holds `HUB_STAMP` beside its starter's stamps, and `narrowed_to` keeps no lone
speaker among the viewers (Context). A work's link hands `rule_score` of its placement, whose privacy
names `entity:hub`, so a narrowed story's privacy names the hub alone where it was anyone and no one
where it was named; its reach is no one either way. `main` already narrows so a story whose starting
work had been shown a block the hub holds; PT-a makes it uniform. ADR-0433's unmarked note expected
the stamp narrowing to narrow "exactly where the build narrowed", which took the exact meet; PT-a's
result is that meet.

**How far it spreads.** `_narrow` passes the narrowed privacy to each story holding the narrowed one
(ADR-0433 §2:2); adding a member story narrows the naming story to the named one's privacy; a merge
narrows its target to the absorbed story's. So once one story's privacy differs, every holder,
later namer and merge target is handed other viewers, and each narrows under its own speakers: a
receiver whose header holds the owner beside Unknown, or beside the hub, goes from the owner on
`main` to no one; a receiver whose header holds the owner alone, as a story the owner's command
created does (`command_score`), keeps the owner on both builds, and hands that privacy on in turn.

**Evaluated.** Through the real story store, by PT-a's
`test_a_story_narrowed_later_to_viewers_leaving_the_owner_out_keeps_no_one` (`main`'s header:
privacy the owner; PT-a's: no one). And, by this lane, from `core` on `main`: `narrowed_to` and
`narrowed_to_the_meet` for a score of the owner alone, of the owner beside `HUB_STAMP`, of Unknown
alone and of an entity alone, narrowed to no one, to an entity, to another person, to the owner and
to anyone, where `narrowed_to` differs only where the score's one speaker is not Unknown and
`narrowed_to_the_meet` never differs; and a story of the owner alone narrowed at `rule_score` of no
one, then stories it is passed on to: a receiver of the owner beside Unknown or beside the hub
reaches the owner on `main` and no one from PT-a, and a receiver of the owner alone reaches the
owner on both. In every case that differs, PT-a's privacy names a subset of what `main`'s names;
nothing widens.

**Where it is reached.** It needs a story whose header holds the owner alone on `main`, and a
narrowing that leaves the owner out. A command's own record cannot hand a story such viewers
(`command_score`, ADR-0443 §5:1). By reading, and not driven, a story a `start_matter` call mints in
a work shown no block the hub holds, an owner's first turn on a hub with nothing recalled for one,
holds the owner alone on `main`: the call scores it from the activation's score and the work's say
(`StoryCalls`, `self._said(call).at(placement)`), and on `main` no tool, time or system prompt
carries a stamp. The routes to such a narrowing known today, **a list that is not exhaustive**:

| Route | How established | Closed by PI-a |
| --- | --- | --- |
| ADR-0448 §3:1's fault: an owner's work shown a block whose reading is missing takes a mark of no one, and its link narrows its own story | Read | No |
| An owner's work shown a record of ADR-0442 §14's row A4, whose privacy names neither the owner nor anyone, which exists only where the owner's own command set a place's or a connection's starting viewers that leave the owner out (`set_starting_viewers` asks only that they cover the audience with its carrier): the owner's sight holds it by its derived home on `main` (`SightBound.homes_seen`), a fetch is kept back by no cut (`cut.kept_back`), and its reach is no one, so the work's mark is no one with no fault | Read | Yes: from PI-a the owner's sight does not hold it (row A4) |
| The owner's forward on the line where the place's starting viewers leave the owner out, by ADR-0448 §3:3's fault or by the owner's own command: the forwarded words are stamped Unknown at those viewers (`arrived_message_score`), so the work's floor and mark are no one though its one requester is the owner, and its link narrows the owner's story | The label evaluated (reach no one at viewers of no one or of an entity alone; the owner at the default viewers); the route read | No: it runs through the work's own input, which no cut keeps back |
| A hub chat conversation's waiting messages handed in one input (`chat.py`), the owner's beside an unlinked device's, under the same fault or settings | Not established | Not established |

**This decision's own readings, not rulings:**

- An event's work at ADR-0448 §3:3's label of no one does not reach a story of the owner's through
  a link: PT-a's root test shows the link refused as of another home before the store is asked
  (`story_links._Writes._of_another_home`).
- A story an entity's work starts already narrows exactly on `main`: an entity's say is a
  stranger's, so the story holds Unknown (`sender_said`, converted as Unknown by ADR-0417 §9); the
  entity's own stamp is held only where understanding lowered it, and then beside Unknown.

**What was not reached.** PT-a's lane did not reach the difference through the composition root on
the two routes it tried: an event admitted at no one has its link refused as above, and on the
root's ordinary route, a story understanding starts, the header already holds the hub's stamp on
`main`, the turn that starts it having been shown an earlier turn. The `start_matter` route above
was not driven. No route in the table was driven; this decision claims none as shown.

**When it ends.** With the last lane at the latest, or earlier with a decision on whether the hub
counts as a speaker for ADR-0417 §4:3's rule (§7).

### 3. A reading of the check that cannot occur in production

> **Normative.** From PT-a, `authorizer._unknown_alone` reads a voice the check skipped as no other
> voice (ADR-0418 §6:3), so the reason the authorizer keeps for an approval's work whose asking
> activation could not be read, "where the request was asked could not be read, so this message is
> not sent", is told in every round of a work whose only requester is Unknown, where `main` told
> "nothing allows it for whom this work acts for" in a round whose check held the hub's voice.

**Why it cannot occur in production.** The reason is told only where the check's requesters are
Unknown alone, and no production approval's work has them so. An expiry starts no work (ADR-0403
§2:1; `approvals.approval_input` refuses one), and a tap's outcome has its tapper as requester
(`work_facts.found_requesters`), a tap answering a card only at `normal` and only by the request's
person (ADR-0439 §9's note). ADR-0382 §4:4's refusals are superseded for a tap's outcome by ADR-0402
and for an expiry by ADR-0403, as its status line records, and those are the only outcomes, so
§4:4's refusal is not read here as live. PT-a's
`test_an_approvals_work_with_its_asking_unread_still_says_so` builds such a work directly. **Not
established:** whether an approved request stored with no recorded answer and never admitted
(`approvals.tap_of` gives none for it, "which no surface writes") could start such a work after a
restart.

**It widens nothing.** No verdict moves: the reading is consulted only after the call was refused.
With Unknown the only requester, the one voice a check can skip is the hub's (ADR-0418 §6:4); a
person's own voice is never skipped and is not Unknown, and an entity requester's voice is checked
and is not Unknown, so with either among the requesters the predicate is false on `main` and from
PT-a alike. **When it ends:** with the last lane at the latest.

### 4. What the owner's inspection and export print

> **Normative.** From PT-a, the owner's `assistant episode <id>` prints, in every check that records
> voices, a line for the hub's voice, skipped, and the record as JSON with the hub's stamp in its
> score and those checks, as `--json` prints it alone; and `assistant export` writes the hub's stamp
> in the score of each record a work wrote. That is accepted.

**Why it follows.** `_authority_lines` prints every voice the record holds, `_voice_text` renders
the hub's as `Voice of "entity:hub", at normal: skipped, a trusted entity's`, and both JSON
projections print a record whole. A check under a ticket records no voice, so it gains no line.
Nothing derived from a score moves for a record as written, so no other line moves. Read, not run.
**When it ends:** with the last lane at the latest.

### 5. The rows

Each row is a case where PT-a gives otherwise than `main`, beyond ADR-0445 §13's rows 17 and 18, in
production composition with one person admitted. No row makes a record visible to anyone its
stamps exclude, and no row turns a refusal into an ask.

| Case | `main` | PT-a | Mark | Reached | Rests on | Read or evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| A stored story whose header holds the owner alone on `main`, narrowed later to viewers that leave the owner out | Its privacy names the owner | Its reach is no one | Only narrows | By §2's routes, a list not exhaustive; none driven | §2; ADR-0417 §4:3; ADR-0433 §2:1, §2:2; ADR-0438 §3:1 | Evaluated through the real story store and in `core`; the routes as §2's table says |
| Every story such a narrowing is passed on to, each narrowed under its own speakers: each story holding it, a story naming it as a member, a merge's target | Its privacy names the owner, the handed privacy naming the owner | A receiver whose header holds two speakers or more, or Unknown: its reach is no one. One whose header holds the owner alone, a story the owner's command created among them: the owner, as on `main` | Only narrows | Wherever the first row is | §2; ADR-0433 §2:1, §2:2; ADR-0417 §4:3 | Evaluated in `core` (receivers of the owner alone, the owner beside Unknown and beside the hub); the store's walk read |
| A later work shown such a story | Where its cut is in force, shown it; its mark unmoved by it | Kept back by its cut; or, fetched, shown it, its mark no one, its sends to the owner asked or refused where `main` passed them, and its own links narrowing further stories | Only narrows what is shown and what a call may do; a pass may become an ask | Wherever the first row is | §2; ADR-0412 §3:2 | Read |
| `_unknown_alone`, a round of a work whose only requester is Unknown, its asking activation unread and a text its place list allows refused, its check holding the hub's voice | Told "nothing allows it for whom this work acts for" | Told "where the request was asked could not be read, so this message is not sent" | Cannot occur in production; test-only | No production work: ADR-0402, ADR-0403 | §3; ADR-0418 §6:3, §6:4 | Evaluated by the pre-review of PT-a; read here |
| `assistant episode <id>`, each check that records voices | The start's voices | One more line, the hub's voice, skipped; the JSON's score and checks hold the hub | Something a person is shown moves; nothing derived moves | Every such check, every record a work wrote | §4; ADR-0445 §13's row 17 | Read |
| `assistant export`, each record a work wrote | Its score | Its score with the hub's stamp | Something a person is shown moves; nothing derived moves | Every such record | §4; ADR-0445 §13's row 18 | Read |

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its partial supersession on ADR-0445's status line
> and in a dated header note there, and its amendment in a dated header note alone, atomically with
> this ADR under ADR-0070 and ADR-0082, preserving ADR-0445's ratified body; both take effect on
> this ADR's ratification.

| Clause | How this decision reads it | Where |
| --- | --- | --- |
| ADR-0445 §2:2's *and nothing is shown or offered differently* | Partially superseded: once a story reaches no one, a later work's cut keeps it back where `main` shows it, or a fetch shows it with the work's mark moved. Read with §2's note, "shown" is what a work is shown and offered, so §4's lines for a person do not make it false; §3's case occurs in no production work | §2, §5 |
| ADR-0445 §2:6's *PT-a adds values that move no outcome* | Partially superseded: a later-narrowed story's privacy moves, and so does that of each story it is passed on to whose header holds two speakers or more, or Unknown | §2 |
| ADR-0445 §2's note *What PT-a changes*, its *That is the whole of it ... what a model is shown*; §13's row 17's mark *Test-only (a record's content)*; row 18's *no derived value moves* | Amended: unmarked text (ADR-0089 §3:1) that §2 and §4 make false or incomplete; §5's rows stand beside them | §5 |
| ADR-0445 §2:2's other limbs, §2:3 to §2:5, §6, §12 and every other row of §13 | Stand | — |
| ADR-0417 §4:3; ADR-0433 §2:1, §2:2; ADR-0436 §2 | Applied, unchanged: `narrowed_to` and `narrowed_to_the_meet` as merged | §2 |
| ADR-0438 §3:1 | Applied: a story a work starts takes in the activation's score | §2 |
| ADR-0448 §3:1, §3:3; ADR-0442 §14's row A4 | Applied: where a mark leaves the owner out | §2 |
| ADR-0382 §4:4; ADR-0402; ADR-0403 §2:1 | Read: §4:4's refusal is superseded for both outcomes there are, so §3 occurs in no production work | §3 |
| ADR-0418 §6:3, §6:4 | Applied | §3 |
| ADR-0443 §5:1 | Applied: a command's own score takes the owner in | §2, §7 |

**Why ADR-0445 takes a record, and in which form.** ADR-0082 §1's test: a reader holding ADR-0445
alone would hold PT-a to showing nothing differently and moving no outcome, which §2:2 and §2:6 state
in marked clauses, and §2 makes each false in a case, so they are partially superseded in that case
alone. §2's note and rows 17 and 18 are unmarked and supply no obligation (ADR-0089 §3:1); they
state as fact what PT-a changes, and §2 and §4 make that statement false, so they are amended under
ADR-0070 §1, changing no decision. The line takes the leading `Partially superseded by` token, so
under ADR-0082 §2 the amendment is recorded in the dated note alone, and the qualifier the line
carried for ADR-0447's amendment moves off it into that ADR's dated note, which already records it
whole. No marked clause of another decision becomes false: ADR-0417 §4:3 and ADR-0433 §2 are what
gives §2's outcome, and ADR-0433's note that a story's handed privacy names the owner "as built" is
unmarked and was written of placement by home.

### 7. What this decision leaves to others

- **The design**: whether, in the finished design, the hub counts as a speaker for ADR-0417 §4:3's
  rule for a record a work writes: with the hub's stamp in each, that rule keeps no person among
  such a record's narrowed viewers. A story the owner's command creates holds the owner alone on
  both builds (`command_score`), and the rule still keeps the owner there (evaluated). The
  coordinator's to bring to the design before a second person is admitted.
- **PT-a's changes**: every name, test and docstring.
- **The owner**: nothing.

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another, nor any case its rows do not name.

### 8. Whose each point is

No owner ruling is recorded here. **Each rule is the coordinator's ruling** of 2026-12-11:

- Given on the pre-review of PT-a's draft: §2's outcome accepted, holding for the length of the
  build; §3's reading standing; §4's lines accepted, as a row; and §7's first item.
- Given anew after this lane stopped on where §2 is reached, which the first ruling had as the fault
  paths of ADR-0448 §3:1 and §3:3 alone: the row-A4 route, on this lane's reading; and §4's JSON and
  export beside the check's lines, from this lane's report.
- Given on a pre-review of this decision's draft: §3's case marked as one no production work
  reaches, with ADR-0382 §4:4 read as superseded where its status line says, and ADR-0445 §2:2's
  supersession resting on §2's later work instead; §2's reach stated as a condition with a list of
  routes not exhaustive, the owner's forward and the batched input among them, each with how it was
  established and whether PI-a closes it; §2's spread to the stories the narrowing is passed on to;
  §5's row for a later work shown such a story; §4 and §7 narrowed to a check that records voices
  and to a record a work writes; and the `start_matter` header stated plainly.

**This decision's own, not a ruling:** every wording; the reading of the code in the Context and
§2 to §4's notes; the reading of the code behind §2's routes and the `start_matter` header, and
§2's two readings marked as this decision's own; the evaluations of `narrowed_to`,
`narrowed_to_the_meet` and `arrived_message_score` in `core`; §5's rows and their marks; and §6's
account of the records.

## Consequences

- PT-a's reviewers read every outcome of its change in merged text: ADR-0445 §13's rows and §5's.
- A story whose header holds the hub's stamp may lose its starter from its privacy after a later
  narrowing that leaves the starter out, and so may each story the narrowing is passed on to,
  save one whose header holds the owner alone, which keeps the owner. It narrows only.
- A later owner's work where such a story is in reach: where its cut is in force the cut keeps the
  story back; a fetch of it is kept back by no cut, so that work's mark becomes no one, its sends to
  the owner are asked or refused where `main` passed them, and its own links narrow further stories.
  From PI-a the owner's sight does not hold a story at no one.
- `_unknown_alone`'s reading changes only what a test's work is told.
- The owner's `assistant episode <id>` gains a line per check that records voices, and its JSON and
  the export's hold the hub's stamp.
- **Revisit** if a decision rules whether the hub counts as a speaker for ADR-0417 §4:3 (§7), if
  any route in §2's table, or the `start_matter` header it needs, is driven in ordinary running, if
  a production path to an approval's work whose only requester is Unknown is found (§3), or if the
  build is deployed before the last lane.

## Alternatives considered

- **Changing `narrowed_to` or the story store so a later narrowing keeps the owner**: a rule beyond
  the rulings, in another subsystem than PT-a's, and a choice for the design (§7).
- **Dropping `_unknown_alone`'s reading**: its predicate, Unknown's voice and no other, would hold in
  no check from PT-a, and the reason it guards would be told to no work, a test's included.
- **Defining §2's reach by a closed list of routes**: each list so far was found short by a review;
  the condition is what decides, and the list says what is known.
- **Leaving ADR-0445 unrecorded, as ADR-0448 left ADR-0442**: there the unmarked text was
  incomplete and no marked clause became false; here §2:2 and §2:6 are marked and become false in a
  case.
