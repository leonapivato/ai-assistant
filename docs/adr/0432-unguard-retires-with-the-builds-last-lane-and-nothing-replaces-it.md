# 432. `unguard` retires with the build's last lane, and nothing replaces it

- Status: Proposed
- Date: 2026-12-07
- Scope: an amending decision on the owner's ruling that `AssistantEngine.unguard` retires. It
  states its status and scope (§1); the retirement and what the last lane removes (§2); that
  nothing replaces it (§3); what lapses with the act (§4); why it is safe (§5); earlier decisions
  (§6); what it leaves (§7); and whose each point is (§8).
- Authorization: the owner's ruling of 2026-12-07, typed to the coordinator, quoted verbatim in §8.
  The work is owner-directed and under no milestone (the owner, 2026-12-06: "do the one build, no
  milestone needed"). The coordinator assigned 0432. **Every rule below that is not the owner's
  ruling is the coordinator's reading or this decision's own** (§8).
- **Contract-surface decision; a decision only.** It changes no Protocol, type, field or code now.
  It decides that the build's last lane removes a member of the `AssistantEngine` Protocol
  (`core/protocols.py`), so it takes the adversarial and the architecture review. Building it is a
  breaking change under golden rule 5, made in that lane.
- **Partially supersedes** ADR-0414 (§17:2, from the last lane), ADR-0217 (§3:1's first item and
  §3:14 in an act after the fact that widens, and what §5:6, §7:10 to §7:18, §7:21, §7:22, §9:1
  and eight clauses of §10 rule of `unguard`, from the last lane), ADR-0279 (§3:1 to §3:4 in what
  they rule of `unguard`, from the last lane), ADR-0390 (§8:1's `guard` and `unguard` row, in what
  it gives `unguard`) and ADR-0394 (§5:1's `guard` and `unguard` row, in what it gives `unguard`,
  from the last lane), each in the scope §4 and §6 give.

## Context

**What is built.** `unguard` is the person's act on the wire that widens a memory they hold
(ADR-0217 §7; its signature bound by ADR-0279 §3:1). The engine decides it by the setter the record
stores (`_place_once` in `orchestration/engine.py`): a `DERIVED` placement is left, a placement
already at anyone set by `OWNER_ACT` is left, and anything else is written to anyone by
`OWNER_ACT`, with the owner's say folded in (ADR-0395 §3:5). It is served on the wire
(`wire/routes.py`, `HubClient.unguard` in `wire/client.py`) and by the canonical fake
(`testing/engine.py`); no command under `interfaces/` reaches it.

**How it was kept.** ADR-0414 §5:7 retired `guard`, the narrowing act, and §17:2 kept `unguard`
"as built" because §5:7 is about narrowing. ADR-0414 §17's note says why: "`unguard` was not put
to them, and stays by §17:1."

**Why it cannot stay as built.** From the format step a record stores a score and no placement
(ADR-0417 §9:1), and the conversion back names a setter of `OWNER_ACT` or `PROPOSED` among the
values that do not come back. ADR-0431 §4:1 therefore rules that for the length of the build
`unguard` writes nothing. ADR-0431 §8 leaves what `unguard` becomes over stamps, and notes that the
last lane, which retires `Placement` (ADR-0417 §9:6, and its §12 table's row for `Placement` and
`PlacementSetter`), cannot leave it as built (#4054). Merged text and the built act also disagree
on a `DERIVED` record: ADR-0390 §8:1's row gives `unguard` ADR-0390 §4:3's widening of a `DERIVED`
score, and the built act refuses one (#4052).

**The question.** The coordinator put it to the owner, with the coordinator's own pick, to retire
it; the owner answered "yes retire it" (§8).

**Words** are ADR-0417's: the format step, the last lane, the build. A bare section reference, such
as §2:3, is to this decision.

## Decision

We will retire `unguard` in the build's last lane, keep it until then as ADR-0431 §4:1 reads it,
and put nothing in its place.

### 1. Status and scope

> **Normative.** No lane implements against this decision before it merges `Accepted` (golden
> rule 5, ADR-0015 §5).

> **Normative.** The last lane (ADR-0417 §9:6) builds this decision, and no earlier lane removes or
> changes `unguard` under it.

### 2. `unguard` retires with the last lane

> **Normative.** From the last lane, ADR-0414 §17:2 is replaced: `AssistantEngine.unguard`, the
> person's own act on the wire that widens a record they hold, does not stay as built, and the last
> lane removes it whole, in the lane that retires the `Placement` it answers.

> **Normative.** The last lane removes every part of the tree that serves `unguard` alone: the
> Protocol member, the hub's wire method and the client's, a command that reaches it where one
> exists, the engine's implementation and the canonical fake's, and the tests of each; how it
> removes them is that lane's.

> **Normative.** Until the last lane, `unguard` stays on `AssistantEngine` as built, and from the
> format step ADR-0431 §4:1 stands unchanged, so it writes nothing; this decision moves no removal
> earlier.

The parts §2:2 names, as the tree holds them at `5cb72d640`, for the last lane to be checked
against:

| Part | Where |
| --- | --- |
| `AssistantEngine.unguard`, with its section comment | `src/ai_assistant/core/protocols.py` |
| `Engine.unguard`, and `Engine._place`, `Engine._place_once` and `Engine._placed_at`, which only it calls | `src/ai_assistant/orchestration/engine.py` |
| `HubClient.unguard`, the client's | `src/ai_assistant/wire/client.py` |
| `"unguard"` in `Route.COMMAND`'s set, the hub's wire method | `src/ai_assistant/wire/routes.py` |
| A command | None exists: nothing under `src/ai_assistant/interfaces/` reaches it |
| `FakeAssistantEngine.unguard` and `FakeAssistantEngine._place`, with the `placements` table and `placement_clock` they act on | `src/ai_assistant/testing/engine.py` |
| Its tests, whole | `tests/orchestration/test_engine_placement_acts.py`, `tests/orchestration/test_engine_placement_clock.py` |
| Its tests, in part: the arms that call or count it | `tests/orchestration/assistant_engine_contract.py`, `tests/orchestration/test_fake_engine.py`, `tests/orchestration/test_the_owners_acts_memory_and_stories.py`, `tests/orchestration/test_audience_dispositions.py`, and the method count in `tests/core/test_engine_surface_closure.py` |

The engine's write folds the owner's say into the record (ADR-0395 §3:5); that call goes with
`_place_once`.

### 3. Nothing replaces it

> **Normative.** Nothing replaces `unguard`: this decision gives no act, call or tool that widens a
> memory, and whether a memory ever has a widening is left to a later decision (§7).

**What a person meets.** The owner holds a memory narrower than they want: a model narrowed it as
it wrote it (ADR-0414 §5:4), or it was written in a private chat. It stays as narrow as it is.
During the build `unguard` on it writes nothing and answers the same each time (ADR-0431 §4:1).
After the last lane there is no `unguard`, and the widening tool does not take a memory: it names a
transcript message, a story note or a task's instruction (ADR-0420 §11:2). No act of theirs widens
the memory itself; a reply or a send that carries what it says is checked as any call is (ADR-0414
§10:13).

### 4. What lapses with the act

> **Normative.** From the last lane, ADR-0217 §3:1's first item and §3:14, in an act after the fact
> that widens, and §5:6, §7:10 to §7:18, §7:21, §7:22, §9:1, §10:5, §10:6, §10:10, §10:11, §10:16,
> §10:18, §10:20 and §10:21, in what they rule of `unguard`, are replaced: there is no such act and
> no test of it.

> **Normative.** From the last lane, ADR-0279 §3:1 to §3:4, in what they rule of `unguard`, are
> replaced: `AssistantEngine` has no `unguard` member.

> **Normative.** ADR-0390 §8:1's `guard` and `unguard` row is replaced in what it gives `unguard`:
> it keeps its built rules, widening no `DERIVED` score, until the last lane removes it (§2:3).

> **Normative.** From the last lane, ADR-0394 §5:1's `guard` and `unguard` row is replaced in what
> it gives `unguard`: it does not stand.

Each of these clauses states that the act exists, what it writes or what test pins it, so a reader
holding only that ADR would keep `unguard` (ADR-0070 §1, ADR-0082 §1). ADR-0390 §8:1's row is the
one replaced from ratification rather than from the last lane, because it is the half of #4052's
disagreement that gives `unguard` a disposition the built act never took. The rest have nothing to
rule once the act is gone, and no sentence of them becomes false:

| Clause | Why no record is owed |
| --- | --- |
| ADR-0217 §3:8, §3:11, §3:13, §3:17; ADR-0219 §5:1 | Each restricts the act or says how it writes; with no act, each stays true |
| ADR-0217 §11's order, §12:6, §12:9 | An order of lanes long merged, and two deferrals resting on §4's proposal, which no writer sets once `keep_private` retired (ADR-0414 §5:7) |
| ADR-0279 §3:5 | `OWNER_ACT` written only by the acts named: true with none |
| ADR-0390 §4:3 | A person's act *may* widen a score; it obliges no act to exist, and a memory's widening is left (§3:1) |
| ADR-0395 §3:5 | A rule over every write that changes a stored record; it names no act |
| ADR-0298 §5:1 | Every method on the surface has a row; a removed method needs none |
| ADR-0431 §4:1 | Holds from the format step until the last lane (ADR-0431 §1:2), and stands (§2:3) |
| ADR-0431 §8's second item | Unmarked, binding nothing (ADR-0089 §3); this decision answers it from the owner's ruling, not by citing ADR-0431 (ADR-0431 §8:1) |
| ADR-0417 §9:6 | The last lane removes more than it lists; a stacked addition (ADR-0082 §1) |
| The rows of ADR-0320, ADR-0328, ADR-0393 and ADR-0412 saying `guard` and `unguard` stand | Unmarked explanations of what those decisions left |

**#4052 is settled.** Its disagreement is ADR-0390 §8:1's row, read with §4:3, against the built
act. From ratification the row gives `unguard` its built rules (§4:3), and §4:3 alone obliges no
act; during the build ADR-0431 §4:1 has it write nothing; after the last lane there is no act. No
merged clause then has `unguard` widen a `DERIVED` record at any time, so this decision closes
#4052.

What ADR-0414 §5:7's retirement of `guard` left unrecorded on ADR-0279 §3:1, ADR-0390 §8:1's row
and ADR-0394 §5:1's row is ADR-0414's, not this decision's (#4056).

### 5. Why it is safe

The act already writes nothing from the format step on (ADR-0431 §4:1), so retiring it takes from
no one a widening they have during the build, and `main` is not deployed to a person's hub between
the format step's merge and the last lane's (ADR-0417 §9:5). It removes a member, a wire method and
tests in a lane that already removes `Placement`, the value `unguard` answers.

### 6. Relationship to earlier decisions

> **Normative.** This numbered draft records its replacements on the status lines of ADR-0217,
> ADR-0279, ADR-0390, ADR-0394 and ADR-0414 and in a dated header note on each, atomically with
> this ADR under ADR-0070 and ADR-0082, preserving their ratified bodies; each takes effect on this
> ADR's ratification, in the scope §2:1 and §4 give it.

| Clause | Becomes | By |
| --- | --- | --- |
| ADR-0414 §17:2 | Stands until the last lane, which removes `unguard` whole | §2:1, §2:3 |
| ADR-0217 §3:1's first item, §3:14, §5:6, §7:10 to §7:18, §7:21, §7:22, §9:1 and §10's eight | Replaced in `unguard` from the last lane | §4:1 |
| ADR-0279 §3:1 to §3:4 | Replaced in `unguard` from the last lane | §4:2 |
| ADR-0390 §8:1's row | `unguard` keeps its built rules until the last lane | §4:3 |
| ADR-0394 §5:1's row | `unguard` does not stand from the last lane | §4:4 |
| ADR-0431 §4:1 | Stands unchanged | §2:3 |
| ADR-0420 §11:2 | As written: no widening of a memory | §3:1 |

### 7. What this decision leaves to others

- **Whether a memory ever has a widening**, and what it is (ADR-0414 §10, ADR-0420 §11).
- **How the last lane removes the parts §2:2 names**, and what else that lane carries with them.
- **What ADR-0414's retirement of `guard` owes ADR-0279, ADR-0390 and ADR-0394** (#4056).

> **Normative.** This decision may not be cited to settle any matter the list above leaves to
> another.

### 8. Whose each point is

**The owner's ruling, 2026-12-07 (UTC), typed to the coordinator.** The question put: "After the
build, should `unguard` be retired: yes, retire it, or keep it?" The coordinator's own pick, put
with the question, was to retire it. The owner's answer: "yes retire it". It is §2:1.

**The coordinator's readings, not the owner's words:** that `unguard` stays until the last lane and
ADR-0431 §4:1 stands meanwhile, moving no removal earlier (§2:3); that nothing replaces it and a
memory's widening is a later decision's (§3:1); and that what ADR-0217, ADR-0390 §4:3 and §8:1's
row, and ADR-0395 §3:5 say of `unguard` goes with the act (§4).

**This decision's own:** every wording; §1; the list of parts (§2:2 and its table); the case in §3;
which clauses are replaced and which are left (§4's clauses and table), ADR-0279 and ADR-0394 among
the records and ADR-0390 §8:1's row replaced from ratification; that #4052 is settled; and §5.

## Consequences

- The last lane has a checked list of what goes with `unguard` (§2's table), and no merged clause
  asks it to keep the act or to give a memory a widening.
- Nothing changes before the last lane: during the build `unguard` writes nothing, as ADR-0431
  §4:1 already has it.
- Harder: after the last lane a memory narrower than its holder wants cannot be widened by any act;
  what it says reaches a wider place only in a reply or send that is checked.
- #4052 and #4054 close.
- **Revisit** when a decision gives a memory a widening (§7).

## Alternatives considered

- **Keep it, as a person's widening of their own hold on a memory** (ADR-0414 §10). Not taken: the
  owner ruled to retire it.
- **Keep it as built.** Not possible: the last lane retires `Placement`, which `unguard` decides by
  and answers.
- **Remove it now, before the last lane.** Not taken: it writes nothing during the build, and
  moving the removal earlier would put a Protocol change in a lane that does not retire
  `Placement`.
