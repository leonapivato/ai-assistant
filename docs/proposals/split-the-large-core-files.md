# Splitting the large files, starting with the two in `core/`

**The question.** Should the files that run to thousands of lines be split, and
if so which, into what, and how does the split land without breaking the rules
and checks that name those files by path?

## Where this comes from

The owner asked on 2026-12-06 whether the very long files, `core/` first among
them, should be split and the file layout looked at again, and then asked for
this draft. The measurements and every pick below are the drafting session's and
are not ruled.

It sits beside the fronts proposal (pull request #4027), which checks before
dispatch whether two lanes change the same file. That check says little while
one file holds every shared type.

## The baseline

No wiki page describes the file layout. Everything below was measured on `main`
at `7f93210e8` by parsing the source; nothing was run.

### What the long files are

Fifteen Python files are over 5,000 lines. They are of three kinds, and the
kinds split differently.

**Lists of definitions.** Many small things side by side in one file.

| File | Lines | What it holds |
|---|---|---|
| `core/types.py` | 32,334 | 1,024 top-level names, 542 of them classes |
| `core/protocols.py` | 17,202 | 54 Protocols |
| `interfaces/cli.py` | 10,690 | 341 top-level functions, 8,627 lines of them |
| `tools/egress.py` | 5,499 | 24 classes, 51 functions |

**One very large class.** The file is long because one class is.

| Class | File | Lines | Methods |
|---|---|---|---|
| `Engine` | `orchestration/engine.py` | 8,288 | 239 |
| `Settings` | `core/config.py` | 4,128 | 43 |
| `_Request` | `orchestration/planning.py` | 3,769 | 144 |
| `PhasePath` | `orchestration/phase_path.py` | 3,633 | 106 |
| `AssistantEngine` (a Protocol) | `core/protocols.py` | 3,421 | n/a |
| `Gateway` | `interfaces/gateway/server.py` | 3,007 | 86 |

**Contract test suites.** Six files under `tests/` of 5,000 to 7,900 lines,
each the shared suite for one Protocol.

### How often lanes meet in them

Of the last 300 commits on `main`: `orchestration/phase_path.py` is touched by
48, `orchestration/engine.py` by 31, `core/types.py` by 14, `core/protocols.py`
by 12, `interfaces/cli.py` by 3. The meeting place is `orchestration/`, and
there the length is in single classes.

### Whether `core/types.py` can be cut cleanly

- Its 1,024 names make 2,411 references to one another. 107 point at a name
  defined later in the file; the rest already run top to bottom.
- 17 groups of names refer to each other in a circle, the largest of four names
  (`MemorySupport` and its three checking functions). Each group stays in one
  file; nothing larger is tangled.
- A few names are used almost everywhere: `NonBlankEncodableText` (125
  references), `UtcInstant` (99), `Identifier` (92), `EncodableText` (91).
- Grouping the names by **which subsystem imports them** does not work. The
  names only `orchestration` imports and the names only `memory` imports refer
  to each other in both directions, 53 times one way and 49 the other. The cuts
  have to follow what a type is about, not who imports it.

### What names these files by path

- **The review rules.** `CONTRIBUTING.md` → "Report the review, then mark it
  ready" calls a change contract-surface "when it touches `core/protocols.py`
  or `core/types.py`", and says those two files bind a recorded review under
  ADR-0027 §3 as ADR-0209 narrows it.
- **The scripts that apply them.** `scripts/floor_test.py` holds both paths as
  constants and parses the two files at both ends of a moved base;
  `scripts/ship.sh` refuses a change that touches either without an
  architecture review.
- **A test.** `tests/core/test_protocol_triad.py` maps every Protocol declared
  in `core/protocols.py` to its suite and its fake.
- **The standing documents.** `CLAUDE.md` (golden rule 1, "Contract first", and
  the conventions), `CONTRIBUTING.md` in six places, the `dispatch-agents` and
  `pre-dispatch-survey` skills, `.claude/agents/worker.md` and
  `docs/review/architecture.md`.
- **The decision records.** 304 ADRs name `core/types.py` and 244 name
  `core/protocols.py`.
- **The code.** 1,091 files import from `core.types` and 413 from
  `core.protocols`.

## The change

### Lists of definitions are split; the old file stays as the front door

`core/types.py` and `core/protocols.py` each keep their path and their import
name, and become short files that re-export everything. The definitions move
into files by subject in two new folders beside them, called here `core/data/`
and `core/contracts/`.

- Nothing outside `core/` imports from the new folders. Every one of the 1,091
  and 413 importing files stays as it is, and a boundary contract in
  `lint-imports` holds the rule.
- The two old paths go on existing, so the 304 and 244 decision records that
  name them still name a real file. Those records are dated and are not
  rewritten.
- Behaviour does not change. The set of names each front door exports is the
  same before and after, and a test pins that.

### The files `core/types.py` becomes

By subject, in an order where a file imports only from files above it. The
sizes are from a trial run of the split at `7f93210e8`, described below.

| File | What goes in it | Names | Lines |
|---|---|---|---|
| `base` | Text, identifiers, instants, frozen containers, JSON values, data tiers | 46 | 1,274 |
| `identity` | Accounts, speakers, devices and their roles, who a channel says someone is | 42 | 748 |
| `standing` | People sets, says, scores, stamps, sureness, placement, a record's home, links and their levels | 88 | 2,459 |
| `models` | Embeddings, roles, batches | 17 | 537 |
| `conversation` | Messages, transcripts, channels, replies | 73 | 1,577 |
| `readers` | Sources, fetches, calendar occurrences | 11 | 702 |
| `tools` | Tool definitions, invocations, egress, cost and spend, connected accounts | 114 | 4,797 |
| `permissions` | Decisions, grants, source reads | 51 | 1,796 |
| `planning` | What the plan store holds | 32 | 686 |
| `memory` | Memories, supports and their parts, beliefs, stories | 282 | 8,542 |
| `activation` | Understanding, recall, rounds, checks, approvals | 126 | 4,664 |
| `episode` | The episode a finished activation is stored as, and its views | 29 | 1,242 |
| `recorded` | Every kind of memory at once, and what is built over that | 47 | 2,204 |
| `notifications` | Held notifications, preferences, conditions | 20 | 1,410 |
| `wire` | What crosses the local API and nothing else uses | 21 | 582 |
| `diagnostics` | Traces, diagnostic entries | 25 | 477 |

The order is enforced by a `lint-imports` layers contract, so a later change
cannot quietly make two of these files need each other.

**Why `episode` and `recorded` are their own files.** An episode holds the whole
record of an activation, so it has to come after `activation`; and the type
that means "any kind of memory" includes the episode, so it and everything built
over it has to come after that. Putting them in `memory` would make `memory` and
`activation` need each other.

**How a name gets its file.** A name is placed by what it is about: a list of
name patterns per file, a short list of names pinned by hand, and, where neither
speaks, the subsystem that imports it. A private helper goes with the names that
use it. Where the order then requires it, a name moves to the later file its
contents need.

### What the trial run showed

The split was generated by script into a copy of the tree at `7f93210e8`.
Nothing in the repository was changed.

- **The order holds.** No file imports from one below it.
- **The module is the same from outside.** `core.types` has 1,076 names before
  and after, and every one compares equal: its kind, its base classes, its
  fields, its signature, its value and the module name it reports.
- **`tests/core` passes but for seven tests.** 9,482 pass. The seven that fail
  are in three files that reach inside the file itself: five replace a private
  function on the module (`tests/core/test_parameter_schema.py`), one searches
  the file's text (`tests/core/test_engine_surface_closure.py`), and one walks
  its functions (`tests/core/test_say.py`). All three files pass on the unsplit
  tree. The split has to carry changes to them.
- **115 names sit in a later file than their own name suggests**, because of
  what they contain. The largest groups: 25 that work over any kind of memory
  (now in `recorded`), 13 conversation records that hold memory parts (the
  transcript message among them, now in `memory`), 10 identity names that carry
  a level (now in `standing`), and 7 planning records that hold memory parts
  (the scheduled task among them). `PermissionDecision` and `Sight` land in
  `activation`. These are the ones worth reading before the split is accepted;
  some will be better answered by a pin or one more file than by the order.

Three things the script had to do to keep the module the same, each of which
the real split would do too:

- **Every moved class and function keeps `ai_assistant.core.types` as its
  module name.** Log lines print it, and one loop in the file selects on it.
- **The front door keeps the original file's own imports**, because a moved
  type's annotations are looked up under that module name.
- **The loop that completes unfinished models moves to the end of the front
  door.** One model that was left unfinished at import before
  (`PlanExport`) is finished after.

Not run on the copy: the rest of the test suite, `mypy`, `ruff` and
`lint-imports`.

### The files `core/protocols.py` becomes

One file per family of Protocols, named for the subsystem that implements them:
`memory`, `conversation`, `stories`, `planning`, `permissions`, `tools`,
`models`, `identity`, `notifications`, `readers`, `evaluation`, `secrets`,
`telegram`, and `engine` for `AssistantEngine` alone. `AssistantEngine` stays
one class of 3,421 lines; see what is left open.

### `interfaces/cli.py` and `tools/egress.py`

The same move, inside their own packages: `cli.py` becomes a folder of command
groups with the entry point where it is, and `egress.py` splits by transport.
Neither is named by a review rule, so neither needs more than the move.

### The rules that change with it

- **Contract-surface** becomes "a change under `core/data/` or
  `core/contracts/`, or to either front door", in `CONTRIBUTING.md`, in
  `scripts/ship.sh` and in `scripts/floor_test.py`, which reads the folders
  where it read the two files. This is the part that needs a decision record:
  it restates what ADR-0209 §2 to §4 bind on.
- **`tests/core/test_protocol_triad.py`** finds Protocols across
  `core/contracts/`.
- **The standing documents** say "the Protocols in `core/`" and point at the
  folders: `CLAUDE.md`, `CONTRIBUTING.md`, the two dispatcher skills,
  `worker.md`, `docs/review/architecture.md`.
- **The architecture map** in `CLAUDE.md` is otherwise unchanged. The packages
  and their boundaries stay as they are; this proposal moves nothing between
  subsystems.

### How it lands

- **A script does the move, not a hand.** It reads the assignment of each name
  to a file, writes the files, and checks three things: no file imports from one
  below it, each circular group is whole, and the front door exports the same
  names as before. The assignment is the thing reviewed; the diff is its output.
- **One file per pull request**, `core/types.py` first.
- **At a moment when no open lane touches that file.** A split conflicts
  wholesale with any branch that edits the file being split. With the fronts
  proposal, picking that moment is the lead coordinator's; the natural one is
  after the build now in flight has merged and before the fronts open.
- **The full gate, and both reviews**, since it touches the contract surface by
  definition.

## Options considered

**Replace each file with a package of the same name** (`core/types/` with an
`__init__`). Imports still work, but the path `core/types.py` stops existing,
so every rule, script and record that names it points at nothing. Keeping the
file as the front door costs one extra folder name and keeps all of them true.

**Let code import from the new files directly.** Shorter imports and a truer
picture of what depends on what, at the price of rewriting over a thousand
files in the same change and again whenever a name moves. The front door can be
opened later, file by file, if it earns it.

**Cut by importing subsystem**, so `memory`'s types sit in one file and
`orchestration`'s in another. Measured above: the two groups need each other in
both directions.

**Start with `orchestration/`, where lanes meet most.** That was the drafting
session's first advice and the measurements changed it. The length there is in
`Engine`, `PhasePath` and `_Request`, single classes of 106 to 239 methods.
Moving a class to another file changes nothing; dividing one is a redesign with
behaviour at stake, not a move.

**Leave the files alone.** Lanes editing different parts of one long file
already merge cleanly, so the split does not buy fewer conflicts. What it buys
is a file-overlap check that can tell two contract lanes apart, files an agent
can read whole, and review rounds that are handed less.

## What it leaves open

- **The final assignment.** A first one exists from the trial run, and it goes
  stale as types are added and removed; it is generated again at the commit the
  split lands on. The 115 names the order moved have not been read one by one.
- **Whether `memory` is cut again.** At 8,542 lines it is still the longest
  file; stories could be their own.
- **What else outside `tests/core` reaches into the file.** Only that folder
  was run.
- **The very large classes**: `Engine`, `PhasePath`, `_Request`, `Gateway`,
  `Settings` and the `AssistantEngine` Protocol. Each wants its own look at
  what it could be divided into. `AssistantEngine` is also the wire's surface,
  so dividing it is a contract decision.
- **The contract test suites** of 5,000 lines and more. They could follow their
  Protocol into one file per family; not examined here.
- **The folder names** `core/data/` and `core/contracts/`, and the file names
  in the tables.
- **How the front door re-exports**, name by name or a file at a time. A file at
  a time means adding a type touches one file, not two.
- **`path:line` citations** in code comments that point into the two files.
  The lines move; whether anything checks them was not established.
