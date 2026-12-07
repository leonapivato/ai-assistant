# Fronts: several coordinators, and a lead coordinator above them

**The question.** How does the build run with several coordinators at once, so
that the owner can answer design questions on several areas in parallel, without
two of them colliding on code, on ADR numbers, on the live hub or on each
other's rulings?

## Where this comes from

The owner's direction, 2026-12-06, in conversation with the housekeeping
session:

- the owner wants to answer more rulings in parallel, and so wants more
  coordinators asking questions at once;
- the owner named the fronts: privacy, audience and authority; model prompting;
  devices and connections, which takes in integrations and setting up new
  people; and memory and routine work;
- on the roadmap's subsystem rule, the owner said the rules are there to be
  changed;
- the owner raised a coordinator above the others that oversees everything, and
  accepted the outline below ("yes looks good").

Everything else here is the drafting session's suggestion and is not ruled:
what a front owns, the file-overlap rule, the lead coordinator's list of duties,
where a question is asked, and which session takes which role.

## The baseline

No wiki page describes how the build is run. The baseline is these documents,
as read on `main` at `7f93210e8`:

- **ADR-0015 §2 and §5.** One clone per agent; ADR numbers are assigned by the
  operator dispatching an agent.
- **ADR-0165 §1.** A number is computed at dispatch from the highest on `main`
  and the numbers in-flight lanes hold, and no "next free" number is recorded
  anywhere.
- **`CONTRIBUTING.md` → "The dispatcher".** One role: it assigns ADR numbers,
  prevents lane collisions, places each agent in its own clone and decides merge
  order.
- **`CONTRIBUTING.md` → "Coordinating parallel work".** Two agents needing
  `core/` at once are not independent, and "whoever dispatches decides" the
  order.
- **`CONTRIBUTING.md` → "The tracker".** A track label names an area of work;
  the `ruling` label marks an issue that needs the owner, read whole with
  `gh issue list -l ruling`.
- **`docs/roadmap.md` → "Concurrency".** Clones and review quota are taken
  first-come-first-served across all tracks, spend is one pool, and "a lane
  never edits a subsystem in which another track has a lane open".
- **The dispatcher skills** (`dispatch-agents`, `pre-dispatch-survey`,
  `status-report`, `qa-milestone`) and **`.claude/agents/worker.md`**, all
  written for one dispatcher.

In practice one coordinator session has held all of this: it walks designs with
the owner, briefs and verifies the lanes, hands out numbers and clones, orders
the merges and deploys the hub. Every question to the owner and every lane's
return passes through it, one at a time.

## The change

### A front

A **front** is one area of the product with its own design thread and its own
coordinator. The coordinator walks that area's design with the owner, files its
questions, and dispatches and verifies its own lanes. The four to start with:

| Front | What it holds |
|---|---|
| Privacy, audience, authority | Who may see a record, whose words steer a call, what a person may do |
| Model prompting | The exact wording of everything a model is shown: prompt files, their cases, tool descriptions |
| Devices and connections | Establishing devices, connections and integrations, and setting up a new person |
| Memory and routine work | What is remembered, how recall ranks, and the jobs that read content |

Two lines between fronts need saying, because the areas touch:

- **What reaches a model is the area's; how it is worded is prompting's.** A
  front that needs a new fact shown to a model decides the fact; the prompting
  front writes the sentence.
- **Who a person or device is, and how that is established, is devices and
  connections'; what they may do or see is privacy, audience and authority's.**

A front is a track in the tracker's sense, so it has a `track:*` label and an
issue belongs to at most one.

### The lead coordinator

One session sits above the fronts. It is defined by what it holds, and it is
kept thin so that it does not become the queue the fronts were made to remove.

It holds what must be single:

- **ADR numbers.** A front coordinator asks the lead for a number at dispatch.
  The lead computes it as ADR-0165 §1 says. One assigner remains, so that
  clause stands as written.
- **The order of changes to `core/`.** A contract change still lands as its own
  ADR and its own pull request; the lead says which goes first when two fronts
  need `core/` at once.
- **Deploys to the live hub**, and anything else done to it.
- **Clones**: which front holds which.
- **The spend and review pools**, which the roadmap already treats as global.

It checks consistency: each new ruling is read against the other fronts' rulings
and the record, and a clash goes to the owner.

It reports the whole: one status across the fronts.

It carries housekeeping and the backlog, which concern the whole repository and
produce no design questions.

It does not design, brief a front's workers, or carry a front's questions to
the owner. A front asks the owner directly.

If the lead is not running, a front keeps working on what it has. The one
fallback it needs already exists: where two branches collide on an ADR number,
the second to merge renumbers.

### Asking the owner

Each question is its own issue with the `ruling` label and its front's track
label, written as the decision brief already in use: the one question, the
options, what each implies, the coordinator's pick, and what waits on it. The
owner answers on the issue, in any order. Only the owner's words there are the
ruling; the coordinator quotes them in the decision that follows.

A coordinator that has asked carries on with whatever does not depend on the
answer. A question that leans on another front's open question says so and
names it, and is not asked as if it stood alone.

### Lanes that touch the same code

The roadmap's subsystem rule goes. It cannot hold with a prompting front, whose
files sit inside subsystems other fronts are building in.

In its place: a lane's brief lists the files it expects to change, and before
dispatch its coordinator compares that list with the files changed in every open
pull request. Where they overlap, the second lane stacks on the first or waits
for it. A lane that finds mid-task it must change a file outside its list stops
and says so.

`core/` keeps its stricter rule, with the lead deciding the order.

### What a reader of the documents would find different

- **`CONTRIBUTING.md` → "The dispatcher"** becomes two roles, the front
  coordinator and the lead coordinator, with the lists above.
- **`CONTRIBUTING.md` → "Coordinating parallel work"** names the lead as the
  one who orders `core/` changes, and carries the file-overlap rule.
- **`CONTRIBUTING.md` → "The tracker"** says a front is a track and that a
  ruling issue carries its front's label.
- **`docs/roadmap.md` → "Concurrency"** loses the subsystem sentence and points
  at the file-overlap rule.
- **The dispatcher skills** split by role: surveying other fronts' open lanes
  before dispatch, asking the lead for a number, filing questions as issues,
  reporting per front and across them.
- **`.claude/agents/worker.md`**: a worker's coordinator is its front's.
- **`CLAUDE.md`** changes little: an agent in a clone is still the only agent
  there, and its number still arrives with the work.
- **ADR-0015 §5 and ADR-0165 §1** are not amended.

## Options considered

**Who assigns ADR numbers.** Each front computing its own, from `main` and the
ADR branches pushed as draft pull requests, keeps numbering free of any one
session but needs every front to push a branch at the moment of dispatch and
still races. A block of numbers per front is a recorded reservation, which
ADR-0165 §1 forbids for the reason it gives: it goes stale. One assigner is the
smallest change and is what the clause already describes.

**Where questions are asked.** In each coordinator's own conversation, as now,
the owner answers whichever session is open and the others' questions are out
of sight. One issue per question gives one list, lets every front read every
ruling, and uses a label the tracker already defines.

**Whether the lead relays questions.** A lead that collects the fronts'
questions and puts them to the owner would give one consistent voice, and one
queue again. It reads rulings after they are made instead.

**How many fronts to open at once.** Opening all four together gives the most
questions soonest. Opening two beside the running build first shows how often
rulings cross before the rest depend on it. The owner has named four; the order
of opening is not ruled.

## What it leaves open

- **Which session is the lead**, and whether the session now coordinating the
  privacy, audience and authority build keeps that front.
- **The order the fronts open in.**
- **How a coordinator's working notes are kept** so that several sessions do not
  overwrite one index. They are outside the repository today.
- **Whether a merge queue orders `core/` changes mechanically**, in place of the
  lead's say.
- **The size and layout of the files many lanes meet in** (`core/types.py`,
  `core/protocols.py`, the engine and the phase path). The file-overlap rule
  makes those meetings visible; it does not make them rarer. That is its own
  question.
- **Whether cloud sessions run workers**, to lift the memory limit of one
  machine.
