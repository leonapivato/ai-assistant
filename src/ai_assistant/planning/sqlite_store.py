"""A durable :class:`~ai_assistant.core.protocols.PlanStore` on SQLite (ADR-0049).

The persistent counterpart to :class:`~ai_assistant.planning.store.InMemoryPlanStore`.
It follows the house style :mod:`ai_assistant.memory.sqlite_store` and
:mod:`ai_assistant.permissions.audit` set — one owned connection
(``check_same_thread=False``), an :class:`asyncio.Lock` around SQL run in a worker
thread, records stored as their pydantic JSON dump and rebuilt on every read (which is
how the "detached, validated snapshot" obligation is met without a copy step to
forget), and an owner-only database file.

It holds what the phases and the observer write and nothing else: the stop records
ADR-0297 §1 gives the store, the activation effect records ADR-0306 §6 gives it, and the
observation records ADR-0329 §16 gives it. Each lives in its own table, and
:meth:`SqlitePlanStore.export` and :meth:`SqlitePlanStore.clear` carry ADR-0004 §6's
data rights over all three. The goal, plan, execution, attempt, question, evidence and
goal-effect tables retired with the old path (ADR-0309 §5), and so did their
migrations: a file written before ADR-0309 §6:1's deploy is refused. A file the store
has written since is upgraded in place when it opens (ADR-0326 §4, §5:1).

**Each effect record and each observation record carries its home** (ADR-0383 §3,
ADR-0386 §5), in its blob and as both its kind and its identifier in two columns of its
own row (``home_kind``, ``home_id``), so a read can be narrowed by it inside this store's
own query; every read reconciles the two with the blob. A finish and a confirmation
rewrite the blob from the record held, so the home stays as it was (ADR-0383 §4:6). A
home :func:`~ai_assistant.core.types.home_may_be_written` does not allow is refused with
``PlanningError`` before any I/O, by every member that writes either record (ADR-0386
§6). Scheduled tasks and approval requests read their ``person`` as their home and gain
none, and a stop record carries none (ADR-0383 §3).

**A store bound to a sight** (ADR-0383 §7) is a copy of this one sharing its connection,
lock and clock by reference, with the sight set. Withholding, every statement that reads
records for an answer or for a decision a write rests on carries the sight's condition
over the row's own columns (:mod:`ai_assistant.planning._home_columns`): an effect's and
an observation's two home columns, an effect's ``activation_id`` (§7:4), a task's and a
request's ``person``, and a request's asking activation from its record. A write's own
checks, the stop record, an id or a key already taken and a revision, read every row
(§7:11), and no statement gives back, counts or names a stop record (§3:3). Counting,
every statement is the unbound one, and each read logs the homes of the records it gave
back.

**A statement and a decoder never read one record two ways** (§7:3). What a statement
reads of a row is either a column the decoder reconciles with the record, which governs
for a row altered outside the store (the ruling on #3742), or a key read through the
store's own decoder as an SQL function (a request's asker, an effect's part and ticket, a
task's pushed activations, a request's card tokens and pushed mark). No statement reads a
record as JSON, and none fetches a column of a row before knowing the binding holds it.
"""

from __future__ import annotations

import asyncio
import contextlib
import copy
import json
import sqlite3
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

from pydantic import BaseModel, TypeAdapter, ValidationError

from ai_assistant.core.clock import ClockReadingError, checked_clock
from ai_assistant.core.errors import PlanningError
from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    ActivationEffect,
    ActivationEffectClaim,
    ApprovalOutcomePush,
    ApprovalRequest,
    ApprovalRequestWrite,
    ApprovalWriteAnswer,
    IdentityKind,
    Memory,
    ObservationFinding,
    ObservationRecord,
    PeopleSet,
    PlanExport,
    RecordHome,
    ScheduledTask,
    ScheduledTaskAuthor,
    ScheduledTaskWrite,
    ScoredRecord,
    SightMode,
    SpeakerIdentifier,
    Sureness,
    TaskWriteAnswer,
    TicketClaim,
    home_people,
    home_score,
    identity_kind,
    plan_record_said,
    requester_persons,
    stored_record_judged,
)
from ai_assistant.planning._built_shapes import task_at_base, task_text_at_base
from ai_assistant.planning._home_columns import (
    DERIVED_HOME,
    REQUEST_ASKER,
    count_given,
    person_home,
    register_readers,
    seen_person_sql,
    seen_sql,
    stored_home,
    stored_value,
)
from ai_assistant.planning._says_upgrade import (
    SAID_NAMES,
    SaidCounts,
    VoicesCounts,
    log_said,
    log_voices,
    said_observation,
    said_request,
    said_task,
    voiced_record,
)
from ai_assistant.planning._transactions import transaction
from ai_assistant.planning.activation_effects import (
    checked_effect_id,
    confirmed,
    decide_activation_claim,
    done_at,
    finished,
    matched_activations,
    requested_activations,
    requested_parts,
    requested_place_messages,
    revalidated_claim,
)
from ai_assistant.planning.approvals import (
    Book,
    by_token,
    checked_at,
    checked_card,
    checked_new_request,
    checked_plain_effect,
    checked_request_effect,
    checked_request_id,
    checked_spawn_key,
    checked_tap,
    checked_ticket_effect,
    checked_ticket_message,
    checked_token,
    decide_answer,
    decide_card,
    decide_expiry,
    decide_outcome_push,
    decide_request_write,
    decide_ticket,
    decide_void,
    requested_request_ids,
    requested_request_states,
    spend_ticket,
    ticket_refused_write,
    write_request,
)
from ai_assistant.planning.approvals import by_person as requests_by_person
from ai_assistant.planning.approvals import checked_person as checked_request_person
from ai_assistant.planning.approvals import due as approvals_due
from ai_assistant.planning.approvals import pushed as pushed_outcomes
from ai_assistant.planning.observations import (
    checked_expected_revision,
    checked_observation,
    checked_since,
    decide_observation_home,
    decide_observation_write,
    kept_said,
    kept_score,
    requested_episodes,
    stamped,
)
from ai_assistant.planning.scheduled_tasks import (
    Schedule,
    below,
    by_person,
    checked_id,
    checked_instant,
    checked_limit,
    checked_number,
    checked_optional_id,
    checked_person,
    checked_rule_push,
    checked_spawn,
    checked_spawn_effect,
    checked_state,
    decide_cancel,
    decide_cascade_retirement,
    decide_push,
    decide_removal,
    decide_settle,
    decide_task_write,
    due,
    is_pushed,
    lineage,
    live_below,
    requested_ids,
    requested_states,
    spawned_by,
)
from ai_assistant.planning.stops import revalidated_activation_id

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Mapping, Sequence
    from contextlib import AbstractContextManager

    from ai_assistant.core.clock import Clock
    from ai_assistant.core.types import (
        ApprovalCard,
        ApprovalDue,
        ApprovalRequestState,
        ApprovalRequestStep,
        ApprovalTap,
        LevelField,
        OccurrencePush,
        OccurrenceState,
        QuestionPart,
        RulePush,
        ScheduledDue,
        ScheduledTaskCancel,
        Sight,
        TaskSpawn,
        ToolOutcome,
    )

_OWNER_ONLY = 0o600

#: **Every key a statement reads from a record, it reads through the store's own decoder**,
#: as an SQL function :func:`_register_key_readers` gives the connection: the record
#: decoded exactly as every read of it decodes it, and ``NULL`` (or ``0``) where it does
#: not decode. So a statement and a decoder never read one record two ways, a record
#: altered outside the store (a key named twice, a value of another shape, text that is not
#: UTF-8) included, and no record is ever an error to the statement. Each takes the row's
#: ``data`` as its storage class and its bytes (``stored_value``).
_DATA: Final = "typeof(data), CAST(data AS BLOB)"

#: An effect row's question part, as :func:`_part_key` writes it, or ``NULL``.
_EFFECT_PART: Final = f"plan_effect_part({_DATA})"

#: An effect row's ticket, or ``NULL``.
_EFFECT_TICKET: Final = f"plan_effect_ticket({_DATA})"

#: Where an effect row is a message done into the place bound last, its position as text
#: that orders as the number does (:func:`_position_key`), or ``NULL`` (ADR-0420 §6:12,
#: :func:`~ai_assistant.planning.activation_effects.done_at`).
_DONE_AT: Final = f"plan_message_done_at({_DATA}, ?)"

#: A task row one of whose occurrences was pushed to the activation bound last.
_PUSHED_TO_TASK: Final = f"plan_task_pushed_to({_DATA}, ?)"

#: A request row one of whose cards carries the token bound last.
_CARRIED_BY_A_CARD: Final = f"plan_request_carries_token({_DATA}, ?)"

#: A request row whose outcome was pushed to the activation bound last.
_PUSHED_OUTCOME: Final = f"coalesce(plan_request_pushed_to({_DATA}) = ?, 0)"

#: A condition true of every row: an unbound store's, and a counting one's (§7:10).
_EVERY_ROW: Final[tuple[str, list[object]]] = ("1", [])


class _ClockFailedError(Exception):
    """The injected clock's own failure inside the open, carried past its translation.

    The upgrade past 17 reads the clock in the open's transaction (ADR-0352 §2:6), and
    the open translates an ``OSError`` or a ``sqlite3.Error`` into ``PlanningError``. A
    clock's own exception propagates unwrapped (ADR-0026 §2), so it rides inside this
    one past those handlers and is raised again as itself once the connection is closed,
    outside every handler, so its cause and context are left as the clock left them.

    Attributes:
        failure: What the clock raised.
    """

    def __init__(self, failure: Exception) -> None:
        super().__init__(str(failure))
        self.failure = failure


#: The sidecars SQLite may keep beside a database file. Each holds the same pages
#: the database does, so ADR-0004 §4 reaches them too. SQLite copies the database
#: file's mode onto a sidecar **it creates**, which is what makes restricting the
#: file before the first statement sufficient for those — but that inheritance does
#: not reach one that is *already there*: a ``-journal`` left behind by a crash, or
#: a ``-wal``/``-shm`` from a process that put this file into WAL mode, keeps its
#: own mode across a reopen and then takes Tier 1 pages (#490).
_SIDECARS = ("-journal", "-wal", "-shm")

#: The on-disk schema this code understands, written to ``meta`` at creation
#: (ADR-0049 §1). **It is the only version this code opens.**
#:
#: **Version 11 is ADR-0309 §5's, and it is the first that carries no upgrade path.**
#: The store holds two tables, ``stopped_activations`` (ADR-0297 §1) and
#: ``activation_effects`` (ADR-0306 §6), and nothing else: the goal, plan, execution,
#: attempt, question, evidence and goal-effect tables retired with the members that
#: wrote them. The marker moves so that the two shapes are told apart at the open
#: rather than at a query: this code does not read a version 10 file's other tables,
#: so it could neither export nor clear the records they hold, and an older build
#: opening a version 11 file would find its own tables missing.
#:
#: **An older file is refused, not upgraded**, because ADR-0309 §6 has the cutover
#: deploy on a fresh data directory and says no lane writes a migration, a reader or a
#: shim for a store written before it. ADR-0049 §1's loud refusal of a **newer** label
#: binds entire, and the same refusal now covers every older one.
#:
#: **Version 12 is ADR-0321 §4:9's**: an effect record gains the question part it
#: spends, promoted to ``part_round`` and ``part_number`` so the claim and
#: :meth:`SqlitePlanStore.part_effects` select on it. A version 11 file has no such
#: columns, and ADR-0321 §9:2 has the deploy start from a fresh data directory, so it
#: is refused on the same ground as every older one.
#:
#: **Version 13 is ADR-0329 §16's**: the store gains ``observations``, the observer's
#: record of each episode it processed or attempted, and ``meta`` the issuer of its
#: revisions. **A version 12 file is upgraded in place, not refused** (ADR-0326 §4:1,
#: §5:1): 12 is the label ADR-0309 §6:1's deploy wrote, so a person's hub holds such a
#: file, and the upgrade adds the empty table and moves the label inside the open's one
#: transaction, carrying every stop and effect record as it stands (§4:3, §4:4). The
#: refusal of 0 to 11 stands under ADR-0326 §5:1, as a refusal of files written before
#: that deploy.
#:
#: **Version 14 is ADR-0329 §16:1's carry across a restart** (#3205): an observation
#: record's findings gain ``supply`` and ``written``, the placement meet of what the runs
#: over a finding were supplied (§12:6) and what a commit of it wrote before it failed
#: (§16:4). No column changes, since the record is the blob, but the label moves all
#: the same: a build reading 13 refuses the fields as extra, so it must refuse a file
#: that may hold them at the open (ADR-0326 §5:3) rather than at the first read. **A
#: version 13 file is upgraded in place** (ADR-0326 §4:1), and every finding it holds
#: reads back with both fields empty, which is what they are on a finding recorded
#: before them.
#:
#: **Version 15 is ADR-0346's** (§4:5, §4:6, §6:5, §6:8): a finding gains the scout's
#: ``annotations``, its ``further_candidates`` and, while pending, what framing kept of it
#: (``framed``), a record the candidates the scout
#: ``declines``, and an outcome the
#: ``unclear`` its placement calls named and the wordings the floor ``asked`` about. No
#: column changes, since the record is the blob, and the label moves for 14's reason: a
#: build reading 14 refuses the fields as extra (ADR-0326 §5:3). **A version 14 file is
#: upgraded in place** (§4:1), and every record it holds reads back with the new fields
#: empty, which is what they are on a record written before them.
#:
#: **Version 16 is ADR-0350 §12:3's**: the store gains ``scheduled_tasks``, the Task
#: Scheduler's tasks, each its record as a blob with its person, parent and write order
#: promoted, and ``cascade_records``, a stop command's cascade records, each the
#: activation id alone. **A version 15 file is upgraded in place** (ADR-0326 §4:1, §12:4
#: of ADR-0350): the open's ``CREATE TABLE IF NOT EXISTS`` adds both tables, empty, in its
#: one transaction, every stop, effect and observation record is carried as it stands
#: (§4:4), and the step is the label alone. A build reading 15 refuses a file at 16, whose
#: tables it would leave outside export and clear (ADR-0326 §5:3).
#:
#: **Version 17 is ADR-0340 §9's**: a scheduled task may hold a rule as its when, and a
#: task with a rule holds more than one occurrence. No column changes, since the task is
#: its blob, but a build reading 16 refuses a rule's kind and a task with more than one
#: occurrence, so it must refuse a file that may hold them at the open (ADR-0326 §5:3)
#: rather than at the first read. **A version 16 file is upgraded in place** (ADR-0326
#: §4:1, ADR-0340 §9:4): every task it holds is one-off, which reads back as it was, and
#: the step is the label alone.
#:
#: **Version 18 is ADR-0352 §6:4's**: the store loses ``cascade_records``, since no stop
#: writes a cascade record and no push is refused below one (§2:2-§2:3). **A version 17
#: file is upgraded in place** (ADR-0326 §4:1), and its cascade records keep the reach
#: they had when their stops were made (ADR-0352 §2:6): in the open's one transaction,
#: every pending occurrence of a task whose lineage carries one ends *cancelled*, as the
#: push step refused it before; the activation of every occurrence below one marked
#: pushed, its outcome unwritten, gets a stop record, so ADR-0350 §8:1 ends it *stopped*
#: at start; and then the table is dropped (:meth:`SqlitePlanStore._retire_cascades`).
#: A build reading 17 would recreate the table and find it empty, so it must refuse a
#: file at 18 (ADR-0326 §5:3).
#:
#: **Version 19 is ADR-0361 §8:2's**: the store gains ``approval_requests``, the Approvals
#: channel's requests, each its record as a blob with its person and write order
#: promoted. **A version 18 file is upgraded in place** (ADR-0326 §4:1): the open's
#: ``CREATE TABLE IF NOT EXISTS`` adds the table, empty, in its one transaction, every
#: other record is carried as it stands (§4:4), and the step is the label alone. An effect
#: record's ``ticket`` and ``request`` (§5:5, §2:9) ride in its blob, empty on every record
#: written before them. A build reading 18 refuses a file at 19, whose table it would
#: leave outside export and clear (ADR-0326 §5:3).
#:
#: A request's call's ``wording`` (ADR-0338 §8:6, ADR-0361 §2:11) rides in the request's
#: blob too, left out where unset, so a version 19 file written before it reads unchanged:
#: its upgrade is the empty one ADR-0326 §4's note names, the label stays, and
#: ``tests/planning/test_plan_store_upgrade_request_wording.py`` is its test.
#:
#: **Version 20 is ADR-0368 §6:1, §6:3 and §6:4's**: a scheduled task records who set it
#: and how sure, ``author_person``, ``setting_level`` and ``setting_connection``, each
#: required. No column changes, since the task is its blob, but every task stored before
#: them lacks them, so **a version 19 file is upgraded in place** (ADR-0326 §4:1) by
#: rewriting each task's blob (:meth:`SqlitePlanStore._record_task_setters`): a task the
#: person set records the person it is for, at normal, and one the assistant set no
#: person, at none; neither records a connection. A build reading 19 refuses the fields
#: as extra, so it must refuse a file at 20 (ADR-0326 §5:3).
#:
#: **Version 21 is ADR-0377 §4:1's**: a request's answer records who tapped and the level
#: the tap came by, ``person`` and ``level`` on its ``ApprovalTap``. No column changes,
#: since the request is its blob, but every answer stored before them lacks them, so **a
#: version 20 file is upgraded in place** (ADR-0326 §4:1) by rewriting each answered
#: request's blob (:meth:`SqlitePlanStore._record_tappers`): its answer reads as the
#: request's person's, since ADR-0361 §4:8 carried out a tap from no one else, at no
#: recorded level (ADR-0377 §4:3). A build reading 20 refuses the fields as extra, so it
#: must refuse a file at 21 (ADR-0326 §5:3).
#:
#: **Version 22 is ADR-0383 §3's and ADR-0386 §5's**: each effect record and each
#: observation record carries its home, in its blob and in two columns of its row,
#: ``home_kind`` and ``home_id``, which the open adds to a file that lacks them. **A
#: version 21 file is upgraded in place** (ADR-0326 §4:1) by writing the owner's domain
#: into every effect and every observation record it holds, blob and columns
#: (:meth:`SqlitePlanStore._record_homes`), whatever the works that wrote them were for
#: (ADR-0383 §5:1). No task, request or stop record changes. A build reading 21 refuses
#: the field as extra, so it must refuse a file at 22 (ADR-0326 §5:3).
#:
#: **Version 23 is ADR-0393 §4:2's and §5:4's**: every effect, observation, task and
#: request carries its score, ``placement``, and each task and request its ``mark``, in
#: its blob; no column changes. Each observation record's findings carry each reach as a
#: people set, where the file spelled it as one of two words (the coordinator's ruling on
#: PR #3810). **A version 22 file is upgraded in place** (ADR-0326 §4:1) by rewriting
#: every such blob (:meth:`SqlitePlanStore._record_scores`): each record's home's people
#: as its score, set by derivation with no instant, and the person it is for as each
#: task's and request's mark (§4:6, §5:4). The say and the level are reserved beside each
#: score by name alone (§8:1). A build reading 22 refuses the fields as extra, so it must
#: refuse a file at 23 (ADR-0326 §5:3).
#:
#: **Version 24 is ADR-0395 §4:1's and §4:5's**: every task, request and observation
#: record carries its say and its level, ``say`` and ``level`` beside its score, and each
#: memory an observation record's findings hold as framed carries its own, in its blob;
#: no column changes, and no effect or stop record changes (§4:1). **A version 23 file is
#: upgraded in place** (ADR-0326 §4:1), in a step of its own, by rewriting every such
#: blob (:meth:`SqlitePlanStore._record_says`) with §3's last row: its home's people's
#: say, never a stranger's, and weak where it carries the outside-content mark, lowering
#: nothing otherwise (:mod:`ai_assistant.planning._says_upgrade`), logging ADR-0395
#: §6:3's event. A build reading 23 refuses the fields as extra, so it must refuse a file
#: at 24 (ADR-0326 §5:3).
#:
#: **Version 25 is ADR-0401 §3:1's, under ADR-0407 §11's rule as ADR-0409 §5 rewrites it**
#: (§11:1, §18, ADR-0409 §6:1): the store gives every record it holds its voices, once, its
#: say as well as its level. Every task, request and observation record, and each memory
#: an observation record holds as framed, is its home's people's at normal, and a task's
#: setting names its person at normal; the store holds no input, message or episode, and a
#: request's answer, its tap, names its tapper at normal where it names a person, a tap
#: naming no one keeping anyone's voice (ADR-0409 §5:5); no column or mark changes. **A
#: version 24 file is upgraded in place** (ADR-0326 §4:1), in a step of its own, by
#: rewriting each such record (:meth:`SqlitePlanStore._record_voices`), logging §11:4's
#: event. A build reading 24 refuses a file at 25 (ADR-0326 §5:3), so undoing the build
#: is a restore (ADR-0401 §3).
#:
#: **Version 26 is ADR-0408 §7's**: a request's call may record the place a text goes into,
#: ``place``, and a message's effect record may carry the ticket it is sent under
#: (§6:1, §6:7); both ride in the blob, and no column changes. **A version 25 file is
#: upgraded in place by the label alone** (ADR-0326 §4:1, §4:4, ADR-0408 §7:2): no stored
#: request holds a ``send_text`` call and no stored message carries a ticket, and a dump
#: leaves ``place`` out where it is unset, so every record reads back as it was and no row
#: is rewritten. A build reading 25 refuses a request's place as extra and a message
#: carrying a ticket, so it must refuse a file at 26 at the open (ADR-0326 §5:3), and
#: undoing the build is a restore (ADR-0408 §7:4).
#:
#: **Version 28 is ADR-0418 §5's**: a scheduled task stores its ``requesters`` in place of
#: its ``person``, ``author``, ``author_person`` and ``setting_level``, each of which is
#: derived from them and the instruction's score from here and stored by no record (§5:5,
#: §5:7); the ``person`` column stays, promoted from the derived person as before. **A
#: version 27 file is upgraded in place** (ADR-0326 §4:1, ADR-0418 §5:9), in a step of its
#: own, by rewriting each task's blob (:func:`_requesters_task`): a task whose author is the
#: person has that person, its ``author_person``, as its requesters, and one the assistant
#: set has Unknown; every other byte is kept (ADR-0326 §4:4). A build reading 27 refuses a
#: task with requesters and no author, so it must refuse a file at 28 at the open (§5:3).
#:
#: **Version 29 is ADR-0418 §7's** (§7:1, §7:2, §7:5, as ADR-0441 §2:3 and §3 cut and read
#: them): an approval request stores its ``addressees`` in place of its ``person``, which is
#: derived from them, the first, and stored by no record (ADR-0441 §3:1); the ``person``
#: column stays, promoted from the derived person as before. A request's answer, its tap,
#: stores its ``speaker`` and ``sureness`` in place of its ``person`` and ``level``. **A
#: version 28 file is upgraded in place** (ADR-0326 §4:1, ADR-0418 §7:5), in a step of its
#: own, by rewriting each request's blob (:func:`_addressed_request`): its person becomes
#: that person as its addressees, and its answer's person and level a speaker and a
#: sureness by ADR-0417 §2:3, a person at none or at no recorded level, or a tap naming no
#: one, becoming Unknown, and ``strong`` read as ``normal``; every other byte is kept
#: (ADR-0326 §4:4). A build reading 28 refuses a request with addressees and no person, so
#: it must refuse a file at 29 at the open (§5:3).
#:
#: **Version 30 is ADR-0420 §6:12's**: a message's effect record may carry the words it is
#: to send (``text``), set by the code that sends it. **A version 29 file is upgraded in
#: place by the label alone** (ADR-0326 §4:1, §4:4, ADR-0417 §8:9): no stored record holds
#: words, and a dump leaves ``text`` out where it is unset, so every record reads back as it
#: was and no row is rewritten. A build reading 29 refuses a message carrying words as
#: extra, so it must refuse a file at 30 at the open (ADR-0326 §5:3).
_SCHEMA_VERSION = 30

#: The labels :meth:`SqlitePlanStore._verify_or_init_meta` upgrades from, each to the
#: next, in order (ADR-0326 §4:5). Every label from ADR-0309 §6:1's deploy to the one
#: before :data:`_SCHEMA_VERSION` is here, and none is removed without the owner's
#: ruling (§4:6).
_UPGRADABLE: tuple[int, ...] = (
    12,
    13,
    14,
    15,
    16,
    17,
    18,
    19,
    20,
    21,
    22,
    23,
    24,
    25,
    26,
    27,
    28,
    29,
)

#: The last label whose tasks store who set them as an author and a level, not as
#: requesters (ADR-0418 §5:5, §5:9): a file at it is given its tasks' requesters by the open.
_LAST_AUTHORED_LABEL = 27

#: The last label whose requests store whom they are for as a ``person`` and whose answers
#: store a tapper's person and level, not addressees and a speaker and a sureness (ADR-0418
#: §7:1, §7:2, §7:5): a file at it is given each request's addressees and each answer's
#: speaker and sureness by the open.
_LAST_UNADDRESSED_LABEL = 28

#: The last label whose records store a placement, a say, a level, a mark or a home
#: (ADR-0417 §8:2): a file at it or below is carried through every earlier step, then
#: every record it holds is dropped under the owner's ruling recorded on issue #3998
#: (§8:3, §8:6), and the store is left as its code first creates it.
_LAST_BUILT_LABEL = 26

#: The last label whose effect and observation records carry no home: a file at it or
#: below has the home columns added and the owner's domain written into every such
#: record by the open (ADR-0383 §5:1).
_LAST_HOMELESS_LABEL = 21

#: The label at which a stored observation record spelled each score's reach as one of
#: two words, and the last whose records carry no score of their own (ADR-0393 §4:2,
#: §5:4): a file at it or below has every effect, observation, task and request given its
#: home's people as its score, and each task and request the person it is for as its
#: mark, by the open (§4:6, §5:4).
_LAST_UNSCORED_LABEL = 22

#: The last label whose tasks, requests and observation records carry no say or level of
#: their own (ADR-0395 §4:1, §4:5): a file at it or below has each given §3's last row by
#: the open.
_LAST_UNSAID_LABEL = 23

#: The last label whose records' voices were written before ADR-0407 §11's step: a file at
#: it or below has every task, request, observation record and framed memory given its
#: home's people at normal by the open (§11:1, ADR-0401 §3:1), once, after every earlier
#: step.
_LAST_UNVOICED_LABEL = 24

#: ADR-0383 §2:2's two columns, a home's kind and its identifier, on the
#: ``activation_effects`` and the ``observations`` table (ADR-0386 §5). Nullable, as
#: SQLite adds a column only so; a row whose columns do not name the home its blob holds
#: is refused as damage on every read.
_HOME_COLUMNS: Final = ("home_kind TEXT", "home_id TEXT")

#: The tables whose records carry a home, and nothing else this store keeps (ADR-0383
#: §3: a task's and a request's ``person`` is theirs, and a stop record carries none).
_HOMED_TABLES: Final = ("activation_effects", "observations")

#: The last label whose requests' answers record no tapper: a file at it or below has
#: each answered request's blob given one by the open (ADR-0377 §4:1, §4:3).
_LAST_UNTAPPED_LABEL = 20

#: The last label whose scheduled tasks record no setter: a file at it or below has its
#: tasks' blobs given one by the open (ADR-0368 §6:1, §6:3, §6:4).
_LAST_UNSET_LABEL = 19

#: What the upgrade past :data:`_LAST_UNSET_LABEL` records of a task the person set: the
#: level of the work that set it, at normal. Before it the owner was the hub's only person
#: and no link stood below normal, and every task carries the owner's authority after the
#: upgrade with nothing to set up (#3678).
_UPGRADED_PERSONS_LEVEL: Final = Sureness.NORMAL

#: The table ADR-0350 §12:3 gave the store for a stop command's cascade records, and the
#: last label that holds it. A file at that label or below may hold it, and the open
#: retires it (ADR-0352 §2:6, §6:4); at any later label it is a table this code does not
#: create, refused as any other (:meth:`SqlitePlanStore._refuse_foreign_tables`).
_RETIRED_CASCADES = "cascade_records"
_LAST_CASCADE_LABEL = 17

#: The ``meta`` key holding the last observation revision issued (ADR-0329 §16:9). It
#: lives beside the records rather than being derived from them, because a revision is
#: never issued twice for the life of the data: ``clear`` erases the records and keeps
#: this row, and a store that rebuilt the issuer from the rows present would reissue the
#: stamp of a record a clear erased.
_OBSERVATION_ISSUER = "observation_revision"

# The ``meta`` table is created first and on its own, so the schema version can be
# read and any other version refused *before* a record table is created (ADR-0049
# §1: refuse before reading or writing records — creating a table is a write).
_META_SCHEMA = "CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT NOT NULL)"

#: Every row stored under one ``meta`` key — read as a *set* of rows rather than
#: as a single value, because ``_META_SCHEMA``'s primary key is only in force for
#: a table this code created (see :meth:`SqlitePlanStore._read_meta`).
_READ_META = "SELECT value FROM meta WHERE key = ?"

_RECORD_SCHEMA = (
    # ADR-0297 §1's stop records. **The activation id is the whole row**: "a stop record
    # carries the activation id alone: no instant, no reason, no conversation and no
    # content", so there is no blob beside it, and declaring the id the primary key is
    # what makes `record_stop`'s idempotence the schema's — a second record of one
    # activation is `ON CONFLICT DO NOTHING` rather than a row beside the first.
    "CREATE TABLE IF NOT EXISTS stopped_activations(activation_id TEXT PRIMARY KEY)",
    # ADR-0306 §6's effect records. The record is the blob; `activation_id` is a column
    # because the backstop and the read select on it, and `claimed_seq` because they
    # return records in claim order. No foreign key: a record names an activation and a
    # decision, neither of which this store holds. `part_round` and `part_number` are the
    # question part a call under an approval spends (ADR-0321 §4:9), NULL on every other
    # record, because the claim and `part_effects` select on them across activations.
    # Its home is derived from the score its blob holds, never stored (ADR-0417 §9:1,
    # §9:2): a file at an earlier label held it as `home_kind` and `home_id`, which the
    # upgrade past 21 added and the format step drops with the table.
    "CREATE TABLE IF NOT EXISTS activation_effects("
    "id TEXT PRIMARY KEY, activation_id TEXT NOT NULL, claimed_seq INTEGER NOT NULL, "
    "data TEXT NOT NULL, part_round TEXT, part_number INTEGER)",
    # ADR-0329 §16's observation records, one per episode. The record is the blob;
    # `revision` is promoted because the conditional write compares it, and
    # `last_call_us` — the latest model call the record holds, in microseconds since the
    # epoch, NULL where it made none — because the budget's count selects on it rather
    # than decoding every record. Both are reconciled with the blob on every read. Its
    # home is derived from its score, as an effect record's is.
    "CREATE TABLE IF NOT EXISTS observations("
    "episode_id TEXT PRIMARY KEY, revision INTEGER NOT NULL, last_call_us INTEGER, "
    "data TEXT NOT NULL)",
    # ADR-0350 §12:3's scheduled tasks. The record is the blob; `person` and `parent` are
    # promoted because they name whom the task is for and what spawned it, and
    # `written_seq` because every read answers in the order the tasks were written. Each
    # is reconciled with the blob on every read. No foreign key: a task names
    # activations, which this store does not hold.
    "CREATE TABLE IF NOT EXISTS scheduled_tasks("
    "id TEXT PRIMARY KEY, person TEXT NOT NULL, parent TEXT NOT NULL, "
    "written_seq INTEGER NOT NULL, data TEXT NOT NULL)",
    # ADR-0361 §8:2's approval requests. The record is the blob; `person` is promoted
    # because it names whom the request is for, and `written_seq` because every read
    # answers in the order the requests were written. Both are reconciled with the blob on
    # every read. No foreign key: a request names activations and an effect record.
    "CREATE TABLE IF NOT EXISTS approval_requests("
    "id TEXT PRIMARY KEY, person TEXT NOT NULL, written_seq INTEGER NOT NULL, "
    "data TEXT NOT NULL)",
)

#: Each record column's ``(affinity, required NOT NULL)``. ``CREATE TABLE IF NOT
#: EXISTS`` is a no-op against a pre-existing table of a different shape (#373),
#: exactly as it is for the ``meta`` table (#349), so a hand-built
#: ``activation_effects`` whose ``claimed_seq`` is ``TEXT`` makes ``ORDER BY
#: claimed_seq`` lexical — the claim order silently lost — and a ``data`` that is not
#: text changes what ``model_validate_json`` is handed, all while every other check
#: passes. Each record table is read back with ``PRAGMA table_info`` and required to
#: carry these columns at these affinities (see
#: :meth:`SqlitePlanStore._verify_record_tables`). NOT NULL is only *required* where
#: the schema declares it, never forbidden: ``id`` is a ``TEXT PRIMARY KEY``, which
#: SQLite does not make implicitly ``NOT NULL``, so a file that hardens it is
#: compatible and must not be refused.
#: The columns every read of an effect record selects, in the order
#: :func:`_checked_activation_effect` reconciles them with the record.
_EFFECT_COLUMNS = "id, activation_id, data, part_round, part_number"

#: The newest rows that are messages done into the place bound after ``{seen}``'s
#: parameters, at most the limit bound last, newest first (ADR-0420 §6:12). **A row the
#: store, as bound, does not hold has no position** (ADR-0383 §7:2): ``CASE`` evaluates
#: ``{seen}`` first, so such a row is neither returned nor counted against the limit.
_PLACE_MESSAGES = (
    "SELECT " + _EFFECT_COLUMNS + " FROM (SELECT claimed_seq, " + _EFFECT_COLUMNS + ", "  # noqa: S608 — only constants and placeholders are interpolated
    "CASE WHEN {seen} THEN " + _DONE_AT + " END AS done_at FROM activation_effects) "
    "WHERE done_at IS NOT NULL ORDER BY done_at DESC, claimed_seq DESC LIMIT ?"
)

#: The rows carrying any of ``{keys}``'s question parts, in claim order: matched by the
#: promoted columns **or** by the record itself, so a row whose columns an outside
#: writer changed or cleared is still found, and then refused by
#: :func:`_checked_activation_effect` rather than read as a part nobody spent
#: (ADR-0321 §4:9). ``{seq}`` is ``"claimed_seq, "`` where the rows of several statements
#: are merged in claim order, and empty where one statement is the whole read.
#:
#: The record's part is read through the store's decoder (:data:`_EFFECT_PART`), bound as
#: one :func:`_part_key` a part; ``{marks}`` are those placeholders, after the ``{keys}``.
_PART_MATCH = "((part_round, part_number) IN (VALUES {keys}) OR " + _EFFECT_PART + " IN ({marks}))"

#: A read's rows, where **a row the store, as bound, does not hold is matched by nothing**
#: (ADR-0383 §7:2): ``CASE`` evaluates ``{seen}`` first.
_PART_ROWS = (
    "SELECT {seq}" + _EFFECT_COLUMNS + " FROM activation_effects "  # noqa: S608 — only constants and placeholders are interpolated
    "WHERE CASE WHEN {seen} THEN " + _PART_MATCH + " ELSE 0 END ORDER BY claimed_seq ASC"
)

_RECORD_COLUMNS: dict[str, dict[str, tuple[str, bool]]] = {
    "stopped_activations": {
        "activation_id": ("TEXT", False),
    },
    "activation_effects": {
        "id": ("TEXT", False),
        "activation_id": ("TEXT", True),
        "claimed_seq": ("INTEGER", True),
        "data": ("TEXT", True),
        "part_round": ("TEXT", False),
        "part_number": ("INTEGER", False),
    },
    "observations": {
        "episode_id": ("TEXT", False),
        "revision": ("INTEGER", True),
        "last_call_us": ("INTEGER", False),
        "data": ("TEXT", True),
    },
    "scheduled_tasks": {
        "id": ("TEXT", False),
        "person": ("TEXT", True),
        "parent": ("TEXT", True),
        "written_seq": ("INTEGER", True),
        "data": ("TEXT", True),
    },
    "approval_requests": {
        "id": ("TEXT", False),
        "person": ("TEXT", True),
        "written_seq": ("INTEGER", True),
        "data": ("TEXT", True),
    },
}

#: The columns every read of a scheduled task selects, in the order
#: :func:`_checked_task` reconciles them with the record.
_TASK_COLUMNS = "id, person, parent, data"

#: The columns every read of an approval request selects, in the order
#: :func:`_checked_request` reconciles them with the record.
_REQUEST_COLUMNS = "id, person, data"

#: The columns every read of an observation record selects, in the order
#: :func:`_checked_observation` reconciles them with the record.
_OBSERVATION_COLUMNS = "episode_id, revision, last_call_us, data"

_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

#: How many ids one statement binds where a read names any number of them —
#: :meth:`SqlitePlanStore.observations`' episodes, and the activations
#: :meth:`SqlitePlanStore.activation_effects` and a claim's ``match`` name (issue #3296)
#: — well under the smallest limit SQLite has shipped (999).
_IN_SLICE = 500

#: How many question parts one statement of :meth:`SqlitePlanStore.part_effects` names.
#: :data:`_PART_ROWS` binds four parameters per part, a part's two values once for each
#: side of its match, so a statement binds :data:`_IN_SLICE` parameters as the other
#: sliced reads do (issue #3301).
_PART_SLICE = _IN_SLICE // 4


def _part_key(round_id: object, number: object) -> str:
    """One question part as the part reader writes it: its round and number, as JSON."""
    return json.dumps([round_id, number])


def _decoded[M: BaseModel](model: type[M], storage: object, raw: object) -> M | None:
    """A stored record's blob decoded exactly as every read decodes it, or ``None``."""
    text = stored_value(storage, raw)
    if not isinstance(text, str):
        return None
    try:
        return model.model_validate_json(text)
    except ValidationError:
        return None


def _effect_part(storage: object, raw: object) -> str | None:
    record = _decoded(ActivationEffect, storage, raw)
    if record is None or record.part is None:
        return None
    return _part_key(record.part.round, record.part.part)


def _effect_ticket(storage: object, raw: object) -> str | None:
    record = _decoded(ActivationEffect, storage, raw)
    return None if record is None else record.ticket


def _position_key(position: int) -> str:
    """``position`` as text that orders as the number does.

    Its hexadecimal digits' count, at a fixed width, then the digits. A record's position
    has no upper bound, and SQLite holds no integer past a signed 64-bit one, so a position
    is handed back to the statement as text it can order (review of PR #4104); in
    hexadecimal, since a decimal rendering of a very long integer is refused.
    """
    digits = format(position, "x")
    return f"{len(digits):016x}{digits}"


def _message_done_at(storage: object, raw: object, place: object) -> str | None:
    record = _decoded(ActivationEffect, storage, raw)
    if record is None or not isinstance(place, str):
        return None
    position = done_at(record, place)
    return None if position is None else _position_key(position)


def _task_pushed_to(storage: object, raw: object, activation_id: object) -> int:
    task = _decoded(ScheduledTask, storage, raw)
    return int(task is not None and activation_id in task.activations)


def _request_carries_token(storage: object, raw: object, token: object) -> int:
    request = _decoded(ApprovalRequest, storage, raw)
    return int(request is not None and any(card.token == token for card in request.cards))


def _request_pushed_to(storage: object, raw: object) -> str | None:
    request = _decoded(ApprovalRequest, storage, raw)
    return None if request is None else request.pushed_to


def _register_key_readers(conn: sqlite3.Connection) -> None:
    """Give ``conn`` the key readers the statements of :data:`_DATA`'s note ask.

    Each is deterministic, reads nothing but its arguments, and never raises.

    Raises:
        sqlite3.Error: If the connection refuses a function.
    """
    conn.create_function("plan_effect_part", 2, _effect_part, deterministic=True)
    conn.create_function("plan_effect_ticket", 2, _effect_ticket, deterministic=True)
    conn.create_function("plan_message_done_at", 3, _message_done_at, deterministic=True)
    conn.create_function("plan_task_pushed_to", 3, _task_pushed_to, deterministic=True)
    conn.create_function(
        "plan_request_carries_token", 3, _request_carries_token, deterministic=True
    )
    conn.create_function("plan_request_pushed_to", 2, _request_pushed_to, deterministic=True)


#: The column each record table's ``PRIMARY KEY`` is, checked against the key's own
#: index. A pre-existing table keyed on something else opens a store whose
#: ``ON CONFLICT`` writes and per-id uniqueness are silently absent, so the key is
#: required, not assumed (#373).
_RECORD_PRIMARY_KEY: dict[str, tuple[str, ...]] = {
    "stopped_activations": ("activation_id",),
    "activation_effects": ("id",),
    "observations": ("episode_id",),
    "scheduled_tasks": ("id",),
    "approval_requests": ("id",),
}


def _affinity(declared_type: str) -> str:
    """Return SQLite's type affinity for a column's declared type.

    ``PRAGMA table_info`` reports the *declared* type, not the affinity SQLite
    derives from it, so the store's ``INTEGER``/``TEXT`` guarantees are compared on
    affinity rather than on the exact spelling — applying SQLite's documented rules
    (§3.1 of "Datatypes In SQLite") in order.
    """
    upper = declared_type.upper()
    if "INT" in upper:
        return "INTEGER"
    if "CHAR" in upper or "CLOB" in upper or "TEXT" in upper:
        return "TEXT"
    if not upper or "BLOB" in upper:
        return "BLOB"
    if "REAL" in upper or "FLOA" in upper or "DOUB" in upper:
        return "REAL"
    return "NUMERIC"


async def _run_to_completion[T](fn: Callable[..., T], /, *args: object) -> T:
    """Run ``fn`` in a worker thread, holding on until it *physically* finishes (ADR-0054).

    The store serialises one ``sqlite3`` connection behind an :class:`asyncio.Lock`
    and runs the SQL in a worker thread. A thread cannot be interrupted, so if the
    awaiting coroutine were simply cancelled the enclosing ``async with self._lock``
    would unwind and release the lock **while the worker was still using the
    connection** — letting a second caller use the same connection concurrently,
    which SQLite refuses.

    The worker records its own outcome and sets a :class:`threading.Event` when it
    physically returns. This coroutine waits on *that* signal — not on the
    cancellable state of any task — so the lock is held for the whole life of the
    worker even if the awaiting task, or a blanket :func:`asyncio.all_tasks`
    cancellation, is cancelled. Nothing here is an :class:`asyncio.Task`: the work
    runs on an executor future and the fallback wait is another, so a task sweep
    finds nothing to cancel out from under the running thread. An absorbed
    cancellation takes precedence over the worker's own result or failure and is
    re-raised once the thread has finished: the caller's task still cancels; what
    is prevented is connection reuse, not the cancellation itself.

    Every failure the worker sees is relayed, ``BaseException`` included. A
    narrower ``except Exception`` catches nothing when ``fn`` raises outside it, so
    both lists stay empty while ``finally: done.set()`` still fires — and the
    caller is then answered out of an empty ``outcome``, an ``IndexError`` standing
    in for the cause rather than chained to it (#680). Which of the two waits below
    runs decides whether the caller sees that or the real failure, which is why it
    presented as an intermittent fault rather than a reproducible one.

    **The completion wait is submitted at most once** (#697). Absorbing a
    cancellation hands the loop a blocking ``done.wait`` job on the default
    executor; a copy that submits a fresh one per cancellation leaves every earlier
    one running, because nothing can interrupt a thread parked in ``Event.wait``
    before the worker sets it. Repeated cancellation of one blocked call then
    occupies the whole pool, which turns one stalled store operation into a process
    that cannot run any thread work at all. Reusing the future costs a local and
    bounds the helper at two executor jobs however many cancellations arrive.
    """
    done = threading.Event()
    outcome: list[T] = []
    failure: list[BaseException] = []

    def worker() -> None:
        try:
            outcome.append(fn(*args))
        except BaseException as exc:  # relayed to the caller once the thread has finished
            failure.append(exc)
        finally:
            done.set()

    loop = asyncio.get_running_loop()
    pending: asyncio.Future[Any] = loop.run_in_executor(None, worker)
    waiting: asyncio.Future[Any] | None = None
    cancellation: asyncio.CancelledError | None = None
    while not done.is_set():
        try:
            await asyncio.shield(pending)
        except asyncio.CancelledError as exc:
            # Absorb the cancellation and keep waiting on the worker's physical
            # completion signal, so the lock outlives the still-running thread.
            # The signal is one job, reused: see the docstring.
            cancellation = exc
            if waiting is None:
                waiting = loop.run_in_executor(None, done.wait)
            pending = waiting
    if cancellation is not None:
        raise cancellation
    if failure:
        raise failure[0]
    return outcome[0]


def _utcnow() -> datetime:
    return datetime.now(UTC)


class SqlitePlanStore:
    """A persistent ``PlanStore`` backed by SQLite (ADR-0049).

    Structurally implements :class:`~ai_assistant.core.protocols.PlanStore`: the stop
    records and activation effect records the phases write, and the ADR-0004
    data-rights operations over both.
    """

    def __init__(
        self, *, path: Path | str, now: Clock = _utcnow, sight_mode: SightMode = SightMode.COUNT
    ) -> None:
        """Open (or create) the store at ``path``.

        Args:
            path: Database file path, or ``":memory:"`` for an ephemeral store.
                **Required, with no default.** Durability is the reason this
                implementation exists (ADR-0049), so a default would let ordinary
                construction produce a store that forgets everything on restart —
                the failure this store exists to avoid. An ephemeral ``:memory:``
                store is available and has to be asked for.
            now: Clock for export timestamps; injectable for deterministic tests.
                Guarded by :func:`~ai_assistant.core.clock.checked_clock`, so a
                non-conforming reading is a ``PlanningError`` (ADR-0026).
            sight_mode: Whether a store bound to a sight withholds or only counts
                (ADR-0383 §7:10): fixed here, by the composition root, and read from no
                setting and no running act.

        Raises:
            PlanningError: If the database cannot be opened or initialised, or is
                labelled with a schema version other than this code's.
        """
        self._path = path if path == ":memory:" else str(Path(path))
        self._clock = checked_clock(now, owner="SqlitePlanStore")
        self._sight_mode = sight_mode
        self._sight: Sight | None = None
        self._lock = asyncio.Lock()
        self._conn = self._setup()

    def _connect(self) -> sqlite3.Connection:
        """Open the connection, carrying the one reading of a stored home as SQL functions.

        A bound store's statements ask those functions whether a row's home is one the
        store can read (ADR-0383 §5:3, §7:3).

        Raises:
            PlanningError: If the file cannot be opened, or a function not registered.
        """
        try:
            conn = sqlite3.connect(self._path, check_same_thread=False)
        except (sqlite3.Error, OSError, ValueError) as exc:
            # e.g. the parent directory does not exist — no connection to close.
            # ``ValueError`` is named because a path carrying an embedded NUL
            # raises it out of the driver rather than a ``sqlite3.Error``, and a
            # bad path is this layer's fault to report rather than a raw builtin
            # escaping past the ``PlanningError`` boundary this constructor
            # documents (#1933; the last of the nine stores that carried the hole).
            msg = f"failed to open the plan store at {self._path!r}: {exc}"
            raise PlanningError(msg) from exc
        try:
            register_readers(conn)
            _register_key_readers(conn)
        except sqlite3.Error as exc:
            conn.close()
            msg = f"failed to open the plan store at {self._path!r}: {exc}"
            raise PlanningError(msg) from exc
        return conn

    def _setup(self) -> sqlite3.Connection:
        """Connect, verify the version, create the schema, verify its shape."""
        conn = self._connect()
        # The clock's own failure in the upgrade, raised again below once no handler is
        # active, so its cause and context stay its own (ADR-0026 §2).
        clock_failure: Exception | None = None
        try:
            # Restricted *before* the first statement, not after the schema is
            # created. SQLite copies the database file's mode onto every rollback
            # journal it creates for it, so a journal opened while the file still
            # carried the process umask is world-readable too — and an interrupted
            # write leaves it on disk holding Tier 1 pages (ADR-0004 §1, §4). The
            # `BEGIN IMMEDIATE` below is exactly such a write. `connect` creates
            # the file, so there is something to restrict by the time this runs
            # (#451; `SqliteConversationStore._setup` has the same ordering).
            self._restrict_permissions()
            # `clear` is ADR-0004 §6's deletion, and an effect record carries the
            # values of a call made on the user's behalf. Without this, a deleted
            # row's bytes stay readable in the pages SQLite frees, so the deletion
            # would hold of the record and not of the file. It covers the pages
            # **this connection** frees, overflow pages included; it does not reach
            # the rollback journal SQLite unlinks at commit, a filesystem snapshot, a
            # copy-on-write clone or a device's wear levelling — ADR-0004 §4's
            # owner-only mode is where that question is answered. **Run outside the
            # transaction**: a pragma issued inside one is silently ignored by SQLite.
            conn.execute("PRAGMA secure_delete = ON")
            with conn:
                # BEGIN IMMEDIATE takes the write lock for the whole of setup, so
                # two processes opening a fresh file are serialised — one creates
                # and initialises, the other finds it done — rather than racing on
                # the meta insert (ADR-0049 §1).
                conn.execute("BEGIN IMMEDIATE")
                conn.execute(_META_SCHEMA)
                # Refuse any other version *before* creating a record table, so a
                # rejected open leaves no schema behind (the transaction rolls the
                # meta table back too on the raise).
                held = self._verify_or_init_meta(conn)
                for statement in _RECORD_SCHEMA:
                    conn.execute(statement)
                if held is not None and held <= _LAST_HOMELESS_LABEL:
                    _add_home_columns(conn)
                self._verify_record_tables(conn)
                if held is not None:
                    self._rewrite_upgraded(conn, held)
                    self._format_step(conn, held)
                    self._record_requesters_steps(conn, held)
        except _ClockFailedError as carried:
            conn.close()
            clock_failure = carried.failure
        except PlanningError:
            conn.close()  # never leak the connection when opening fails
            raise
        except (sqlite3.Error, OSError) as exc:
            conn.close()
            msg = f"failed to initialise the plan store at {self._path!r}: {exc}"
            raise PlanningError(msg) from exc
        except BaseException:
            # A cancellation or an interrupt, the clock's among them (ADR-0026 §2),
            # passes through; the open is rolled back all the same, and its connection
            # is closed as on every other failure.
            conn.close()
            raise
        if clock_failure is not None:
            raise clock_failure
        return conn

    def _record_requesters_steps(self, conn: sqlite3.Connection, held: int) -> None:
        """ADR-0418's steps for a file upgraded from ``held``, after the format step.

        §5:9's, giving each task its requesters, then §7:5's, giving each request its
        addressees and each answer its speaker and sureness, each where the file was
        written before it.
        """
        if held <= _LAST_AUTHORED_LABEL:
            self._record_requesters(conn)
        if held <= _LAST_UNADDRESSED_LABEL:
            self._record_addressees(conn)

    @staticmethod
    def _record_requesters(conn: sqlite3.Connection) -> None:
        """Give every task a file at :data:`_LAST_AUTHORED_LABEL` holds its requesters.

        ADR-0418 §5:9, run in the open's transaction after every earlier step (a file
        the format step emptied holds no task). Each task's stored JSON is rewritten
        (:func:`_requesters_task`), not read through this build's model, and every other
        byte's value is kept (ADR-0326 §4:4). A row that is not a task as the previous
        release wrote one is refused as damage (§5:1), and the open is rolled back (§4:3).

        Raises:
            PlanningError: If a stored task is not as that release wrote one.
        """
        rows = conn.execute("SELECT id, data FROM scheduled_tasks").fetchall()
        for task_id, data in rows:
            held = _requesters_task(task_id, data)
            requesters = held["requesters"]
            # The promoted person is the derived one, by the rule ``ScheduledTask.person``
            # reads (ADR-0418 §5's derivations): the person among its requesters, else
            # the owner, so an entity or Unknown among them promotes the owner.
            held_as = requesters if isinstance(requesters, list) else []
            persons = requester_persons(
                one for one in held_as if isinstance(one, str) and one != "unknown"
            )
            conn.execute(
                "UPDATE scheduled_tasks SET data = ?, person = ? WHERE id = ?",
                (
                    json.dumps(held, separators=(",", ":")),
                    persons[0] if persons else OWNER_PERSON_ID,
                    task_id,
                ),
            )

    @staticmethod
    def _record_addressees(conn: sqlite3.Connection) -> None:
        """Give every request a file at :data:`_LAST_UNADDRESSED_LABEL` holds its addressees.

        ADR-0418 §7:5, run in the open's transaction after every earlier step (a file the
        format step emptied holds no request). Each request's stored JSON is rewritten
        (:func:`_addressed_request`), not read through this build's model, and every other
        byte's value is kept (ADR-0326 §4:4). The promoted ``person`` column already holds
        the person that becomes the first addressee, which the derived person reads back
        (ADR-0441 §3:1), so it is not rewritten. A row that is not a request as the previous
        release wrote one, its column and its record disagreeing among them, is refused as
        damage (§5:1), and the open is rolled back (§4:3).

        Raises:
            PlanningError: If a stored request is not as that release wrote one.
        """
        rows = conn.execute("SELECT id, person, data FROM approval_requests").fetchall()
        for request_id, person, data in rows:
            held = _addressed_request(request_id, person, data)
            conn.execute(
                "UPDATE approval_requests SET data = ? WHERE id = ?",
                (json.dumps(held, separators=(",", ":")), request_id),
            )

    def _format_step(self, conn: sqlite3.Connection, held: int) -> None:
        """ADR-0417's format step for a file upgraded from ``held``, after every earlier step.

        A file at :data:`_LAST_BUILT_LABEL` or below loses every record
        (:func:`_drop_every_record`), and its tables are made again and verified as a
        file first created has them (§8:3, §8:8).
        """
        if held > _LAST_BUILT_LABEL:
            return
        _drop_every_record(conn)
        for statement in _RECORD_SCHEMA:
            conn.execute(statement)
        self._verify_record_tables(conn)

    def _rewrite_upgraded(self, conn: sqlite3.Connection, held: int) -> None:
        """Rewrite the records an upgrade from ``held`` changes, on the verified tables.

        Run in the open's transaction, after the record tables are verified and before
        anything reads a record as this build's.
        """
        # ADR-0368 §6:3: the upgrade past 19 gives every task who set it.
        if held <= _LAST_UNSET_LABEL:
            self._record_task_setters(conn)
        # ADR-0377 §4:3: the upgrade past 20 gives every answer who tapped, read as the
        # request's person's at no recorded level.
        if held <= _LAST_UNTAPPED_LABEL:
            self._record_tappers(conn)
        # ADR-0393 §4:6, §5:4: the upgrade past 22 scores every task and request, and gives
        # each the person it is for as its mark, before the cascades' retirement below
        # reads a task as this build's.
        if held <= _LAST_UNSCORED_LABEL:
            self._record_scores(conn, ("scheduled_tasks", "approval_requests"))
        # ADR-0395 §4:5: the upgrade past 23 gives every task and request §3's last row,
        # after its score, before the cascades' retirement reads a task as this build's.
        counts = SaidCounts()
        if held <= _LAST_UNSAID_LABEL:
            self._record_says(conn, ("scheduled_tasks", "approval_requests"), counts)
        # ADR-0352 §2:6: the upgrade past 17 applies the cascade records' reach and drops
        # them, in this transaction.
        if held <= _LAST_CASCADE_LABEL:
            self._retire_cascades(conn)
        # ADR-0383 §5:1: the upgrade past 21 writes the owner's domain into every effect
        # and every observation record.
        if held <= _LAST_HOMELESS_LABEL:
            self._record_homes(conn)
        # ADR-0393 §4:6: and the upgrade past 22 scores every effect and observation record,
        # once each carries the home its score is read from.
        if held <= _LAST_UNSCORED_LABEL:
            self._record_scores(conn, ("activation_effects", "observations"))
        # ADR-0395 §4:5: and the upgrade past 23 gives every observation record §3's last
        # row, once each carries the home and the score it is read after; then §6:3's one
        # event.
        if held <= _LAST_UNSAID_LABEL:
            self._record_says(conn, ("observations",), counts)
            log_said(counts)
        # ADR-0401 §3:1 under ADR-0407 §11: and the upgrade past 24 gives every record its
        # home's people's voices at normal, last, once every earlier step has written the
        # say and level it reads; then §11:4's event.
        if held <= _LAST_UNVOICED_LABEL:
            self._record_voices(conn)

    def _restrict_permissions(self) -> None:
        """Make the database file and any sidecar beside it owner-only (ADR-0004 §4).

        A missing sidecar is the ordinary case rather than a fault — :data:`_SIDECARS`
        names every file SQLite *may* keep, and a cleanly closed database has none of
        them — so absence is tolerated one name at a time. Nothing else is: a sidecar
        this process cannot restrict is a Tier 1 file it is about to write through, so
        that failure propagates and the open fails.

        A *symlink* under a sidecar's name is skipped rather than followed. ``chmod``
        follows links, and ``os.chmod(follow_symlinks=False)`` is unsupported on
        Linux, so restricting one would silently narrow a file that holds none of
        this store's data and that this store has no business modifying.

        Skipping it strands no page anywhere this method could not reach, because
        SQLite does not follow such a link either (verified against 3.53.1, and
        asserted in the conversation store's tests): a symlinked ``-journal`` is not
        a hot journal, so SQLite unlinks *the link* at the first statement and writes
        a real file in its place — which inherits the ``0600`` set just above — and a
        symlinked ``-wal`` on a WAL-mode database is refused outright rather than
        written through. What is left is a check-then-chmod race, and winning it
        needs write access to the database's own directory, which is already past
        ADR-0004 §4 by routes this method could never close.

        A no-op in memory, where there is no file to restrict.
        """
        if self._path == ":memory:":
            return
        database = Path(self._path)
        database.chmod(_OWNER_ONLY)
        for suffix in _SIDECARS:
            sidecar = database.with_name(database.name + suffix)
            if sidecar.is_symlink():
                continue
            with contextlib.suppress(FileNotFoundError):
                sidecar.chmod(_OWNER_ONLY)

    def _verify_or_init_meta(self, conn: sqlite3.Connection) -> int | None:
        """Write the version on a fresh database, upgrade an older one, or refuse it.

        Runs inside the setup transaction, before any record table is created, read or
        written (ADR-0049 §1). A stored ``schema_version`` equal to
        :data:`_SCHEMA_VERSION` opens as it is. One in :data:`_UPGRADABLE` is brought
        forward by :meth:`_upgrade`, one version at a time (ADR-0326 §4:5), inside the
        same transaction, so a failure anywhere in the open — the shape checks that
        follow included — leaves the file as it found it (§4:3). Any other is refused:
        a **newer** label is a file a later build wrote (ADR-0326 §5:3), and an
        **older** one a store written before ADR-0309 §6:1's deploy — before the
        cutover, or before an effect record carried its question part — which has no
        reader (ADR-0309 §6, ADR-0321 §9:2, ADR-0326 §5:1). An unlabelled database is
        one this code is creating now, and it is stamped.

        The marker is read through :meth:`_read_meta`, so a store holding conflicting
        rows for it is refused rather than resolved by row order (issue #349). The
        file's tables are checked before anything is written or upgraded
        (:meth:`_refuse_foreign_tables`), so a missing or rewritten marker cannot pass an
        older store off as a fresh or a current one.

        Returns:
            The label the file held, where it was upgraded from it; ``None`` where it was
            created now or opened at :data:`_SCHEMA_VERSION`.

        Raises:
            PlanningError: If the file holds a table this code does not create, the
                schema version is neither this code's nor one it upgrades, or the
                marker is ambiguous or unparseable.
        """
        version = self._read_meta(conn, "schema_version")
        held = self._meta_int("schema_version", version[0]) if version else None
        self._refuse_foreign_tables(conn, held)
        if held is None:
            conn.execute(
                "INSERT INTO meta(key, value) VALUES ('schema_version', ?)",
                (str(_SCHEMA_VERSION),),
            )
            return None
        if held == _SCHEMA_VERSION:
            return None
        if held in _UPGRADABLE:
            self._upgrade(conn, held)
            return held
        if held > _SCHEMA_VERSION:
            msg = (
                f"the plan store at {self._path!r} has schema_version={held}, newer than "
                f"this code reads (version {_SCHEMA_VERSION}); a later build wrote it, and "
                f"no build opens a file whose label is newer than its own (ADR-0326 §5:3)"
            )
            raise PlanningError(msg)
        msg = (
            f"the plan store at {self._path!r} has schema_version={held}, but this code "
            f"reads version {_SCHEMA_VERSION} and upgrades "
            f"{', '.join(str(one) for one in _UPGRADABLE)}; refusing to open it rather than "
            f"read it blindly (a store written before the cutover, or before the question "
            f"part, has no reader: ADR-0309 §6, ADR-0321 §9:2, ADR-0326 §5:1)"
        )
        raise PlanningError(msg)

    def _upgrade(self, conn: sqlite3.Connection, held: int) -> None:
        """Bring a file at ``held`` forward to :data:`_SCHEMA_VERSION`, in place.

        Each step converts one version to the next (ADR-0326 §4:5) and carries every
        record the file holds (§4:4). It runs on the open's own transaction, before a
        record is read or written, and a raise anywhere in the open rolls back the
        steps already taken (§4:3).

        **12 → 13** (ADR-0329 §16:10): the store gains the ``observations`` table, which
        the open's ``CREATE TABLE IF NOT EXISTS`` creates, empty, in this same
        transaction; no stop or effect record changes, and the observation issuer is
        absent, which reads as nothing issued. So the step is the label alone.

        **13 → 14** (ADR-0329 §16:1, #3205): a finding gains ``supply`` and ``written``,
        each with an empty default, and the record is its blob, so every record the file
        holds reads back as it was with both empty. No row is rewritten, and the step is
        the label alone again.

        **14 → 15** (ADR-0346 §4:5, §4:6, §6:5, §6:8): a finding gains ``annotations``,
        a record ``declines`` and an outcome ``unclear`` and ``asked``, each with an
        empty default, so every record reads back as it was with them empty, and the
        step is the label alone once more.

        **15 → 16** (ADR-0350 §12:3): the store gains ``scheduled_tasks``, which the
        open's ``CREATE TABLE IF NOT EXISTS`` creates, empty, in this same transaction.
        No record changes, so the step is the label alone. (``cascade_records``, which
        16 also added, is never created for a file a step brings past 17.)

        **16 → 17** (ADR-0340 §9:3-§9:4): a task's when may be a rule, and a task with a
        rule holds more than one occurrence. Every task a file at 16 holds is one-off and
        reads back as it was, so no row is rewritten and the step is the label alone.

        **17 → 18** (ADR-0352 §2:6, §6:4): the store loses ``cascade_records``. The step
        moves the label here, and :meth:`_retire_cascades` applies the records' reach and
        drops the table once the record tables are verified, in this same transaction.

        **18 → 19** (ADR-0361 §8:2): the store gains ``approval_requests``, which the
        open's ``CREATE TABLE IF NOT EXISTS`` creates, empty, in this same transaction. An
        effect record's ``ticket`` and ``request`` default to empty, so every record reads
        back as it was, no row is rewritten, and the step is the label alone.

        **19 → 20** (ADR-0368 §6:1, §6:3, §6:4): a scheduled task records who set it and
        how sure. The step moves the label here, and :meth:`_record_task_setters` rewrites
        each task's blob once the record tables are verified, in this same transaction.

        **20 → 21** (ADR-0377 §4:1, §4:3): a request's answer records who tapped and how
        sure. The step moves the label here, and :meth:`_record_tappers` rewrites each
        answered request's blob once the record tables are verified, in this same
        transaction.

        **21 → 22** (ADR-0383 §5:1, ADR-0386 §5): each effect record and each observation
        record carries its home. The step moves the label here; the open adds the two home
        columns to both tables before it verifies them, and :meth:`_record_homes` writes
        the owner's domain into every such record once they are verified, in this same
        transaction.

        **22 → 23** (ADR-0393 §4:2, §4:6, §5:4): every record but a stop record carries
        its score, and each task and request its mark. The step moves the label here, and
        :meth:`_record_scores` rewrites each such blob once the record tables are verified,
        in this same transaction.

        **23 → 24** (ADR-0395 §4:1, §4:5): every task, request and observation record, and
        each memory an observation record holds as framed, carries its say and its level.
        The step moves the label here, and :meth:`_record_says` rewrites each such blob
        once the record tables are verified, in this same transaction.

        **24 → 25** (ADR-0401 §3:1, under ADR-0407 §11): every task, request and
        observation record, and each memory an observation record holds as framed, takes
        its home's people's voices at normal, and a task's setting its person at normal.
        The step moves the label here, and :meth:`_record_voices` rewrites each such record
        once every earlier step has run, in this same transaction.

        **25 → 26** (ADR-0408 §6:1, §6:7, §7:2): a request's call may record its place and
        a message's effect record its ticket. No stored request holds a ``send_text`` call
        and no stored message carries a ticket, so every record reads back as it was, no
        row is rewritten, and the step is the label alone.

        **26 → 27** (ADR-0417 §8:2, §8:3, §8:6): ADR-0417's format step. Every record a
        file holds stores a placement, a say, a level, a mark or a home, which no record
        stores from here (§9:1). The step moves the label here, and once every earlier
        step has run, the open drops every record table and makes it again, and resets
        ``meta`` to the label (:func:`_drop_every_record`), under the owner's ruling
        recorded on issue #3998.

        **27 → 28** (ADR-0418 §5:5, §5:9): each scheduled task stores its requesters in
        place of who set it. The step moves the label here, and :meth:`_record_requesters`
        rewrites each task's blob once every earlier step has run, in this same transaction.

        **28 → 29** (ADR-0418 §7:1, §7:2, §7:5): each approval request stores its addressees
        in place of its person, and each answer its speaker and sureness in place of its
        person and level. The step moves the label here, and :meth:`_record_addressees`
        rewrites each request's blob once every earlier step has run, in this same
        transaction.

        **29 → 30** (ADR-0420 §6:12): a message's effect record may carry its words. No
        stored record holds any, so every record reads back as it was, no row is rewritten,
        and the step is the label alone.
        """
        for step in range(held, _SCHEMA_VERSION):
            conn.execute("UPDATE meta SET value = ? WHERE key = 'schema_version'", (str(step + 1),))

    def _record_tappers(self, conn: sqlite3.Connection) -> None:
        """Give every answer a file stored before ADR-0377 §4:1 who tapped (§4:3).

        Run in the open's transaction, after the record tables are verified, for a file
        the open upgraded from :data:`_LAST_UNTAPPED_LABEL` or below, and before anything
        reads a request as this build's. Each answered request's answer gains ``person``,
        the request's person, since ADR-0361 §4:8 carried out a tap from no one else, and
        ``level``, ``None``: not recorded, never a level (§4:3), which a check reads as
        none (§4:4). Every other byte's value is kept (ADR-0326 §4:4), and a request with
        no answer is not rewritten.

        The rewrite is of the stored JSON, not through this build's model, so a later
        step's own change to the request meets the blob this step leaves. A row that is
        not a request as an earlier release wrote one is refused as damage (ADR-0326
        §5:1), and the open, with every step it took, is rolled back (§4:3).

        Raises:
            PlanningError: If a stored request is not a JSON object naming its person, its
                answer is neither absent nor an object, or it already records a tapper.
        """
        rows = conn.execute("SELECT id, data FROM approval_requests").fetchall()
        for request_id, data in rows:
            record = _untapped_request(request_id, data)
            answer = record.get("answer")
            if answer is None:
                continue
            answer["person"] = record["person"]
            answer["level"] = None
            conn.execute(
                "UPDATE approval_requests SET data = ? WHERE id = ?",
                (_encoded_record("approval request", request_id, record), request_id),
            )

    def _record_homes(self, conn: sqlite3.Connection) -> None:
        """Write the owner's domain into every record a file stored before its home (§5:1).

        Run in the open's transaction, after the record tables are verified, for a file
        the open upgraded from :data:`_LAST_HOMELESS_LABEL` or below, and before anything
        reads a record as this build's. Every effect record and every observation record
        the file holds gains ``home``, the owner's domain, in its blob and in its two
        columns, whatever the works that wrote them were for: nothing asks the owner
        anything (ADR-0383 §5:1). Every other byte's value is kept (ADR-0326 §4:4), and no
        task, request or stop record changes (ADR-0383 §3).

        The rewrite is of the stored JSON, not through this build's model, so a later
        step's own change to a record meets the blob this step leaves. A row that is not a
        record as an earlier release wrote one is refused as damage (ADR-0326 §5:1), and
        the open, with every step it took, is rolled back (§4:3).

        Raises:
            PlanningError: If a stored record is not a JSON object, or already carries a
                home.
        """
        owners = RecordHome.owners()
        home = owners.model_dump(mode="json")
        for table, key, what in (
            ("activation_effects", "id", "activation effect"),
            ("observations", "episode_id", "observation record"),
        ):
            rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
            for row_key, data in rows:
                record = _homeless_record(what, row_key, data)
                record["home"] = home
                conn.execute(
                    f"UPDATE {table} SET data = ?, home_kind = ?, home_id = ? "  # noqa: S608 — constants only
                    f"WHERE {key} = ?",
                    (
                        _encoded_record(what, row_key, record),
                        owners.kind.value,
                        owners.id,
                        row_key,
                    ),
                )

    def _record_scores(self, conn: sqlite3.Connection, tables: tuple[str, ...]) -> None:
        """Score every record of ``tables`` a file stored before ADR-0393 §4:2 (§4:6, §5:4).

        Run in the open's transaction, after the record tables are verified, for a file the
        open upgraded from :data:`_LAST_UNSCORED_LABEL` or below, and before anything reads
        a record of them as this build's. Each record's blob gains ``placement``, its home's
        people (:func:`~ai_assistant.core.types.home_score`), set by derivation with no
        instant: no record of the plan store had a score of its own, so none had a setter
        or an instant to keep, and none is anyone's afterwards (§4:6). Each task's and each
        request's blob also gains ``mark``, the person it is for, by name (§5:4's last
        limb): its ``person``, whom ADR-0383 §3 reads as its home. An observation record's
        findings have each score respelled from its stored word to the people set it names,
        with its setter and instant kept (:func:`_respelled_findings`). Nothing is written
        into the reserved names (§8:1), and every other byte's value is kept (ADR-0326
        §4:4).

        The rewrite is of the stored JSON, not through this build's model, so it meets the
        blob every earlier step leaves. A row that is not a record as an earlier release
        wrote one is refused as damage (ADR-0326 §5:1), and the open, with every step it
        took, is rolled back (§4:3).

        Args:
            conn: The open's connection.
            tables: Which of :data:`_SCORED_TABLES` to score.

        Raises:
            PlanningError: If a stored record is not a JSON object naming a home it can
                read, already carries a score or a mark, or carries a finding's score in
                no shape an earlier release wrote.
        """
        for table, key, what, marked, after in _SCORED_TABLES:
            if table not in tables:
                continue
            rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
            for row_key, data in rows:
                held = _unscored_record(what, row_key, data, marked=marked)
                home = _upgraded_home(held, marked=marked)
                if home is None or after not in held:  # `_unscored_record` refuses no home
                    msg = (
                        f"the plan store holds {what} {row_key!r} in no shape a release "
                        f"before label {_LAST_UNSCORED_LABEL + 1} wrote; the store is "
                        f"damaged (ADR-0326 §5:1)"
                    )
                    raise PlanningError(msg)
                fields = {"placement": home_score(home, at=None).model_dump(mode="json")}
                if marked:
                    fields["mark"] = home_people(home).model_dump(mode="json")
                record: dict[str, Any] = {}
                for name, value in held.items():
                    record[name] = value
                    if name == after:
                        record.update(fields)
                if table == "observations":
                    _respelled_findings(what, row_key, record)
                conn.execute(
                    f"UPDATE {table} SET data = ? WHERE {key} = ?",  # noqa: S608 — constants only
                    (_encoded_record(what, row_key, record), row_key),
                )

    def _record_says(
        self, conn: sqlite3.Connection, tables: tuple[str, ...], counts: SaidCounts
    ) -> None:
        """Give every record of ``tables`` a file stored before ADR-0395 §3's last row.

        Run in the open's transaction, after the record tables are verified, for a file the
        open upgraded from :data:`_LAST_UNSAID_LABEL` or below, and before anything reads a
        record of them as this build's. Each task's and request's blob gains ``say`` and
        ``level`` after its ``mark``, and each observation record's after its
        ``placement``, with each framed memory's after its ``home``: its home's people's
        say, never a stranger's, and weak where it carries the outside-content mark, as
        :mod:`ai_assistant.planning._says_upgrade` reads it. Every other byte's value is
        kept (ADR-0326 §4:4), and no effect or stop record changes (§4:1).

        The rewrite is of the stored JSON, so it meets the blob every earlier step leaves.
        A row that is not a record as an earlier release wrote one is refused as damage
        (ADR-0326 §5:1), and the open, with every step it took, is rolled back (§4:3).

        Args:
            conn: The open's connection.
            tables: Which of ``scheduled_tasks``, ``approval_requests`` and
                ``observations`` to rewrite.
            counts: Where each record's level is counted, for §6:3's event.

        Raises:
            PlanningError: If a stored record is not a JSON object naming a home it can
                read and its say is of, already carries a say or a level, or is in no
                other shape a release before label 24 wrote.
        """
        for table, key, what, marked, kind in _SAID_TABLES:
            if table not in tables:
                continue
            rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
            for row_key, data in rows:
                record = _unsaid_record(what, row_key, data)
                home = _upgraded_home(record, marked=marked)
                levels = None if home is None else _said(table, record, home)
                if levels is None:
                    msg = (
                        f"the plan store holds {what} {row_key!r} in no shape a release "
                        f"before label {_LAST_UNSAID_LABEL + 1} wrote; the store is damaged "
                        f"(ADR-0326 §5:1)"
                    )
                    raise PlanningError(msg)
                level, framed = levels
                counts.count(kind, level)
                for one in framed:
                    counts.count("framed", one)
                conn.execute(
                    f"UPDATE {table} SET data = ? WHERE {key} = ?",  # noqa: S608 — constants only
                    (_encoded_record(what, row_key, record), row_key),
                )

    def _record_voices(self, conn: sqlite3.Connection) -> None:
        """Give every record a file stored before ADR-0407 §11's step its voices (§11:1).

        Run in the open's transaction, last, for a file the open upgraded from
        :data:`_LAST_UNVOICED_LABEL` or below, once every earlier step has written the say
        and level it reads, and before anything reads a record as this build's. Each
        task, request and observation record, and each framed memory, takes its home's
        people's say at normal, a task's setting names its person at normal, and a
        request's answer, its tap, names its tapper at normal where it names a person
        (ADR-0409 §5:5, :func:`~ai_assistant.planning._says_upgrade.voiced_record`); the
        marks, the tapper and every other byte's value stay (ADR-0326 §4:4), and no effect
        or stop record, which carry no voice, is read. A row the step does not change is
        not rewritten. Then §11:4's one event of counts.

        The rewrite is of the stored JSON, so it meets the blob every earlier step leaves.
        A row that is not a record as a build at label 24 wrote one is refused as damage
        (ADR-0326 §5:1), and the open, with every step it took, is rolled back (§4:3).

        Raises:
            PlanningError: If a stored record is not a JSON object naming a home it can
                read, or carries a say, a level or a setting, or a framed memory a home, a
                say or a level, in no stored form.
        """
        counts = VoicesCounts()
        for table, key, what, marked, kind in _SAID_TABLES:
            rows = conn.execute(f"SELECT {key}, data FROM {table}").fetchall()  # noqa: S608 — constants only
            for row_key, data in rows:
                record = _unvoiced_record(what, row_key, data)
                home = _upgraded_home(record, marked=marked)
                changed = (
                    None
                    if home is None
                    else voiced_record(
                        record,
                        home,
                        task=table == "scheduled_tasks",
                        request=table == "approval_requests",
                    )
                )
                if changed is None:
                    msg = (
                        f"the plan store holds {what} {row_key!r} in no shape a release "
                        f"before label {_LAST_UNVOICED_LABEL + 1} wrote; the store is damaged "
                        f"(ADR-0326 §5:1)"
                    )
                    raise PlanningError(msg)
                own, framed = changed
                counts.count(kind, changed=own)
                for one in framed:
                    counts.count("framed", changed=one)
                if own or any(framed):
                    conn.execute(
                        f"UPDATE {table} SET data = ? WHERE {key} = ?",  # noqa: S608 — constants only
                        (_encoded_record(what, row_key, record), row_key),
                    )
        log_voices(counts)

    def _record_task_setters(self, conn: sqlite3.Connection) -> None:
        """Give every task a file stored before ADR-0368 §6:3 who set it (§6:1, §6:4).

        Run in the open's transaction, after the record tables are verified, for a file
        the open upgraded from :data:`_LAST_UNSET_LABEL` or below, and before anything
        reads a task as this build's. Each task's blob gains the three fields and keeps
        every other byte's value (ADR-0326 §4:4):

        - a task the person set (``author`` ``person``) records the person it is for as
          its author's person, at :data:`_UPGRADED_PERSONS_LEVEL`: the owner, the hub's
          only person when it was set;
        - a task the assistant set records no person, at none (§6:1's last clause);
        - neither records a connection, since none was recorded of where it was set, so a
          grant's condition naming a connection is met in no such task's work.

        The rewrite is of the stored JSON, not through this build's model, so a later
        step's own change to the task meets the blob this step leaves. A row that is not
        a task as an earlier release wrote one is refused as damage (ADR-0326 §5:1), and
        the open, with every step it took, is rolled back (§4:3).

        Raises:
            PlanningError: If a stored task is not a JSON object naming its person and an
                author of the person or the assistant, or already records a setter.
        """
        rows = conn.execute("SELECT id, data FROM scheduled_tasks").fetchall()
        for task_id, data in rows:
            record = _unset_task(task_id, data)
            persons = record["author"] == ScheduledTaskAuthor.PERSON.value
            record["author_person"] = record["person"] if persons else None
            record["setting_level"] = (
                _UPGRADED_PERSONS_LEVEL.value if persons else Sureness.NONE.value
            )
            record["setting_connection"] = None
            conn.execute(
                "UPDATE scheduled_tasks SET data = ? WHERE id = ?",
                (_encoded_task(task_id, record), task_id),
            )

    def _refuse_foreign_tables(self, conn: sqlite3.Connection, held: int | None) -> None:
        """Refuse a file holding a table this code does not create, at the label it holds.

        The version marker is what tells a store written before the cutover from this
        one, but a marker is one row: deleted, a pre-cutover file reads as a database
        this code is creating and is stamped, and rewritten to a label this code opens,
        it reads as current.
        Either way its ``goals``, ``plans`` or ``executions`` would stay in the file and
        outside :meth:`SqlitePlanStore.export` and :meth:`SqlitePlanStore.clear`,
        which is ADR-0004 §6 failing in silence. So the tables are read first: a file
        this code wrote holds ``meta`` and :data:`_RECORD_COLUMNS`' tables and nothing
        else, and any other table is refused before anything is written. Nothing in it
        is read or migrated (ADR-0309 §6). SQLite's own ``sqlite_`` tables are not the
        file's records and are passed over. A file labelled
        :data:`_LAST_CASCADE_LABEL` or below may also hold :data:`_RETIRED_CASCADES`,
        which its upgrade retires (ADR-0352 §6:4); an unlabelled file or a later one may
        not.

        Args:
            conn: The open's connection.
            held: The label the file holds, or ``None`` where it holds none.

        Raises:
            PlanningError: If the file holds any other table.
        """
        retired = {_RETIRED_CASCADES} if held is not None and held <= _LAST_CASCADE_LABEL else set()
        own = {"meta", *_RECORD_COLUMNS, *retired}
        foreign = sorted(
            str(name)
            for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
            # Lower-cased: SQLite identifiers are case-insensitive, so `META` is `meta`.
            if str(name).lower() not in own and not str(name).lower().startswith("sqlite_")
        )
        if not foreign:
            return
        msg = (
            f"the plan store at {self._path!r} holds tables this code neither creates nor "
            f"reads ({', '.join(foreign)}); a store written before the cutover has no reader "
            f"(ADR-0309 §6), and opening this one would leave their records outside export "
            f"and clear (ADR-0004 §6), so it is refused as it stands"
        )
        raise PlanningError(msg)

    def _retire_cascades(self, conn: sqlite3.Connection) -> None:
        """Apply the reach of a file's cascade records once, then drop them (ADR-0352 §2:6).

        Run in the open's transaction, after the record tables are verified, for a file
        the open upgraded from :data:`_LAST_CASCADE_LABEL` or below. Every pending
        occurrence of a task whose lineage carries a cascade record ends *cancelled*, as
        ADR-0350 §7:5's push step refused it before; the activation of every occurrence
        below one marked pushed, its outcome unwritten, gets a stop record, so ADR-0350
        §8:1 ends it *stopped* at start and never pushes it again; and the table is
        dropped. :func:`~ai_assistant.planning.scheduled_tasks.decide_cascade_retirement`
        decides which. A file that never held the table, one upgraded from 15 or below,
        has nothing to retire.

        Each record is revalidated as the activation id it was written as, so a row an
        outside writer blanked is refused as damage (ADR-0326 §5:1), and the open, with
        every step it took, is rolled back (§4:3).

        Raises:
            PlanningError: If a cascade record or a scheduled task does not validate, or
                the clock's reading is not a conforming one.
            _ClockFailedError: Carrying what the clock itself raised, which the open raises
                again unwrapped (ADR-0026 §2).
        """
        present = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND lower(name) = ?",
            (_RETIRED_CASCADES,),
        ).fetchone()
        if present is None:
            return
        cascades = {
            revalidated_activation_id(row[0])
            for row in conn.execute(
                f"SELECT activation_id FROM {_RETIRED_CASCADES}"  # noqa: S608 — only a constant is interpolated
            ).fetchall()
        }
        try:
            now = self._now()
        except PlanningError:
            raise
        except Exception as exc:
            raise _ClockFailedError(exc) from exc
        # ADR-0417 §8:8: the tasks are read and written back as the build before the
        # format step read and wrote them (`_built_shapes`), so the step does what it did.
        schedule, built = self._schedule_at_base(conn, now)
        stops = decide_cascade_retirement(schedule, cascades)
        self._persist_at_base(conn, schedule, built)
        for activation_id in stops:
            conn.execute(
                "INSERT INTO stopped_activations(activation_id) VALUES (?) "
                "ON CONFLICT(activation_id) DO NOTHING",
                (activation_id,),
            )
        conn.execute(f"DROP TABLE {_RETIRED_CASCADES}")

    def _schedule_at_base(
        self, conn: sqlite3.Connection, now: datetime
    ) -> tuple[Schedule, dict[str, dict[str, Any]]]:
        """The schedule as the build before the format step read it, and its built fields.

        For :meth:`_retire_cascades` alone (ADR-0417 §8:8). As :meth:`_schedule` reads
        it, every task through :func:`~ai_assistant.planning._built_shapes.task_at_base`
        and reconciled with its promoted columns.

        Raises:
            PlanningError: If a stored task is no task the base build read, or disagrees
                with its columns.
        """
        where, params = self._tasks_seen()
        tasks: dict[str, ScheduledTask] = {}
        built: dict[str, dict[str, Any]] = {}
        for row in conn.execute(
            "SELECT " + _TASK_COLUMNS + f" FROM scheduled_tasks WHERE {where} "  # noqa: S608 — module text and placeholders; values bound
            "ORDER BY written_seq ASC",
            params,
        ).fetchall():
            try:
                task, parts = task_at_base(json.loads(str(row[3])))
            except (ValueError, RecursionError) as exc:  # a ValidationError among them
                msg = f"the plan store holds a scheduled task that no longer validates: {exc}"
                raise PlanningError(msg) from exc
            if (row[0], row[1], row[2]) != (task.id, task.person, task.parent):
                msg = f"the plan store at {self._path!r} holds a scheduled task whose record "
                msg += "disagrees with its columns; the store is corrupt"
                raise PlanningError(msg)
            tasks[task.id] = task
            built[task.id] = parts
        return Schedule(tasks=tasks, now=now), built

    @staticmethod
    def _persist_at_base(
        conn: sqlite3.Connection, schedule: Schedule, built: dict[str, dict[str, Any]]
    ) -> None:
        """Write back the tasks :meth:`_retire_cascades` changed, as the base build wrote them.

        Each with its built fields where that build wrote them
        (:func:`~ai_assistant.planning._built_shapes.task_text_at_base`). The retirement
        ends occurrences and adds and removes no task.

        Raises:
            PlanningError: If the decision added or removed a task.
        """
        if schedule.removed or any(one not in built for one in schedule.changed):
            msg = "the cascade records' retirement adds and removes no task"
            raise PlanningError(msg)
        for task_id in schedule.changed:
            conn.execute(
                "UPDATE scheduled_tasks SET data = ? WHERE id = ?",
                (task_text_at_base(schedule.tasks[task_id], built[task_id]), task_id),
            )

    def _verify_record_tables(self, conn: sqlite3.Connection) -> None:
        """Check each record table *is* the shape this store's guarantees rest on.

        ``CREATE TABLE IF NOT EXISTS`` is a no-op against a pre-existing table of a
        different shape, and nothing would validate the columns afterwards, so every
        guarantee built on those columns could be silently absent on a hand-built or
        corrupt file (issue #373). This is the same fail-open #349 closed for
        ``meta``: an object's name is not evidence about the object.

        So each table is read back with ``PRAGMA table_info`` and required to carry
        its :data:`_RECORD_COLUMNS` at the expected **affinity** — affinity, not the
        exact declared type, because that is what SQLite's ordering, comparison and
        storage actually key on (a ``TEXT`` ``claimed_seq`` orders lexically) — and
        ``NOT NULL`` where the schema declares it. Its ``PRIMARY KEY`` is verified
        too, because the ``ON CONFLICT`` writes and per-id uniqueness rest on it.
        Extra columns are tolerated: the store names every column it reads and
        writes, so a superset cannot mislead it, while a *missing*, wrong-affinity,
        wrongly-nullable or unkeyed one can.

        Runs at open, before any record is read or written, on ADR-0049 §1's
        posture: refuse a store whose guarantees cannot hold rather than open it and
        fail — or silently misbehave — at the first query.

        **Scope (deliberate, not exhaustive).** These checks defend against a shape
        mismatch that **silently subverts a store guarantee** — a check passes yet the
        store misbehaves invisibly: a lexical ``claimed_seq``, a case-folded id, a
        mutating trigger. They do **not** attempt exhaustive validation against a
        *hostile* hand-built schema. A construction that makes an operation fail
        **loudly** — a ``CHECK`` constraint, a generated column, an extra ``UNIQUE``
        index, ``WITHOUT ROWID``, a ``DEFAULT`` expression — surfaces a clear
        ``PlanningError`` at the write rather than silent corruption, and is out of
        scope: the plan database lives on the user's local disk (ADR-0004 §2), so
        anyone who can rewrite its schema already owns the data and the schema is not
        a security boundary against them.

        Raises:
            PlanningError: If a record table lacks an expected column, carries one at
                the wrong affinity or nullability, is not keyed as declared, or any
                table the store writes carries a trigger.
        """
        self._verify_no_triggers(conn)
        for table, expected in _RECORD_COLUMNS.items():
            # table_info rows are (cid, name, type, notnull, dflt_value, pk). Column
            # names are lower-cased: SQLite identifiers are case-insensitive, so a
            # `DATA` column is the `data` column and a case-variant but otherwise
            # compatible schema must be accepted, not refused (the names in
            # `_RECORD_COLUMNS` are the lower-case form).
            actual = {
                str(row[1]).lower(): (_affinity(str(row[2])), bool(row[3]))
                for row in conn.execute(f"PRAGMA table_info('{table}')")
            }
            self._verify_columns(table, expected, actual)
            self._verify_primary_key(conn, table)

    def _verify_no_triggers(self, conn: sqlite3.Connection) -> None:
        """Refuse a trigger on any table this store writes — ``meta`` included.

        The column and key checks describe a table's *shape*, but a pre-existing
        table of the exact shape can still carry an ``AFTER INSERT``/``UPDATE``
        trigger that silently subverts a write: one that rewrites ``NEW.id`` or
        corrupts ``data`` leaves a claim reporting a record stored while the row was
        moved underneath it, and one on ``meta`` can relabel the schema version the
        open was decided on. Both are *silent*: every other check passes. This store
        creates no triggers, so any trigger on a table it writes is foreign and there
        is no shape reading that makes a mutating one safe — refuse it at open.

        Raises:
            PlanningError: If any trigger is defined on a record table or ``meta``.
        """
        written_tables = {*_RECORD_COLUMNS, "meta"}
        triggers = sorted(
            str(name)
            for name, table in conn.execute(
                "SELECT name, tbl_name FROM sqlite_master WHERE type = 'trigger'"
            )
            # tbl_name is lower-cased: SQLite identifiers are case-insensitive, so a
            # trigger on `META` binds the same table as one on `meta`.
            if str(table).lower() in written_tables
        )
        if not triggers:
            return
        msg = (
            f"the plan store at {self._path!r} has triggers on the tables it writes "
            f"({', '.join(triggers)}); this store creates none, and a trigger can silently "
            f"rewrite or corrupt a row under a write it reported as stored, so it will not "
            f"open a database that can subvert its writes"
        )
        raise PlanningError(msg)

    def _verify_columns(
        self,
        table: str,
        expected: dict[str, tuple[str, bool]],
        actual: dict[str, tuple[str, bool]],
    ) -> None:
        """Require each column at its affinity and, where declared, its NOT NULL."""
        for column, (affinity, not_null) in expected.items():
            found = actual.get(column)
            if found is None:
                problem = "is absent"
            elif found[0] != affinity:
                problem = f"has {found[0]} affinity, not the {affinity} affinity"
            elif not_null and not found[1]:
                problem = "is nullable, not the NOT NULL"
            else:
                continue
            msg = (
                f"the plan store at {self._path!r} has a {table} table whose {column} "
                f"column {problem} this store's guarantees rest on (ADR-0049 §1); refusing "
                f"to open a table it did not shape rather than read or write records against "
                f"columns that will silently misbehave"
            )
            raise PlanningError(msg)

    def _verify_primary_key(self, conn: sqlite3.Connection, table: str) -> None:
        """Require ``table``'s primary key to be exactly its declared column, BINARY.

        The ``ON CONFLICT`` writes and the per-id uniqueness every record read assumes
        need the declared column to be the primary key; a pre-existing table without
        it, or keyed on something else, opens a store whose guarantee is silently
        absent (#373). The **collation** is load-bearing too: a ``COLLATE NOCASE`` key
        folds ``"A"`` and ``"a"`` into one row, so a claim of a case-variant id is
        refused as held, or a stop of one activation refuses another's claims —
        ``Identifier`` is case-sensitive, and ADR-0049 §1's schema is the default
        ``BINARY``.

        Read from the primary key's own index (``PRAGMA index_list`` origin ``pk``,
        then ``index_xinfo`` for its key columns and their collations), so both the
        column set and the collation are checked against the object rather than the
        column names alone.

        Raises:
            PlanningError: If the primary key is absent, over the wrong columns, or
                not BINARY-collated.
        """
        pk_indexes = [
            str(row[1])
            for row in conn.execute(f"PRAGMA index_list('{table}')")
            if row[3] == "pk"  # index_list rows are (seq, name, unique, origin, partial)
        ]
        # index_xinfo rows are (seqno, cid, name, desc, coll, key); key == 1 marks a
        # key column (vs an appended rowid), so a single-column pk yields one entry.
        # Names are lower-cased and the collation upper-cased: SQLite identifier and
        # collation names are both case-insensitive, so `ID`/`id` and `binary`/
        # `BINARY` are the same and a case-variant schema is not refused for casing.
        key_columns = (
            [
                (str(row[2]).lower(), str(row[4]).upper())
                for row in conn.execute(f"PRAGMA index_xinfo('{pk_indexes[0]}')")
                if row[5]
            ]
            if len(pk_indexes) == 1
            else []
        )
        expected = _RECORD_PRIMARY_KEY[table]
        if key_columns == [(column, "BINARY") for column in expected]:
            return
        if not key_columns:
            detail = "no PRIMARY KEY"
        elif [column for column, _coll in key_columns] != list(expected):
            detail = f"a PRIMARY KEY over {', '.join(column for column, _coll in key_columns)}"
        else:
            collations = ", ".join(sorted({collation for _column, collation in key_columns}))
            detail = f"a {collations}-collated {', '.join(expected)} PRIMARY KEY"
        msg = (
            f"the plan store at {self._path!r} has a {table} table with {detail}, not the "
            f"exact BINARY {', '.join(expected)} PRIMARY KEY (ADR-0049 §1) its upsert and "
            f"per-id uniqueness rest on; refusing to open a table it did not shape"
        )
        raise PlanningError(msg)

    def _read_meta(self, conn: sqlite3.Connection, key: str) -> list[Any]:
        """Return every value stored under ``key``, refusing an ambiguous store.

        ``meta``'s ``key TEXT PRIMARY KEY`` makes a second row for one key
        unreachable in a table *this* code created — but ``CREATE TABLE IF NOT
        EXISTS`` is a no-op against a pre-existing ``meta`` declared without that
        constraint, so a corrupt, hand-built or externally-migrated file can hold
        both ``('schema_version', '11')`` and ``('schema_version', '999')``.
        Collapsing the table into a ``dict`` kept whichever row SQLite returned
        last, which left the refusal in :meth:`_verify_or_init_meta` decided by
        **row order**: the same two rows in the other order opened the store on an
        unsupported schema (issue #349). That is a fail-open in a check whose only
        job is to refuse a database this code cannot read.

        Returns:
            The values found: empty when ``key`` is absent, otherwise exactly one.
            A row holding SQL ``NULL`` is a *present* row rather than an absent
            key — it comes back as ``[None]`` and is refused by :meth:`_meta_int`,
            instead of being silently re-inserted beside.

        Raises:
            PlanningError: If ``key`` has more than one row.
        """
        rows = conn.execute(_READ_META, (key,)).fetchall()
        if len(rows) > 1:
            found = ", ".join(sorted({repr(row[0]) for row in rows}))
            msg = (
                f"the plan store at {self._path!r} holds {len(rows)} {key} rows "
                f"({found}); the store cannot say which one it is and is corrupt"
            )
            raise PlanningError(msg)
        return [row[0] for row in rows]

    def _meta_int(self, key: str, raw: Any) -> int:
        """Parse a stored integer, translating corruption to ``PlanningError``.

        A non-numeric ``schema_version`` is a corrupt or tampered store, not a Python
        exception to leak past this layer's initialisation boundary (ADR-0049 §1).
        """
        msg = (
            f"the plan store at {self._path!r} holds a non-numeric {key} "
            f"({raw!r}); the store is corrupt"
        )
        # The values this code writes are always TEXT, but `CREATE TABLE IF NOT
        # EXISTS` also accepts a pre-existing `meta` whose `value` column has no
        # declared type, and SQLite then returns whatever was stored — a REAL, a
        # BLOB, a NULL. Only a string or an integer is parsed: `int(float("inf"))`
        # raises `OverflowError` and `int(None)` a `TypeError`, neither of which is
        # a `ValueError` nor an `AssistantError`, so both would leave this layer's
        # boundary through a hole. `bool` is an `int` in Python, so it is named
        # rather than left to read as version 0 or 1.
        if isinstance(raw, bool) or not isinstance(raw, str | int):
            raise PlanningError(msg)
        try:
            return int(raw)
        except ValueError as exc:
            raise PlanningError(msg) from exc

    def _now(self) -> datetime:
        """The guarded clock's reading, as `planning`'s own error (ADR-0026 §4).

        Raises:
            PlanningError: If the injected clock's reading is not a conforming
                one — naive, indeterminate, or outside the localizable range.
        """
        try:
            return self._clock()
        except ClockReadingError as exc:
            raise PlanningError(str(exc)) from exc

    def _transaction(self, what: str) -> AbstractContextManager[sqlite3.Connection]:
        """Run the block inside one ``BEGIN IMMEDIATE`` transaction, translating failures.

        ``IMMEDIATE`` takes the write lock up front rather than at the first
        write, which is what puts the *reads* every mutation here decides on
        under it: the stop record and the held and matching records a claim is
        decided against, and the held record a finish is applied to. A deferred
        begin would leave each of those outside the lock and let a second process
        act on the state it read (ADR-0049 §1).

        ``what`` reads as the tail of ``failed to {what}``, which is the message
        :func:`_wrap` composes for the reads that run outside a transaction; the
        two spellings are deliberately the same sentence.

        Anything other than a backend failure propagates unchanged, after the
        transaction is rolled back — which is how a refused claim or finish leaves
        nothing behind.

        Raises:
            PlanningError: If the backend fails at any point.
        """
        return transaction(self._conn, what, error=PlanningError)

    # --- a sight (ADR-0383 §7, §8, §11) ----------------------------------------

    def bound(self, sight: Sight) -> SqlitePlanStore:
        """This store, bound to ``sight`` (ADR-0383 §7:1); the Protocol states the rest.

        A shallow copy sharing this store's connection, lock and clock by reference, with
        the sight set: the meet of the one it was already bound to, where it was (§6:6).
        It opens nothing, and closing either closes both.

        The mode it answers in is :meth:`~ai_assistant.core.types.Sight.answered_in`'s:
        withholding for the owner's sight whatever mode this store was built in, with no
        count event (ADR-0385 §3:5), and the mode it was built in for every other.

        Raises:
            ValueError: If this store is already bound to a sight of another reader or
                activation.
        """
        view = copy.copy(self)
        view._sight = sight if self._sight is None else self._sight.meet(sight)
        view._sight_mode = view._sight.answered_in(self._sight_mode)
        return view

    def _withholding_sight(self) -> Sight | None:
        """The sight this store withholds by, or ``None`` where it holds every row."""
        if self._sight is None or self._sight_mode is SightMode.COUNT:
            return None
        return self._sight

    def _effects_seen(self) -> tuple[str, list[object]]:
        """The sight's condition over an effect row: its home, or its activation (§7:4)."""
        sight = self._withholding_sight()
        if sight is None:
            return _EVERY_ROW
        return seen_sql(sight, made_by="activation_id", **DERIVED_HOME)

    def _observations_seen(self) -> tuple[str, list[object]]:
        """The sight's condition over an observation row: its home alone."""
        sight = self._withholding_sight()
        return _EVERY_ROW if sight is None else seen_sql(sight, **DERIVED_HOME)

    def _tasks_seen(self, *, held: bool = True) -> tuple[str, list[object]]:
        """The sight's condition over a task row, its person's domain; negated, not held."""
        sight = self._withholding_sight()
        where, params = _EVERY_ROW if sight is None else seen_person_sql(sight)
        return (where, params) if held else (f"NOT ({where})", params)

    def _requests_seen(self, *, held: bool = True) -> tuple[str, list[object]]:
        """The sight's condition over a request row, its person's domain or who asked it."""
        sight = self._withholding_sight()
        where, params = (
            _EVERY_ROW if sight is None else seen_person_sql(sight, made_by=REQUEST_ASKER)
        )
        return (where, params) if held else (f"NOT ({where})", params)

    def _counted(self, member: str, given: Iterable[tuple[RecordHome | None, str | None]]) -> None:
        """Write §11:1's count of one read, where this store is bound and only counts."""
        if self._sight is not None and self._sight_mode is SightMode.COUNT:
            count_given(self._sight, member=member, given=given)

    # --- stop records and activation effect records ----------------------

    async def record_stop(self, activation_id: str, /) -> None:
        """Write a stop record naming ``activation_id``, idempotently (ADR-0297 §1).

        One ``BEGIN IMMEDIATE`` transaction under the connection lock, so the record and
        any claim are totally ordered: whichever commits first is the one the other
        is decided against.

        Raises:
            PlanningError: If ``activation_id`` is not an identifier, or the backend
                fails.
        """
        named = revalidated_activation_id(activation_id)
        async with self._lock:
            await _run_to_completion(self._record_stop_sync, named)

    def _record_stop_sync(self, activation_id: str) -> None:
        with self._transaction(f"record a stop of activation {activation_id!r}") as conn:
            conn.execute(
                "INSERT INTO stopped_activations(activation_id) VALUES (?) "
                "ON CONFLICT(activation_id) DO NOTHING",
                (activation_id,),
            )

    async def claim_activation_effect(
        self,
        effect: ActivationEffect,
        /,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool = False,
    ) -> ActivationEffectClaim:
        """Claim one effect of an activation by writing its record (ADR-0306 §6:2).

        The stop, the held ids, the matching records and the write are read and
        decided inside one ``BEGIN IMMEDIATE`` transaction, so a second claim of an
        equal call waits on the write lock and then finds the first's record.

        Raises:
            ClaimStopped: If the store holds a stop record for the activation.
            PlanningError: If the id is already held, the record carries an outcome,
                a reason or a position, ``match`` names an id with no UTF-8 encoding
                (which SQLite could not bind), or the backend fails.
        """
        # Snapshotted before the first await, so a caller mutating its record while
        # this call is queued cannot change what is written (ADR-0018 §3).
        record = checked_plain_effect(revalidated_claim(effect))
        named = matched_activations(match)
        async with self._lock:
            return await _run_to_completion(
                self._claim_activation_effect_sync, record, named, deliberate_repeat
            )

    def _claim_activation_effect_sync(
        self,
        record: ActivationEffect,
        named: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> ActivationEffectClaim:
        with self._transaction(f"claim activation effect {record.id!r}") as conn:
            answer = self._decided_claim(conn, record, named, deliberate_repeat)
            if answer is ActivationEffectClaim.CLAIMED:
                _insert_effect(conn, record)
        return answer

    def _decided_claim(
        self,
        conn: sqlite3.Connection,
        record: ActivationEffect,
        named: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> ActivationEffectClaim:
        """Decide one claim on ``conn``, inside the caller's write transaction.

        The stop, the held id, the spend and the backstop, read on the transaction's own
        connection: the claim's step, and the first half of a spawn's (ADR-0350 §3:3).

        Raises:
            ClaimStopped: If the store holds a stop record for the activation.
            PlanningError: If the store already holds a record under the id.
        """
        # The id and the part a call spends are a write's own checks, read over every
        # row whatever the sight (ADR-0383 §7:11); the backstop matches the rows this
        # store, as bound, holds (§7:2).
        held = conn.execute(
            "SELECT 1 FROM activation_effects WHERE id = ?", (record.id,)
        ).fetchone()
        # Every row carrying the part, by its promoted columns or by its record, and
        # each reconciled: a column an outside writer changed or cleared would
        # otherwise hide a spent part and let a second yes run (ADR-0321 §4:9). The
        # record is read through the store's decoder, never as JSON (§7:3).
        part = () if record.part is None else (record.part.round, record.part.part)
        spent = record.part is not None and self._any_carries(
            conn,
            _PART_MATCH.format(keys="(?, ?)", marks="?"),
            (*part, _part_key(*part)),
        )
        # Read in slices on this transaction's own connection, so a match past
        # SQLite's bound is still read whole under the write lock (issue #3296).
        matched = [
            _checked_activation_effect(str(self._path), row)
            for row in _effect_rows(conn, named or (), self._effects_seen())
        ]
        return decide_activation_claim(
            record,
            match=named,
            deliberate_repeat=deliberate_repeat,
            stopped=_is_stopped(conn, record.activation_id),
            held_ids=() if held is None else (record.id,),
            matched=matched,
            spent=spent,
        )

    def _any_carries(self, conn: sqlite3.Connection, match: str, params: Sequence[object]) -> bool:
        """Whether any effect row ``match`` selects carries a key a claim takes once (§7:11).

        The statement fetches each matching row's rowid and whether this store, as bound,
        holds it, and nothing else. Only a held row's columns are then fetched, decoded
        and reconciled, as the unbound check always did; a row it does not hold carries
        the key all the same, and not one of its columns reaches Python, so nothing of a
        record it does not hold is read but that it matched.

        Args:
            conn: The connection, inside the caller's transaction.
            match: The condition selecting the rows that carry the key.
            params: Its parameters, in order.

        Raises:
            PlanningError: If a held row does not decode or disagrees with its columns.
        """
        where, seen = self._effects_seen()
        found = conn.execute(
            f"SELECT {where}, rowid FROM activation_effects WHERE {match}",  # noqa: S608 — module text and placeholders; values bound
            (*seen, *params),
        ).fetchall()
        held = [rowid for flag, rowid in found if flag]
        for start in range(0, len(held), _IN_SLICE):
            part = held[start : start + _IN_SLICE]
            marks = ", ".join("?" for _ in part)
            for row in conn.execute(
                "SELECT " + _EFFECT_COLUMNS + f" FROM activation_effects WHERE rowid IN ({marks})",  # noqa: S608 — only placeholders are interpolated
                part,
            ).fetchall():
                _checked_activation_effect(str(self._path), row)
        return bool(found)

    async def finish_activation_effect(
        self,
        effect_id: str,
        /,
        outcome: ToolOutcome,
        *,
        reason: str | None = None,
        position: int | None = None,
    ) -> None:
        """Write a claimed effect's outcome, once (ADR-0306 §6:4).

        The read of the held record and the write are one ``BEGIN IMMEDIATE``
        transaction, so two finishes of one record cannot both land.

        Raises:
            PlanningError: If ``effect_id`` is not an identifier, the record is not
                held or already finished, the reason is blank or has no UTF-8
                encoding, the reason or position does not belong to the outcome, or
                the backend fails.
        """
        named = checked_effect_id(effect_id)
        async with self._lock:
            await _run_to_completion(
                self._finish_activation_effect_sync, named, outcome, reason, position
            )

    def _finish_activation_effect_sync(
        self, effect_id: str, outcome: object, reason: object, position: object
    ) -> None:
        with self._transaction(f"finish activation effect {effect_id!r}") as conn:
            where, params = self._effects_seen()
            row = conn.execute(
                "SELECT " + _EFFECT_COLUMNS + f" FROM activation_effects WHERE id = ? AND {where}",  # noqa: S608 — module text and placeholders; values bound
                (effect_id, *params),
            ).fetchone()
            held = None if row is None else _checked_activation_effect(str(self._path), row)
            record = finished(held, effect_id, outcome, reason=reason, position=position)
            conn.execute(
                "UPDATE activation_effects SET data = ? WHERE id = ?",
                (record.model_dump_json(), effect_id),
            )

    async def activation_effects(
        self, activation_ids: Sequence[str], /
    ) -> tuple[ActivationEffect, ...]:
        """Return the named activations' effect records, in claim order (ADR-0306 §6:5).

        Raises:
            PlanningError: If ``activation_ids`` is a bare string, or not a sequence
                of strings, names an id with no UTF-8 encoding (which SQLite could not
                bind), or the backend fails.
        """
        named = requested_activations(activation_ids)
        if not named:
            self._counted("activation_effects", ())
            return ()
        async with self._lock:
            rows = await _run_to_completion(self._activation_effects_sync, named)
        found = tuple(_checked_activation_effect(str(self._path), row) for row in rows)
        self._counted("activation_effects", _effects_given(found))
        return found

    def _activation_effects_sync(self, named: tuple[str, ...]) -> list[tuple[Any, ...]]:
        # Several statements under one read transaction, so the slices see one snapshot
        # (issue #3296).
        with transaction(
            self._conn, "read activation effects", error=PlanningError, immediate=False
        ) as conn:
            return _effect_rows(conn, named, self._effects_seen())

    async def part_effects(self, parts: Sequence[QuestionPart], /) -> tuple[ActivationEffect, ...]:
        """Return the records carrying any of ``parts``, in claim order (ADR-0321 §4:9).

        Raises:
            PlanningError: If ``parts`` holds anything but a ``QuestionPart``, or the
                backend fails.
        """
        named = requested_parts(parts)
        if not named:
            self._counted("part_effects", ())
            return ()
        async with self._lock:
            rows = await _run_to_completion(self._part_effects_sync, named)
        found = tuple(_checked_activation_effect(str(self._path), row) for row in rows)
        self._counted("part_effects", _effects_given(found))
        return found

    def _part_effects_sync(self, named: tuple[QuestionPart, ...]) -> list[tuple[Any, ...]]:
        # Several statements under one read transaction, so the slices see one snapshot
        # (issue #3301).
        with transaction(
            self._conn,
            "read activation effects by question part",
            error=PlanningError,
            immediate=False,
        ) as conn:
            return _part_rows(conn, named, self._effects_seen())

    async def place_messages(self, place: str, /, *, limit: int) -> tuple[ActivationEffect, ...]:
        """Return the newest messages done into ``place``, in position order (ADR-0420 §6:12).

        One statement: the sight is applied to each row before its position is read, so a
        row the store, as bound, does not hold is neither returned nor counted against
        ``limit`` (ADR-0383 §7:2); the rows at the highest positions are taken, and given
        back oldest first.

        Raises:
            PlanningError: If ``place`` is not a string with a UTF-8 encoding, ``limit`` is
                not a positive integer, or the backend fails.
        """
        named, most = requested_place_messages(place, limit)
        async with self._lock:
            rows = await _run_to_completion(self._place_messages_sync, named, most)
        found = tuple(_checked_activation_effect(str(self._path), row) for row in rows)
        self._counted("place_messages", _effects_given(found))
        return found

    def _place_messages_sync(self, place: str, limit: int) -> list[tuple[Any, ...]]:
        where, params = self._effects_seen()
        with transaction(
            self._conn, "read a place's messages", error=PlanningError, immediate=False
        ) as conn:
            rows = conn.execute(
                _PLACE_MESSAGES.format(seen=where), (*params, place, limit)
            ).fetchall()
        return [tuple(row) for row in reversed(rows)]

    # --- observation records (ADR-0329 §16) ------------------------------

    async def write_observation(
        self, record: ObservationRecord, /, *, expected_revision: int
    ) -> ObservationRecord:
        """Write an episode's observation record whole, conditionally (ADR-0329 §16:9).

        The held revision, the issuer and the write are read and decided inside one
        ``BEGIN IMMEDIATE`` transaction, so a second writer holding the same
        expectation waits on the write lock and then finds the first's revision.

        Raises:
            PlanningError: If the record is not valid, the expectation is not a
                revision, the held record does not match it, or the backend fails.
        """
        # Snapshotted before the first await (ADR-0018 §3).
        written = checked_observation(record)
        expected = checked_expected_revision(expected_revision)
        async with self._lock:
            return await _run_to_completion(self._write_observation_sync, written, expected)

    def _write_observation_sync(
        self, record: ObservationRecord, expected: int
    ) -> ObservationRecord:
        with self._transaction(f"write the observation record of {record.episode!r}") as conn:
            # The held row is read whatever the sight, with whether this store, as bound,
            # holds it: its revision is a write's own check (ADR-0383 §7:11), and a write
            # that would change a row it does not hold is refused (§7:5).
            # Whether it is held is read first, alone, so no column of a row this store
            # does not hold is fetched.
            where, params = self._observations_seen()
            flag = conn.execute(
                f"SELECT {where} FROM observations WHERE episode_id = ?",  # noqa: S608 — module text and placeholders; values bound
                (*params, record.episode),
            ).fetchone()
            if flag is not None and not flag[0]:
                msg = (
                    f"the plan store holds a record for episode {record.episode!r} this "
                    f"write may not change; nothing is written"
                )
                raise PlanningError(msg)
            row = conn.execute(
                "SELECT " + _OBSERVATION_COLUMNS + " FROM observations WHERE episode_id = ?",  # noqa: S608 — only a constant is interpolated
                (record.episode,),
            ).fetchone()
            held = None if row is None else _checked_observation(str(self._path), row)
            decide_observation_write(
                record.episode, held=None if held is None else held.revision, expected=expected
            )
            decide_observation_home(held, record)
            stored = stamped(kept_said(held, kept_score(held, record)), self._last_issued(conn) + 1)
            data = stored.model_dump_json()
            conn.execute(
                "INSERT INTO meta(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (_OBSERVATION_ISSUER, str(stored.revision)),
            )
            conn.execute(
                "INSERT INTO observations(episode_id, revision, last_call_us, data) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(episode_id) DO "
                "UPDATE SET revision = excluded.revision, last_call_us = excluded.last_call_us, "
                "data = excluded.data",
                (stored.episode, stored.revision, _last_call_us(stored), data),
            )
        return stored

    def _last_issued(self, conn: sqlite3.Connection) -> int:
        """The last observation revision issued, read on the write's own transaction.

        Absent on a file no observation was written to, which reads as nothing issued.
        A value no issuer could have written is corruption, refused rather than counted
        on: a negative one would stamp a revision a writer that read no record expects,
        and one below a revision a record carries would issue that revision again — each
        defeating the conditional write it exists for (ADR-0329 §16:6).

        Raises:
            PlanningError: If the issuer is not an integer, is negative, or is below the
                revision a held record carries.
        """
        issued = self._read_meta(conn, _OBSERVATION_ISSUER)
        last = self._meta_int(_OBSERVATION_ISSUER, issued[0]) if issued else 0
        (highest,) = conn.execute("SELECT COALESCE(MAX(revision), 0) FROM observations").fetchone()
        if last < 0 or last < highest:
            msg = (
                f"the plan store at {self._path!r} records {last} as the last observation "
                f"revision issued, below a revision it has issued; the store is corrupt"
            )
            raise PlanningError(msg)
        return last

    async def observations(self, episode_ids: Sequence[str], /) -> tuple[ObservationRecord, ...]:
        """Return the named episodes' observation records, in the order named.

        Raises:
            PlanningError: If ``episode_ids`` is not a sequence of strings, names an id
                with no UTF-8 encoding (which SQLite could not bind), or the backend
                fails.
        """
        named = requested_episodes(episode_ids)
        if not named:
            self._counted("observations", ())
            return ()
        async with self._lock:
            rows = await _run_to_completion(self._observations_sync, named)
        found = {
            record.episode: record
            for record in (_checked_observation(str(self._path), row) for row in rows)
        }
        given = tuple(found[one] for one in named if one in found)
        self._counted("observations", ((one.home, None) for one in given))
        return given

    def _observations_sync(self, named: tuple[str, ...]) -> list[tuple[Any, ...]]:
        # In slices, because the observer may ask after every due episode at once and
        # SQLite bounds the parameters one statement binds. Several statements under one
        # read transaction, so the slices see one snapshot.
        rows: list[tuple[Any, ...]] = []
        where, params = self._observations_seen()
        with transaction(
            self._conn, "read observation records", error=PlanningError, immediate=False
        ) as conn:
            for start in range(0, len(named), _IN_SLICE):
                part = named[start : start + _IN_SLICE]
                marks = ", ".join("?" for _ in part)
                rows.extend(
                    tuple(row)
                    for row in conn.execute(
                        "SELECT " + _OBSERVATION_COLUMNS + " FROM observations "  # noqa: S608 — module text and placeholders; values bound
                        f"WHERE episode_id IN ({marks}) AND {where}",
                        (*part, *params),
                    ).fetchall()
                )
        return rows

    async def observer_calls_since(self, since: datetime, /) -> int:
        """Count the model calls the observation records hold at or after ``since``.

        Only a record whose latest call is at or after ``since`` can hold one, so only
        those are decoded, each reconciled with its promoted columns.

        Raises:
            PlanningError: If ``since`` is not a timezone-aware instant, or the
                backend fails.
        """
        start = checked_since(since)
        async with self._lock:
            rows = await _run_to_completion(self._calls_since_sync, _micros(start))
        calls = sum(_checked_observation(str(self._path), row).call_count(start) for row in rows)
        # A store-wide figure that counts writes, answered alike bound or not (§8:5).
        self._counted("observer_calls_since", ())
        return calls

    def _calls_since_sync(self, since_us: int) -> list[tuple[Any, ...]]:
        try:
            return [
                tuple(row)
                for row in self._conn.execute(
                    "SELECT " + _OBSERVATION_COLUMNS + " FROM observations "  # noqa: S608 — only a constant is interpolated
                    "WHERE last_call_us >= ?",
                    (since_us,),
                ).fetchall()
            ]
        except sqlite3.Error as exc:
            raise _wrap("count the observer's model calls", "", exc) from exc

    # --- the Task Scheduler's scheduled tasks (ADR-0350 §12:3) -------------
    #
    # Every member reads the whole schedule on its own transaction's connection, runs
    # one decision of `planning.scheduled_tasks` over it, and writes back what the
    # decision changed, so each is one indivisible step (§3:3, §7:5, §9:9). The writes
    # take `BEGIN IMMEDIATE`, and the reads a deferred transaction, which sees one
    # snapshot of both tables.

    def _schedule(self, conn: sqlite3.Connection, now: datetime) -> Schedule:
        """Read the schedule on ``conn``, inside the caller's transaction.

        The tasks this store, as bound, holds, chosen by their rows before any is decoded.
        """
        where, params = self._tasks_seen()
        tasks = {
            task.id: task
            for task in (
                _checked_task(str(self._path), row)
                for row in conn.execute(
                    "SELECT " + _TASK_COLUMNS + f" FROM scheduled_tasks WHERE {where} "  # noqa: S608 — module text and placeholders; values bound
                    "ORDER BY written_seq ASC",
                    params,
                ).fetchall()
            )
        }
        return Schedule(tasks=tasks, now=now)

    def _persist(self, conn: sqlite3.Connection, schedule: Schedule) -> None:
        """Write back the tasks a decision changed and delete those it removed."""
        for task_id in schedule.changed:
            task = schedule.tasks[task_id]
            updated = conn.execute(
                "UPDATE scheduled_tasks SET data = ? WHERE id = ?",
                (task.model_dump_json(), task.id),
            ).rowcount
            if not updated:
                conn.execute(
                    "INSERT INTO scheduled_tasks(id, person, parent, written_seq, data) "
                    "VALUES (?, ?, ?, (SELECT COALESCE(MAX(written_seq), 0) + 1 "
                    "FROM scheduled_tasks), ?)",
                    (task.id, task.person, task.parent, task.model_dump_json()),
                )
        for task_id in schedule.removed:
            conn.execute("DELETE FROM scheduled_tasks WHERE id = ?", (task_id,))

    async def write_scheduled_task(  # noqa: PLR0913 — the Protocol's signature
        self,
        spawn: TaskSpawn,
        effect: ActivationEffect,
        /,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool = False,
        replace_any: bool = False,
        chain_limit: int,
        pending_limit: int,
    ) -> ScheduledTaskWrite:
        """Write a scheduled task with its spawn's effect claim, in one step (§3:3).

        The claim, a ticket the spawn runs under, the replace, the wait, the limits, both
        writes and the ticket's spend are read and decided inside one ``BEGIN IMMEDIATE``
        transaction, so two spawns of one round cannot pass the limits together (§9:9),
        and two runs of one ticket cannot both write (ADR-0362 §3:1). A refusal writes
        neither row and leaves the ticket held (§3:2).

        Raises:
            ClaimStopped: If the store holds a stop record for the spawning activation.
            PlanningError: If the spawn, the effect or a limit is not valid, an id is
                already held, the effect's capability is not its ticket's call's, or the
                backend fails.
        """
        asked = checked_spawn(spawn)
        record = checked_spawn_effect(checked_spawn_key(revalidated_claim(effect)))
        named = matched_activations(match)
        limits = (
            checked_limit(chain_limit, "chain limit"),
            checked_limit(pending_limit, "pending limit"),
        )
        now = self._now()
        async with self._lock:
            return await _run_to_completion(
                self._write_scheduled_task_sync,
                asked,
                record,
                named,
                (deliberate_repeat, replace_any),
                limits,
                now,
            )

    def _write_scheduled_task_sync(  # noqa: PLR0913 — the spawn, its claim and its step's facts
        self,
        spawn: TaskSpawn,
        record: ActivationEffect,
        named: tuple[str, ...] | None,
        flags: tuple[bool, bool],
        limits: tuple[int, int],
        now: datetime,
    ) -> ScheduledTaskWrite:
        deliberate_repeat, replace_any = flags
        chain_limit, pending_limit = limits
        with self._transaction(f"write scheduled task {spawn.id!r}") as conn:
            book: Book | None = None
            if record.ticket is None:
                answer = self._decided_claim(conn, record, named, deliberate_repeat)
                if answer is not ActivationEffectClaim.CLAIMED:
                    return ScheduledTaskWrite(answer=TaskWriteAnswer(answer.value))
            else:
                book, refused = self._ticket_refusal(conn, record, named, deliberate_repeat)
                if refused is not None:
                    return ticket_refused_write(refused)
            if conn.execute("SELECT 1 FROM scheduled_tasks WHERE id = ?", (spawn.id,)).fetchone():
                # ADR-0383 §7:11: whether a task already has the id is read over every row.
                msg = f"the plan store already holds scheduled task {spawn.id} (ADR-0350 §3:3)"
                raise PlanningError(msg)
            schedule = self._schedule(conn, now)
            written = decide_task_write(
                schedule,
                spawn,
                record.activation_id,
                replace_any=replace_any,
                chain_limit=chain_limit,
                pending_limit=pending_limit,
            )
            if written.answer is TaskWriteAnswer.WRITTEN:
                self._persist(conn, schedule)
                _insert_effect(conn, record)
                if book is not None:
                    spend_ticket(book, record)
                    self._persist_book(conn, book)
        return written

    async def cancel_scheduled_task(
        self, task_id: str, /, *, person: str | None = None, spawned_by: str | None = None
    ) -> ScheduledTaskCancel:
        """End every pending occurrence of a task as cancelled, in one step (§9:5).

        Raises:
            PlanningError: If an id is not an identifier, or the backend fails.
        """
        named = checked_id(task_id, "scheduled task")
        whose = None if person is None else checked_person(person)
        by = checked_optional_id(spawned_by, "spawning activation")
        now = self._now()
        async with self._lock:
            return await _run_to_completion(self._cancel_scheduled_task_sync, named, whose, by, now)

    def _cancel_scheduled_task_sync(
        self, task_id: str, person: str | None, spawned_by: str | None, now: datetime
    ) -> ScheduledTaskCancel:
        with self._transaction(f"cancel scheduled task {task_id!r}") as conn:
            schedule = self._schedule(conn, now)
            answer = decide_cancel(schedule, task_id, person=person, spawned_by=spawned_by)
            self._persist(conn, schedule)
        return answer

    async def scheduled_tasks(self, task_ids: Sequence[str], /) -> tuple[ScheduledTask, ...]:
        """Return the named tasks the store holds, in the order named (§12:3).

        Raises:
            PlanningError: If ``task_ids`` is not a sequence of encodable strings, or
                the backend fails.
        """
        named = requested_ids(task_ids, "scheduled tasks")
        async with self._lock:
            held = await _run_to_completion(self._scheduled_tasks_sync)
        found = tuple(held[one] for one in named if one in held)
        self._counted("scheduled_tasks", _tasks_given(found))
        return found

    def _read_schedule(self, what: str) -> Schedule:
        """The whole schedule, read under one deferred transaction."""
        with transaction(self._conn, what, error=PlanningError, immediate=False) as conn:
            return self._schedule(conn, _EPOCH)

    def _scheduled_tasks_sync(self) -> dict[str, ScheduledTask]:
        return self._read_schedule("read scheduled tasks").tasks

    async def person_scheduled_tasks(
        self, person: str, states: Sequence[OccurrenceState], /
    ) -> tuple[ScheduledTask, ...]:
        """Return a person's tasks with an occurrence in any of ``states`` (§4:6).

        Raises:
            PlanningError: If ``person`` or ``states`` is not valid, or the backend
                fails.
        """
        whose = checked_person(person)
        wanted = requested_states(states)
        async with self._lock:
            held = await _run_to_completion(self._person_scheduled_tasks_sync)
        found = by_person(held, whose, wanted)
        self._counted("person_scheduled_tasks", _tasks_given(found))
        return found

    def _person_scheduled_tasks_sync(self) -> dict[str, ScheduledTask]:
        return self._read_schedule("read a person's scheduled tasks").tasks

    async def spawned_tasks(self, activation_ids: Sequence[str], /) -> tuple[ScheduledTask, ...]:
        """Return the tasks whose parent is any of the named activations (§12:3).

        Raises:
            PlanningError: If ``activation_ids`` is not a sequence of encodable
                strings, or the backend fails.
        """
        named = requested_ids(activation_ids, "spawned tasks")
        async with self._lock:
            held = await _run_to_completion(self._spawned_tasks_sync)
        found = spawned_by(held, named)
        self._counted("spawned_tasks", _tasks_given(found))
        return found

    def _spawned_tasks_sync(self) -> dict[str, ScheduledTask]:
        return self._read_schedule("read spawned tasks").tasks

    async def scheduled_lineage(self, activation_id: str, /) -> tuple[ScheduledTask, ...]:
        """Return the lineage of the task pushed to ``activation_id`` (§6:5).

        Raises:
            PlanningError: If ``activation_id`` is not an identifier, or the backend
                fails.
        """
        named = checked_id(activation_id, "activation")
        async with self._lock:
            held = await _run_to_completion(self._scheduled_lineage_sync)
        found = lineage(held, named)
        self._counted("scheduled_lineage", _tasks_given(found))
        return found

    def _scheduled_lineage_sync(self) -> dict[str, ScheduledTask]:
        return self._read_schedule("read a scheduled task's lineage").tasks

    async def live_below(self, task_id: str, /) -> bool:
        """Whether anything below a task is pending, pushed or running (§7:8).

        Raises:
            PlanningError: If ``task_id`` is not an identifier, or the backend fails.
        """
        named = checked_id(task_id, "scheduled task")
        async with self._lock:
            held = await _run_to_completion(self._live_below_sync)
        answer = live_below(held, named)
        task = held.get(named)
        self._counted(
            "live_below", _tasks_given(() if task is None else (task, *below(held, task)))
        )
        return answer

    def _live_below_sync(self) -> dict[str, ScheduledTask]:
        return self._read_schedule("read what is live below a scheduled task").tasks

    async def due_occurrences(self, at: datetime, /) -> ScheduledDue:
        """Return the occurrences due at or before ``at``, and the next due after (§7:3).

        Raises:
            PlanningError: If ``at`` is not a timezone-aware instant, or the backend
                fails.
        """
        instant = checked_instant(at)
        async with self._lock:
            held = await _run_to_completion(self._due_occurrences_sync)
        found = due(held, instant)
        self._counted("due_occurrences", _tasks_given(one.task for one in found.due))
        return found

    def _due_occurrences_sync(self) -> dict[str, ScheduledTask]:
        return self._read_schedule("read the scheduled occurrences due").tasks

    async def mark_occurrence_pushed(
        self, task_id: str, number: int, activation_id: str, /, *, rule: RulePush | None = None
    ) -> OccurrencePush:
        """Mark a pending occurrence pushed, in one step (§7:5, ADR-0352 §2:3).

        A rule's occurrence first pushed writes its successor, and any it skips, inside
        the same ``BEGIN IMMEDIATE`` transaction (ADR-0340 §4:6, §4:8, §9:3).

        Raises:
            PlanningError: If an argument is not valid, the task holds no such
                occurrence, the activation was already pushed to, ``rule`` does not fit
                the push, or the backend fails.
        """
        named = checked_id(task_id, "scheduled task")
        which = checked_number(number)
        pushed = checked_id(activation_id, "activation")
        instants = checked_rule_push(rule)
        now = self._now()
        async with self._lock:
            return await _run_to_completion(
                self._mark_occurrence_pushed_sync, named, which, pushed, instants, now
            )

    def _mark_occurrence_pushed_sync(
        self,
        task_id: str,
        number: int,
        activation_id: str,
        rule: RulePush | None,
        now: datetime,
    ) -> OccurrencePush:
        with self._transaction(f"push occurrence {number} of {task_id!r}") as conn:
            where, params = self._tasks_seen(held=False)
            if conn.execute(
                f"SELECT 1 FROM scheduled_tasks WHERE {where} AND {_PUSHED_TO_TASK}",  # noqa: S608 — module text and placeholders; values bound
                (*params, activation_id),
            ).fetchone():
                # ADR-0383 §7:11: an activation an occurrence was pushed to is a key, read
                # over every row, as the unbound decision reads it first; a row this store
                # does not hold is read for the key alone, through the store's decoder.
                msg = (
                    f"an occurrence was already pushed to activation {activation_id} "
                    f"(ADR-0350 §7:5)"
                )
                raise PlanningError(msg)
            schedule = self._schedule(conn, now)
            answer = decide_push(schedule, task_id, number, activation_id, rule=rule)
            self._persist(conn, schedule)
        return answer

    async def settle_occurrence(
        self, activation_id: str, state: OccurrenceState, /, *, second_try: bool = False
    ) -> ScheduledTask:
        """Write the outcome of the occurrence pushed to an activation (§7:6, §8).

        The stop record it reads and the write are one ``BEGIN IMMEDIATE`` step.

        Raises:
            PlanningError: If no occurrence is pushed to it, the outcome is refused, or
                the backend fails.
        """
        named = checked_id(activation_id, "activation")
        outcome = checked_state(state)
        now = self._now()
        async with self._lock:
            return await _run_to_completion(
                self._settle_occurrence_sync, named, outcome, second_try is True, now
            )

    def _settle_occurrence_sync(
        self, activation_id: str, state: OccurrenceState, second_try: bool, now: datetime
    ) -> ScheduledTask:
        with self._transaction(f"settle the occurrence of {activation_id!r}") as conn:
            schedule = self._schedule(conn, now)
            task = decide_settle(
                schedule,
                activation_id,
                state,
                second_try=second_try,
                stopped=_is_stopped(conn, activation_id),
            )
            self._persist(conn, schedule)
        return task

    async def stop_pushed_activation(self, activation_id: str, /) -> bool:
        """Write a stop record for an activation pushed and not yet admitted (§9:10).

        Raises:
            PlanningError: If ``activation_id`` is not an identifier, or the backend
                fails.
        """
        named = revalidated_activation_id(activation_id)
        async with self._lock:
            return await _run_to_completion(self._stop_pushed_activation_sync, named)

    def _stop_pushed_activation_sync(self, activation_id: str) -> bool:
        with self._transaction(f"stop pushed activation {activation_id!r}") as conn:
            if not is_pushed(self._schedule(conn, _EPOCH).tasks, activation_id):
                return False
            conn.execute(
                "INSERT INTO stopped_activations(activation_id) VALUES (?) "
                "ON CONFLICT(activation_id) DO NOTHING",
                (activation_id,),
            )
        return True

    async def stopped_activations(self, activation_ids: Sequence[str], /) -> tuple[str, ...]:
        """Return which of the named activations the store holds a stop record for.

        Raises:
            PlanningError: If ``activation_ids`` is not a sequence of encodable
                strings, or the backend fails.
        """
        named = requested_ids(activation_ids, "stop records")
        if self._withholding_sight() is not None:
            # ADR-0383 §3:3: a stop record carries no home, and no bound store gives one
            # back; a write's own checks still read it.
            return ()
        if not named:
            self._counted("stopped_activations", ())
            return ()
        async with self._lock:
            held = await _run_to_completion(self._stopped_activations_sync, named)
        found = tuple(one for one in named if one in held)
        self._counted("stopped_activations", ((None, None) for _ in found))
        return found

    def _stopped_activations_sync(self, named: tuple[str, ...]) -> set[str]:
        held: set[str] = set()
        with transaction(
            self._conn, "read stop records", error=PlanningError, immediate=False
        ) as conn:
            for start in range(0, len(named), _IN_SLICE):
                part = named[start : start + _IN_SLICE]
                marks = ", ".join("?" for _ in part)
                held.update(
                    revalidated_activation_id(row[0])
                    for row in conn.execute(
                        "SELECT activation_id FROM stopped_activations "  # noqa: S608 — only placeholders are interpolated
                        f"WHERE activation_id IN ({marks})",
                        part,
                    ).fetchall()
                )
        return held

    async def confirm_message_effect(
        self, effect_id: str, /, *, delivered: bool, position: int | None = None
    ) -> None:
        """Settle a message's effect record from its place's confirmation, once (§8:11).

        The read of the held record and the write are one ``BEGIN IMMEDIATE`` step.

        Raises:
            PlanningError: If the record is not held, is a call, is already settled,
                the position does not match ``delivered``, or the backend fails.
        """
        named = checked_effect_id(effect_id)
        async with self._lock:
            await _run_to_completion(self._confirm_message_effect_sync, named, delivered, position)

    def _confirm_message_effect_sync(
        self, effect_id: str, delivered: object, position: object
    ) -> None:
        with self._transaction(f"confirm activation effect {effect_id!r}") as conn:
            where, params = self._effects_seen()
            row = conn.execute(
                "SELECT " + _EFFECT_COLUMNS + f" FROM activation_effects WHERE id = ? AND {where}",  # noqa: S608 — module text and placeholders; values bound
                (effect_id, *params),
            ).fetchone()
            held = None if row is None else _checked_activation_effect(str(self._path), row)
            record = confirmed(held, effect_id, delivered=delivered, position=position)
            conn.execute(
                "UPDATE activation_effects SET data = ? WHERE id = ?",
                (record.model_dump_json(), effect_id),
            )

    async def remove_scheduled_task(self, task_id: str, /) -> bool:
        """Remove a task once nothing of it or below it is live, in one step (§7:8).

        Raises:
            PlanningError: If ``task_id`` is not an identifier, or the backend fails.
        """
        named = checked_id(task_id, "scheduled task")
        async with self._lock:
            return await _run_to_completion(self._remove_scheduled_task_sync, named)

    def _remove_scheduled_task_sync(self, task_id: str) -> bool:
        with self._transaction(f"remove scheduled task {task_id!r}") as conn:
            schedule = self._schedule(conn, _EPOCH)
            removed = decide_removal(schedule, task_id)
            self._persist(conn, schedule)
        return removed

    # --- the Approvals channel's requests (ADR-0361 §8:2) ------------------
    #
    # As the Task Scheduler's members do, every member reads the whole book on its own
    # transaction's connection, runs one decision of `planning.approvals` over it, and
    # writes back what the decision changed, so each is one indivisible step (§3:4, §4:9,
    # §5:5). The writes take `BEGIN IMMEDIATE`, and the reads a deferred transaction.

    def _book(self, conn: sqlite3.Connection) -> Book:
        """Read the approval requests on ``conn``, inside the caller's transaction.

        The requests this store, as bound, holds, chosen by their rows before any is
        decoded. A request the statement holds is held only where its record, decoded,
        says so too: one whose row and record disagree was altered outside the store, and
        is refused as corrupt rather than given back (the ruling on #3742).

        Raises:
            PlanningError: If a request does not decode, or one held disagrees with the
                sight about whose it is.
        """
        where, params = self._requests_seen()
        requests = {
            one.id: one
            for one in (
                _checked_request(str(self._path), row)
                for row in conn.execute(
                    "SELECT " + _REQUEST_COLUMNS + f" FROM approval_requests WHERE {where} "  # noqa: S608 — module text and placeholders; values bound
                    "ORDER BY written_seq ASC",
                    params,
                ).fetchall()
            )
        }
        sight = self._withholding_sight()
        if sight is not None:
            for one in requests.values():
                if not sight.sees(person_home(one.person), made_by=one.activation_id):
                    msg = (
                        f"the plan store at {self._path!r} holds an approval request whose "
                        f"row and record disagree about whose it is; the store is corrupt"
                    )
                    raise PlanningError(msg)
        return Book(requests=requests)

    def _persist_book(self, conn: sqlite3.Connection, book: Book) -> None:
        """Write back the requests a decision changed, new or rewritten."""
        for request_id in book.changed:
            request = book.requests[request_id]
            updated = conn.execute(
                "UPDATE approval_requests SET data = ? WHERE id = ?",
                (request.model_dump_json(), request.id),
            ).rowcount
            if not updated:
                conn.execute(
                    "INSERT INTO approval_requests(id, person, written_seq, data) "
                    "VALUES (?, ?, (SELECT COALESCE(MAX(written_seq), 0) + 1 "
                    "FROM approval_requests), ?)",
                    (request.id, request.person, request.model_dump_json()),
                )

    def _read_book(self, what: str) -> dict[str, ApprovalRequest]:
        """Every approval request, read under one deferred transaction."""
        with transaction(self._conn, what, error=PlanningError, immediate=False) as conn:
            return self._book(conn).requests

    def _approvals_step[T](
        self,
        what: str,
        decide: Callable[[Book], T],
        unheld: Callable[[sqlite3.Connection, T], None] | None = None,
    ) -> T:
        """Run one decision over the book in a write transaction, and persist it.

        ``unheld``, where given, is a write's own check over the requests this store, as
        bound, does not hold (ADR-0383 §7:11), run on the step's own connection after the
        decision and before its write, raising to write nothing.
        """
        with self._transaction(what) as conn:
            book = self._book(conn)
            answer = decide(book)
            if unheld is not None and self._withholding_sight() is not None:
                unheld(conn, answer)
            self._persist_book(conn, book)
        return answer

    def _unheld_request_carries(self, conn: sqlite3.Connection, key: str, value: str) -> bool:
        """Whether a request this store, as bound, does not hold carries ``value`` as a key.

        ``key`` is :data:`_CARRIED_BY_A_CARD` or :data:`_PUSHED_OUTCOME`, read through the
        store's own decoder inside the statement, so nothing of a request it does not hold
        reaches the caller but that the key is taken (ADR-0383 §7:11); a record that does
        not decode carries none.
        """
        where, params = self._requests_seen(held=False)
        return (
            conn.execute(
                f"SELECT 1 FROM approval_requests WHERE {where} AND {key}",  # noqa: S608 — module text and placeholders; values bound
                (*params, value),
            ).fetchone()
            is not None
        )

    async def write_approval_request(
        self,
        request: ApprovalRequest,
        effect: ActivationEffect,
        /,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool = False,
    ) -> ApprovalRequestWrite:
        """Write a request with ``request_approval``'s effect claim, in one step (§2:8-§2:9).

        The claim, the duplicate check and both writes are read and decided inside one
        ``BEGIN IMMEDIATE`` transaction, so two identical requests cannot both be written.

        Raises:
            ClaimStopped: If the store holds a stop record for the asking activation.
            PlanningError: If the request or the effect is not valid, an id is held, or
                the backend fails.
        """
        asked = checked_new_request(request)
        record = checked_request_effect(revalidated_claim(effect), asked)
        named = matched_activations(match)
        async with self._lock:
            return await _run_to_completion(
                self._write_approval_request_sync, asked, record, named, deliberate_repeat
            )

    def _write_approval_request_sync(
        self,
        request: ApprovalRequest,
        record: ActivationEffect,
        named: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> ApprovalRequestWrite:
        with self._transaction(f"write approval request {request.id!r}") as conn:
            self._decided_claim(conn, record, None, deliberate_repeat)
            if conn.execute(
                "SELECT 1 FROM approval_requests WHERE id = ?", (request.id,)
            ).fetchone():
                # ADR-0383 §7:11: whether a request already has the id is read over every
                # row.
                msg = f"the plan store already holds approval request {request.id}"
                raise PlanningError(msg)
            book = self._book(conn)
            waiting = decide_request_write(book, request)
            if waiting is not None:
                return waiting
            answer = self._decided_claim(conn, record, named, deliberate_repeat)
            if answer is not ActivationEffectClaim.CLAIMED:
                return ApprovalRequestWrite(answer=ApprovalWriteAnswer.ALREADY_DONE)
            written = write_request(book, request)
            self._persist_book(conn, book)
            _insert_effect(conn, record)
        return written

    async def approval_requests(self, request_ids: Sequence[str], /) -> tuple[ApprovalRequest, ...]:
        """Return the named requests the store holds, in the order named.

        Raises:
            PlanningError: If ``request_ids`` is not a sequence of encodable strings, or
                the backend fails.
        """
        named = requested_request_ids(request_ids)
        async with self._lock:
            held = await _run_to_completion(self._read_book, "read approval requests")
        found = tuple(held[one] for one in named if one in held)
        self._counted("approval_requests", _requests_given(found))
        return found

    async def person_approval_requests(
        self, person: str, states: Sequence[ApprovalRequestState], /
    ) -> tuple[ApprovalRequest, ...]:
        """Return a person's requests in any of ``states``, in the order written (§4:6).

        Raises:
            PlanningError: If ``person`` or ``states`` is not valid, or the backend
                fails.
        """
        whose = checked_request_person(person)
        wanted = requested_request_states(states)
        async with self._lock:
            held = await _run_to_completion(self._read_book, "read a person's approval requests")
        found = requests_by_person(held, whose, wanted)
        self._counted("person_approval_requests", _requests_given(found))
        return found

    async def approval_request_by_token(self, token: str, /) -> ApprovalRequest | None:
        """Return the request one of whose cards carries ``token``, or ``None`` (§4:10).

        Raises:
            PlanningError: If ``token`` is blank or has no UTF-8 encoding, or the backend
                fails.
        """
        named = checked_token(token)
        async with self._lock:
            held = await _run_to_completion(self._read_book, "read an approval request by token")
        found = by_token(held, named)
        self._counted(
            "approval_request_by_token", _requests_given(() if found is None else (found,))
        )
        return found

    async def record_approval_card(self, request_id: str, card: ApprovalCard, /) -> ApprovalRequest:
        """Record one of a request's cards and its token, in one step (§4:3, §4:10).

        Raises:
            PlanningError: If an argument is not valid, no such request is held, the
                token is already carried, or the backend fails.
        """
        named = checked_request_id(request_id)
        posted = checked_card(card)
        async with self._lock:
            return await _run_to_completion(
                self._approvals_step,
                f"record a card of approval request {named!r}",
                lambda book: decide_card(book, named, posted),
                lambda conn, _written: self._token_untaken(conn, posted, named),
            )

    async def answer_approval_request(
        self, request_id: str, state: ApprovalRequestState, tap: ApprovalTap, /
    ) -> ApprovalRequestStep:
        """Answer a pending request by a tap, the first to land winning (§4:9).

        Raises:
            PlanningError: If an argument is not valid, no such request is held, or the
                backend fails.
        """
        named = checked_request_id(request_id)
        answer, tapped = checked_tap(state, tap)
        async with self._lock:
            return await _run_to_completion(
                self._approvals_step,
                f"answer approval request {named!r}",
                lambda book: decide_answer(book, named, answer, tapped),
            )

    async def expire_approval_request(
        self, request_id: str, at: datetime, /
    ) -> ApprovalRequestStep:
        """Expire a request, or void its held ticket, at its expiry (§3:5, §5:7).

        Raises:
            PlanningError: If an argument is not valid, no such request is held, ``at`` is
                before its expiry, or the backend fails.
        """
        named = checked_request_id(request_id)
        instant = checked_at(at)
        async with self._lock:
            return await _run_to_completion(
                self._approvals_step,
                f"expire approval request {named!r}",
                lambda book: decide_expiry(book, named, instant),
            )

    async def void_approval_ticket(self, request_id: str, /) -> ApprovalRequestStep:
        """Make a request's held ticket void, in one step (§5:7).

        Raises:
            PlanningError: If ``request_id`` is not valid, no such request is held, or the
                backend fails.
        """
        named = checked_request_id(request_id)
        async with self._lock:
            return await _run_to_completion(
                self._approvals_step,
                f"void the ticket of approval request {named!r}",
                lambda book: decide_void(book, named),
            )

    def _token_untaken(self, conn: sqlite3.Connection, card: ApprovalCard, request_id: str) -> None:
        """Refuse a card whose token a request the binding does not hold carries (§7:11).

        Raises:
            PlanningError: If one does.
        """
        if card.token is not None and self._unheld_request_carries(
            conn, _CARRIED_BY_A_CARD, card.token
        ):
            msg = f"a card token is minted once, and approval request {request_id}'s is not new"
            raise PlanningError(msg)

    def _push_untaken(
        self, conn: sqlite3.Connection, answer: ApprovalOutcomePush, activation_id: str
    ) -> None:
        """Refuse a push to an activation a request the binding does not hold was pushed to.

        The activation an outcome was pushed to is a key, read over every request (§7:11).

        Raises:
            PlanningError: If one was.
        """
        if answer is ApprovalOutcomePush.PUSHED and self._unheld_request_carries(
            conn, _PUSHED_OUTCOME, activation_id
        ):
            msg = f"an approval's outcome was already pushed to activation {activation_id}"
            raise PlanningError(msg)

    async def due_approval_outcomes(self, at: datetime, /) -> ApprovalDue:
        """Return the outcomes to push, the requests expiring, and the next expiry (§3:4).

        Raises:
            PlanningError: If ``at`` is not a timezone-aware instant, or the backend
                fails.
        """
        instant = checked_at(at)
        async with self._lock:
            held = await _run_to_completion(self._read_book, "read the approvals due")
        found = approvals_due(held, instant)
        self._counted("due_approval_outcomes", _requests_given((*found.outcomes, *found.expiring)))
        return found

    async def pushed_approval_outcomes(self) -> tuple[ApprovalRequest, ...]:
        """Return every request whose outcome is marked pushed, in the order written (§3:7).

        Raises:
            PlanningError: If the backend fails.
        """
        async with self._lock:
            held = await _run_to_completion(self._read_book, "read the approvals pushed")
        found = pushed_outcomes(held)
        self._counted("pushed_approval_outcomes", _requests_given(found))
        return found

    async def mark_approval_outcome_pushed(
        self, request_id: str, activation_id: str, /
    ) -> ApprovalOutcomePush:
        """Mark a request's outcome pushed, naming its activation, in one step (§3:4).

        Raises:
            PlanningError: If an id is not valid, no such request is held, the activation
                was already pushed to, or the backend fails.
        """
        named = checked_request_id(request_id)
        pushed_to = checked_request_id(activation_id, "activation")
        async with self._lock:
            return await _run_to_completion(
                self._approvals_step,
                f"push the outcome of approval request {named!r}",
                lambda book: decide_outcome_push(book, named, pushed_to),
                lambda conn, answer: self._push_untaken(conn, answer, pushed_to),
            )

    async def claim_ticket_call(
        self,
        effect: ActivationEffect,
        /,
        *,
        match: tuple[str, ...] | None,
        deliberate_repeat: bool = False,
    ) -> TicketClaim:
        """Claim a call under a ticket, keyed by its request, spending it (§5:3-§5:5).

        The stop, the ticket, the key, the backstop, the write and the spend are read and
        decided inside one ``BEGIN IMMEDIATE`` transaction, so two claims of one ticket
        cannot both run.

        Raises:
            ClaimStopped: If the store holds a stop record for the activation.
            PlanningError: If the effect is not valid, its id is held, its capability is
                not the ticket's call's, or the backend fails.
        """
        record = checked_ticket_effect(revalidated_claim(effect))
        named = matched_activations(match)
        async with self._lock:
            return await _run_to_completion(
                self._claim_ticket_call_sync, record, named, deliberate_repeat
            )

    def _claim_ticket_call_sync(
        self, record: ActivationEffect, named: tuple[str, ...] | None, deliberate_repeat: bool
    ) -> TicketClaim:
        with self._transaction(f"claim activation effect {record.id!r} under a ticket") as conn:
            book, refused = self._ticket_refusal(conn, record, named, deliberate_repeat)
            if refused is not None:
                return refused
            spend_ticket(book, record)
            self._persist_book(conn, book)
            _insert_effect(conn, record)
        return TicketClaim.CLAIMED

    def _ticket_refusal(
        self,
        conn: sqlite3.Connection,
        record: ActivationEffect,
        named: tuple[str, ...] | None,
        deliberate_repeat: bool,
    ) -> tuple[Book, TicketClaim | None]:
        """Decide a call under a ticket up to its write, inside the caller's transaction.

        In order, as ``claim_ticket_call`` decides it (ADR-0361 §5:3-§5:5): the stop and
        the held id, the ticket and its key, and the backstop, a call under a ticket
        counting as one under an approval. It answers the book the step decides over, and
        the refusal, or ``None`` where the caller writes the record and spends the ticket
        in the same transaction.
        """
        self._decided_claim(conn, record, None, deliberate_repeat)
        book = self._book(conn)
        # Every record carrying the key, read from the record itself and reconciled, so a
        # second claim of one ticket is refused whatever the request says (§5:5).
        # Every row is read for the key alone, through the store's decoder (ADR-0383
        # §7:3, §7:11); a held one is then decoded and reconciled whole.
        carried = self._any_carries(conn, f"{_EFFECT_TICKET} = ?", (record.ticket,))
        refused = decide_ticket(book, record, carried=carried)
        if refused is not None:
            return book, refused
        if self._decided_claim(conn, record, named, deliberate_repeat) is not (
            ActivationEffectClaim.CLAIMED
        ):
            return book, TicketClaim.ALREADY_DONE
        return book, None

    async def claim_ticket_message(self, effect: ActivationEffect, /) -> TicketClaim:
        """Claim a message under a ticket, keyed by its request, spending it (ADR-0408 §6:2).

        The stop, the id, the ticket and its key, the text and place the ticket holds,
        the write and the spend are read and decided inside one ``BEGIN IMMEDIATE``
        transaction, so two claims of one ticket cannot both run. No backstop runs (§6:3).

        Raises:
            ClaimStopped: If the store holds a stop record for the activation.
            PlanningError: If the effect is not a valid message naming a ticket, its id is
                held, it is not the text the ticket holds, into its place, or the backend
                fails.
        """
        record = checked_ticket_message(revalidated_claim(effect))
        async with self._lock:
            return await _run_to_completion(self._claim_ticket_message_sync, record)

    def _claim_ticket_message_sync(self, record: ActivationEffect) -> TicketClaim:
        with self._transaction(f"claim message {record.id!r} under a ticket") as conn:
            self._decided_claim(conn, record, None, False)
            book = self._book(conn)
            # Every row is read for the key alone, through the store's decoder, as a
            # call's claim reads it (ADR-0383 §7:3, §7:11).
            carried = self._any_carries(conn, f"{_EFFECT_TICKET} = ?", (record.ticket,))
            refused = decide_ticket(book, record, carried=carried)
            if refused is not None:
                return refused
            spend_ticket(book, record)
            self._persist_book(conn, book)
            _insert_effect(conn, record)
        return TicketClaim.CLAIMED

    # --- data rights (ADR-0004) -------------------------------------------

    async def export(self) -> PlanExport:
        """Return a portable, internally consistent snapshot (ADR-0004 §6).

        The document carries the three kinds of record this store holds: every stop
        record, every activation effect record in claim order, and every observation
        record by episode id. Its goal, plan, execution, attempt, question, evidence
        and goal-effect sections left it with the members that wrote them (ADR-0309
        §5).
        """
        exported_at = self._now()
        async with self._lock:
            stopped, acted, observed, schedule, book = await _run_to_completion(self._export_sync)
        document = PlanExport(
            exported_at=exported_at,
            # ADR-0297 §1: every stop record, in a deterministic order.
            stopped_activations=tuple(stopped),
            # ADR-0306 §6: every effect record, in claim order.
            activation_effects=tuple(acted),
            # ADR-0329 §16:9: every observation record, by episode id.
            observations=tuple(observed),
            # ADR-0350 §12:3: every scheduled task, in the order written.
            scheduled_tasks=tuple(schedule.tasks.values()),
            # ADR-0361 §8:2: every approval request, in the order written.
            approval_requests=tuple(book.requests.values()),
        )
        self._counted(
            "export",
            (
                *((None, None) for _ in document.stopped_activations),
                *_effects_given(document.activation_effects),
                *((one.home, None) for one in document.observations),
                *_tasks_given(document.scheduled_tasks),
                *_requests_given(document.approval_requests),
            ),
        )
        return document

    def _export_sync(
        self,
    ) -> tuple[list[str], list[ActivationEffect], list[ObservationRecord], Schedule, Book]:
        # Both reads inside one transaction, so the export is a single database
        # snapshot. The write form, not the deferred one a read would otherwise take:
        # the write lock excludes a writer outright rather than leaving the reads to a
        # snapshot another connection is free to write around.
        with self._transaction("export planning state") as conn:
            # Each stop record is revalidated as the identifier it was written as, so
            # a row an outside writer blanked or nulled is refused as `planning`'s own
            # error rather than escaping as a raw validation failure of the document.
            # Bound and withholding, none: no bound store gives one back (§3:3).
            stopped: list[str] = (
                []
                if self._withholding_sight() is not None
                else [
                    revalidated_activation_id(r[0])
                    for r in conn.execute(
                        "SELECT activation_id FROM stopped_activations ORDER BY activation_id ASC"
                    ).fetchall()
                ]
            )
            effects_where, effects_params = self._effects_seen()
            acted = [
                _checked_activation_effect(str(self._path), row)
                for row in conn.execute(
                    "SELECT " + _EFFECT_COLUMNS + f" FROM activation_effects WHERE {effects_where} "  # noqa: S608 — module text and placeholders; values bound
                    "ORDER BY claimed_seq ASC",
                    effects_params,
                ).fetchall()
            ]
            observed_where, observed_params = self._observations_seen()
            observed = [
                _checked_observation(str(self._path), row)
                for row in conn.execute(
                    "SELECT " + _OBSERVATION_COLUMNS + f" FROM observations WHERE {observed_where} "  # noqa: S608 — module text and placeholders; values bound
                    "ORDER BY episode_id ASC",
                    observed_params,
                ).fetchall()
            ]
            schedule = self._schedule(conn, _EPOCH)
            book = self._book(conn)
        return stopped, acted, observed, schedule, book

    async def clear(self) -> int:
        """Delete every record, the Task Scheduler's included, returning the count.

        The store holds no execution, so no live step can refuse the erase. The
        observation issuer in ``meta`` is kept, so no revision is issued twice
        (ADR-0329 §16:9).
        """
        async with self._lock:
            return await _run_to_completion(self._clear_sync)

    def _clear_sync(self) -> int:
        # Bound and withholding, each statement removes the rows this store holds alone,
        # and no stop record, which no bound store removes or counts (ADR-0383 §3:3).
        effects = self._effects_seen()
        observations = self._observations_seen()
        tasks = self._tasks_seen()
        requests = self._requests_seen()
        with self._transaction("clear the plan store") as conn:
            # ADR-0297 §1: `clear` erases every stop record with the store's other rows.
            removed: int = (
                0
                if self._withholding_sight() is not None
                else conn.execute("DELETE FROM stopped_activations").rowcount
            )
            # ADR-0306 §6: and every effect record.
            removed += conn.execute(
                f"DELETE FROM activation_effects WHERE {effects[0]}",  # noqa: S608 — module text and placeholders; values bound
                effects[1],
            ).rowcount
            # ADR-0329 §16:9: and every observation record. `meta`, which holds the
            # observation issuer, is untouched.
            removed += conn.execute(
                f"DELETE FROM observations WHERE {observations[0]}",  # noqa: S608 — module text and placeholders; values bound
                observations[1],
            ).rowcount
            # ADR-0350 §12:3: and every scheduled task.
            removed += conn.execute(
                f"DELETE FROM scheduled_tasks WHERE {tasks[0]}",  # noqa: S608 — module text and placeholders; values bound
                tasks[1],
            ).rowcount
            # ADR-0361 §8:2: and every approval request.
            removed += conn.execute(
                f"DELETE FROM approval_requests WHERE {requests[0]}",  # noqa: S608 — module text and placeholders; values bound
                requests[1],
            ).rowcount
        return removed

    def close(self) -> None:
        """Close the underlying database connection."""
        with contextlib.suppress(sqlite3.Error):
            self._conn.close()


def _is_stopped(conn: sqlite3.Connection, activation_id: str) -> bool:
    """Whether the store holds a stop record for ``activation_id`` (ADR-0297 §2).

    Read on the caller's connection, which is the claim transaction's own.
    """
    row = conn.execute(
        "SELECT 1 FROM stopped_activations WHERE activation_id = ?", (activation_id,)
    ).fetchone()
    return row is not None


def _insert_effect(conn: sqlite3.Connection, record: ActivationEffect) -> None:
    """Write a claimed effect record on ``conn``, inside the caller's transaction."""
    part = record.part
    conn.execute(
        "INSERT INTO activation_effects(id, activation_id, claimed_seq, data, "
        "part_round, part_number) "
        "VALUES (?, ?, (SELECT COALESCE(MAX(claimed_seq), 0) + 1 "
        "FROM activation_effects), ?, ?, ?)",
        (
            record.id,
            record.activation_id,
            record.model_dump_json(),
            None if part is None else part.round,
            None if part is None else part.part,
        ),
    )


def _requesters_task(task_id: str, data: str) -> dict[str, object]:
    """One stored task as ADR-0418 §5:9's step leaves it.

    Its ``author`` of the person, with its ``author_person``, becomes that person as its
    requesters, and its ``author`` of the assistant becomes Unknown; its ``person``,
    ``author``, ``author_person`` and ``setting_level`` go, each derived from here (§5:7).

    The four are checked first, as that release's ``ScheduledTask`` held them, so nothing
    malformed is converted: a ``person`` by text; an ``author`` of the person or the
    assistant; an ``author_person`` by text exactly where its author is the person, and
    none otherwise; a ``setting_level`` that release stored, none where no person set it
    (ADR-0368 §6:1, ADR-0350 §3:7).

    Raises:
        PlanningError: If it is not a JSON object recording who set it as that release
            wrote it.
    """
    try:
        record = json.loads(data)
    except (TypeError, ValueError) as exc:
        msg = f"the stored task {task_id!r} is not JSON; refusing to carry it (ADR-0326 §5:1)"
        raise PlanningError(msg) from exc
    if not isinstance(record, dict):
        msg = f"the stored task {task_id!r} is no object; refusing to carry it (ADR-0326 §5:1)"
        raise PlanningError(msg)
    held: dict[str, object] = {str(key): value for key, value in record.items()}
    fault = _stored_setter_fault(held)
    if fault is not None:
        msg = (
            f"the stored task {task_id!r} records {fault}, not as ADR-0368 §6:1 wrote it; "
            "refusing to carry it (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    person = held["author_person"]
    author = held["author"]
    for key in ("person", "author", "author_person", "setting_level"):
        held.pop(key, None)
    held["requesters"] = [person] if author == "person" else ["unknown"]
    return held


def _addressed_request(request_id: str, person: object, data: str) -> dict[str, object]:
    """One stored request as ADR-0418 §7:5's step leaves it.

    Its ``person`` becomes that person as its ``addressees``, and its answer's ``person``
    and ``level``, where it was answered, a ``speaker`` and a ``sureness`` by ADR-0417
    §2:3 (:func:`_spoken_tap`).

    What it converts is checked first, as that release's ``ApprovalRequest`` and
    ``ApprovalTap`` held them, so nothing malformed is converted: a ``person`` that is a
    person's identifier this build reads, the one its promoted column names, and no
    addressees; an answer absent, ``None`` or an object, checked by
    :func:`_stored_tap_fault`.

    Raises:
        PlanningError: If it is not a JSON object recording whom it is for and its answer
            as that release wrote them.
    """
    try:
        record = json.loads(data)
    except (TypeError, ValueError) as exc:
        msg = f"the stored request {request_id!r} is not JSON; refusing to carry it (ADR-0326 §5:1)"
        raise PlanningError(msg) from exc
    if not isinstance(record, dict):
        msg = (
            f"the stored request {request_id!r} is no object; refusing to carry it (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    held: dict[str, object] = {str(key): value for key, value in record.items()}
    answer = held.get("answer")
    tap_fault = _stored_tap_fault(answer) if isinstance(answer, dict) else None
    faults = (
        (
            not _stored_person(held.get("person")),
            "no person it is for that this build reads as a person",
        ),
        (held.get("person") != person, "a person its promoted column does not name"),
        ("addressees" in held, "addressees beside its person"),
        (answer is not None and not isinstance(answer, dict), "an answer that is no object"),
        (tap_fault is not None, f"an answer with {tap_fault}"),
    )
    fault = next((fault for broken, fault in faults if broken), None)
    if fault is not None:
        msg = (
            f"the stored request {request_id!r} records {fault}, not as ADR-0361 §2:6 and "
            "ADR-0377 §4:1 wrote it; refusing to carry it (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    held["addressees"] = [held.pop("person")]
    if isinstance(answer, dict):
        held["answer"] = _spoken_tap({str(key): value for key, value in answer.items()})
    return held


#: The levels the release before ADR-0418 §7 stored on a tap, as it stored them
#: (``BuiltSureness``), or none recorded.
_STORED_TAP_LEVELS: Final = frozenset({"none", "weak", "normal", "strong", None})


def _stored_tap_fault(answer: Mapping[str, object]) -> str | None:
    """What of a stored tap's tapper is not as the release before ADR-0418 §7 wrote it.

    That release's ``ApprovalTap`` held ``person``, text or ``None``, and ``level``, a
    built level or ``None``, a tap naming no one being at none or at no recorded level;
    either key absent read as ``None``. A tapper is carried only where this build reads it
    as a speaker, a person's or an entity's identifier (ADR-0417 §3:2).
    """
    tapper = answer.get("person")
    level = answer.get("level")
    # Checked in turn, each only once those before it hold, so no check meets a value of a
    # type it cannot weigh (an unhashable level among them).
    if "speaker" in answer or "sureness" in answer:
        return "a speaker or a sureness already"
    if tapper is not None and not _stored_speaker(tapper):
        return "a tapper this build cannot read"
    if not _stored_tap_level(level):
        return "no level that release stored"
    if tapper is None and level is not None and level != "none":
        return "a level above none naming no one"
    return None


def _stored_tap_level(level: object) -> bool:
    """Whether ``level`` is a level that release stored on a tap, or none recorded."""
    return level is None or (isinstance(level, str) and level in _STORED_TAP_LEVELS)


def _spoken_tap(answer: dict[str, object]) -> dict[str, object]:
    """A stored tap's tapper as a speaker and a sureness (ADR-0418 §7:5, ADR-0417 §2:3).

    A tap naming no one, or naming a person at none or at no recorded level, is Unknown's,
    with no sureness; ``strong`` is read as ``normal``; ``weak`` and ``normal`` stay. Its
    ``who`` and ``at`` are kept as they are.
    """
    tapper = answer.pop("person", None)
    level = answer.pop("level", None)
    if tapper is None or level in {None, "none"}:
        answer["speaker"] = "unknown"
        answer["sureness"] = None
    else:
        answer["speaker"] = tapper
        answer["sureness"] = "normal" if level == "strong" else level
    return answer


def _stored_speaker(value: object) -> bool:
    """Whether ``value`` is a person's or an entity's identifier this build reads (§3:2)."""
    if not isinstance(value, str):
        return False
    try:
        _STORED_SPEAKER.validate_python(value)
    except ValidationError:
        return False
    return True


#: The levels the release before ADR-0418 §5 stored on a task, as it stored them
#: (``BuiltSureness``).
_STORED_SETTING_LEVELS: Final = frozenset({"none", "weak", "normal", "strong"})


def _stored_non_blank(value: object) -> bool:
    """Whether ``value`` is non-blank text, as an identity's id is stored."""
    return isinstance(value, str) and bool(value.strip())


#: A speaker's identifier as this build reads one (ADR-0417 §3:2): what a converted
#: task's requester must be, or the task is unreadable.
_STORED_SPEAKER: Final[TypeAdapter[str]] = TypeAdapter(SpeakerIdentifier)


def _stored_person(value: object) -> bool:
    """Whether ``value`` is a person's identifier this build reads as a speaker.

    Of the scheme, encodable, and a person's (ADR-0417 §3:1, §3:2): the person an author
    of the person names (ADR-0368 §6:1), which §5:9 carries as that person. An entity's
    or a group's names no person, and the release before §5 set none as a task's author.
    """
    if not isinstance(value, str):
        return False
    try:
        _STORED_SPEAKER.validate_python(value)
    except ValidationError:
        return False
    return identity_kind(value) is IdentityKind.PERSON


def _stored_setter_fault(held: Mapping[str, object]) -> str | None:
    """What of who set a stored task is not as the release before ADR-0418 §5 wrote it."""
    author = held.get("author")
    author_person = held.get("author_person")
    level = held.get("setting_level")
    faults = (
        (not _stored_non_blank(held.get("person")), "no person it is for by text"),
        (not isinstance(author, str) or author not in {"person", "assistant"}, "no author"),
        (
            "author_person" not in held
            or (author == "person") != _stored_person(author_person)
            or (author != "person" and author_person is not None),
            "its author's person where its author is not the person, or no person this "
            "build reads where it is",
        ),
        (
            not isinstance(level, str) or level not in _STORED_SETTING_LEVELS,
            "no setting level that release stored",
        ),
        (author != "person" and level != "none", "a setting level with no person setting it"),
    )
    return next((fault for broken, fault in faults if broken), None)


def _drop_every_record(conn: sqlite3.Connection) -> None:
    """ADR-0417's format step, in the open's transaction (§8:2, §8:3, §8:6).

    Run after every earlier step (§8:8), under the owner's ruling recorded on issue
    #3998. It decodes nothing: every record table is dropped with its indexes, and the
    open's ``CREATE TABLE IF NOT EXISTS`` makes them again as it does in a file first
    created; ``meta`` keeps the label alone, as a new store's does, so the observation
    issuer reads as nothing issued. With ``secure_delete`` on, what the dropped pages
    held leaves the file.
    """
    for table in _RECORD_COLUMNS:
        conn.execute(f"DROP TABLE IF EXISTS {table}")
    conn.execute("DELETE FROM meta WHERE key != 'schema_version'")


def _add_home_columns(conn: sqlite3.Connection) -> None:
    """Add :data:`_HOME_COLUMNS` to each table of :data:`_HOMED_TABLES` that lacks them.

    Run in the open's transaction for a file upgraded from :data:`_LAST_HOMELESS_LABEL`
    or below, after the record tables are created and before they are verified, so a
    table written before the home gains its two columns, empty until
    :meth:`SqlitePlanStore._record_homes` fills them. A table the open has just created
    already holds them.
    """
    for table in _HOMED_TABLES:
        present = {str(row[1]).lower() for row in conn.execute(f"PRAGMA table_info('{table}')")}
        for column in _HOME_COLUMNS:
            if column.split(" ")[0] not in present:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column}")


def _homeless_record(what: str, key: object, data: object) -> dict[str, Any]:
    """One stored effect's or observation's blob, as a release before its home wrote it.

    Args:
        what: What the record is, for the message.
        key: The row's promoted id, for the message.
        data: The row's blob.

    Returns:
        The blob as a JSON object.

    Raises:
        PlanningError: If it is not a JSON object, or already carries a home.
    """
    try:
        record = json.loads(str(data))
    except ValueError as exc:
        msg = f"the plan store holds {what} {key!r} as no JSON object: {exc}"
        raise PlanningError(msg) from exc
    if not isinstance(record, dict) or "home" in record:
        msg = (
            f"the plan store holds {what} {key!r} in no shape a release before label "
            f"{_LAST_HOMELESS_LABEL + 1} wrote; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    return record


def _checked_task(path: str, row: Sequence[Any]) -> ScheduledTask:
    """Decode one scheduled task and refuse a blob that disagrees with its columns.

    The id, the person and the parent are promoted, so each is reconciled with the
    record a tampered file could answer with (ADR-0350 §12:3).

    Args:
        path: The store's path, for the message.
        row: ``(id, person, parent, data)``.

    Returns:
        The reconciled task.

    Raises:
        PlanningError: If the blob does not validate, or disagrees with its columns.
    """
    try:
        task = _stored_record(ScheduledTask, str(row[3]))
    except ValueError as exc:  # a ValidationError among them
        msg = f"the plan store holds a scheduled task that no longer validates: {exc}"
        raise PlanningError(msg) from exc
    promoted = (row[0], row[1], row[2])
    held = (task.id, task.person, task.parent)
    if promoted != held:
        msg = (
            f"the plan store at {path!r} holds a scheduled task indexed at {promoted} "
            f"whose record names {held}; the store is corrupt"
        )
        raise PlanningError(msg)
    return task


#: The fields a task records of who set it (ADR-0368 §6:1, §6:3, §6:4), which no task
#: stored before :data:`_LAST_UNSET_LABEL` was passed holds.
_SETTER_FIELDS: Final = ("author_person", "setting_level", "setting_connection")

#: A task's author as an earlier release stored it (ADR-0350 §3:7).
_STORED_AUTHORS: Final = frozenset(one.value for one in ScheduledTaskAuthor)


def _unset_task(task_id: object, data: object) -> dict[str, Any]:
    """One stored task's blob, as a release before ADR-0368 §6:3 wrote it, decoded.

    Args:
        task_id: The row's promoted id, for the message.
        data: The row's blob.

    Returns:
        The blob as a JSON object.

    Raises:
        PlanningError: If it is not a JSON object naming a person and an author of the
            person or the assistant, or it already records who set it.
    """
    try:
        record = json.loads(str(data))
    except ValueError as exc:
        msg = f"the plan store holds scheduled task {task_id!r} as no JSON object: {exc}"
        raise PlanningError(msg) from exc
    if (
        not isinstance(record, dict)
        or not isinstance(record.get("person"), str)
        or not isinstance(record.get("author"), str)
        or record["author"] not in _STORED_AUTHORS
        or any(one in record for one in _SETTER_FIELDS)
    ):
        msg = (
            f"the plan store holds scheduled task {task_id!r} in no shape a release before "
            f"label {_LAST_UNSET_LABEL + 1} wrote; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    return record


def _encoded_task(task_id: object, record: dict[str, Any]) -> str:
    """One upgraded task's blob as the text the store holds, or refused as damage.

    A blob holding text no release could encode, such as an escaped lone surrogate,
    decodes but cannot be written back as UTF-8, so it is refused as damage (ADR-0326
    §5:1) rather than escaping the open as a ``UnicodeEncodeError``.

    Raises:
        PlanningError: If the blob does not encode as UTF-8.
    """
    return _encoded_record("scheduled task", task_id, record)


def _encoded_record(what: str, key: object, record: dict[str, Any]) -> str:
    """One upgraded record's blob as the text the store holds, or refused as damage.

    Args:
        what: What the record is, for the message.
        key: The row's promoted id, for the message.
        record: The blob, decoded and rewritten.

    Raises:
        PlanningError: If the blob does not encode as UTF-8.
    """
    text = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
    try:
        text.encode("utf-8")
    except UnicodeEncodeError as exc:
        msg = (
            f"the plan store holds {what} {key!r} with text no release could "
            f"encode; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg) from exc
    return text


#: The fields a request's answer records of who tapped (ADR-0377 §4:1), which no answer
#: stored before :data:`_LAST_UNTAPPED_LABEL` was passed holds.
_TAPPER_FIELDS: Final = ("person", "level")


def _untapped_request(request_id: object, data: object) -> dict[str, Any]:
    """One stored request's blob, as a release before ADR-0377 §4:1 wrote it, decoded.

    Args:
        request_id: The row's promoted id, for the message.
        data: The row's blob.

    Returns:
        The blob as a JSON object.

    Raises:
        PlanningError: If it is not a JSON object naming a person, its answer is neither
            absent nor an object, or its answer already records who tapped.
    """
    try:
        record = json.loads(str(data))
    except ValueError as exc:
        msg = f"the plan store holds approval request {request_id!r} as no JSON object: {exc}"
        raise PlanningError(msg) from exc
    answer = record.get("answer") if isinstance(record, dict) else None
    if (
        not isinstance(record, dict)
        or not isinstance(record.get("person"), str)
        or not (answer is None or isinstance(answer, dict))
        or (isinstance(answer, dict) and any(one in answer for one in _TAPPER_FIELDS))
    ):
        msg = (
            f"the plan store holds approval request {request_id!r} in no shape a release "
            f"before label {_LAST_UNTAPPED_LABEL + 1} wrote; the store is damaged "
            f"(ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    return record


def _checked_request(path: str, row: Sequence[Any]) -> ApprovalRequest:
    """Decode one approval request and refuse a blob that disagrees with its columns.

    The id and the person are promoted, so each is reconciled with the record a tampered
    file could answer with (ADR-0361 §8:2).

    Args:
        path: The store's path, for the message.
        row: ``(id, person, data)``.

    Returns:
        The reconciled request.

    Raises:
        PlanningError: If the blob does not validate, or disagrees with its columns.
    """
    try:
        request = _stored_record(ApprovalRequest, str(row[2]))
    except ValueError as exc:  # a ValidationError among them
        msg = f"the plan store holds an approval request that no longer validates: {exc}"
        raise PlanningError(msg) from exc
    promoted = (row[0], row[1])
    held = (request.id, request.person)
    if promoted != held:
        msg = (
            f"the plan store at {path!r} holds an approval request indexed at {promoted} "
            f"whose record names {held}; the store is corrupt"
        )
        raise PlanningError(msg)
    return request


def _micros(instant: datetime) -> int:
    """``instant`` as whole microseconds since the epoch, the budget's column unit."""
    return (instant - _EPOCH) // timedelta(microseconds=1)


def _last_call_us(record: ObservationRecord) -> int | None:
    """The record's latest model call, as :data:`_RECORD_SCHEMA`'s ``last_call_us``."""
    last = record.last_call_at
    return None if last is None else _micros(last)


#: The two words a stored observation record spelled a score's reach with, through
#: :data:`_LAST_UNSCORED_LABEL` (the coordinator's ruling on PR #3810, under the owner's
#: delegation), each as the people set it names: what the upgrade past that label writes
#: in its place.
_STORED_REACHES: Final[dict[str, PeopleSet]] = {
    "anyone": PeopleSet.anyone(),
    "owner": PeopleSet.owner(),
}

#: Each table whose records the upgrade past :data:`_LAST_UNSCORED_LABEL` scores, its key
#: column, what its record is, whether it carries a mark (ADR-0393 §5:4), and the field
#: its record's model holds the score after, where the upgrade writes it, so a record
#: carried serialises to the bytes the file holds.
_SCORED_TABLES: Final = (
    ("activation_effects", "id", "activation effect", False, "home"),
    ("observations", "episode_id", "observation record", False, "home"),
    ("scheduled_tasks", "id", "scheduled task", True, "setting_connection"),
    ("approval_requests", "id", "approval request", True, "expires_at"),
)


def _unscored_record(what: str, key: object, data: object, *, marked: bool) -> dict[str, Any]:
    """One stored record's blob, as a release before its score wrote it, decoded.

    Args:
        what: What the record is, for the message.
        key: The row's promoted id, for the message.
        data: The row's blob.
        marked: Whether the record is a task or a request, whose home is its ``person``.

    Returns:
        The blob as a JSON object.

    Raises:
        PlanningError: If it is not a JSON object, names no home it can read (an effect's
            or an observation's ``home``, a task's or a request's ``person``), or already
            carries a score, a mark or a reserved name.
    """
    try:
        record = json.loads(str(data))
    except ValueError as exc:
        msg = f"the plan store holds {what} {key!r} as no JSON object: {exc}"
        raise PlanningError(msg) from exc
    if (
        not isinstance(record, dict)
        or any(one in record for one in ("placement", "mark", *SAID_NAMES))
        or _upgraded_home(record, marked=marked) is None
    ):
        msg = (
            f"the plan store holds {what} {key!r} in no shape a release before label "
            f"{_LAST_UNSCORED_LABEL + 1} wrote; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    return record


def _upgraded_home(record: dict[str, Any], *, marked: bool) -> RecordHome | None:
    """The home a stored blob names, read as the store reads it, or ``None``.

    A task's and a request's is the person it is for (ADR-0383 §3), read by
    :func:`~ai_assistant.planning._home_columns.person_home`; an effect's and an
    observation's, its ``home``, by :func:`~ai_assistant.planning._home_columns.stored_home`.
    """
    if marked:
        return person_home(record.get("person"))
    home = record.get("home")
    if not isinstance(home, dict) or set(home) != {"kind", "id"}:
        return None
    return stored_home(home.get("kind"), home.get("id"))


def _respelled_reach(what: str, key: object, placement: object) -> None:
    """Respell, in place, one stored score's reach from its word to its people set.

    Raises:
        PlanningError: If the score is no JSON object, or its reach is neither word.
    """
    reach = placement.get("reach") if isinstance(placement, dict) else None
    people = _STORED_REACHES.get(reach) if isinstance(reach, str) else None
    if not isinstance(placement, dict) or people is None:
        msg = (
            f"the plan store holds {what} {key!r} with a score no release before label "
            f"{_LAST_UNSCORED_LABEL + 1} wrote; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    placement["reach"] = people.model_dump(mode="json")


def _respelled_findings(what: str, key: object, record: dict[str, Any]) -> None:
    """Respell, in place, every score a stored observation record's findings carry.

    Each finding's ``supply`` and each framed memory's ``placement``, each kept with the
    setter and instant it had: they are the observer's account of what a finding was
    supplied and what it would write, carried as their words name them, and the record's
    own score is the one the upgrade writes beside them. An annotation's narrowing keeps
    its one word, as both builds spell it.

    Raises:
        PlanningError: If the findings have no shape a release before the label wrote.
    """
    findings = record.get("findings", [])
    if not isinstance(findings, list):
        _respelled_reach(what, key, None)
    for finding in findings:
        if not isinstance(finding, dict):
            _respelled_reach(what, key, None)
            continue
        if finding.get("supply") is not None:
            _respelled_reach(what, key, finding["supply"])
        framed = finding.get("framed", [])
        for one in framed if isinstance(framed, list) else [None]:
            memory = one.get("memory") if isinstance(one, dict) else None
            placement = memory.get("placement") if isinstance(memory, dict) else None
            _respelled_reach(what, key, placement)


#: Each table whose records the upgrade past :data:`_LAST_UNSAID_LABEL` gives a say and a
#: level, its key column, what its record is, whether its home is its ``person``, and its
#: kind in ADR-0395 §6:3's event.
_SAID_TABLES: Final = (
    ("scheduled_tasks", "id", "scheduled task", True, "task"),
    ("approval_requests", "id", "approval request", True, "request"),
    ("observations", "episode_id", "observation record", False, "observation"),
)


def _unsaid_record(what: str, key: object, data: object) -> dict[str, Any]:
    """One stored record's blob, as a release before its say and level wrote it, decoded.

    Args:
        what: What the record is, for the message.
        key: The row's promoted id, for the message.
        data: The row's blob.

    Returns:
        The blob as a JSON object.

    Raises:
        PlanningError: If it is not a JSON object, or already carries a say or a level.
    """
    try:
        record = json.loads(str(data))
    except ValueError as exc:
        msg = f"the plan store holds {what} {key!r} as no JSON object: {exc}"
        raise PlanningError(msg) from exc
    if not isinstance(record, dict) or any(one in record for one in SAID_NAMES):
        msg = (
            f"the plan store holds {what} {key!r} in no shape a release before label "
            f"{_LAST_UNSAID_LABEL + 1} wrote; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    return record


def _unvoiced_record(what: str, key: object, data: object) -> dict[str, Any]:
    """One stored record's blob, as a build before ADR-0407 §11's step wrote it, decoded.

    Args:
        what: What the record is, for the message.
        key: The row's promoted id, for the message.
        data: The row's blob.

    Returns:
        The blob as a JSON object.

    Raises:
        PlanningError: If it is not a JSON object.
    """
    try:
        record = json.loads(str(data))
    except ValueError as exc:
        msg = f"the plan store holds {what} {key!r} as no JSON object: {exc}"
        raise PlanningError(msg) from exc
    if not isinstance(record, dict):
        msg = (
            f"the plan store holds {what} {key!r} in no shape a release before label "
            f"{_LAST_UNVOICED_LABEL + 1} wrote; the store is damaged (ADR-0326 §5:1)"
        )
        raise PlanningError(msg)
    return record


def _said(
    table: str, record: dict[str, Any], home: RecordHome
) -> tuple[LevelField, tuple[LevelField, ...]] | None:
    """Write §3's last row into one stored record of ``table``; its level and its memories'."""
    if table == "observations":
        return said_observation(record, home)
    level = said_task(record, home) if table == "scheduled_tasks" else said_request(record, home)
    return None if level is None else (level, ())


def _checked_observation(path: str, row: Sequence[Any]) -> ObservationRecord:
    """Decode one observation record and refuse a blob that disagrees with its columns.

    The episode, the revision and the latest call are promoted, and the conditional
    write, the reads and the budget's count select on them, so each is reconciled with
    the record a tampered file could answer with.

    Args:
        path: The store's path, for the message.
        row: ``(episode_id, revision, last_call_us, data)``.

    Returns:
        The reconciled record.

    Raises:
        PlanningError: If the blob does not validate, or disagrees with its columns.
    """
    try:
        record = _stored_record(ObservationRecord, str(row[3]))
    except ValueError as exc:  # a ValidationError among them
        msg = f"the plan store holds an observation record that no longer validates: {exc}"
        raise PlanningError(msg) from exc
    promoted = (row[0], row[1], row[2])
    held = (record.episode, record.revision, _last_call_us(record))
    if promoted != held:
        msg = (
            f"the plan store at {path!r} holds an observation record indexed at {promoted} "
            f"whose record names {held}; the store is corrupt"
        )
        raise PlanningError(msg)
    return record


def _effect_rows(
    conn: sqlite3.Connection,
    activations: Sequence[str],
    seen: tuple[str, list[object]] = _EVERY_ROW,
) -> list[tuple[Any, ...]]:
    """The effect rows of ``activations``, in claim order, read in slices of the ids.

    In slices, because SQLite bounds the parameters one statement binds, and a read or a
    match names any number of activations (issue #3296). The caller holds the
    transaction the slices run in, so they see one state of the table. Each id is read
    once, so no row is answered twice, and the rows are put in claim order across the
    slices by :func:`_claim_order`, which orders as ``ORDER BY claimed_seq`` would.

    Args:
        conn: The connection, inside the caller's transaction.
        activations: The activations whose rows to read.
        seen: The sight's condition over a row and its parameters, ``1`` for every row.

    Returns:
        ``(id, activation_id, data, part_round, part_number)`` per row, in claim order.
    """
    named = tuple(dict.fromkeys(activations))
    where, params = seen
    keyed: list[tuple[Any, ...]] = []
    for start in range(0, len(named), _IN_SLICE):
        part = named[start : start + _IN_SLICE]
        marks = ", ".join("?" for _ in part)
        keyed.extend(
            tuple(row)
            for row in conn.execute(
                "SELECT claimed_seq, " + _EFFECT_COLUMNS + " FROM activation_effects "  # noqa: S608 — module text and placeholders; values bound
                f"WHERE activation_id IN ({marks}) AND {where}",
                (*part, *params),
            ).fetchall()
        )
    keyed.sort(key=lambda row: _claim_order(row[0]))
    return [row[1:] for row in keyed]


def _part_rows(
    conn: sqlite3.Connection,
    parts: Sequence[QuestionPart],
    seen: tuple[str, list[object]] = _EVERY_ROW,
) -> list[tuple[Any, ...]]:
    """The rows carrying any of ``parts``, in claim order, read in slices of the parts.

    In slices, because SQLite bounds the parameters one statement binds, and a read
    names any number of parts (issue #3301). The caller holds the transaction the
    slices run in, so they see one state of the table, and the rows are put in claim
    order across the slices by :func:`_claim_order`, as :func:`_effect_rows` puts them.

    A row is answered as often as the single statement these slices replace answered
    it, which is once. A later slice can find a row an earlier one found: its columns
    and its record may name two parts the read names apart, or a hand-built file may
    collate ``part_round`` other than ``BINARY``, so that two parts the read tells apart
    both match it. A row a later slice finds again is dropped. Rows equal in every
    column match the same parts, so they first appear in one slice together, and each
    is kept there, as the single statement keeps each.

    Args:
        conn: The connection, inside the caller's transaction.
        parts: The question parts whose rows to read, each once.
        seen: The sight's condition over a row and its parameters, ``1`` for every row.

    Returns:
        ``(id, activation_id, data, part_round, part_number)`` per row, in claim order.
    """
    where, params = seen
    found_rows: set[tuple[Any, ...]] = set()
    keyed: list[tuple[Any, ...]] = []
    for start in range(0, len(parts), _PART_SLICE):
        part = parts[start : start + _PART_SLICE]
        keys = ", ".join("(?, ?)" for _ in part)
        values = [value for one in part for value in (one.round, one.part)]
        fresh = [
            row
            for row in (
                tuple(found)
                for found in conn.execute(
                    _PART_ROWS.format(
                        keys=keys,
                        marks=", ".join("?" for _ in part),
                        seq="claimed_seq, ",
                        seen=where,
                    ),
                    (*params, *values, *(_part_key(one.round, one.part) for one in part)),
                ).fetchall()
            )
            if row not in found_rows
        ]
        found_rows.update(fresh)
        keyed.extend(fresh)
    keyed.sort(key=lambda row: _claim_order(row[0]))
    return [row[1:] for row in keyed]


def _effects_given(
    effects: Iterable[ActivationEffect],
) -> Iterable[tuple[RecordHome | None, str | None]]:
    """Each effect record as §11:1's count reads it: its home, and its activation (§7:4)."""
    return ((one.home, one.activation_id) for one in effects)


def _tasks_given(tasks: Iterable[ScheduledTask]) -> Iterable[tuple[RecordHome | None, str | None]]:
    """Each task as §11:1's count reads it: its person's domain, made by no activation."""
    return ((person_home(one.person), None) for one in tasks)


def _requests_given(
    requests: Iterable[ApprovalRequest],
) -> Iterable[tuple[RecordHome | None, str | None]]:
    """Each request as §11:1's count reads it: its person's domain, and who asked (§7:4)."""
    return ((person_home(one.person), one.activation_id) for one in requests)


def _claim_order(seq: object) -> tuple[int, Any]:
    """Sort key putting ``claimed_seq`` values in the order SQLite's ``ORDER BY`` does.

    The column is ``INTEGER`` and the store writes integers alone, but an outside writer
    can store text or a blob in it, which Python will not compare with an integer. SQLite
    orders ``NULL``, then numbers, then text, then blobs, each by value (text in UTF-8
    byte order, which is code point order), so the merged slices answer exactly as the
    single statement they replace did.
    """
    if seq is None:
        return (0, 0)
    if isinstance(seq, (int, float)):
        return (1, seq)
    if isinstance(seq, str):
        return (2, seq)
    return (3, seq)


def _wrap(action: str, subject: str, exc: sqlite3.Error) -> PlanningError:
    """Translate a raw ``sqlite3`` fault into `planning`'s own error at the seam."""
    target = f" {subject!r}" if subject else ""
    return PlanningError(f"failed to {action}{target}: {exc}")


def _checked_activation_effect(path: str, row: Sequence[Any]) -> ActivationEffect:
    """Decode one effect record and refuse a blob that disagrees with its columns.

    The id, the activation, the question part and the home are promoted, and the
    backstop, the spend and the reads select on the first three, so each is reconciled
    with the record a tampered file could answer with.

    Args:
        path: The store's path, for the message.
        row: ``(id, activation_id, data, part_round, part_number)``.

    Returns:
        The reconciled record.

    Raises:
        PlanningError: If the blob does not validate, or disagrees with its columns.
    """
    try:
        record = _stored_record(ActivationEffect, str(row[2]))
    except ValueError as exc:  # a ValidationError among them
        msg = f"the plan store holds an activation effect that no longer validates: {exc}"
        raise PlanningError(msg) from exc
    promoted = (str(row[0]), str(row[1]), row[3], row[4])
    part = record.part
    held = (
        record.id,
        record.activation_id,
        None if part is None else part.round,
        None if part is None else part.part,
    )
    if promoted != held:
        msg = (
            f"the plan store at {path!r} holds an activation effect indexed at {promoted} "
            f"whose record names {held}; the store is corrupt"
        )
        raise PlanningError(msg)
    return record


def _stored_record[R: (ActivationEffect, ObservationRecord, ScheduledTask, ApprovalRequest)](
    model: type[R], text: str
) -> R:
    """A stored record's blob decoded as every read decodes it, its scores judged.

    **The stored shape is required first** (ADR-0417 §9:1): the record, and on an
    observation record each finding and each memory a finding holds as framed, holds a
    score and none of the built fields its type derives (:func:`_stores_scores`), so a
    blob altered to hold a say, a level and a placement is refused rather than converted
    by the constructor (§9:3), as the sight's reading of it
    (:func:`~ai_assistant.planning._home_columns.stored_score`) finds no score there.
    **Then every score it stores is judged as a write judges it** (§10:1): the record's
    own and each nested one, as :func:`~ai_assistant.core.types.plan_record_said` gives
    them, by :func:`~ai_assistant.core.types.stored_record_judged`; a score altered
    outside the store is corrupt, never read as anyone's.

    Args:
        model: The record's type.
        text: The stored blob.

    Returns:
        The decoded record.

    Raises:
        ValueError: If the blob holds no score, or a built field, where it stores a score,
            does not validate, or stores a score no write may store.
    """
    if not _stores_scores(model, json.loads(text)):
        msg = "the record holds no score, or a built field, where it stores a score"
        raise ValueError(msg)
    record = model.model_validate_json(text)
    try:
        for one in plan_record_said(record):
            stored_record_judged(one)
    except TypeError as exc:
        raise ValueError(str(exc)) from exc
    return record


def _holds_score(held: object, model: type[ScoredRecord]) -> bool:
    """Whether ``held`` is an object holding a score and none of ``model``'s built fields."""
    return (
        isinstance(held, dict) and "score" in held and not model.derived_fields().intersection(held)
    )


def _stores_scores(model: type[ScoredRecord], held: object) -> bool:
    """Whether a stored blob holds a score, and no built field, wherever §6 gives one.

    The record itself, and on an observation record each finding and each memory a finding
    holds as framed (ADR-0417 §6's plans row, §9:1). Findings or framed memories held in a
    value of another shape are left to the decoder to refuse.
    """
    if not _holds_score(held, model) or not isinstance(held, dict):
        return False
    findings = held.get("findings", []) if model is ObservationRecord else []
    for finding in findings if isinstance(findings, list) else []:
        if not _holds_score(finding, ObservationFinding) or not isinstance(finding, dict):
            return False
        framed = finding.get("framed", [])
        for one in framed if isinstance(framed, list) else []:
            if not _holds_score(one.get("memory") if isinstance(one, dict) else None, Memory):
                return False
    return True


__all__ = ["SqlitePlanStore"]
