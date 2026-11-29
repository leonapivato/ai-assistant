"""The upgrade of a record stored before ADR-0393 into its record (ADR-0393 §4:6, §8:1).

Mechanical, with no model and nothing dropped (ADR-0326 §4:1, §4:4). Every record the
memory store holds, an episode and a memory alike, takes its home's people as its score
(ADR-0390 §3:5): **with the setter and instant it had where its reach was** ``owner``,
and **setter** ``derived`` **with no instant otherwise**, so no record from before the
upgrade is anyone's (§4:6). Every episode's inputs, its trigger and each joined input,
take the home's people as their one label, and its processing record the home's people
as its floor (§5:2, §5:3, §8:1); no mark is written, as none was kept before the send
decision's keeping (§5:3). The say and the level reserved beside each score and label
(§8:1) are written into nowhere.

A pure function of the stored JSON object, so the store applies it inside its own
transaction and a test applies it to a dict. It is **idempotent**: a record already
carrying a people set as its reach comes back as it went in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final

from pydantic import ValidationError

from ai_assistant.core.types import PeopleSet, Placement, PlacementSetter, RecordHome, home_people

if TYPE_CHECKING:
    from collections.abc import Mapping

__all__ = ["legacy_placement", "scored_record"]

#: The reach a placement stored before ADR-0393 spelled narrower than anyone.
_OWNER: Final = "owner"


def legacy_placement(stored: object, *, people: PeopleSet) -> Placement:
    """The score of a record whose placement was stored before ADR-0393 (§4:6).

    ``stored`` is its placement as stored, a reach of ``anyone`` or ``owner`` with its
    setter and instant, or absent on a record from before ADR-0217. A reach of
    ``owner`` becomes ``people`` with the setter and instant it had; any other, and
    none, ``people`` with setter ``derived`` and no instant. A record ADR-0217 §9's
    legacy mark narrowed, which decodes to ``owner`` set by derivation and untimed,
    takes the same score as one it did not, so the mark is not read.

    Args:
        stored: The stored placement, or ``None`` where the record carries none.
        people: The record's home's people.

    Returns:
        Its score.
    """
    if isinstance(stored, dict) and stored.get("reach") == _OWNER:
        setter = PlacementSetter(stored.get("set_by") or PlacementSetter.DERIVED)
        return Placement(reach=people, set_by=setter, set_at=stored.get("set_at"))
    return Placement(reach=people, set_by=PlacementSetter.DERIVED)


def scored_record(record: dict[str, Any]) -> bool:
    """Write ADR-0393 §4:6's score and §5's fields into one stored record, in place.

    Args:
        record: The record exactly as it was stored, decoded from its JSON blob.

    Returns:
        Whether it was changed: ``False`` for a record whose home cannot be read, which
        no sight sees and the store's decoder refuses whatever it holds (ADR-0383
        §5:3), for one whose placement or inputs are not of the shape any build wrote,
        which the decoder refuses as before, and for one already carrying a people set
        as its reach. Nothing is raised: an unreadable record is left as it is.
    """
    stored = record.get("placement")
    if isinstance(stored, dict) and isinstance(stored.get("reach"), dict):
        return False
    processing = record.get("processing_record")
    if processing is not None and not _inputs_readable(processing):
        return False
    try:
        people = home_people(RecordHome.model_validate(record.get("home")))
    except ValidationError, ValueError:
        return False
    try:
        score = legacy_placement(stored, people=people)
    except ValueError:
        # A placement no build wrote, as only an edit outside the store makes: the record
        # is kept as it was, and the decoder refuses it as before.
        return False
    record["placement"] = score.model_dump(mode="json")
    if isinstance(processing, dict):
        _label_inputs(processing, people.model_dump(mode="json"))
    return True


def _inputs_readable(processing: object) -> bool:
    """Whether a stored processing record's inputs have the shape a build wrote them in.

    A processing record is an object whose trigger is an object and whose ``joined``,
    where present, is a list of objects; anything else is left for the decoder to refuse.
    """
    if not isinstance(processing, dict) or not isinstance(processing.get("trigger"), dict):
        return False
    joined = processing.get("joined", [])
    return isinstance(joined, list) and all(isinstance(one, dict) for one in joined)


def _label_inputs(processing: dict[str, Any], label: Mapping[str, Any]) -> None:
    """Give an episode's inputs the home's people as their label, it as the floor, no mark."""
    processing["trigger"]["labels"] = [dict(label)]
    for joined in processing.get("joined", []):
        joined["labels"] = [dict(label)]
    processing["floor"] = dict(label)
    # No mark: none was kept before the send decision's keeping (ADR-0393 §5:3), so the
    # record carries it unset, as this build writes a work's episode.
    processing["mark"] = None
