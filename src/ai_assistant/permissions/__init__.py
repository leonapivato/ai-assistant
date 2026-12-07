"""Permissions: the policy layer that keeps the user in control.

Decides whether a proposed action is allowed, and records why. Sits between
planning/orchestration and any side-effecting tool call (ADR-0004 §7), and owns
both halves of that sentence: the permission model and the audit trail that
makes the assistant's behaviour transparent and reviewable.

Contracts: :class:`~ai_assistant.core.protocols.ActionPolicy` and
:class:`~ai_assistant.core.protocols.AuditTrail` (ADR-0021), implemented here by
:class:`~ai_assistant.permissions.policy.ThresholdActionPolicy` and
:class:`~ai_assistant.permissions.audit.SqliteAuditTrail` (ADR-0036); plus
:class:`~ai_assistant.core.protocols.SourceGrants` and
:class:`~ai_assistant.core.protocols.SourceGrantStore` (ADR-0097), both satisfied
by the one :class:`~ai_assistant.permissions.grants.SqliteSourceGrantStore`; and
:class:`~ai_assistant.core.protocols.SourceReadRecorder` and
:class:`~ai_assistant.core.protocols.SourceReadTrail` (ADR-0185), both satisfied
by the one :class:`~ai_assistant.permissions.reads.SqliteSourceReadTrail`; and
:class:`~ai_assistant.core.protocols.PermissionTableStore` (ADR-0418 §3), every kind's
table of rows, implemented by
:class:`~ai_assistant.permissions.tables.SqlitePermissionTableStore` in the line store's
file, whose step drops the lines it held (§3:13), with every kind's starting rows in
:mod:`~ai_assistant.permissions.starting_tables` (§3:14); and
:class:`~ai_assistant.core.protocols.ThingRecordStore` (ADR-0381 §3), whose each
connection and source is, implemented by
:class:`~ai_assistant.permissions.thing_records.SqliteThingRecordStore`, which the
hub's start fills with the owner's name for each thing it holds (§4:1) and which
nothing reads yet; and :class:`~ai_assistant.core.protocols.PlaceSettingsStore`
(ADR-0393 §3:1), each place's start level, implemented by
:class:`~ai_assistant.permissions.place_settings.SqlitePlaceSettingsStore`, which the
composition root does not yet open and nothing reads yet.

**Rows are not source grants** (ADR-0367 §14, read of rows). A row says how sure one
speaker must be for one kind of call (ADR-0415 §4:1); a source grant lets a reader read a
source for a use. The table store records rows and decides nothing: which row a speaker
reads is ``read_row``'s, and what a call comes to is the check's (ADR-0418 §6, §10:2).

**ADR-0004 §7's other half, for source access.** ADR-0097 built the *gate* — "is
this source granted for this use" — and ADR-0185 builds the *record of the access
itself*, which ADR-0139 §6 ruled the grant store does not discharge: that store
records the authorisation, and granting is not access. Every attempt to read a
source is one row, refusals included, written by the driver that held the gate.

**The policy rules; the caller records.** ADR-0021 §3 keeps ``ActionPolicy`` a
pure function — no clock, no id minting, no store — because a ``CONFIRM`` is
answered by the user long after ``decide`` returns, so a policy that recorded
its own rulings would put half the trail in this subsystem and half in
`orchestration`. Nothing here forces a decision to be recorded; that obligation
sits with the caller holding the ruling (issue #107).

**Two subjects, and they are governed separately.** ``ActionRequest`` is about
invoking a tool; a ``SourceGrant`` is about reading a connected source. ADR-0021
§3 named a second Protocol beside ``ActionPolicy`` as the presumptive shape for
gating direct Tier 0/1 data access rather than widening ``decide``, and ADR-0097
takes it for the *source* slice of that deferral. The two may not be joined:
ADR-0097 §7 rules that a ``SourceGrant`` may never be cited as
``PermissionRuling.authorised_by`` and that no ``ActionPolicy`` implementation
may consult a grant seam, so ADR-0021 §5's disclosure floor is neither relaxed
nor satisfied by anything here. Issue #74's model-provider-credential question is
untouched (ADR-0097 §12).

**The third subject ADR-0021 §6 deferred, standing recipient grants, has
retired** (ADR-0321 §7:1), with destination trust beside it (§7:2): neither has a
store, a seam or a face here. An egress call is authorised by a decision of the
user about that call, or at a configured provider by the deployment's own
configuration (ADR-0247 §2, ADR-0260 §6). A standing authorisation for an
action waits on scoped delegations, a later design (ADR-0321 §7:1).
"""

from __future__ import annotations

from ai_assistant.permissions.audit import SqliteAuditTrail
from ai_assistant.permissions.grants import SqliteSourceGrantStore
from ai_assistant.permissions.place_settings import SqlitePlaceSettingsStore
from ai_assistant.permissions.policy import (
    ConfiguredForecastDestination,
    ConfiguredSearchDestination,
    ThresholdActionPolicy,
)
from ai_assistant.permissions.reads import SqliteSourceReadTrail
from ai_assistant.permissions.starting_tables import starting_tables
from ai_assistant.permissions.tables import SqlitePermissionTableStore
from ai_assistant.permissions.thing_records import SqliteThingRecordStore

__all__ = [
    "ConfiguredForecastDestination",
    "ConfiguredSearchDestination",
    "SqliteAuditTrail",
    "SqlitePermissionTableStore",
    "SqlitePlaceSettingsStore",
    "SqliteSourceGrantStore",
    "SqliteSourceReadTrail",
    "SqliteThingRecordStore",
    "ThresholdActionPolicy",
    "starting_tables",
]
