"""The promoted engine surface is closed under ``core`` (ADR-0085 §5).

ADR-0084 §4 bounds the promoted set by "the *transitive closure* of what the
Protocol's methods name, not just the types they return", and gives the mechanical
reason: promote a type while something its fields reach stays in `orchestration`,
and ``core`` imports `orchestration`, which golden rule 2 forbids and
``lint-imports`` fails.

**``lint-imports`` catches that one type at a time and only once someone writes the
import.** This catches it as a property: it walks the declared field graph out from
every signature on it and asserts every type it reaches is declared in
``core.types``. A type left behind fails here naming itself, rather than as an
architecture violation several edits later.

**It is a walk rather than a list, deliberately.** ADR-0085 §4c records what
happened to the one field list that ADR: it was falsified in a single review round,
having missed ``MemoryBase.id`` and ``Provenance.evidence`` — "a rule over 'every
string' survives, and a list of fields rots". The same argument applies one level
up, so the closure is checked by walking rather than by an enumeration this module
would have to maintain. The names the corpus has promoted are asserted *reachable*,
which is a different claim: it catches a type an ADR promoted and an implementation
forgot, and it cannot go stale in the direction that matters, because a type nobody
reaches is caught by the walk being closed.

**The set the corpus has promoted is now two ADRs' and not one's.** ADR-0085 §5
gathered twenty-four for fifteen methods; ADR-0102 §3 adds ``GrantableSource`` for
the four grant operations, and §13 applies ADR-0070 §1's test to ADR-0085 §1's "and
nothing else" and concludes no supersession is owed — what that exclusion excludes
is *lifecycle*, named in the paragraph it introduces, and the closed graph the
title claims is a property of the **types** rather than of the method count.
ADR-0102 §3 shows the walk from ``GrantableSource`` terminating in ``core`` on
every branch, and the assertions below are what check that claim rather than take
it.
"""

from __future__ import annotations

import inspect
import typing
from collections.abc import AsyncIterator, Collection, Sequence
from types import UnionType
from typing import Final, get_args, get_origin, get_type_hints

import pytest
from pydantic import BaseModel

from ai_assistant.core import protocols as protocols_module
from ai_assistant.core import types as core_types
from ai_assistant.core.protocols import AssistantEngine

#: ``core/protocols.py`` imports the promoted types under ``TYPE_CHECKING``, so the
#: names in its annotations are not in its module globals at runtime. Resolving them
#: needs ``core.types``' namespace handed in explicitly — and, since ADR-0173 §4 put
#: a method returning an async iterator on the surface, that name too, and since
#: ADR-0429 §10 typed ``create_person``'s argument as a collection, ``Collection``.
_NAMESPACE: Final = {
    **vars(core_types),
    **vars(protocols_module),
    "AsyncIterator": AsyncIterator,
    "Collection": Collection,
}

#: What the corpus has promoted, ADR by ADR. **The opening total is deleted rather
#: than refreshed**: the set below is the roster and ``len(PROMOTED)`` is a fact the
#: tree carries, while the numeral that stood here had gone stale by four before this
#: change and would have gone stale by five with it (`CONTRIBUTING.md` -> "No state
#: claims in living documents"). The per-ADR ordinals below are not that kind of
#: claim — each names *which* entry an ADR added, which is what a reader checking a
#: promotion against its ADR needs.
#:
#: Twenty-four were ADR-0085 §5's own walk:
#: thirteen from ``engine.py`` (of which ``BeliefSummary`` is new, §4a), six from
#: ``questions.py``, one from ``runner.py``, one from ``loop.py``, two from
#: ``observation.py`` and one from ``conversations.py``; ADR-0285 §2 removed the two
#: from ``observation.py`` with the ``observe`` method. The next is
#: ADR-0102 §3's ``GrantableSource``, which the four grant operations name. The last
#: eight are ADR-0130 §9's, which the five notification operations name: the held
#: record, the candidate it carries, the two enumerations naming a ruling, the
#: standing-preferences value, its per-class row, the reach level that row holds, and
#: the quiet window. §9 promotes them by requiring the five methods to be
#: ``AssistantEngine`` members — "These are contract surface, because
#: ``AssistantEngine`` is a Protocol in ``core/protocols.py``" — so the same walk
#: that caught ``GrantableSource`` is what makes them checkable rather than asserted.
#:
#: The thirty-fourth is ADR-0131 §4's ``NotificationDelivery``, which
#: ``next_notification`` returns: the wrapper that pairs one delivery attempt's
#: identifier with the candidate ADR-0130 already promoted. Its own §4 declares the
#: model field by field for the reason ADR-0085 §3 spells out every signature —
#: "this block is what an implementation is generated from" — and it nests
#: ``NotificationCandidate``, so the walk terminates in types already here.
#: ``NotificationEnqueue`` is deliberately **not** among them: ADR-0131 §3b puts it
#: on ``NotificationOutbox``, which §3b rules "is **not** on ``AssistantEngine`` and
#: nothing it carries crosses the wire", so it is `core` surface that this walk is
#: right not to reach.
#:
#: The last three are ADR-0151 §4's, which the five connection operations name: the
#: two-member provisioning state, the live record, and the act. §4 fixes the set at
#: three and says why the fourth was refused — a ``ConnectionActKind`` enum
#: discriminating a provisioning act from a removal would encode what
#: ``ConnectionAct.account`` being absent already says unambiguously, on a surface
#: whose size is a contract clause, and an enum is the shape that invites the third
#: member ADR-0149 §5 forbids.
#:
#: ``SecretValue`` is **not** among them and its absence is the contract rather than
#: an omission (ADR-0151 §6): it is an ``Annotated`` alias over ``SecretStr``, it is
#: reached only as an *argument* and never as a field of any promoted model, and
#: ADR-0087's canonical projection is deliberately not extended to it. No response
#: on this surface carries a credential value or any value derived from one.
#:
#: The thirty-eighth was ADR-0173 §2's ``ReplyChunk``, which ``converse_streaming``
#: yielded before its terminal ``TurnOutcome``; ADR-0293 §11 retired that method, so
#: no method reaches it and it is no longer named here. §2 declares it member by member — one
#: member, ``text``, and a stated refusal of the two a reader expects, a sequence
#: number and a final-frame flag — so the walk terminates in ``core`` immediately.
#: It is reached through the *union inside* an ``AsyncIterator``, which is the first
#: annotation on this surface the walk has had to go through two parameterised forms
#: to reach; that it arrives is what makes ADR-0173 §4's return type checkable here
#: rather than asserted.
#:
#: ``SourceGrant`` and ``GrantScope`` are **not** here and that is not an omission:
#: they predate this block (ADR-0097 §2) and are ``core`` leaves the walk terminates
#: at, exactly as :func:`_declared_by_this_change` sorts them.
#:
#: ``SourceReadRecord`` and ``ReadOutcome`` are **not** here for that same reason and
#: it is worth saying, because they are the first types the walk reaches through a
#: method ADR-0186 §10 added rather than through one that predates the block. They
#: are ADR-0185 §12's, declared ahead of :data:`~ai_assistant.core.types.DEFAULT_PAGE_SIZE`
#: in source order, so :func:`_declared_by_this_change` already sorts them as leaves
#: — which is the whole of the test and not a loophole: ADR-0085 §5's property is
#: that ``core`` is closed under its own field graph, and a type declared in
#: ``core.types`` before this block was already inside that closure the day it
#: landed. Listing them here would assert their reachability twice while leaving
#: ``SourceGrant`` asserted once, for no difference in what is checked.
#:
#: The thirty-ninth is ADR-0189 §3's ``Warrant``, which ``Retirement.warrant``
#: names: the standing a retired record is held with, whether its warrant rests on
#: recorded external content, and the attestation on the attested band. It is the
#: one genuinely new type in that decision — ADR-0189 §2's other six additions are
#: fields on models already here, and the ``Attestation`` three of them carry was
#: already inside this closure through ``TurnResult.memories -> MemoryRecord ->
#: Provenance``, which is why §2 could project it whole at no cost to the graph.
#: The walk reaches it through **two** optional hops, ``Question.retires ->
#: Retirement.warrant``, and terminates immediately: ``BeliefBand``, ``bool`` and
#: ``Attestation`` are all already here.
#: The fortieth and forty-first are ADR-0192 §4's ``RecordedInvocation`` and the
#: ``ToolInvocation`` it carries: the row this system writes when it spends an
#: authorisation on an act, joined to the tool identifier, the capability and the
#: egress boolean its decision fixes. The walk reaches them through
#: ``recent_invocations`` and ``export_invocations``, and it terminates there —
#: ``ToolOutcome``, ``ToolFailureKind`` and ``ToolCost`` are all already inside this
#: closure through ``StepOutcome`` and ``ToolDefinition``, and the row carries
#: nothing else.
#:
#: The forty-second and forty-third are ADR-0194 §5's ``SpendTotal`` and the
#: ``SpendPeriod`` it names: what one calendar period has cost, its bounds, the
#: offsets in force at them, and the ceiling and currency configured for it. The
#: walk reaches them through ``spend_totals`` and terminates there — ``Decimal``,
#: ``timedelta``, ``UtcInstant`` and ``EncodableText`` are scalars ADR-0087 §2c
#: spells rather than promoted models, and the row carries nothing else.
#: ``SpendAdmissionHandle`` is **not** here and its absence is decided rather than
#: overlooked: ADR-0194 §5 makes the handle opaque and confines it to the seam
#: between the invoker and its gate, so it "reaches no record, no surface and no
#: wire frame" and no adapter, engine or client ever holds one.
#:
#: **The paired lane owed the placement and this one owes the entry**, which is the
#: mechanism working rather than two lanes remembering. They are declared *after*
#: :data:`~ai_assistant.core.types.DEFAULT_PAGE_SIZE`, so
#: :func:`_declared_by_this_change` counts them and
#: :func:`test_the_promoted_set_is_the_one_the_adrs_gathered` failed the moment the
#: walk reached them — the failure this lane resolved by adding them here. Declared
#: ahead of that boundary they would have been sorted as pre-existing leaves and
#: this check would never have asked.
#:
#: The last four are ADR-0197 §8's — ``RoutedOperation``, which ``TurnOutcome.routed``
#: names, and the three values it carries: ``RoutableOperation``, ``RouteOutcome`` and
#: the ``OperationConfirmation`` a routed park is answered through. The walk reaches
#: them through ``converse`` and ``resume`` alike, and terminates immediately:
#: ``ContinuationToken`` is already here, and ``RoutedListing``'s seven arms are
#: ``Belief``, ``Question``, ``PermissionDecision``, ``RecordedInvocation``,
#: ``SourceGrant``, ``SourceReadRecord`` and ``SpendTotal`` —
#: every one of them already inside this closure, which is exactly what ADR-0197 §8
#: means by "it mints no payload type of its own".
#:
#: ``RoutedOperationRecord`` and ``RouteApproval`` are **not** here, and their absence
#: is ADR-0197 §9 rather than an omission: that section mints the routing trail's row
#: and gives ``AssistantEngine`` **no method** for it, so nothing on this surface
#: returns one and the walk is right not to reach it. Both have since left ``core``
#: with the routing trail (ADR-0309 §5).
#:
#: The two after those are ADR-0200's — the ``SpokenAudio`` and ``SpokenAudioFormat``
#: a recording and a rendering are carried as. ``SpokenTurn``, which ``converse_spoken``
#: returned, left this roster with that member (ADR-0313 §3:1); the walk now reaches
#: ``SpokenAudio`` through ``receive``'s ``SpeechChannelPayload`` and through
#: ``NotificationDelivery.spoken``. ``SpokenAudio`` carries exactly two members —
#: ``SpokenAudioFormat``, a closed ``StrEnum``, and ``Base64Audio``, which is an
#: ``Annotated`` refinement of a scalar rather than a promoted model and so is a leaf
#: ADR-0087 §2c already spells.
#:
#: ``SpeechFailure`` is **not** here: it crossed only inside
#: ``TranscriptionFailedError``, an *exception*, which left with ``converse_spoken``
#: (ADR-0313 §3:1), and no method's return type reaches it.
#:
#: ``ConversationInputOptions`` and ``SpokenChannelResult`` left with spoken
#: conversation too (ADR-0313 §4:2, §4:6): ``ChannelInput`` no longer names the one and
#: ``ChannelOutcome`` no longer names the other.
#:
#: ``SpokenRendering`` is ADR-0206 §6's, reached through the ``spoken_rendering``
#: member it gives ``NotificationDelivery``, and it is the second type this roster
#: gains through that already-promoted wrapper. It is a closed ``StrEnum`` whose four
#: serialized values §6 fixes by name, so the walk terminates at it immediately — the
#: shape ``SpokenAudioFormat`` already has here. The member beside it, ``spoken``, is
#: a ``SpokenAudio | None``, and ``SpokenAudio`` is already on this roster, so the
#: rest of ADR-0206 §6's addition reaches no type this list did not already name.
#:
#: ADR-0225 §10's three archive types — ``TranscriptEntry``, ``TranscriptHit`` and
#: ``TranscriptArchiveSize`` — were on this roster until ADR-0287 §3 removed the seven
#: methods that returned them, and with those methods no member of the surface reaches
#: them.
#:
#: Two more are ADR-0244 §9's and §11's — ``ReadAnswerOutcome``, which
#: ``TurnOutcome.read_answer`` names, and ``ReadCancellation``, which ``cancel_read``
#: returns. Both are closed ``StrEnum``\ s, so the walk terminates at each immediately.
#:
#: **``ParkedRead`` and ``ParkedReadDisposition`` are not here, and their absence is
#: ADR-0244 §4 rather than an omission.** A park never crosses the wire: what a surface
#: is handed is the ``Confirmation`` assembled from it, and §4 is explicit that "the
#: goal, the plan and the conversation's history are not part of the question and no
#: surface is given them". Nothing on this surface returns a ``ParkedRead`` or names
#: one in an argument, so the walk is right not to reach it — which is the same split
#: ADR-0225 §10 makes for the two archive Protocols one paragraph up. What ADR-0244
#: does put on an already-promoted type is ``Confirmation.read``, whose ``ReadKind`` is
#: already inside this closure through ``TurnResult.plan -> ActionPlan.read_request``.
#:
#: The last nine are ADR-0250's. Four are reached through ``TurnOutcome``'s four new
#: members (§5) — ``GoalEngagement`` with the ``EngagementDisposition`` it names,
#: ``Clarification``, ``ReferenceOutcome`` and ``GoalDisambiguation``. One is reached
#: through ``converse``'s ``reference`` keyword (§11),
#: ``TurnReference``, which is the first type this roster gains through an *argument*
#: since ``SpokenAudio``. And the last three are the three operations §§12 and 15
#: promote: ``GoalSummary``, which ``goals`` returns and which nests the
#: ``Clarification`` already named; ``ClarificationWithdrawal``; and
#: ``GoalAbandonment``. The walk terminates at every one of them at once —
#: ``Identifier``, ``NonBlankEncodableText``, ``UtcInstant``, ``int`` and ``bool`` are
#: scalars ADR-0087 §2c spells, and ``GoalStatus`` is a closed ``StrEnum`` already
#: inside this closure through ``TurnResult.goal``.
#:
#: **``GoalQuestion``, ``GoalCandidates``, ``GoalCandidacy``, ``CandidateGoal``,
#: ``GoalAssociation``, ``AssociationVerdict``, ``GoalQuestionDisposition`` and
#: ``ProposedQuestion`` are not here, and their absence is ADR-0250's own split
#: rather than an omission.** The first two are ``PlanStore``'s records and the next
#: four are ``GoalAssociator``'s value, and neither Protocol is on this surface —
#: exactly the split ADR-0225 §10 makes for the two archive Protocols. What a surface
#: is handed instead is the ``Clarification`` assembled from a question (§10), which
#: carries the id, the text and the deadline and nothing else; and a candidacy reaches
#: no client at all, which is the containment §4 buys. ``ProposedQuestion`` rides
#: ``ProposedUnderstanding`` on the ``Planner`` seam, which is likewise not on this
#: surface.
#:
#: **ADR-0264 §7's three are here**, and they reach the surface the way ADR-0242 §9's
#: ``SearchNotServiced`` does: ``TurnOutcome`` gains ``outbound_statement``, and the
#: walk then reaches the model and the two vocabularies it carries. §4 and §5 are what
#: promotes them — the value is what a rendering surface builds its statement from, so
#: it is contract surface by the same route every other member of this roster is.
#:
#: **ADR-0261 §7's ``DriveWithheld`` is here, by that same route.** ``TurnOutcome``
#: gains ``drive_withheld`` and the walk reaches the closed seven-member vocabulary it
#: carries — a surface renders one fixed statement per member beside the reply
#: (ADR-0242 §9's construction), so it is contract surface exactly as ``OutboundReach``
#: is. **``GoalSummary.effect_in_flight`` and ``GoalAbandonment``'s fourth member add
#: nothing to this roster**: a ``bool`` is a scalar ADR-0087 §2c spells, and the
#: enumeration is already named above. And **``ClaimRefused`` is not here and is not an
#: omission** — it is an error class, which crosses as ADR-0085 §10a's payload rather
#: than as a field of any promoted type, so no walk of these signatures reaches it.
#:
#: **``EpisodeResponseKind`` left this roster with ADR-0284 §4:1**, which removes it
#: together with the two fields that carried it — ``EpisodeProcessingRecord.response_kind``
#: and ``EpisodeSummary.response_kind`` — so the walk no longer reaches it.
#:
#: **ADR-0309 §5:1 takes twenty-four off this roster**, and the paragraphs above that
#: name them are their history. ``converse``, ``resume``, ``cancel_read`` and
#: ``pending_confirmations`` were the only members that returned a ``TurnOutcome``, a
#: ``Confirmation`` or a ``ReadCancellation``, or took a ``ContinuationToken`` or a
#: ``TurnReference``, and ADR-0313 §4:6 takes ``TextChannelResult`` out of
#: ``ChannelOutcome`` with ``converse``. So the walk reaches none of ``TurnOutcome``,
#: ``TurnResult``, ``StepOutcome``, ``Disposition``, ``Confirmation``,
#: ``ContinuationToken``, ``TurnReference``, ``ReadAnswerOutcome``,
#: ``ReadCancellation``, ADR-0197 §8's four routed types, ADR-0250's
#: ``GoalEngagement``, ``EngagementDisposition``, ``ReferenceOutcome`` and
#: ``GoalDisambiguation``, ADR-0264 §7's three outbound types, ADR-0261 §7's
#: ``DriveWithheld``, ``TextChannelResult``, or the two text reply declarations, which
#: only ``TextChannelResult``'s ``TurnOutcome`` reached. They are no longer contract
#: surface, and the types lanes have since retired them from ``core``.
#:
#: **ADR-0309 §5:1 and ADR-0313 §5:1 take eleven more off it.** ``goals``,
#: ``withdraw_clarification`` and ``abandon_goal`` were the only members carrying
#: ``GoalSummary``, its ``Clarification``, ``ClarificationWithdrawal`` and
#: ``GoalAbandonment``; ``questions``, ``interrupted_questions``, ``answer`` and
#: ``forget_question`` the only ones carrying ``Question``, ``QuestionState``,
#: ``Retirement``, ``Warrant``, ``AnswerKind``, ``AnswerOutcome`` and
#: ``SuccessorLink``. ``standing_authorizations`` and ``revoke_authorization``
#: carried ``AuthorizationView`` and ``AuthorizationSettlement``, which this roster
#: never named, and ``grantable_decisions`` and ``establish_recipient_grant`` carried
#: nothing a member that stays does not. The types lanes have since retired the eleven
#: from ``core``.
PROMOTED: Final[frozenset[str]] = frozenset(
    {
        "EpisodeCaptureReport",
        "EpisodePage",
        "EpisodeSummary",
        "EpisodePosition",
        "EpisodeChunk",
        "ProcessingStatus",
        "ChannelIdentity",
        "NewConversation",
        "TextChannelPayload",
        "SpeechChannelPayload",
        "ChannelContextItem",
        "ChannelContext",
        "ChannelInput",
        "SpokenReply",
        "InformationalEventResult",
        "ChannelResult",
        "SpokenRendering",
        "SpokenAudio",
        "SpokenAudioFormat",
        "SpendTotal",
        "SpendPeriod",
        "ToolInvocation",
        "RecordedInvocation",
        "SupportView",
        # ADR-0345 §12:4: where and when a memory marked as the assistant's statement
        # was said, carried on both projections.
        "StatementCitation",
        "BeliefSummary",
        "Belief",
        "ConversationSummary",
        "ConversationDigest",
        "GrantableSource",
        "HeldNotification",
        "NotificationCandidate",
        "NotificationDelivery",
        "NotificationCondition",
        "NotificationDispositionKind",
        "NotificationPreferences",
        "ClassReach",
        "NotificationReach",
        "QuietWindow",
        "ProvisioningState",
        "ConnectedAccount",
        "ConnectionAct",
        # ADR-0289 §4's nine story methods, and the types they carry. A store-side
        # type no method returns — ``StoryEntry``, ``StoryViewPage`` — is not here,
        # because the walk does not reach it.
        "StoryMember",
        "StoryMemberKind",
        "StoryActor",
        "StoryChange",
        "StoryHeader",
        "StoryOutcome",
        "StoryRefusal",
        "StoryRefusalReason",
        "StoryView",
        "StoryMemberView",
        "StoryLogPage",
        "StoryLogLine",
        "StoryPage",
        # ADR-0302 §3's ``decided`` line, which the story log carries: the flag it
        # answers, by identity, and the outcome.
        "StoryFlagName",
        "StoryFlag",
        "StoryFlagKind",
        "StoryDecision",
        # ADR-0300 §8's four story commands, and the types they carry: the summary as
        # the owner is shown it with its lines and notes, a note's outcome and its
        # summary refusal, and where the matter stands. ``StorySummaryState`` and the
        # version log stay store-side, because no method returns them. ADR-0304 §2
        # renamed them from the page to the summary.
        "StorySummaryView",
        "StorySummaryViewNote",
        "StorySummaryLine",
        "StoryNote",
        "StoryNoteAuthor",
        "StoryNoteOutcome",
        "StorySummaryRefusal",
        "StorySummaryRefusalReason",
        "StoryStanding",
        "StoryStandingEffect",
        "StoryEffectState",
        "StoryStandingEpisode",
        "StoryStandingEarlier",
        "StoryRelated",
        "StoryRelation",
        # ADR-0293 §11's chat space, and the types it carries. Declared beside the
        # conversation store that holds them, so the walk meets them as leaves; named
        # here so that a member no method reaches fails rather than goes unnoticed.
        # The five change kinds are not named: ``ChatChanges`` carries them through the
        # ``ChatChange`` type alias, which the walk does not expand.
        "UserMessage",
        "ChatDevice",
        "DeviceAccess",
        "MessageReceipt",
        "SendOutcome",
        "TranscriptPage",
        "TranscriptMessage",
        "DeletedMessage",
        "MessageAuthor",
        "ChatChanges",
        "ConversationState",
        "ActivationEnding",
        # ADR-0329 §18:2's read of the pending candidates, and the one type it returns:
        # a candidate by its episode and its fact (§18:1), which is no memory.
        "PendingCandidate",
        # ADR-0338 §8:1's eight person-model members, and the types they carry: the
        # panel's read of a person's model with its slot, what the slot left out and the
        # suggestions as the panel shows them, and what a panel's write did — built from
        # lane 1's person-model types (§10:4), which the walk reaches through them.
        "PersonModelView",
        "KeptMemoryView",
        "LeftOutMemory",
        "LeftOutReason",
        "SuggestionView",
        "StalePinView",
        "StyleMarkView",
        "PersonModelList",
        "PersonModelEdit",
        "PersonModelEditRefusal",
        "Person",
        "PersonRole",
        "Profile",
        "ProfileField",
        "ProfileChange",
        "PersonModelAct",
        "PersonActHow",
        "Pin",
        "StyleMark",
        "PersonSuggestion",
        "ProposedSuggestion",
        "SuggestionKind",
        "SuggestionState",
        "PersonModelWrite",
        "PersonModelWriteKind",
        "PersonModelRefusal",
        # ADR-0361 §8:4's two approvals-panel members, and the types they carry: the
        # panel's read, each request as its card shows it with its state, and what the
        # panel's tap did, with the choice it makes. The request itself crosses no frame:
        # the entry carries its card's text, so the walk reaches none of the store's types.
        "ApprovalPanel",
        "ApprovalPanelEntry",
        "ApprovalCardState",
        "ApprovalChoice",
        "ApprovalPanelTap",
        "ApprovalPanelTapAnswer",
        # ADR-0373 §2's three members for the owner's linked accounts, and the types they
        # carry (§2:10, §3): the listing's entry with the account it holds, a standing
        # lowering as the entry shows it, and each member's outcome with its closed
        # reasons. ``Sureness`` was already on a frame, on the episode's recorded senders.
        "Account",
        "LinkedAccount",
        "StandingLowering",
        "LowerLinkResult",
        "LowerLinkOutcome",
        "LowerLinkRefusal",
        "WithdrawLoweringResult",
        "WithdrawLoweringOutcome",
        # ADR-0418 §9's five members for the owner's permission tables, in place of
        # ADR-0376 §4's four for lines and their types (§9:1, §12): a kind's table with its
        # rows, a kind, and what a change did with its closed kind and refusal.
        # ``Sureness`` was already on a frame.
        "KindTable",
        "CallKind",
        "Row",
        "RowChange",
        "RowChangeKind",
        "RowRefusal",
        # ADR-0385 §6's ``export_domain`` and the types it carries (§6:8, §11): the
        # result with its closed outcome and reason, the export, and each store's own
        # export as its part. The story store's export reaches its stories' members,
        # summary versions and kept summaries; ``ConversationExport`` and ``PlanExport``
        # predate the promoted block, so the walk ends at them as leaves.
        "DomainExport",
        "DomainExportOutcome",
        "DomainExportRefusal",
        "DomainExportResult",
        "StoryExport",
        "ExportedStory",
        "StoryEntry",
        "StorySummary",
        "StorySummaryVersion",
        "StorySummaryVersionName",
        "PersonModelExport",
        # ADR-0393 §3:6's ``places`` and ``set_start_level``: the place as the listing
        # shows it, and the people set of its audience and its level, with its kind.
        "PlaceView",
        "PeopleSet",
        "PeopleSetKind",
        # ADR-0417 §5:5: ``lower_link`` lowers a link to weak or to Unknown, and a
        # standing lowering and a listed link's level may be Unknown, said by its one value.
        "Unknown",
        # ADR-0417 §12: ``set_starting_viewers`` takes a place's starting viewers.
        "Viewers",
        "ViewersKind",
        # ADR-0420 §8:8, §8:12: the five provider and trust-mark commands answer the
        # identity store's write, with its closed kind and refusal.
        "LinkWrite",
        "LinkWriteKind",
        "LinkRefusal",
        # ADR-0417 §6, ADR-0419 §2: the person model's records carry a score, and a
        # profile its parts, on every ``person_model`` answer and its export.
        "ProfilePart",
        "Score",
        # ADR-0418 §6:16, §12 (lane Q2a, ADR-0441 §2:2): a recorded call's ``authority``,
        # on every episode answer's processing record, carries the check's outcome with
        # its voices and its closed verdict, voice outcome, fixed ground and refusal.
        "AuthorityCheck",
        "CheckVerdict",
        "FixedGround",
        "RefusalGround",
        "VoiceCheck",
        "VoiceOutcome",
        # ADR-0420 §4:4, §4:7 (PO-c, ADR-0444 §2:4): a recorded call's ``privacy``, on
        # every episode answer's processing record, carries the privacy check's outcome
        # with the call's audience and its closed verdict.
        "CallAudience",
        "PrivacyCheck",
        "PrivacyVerdict",
    }
)

#: The modules a reached type may legitimately be declared in. ``builtins`` covers
#: ``bool``/``int``/``str``, and the two stdlib modules cover ``datetime`` and
#: ``timedelta``, which :data:`~ai_assistant.core.types.UtcInstant` and the
#: ``timeout`` argument reach.
#:
#: ``decimal`` joins them for ADR-0186 §1's two audit reads. Their
#: ``PermissionDecision`` embeds a whole ``ToolDefinition`` by value (ADR-0021 §1),
#: whose ``ToolCost.amount`` is a ``Decimal`` — ADR-0016 §4's choice, so a money
#: figure is not a binary float. It is a **pre-existing** ``core`` leaf reached for
#: the first time rather than anything this change declared: nothing moved into
#: ``core`` and the closure stays closed under golden rule 2, which is the only
#: property this list exists to protect. Adding it here rather than to
#: :data:`PROMOTED` is what the split means — that set is the *promoted models*, and
#: a stdlib scalar is not one.
_ALLOWED_MODULES: Final[frozenset[str]] = frozenset(
    {"builtins", "datetime", "decimal", "enum", "types", "typing"}
)


def _method_names() -> list[str]:
    """Every public method the Protocol declares."""
    return sorted(name for name in vars(AssistantEngine) if not name.startswith("_"))


def _reachable() -> set[type]:
    """Walk the declared field graph out from every signature on the surface.

    The walk follows a field's **annotation to its declared type**, stops at
    anything it has already seen, and **never follows a method** — which is what
    makes it terminate and what leaves the projection helpers behind (ADR-0085 §5,
    §6a). ``MemoryRecord``'s four-member union is followed through
    :func:`typing.get_args` rather than enumerated, for the same reason.
    """
    seen: set[type] = set()
    pending: list[object] = []
    for name in _method_names():
        method = getattr(AssistantEngine, name)
        pending.extend(get_type_hints(method, globalns=_NAMESPACE).values())
    while pending:
        annotation = pending.pop()
        origin = get_origin(annotation)
        if origin in {UnionType, typing.Union} or origin in {tuple, list, Sequence}:
            pending.extend(get_args(annotation))
            continue
        if get_args(annotation):  # Annotated[...] and every other parameterised form
            pending.extend(get_args(annotation))
            continue
        if not isinstance(annotation, type) or annotation in seen:
            continue
        seen.add(annotation)
        if issubclass(annotation, BaseModel):
            pending.extend(get_type_hints(annotation, globalns=_NAMESPACE).values())
    return seen


def test_every_type_the_surface_reaches_is_declared_in_core() -> None:
    """The closure is closed, which is what golden rule 2 needs it to be.

    A promoted type whose field reached back into `orchestration` would put
    ``core -> orchestration`` in the import graph. This says so as a property of
    the graph rather than waiting for the import to be written.
    """
    stray = sorted(
        f"{reached.__module__}.{reached.__qualname__}"
        for reached in _reachable()
        if reached.__module__ != core_types.__name__
        and reached.__module__.split(".")[0] not in _ALLOWED_MODULES
    )
    assert not stray, f"the surface reaches types outside core.types: {stray}"


def test_the_walk_reaches_every_promoted_type() -> None:
    """Every promoted type is really on the surface.

    The complement of the test above: that one catches a type left behind, this
    one catches a type the ADR promoted and an implementation never wired up — a
    ``Question`` that no method returns is a type nobody can obtain.
    """
    reached = {kind.__name__ for kind in _reachable()}
    missing = sorted(PROMOTED - reached)
    assert not missing, (
        f"ADR-0085 §5 promotes these and the surface reaches none of them: {missing}"
    )


def test_the_promoted_set_is_the_one_the_adrs_gathered() -> None:
    """No further type slipped onto the surface unreviewed.

    ADR-0085 §5's walk is the *complete* graph, and ADR-0015 §5's point is that no
    lane authors ``core`` contract surface unreviewed. A type reachable from these
    signatures that no ADR named is exactly that, so it fails here rather than
    merely growing ``core/types.py`` — which is what caught ``GrantableSource``
    when ADR-0102 added it, and is why this check earns its keep rather than
    merely restating :data:`PROMOTED`.

    The pre-existing ``core`` leaves the walk terminates at are excluded by name
    from the comparison rather than listed: they are whatever ``core.types`` held
    before this change, which is a fact the tree carries and not a list this module
    maintains.
    """
    surface = {kind.__name__ for kind in _reachable() if kind.__module__ == core_types.__name__}
    unexpected = sorted(surface & _declared_by_this_change() - PROMOTED)
    assert not unexpected, (
        f"these reach the surface and ADR-0085 §5 does not name them: {unexpected}"
    )


def _declared_by_this_change() -> set[str]:
    """The names ADR-0085 §5 moved, as the source line order records them.

    Everything declared **after** :data:`~ai_assistant.core.types.DEFAULT_PAGE_SIZE`
    is the promoted block; everything before it predates this change and is a leaf
    the walk terminates at (ADR-0085 §5: "``core`` is already closed under its own
    field graph, which is exactly what ADR-0068 established").
    """
    source = inspect.getsource(core_types)
    boundary = source.index("DEFAULT_PAGE_SIZE: Final[int] = 50")
    tail = source[boundary:]
    return {
        name
        for name, value in vars(core_types).items()
        if isinstance(value, type)
        and value.__module__ == core_types.__name__
        and f"class {name}(" in tail
    }


@pytest.mark.parametrize("name", sorted(PROMOTED))
def test_no_promoted_type_was_left_behind_in_orchestration(name: str) -> None:
    """A type declared in both places is two types, and the wire would see both.

    ADR-0084 §4's "relocating an enum is not redefining it" holds only if the
    relocation is a *move*. A leftover declaration in `orchestration` would be a
    second class with the same name and the same member values, ``!=`` to the
    promoted one, and a client validating against the wrong one would refuse a
    perfectly good payload.
    """
    from ai_assistant import orchestration  # noqa: PLC0415 — asserted about, not used

    assert not hasattr(orchestration, name)


def test_the_walk_really_is_transitive() -> None:
    """The recursion goes past the first level, which is the whole claim (§5).

    A walk that stopped at the returned types would pass every assertion above
    while proving nothing: the twenty-four are all directly named, so a one-level
    walk reaches them too. These five are reachable **only** through two or more
    field hops — ``StoryFlagKind`` through ``StoryOutcome.refusal -> StoryRefusal.flag
    -> StoryFlagName.flag -> StoryFlag``, ``StoryNoteAuthor`` through
    ``StoryNoteOutcome.note -> StoryNote``, ``ReportedExtent`` through
    ``Belief.attestation -> Attestation``, and ``EpisodePosition`` and ``Modality``
    through ``EpisodePage.items -> EpisodeSummary``. The five it named before were
    reached through ``TurnOutcome``, which no member returns since ADR-0309 §5:1.
    """
    reached = {kind.__name__ for kind in _reachable()}
    assert {
        "StoryFlagKind",
        "StoryNoteAuthor",
        "ReportedExtent",
        "EpisodePosition",
        "Modality",
    } <= reached


def test_the_surface_carries_the_methods_the_adrs_fixed() -> None:
    """The count, which the conformance suite needs a number to be complete against.

    ``start`` and ``aclose`` are ruled off the Protocol by ADR-0084 §5, so the
    promoted surface is what the contract ADRs put on it and nothing else:
    ADR-0085 §1's fifteen, plus ADR-0102 §1's four, plus ADR-0130 §9's five —
    a read of the held notifications, a dismissal, a per-notification delete, and
    a read and a write of the standing preferences — plus ADR-0131 §4's one, the
    long poll a notification travels on, plus ADR-0139 §2's one, what the user
    currently authorises read from the grant store. **Reconsideration is not among
    them and may not become one**: ADR-0130 §5 puts it on the concrete
    ``orchestration`` engine, where ADR-0083 §8 puts a maintenance surface, and
    states that "no client asks for it and no interface adapter may drive it".

    ADR-0085 §11b recorded fifteen as
    a correction of ADR-0084 §5's "around nineteen" — a count, not a decision, and
    §5's argument did not rest on the figure. It does not rest on this one either;
    what the number is for is making a *complete* suite something a reader can
    check, since a method nobody bound to the shared contract is a method no
    implementation is held to.

    ADR-0151 §1's five take it to thirty-one: connecting an account,
    re-provisioning one, disconnecting one, and the two listings ADR-0139 §1 keeps
    apart because neither derives the other.

    ADR-0173 §4's ``converse_streaming`` takes it to thirty-two, and it is the first
    addition that is a *second entry on an existing call* rather than a new
    capability: "``converse`` is unchanged — same name, same signature, same clauses,
    same one result frame", and the streaming twin "composes with rather than
    replaces" it (ADR-0042 §5). ``resume`` deliberately gains none, so the count
    moves by one and not two.

    ADR-0186 §1's two take it to thirty-four: ``recent_decisions``, the bounded
    listing of what the permission layer ruled, and ``export_decisions``, the
    whole-trail read that discharges ADR-0004 §6's portability obligation for that
    store. **Two rather than one**, because a single method whose ``limit`` could be
    omitted to mean everything would make the unbounded read of a Tier 1 store the
    default shape of the listing (ADR-0021 §4 declines that in terms) and would
    destroy §2's prefix property, since one method cannot be both a page and the
    whole. Three of ``AuditTrail``'s five reads are deliberately **not** here and
    §4 gives each its own reason — ``resolution_of`` answers a question the user
    cannot ask, ``record`` would let a client append to the audit record of what was
    permitted, ``clear`` would put an irreversible destruction of the whole record
    one request away on a remote transport — while ``get`` is deferred with its
    trigger rather than refused.

    ADR-0186 §10's two take it to thirty-six: ``recent_reads`` and ``export_reads``,
    the same pair one store over, relaying ADR-0185 §12's ``SourceReadTrail``. Two
    for §1's reason exactly, and the pair's own §12 chance to ask for more was
    **declined by this lane rather than forbidden to it**: ADR-0185 §12 left "a
    per-source query and a count … the surface ADR's to ask for if it needs them",
    and §10 passes that choice to the lane rather than closing it, so the two absent
    methods are a decision made here on ADR-0045 §1's and ADR-0028 §7's
    surface-with-no-consumer rule — the same rule ADR-0185 §12 cited when it
    declined them one level down — with ADR-0186 §1's second clause as the precedent
    for the shape. ``SourceReadTrail.record`` and ``clear`` stay unpromoted on §4's
    reasoning read one store over. Neither of the two is a browser operation, by
    ADR-0177 §1's own closed enumeration rather than by any inheritance, so its
    thirty is unmoved.

    ADR-0192 §4's two take it to thirty-eight: ``recent_invocations`` and
    ``export_invocations``, the audit trail's **third** pair and its second row
    kind — what this system did on an authorisation, where the pair above says what
    was decided about one. Two for ADR-0186 §1's reason exactly, and *two
    operations rather than one interleaved listing* for a reason of §4's own: a
    mixed sequence would have to change what ``recent_decisions`` returns, which
    ADR-0186 §1's first clause fixes, and would put ADR-0188 §7's merge inside the
    contract — "at which point either this record is rendered as a ruling, which is
    false, or the rulings are rendered as transmissions". ``AuditTrail``'s
    ``open_invocations`` is deliberately **not** here, and its reason is
    ``resolution_of``'s one row kind over: it answers no question a user can ask —
    it is the exact set ADR-0192 §3's recovery scan is written against, reserving
    every id it returns — and promoting it would put a claim-reservation call one
    request away on a remote transport. Neither of the two is a browser operation,
    by ADR-0177 §1's own closed enumeration, so its thirty is unmoved.

    ADR-0194 §6's **one** takes it to thirty-nine: ``spend_totals``, what each
    calendar period has cost. One rather than a pair, because there is no unbounded
    half to have: it returns exactly two values whatever is configured, so the
    bounded/unbounded split ADR-0186 §1 draws for a *listing* has nothing to divide.
    ``SpendGate``'s two members are deliberately **not** here and neither is any
    "amount remaining" read: ADR-0194 §5 gives the engine a ``SpendLedger`` and
    never a gate, because an adapter able to call the admission has acquired the
    ability to spend a budget. It is not a browser operation either — ADR-0194 §6
    and §11 say so in terms, adding no gateway route, argument or call — so
    ADR-0177 §1's thirty is unmoved again.

    ADR-0200 §3's ``converse_spoken`` takes it to forty, and it is the second
    addition that is a *further entry on an existing call* rather than a new
    capability — ``converse`` and ``converse_streaming`` are untouched, "same names,
    same signatures, same clauses, same results", and a caller that wants no speech
    calls one of them and observes nothing this decision adds. It is also the **first
    addition since ADR-0177 §1 that moves that ADR's browser count**: §12(a)
    partially supersedes §1's enumeration for exactly this member, taking thirty to
    thirty-one, where every addition above left it unmoved. ``resume`` gains no
    spoken twin, and neither speech Protocol is on this surface at all — ADR-0200 §2
    keeps the whole composition behind this one method.

    **This assertion is now also #1125's answer.** ``core/types.py`` and
    ``wire/surface.py`` each carried a prose count of this surface that had gone
    stale by seven; both now name this check instead of restating a number, which
    is `CONTRIBUTING.md` -> "No state claims in living documents" applied to a
    comment in ``src/``.

    ADR-0217 §7's two take it to forty-two: ``guard`` and ``unguard``, the owner's
    explicit placement act on a record already in the store. **Two members and not one
    with a mode**, which ADR-0197 §3's second clause requires of anything in the routed
    vocabulary — an operation taking "a second varying argument … a scope, a mode" is
    outside it — and which §7 states rather than leaves to be inferred: "no lane
    collapses them into one taking a placement". No ``MemoryStore``, ``MemoryWriter``,
    ``ContextProvider``, ``Planner`` or ``NotificationPolicy`` member joins them: §7 is
    explicit that whether the store needs an operation to perform the write "is an
    implementation question inside ``memory/`` that this ADR does not settle", and
    ADR-0219 settled it one door over. Neither is a browser operation, by ADR-0177 §1's
    own closed enumeration, so its thirty-one is unmoved.

    ADR-0225 §14's **seven** take it to forty-nine: the transcript archive's four
    reads, its two destroys and §6's size report. **Seven and not six**, because §6
    makes the size report "a surface operation of its own and not metadata hung on the
    reads" — "a lane that ships the reads without the report has not shipped this
    section" — so the report is on this surface beside them rather than a field on
    ``TranscriptHit`` or ``TranscriptEntry``. And **two destroys and not one**: §5
    gives the archive an address-scoped and a conversation-scoped destroy, each
    resolved inside the archive against its own entries, and neither is reachable
    through ``forget`` or ``forget_conversation`` — those two cascade *into* the
    archive on their way to destroying a belief or a conversation, while these reach an
    entry whose episode the horizon has already evicted.

    **No ``append`` joins them, and that is the ADR's own clause rather than an
    omission** (ADR-0225 §10). ``AssistantEngine`` holds the **wide** seam, which
    carries no write: §1 reserves writing to capture, on the narrow
    ``TranscriptArchiveWriter`` ``ConversationLifecycle`` holds, and a wide face that
    inherited the writer "would give ``AssistantEngine`` an ``append``" — the
    capability split defeated by the convenience that looked like tidiness. Neither
    archive Protocol is on this surface at all; what is here is what a *user* reaches.

    None of the seven is a browser operation either: ADR-0225 §8 requires the CLI and
    *permits* a gateway page "as its own lane touching ``interfaces/`` alone", so
    ADR-0177 §1's thirty-one is unmoved again.

    ADR-0235 §4's **five** take it to fifty-four: the offerable rulings a user may
    still decide about, the act that decides one, the standing listing, the bounded
    history, and the revocation. **Five and not fewer**, and §4 argues each: without
    ``grantable_decisions`` an adapter would read ``recent_decisions`` and join rows
    to find which confirmations are unanswered, which is business logic in
    ``interfaces``; without ``standing_recipient_grants`` there is no surface showing
    what the user currently authorises and ADR-0193 §9's revocation right has nowhere
    to sit; without ``recent_recipient_grants`` an expired grant occupies a slot
    against the ceiling and appears in no listing, so ADR-0193 §1's stated recourse
    names an act the user cannot perform; and without ``revoke_recipient_grant`` the
    only exit from a grant is ``clear`` on a store no surface holds.

    ``resume`` deliberately gains an **argument** and not a method, so the count moves
    by five and not six: ADR-0235 §2 has the act ride the answer, because a park has
    exactly one answer and an operation that established a grant from an
    already-recorded one would be a second act on a settled binding.

    None of the five is a browser operation: ADR-0235 §9 leaves the browser to a later
    consumer lane with its own ratified decision, so ADR-0177 §1's thirty-one is
    unmoved once more, and ``resume``'s new argument is admitted by §1's fourth clause
    rather than by a change to the enumeration.

    ADR-0242 §2's **three** take it to fifty-seven: the act that records destination
    trust, the standing listing over it, and the revocation. **Three and not five**,
    and §2 argues both absences: there is no ``trustable_decisions`` read because §1's
    availability set is three conditions wide and ``grantable_decisions``' own rows
    already satisfy every one of them a user is looking at, and there is no history
    read beside the standing one because a trust record has no ceiling and no expiry —
    so a record that is not live has been revoked and needs no act, where an *expired*
    recipient grant occupies a slot and appears in no standing listing.

    None of the three is a browser operation either: ADR-0242 §5 leaves the browser to
    a later consumer lane with its own ratified decision and does not widen ADR-0177
    §1's enumeration, so thirty-one is unmoved a third time.

    ADR-0244 §11's **one** takes it to fifty-eight: ``cancel_read``, the cancellation
    source #2217 names **for this operation kind alone**. **One and not two**, and §11
    argues the absence: a separate ``withdraw`` and ``interrupt`` "would ask the caller
    to know which state the park is in before it acts — a race by construction, since
    the state can change between the read and the call", so one operation *reports*
    which of the two happened and puts the discrimination where the atomicity already
    is. The answer to a parked read is **not** a second operation either: it rides
    ``resume``, whose signature does not move (§6).

    It is not a browser operation: ADR-0244 §13 admits the browser for this kind, but
    that is Lane 4's own change and this surface is Lane 1's, so ADR-0177 §1's
    thirty-one is unmoved a fourth time.

    ADR-0250's **three** take it to sixty-one: ``goals``, the listing §15 gives the
    user to learn what is outstanding and to obtain the references §§11 and 13 take;
    and the two acts §12 puts on one goal, ``withdraw_clarification`` and
    ``abandon_goal``. **Three and not four**, and §11 argues the absence: answering a
    clarification is **not** a fourth operation, because decision 3 requires the
    answer to restate the understanding, recheck and *proceed* — "which is a planner
    call, a supply, a composition and a reply, i.e. everything ``converse`` already
    is" — so ``converse`` gains a keyword rather than the surface gaining a fifth
    verb, and a dedicated ``answer_clarification`` "would either duplicate that or
    call it".

    These three **do** move ADR-0177 §1's enumeration, to thirty-three, which is the
    first time in this docstring's run that it moves: §15 rules that "the command line
    and the browser both implement this decision". The gateway serves none of them
    yet — that is ADR-0250 §19's M4 — so what moved here is the promoted set and the
    admitted set, and not the served one.

    **ADR-0254 §11 adds two**, ``standing_authorizations`` and
    ``revoke_authorization`` — §16 calls that roster complete, *"two members on an
    existing Protocol and no other change to it"* — and §20 assigns both to that
    decision's Lane 3 together with the adapters that render them. They move ADR-0177
    §1's enumeration too, and ADR-0254's own ``- Status:`` line does not yet record it:
    that is issue #2274's shape one decision later, and the reciprocal header record is
    ADR-0254's to make rather than the implementing lane's.

    **ADR-0285 §2 removes one**, ``observe`` — one of ADR-0085 §1's fifteen — with the
    observation stage it delegated to, so the count falls to sixty-six. The scheduled
    ``observe_due`` was never on the Protocol and moves nothing here.

    **ADR-0287 §3 removes seven**, ADR-0225 §14's transcript-archive members, with the
    archive itself, so the count falls to fifty-nine. None was a browser operation, so
    ADR-0177 §1's enumeration does not move.

    **ADR-0289 §4 adds nine**, the story surface — five writes and four reads — so the
    count rises to sixty-eight. §5 rules that no browser or gateway surface reads or
    writes a story, so ADR-0177 §1's enumeration does not move either.

    **ADR-0293 §11 adds nine**, the conversation's chat space — ``start_conversation``,
    ``set_my_devices``, ``set_conversation_devices``, ``write_message``,
    ``delete_message`` and ``delete_conversation`` as acts in the medium, and
    ``my_devices``, ``transcript`` and ``chat_changes`` as its reads — so the count
    rises to seventy-seven. The gateway serves none of them yet: that is ADR-0296
    §5's, whose browser enumeration gains them when the interfaces move.

    **ADR-0297 §5 adds one**, ``stop_activation``, the stop command ADR-0295 §1
    decides — so the count rises to seventy-eight. The gateway's stop control beside
    "working…" lands last, in its own lane (ADR-0297 §6:4), so ADR-0177 §1's
    enumeration does not move here.

    **ADR-0293 §11 removes three**, ``converse_streaming``, ``receive_streaming`` and
    ``learn`` — the streamed turn and the text conversational combination giving way
    to the acts in the medium, and ``learn`` to a reply — so the count falls to
    seventy-five. ``converse`` stays for the turn that carries a reference until
    question messages do (the owner's cut (a), 2026-10-05).

    **ADR-0298 §10:5 adds one**, the change stream, ``follow_chat`` — so the count
    rises to seventy-six. The gateway relays it in its own lane (ADR-0298's lane 7),
    so ADR-0177 §1's enumeration does not move here.

    **ADR-0300 §8:3 adds four**, the story commands — ``story_page``,
    ``story_standing``, ``add_story_note`` and ``move_story_members`` — so the count
    rises to eighty. §8:4 rules that no browser or gateway surface carries them, and
    ADR-0289 §5:4 stands, so ADR-0177 §1's enumeration does not move either.

    **ADR-0304 §2 renames one**, ``story_page`` to ``story_summary``, so the count
    does not move.

    **ADR-0313 §3:1 removes one**, ``converse_spoken``, with spoken conversation — so
    the count falls to seventy-nine. Its gateway route left with push-to-talk (§3:4).

    **ADR-0309 §5:1 removes four**, ``converse``, ``resume``, ``cancel_read`` and
    ``pending_confirmations``, with the old path's turn — so the count falls to
    seventy-five. Their gateway routes left with the Ask panel and the confirmation
    panels (§5:4).

    **ADR-0309 §5:1 removes nine more and ADR-0313 §5:1 two**: ``goals``,
    ``withdraw_clarification``, ``abandon_goal``, ``standing_authorizations``,
    ``revoke_authorization``, ``answer``, ``questions``, ``interrupted_questions``
    and ``forget_question`` with the old path, and ``grantable_decisions`` and
    ``establish_recipient_grant`` with the establishing act — so the count falls to
    sixty-four. Their gateway panels and command-line commands left first.

    **ADR-0321 §7:1 removes three and §7:2 three more**: ``standing_recipient_grants``,
    ``recent_recipient_grants`` and ``revoke_recipient_grant`` with recipient grants,
    and ``establish_destination_trust``, ``standing_destination_trust`` and
    ``revoke_destination_trust`` with destination trust — so the count falls to
    fifty-eight. None was a browser operation, and their command-line commands leave in
    the same change.

    **ADR-0329 §18:2 adds one**, ``pending_candidates``, the read the belief panel calls
    to show the candidates the observer has not yet processed — so the count rises to
    fifty-nine.

    **ADR-0325 §5:1 adds one**, ``connect_keyless_account``, the act connecting a
    source that needs no credential — so the count rises to sixty. It is not a browser
    operation (ADR-0177 §1:1 does not name it, and §5's note keeps it outside).

    **ADR-0332 §5:9 adds one**, ``composing``, the hub chat page's signal that the
    person is typing — so the count rises to sixty-one. The gateway serves it at
    ``POST /chat/composing`` (§5:10), which ADR-0332 §1:3's fourth step builds.

    **ADR-0338 §8:1 adds eight**, the person model's panel members: ``person_model``,
    ``profile_changes``, ``set_profile_field``, ``pin_memory``, ``unpin_memory``,
    ``remove_style_mark``, ``accept_person_suggestion`` and
    ``dismiss_person_suggestion`` — so the count rises to sixty-nine.

    **ADR-0361 §8:4 adds two**, the hub page's approvals panel's query, ``approvals``,
    and its tap command, ``tap_approval`` — so the count rises to seventy-one. ADR-0177
    §1:1's enumeration gains both by ADR-0361 §11's record.

    **ADR-0373 §2:1 adds three**, the owner's linked accounts: ``linked_accounts``,
    ``lower_link`` and ``withdraw_lowering`` — so the count rises to seventy-four.
    ADR-0177 §1:1's enumeration gains none of them (ADR-0373 §4:6).

    **ADR-0376 §4:1 adds four**, the owner's permission lines: ``permission_lines``,
    ``make_grant``, ``make_limit`` and ``remove_line`` — so the count rises to
    seventy-eight. ADR-0177 §1:1's enumeration gains none of them (ADR-0376 §6:6).

    **ADR-0385 §6:1 adds one**, the owner's export of one domain, ``export_domain``, so
    the count rises to seventy-nine. ADR-0177 §1:1's enumeration does not gain it
    (ADR-0385 §7:4).

    **ADR-0393 §3:6 adds two**, the owner's acts on a place, ``places`` and
    ``set_start_level`` — so the count rises to eighty-one. ADR-0177 §1:1's enumeration
    gains neither: in this milestone only the command line calls them (§3:7).

    **ADR-0414 §5:7 removes one**, ``guard``, the owner's narrowing of a stored record
    after the fact, and ``unguard`` stays (§17:2) — so the count falls to eighty.

    **ADR-0418 §9:1 replaces ADR-0376's four line members by five row members**,
    ``permission_tables``, ``add_row``, ``set_row_threshold``, ``remove_row`` and
    ``set_default_rows`` — so the count rises to eighty-one. ADR-0177 §1:1's enumeration
    gains none of them (§9:4).

    **ADR-0420 §15 renames one and adds six**: ``set_start_level`` becomes
    ``set_starting_viewers`` (§8:1), and ``set_place_audience``, ``create_entity``,
    ``link_entity``, ``set_group_members``, ``mark_trusted`` and ``withdraw_trust`` join
    (§8:1, §8:8, §8:12) — so the count rises to eighty-seven. ADR-0177 §1:1's enumeration
    gains none of them: only the command line calls them.

    **ADR-0429 §3:4 adds one**, ``create_person``, the owner's command that makes a person
    with no access — so the count rises to eighty-eight. ADR-0177 §1:1's enumeration does
    not gain it: only the command line calls it.

    **ADR-0444 §4:1 adds one**, ``set_kind_audience``, the owner's command that sets a
    kind's stated audience (ADR-0420 §3:9) — so the count rises to eighty-nine. ADR-0177
    §1:1's enumeration does not gain it: only the command line calls it.
    """
    assert len(_method_names()) == 89
    assert "converse_spoken" not in _method_names()
    for retired in (
        "converse",
        "resume",
        "cancel_read",
        "pending_confirmations",
        "goals",
        "withdraw_clarification",
        "abandon_goal",
        "standing_authorizations",
        "revoke_authorization",
        "answer",
        "questions",
        "interrupted_questions",
        "forget_question",
        "grantable_decisions",
        "establish_recipient_grant",
        "standing_recipient_grants",
        "recent_recipient_grants",
        "revoke_recipient_grant",
        "establish_destination_trust",
        "standing_destination_trust",
        "revoke_destination_trust",
        "guard",
    ):
        assert retired not in _method_names()


def test_a_streaming_method_declares_its_union_chunk_first_terminal_last() -> None:
    """The convention ``wire.surface`` derives its two adapters from (ADR-0173 §4).

    §4 maps the yielded union onto the frames one-to-one — "a ``ReplyChunk`` is a
    chunk frame, the ``TurnOutcome`` is the terminal result frame" — and
    ``wire.surface`` reads which is which off the annotation's own order rather than
    naming either type. That makes the mapping total by construction, and it makes
    the *order* load-bearing: a second streaming method declared
    ``TurnOutcome | ReplyChunk`` would send chunk payloads in result frames, with
    nothing but a client's validation failure to say so.

    So it is pinned here, beside the Protocol, rather than left to be discovered.
    The set is read off the surface, so a streaming method is covered the day it
    lands. ADR-0293 §11 retired ``converse_streaming`` and ``receive_streaming``, the
    two that streamed, and ADR-0296 §4's change stream, ``follow_chat``, is the one
    that streams now, its chunk ``ChatStreamChunk`` rather than ``ReplyChunk``
    (ADR-0298 §7:3).
    """
    from ai_assistant.wire.surface import STREAMING_METHODS  # noqa: PLC0415 — asserted about

    expected = {
        # ADR-0298 §7:3: the change stream's one chunk class, and its end.
        "follow_chat": (core_types.ChatStreamChunk, core_types.ChatStreamEnd),
    }
    assert set(expected) == STREAMING_METHODS
    for name in sorted(STREAMING_METHODS):
        annotation = get_type_hints(getattr(AssistantEngine, name), globalns=_NAMESPACE)["return"]
        assert get_origin(annotation) is AsyncIterator
        members = get_args(get_args(annotation)[0])
        assert len(members) == 2, f"{name}() yields {len(members)} types; §4's union has two"
        assert members == expected[name]


def test_the_promoted_surface_and_the_protocol_version_are_both_pinned() -> None:
    """ADR-0124 §9: changing the promoted method set bumps ``PROTOCOL_VERSION``.

    The rule reaches "any change to the promoted surface's method set", and its
    prose is explicit that this is not an oversight to be forgiven: "adding a
    method bumps… A sixteenth method on the promoted surface is a request an
    older hub answers with a failure the client did not ask for." ADR-0130 §9's
    five took the surface to twenty-four and the version to 3; ADR-0131 §4's
    ``next_notification`` takes it to twenty-five and the version to 4.

    **The two numbers do not move in lockstep, and this pin never asserted that
    they did.** ADR-0124 §9 has a second limb — "a change to a wire-carried
    ``core`` type that makes a value one peer emits invalid for the other" — and
    ADR-0133 §6 fires it for the ``NOTIFY`` member of ``GrantScope``, taking the
    version to 5 with the method set unmoved at twenty-five. So a mismatch here
    is not evidence of a fault in either direction: it is a lane being made to
    look at ADR-0124 §9 and say which limb it is under. ADR-0139 §2's
    ``standing_grants`` is back under the **first** limb, and takes the surface to
    twenty-six and the version to 6. ADR-0170 §3 is under the **second** limb again,
    and it is the clearest case the corpus has: ``TurnOutcome`` gains ``reply`` and
    ``reply_degraded``, ``TurnOutcome`` is ``extra="forbid"``, and
    ``wire.surface.return_adapter`` validates a result against the method's declared
    return annotation — so an older client handed a ``TurnOutcome`` carrying
    ``reply`` fails with ``extra_forbidden`` on that member. The method set does not
    move for it and the version goes to 8.

    **ADR-0173 §11 is the first bump under both limbs at once**, and it moves both
    numbers: ``converse_streaming`` takes the method set to thirty-two (first limb),
    and ``FrameKind.CHUNK`` is a frame an old peer cannot decode at all — an unknown
    ``kind`` closes the connection with no response (ADR-0084 §3) — which is the
    second limb reached at the framing layer rather than inside a payload. So the
    version goes to 9, and a lane that moved only one of these two numbers would
    still be made to read ADR-0124 §9 by this pin.

    **ADR-0178 §6 is under the second limb alone**, and it moves only the version.
    ``Confirmation`` gains ``egress`` — the account identity and payload description
    ADR-0148 §8's fourth clause requires a ``CONFIRM`` on an egress call to name.
    ``Confirmation`` is ``extra="forbid"``, ``return_adapter`` validates every result
    against the declared return annotation, and ``wire.codec``'s ``project`` renders a
    model by ``model_dump()``, which includes a ``None`` member rather than omitting it
    — so a version 10 hub emits ``"egress": null`` on **every** confirmation and a
    version 9 client fails ``extra_forbidden`` on it. The promoted method set does not
    move, so the version goes to 10 against thirty-two methods, and ADR-0178 §6 states
    the bump in the deciding ADR rather than leaving a lane to discover it here.

    **ADR-0181 §3 is under the second limb too**, and moves only the version.
    ``ConfirmationEgress`` gains ``planned_with_external_content``, **required with
    no default**, so it bites in both directions: a version 11 client decoding a
    version 10 hub's confirmation fails ``missing``, and a version 10 client decoding
    a version 11 hub's fails ``extra_forbidden`` on the member it does not declare.
    The promoted method set does not move, so the version goes to 11 against
    thirty-two methods, and ADR-0181's Consequences state the bump in the deciding
    ADR rather than leaving a lane to discover it here.

    **ADR-0186 §1 is back under the first limb**, and it is the first change since
    ADR-0173 §11 to move the method set at all. ``recent_decisions`` and
    ``export_decisions`` take it to thirty-four, so the version goes to 12 —
    ``wire/surface.METHODS`` is derived from the Protocol, so a version 12 client
    sending ``export_decisions`` to a version 11 hub is refused there. **No
    wire-carried ``core`` type changes for it**, which is what makes this the first
    limb alone: ``PermissionDecision`` is untouched and reaches the surface by being
    named in a return annotation rather than by being minted, so a version 11 peer's
    trouble is the unknown *method*, never an unknown member. ADR-0186 §5 states the
    bump in the deciding ADR and §11 puts it on the implementing lane, rather than
    leaving either to be discovered here.

    **ADR-0189 §2 is under the second limb again**, and moves only the version, to
    13 against the same thirty-four methods. The four user-facing projections gain
    the origin of what they show — ``attestation`` and
    ``rests_on_recorded_external_content`` on ``Belief``, ``BeliefSummary`` and
    ``Question``, and ``warrant`` on ``Retirement`` — and ADR-0178 §6's reading of
    the tree carries over unchanged: all four set ``extra="forbid"``,
    ``return_adapter`` validates every result against the declared return
    annotation, and ``wire.codec``'s ``project`` renders a model by ``model_dump()``,
    which includes a ``None`` member rather than omitting it. So a version 13 hub
    emits the new members on **every** belief, question and retirement, and a version
    12 client fails ``extra_forbidden`` on them. It is 10's shape rather than 11's:
    every field is additive with a default (ADR-0189 §9), so the reverse direction
    decodes to the defaults instead of failing ``missing``, and one direction biting
    is all ADR-0124 §9 asks for. ADR-0189 §9 states the bump in the deciding ADR and
    puts it on the contract lane.

    **ADR-0186 §10 is back under the first limb**, and takes the method set to
    thirty-six and the version to 14. ``recent_reads`` and ``export_reads`` are the
    read trail's half of the same decision, so the reasoning at 12 carries over
    without amendment: ``wire.surface``'s ``METHODS`` is derived from the Protocol,
    so a version 14 client sending ``export_reads`` to a version 13 hub is refused
    there, and **no wire-carried ``core`` type changes for it** —
    ``SourceReadRecord`` and ``ReadOutcome`` were promoted by ADR-0185 and reach
    this surface by being named in a return annotation rather than by being minted,
    so a version 13 peer's trouble is the unknown *method* and never an unknown
    member. The obligation is ADR-0124 §9's own — it reaches any change to the
    promoted method set directly — and ADR-0186 §5's third clause is the precedent
    for putting the note on the change that adds the methods, not a clause §10
    carries over.

    **ADR-0192 §4 is under the first limb, and under the second as well** — the
    second time a bump has had two grounds rather than one, ADR-0173 §11 being the
    first. ``recent_invocations`` and ``export_invocations`` take the method set to
    thirty-eight and the version to 15, and the first limb decides it on 12's and
    14's reasoning without amendment: ``wire/surface.METHODS`` is derived from the
    Protocol, so a version 15 client sending ``export_invocations`` to a version 14
    hub is refused there. The second limb is reached because a wire-carried ``core``
    type really did change — ``ToolResult`` gained ``incurred_cost`` in ADR-0192's
    paired lane — and ADR-0192 §9 puts that arithmetic here rather than there: "a
    bump is owed at the surface group whether or not the field reached the wire
    earlier — ADR-0124 §9's obligation is on whoever moves the set." So this entry
    carries no "no ``core`` type changes for it" sentence, unlike 12's and 14's.
    ``ToolInvocation`` and ``RecordedInvocation`` are new *promoted* types rather
    than new wire declarations, reaching the surface by being named in a return
    annotation, exactly as ``Warrant`` did at 13.

    **ADR-0194 §5 is under both limbs too, and says so itself** — the third bump
    with two grounds, and the first where the deciding ADR enumerates them rather
    than leaving a lane to. ``spend_totals`` takes the method set to thirty-nine and
    the version to 16 under the first limb, on 12's, 14's and 15's reasoning
    unchanged. The second limb is the **codec's domain widening**: ``project``
    raised ``TypeError`` on a ``Decimal`` before and encodes one after, so a version
    16 peer may emit a ``PER_CALL`` ``Decimal`` inside a ``PermissionDecision`` that
    a version 15 peer refuses. ADR-0194 §11 forbids splitting the codec widening
    into an earlier change for exactly this reason: two bumps where the topology
    needs one. ADR-0087 §8's first case is **not** met — no conforming encoder
    emitted any bytes for a ``Decimal`` before, so no ratified vector's spelling
    moves — and §5 states that it is not a defence, because ADR-0124 §9 asks what a
    new peer may *send* rather than whether an old spelling moved.

    **ADR-0197 §8 is under the second limb alone**, and moves only the version, to 17
    against the same thirty-nine methods. ``TurnOutcome`` gains ``routed``, and 10's
    and 13's reading of the tree carries over unchanged: ``TurnOutcome`` is
    ``extra="forbid"``, ``return_adapter`` validates every result against the method's
    declared return annotation, and ``wire.codec``'s ``project`` renders a model by
    ``model_dump()``, which includes a ``None`` member rather than omitting it — so a
    version 17 hub emits ``"routed": null`` on **every** turn and a version 16 client
    fails ``extra_forbidden`` on it. The field is additive with a default, so the
    reverse direction decodes to the default instead of failing ``missing``, and one
    direction biting is all ADR-0124 §9 asks for. The promoted **method set does not
    move**: ADR-0197 §9 mints a routing trail and gives ``AssistantEngine`` no method
    for it, and §11 is explicit that this decision changes no method signature on the
    surface — what it moves is one method's *contract*, ``resume``'s, which is a
    different claim and not one ADR-0124 §9 reaches. ADR-0197 §8 states the bump in
    the deciding ADR and §12 puts it on the implementing lane, rather than leaving
    either to be discovered here.

    **ADR-0200 §3 is under the first limb**, and moves both numbers: the method set
    to forty and the version to 18. It is the first-limb reading 12, 14, 15 and
    ADR-0194 §5 all took — ``wire.surface``'s ``METHODS`` is derived from the
    Protocol, so a version 18 client sending ``converse_spoken`` to a version 17 hub
    is refused at the handshake rather than at the call. The **second** limb is
    deliberately not met and ADR-0200 §9 is why: audio crosses as
    :data:`~ai_assistant.core.types.Base64Audio`, which is text, so ADR-0087 §2c's
    scalar table gains no row, ``project`` gains no branch, and no existing frame's
    encoding moves. One limb is all ADR-0124 §9 needs, and naming which one is what
    this pin exists to make a lane do.

    **ADR-0205 §1 is under the first limb, and moves only the version, to 19 against
    the same forty methods.** That limb reaches "any change to the promoted surface's
    method set **or to a method's arguments or results**", and this decision changes
    both halves of the second clause on one method: ``converse_spoken`` gains a fifth
    argument, ``delivery``, and ``SpokenTurn`` gains a fifth member, ``episode_id``.
    It bites in both directions, which no earlier entry's argument half did.
    ``wire.surface``'s argument adapter is derived from the method's own signature, so
    a version 19 client sending ``delivery`` to a version 18 hub is refused there; and
    ``SpokenTurn`` is ``extra="forbid"`` while ``project`` renders a model by
    ``model_dump()``, so a version 19 hub emits ``"episode_id": null`` on **every**
    spoken turn and a version 18 client fails ``extra_forbidden`` on it — 13's reading
    of the tree, on a result 18 had just added. The method **set** does not move:
    ADR-0205 §1 adds an argument to an operation that already exists and §10 records
    ADR-0177 §1 as untouched, since its enumeration counts operations. The
    **second** limb is deliberately not met and ADR-0205 §9 is why: the report is "a
    frozen model of scalars, with ``timedelta`` on ADR-0087 §2e's duration form and a
    ``StrEnum`` as ``SpokenAudioFormat`` already is", so ADR-0087 §2c's scalar table
    gains no row and ``project`` gains no branch.

    **ADR-0207 §7 is under the second limb alone**, and moves only the version, to
    20 against the same forty methods. ``SpokenTurn`` gains no member and loses none
    (ADR-0207 §5); what moves is **which of its shapes the type admits** — on a live
    confirmation park, ``spoken`` may carry a rendering beside an ``outcome`` whose
    ``reply`` is ``None``, and ``spoken_degraded`` may be ``True`` there. That is a
    limb the corpus has been caught by before, and ADR-0124 §9 names the case: the
    rule bumps "whether the change **widens or narrows** the type", because read as
    "narrowing bumps, widening is safe" it would have got ADR-0122's widening wrong.
    The bite is one-directional and one direction is all §9 asks for: a version 20 hub
    emitting a parked turn that carries a rendering is reconstructed through a version
    19 client's copy of the *old* validator — ``wire/client.py``'s ``converse_spoken``
    is annotated ``-> SpokenTurn`` and "a result payload takes the shape of the
    method's own declared return annotation" (ADR-0085 §10) — and raises there. The
    **first** limb is deliberately not met: no method is added, and no method's
    arguments or results change type. ADR-0207 §7 states the bump in the deciding ADR
    and puts it on the implementing lane, and it also fixes the arithmetic against
    ADR-0205's concurrent bump — "whichever lands second reads the constant as it then
    stands and adds one, and each writes its own note".

    **ADR-0206 §1 and §6 are under both limbs at once**, the fourth bump with two
    grounds after 9, 15 and 16, and they move only the version, to 21 against the
    same forty methods. The **first** limb reaches "any change to the promoted
    surface's method set **or to a method's arguments or results**", which is the
    clause ADR-0205 §1's entry at 19 is the precedent for, and this decision changes
    both halves of it on one method: ``next_notification`` gains a keyword-only
    ``plays``, and ``NotificationDelivery`` gains ``spoken`` and ``spoken_rendering``.
    It bites in both directions for 19's reasons — ``wire.surface``'s argument adapter
    is derived from the signature, so a version 21 client sending ``plays`` to a
    version 20 hub is refused there; and ``NotificationDelivery`` is ``extra="forbid"``
    while ``project`` renders a model by ``model_dump()``, so a version 21 hub emits
    both members on **every** delivery and a version 20 client fails
    ``extra_forbidden`` on them. The **second** limb is reached as well, because
    ``SpokenRendering`` is a new wire-carried ``core`` type minted by this decision
    rather than one already crossing — ADR-0087 §2c's scalar table gains no row for it,
    a ``StrEnum`` being a shape the codec already carries, which is why naming the limb
    costs nothing beyond saying so. The **method set does not move**: §1 adds an
    argument to an operation that already exists and declines a sibling operation
    outright, and ADR-0177 §1's browser enumeration stands at thirty-one, since
    ``next_notification`` "is not one" of those and ADR-0206 §2 keeps it that way.

    **ADR-0219 §6 is under the first limb alone**, and moves only the version, to 22
    against the same forty methods — the first entry here whose ground is an **error
    class** rather than a method, an argument or a result. ``core/errors.py`` gains
    :class:`~ai_assistant.core.errors.MemoryStoreStaleError`, which
    ``AssistantEngine.learn`` can emit under the ``MemoryStoreError`` it already
    declares (ADR-0219 §5); ``wire/errors.py`` renders a code as the exception type's
    own *concrete* class name, never flattened to a declared base, because doing so
    would hand a client "a classification the server did not make" (ADR-0077 §3); and
    the decode side resolves that code with ``getattr(core_errors, code, None)``,
    raising ``ProtocolError`` when it cannot. So a version 22 hub emits a frame a
    version 21 peer refuses, one-directionally, which is all §9 asks. The **field**
    beside it is deliberately *not* a ground, and ADR-0219 §6 runs the test on it
    separately: ``MemoryBase.revision`` is additive and defaulted on a type that does
    not set ``extra="forbid"``, which is ADR-0213 §11's ruling on the same envelope,
    and the reverse direction does not exist because no ``AssistantEngine`` method
    takes a ``MemoryRecord`` as an argument. The **second** limb is not met: no
    wire-carried type is minted and ADR-0087 §2c's scalar table gains no row.

    **ADR-0217 §9 is under the second limb alone**, and moves only the version, to 23
    against the same forty methods — its own §7 adds two methods, but those are a
    later change with a bump of their own (§11's ordering). What fires the limb here
    is a **removal**: ``MemoryBase`` gains ``placement`` and ``Provenance`` loses
    ``supplied_withheld_content``. ADR-0213 §11 ruled no bump for *adding* ``topics``
    to the same envelope, because "an older peer decoding a newer hub's record ignores
    a member it does not know" — and a removed member is not ignored, its default is
    *read*. Neither type sets ``extra="forbid"``, so no decode fails in either
    direction, which is precisely the hazard: a peer at 22 reads
    ``supplied_withheld_content`` as its ``False`` default on a record whose placement
    is ``OWNER``, and a peer at 23 reads the default placement on a record an older
    hub had narrowed. Both are §9's "accepted with a different meaning", on the one
    value where the meaning lost is the restrictive one. The types are wire-carried
    through ``TurnResult.memories``, which ADR-0210 §8 reasons from in terms.

    **ADR-0217 §7 is under the second limb too**, and moves only the version, to 24
    against the same forty methods — the second of the three bumps §9 spends, and
    the first here whose ground is a member of an **argument** rather than of a
    result. ``FeedbackEvent`` gains ``guarded``, the owner's explicit act placing
    what a piece of feedback establishes for themselves alone, and
    ``AssistantEngine.learn`` takes a whole ``FeedbackEvent``. ``FeedbackEvent``
    does not set ``extra="forbid"``, so a client at 24 sending ``guarded: true`` to
    a hub at 23 is **not refused** — it is accepted with the member ignored, the
    owner's act recorded nowhere and the record left speakable on a channel of
    unbounded audience. That is §9's "accepted with a different meaning" again,
    with the direction reversed: 23's hazard is an old peer misreading a result,
    and this one is an old hub misreading an instruction. ADR-0213 §11's ruling on
    a defaulted addition is not reached, because it reasons about a *result* an
    older peer merely ignores and nothing acts on. The **method set does not
    move** — ``learn`` already exists and its signature is unchanged, the member
    riding the event the Protocol already takes — and ADR-0087 §2c's scalar table
    gains no row, ``bool`` being a shape ``project`` already carries.

    **ADR-0217 §7's two acts are under the first limb**, and they are the first
    change since ADR-0200 §3 to move the method set: ``guard`` and ``unguard`` take it
    to **forty-two** and the version to 25. ADR-0210 §8 names that limb in terms —
    "§9's reach is the frame — its encoding, the validity of a wire-carried ``core``
    type, and **the promoted surface's method set**" — and ``wire.surface.METHODS`` is
    derived from the Protocol, so a peer at 25 naming ``guard`` reaches a hub at 24
    that does not serve it. It is the **third and last** of the three bumps ADR-0217
    §9 spends, each on its own ground and in its own change, and the only one of them
    under this limb.

    **The return type is deliberately not the ground**, and the distinction is worth
    stating because it is a ``core`` model: ``Placement`` has crossed the wire since
    23, inside ``MemoryBase.placement``, so it is minted here by nothing and ADR-0087
    §2c's scalar table gains no row. What is new is a *method* that returns it. A
    member added to ``Placement`` itself would be the second limb again and would owe
    the test afresh.

    **ADR-0225 §14's seven are under the first limb too**, and they take the set to
    **forty-nine** and the version to 26: four reads, two destroys and a size report,
    all on the transcript archive. §14 states the obligation rather than weighing it —
    "Lane C moves ``PROTOCOL_VERSION``. Adding a method to the engine surface is a
    method-set change, and the obligation falls on the change that adds the method, in
    that same change" — and it states the other half too, that the archive's own store
    lane "moves it not at all: no type it adds crosses ``wire/`` or ``service/``".

    **The three new ``core`` models are not a second ground**, and it is worth
    separating because ADR-0124 §9's second limb is about exactly this shape.
    ``TranscriptEntry``, ``TranscriptHit`` and ``TranscriptArchiveSize`` arrive **on
    the new methods only**, so no value a version 25 peer emits or decodes changes
    shape: an old hub cannot be sent one, because it declines the method first. A
    member added to any of the three later would be the second limb and would owe this
    test afresh.

    **ADR-0228 §6 is under the second limb and moves the version alone**, to **27**,
    with the method set unmoved at forty-nine. ``ActionPlan`` gains ``supersedes``
    (§5); ``ActionPlan`` is carried to a client inside ``TurnOutcome.turn.plan``;
    ``wire/codec.py``'s projection dumps **every** field of a model, defaults
    included; and ``ActionPlan`` sets ``extra="forbid"``. So a peer whose
    ``ActionPlan`` predates the field fails to decode every ``TurnOutcome`` a newer
    hub sends, on every turn rather than on a revising one. ADR-0228 §12 adds no
    Protocol, no member to one and no parameter to any signature, which is why the
    first limb is not reached — and §6 is explicit that no lane reads it as authority
    for bumping on a defaulted addition *alone*: what obliges the move is the
    conjunction, and ADR-0213 §11's no-bump ruling stands for the case it decided,
    which the version log distinguishes on the express ground that neither type there
    sets ``extra="forbid"``.

    **ADR-0233 §15 is under the second limb and moves the version alone**, to
    **29**, with the method set unmoved at forty-nine. ``ConfirmationEgress`` gains
    ``coverage`` (§4); that model is carried to a client on
    ``TurnOutcome.step.confirmation`` and as the element type of
    ``pending_confirmations``; the projection dumps every field; and the model sets
    ``extra="forbid"``. It is the same model and the same route that moved 11 for
    ``planned_with_external_content``, so the arithmetic is checked again rather
    than inherited. ADR-0233 §13's first clause adds no Protocol, no method and no
    gateway route, which is why the first limb is not reached, and the ``core``
    models it adds beside the confirmation shape —
    :class:`~ai_assistant.core.types.SpanCoverage`'s carrier on ``EgressBinding``
    and :class:`~ai_assistant.core.types.CoverageUnrecordedBinding` — are not a
    second ground: ``PermissionDecision`` is named nowhere under ``wire/`` and is
    returned by no promoted method, so widening its union changes no value a peer
    emits or decodes.

    **ADR-0231 §16 is under the second limb and moves the version alone**, to
    **30**, with the method set unmoved at forty-nine. ``ReadKind`` gains
    ``WEB_SEARCH`` (§1); a ``ReadAsk`` is carried to a client inside
    ``TurnOutcome.turn.plan``; and the projection renders an ``Enum`` as its
    ``value``, so the string ``"web_search"`` crosses to a peer whose enumeration is
    closed against it. **What it does *not* rest on is the limb the two entries above
    share**: §1 gives this kind no field at all, so there is no defaulted member for
    ``extra="forbid"`` to refuse, and the closed enumeration is the whole of the
    break. ADR-0231 §17's Lane 4 adds no Protocol, no method and no gateway route,
    which is why the first limb is not reached — and the two Protocols ADR-0231
    decides, ``QueryComposer`` (since retired, ADR-0309 §5) and
    :class:`~ai_assistant.core.protocols.WebSearcher`, are on neither the promoted
    surface nor any earlier bump's ground.

    **ADR-0235 §10 is the first entry under both limbs at once**, and it moves the
    set to **fifty-four** and the version to **31**. The first limb twice over: the
    promoted method set grows by five (§4), and ``resume``'s declared arguments grow
    by one, ``remember_recipients_until`` (§2) — an argument a version 30 hub's own
    adapter does not know. The second limb beside them: ``TurnOutcome`` gains
    ``recipient_grant``, which crosses on **every** turn call's result payload, and
    that model sets ``extra="forbid"`` while the projection dumps every field, so a
    version 30 client fails ``extra_forbidden`` on the first turn a version 31 hub
    answers. Each ground obliges the move on its own and §10 requires the entry to
    record all three rather than fold them into one.

    **ADR-0235 fixes no number and says why**: "any figure written here is a fact
    about a tree that may move again before the lane does", so the lane read the
    constant at 30 and moved it by one. That is what this pin is for.

    **32 is ADR-0240 §11**, and the method set does not move with it: that decision
    admits ``STRUCTURED_READ`` to ``ReadKind`` and gives ``ReadAsk`` a ``structure``
    field, so it is under ADR-0124 §9's **second** limb on both halves at once — a
    closed enumeration gaining a member, and a defaulted field the projection emits
    on every ask that ``extra="forbid"`` then refuses. The one Protocol it widens is
    ``Planner``, which is on neither promoted surface. §11 fixes no number either,
    and for the sharper reason that another lane had 31 → 32 already scheduled.

    **35 is ADR-0244 §17**, and the method set moves with it — the **only** entry on
    this pin since ADR-0242 §11 where both numbers move, and §17 states the move up
    front rather than leaving the implementing lane to find it. It meets ADR-0124 §9
    three times over: ``Confirmation`` gains a **required** member on an
    ``extra="forbid"`` model (so **both** directions fail to decode, where every
    ``TurnOutcome`` entry above fails in one), ``TurnOutcome`` gains two members a
    projection emits, and ``AssistantEngine`` gains ``cancel_read``. §17 fixes no
    numeral, for the reason every section above it does not.

    **36 is ADR-0247 §10, and it is under the second limb alone** — the first entry on
    this pin where the wire-carried type is **narrowed** rather than widened.
    ``SearchNotServiced`` loses ``SEARCH_DISABLED`` and ``NOT_ADMITTED``, it is carried
    on ``TurnOutcome.search_not_serviced``, and a peer at 36 handed either value by a
    peer at 35 fails to decode it — "a change to a wire-carried ``core`` type that makes
    a value one peer emits invalid for the other", read in the direction a default
    cannot cover. The method set does **not** move and stands at fifty-eight: the three
    ``ConversationStore`` members ADR-0247 §5 removes are in-process reads no peer
    emits, and that store is on neither promoted surface. §10 fixes the numeral, which
    is why this entry names one.

    **37 is ADR-0248 §7, and it is under the second limb alone** — the wire-carried
    type **widened**, which is this pin's ordinary shape rather than 36's. ``TurnResult``
    gains ``utterance``, the user's own words carried as a value of their own;
    ``TurnResult`` rides ``TurnOutcome.turn``, ``TurnOutcome`` is what the promoted
    surface returns, ``TurnResult`` is ``extra="forbid"``, and ``project`` renders a
    model by ``model_dump()`` — so a hub at 37 emits an ``"utterance"`` member on every
    turn and a client at 36 fails it with ``extra_forbidden``. ``ParkedRead`` gaining the
    same field is **not** a second ground: it is an in-process store record no peer
    emits. The method set does **not** move and stands at fifty-eight: ADR-0248 changes
    no Protocol at all (§7). §7 fixes the numeral, which is why this entry names one.

    **39 is ADR-0251 §16, and it is under the second limb alone** — the wire-carried
    type widened by exactly one defaulted member. ``AttemptEffort`` gains ``kind``, an
    ``AttemptKind | None``; ``AttemptEffort`` rides ``GoalAttempt``, ``GoalAttempt`` is
    what the promoted surface's attempt-facing methods return, both models are
    ``extra="forbid"``, and ``project`` renders a model by ``model_dump()`` — so a hub
    at 39 emits a ``"kind"`` member on every attempt and a client at 38 fails it with
    ``extra_forbidden``. ``ReadOutcomeKind`` and the outcome model are **not** a second
    ground: both exist only as an in-process argument to ``Planner.plan``, and no
    wire-carried type gains a field of either. The method set does **not** move and
    stands at fifty-eight: ``Planner`` changes — BREAKING under golden rule 5 — and is
    on neither promoted surface. §16 fixes the numeral, which is why this entry names
    one.

    **41 is ADR-0253 §10, and it is under the second limb alone** — the wire-carried
    type widened, which is this pin's ordinary shape. ``PlanStep`` gains five defaulted
    members and ``ActionPlan`` gains ``interpretations``; an ``ActionPlan`` rides
    ``TurnResult.plan``, ``TurnResult`` rides ``TurnOutcome.turn``, all three models are
    ``extra="forbid"``, and ``project`` renders a model by ``model_dump()`` — so a hub
    at 41 emits six members on every plan and a client at 40 fails each with
    ``extra_forbidden``. ``GoalElement`` gaining ``id`` and ``applicability`` is **not**
    a second ground (§10): ``TurnResult.goal`` is a ``GoalBrief``, whose
    ``BriefElement`` carries "exactly ``text`` and ``ground``", and a
    ``GoalInterpretation`` crosses no frame. Neither is ``GoalEvidence`` gaining
    ``interpreted_output``, which ADR-0252 §12 already ruled moves no wire version. The
    method set does **not** move and stands at sixty-one: ``Planner`` and ``PlanStore``
    change — BREAKING under golden rule 5 — and neither is on a promoted surface, and
    ``PlanStore`` gains no member at all. §10 fixes no numeral and says why: "the figure
    is the tree's and not this decision's".

    **42 is ADR-0254 §16 and §20's Lane 1, and it is under the second limb twice
    over.** ``PermissionRuling`` gains ``authorised_goal`` and ``ToolDefinition``
    gains ``system_supplied``; a ``PermissionRuling`` rides inside a
    ``PermissionDecision``, a ``ToolDefinition`` rides inside the same decision, a
    decision crosses the promoted surface today, both models are ``extra="forbid"``
    and ``project`` renders a model by ``model_dump()`` — so a hub at 42 emits both
    members on every decision it sends and a client at 41 fails each with
    ``extra_forbidden``. ``ActionRequest`` gaining ``goal`` is **not** a third
    ground: it crosses no frame. The method set does **not** move and stands at
    sixty-one: Lane 1 adds three Protocols — BREAKING under golden rule 5 — and none
    of them is promoted; ``AssistantEngine``'s two new members are **Lane 3's** and
    move it then. §20 fixes no numeral and says why — other lanes of that batch move
    the same constant, so "a number written in this document would be a claim about
    an order nobody controls".

    **43 is ADR-0264 §7's lane 1, and it is under the second limb alone.**
    ``TurnOutcome`` gains ``outbound_statement``, that model is ``extra="forbid"``,
    ``project`` renders a model by ``model_dump()`` and a ``TurnOutcome`` is what every
    turn call returns — so a hub at 43 emits ``"outbound_statement": null`` on every
    turn it sends and a client at 42 fails it with ``extra_forbidden``. A defaulted
    member is still a shape change, exactly as the entries at 39, 40 and 42 say. The
    method set does **not** move: lane 1 adds no ``AssistantEngine`` member, and lane 2
    renders the statement in ``interfaces/cli.py`` and changes no ``core`` type at all.
    ADR-0264 fixes no numeral, so 42 is what the tree held when that lane branched.

    **44 is ADR-0260 §11's L1, and it is under the second limb alone.**
    ``TurnOutcome`` gains ``forecast_not_read`` on the same argument
    ``outbound_statement`` moved it on one version back, and three more ``core`` shapes
    move with it: ``ReadKind`` gains a member, ``OutboundDestination`` gains a member,
    and ``CarriedProvenance`` and ``EgressBinding`` each gain ``forecast_reach``, which
    an ``extra="forbid"`` decode at 43 refuses on every binding a hub at 44 renders. The
    method set does **not** move: ADR-0260's L1 adds no ``AssistantEngine`` member and
    no gateway route. §11 fixes no numeral and says why — "more than one lane in flight
    moves it and a number written here would be a claim that goes stale silently" — so
    43 is what the tree held when this lane branched.

    **45 is where both numbers move together for ADR-0254 §20's Lane 3**, which is the
    first entry in this docstring's run where they do: that lane adds **two** methods to
    the promoted surface — ADR-0124 §9's first limb — **and** a member to
    ``Confirmation`` and one to ``TurnOutcome`` — its second, twice — so 61 becomes 63
    and 44 becomes 45. ADR-0254 §16 and §20 fix no numeral either, for the reason they
    state: other lanes of the batch move the same constant and a number in the document
    would be a claim about an order nobody controls — which is exactly what happened
    here, this lane having been written at 44 and re-bumped once ADR-0260's L1 landed
    first.

    **46 is ADR-0265 §5's L1, and it is straight back under the second limb alone** —
    the entry above being the run's one both-limbs move rather than a new normal. Two
    wire-carried ``core`` shapes move: ``GoalBrief`` gains ``actions`` and is what
    ``TurnResult.goal`` carries, and ``PlanStep`` gains ``intended_action`` and rides
    inside ``ActionPlan``, which is ``TurnResult.plan``. Both set ``extra="forbid"``
    and ``project`` renders a model by ``model_dump()``, so a hub at 46 emits
    ``"actions": []`` on every turn and ``"intended_action": null`` on every step, and
    a client at 45 refuses each. **The method set does not move and stays at 63**:
    ADR-0265's L1 adds no ``AssistantEngine`` member and no gateway route, so the two
    numbers part company again immediately — which is what this pin exists to make a
    lane say out loud rather than discover. §5 fixes no numeral, so this lane was
    written 45 and re-bumped to 46 when ADR-0254 §20's Lane 3 landed first, on that
    entry's own instruction. **``Goal`` is not the ground**, though §5 names it:
    ``TurnResult.goal`` is a ``GoalBrief`` (ADR-0249 §11) and no frame carries a
    ``Goal`` — the correction is a dated note on ADR-0265 and closes #2400.

    **47 is ADR-0266 §11's L1, and it is under the second limb alone.**
    ``ToolDefinition`` gains ``bounded_arguments`` and crosses the promoted surface
    inside a ``PermissionDecision``, and that record itself gains ``intended_action``
    — two ``core`` shapes, one bump, and ADR-0266 §11 says there is no third:
    ``CoverageView``'s ``kind`` and ``ValueBound``'s ``maximum_exclusive`` cross only
    inside a ``Confirmation``, which the entry at 45 landed, so they ride this bump
    rather than adding to it, and ``ActionRequest`` crosses no frame at all. **The
    method set does not move and stays at 63**: L1 adds no ``AssistantEngine`` member
    and no gateway route, so the two numbers part company for a second consecutive
    entry. §11 fixes no numeral either, and this lane was written **46** and re-bumped
    to **47** when ADR-0265's L1 landed first — on that entry's own instruction, and
    the reason every entry above it gives.

    **48 is ADR-0267 §11's Q1, and it is under the second limb alone.**
    ``ToolDefinition`` gains ``quoted_output`` and crosses the promoted surface inside
    a ``PermissionDecision``, and ``AuthorizationProjection`` gains ``quote`` and
    crosses one inside a ``Confirmation`` — two ``core`` shapes, one bump, and §11 says
    there is no third: ``QuoteView`` reaches a frame only inside the projection,
    ``Goal`` reaches none at all (``TurnResult.goal`` is a ``GoalBrief``, and
    ``PlanExport`` crosses no frame), and ``Authorization`` crosses whole in no frame
    either, so ``quoted`` adds no ground. **The method set does not move and stays at
    63**: Q1 adds no ``AssistantEngine`` member and no gateway route, so the two
    numbers part company for a third consecutive entry. §11 fixes no numeral either,
    and this lane was written **48** at a base holding 47.
    **49 is ADR-0261 §10's L1, and it is under the second limb alone, four times
    over.** ``GoalAbandonment`` gains ``ABANDONED_EFFECT_IN_FLIGHT`` and is returned by
    the promoted ``abandon_goal``, so a client one version back validates a value
    against a three-member enumeration; ``GoalSummary`` gains ``effect_in_flight`` and
    ``TurnOutcome`` gains ``drive_withheld``, both ``extra="forbid"`` models a promoted
    method returns, so an older peer refuses **every** listed goal and **every** turn;
    and ``ClaimRefused`` is minted, which can cross as an error payload whose unknown
    ``code`` ADR-0085 §10a makes a protocol violation rather than a widening — the
    handshake being what keeps that safe, and this bump being what keeps the handshake
    true. ``AttemptOutcome``'s new member is **not** among them: it rides a
    ``GoalAttempt``, which no peer emits, so its version ground is
    ``PlanExport.schema_version`` alone. **The method set does not move and stays at
    63**: L1 adds no ``AssistantEngine`` member and no gateway route, so the two numbers
    part company for a **fourth** consecutive entry. ADR-0261 §10 fixes no numeral —
    *"the figure is the tree's"* — and this lane was written **48** at a base holding
    47, then re-bumped to **49** when ADR-0267's Q1 landed 48 first, on that entry's
    own instruction. ADR-0259's L1 also moves it and re-bumps in its turn.

    **50 is ADR-0259 §9's L1, and it is under the second limb alone, on three grounds.**
    ``Disposition`` gains ``EFFECT_ALREADY_CLAIMED`` and ``EFFECT_UNSCOPED`` — a
    ``StrEnum`` value a client at 49 refuses against its own closed enumeration, which
    is the entry at 5's shape; ``TurnOutcome`` gains ``satisfied_from_earlier``; and
    ``StepExecution`` gains the two satisfaction marks, emitted on every step of every
    ``ExecutionState`` a ``StepOutcome`` carries. **The method set does not move and
    stays at 63**: L1 adds no ``AssistantEngine`` member and no gateway route, so the
    two numbers part company for a **fifth** consecutive entry. §9 fixes no numeral
    either, and this lane was written **48**, re-bumped to **49** when ADR-0267 §11's
    Q1 landed 48 first, and re-bumped again to **50** when ADR-0261 §10's L1 landed 49
    — on both those entries' own instruction, and the reason every entry above them
    gives.

    **51 is ADR-0262 §8's L1, and it is under the second limb alone, on two grounds.**
    ``TurnOutcome`` gains ``attempt_report``, defaulted ``None`` and emitted on every
    outcome that crosses, which a client at 50 fails with ``extra_forbidden``; and
    ``ToolDefinition`` gains ``postconditions``, which crosses because
    ``ActionRequest.tool`` and ``PermissionDecision.tool`` embed the whole definition by
    value. ``AttemptTransition``'s ``execution_versions`` is **not** a third ground — it
    is ``PlanStore``'s write command and no wire operation takes one — and no enumeration
    gains a member at all. **The method set does not move and stays at 63**: L1 adds no
    ``AssistantEngine`` member and no gateway route, so the two numbers part company for a
    **sixth** consecutive entry. §8 fixes no numeral either — it records **44** as a dated
    observation — and this lane was written **51** at a base holding 50.

    **52 is ADR-0271 §8's P1, and it is under the second limb alone, on two grounds.**
    ``PermissionRuling`` gains ``proved_quote`` — the ``ActionQuote`` the coverage
    comparison was proved against, by value — and ``ToolDefinition`` gains
    ``charged_output``; both ride a ``PermissionDecision``, which three promoted methods
    return, and both models set ``extra="forbid"``, so a client at 51 fails every
    decision with ``extra_forbidden``. ``ChargedOutput`` is minted and reaches a frame
    only inside the declaration's new member, so it adds no third ground;
    ``ActionQuote`` reaches one for the **first** time and rides the first ground rather
    than adding to it. ``PermissionDecision`` itself gains no field and no enumeration
    gains a member. **The method set does not move and stays at 63**: P1 adds no
    ``AssistantEngine`` member and no gateway route, so the two numbers part company for
    a **seventh** consecutive entry. §8 fixes no numeral either — *"The integer is chosen
    at P1's own base"* — and this lane was written **52** at a base holding 51.

    **66 is ADR-0283 §3:4's lane 1, under the second limb alone, on one ground.**
    ``ActivationLinks`` gains ``parks``, defaulted ``None`` and emitted on every
    wire-carried ``EpisodeProcessingRecord``, which a client at 65 fails with
    ``extra_forbidden``. The three ``MemoryStore`` reads and their result types reach no
    frame. **The method set does not move and stays at 67**: the lane adds no
    ``AssistantEngine`` member and no gateway route.

    **67 is ADR-0283 §9's lane 7, under the second limb alone, on one ground.**
    ``TranscriptEntry`` loses ``ordinal``, so an entry a hub at 66 emits with
    ``ordinal`` present fails a client at 67 with ``extra_forbidden``. **The method set
    does not move and stays at 67**: the lane adds no ``AssistantEngine`` member and
    no gateway route.

    **68 is ADR-0284 §11's lane 1, under the second limb alone, on one ground.**
    ``RecordedChannelTrigger`` gains ``origin`` and ``StageEntry`` gains
    ``step_disposition`` and ``route_outcome``, each defaulted ``None`` and emitted on
    every wire-carried ``EpisodeProcessingRecord``, which a client at 67 fails with
    ``extra_forbidden``; ``ControllerRule`` gains ``park_answered``, which it fails as
    an unknown member. ``EpisodeProjection`` reaches no frame. **The method set does
    not move and stays at 67**: the lane adds no ``AssistantEngine`` member and no
    gateway route.

    **69 is ADR-0284 §11's lane 6, under the second limb alone, on three grounds.**
    ``EpisodeProcessingRecord`` moves to ``schema_version`` 5 and loses
    ``response_kind`` and ``model_eligible``, renaming ``reply_degraded`` and
    ``spoken_degraded``; ``RecordedChannelTrigger`` loses ``conversation`` and its
    ``origin`` is required; and ``EpisodeSummary`` loses ``response_kind``, with
    ``EpisodeResponseKind`` gone from the surface. A record a hub at 68 emits fails a
    client at 69 with ``extra_forbidden`` and the reverse, so the handshake has to
    refuse the pairing. **The method set does not move and stays at 67**: the lane
    adds no ``AssistantEngine`` member and no gateway route.

    **70 is ADR-0285 §2, under the first limb**, which moves both numbers the other
    way. ``AssistantEngine.observe`` is removed, so the method set falls to **66**,
    and ``ObservationReport`` and ``ObservedProposal`` leave the surface with it. A
    client at 69 may call a method a hub at 70 no longer answers, which is ADR-0285
    §2's own ground for the bump.

    **71 is ADR-0286 §15's lane 1, under the second limb alone, on two grounds.**
    ``EpisodeProcessingRecord.status``, ``reason`` and ``ended_at`` become optional,
    so an open record a hub at 71 emits carries a ``null`` a client at 70 refuses;
    and ``ProcessingReason`` and ``ControllerRule`` each gain ``hub_stopped``, which
    a client at 70 fails as an unknown member. **The method set does not move and
    stays at 66**: the lane adds no ``AssistantEngine`` member and no gateway route.

    **72 is ADR-0286 §15's lane 2, under the second limb alone.**
    ``EpisodeProcessingRecord.schema_version`` becomes ``Literal[6]`` (§13:1), so a
    record a hub at 72 emits fails a client at 71 as a literal mismatch and the
    reverse. **The method set does not move and stays at 66**: ``MemoryStore`` gains
    ``open_episodes``, which is no ``AssistantEngine`` member and no gateway route.

    **73 is ADR-0287 §3, under the first limb.** ``AssistantEngine`` loses its seven
    transcript-archive members, so the method set falls to **59**: a client at 72 may
    call an operation a hub at 73 no longer answers, which is §3's own ground for the
    bump. ``TranscriptEntry``, ``TranscriptHit`` and ``TranscriptArchiveSize`` leave
    the surface with them.

    **75 is ADR-0294 §4, on a method's arguments rather than on the method set.**
    ``AssistantEngine.grant`` refuses a scope naming ``INGEST``, which a hub at 74
    accepted, so a frame a client at 74 may send is refused by a hub at 75 — ADR-0294
    §5's own ground for the bump, which ADR-0124 §9:2 reaches through "a method's
    arguments". **The method set does not move and stays at 68.**

    **76 is ADR-0293 §11, under the first limb.** ``AssistantEngine`` gains the nine
    members of the conversation's chat space, so the method set rises to **77**: a
    client at 76 may call an operation a hub at 75 does not answer. ``conversation``'s
    digest gains two members a client at 75 refuses as unknown, and
    ``forget_conversation`` stops deleting the conversation.

    **77 is ADR-0297 §6:3, under the first limb and the second.** ``AssistantEngine``
    gains ``stop_activation``, so the method set rises to **78**: a client at 77 may
    call an operation a hub at 76 does not answer. ``ActivationStop``,
    ``ActivationStoppedError`` and ``TurnOutcome.stopped`` cross with it, and
    ``ControllerRule`` and ``ProcessingReason`` each gain ``stopped`` on the
    wire-carried episode record, which a peer at 76 refuses as unknown.

    **78 is ADR-0298 §1:4 and §6:3, on the envelope and the error mapping.** A
    ``request`` frame may carry ``acting_for``, which a peer at 77 refuses as a member
    no protocol version declares, and ``DeviceRefusedError`` joins the error mapping,
    which a client at 77 cannot reconstruct. **The method set does not move and stays
    at 78.**

    **79 is ADR-0293 §11, under the first limb.** ``AssistantEngine`` loses
    ``converse_streaming``, ``receive_streaming`` and ``learn``, so the method set falls
    to **75**: a client at 78 may call an operation a hub at 79 no longer answers.
    ``receive`` refuses the text conversational combination a hub at 78 accepted, and
    ``LearnOutcome``, ``IngestSummary``, ``LearnDecision``, ``QueuedQuestion`` and
    ``QueueOutcome`` leave the surface with ``learn``.

    **80 is ADR-0298 §7, under the first limb.** ``AssistantEngine`` gains the change
    stream, ``follow_chat``, so the method set rises to **76**: a client at 79 may call
    an operation a hub at 79 does not answer. ``ChatStreamChunk`` and
    ``ChatStreamEnd`` cross with it, and the heartbeat interval and dead-peer timeout
    both ends read are protocol constants (§7:11).

    **81 is ADR-0300 §3:15 and §12:2, on a wire-carried core type.** ``StoryActor``
    gains ``understanding``, ``planning`` and ``matters_pass``, which the story view
    and the story log carry, so a client at 80 refuses a line a hub at 81 may write.
    **The method set does not move and stays at 76.**

    **82 is ADR-0300 §12:1, on the wire-carried episode record.**
    ``ActivationUnderstanding`` gains ``story_links``, ``ControllerStage`` gains
    ``story_links`` and ``ControllerRule`` gains ``story_links_unrecorded``, all on
    ``EpisodicMemory.processing_record``, so a peer at 81 refuses a record a hub at 82
    may write (ADR-0280 §7:4). **The method set does not move and stays at 76.**

    **83 is ADR-0300 §12:1 again, for recall's stories.** ``RecalledItem`` gains
    ``stories`` (§7:2), on the recall result ``EpisodicMemory.processing_record``
    carries, so a peer at 82 refuses a record a hub at 83 may write (ADR-0280 §7:4).
    **The method set does not move and stays at 76.**

    **84 is ADR-0300 §8:3, under the first limb.** ``AssistantEngine`` gains the
    four story commands, ``story_page``, ``story_standing``, ``add_story_note`` and
    ``move_story_members``, so the method set rises to **80**: a client at 83 may call
    an operation a hub at 83 does not answer. The page's types and ``StoryStanding``
    first cross the wire with them (§12:2).

    **85 is ADR-0302 §8:1, on wire-carried core types.** ``StoryChange`` gains
    ``decided``, and ``StoryLogLine`` the flag and the outcome a ``decided`` line
    carries, on the engine's story log; ``StoryRefusalReason`` gains ``unknown_flag``
    and ``already_decided`` and ``StoryRefusal`` gains ``flag``, on its story writes;
    and ``StoryPageRefusalReason`` gains ``not_held`` and ``StoryPageRefusal``
    ``activation``, on the story commands. A peer at 84 refuses a line or a refusal a
    hub at 85 may write. **The method set does not move and stays at 80.**

    **86 is ADR-0303 §11:1, on wire-carried core types.** ``StoryNote`` records
    ``written_during`` in place of ``rests_on``, ``StoryPageLine`` carries its text
    alone, and ``StoryPageView`` carries the page's mark or that it was withheld and
    the story's notes newest first (``StoryPageViewNote``), on the story commands; and
    ``StoryDecision`` gains ``not_applied``, on the engine's story log. A peer at 85
    refuses a page view or a line a hub at 86 may write. **The method set does not
    move and stays at 80.**

    **87 is ADR-0303 §11:2, under the first limb.** ``split_story`` and
    ``move_story_members`` each gain the keyword ``notes``, the notes that go with the
    members (§10:1): a change to a method's arguments. ``wire.surface``'s argument
    adapter is derived from the signature, so a hub at 86 refuses a request at 87
    naming ``notes``. **The method set does not move and stays at 80.**

    **88 is ADR-0304 §2, under the first limb.** A story's page is renamed its
    summary: ``story_page`` becomes ``story_summary``, a command the wire routes, and
    the page's types the story commands carry take *summary* in their names, with
    ``page_moved_on`` becoming ``summary_moved_on``. A client at 87 calls a command a
    hub at 88 does not answer. **The method set does not move and stays at 80.**

    **89 is ADR-0304 §8, on a wire-carried core type.** ``UnderstandingReferent.kind``
    gains ``story``, on the understanding ``EpisodicMemory.processing_record``
    carries, so a peer at 88 refuses a record a hub at 89 may write (ADR-0280 §7:4).
    **The method set does not move and stays at 80.**

    **90 is ADR-0304 §9, on a wire-carried core type.** A note moves on its own:
    ``StoryRefusalReason`` gains ``no_notes``, which the engine's story writes carry,
    and ``StoryChange`` gains ``note_moved_out`` and ``note_moved_in`` with
    ``StoryLogLine``'s ``note``, which the engine's story log carries, so a peer at 89
    refuses a line or a refusal a hub at 90 may send (§9:10, ADR-0124 §9:2).
    ``move_story_members`` takes its members defaulting to none, which changes the
    adapter derived from its signature but no method's name. **The method set does
    not move and stays at 80.**

    **91 is ADR-0306 §6:6, on a wire-carried core type.** ``ToolDefinition`` gains five
    required fields and ``PermissionDecision`` the field ``effect``, both carried in
    every decision the engine's decision reads return, so a peer at 90 refuses them as
    extra (ADR-0124 §9:2). **The method set does not move and stays at 80.**

    **92 is ADR-0307 §10:3, on a wire-carried core type.** The episode's processing
    record gains ``rounds`` and ``labels`` and moves to ``schema_version`` 7, so a peer
    at 91 refuses a record a hub at 92 sends (ADR-0124 §9:2). **The method set does
    not move and stays at 80.**

    **93 is ADR-0308 §7:2, on a wire-carried core type.** The episode's processing
    record gains ``digests`` and moves to ``schema_version`` 8, so a peer at 92
    refuses a record a hub at 93 sends (ADR-0124 §9:2). **The method set does not
    move and stays at 80.**

    **94 is ADR-0309 §3:2 and ADR-0307 §10, on a wire-carried core type.**
    ``ControllerStage`` and ``ControllerRule`` gain the phases' members, which the
    episode's stage entries carry, so a peer at 93 refuses a record a hub at 94 sends
    (ADR-0124 §9:2). **The method set does not move and stays at 80.**

    **95 is ADR-0308 §7:2, on a wire-carried core type.** The episode's processing
    record gains ``recall_second_run`` and moves to ``schema_version`` 9, and
    ``RecallCue`` and ``ControllerRule`` gain the second run's members, so a peer at 94
    refuses a record a hub at 95 sends (ADR-0124 §9:2). **The method set does not
    move and stays at 80.**

    **96 is ADR-0308 §4:5, on a wire-carried core type.** ``ControllerRule`` gains
    ``recall_undigested``, which the episode's stage entries carry, so a peer at 95
    refuses a record a hub at 96 sends (ADR-0124 §9:2). **The method set does not move
    and stays at 80.**

    **97 is ADR-0307 §5:4, on a wire-carried core type.** ``StoryRefusalReason`` gains
    ``note_not_held``, which the engine's story writes carry, so a peer at 96 refuses
    a refusal a hub at 97 may send (ADR-0124 §9:2). **The method set does not move and
    stays at 80.**

    **98 is ADR-0313 §4:4, on a wire-carried core type.** ``InformationalEventResult``
    loses ``summary`` and gains ``ended``, which ``receive``'s result carries for an
    event, so a peer at 97 refuses a result a hub at 98 sends (§6:4, ADR-0124 §9:2).
    **The method set does not move and stays at 80.**

    **99 is ADR-0315 §5, on a wire-carried core type.** ``PlanningRound`` loses
    ``another_round`` and the episode's processing record moves to ``schema_version``
    10, so a peer at 98 refuses a record a hub at 99 sends (ADR-0124 §9:2). **The
    method set does not move and stays at 80.**

    **100 is ADR-0313 §3:1, §4:2 and §4:6, under both limbs.** ``AssistantEngine``
    loses ``converse_spoken``, so the method set falls to **79** and a client at 99 may
    call an operation a hub at 100 no longer answers; and ``ChannelInput`` loses
    ``conversation`` and ``ChannelOutcome`` loses ``SpokenChannelResult``, wire-carried
    core types a peer at 99 sends and accepts in shapes a hub at 100 refuses (§6:4,
    ADR-0124 §9:2).

    **101 is ADR-0309 §5:1 and ADR-0313 §4:6, under both limbs.** ``AssistantEngine``
    loses ``converse``, ``resume``, ``cancel_read`` and ``pending_confirmations``, so
    the method set falls to **75** and a client at 100 may call four operations a hub
    at 101 no longer answers; and ``ChannelOutcome`` loses ``TextChannelResult``, a
    wire-carried core type (§6:4, ADR-0124 §9:2).

    **102 is ADR-0309 §5:1 and ADR-0313 §5:1, on the method set.**
    ``AssistantEngine`` loses eleven members, so the method set falls to **64** and
    a client at 101 may call eleven operations a hub at 102 no longer answers
    (ADR-0313 §6:4, ADR-0124 §9:2).

    **103 is ADR-0313 §4:5 and ADR-0309 §5, on the error vocabulary.**
    ``ChannelProcessingError``, ``ChannelProcessingTimeoutError`` and
    ``UnknownContinuationError`` leave ``core.errors``, by whose names the wire
    rebuilds an error, so a hub at 102 may name a class a client at 103 no longer
    has (ADR-0313 §6:4, ADR-0124 §9:2). **The method set does not move and stays at 64.**

    **104 is ADR-0318 §7:3, on wire-carried core types.** The episode record
    ``episode_chunk`` carries loses its links, resume trigger, compose-stage
    degradation and stage verdicts and moves to ``schema_version`` 11;
    ``ProcessingStatus``, ``ProcessingReason``, ``UnderstandingOmission``,
    ``ControllerStage`` and ``ControllerRule`` lose members; ``PermissionDecision``
    loses ``step_id`` and ``execution_id``; and ``GrantScope`` loses ``facet``. A peer
    at 103 sends and accepts shapes a hub at 104 refuses (ADR-0124 §9:2). **The method
    set does not move and stays at 64** (ADR-0318 §2:1).

    **105 is ADR-0313 §6:4, on wire-carried core types and the error vocabulary.**
    ``PermissionDecision`` loses ``intended_action``, ``PermissionRuling``
    ``authorised_goal`` and ``proved_quote``, ``ToolDefinition`` its four quote, charge,
    bound and postcondition members, and ``NotificationCandidate`` ``goal_id``
    (§5:4); the spoken delivery report leaves ``core`` (§3:3); and twelve of the old
    path's errors leave ``core.errors``, by whose names the wire rebuilds an error
    (ADR-0309 §5). A peer at 104 sends shapes a hub at 105 refuses (ADR-0124 §9:2).
    **The method set does not move and stays at 64.**

    **106 is ADR-0321 §9:2, on wire-carried core types.** The episode record
    ``episode_chunk`` carries gains a round's asked calls, an understanding's answer
    pointer and the approved-action label kind, and ``PermissionDecision`` gains its
    approval and the part it runs under. A peer at 105 refuses each as extra or unknown
    (ADR-0124 §9:2). **The method set does not move and stays at 64.**

    **107 is ADR-0321 §9:2, on the method set and the error vocabulary.** Recipient
    grants and destination trust retire (§7:1, §7:2): ``standing_recipient_grants``,
    ``recent_recipient_grants``, ``revoke_recipient_grant``,
    ``establish_destination_trust``, ``standing_destination_trust`` and
    ``revoke_destination_trust`` leave the promoted set with ``RecipientGrant`` and
    ``DestinationTrustRecord``, which only they carried, and their seven errors leave
    ``core.errors``, by whose names the wire rebuilds an error. A peer at 106 calls six
    methods a hub at 107 does not route (ADR-0124 §9:2). **The method set moves from 64
    to 58.**

    **108 is ADR-0322 §6:2, on wire-carried core types.** The episode record
    ``episode_chunk`` carries holds an understanding whose answer pointer becomes a
    sequence, ``ActivationUnderstanding.answers``. A peer at 107 refuses the sequence
    where it reads one pointer (ADR-0124 §9:2). **The method set does not move and stays
    at 58.**

    **109 is ADR-0323 §15:2, on wire-carried core types.** ``ApprovalGiver`` gains the
    Telegram line's member, carried on a decision's approval, and the episode record
    ``episode_chunk`` carries holds ``RecordedChannelTrigger.messages``, each message an
    input took in, dated, with a forward's original sender. A peer at 108 refuses each
    as extra or unknown (ADR-0124 §9:2). **The method set does not move and stays at
    58.**

    **110 is ADR-0328 §15:8, on wire-carried core types.** ``Belief`` and
    ``BeliefSummary`` reshape to the memory record's projection (the standing, the
    status, the computed values, and ``Belief.supports`` in place of
    ``Belief.evidence``), ``MemoryKind`` loses two members and gains ``memory``, and
    ``beliefs`` loses its ``kinds`` argument. A peer at 109 refuses each as extra or
    unknown (ADR-0124 §9:2). **The method set does not move and stays at 58.**

    **111 is ADR-0329 §9:7, on a wire-carried core type.** ``SupportOrigin`` gains
    ``observer_inference`` and ``SupportView.part`` the part of that name, carried on
    ``Belief.supports``. A peer at 110 refuses the new member as unknown (ADR-0124
    §9:2). **The method set does not move and stays at 58.**

    **112 is ADR-0329 §18:2, on the method set and a wire-carried core type.** The
    promoted set gains ``pending_candidates``, and the wire carries the
    ``PendingCandidate`` it returns. A hub at 111 does not route the method a peer at
    112 calls (ADR-0124 §9:2). **The method set moves from 58 to 59.**

    **113 is ADR-0325 §5:4, on the method set.** The promoted set gains
    ``connect_keyless_account``; no type in ``core`` changes (§5:3). A hub at 112
    does not route the method a peer at 113 calls (ADR-0124 §9:2). **The method set
    moves from 59 to 60.**

    **114 is ADR-0332 §7:7, on the method set and wire-carried core types.** The
    promoted set gains ``composing`` (§5:10), and the wire-carried processing record
    gains ``joined``, ``continues`` on its understanding versions, and a member each of
    ``ControllerStage`` and ``ControllerRule`` (§7:1 to §7:5). A hub at 113 does not
    route the method a peer at 114 calls (ADR-0124 §9:2). **The method set moves from
    60 to 61.**

    **115 is ADR-0338 §4:4, on a wire-carried core type.** ``SupportOrigin`` gains
    ``pinned`` and ``SupportView.part`` the part ``pin``, carried on
    ``Belief.supports``. A peer at 114 refuses the new member as unknown (ADR-0124
    §9:2). **The method set does not move and stays at 61.**

    **116 is ADR-0338 §8:1, on the method set and wire-carried core types.** The
    promoted set gains the eight person-model members, the wire carries
    ``PersonModelView`` and ``PersonModelEdit`` with the person model's types they are
    built from, and ``core.errors`` gains ``PersonModelOffError``. A hub at 115 does not
    route the methods a peer at 116 calls (ADR-0124 §9:2). **The method set moves from
    61 to 69.**

    **117 is ADR-0345 §12:5, on wire-carried core types alone.** ``Belief`` and
    ``BeliefSummary`` gain holders, ``subjects`` and ``involved``, labels, marks and the
    statements a memory marked ``assistant_statement`` cites, ``SupportView`` each
    support's holder, and the wire-carried ``Memory`` loses ``about_person`` and
    ``topics``. A peer at 116 refuses the new fields as extra (ADR-0124 §9:2). **The
    method set does not move and stays at 69.**

    **118 is ADR-0350 §12:6, on wire-carried core types alone.** The processing record on
    ``EpisodicMemory`` holds ``PlanningRound.place``, and the trigger's origin (since
    retired for the parties, ADR-0351 §8:1) and ``LabelKind`` gain members it names. A
    peer at 117 refuses the new field as extra and the new members as unknown (ADR-0124
    §9:2). **The method set does not move and stays at 69**: ``AssistantEngine`` gains
    no member (§10:6).

    **119 is ADR-0349 §10:5, on wire-carried core types alone.** The processing record on
    ``EpisodicMemory`` holds understanding versions whose ``continues`` becomes a
    sequence, and a ``joined`` that may name one activation on several inputs; and
    ``ConversationState`` trades ``activation_id`` for ``activation_ids``. A peer at 118
    refuses the sequence where it reads one id and the new field as extra (ADR-0124
    §9:2). **The method set does not move and stays at 69**: no ``Protocol`` changes.

    **120 is ADR-0352 §6:7, on a wire-carried core type alone.** The processing record on
    ``EpisodicMemory`` gains ``taken_over_by``, which every record a hub at 120 sends
    carries, and a peer at 119 refuses it as extra (ADR-0124 §9:2). **The method set
    does not move and stays at 69**: no ``Protocol`` gains a member (§6:8).

    **121 is ADR-0351 §10:3, on wire-carried core types alone.** The processing record on
    ``EpisodicMemory`` holds a trigger that trades ``origin`` for ``parties``, messages
    that gain ``party``, and understanding versions and joined inputs that gain
    ``relayed``. A peer at 120 refuses a trigger without ``origin`` and the new members
    as extra (ADR-0124 §9:2). **The method set does not move and stays at 69**: no
    ``Protocol`` gains a member.

    **122 is ADR-0353 §15:2, on wire-carried core types alone.** The processing record on
    ``EpisodicMemory`` holds understanding versions that lose ``meaning_ground``,
    ``references``, ``relationships``, ``unresolved`` and ``answers`` and gain
    ``unclear``, referents that may be ``running``, and recall records that may name the
    cue ``understood_gap``. A peer at 121 refuses a version without its ground, and a hub
    at 122 refuses a retired field as extra (ADR-0124 §9:2). **The method set does not
    move and stays at 69**: no ``Protocol`` gains a member.

    **123 is ADR-0356 §13:4, on wire-carried core types alone.** The processing record on
    ``EpisodicMemory`` gains ``call_records``, one ``RecordedCall`` for each call a round
    proposed, and moves to ``schema_version`` 12; ``SupportPart`` gains
    ``MessageCallPart``, and ``StatementCitation`` gains ``call_id``. A peer at 122 refuses
    version 12 and the new field as extra, and a hub at 123 refuses version 11 (ADR-0124
    §9:2). **The method set does not move and stays at 69**: no ``Protocol`` gains a
    member.

    **124 is ADR-0358 §11:7, on wire-carried core types alone.** Each ``RecordedCall`` on
    the processing record gains ``showed``, a ``CallShowed`` of ``ShownText`` and
    ``ShownRecord`` parts with the closed ``ShownRecordKind``; ``schema_version`` stays
    12. A peer at 123 refuses the new field as extra (ADR-0124 §9:2). **The method set
    does not move and stays at 69**: no ``Protocol`` gains a member.

    **125 is ADR-0361 §8:7, on wire-carried core types alone.** ``ApprovalGiver`` gains
    the two taps' members, ``ApprovalEnd`` the expiry, ``Approval.how`` the
    ``TapOnCard`` form, and ``ConfirmationPart`` its request form, each carried on a
    decision or a memory. A peer at 124 refuses the new members as unknown and the new
    fields as extra (ADR-0124 §9:2). **The method set does not move and stays at 69**:
    ``PlanStore`` gains members, and no engine method.

    **126 is ADR-0361 §8:7, on the method set.** ``AssistantEngine`` gains ``approvals``
    and ``tap_approval``, the hub page's approvals panel's query and tap (§8:4), so **the
    method set moves to 71**; the types they carry are new, and no type a frame already
    carried changes.

    **127 is ADR-0362 §2:3, on a wire-carried core type alone.** ``PersonModelAct``,
    carried on the person model's change log and pins, gains its request form,
    ``request``, left out of a dump where unset. A peer at 126 refuses it as extra
    (ADR-0124 §9:2). **The method set does not move and stays at 71**: no engine method
    changes, and the spawn's write under a ticket crosses no frame.

    **128 is ADR-0364 §14:3, on a wire-carried core type alone.** ``LabelKind`` gains
    ``person``, the ``P`` label, on the labels the processing record holds. A peer at
    127 refuses the new member as unknown (ADR-0124 §9:2). **The method set does not move
    and stays at 71**: ``CallResult`` and ``RequestedCall`` gain fields, and neither
    crosses a frame.

    **129 is ADR-0368 §2, on wire-carried core types alone.** The trigger and each
    recorded message gain who sent them, and the processing record and each joined input
    the work's three facts, on the processing record the episode carries. A peer at 128
    refuses them as extra (ADR-0124 §9:2). **The method set does not move and stays at
    71**: no engine method changes.

    **130 is ADR-0373 §7:1, on the method set.** ``AssistantEngine`` gains
    ``linked_accounts``, ``lower_link`` and ``withdraw_lowering`` (§2:1), so **the method
    set moves to 74**; the types they carry are new but for ``Account``, which no frame
    carried before, and no type a frame already carried changes. A hub at 129 answers
    the three as unknown (ADR-0124 §9:2).

    **131 is ADR-0374 §5:1, on a wire-carried core type alone.** ``InputSender`` gains
    ``links_unread``, whether it was set because the links could not be read, wherever a
    sender is on the processing record the episode carries. A peer at 130 refuses it as
    extra (ADR-0124 §9:2). **The method set does not move and stays at 74.**

    **132 is ADR-0367 §4:3, on a wire-carried core type alone.** ``ToolDefinition``
    gains ``default_grant``, left out of a dump where absent (ADR-0380 §3:1), and every
    tool the hub declares carries one, so a decision ``recent_decisions`` and
    ``export_decisions`` return carries it. A peer at 131 refuses it as extra (ADR-0124
    §9:2). **The method set does not move and stays at 74.**

    **133 is ADR-0377 §8, on a wire-carried core type alone.** ``ApprovalPanelTapAnswer``
    gains ``not_answered`` (§3:4), on the ``ApprovalPanelTap`` ``tap_approval`` returns.
    A peer at 132 refuses the new member as unknown (ADR-0124 §9:2). **The method set
    does not move and stays at 74.**

    **134 is ADR-0379 §3:2, on a wire-carried core type alone.** Each ``RecordedCall`` on
    the processing record gains ``check``, a ``CallCheck`` of what the check made of the
    call, beside what was decided. A peer at 133 refuses it as extra (ADR-0124 §9:2).
    **The method set does not move and stays at 74.**

    **135 is ADR-0376 §7:1, on the method set.** ``AssistantEngine`` gains
    ``permission_lines``, ``make_grant``, ``make_limit`` and ``remove_line`` (§4:1), so
    **the method set moves to 78**; the types they carry are new but for ``GrantHow`` and
    ``Sureness``, already carried in a tool's default grant, and no type a frame already
    carried changes. A hub at 134 answers the four as unknown (ADR-0124 §9:2).

    **136 is ADR-0378 §8:3, on wire-carried core types alone.** ``TranscriptMessage``
    gains ``came_through``, the device a user's message came through (§4:2), and the
    processing record's ``RecordedInputMessage`` gains ``device_id`` and
    ``came_through`` and its ``RecordedChannelTrigger`` ``message_devices`` (§7:1). A
    peer at 135 refuses each as extra (ADR-0124 §9:2). ``UserMessage`` does not change.
    **The method set does not move and stays at 78.**

    **137 is ADR-0383 §2, on wire-carried core types alone.** ``EpisodicMemory`` and
    ``Memory`` gain ``home``, a required ``RecordHome`` (§2:2, §5:4), on every
    ``MemoryRecord`` a frame carries. A peer at 136 refuses a memory carrying it as extra
    and sends records without it, which 137 refuses (ADR-0124 §9:2). **The method set
    does not move and stays at 78.**

    **138 is ADR-0383 §2 again, by ADR-0386 §2:1 and §3:1, on wire-carried core types
    alone.** ``StoryHeader`` and ``HeldNotification`` gain ``home``, a required
    ``RecordHome``, on every header and held notification a frame carries. A peer at 137
    refuses either carrying it as extra and sends them without it, which 138 refuses
    (ADR-0124 §9:2). **The method set does not move and stays at 78.**

    **139 is ADR-0383 §2 again, by ADR-0386 §4:2, on wire-carried core types alone.**
    ``TranscriptMessage`` gains ``home``, a required ``RecordHome``, on every transcript
    page, change and snapshot a frame carries. A peer at 138 refuses a message carrying
    it as extra and sends messages without it, which 139 refuses (ADR-0124 §9:2).
    ``Conversation`` gains it too and crosses no frame. **The method set does not move
    and stays at 78.**

    **140 is ADR-0383 §13's error, under ADR-0124 §9 as ADR-0219 §6 reads it.**
    ``CrossHomeWriteError`` is a ``MemoryStoreError`` a promoted method that writes memory
    can emit, and the wire carries an error's class name as its code, which a peer at 139
    cannot resolve. No type, member or frame changes. **The method set does not move and
    stays at 78.**

    **141 is ADR-0383 §4:7's refusals, on wire-carried core types alone.**
    ``StoryRefusalReason`` and ``SendOutcome`` each gain ``another_home``, carried on a
    ``StoryOutcome``'s refusal and a ``MessageReceipt``, which a peer at 140 cannot
    decode (ADR-0124 §9:2). No model gains a field. **The method set does not move and
    stays at 78.**

    **142 is ADR-0383 §4:7's summary refusal, on a wire-carried core type alone.**
    ``StorySummaryRefusalReason`` gains ``another_home``, carried on the
    ``StorySummaryRefusal`` of a ``StoryNoteOutcome``, which a peer at 141 cannot decode
    (ADR-0124 §9:2). No model gains a field. **The method set does not move and stays
    at 78.**

    **143 is ADR-0385 §8:1, on the method set.** ``AssistantEngine`` gains
    ``export_domain`` (§6:1), so **the method set moves to 79**; it carries
    ``DomainExportResult`` and the domain's export, whose parts are the stores' own
    exports, and no type a frame already carried changes. A hub at 142 answers the method
    as unknown (ADR-0124 §9:2).

    **144 is ADR-0393 §11, on the method set.** ``AssistantEngine`` gains ``places`` and
    ``set_start_level`` (§3:6), so **the method set moves to 81**; they carry
    ``PlaceView`` and the ``PeopleSet`` of a level, which no frame carried before, and no
    type a frame already carried changes. A hub at 143 answers either as unknown.

    **145 is ADR-0393 §4 and §5, on wire-carried core types alone.** A ``Placement``'s
    ``reach`` is a ``PeopleSet`` and a memory record's score is required; the trigger and
    each joined input gain ``labels`` and the processing record ``floor`` and ``mark``,
    which a peer at 144 refuses as extra or cannot decode (ADR-0124 §9:2). **The method
    set does not move and stays at 81.**

    **146 is ADR-0393 §4 for stories and conversations, on wire-carried core types
    alone.** A story's header, note and summary version, a conversation and a transcript
    message each gain their required score, which a peer at 145 refuses as extra
    (ADR-0124 §9:2). **The method set does not move and stays at 81.**

    **147 is ADR-0393 §4 and §5:4 for plans, on wire-carried core types alone.** An
    effect, an observation record, a task and a request, each in a plan export, gain
    their required score, and a task and a request their mark, which a peer at 146
    refuses as extra (ADR-0124 §9:2). **The method set does not move and stays at 81.**

    **148 is ADR-0393 §4 for the person model and notifications, on wire-carried core
    types alone.** A profile, a change, a pin, a style mark, a suggestion and a held
    notification, on every person-model view, change page, notification page and domain
    export, gain their required score, which a peer at 147 refuses as extra (ADR-0124
    §9:2). **The method set does not move and stays at 81.**

    **149 is ADR-0394 §3:2, §4:3 and §4:6, on wire-carried core types alone.** Each
    understanding version, planning round and digest gains its ``shown``, the processing
    record its ``rerun``, on every episode a frame carries, and ``ControllerRule`` its
    ``rerun_due``, which a peer at 148 refuses (ADR-0124 §9:2). **The method set does not
    move and stays at 81.**

    **150 is ADR-0395 §4, on wire-carried core types alone.** Every memory record, and an
    episode's trigger, joined inputs and recorded messages, gains its required ``say`` and
    ``level``, which a peer at 149 refuses as extra (ADR-0124 §9:2). **The method set does
    not move and stays at 81.**

    **151 is ADR-0395 §4 for stories and conversations, on wire-carried core types
    alone.** Every story note and summary version, and every transcript message, gains
    its required ``say`` and ``level``, which a peer at 150 refuses as extra (ADR-0124
    §9:2). **The method set does not move and stays at 81.**

    **152 is ADR-0395 §4 for the plan store, on wire-carried core types alone.** Every
    scheduled task, approval request and observation record, on every plan export, gains
    its required ``say`` and ``level``, which a peer at 151 refuses as extra (ADR-0124
    §9:2). **The method set does not move and stays at 81.**

    **153 is ADR-0395 §4 for the person model, on wire-carried core types alone.** The
    profile, every suggestion and every profile change gains its required ``say`` and
    ``level``, which a peer at 152 refuses as extra (ADR-0124 §9:2). **The method set does
    not move and stays at 81.**

    **154 is ADR-0395 §4 for notifications, on wire-carried core types alone.** Every
    notification candidate, on a delivery and inside a held notification, and every held
    notification gains its required ``say`` and ``level``, which a peer at 153 refuses as
    extra (ADR-0124 §9:2). **The method set does not move and stays at 81.**

    **155 is ADR-0397 §6:7 and §10, on wire-carried core types alone.** Every permission
    line entry carries what declares a default line, a tool or a kind of connection, in
    ``declared_by`` in place of ``tool_id``, which a peer at 154 refuses as extra, and
    ``CheckedFor`` admits a member of anyone above none (ADR-0124 §9:2). **The method set
    does not move and stays at 81.**

    **156 is ADR-0408 §6:1, §6:7 and §7:3, on wire-carried core types alone.** On a plan
    export a domain export carries, a request's call may carry its place, and a message's
    effect record its ticket, each of which a peer at 155 refuses (ADR-0124 §9:2). **The
    method set does not move and stays at 81.**

    **157 is ADR-0414 §5:7, on the method set.** ``AssistantEngine`` loses ``guard``, so
    **the method set falls to 80**; ``unguard`` stays (§17:2), and no type a frame
    carries changes. A peer at 156 may call a method a hub at 157 no longer answers.

    **158 is ADR-0417 §5:5, on wire-carried core types alone** (ADR-0417 §8:10).
    ``lower_link``'s level is weak or Unknown, and a standing lowering's and a listed
    link's level may be Unknown, which a peer at 157 refuses, while a hub at 158 refuses
    a lowering to none. **The method set does not move and stays at 80.**

    **159 is ADR-0418 §10:7, on both limbs.** ``AssistantEngine`` loses the four line
    members and gains five row members (§9:1), so **the method set moves to 81**; and
    ``CheckOutcome.bar`` admits ``confirmed`` and ``ToolDefinition`` gains ``kinds``,
    each of which a peer at 158 refuses (ADR-0124 §9:2).

    **160 is ADR-0417's format step, on the method set** (ADR-0417 §8:10, §12).
    ``set_start_level`` takes ``viewers`` in place of ``level``, which a hub at 159
    refuses as an unknown argument; every record type the step moves rides on it.
    **The method set's size does not move and stays at 81.**

    **161 is ADR-0420's lane PA, on both limbs** (ADR-0420 §12:5): the method set
    renames ``set_start_level`` to ``set_starting_viewers`` and gains six members, and
    ``PlaceView`` and ``LinkAct`` change on the wire. **The method set grows to 87.**

    **162 is ADR-0418 §5's lane Q1, on a wire-carried core type**: a work's processing
    record and a scheduled task store their requesters in place of the facts and of who
    set it, which a peer at 161 refuses. **The method set does not move and stays at 87.**

    **163 is ADR-0429's lane PN, on the method set** (ADR-0429 §9:4): ``AssistantEngine``
    gains ``create_person`` (§3:4), which a hub at 162 does not serve; no type a frame
    carries changes its shape (§10). **The method set grows to 88.**

    **164 is ADR-0418 §6:16's lane Q2a, on a wire-carried core type** (ADR-0441 §2:2): a
    recorded call's entry gains ``authority``, the new check's outcome, which a peer at 163
    refuses as extra. **The method set does not move and stays at 88.**

    **165 is ADR-0418 §7's lane Q2b, on a wire-carried core type** (ADR-0441 §2:3): an
    exported request stores its addressees in place of its person and its answer a speaker
    and a sureness in place of a person and a level, which a peer at 164 refuses. **The
    method set does not move and stays at 88.**

    **166 is ADR-0420 §6:12's change PI-c, on a wire-carried core type** (ADR-0420 §12:5,
    ADR-0442 §3:4): an exported message's effect record may carry its words, which a peer at
    165 refuses as extra. ``PlanStore.place_messages`` is no member a frame reaches. **The
    method set does not move and stays at 88.**

    **167 is ADR-0443's lane PV, on a method's arguments** (ADR-0443 §2:2): thirteen
    members each gain ``viewers``, required, which a hub at 166 refuses as undeclared and
    one at 167 requires. **The method set does not move and stays at 88.**

    **168 is ADR-0418 §8's lane M, on a wire-carried core type**: an understanding version
    gains ``unsure_of_requester``, understanding's doubt of its sender, which a peer at 167
    refuses as extra. **The method set does not move and stays at 88.**

    **169 is ADR-0417 §6:2's lane BK2, on a wire-carried core type** (issue #4081): an
    understanding version's ``channel_item`` referent holding a text requires its score,
    so a peer at 169 refuses an episode a peer at 168 may send with one carrying none.
    **The method set does not move and stays at 88.**

    **170 is ADR-0420 §3:1's change PO-a, on a wire-carried core type** (ADR-0420 §12:5,
    ADR-0444 §2:2, §3:4): a listed ``KindTable`` carries its stated audience, which a peer
    at 169 refuses as extra. **The method set does not move and stays at 88.**

    **171 is ADR-0420 §3:9's change PO-b, on both limbs** (ADR-0420 §12:5, ADR-0444 §2:3,
    §3:4): ``set_kind_audience`` joins the method set, which **rises to 89**, and its answer
    may carry ``unknown_viewer``, which a peer at 170 refuses; ``RowChange.audience`` is
    170's, which this answer is the first to set.

    **172 is ADR-0420 §4:7's change PO-c, on a wire-carried core type** (ADR-0420 §12:5,
    ADR-0444 §2:4): a call's entry carries ``privacy``, optional, which a peer at 171
    refuses as extra. **The method set does not move and stays at 89.**

    **173 is ADR-0458 §2:2's change PW-a0, on a wire-carried core type** (ADR-0420 §12:5,
    ADR-0458 §2:1): a call's entry may name ``FixedGround.holder_ticket`` and a planning
    label may be of ``LabelKind.hub_chat_message``, members a peer at 172 refuses. **The
    method set does not move and stays at 89.**

    **174 is ADR-0458 §2:3's change PW-a1, on a wire-carried core type** (ADR-0420 §12:5,
    ADR-0458 §3:2): a domain export's ``ConversationExport`` carries ``vouches`` at its
    label 12, which a peer at 173 refuses. **The method set does not move and stays at
    89.**

    **ADR-0124 §9 decides no mechanical check and creates none**, saying one is
    owed and leaving its shape open. This is not that check — it is a *pin*, and
    a deliberately crude one: it fails when either number moves, which is the
    moment a lane touching either has to read that rule rather than discover it
    in review. The real check is #872's and is still owed.
    """
    from ai_assistant.wire.envelope import PROTOCOL_VERSION  # noqa: PLC0415 — asserted about

    # PW-a1 (ADR-0458 §2:3): the conversation export's vouches move the protocol version to
    # 174; PO-b's set_kind_audience left the method set at 89.
    assert (len(_method_names()), PROTOCOL_VERSION) == (89, 174), (
        "the promoted method set and the protocol version are pinned together "
        "(ADR-0124 §9); move either and this pin makes you name the limb you are "
        "under — the method set, or a wire-carried core type"
    )


#: ADR-0085 §6b's derived predicates, less the five ADR-0285 §2 removed with the two
#: observation types, the two ADR-0293 §11 removed with ``learn``'s summaries, and
#: the citation counts ADR-0328 §15:3 removed with ``Evidence`` (a memory's values are
#: fields its projection computes once in ``core``; ``SupportView.gone`` is the one
#: derived predicate left).
#: **The list is normative there** — "a
#: triad implementation that carried a subset would leave the CLI reading an
#: attribute that is not there" — so it is spelled out rather than derived, which
#: is the one place in this module an enumeration is the right shape.
DERIVED_PREDICATES: Final[frozenset[tuple[str, str]]] = frozenset(
    {
        ("SupportView", "gone"),
    }
)


@pytest.mark.parametrize(("owner", "predicate"), sorted(DERIVED_PREDICATES))
def test_every_derived_predicate_is_a_plain_property(owner: str, predicate: str) -> None:
    """§6b: a ``@property``, and deliberately **not** a ``computed_field``.

    A ``computed_field`` would put the value on the wire, which is two sources of
    truth for a fact the fields already carry — and a client that trusted the
    transmitted copy over its own recomputation would be trusting a value nothing
    validates. It also moves the boundary: a value a client can compute exactly but
    one implementation sends and another omits makes the same call measure two
    different sizes against the contract limit.
    """
    model = getattr(core_types, owner)
    assert isinstance(getattr(model, predicate), property), (
        f"{owner}.{predicate} must exist and be a plain property"
    )
    assert predicate not in model.model_computed_fields
    assert predicate not in model.model_fields


@pytest.mark.parametrize("name", sorted(PROMOTED))
def test_no_promoted_model_serialises_a_derived_value(name: str) -> None:
    """The rule behind the list: **nothing** on this surface is a computed field.

    Stated over every promoted model rather than over the twelve, so a thirteenth
    predicate added as a ``computed_field`` fails here even though no list names
    it — which is the failure mode ADR-0085 §4c records an enumeration having.
    """
    model = getattr(core_types, name)
    if not isinstance(model, type) or not issubclass(model, BaseModel):
        return  # a StrEnum has no fields to serialise
    assert model.model_computed_fields == {}
