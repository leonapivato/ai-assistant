"""A canonical :class:`~ai_assistant.core.protocols.PlaceSettingsStore` fake (ADR-0393 §3:1).

The shared test double for each place's settings, so the lanes that read and set a place's
starting viewers and audience (ADR-0420 §8:1: the engine's ``places``,
``set_starting_viewers`` and ``set_place_audience``) can exercise
a place with a record, one with none and a store that fails, without a file. It keeps
everything in memory and follows the contract's every rule, so a consumer's test sees
what the store would do.

**It starts empty.** **What only a test can ask of it.**
:meth:`FakePlaceSettingsStore.fail_next` makes the next member called raise
:class:`~ai_assistant.core.errors.PlaceSettingsStoreError` before it reads or writes
anything, as a store fault would, which changes no place's settings (§3:5).

Every member runs to its end without awaiting, so on one event loop each is one
indivisible step, which is the exclusion the contract asks of it.
"""

from __future__ import annotations

from typing import Final, final

from pydantic import TypeAdapter, ValidationError

from ai_assistant.core.errors import PlaceSettingsStoreError
from ai_assistant.core.types import (
    PlaceSettings,
    PlaceString,
    Viewers,
    describe_untrusted,
    stamp_may_be_stored,
)

__all__ = ["FakePlaceSettingsStore"]

_PLACE: Final = TypeAdapter[str](PlaceString)


def _place(value: object) -> str:
    """``value`` as a place string, or a ``ValueError`` before anything is read (§3:1)."""
    if type(value) is not str:
        msg = f"place must be a place string, got {describe_untrusted(value)}"
        raise ValueError(msg)
    try:
        return _PLACE.validate_python(value)
    except ValidationError as exc:
        msg = f"place is not a place string: {describe_untrusted(value)}"
        raise ValueError(msg) from exc


def _viewers(value: object) -> Viewers:
    """``value`` as starting viewers a write may store, or a ``ValueError`` (ADR-0417 §10:1).

    Judged by :func:`~ai_assistant.core.types.stamp_may_be_stored` from their stored
    fields alone, so viewers built round validation are refused rather than read.
    """
    if not isinstance(value, Viewers) or not stamp_may_be_stored(value):
        msg = (
            "a place's starting viewers name no person but the owner "
            f"(ADR-0417 §10:2), got {describe_untrusted(value)}"
        )
        raise ValueError(msg)
    return value


@final
class FakePlaceSettingsStore:
    """An in-memory store of each place's settings (ADR-0393 §3:1)."""

    def __init__(self) -> None:
        """Build an empty store."""
        self._settings: dict[str, PlaceSettings] = {}
        self._fail = False

    def fail_next(self) -> None:
        """Make the next member called raise ``PlaceSettingsStoreError``, touching nothing."""
        self._fail = True

    def _fault(self) -> None:
        if self._fail:
            self._fail = False
            msg = "the fake place settings store was told to fail"
            raise PlaceSettingsStoreError(msg)

    async def settings(self, place: str) -> PlaceSettings | None:
        """Read the settings of the place ``place`` names, or ``None`` where it has none.

        Raises:
            ValueError: If ``place`` is not a place string.
            PlaceSettingsStoreError: If told to fail.
        """
        held = _place(place)
        self._fault()
        return self._settings.get(held)

    async def export(self) -> tuple[PlaceSettings, ...]:
        """Every place's settings, each once, ordered by place string.

        Raises:
            PlaceSettingsStoreError: If told to fail.
        """
        self._fault()
        return tuple(self._settings[place] for place in sorted(self._settings))

    async def set_starting_viewers(self, place: str, viewers: Viewers) -> PlaceSettings:
        """Set the starting viewers of ``place``, and nothing else.

        Raises:
            ValueError: If ``place`` is not a place string, or ``viewers`` are not ones a
                write may store (ADR-0417 §10:1), or would leave the standing audience
                outside them (ADR-0414 §7:2).
            PlaceSettingsStoreError: If told to fail; nothing is changed.
        """
        held = _place(place)
        starting = _viewers(viewers)
        self._fault()
        standing = self._settings.get(held)
        return self._write(held, starting, None if standing is None else standing.audience)

    async def set_audience(
        self, place: str, audience: Viewers, *, starting_viewers: Viewers
    ) -> PlaceSettings:
        """Set the audience of ``place``, and nothing else (ADR-0420 §8:1).

        Where the place has no record, the one written holds ``starting_viewers``.

        Raises:
            ValueError: If ``place`` is not a place string, either viewers are not ones a
                write may store (ADR-0417 §10:1), or the audience would fall outside the
                starting viewers the record holds (ADR-0414 §7:2).
            PlaceSettingsStoreError: If told to fail; nothing is changed.
        """
        held = _place(place)
        set_to = _viewers(audience)
        unset_starting = _viewers(starting_viewers)
        self._fault()
        standing = self._settings.get(held)
        starting = unset_starting if standing is None else standing.starting_viewers
        return self._write(held, starting, set_to)

    def _write(self, place: str, starting: Viewers, audience: Viewers | None) -> PlaceSettings:
        try:
            settings = PlaceSettings(place=place, starting_viewers=starting, audience=audience)
        except ValidationError as exc:
            msg = "a place's audience is inside its starting viewers (ADR-0414 §7:2)"
            raise ValueError(msg) from exc
        self._settings[place] = settings
        return settings
