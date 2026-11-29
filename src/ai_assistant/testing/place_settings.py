"""A canonical :class:`~ai_assistant.core.protocols.PlaceSettingsStore` fake (ADR-0393 §3:1).

The shared test double for each place's settings, so the lanes that read and set a place's
start level (ADR-0393 §3:6: the engine's ``places`` and ``set_start_level``) can exercise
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
    PeopleSet,
    PlaceSettings,
    PlaceString,
    describe_untrusted,
    people_set_may_be_written,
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


def _level(value: object) -> PeopleSet:
    """``value`` as a start level a write may carry, or a ``ValueError`` (ADR-0393 §2:3)."""
    if not isinstance(value, PeopleSet) or not people_set_may_be_written(value):
        msg = (
            "in this milestone a start level is anyone, the owner or no one "
            f"(ADR-0393 §2:3), got {describe_untrusted(value)}"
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

    async def set_start_level(self, place: str, level: PeopleSet) -> PlaceSettings:
        """Set the start level of ``place``, and nothing else.

        Raises:
            ValueError: If ``place`` is not a place string, or ``level`` is not one a
                write may carry (ADR-0393 §2:3).
            PlaceSettingsStoreError: If told to fail; nothing is changed.
        """
        held = _place(place)
        start_level = _level(level)
        self._fault()
        settings = PlaceSettings(place=held, start_level=start_level)
        self._settings[held] = settings
        return settings
