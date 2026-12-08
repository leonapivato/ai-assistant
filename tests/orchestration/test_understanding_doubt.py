"""ADR-0418 §8:1, §8:2: the understanding stage reads its reply's doubt of the sender.

The stage copies the reply's ``unsure_of_requester`` onto the version it records, the
reply's alone (§8:2); a reply naming a value outside the enum is a reply that does not
parse, and costs the one repair as a malformed ``relayed`` does (ADR-0354 §8:3, ADR-0276
§6). The shipped prompt names the field where it names the reply's others. A scripted model
in every test.
"""

from __future__ import annotations

import json
import re
from importlib.resources import files
from typing import Final

import pytest
from test_understanding import _proposal, _stage, _store, _understand

from ai_assistant.core.errors import UnderstandingError
from ai_assistant.core.reply_shapes import reply_schema
from ai_assistant.core.types import ProposedActivationUnderstanding, RequesterDoubt
from ai_assistant.testing import FakeModelProvider

pytestmark = pytest.mark.anyio

_IDS: Final = [one.value for one in RequesterDoubt]


@pytest.mark.parametrize("doubt", list(RequesterDoubt), ids=_IDS)
async def test_the_replys_doubt_is_recorded_on_the_version(doubt: RequesterDoubt) -> None:
    """§8:2: the version records the reply's doubt, in one completion."""
    model = FakeModelProvider.scripted(_proposal(unsure_of_requester=doubt.value))
    understood = await _understand(_stage(model, await _store()))
    assert len(model.calls) == 1
    assert understood.unsure_of_requester is doubt


async def test_a_reply_that_names_no_doubt_records_none() -> None:
    """§8:1, §8:2: ``none`` where the reply leaves the field out."""
    model = FakeModelProvider.scripted(_proposal())
    understood = await _understand(_stage(model, await _store()))
    assert understood.unsure_of_requester is RequesterDoubt.NONE


async def test_a_doubt_outside_the_enum_earns_the_one_repair() -> None:
    """As a malformed ``relayed`` does: the first output does not parse, the repair carries
    it and the code-owned statement, and the repaired reply is recorded."""
    first = _proposal(unsure_of_requester="maybe")
    model = FakeModelProvider.scripted(first, _proposal(unsure_of_requester="weak"))
    understood = await _understand(_stage(model, await _store()))
    assert len(model.calls) == 2
    repair = model.calls[1].messages
    assert repair[2].content == first
    assert "not one JSON object of the required shape" in repair[3].content
    assert understood.unsure_of_requester is RequesterDoubt.WEAK


async def test_a_second_doubt_outside_the_enum_raises_and_substitutes_nothing() -> None:
    """ADR-0276 §6: the repair's output still not parsing fails the activation; no doubt,
    ``none`` included, is substituted for it."""
    model = FakeModelProvider.scripted(
        _proposal(unsure_of_requester="maybe"), _proposal(unsure_of_requester="perhaps")
    )
    with pytest.raises(UnderstandingError):
        await _understand(_stage(model, await _store()))
    assert len(model.calls) == 2


async def test_an_earlier_versions_relay_mark_is_carried_and_its_doubt_is_not() -> None:
    """§8:2 records the reply's doubt alone; the relay mark alone is carried from an earlier
    version (ADR-0351 §5:9). The activation's state keeps every version's lowering."""
    model = FakeModelProvider.scripted(_proposal(relayed=False))
    understood = await _understand(_stage(model, await _store()), relayed=True)
    assert understood.relayed
    assert understood.unsure_of_requester is RequesterDoubt.NONE


def _prompt() -> str:
    return files("ai_assistant.orchestration").joinpath("understanding.txt").read_text()


def test_the_prompt_names_every_field_of_the_reply_in_its_shape_and_its_list() -> None:
    """The shipped prompt's shape line and its list of what each field holds name every
    key of the reply's schema, the doubt's among them; the list names no other."""
    properties = reply_schema(ProposedActivationUnderstanding)["properties"]
    assert isinstance(properties, dict)
    keys = set(properties)
    assert "unsure_of_requester" in keys
    text = _prompt()
    (shape,) = [line for line in text.splitlines() if line.startswith('`{"understanding"')]
    named = set(re.findall(r'(?:\{|, )"([a-z_]+)": ', shape))
    assert keys <= named, "an unclear point's own keys are named inside it besides"
    listed = set(re.findall(r"^- `([a-z_]+)`: ", text, flags=re.MULTILINE))
    assert listed == keys


@pytest.mark.parametrize("doubt", list(RequesterDoubt), ids=_IDS)
def test_the_prompts_shape_line_offers_each_doubt(doubt: RequesterDoubt) -> None:
    """Each value the shape line offers is one the reply parses."""
    (shape,) = [line for line in _prompt().splitlines() if line.startswith('`{"understanding"')]
    assert json.dumps(doubt.value) in shape.split('"unsure_of_requester": ', 1)[1]
