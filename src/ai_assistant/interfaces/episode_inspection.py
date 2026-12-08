"""Presentation and verified reassembly for owner episode inspection (ADR-0275)."""

from __future__ import annotations

import hashlib
import json
from typing import TYPE_CHECKING, assert_never

from pydantic import ValidationError

from ai_assistant.core.types import (
    OWNER_PERSON_ID,
    AuthorityKind,
    CallCheckKind,
    CheckedForKind,
    CheckOutcomeKind,
    CheckVerdict,
    EpisodicMemory,
    Sureness,
    Unknown,
    VoiceOutcome,
    WorkForKind,
    requester_sureness,
)
from ai_assistant.wire.errors import ProtocolError

if TYPE_CHECKING:
    from collections.abc import Iterable

    from rich.console import Console

    from ai_assistant.core.protocols import AssistantEngine
    from ai_assistant.core.types import (
        ActivationUnderstanding,
        AuthorityCheck,
        CallCheck,
        ChannelIdentity,
        CheckedFor,
        CheckOutcome,
        EpisodePage,
        EpisodeProcessingRecord,
        EpisodeSummary,
        InputSender,
        RecordedInputMessage,
        RecordedMessageDevices,
        Score,
        Speaker,
        StoryHeader,
        VoiceCheck,
        WorkAuthority,
        WorkFacts,
        WorkFor,
    )

#: The label an open episode carries in place of its absent end fields (ADR-0286 §11).
#: A record is open while its status is ``None`` (§1), so its status, reason and end
#: time are absent because its pass has not ended, not because the record lacks them:
#: ``unavailable`` stays the label of an episode with no processing record (ADR-0275
#: §11:5), and this one says the pass is still running.
IN_PROGRESS = "in progress, not yet ended"


async def read_detail(
    engine: AssistantEngine, episode_id: str
) -> tuple[str, EpisodicMemory] | None:
    """Collect one current version completely before exposing any of its content."""
    chunk = await engine.episode_chunk(episode_id)
    if chunk is None:
        return None
    version, total = chunk.version, chunk.total_bytes
    parts: list[str] = []
    offset = 0
    while True:
        if (
            chunk.episode_id != episode_id
            or chunk.version != version
            or chunk.total_bytes != total
            or chunk.offset != offset
            or not chunk.text.isascii()
        ):
            raise ProtocolError("inconsistent episode detail; incomplete content discarded")
        parts.append(chunk.text)
        offset += len(chunk.text)
        if chunk.next_offset is None:
            break
        if not chunk.text or chunk.next_offset != offset or offset >= total:
            raise ProtocolError("invalid episode continuation; incomplete content discarded")
        following = await engine.episode_chunk(episode_id, version=version, offset=offset)
        if following is None:
            return None
        chunk = following
    encoded = "".join(parts)
    if offset != total or hashlib.sha256(encoded.encode()).hexdigest() != version:
        raise ProtocolError("episode detail verification failed; incomplete content discarded")
    try:
        record = EpisodicMemory.model_validate_json(encoded)
    except ValidationError as exc:
        raise ProtocolError("invalid episode record; incomplete content discarded") from exc
    if record.id != episode_id:
        raise ProtocolError("episode detail address mismatch; incomplete content discarded")
    return encoded, record


def render_page(console: Console, page: EpisodePage) -> None:
    """Render the engine's order, exact addresses, and explicit continuation.

    A row carries no response line: ADR-0284 §4:1 removes ``response_kind``, the
    summary's one fact saying whether its episode sent a response, and §4:3 has the
    CLI read no field that section removes. The detail view carries the label.

    An open episode's row says it is in progress in place of its absent status
    (ADR-0286 §11).
    """
    if not page.items:
        console.print("No live episodes matched.")
    for item in page.items:
        fields = "".join(f"\n  {label}: {value}" for label, value in summary_fields(item))
        console.print(
            f"Episode {json.dumps(item.position.episode_id, ensure_ascii=False)}{fields}",
            markup=False,
            emoji=False,
            highlight=False,
            soft_wrap=True,
        )
    if page.next_cursor is not None:
        console.print(f"Next cursor: {page.next_cursor}", markup=False, emoji=False, soft_wrap=True)
        console.print("Use --cursor with the same channel and status filters.")
    _retention_notice(console)


def summary_fields(item: EpisodeSummary) -> tuple[tuple[str, str], ...]:
    """The labelled facts a listing row states after its episode id, in its order.

    One source for the episode list's row and the story view's one-line activation
    member (ADR-0289 §5:2), so the two cannot state different facts about one
    episode. An open episode's processing reads in progress (ADR-0286 §11).
    """
    channel = (
        "unavailable"
        if item.channel is None
        else f"{item.channel.channel_type}/{item.channel.instance_id}"
    )
    return (
        ("Occurred", item.position.occurred_at.isoformat()),
        ("Activation", item.activation_id or "unavailable"),
        ("Channel", f"{channel}; modality: {item.modality.value}"),
        ("Processing", _summary_status(item)),
    )


def _summary_status(item: EpisodeSummary) -> str:
    """Label a row's processing status, reading openness as the summary carries it.

    A summary with a processing record and no status is an open episode's, since a
    record is open exactly while its status is ``None`` (ADR-0286 §1); one with no
    processing record has no status to state (ADR-0275 §11:5).
    """
    if item.status is not None:
        return item.status.value
    return IN_PROGRESS if item.has_processing_record else "unavailable"


def _response_label(record: EpisodicMemory) -> str:
    """Label an episode by whether it sent a response (ADR-0284 §4:3).

    On a processing-record episode ``outcome`` is the text the activation sent back
    on its channel, or ``None`` where it sent none (§4:1). An episode without a
    processing record is ``unavailable``: its ``outcome`` is not a response sent on a
    channel, so whether it has one is not something the record states.

    An open episode with no response yet is ``none yet``: the stage that produces
    one, or the freezing write, may still append it (ADR-0286 §4).
    """
    if record.processing_record is None:
        return "unavailable"
    if record.outcome is not None:
        return "sent"
    return "none yet" if record.processing_record.is_open else "none"


def _retention_notice(console: Console) -> None:
    console.print(
        "Retention expiry, where a retention window is set, removes an episode from live "
        "memory; explicit forgetting deletes it."
    )


def render_detail(
    console: Console,
    record: EpisodicMemory,
    *,
    stories: tuple[StoryHeader, ...] | None,
) -> None:
    """Distinguish processing status from goal achievement and playback.

    After the stages, recall and understanding, it renders planning's rounds and each
    call's entry (ADR-0356 §14:4): what each round wrote, and what came of each call.

    An open episode is labelled in progress in place of its absent status, reason
    and end time (ADR-0286 §11), and each section it may still grow says so.

    Args:
        console: Where to render.
        record: The verified record.
        stories: The stories the episode's activation belongs to directly, as the
            engine answered them, or ``None`` where the episode has no activation to
            ask about. Rendered as one line, saying ``none`` for an activation that
            belongs to no story (ADR-0289 §5:3).
    """
    processing = record.processing_record
    if processing is None:
        activation = status = reason = "unavailable"
    elif processing.status is None or processing.reason is None:
        # ADR-0286 §1: an open record's status, reason and end time are all None.
        activation, status, reason = processing.activation_id, IN_PROGRESS, IN_PROGRESS
    else:
        activation = processing.activation_id
        status, reason = processing.status.value, processing.reason.value
    console.print(
        f"Episode {json.dumps(record.id, ensure_ascii=False)}\n"
        f"Activation: {activation}\n"
        f"Processing: {status}\n"
        f"Reason: {reason}\n"
        f"Response: {_response_label(record)}\n"
        f"Stories: {_stories_label(stories)}",
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )
    console.print(
        "\n".join(_facts_lines(processing)),
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )
    console.print(
        "\n".join(_stage_lines(processing)),
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )
    console.print("Processing status does not report goal achievement or audio playback.")
    console.print(
        "\n".join(_recall_lines(processing)),
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )
    console.print(
        "\n".join(_understanding_lines(processing)),
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )
    _retention_notice(console)
    console.print(
        "\n".join([*_round_lines(processing), *_call_lines(processing)]),
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )
    console.print(
        json.dumps(record.model_dump(mode="json"), ensure_ascii=False, indent=2),
        markup=False,
        emoji=False,
        highlight=False,
        soft_wrap=True,
    )


def _stories_label(stories: tuple[StoryHeader, ...] | None) -> str:
    """Name the stories an activation belongs to directly, in the engine's order.

    ``unavailable`` where the episode has no processing record, so no activation a
    story could hold; ``none`` where the activation belongs to no story.
    """
    if stories is None:
        return "unavailable"
    if not stories:
        return "none"
    return ", ".join(_quoted(story.story_id) for story in stories)


def _quoted(text: str) -> str:
    """Show record text exactly, so a line break in it cannot pose as a rendered line."""
    return json.dumps(text, ensure_ascii=False)


def _facts_lines(processing: EpisodeProcessingRecord | None) -> list[str]:
    """Render the work's three facts and each input's sender (ADR-0368 §2), deriving none.

    Whom the work is for, whose authority it carries and its level, as recorded when it
    started (#3642, "Inspecting a work shows the three facts"), and again as they stand
    where an input that joined it recorded them (§2:4); then each input, the trigger and
    each joined one in order, with who sent it and at what level (§2:6), and below it
    each of its messages that came through a device other than the one it is written
    from, with both devices (ADR-0378 §7:2). Each reads
    ``none recorded`` where the record holds none: a work recorded before the facts were,
    or one built without them. Today's path still decides who a work is for (ADR-0368
    §1:3); these are the facts recorded beside it.
    """
    if processing is None:
        return ["Facts: unavailable"]
    lines: list[str] = []
    # ADR-0418 §5:4, §5:7: the record stores its requesters; its facts are derived.
    lines.append(f"Requesters: {', '.join(_speaker_text(one) for one in processing.requesters)}")
    started, now = processing.facts, processing.facts_now
    lines.append(f"Facts when it started: {_work_facts_text(started, processing)}")
    if now != started:
        lines.append(f"Facts as they stand: {_work_facts_text(now, processing)}")
    lines.append("Inputs:")
    trigger = processing.trigger
    lines.append(
        f"  The one it started from: {_senders_text(trigger.senders, trigger.score, processing)}"
    )
    lines.extend(_came_through_lines((*trigger.message_devices, *trigger.messages)))
    for one in processing.joined:
        lines.append(
            f"  Joined {one.joined_at.isoformat()} by {_channel(one.channel)}: "
            f"{_senders_text(one.senders, one.score, processing)}"
        )
        lines.extend(_came_through_lines(one.messages))
    return lines


def _came_through_lines(
    messages: Iterable[RecordedMessageDevices | RecordedInputMessage],
) -> list[str]:
    """Each message that came through a device other than its own, as recorded (ADR-0378 §7:2).

    A message recording neither device, as any but a hub chat message, and one recorded
    before they were, shows nothing: it came through the device it is written from.
    """
    lines: list[str] = []
    for one in messages:
        if one.device_id is None or one.came_through is None or one.came_through == one.device_id:
            continue
        which = "A message" if one.position is None else f"Message {one.position}"
        lines.append(
            f"    {which} came through {_quoted(one.came_through)}, "
            f"written from {_quoted(one.device_id)}"
        )
    return lines


def _work_facts_text(facts: WorkFacts, processing: EpisodeProcessingRecord) -> str:
    """One reading of the three facts, worded: for whom, whose authority, the level."""
    del processing
    return (
        f"for {_for_whom_text(facts.for_whom)}; authority: "
        f"{_authority_text(facts.authority)}; level: {facts.level.value}"
    )


def _for_whom_text(for_whom: WorkFor) -> str:
    match for_whom.kind:
        case WorkForKind.PERSON:
            return f"person {_quoted(for_whom.id or '')}"
        case WorkForKind.GROUP:
            return f"group {_quoted(for_whom.id or '')}"
        case WorkForKind.NO_ONE:
            return "no one"
        case unreachable:
            assert_never(unreachable)


def _authority_text(authority: WorkAuthority) -> str:
    match authority.kind:
        case AuthorityKind.SENDERS:
            whose = [_quoted(one) for one in authority.persons]
            if authority.unidentified:
                whose.append("an unidentified sender")
            return f"its senders' ({', '.join(whose)})"
        case AuthorityKind.IN_ADVANCE:
            return f"{_quoted(authority.persons[0])}'s, in advance"
        case AuthorityKind.NONE:
            return "none"
        case unreachable:
            assert_never(unreachable)


def _speaker_text(speaker: Speaker) -> str:
    """A requester, worded: its identifier, quoted, or Unknown."""
    return "Unknown" if isinstance(speaker, Unknown) else _quoted(speaker)


def _senders_text(
    senders: tuple[InputSender, ...], score: Score, processing: EpisodeProcessingRecord
) -> str:
    """Who sent an input and at what level, each sender once (ADR-0368 §2:6).

    The level is read from the input's score (ADR-0418 §5:6). Where any of them was set
    because the links could not be read, it says so for the input (ADR-0374 §5:3).
    """
    if not senders:
        return f"sender {_none_recorded(processing)}"
    text = "; ".join(_sender_text(one, score) for one in senders)
    if any(one.links_unread for one in senders):
        text += " (the links could not be read for it)"
    return text


def _sender_text(sender: InputSender, score: Score) -> str:
    if sender.person is None:
        return f"from an unidentified sender, at {Sureness.NONE.value}"
    level = requester_sureness(sender.person, (score,)) or Sureness.NONE
    return f"from {_quoted(sender.person)}, at {level.value}"


def _stage_lines(processing: EpisodeProcessingRecord | None) -> list[str]:
    """Render the stage record the processing record carries (ADR-0280 §7), deriving none.

    Each entry's stage, the rule that made it due (for the end entry, the rule that
    ended the pass), its outcome and its duration, in the record's order. Where
    entries were elided, the count stands at the gap: ADR-0280 §6 keeps the first
    half of the bound and the last, so the gap falls at the middle of what is kept.
    """
    if processing is None:
        return ["Stages: unavailable"]
    if not processing.stages:
        return [f"Stages: {_none_recorded(processing)}"]
    lines = ["Stages:"]
    gap = len(processing.stages) // 2
    for index, entry in enumerate(processing.stages):
        if processing.stages_elided and index == gap:
            lines.append(f"  ... {processing.stages_elided} elided")
        seconds = (entry.ended_at - entry.started_at).total_seconds()
        lines.append(
            f"  {entry.stage.value} (due: {entry.due.value}): {entry.outcome.value}, {seconds:.3f}s"
        )
    return lines


def _recall_lines(processing: EpisodeProcessingRecord | None) -> list[str]:
    """Render the recall results the processing record carries, deriving none.

    The first run (ADR-0281 §6): its outcome, and each kept item's kind, provenance
    and excerpt in recall's order. Then the second run, made on what understanding
    found (ADR-0308 §2, §7), the same way under its own label, with each item's
    ``found_by`` cues as the record holds them. Each run reads ``none recorded``
    where recall made no such decision on the pass — a resume, a pass that ended
    before it, one where it was not wired, or a record from before the second run.
    Item ids and each item's structured origin stay in the ``--json`` detail.
    """
    if processing is None:
        return ["Recall: unavailable"]
    lines: list[str] = []
    if processing.recall is None:
        lines.append(f"Recall: {_none_recorded(processing)}")
    else:
        lines.append(f"Recall: {processing.recall.outcome.value}")
        lines.extend(
            f"  {item.kind.value} ({item.provenance.value}): {_quoted(item.excerpt)}"
            for item in processing.recall.items
        )
    second = processing.recall_second_run
    if second is None:
        lines.append(f"Recall (second run): {_none_recorded(processing)}")
    else:
        lines.append(f"Recall (second run): {second.outcome.value}")
        lines.extend(
            f"  {item.kind.value} ({item.provenance.value}; found by "
            f"{', '.join(cue.value for cue in item.found_by)}): {_quoted(item.excerpt)}"
            for item in second.items
        )
    return lines


def _understanding_lines(processing: EpisodeProcessingRecord | None) -> list[str]:
    """Render the retained understanding the record carries (ADR-0276 §7), deriving none.

    Per retained version, in the record's order (ADR-0353 §14:9): its number, producer
    and meaning, each cited referent's kind, each unclear point with its readings, its
    matter links (#2755), the activations in ``continues`` and its relay mark; and the
    omission value or elided count where the record carries one. Referent ids, sources
    and excerpts stay in the ``--json`` detail.
    """
    if processing is None:
        return ["Understanding: unavailable"]
    if processing.understanding_omitted is not None:
        return [f"Understanding: not recorded ({processing.understanding_omitted.value})"]
    if not processing.understanding and not processing.understanding_elided:
        # Only an open record reaches here: a frozen one carries a non-empty
        # understanding or an omission, and an open one carries no omission (ADR-0286 §1).
        return [f"Understanding: {_none_recorded(processing)}"]
    lines: list[str] = []
    if processing.understanding_elided:
        lines.append(f"Understanding versions elided: {processing.understanding_elided}")
    for version in processing.understanding:
        lines.extend(_version_lines(version))
    return lines


def _none_recorded(processing: EpisodeProcessingRecord) -> str:
    """Say a section is empty, and on an open record that its pass may still fill it."""
    return "none recorded yet" if processing.is_open else "none recorded"


def _version_lines(version: ActivationUnderstanding) -> list[str]:
    lines = [
        f"Understanding v{version.version} ({version.producer.value})",
        f"  Meaning: {_quoted(version.meaning)}",
    ]
    if version.meaning_referents:
        kinds = ", ".join(referent.kind for referent in version.meaning_referents)
        lines.append(f"  Cites referent kinds: {kinds}")
    for point in version.unclear:
        lines.append(f"  Unclear: {_quoted(point.gap)}")
        lines.extend(f"    Reading: {_quoted(reading)}" for reading in point.readings)
    lines.extend(
        f"  Belongs to {member.kind.value} {_quoted(member.id)}" for member in version.story_links
    )
    lines.extend(f"  Continues activation {_quoted(one)}" for one in version.continues)
    lines.append(f"  Relayed: {'yes' if version.relayed else 'no'}")
    return lines


def _round_lines(processing: EpisodeProcessingRecord | None) -> list[str]:
    """Render planning's rounds as the record holds them (ADR-0356 §8:1), deriving none.

    Per round, in the record's order: its id and when it was recorded; the message its
    ``text`` holds, which only a round recorded before ADR-0356, or under its interim,
    carries (§8:1), with the place it went into where the record names one; and its
    notes, with their mark where they rest on outside content (ADR-0307 §4:3). A round
    recorded since writes no message: what people received is its calls' (§7:3), each
    in the call lines. The calls a round proposed, with their arguments, stay in the
    ``--json`` detail.
    """
    if processing is None:
        return ["Rounds: unavailable"]
    if not processing.rounds:
        return [f"Rounds: {_none_recorded(processing)}"]
    lines = ["Rounds:"]
    for one in processing.rounds:
        lines.append(f"  Round {_quoted(one.id)}, recorded {one.recorded_at.isoformat()}")
        if one.text:
            went = "" if one.place is None else f" (into {_channel(one.place)})"
            lines.append(f"    Message{went}: {_quoted(one.text)}")
        if one.notes is not None:
            marked = " (rests on outside content)" if one.notes_marked else ""
            lines.append(f"    Notes{marked}: {_quoted(one.notes)}")
    return lines


def _call_lines(processing: EpisodeProcessingRecord | None) -> list[str]:
    """Render each call's entry as the record holds it (ADR-0356 §8:2-§8:7), deriving none.

    Per entry, in the order appended: the round and call it names, its capability,
    whether that capability declared an effect, and its outcome as planning was shown
    it, with its reason, or that it records none (a tidy-up that started, or a call
    still running when the episode froze, §8:6); its mark where it rests on outside
    content; and, for a message call that sent or tried to, the words, where they went
    and how. A call's arguments stay in the ``--json`` detail.
    """
    if processing is None:
        return ["Calls: unavailable"]
    if not processing.call_records:
        return [f"Calls: {_none_recorded(processing)}"]
    lines = ["Calls:"]
    for entry in processing.call_records:
        effect = "with an effect" if entry.effect else "no effect"
        outcome = "no outcome recorded" if entry.outcome is None else entry.outcome.value
        marked = "; rests on outside content" if entry.marked else ""
        lines.append(
            f"  Round {_quoted(entry.round)}, call {_quoted(entry.call_id)}: "
            f"{entry.capability} ({effect}{marked}): {outcome}"
        )
        if entry.reason is not None:
            lines.append(f"    Reason: {_quoted(entry.reason)}")
        lines.extend(
            _check_lines(entry.check)
            if entry.authority is None
            else _authority_lines(entry.authority)
        )
        delivered = entry.delivered
        if delivered is not None:
            lines.append(
                f"    Sent to {_channel(delivered.went)}: {delivered.status.value}: "
                f"{_quoted(delivered.words)}"
            )
            if delivered.reason is not None:
                lines.append(f"      Why: {_quoted(delivered.reason)}")
    return lines


def _check_lines(check: CallCheck | None) -> list[str]:
    """What the check recorded of one call (ADR-0379 §3:2), as the record holds it.

    For each one it ran for, at the level it ran at, its outcome, with the made line or
    the bar the outcome carries (§3:1). An entry with none records a call the check never
    reached, one recorded before the check was built among them: "not checked".
    """
    if check is None:
        return ["    Check: not checked"]
    match check.kind:
        case CallCheckKind.CHECKED:
            return [
                f"    Check for {_checked_for(run.checked_for)}: {_check_outcome(run.outcome)}"
                for run in check.runs
            ]
        case CallCheckKind.OUTSIDE:
            return ["    Check: outside it, a message into a place the work's own input came from"]
        case CallCheckKind.LINES_UNREAD:
            return ["    Check: did not run, the lines could not be read"]
        case CallCheckKind.FAILED:
            return ["    Check: did not run to an outcome, it failed"]
        case unreachable:
            assert_never(unreachable)


def _authority_lines(check: AuthorityCheck) -> list[str]:
    """What ADR-0418 §6's check decided of one call, as the record holds it (§6:16).

    The kind it was checked as and its verdict: the people it asks where it asks, the
    ground it was refused on where it was, and the row a passing call rests on; the fixed
    grounds found; for a call under a ticket, its confirmer (§6:9, §6:10); and each voice,
    at its sureness, with what the check made of it (§6:12). An entry recorded before lane
    Q holds none, and its built check is rendered as it was (§10:6).
    """
    kind = f"{check.kind.capability}/{check.kind.name}"
    match check.verdict:
        case CheckVerdict.PASSES:
            rests = check.rests_on
            verdict = "passes" if rests is None else f"passes, resting on the row {_quoted(rests)}"
        case CheckVerdict.ASKS:
            verdict = "asks " + ", ".join(_person_text(one) for one in check.addressees)
        case CheckVerdict.REFUSES:
            ground = "" if check.refusal is None else check.refusal.value
            verdict = f"refused: {ground}"
        case unreachable:
            assert_never(unreachable)
    ticket = "" if check.confirmer is None else f" under a ticket, for {_who(check.confirmer)}"
    lines = [f"    Check of {kind}{ticket}: {verdict}"]
    if check.fixed_grounds:
        grounds = ", ".join(one.value for one in check.fixed_grounds)
        lines.append(f"      Fixed grounds: {grounds}")
    lines.extend(f"      Voice of {_voice_text(one)}" for one in check.voices)
    return lines


def _who(speaker: Speaker) -> str:
    """A speaker as the check's lines name it: you, Unknown, or the identifier."""
    if isinstance(speaker, Unknown):
        return "Unknown"
    return _person_text(speaker)


def _person_text(person: str) -> str:
    """A person or entity as the check's lines name it: you for the owner."""
    return "you" if person == OWNER_PERSON_ID else _quoted(person)


def _voice_text(voice: VoiceCheck) -> str:
    """One voice at its sureness and what the check made of it (ADR-0418 §6:12)."""
    sureness = "" if voice.sureness is None else f", at {voice.sureness.value}"
    row = "" if voice.row is None else f" {_quoted(voice.row)}"
    threshold = "" if voice.threshold is None else f" of {voice.threshold.value}"
    match voice.outcome:
        case VoiceOutcome.ALLOWED_ON_NO_ROW:
            said = f"allowed on the row{row}, which names no speaker"
        case VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW:
            said = f"allowed on its own row{row}"
        case VoiceOutcome.SHORT_BY_SURENESS:
            said = f"short by sureness{threshold} on the row{row}"
        case VoiceOutcome.SHORT_BY_SPEAKER:
            said = "short: no row covers it"
        case VoiceOutcome.SKIPPED:
            said = "skipped, a trusted entity's"
        case unreachable:
            assert_never(unreachable)
    return f"{_who(voice.speaker)}{sureness}: {said}"


def _checked_for(checked_for: CheckedFor) -> str:
    """Whom the check ran for, and at what level (ADR-0368 §7:1)."""
    match checked_for.kind:
        case CheckedForKind.PERSON:
            person = checked_for.person or ""
            who = "you" if person == OWNER_PERSON_ID else _quoted(person)
            return f"{who}, at {checked_for.level.value}"
        case CheckedForKind.ANYONE:
            return f"anyone, at {checked_for.level.value}"
        case CheckedForKind.NO_ONE:
            return "no one"
        case unreachable:
            assert_never(unreachable)


def _check_outcome(outcome: CheckOutcome) -> str:
    """One of ADR-0379 §3:1's six outcomes, with the made line or the bar it carries."""
    line = "" if outcome.line is None else _quoted(outcome.line)
    bar = "" if outcome.bar is None else outcome.bar.value
    match outcome.kind:
        case CheckOutcomeKind.ALLOWED_ON_NO_LINE:
            said = "allowed, on no line"
        case CheckOutcomeKind.ALLOWED_ON_MADE_GRANT:
            said = f"allowed, resting on the grant {line}"
        case CheckOutcomeKind.NEEDS_YES_SHORTFALL:
            said = f"needs a yes at {bar}: no grant applies at this level"
        case CheckOutcomeKind.NEEDS_YES_WITH_APPROVAL:
            said = "needs a yes: a grant allows it with approval"
        case CheckOutcomeKind.NOT_DONE_LIMIT:
            limit = f"the limit {line}" if line else "a limit"
            said = f"not done: {limit} covers it"
        case CheckOutcomeKind.NOT_DONE_NO_GRANT:
            said = "not done: no grant covers it"
        case unreachable:
            assert_never(unreachable)
    return said


def _channel(place: ChannelIdentity) -> str:
    return f"{place.channel_type}/{place.instance_id}"
