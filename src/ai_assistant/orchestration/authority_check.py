"""ADR-0418 §6's check: a call's authority, and a ticket's call, as two pure functions.

**From lane Q a call's authority is decided by one function**, :func:`check_authority`
(ADR-0418 §6:1), of the call's kind, that kind's table or none, a score, the requesters,
each person requester's trusted entities and the fixed grounds found for the call, with no
store, clock or model of its own; and **a call run under a ticket by another**,
:func:`check_confirmed` (§6:9), of the kind, its table or none and the ticket's confirmer
alone. Each gives one :class:`~ai_assistant.core.types.AuthorityCheck`. This module is
those two functions and **nothing else**: what a caller hands them and what it does with
an outcome are the caller's (ADR-0418 §6's note; ADR-0441 §4 to §9). Beside them it lends
two of its readings, the addressees (:func:`addressees_of`) and the skip rule
(:func:`voice_skipped`, which ADR-0420 §10:4's start test reads, ADR-0449 §2:2), each the
one the check itself applies, so nothing reads either rule twice.

**Built by lane Q2a, and from lane Q2c the authorizer's check** (ADR-0418 §10:3, ADR-0441
§2:4): every call the authorizer decides is decided here. R's interim function of the same
name in :mod:`~ai_assistant.orchestration.permission_check` stays where it is for the offer's
weighing alone, until PT (ADR-0441 §9:1).

**The voices** (§6:2 to §6:4). One voice for each speaker of the score's stamps, at that
speaker's lowest sureness (:func:`~ai_assistant.core.types.lowest_sureness`), Unknown
carrying none, held in the requesters' one order. A score that holds no stamp of one of
the requesters is refused as an argument. A voice is **skipped**, recorded and checked
against no row, where its speaker is an entity, is not a requester, stands at ``normal``
and is trusted by every requester: every requester trusts the hub; a person requester
trusts the entities they marked trusted and did not withdraw, as
``IdentityStore.trusted_by`` reads them, handed in; Unknown and an entity trust no other
entity. Every other voice is read against the row
:func:`~ai_assistant.core.types.read_row` gives it (§2:10, §2:11).

**The verdict** (§6:5, §6:7, §6:8, §6:14). A fixed ground makes the call require
``confirmed`` of every voice it checks, which no voice's sureness reaches, so each voice
that reads a row is recorded short by sureness of ``confirmed`` (ADR-0441 §10:2). The call
**passes** where no voice falls short and no fixed ground was found, resting on the
earliest made of the speakers' own rows a voice is allowed on, two made at one instant
ordered by identifier, and on none where there is no such row; otherwise it **asks** its
addressees, the person requesters for whom ``read_row`` gives a row, in the requesters'
order, where there are any, and is **refused** ``no_one_to_ask`` where there are none.

**A ticket's call** (§6:9, §6:10). Checked for the one voice (the confirmer,
``confirmed``), which meets every row read: it passes where the confirmer reads a row,
resting on it where it is the confirmer's own, and is refused ``short_under_a_ticket``
where it reads none; the ticket answers the fixed grounds. A confirmer who is Unknown,
for whom that voice cannot be formed, is refused (ADR-0441 §10:3). The outcome records
its confirmer and no voice.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter

from ai_assistant.core.types import (
    HUB_ENTITY_ID,
    UNKNOWN,
    AuthorityCheck,
    CallKind,
    CheckVerdict,
    FixedGround,
    IdentityKind,
    KindTable,
    RefusalGround,
    Requesters,
    Row,
    Score,
    Speaker,
    Sureness,
    Unknown,
    VoiceCheck,
    VoiceOutcome,
    identity_kind,
    lowest_sureness,
    read_row,
    requesters_of,
)

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping, Sequence

__all__ = ["addressees_of", "check_authority", "check_confirmed", "voice_skipped"]

#: The requesters' one order, as the ``core`` value holds them (ADR-0417 §7:3).
_REQUESTERS: Final[TypeAdapter[tuple[Speaker, ...]]] = TypeAdapter(Requesters)

#: The voice outcomes that fall short (ADR-0418 §2:11).
_SHORT: Final = frozenset({VoiceOutcome.SHORT_BY_SURENESS, VoiceOutcome.SHORT_BY_SPEAKER})


def check_authority(  # noqa: PLR0913 — §6:1 names each argument
    kind: CallKind,
    table: KindTable | None,
    *,
    score: Score,
    requesters: Sequence[Speaker],
    trusted: Mapping[str, Collection[str]],
    fixed_grounds: Collection[FixedGround],
) -> AuthorityCheck:
    """Decide a call's authority (ADR-0418 §6:1 to §6:8, §6:11 to §6:14).

    Args:
        kind: The call's kind.
        table: That kind's table, or ``None`` where the kind has none.
        score: The score the call is checked on.
        requesters: The work's requesters, each once in their one order.
        trusted: For each person requester, and for no one else, the entities they have
            marked trusted and not withdrawn, as ``IdentityStore.trusted_by`` reads them.
        fixed_grounds: The fixed grounds the caller found for the call.

    Returns:
        The outcome: whether the call passes, asks or is refused, with a check for each
        voice, its addressees and the row it rests on.

    Raises:
        ValueError: If ``table`` is of another kind; ``requesters`` are not requesters;
            the score holds no stamp of one of them (§6:2); ``trusted`` does not name
            each person requester and no one else, or names as trusted what is no
            entity; or a fixed ground is no :class:`~ai_assistant.core.types.FixedGround`.
    """
    _of_its_kind(kind, table)
    who = _REQUESTERS.validate_python(tuple(requesters))
    speakers = {one.speaker for one in score.stamps}
    missing = [one for one in who if one not in speakers]
    if missing:
        msg = (
            "a score that holds no stamp of one of the requesters is refused as an argument "
            "(ADR-0418 §6:2)"
        )
        raise ValueError(msg)
    marks = _trust_marks(who, trusted)
    found = set(fixed_grounds)
    if not found <= set(FixedGround):
        msg = "the fixed grounds are FixedGround's members alone (ADR-0418 §6:5)"
        raise ValueError(msg)
    grounds = tuple(one for one in FixedGround if one in found)
    voices: list[VoiceCheck] = []
    own: list[Row] = []
    for speaker in requesters_of(speakers):
        sureness = lowest_sureness(score, speaker)
        if _skipped(speaker, sureness, who, marks):
            voices.append(
                VoiceCheck(speaker=speaker, sureness=sureness, outcome=VoiceOutcome.SKIPPED)
            )
            continue
        voice, row = _read(table, speaker, sureness, grounded=bool(grounds))
        voices.append(voice)
        if row is not None and voice.outcome is VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW:
            own.append(row)
    if not grounds and not any(one.outcome in _SHORT for one in voices):
        rests_on = min(own, key=lambda row: (row.made_at, row.id)).id if own else None
        return AuthorityCheck(
            kind=kind, verdict=CheckVerdict.PASSES, voices=tuple(voices), rests_on=rests_on
        )
    asked = addressees_of(table, who)
    if asked:
        return AuthorityCheck(
            kind=kind,
            verdict=CheckVerdict.ASKS,
            voices=tuple(voices),
            fixed_grounds=grounds,
            addressees=asked,
        )
    return AuthorityCheck(
        kind=kind,
        verdict=CheckVerdict.REFUSES,
        voices=tuple(voices),
        fixed_grounds=grounds,
        refusal=RefusalGround.NO_ONE_TO_ASK,
    )


def addressees_of(table: KindTable | None, requesters: Sequence[Speaker]) -> tuple[str, ...]:
    """A call's addressees: the person requesters who read a row (ADR-0418 §6:8).

    Each could make the call at ``confirmed``, which meets every row read; no
    confirmation mechanism serves the hub, an entity or Unknown, so none is one.

    Args:
        table: The call's kind's table, or ``None`` where the kind has none.
        requesters: The work's requesters, each once in their one order.

    Returns:
        The person requesters for whom ``read_row`` gives a row, in the requesters' order.

    Raises:
        ValueError: If ``requesters`` are not requesters.
    """
    who = _REQUESTERS.validate_python(tuple(requesters))
    return tuple(
        one
        for one in who
        if isinstance(one, str)
        and identity_kind(one) is IdentityKind.PERSON
        and read_row(table, one) is not None
    )


def voice_skipped(
    speaker: Speaker,
    sureness: Sureness | None,
    *,
    requesters: Sequence[Speaker],
    trusted: Mapping[str, Collection[str]],
) -> bool:
    """Whether a voice is skipped, by the rule :func:`check_authority` applies (ADR-0418 §6:3).

    Skipped where its speaker is an entity, is not a requester, stands at ``normal`` and is
    trusted by every requester: every requester trusts the hub, and a person requester the
    entities ``trusted`` names for them (§6:4). The same private rule the check reads, with
    its arguments checked as the check checks them, so the two never drift apart. Read by
    ADR-0420 §10:4's start test (ADR-0449 §2:2), which the person block's start test calls
    from PI-b2 (ADR-0454 §2:2).

    Args:
        speaker: The voice's speaker.
        sureness: Its sureness, ``None`` for Unknown.
        requesters: The work's requesters, each once in their one order.
        trusted: For each person requester, and for no one else, the entities they have
            marked trusted and not withdrawn, as ``IdentityStore.trusted_by`` reads them.

    Returns:
        Whether the voice is skipped.

    Raises:
        ValueError: If ``requesters`` are not requesters, or ``trusted`` does not name each
            person requester and no one else, or names as trusted what is no entity.
    """
    who = _REQUESTERS.validate_python(tuple(requesters))
    return _skipped(speaker, sureness, who, _trust_marks(who, trusted))


def check_confirmed(
    kind: CallKind, table: KindTable | None, *, confirmer: Speaker
) -> AuthorityCheck:
    """Decide a call run under a ticket, for its confirmer alone (ADR-0418 §6:9, §6:10).

    Args:
        kind: The call's kind.
        table: That kind's table, or ``None`` where the kind has none.
        confirmer: The ticket's confirmer.

    Returns:
        The outcome: it passes where the confirmer reads a row, resting on the
        confirmer's own row where that is the row read, and is refused
        ``short_under_a_ticket`` where it reads none or the confirmer is Unknown.

    Raises:
        ValueError: If ``table`` is of another kind, or ``confirmer`` names no speaker.
        TypeError: If ``confirmer`` is not a speaker.
    """
    _of_its_kind(kind, table)
    row = read_row(table, confirmer)
    if row is None or isinstance(confirmer, Unknown):
        return AuthorityCheck(
            kind=kind,
            verdict=CheckVerdict.REFUSES,
            confirmer=confirmer,
            refusal=RefusalGround.SHORT_UNDER_A_TICKET,
        )
    return AuthorityCheck(
        kind=kind,
        verdict=CheckVerdict.PASSES,
        confirmer=confirmer,
        rests_on=row.id if _own(row, confirmer) else None,
    )


def _of_its_kind(kind: CallKind, table: KindTable | None) -> None:
    """Refuse a table of another kind than the call's (ADR-0418 §6:11).

    Raises:
        ValueError: If ``table`` is a table of another kind.
    """
    if table is not None and table.kind != kind:
        msg = "a call's table is its kind's (ADR-0418 §6:1, §6:11)"
        raise ValueError(msg)


def _trust_marks(
    requesters: tuple[Speaker, ...], trusted: Mapping[str, Collection[str]]
) -> dict[str, frozenset[str]]:
    """Each person requester's trusted entities, as handed (ADR-0418 §6:1, §6:4).

    Raises:
        ValueError: If ``trusted`` does not name each person requester and no one else, or
            names as trusted what is no entity.
    """
    persons = {
        one
        for one in requesters
        if isinstance(one, str) and identity_kind(one) is IdentityKind.PERSON
    }
    if set(trusted) != persons:
        msg = (
            "each person requester's trusted entities are handed, and no one else's "
            "(ADR-0418 §6:1, §6:4)"
        )
        raise ValueError(msg)
    marks = {person: frozenset(trusted[person]) for person in persons}
    for entities in marks.values():
        for entity in entities:
            if identity_kind(entity) is not IdentityKind.ENTITY:
                msg = "a person trusts entities alone (ADR-0418 §6:4, ADR-0417 §5:6)"
                raise ValueError(msg)
    return marks


def _trusts(requester: Speaker, entity: str, marks: Mapping[str, frozenset[str]]) -> bool:
    """Whether ``requester`` trusts ``entity`` (ADR-0418 §6:4)."""
    if entity == HUB_ENTITY_ID:
        return True
    return isinstance(requester, str) and entity in marks.get(requester, frozenset())


def _skipped(
    speaker: Speaker,
    sureness: Sureness | None,
    requesters: tuple[Speaker, ...],
    marks: Mapping[str, frozenset[str]],
) -> bool:
    """Whether the voice is skipped (ADR-0418 §6:3)."""
    return (
        isinstance(speaker, str)
        and identity_kind(speaker) is IdentityKind.ENTITY
        and speaker not in requesters
        and sureness is Sureness.NORMAL
        and all(_trusts(one, speaker, marks) for one in requesters)
    )


def _own(row: Row, speaker: Speaker) -> bool:
    """Whether ``row`` is ``speaker``'s own row (ADR-0418 §2:3)."""
    return isinstance(row.subject, str) and row.subject == speaker


def _read(
    table: KindTable | None, speaker: Speaker, sureness: Sureness | None, *, grounded: bool
) -> tuple[VoiceCheck, Row | None]:
    """One voice against the row it reads (ADR-0418 §2:11, §6:2, §6:5; ADR-0441 §10:2)."""
    row = read_row(table, speaker)
    if row is None:
        return VoiceCheck(
            speaker=speaker, sureness=sureness, outcome=VoiceOutcome.SHORT_BY_SPEAKER
        ), None
    if grounded:
        threshold: Sureness | None = Sureness.CONFIRMED
    elif row.subject is UNKNOWN or (
        row.threshold is not None and sureness is not None and row.threshold <= sureness
    ):
        threshold = None
    else:
        threshold = row.threshold
    if threshold is not None:
        outcome = VoiceOutcome.SHORT_BY_SURENESS
    elif _own(row, speaker):
        outcome = VoiceOutcome.ALLOWED_ON_A_SPEAKERS_ROW
    else:
        outcome = VoiceOutcome.ALLOWED_ON_NO_ROW
    return VoiceCheck(
        speaker=speaker, sureness=sureness, outcome=outcome, row=row.id, threshold=threshold
    ), row
