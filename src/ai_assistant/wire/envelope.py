"""The envelope every frame travels in, and the connect exchange (ADR-0084 §2-§3).

The envelope is a JSON object with the members ADR-0085 §8a fixes — ``kind``,
``id``, ``method`` on a request, and ``payload`` — and no others. It carries **no
length member of its own**: the frame's length is :mod:`ai_assistant.wire.framing`'s
prefix, which covers envelope and payload together, so "a second length inside the
envelope would be a value that can disagree with the one already read".

**Member order is not significant here**, and that is ADR-0084 §3's own sentence
about its own subject. ADR-0087 §2 is scoped to the *payload*, so an implementation
that emits envelope members in any order conforms — and one that sorts the whole
frame in a single pass, as this one does, conforms too, because "not significant"
permits both.

**Duplicate member names are rejected**, in the envelope and in payload objects
alike. JSON permits them and decoders disagree about which one wins, so
``{"kind":"request","kind":"error",…}`` "could decode as a request in one
implementation and an error in another — the same bytes, two meanings".
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from math import isfinite
from typing import Any, Final, NoReturn

from ai_assistant.wire.codec import CONNECT_PAYLOAD_BYTES, canonical_payload, encode_projection
from ai_assistant.wire.credential import is_well_formed
from ai_assistant.wire.errors import (
    CredentialNotSupportedError,
    CredentialRejectedError,
    CredentialRequiredError,
    ProtocolError,
    UndecodableFrameError,
)
from ai_assistant.wire.overlay import MAX_OVERLAY_IDENTITY_BYTES

#: The protocol version, exchanged once in the connect handshake and nowhere else
#: (ADR-0084 §3). It becomes connection state; it is not repeated on subsequent
#: frames. Client and server must agree **exactly** — "there is no supported
#: deployment in which they differ except a half-finished upgrade, and a
#: half-finished upgrade is precisely the state ruling 4 wants legible rather than
#: papered over".
#:
#: **2 since ADR-0122 §1**, which made ``FeedbackEvent.memory_kind`` optional. That
#: is an *incompatible payload* change in the one direction the handshake exists to
#: catch: the codec renders a defaulted field, so an unpinned correction crosses as
#: ``"memory_kind": null``, and a version 1 hub's validation refuses ``null`` for a
#: required ``MemoryKind``. Left at 1 both peers would still say ``1``, the
#: handshake would pass, and the operator would get a decode error inside a
#: ``learn`` instead of §3's message naming both versions and the action — the
#: half-finished upgrade made illegible rather than legible (ADR-0087 §8's
#: precedent for the same reason). Bumping applies ADR-0084 §3's mechanism; it does
#: not change it.
#:
#: **3 since ADR-0130 §9**, which added five methods to the promoted
#: ``AssistantEngine`` surface — the notification read, the dismissal, the
#: per-notification delete, and the two preference operations. ADR-0124 §9 makes
#: that a bump in as many words: the rule reaches "any change to the promoted
#: surface's method set", and "adding a method bumps, and that is the honest
#: consequence rather than an oversight. A sixteenth method on the promoted
#: surface is a request an older hub answers with a failure the client did not ask
#: for." ``wire/surface.METHODS`` is derived from the Protocol, so a version 3
#: client sending ``notifications`` to a version 2 hub is refused there — which is
#: exactly the frame-one-peer-may-send-that-the-other-refuses test, and exactly
#: the half-finished upgrade §3 wants legible at the handshake rather than
#: arriving as an unexplained error inside a call.
#:
#: **4 since ADR-0131 §4**, which adds ``next_notification`` — the long poll a
#: notification travels on, and the twenty-fifth method on the promoted surface.
#: The same clause of ADR-0124 §9 decides it and ADR-0131 §4 records the
#: consequence rather than weighing it: "Landing this seam bumps
#: ``PROTOCOL_VERSION``, and the obligation falls on the change that adds the
#: method, in that same change." Nothing about this seam offers a way out — a poll
#: from a new client to an old hub is refused by ``_dispatch`` as a method "this
#: build's engine surface does not declare", which closes the connection with no
#: reply, so the operator sees a hub that hangs up rather than §3's message naming
#: both versions. That is the half-finished upgrade this constant exists to make
#: legible, and it is why the bump is not optional.
#:
#: **5 since ADR-0133 §6**, which adds ``NOTIFY`` to
#: :class:`~ai_assistant.core.types.GrantScope`. This is the **first bump that is
#: not a method-set change**, and it lands under ADR-0124 §9's *second* limb
#: rather than its first: "a change to a wire-carried ``core`` type that makes a
#: value one peer emits invalid for the other, whether the change widens or
#: narrows the type". ADR-0133 §6 states that it "bites in both directions — a new
#: client's ``grant`` argument carrying ``"notify"`` is refused by an old hub, and
#: an old client decoding a ``SourceGrant`` result whose scope names ``"notify"``
#: is refused at the client", the second of which ``wire/codec.grant_scope``
#: already names in its own docstring. So the promoted surface stays at
#: twenty-five methods and this number still moves; ADR-0124 §9 makes that
#: compliance a **review obligation** on the change and decides no mechanical
#: check, and #891 carries the check that does not exist.
#:
#: **6 since ADR-0139 §2**, which adds ``standing_grants`` — what the user
#: currently authorises, read from the grant store rather than from the readers the
#: hub holds, and the twenty-sixth method on the promoted surface. Back under
#: ADR-0124 §9's *first* limb, "any change to the promoted surface's method set",
#: which ADR-0139 §8 restates in its own words and which §9 states again in
#: ADR-0124's: "Adding a method bumps, and that is the honest consequence rather
#: than an oversight." The half-finished upgrade is ``next_notification``'s
#: unchanged — a ``standing_grants`` call from a new client to an old hub is a
#: method that build's engine surface does not declare, so ``_dispatch`` closes the
#: connection with no reply — and the bump is what turns that into §3's message
#: naming both versions.
#:
#: **7 since ADR-0151 §1**, which adds the five connection operations —
#: ``connect_account``, ``reprovision_account``, ``disconnect_account``,
#: ``connected_accounts`` and ``recent_connection_acts``. ADR-0124 §9's **first**
#: limb again, and the largest single move the method set has made: five at once
#: rather than one. Nothing about them offers a way out either, and one of them
#: makes the half-finished upgrade worse than it has been before — a
#: ``connect_account`` from a new client to an old hub is a method that build's
#: surface does not declare, so ``_dispatch`` closes the connection with no reply,
#: and the call the operator retries is **the one carrying a credential**. A
#: dropped socket is the worst available outcome there precisely because the
#: natural response to one is to send it again (ADR-0151 §2a), which is why the
#: handshake refusal this number buys is worth more on this surface than on any
#: before it.
#: **8 since ADR-0170 §3**, which adds ``reply`` and ``reply_degraded`` to
#: :class:`~ai_assistant.core.types.TurnOutcome` — the natural-language answer a
#: turn composes, and whether composing it failed. ADR-0124 §9's **second** limb,
#: as ADR-0133 §6's bump was: "a change to a wire-carried ``core`` type that makes a
#: value one peer emits invalid for the other, whether the change widens or narrows
#: the type". A single reading of the tree confirms it bites rather than merely
#: applying — ``TurnOutcome`` is ``extra="forbid"`` and ``wire.surface``'s
#: ``return_adapter`` validates a result against the method's declared return
#: annotation, so an older client handed a ``TurnOutcome`` carrying ``reply`` fails
#: with ``extra_forbidden`` on that member and a turn it asked for arrives as an
#: unexplained decode error. ADR-0122's optional ``FeedbackEvent.memory_kind`` is
#: the precedent ADR-0124 §9 cites for exactly this shape, a widening an old peer
#: refuses. The promoted surface's method set is untouched and this number still
#: moves; ADR-0170 §7 records the obligation as falling on this same change, and
#: **no other module under** ``wire/`` **changes for it** — a result payload takes
#: the shape of the method's own declared return annotation (ADR-0085 §10), so the
#: field crosses without a second declaration and nothing transcribes it into a
#: wire-side schema.
#:
#: **9 since ADR-0173 §11**, which adds ``converse_streaming`` to the promoted
#: surface *and* :attr:`FrameKind.CHUNK` to the envelope. ADR-0124 §9 is reached
#: **twice over, and each limb bites independently** — the first time a bump has
#: had two grounds rather than one. The first limb is the familiar one: "any change
#: to the promoted surface's method set", and "adding a method bumps, and that is
#: the honest consequence rather than an oversight". The second is sharper than any
#: type widening before it, because a chunk frame is a frame an older peer cannot
#: decode *at all*: :func:`decode_envelope` refuses a ``kind`` naming no known
#: :class:`FrameKind`, and an undecodable frame closes the connection with **no
#: response** (ADR-0084 §3) — so a version 8 client asked to read a stream would see
#: its socket hang up rather than §3's message naming both versions. That is
#: precisely the "would be refused by a conforming peer at the old version" limb,
#: reached at the framing layer instead of inside a payload.
#:
#: Unlike ADR-0170 §7's bump, this one does **not** leave the rest of ``wire/``
#: alone, and ADR-0173 §11 says so rather than letting a lane discover it: the
#: frame-kind enum, the server's one-envelope dispatch, the client's one-reply read
#: and the surface reflection that builds a single result adapter all move with it.
#: What does not move is ADR-0084 §3's permanent freeze — the 4-byte big-endian
#: length prefix, the UTF-8 JSON codec and the connect frame's version member keep
#: their representation, the connect exchange gains no member, and a chunk frame is
#: framed and decoded by the existing rules.
#:
#: **10 since ADR-0178 §6**, which adds ``egress`` to
#: :class:`~ai_assistant.core.types.Confirmation` — the connected account's
#: identity and the binding's payload description, the content ADR-0148 §8's
#: fourth clause requires a ``CONFIRM`` on an egress call to name, or ``None``
#: where the ruling was taken over no egress binding. ADR-0124 §9's **second**
#: limb, on ADR-0170 §3's precedent exactly: "a change to a wire-carried ``core``
#: type that makes a value one peer emits invalid for the other, whether the
#: change widens or narrows the type". It bites rather than merely applying, and
#: ADR-0178 §6 reads the tree rather than asserting it — ``Confirmation`` sets
#: ``extra="forbid"``, ``wire.surface``'s ``return_adapter`` validates every
#: result against the method's declared return annotation, and ``wire.codec``'s
#: ``project`` renders a model by ``model_dump()``, which **includes** a ``None``
#: member rather than omitting it. So a version 10 hub emits ``"egress": null`` on
#: **every** confirmation, egress or not, and a version 9 client fails with
#: ``extra_forbidden`` on it — a confirmation it asked for arriving as a decode
#: error. Both delivery routes are affected, because a ``Confirmation`` reaches a
#: client on ``TurnOutcome.step.confirmation`` (``converse``,
#: ``converse_streaming``) and as the element type of ``pending_confirmations``.
#:
#: **Nothing else under** ``wire/`` **changes for it**, as at 8 and for the same
#: reason: the connect exchange gains no member, no frame's encoding changes, no
#: :class:`FrameKind` is added, and the promoted surface's method set is untouched
#: (ADR-0084 §3's permanent freeze, ADR-0085 §3). A result payload takes the shape
#: of the method's own declared return annotation (ADR-0085 §10), so the member
#: crosses without a second declaration and nothing transcribes it into a
#: wire-side schema. ``ConfirmationDestination`` is **not** described by this
#: number at all: it is the member type of a derived property ADR-0178 §3 forbids
#: storing or transmitting, so no peer ever receives one.
#:
#: **A version 9 peer and a version 10 peer do not interoperate**, and no lane
#: adds a compatibility shim, an optional-member negotiation, a per-member
#: capability flag or a lenient decode to make them: ADR-0084 §3's exact-match
#: handshake is the mechanism, and the refusal naming both versions is the
#: intended user-visible outcome. The operational cost is one redeployment —
#: hub and clients upgrade together — which ADR-0178 §6 names rather than
#: minimises.
#:
#: **11 since ADR-0181 §3**, which adds a third field,
#: ``planned_with_external_content``, to
#: :class:`~ai_assistant.core.types.ConfirmationEgress`. The same limb of ADR-0124
#: §9 decides it as decided 10, and ADR-0181's Consequences name the obligation
#: rather than weigh it: "``PROTOCOL_VERSION`` moves, because ``ConfirmationEgress``
#: is a wire type (ADR-0178 §6's rule), and the implementing lane owes that
#: arithmetic." It bites in **both** directions, which is what makes it a bump
#: rather than a widening one side can absorb. The field is **required with no
#: default** (ADR-0181 §3), so a version 11 client decoding a version 10 hub's
#: confirmation fails with ``missing``; and ``ConfirmationEgress`` sets
#: ``extra="forbid"`` while ``wire.codec``'s ``project`` renders a model by
#: ``model_dump()``, so a version 11 hub emits the member on every egress
#: confirmation and a version 10 client fails with ``extra_forbidden`` on it. Both
#: delivery routes are affected for 10's reason and by 10's route — a
#: ``Confirmation`` reaches a client on ``TurnOutcome.step.confirmation``
#: (``converse``, ``converse_streaming``) and as the element type of
#: ``pending_confirmations``.
#:
#: **Nothing else under** ``wire/`` **changes for it**, as at 8 and at 10 and for
#: the same reason: the connect exchange gains no member, no frame's encoding
#: changes, no :class:`FrameKind` is added, and the promoted surface's method set is
#: untouched. A result payload takes the shape of the method's own declared return
#: annotation (ADR-0085 §10), so the member crosses without a second declaration and
#: nothing transcribes it into a wire-side schema.
#:
#: **12 since ADR-0186 §1**, which adds two methods to the promoted
#: ``AssistantEngine`` surface — ``recent_decisions``, the bounded listing of what
#: the permission layer ruled, and ``export_decisions``, the whole-trail read that
#: discharges ADR-0004 §6's portability obligation for that store. This is
#: ADR-0124 §9's **first** limb, the one that decided 3, 4 and 6: the rule reaches
#: "any change to the promoted surface's method set", and "adding a method bumps,
#: and that is the honest consequence rather than an oversight. A sixteenth method
#: on the promoted surface is a request an older hub answers with a failure the
#: client did not ask for." ADR-0186 §5 states the obligation in the deciding ADR
#: and §11 puts it on this change rather than leaving a lane to discover it.
#: ``wire/surface.METHODS`` is derived from the Protocol, so a version 12 client
#: sending ``export_decisions`` to a version 11 hub is refused there — the
#: frame-one-peer-may-send-that-the-other-refuses test, and the half-finished
#: upgrade §3 wants legible at the handshake rather than inside a call.
#:
#: **Nothing else under** ``wire/`` **changes for it but the client's two methods**
#: (ADR-0186 §5, on ADR-0151 §11's precedent). The connect exchange gains no member,
#: no frame's encoding changes, no :class:`FrameKind` is added, and no ``core`` type
#: is added or altered: ``PermissionDecision`` is unchanged and reaches this surface
#: by being named in a return annotation rather than by being minted, so the second
#: limb is not what is being invoked here. ``METHODS``, ``STREAMING_METHODS``, both
#: adapters and the error mapping are all derived from the Protocol;
#: ``wire/client.py`` is hand-written, so its two forwarding methods are the one
#: edit, and a client that grew none would raise ``AttributeError`` before a frame
#: was ever sent. Neither method joins ``wire/server.py``'s ``CONNECTION_METHODS``:
#: both listeners carry both (ADR-0186 §5).
#:
#: **13 since ADR-0189 §2**, which gives the four user-facing projections the
#: origin of what they show: ``attestation`` and
#: ``rests_on_recorded_external_content`` on each of
#: :class:`~ai_assistant.core.types.Belief`,
#: :class:`~ai_assistant.core.types.BeliefSummary` and
#: :class:`~ai_assistant.core.types.Question`, and ``warrant`` — the new
#: :class:`~ai_assistant.core.types.Warrant` value object — on
#: :class:`~ai_assistant.core.types.Retirement`. Back under ADR-0124 §9's
#: **second** limb, the one that decided 5, 8, 10 and 11: "a change to a
#: wire-carried ``core`` type that makes a value one peer emits invalid for the
#: other, whether the change widens or narrows the type". ADR-0189 §9 states the
#: bump in the deciding ADR and puts it on the contract lane, rather than leaving
#: either to be discovered here.
#:
#: **It bites in the direction that bites, and reading the tree is what shows
#: it.** Every one of the four models sets ``extra="forbid"``,
#: ``wire.surface``'s ``return_adapter`` validates a result against the method's
#: declared return annotation, and ``wire.codec``'s ``project`` renders a model by
#: ``model_dump()``, which **includes** a ``None`` member rather than omitting it —
#: exactly as at 10. So a version 13 hub emits ``attestation`` and
#: ``rests_on_recorded_external_content`` on **every** belief, listed or single,
#: and ``warrant`` on every retirement — **present whatever it holds**, since
#: ``model_dump()`` renders a populated member and a ``None`` one alike — and a
#: version 12 client fails ``extra_forbidden`` on the first of them: a belief page
#: it asked for arriving as a decode error. What makes it fail is the member being
#: *there*, not what is in it, which is why this entry states presence rather than
#: a value: an attested belief carries a real ``Attestation`` and one resting on
#: recorded external content carries ``true``, and the client fails identically on
#: both. The other direction is quiet rather than absent —
#: every field is additive with a default (ADR-0189 §9), so a version 13 client
#: decoding a version 12 hub's ``Belief`` gets the defaults instead of ``missing``
#: — which is why this is 10's shape rather than 11's, where a required member made
#: it bite both ways.
#:
#: The delivery routes are the widest this constant has moved for: a ``Belief``
#: and a ``BeliefSummary`` reach a client from the two halves of ADR-0077 §6's
#: inspection surface, and a ``Question`` and its ``Retirement`` entries from the
#: question reads and from ``TurnOutcome``'s deferrals.
#:
#: **Nothing else under** ``wire/`` **changes for it**, as at 8, at 10 and at 11
#: and for the same reason: the connect exchange gains no member, no frame's
#: encoding changes, no :class:`FrameKind` is added, and the promoted surface's
#: method set is untouched at the thirty-four it stood at when 13 landed. A result
#: payload takes the shape of the
#: method's own declared return annotation (ADR-0085 §10), so the members cross
#: without a second declaration and nothing transcribes them into a wire-side
#: schema — ``Warrant`` included, which is a new *promoted* type rather than a new
#: wire declaration (ADR-0085 §5's closure is what carries it).
#:
#: **14 since ADR-0186 §10**, which adds the second of that ADR's two pairs to the
#: promoted ``AssistantEngine`` surface — ``recent_reads``, the bounded listing of
#: what this system read from a source, and ``export_reads``, the whole-trail read
#: over ADR-0185 §12's ``SourceReadTrail``. ADR-0124 §9's **first** limb again, on
#: 12's reasoning exactly: the rule reaches "any change to the promoted surface's
#: method set", and ``wire.surface``'s ``METHODS`` is derived from the Protocol, so
#: a version 14 client sending ``export_reads`` to a version 13 hub is refused
#: there — the half-finished upgrade §3 wants legible at the handshake rather than
#: inside a call. The obligation is **ADR-0124 §9's own**, which reaches "any change
#: to the promoted surface's method set" without needing a clause about these two
#: methods in particular; ADR-0186 §5's third clause is the precedent for putting
#: the note on the change that adds them rather than an inheritance §10 states —
#: §10's inheritance list names §2, §3, §7 and §8, and not §5.
#:
#: **The method set moves from thirty-four to thirty-six**, and that number is what
#: this note is about. ADR-0177 §1's browser enumeration does **not** move: it
#: stands at thirty, because it counts what a browser may reach rather than what
#: the promoted surface carries. That neither of these is reachable from a browser
#: follows from ADR-0177 §1's enumeration being **closed** over the methods it does
#: not name, which is the same clause that already governed every method added
#: since; ADR-0186 §6 draws it for the decision pair and §10's inheritance list does
#: not carry §6 over, because nothing needs it to.
#:
#: **Nothing else under** ``wire/`` **changes for it but the client's two
#: methods**, as at 12 and for that entry's reason: no ``core`` type is added or
#: altered — ``SourceReadRecord`` and ``ReadOutcome`` were promoted by ADR-0185 and
#: reach this surface by being named in a return annotation rather than by being
#: minted — so the second limb is not what is being invoked. ``METHODS``,
#: ``STREAMING_METHODS``, both adapters and the error mapping are all derived from
#: the Protocol; ``wire/client.py`` is hand-written, so its two forwarding methods
#: are the one edit. Neither method joins ``wire/server.py``'s
#: ``CONNECTION_METHODS``, so both listeners carry both — by the default
#: ``METHODS`` and ``CONNECTION_METHODS`` already produce, ADR-0151 §13 being the
#: only decision that withholds anything and a ``SourceReadRecord`` carrying none of
#: the Tier 0 credential that is its ground.
#:
#: **15 since ADR-0192 §4**, which adds two methods to the promoted
#: ``AssistantEngine`` surface — ``recent_invocations``, the bounded listing of what
#: this system did on an authorisation, and ``export_invocations``, the whole-trail
#: read that discharges ADR-0004 §6's portability obligation for that **row kind**.
#: ADR-0124 §9's **first** limb again, on 12's and 14's reasoning exactly: the rule
#: reaches "any change to the promoted surface's method set", and ``wire.surface``'s
#: ``METHODS`` is derived from the Protocol, so a version 15 client sending
#: ``export_invocations`` to a version 14 hub is refused there — the half-finished
#: upgrade §3 wants legible at the handshake rather than arriving as an unexplained
#: error inside a call. ADR-0192 §9 states the obligation in the deciding ADR and
#: puts it on the **surface group** — "the one that lands them" — rather than
#: leaving a lane to discover it here.
#:
#: **The method set moves from thirty-six to thirty-eight**, and ADR-0177 §1's
#: browser enumeration does **not** move: it stands at thirty, because it counts
#: what a browser may reach rather than what the promoted surface carries, and its
#: enumeration is **closed** over the methods it does not name. ADR-0192 §4 reaches
#: the same conclusion from the other side, deciding "which adapters render these
#: operations" as the surface group's and promoting no browser operation.
#:
#: **The second limb is reached too, and one bump discharges both grounds**, which
#: ADR-0192 §9 says in terms: ``ToolResult`` gained ``incurred_cost`` in the paired
#: lane, and "a bump is owed at the surface group whether or not the field reached
#: the wire earlier — ADR-0124 §9's obligation is on whoever moves the set". That is
#: why this entry does not carry 12's and 14's "no ``core`` type changes" sentence:
#: ``ToolInvocation`` and ``RecordedInvocation`` are **new promoted types** rather
#: than new wire declarations, reaching this surface by being named in a return
#: annotation (ADR-0085 §5's closure is what carries them, as it carried
#: ``Warrant`` at 13), and ``ToolResult`` is a type a version 14 peer already knew
#: without the field. A version 14 peer and a version 15 peer do not interoperate,
#: and no lane adds a shim to make them: ADR-0084 §3's exact-match handshake is the
#: mechanism and the refusal naming both versions is the intended outcome.
#:
#: **Nothing else under** ``wire/`` **changes for it but the client's two methods**,
#: as at 12 and at 14 and for that entry's reason. The connect exchange gains no
#: member, no frame's encoding changes, no :class:`FrameKind` is added.
#: ``METHODS``, ``STREAMING_METHODS``, both adapters and the error mapping are all
#: derived from the Protocol; ``wire/client.py`` is hand-written, so its two
#: forwarding methods are the one edit. Neither method joins ``wire/server.py``'s
#: ``CONNECTION_METHODS``, so both listeners carry both — by the default those two
#: constants already produce, ADR-0151 §13 being the only decision that withholds
#: anything and its ground a Tier 0 credential a ``RecordedInvocation`` carries
#: none of. The row carries no content at all: ADR-0192 §2 keeps every argument
#: value, payload, output, failure message and digest of any of them off it.
#:
#: **16 since ADR-0194 §5**, and this one bump carries **two independent
#: ADR-0124 §9 grounds** because the consumer group ADR-0194 §11 names makes both
#: incompatible changes in one change. §5 states the grounds so that neither is
#: read as unversioned, and §11 forbids splitting the codec widening out of that
#: group: landing the codec earlier and the member later would create a window in
#: which a peer carrying the widened codec announces a version an old peer believes
#: it understands, and §9's "in the same change" would then oblige that earlier lane
#: to bump on its own — two bumps where the topology needs one.
#:
#: **The codec's domain widens.** ``wire/codec.py``'s projection raised
#: ``TypeError`` on a ``Decimal`` before and encodes one after, so a version 16
#: peer may emit a ``PER_CALL`` ``Decimal`` inside a ``PermissionDecision`` that a
#: version 15 peer refuses — ADR-0124 §9's first limb, "a frame a conforming peer at
#: the new version may send would be refused by a conforming peer at the old
#: version". The gap is **older than ADR-0194**: ``ToolCost.amount`` is a
#: ``Decimal`` today and such a decision already could not be exported (#1559), and
#: nothing in the tree declares a ``PER_CALL`` cost, which is why it has not bitten.
#:
#: **The promoted method set gains a member.** ``spend_totals`` — what each
#: calendar period has cost — is the same limb one surface out, and is the ground
#: ADR-0186 §5 bumped on. ``wire.surface``'s ``METHODS`` is derived from the
#: Protocol, so a version 16 client sending it to a version 15 hub is refused
#: there, which is the half-finished upgrade §3 wants legible at the handshake.
#:
#: **The method set moves from thirty-eight to thirty-nine**, and ADR-0177 §1's
#: browser enumeration does **not** move: it stands at thirty, and ADR-0194 §6 and
#: §11 say so in terms — "the browser gets nothing from that group", no gateway
#: route, argument or call is added, and a browser view is a later consumer lane
#: with its own ratified decision.
#:
#: **ADR-0087 §8's first case is absent and that is not a defence**, which ADR-0194
#: §5 states because the two rules are easy to conflate: §8's first case is about
#: bytes *changing* for a value an encoder already emitted, and no conforming
#: encoder emitted any bytes for a ``Decimal`` before — it raised — so no ratified
#: vector's spelling moves. ADR-0124 §9's ground is met independently, asking what
#: a new peer **may send** that an old one refuses. A lane reading ADR-0087's note
#: as "no bump owed" and stopping there would ship the widened codec unversioned.
#:
#: **Nothing else under** ``wire/`` **changes for it but the client's one method
#: and the codec's one row**, as at 12, 14 and 15. The connect exchange gains no
#: member, no existing frame's encoding changes, no :class:`FrameKind` is added.
#: ``METHODS``, ``STREAMING_METHODS``, both adapters and the error mapping are
#: derived from the Protocol; ``wire/client.py`` is hand-written, so its one
#: forwarding method is the one edit there. The method joins neither
#: ``wire/server.py``'s ``CONNECTION_METHODS`` nor ``STREAMING_METHODS``, so both
#: listeners carry it, by the default those constants already produce — and a
#: ``SpendTotal`` carries no Tier 0 credential and no content of any call
#: (ADR-0194 §4, §5).
#:
#: **17 since ADR-0197 §8**, which adds ``routed`` to
#: :class:`~ai_assistant.core.types.TurnOutcome` — what the operation-routing stage
#: did, where an ask reached one of the hub's own operations instead of the world.
#: It is the **second** limb of ADR-0124 §9 alone, and 10's and 13's reading of the
#: tree decides it unchanged: ``TurnOutcome`` sets ``extra="forbid"``,
#: ``wire.surface.return_adapter`` validates every result against the method's
#: declared return annotation, and ``wire.codec``'s ``project`` renders a model by
#: ``model_dump()``, which includes a ``None`` member rather than omitting it. So a
#: version 17 hub emits ``"routed": null`` on **every** ``converse``,
#: ``converse_streaming`` and ``resume``, and a version 16 client fails
#: ``extra_forbidden`` on it. The field is additive with a default, so the reverse
#: direction decodes to the default rather than failing ``missing``, and one
#: direction biting is all §9 asks for.
#:
#: **The method set does not move**, and stands at thirty-nine. ADR-0197 §9 mints a
#: routing trail and gives ``AssistantEngine`` no method for it — the trail is
#: therefore unreachable from the CLI and from a browser, and ADR-0177 §1's count of
#: thirty does not move either. §11 is explicit that the decision "changes no method
#: **signature** on ``AssistantEngine``"; what it moves is one method's *contract*,
#: ``resume``'s, in the two sentences ADR-0197 §7 names and §13 records. A contract
#: is not a signature and ADR-0124 §9 does not reach it, which is why this entry is
#: the second limb alone.
#:
#: **Beyond this constant and this note, no module under** ``wire/`` **changes for
#: it** (ADR-0197 §8). A result payload takes the shape of the method's own declared
#: return annotation (ADR-0085 §10), so the field crosses the wire without a second
#: declaration: ``METHODS``, ``STREAMING_METHODS``, both adapters and the error
#: mapping are all derived from the Protocol, and ``wire/client.py``'s three turn
#: methods already forward whatever a ``TurnOutcome`` carries. No connect member, no
#: :class:`FrameKind` and no existing frame's encoding moves. What the field carries
#: is a closed vocabulary this system owns and rows of types the surface already
#: returns — no Tier 0 credential, no query, and no free text the router produced
#: (ADR-0197 §6, §7).
#:
#: **18 since ADR-0200 §3**, which adds ``converse_spoken`` to the promoted
#: surface — one recording in, one :class:`~ai_assistant.core.types.SpokenTurn`
#: back, with transcription, the turn and synthesis composed on the hub. It is the
#: **first** limb of ADR-0124 §9, the one that reaches "any change to the promoted
#: surface's method set", and ADR-0200 §3 puts the obligation on the lane that adds
#: the member, in the same change. ``wire.surface``'s ``METHODS`` is derived from
#: the Protocol, so a version 18 client sending the method to a version 17 hub is
#: refused at the handshake rather than at the call.
#:
#: **The method set moves from thirty-nine to forty**, and ADR-0177 §1's browser
#: enumeration moves **with** it, from thirty to thirty-one — the one place in this
#: note's history where it does. ADR-0200 §12(a) partially supersedes that
#: enumeration for exactly this member and no other, and §10's ``POST /ask/spoken``
#: is the route a later lane builds against it.
#:
#: **Nothing under** ``wire/`` **changes for it but the client's one method**
#: (ADR-0200 §9). ADR-0087 §2c's scalar table gains no row and ``wire/codec.py``'s
#: ``project`` gains no branch: audio crosses as
#: :data:`~ai_assistant.core.types.Base64Audio`, which is text, inside the ordinary
#: envelope. The framing, the connect exchange and the frame kinds are untouched,
#: no existing frame's encoding changes, and ``METHODS``, ``STREAMING_METHODS``,
#: both adapters and the error mapping stay derived from the Protocol — so the
#: method joins neither ``wire/server.py``'s ``CONNECTION_METHODS`` nor
#: ``STREAMING_METHODS``, by the default those constants already produce.
#:
#: **The error registry gains one code and not a taxonomy** (ADR-0200 §4).
#: ``TranscriptionFailedError`` is the only new failure this method declares; no
#: :class:`~ai_assistant.core.errors.SpeechError` reaches the promoted surface, and
#: ``wire/errors.py`` reads the new type's structured state off its constructor as
#: it reads every other's.
#: **19 since ADR-0205 §1**, which adds a fifth argument to ``converse_spoken`` —
#: ``delivery``, the report a device sends saying how much of an earlier answer's
#: rendering it played — and a fifth member to
#: :class:`~ai_assistant.core.types.SpokenTurn`, ``episode_id``, so that a caller
#: has a name to give back. It is the **first** limb of ADR-0124 §9, "any change to
#: the promoted surface's method set **or to a method's arguments or results**", and
#: ADR-0205 §1 puts the obligation on the lane that adds the argument, in the same
#: change.
#:
#: **It bites in both directions, which is why it is a bump rather than a widening
#: one side can absorb.** ``wire.surface``'s argument adapter is derived from the
#: method's own signature, so a version 19 client sending ``delivery`` to a version
#: 18 hub is refused there as an argument that method does not declare; and
#: ``SpokenTurn`` sets ``extra="forbid"`` while ``wire.codec``'s ``project`` renders
#: a model by ``model_dump()``, which **includes** a ``None`` member rather than
#: omitting it — so a version 19 hub emits ``episode_id`` on **every** spoken turn
#: and a version 18 client fails ``extra_forbidden`` on it. That is 13's shape on
#: the result and 12's on the argument, arriving together.
#:
#: **The method set does not move**, and stands at forty; ADR-0177 §1's browser
#: enumeration does not move either, and stands at thirty-one. ADR-0205 §10 records
#: the partial supersession of ADR-0200 §3's argument count and §4's member count,
#: and names ADR-0177 §1 as untouched: its enumeration counts *operations*, and this
#: decision adds none.
#:
#: **Nothing under** ``wire/`` **changes for it but the client's one method**
#: (ADR-0205 §9). ADR-0087 §2c's scalar table gains no row and ``wire/codec.py``'s
#: ``project`` gains no branch:
#: :class:`~ai_assistant.core.types.SpokenDeliveryReport` and the
#: :class:`~ai_assistant.core.types.SpokenDelivery` it nests are the shape the codec
#: already carries — a frozen model of scalars, with ``timedelta`` on ADR-0087 §2e's
#: duration form and a ``StrEnum`` as ``SpokenAudioFormat`` already is — and
#: ``wire/surface.py`` derives this argument's adapter from the annotation as it
#: derives every other. The framing, the connect exchange and the frame kinds are
#: untouched, no existing frame's encoding changes, and the error registry gains no
#: code: both of §1's refusals are ``ValueError``, which this surface already
#: carries.
#:
#: **It composes with ADR-0207's bump rather than colliding with it**, which
#: ADR-0207 §7 states from the other side: that decision widens ``SpokenTurn``'s
#: validator for a park that carries a rendering beside a ``reply``-less outcome,
#: and its own implementing lane bumps the constant too. "The two bumps compose and
#: do not collide: whichever lands second reads the constant as it then stands and
#: adds one, and each writes its own note." This lane landed first and took 19; the
#: note above is this decision's alone, and ADR-0207's lane writes its own rather
#: than merging the two. ADR-0207 §5 reads this member set as settled — "the four
#: ADR-0200 §4 fixed and the fifth ADR-0205 §1 added" — so nothing here is left open
#: for it to revisit.
#:
#: **20 since ADR-0207 §7**, which widens
#: :class:`~ai_assistant.core.types.SpokenTurn`'s validator: on a **live confirmation
#: park** — a step at ``AWAITING_CONFIRMATION`` or a routed operation at
#: ``AWAITING_CONFIRMATION`` — ``spoken`` may carry the rendering of the one fixed
#: sentence §2 fixes, beside an ``outcome`` whose ``reply`` is ``None``, and
#: ``spoken_degraded`` follows §4's ladder there instead of being pinned ``False``.
#: It is ADR-0124 §9's **second** limb, "a change to a wire-carried ``core`` type that
#: makes a value one peer emits invalid for the other, **whether the change widens or
#: narrows the type**" — the direction ADR-0122's case caught the corpus by, where
#: "read as 'narrowing bumps, widening is safe', the rule would have got that case
#: wrong".
#:
#: **A conforming peer at the old version really is refused**, which is what makes
#: this a bump rather than a widening one side absorbs. ``wire/client.py``'s
#: ``converse_spoken`` is annotated ``-> SpokenTurn`` and a result payload "takes the
#: shape of the method's own declared return annotation" (ADR-0085 §10), so a hub at
#: 20 emitting a parked turn that carries a rendering is reconstructed through a
#: version-19 client's copy of the *old* validator and raises there. ADR-0084 §3's
#: exact-match handshake is what turns that into a legible refusal naming both
#: versions instead of a ``ValueError`` inside a call.
#:
#: **The two bumps composed rather than colliding**, which ADR-0207 §7 fixes as the
#: procedure: "whichever lands second reads the constant as it then stands and adds
#: one, and each writes its own note." ADR-0205's lane landed first and took 19; this
#: lane read 19 and wrote 20, and the note above is that decision's alone — the two
#: are not merged into one.
#:
#: **The method set does not move**, and stands at forty; ADR-0177 §1's browser
#: enumeration does not move either, and stands at thirty-one. ``SpokenTurn`` gains no
#: member and loses none (ADR-0207 §5): the five are ADR-0200 §4's four and ADR-0205
#: §1's ``episode_id``, and what moved is which of their shapes the type admits.
#:
#: **Nothing else under** ``wire/`` **changes for it** (ADR-0207 §7). The framing, the
#: connect exchange, the frame kinds, the codec's dispatch, ADR-0087 §2c's scalar
#: table, the error registry, the method set and both adapters are untouched: no new
#: type crosses, no member's encoding moves, and the sentence itself is **not**
#: exported on the wire — it is an ``ai_assistant.orchestration`` constant (§2), and
#: what crosses is its rendering as the ``SpokenAudio`` ``spoken`` already was.
#: **21 since ADR-0206 §1 and §6**, which is under ADR-0124 §9's **first** limb and
#: its **second** at once — the fourth bump with two grounds, after 9, 15 and 16.
#: ``next_notification`` gains a keyword-only ``plays`` (§1), and
#: :class:`~ai_assistant.core.types.NotificationDelivery` gains ``spoken`` and
#: ``spoken_rendering`` beside the new closed
#: :class:`~ai_assistant.core.types.SpokenRendering` (§6). The first limb reaches
#: "any change to the promoted surface's method set **or to a method's arguments or
#: results**", which ADR-0205 §1's entry at 19 is the precedent for, and this
#: decision changes both halves of that second clause on one method exactly as that
#: one did.
#:
#: **It bites in both directions.** ``wire.surface``'s argument adapter is derived
#: from the method's own signature, so a version 21 client sending ``plays`` to a
#: version 20 hub is refused there as an argument that method does not declare; and
#: ``NotificationDelivery`` sets ``extra="forbid"`` while ``wire.codec``'s
#: ``project`` renders a model by ``model_dump()``, which **includes** a ``None``
#: member rather than omitting it — so a version 21 hub emits ``"spoken": null`` and
#: ``"spoken_rendering": "not_requested"`` on **every** delivery, and a version 20
#: client fails ``extra_forbidden`` on them. That is 19's shape on the argument and
#: 13's on the result, arriving together. The reverse direction decodes to the
#: defaults rather than failing ``missing``, and one direction biting is all
#: ADR-0124 §9 asks for.
#:
#: **The method set does not move**, and stands at forty: ADR-0206 §1 adds an
#: argument to an operation that already exists and deliberately declines a sibling
#: operation, because "a spoken notification and a written one are the **same**
#: ``NotificationCandidate``". ADR-0177 §1's browser enumeration does not move
#: either, and stands at thirty-one — ``next_notification`` "is not one" of those
#: thirty-one, and ADR-0206 §2 keeps it that way: ``plays`` is a value the *gateway*
#: supplies of its own, and no browser argument reaches this poll.
#:
#: **ADR-0131 §4's 256-byte delivery reserve is not superseded**, which is what lets
#: this bump touch no other figure. ADR-0206 §6 does the arithmetic: the two members
#: add at most 49 bytes in ADR-0087 §2's canonical form — 14 for ``,"spoken":null``
#: and 35 for ``,"spoken_rendering":"not_requested"``, the longest of the four
#: values §6 fixes — for a worst case of 179 against 256. The *rendering* is what no
#: reserve accommodates, so §6 measures the whole projected delivery and degrades
#: instead of widening the reserve.
#:
#: **Nothing else under** ``wire/`` **changes for it but the client's one method**
#: (ADR-0205 §9's shape at 19, and ADR-0186 §5's at 12). ADR-0087 §2c's scalar table
#: gains no row and ``project`` gains no branch: ``SpokenRendering`` is a ``StrEnum``
#: as ``SpokenAudioFormat`` already is, and ``SpokenAudio`` is a frozen model of
#: scalars that ``converse_spoken``'s result has carried since 18. The framing, the
#: connect exchange, the frame kinds and the error registry are untouched, and
#: ``METHODS``, ``STREAMING_METHODS`` and both adapters are derived from the
#: Protocol.
#: **22 since ADR-0219 §6**, under ADR-0124 §9's **first** limb, and for the new
#: error's *code* rather than for the field beside it. ``core/errors.py`` gains
#: :class:`~ai_assistant.core.errors.MemoryStoreStaleError`, a failure a
#: promoted-surface method can emit: ``AssistantEngine.learn`` declares
#: ``MemoryStoreError: If reading or writing memory failed.`` and ADR-0219 §5 has
#: the ingestor's exhausted retry propagate as the ``MemoryStoreError`` it is, so
#: the class reaches that method. ``wire/errors.py`` renders an error's ``code`` as
#: **the exception type's own class name** — "one code per *concrete* type, never
#: flattened to a declared base", because encoding a subclass as its base would hand
#: a client "a classification the server did not make" (ADR-0077 §3) — and the
#: decode side resolves that code with ``getattr(core_errors, code, None)``, raising
#: ``ProtocolError`` when it cannot. So a hub at 22 emits a frame a peer at 21
#: refuses, which is §9's first limb exactly. Reducing the subclass at the boundary
#: was weighed and is barred by that same ADR-0077 §3 sentence.
#:
#: **The bump and the class are the same change** (ADR-0219 §6), which is what lets
#: the ingestor change that follows owe no second bump: no tree exists in which a
#: peer carries version 22 and not the class, so a peer that may be handed the code
#: has it defined and resolves it, and a peer that does not is at 21, where the
#: handshake refuses it outright. Bumping at the change that *adds* a wire-renderable
#: error rather than at the one that first *emits* it is the conservative direction
#: of §9's test and never a laxer one.
#:
#: **``MemoryBase.revision`` is not a ground and is not cited as one** (§6). The
#: field is additive and defaulted on a type that does not set ``extra="forbid"``,
#: so ADR-0213 §11's ruling on the same envelope governs it: an older peer decoding
#: a newer hub's ``MemoryRecord`` ignores a member it does not know, and the reverse
#: direction does not exist — no ``AssistantEngine`` method takes a ``MemoryRecord``
#: as an argument, and ``wire.surface.METHODS`` is derived from that Protocol. A new
#: peer decoding an old hub's record reads the default ``0`` and nothing acts on it:
#: a conditional write is a ``MemoryStore`` operation, ``MemoryStore`` is not the
#: promoted surface, and no client holds a store. No lane reads this entry as
#: authority for bumping on a defaulted addition to a wire-carried ``core`` type.
#:
#: **The method set does not move**, and stands at forty; ADR-0177 §1's browser
#: enumeration does not move either, and stands at thirty-one. Nothing else under
#: ``wire/`` changes for it: the framing, the connect exchange, the frame kinds, the
#: codec's dispatch, ADR-0087 §2c's scalar table, the error registry (a code is
#: resolved by class name, so a new subclass registers nothing) and both adapters
#: are untouched.
#: **23 since ADR-0217 §1 and §9**, under ADR-0124 §9's **second** limb — "a change
#: to a wire-carried ``core`` type that makes a value one peer emits invalid for the
#: other, whether the change widens or narrows the type" — and it is the ground
#: ADR-0217 §9 calls "the one with a disclosure consequence".
#: :class:`~ai_assistant.core.types.MemoryBase` gains ``placement`` and
#: :class:`~ai_assistant.core.types.Provenance` **loses**
#: ``supplied_withheld_content``, the field ADR-0204 §1 put there; the question the
#: removed member answered is answered by the added one, ``True`` becoming reach
#: ``OWNER`` with setter ``DERIVED``.
#:
#: **The removal is what makes it a bump, and it is a different case from the one
#: ADR-0213 §11 settled on the same envelope** (ADR-0217 §9). That section ruled *no*
#: bump for adding ``topics``, because "the new member has a default, so an older
#: peer decoding a newer hub's record ignores a member it does not know" — and it is
#: right about an addition. A member **removed** is not ignored: its default is
#: *read*. Neither type sets ``extra="forbid"``, so no decode fails in either
#: direction, and that is precisely the hazard. A peer at 22 decoding a record from a
#: hub at 23 reads ``supplied_withheld_content`` as its ``False`` default — a
#: definite "nothing was withheld" — on a record whose placement is ``OWNER``; and a
#: peer at 23 decoding a hub at 22 reads the default placement on a record that hub
#: had narrowed. Both are §9's second limb, "accepted by it with a different
#: meaning", on the one value where the meaning lost is the **restrictive** one. No
#: lane reads this entry as authority for bumping on a defaulted addition alone.
#:
#: **``MemoryBase`` and ``Provenance`` are wire-carried**, which is what puts them in
#: reach of that limb at all: ``TurnResult.memories`` is ``tuple[MemoryRecord, ...]``,
#: carried inside ``TurnOutcome.turn``, and ADR-0210 §8 reasons from exactly that.
#: This is also a different case from the one ADR-0204 §7 and ADR-0210 §8 settled,
#: and neither is cited as having answered it: both ruled on a value the hub
#: *computes* for a field whose shape is unmoved — "No frame changes shape or
#: encoding, no member is added or removed" — where here a member is added and a
#: member is removed. The nearer precedent is ADR-0187 §5's account of ADR-0181 §3.
#:
#: **The decode is what keeps a store's own records from widening**, and it is not
#: this constant's job (ADR-0217 §9): a record carrying the legacy member and no
#: placement decodes to reach ``OWNER``, setter ``DERIVED``, wherever it is decoded.
#: The version bump is what keeps a peer at 22 from being handed one of these records
#: at all; the mapping is what covers the persistent store, which holds records
#: written under ADR-0204 and is read on the first turn after the upgrade.
#:
#: **This is one of three bumps ADR-0217 §9 spends, each on its own ground and in its
#: own change**: this one for the field move on the second limb, ``FeedbackEvent``'s
#: ``guarded`` for a member a client sets, and §7's two ``AssistantEngine`` methods on
#: the **first** limb. "Three entries in ``wire/envelope.py``'s log, each naming its
#: own reason, is what that file's own practice requires; collapsing them would leave
#: a released version whose log entry does not describe it."
#:
#: **The method set does not move**, and stands at forty; ADR-0177 §1's browser
#: enumeration does not move either, and stands at thirty-one — this change adds no
#: operation, and ADR-0217 §7's two are a later change with a bump of their own.
#: Nothing else under ``wire/`` changes for it: the framing, the connect exchange,
#: the frame kinds, the codec's dispatch, ADR-0087 §2c's scalar table, the error
#: registry and both adapters are untouched. ``Placement`` is a frozen model of
#: scalars with two ``StrEnum`` members, which is the shape the codec already
#: carries, and it crosses by being named in a wire-carried type rather than by any
#: second declaration (ADR-0085 §10).
#:
#: **ADR-0204 §7's hub-authoritative clause is kept as a live condition and
#: generalised** (ADR-0217 §9): the placement is set in the hub, no client sets it,
#: and no component reads it off a wire-received record to decide anything. A later
#: decision giving any client, spoke or gateway a rule keyed on a placement **as
#: received over the wire** owes ADR-0124 §9's test afresh in its own text and may not
#: cite this entry as having answered it.
#: **24 since ADR-0217 §7 and §9**, under ADR-0124 §9's **second** limb, and for a
#: member a **client sets**: :class:`~ai_assistant.core.types.FeedbackEvent` gains
#: ``guarded``, the owner's explicit act placing what a piece of feedback establishes
#: for themselves alone. ``AssistantEngine.learn`` takes a whole ``FeedbackEvent`` as
#: its argument, so this is the argument direction of the second limb rather than the
#: result direction 23 turned on, and the type does not set ``extra="forbid"``: a
#: client at 24 sending ``guarded: true`` to a hub at 23 is not refused, it is
#: **accepted with a different meaning** — the member is ignored, the owner's act is
#: recorded nowhere, and the record the hub writes is speakable on a channel of
#: unbounded audience. That is a value one peer emits taken by the other with the
#: restrictive meaning dropped, which is §9's test exactly.
#:
#: **The bump is what makes the fail-open window reachable, and the atomicity clause
#: is why it is closed on arrival** (ADR-0217 §7). "A ``core`` member a client may set
#: and a hub may ignore is a fail-open window on the promoted surface … and the version
#: bump that admits such a caller is what makes it reachable rather than theoretical."
#: So the member, the ``FeedbackProcessor`` implementations that honour it, the
#: ``FeedbackProcessorContract`` arm and the canonical fake land in this same change:
#: no tree accepts ``guarded=True`` without acting on it. What the bump adds is the
#: handshake that keeps a client carrying the member away from a hub that predates it.
#:
#: **It is a different case from ADR-0213 §11's ruling on a defaulted addition**, and
#: the difference is the *direction*. That section is right that an older peer decoding
#: a newer hub's **result** ignores a member it does not know and loses nothing — a
#: ``MemoryRecord``'s ``topics``, nothing acts on it. Here the member travels the other
#: way, in an argument the client authors and the hub acts on, and the thing ignored is
#: an instruction rather than an observation. No lane reads this entry as authority for
#: bumping on a defaulted addition to a *result* type.
#:
#: **This is the second of the three bumps ADR-0217 §9 spends**, each on its own ground
#: and in its own change: 23 for the field move on the second limb, this one for a
#: member a client sets, and §7's two ``AssistantEngine`` methods on the **first** limb,
#: in the later change that adds them.
#:
#: **The method set does not move**, and stands at forty — ``learn`` already exists and
#: its signature is unchanged, the member riding the event it already takes (ADR-0217
#: §9: "``FeedbackProcessor``'s **signature** does not move … but its **behavioural
#: contract** does"). ADR-0177 §1's browser enumeration does not move either, and stands
#: at thirty-one. Nothing else under ``wire/`` changes for it: the framing, the connect
#: exchange, the frame kinds, the codec's dispatch, the error registry and both adapters
#: are untouched, and ``bool`` is a row ADR-0087 §2c's scalar table already carries.
#:
#: **``Placement`` does not cross for this member.** ``guarded`` is a ``bool`` on the
#: argument; the placement it decides is written by the hub's own processor onto a
#: record, which is the wire-carried type 23 already accounts for. ADR-0204 §7's
#: hub-authoritative clause, generalised by ADR-0217 §9, is therefore kept whole: the
#: placement is still set in the hub and no client sets one.
#: **25 since ADR-0217 §7 and §9**, under ADR-0124 §9's **first** limb, and for the
#: promoted surface's **method set**: :class:`~ai_assistant.core.protocols.AssistantEngine`
#: gains ``guard`` and ``unguard``, the owner's explicit placement act on a record
#: already in the store. ADR-0210 §8 names that limb of §9's reach in terms — "§9's
#: reach is the frame — its encoding, the validity of a wire-carried ``core`` type,
#: and **the promoted surface's method set**" — and a frame a peer at 25 may send
#: names an operation a peer at 24 does not serve. ``wire.surface.METHODS`` is derived
#: from the Protocol, so a hub at 24 answers such a frame with a method it does not
#: know rather than performing it, and the handshake is what keeps the two apart.
#:
#: **This is the third and last of the bumps ADR-0217 §9 spends**, each on its own
#: ground and in its own change: 23 for the field move on the second limb, 24 for a
#: member a client sets, and this one for the two methods on the first. "Three entries
#: in ``wire/envelope.py``'s log, each naming its own reason, is what that file's own
#: practice requires; collapsing them would leave a released version whose log entry
#: does not describe it."
#:
#: **The ground is the method set and not the return type**, and the distinction is
#: worth stating because the return type is a ``core`` model. ``Placement`` has crossed
#: the wire since 23 — ``MemoryBase.placement``, inside ``TurnResult.memories`` — so it
#: mints no second declaration here and ADR-0087 §2c's scalar table gains no row: what
#: is new is a *method* returning it, which is the first limb's own case. A member
#: added to ``Placement`` itself would be the second limb again and would owe its own
#: test.
#:
#: **ADR-0204 §7's hub-authoritative clause survives these two methods**, and it is
#: checked rather than assumed. The acts are performed **in the hub** — the engine
#: holds the ``MemoryStore``, decides ADR-0217 §3's precedence over the record it read,
#: and makes the write conditional on ADR-0219 §2's revision. What crosses to a client
#: is the placement the record carries *after* the act, and no client sets one, derives
#: one, or reads one off a wire-received record to decide anything: a surface renders
#: the returned reach and setter to say what happened, which is a rendering rather than
#: a rule. A later decision that gives a client, spoke or gateway a **rule** keyed on a
#: placement as received owes ADR-0124 §9's test afresh and may not cite this entry.
#:
#: **The error registry is untouched.** ADR-0217 §7 declares an exhaustive two errors
#: for both methods — ``ValueError`` and ``MemoryStoreError``, with
#: ``OversizedValueError`` inherited from the surface's own clause — and the
#: ``MemoryStoreStaleError`` an exhausted retry could raise is the class 22 already
#: registered. Nothing else under ``wire/`` changes for this bump either: the framing,
#: the connect exchange, the frame kinds, the codec's dispatch and both adapters are
#: derived from the Protocol or unaffected by it.
#:
#: **The method set moves to forty-two**, which is what this entry is *for*;
#: ``tests/core/test_engine_surface_closure.py`` pins it beside this constant, so the
#: two cannot drift. ADR-0177 §1's browser enumeration does **not** move and stands at
#: thirty-one: ADR-0217 §7 adds no gateway route and obliges no surface to render a
#: placement.
#:
#: **26 since ADR-0225 §14**, which adds **seven** methods to the promoted
#: ``AssistantEngine`` surface: the transcript archive's four reads
#: (``transcript_search``, ``transcript_conversation``, ``transcript_entry``,
#: ``transcript_entries``), its two destroys (``forget_transcript_entry``,
#: ``forget_transcript_conversation``) and §6's size report
#: (``transcript_archive_size``). ADR-0124 §9's **first** limb again — "any change to
#: the promoted surface's method set" — and ADR-0225 §14 states the obligation in as
#: many words rather than weighing it: "Lane C moves ``PROTOCOL_VERSION``. Adding a
#: method to the engine surface is a method-set change, and the obligation falls on
#: the change that adds the method, in that same change." Nothing offers a way out: a
#: ``transcript_search`` from a version 26 client to a version 25 hub is refused by
#: ``_dispatch`` as a method "this build's engine surface does not declare", which
#: closes the connection with no reply, so the operator sees a hub that hangs up
#: rather than §3's message naming both versions.
#:
#: **The archive's own store lane moved this constant not at all**, and that is the
#: same division ADR-0225 §14 draws: no type ADR-0225's first lane added crosses
#: ``wire/`` or ``service/`` — ``TranscriptArchiveWriter`` is capture's seam, held
#: inside the hub — so the bump belongs to the change that put the methods on the
#: promoted surface and to no earlier one.
#:
#: **Three ``core`` models cross the wire for the first time** —
#: :class:`~ai_assistant.core.types.TranscriptEntry`,
#: :class:`~ai_assistant.core.types.TranscriptHit` and
#: :class:`~ai_assistant.core.types.TranscriptArchiveSize` — and none of them is a
#: second ground for this bump. They arrive **on the new methods only**, so no value a
#: version 25 peer emits or decodes changes shape, which is precisely what ADR-0124
#: §9's second limb is about and what it does not reach here. They mint no row in
#: ADR-0087 §2c's scalar table either: each is a pydantic model rendered by
#: ``model_dump()``, over field types the projection already carries.
#:
#: **The error registry is untouched.**
#: :class:`~ai_assistant.core.errors.TranscriptArchiveError` is registered as a
#: ``core`` error like any other and reaches a client through ``wire/errors``'
#: name-keyed reconstruction, which is derived from ``core.errors`` and not from a
#: hand-kept table. Nothing else under ``wire/`` changes for this bump: the framing,
#: the connect exchange, the frame kinds, the codec's dispatch, ``surface.METHODS``
#: and both adapters are derived from the Protocol.
#:
#: **The method set moves to forty-nine**, which is what this entry is *for*;
#: ``tests/core/test_engine_surface_closure.py`` pins it beside this constant.
#: ADR-0177 §1's browser enumeration does **not** move and stands at thirty-one:
#: ADR-0225 §8 requires the CLI and *permits* a gateway page as its own later lane,
#: so this change adds no browser route and no browser request resolves to any of the
#: seven.
#: **27 since ADR-0228 §6**, which adds ``supersedes`` to
#: :class:`~ai_assistant.core.types.ActionPlan` (§5) — ADR-0124 §9's **second** limb,
#: a wire-carried type changing shape, and the first entry in this log to move the
#: version for a *defaulted* addition. What obliges it is the **conjunction**, and
#: each limb is checked against the tree rather than assumed:
#:
#: * ``ActionPlan`` is carried to a client. ``wire/client.py``'s ``converse`` and
#:   ``resume`` return :class:`~ai_assistant.core.types.TurnOutcome`, whose ``turn``
#:   is a :class:`~ai_assistant.core.types.TurnResult`, whose ``plan`` is an
#:   ``ActionPlan`` — the same chain this log already reasons from for
#:   ``TurnResult.memories``.
#: * ``wire/codec.py``'s ``project`` renders a model with a bare ``model_dump()``:
#:   **every** field, defaults included, with no ``exclude_defaults`` and no
#:   ``exclude_none``. So the new field is on the wire on every turn, not only on a
#:   revising one.
#: * ``ActionPlan`` sets ``ConfigDict(extra="forbid", frozen=True)``, so a peer whose
#:   ``ActionPlan`` predates the field **fails to decode** every ``TurnOutcome`` a
#:   newer hub sends.
#:
#: **No lane reads this entry as authority for bumping on a defaulted addition
#: alone.** ADR-0213 §11's no-bump ruling stands for the case it decided, and this
#: log distinguishes it in its own terms — "Neither type sets ``extra="forbid"``, so
#: no decode fails in either direction" — which is exactly the property ``ActionPlan``
#: has and those types do not.
#:
#: **The method set does not move and stands at forty-nine.** ADR-0228 adds no
#: method to the promoted ``AssistantEngine`` surface, no Protocol, no member to one
#: and no parameter to any signature (§12), so ADR-0124 §9's first limb is not
#: reached; ``tests/core/test_engine_surface_closure.py`` pins the figure beside this
#: constant. ADR-0177 §1's browser enumeration does **not** move either and stands at
#: thirty-one: no gateway route is added and no browser request resolves differently.
#:
#: **The error registry is untouched**, and nothing else under ``wire/`` changes for
#: this bump: the framing, the connect exchange, the frame kinds, the codec's
#: dispatch, ``surface.METHODS`` and both adapters are derived from the Protocol or
#: unaffected by it. ``ActionPlan.supersedes`` is an ``Identifier | None`` — a string
#: — so it mints no row in ADR-0087 §2c's scalar table.
#:
#: **This move covers the shape going forward and repairs nothing already
#: released.** ``ActionPlan.read_request`` shipped at 26 without a move, on the same
#: chain and for the same reason, so a client built before it and a hub built after
#: it both announce 26 and disagree about the shape. ADR-0228 §6 states in terms that
#: it "neither repairs it nor inherits it"; the window already open is #1956's, and a
#: lane taking that issue decides what to do about a released version rather than
#: reading this entry as having settled it.
#: **28 since ADR-0230 §12**, which admits ``LOCAL_FILE`` to
#: :class:`~ai_assistant.core.types.ReadKind` and adds ``entry`` to
#: :class:`~ai_assistant.core.types.ReadAsk` (§1) — ADR-0124 §9's **second** limb
#: again, and the same **conjunction** the entry above states, each limb checked
#: against the tree rather than assumed:
#:
#: * ``ActionPlan`` is carried to a client, and a ``ReadAsk`` rides inside it:
#:   ``wire/client.py``'s ``converse`` and ``resume`` return
#:   :class:`~ai_assistant.core.types.TurnOutcome`, whose ``turn`` is a
#:   :class:`~ai_assistant.core.types.TurnResult`, whose ``plan`` is an
#:   ``ActionPlan``, whose ``read_request`` carries the asks.
#: * ``wire/codec.py``'s ``project`` renders a model with a bare ``model_dump()``:
#:   **every** field, defaults included. So ``entry`` is on the wire on every turn
#:   that carries a request at all, not only on a ``LOCAL_FILE`` one.
#: * ``ReadAsk`` sets ``ConfigDict(extra="forbid", frozen=True)``, so a peer whose
#:   ``ReadAsk`` predates ``entry`` **fails to decode** every ``TurnOutcome`` whose
#:   plan carries a request; and a peer whose ``ReadKind`` predates ``LOCAL_FILE``
#:   fails to decode one whose plan names that kind.
#:
#: **Which of the two changes obliges the move.** Both do, independently, and the
#: distinction is worth stating rather than leaving to be re-derived. ``ReadKind``
#: gaining a member bites only on a turn that actually emits a ``LOCAL_FILE`` ask —
#: the old peer sees a string its enumeration does not admit. ``ReadAsk`` gaining
#: ``entry`` bites on **every** request-carrying turn, because the projection emits
#: the defaulted ``null`` and ``extra="forbid"`` refuses it. So the field is the
#: wider of the two and would move this number on its own; the enum member would
#: move it too, on the narrower population. ADR-0230 §12 obliges the move for the
#: conjunction rather than for a defaulted addition alone, and ADR-0213 §11's
#: no-bump ruling stands for the case it decided.
#:
#: **The method set does not move and stands at forty-nine.** ADR-0230 adds one
#: Protocol — :class:`~ai_assistant.core.protocols.Fetcher` — but it is not the
#: promoted ``AssistantEngine`` surface and adds no method to it, so ADR-0124 §9's
#: first limb is not reached; ``tests/core/test_engine_surface_closure.py`` pins
#: the figure beside this constant. ADR-0177 §1's browser enumeration does **not**
#: move either and stands at thirty-one: no gateway route is added and no browser
#: request resolves differently.
#:
#: **Five ``core`` models cross no wire and are not a second ground for this
#: bump.** :class:`~ai_assistant.core.types.SourceListingEntry`,
#: :class:`~ai_assistant.core.types.ShownFile`,
#: :class:`~ai_assistant.core.types.SourceListing`,
#: :class:`~ai_assistant.core.types.FetchOutcome` and
#: :class:`~ai_assistant.core.types.FetchRefusal` are held inside the hub — a
#: listing never leaves ``orchestration`` and ADR-0230 §4 forbids a token or a
#: handle crossing a process boundary at all — so no value a version 27 peer emits
#: or decodes changes shape on their account, and they mint no row in ADR-0087
#: §2c's scalar table.
#:
#: **The error registry is untouched**, and nothing else under ``wire/`` changes
#: for this bump: ADR-0230 §4 adds **no** error class to ``core/errors.py``,
#: because a source failure is a ``FetchRefusal`` rather than a raise. The framing,
#: the connect exchange, the frame kinds, the codec's dispatch, ``surface.METHODS``
#: and both adapters are derived from the Protocol or unaffected by it.
#:
#: **This move covers the shape going forward and repairs nothing already
#: released**, exactly as the entry above says of itself: #1956's window stays
#: open, and ADR-0230 §12 states in terms that it "neither repairs nor inherits"
#: it.
#:
#: **29 since ADR-0233 §4**, which adds a **fourth** field, ``coverage``, to
#: :class:`~ai_assistant.core.types.ConfirmationEgress`. The same limb of ADR-0124
#: §9 that decided 10 and 11 decides this, and ADR-0233 §15 names the obligation
#: rather than weighs it: "``PROTOCOL_VERSION`` moves, because
#: ``ConfirmationEgress`` gains a member and that value crosses the wire (ADR-0178
#: §6's rule)." It is the same field on the same model that moved 11, so the
#: arithmetic is that entry's, checked again rather than inherited, and it bites in
#: **both** directions — which is what makes it a bump rather than a widening one
#: side can absorb. The field is **required with no default** (ADR-0233 §4), so a
#: version 29 client decoding a version 28 hub's confirmation fails with
#: ``missing``; and ``ConfirmationEgress`` sets ``extra="forbid"`` while
#: ``wire.codec``'s ``project`` renders a model by ``model_dump()``, so a version 29
#: hub emits the member on every egress confirmation and a version 28 client fails
#: with ``extra_forbidden`` on it. Both delivery routes are affected by 11's route —
#: a ``Confirmation`` reaches a client on ``TurnOutcome.step.confirmation``
#: (``converse``, ``converse_streaming``) and as the element type of
#: ``pending_confirmations``.
#:
#: **The value is a ``StrEnum`` and mints no row in ADR-0087 §2c's scalar table**:
#: ``project`` already renders every ``Enum`` as its ``value``, which is a string,
#: exactly as it renders :class:`~ai_assistant.core.types.DiscloserProvenance` on
#: the spans this same model carries. Nothing else under ``wire/`` changes — not the
#: framing, the connect exchange, the frame kinds, the codec's dispatch,
#: ``surface.METHODS`` or either adapter.
#:
#: **The method set does not move and stands at forty-nine**, and ADR-0177 §1's
#: browser enumeration does not move either and stands at thirty-one: ADR-0233 adds
#: no Protocol, no method and no gateway route (ADR-0233 §13's first clause). The
#: three ``core`` models the trail reads and no peer emits —
#: :class:`~ai_assistant.core.types.CoverageUnrecordedBinding` among them — are a
#: second ground for nothing: ``PermissionDecision`` is named nowhere under
#: ``wire/`` and is returned by no promoted method, so widening its
#: ``egress_binding`` union changes no value a peer emits or decodes (ADR-0184 §8's
#: first clause, still true one epoch on).
#:
#: **This move covers the shape going forward and repairs nothing already
#: released**, on the chain the two entries above are on: #1956's window stays open
#: and this entry neither repairs it nor inherits it.
#: **30 since ADR-0231 §16**, which admits ``WEB_SEARCH`` to
#: :class:`~ai_assistant.core.types.ReadKind` (§1) — ADR-0124 §9's **second** limb
#: once more, with each limb of the conjunction the two entries above state checked
#: against the tree rather than inherited:
#:
#: * ``ActionPlan`` is carried to a client and a ``ReadAsk`` rides inside it, by the
#:   route the entry above traces: ``wire/client.py``'s ``converse`` and ``resume``
#:   return :class:`~ai_assistant.core.types.TurnOutcome`, whose ``turn`` is a
#:   :class:`~ai_assistant.core.types.TurnResult`, whose ``plan`` is an
#:   ``ActionPlan``, whose ``read_request`` carries the asks.
#: * ``wire/codec.py``'s ``project`` renders a model with a bare ``model_dump()``,
#:   so an ask's ``kind`` is on the wire on every request-carrying turn, and an
#:   ``Enum`` crosses as its ``value`` — the string ``"web_search"``.
#: * ``ReadAsk`` sets ``ConfigDict(extra="forbid", frozen=True)`` and its ``kind`` is
#:   a **closed** enumeration, so a peer whose ``ReadKind`` predates ``WEB_SEARCH``
#:   fails to decode a ``TurnOutcome`` whose plan names that kind.
#:
#: **Which limb actually bites, said precisely, because this move is not the
#: previous one.** ADR-0231 §1 gives this kind **no field**: "``ReadAsk`` gains no
#: field for this kind, and no later lane adds one without the ADR that decides it."
#: So the wider half of ADR-0230 §12's pair — a defaulted member the projection
#: emits on every request-carrying turn, refused by ``extra="forbid"`` — is **not
#: reached here**, and this entry does not borrow it. What obliges the move is the
#: narrower half alone: the enumeration is closed, so a version 29 peer handed
#: ``"web_search"`` refuses the value outright. That population is every turn on
#: which a planner asks for a search, which ADR-0231 §17's Lane 4 is precisely the
#: change that makes possible.
#:
#: **It bites in one direction and the asymmetry is stated rather than assumed.** A
#: version 30 hub sends a plan naming the kind and a version 29 client refuses it; a
#: version 29 hub never emits the value at all, so a version 30 client decoding one
#: sees nothing new. That is one direction fewer than the entry above it, and it is
#: still the state the handshake exists to make legible rather than to discover
#: inside a ``converse``.
#:
#: **The method set does not move and stands at forty-nine**, and ADR-0177 §1's
#: browser enumeration does not move either and stands at thirty-one: ADR-0231 §17's
#: Lane 4 adds no Protocol, no method to the promoted ``AssistantEngine`` surface and
#: no gateway route. ``tests/core/test_engine_surface_closure.py`` pins the figure
#: beside this constant. The two Protocols ADR-0231 does decide —
#: ``QueryComposer`` and ``WebSearcher`` — landed in Lanes 1 and 3 and are on neither
#: surface, so they are not a second ground for this bump either.
#:
#: **No row is minted in ADR-0087 §2c's scalar table**: ``project`` already renders
#: every ``Enum`` as its ``value``, which is a string, exactly as it renders the
#: three ``ReadKind`` members that crossed before this one. Nothing else under
#: ``wire/`` changes — not the framing, the connect exchange, the frame kinds, the
#: codec's dispatch, ``surface.METHODS`` or either adapter — and the error registry is
#: untouched, because ADR-0231 §1 adds no error class and a refused search is a
#: ``SearchRefusal`` rather than a raise.
#:
#: **This move covers the shape going forward and repairs nothing already
#: released**, on the chain every entry above it is on: #1956's window stays open,
#: and ADR-0231 §16 states in terms that this decision "neither repairs nor inherits"
#: it.
#:
#: **31 since ADR-0235 §10**, and it is the first entry obliged by **three** grounds
#: at once rather than one. ADR-0235 §10 states them and requires all three to be
#: recorded here rather than folded into one:
#:
#: * ADR-0124 §9's **first** limb, the one that decided 3, 4, 6 and 12: the promoted
#:   method set grows by **five** — ``grantable_decisions``,
#:   ``establish_recipient_grant``, ``standing_recipient_grants``,
#:   ``recent_recipient_grants`` and ``revoke_recipient_grant`` (ADR-0235 §4) — so a
#:   version 30 hub answers a version 31 client's ``standing_recipient_grants`` with
#:   a failure it did not ask for. ``wire/surface.METHODS`` is derived from the
#:   Protocol, so the refusal lands at the handshake rather than inside a call.
#: * The same limb again on ``resume``, whose **declared arguments grow by one**:
#:   ``remember_recipients_until`` (§2). A version 31 client sending it to a version
#:   30 hub is a member that hub's argument adapter does not know.
#: * ADR-0124 §9's **second** limb, the one that decided 5, 8, 10, 11, 13 and 29: a
#:   wire-carried ``core`` type gains a member. ``TurnOutcome`` gains
#:   ``recipient_grant`` (§4), and ``TurnOutcome`` crosses on **every** turn call's
#:   result payload — ``converse``, ``converse_streaming``'s terminal frame,
#:   ``converse_spoken`` and ``resume``.
#:
#: **The third limb is the one that bites both ways, and the tree is what shows
#: it.** ``TurnOutcome`` sets ``extra="forbid"`` and ``wire.codec``'s ``project``
#: renders a model by ``model_dump()``, which **includes** a ``None`` member rather
#: than omitting it — exactly as at 10, at 13 and at 29. So a version 31 hub emits
#: ``recipient_grant`` on every turn result, present whatever it holds, and a
#: version 30 client fails ``extra_forbidden`` on the first one. The other direction
#: is quiet rather than absent: the field is additive with a ``None`` default, so a
#: version 31 client decoding a version 30 hub's ``TurnOutcome`` gets that default
#: instead of ``missing``. Each of the three grounds obliges the move on its own,
#: and a peer at 30 and a peer at 31 do not agree about the surface on any of them.
#:
#: **The number was read rather than assumed.** ADR-0235 §10 fixes no figure and
#: says why — "any figure written here is a fact about a tree that may move again
#: before the lane does" — so the lane read the constant at 30 as ADR-0231's Lane 4
#: left it and moved it by one. ``tests/core/test_engine_surface_closure.py`` pins
#: the pair beside this constant.
#:
#: **The method set moves to fifty-four**, and ADR-0177 §1's browser enumeration
#: does **not** move and stands at thirty-one: ADR-0235 §9 leaves the browser to a
#: later consumer lane with its own ratified decision, none of the five new
#: operations resolves from a browser request, and ``resume``'s new argument is
#: admitted by §1's fourth clause as an argument the promoted surface declares
#: rather than by a change to the enumeration.
#:
#: **No row is minted in ADR-0087 §2c's scalar table**, and nothing else under
#: ``wire/`` changes but the client's six methods (five new, and ``resume``'s new
#: argument) — the exception ADR-0151 §11 and the entry at 12 both record, since
#: ``wire/client.py`` is hand-written where ``METHODS``, both adapters and the error
#: registry are derived. The connect exchange gains no member, no frame's encoding
#: changes, no :class:`FrameKind` is added, and a result payload takes the shape of
#: the method's own declared return annotation (ADR-0085 §10), so ``RecipientGrant``
#: and ``PermissionDecision`` cross without a second declaration. The error registry
#: is derived from ``core.errors``, so ADR-0235's three new classes reach it with no
#: edit. None of the five joins ``wire/server.py``'s ``CONNECTION_METHODS``: both
#: listeners carry all five, as both carry ADR-0186 §5's two.
#:
#: **This move covers the shape going forward and repairs nothing already
#: released**, on the chain every entry above it is on: #1956's window stays open,
#: and this entry neither repairs it nor inherits it.
#:
#: **32 since ADR-0240 §11**, which admits ``STRUCTURED_READ`` to
#: :class:`~ai_assistant.core.types.ReadKind` (§1) and gives
#: :class:`~ai_assistant.core.types.ReadAsk` a fifth field, ``structure``, carrying a
#: :class:`~ai_assistant.core.types.StructuredAsk` (§2). It is obliged by **both**
#: halves of ADR-0124 §9's second limb, where the entry at 30 was obliged by one and
#: the entry at 27 by the other — each limb checked against the tree rather than
#: inherited:
#:
#: * ``ActionPlan`` is carried to a client and a ``ReadAsk`` rides inside it, by the
#:   route the entries at 27 and 30 trace: ``wire/client.py``'s ``converse`` and
#:   ``resume`` return :class:`~ai_assistant.core.types.TurnOutcome`, whose ``turn``
#:   is a :class:`~ai_assistant.core.types.TurnResult`, whose ``plan`` is an
#:   ``ActionPlan``, whose ``read_request`` carries the asks.
#: * ``wire/codec.py``'s ``project`` renders a model with a bare ``model_dump()``,
#:   which **includes** a defaulted ``None`` rather than omitting it — so a version 32
#:   hub emits ``structure`` on **every** ask of every request-carrying turn, and
#:   ``ReadAsk`` sets ``ConfigDict(extra="forbid", frozen=True)``, so a version 31
#:   client fails ``extra_forbidden`` on the first one. That is the wider half, and it
#:   is the half ADR-0231 §1's no-field decision kept out of the entry at 30.
#: * ``ReadAsk.kind`` is a **closed** enumeration, so a version 31 peer handed
#:   ``"structured_read"`` refuses the value outright — the narrower half, over the
#:   population of turns on which a planner asks by structure.
#:
#: **It bites in both directions, and each is stated rather than assumed.** A version
#: 32 hub sends a plan whose every ask carries ``structure`` and a version 31 client
#: refuses it on the field; a version 31 hub emits no such field, so a version 32
#: client decoding one takes the ``None`` default rather than ``missing`` — quiet in
#: that direction on the field, and total in it on the *kind*, which a version 31 hub
#: never emits at all. A peer at 31 and a peer at 32 do not agree about the surface on
#: either ground.
#:
#: **The number was read rather than assumed.** ADR-0240 §11 fixes no figure and says
#: why — "ADR-0238 has already scheduled ``PROTOCOL_VERSION`` 31 → 32 for a lane that
#: may land before or after this one, and a numeral in a ratified ADR that the tree has
#: moved past is the failure ADR-0226 §4's own successors had to correct" — so this
#: lane read the constant as ADR-0235's lane left it and moved it by one.
#: ``tests/core/test_engine_surface_closure.py`` pins the pair beside this constant.
#:
#: **The method set does not move and stands at fifty-four**, and ADR-0177 §1's
#: browser enumeration does not move either and stands at thirty-one: ADR-0240 adds no
#: Protocol, no method to the promoted ``AssistantEngine`` surface and no gateway
#: route. The one Protocol it touches is ``Planner``, which is on neither surface —
#: ``Planner.plan``'s then-new ``empty_reads`` keyword (§7) is an in-process argument the
#: loop passes and no peer emits, so it is not a second ground for this bump.
#:
#: **No row is minted in ADR-0087 §2c's scalar table**: ``project`` already renders
#: every ``Enum`` as its ``value``, exactly as it renders the four ``ReadKind``
#: members that crossed before this one, and ``StructuredAsk`` is a ``BaseModel``
#: rendered by ``model_dump()`` like every other nested model — its
#: :class:`~ai_assistant.core.types.TimeWindow` carries two ``datetime`` values, which
#: is the type ``ShownFile.modified_at`` already puts on this wire. Nothing else under
#: ``wire/`` changes — not the framing, the connect exchange, the frame kinds, the
#: codec's dispatch, ``surface.METHODS`` or either adapter — and the error registry is
#: untouched, because ADR-0240 adds no error class: a malformed ask costs the request
#: and never the plan (§3), and a failed servicing degrades the turn (ADR-0226 §5).
#:
#: **This move covers the shape going forward and repairs nothing already
#: released**, on the chain every entry above it is on: #1956's window stays open, and
#: ADR-0240 §11 states in terms that this decision "neither repairs nor inherits" it.
#: **33 since ADR-0238 §13**, which gives
#: :class:`~ai_assistant.core.types.EgressBinding` a **sixth** field, ``closed_loop``,
#: and mirrors it onto :class:`~ai_assistant.core.types.CarriedProvenance` (§5). The
#: ground is ADR-0124 §9's second limb and ADR-0178 §6's rule, and it is the entry at
#: 29's exactly — ``AssistantEngine.recent_decisions`` and ``export_decisions`` return
#: ``tuple[PermissionDecision, ...]`` across the wire (``wire/client.py``), a
#: :class:`~ai_assistant.core.types.PermissionDecision` carries an ``EgressBinding``,
#: and that binding's shape changed. ADR-0233's own entry gives the same ground for the
#: same type one field earlier.
#:
#: **The number was read rather than assumed, and it is not the numeral ADR-0238 §13
#: wrote.** That section says "``PROTOCOL_VERSION`` moves 31 → 32", written while the
#: tree stood at 31; ADR-0240's lane moved it to 32 in between. The **substance** of
#: §13's clause is the move and its ground — one more than the tree of the implementing
#: lane's own day, with a log entry naming this ADR and the ``EgressBinding`` reason —
#: so the constant moves 32 → 33 and the numeral is recorded here where it can be
#: checked. ADR-0240 §11 anticipated exactly this in terms: "ADR-0238 has already
#: scheduled ``PROTOCOL_VERSION`` 31 → 32 for a lane that may land before or after this
#: one, and a numeral in a ratified ADR that the tree has moved past is the failure
#: ADR-0226 §4's own successors had to correct".
#:
#: **The field's ``False`` default is why a peer one version behind still decodes what
#: it is sent, and the move is owed because the shape changed rather than because
#: anything breaks** (§13). It bites in the direction a default cannot cover:
#: ``wire/codec.py``'s ``project`` renders a model with a bare ``model_dump()``, which
#: **includes** a defaulted value rather than omitting it, so a version 33 hub emits
#: ``closed_loop`` on every binding it carries and ``EgressBinding`` sets
#: ``ConfigDict(extra="forbid", frozen=True)`` — a version 32 client fails
#: ``extra_forbidden`` on the first recorded decision it is handed. In the other
#: direction a version 32 hub emits no such field and a version 33 client takes the
#: ``False`` default, which is the correct value for every binding that peer can have
#: built.
#:
#: **The method set does not move and stands at fifty-four**, and ADR-0177 §1's browser
#: enumeration does not move either and stands at thirty-one: ADR-0238 adds no method to
#: the promoted ``AssistantEngine`` surface and no gateway route. The one **new**
#: Protocol it adds, ``DestinationTrustStore``, is on neither promoted surface — it is a
#: hub-side store the composition root constructs and nothing crosses the wire on
#: account of it — and the three members it adds to ``ConversationStore``
#: (``search_draw``, ``admit_search``, ``observe_search``) are in-process reads and
#: writes no peer emits, so neither is a second ground for this bump.
#:
#: **No row is minted in ADR-0087 §2c's scalar table**: ``closed_loop`` is a ``bool``,
#: which ``project`` already renders as itself, exactly as it renders
#: ``planned_with_external_content`` on the same type. ``ConfirmationEgress`` gains no
#: member and ``ConversationExport`` changes neither shape nor version (§13) —
#: ``closed_loop`` is an authorisation-route fact rather than a fact about what would
#: leave, and §8's counter and flag are the conversation store's own row state and
#: appear on neither presented model — so ``ConversationExport.schema_version`` stays at
#: **2** and ADR-0212 §8 and ADR-0014 §5 are untouched. Nothing else under ``wire/``
#: changes: not the framing, the connect exchange, the frame kinds, the codec's
#: dispatch, ``surface.METHODS`` or either adapter. The error registry is derived from
#: ``core.errors`` and reaches ``InvalidDestinationTrustError`` with no edit.
#:
#: **This move covers the shape going forward and repairs nothing already released**,
#: on the chain every entry above it is on: #1956's window stays open, and this entry
#: neither repairs it nor inherits it.
#:
#: **34 since ADR-0242 §11**, and this bump carries **two independent ADR-0124 §9
#: grounds**, either of which obliges it alone. §11 states both so that neither is
#: read as unversioned.
#:
#: **The promoted method set gains three.** ADR-0242 §2 adds
#: ``establish_destination_trust``, ``standing_destination_trust`` and
#: ``revoke_destination_trust`` to :class:`~ai_assistant.core.protocols.AssistantEngine`
#: — ADR-0124 §9's **first** limb, "any change to the promoted surface's method set".
#: ``wire.surface``'s ``METHODS`` is derived from the Protocol by reflection, so a
#: version 34 client sending one of the three to a version 33 hub reaches a method that
#: build's engine surface does not declare and ``_dispatch`` closes the connection with
#: no reply; the bump is what turns that into §3's message naming both versions. **The
#: method set moves from fifty-four to fifty-seven.**
#:
#: **And a wire-carried ``core`` type gains a member.** ADR-0242 §9 adds
#: ``search_not_serviced`` to :class:`~ai_assistant.core.types.TurnOutcome`, which
#: crosses on **every** turn call's result payload — the **second** limb, and the entry
#: at 17 decides it unchanged: ``TurnOutcome`` sets ``extra="forbid"``,
#: ``wire.surface.return_adapter`` validates every result against the method's declared
#: return annotation, and ``wire.codec``'s ``project`` renders a model by
#: ``model_dump()``, which **includes** a ``None`` member rather than omitting it. So a
#: version 34 hub emits ``"search_not_serviced": null`` on every ``converse``,
#: ``converse_streaming`` and ``resume``, and a version 33 client fails
#: ``extra_forbidden`` on it. The field is additive with a default, so the reverse
#: direction decodes to the default rather than failing ``missing``, and one direction
#: biting is all §9 asks for.
#:
#: **The number was read rather than assumed, and ADR-0242 §11 fixes none.** That
#: section says so in terms — "This ADR fixes no number … the lane reads the constant
#: *at the moment it lands* and moves it by one" — because ADR-0238's lane was
#: scheduled to move it ahead of this one and a numeral written into a ratified ADR that
#: the tree has moved past is the failure ADR-0226 §4's own successors had to correct.
#: The constant read 33 when this lane landed, so it reads 34 here, and
#: ``tests/core/test_engine_surface_closure.py`` pins the pair beside it.
#:
#: **ADR-0177 §1's browser enumeration does not move and stands at thirty-one**
#: (ADR-0242 §5, §11). The browser is not reached by that decision: no gateway route,
#: argument or call is added, ``RoutableOperation`` gains no member, and a browser
#: surface for the act is a later consumer lane with its own ratified decision. A
#: browser client at version 34 therefore receives a ``TurnOutcome`` field it renders
#: nothing for, which ADR-0242 §9 admits by name for that one surface.
#:
#: **No row is minted in ADR-0087 §2c's scalar table**: ``project`` already renders
#: every ``Enum`` as its ``value``, exactly as it renders the ``SearchRefusal`` and
#: ``ReadKind`` members that cross today, and a
#: :class:`~ai_assistant.core.types.DestinationTrustRecord` is a ``BaseModel`` rendered
#: by ``model_dump()`` like every other nested model — its ``CanonicalDestination``
#: members already cross inside every ``PermissionDecision``. **Nothing else under**
#: ``wire/`` **changes** (ADR-0242 §11): the connect exchange gains no member, no
#: existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry is
#: registered, and ``METHODS``, ``STREAMING_METHODS``, both adapters and the error
#: mapping are derived from the Protocol. ``wire/errors.py`` derives an error code from
#: the class name, so ``UntrustableDestinationError`` and
#: ``DuplicateDestinationTrustError`` need no registration.
#:
#: **No stored-record version moves** (ADR-0242 §11): the decision adds no record
#: shape, so ``ConversationExport.schema_version`` stays at **2**, ``Conversation``,
#: ``ConversationTurn``, ``PermissionDecision``, ``RecipientGrant`` and
#: ``DestinationTrustRecord`` are untouched, and the durable format of the trust store
#: is ADR-0238's and is not moved here.
#:
#: **This move covers the shape going forward and repairs nothing already released**,
#: on the chain every entry above it is on: #1956's window stays open, and this entry
#: neither repairs it nor inherits it.
#:
#: **35 since ADR-0244 §17**, which states the move up front rather than leaving the
#: implementing lane to find it, and which meets ADR-0124 §9's rule **three times
#: over**. §17 states all three so that none is read as unversioned, and each obliges
#: the bump alone.
#:
#: **``Confirmation`` gains a *required* member and is ``extra="forbid"``.** ADR-0244
#: §4 adds ``read: ReadKind | None``, required with no default, for ADR-0178 §1's own
#: reason — "a defaulted field is what a lane forgets". ``wire.surface``'s
#: ``return_adapter`` validates every result against the method's declared return
#: annotation, so a version 34 peer handed a version 35 hub's
#: ``pending_confirmations`` fails ``extra_forbidden`` on the new key, and a version 35
#: peer handed a version 34 hub's fails ``missing`` on it — **both** directions bite,
#: where every ``TurnOutcome`` entry above bites in one. That is ADR-0178 §6's
#: reasoning for its own required member, unchanged.
#:
#: **``TurnOutcome`` gains two members a projection emits.** ADR-0244 §9 adds
#: ``read_confirmation`` and ``read_answer``, which cross on **every** turn call's
#: result payload — the second limb, decided unchanged by the entry at 17:
#: ``TurnOutcome`` sets ``extra="forbid"`` and ``wire.codec``'s ``project`` renders a
#: model by ``model_dump()``, which **includes** a ``None`` member rather than omitting
#: it. So a version 35 hub emits ``"read_confirmation": null`` and ``"read_answer":
#: null`` on every ``converse``, ``converse_streaming`` and ``resume``, and a version 34
#: client fails ``extra_forbidden`` on the first of them. Both are additive with
#: defaults, so the reverse direction decodes to the defaults rather than failing.
#:
#: **And the promoted method set gains one.** ADR-0244 §11 adds ``cancel_read`` to
#: :class:`~ai_assistant.core.protocols.AssistantEngine` — ADR-0124 §9's **first**
#: limb, "any change to the promoted surface's method set". ``wire.surface``'s
#: ``METHODS`` is derived from the Protocol by reflection, so a version 35 client
#: sending ``cancel_read`` to a version 34 hub reaches a method that build's engine
#: surface does not declare and ``_dispatch`` closes the connection with no reply; the
#: bump is what turns that into §3's message naming both versions. **The method set
#: moves from fifty-seven to fifty-eight.** ADR-0244 §9 names this consequence in
#: terms — the surface gains a method, "and that is the honest consequence rather than
#: an oversight".
#:
#: **``SearchNotServiced`` gains a ninth member and that is not a fourth ground.**
#: ADR-0244 §12 adds ``ANSWER_AWAITED`` at the head of the enumeration. ``project``
#: renders every ``Enum`` as its ``value``, and the member is additive on a field that
#: already crosses, so the ground it would rest on is the one the three above already
#: carry; it is recorded here because a reader tracing why the number moved should find
#: every wire-visible change of this decision in one place.
#:
#: **No stored-record version moves** (ADR-0244 §17). ``PlanExport.schema_version``
#: stays where it is: no ``ActionPlan`` field, no ``ReadAsk`` field and no ``ReadKind``
#: member is added, removed or re-typed by this decision — the plan a park persists is
#: the plan the planner already returned, stored as a value and not re-shaped — so
#: ADR-0039 §10's mechanism is not reached. ``ConversationExport.schema_version`` stays
#: at **2**, and ``SearchDisposition``, ``SearchRefusal``, ``SearchOutcome``,
#: ``QueryOutcome``, ``QueryRefusal``, ``ConfirmationEgress``, ``EgressBinding``,
#: ``EgressSpan``, ``PermissionDecision`` and ``ActionRequest`` are each untouched.
#:
#: **No row is minted in ADR-0087 §2c's scalar table**: ``ParkedReadDisposition``,
#: ``ReadAnswerOutcome`` and ``ReadCancellation`` are ``StrEnum``\ s, which ``project``
#: already renders as their ``value``, and a :class:`~ai_assistant.core.types.ParkedRead`
#: never crosses the wire at all — what a surface is handed is the ``Confirmation``
#: assembled from it. **Nothing else under** ``wire/`` **changes**: the connect
#: exchange gains no member, no existing frame's encoding changes, no
#: :class:`FrameKind` is added, no codec entry is registered, and ``METHODS``,
#: ``STREAMING_METHODS``, both adapters and the error mapping are derived from the
#: Protocol. ADR-0244 mints **no** error class, so ``wire/errors.py`` needs no entry.
#:
#: **ADR-0177 §1's browser enumeration does not move and stands at thirty-one.**
#: ADR-0244 §13 admits the browser for this kind, but that is Lane 4's own change: this
#: lane adds no gateway route, argument or call, and ``RoutableOperation`` gains no
#: member.
#:
#: **This move covers the shape going forward and repairs nothing already released**,
#: on the chain every entry above it is on: #1956's window stays open, and this entry
#: neither repairs it nor inherits it.
#:
#: **36 since ADR-0247 §10**, and the ground is a **narrowed** vocabulary rather than a
#: widened one. :class:`~ai_assistant.core.types.SearchNotServiced` loses
#: ``SEARCH_DISABLED`` and ``NOT_ADMITTED`` (ADR-0247 §6), and that enumeration is
#: carried on ``TurnOutcome.search_not_serviced``, which crosses on every turn call's
#: result payload — so this is ADR-0178 §6's shape change: a peer at 36 handed
#: ``"search_disabled"`` or ``"not_admitted"`` by a peer at 35 fails to decode it.
#: ``project`` renders every ``Enum`` as its ``value``, and a value the receiving
#: vocabulary no longer holds is not something a default can cover.
#:
#: **The three ``ConversationStore`` members are not a second ground.** ADR-0247 §5
#: removes ``search_draw``, ``admit_search`` and ``observe_search``; they are in-process
#: reads and writes no peer emits, **exactly as the entry at 33 records of their
#: addition**, and removing them emits nothing either. ``Settings`` losing
#: ``search_calls_per_conversation`` is not a ground for the same reason: no ``Settings``
#: field crosses this wire. ``SearchDisposition`` losing ``NOT_ADMITTED`` is not one
#: either — it lives in ``orchestration`` and reaches only the audit event.
#:
#: **The promoted method set does not move and stands at fifty-eight**, and ADR-0177
#: §1's browser enumeration does not move and stands at thirty-one: ADR-0247 removes no
#: method from the promoted ``AssistantEngine`` surface, adds none, and adds no gateway
#: route.
#:
#: **No stored-record version moves** (ADR-0247 §10). ``ConversationExport.schema_version``
#: stays at **2** and ADR-0212 §8 and ADR-0014 §5 are untouched: the two columns the
#: budget wrote stay on disk, are read by nothing and appear on no presented model.
#: ``EgressBinding``, ``CarriedProvenance``, ``PermissionDecision``, ``ParkedRead``,
#: ``ReadAnswerOutcome``, ``Conversation``, ``ConversationTurn`` and ``ActionRequest``
#: are each untouched, and **no row is minted in ADR-0087 §2c's scalar table**: nothing
#: is added, and a removed ``StrEnum`` member takes no row with it.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and ``METHODS``, ``STREAMING_METHODS``, both adapters and the error
#: mapping are derived from the Protocol. ADR-0247 mints **no** error class and removes
#: none, so ``wire/errors.py`` needs no edit.
#:
#: **The move covers the shape going forward and repairs nothing already released.** A
#: hub at 36 never emits the two removed members, so a client at 35 decodes everything
#: it is sent; a client at 36 handed an older hub's value fails, which is what the
#: version exists to make legible rather than silent. #1956's window stays open, and
#: this entry neither repairs it nor inherits it.
#:
#: **37 since ADR-0248 §7**, and the ground is a **widened** value rather than a
#: narrowed one. :class:`~ai_assistant.core.types.TurnResult` gains ``utterance``, the
#: user's own words carried as a value of their own (ADR-0248 §1); ``TurnResult`` rides
#: ``TurnOutcome.turn``, ``TurnOutcome`` is what the promoted surface returns, and
#: ``TurnResult`` sets ``extra="forbid"``. ``wire/codec.py`` renders a model by
#: ``model_dump()``, so a hub at 37 emits an ``"utterance"`` member on **every** turn
#: and a client at 36 fails it with ``extra_forbidden``. That is ADR-0124 §9's second
#: limb — "a change to a wire-carried ``core`` type that makes a value one peer emits
#: invalid for the other, whether the change widens or narrows the type" — and ADR-0178
#: §6 is the precedent for stating the bump in the deciding ADR rather than leaving the
#: lane to discover it.
#:
#: **``ParkedRead`` gaining the same field is not a second ground.** It is an in-process
#: store record reached through the ``ParkedReads`` Protocol, no peer emits it, and
#: adding a field to it emits nothing — exactly as the entry at 36 records of that type
#: standing untouched. **And no new class of content crosses**:
#: ``TurnOutcome.turn.goal.statement`` already carries the identical bytes to the
#: identical peers (ADR-0248 §6), and what moves is which field holds them.
#:
#: **The promoted method set does not move and stands at fifty-eight**, and ADR-0177
#: §1's browser enumeration does not move and stands at thirty-one: ADR-0248 changes no
#: Protocol at all (§7), so no conformance suite and no canonical fake is added and no
#: gateway route appears.
#:
#: **One stored-record version moves, and it is not one of this wire's.** The
#: parked-read store's own ``schema_version`` goes 1 → 2, because ADR-0248 §9's
#: settlement trigger is a stored object definition; ``ConversationExport.schema_version``
#: stays at **2**, ADR-0212 §8 and ADR-0014 §5 are untouched, and no row is minted in
#: ADR-0087 §2c's scalar table.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0248 mints no error class and
#: removes none.
#:
#: **38 since ADR-0249 §12**, and **three changes of that decision are each
#: independently the ground** — so the move is singular because §15 cuts the lanes to
#: make it so, not because only one value moved.
#: :class:`~ai_assistant.core.types.Goal` gains required fields — ``interpretation``,
#: with ``conversation_id``, ``interpretation_elided``, ``version`` and
#: ``last_engaged_at`` beside it — and **loses** ``statement`` from its dump, which is
#: now a read-only projection (§1); :class:`~ai_assistant.core.types.ActionPlan` gains
#: ``targets_revision`` (§8); and :class:`~ai_assistant.core.types.TurnResult`'s
#: ``goal`` changes type from ``Goal`` to
#: :class:`~ai_assistant.core.types.GoalBrief` (§11). ``TurnResult`` rides
#: ``TurnOutcome.turn``, ``TurnOutcome`` is what the promoted surface returns, all three
#: models set ``extra="forbid"``, and ``wire/codec.py`` renders a model by
#: ``model_dump()`` — so each of the three, **on its own**, makes a hub's turn
#: undecodable by a client at the previous version. That is ADR-0124 §9's second limb —
#: "a change to a wire-carried ``core`` type that makes a value one peer emits invalid
#: for the other, whether the change widens or narrows the type" — and ADR-0178 §6 is
#: the precedent for stating the bump in the deciding ADR rather than leaving the lane
#: to discover it.
#:
#: **No compatibility shim, negotiation or lenient decode** (§12). ADR-0084 §3's
#: exact-match handshake is the mechanism and the refusal naming both versions is the
#: intended user-visible outcome, so a peer at 37 and a peer at 38 refuse each other
#: and say so.
#:
#: **No new class of content crosses.** ``GoalBrief`` carries strictly **less** than the
#: ``Goal`` it replaces on ``TurnResult`` and ``ParkedRead``: the ground **kind** and
#: never a reference, no ``evidence_id``, no span, no revision number and no
#: ``Provenance`` object. ADR-0004 §5's "Tier 0/1 data must never be logged" binds
#: unchanged and nothing here logs a brief, an interpretation or an element.
#:
#: **``ParkedRead`` changing shape is not a fourth ground.** It is an in-process store
#: record reached through the ``ParkedReads`` Protocol, no peer emits it, and its
#: ``goal`` becoming a ``GoalBrief`` and its gaining ``goal_id`` emit nothing — exactly
#: as the entry at 37 records of that type gaining ``utterance``.
#:
#: **The promoted method set does not move and stands at fifty-eight**, and ADR-0177
#: §1's browser enumeration does not move and stands at thirty-one: ADR-0249 adds no
#: method to the promoted ``AssistantEngine`` surface, removes none, and adds no gateway
#: route. ``Planner`` and ``PlanStore`` **do** change — both BREAKING under golden rule
#: 5 — but neither is a promoted wire surface, so no codec entry and no route follows.
#:
#: **Two stored-record versions move, and neither is one of this wire's.** The plan
#: store's own ``schema_version`` goes 1 → 2 (its first migration, ADR-0249 §12) and the
#: parked-read store's 2 → 3; ``PlanExport.schema_version`` goes 7 → 8, and that is a
#: **stored-record** version rather than a second wire ground — ``PlanExport`` crosses no
#: frame, is the portable document ``PlanStore.export`` returns, and is emitted by no
#: peer (§12). ``ConversationExport.schema_version`` stays at **2**, ADR-0212 §8 is
#: untouched, and no row is minted in ADR-0087 §2c's scalar table.
#:
#: **Nothing else under** ``wire/`` **changes** (§12): the connect exchange gains no
#: member, no existing frame's encoding changes, no :class:`FrameKind` is added, no codec
#: entry is registered, and the error mapping is untouched — ADR-0249 mints no error
#: class and removes none.
#:
#: **39 since ADR-0251 §16**, and the ground is **one** value: ADR-0249's
#: :class:`~ai_assistant.core.types.AttemptEffort` gains ``kind``, an
#: ``AttemptKind | None`` defaulting to ``None`` (ADR-0251 §5). ``AttemptEffort`` rides
#: :class:`~ai_assistant.core.types.GoalAttempt`, ``GoalAttempt`` is what the promoted
#: surface's attempt-facing methods return, both models set ``extra="forbid"``, and
#: ``wire/codec.py`` renders a model by ``model_dump()`` — so a hub at 39 emits a
#: ``"kind"`` member on **every** attempt it sends and a client at 38 fails it with
#: ``extra_forbidden``. That is ADR-0124 §9's second limb, "a change to a wire-carried
#: ``core`` type that makes a value one peer emits invalid for the other, whether the
#: change widens or narrows the type", and ADR-0178 §6 is the precedent for stating the
#: bump in the deciding ADR rather than leaving the lane to discover it.
#:
#: **A defaulted member is still a shape change, and the default is what makes it
#: total.** ``None`` means "the turn that opened this attempt declared no operation"
#: (ADR-0251 §5), so a stored attempt written before this lane decodes without a
#: migration — and that is a statement about the *store*, which is the reason the plan
#: store's own ``schema_version`` does **not** move with this one.
#:
#: **``ReadOutcomeKind`` and ``ReadAskOutcome`` are not a second ground** (§3, §16).
#: Both are minted here, and both exist only as an in-process argument to
#: ``Planner.plan``: no wire-carried ``core`` type gains a field of either type, no
#: frame carries one, and no peer emits one. ``Planner`` is on neither promoted surface,
#: so its **BREAKING** signature change under golden rule 5 is not a wire ground either —
#: the entry at 38 records the same of ``Planner`` and ``PlanStore``.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 38 and a peer at 39 refuse each other and say so.
#:
#: **No new class of content crosses.** ``AttemptKind`` is a two-member ``StrEnum``
#: valued by lower-cased member name; it carries no figure, no allowance, no duration
#: and no ``Settings`` field name, because ADR-0251 §5 puts the declarations in
#: ``orchestration``'s own mapping and rules that "what crosses the seam is the kind,
#: never a figure".
#:
#: **The promoted method set does not move and stands at fifty-eight**, and ADR-0177
#: §1's browser enumeration does not move and stands at thirty-one: ADR-0251's L1 adds
#: no method to the promoted ``AssistantEngine`` surface, removes none, and adds no
#: gateway route.
#:
#: **One stored-record version moves and it is not one of this wire's.**
#: ``PlanExport.schema_version`` goes 8 → 9, because that document carries
#: ``tuple[GoalAttempt, ...]`` and every attempt in it now emits ``kind``; it is a
#: **stored-record** version rather than a second wire ground — ``PlanExport`` crosses no
#: frame and is emitted by no peer. The plan store's own ``schema_version`` stays at
#: **2** and the parked-read store's at **3**: ADR-0249 §12 moved the first because a
#: version 1 ``goals`` row "no longer decodes", and a version 2 ``attempts`` row decodes
#: under this contract unchanged. ``ConversationExport.schema_version`` stays at **2**,
#: ADR-0212 §8 is untouched, and no row is minted in ADR-0087 §2c's scalar table —
#: ``project`` already renders every ``Enum`` as its ``value``.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0251's L1 mints no error class
#: and removes none.
#:
#: **41 since ADR-0253 §10**, and the ground is the plan itself — "``PROTOCOL_VERSION``
#: moves by exactly one, in the same change that makes a wire-carried value one peer
#: emits invalid for the other". That is ADR-0124 §9's second limb quoted rather than
#: restated: "a change to a wire-carried `core` type that makes a value one peer emits
#: invalid for the other, whether the change widens or narrows the type".
#:
#: :class:`~ai_assistant.core.types.PlanStep` gains **five** defaulted members —
#: ``depends_on``, ``resolves``, ``when``, ``verifies`` and ``evidence_recency`` — and
#: :class:`~ai_assistant.core.types.ActionPlan` gains ``interpretations``. An
#: ``ActionPlan`` rides :attr:`~ai_assistant.core.types.TurnResult.plan`, a
#: ``TurnResult`` rides :attr:`~ai_assistant.core.types.TurnOutcome.turn`, a
#: ``TurnOutcome`` is what the promoted surface returns, all three models set
#: ``extra="forbid"``, and ``wire/codec.py`` renders a model by ``model_dump()`` — so a
#: hub at 41 emits six members on **every** plan it sends and a client at 40 fails each
#: with ``extra_forbidden``. **A defaulted member is still a shape change**, exactly as
#: the entries at 39 and 40 state of ``AttemptEffort.kind`` and ``TurnOutcome``'s four.
#:
#: **One lane moves it and moves it once**, which is what makes the bump singular rather
#: than a property of the cut: ADR-0253 §12 puts every wire-visible value of that
#: decision in L1, and its L2 — the planning seam — changes no wire-carried shape.
#:
#: **``GoalElement`` gaining two fields is not a second ground** (§10).
#: :attr:`~ai_assistant.core.types.TurnResult.goal` is a
#: :class:`~ai_assistant.core.types.GoalBrief` after ADR-0249 §11,
#: :class:`~ai_assistant.core.types.BriefElement` carries "exactly ``text`` and
#: ``ground``", and ADR-0253 adds nothing to either. A ``GoalInterpretation`` crosses no
#: frame; it is carried in the plan store and in ``PlanExport``, and neither is a wire
#: surface. ``GoalEvidence`` gaining ``interpreted_output`` is not one either — ADR-0252
#: §12 rules that ``PROTOCOL_VERSION`` does not move for that type and nothing here
#: changes it.
#:
#: **No new class of content crosses.** A ``StepCondition`` carries a member of a closed
#: vocabulary and two identifiers; a ``ResultReference`` carries two names and an
#: identifier; a ``PlanInterpretation`` carries three identifiers; an element's
#: applicability carries instants and the label vocabularies ADR-0237 and ADR-0213
#: already fix, which ADR-0252 §11 already has crossing to the planner on a digest. No
#: row is minted in ADR-0087 §2c's scalar table: ``evidence_recency`` is a
#: :class:`~datetime.timedelta`, which §2e already gives a form.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 40 and a peer at 41 refuse each other and say so.
#:
#: **The promoted method set does not move** and stands at sixty-one; ADR-0177 §1's
#: browser enumeration does not move and stands at thirty-three.
#:
#: **One stored-record version moves and it is not one of this wire's.**
#: ``PlanExport.schema_version`` goes 11 → 12, because ``ActionPlan`` and ``PlanStep``
#: change shape inside ``tuple[ActionPlan, ...]``, ``GoalElement`` changes shape inside
#: ``tuple[Goal, ...]``, and ``GoalEvidence`` gains ``interpreted_output`` inside
#: ``tuple[EvidenceHistory, ...]``. It is a **stored-record** version rather than a
#: second wire ground — ``PlanExport`` crosses no frame and is emitted by no peer. **The
#: plan store's own ``schema_version`` stays at 4 and no migration is owed** (ADR-0253
#: §10): every new field is defaulted, so a stored plan written before this decision
#: decodes as exactly the plan it was — no dependency, no reference, no condition, no
#: verification and no interpretation — and a stored ``GoalElement`` decodes with ``id``
#: and ``applicability`` absent, which §7 makes a conforming value rather than a row to
#: repair. The parked-read store's stays at **3** and
#: ``ConversationExport.schema_version`` at **2**.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0253's L1 mints no error class
#: and removes none.
#:
#: **40 since ADR-0250 §19**, and the grounds are four at once — "every wire-visible
#: change rides M1", because "splitting them across lanes would leave two peers passing
#: the exact-match handshake and then failing to decode a turn — the failure ADR-0124 §9
#: exists to prevent".
#:
#: 1. :class:`~ai_assistant.core.types.TurnOutcome` gains **four** ``None``-defaulting
#:    members — ``goal_engagement``, ``clarification``, ``reference`` and
#:    ``disambiguation`` (ADR-0250 §5). That model sets ``extra="forbid"`` and
#:    ``wire/codec.py`` renders a model by ``model_dump()``, so a hub at 40 emits four
#:    members on **every** turn it sends and a client at 39 fails each with
#:    ``extra_forbidden``. ADR-0124 §9's second limb, exactly as at 39.
#: 2. :class:`~ai_assistant.core.types.Goal` gains ``last_engaged_in``, and a ``Goal``
#:    rides :class:`~ai_assistant.core.types.TurnResult`.
#: 3. ``converse`` and ``converse_streaming`` gain the ``reference`` keyword (§11), so a
#:    client at 40 names an argument a hub at 39 has no parameter for.
#: 4. The promoted surface gains **three** operations — ``goals``,
#:    ``withdraw_clarification`` and ``abandon_goal`` (§15, §12) — each reaching a hub
#:    at 39 as an unknown method.
#:
#: **A defaulted member is still a shape change**, as the entry at 39 states of
#: ``AttemptEffort.kind``, and the four defaults are what make the change total: a
#: ``TurnOutcome`` constructed anywhere in this tree carries all four, so every frame
#: carrying one moves together.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 39 and a peer at 40 refuse each other and say so.
#:
#: **No new class of content crosses.** ADR-0250's vocabularies are ``StrEnum`` values
#: spelled by lower-cased member name, and §15's bar binds every statement rendered for
#: one: no record identifier other than the question id the answer act requires, no
#: destination, no account identity, no provider name, no query or fragment of one, no
#: monetary figure, no budget, no threshold and no ``Settings`` field name.
#: :class:`~ai_assistant.core.types.GoalCandidacy` and
#: :class:`~ai_assistant.core.types.CandidateGoal` carry **no field an identifier could
#: sit in** (§4), and a settled :class:`~ai_assistant.core.types.GoalQuestion` carries
#: no content at all (§8).
#:
#: **The promoted method set moves to sixty-one**, and ADR-0177 §1's browser enumeration
#: moves to thirty-three — but the gateway serves none of the three yet, which is
#: ADR-0250 §19's M4 and not this lane.
#:
#: **Two stored-record versions move and neither is one of this wire's.** The plan
#: store's own ``schema_version`` goes 2 → 3 (its second migration, ADR-0250 §9 — the
#: ``goal_questions`` table plus two ``goals`` columns) and
#: ``PlanExport.schema_version`` goes 9 → 10, because that document gains ``questions``
#: and every ``Goal`` in it now emits ``last_engaged_in``. Both are **stored-record**
#: versions rather than a second wire ground: neither crosses a frame and neither is
#: emitted by a peer (ADR-0249 §12). The parked-read store's stays at **3** — ADR-0250
#: §17 leaves ADR-0244 §3 untouched — ``ConversationExport.schema_version`` stays at
#: **2**, and no row is minted in ADR-0087 §2c's scalar table.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0250's M1 mints no error class
#: and removes none. ``wire/surface.py`` reads the three new methods and the new keyword
#: off the Protocol itself, which is what that module exists for.
#: **42 since ADR-0254 §16, §20 — Lane 1**, and the grounds are **two**, each
#: independently ADR-0124 §9's second limb: *"a change to a wire-carried `core` type
#: that makes a value one peer emits invalid for the other, whether the change widens
#: or narrows the type"*.
#:
#: 1. :class:`~ai_assistant.core.types.PermissionRuling` gains ``authorised_goal``
#:    (§7). A ruling is carried **inside** a
#:    :class:`~ai_assistant.core.types.PermissionDecision`, and a decision crosses the
#:    promoted surface today. That model sets ``extra="forbid"`` and ``wire/codec.py``
#:    renders a model by ``model_dump()``, so a hub at 42 emits the member on every
#:    ruling it sends and a client at 41 fails it with ``extra_forbidden``.
#: 2. :class:`~ai_assistant.core.types.ToolDefinition` gains ``system_supplied`` (§3),
#:    and a declaration crosses inside that same decision. §20 names this as Lane 1's
#:    **second** ground beside the one §16 states, so neither is left resting on the
#:    other.
#:
#: **A defaulted member is still a shape change**, as the entries at 39 and 40 state:
#: ``authorised_goal`` defaults to ``None`` and ``system_supplied`` to the empty tuple,
#: and both are emitted on **every** value of their type, so every frame carrying one
#: moves together.
#:
#: **No lane defers its own bump to a later one** (§16), which is the defect that clause
#: is stated against. ADR-0254 §20 cuts three lanes and **two** of them carry a bump:
#: this one, and Lane 3's for the promoted surface's two new methods and
#: ``Confirmation.authorization`` / ``TurnOutcome.authorizations``. **Lane 2 changes no
#: `core` type at all** and bumps nothing — ``ActionRequest``, whose ``goal`` it sets,
#: crosses no frame in any case.
#:
#: **No integer was fixed in the ADR** (§16, §20), because ADR-0249 §12 already
#: scheduled a bump and other lanes of this batch may land before or after: 41 is what
#: the tree held when this lane rebased, and 42 is one more.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 41 and a peer at 42 refuse each other and say so.
#:
#: **No `Authorization` crosses whole and no member of the three new Protocols is
#: promoted** (§16). The listing, the revocation, ``Confirmation.authorization`` and the
#: announcement are **Lane 3's** four carriages, and each is a **projection** rather than
#: the record: no client holds a row's basis, its resolution, its digest, its
#: ``confirmation``, its ``supersedes``, its account or its ``destinations``.
#: :class:`~ai_assistant.core.types.ActionRequest` gains ``goal`` here and crosses no
#: frame, and ``PermissionDecision`` gains no field — ``from_request`` transcribes the
#: ruling whole, so ``authorised_goal`` reaches the durable record along the path that
#: exists today.
#:
#: **No stored-record version moves for this lane and no migration is owed.** The
#: authorization store is **new**, so its own ``schema_version`` starts at 1 with no
#: population of earlier files to bring forward. The audit trail's schema is unchanged:
#: ``authorised_goal`` rides inside the decision's existing ``data`` blob, and a stored
#: decision written before this decision decodes as exactly the decision it was — with
#: the field absent, which is what makes ADR-0254 §7's *"no row predating this decision
#: can be classified as route (d)"* true of the store as well as of the reader. The plan
#: store's ``schema_version`` stays at **4**, ``PlanExport.schema_version`` at **10**,
#: the parked-read store's at **3**, and ``ConversationExport.schema_version`` at **2**.
#: **`core.config.Settings` gains nothing at all** (§12, ADR-0256 §2).
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — Lane 1 mints two error classes,
#: :class:`~ai_assistant.core.errors.AuthorizationError` and
#: :class:`~ai_assistant.core.errors.InvalidAuthorizationError`, and **neither crosses a
#: frame**: no member of any of the three new Protocols is promoted, so no call that can
#: raise one reaches a client.
#: **43 since ADR-0264 §7**, and the ground is ADR-0124 §9's **second** limb, quoted
#: rather than restated: *"a change to a wire-carried `core` type that makes a value one
#: peer emits invalid for the other, whether the change widens or narrows the type"*.
#:
#: :class:`~ai_assistant.core.types.TurnOutcome` gains **one** ``None``-defaulting
#: member, ``outbound_statement`` (ADR-0264 §7). That model sets ``extra="forbid"``,
#: ``wire/codec.py`` renders a model by ``model_dump()``, and a ``TurnOutcome`` is what
#: the promoted surface returns from every turn call — so a hub at 43 emits
#: ``"outbound_statement": null`` on **every** turn it sends and a client at 42 fails it
#: with ``extra_forbidden``. **A defaulted member is still a shape change**, exactly as
#: the entries at 39, 40 and 42 state of ``AttemptEffort.kind``, ``TurnOutcome``'s four
#: and ``PermissionRuling.authorised_goal``.
#:
#: **No integer is fixed in the ADR.** ADR-0264 §11 cuts two lanes and says nothing
#: about this constant; 42 is what the tree held when this lane branched, and 43 is one
#: more. **Lane 2 carries no bump**: it renders §7's statement in ``interfaces/cli.py``
#: and changes no `core` type at all.
#:
#: **No new class of content crosses.**
#: :class:`~ai_assistant.core.types.OutboundReach` and
#: :class:`~ai_assistant.core.types.OutboundDestination` are ``StrEnum`` values spelled
#: by lower-cased member name, and
#: :class:`~ai_assistant.core.types.OutboundStatement` carries those two vocabularies
#: and one bounded ``int``. ADR-0264 §4's bar is the whole of what may sit in it: no
#: destination, host, origin, provider name, connection reference, account identity,
#: tool identifier, query or fragment of one, record, title, snippet, monetary figure,
#: duration, ``Settings`` field name, ``SearchDisposition`` value, record id, decision
#: id or instant. A member of ``destinations`` is a **class** of destination and never a
#: destination (§5), so nothing here identifies where a turn went. No row is minted in
#: ADR-0087 §2c's scalar table — ``project`` already renders every ``Enum`` as its
#: ``value`` and every bounded ``int`` as itself.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 42 and a peer at 43 refuse each other and say so.
#:
#: **The promoted method set does not move** and ADR-0177 §1's browser enumeration does
#: not move: ADR-0264's lane 1 adds no method to the promoted ``AssistantEngine``
#: surface, removes none, and adds no gateway route.
#:
#: **No stored-record version moves and no migration is owed.** A ``TurnOutcome``
#: crosses a frame and is stored by nothing: the plan store's ``schema_version`` stays
#: where it is, ``PlanExport.schema_version`` stays where it is, the parked-read store's
#: stays at **3**, and ``ConversationExport.schema_version`` stays at **2**. The
#: captured episode is untouched — ADR-0264 mints no ``Notification``, no notification
#: kind and no delivery (§12) — and ``core.config.Settings`` gains nothing at all.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0264's lane 1 mints no error
#: class and removes none.
#: **44 since ADR-0260 §11**, and the ground is that section's own sentence:
#: *"``PROTOCOL_VERSION`` moves by one on the lane that lands the ``core`` surface,
#: with its own log entry naming this ADR. The figure is that lane's, because more than
#: one lane in flight moves it and a number written here would be a claim that goes
#: stale silently."* So 43 is what the tree held when this lane branched and 44 is one
#: more; a lane that lands after this one re-bumps rather than reusing the figure.
#:
#: :class:`~ai_assistant.core.types.TurnOutcome` gains **one** ``None``-defaulting
#: member, ``forecast_not_read`` (ADR-0260 §10). That model sets ``extra="forbid"``,
#: ``wire/codec.py`` renders a model by ``model_dump()``, and a ``TurnOutcome`` is what
#: the promoted surface returns from every turn call — so a hub at 44 emits
#: ``"forecast_not_read": null`` on **every** turn it sends and a client at 43 fails it
#: with ``extra_forbidden``. **A defaulted member is still a shape change**, exactly as
#: the entries at 39, 40, 42 and 43 state of ``AttemptEffort.kind``, ``TurnOutcome``'s
#: four, ``PermissionRuling.authorised_goal`` and ``outbound_statement``.
#:
#: **Three more shapes move with it, and each would fail a peer one version back.**
#: :class:`~ai_assistant.core.types.ReadKind` gains ``FORECAST_READ`` and
#: :class:`~ai_assistant.core.types.OutboundDestination` gains ``FORECAST_PROVIDER``,
#: so a hub emitting either member sends a ``str`` a client at 43 validates against a
#: five- and a one-member enumeration; and
#: :class:`~ai_assistant.core.types.CarriedProvenance` and
#: :class:`~ai_assistant.core.types.EgressBinding` each gain ``forecast_reach``, which
#: an ``extra="forbid"`` decode at 43 refuses on every binding a hub at 44 renders.
#:
#: **No new class of content crosses.**
#: :class:`~ai_assistant.core.types.ForecastNotRead`,
#: :class:`~ai_assistant.core.types.ForecastRefusal` and the two enumeration members
#: are ``StrEnum`` values spelled by lower-cased member name;
#: ``forecast_reach`` is a ``bool``. ADR-0260 §10's bar is the whole of what may sit in
#: the folded member: no destination, host, origin, provider name, connection
#: reference, account identity, place, coordinate, day, count, monetary figure,
#: duration, ``Settings`` field name, ``ForecastDisposition`` value, record id or
#: decision id. A member of ``destinations`` is a **class** of destination and never a
#: destination (ADR-0264 §5). No row is minted in ADR-0087 §2c's scalar table —
#: ``project`` already renders every ``Enum`` as its ``value`` and every ``bool`` as
#: itself.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 43 and a peer at 44 refuse each other and say so.
#:
#: **The promoted method set does not move** and ADR-0177 §1's browser enumeration does
#: not move: ADR-0260's L1 adds no method to the promoted ``AssistantEngine`` surface,
#: removes none, and adds no gateway route.
#:
#: **No stored-record version moves and no migration is owed.** A ``TurnOutcome``
#: crosses a frame and is stored by nothing; an ``EgressBinding`` is stored on a parked
#: read, and ADR-0260 §11 mints **no park** for a forecast read, so every stored binding
#: carries ``forecast_reach``'s restrictive ``False`` default and the parked-read store's
#: ``schema_version`` stays at **3**. The plan store's stays where it is,
#: ``PlanExport.schema_version`` stays where it is, and
#: ``ConversationExport.schema_version`` stays at **2**. The captured episode is
#: untouched — ADR-0260 mints no ``Notification``, no notification kind and no delivery.
#: ``core.config.Settings`` gains nine fields, which cross no frame: ADR-0084's
#: handshake carries no configuration.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0260's L1 mints no error
#: class and removes none.
#: **45 since ADR-0254 §20's Lane 3**, and the ground is **both** limbs of ADR-0124 §9
#: rather than one, which is why §16 says this lane carries a bump *"under its first
#: (the promoted surface gains methods) and its second (`Confirmation` gains a
#: member)"*.
#:
#: The **first**: :class:`~ai_assistant.core.protocols.AssistantEngine` gains
#: ``standing_authorizations`` and ``revoke_authorization``, and ``wire/surface.py``
#: reads the promoted method set off the Protocol — so a hub at 45 admits two methods a
#: hub at 44 answers ``unknown_method`` for, and a client at 45 calls them.
#:
#: The **second**, twice over. :class:`~ai_assistant.core.types.Confirmation` gains
#: ``authorization``, **required with no default**, and
#: :class:`~ai_assistant.core.types.TurnOutcome` gains ``authorizations``, defaulting to
#: empty. Both models set ``extra="forbid"`` and ``wire/codec.py`` renders a model by
#: ``model_dump()``, so a hub at 45 emits ``"authorization": …`` on **every**
#: confirmation and ``"authorizations": []`` on **every** turn, and a client at 44 fails
#: each with ``extra_forbidden``; in the other direction a client at 44 decoding is the
#: same refusal, and a hub at 44 handed a 45 client's frames refuses the handshake first.
#: **A defaulted member is still a shape change**, exactly as the entries at 39, 40, 42,
#: 43 and 44 state of ``AttemptEffort.kind``, ``TurnOutcome``'s four,
#: ``PermissionRuling.authorised_goal``, ``TurnOutcome.outbound_statement`` and
#: ``TurnOutcome.forecast_not_read``.
#:
#: **No integer is fixed in the ADR** (§16, §20): ADR-0249 §12 already schedules a bump
#: and other lanes of this batch may land before or after, so the figure is whatever the
#: tree holds when this lane lands plus one. It branched at 43 and was written 44; ADR-0260's
#: L1 landed 44 first, so this lane re-bumped to **45** — which is that entry's own
#: instruction, *"a lane that lands after this one re-bumps rather than reusing the
#: figure"*, and the reason ADR-0260 §11 refuses to write an integer into an ADR at all.
#:
#: **What crosses, and it is four values and no fifth** (§16). The listing as a
#: ``tuple[AuthorizationView, ...]``, the revocation as an
#: :class:`~ai_assistant.core.types.AuthorizationSettlement`,
#: ``Confirmation.authorization`` as an
#: :class:`~ai_assistant.core.types.AuthorizationProjection`, and the announcement as a
#: ``tuple[AuthorizationView, ...]`` on ``TurnOutcome.authorizations`` — the **same**
#: carrier as the listing and not a second shape of it. **No**
#: :class:`~ai_assistant.core.types.Authorization` crosses whole and **no member of**
#: ``GoalAuthorizations``, ``AuthorizationResolution`` **or** ``GoalAuthorizationStore``
#: **is promoted**, so no client holds a record's basis beyond each member's span, its
#: resolution, its subject digest, its ``confirmation``, its ``supersedes``, its account
#: or its ``destinations``.
#:
#: **No new class of content crosses.**
#: :class:`~ai_assistant.core.types.CoverageView` carries an argument key, a
#: :data:`~ai_assistant.core.types.FrozenJsonValue` the record already held, a
#: :class:`~ai_assistant.core.types.ValueBound` and a span of the user's own words;
#: ``AuthorizationView`` adds the row's ``id``, the goal's statement, a
#: :class:`~ai_assistant.core.types.ToolDefinition` by value — as
#: :class:`~ai_assistant.core.types.RecipientGrant` already carries one across this
#: surface — an instant and a ``bool``. No row is minted in ADR-0087 §2c's scalar table:
#: ``project`` already renders every ``Enum`` as its ``value`` and every instant as its
#: ISO form.
#:
#: **No compatibility shim, negotiation or lenient decode** (§16). ADR-0084 §3's
#: exact-match handshake is the mechanism and the refusal naming both versions is the
#: intended user-visible outcome.
#:
#: **ADR-0177 §1's browser enumeration does move, and the reciprocal record is owed by
#: ADR-0254 rather than by this lane.** §11 owes a listing and a revocation on *"the
#: surfaces"* and §20 assigns *"the interface adapters that render them"* to this lane,
#: so the gateway gains two routes; ADR-0177's ``- Status:`` line records ADR-0200's and
#: ADR-0250's widenings and carries none for this one. That is issue #2274's shape
#: exactly, one decision later, and it is filed rather than fixed here: an ADR text
#: change is outside this lane.
#:
#: **No stored-record version moves and no migration is owed.** Nothing here is
#: persisted: a ``Confirmation`` is assembled per call and a ``TurnOutcome`` is stored by
#: nothing. The plan store's ``schema_version`` stays where it is,
#: ``PlanExport.schema_version`` stays where it is — **untouched, and said rather than
#: assumed** — the parked-read store's stays at **3**, the authorization store's stays at
#: **1**, and ``ConversationExport.schema_version`` stays at **2**.
#: ``core.config.Settings`` gains nothing at all (ADR-0254 §12, ADR-0256 §2).
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — this lane mints no error class,
#: and the two ADR-0254 mints are Lane 1's and cross no frame.
#:
#: **46 since ADR-0265 §5**, and the ground is that section's own sentence:
#: *"``PROTOCOL_VERSION`` moves by exactly one, in the lane that lands the ``core``
#: surface, and ``wire/envelope.py``'s log gains an entry naming this ADR and the
#: reason."* §5 fixes no integer, so the figure is whatever the tree holds when this
#: lane lands plus one, and a lane that lands after this one re-bumps rather than
#: reusing it.
#:
#: **It was written 45 and re-bumped to 46 on the rebase**, which is the entry above
#: working rather than a correction to it. This lane branched at 44; ADR-0254 §20's
#: Lane 3 landed 45 while it was in review, so its own *"a lane that lands after this
#: one re-bumps rather than reusing the figure"* — ADR-0260 §11's instruction, carried
#: forward by that entry — is what makes this 46. Nothing else about this move
#: changes: the two carriers below are the same two, and neither is touched by what
#: ADR-0254's lane landed.
#:
#: **The two shapes that actually cross are** :class:`~ai_assistant.core.types.GoalBrief`
#: **and** :class:`~ai_assistant.core.types.PlanStep`, and the reason is worth stating
#: because ADR-0265 §5 names a third that does not. That section reasons from "``Goal``
#: is carried on ``TurnResult.goal``"; at this tree ``TurnResult.goal`` is a
#: **``GoalBrief``** (ADR-0249 §11) and no frame carries a ``Goal`` at all — the
#: correction is recorded on that ADR under ADR-0082 §1 and closes issue #2400. What
#: crosses is this:
#:
#: * ``GoalBrief`` gains ``actions``, a defaulted empty ``tuple[BriefAction, ...]``
#:   (ADR-0265 §4). ``TurnResult.goal`` is a ``GoalBrief``, ``wire/codec.py`` renders a
#:   model by ``model_dump()``, and a ``TurnResult`` is what the promoted surface
#:   returns from every turn call — so a hub at 46 emits ``"actions": []`` on **every**
#:   turn it sends and a client at 45 fails it with ``extra_forbidden``. **A defaulted
#:   member is still a shape change**, exactly as the entries at 39, 40, 42, 43, 44 and
#:   45 state of ``AttemptEffort.kind``, ``TurnOutcome``'s four,
#:   ``PermissionRuling.authorised_goal``, ``outbound_statement``, ``forecast_not_read``
#:   and ``TurnOutcome.authorizations``.
#: * ``PlanStep`` gains ``intended_action``, a ``None``-defaulting ``Identifier | None``
#:   (ADR-0265 §4). A ``PlanStep`` rides inside ``ActionPlan``, which is
#:   ``TurnResult.plan``, so a hub at 46 emits ``"intended_action": null`` on every step
#:   of every plan it sends and a client at 45 refuses it on the same ground.
#:
#: :class:`~ai_assistant.core.types.BriefAction` is the one new model that crosses, and
#: it is a **projection**: ADR-0265 §4's bar is the whole of what may sit in it — no
#: ``IntendedAction.id``, no effect, no execution, no step, no outcome and no indication
#: of whether the action has already been performed. Its ``serves`` carries the brief's
#: own ``C``/``S``/``D`` **labels**, which are minted per call and persisted nowhere, so
#: **no identifier crosses**. :class:`~ai_assistant.core.types.IntendedAction`,
#: :class:`~ai_assistant.core.types.ProposedAction` and
#: :class:`~ai_assistant.core.types.IntendedActionMinting` cross **no** frame:
#: ``Goal`` is carried by no frame, ``PlannerOutput`` is an in-process return from
#: ``Planner.plan``, and the minting is an argument to a ``PlanStore`` member. No row is
#: minted in ADR-0087 §2c's scalar table — ``project`` already renders a ``str`` as
#: itself.
#:
#: **No new enumeration member and no new vocabulary.** ADR-0265 adds no ``StrEnum``
#: member anywhere, so nothing here is the narrower population the entry at 42
#: distinguishes.
#:
#: **No compatibility shim, negotiation or lenient decode.** ADR-0084 §3's exact-match
#: handshake is the mechanism and the refusal naming both versions is the intended
#: user-visible outcome, so a peer at 45 and a peer at 46 refuse each other and say so.
#:
#: **The promoted method set does not move** and ADR-0177 §1's browser enumeration does
#: not move: ADR-0265's L1 adds no method to the promoted ``AssistantEngine`` surface,
#: removes none, and adds no gateway route.
#:
#: **Two stored-record versions move, and the migration is an addition with a total
#: default** (ADR-0265 §5). **Both are re-checked against the moved base rather than
#: carried over**: the entry above leaves the plan store's ``schema_version`` and
#: ``PlanExport.schema_version`` untouched in terms, and the base holds them at **4**
#: and **12**, so the figures below are one more than what is there rather than one
#: more than what this lane branched from. ``PlanExport.schema_version`` moves **12 → 13** because
#: ``Goal`` and ``PlanStep`` are both inside the export, and the plan store's
#: ``schema_version`` moves **4 → 5** so that an older build meets ADR-0049 §1's loud
#: refusal at the open rather than a decode failure at one record. Every stored row
#: stays readable: "a ``Goal`` written before this decision decodes with
#: ``intended_actions`` empty and a ``PlanStep`` with ``intended_action`` absent". The
#: parked-read store's ``schema_version`` stays at **3** and
#: ``ConversationExport.schema_version`` stays at **2**. The captured episode is
#: untouched — ADR-0265 mints no ``Notification``, no notification kind and no delivery
#: — and ``core.config.Settings`` gains nothing at all.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member,
#: no existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry
#: is registered, and the error mapping is untouched — ADR-0265's L1 mints no error
#: class and removes none.

#: **47 since ADR-0266 §11**, and the ground is stated rather than weighed: *"``
#: PROTOCOL_VERSION`` moves by exactly one, in L1"*. **Two grounds, one bump, and
#: there is no third.**
#:
#: **The first.** :class:`~ai_assistant.core.types.ToolDefinition` gains
#: ``bounded_arguments``, defaulting to the empty tuple, and a declaration crosses the
#: promoted surface **inside a**
#: :class:`~ai_assistant.core.types.PermissionDecision`. That model sets
#: ``extra="forbid"`` and ``wire/codec.py`` renders a model by ``model_dump()``, so a
#: hub at 46 emits ``"bounded_arguments": []`` on every declaration it sends and a
#: client at 45 fails it with ``extra_forbidden``. **A defaulted member is still a shape
#: change**, exactly as the entries at 39, 40, 42, 43, 44 and 45 state of their own.
#:
#: **The second.** :class:`~ai_assistant.core.types.PermissionDecision` gains
#: ``intended_action``, likewise defaulted and likewise emitted on every decision that
#: crosses — the act a request is an attempt at, which
#: :meth:`~ai_assistant.core.types.PermissionDecision.authorises` compares as its sixth
#: conjunct (ADR-0266 §7).
#:
#: **What earns no ground of its own, said rather than left to inference.**
#: :class:`~ai_assistant.core.types.CoverageView` gains ``kind`` and loses ``argument``,
#: and :class:`~ai_assistant.core.types.ValueBound` gains ``maximum_exclusive`` and loses
#: ``currency_argument`` — but each crosses a frame only **inside** a
#: :class:`~ai_assistant.core.types.Confirmation`, which the entry at 45 landed, so both
#: ride this one bump rather than adding to it. :class:`~ai_assistant.core.types.ActionRequest`
#: gains ``intended_action`` and **crosses no frame at all**, so the request's own field
#: adds nothing either. :class:`~ai_assistant.core.types.ResolutionRule` gains
#: ``STATED_BOUND`` and :class:`~ai_assistant.core.types.BoundedArgument` is minted, both
#: reaching a frame only inside the two models above.
#:
#: **No integer is fixed in the ADR** (§11). It is whatever the tree holds when this lane
#: lands plus one: this lane branched at 45 and was written **46**, and ADR-0265's L1
#: landed 46 first — so it re-bumped to **47**, which is that entry's own instruction
#: one line above, *"a lane that lands after this one re-bumps rather than reusing
#: it"*, and the reason §11 refuses to write an integer into an ADR at all.
#:
#: **No stored-record version moves and no migration is owed** (§11).
#: ``PlanExport.schema_version`` stays where it is — **untouched, and said rather than
#: assumed**, ADR-0266 §11 ruling it out by name. The authorization store's stays at
#: **1**, every new field being defaulted: a ``ToolDefinition`` written earlier decodes
#: with ``bounded_arguments`` empty and a stored
#: :class:`~ai_assistant.core.types.PermissionDecision` with ``intended_action``
#: ``None``, which ``authorises`` then matches only against a request carrying none —
#: the fail-closed direction. **And no stored row holds a coverage member to migrate**:
#: ``orchestration/authorizing.py`` sets ``coverage=()`` on every row it builds, and the
#: reading was re-taken at this lane's own base (ADR-0266 §11).
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member, no
#: existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry is
#: registered, and the error mapping is untouched — this lane mints no error class.
#:
#: **48 since ADR-0267 §11**, and the ground is stated rather than weighed: *"``
#: PROTOCOL_VERSION`` moves by exactly one, in Q1"*. **Two grounds, one bump, and there
#: is no third.**
#:
#: **The first.** :class:`~ai_assistant.core.types.ToolDefinition` gains
#: ``quoted_output``, defaulting to ``None``, and a declaration crosses the promoted
#: surface **inside a** :class:`~ai_assistant.core.types.PermissionDecision`. That model
#: sets ``extra="forbid"`` and ``wire/codec.py`` renders a model by ``model_dump()``, so
#: a hub at 48 emits ``"quoted_output": null`` on every declaration it sends and a client
#: at 47 fails it with ``extra_forbidden``. **A defaulted member is still a shape
#: change**, exactly as the entries at 39, 40, 42, 43, 44, 45 and 47 state of their own.
#:
#: **The second.** :class:`~ai_assistant.core.types.AuthorizationProjection` gains
#: ``quote``, **required with no default** (ADR-0267 §7), and crosses a frame **inside a**
#: :class:`~ai_assistant.core.types.Confirmation` — which the entry at 45 landed. Every
#: projection this tree renders carries ``null`` there, the row's ``quoted`` being
#: populated by no lane of this decision, and a client at 47 refuses the member all the
#: same.
#:
#: **What earns no ground of its own, said rather than left to inference.**
#: :class:`~ai_assistant.core.types.QuoteView` is minted, and reaches a frame only
#: **inside** the projection above, so it rides this one bump rather than adding to it.
#: :class:`~ai_assistant.core.types.Goal` **is not one of them** (§11):
#: ``TurnResult.goal`` is a :class:`~ai_assistant.core.types.GoalBrief` (ADR-0249 §11,
#: which ADR-0267 leaves entire) and ``PlanExport`` crosses no frame, so ``Goal.quotes``
#: and ``Goal.quotes_elided`` are a **stored-record** change alone.
#: :class:`~ai_assistant.core.types.Authorization` **crosses whole in no frame either**,
#: so ``quoted`` adds no wire ground, and :class:`~ai_assistant.core.types.ActionQuote`
#: and :class:`~ai_assistant.core.types.ActionQuoteMinting` reach a frame through nothing
#: at all.
#:
#: **No integer is fixed in the ADR** (§11). It is whatever the tree holds when this lane
#: lands plus one: this lane branched at 47 and was written **48**, and a lane that lands
#: after this one re-bumps rather than reusing it.
#:
#: **One stored-record version moves and one does not.**
#: ``PlanExport.schema_version`` advances to **14**, on ADR-0039 §10's mechanism, because
#: ``Goal`` is inside that document; the plan store's own on-disk schema advances to
#: **6**, a migration that rewrites no row and creates no table. **The goal-authorization
#: store's stays at 1**, every new field being defaulted: an ``Authorization`` written
#: earlier decodes with ``quoted`` ``None``, which ADR-0267 §7 makes a conforming row
#: rather than one to repair. **And no ``AuthorizationProjection`` is stored at all**, it
#: riding inside a ``Confirmation`` that crosses a frame.
#:
#: **49 since ADR-0261 §10**, whose ground is ADR-0124 §9's **second** limb — *"a change
#: to a wire-carried ``core`` type that makes a value one peer emits invalid for the
#: other"* — and which ADR-0178 §6 is the precedent for stating in the deciding ADR.
#: Every field this decision adds defaults and both enumerations are *added to*, so no
#: existing construction stops validating; **what breaks is a peer that enumerates a
#: vocabulary exhaustively, and one does.**
#:
#: **Four grounds, each sufficient on its own.**
#: :class:`~ai_assistant.core.types.GoalAbandonment` gains
#: ``ABANDONED_EFFECT_IN_FLIGHT`` and is returned by the promoted ``abandon_goal``, so a
#: hub at 48 sends a ``str`` a client at 47 validates against a three-member
#: enumeration — and the CLI's abandon command answers a non-zero exit code for every
#: member but ``ABANDONED``, so an unchanged client would report a successful
#: cancellation as a failure (that handling is ADR-0261 §13's L3).
#: :class:`~ai_assistant.core.types.GoalSummary` gains ``effect_in_flight`` and
#: :class:`~ai_assistant.core.types.TurnOutcome` gains ``drive_withheld``; both models
#: set ``extra="forbid"``, ``wire/codec.py`` renders a model by ``model_dump()``, and
#: both are returned by promoted-surface methods — so a hub at 48 emits
#: ``"effect_in_flight": false`` on **every** listed goal and ``"drive_withheld": null``
#: on **every** turn, and a client at 47 fails each with ``extra_forbidden``. **A
#: defaulted member is still a shape change**, exactly as the entries at 39, 40, 42, 43
#: and 44 state. And :class:`~ai_assistant.core.errors.ClaimRefused` is minted: it can
#: cross as an error payload whose ``code`` is its class name, and ADR-0085 §10a fixes
#: that **an unknown code is a protocol violation and not a widening** — ``wire/errors.py``
#: resolves the code by name and raises ``ProtocolError`` where the build does not hold
#: it, with no base-class fallback, because falling back would manufacture a typed
#: refusal the hub never sent. What makes that safe is ADR-0084 §3's exact-match
#: handshake — a peer that cannot name the class never completes a connect with a hub
#: that can raise it — **and it is this bump, landed in the same change that adds the
#: class, that keeps it true**. No lane adds the class without the bump.
#:
#: **What earns no ground of its own.**
#: :class:`~ai_assistant.core.types.AttemptOutcome` gains ``CANCELLED``, and it **crosses
#: no frame**: that value rides a ``GoalAttempt``, which — read off the tree at this
#: lane's own base rather than assumed — is named in the ``PlanStore`` Protocol alone
#: (``open_attempt``, ``get_attempt``, ``attempts_of``, ``commit_attempt``), nowhere in
#: the ``AssistantEngine`` Protocol and nowhere under ``wire/``; ``PlanStore`` is not
#: promoted (ADR-0255 §11). So **no peer emits a ``GoalAttempt``**, and that member's
#: version ground is the **export** alone. ADR-0261 §10 asks a lane that finds the tree
#: disagrees to record the correction here: it does not — the reading holds at 386de825
#: — **but the stale ADR-0251-era sentence elsewhere in this file, saying ``GoalAttempt``
#: "is what the promoted surface's attempt-facing methods return", is still not true.**
#: :class:`~ai_assistant.core.types.DriveWithheld` is minted, and reaches a frame only
#: **inside** ``TurnOutcome``'s new member, so it rides this bump rather than adding to
#: it. No new class of content crosses: both enumeration values are ``StrEnum`` members
#: spelled by lower-cased member name, and ``effect_in_flight`` is a ``bool``.
#:
#: **No integer is fixed in the ADR** (§10): *"the figure is the tree's"*. This lane
#: branched at 47 and was written **48**; ADR-0267's Q1 landed 48 first, so it re-bumped
#: to **49** — that entry's own instruction one paragraph above, *"a lane that lands
#: after this one re-bumps rather than reusing the figure"*, and the reason §10 refuses
#: to write an integer into an ADR at all. ADR-0259's L1 also moves it and re-bumps in
#: its turn.
#:
#: **Two stored-record versions do move, and neither is a second wire ground.**
#: ``PlanExport.schema_version`` moves 14 → **15**, because the document carries
#: ``tuple[GoalAttempt, ...]`` and may now hold an ``outcome`` an earlier reader's closed
#: enumeration refuses — ADR-0039 §10's mechanism applied for the first time to a
#: **value** rather than to a shape. The plan store's ``_SCHEMA_VERSION`` moves 6 → **7**
#: with ADR-0261 §10's migration — the ``meta`` row and the one-time repair of the legacy
#: attempt states no later act can reach — on ADR-0049 §1's loud refusal read in the
#: **downgrade** direction. **Both figures are one above what Q1 left**, for the reason
#: the version above gives: a lane landing second re-bumps rather than reusing, and a
#: version-5 file now passes through Q1's quotes migration *and* this one to reach 7.
#: Neither crosses a frame and neither is emitted by a peer.
#: The parked-read store's stays at **3**, the authorization store's at **1**, and
#: ``ConversationExport.schema_version`` at **2**. ``core.config.Settings`` gains
#: nothing: **no figure of this decision is configurable** (§10).
#:
#: **Nothing else under** ``wire/`` **changes** (§10): the connect exchange gains no
#: member, no existing frame's encoding changes, no :class:`FrameKind` or codec entry is
#: registered, the promoted method set does not move, no gateway route is added, and the
#: error mapping gains the one class ADR-0261 §7 declares and nothing else. Retention,
#: deletion and export are untouched, and no new durable record is minted.
#:
#: **50 since ADR-0259 §9**, and the ground is stated rather than weighed: *"``
#: PROTOCOL_VERSION`` is moved once, by L1"*. **Three grounds, one bump, and there is
#: no fourth.**
#:
#: **The first.** :class:`~ai_assistant.core.types.Disposition` gains
#: ``EFFECT_ALREADY_CLAIMED`` and ``EFFECT_UNSCOPED``. That enum is a ``StrEnum`` a
#: client reads off :class:`~ai_assistant.core.types.StepOutcome` inside a
#: :class:`~ai_assistant.core.types.TurnOutcome`, so a hub at 49 emits
#: ``"effect_already_claimed"`` and a client at 49 fails it against its own closed
#: enumeration — ADR-0084 §4's additive-on-the-wire rule met by the version moving, the
#: same shape the entry at 6 took for ``GrantScope``'s ``NOTIFY``.
#:
#: **The second.** :class:`~ai_assistant.core.types.TurnOutcome` gains
#: ``satisfied_from_earlier``, defaulted ``None`` and emitted by ``model_dump()`` on
#: **every** outcome that crosses, which a client at 49 fails with ``extra_forbidden``
#: — the entry at 8's own reading, stated over one more member.
#:
#: **The third.** :class:`~ai_assistant.core.types.StepExecution` gains
#: ``satisfied_by_execution`` and ``satisfied_by_step``, likewise defaulted and likewise
#: emitted on every step of every :class:`~ai_assistant.core.types.ExecutionState` a
#: ``StepOutcome`` carries.
#:
#: **What earns no ground of its own, said rather than left to inference.**
#: :class:`~ai_assistant.core.types.ExchangeDisposition` gains two members and
#: :class:`~ai_assistant.core.types.StepTransition` gains three fields, but neither
#: crosses a frame: the first rides on :class:`~ai_assistant.core.types.EpisodicMemory`,
#: which the engine surface does not return, and the second is ``PlanStore``'s write
#: command, which no wire operation takes. :class:`~ai_assistant.core.types.EffectKey`,
#: :class:`~ai_assistant.core.types.EffectClaim`,
#: :class:`~ai_assistant.core.types.EffectOutcome` and
#: :class:`~ai_assistant.core.types.EffectRecord` are minted and reach a frame nowhere
#: at all — ``claim_effect`` is a ``PlanStore`` member and ``effects`` rides only in the
#: export document.
#:
#: **No integer is fixed in the ADR** (§9). It is whatever the tree holds when this lane
#: lands plus one: this lane branched at 47 and was written **48**; ADR-0267 §11's Q1
#: landed 48 first, so it re-bumped to **49**; and ADR-0261 §10's L1 then landed 49, so
#: it re-bumped again to **50**. That is both of those entries' own instruction — *"a
#: lane that lands after this one re-bumps rather than reusing it"* — and the reason §9
#: refuses to write an integer into an ADR at all.
#:
#: **One stored-record version moves and one migration is owed** (§9).
#: ``PlanExport.schema_version`` moves **15 → 16**, because the document gains
#: ``effects`` and every step it carries gains the two satisfaction marks; and the plan
#: store's schema moves **7 → 8** for the ``goal_effects`` table, whose migration
#: **creates it empty** — "no lane reconstructs a row for an execution that predates
#: the migration". The goal-authorization store's stays at **1**, the parked-read store's at
#: **3** and ``ConversationExport.schema_version`` at **2**. The captured episode is
#: untouched as a *record*: ``ExchangeDisposition``'s two members are additive on a
#: model that sets no ``extra="forbid"``, so every row already in a store deserialises
#: and no migration, backfill, column or index is owed for them. And
#: ``core.config.Settings`` gains nothing at all.
#:
#: **Nothing else under** ``wire/`` **changes**: the connect exchange gains no member, no
#: existing frame's encoding changes, no :class:`FrameKind` is added, no codec entry is
#: registered, and the error mapping is untouched — this lane mints no error class.
#: **51 since ADR-0262 §8**, and the ground is stated rather than weighed: *"``
#: PROTOCOL_VERSION`` therefore moves by exactly one, in the lane that lands the ``core``
#: change, with ``wire/envelope.py``'s log entry naming this ADR"*. **Two grounds, one
#: bump, and there is no third.**
#:
#: **The first, and it is ADR-0124 §9's second limb read at the promoted surface.**
#: :class:`~ai_assistant.core.types.TurnOutcome` gains ``attempt_report``, defaulted
#: ``None`` and — because ``wire/codec.py`` renders a model by ``model_dump()`` and that
#: model sets ``extra="forbid"`` — emitted on **every** outcome that crosses, which a
#: client at 50 fails with ``extra_forbidden``. That is the entry at 8's own reading and
#: the entry at 50's second ground, stated over one more member.
#:
#: **The second.** :class:`~ai_assistant.core.types.ToolDefinition` gains
#: ``postconditions``, and it crosses because ``ActionRequest.tool`` and
#: ``PermissionDecision.tool`` embed the **whole** definition by value — ADR-0021 §1's
#: *"There is no name left to rebind"* — so the new tuple rides every decision a promoted
#: method returns, and ``ToolDefinition`` sets ``extra="forbid"`` too. The member inside
#: it, :class:`~ai_assistant.core.types.StepVerification`, is a shape that already
#: crosses on a :class:`~ai_assistant.core.types.PlanStep`, so **no new class of content
#: crosses any seam** (ADR-0262 §8): the same kind, key and literal, inside a record the
#: audit trail already keeps whole.
#:
#: **What earns no ground of its own, said rather than left to inference.**
#: :class:`~ai_assistant.core.types.AttemptReport` is minted and reaches a frame only
#: **inside** ``TurnOutcome``'s new member, so it rides the first ground rather than
#: adding to it. :class:`~ai_assistant.core.types.AttemptTransition` gains
#: ``execution_versions``, and it crosses nowhere at all: that model is ``PlanStore``'s
#: write command, ``PlanStore`` is not promoted (ADR-0255 §11), and no wire operation
#: takes one. **No enumeration gains a member** — not ``AttemptOutcome``, not
#: ``GoalStatus``, not ``AttemptState``, not ``AttemptPhase``, not ``VerificationKind``
#: — so no peer emits a value another's closed enumeration refuses, and ``core/errors.py``
#: gains no class.
#:
#: **No integer is fixed in the ADR** (§8): *"No integer is fixed here"*, the figure
#: being whatever the tree holds when this lane lands plus one. As a dated observation
#: ADR-0262 §8 read **44**; this lane branched at 50 and is written **51**. A lane that
#: lands after this one re-bumps rather than reusing the figure.
#:
#: **No stored-record version moves with this lane and no migration is owed here**
#: (ADR-0262 §8). The audit trail's ``_SCHEMA_VERSION`` moves for ``postconditions``,
#: but it moved in **LA**, the lane before this one, so that ``ToolDefinition`` is a
#: stored shape is answered there and not by this bump. The plan store's
#: ``_SCHEMA_VERSION`` and ``PlanExport.schema_version`` **do not move**: no shape that
#: store persists changes, ``AttemptTransition`` being a command rather than a stored
#: record (ADR-0249 §12), and ``AttemptReport`` is carried by no stored record and by no
#: export, riding ``TurnOutcome`` alone. The parked-read store's marker, the
#: authorization store's and ``ConversationExport.schema_version`` are untouched, and
#: ``core.config.Settings`` gains nothing.
#:
#: **Nothing else under** ``wire/`` **changes** (ADR-0262 §8): the connect exchange gains
#: no member, no existing frame's encoding changes, no :class:`FrameKind` or codec entry
#: is registered, the promoted method set does not move, no gateway route is added, and
#: the error mapping gains nothing. **No compatibility shim, negotiation or lenient
#: decode is added** — ADR-0084 §3's exact-match handshake is the mechanism.
#: **52 since ADR-0271 §8**, and the ground is stated rather than weighed: *"``
#: PermissionRuling`` and ``ToolDefinition`` each cross the wire inside a
#: ``PermissionDecision`` a client decodes, so P1 widens a decoded shape and **owes the
#: bump and its ``wire/envelope.py`` log entry in the same change**"*. **Two grounds, one
#: bump, and there is no third.**
#:
#: **The first.** :class:`~ai_assistant.core.types.PermissionRuling` gains
#: ``proved_quote``, defaulted ``None`` and — because ``wire/codec.py`` renders a model
#: by ``model_dump()`` and that model sets ``extra="forbid"`` — emitted on **every**
#: ruling that crosses, which a client at 51 fails with ``extra_forbidden``. It crosses
#: because :class:`~ai_assistant.core.types.PermissionDecision` embeds the ruling whole
#: — ``from_request`` transcribing it, ADR-0271 §1 — and three promoted methods return
#: decisions: ``recent_decisions``, ``grantable_decisions`` and ``export_decisions``.
#: That is the entry at 8's own reading, stated over one more member.
#:
#: **The second.** :class:`~ai_assistant.core.types.ToolDefinition` gains
#: ``charged_output``, and it crosses on the entry at 51's own ground for
#: ``postconditions``: ``ActionRequest.tool`` and ``PermissionDecision.tool`` embed the
#: **whole** definition by value — ADR-0021 §1's *"There is no name left to rebind"* —
#: so the new member rides every decision a promoted method returns, and
#: ``ToolDefinition`` sets ``extra="forbid"`` too.
#:
#: **What earns no ground of its own, said rather than left to inference.**
#: :class:`~ai_assistant.core.types.ChargedOutput` is minted and reaches a frame only
#: **inside** the declaration's new member, so it rides the second ground rather than
#: adding to it, and its two encoded keys are exactly
#: :class:`~ai_assistant.core.types.QuotedOutput`'s, which has crossed on that same
#: declaration since 48. :class:`~ai_assistant.core.types.ActionQuote` reaches a frame
#: **for the first time** here, whole, and it likewise rides the **first** ground rather
#: than adding a third: it crossed nowhere before, ``AuthorizationProjection.quote``
#: carrying a three-field :class:`~ai_assistant.core.types.QuoteView` rather than a quote
#: and ``Authorization`` crossing whole in no frame (the entry at 48's own reading). So
#: unlike the entry at 51 this bump **does** put a new class of content on a seam, which
#: is said rather than assumed away — its inner
#: :class:`~ai_assistant.core.types.StepOutputRef` is not new, already crossing on a
#: ``PlanStep``, and nothing resolves the reference at either end (ADR-0267 §1).
#: **No enumeration gains a member** — ``PermissionOutcome``, ``RiskLevel``,
#: ``Reversibility``, ``Idempotency`` and ``VerificationKind`` are untouched — so no peer
#: emits a value another's closed enumeration refuses, and ``core/errors.py`` gains no
#: class. **``PermissionDecision`` itself gains no field** (ADR-0271 §1): both members
#: ride records it already embeds.
#:
#: **No integer is fixed in the ADR** (§8): *"The integer is chosen at P1's own base
#: against the bumps other lanes of this batch land, and a number written into this
#: document would be a claim about an order nobody controls."* This lane branched at 51
#: and is written **52**. A lane that lands after this one re-bumps rather than reusing
#: the figure.
#:
#: **No stored-record version moves with this lane and no migration is owed here**
#: (ADR-0271 §8). Both widened shapes **are** stored shapes — a ``PermissionDecision``
#: carrying either is written into the audit trail's JSON record, ``SqliteAuditTrail``'s
#: — but that store's ``_SCHEMA_VERSION`` moved in **P0**, the ``permissions`` lane
#: before this one, so that it is a stored shape is answered there and not by this bump;
#: *"P1 carries no part of it."* ``PlanExport.schema_version`` and the plan store's
#: ``_SCHEMA_VERSION`` **do not move**: neither the export nor any shape that store
#: persists carries a
#: ``ToolDefinition``, a ``PermissionRuling`` or a ``PermissionDecision`` at any depth —
#: ``Goal`` is not touched by this lane at all. The parked-read store's marker stays at
#: **3**, the goal-authorization store's at **1** and ``ConversationExport.
#: schema_version`` at **2**, and ``core.config.Settings`` gains nothing: ADR-0271 §8
#: says so in as many words — *"``core/config.py`` gains nothing"*.
#:
#: **Nothing else under** ``wire/`` **changes** (ADR-0271 §8): the connect exchange gains
#: no member, no existing frame's encoding changes, no :class:`FrameKind` or codec entry
#: is registered, the promoted method set does not move, no gateway route is added, and
#: the error mapping gains nothing — this lane mints no error class. **No compatibility
#: shim, optional-member negotiation, per-member capability flag or lenient decode is
#: added** — ADR-0084 §3's exact-match handshake is the mechanism, *"whose refusal naming
#: both versions is the intended outcome"*. **And no decision record is rewritten,
#: back-filled or re-decided**: a stored ``PermissionDecision`` decodes with
#: ``proved_quote`` absent and a stored ``ToolDefinition`` with ``charged_output`` absent,
#: each defaulting to ``None``.
#: ADR-0274 §9: channel inputs, wrapped streaming terminals, and event errors.
#: 54: ADR-0275 adds the wire-carried EpisodicMemory.processing_record shape.
#: 55: ADR-0275 adds ConversationTurn.model_eligible and export version 3.
#: 56: ADR-0275 adds owner episode inspection methods.
#: 57: ADR-0275 adds the required channel activation capture receipt.
#: 58: ADR-0276 adds the understanding fields to the wire-carried EpisodeProcessingRecord.
#: 59: ADR-0276 moves EpisodeProcessingRecord to schema_version 2 with its exactly-one rule.
#: 60: ADR-0280 adds the stage record fields to the wire-carried EpisodeProcessingRecord.
#: 61: ADR-0280 moves EpisodeProcessingRecord to schema_version 3 with its stage-record rule.
#: 62: ADR-0281 adds the recall result, the recall stage and rule, and the memory referent.
#: 63: ADR-0281 moves EpisodeProcessingRecord to schema_version 4 with its no-recall-on-resume rule.
#: 64: ADR-0282 adds the windows stage and its rule to the wire-carried stage record.
#: 65: ADR-0283 makes the wire-carried TranscriptEntry.ordinal optional (None admitted).
#: 66: ADR-0283 §3:4 adds ``ActivationLinks.parks`` to the wire-carried EpisodeProcessingRecord.
#: 67: ADR-0283 §9 removes ``TranscriptEntry.ordinal`` from the wire-carried transcript entry.
#: 68: ADR-0284 §11 lane 1 adds ``RecordedChannelTrigger.origin``, ``StageEntry``'s verdict
#:     fields and ``ControllerRule.park_answered`` to the wire-carried EpisodeProcessingRecord.
#: 69: ADR-0284 §11 lane 6 moves EpisodeProcessingRecord to schema_version 5: it drops
#:     ``response_kind`` and ``model_eligible``, renames ``reply_degraded`` and
#:     ``spoken_degraded`` to ``response_degraded`` and ``output_degraded``, requires
#:     ``RecordedChannelTrigger.origin`` and drops its ``conversation``, and requires a
#:     resume's stages; ``EpisodicMemory.disposition`` and ``EpisodeSummary.response_kind``
#:     are removed, and ``EpisodeResponseKind`` with them.
#: 70: ADR-0285 §2 removes ``AssistantEngine.observe`` from the promoted method set, and
#:     ``ObservationReport`` and ``ObservedProposal`` with it.
#: 71: ADR-0286 §15 lane 1 makes ``EpisodeProcessingRecord.status``, ``reason`` and
#:     ``ended_at`` optional (an open record), and adds ``hub_stopped`` to
#:     ``ProcessingReason`` and to ``ControllerRule``, on the wire-carried record.
#: 72: ADR-0286 §15 lane 2 advances ``EpisodeProcessingRecord.schema_version`` to
#:     ``Literal[6]`` (§13:1), on the wire-carried record.
#: 73: ADR-0287 §3 removes the seven transcript-archive members from the promoted
#:     ``AssistantEngine`` method set: ``transcript_search``, ``transcript_conversation``,
#:     ``transcript_entry``, ``transcript_entries``, ``forget_transcript_entry``,
#:     ``forget_transcript_conversation`` and ``transcript_archive_size``.
#: 74: ADR-0289 §4 adds the nine story members to the promoted ``AssistantEngine``
#:     method set — ``create_story``, ``link_story``, ``unlink_story``,
#:     ``merge_stories``, ``split_story``, ``story``, ``story_log``, ``stories`` and
#:     ``activation_stories`` — and the story types they carry.
#: 75: ADR-0294 §4 makes ``AssistantEngine.grant`` refuse a scope naming ``INGEST``,
#:     which a hub at 74 accepted (ADR-0124 §9:2's test, in the refusing direction).
#: 76: ADR-0293 §11 adds the conversation's chat space to the promoted
#:     ``AssistantEngine`` method set — ``start_conversation``, ``my_devices``,
#:     ``set_my_devices``, ``set_conversation_devices``, ``write_message``,
#:     ``delete_message``, ``delete_conversation``, ``transcript`` and
#:     ``chat_changes`` — and the chat types they carry; ``conversation``'s digest
#:     gains the current state and the conversation's devices, and
#:     ``forget_conversation`` becomes memory-only.
#: 77: ADR-0297 §6:3 adds ``stop_activation`` to the promoted ``AssistantEngine`` method
#:     set, answering ``ActivationStop``; adds ``ActivationStoppedError`` to the error
#:     mapping and ``TurnOutcome.stopped``; and adds ``stopped`` to ``ControllerRule`` and
#:     to ``ProcessingReason`` on the wire-carried episode record.
#: 78: ADR-0298 §1:4 adds the ``request`` frame's ``acting_for`` member, which a peer at
#:     77 refuses as a member no protocol version declares, and §6:3 adds
#:     ``DeviceRefusedError`` to the error mapping, with its ``reason`` among the details.
#: 79: ADR-0293 §11 removes ``converse_streaming``, ``learn`` and ``receive_streaming``
#:     from the promoted ``AssistantEngine`` method set, and ``LearnOutcome``,
#:     ``IngestSummary``, ``LearnDecision``, ``QueuedQuestion`` and ``QueueOutcome``
#:     with them; ``receive`` refuses the text conversational combination, which a hub
#:     at 78 accepted, and its ``reply`` is declared ``SpokenReply | None``.
#: 80: ADR-0298 §7 adds the change stream, ``follow_chat``, to the promoted
#:     ``AssistantEngine`` method set — its chunk ``ChatStreamChunk``, its end
#:     ``ChatStreamEnd`` and the types they carry — with the heartbeat interval and
#:     the dead-peer timeout below, which both ends read.
#: 81: ADR-0300 §3:15 adds ``understanding``, ``planning`` and ``matters_pass`` to
#:     ``StoryActor``, which the engine's story view and story log carry, so a client
#:     at 80 would refuse a line a hub at 81 writes (§12:2, ADR-0124 §9:2). The page's
#:     own types reach no engine method yet; the lane adding the story commands moves
#:     the version again (§8:3).
#: 82: ADR-0300 §12:1 adds ``story_links`` to ``ActivationUnderstanding``, and
#:     ``story_links`` to ``ControllerStage`` and ``story_links_unrecorded`` to
#:     ``ControllerRule``, on the wire-carried ``EpisodicMemory.processing_record``,
#:     which a peer at 81 refuses as unknown (ADR-0280 §7:4). The field defaults to
#:     empty, so a record written before it validates unchanged: no ``schema_version``
#:     moves and the episode-record format marker does not advance.
#: 83: ADR-0300 §12:1 adds ``stories`` to ``RecalledItem`` (§7:2), on the wire-carried
#:     ``EpisodicMemory.processing_record``'s recall result, which a peer at 82 refuses
#:     as unknown (ADR-0280 §7:4). The field defaults to empty, so a record written
#:     before it validates unchanged: no ``schema_version`` moves and the
#:     episode-record format marker does not advance.
#: 84: ADR-0300 §8:3 adds the four story commands to the promoted ``AssistantEngine``
#:     method set — ``story_page``, ``story_standing``, ``add_story_note`` and
#:     ``move_story_members`` — and the page's types and ``StoryStanding`` with the
#:     types they carry, which first reach an engine method here (§12:2).
#: 85: ADR-0302 §8:1 adds ``decided`` to ``StoryChange`` and the flag and outcome it
#:     carries to ``StoryLogLine`` (``StoryFlagName`` and ``StoryDecision``), which the
#:     engine's story log carries; ``unknown_flag`` and ``already_decided`` to
#:     ``StoryRefusalReason`` and ``flag`` to ``StoryRefusal``, which the engine's story
#:     writes carry; and ``not_held`` to ``StoryPageRefusalReason`` and ``activation`` to
#:     ``StoryPageRefusal``, which the story commands carry. A peer at 84 would refuse a
#:     ``decided`` line or a new refusal (ADR-0300 §12:2, ADR-0124 §9:2).
#: 86: ADR-0303 §11:1 changes the story page's types the engine's story methods carry:
#:     ``StoryNote`` records ``written_during`` in place of ``rests_on``;
#:     ``StoryPageLine`` carries its text alone, without ``cites`` and ``outside``;
#:     ``StoryPageView`` carries the page's lines and its mark or that it was withheld,
#:     and the story's notes newest first with whether each is pending
#:     (``StoryPageViewNote``) and how many lie beyond, in place of ``pending_notes``,
#:     ``pending_episodes``, ``withheld_lines`` and ``withheld_notes``; and
#:     ``StoryDecision`` gains ``not_applied``, which the engine's story log carries
#:     through ``StoryLogLine``. A peer at 85 would refuse each (ADR-0124 §9:2).
#: 87: ADR-0303 §11:2 gives ``AssistantEngine.split_story`` and ``move_story_members``
#:     the keyword ``notes``, the notes that go (§10:1), which the request carries;
#:     a hub at 86 refuses the argument as one its signature does not declare.
#: 88: ADR-0304 §2 renames a story's page its summary: the command ``story_page``
#:     becomes ``story_summary``; the types the story commands carry become
#:     ``StorySummaryView``, ``StorySummaryViewNote``, ``StorySummaryLine``,
#:     ``StorySummaryRefusal`` and ``StorySummaryRefusalReason``, whose
#:     ``page_moved_on`` becomes ``summary_moved_on``. A peer at 87 calls a command a
#:     hub at 88 does not route (ADR-0124 §9).
#: 89: ADR-0304 §8 gives ``UnderstandingReferent.kind`` the member ``story``, inside the
#:     understanding ``EpisodicMemory.processing_record`` carries; a peer at 88 would
#:     refuse a record carrying a ``story`` referent (ADR-0280 §7:4).
#: 90: ADR-0304 §9 lets a move carry notes alone: ``StoryRefusalReason`` gains
#:     ``no_notes``, which the engine's story writes carry; ``StoryChange`` gains
#:     ``note_moved_out`` and ``note_moved_in`` and ``StoryLogLine`` gains ``note``,
#:     which the engine's story log carries; and ``move_story_members`` takes its
#:     members defaulting to none. A peer at 89 would refuse each new member and the
#:     field (§9:10, ADR-0124 §9:2).
#: 91: ADR-0306 §6:6 gives ``ToolDefinition`` five required fields — ``effect``,
#:     ``leaves_hub``, ``result``, ``outcome_can_be_unknown`` and ``safe_to_repeat`` —
#:     and ``PermissionDecision`` the field ``effect``, both carried inside every
#:     ``PermissionDecision`` the engine's decision reads return. A peer at 90 refuses
#:     the new fields as extra, and a declaration without them does not validate here
#:     (ADR-0124 §9:2).
#: 92: ADR-0307 §10:3 gives the wire-carried ``EpisodicMemory.processing_record`` the
#:     fields ``rounds`` (``PlanningRound``, carrying ``ProposedCall``) and ``labels``
#:     (``PlanningLabel``, ``LabelKind``), and moves its ``schema_version`` to
#:     ``Literal[7]``: a peer at 91 refuses the fields as extra and the version as
#:     unknown, and a version-6 record does not validate here (ADR-0124 §9:2).
#: 93: ADR-0308 §7:2 gives the wire-carried ``EpisodicMemory.processing_record`` the
#:     field ``digests`` (``ActivationDigest``, carrying ``DigestOutcome`` and
#:     ``EvidenceItem``), and moves its ``schema_version`` to ``Literal[8]``: a peer at
#:     92 refuses the field as extra and the version as unknown, and a version-7 record
#:     does not validate here (ADR-0124 §9:2).
#: 94: ADR-0309 §3:2 and ADR-0307 §10 give ``ControllerStage`` the members
#:     ``planning``, ``authorizing``, ``acting`` and ``digesting``, and
#:     ``ControllerRule`` ``first_round_due``, ``round_unauthorized``,
#:     ``round_authorized``, ``round_limit_reached`` and ``round_due``, each carried in
#:     the ``StageEntry`` records of the wire-carried
#:     ``EpisodicMemory.processing_record``: a peer at 93 refuses each new member
#:     (ADR-0124 §9:2).
#: 95: ADR-0308 §7:2 gives the wire-carried ``EpisodicMemory.processing_record`` the
#:     field ``recall_second_run`` (an ``ActivationRecall``) and moves its
#:     ``schema_version`` to ``Literal[9]``; ``RecallCue`` gains ``understood_meaning``
#:     and ``understood_phrase``, and ``ControllerRule`` ``understood_not_recalled``,
#:     each carried in that record. A peer at 94 refuses the field as extra, the version
#:     as unknown and each new member, and a version-8 record does not validate here
#:     (ADR-0124 §9:2).
#: 96: ADR-0308 §4:5 and ADR-0309 §3's row 7 give ``ControllerRule`` the member
#:     ``recall_undigested``, carried in the ``StageEntry`` records of the wire-carried
#:     ``EpisodicMemory.processing_record``: a peer at 95 refuses the new member
#:     (ADR-0124 §9:2).
#: 97: ADR-0307 §5:4 refuses whole a split or a move whose actor is ``planning`` and
#:     that names a note the story moved from does not hold: ``StoryRefusalReason``
#:     gains ``note_not_held``, which the engine's story writes carry. A peer at 96
#:     refuses the new member (ADR-0124 §9:2).
#: 98: ADR-0313 §4:4 takes ``summary`` off ``InformationalEventResult`` and gives it
#:     ``ended``, an ``ActivationEnding``, which ``receive``'s ``ChannelResult`` carries
#:     for an event: a peer at 97 refuses ``ended`` as extra and requires ``summary``,
#:     and a result carrying ``summary`` does not validate here (§6:4, ADR-0124 §9:2).
#: 99: ADR-0315 §5 takes ``another_round`` off ``PlanningRound``, carried in the
#:     wire-carried ``EpisodicMemory.processing_record``, and moves that record's
#:     ``schema_version`` to ``Literal[10]``: a peer at 98 refuses the version as
#:     unknown, and a version-9 record, whose rounds carry the mark, does not validate
#:     here (ADR-0124 §9:2).
#: 100: ADR-0313 §3:1 removes ``converse_spoken`` from the promoted ``AssistantEngine``
#:     method set, ``SpokenTurn`` with it, and ``TranscriptionFailedError``, which only
#:     that member declared, from the error mapping; §4:2 takes ``conversation`` off
#:     ``ChannelInput``, and ``ConversationInputOptions`` with it; §4:6 takes
#:     ``SpokenChannelResult`` out of the ``ChannelResult`` a ``receive`` returns; and
#:     §4:1 has ``receive`` refuse the spoken conversational combination, which a hub
#:     at 99 accepted. A peer at 99 calls a method a hub at 100 does not route and
#:     sends a member it refuses as extra (§6:4, ADR-0124 §9:2).
#: 101: ADR-0309 §5:1 removes ``converse``, ``resume``, ``cancel_read`` and
#:     ``pending_confirmations`` from the promoted ``AssistantEngine`` method set, and
#:     ADR-0313 §4:6 takes ``TextChannelResult`` out of the ``ChannelResult`` a
#:     ``receive`` returns, which is ``InformationalEventResult`` alone. A peer at 100
#:     calls four methods a hub at 101 does not route (ADR-0313 §6:4, ADR-0124 §9:2).
#: 102: ADR-0309 §5:1 removes ``goals``, ``withdraw_clarification``, ``abandon_goal``,
#:     ``standing_authorizations``, ``revoke_authorization``, ``answer``,
#:     ``questions``, ``interrupted_questions`` and ``forget_question`` from the
#:     promoted ``AssistantEngine`` method set, and ADR-0313 §5:1 removes
#:     ``grantable_decisions`` and ``establish_recipient_grant``. A peer at 101 calls
#:     eleven methods a hub at 102 does not route (ADR-0313 §6:4, ADR-0124 §9:2).
#: 103: ADR-0313 §4:5 and §7 remove ``ChannelProcessingError`` and
#:     ``ChannelProcessingTimeoutError`` with the event-summary stage, and ADR-0309 §5
#:     removes ``UnknownContinuationError`` with ``resume``, which alone raised it. The
#:     wire rebuilds an error by its name in ``core.errors``, so a hub at 102 may send
#:     an error frame naming a class a client at 103 no longer has and refuses as a
#:     protocol fault (ADR-0313 §6:4, ADR-0124 §9:2).
#: 104: ADR-0318 §7:3 takes the old path's vocabulary off what the surface carries, in
#:     one advance, on these grounds: the wire-carried ``EpisodicMemory.processing_record``
#:     loses ``links`` (``ActivationLinks``, ``ParkedBinding``) and
#:     ``response_degraded``, its ``trigger`` is a ``RecordedChannelTrigger`` alone
#:     (``RecordedResumeTrigger`` leaves), and its ``schema_version`` moves to
#:     ``Literal[11]`` (§4, §5:3, §7:1); its ``StageEntry`` records lose
#:     ``step_disposition`` and ``route_outcome``, and ``ControllerStage`` and
#:     ``ControllerRule`` the old path's members (ADR-0309 §3:6-§3:7);
#:     ``ProcessingStatus`` loses ``waiting``, ``ProcessingReason`` ``confirmation``,
#:     ``clarification``, ``disambiguation`` and ``composition_failed``, and
#:     ``UnderstandingOmission`` ``routed`` and ``no_input``, carried by that record,
#:     by ``episodes``' status filter and ``EpisodeSummary.status``, and by ``story``
#:     (§5:1, §5:4); ``PermissionDecision`` loses ``step_id`` and ``execution_id``,
#:     carried by ``recent_decisions`` and ``export_decisions`` (§6:1); and
#:     ``GrantScope`` loses ``facet``, carried by the grant and read members (§6:2). A
#:     peer at 103 refuses the version as unknown, and sends members and fields a hub at
#:     104 refuses (ADR-0124 §9:2).
#: 105: ADR-0313 §6:4 advances the version once for the cutover's stores-and-types
#:     lane (§3:3, §5:4), on these grounds: ``PermissionDecision`` loses
#:     ``intended_action`` and its ``PermissionRuling`` loses ``authorised_goal`` and
#:     ``proved_quote``, carried by ``recent_decisions`` and ``export_decisions``;
#:     ``ToolDefinition`` loses ``bounded_arguments``, ``quoted_output``,
#:     ``charged_output`` and ``postconditions``, with ``BoundedArgument``,
#:     ``QuotedOutput`` and ``ChargedOutput``, carried inside those decisions and inside
#:     the ``RecipientGrant`` that ``standing_recipient_grants`` and
#:     ``recent_recipient_grants`` return; and ``NotificationCandidate`` loses
#:     ``goal_id``, carried by ``notifications`` and ``next_notification`` (§5:4). The
#:     spoken delivery report's ``SpokenDeliveryReport``, ``SpokenDelivery`` and
#:     ``SpokenDeliveryState`` leave ``core`` (§3:3); no member has carried them since
#:     ``converse_spoken`` left at 100. And ``UngrantableActError``,
#:     ``RoutingTrailError``, ``DeferralStoreError``, ``DeferralIdConflictError``,
#:     ``ContextError``, ``AuthorizationError``, ``InvalidAuthorizationError``,
#:     ``ClaimRefused``, ``StaleExecutionError``, ``ActiveExecutionError``,
#:     ``IllegalTransitionError`` and ``RetriesExhaustedError`` leave ``core.errors``
#:     with the old path (ADR-0309 §5); the wire rebuilds an error by its name there.
#:     A peer at 104 sends fields a hub at 105 refuses, and may name an error class a
#:     peer at 105 no longer has (ADR-0124 §9:2).
#: 106: ADR-0321 §9:2 advances the version once for the yes path's contracts, on these
#:     grounds: the wire-carried ``EpisodicMemory.processing_record`` gains
#:     ``PlanningRound.asked`` (``AskedCall``), ``ActivationUnderstanding.answers``
#:     (``AnsweredQuestion``) and ``LabelKind``'s ``approved_action`` member on its
#:     ``labels``; and ``PermissionDecision`` gains ``approval`` (``Approval``) and
#:     ``approved_part`` (``QuestionPart``), carried by ``recent_decisions`` and
#:     ``export_decisions``. A peer at 105 refuses each new field as extra and the new
#:     member as unknown (ADR-0124 §9:2).
#: 107: ADR-0321 §9:2 advances the version once for recipient grants and destination
#:     trust retiring (§7:1, §7:2), on these grounds: ``standing_recipient_grants``,
#:     ``recent_recipient_grants``, ``revoke_recipient_grant``,
#:     ``establish_destination_trust``, ``standing_destination_trust`` and
#:     ``revoke_destination_trust`` leave the promoted ``AssistantEngine`` method set,
#:     with ``RecipientGrant`` and ``DestinationTrustRecord``, which only they carried;
#:     and ``RecipientGrantError``, ``InvalidRecipientGrantError``,
#:     ``RecipientGrantCeilingError``, ``DuplicateRecipientGrantError``,
#:     ``InvalidDestinationTrustError``, ``DuplicateDestinationTrustError`` and
#:     ``UntrustableDestinationError`` leave ``core.errors``; the wire rebuilds an error
#:     by its name there. A peer at 106 calls six methods a hub at 107 does not route,
#:     and may name an error class a peer at 107 no longer has (ADR-0124 §9:2).
#: 108: ADR-0322 §6:2 advances the version once for several questions per reply, on
#:     this ground: the wire-carried ``EpisodicMemory.processing_record`` holds
#:     ``ActivationUnderstanding.answers``, which becomes a sequence of
#:     ``AnsweredQuestion`` in place of one. ``ProjectedRound.asked`` is not a ground:
#:     the projection is never stored and crosses no wire. A peer at 107 refuses the
#:     sequence where it reads one pointer, and a hub at 108 refuses one pointer where
#:     it reads a sequence (ADR-0124 §9:2).
#: 109: ADR-0323 §15:2 advances the version once for the Telegram line, on these
#:     grounds: ``ApprovalGiver`` gains ``user_through_telegram`` (§4:9), carried on
#:     ``PermissionDecision.approval`` by ``recent_decisions`` and
#:     ``export_decisions``; and the wire-carried ``EpisodicMemory.processing_record``
#:     holds ``RecordedChannelTrigger.messages`` (``RecordedInputMessage``,
#:     ``ClaimedAuthor``), each message an input took in, dated, with a forward's
#:     original sender (§4:10, §5:4). A peer at 108 refuses the new field as extra and
#:     the new member as unknown (ADR-0124 §9:2).
#: 110: ADR-0328 §15:8 advances the version once for the memory record, on these
#:     grounds: ``Belief`` and ``BeliefSummary``, carried by ``belief`` and ``beliefs``,
#:     lose ``kind``, ``confidence``, ``last_updated``, the citation counts,
#:     ``evidence_elided`` and ``attestation``, and gain the standing, the status and
#:     the values ADR-0328 §7 computes, with ``Belief.supports`` (``SupportView``) in
#:     place of ``Belief.evidence``; ``beliefs`` loses its ``kinds`` argument
#:     (§11:2); ``MemoryKind`` loses ``preference`` and ``procedural`` and gains
#:     ``memory``; and ``ActivationRecall``'s items on the wire-carried
#:     ``EpisodicMemory.processing_record`` name the ``memory`` kind (§2:5). A peer at
#:     109 refuses the new fields as extra and the new member as unknown (ADR-0124
#:     §9:2).
#: 111: ADR-0329 §9:7 advances the version once for the observer's inference, on this
#:     ground: ``SupportOrigin`` gains ``observer_inference`` and ``SupportView.part``
#:     the part of that name, carried on ``Belief.supports`` by ``belief``. A peer at 110
#:     refuses the new member as unknown (ADR-0124 §9:2). ``MemoryWriterName`` gains
#:     ``observer`` and ``MemoryUpdateProposal`` ``retiring``, neither carried by the
#:     wire, and the method set does not move.
#: 112: ADR-0329 §18:2 advances the version once for the panel's read of the pending
#:     candidates, on these grounds: the promoted method set gains
#:     ``pending_candidates``, and the wire carries ``PendingCandidate``, which it
#:     returns. A hub at 111 does not route the method a peer at 112 calls
#:     (ADR-0124 §9:2).
#: 113: ADR-0325 §5:4 advances the version once for the keyless connection, on this
#:     ground: the promoted method set gains ``connect_keyless_account``. No type in
#:     ``core`` changes (§5:3). A hub at 112 does not route the method a peer at 113
#:     calls (ADR-0124 §9:2).
#: 114: ADR-0332 §7:7 advances the version once for step 1 of joining and the start
#:     wait (§1:3), on these grounds: the promoted method set gains ``composing``
#:     (§5:9, §5:10), which a hub at 113 does not route; and the wire-carried
#:     ``EpisodicMemory.processing_record`` gains ``joined`` (``JoinedInput``), its
#:     understanding versions ``continues``, ``ControllerStage`` ``takeover`` and
#:     ``ControllerRule`` ``takeover_undecided``, which a peer at 113 refuses as
#:     unknown (ADR-0124 §9:2). ``TelegramMessage.command`` is carried by no engine
#:     method.
#: 115: ADR-0338 §4:4 advances the version once for the pin's support, on this
#:     ground: ``SupportOrigin`` gains ``pinned`` and ``SupportView.part`` the part
#:     ``pin``, carried on ``Belief.supports`` by ``belief``. A peer at 114 refuses the
#:     new member as unknown (ADR-0124 §9:2). The method set does not move.
#: 116: ADR-0338 §8:1 advances the version once for the panels' members, on these
#:     grounds: the promoted method set gains ``person_model``, ``profile_changes``,
#:     ``set_profile_field``, ``pin_memory``, ``unpin_memory``, ``remove_style_mark``,
#:     ``accept_person_suggestion`` and ``dismiss_person_suggestion``; the wire carries
#:     ``PersonModelView`` and ``PersonModelEdit``, with the person model's types they
#:     are built from; and ``core.errors`` gains ``PersonModelOffError``, which the wire
#:     rebuilds by its name. A hub at 115 does not route the eight methods a peer at
#:     116 calls (ADR-0124 §9:2).
#: 117: ADR-0345 §12:5 advances the version once for the memory record, on these
#:     grounds: ``Belief`` and ``BeliefSummary``, carried by ``belief`` and ``beliefs``,
#:     gain the holders and partial supporters (``SupportHolder``), ``subjects`` and
#:     ``involved``, the labels (``SituationLabel``), the marks (``MemoryMark``) and the
#:     round messages a memory marked ``assistant_statement`` cites
#:     (``StatementCitation``), and ``SupportView`` each support's holder (§12:1, §12:2);
#:     and the wire-carried ``Memory``, on ``TurnResult.memories``, gains the same
#:     fields and loses ``about_person`` and ``topics`` (§9:1, §10:1), its supports each
#:     carrying a holder. ``MemoryWriterName`` gains ``owner``. A peer at 116 refuses the
#:     new fields as extra and the new members as unknown (ADR-0124 §9:2). The method
#:     set does not move: ``MemoryStore.search``'s person filter and ``MemoryWriter``'s
#:     label write are on no engine method.
#: 118: ADR-0350 §12:6 advances the version once for the Task Scheduler's contract, on
#:     these grounds: the wire-carried ``EpisodicMemory.processing_record`` holds
#:     ``PlanningRound.place``, the place a message of an activation the Task Scheduler
#:     started goes into (§12:8), ``InputOrigin`` gains ``assistant`` (§12:7) on its
#:     trigger, and ``LabelKind`` gains ``scheduled_task`` and ``place`` (§12:2) on its
#:     labels. A peer at 117 refuses the new field as extra and the new members as
#:     unknown (ADR-0124 §9:2). The method set does not move: ``AssistantEngine`` gains no
#:     member (§10:6), and ``PlanExport`` and the scheduled task cross no frame.
#: 119: ADR-0349 §10:5 advances the version once for step 1 of one matter, one activation
#:     (§1:4), on these grounds: the wire-carried ``EpisodicMemory.processing_record``
#:     holds each understanding version's ``continues``, which becomes a sequence of
#:     activations in place of one or none (§10:2), and its ``joined`` may name one
#:     activation on several inputs, side by side (§10:7); and ``ConversationState``,
#:     carried by the conversation reads and the change stream, loses ``activation_id``
#:     and gains ``activation_ids`` (§10:3). A peer at 118 refuses the sequence where it
#:     reads one id, the new field as extra and the repeated name, and a hub at 119
#:     refuses one id where it reads a sequence (ADR-0124 §9:2). The method set does not
#:     move, and the peer view crosses no frame.
#: 120: ADR-0352 §6:7 advances the version once for step 1 of the deliberate stop (§7:1),
#:     on this ground: the wire-carried ``EpisodicMemory.processing_record`` gains
#:     ``taken_over_by``, the activation that took a handed-over activation's matter
#:     (§5:2, §6:5). Every record a hub at 120 sends carries the field, ``null`` where
#:     nothing was handed over, and a peer at 119 refuses it as extra (ADR-0124 §9:2).
#:     The method set does not move: no ``Protocol`` gains a member, and
#:     ``ConversationState`` keeps its shape (§6:8).
#: 121: ADR-0351 §10:3 advances the version once for its lane P1 (§11:1), on this ground:
#:     the wire-carried ``EpisodicMemory.processing_record`` changes shape. Its trigger
#:     loses ``origin``, which is computed from the parties and stored nowhere (§10:2),
#:     and gains ``parties``; each recorded message, the trigger's and a joined input's,
#:     gains ``party`` (§2:1, §2:6); each understanding version and each joined input
#:     gains ``relayed`` (§5:10, §5:14). A peer at 120 refuses a trigger with no
#:     ``origin`` and the new members as extra, and a hub at 121 refuses a trigger with
#:     no ``parties`` (ADR-0124 §9:2). The method set does not move: no ``Protocol``
#:     gains a member.
#: 122: ADR-0353 §15:2 advances the version once for its lane U1 (§16:1), on these
#:     grounds: the wire-carried ``EpisodicMemory.processing_record`` holds understanding
#:     versions that lose ``meaning_ground``, ``references``, ``relationships``,
#:     ``unresolved`` and ``answers`` and gain ``unclear`` (``UnclearPoint``, §9:3-§9:5);
#:     ``UnderstandingReferent.kind`` gains ``running`` on their referents (§10:1); and
#:     ``RecallCue`` gains ``understood_gap`` on their recall records (§14:4). A peer at
#:     121 refuses a version without ``meaning_ground``, the new field as extra and the
#:     new members as unknown, and a hub at 122 refuses a retired field as extra
#:     (ADR-0124 §9:2). The method set does not move: no ``Protocol`` gains a member.
#: 123: ADR-0356 §13:4 advances the version once for its lane P2 (§14:2), on these
#:     grounds: the wire-carried ``EpisodicMemory.processing_record`` gains
#:     ``call_records``, one ``RecordedCall`` for each call a round proposed, with its
#:     ``RecordedDelivery`` and the closed ``CallOutcomeKind`` and ``DeliveryStatus``, and
#:     its ``schema_version`` advances to 12; and ``SupportPart``, carried on every memory,
#:     gains ``MessageCallPart``, with ``StatementCitation`` gaining ``call_id`` and
#:     ``SupportView.part`` the member ``message_call`` on the memory views. A peer at 122
#:     refuses version 12 and the new field as extra, and a hub at 123 refuses version 11
#:     (ADR-0124 §9:2). The method set does not move: no ``Protocol`` gains a member.
#: 124: ADR-0358 §11:7 advances the version once for its lane M1 (§12:1), on these
#:     grounds: each ``RecordedCall`` in the wire-carried
#:     ``EpisodicMemory.processing_record.call_records`` gains ``showed``, a
#:     ``CallShowed`` of ``ShownText`` and ``ShownRecord`` parts, the record's kind the
#:     closed ``ShownRecordKind``: what a done call's result showed planning, held by
#:     reference. The record's ``schema_version`` stays 12, since an entry written before
#:     validates unchanged (§11:6). A peer at 123 refuses the new field as extra, and a
#:     hub at 124 reads an entry without it as keeping nothing (ADR-0124 §9:2). The method
#:     set does not move: no ``Protocol`` gains a member.
#: 125: ADR-0361 §8:7 advances the version once for its lane AP1 (§9:1), on these
#:     grounds: ``ApprovalGiver`` gains ``user_tap_on_telegram_card`` and
#:     ``user_tap_on_hub_panel``, ``ApprovalEnd`` gains ``when_used_or_expired``, and
#:     ``Approval.how`` gains the ``TapOnCard`` form, all carried on
#:     ``PermissionDecision.approval`` by ``recent_decisions`` and ``export_decisions``;
#:     and ``ConfirmationPart``, inside ``SupportPart`` on every memory, gains its request
#:     form (``request``, ``ran_in``), its ``question`` becoming optional. A peer at 124
#:     refuses the new members as unknown, the new form's kind and the new fields as
#:     extra, and a confirmation with no question (ADR-0124 §9:2). The method set does not
#:     move: ``PlanStore`` gains members, but no engine method, and the approval request
#:     and ``PlanExport`` cross no frame.
#: 126: ADR-0361 §8:7 advances the version once for its lane AP4 (§9:4), on the method-set
#:     limb: ``AssistantEngine`` gains ``approvals``, the hub page's approvals panel's
#:     query, and ``tap_approval``, its tap command (§8:4), carrying the new
#:     ``ApprovalPanel``, ``ApprovalPanelEntry``, ``ApprovalPanelTap`` and the closed
#:     ``ApprovalCardState``, ``ApprovalChoice`` and ``ApprovalPanelTapAnswer``. A hub at
#:     125 answers either method as unknown (ADR-0124 §9:2's method-set limb). No type a
#:     frame already carried changes.
#: 127: ADR-0362 §2:3 advances the version once for its lane AP6 (§6:1), on these
#:     grounds: ``PersonModelAct`` gains its request form, ``request``, the approval
#:     request whose ticket ran the call (§2:1), carried on every ``ProfileChange`` and
#:     ``Pin`` of the person model the panels read. It is left out of a dump where it is
#:     unset, so an act of every earlier form is sent as it was (§2:2). A peer at 126
#:     refuses the new field as extra, and an act of the request form, naming no
#:     question part, as invalid (ADR-0124 §9:2). The method set does not move:
#:     ``PlanStore.write_scheduled_task`` takes a spawn under a ticket and answers
#:     ``TaskWriteAnswer.ticket_refused`` with the ticket's ``TicketClaim``, but no engine
#:     method changes, and the spawn's write crosses no frame.
#: 128: ADR-0364 §14:3 advances the version once for its lane B (§14:1), on this ground:
#:     ``LabelKind`` gains ``person``, the ``P`` label (§4:1), on the labels the
#:     wire-carried ``EpisodicMemory.processing_record`` holds. A peer at 127 refuses the
#:     new member as unknown (ADR-0124 §9:2). ``CallResult`` gains ``outcome`` and
#:     ``RequestedCall`` gains ``looking_for``, but neither crosses a frame: the round's
#:     report and the approval request are carried by no engine method. The method set
#:     does not move.
#: 129: ADR-0124 §9:2 advances the version for ADR-0368 §2's three facts, on this ground:
#:     ``RecordedChannelTrigger`` gains ``senders`` and ``RecordedInputMessage``
#:     ``sender``, each an ``InputSender`` carrying the closed ``Sureness``, and
#:     ``EpisodeProcessingRecord`` and ``JoinedInput`` gain ``facts``, a ``WorkFacts``
#:     carrying the closed ``WorkForKind`` and ``AuthorityKind``, all on the wire-carried
#:     ``EpisodicMemory.processing_record``. A peer at 128 refuses the new fields as
#:     extra (ADR-0124 §9:2). The method set does not move: no ``Protocol`` gains a
#:     member.
#: 130: ADR-0373 §7:1 advances the version in the change that adds its three members, on
#:     the method-set limb: ``AssistantEngine`` gains ``linked_accounts``, ``lower_link``
#:     and ``withdraw_lowering`` (§2:1), carrying the new ``LinkedAccount``,
#:     ``StandingLowering``, ``LowerLinkResult`` and ``WithdrawLoweringResult`` with the
#:     closed ``LowerLinkOutcome``, ``LowerLinkRefusal`` and ``WithdrawLoweringOutcome``,
#:     and ``Account``, which no frame carried before. A hub at 129
#:     answers the three methods as unknown (ADR-0124 §9:2's method-set limb). No type a
#:     frame already carried changes. A gateway calls none of the three, but it speaks
#:     the wire, so it is upgraded with the hub (ADR-0373 §7).
#: 131: ADR-0124 §9:2 advances the version for ADR-0374 §5:1's mark, on this ground:
#:     ``InputSender`` gains ``links_unread``, whether it was set because the links
#:     could not be read, carried wherever a sender is, on the wire-carried
#:     ``EpisodicMemory.processing_record``'s trigger, its messages and each joined
#:     input's (ADR-0374 §7). A peer at 130 refuses the new field as extra (ADR-0124
#:     §9:2). 130 was never deployed, but it is a merged release's, so it is advanced
#:     from and not reused. The method set does not move: no ``Protocol`` gains a member.
#: 132: ADR-0124 §9:2 advances the version for ADR-0367 §4:3's default grant, on this
#:     ground: ``ToolDefinition`` gains ``default_grant`` (a ``DefaultGrant``, carrying
#:     the closed ``GrantHow`` and ``Sureness``), optional and left out of a dump where
#:     absent (ADR-0380 §2:1, §3:1). Every tool the hub declares carries one, so every
#:     ``PermissionDecision`` recorded from now on carries it inside its ``tool``,
#:     returned by ``recent_decisions`` and ``export_decisions``, and a peer at 131
#:     refuses it as extra (ADR-0124 §9:2). A declaration encoded before the field, as an
#:     earlier decision and the asked calls of an earlier
#:     ``EpisodicMemory.processing_record`` hold one, encodes and decodes unchanged. The
#:     method set does not move: no ``Protocol`` gains a member.
#: 133: ADR-0377 §8 advances the version for the panel's outcome, on this ground:
#:     ``ApprovalPanelTapAnswer`` gains ``not_answered``, a tap read as the request's
#:     person's but not at the level its call needs (§3:4), on the ``ApprovalPanelTap``
#:     ``tap_approval`` returns. A peer at 132 refuses the new member as unknown (ADR-0124
#:     §9:2). §3, built later in milestone 21, returns it with no wire change, since
#:     every wire shape of milestone 21 changes before its first deploy. ``ApprovalTap``
#:     gains ``person`` and ``level`` (§4:1), but crosses no frame: the approval request
#:     is carried by no engine method. The method set does not move: no ``Protocol``
#:     gains a member.
#: 134: ADR-0124 §9:2 advances the version for ADR-0379 §3:2's record of the check, on
#:     this ground: ``RecordedCall`` gains ``check``, a ``CallCheck`` holding a
#:     ``CheckRun`` for each one the check ran for, with its ``CheckedFor`` and
#:     ``CheckOutcome`` and the closed ``CallCheckKind``, ``CheckedForKind`` and
#:     ``CheckOutcomeKind``, on the wire-carried ``EpisodicMemory.processing_record``'s
#:     call entries. A peer at 133 refuses the new field as extra (ADR-0124 §9:2), and an
#:     entry recorded before it decodes unchanged as one the check never reached.
#:     ``ActionRequest`` gains ``rests_on`` (ADR-0367 §16), but crosses no frame. The
#:     method set does not move: no ``Protocol`` gains a member.
#: 135: ADR-0376 §7:1 advances the version in the change that adds its four members, on
#:     the method-set limb: ``AssistantEngine`` gains ``permission_lines``, ``make_grant``,
#:     ``make_limit`` and ``remove_line`` (§4:1), carrying the new ``PermissionLineEntry``,
#:     ``MakeLineResult`` and ``RemoveLineResult`` with the closed ``MakeLineOutcome``,
#:     ``MakeLineRefusal`` and ``RemoveLineOutcome``, and ``PermissionLine`` and
#:     ``PermissionLineKind``, which no frame carried before; ``GrantHow`` and
#:     ``Sureness`` were already carried. A hub at 134 answers the four methods as
#:     unknown (ADR-0124 §9:2's method-set limb). No type a frame already carried
#:     changes. A gateway calls none of the four, but it speaks the wire, so it is
#:     upgraded with the hub (ADR-0376 §7).
#: 136: ADR-0378 §8:3 advances the version in the change that adds the device a message
#:     came through to types the wire carries: ``TranscriptMessage`` gains
#:     ``came_through`` (§4:2), on every transcript page, change and change-stream chunk,
#:     carried only where it is not the device the message is written from, so a message
#:     that came through its own device is carried byte for byte as before; and the
#:     wire-carried ``EpisodicMemory.processing_record`` gains it twice (§7:1):
#:     ``RecordedInputMessage`` gains ``device_id`` and ``came_through``, and
#:     ``RecordedChannelTrigger`` gains ``message_devices``, a ``RecordedMessageDevices``
#:     for each message of an input whose trigger records none; the episode's three are
#:     left out of a dump where absent, so only a hub chat message's record carries
#:     them. A peer at 135 refuses each new field it is sent as extra (ADR-0124 §9:2).
#:     ``UserMessage`` does not change: a client cannot say what device a message came
#:     through. The method set does not move: no ``Protocol`` gains a member.
#: 137: ADR-0124 §9:2 advances the version for ADR-0383 §2's home, the one advance
#:     ADR-0383 §13 schedules for its milestone, in the change that adds the home to
#:     types the wire carries: ``EpisodicMemory`` and ``Memory`` gain ``home``, a
#:     required ``RecordHome`` carrying the closed ``RecordHomeKind`` (§2:2, §5:4), on
#:     every ``MemoryRecord`` a frame carries, the wire-carried episode included. A
#:     peer at 136 refuses a ``Memory`` carrying it as extra and sends records without
#:     it, which this version refuses (ADR-0124 §9:2). A later lane that puts a home on
#:     another carried type advances the version again, by ADR-0124 §9:2 (138). The
#:     method set does not move: no ``Protocol`` gains a member.
#: 138: ADR-0124 §9:2 advances the version in the change that adds ADR-0383 §2's home to
#:     two more types the wire carries (ADR-0386 §2:1, §3:1; ADR-0386 §1:3 leaves the
#:     version to §9:2, and ADR-0383 §13's "advances once" is no Normative clause):
#:     ``StoryHeader`` gains ``home``, on every header ``story``, ``story_log``,
#:     ``stories`` and ``activation_stories`` return, and ``HeldNotification`` gains it,
#:     on every record ``notifications`` returns, each a required ``RecordHome``
#:     (ADR-0383 §5:4). A peer at 137 refuses either carrying it as extra and sends
#:     them without it, which this version refuses. The method set does not move:
#:     ``StoryStore.create`` and ``NotificationStore.admit`` gain an argument, and
#:     neither is on the wire.
#: 139: ADR-0124 §9:2 advances the version in the change that adds ADR-0383 §2's home to
#:     each message of a conversation's transcript (ADR-0386 §4:2; ADR-0386 §1:3 leaves
#:     the version to §9:2): ``TranscriptMessage`` gains ``home``, a required
#:     ``RecordHome`` (ADR-0383 §5:4), on every transcript page, every
#:     ``MessageAddedChange`` of a change page or a change stream's chunk, and every
#:     snapshot a device is given. A deleted message's marker carries none. A peer at 138
#:     refuses a message carrying it as extra and sends messages without it, which this
#:     version refuses. ``Conversation`` gains it too (§4:1), but crosses no frame: the
#:     engine answers with ``ConversationSummary`` and ``ConversationDigest``, which do
#:     not change. ``UserMessage`` does not change: a client cannot say a message's home,
#:     which the engine sets (ADR-0383 §4:3). The method set does not move:
#:     ``ConversationStore.start`` gains an argument and ``NewMessage`` a field, and
#:     neither is on the wire.
#: 140: ADR-0124 §9 advances the version in the change that adds
#:     :class:`~ai_assistant.core.errors.CrossHomeWriteError` (ADR-0383 §13), the memory
#:     write path's refusal of a write crossing homes (§4:6, §4:7), a
#:     ``MemoryStoreError`` a promoted-surface method that writes memory can emit. The
#:     wire carries an error's concrete class name as its code, and a peer at 139 that
#:     does not know the name raises ``ProtocolError`` (``wire/errors.py``), so the bump
#:     and the error class are the same change (ADR-0219 §6's ground and its reading).
#:     No frame's encoding, type or member changes, and the method set does not move.
#: 141: ADR-0124 §9:2 advances the version in the change that adds a value to each of
#:     two wire-carried closed enumerations for ADR-0383 §4:7's refusals in the story
#:     and conversation stores: ``StoryRefusalReason`` gains ``another_home``, on the
#:     ``StoryRefusal`` a ``StoryOutcome`` carries, and ``SendOutcome`` gains
#:     ``another_home``, on the ``MessageReceipt`` ``write_message`` answers. A peer at
#:     140 cannot decode either value, so a frame carrying one is invalid for it. No
#:     model gains a field, and the method set does not move.
#: 142: ADR-0124 §9:2 advances the version in the change that adds a value to a
#:     wire-carried closed enumeration for ADR-0383 §4:7's refusal of a summary version
#:     naming a story of another home: ``StorySummaryRefusalReason`` gains
#:     ``another_home``, on the ``StorySummaryRefusal`` a ``StoryNoteOutcome`` carries,
#:     which ``add_story_note`` answers. A peer at 141 cannot decode the value, so a
#:     frame carrying it is invalid for it. No model gains a field, and the method set
#:     does not move.
#: 143: ADR-0385 §8:1 advances the version in the change that adds ``export_domain``, on
#:     the method-set limb: ``AssistantEngine`` gains it (§6:1), taking a ``RecordHome``
#:     and answering a ``DomainExportResult`` with the closed ``DomainExportOutcome`` and
#:     ``DomainExportRefusal``, and the ``DomainExport`` it carries, whose parts are the
#:     stores' own exports: ``StoryExport``, ``ConversationExport``, ``PlanExport`` and
#:     ``PersonModelExport``, which no frame carried before, and the memory records and
#:     held notifications, which frames already carried. A hub at 142 answers the method
#:     as unknown (ADR-0124 §9:2's method-set limb). No type a frame already carried
#:     changes. A gateway calls it never, but it speaks the wire, so it is upgraded with
#:     the hub (ADR-0385 §8).
#: 144: ADR-0393 §11 moves the version once, in the lane that first puts a changed model on
#:     the wire, on ADR-0124 §9:2's method-set limb: ``AssistantEngine`` gains ``places`` and
#:     ``set_start_level`` (§3:6), the owner's two acts on a place, carrying the
#:     ``PlaceView`` each answers with and the ``PeopleSet`` of a level, with its closed
#:     ``PeopleSetKind``, which no frame carried before; and ``StartLevelRefusedError``,
#:     the refusal of a level or a place, is a new error code. A hub at 143 answers either
#:     method as unknown. No type a frame already carried changes.
#: 145: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0393 §4 and §5: a ``Placement``'s ``reach``, on every memory record and
#:     every ``guard`` and ``unguard`` answer a frame carries, is a ``PeopleSet``, and a
#:     memory record's score is required; ``RecordedChannelTrigger`` and ``JoinedInput``
#:     gain ``labels`` and ``EpisodeProcessingRecord`` ``floor`` and ``mark``, on every
#:     episode a frame carries; and ``ProposedNarrowing.reach`` is the one word ``owner``.
#:     ADR-0393 §11 names one advance for the decision, in an unmarked section; ADR-0124
#:     §9:2's limb binds each change of a carried type, as ADR-0383's lanes each moved it.
#:     A peer at 144 cannot decode a reach of either shape the other sends, so a frame
#:     carrying one is invalid for it. The method set does not move.
#: 146: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0393 §4's stories and conversations: ``StoryHeader``, ``StoryNote``
#:     and ``StorySummaryVersion``, on every story read and export a frame carries, and
#:     ``Conversation`` and ``TranscriptMessage``, on every conversation, transcript page,
#:     change and export a frame carries, each gain ``placement``, their score, required
#:     with no default. A peer at 145 refuses the field as extra, and one at 146 refuses a
#:     record without it, so a frame carrying either is invalid for the other. The method
#:     set does not move.
#: 147: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0393 §4 and §5:4's plans: ``ActivationEffect``, ``ObservationRecord``,
#:     ``ScheduledTask`` and ``ApprovalRequest`` each gain ``placement``, their score, and
#:     each task and request ``mark``, required with no default, on every plan export a
#:     frame carries (``DomainExport.plans``, at ``PlanExport`` 33). A peer at 146 refuses
#:     the fields as extra, and one at 147 refuses a record without them, so a frame
#:     carrying either is invalid for the other. The method set does not move.
#: 148: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0393 §4's person model and notifications: ``Profile``, ``Pin``,
#:     ``StyleMark`` and ``PersonSuggestion``, on every ``person_model`` view a frame
#:     carries, ``ProfileChange``, on every ``profile_changes`` page, and
#:     ``HeldNotification``, on every ``notifications`` page, and each on every domain
#:     export (``DomainExport.person_model`` and ``notifications``), gain ``placement``,
#:     their score, required with no default. A peer at 147 refuses the field as extra, and
#:     one at 148 refuses a record without it, so a frame carrying either is invalid for
#:     the other. The method set does not move.
#: 149: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0394 §3:2, §4:3 and §4:6, as its §9 names it: ``ActivationUnderstanding``,
#:     ``PlanningRound`` and ``ActivationDigest`` each gain ``shown``, and
#:     ``EpisodeProcessingRecord`` gains ``rerun``, an ``ActivationRerun`` no frame carried
#:     before, on every episode a frame carries; and ``ControllerRule`` gains ``rerun_due``.
#:     A peer at 148 refuses either field as extra, so a frame carrying one is invalid for
#:     it, and cannot decode the value. The method set does not move.
#: 150: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0395 §4, as its §9 names it: ``EpisodicMemory`` and ``Memory``, on
#:     every memory record a frame carries, and an episode's ``RecordedChannelTrigger``,
#:     each ``JoinedInput`` and each ``RecordedInputMessage``, gain ``say``, a ``Say`` no
#:     frame carried before or adds no one, and ``level``, a ``Sureness`` or lowers
#:     nothing, each required with no default. A peer at 149 refuses either field as
#:     extra, and one at 150 a record without them, so a frame carrying a record is
#:     invalid for the other. The method set does not move.
#: 151: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0395 §4, as its §9 names it, for the story and conversation stores:
#:     ``StoryNote`` and ``StorySummaryVersion``, on every note page, summary state, version
#:     page and story export a frame carries, and ``TranscriptMessage`` (so
#:     ``ExportedMessage``), on every transcript page, change and conversation export, gain
#:     ``say`` and ``level``, each required with no default, and ``ConversationExport``'s
#:     ``schema_version`` moves to 10. A peer at 150 refuses either field as extra, and one
#:     at 151 a record without them, so a frame carrying one is invalid for the other. The
#:     method set does not move.
#: 152: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0395 §4, as its §9 names it, for the plan store: ``ScheduledTask``,
#:     ``ApprovalRequest`` and ``ObservationRecord``, on every plan export a frame carries
#:     (``DomainExport.plans``, at ``PlanExport`` 34), gain ``say`` and ``level``, each
#:     required with no default, as each memory an observation record holds as framed
#:     carries them. A peer at 151 refuses either field as extra, and one at 152 a record
#:     without them, so a frame carrying one is invalid for the other. The method set does
#:     not move.
#: 153: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0395 §4, as its §9 names it, for the person model: ``Profile`` and
#:     ``PersonSuggestion``, on every ``person_model`` view a frame carries, and
#:     ``ProfileChange``, on every ``profile_changes`` page, and each on every domain export
#:     (``DomainExport.person_model``), gain ``say`` and ``level``, each required with no
#:     default. ``Pin`` and ``StyleMark`` carry neither. A peer at 152 refuses either field
#:     as extra, and one at 153 a record without them, so a frame carrying one is invalid
#:     for the other. The method set does not move.
#: 154: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0395 §4, as its §9 names it, for notifications:
#:     ``NotificationCandidate``, on every ``next_notification`` delivery and inside every
#:     ``HeldNotification``, and ``HeldNotification`` itself, on every ``notifications``
#:     page and every domain export (``DomainExport.notifications``), gain ``say`` and
#:     ``level``, each required with no default. A peer at 153 refuses either field as
#:     extra, and one at 154 a candidate or a record without them, so a frame carrying one
#:     is invalid for the other. The method set does not move.
#: 155: ADR-0124 §9:2 advances the version in the change that changes a wire-carried core
#:     type for ADR-0397 §6:7, as its §10 names it, once, for the entry:
#:     ``PermissionLineEntry``, on every ``permission_lines`` listing, carries what declares
#:     a default line as a new ``LineDeclarer``, a tool or a kind of connection, in
#:     ``declared_by``, in place of ``tool_id``. A peer at 154 refuses ``declared_by`` as
#:     extra and one at 155 refuses ``tool_id``, so a frame carrying an entry is invalid for
#:     the other. ``CheckedFor``, on every episode a frame carries, now admits a member of
#:     anyone at a level above none (ADR-0397 §2:2), which a peer at 154 refuses; it rides on
#:     this one step, and no build writes one yet. The method set does not move.
#: 156: ADR-0124 §9:2 advances the version in the change that changes wire-carried core
#:     types for ADR-0408 §6:1 and §6:7, as its §7:3 has the triad's lane check: on every
#:     plan export a frame carries (``DomainExport.plans``, at ``PlanExport`` 35), a
#:     request's ``RequestedCall`` may carry ``place``, which a peer at 155 refuses as
#:     extra, and an ``ActivationEffect`` that is a message may carry ``ticket``, which a
#:     peer at 155 refuses; so a frame carrying either is invalid for the older peer, though
#:     no build writes one until ADR-0408's lane C. The method set does not move.
#: 157: ADR-0124 §9:2 advances the version, on the method-set limb, in the change that
#:     removes ``guard`` from the promoted ``AssistantEngine`` method set: ADR-0414 §5:7
#:     retires it, a hold on a stored record being narrowed afterwards by no one, and
#:     ``unguard`` stands as built (§17:2). A peer at 156 may send a ``guard`` a hub at
#:     157 no longer serves. ``Placement`` still crosses, on ``unguard``'s answer and on
#:     every memory record, and no type a frame carries changes.
#: 158: ADR-0124 §9:2 advances the version, as ADR-0417 §8:10 has each lane of its build
#:     do, in the change that lands ADR-0417 §5 on the identity store: ``lower_link``'s
#:     ``level`` is ``weak`` or ``unknown`` (§5:5), which a hub at 157 refuses as no level,
#:     while one at 158 refuses ``none``, ``normal`` and ``strong``; and a
#:     ``StandingLowering``'s and a ``LinkedAccount``'s ``level``, on every
#:     ``linked_accounts``, ``lower_link`` and ``withdraw_lowering`` answer, may be
#:     ``unknown``, which a peer at 157 refuses, and never ``none`` for a lowering. So a
#:     frame carrying either is invalid for the other. The method set does not move.
#: 159: ADR-0124 §9:2 advances the version, as ADR-0418 §10:7 has each lane of its build
#:     do, in lane R's change, on two limbs. The method-set limb: ``AssistantEngine`` loses
#:     ``permission_lines``, ``make_grant``, ``make_limit`` and ``remove_line`` and gains
#:     ``permission_tables``, ``add_row``, ``set_row_threshold``, ``remove_row`` and
#:     ``set_default_rows`` (§9:1), carrying ``KindTable``, ``CallKind``, ``Row`` and
#:     ``RowChange`` with the closed ``RowChangeKind`` and ``RowRefusal``, which no frame
#:     carried before; a peer at 158 may send a line member a hub at 159 no longer serves.
#:     And the type limb: ``CheckOutcome.bar``, on every episode a frame carries in
#:     ``EpisodicMemory.processing_record``, admits ``confirmed`` (§10:2), which a peer at
#:     158 refuses; and a ``ToolDefinition`` may carry ``kinds``, which a peer at 158
#:     refuses as extra (§4:1). So a frame carrying either is invalid for the older peer.
#: 160: ADR-0124 §9:2 advances the version, as ADR-0417 §8:10 has each lane of its build
#:     do, once, in the change that lands ADR-0417's format step (§6, §8, §12): on the
#:     method-set limb, ``set_start_level`` takes ``viewers``, the place's starting viewers,
#:     in place of ``level``, a people set, which a hub at 159 refuses as an unknown
#:     argument and one at 160 refuses as missing. The record types the format step moves
#:     ride on this one step wherever a frame carries them: the person model's ``Profile``,
#:     ``ProfileChange``, ``Pin``, ``StyleMark`` and ``PersonSuggestion`` carry a ``score``
#:     and no ``placement``, ``say`` or ``level`` (a ``Profile`` its ``parts`` too), on every
#:     ``person_model`` answer and ``DomainExport.person_model``, which a peer at 159 refuses
#:     as missing its fields and one at 160 refuses as extra; and a ``NotificationCandidate``
#:     carries a ``score`` and no ``say`` or ``level``, a ``HeldNotification`` a ``score`` and
#:     no ``home``, ``placement``, ``say`` or ``level``, on every held-notification answer,
#:     every delivered notification and ``DomainExport``'s notifications, refused alike;
#:     and a ``StoryHeader`` carries a ``score`` and no ``home`` or ``placement``, a
#:     ``StoryNote`` and a ``StorySummaryVersion`` a ``score`` and no ``placement``, ``say``
#:     or ``level``, on every story answer and ``DomainExport.stories``, refused alike;
#:     and on every plan export a frame carries (``DomainExport.plans``), an
#:     ``ActivationEffect`` carries a ``score`` and no ``home`` or ``placement``, an
#:     ``ObservationRecord`` a ``score`` and no ``home``, ``placement``, ``say`` or
#:     ``level``, an ``ObservationFinding`` a ``score`` and no ``supply``, and a
#:     ``ScheduledTask`` and an ``ApprovalRequest`` a ``score`` and no ``placement``,
#:     ``mark``, ``say`` or ``level``, refused alike. No ``PlanStore`` member a frame
#:     reaches changes its signature (§12's plans row moves the minting inputs alone).
#:     ``PlanExport``'s own label moves from 35 to 36 for the same records (ADR-0039
#:     §10), a stored-record version riding this one step, not a second one. And a
#:     ``TranscriptMessage`` carries a ``score`` and no ``home``, ``placement``, ``say`` or
#:     ``level``, on every transcript page, every change adding a message, every snapshot
#:     a device is given and ``DomainExport.conversations``, refused alike;
#:     ``ConversationExport``'s own label moves from 10 to 11 for it, riding this step too.
#:     No engine member a frame reaches changes its signature (``ConversationStore``'s
#:     minting members are reached by no frame). And wherever a frame carries an
#:     ``EpisodicMemory``'s processing record, each ``ShownText`` and each ``ShownRecord`` a
#:     recorded call's ``CallShowed`` holds carries a ``score``, the score of what the text
#:     was shown from and the score the record had when read or of what named it
#:     (ADR-0417 §6:2), refused alike.
#: 161: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 has each lane of its build
#:     do, once, in lane PA's change, on two limbs. The method-set limb: ``AssistantEngine``
#:     loses ``set_start_level`` and gains ``set_starting_viewers``, which takes the same
#:     ``place`` and ``viewers`` but admits entities and groups among them, and
#:     ``set_place_audience``, ``create_entity``, ``link_entity``, ``set_group_members``,
#:     ``mark_trusted`` and ``withdraw_trust`` (§8:1, §8:8, §8:12), carrying ``LinkWrite``
#:     with its closed ``LinkWriteKind`` and ``LinkRefusal``, which no frame carried
#:     before; a peer at 160 may send a ``set_start_level`` a hub at 161 no longer serves.
#:     And the type limb: a ``PlaceView``, on every ``places`` answer and every answer of
#:     the two place members, carries ``audience`` and ``starting_viewers`` as ``Viewers``
#:     and a ``carrier``, a ``PlaceCarrier`` with its closed ``PlaceCarrierKind``, and no
#:     ``start_level``, which a peer at 160 refuses as missing its fields and extra, and a
#:     ``LinkAct`` may carry ``how`` ``command`` (§8:8), which a peer at 160 refuses as no
#:     such member. So a frame carrying either is invalid for the older peer.
#: 162: ADR-0124 §9:2 advances the version, as ADR-0418 §10:7 has each lane of its build do,
#:     once, in lane Q1's change (ADR-0418 §5), on the type limb alone; no member changes
#:     its signature. Wherever a frame carries an ``EpisodicMemory``'s processing record,
#:     on every episode answer and ``DomainExport``'s episodes, an
#:     ``EpisodeProcessingRecord`` carries ``requesters``, required, a non-empty tuple of
#:     speakers, and no ``facts``; a ``JoinedInput`` carries no ``facts``; and every
#:     ``InputSender`` it holds, on a trigger's senders and on each message, carries
#:     ``speaker`` and no ``person`` or ``level`` (§5:4, §5:6, §5:7). And on every plan
#:     export a frame carries (``DomainExport.plans``), a ``ScheduledTask`` carries
#:     ``requesters`` and no ``person``, ``author``, ``author_person`` or
#:     ``setting_level`` (§5:5, §5:7); ``PlanExport``'s own label moves from 36 to 37 for it,
#:     riding this step. A peer at 161 refuses each as missing its fields and extra, so a
#:     frame carrying any is invalid for the older peer.
#: 163: ADR-0124 §9:2 advances the version, as ADR-0429 §9:4 has lane PN do, on the
#:     method-set limb alone: ``AssistantEngine`` gains ``create_person`` (§3:4), which a
#:     hub at 162 does not serve. No type a frame carries changes its shape (§10): an
#:     ``Account`` of the kind ``email``, a ``LinkWrite`` naming a person and viewers
#:     naming a person other than the owner are each a value a peer at 162 reads, its
#:     place commands refusing such viewers as a hub at 162 always has.
#: 164: ADR-0124 §9:2 advances the version, as ADR-0418 §10:7 has each lane of its build do,
#:     once, in lane Q2a's change (ADR-0418 §6:16, as ADR-0441 §2:2 cuts it), on the type
#:     limb alone; no member changes its signature. Wherever a frame carries an
#:     ``EpisodicMemory``'s processing record, on every episode answer and
#:     ``DomainExport``'s episodes, a ``RecordedCall`` carries ``authority``, optional, an
#:     ``AuthorityCheck`` with its ``VoiceCheck``s and the closed ``CheckVerdict``,
#:     ``VoiceOutcome``, ``FixedGround`` and ``RefusalGround``. Nothing writes it yet, but
#:     the codec sends the field unset too, which a peer at 163 refuses as extra, so a
#:     frame carrying any call's entry is invalid for the older peer; an entry recorded
#:     before it decodes unchanged as one carrying no such record. No export label moves:
#:     the memory store's records are exported with none.
#: 165: ADR-0124 §9:2 advances the version, as ADR-0418 §10:7 has each lane of its build do,
#:     once, in lane Q2b's change (ADR-0418 §7:1, §7:2, as ADR-0441 §2:3 cuts it), on the
#:     type limb alone; no member changes its signature. On every plan export a frame
#:     carries (``DomainExport.plans``), an ``ApprovalRequest`` carries ``addressees``,
#:     required, a non-empty tuple of persons, and no ``person``, which is derived and never
#:     sent (ADR-0441 §3:1); and its answer, an ``ApprovalTap``, carries ``speaker`` and
#:     ``sureness`` and no ``person`` or ``level``. ``PlanExport``'s own label moves from 37
#:     to 38 for it, riding this step. A peer at 164 refuses each as missing its fields and
#:     extra, so a frame carrying any is invalid for the older peer.
#: 166: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 has each lane of its build do,
#:     once, in PI-c's change (ADR-0420 §6:12, as ADR-0442 §3:4 cuts it), on the type limb
#:     alone; no member a frame reaches changes its signature, and ``PlanStore``'s new
#:     ``place_messages`` is reached by no frame. On every plan export a frame carries
#:     (``DomainExport.plans``), an ``ActivationEffect`` that is a message may carry
#:     ``text``, the words it was to send, left out where it is unset; a peer at 165 refuses
#:     it as extra, so a frame carrying such a record is invalid for the older peer, while
#:     one carrying only records claimed before it, or calls, decodes as it did.
#:     ``PlanExport``'s own label moves from 38 to 39 for it, riding this step.
#: 167: ADR-0124 §9:2 advances the version, as ADR-0443 §2:2 and ADR-0420 §12:5 have lane
#:     PV do, once, on the limb of a method's arguments; the method set does not move:
#:     thirteen ``AssistantEngine`` members, the seven story writes and the six
#:     person-panel writes, each gain ``viewers``, a ``Viewers``, keyword-only and
#:     required with no default (ADR-0443 §2's table). A hub at 166 refuses the argument as
#:     one its method does not declare, and one at 167 refuses a request that leaves it
#:     out, so neither serves the other's call. No type a frame carries changes its shape.
#: 168: ADR-0124 §9:2 advances the version, as ADR-0418 §10:7 has each lane of its build do,
#:     once, in lane M's change (ADR-0418 §8:1, §8:2), on the type limb alone; no member
#:     changes its signature. Wherever a frame carries an ``EpisodicMemory``'s processing
#:     record, on every episode answer and ``DomainExport``'s episodes, each
#:     ``ActivationUnderstanding`` carries ``unsure_of_requester``, a member of the closed
#:     ``RequesterDoubt``, defaulting to ``none``. The codec sends it at ``none`` too, which a
#:     peer at 167 refuses as extra, so a frame carrying any understanding version is
#:     invalid for the older peer; a version recorded before it decodes unchanged as one
#:     doubting nothing. No export label moves: the memory store's records are exported with
#:     none.
#: 169: ADR-0124 §9:2 advances the version, as ADR-0417 §8:10 has each lane of its build do,
#:     once, in lane BK2's change (ADR-0417 §6:2, issue #4081), on the type limb alone; no
#:     member changes its signature. Wherever a frame carries an ``EpisodicMemory``'s
#:     processing record, on every episode answer and ``DomainExport``'s episodes, an
#:     ``UnderstandingReferent`` of kind ``channel_item`` holding a text, a non-empty
#:     excerpt, requires its ``score``. A peer at 168 may send an episode with such a
#:     referent carrying none, which a peer at 169 refuses, so a frame carrying one is
#:     invalid for the newer peer. No export label moves: the memory store's records are
#:     exported with none.
#: 170: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 has each lane of its build do,
#:     once, in PO-a's change (ADR-0420 §3:1, §12:3, as ADR-0444 §2:2 and §3:4 cut it), on
#:     the type limb alone; no member a frame reaches changes its signature. On
#:     ``permission_tables``' listing each ``KindTable`` carries ``audience``, the kind's
#:     stated audience, a ``Viewers``, required: a peer at 169 refuses it as extra, so every
#:     listing is invalid for the older peer, and one at 170 refuses a table without it.
#:     ``RowChange`` gains ``audience``, left out of the frame where it is unset, so the row
#:     commands' answers cross as they did; it is set only by ``set_audience``, which no
#:     frame reaches before PO-b's ``set_kind_audience``. ``KindAudience`` and
#:     ``PermissionTableStore.audience_history`` are carried by no frame (ADR-0444 §3:4).
#: 171: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 has each lane of its build
#:     do, once, in PO-b's change (ADR-0420 §3:9, as ADR-0444 §2:3, §3:4 and §4:1 cut it),
#:     on two limbs. The method-set limb: ``AssistantEngine`` gains ``set_kind_audience``,
#:     taking a ``CallKind`` and a ``Viewers`` and answering a ``RowChange``, which a hub
#:     at 170 does not serve. And the type limb: that answer may carry a ``RowRefusal`` of
#:     ``unknown_viewer``, a member a peer at 170 refuses, so a frame carrying it is invalid
#:     for the older peer. ``RowChange.audience`` is 170's (PO-a), which a peer at 170
#:     already admits; this answer is the first to set it. The row commands' answers cross
#:     as they did. ``KindAudience`` and ``PermissionTableStore.audience_history`` are still
#:     carried by no frame (ADR-0444 §3:4).
#: 172: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 has each lane of its build do,
#:     once, in PO-c's change (ADR-0420 §4:7, as ADR-0444 §2:4 cuts it), on the type limb
#:     alone; no member changes its signature. Wherever a frame carries an
#:     ``EpisodicMemory``'s processing record, on every episode answer and
#:     ``DomainExport``'s episodes, a ``RecordedCall`` carries ``privacy``, optional, a
#:     ``PrivacyCheck`` with its ``CallAudience`` and the closed ``PrivacyVerdict``. Nothing
#:     writes it before PO-d, but the codec sends the field unset too, which a peer at 171
#:     refuses as extra, so a frame carrying any call's entry is invalid for the older peer;
#:     an entry recorded before it decodes unchanged as one carrying no such record. No
#:     export label moves: the memory store's records are exported with none.
#: 173: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 and ADR-0458 §2:1 have each
#:     lane of the widening's and the vouching's build do, once, in PW-a0's change (ADR-0458
#:     §2:2), on the type limb alone; no member changes its signature. Wherever a frame
#:     carries an ``EpisodicMemory``'s processing record, on every episode answer and
#:     ``DomainExport``'s episodes, a ``RecordedCall.authority`` may name ``FixedGround``'s
#:     new member, ``holder_ticket``, among its fixed grounds, and a ``PlanningLabel`` may
#:     be of ``LabelKind``'s new member, ``hub_chat_message``, prefix ``C``: members of
#:     closed enumerations a peer at 172 refuses, so a frame carrying either is invalid for
#:     the older peer. Nothing writes either before PW-c1 (ADR-0458 §2:5), and an episode
#:     recorded before decodes unchanged. ``WORDED_CAPABILITIES`` gains two capabilities
#:     no tool declares yet, so no request can carry a ``RequestedCall.wording`` for one;
#:     ``Sight`` gains ``person_requesters``, carried by no frame. No export label moves.
#: 174: ADR-0124 §9:2 advances the version, as ADR-0420 §12:5 and ADR-0458 §2:1 have each
#:     lane of the widening's and the vouching's build do, once, in PW-a1's change
#:     (ADR-0458 §2:3), on the type limb alone; no member a frame reaches changes its
#:     signature, and ``ConversationStore``'s new ``add_viewers`` and ``vouch_message`` are
#:     reached by no frame. On every conversation export a frame carries
#:     (``DomainExport.conversations``), ``ConversationExport`` carries ``vouches``, each
#:     message's vouch beside its original, and its ``schema_version`` moves from 11 to 12
#:     for it (ADR-0458 §3:2, §7:5): a peer at 173 refuses the member as extra and the label
#:     as another, so every such frame is invalid for the older peer. A ``TranscriptMessage``
#:     may carry ``vouched_from``, left out where it is unset, so every entry a frame carries
#:     crosses as it did; only a vouch, carried by the export alone, sets it.
#:     ``ViewersAdded`` and ``MessageVouch`` are carried by no frame (ADR-0458 §3:2).
PROTOCOL_VERSION: Final[int] = 174

#: ADR-0298 §7:11: the hub writes a heartbeat on a change stream whenever this long
#: passes without a chunk. **A protocol constant, not a setting**: hub and client
#: speak one ``PROTOCOL_VERSION`` exactly (ADR-0084 §3), so a figure both read cannot
#: disagree, and changing it is a protocol change.
CHANGE_STREAM_HEARTBEAT: Final = timedelta(seconds=15)

#: ADR-0298 §7:11: the dead-peer timeout. The client closes a change stream that
#: carries no frame for this long and reopens it with its cursor (§7:13); the hub
#: abandons one whose write does not drain within it, and sets a TCP connection's
#: user timeout to it where the platform offers one (§7:14).
CHANGE_STREAM_DEAD_PEER: Final = timedelta(seconds=45)

#: ADR-0085 §8a: "The correlation id is a UUID string and is at most 36 bytes.
#: Bounding it is what makes the reserve a constant rather than an aspiration; a
#: frame whose ``id`` is longer is a protocol violation and takes ADR-0084 §3's
#: undecodable-frame close, because the length is part of what makes the frame
#: decodable within budget."
MAX_CORRELATION_ID_BYTES: Final[int] = 36

#: ADR-0085 §8d bounds the build identifier and the client identifier at 64 bytes
#: each. The aggregate bound on either connect payload
#: (:data:`~ai_assistant.wire.codec.CONNECT_PAYLOAD_BYTES`) is what actually closes
#: the floor's proof; this is the per-member bound the same clause states.
MAX_IDENTIFIER_BYTES: Final[int] = 64

#: ADR-0085 §8d's floor on a hub's frame size, and ADR-0084 §3's ceiling — what the
#: 4-byte prefix can express. Repeated here rather than imported because ``wire``
#: depends on ``core`` and nothing else (ADR-0084 §6) and the setting that carries
#: them is ``core.config``'s private business; the client needs them to judge the
#: number a hub *publishes*, which is a fact about a peer rather than about this
#: deployment's own configuration.
MIN_FRAME_BYTES: Final[int] = 1024
MAX_FRAME_BYTES: Final[int] = 2**32 - 1

_KIND: Final = "kind"
_ID: Final = "id"
_METHOD: Final = "method"
_PAYLOAD: Final = "payload"
_ACTING_FOR: Final = "acting_for"

#: The characters the codec escapes (ADR-0087), which ADR-0298 §1:3 bars from
#: ``acting_for`` so that the member's encoded size is its UTF-8 size and §8b's reserve
#: arithmetic holds: the quotation mark, the backslash and U+0000 to U+001F.
_ESCAPED: Final[frozenset[str]] = frozenset({'"', "\\", *(chr(code) for code in range(0x20))})

#: Connect request members (ADR-0084 §2).
CONNECT_VERSION: Final = "version"
CONNECT_CLIENT: Final = "client"
CONNECT_CREDENTIAL: Final = "credential"

#: Connect reply members (ADR-0084 §2, §3).
ACK_VERSION: Final = "version"
ACK_BUILD: Final = "build"
ACK_READY: Final = "ready"
ACK_MAX_FRAME_BYTES: Final = "max_frame_bytes"

#: The two handshake refusals ADR-0084 names, as error codes.
#:
#: **They are deliberately not class names**, which is what ADR-0085 §10a's rule
#: gives a *call-path* error. That rule's subject is a declared failure of the
#: promoted surface — "the wire's error vocabulary is therefore exactly the
#: ``AssistantError`` subtree" — and neither of these is one: ADR-0085 §9 lists a
#: version mismatch and a credential refusal among the transport conditions that
#: "are not ``AssistantEngine`` failures and no Protocol method declares them". A
#: lowercase token cannot collide with a class name, so a client can tell a
#: reconstructable failure from a transport refusal by looking at the code alone.
VERSION_MISMATCH: Final = "protocol_version_mismatch"
CREDENTIAL_NOT_SUPPORTED: Final = "credential_not_supported"

#: The four refusals ADR-0124 §7 adds, on the **remote** listener only. Same
#: spelling rule and the same reason: "a refusal code this section introduces is a
#: lowercase token, not a class name, so a client can tell a transport refusal from
#: a reconstructable ``AssistantError`` by the code alone (ADR-0085 §9, §10a). It
#: appears on the handshake path and never on the call path."
#:
#: **Three of the four are distinct because §7 requires them to be**, against the
#: login-surface reflex of saying only "no": "an owner who cannot tell 'I never
#: enrolled this laptop' from 'I revoked it last week' from 'I pasted the wrong
#: string' is ADR-0083's ruling 4 failure", and §2 has already made the audience
#: the owner's own devices.
CREDENTIAL_REQUIRED: Final = "credential_required"
CREDENTIAL_REJECTED: Final = "credential_rejected"
DEVICE_NOT_ENROLLED: Final = "device_not_enrolled"
DEVICE_REVOKED: Final = "device_revoked"

#: Every handshake-vocabulary code, as one set.
#:
#: **This is ADR-0124 §7's named enforcement point**, and it is a constant here
#: rather than a literal at the call site so that it cannot go stale:
#: ``_raise_reply_error`` (:mod:`ai_assistant.wire.client`) carries this set so
#: that a handshake code arriving on the *call* path is raised as a protocol fault
#: rather than handed to ``raise_from_payload``, "which expects a class name. A new
#: refusal code that is not added to that set would reach an older client's
#: reconstruction path as an unknown class." Adding a code beside the six above is
#: therefore the whole of what a future refusal has to do.
HANDSHAKE_REFUSALS: Final[frozenset[str]] = frozenset(
    {
        VERSION_MISMATCH,
        CREDENTIAL_NOT_SUPPORTED,
        CREDENTIAL_REQUIRED,
        CREDENTIAL_REJECTED,
        DEVICE_NOT_ENROLLED,
        DEVICE_REVOKED,
    }
)


class FrameKind(StrEnum):
    """What a frame is (ADR-0085 §8a, ADR-0173 §2).

    **Six members, not the five ADR-0085 §8a enumerated "and no others".**
    ADR-0173 §11 partially supersedes that clause to admit :attr:`CHUNK` as a sixth
    value of ``kind``, and every other row of §8a's table stands: a chunk frame
    carries ``id`` and ``payload`` like every frame, carries no ``method`` like
    every non-request frame, and adds no member to the envelope. §8b's 512-byte
    reserve is **unchanged and is not recomputed** — ``chunk`` is five bytes
    against ``connect_ack``'s eleven, so it does not touch the worst case that
    arithmetic is built on.
    """

    CONNECT = "connect"
    CONNECT_ACK = "connect_ack"
    REQUEST = "request"
    RESULT = "result"
    ERROR = "error"
    CHUNK = "chunk"
    """One instalment of a streamed answer (ADR-0173 §2).

    **Solicited, and that is what keeps ADR-0131 §1 intact.** A chunk answers the
    request whose correlation id it carries, so it is not the hub writing to a
    device unsolicited — it is the most solicited byte on the wire. It also spends
    exactly half of the second job ADR-0084 §3 reserved the correlation id for, "a
    progress stream", leaving multiplexing unspent and the connection serial.
    """


@dataclass(frozen=True, slots=True)
class Envelope:
    """One decoded frame.

    Attributes:
        kind: What the frame is.
        id: The correlation id, which "has one job today and one reason to exist
            tomorrow" (ADR-0084 §3) — today it detects desynchronisation, tomorrow
            it is what lets multiplexing or a progress stream be added additively.
        payload: The request arguments, the result value, the handshake body, or
            the error body.
        method: The ``AssistantEngine`` method name, on a request and nowhere else.
        acting_for: The browser device a gateway relays the request for (ADR-0298
            §1:1), on a request only and absent where the request is the connecting
            device's own (§1:2).
    """

    kind: FrameKind
    id: str
    payload: Any
    method: str | None = None
    acting_for: str | None = None


def _no_duplicate_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Build a JSON object, refusing a name that appears twice (ADR-0084 §3).

    Rejecting "is also the only option compatible with the rule that an
    undecodable frame closes the connection: a decoder that silently picked one
    would not be undecodable, merely wrong."

    Args:
        pairs: The object's members, in the order they were parsed.

    Returns:
        The object.

    Raises:
        ValueError: If a member name appears more than once.
    """
    seen: dict[str, Any] = {}
    for name, value in pairs:
        if name in seen:
            msg = f"duplicate member {name!r}"
            raise ValueError(msg)
        seen[name] = value
    return seen


def _refuse_a_non_json_constant(token: str) -> NoReturn:
    """Refuse ``NaN``, ``Infinity`` and ``-Infinity`` (ADR-0084 §3).

    **These are not JSON.** RFC 8259 has three literals — ``true``, ``false`` and
    ``null`` — and CPython's decoder accepts the three IEEE tokens as an extension.
    Refusing them is therefore not a new rule but ADR-0084 §3's existing one applied
    where a permissive parser was letting it slip: "text that is not valid JSON" is
    already a member of the closed undecodable class.

    Raises:
        ValueError: Always; :func:`decode_json` maps it to the close it is owed.
    """
    msg = f"{token} is not JSON"
    raise ValueError(msg)


def _finite(text: str) -> float:
    """Decode one JSON number, refusing one whose value is not finite.

    ``1e999`` is *syntactically* well-formed JSON that CPython decodes to
    ``float("inf")``, and ADR-0087 §2c gives a non-finite float no wire form at all.
    ADR-0087 §7 fixes the order as **decode, validate, then measure**, and says why
    measuring first is unsatisfiable — "a receiver that measured before validating
    would have to produce a size for a value that has none". It answers the payload
    path by making the *type* refuse it.

    **The handshake has no type to do that**, which is what makes this necessary
    rather than defensive: ADR-0085 §8d obliges the connect exchange to be measured
    on receipt, and there is no schema between the bytes and that measurement. So
    the value is refused where it is decoded, and the frame takes the close that a
    frame which cannot become a value this contract carries is already owed.

    Args:
        text: The number as it appeared in the frame.

    Returns:
        Its value.

    Raises:
        ValueError: If the value is not finite.
    """
    value = float(text)
    if not isfinite(value):
        msg = f"the number {text} has no finite value, so it has no form on this wire"
        raise ValueError(msg)
    return value


def decode_json(data: bytes) -> Any:
    """Decode one frame's bytes into JSON values (ADR-0084 §3's codec).

    Args:
        data: The frame's bytes, without the length prefix.

    Returns:
        The decoded JSON value.

    Raises:
        UndecodableFrameError: If the bytes are not valid UTF-8, are not valid
            JSON, carry a duplicate member name, or carry a number with no finite
            value. All are members of ADR-0084 §3's closed undecodable class, whose
            answer is a close.
    """
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        msg = "a frame's bytes are not valid UTF-8"
        raise UndecodableFrameError(msg) from exc
    try:
        return json.loads(
            text,
            object_pairs_hook=_no_duplicate_members,
            parse_constant=_refuse_a_non_json_constant,
            parse_float=_finite,
        )
    except ValueError as exc:
        msg = f"a frame is not decodable JSON: {exc}"
        raise UndecodableFrameError(msg) from exc


def encode_envelope(envelope: Envelope) -> bytes:
    """Render one frame's bytes, without the length prefix.

    The payload's bytes are ADR-0087's canonical encoding; the envelope's own
    members are written by the same recipe, which "not significant" permits and
    which keeps one code path rather than two.

    Args:
        envelope: The frame to write.

    Returns:
        The frame's UTF-8 JSON bytes.
    """
    members: dict[str, Any] = {
        _KIND: envelope.kind.value,
        _ID: envelope.id,
        _PAYLOAD: envelope.payload,
    }
    if envelope.method is not None:
        members[_METHOD] = envelope.method
    if envelope.acting_for is not None:
        members[_ACTING_FOR] = envelope.acting_for
    return canonical_payload(members)


def checked_acting_for(name: object) -> str:
    """Hold one ``acting_for`` value to ADR-0298 §1:3, returning it unchanged.

    Text that is non-blank, equal to itself stripped of surrounding space, at most
    :data:`~ai_assistant.wire.overlay.MAX_OVERLAY_IDENTITY_BYTES` bytes encoded as
    UTF-8, and holding no character the codec escapes. The last condition makes the
    member's encoded size its UTF-8 size, which is what keeps ADR-0085 §8b's reserve
    arithmetic true with the member in it (261 bytes of the 512).

    **Read by both halves**: the hub refuses a frame breaking any condition as
    undecodable (:func:`decode_envelope`), and the client refuses the value before
    it writes any frame, so a gateway never learns of a bad name from a closed
    connection.

    Args:
        name: The value, as decoded or as a gateway set it.

    Returns:
        ``name``, unchanged.

    Raises:
        ValueError: If any of §1:3's conditions does not hold.
    """
    if not isinstance(name, str):
        msg = f"acting_for must be text, got {type(name).__name__}"
        raise ValueError(msg)
    if not name.strip():
        msg = "acting_for must not be blank"
        raise ValueError(msg)
    if name != name.strip():
        msg = "acting_for must not carry surrounding space"
        raise ValueError(msg)
    if any(character in _ESCAPED for character in name):
        msg = "acting_for must hold no character the codec escapes"
        raise ValueError(msg)
    try:
        size = len(name.encode("utf-8"))
    except UnicodeEncodeError as exc:
        msg = "acting_for has no UTF-8 encoding"
        raise ValueError(msg) from exc
    if size > MAX_OVERLAY_IDENTITY_BYTES:
        msg = (
            f"acting_for is {size} bytes, over the {MAX_OVERLAY_IDENTITY_BYTES} an overlay "
            f"identity may occupy"
        )
        raise ValueError(msg)
    return name


def decode_envelope(data: bytes) -> Envelope:
    """Decode one frame into an :class:`Envelope`.

    **Unknown members are refused.** ADR-0085 §8a fixes the envelope as carrying
    "these members, and no others", and ADR-0084 §3's exact-match version means the
    two halves ship together — so a member nobody declared is a bug on the writing
    side, not a later version to accommodate. Accepting it silently would leave the
    one thing the envelope is for, telling frames apart, decided by a field nobody
    reviewed. ADR-0298 partially supersedes that clause for one addition, a request's
    ``acting_for``, which is read here under its own rules (§1:2, §1:3).

    Args:
        data: The frame's bytes, without the length prefix.

    Returns:
        The decoded envelope.

    Raises:
        UndecodableFrameError: If no envelope decodes — the whole class ADR-0084 §3
            closes, whose answer is to close the connection without a response.
    """
    decoded = decode_json(data)
    if not isinstance(decoded, dict):
        msg = f"a frame's envelope must be a JSON object, got {type(decoded).__name__}"
        raise UndecodableFrameError(msg)

    unknown = set(decoded) - {_KIND, _ID, _METHOD, _PAYLOAD, _ACTING_FOR}
    if unknown:
        msg = f"a frame carries members no protocol version declares: {sorted(unknown)}"
        raise UndecodableFrameError(msg)
    missing = {_KIND, _ID, _PAYLOAD} - set(decoded)
    if missing:
        msg = f"a frame is missing required members: {sorted(missing)}"
        raise UndecodableFrameError(msg)

    raw_kind = decoded[_KIND]
    if not isinstance(raw_kind, str):
        msg = f"a frame's kind must be a string, got {type(raw_kind).__name__}"
        raise UndecodableFrameError(msg)
    try:
        kind = FrameKind(raw_kind)
    except ValueError as exc:
        msg = f"a frame names no known kind: {raw_kind!r}"
        raise UndecodableFrameError(msg) from exc

    correlation = decoded[_ID]
    if not isinstance(correlation, str):
        msg = f"a frame's correlation id must be a string, got {type(correlation).__name__}"
        raise UndecodableFrameError(msg)
    if len(correlation.encode("utf-8")) > MAX_CORRELATION_ID_BYTES:
        msg = (
            f"a frame's correlation id is longer than the {MAX_CORRELATION_ID_BYTES}-byte "
            f"bound the envelope reserve is computed against"
        )
        raise UndecodableFrameError(msg)

    method = decoded.get(_METHOD)
    if method is not None and not isinstance(method, str):
        msg = f"a request's method must be a string, got {type(method).__name__}"
        raise UndecodableFrameError(msg)
    if (method is None) is (kind is FrameKind.REQUEST):
        obligation = "must" if kind is FrameKind.REQUEST else "must not"
        msg = f"a {kind.value} frame {obligation} name a method"
        raise UndecodableFrameError(msg)

    return Envelope(
        kind=kind,
        id=correlation,
        payload=decoded[_PAYLOAD],
        method=method,
        acting_for=_decoded_acting_for(decoded, kind=kind),
    )


def _decoded_acting_for(decoded: dict[str, Any], *, kind: FrameKind) -> str | None:
    """Read a frame's ``acting_for`` member, or ``None`` where it carries none.

    ADR-0298 §1:2 puts the member on a ``request`` frame only, and §1:3 makes a
    frame breaking any of its conditions undecodable, taking ADR-0084 §3's close.

    Raises:
        UndecodableFrameError: If a frame other than a request carries the member,
            or its value breaks §1:3.
    """
    if _ACTING_FOR not in decoded:
        return None
    if kind is not FrameKind.REQUEST:
        msg = f"a {kind.value} frame carries acting_for, which only a request may carry"
        raise UndecodableFrameError(msg)
    try:
        return checked_acting_for(decoded[_ACTING_FOR])
    except ValueError as exc:
        msg = f"a request's acting_for is refused: {exc}"
        raise UndecodableFrameError(msg) from exc


def connect_payload(*, client: str, credential: str | None = None) -> dict[str, Any]:
    """Build the client's half of the handshake (ADR-0084 §2).

    The **credential field is optional on the wire**: "on this transport a
    conforming client either omits the member or sends it empty, and both are
    accepted" (ADR-0084 §2). Which listener the frame is bound for decides what
    belongs there, and the member's shape is the same either way — which is why
    ADR-0124 §9 bumps no version for the remote listener.

    Args:
        client: A free-form name for logs — ``assistant-cli``.
        credential: Omitted on the loopback transport, where a non-empty value is
            refused by the server (ADR-0084 §2); carried on the remote transport,
            where a connect without one is refused (ADR-0124 §7).

    Returns:
        The connect payload's members.

    **The client identifier is refused rather than trimmed**, where the *build*
    identifier below is trimmed. The two are not alike: a build identifier is
    ``__version__``, so refusing it would break every connect on a deployment whose
    version string grew, while a client name is this caller's own literal and an
    over-long one is a programming error worth reporting.

    Raises:
        ValueError: If the identifier or the whole payload exceeds ADR-0085 §8d's
            bounds, which is a configuration fault "on the side that would send it
            rather than a frame to send".
    """
    if len(client.encode("utf-8")) > MAX_IDENTIFIER_BYTES:
        msg = (
            f"a client identifier of {len(client.encode('utf-8'))} bytes is over the "
            f"{MAX_IDENTIFIER_BYTES}-byte bound ADR-0085 §8d fixes"
        )
        raise ValueError(msg)
    payload: dict[str, Any] = {CONNECT_VERSION: PROTOCOL_VERSION, CONNECT_CLIENT: client}
    if credential is not None:
        payload[CONNECT_CREDENTIAL] = credential
    _check_connect_payload(payload, sender="the client")
    return payload


def connect_ack_payload(*, build: str, max_frame_bytes: int) -> dict[str, Any]:
    """Build the server's half of the handshake (ADR-0084 §2, §3).

    ``max_frame_bytes`` is the third job the handshake does, "and it is the one
    that would have been most annoying to retrofit: without a connect exchange
    there is nowhere to publish a server-side limit, and every client would have to
    discover it by being refused." The server's value is authoritative and **the
    client enforces the number it was told** rather than one of its own.

    ``ready`` is always true here, and that is ADR-0083 §14.2 rather than a
    constant: the listener does not accept until step 6, so a connection that got
    far enough to be answered is a connection to a hub that is ready.

    Args:
        build: This build's identifier, for an operator reading two logs.
        max_frame_bytes: The hub's effective maximum frame size.

    Returns:
        The connect reply's members.

    Raises:
        ValueError: If the payload exceeds ADR-0085 §8d's 256-byte bound.
    """
    payload: dict[str, Any] = {
        ACK_VERSION: PROTOCOL_VERSION,
        ACK_BUILD: _bounded(build),
        ACK_READY: True,
        ACK_MAX_FRAME_BYTES: max_frame_bytes,
    }
    _check_connect_payload(payload, sender="the hub")
    return payload


def _bounded(identifier: str) -> str:
    """Trim a build identifier to ADR-0085 §8d's 64 **bytes**, not 64 characters.

    A character count is the tempting spelling and the wrong one: the bound exists
    so the reply fits inside the frame-size floor, and a floor is measured in bytes.
    Trimmed rather than refused because this value is ``__version__`` — refusing it
    would make every connect fail on a deployment whose version string grew, which
    is a worse answer than a shortened identifier in a log line.
    """
    encoded = identifier.encode("utf-8")[:MAX_IDENTIFIER_BYTES]
    return encoded.decode("utf-8", errors="ignore")


def _check_connect_payload(payload: dict[str, Any], *, sender: str) -> None:
    """Hold either handshake payload to ADR-0085 §8d's aggregate bound.

    Stated over the payload rather than member by member because that is what
    closes: "a member nobody thought about cannot silently widen either handshake
    frame past the floor, because the aggregate is what is checked, on both sides."
    """
    size = len(encode_projection(payload))
    if size > CONNECT_PAYLOAD_BYTES:
        msg = (
            f"{sender}'s connect payload encodes to {size} bytes, over the "
            f"{CONNECT_PAYLOAD_BYTES}-byte bound ADR-0085 §8d fixes so the frame-size "
            f"floor holds; shorten the identifier"
        )
        raise ValueError(msg)


def _refuse_an_oversized_handshake(payload: dict[str, Any], *, member: str) -> None:
    """Refuse a *received* handshake payload the contract does not admit (§8d).

    **The bound binds the reader as well as the writer, and the asymmetry is what
    made this worth closing.** ADR-0085 §8d states it flatly — "each
    connect-exchange payload — the request and the reply alike — is at most 256
    bytes encoded" — and this module already refuses to *build* one that exceeds
    it. A reader that accepted what the contract forbids would be more permissive
    than the contract on the one exchange whose whole job is to bound itself, and
    would let a peer spend up to ``hub_max_frame_bytes`` on a frame that has told
    the hub nothing yet: the cheapest state for a misbehaving peer to accumulate,
    which is precisely what §3's pending-handshake ceiling exists to bound.

    **It closes rather than answering with a typed error**, which is the narrow
    reading of ADR-0084 §3: a decoded frame gets a typed error "provided it is not
    itself a violation of the connection's own rules", and a handshake that
    overruns the handshake's own bound is one. Inventing a code for it would be
    this lane adding vocabulary to a ratified list.

    Raises:
        UndecodableFrameError: If the payload, or its identifier member, is over
            the bound.
    """
    size = len(encode_projection(payload))
    if size > CONNECT_PAYLOAD_BYTES:
        msg = (
            f"a connect-exchange payload of {size} bytes is over the "
            f"{CONNECT_PAYLOAD_BYTES}-byte bound ADR-0085 §8d fixes"
        )
        raise UndecodableFrameError(msg)
    identifier = payload.get(member)
    if isinstance(identifier, str) and len(identifier.encode("utf-8")) > MAX_IDENTIFIER_BYTES:
        msg = (
            f"a connect-exchange {member} identifier is over the "
            f"{MAX_IDENTIFIER_BYTES}-byte bound ADR-0085 §8d fixes"
        )
        raise UndecodableFrameError(msg)


class _AbsentMember:
    """The type of :data:`_ABSENT`, so that "not there" has a type of its own."""

    __slots__ = ()

    def __repr__(self) -> str:
        """Name it for a traceback; it never reaches a wire frame or a log line."""
        return "<absent>"


#: What :func:`_read_connect_members` reports for a connect member that **is not
#: there**, as distinct from one that is there and is JSON ``null``.
#:
#: **The two are different frames and ADR-0124 §7 gives them different answers**,
#: so ``dict.get``'s ``None`` cannot stand for both: §7 refuses an "absent or empty"
#: credential with ``credential_required``, and a member "present and… not a
#: string" — which a ``null`` is — "as a credential that did not verify". A reader
#: that collapses them tells an operator its client sent *no* credential when it
#: sent a malformed one, which is exactly the distinction §7 requires "in the error
#: it returns **and in what the hub logs**".
_ABSENT: Final = _AbsentMember()


def _read_connect_members(payload: object) -> tuple[int, str, object]:
    """Read the members every connect frame carries, whichever listener it reached.

    Everything up to the credential is the same on both transports, and ADR-0124
    §9 rests on its being so: "the remote listener adds no member to the connect
    exchange, changes no frame's encoding… A peer at version 2 on either listener
    exchanges exactly the frames it exchanges today." One reader is what makes that
    a property of the code rather than of two implementations that agree today.

    **The 256-byte bound is applied here, first**, which is what ADR-0124 §7 relies
    on when it says the width "is already bounded and nothing new is needed for
    it": an oversized credential is refused as an oversized handshake and never
    reaches either transport's credential rule.

    Args:
        payload: The connect frame's payload, as decoded.

    Returns:
        The version, the client identifier, and the credential member exactly as
        it was decoded — or :data:`_ABSENT` where the frame carries no such member.
        **A present ``null`` comes back as ``None``**, which is a different frame
        from one that omits the member and, on the remote listener, a different
        refusal (ADR-0124 §7).

    Raises:
        UndecodableFrameError: If the payload is not an object, is over ADR-0085
            §8d's bound, or is missing a required member.
    """
    if not isinstance(payload, dict):
        msg = f"a connect payload must be an object, got {type(payload).__name__}"
        raise UndecodableFrameError(msg)
    _refuse_an_oversized_handshake(payload, member=CONNECT_CLIENT)
    version = payload.get(CONNECT_VERSION)
    if not isinstance(version, int) or isinstance(version, bool):
        msg = "a connect payload's version must be an integer"
        raise UndecodableFrameError(msg)
    client = payload.get(CONNECT_CLIENT)
    if not isinstance(client, str):
        msg = "a connect payload must name its client"
        raise UndecodableFrameError(msg)
    return version, client, payload.get(CONNECT_CREDENTIAL, _ABSENT)


def read_connect(payload: object) -> tuple[int, str]:
    """Read a **loopback** connect payload, applying ADR-0084 §2's credential rule.

    ADR-0124 §7 leaves this rule exactly where it was: "ADR-0084 §2's rule is
    unchanged on the loopback transport: there a non-empty credential is still
    refused with ``credential_not_supported``. The two listeners hold opposite
    rules, and a hub running both applies each rule to its own listener."

    Args:
        payload: The connect frame's payload, as decoded.

    Returns:
        The version the client claims, and its identifier.

    Raises:
        UndecodableFrameError: If the payload is not an object, is over ADR-0085
            §8d's bound, or is missing a required member. These close the
            connection; they do not earn a reply.
        CredentialNotSupportedError: If the credential member carries something.
            "Accepting-and-ignoring is the alternative and it is the dangerous one:
            a client that presents a credential and is admitted has been told, by
            admission, that its credential was checked. Nothing on this transport
            checks anything." This one *is* reported before the close, being "a
            member of an envelope that parsed" (ADR-0084 §3).
    """
    version, client, credential = _read_connect_members(payload)
    # **A present ``null`` stays on the "carries nothing" side here**, which is
    # where this reader has always put it, and ADR-0124 §7 is why it stays: "ADR-0084
    # §2's rule is unchanged on the loopback transport", and that rule refuses a
    # **non-empty** credential. A ``null`` is not a non-empty credential — it is a
    # client saying it has none — so refusing it would be this module widening a rule
    # the same section froze. The remote listener's opposite answer is not a
    # contradiction: §7 gives it a type rule *and* a code of its own, and neither
    # exists on this transport.
    if credential not in (_ABSENT, None, ""):
        msg = (
            "this transport carries no credential, and admitting one would tell the client "
            "its credential had been checked when nothing checked anything; the 0600 bit on "
            "the socket is what restricts connection here"
        )
        raise CredentialNotSupportedError(msg)
    return version, client


def read_remote_connect(payload: object) -> tuple[int, str, str]:
    """Read a **remote** connect payload, applying ADR-0124 §7's credential rules.

    The inversion of :func:`read_connect`, and one principle stands behind both —
    ADR-0084 §2's own: **admission never asserts a check that did not happen.**

    **The type rule is here rather than at the verifier, because the connect
    payload is untrusted decoded JSON.** ADR-0124 §7: on loopback "an object, a
    boolean or a number is already refused and the question never arises. On the
    remote listener the same value would otherwise reach a verifier written for
    text, and three implementations could diverge three ways: an uncaught type
    error that closes the connection with no refusal, a hash over some
    serialisation of the object, or a generic refusal."

    **Absent and malformed are different refusals and that is deliberate.** An
    absent or empty member is "refused, with a distinct error naming the reason";
    a present member that is not a well-formed credential "is refused as a
    credential that did not verify", which is the same answer a wrong credential
    gets — so a peer learns nothing from the shape of its own mistake that it
    could not learn by guessing.

    **A present ``null`` is on the malformed side of that line, and it is the one
    place the distinction is easy to lose.** ``null`` is *present* and is *not a
    string*, which is §7's own wording for the rejected arm; only a member that is
    not there at all — or is the empty string — is the required arm. The two look
    alike through ``dict.get``, which answers ``None`` for both, so the member is
    read against :data:`_ABSENT` instead. Getting it wrong is fail-closed either way
    — both codes refuse and close — but it tells an operator debugging a
    non-conforming client that it sent *no* credential when it sent a malformed one,
    and §7 requires the reasons distinguished "in the error it returns **and in what
    the hub logs**".

    Args:
        payload: The connect frame's payload, as decoded.

    Returns:
        The version the client claims, its identifier, and a credential already
        known to be a well-formed value of the scheme (ADR-0124 §6).

    Raises:
        UndecodableFrameError: As :func:`read_connect`.
        CredentialRequiredError: If the credential member is absent or empty.
        CredentialRejectedError: If it is present and is not a string — ``null``
            included — or is a string that is not a well-formed value of the
            scheme. The value is discarded here and never reaches a verifier.
    """
    version, client, credential = _read_connect_members(payload)
    if credential is _ABSENT or credential == "":
        msg = (
            "this listener admits a device on two facts and a credential is one of them; "
            "a connect carrying none is refused rather than admitted on the overlay's "
            "membership alone, which is a decision the owner never made at this hub"
        )
        raise CredentialRequiredError(msg)
    if not isinstance(credential, str) or not is_well_formed(credential):
        msg = (
            "a connect frame's credential is not a value this hub could have minted, so it "
            "is refused as one that did not verify; check that the whole credential the "
            "enrolment printed was pasted, and re-enrol the device if it was lost"
        )
        raise CredentialRejectedError(msg)
    return version, client, credential


def read_connect_ack(payload: object) -> tuple[int, int]:
    """Read the server's connect reply.

    Args:
        payload: The reply frame's payload, as decoded.

    Returns:
        The version the hub claims, and its effective maximum frame size.

    Raises:
        UndecodableFrameError: If the payload is not an object or is missing a
            required member.
        ProtocolError: If the hub reports itself not ready, which cannot happen
            through a listener that only accepts after ADR-0083 §3's step 6 and is
            therefore reported rather than assumed away.
    """
    if not isinstance(payload, dict):
        msg = f"a connect reply must be an object, got {type(payload).__name__}"
        raise UndecodableFrameError(msg)
    _refuse_an_oversized_handshake(payload, member=ACK_BUILD)
    version = payload.get(ACK_VERSION)
    frame_bytes = payload.get(ACK_MAX_FRAME_BYTES)
    ready = payload.get(ACK_READY)
    if not isinstance(version, int) or isinstance(version, bool):
        msg = "a connect reply's version must be an integer"
        raise UndecodableFrameError(msg)
    if not isinstance(payload.get(ACK_BUILD), str):
        # ADR-0084 §2 requires the reply to carry one, and it is the only thing in
        # the exchange that tells an operator reading two logs which build answered.
        msg = "a connect reply must name the build that answered"
        raise UndecodableFrameError(msg)
    if not isinstance(frame_bytes, int) or isinstance(frame_bytes, bool):
        msg = "a connect reply must carry the hub's effective maximum frame size"
        raise UndecodableFrameError(msg)
    if not MIN_FRAME_BYTES <= frame_bytes <= MAX_FRAME_BYTES:
        # **A published limit outside its own legal range is worse than useless.**
        # The client enforces the number it was told (ADR-0084 §3), so a reply of
        # ``0`` would make the contract limit negative and every ordinary argument
        # would be refused as oversized — a malformed handshake misreported as the
        # caller's fault. The bounds are the ones the setting itself carries:
        # ADR-0085 §8d's floor and what the 4-byte prefix can express.
        msg = (
            f"a connect reply advertises a maximum frame size of {frame_bytes} bytes, "
            f"outside the [{MIN_FRAME_BYTES}, {MAX_FRAME_BYTES}] range a hub may serve"
        )
        raise UndecodableFrameError(msg)
    if ready is not True:
        msg = "the hub answered the handshake but reports that it is not ready to serve"
        raise ProtocolError(msg)
    return version, frame_bytes
