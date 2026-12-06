"""Tests for ``scripts/prompt_replay.py`` (ADR-0335).

The tool is loaded by its path, as every script here is: it is no package, and nothing in
``ai_assistant`` may import it (§2:2). Its record is written with ADR-0314's own store
(``_replay_record``), and its model is a ``FunctionModel`` sent to through the package's
own model layer, so no call leaves the machine and nothing contacts a hub.
"""

from __future__ import annotations

import asyncio
import dataclasses
import json
import os
import socket
import sqlite3
import stat
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Any, Final

import pytest
from pydantic_ai.messages import ModelResponse, TextPart
from pydantic_ai.models.function import FunctionModel

import ai_assistant
from ai_assistant.core.reply_shapes import read_reply, reply_shape_version
from ai_assistant.core.types import ProposedActivationUnderstanding, ReplyFailure
from ai_assistant.orchestration import planning
from ai_assistant.orchestration.digesting import DigestReply
from ai_assistant.orchestration.matters_pass import MattersPassReply
from ai_assistant.orchestration.story_tidy_up import TidyUpReply
from ai_assistant.service.lock import InstanceLock

sys.path.insert(0, str(Path(__file__).parent))
from _replay_record import (
    ACT_A,
    ACT_B,
    DIGEST_TOLD,
    OLD_INPUT,
    ORIGINAL_MODEL,
    PLANNING_INPUT,
    PLANNING_TOLD,
    PRIVATE,
    UNDERSTANDING_INPUT,
    UNDERSTANDING_TOLD,
    Model,
    lines,
    live_snapshot,
    make_copy,
    now,
    replay_tool,
    write_live,
)

if TYPE_CHECKING:
    from collections.abc import Callable

pytestmark = pytest.mark.integration

#: A prompt that declares flags, for the replay's flag machinery (ADR-0335 §9:1): the
#: understanding prompt as it declared its three flags before ADR-0353 §8:3 took them
#: away, so these cases go on exercising rendering under recorded and stated flags over
#: the record's understanding entries. Only the cases naming :func:`flagged` read it.
FLAGS: Final = frozenset({"recalled", "stories", "person"})


def _flagged() -> dict[str, Any]:
    declared = dict(_DECLARED())
    declared["understanding"] = dataclasses.replace(declared["understanding"], flags=FLAGS)
    return declared


_DECLARED: Final = replay_tool.declared_prompts


@pytest.fixture
def flagged(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    """The run's declared prompts, understanding's with :data:`FLAGS`."""
    monkeypatch.setattr(replay_tool, "declared_prompts", _flagged)
    return _flagged()


#: An understanding template that branches on two of :data:`FLAGS`.
TEMPLATE = (
    "Candidate understanding instruction.\n"
    "$if recalled\n"
    "Recalled memories are shown.\n"
    "$end\n"
    "$if not stories\n"
    "No stories are shown.\n"
    "$end\n"
)


def _replay(
    copy: Path,
    model: Model,
    reports: list[str] | None = None,
    *,
    clock: Callable[[], datetime] = now,
    **options: Any,
) -> int:
    told = [] if reports is None else reports
    status: int = asyncio.run(
        replay_tool.replay(
            replay_tool.ReplayOptions(copy=copy, model="fake:model", **options),
            report=told.append,
            caller=model.caller(),
            now=clock,
        )
    )
    return status


def _results(copy: Path) -> dict[str, list[dict[str, Any]]]:
    record = copy / "diagnostics"
    return {path.name: lines(path) for path in sorted(record.glob("*" + replay_tool.REPLAY_SUFFIX))}


def _template(tmp_path: Path, text: str = TEMPLATE, name: str = "understanding.txt") -> Path:
    drafts = tmp_path / "drafts"
    drafts.mkdir(exist_ok=True)
    path = drafts / name
    path.write_text(text)
    return path


# --- §3: the copy ------------------------------------------------------------------------------


def test_the_copy_is_owner_only_and_carries_the_record_whole_up_to_its_last_line(
    tmp_path: Path,
) -> None:
    live = write_live(tmp_path)
    torn = live / "diagnostics" / f"{ACT_A}.jsonl"
    with torn.open("ab") as handle:
        handle.write(b'{"half a line')
    copy = tmp_path / "copy"

    counts = replay_tool.copy_data_dir(live, copy, retention=timedelta(days=3), now=now)

    assert stat.S_IMODE(copy.stat().st_mode) == 0o700
    for path in copy.rglob("*"):
        expected = 0o700 if path.is_dir() else 0o600
        assert stat.S_IMODE(path.stat().st_mode) == expected, path
    copied = (copy / "diagnostics" / f"{ACT_A}.jsonl").read_bytes()
    assert copied == torn.read_bytes()[: torn.read_bytes().rfind(b"\n") + 1]
    assert (copy / "prompts" / "planning.txt").read_text() == "An override, no final line break"
    reader = sqlite3.connect(copy / "memory.db")
    assert reader.execute("select text from memories").fetchall() == [(PRIVATE,)]
    reader.close()
    assert not (copy / "hub.lock").exists()
    assert counts.databases == 1
    assert counts.record_files == 4
    mark = replay_tool.read_mark(copy)
    assert mark.made_at == now()
    assert mark.retention == timedelta(days=3)


def test_the_copy_writes_nothing_in_the_live_directory_while_a_writer_holds_a_database(
    tmp_path: Path,
) -> None:
    live = write_live(tmp_path)
    writer = sqlite3.connect(live / "plans.db")
    writer.execute("pragma journal_mode=wal")
    writer.execute("create table plans (x)")
    writer.execute("insert into plans values (1)")
    writer.commit()
    listener = socket.socket(socket.AF_UNIX)
    short = Path(f"/tmp/lane-rt3-{os.getpid()}.sock")  # noqa: S108 — a socket path must be short
    listener.bind(str(short))
    (live / "hub.sock").symlink_to(short)
    (live / "elsewhere").symlink_to(tmp_path)
    before = live_snapshot(live)
    try:
        counts = replay_tool.copy_data_dir(live, tmp_path / "copy", retention=timedelta(1))
    finally:
        listener.close()
        short.unlink()
    after = live_snapshot(live)
    writer.close()

    # Every file is left as it was, and no side file is created (§3:2). The one exception
    # is SQLite's own: a reader of a WAL database records its read mark in the shared
    # memory index beside it, as the hub's own readers do, so that a writer does not
    # checkpoint past what it reads. That index holds no data and none of the copy's.
    shared = "plans.db-shm"
    assert after.keys() == before.keys()
    assert {k: v for k, v in after.items() if k != shared} == {
        k: v for k, v in before.items() if k != shared
    }
    assert after[shared][:2] == before[shared][:2]
    assert not (live / "memory.db-wal").exists()
    copied = sqlite3.connect(tmp_path / "copy" / "plans.db")
    assert copied.execute("select x from plans").fetchall() == [(1,)]
    copied.close()
    names = {path.name for path in (tmp_path / "copy").iterdir()}
    assert not names & {"hub.lock", "hub.sock", "elsewhere", "plans.db-wal", "plans.db-shm"}
    assert counts.skipped >= 5


def test_the_copy_goes_into_a_new_directory_outside_the_live_one(tmp_path: Path) -> None:
    live = write_live(tmp_path)
    taken = tmp_path / "taken"
    taken.mkdir()

    with pytest.raises(replay_tool.ReplayError, match="already exists"):
        replay_tool.copy_data_dir(live, taken, retention=timedelta(1))
    with pytest.raises(replay_tool.ReplayError, match="one inside the other"):
        replay_tool.copy_data_dir(live, live / "inner", retention=timedelta(1))

    assert not (live / "inner").exists()
    assert list(taken.iterdir()) == []


def test_a_copy_that_fails_part_way_leaves_nothing(tmp_path: Path) -> None:
    live = write_live(tmp_path)
    (live / "memory.db-wal").write_bytes(b"")  # a side file alone: no consistent read

    with pytest.raises(replay_tool.ReplayError, match="side files"):
        replay_tool.copy_data_dir(live, tmp_path / "copy", retention=timedelta(1))

    assert not (tmp_path / "copy").exists()


def test_replay_refuses_a_directory_without_the_marker_naming_it(tmp_path: Path) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()

    for run in (
        lambda: _replay(plain, Model()),
        lambda: replay_tool.delete_copy(plain),
    ):
        with pytest.raises(replay_tool.ReplayError, match=str(plain)):
            run()


def test_a_copy_older_than_its_retention_is_refused_and_can_be_deleted(tmp_path: Path) -> None:
    copy = make_copy(tmp_path, retention=timedelta(hours=1))

    _replay(copy, Model(), clock=lambda: now() + timedelta(minutes=59), count_only=True)
    with pytest.raises(replay_tool.ReplayError, match="past its retention"):
        _replay(copy, Model(), clock=lambda: now() + timedelta(minutes=61))
    replay_tool.delete_copy(copy)

    assert not copy.exists()


def test_a_run_holds_the_copys_lock_for_its_whole_run_and_refuses_a_held_one(
    tmp_path: Path,
) -> None:
    copy = make_copy(tmp_path)
    contended: list[bool] = []
    model = Model()
    model.during.append(lambda: contended.append(not InstanceLock(copy / "hub.lock").acquire()))

    _replay(copy, model, sources=frozenset({"digesting"}))
    other = InstanceLock(copy / "hub.lock")
    assert other.acquire()
    try:
        with pytest.raises(replay_tool.ReplayError, match="instance lock"):
            _replay(copy, Model())
        with pytest.raises(replay_tool.ReplayError, match="instance lock"):
            replay_tool.delete_copy(copy)
    finally:
        other.release()

    assert contended == [True]


# --- §4-§6: replaying recorded calls -----------------------------------------------------------


def test_the_recorded_instruction_replays_every_model_call_as_recorded(tmp_path: Path) -> None:
    copy = make_copy(tmp_path)
    model = Model()

    status = _replay(copy, model)

    assert status == 0
    # One call for each distinct request: understanding twice, planning and the digest
    # part. The observer's scout, in its own file, is passed over (ADR-0416 §3:1, §5:1).
    assert sorted(model.systems) == sorted(
        [UNDERSTANDING_TOLD, UNDERSTANDING_TOLD, PLANNING_TOLD, DIGEST_TOLD]
    )
    assert {UNDERSTANDING_INPUT, OLD_INPUT, PLANNING_INPUT} <= set(model.users)
    assert ["web_search"] in model.tools
    results = _results(copy)
    assert set(results) == {f"{ACT_A}.replay.jsonl", f"{ACT_B}.replay.jsonl"}
    for line in (one for each in results.values() for one in each):
        assert set(line) == {"activation_id", "source", "kind", "recorded_at", "body"}
        assert (line["source"], line["kind"]) == ("replay", "returned")
        assert line["body"]["candidate"]["origin"] == "recorded"
        assert line["body"]["model"] == "function:answer:"


def test_each_result_names_the_entry_it_replays_and_what_the_original_used(
    tmp_path: Path,
) -> None:
    copy = make_copy(tmp_path)

    _replay(copy, Model())

    by_source = {
        one["body"]["replays"]["source"]: one["body"]
        for one in _results(copy)[f"{ACT_A}.replay.jsonl"]
    }
    planned = by_source["planning"]
    assert planned["replays"] == {
        "file": f"{ACT_A}.jsonl",
        "line": 2,
        "recorded_at": "2026-10-19T09:00:00.030000Z",
        "source": "planning",
    }
    assert planned["prompt"] == "planning"
    assert planned["recorded_prompt"] == {"version": "0123456789ab", "origin": "default"}
    assert planned["candidate"]["instruction"] == PLANNING_TOLD
    assert planned["original_model"] == ORIGINAL_MODEL
    assert planned["original_model_known"] is True
    assert planned["response"]["parts"][0]["content"].startswith("a replayed reply")
    assert planned["response"]["model_name"] == "function:answer:"
    assert "read_as_round" in planned
    understood = by_source["understanding"]
    assert understood["reply"].startswith("a replayed reply")
    assert understood["original_model"] is None
    assert understood["original_model_known"] is False
    # A digest part's entry predates ADR-0334's key: its prompt is the one the package
    # declares under its source's name, and no recorded version is claimed for it.
    assert by_source["digesting"]["prompt"] == "digesting"
    assert by_source["digesting"]["recorded_prompt"] is None
    assert by_source["digesting"]["candidate"]["version"] is None


def test_no_call_is_taken_to_replay_from_a_follow_up_file(tmp_path: Path) -> None:
    """ADR-0337 §8:18: a follow-up file is read for nothing, even a line shaped as a call."""
    copy = make_copy(tmp_path)
    record = copy / "diagnostics"
    before = [(one.file, one.line) for one in replay_tool.read_givens(record)]
    shaped = {
        "activation_id": ACT_A,
        "source": "understanding",
        "kind": "given",
        "recorded_at": "2026-10-19T09:00:00Z",
        "body": {
            "messages": [
                {"role": "system", "content": "Not a call.", "name": None},
                {"role": "user", "content": "Not an input.", "name": None},
            ]
        },
    }
    followed = record / f"{ACT_A}.followup.jsonl"
    followed.write_text(json.dumps(shaped) + "\n", encoding="utf-8")
    followed.chmod(0o600)
    model = Model()

    _replay(copy, model)

    assert [(one.file, one.line) for one in replay_tool.read_givens(record)] == before
    assert "Not a call." not in model.systems
    assert f"{ACT_A}.followup.replay.jsonl" not in _results(copy)


@pytest.mark.usefixtures("flagged")
def test_a_template_is_rendered_under_stated_flags_where_the_entry_records_none(
    tmp_path: Path,
) -> None:
    copy = make_copy(tmp_path)
    candidate = _template(tmp_path)
    model = Model()
    reports: list[str] = []

    _replay(
        copy,
        model,
        reports,
        candidates=(str(candidate), "recorded"),
        flags=(
            "understanding.recalled=true",
            "understanding.stories=false",
            "understanding.person=false",
        ),
    )

    rendered = (
        "Candidate understanding instruction.\nRecalled memories are shown.\nNo stories are shown."
    )
    # The candidates' prompt alone is replayed: both understanding entries, the one written
    # before ADR-0334's key included, each with the candidate and the control.
    assert sorted(model.systems) == sorted(
        [rendered, rendered, UNDERSTANDING_TOLD, UNDERSTANDING_TOLD]
    )
    results = [one["body"] for each in _results(copy).values() for one in each]
    templated = [one for one in results if one["candidate"]["origin"] == "override"]
    assert len(templated) == 2
    for one in templated:
        assert one["flags"] == {"recalled": True, "stories": False, "person": False}
        assert one["flags_from"] == "stated"
        assert one["candidate"]["instruction"] == rendered
        assert (
            one["candidate"]["version"]
            == replay_tool.load_candidate(
                str(candidate), replay_tool.declared_prompts()
            ).template.version
        )
        assert one["prompt"] == "understanding"
    assert any("entries of the candidates' prompts only: understanding" in one for one in reports)


@pytest.mark.usefixtures("flagged")
def test_a_template_is_left_out_where_no_flags_are_recorded_or_stated(tmp_path: Path) -> None:
    copy = make_copy(tmp_path)
    model = Model()
    reports: list[str] = []

    _replay(copy, model, reports, candidates=(str(_template(tmp_path)),))

    assert model.systems == []
    assert "left out: 2 (no flags recorded or stated)" in reports
    assert _results(copy) == {}


@pytest.mark.usefixtures("flagged")
def test_a_template_is_rendered_under_the_flags_the_entry_records(tmp_path: Path) -> None:
    live = write_live(tmp_path)
    record = live / "diagnostics" / f"{ACT_A}.jsonl"
    record.write_text(
        record.read_text().replace(
            '"prompt":{"name":"understanding","version":"0123456789ab","origin":"default"}',
            '"prompt":{"name":"understanding","version":"0123456789ab","origin":"default",'
            '"flags":{"recalled":false,"stories":true,"person":false}}',
        )
    )
    copy = tmp_path / "copy"
    replay_tool.copy_data_dir(live, copy, retention=timedelta(days=1), now=now)
    model = Model()

    _replay(copy, model, candidates=(str(_template(tmp_path)),), activations=frozenset({ACT_A}))

    assert model.systems == ["Candidate understanding instruction."]
    (only,) = _results(copy)[f"{ACT_A}.replay.jsonl"]
    assert only["body"]["flags"] == {"recalled": False, "stories": True, "person": False}
    assert only["body"]["flags_from"] == "recorded"


def test_a_template_is_refused_naming_its_file_and_defect_and_never_its_content(
    tmp_path: Path,
) -> None:
    copy = make_copy(tmp_path)
    broken = _template(tmp_path, "Fine first line.\n$if " + PRIVATE + "\n")
    model = Model()

    with pytest.raises(replay_tool.ReplayError) as refused:
        _replay(copy, model, candidates=(str(broken),))

    assert str(broken) in str(refused.value)
    assert "line 2" in str(refused.value)
    assert PRIVATE not in str(refused.value)
    assert model.systems == []
    with pytest.raises(replay_tool.ReplayError, match="names no prompt"):
        _replay(copy, model, candidates=(str(_template(tmp_path, name="nothing.txt")),))


def test_a_template_where_its_default_ships_is_a_default() -> None:
    shipped = Path(planning.__file__).parent / "planning.txt"

    candidate = replay_tool.load_candidate(str(shipped), replay_tool.declared_prompts())

    assert candidate.origin == "default"
    # ADR-0356 §4:2: planning's template declares no value, so none is supplied.
    assert candidate.values == {}


def test_stated_flags_must_name_declared_flags_and_state_every_one(
    tmp_path: Path, flagged: dict[str, Any]
) -> None:
    declared = flagged

    for stated, defect in (
        (["understanding.recalled=true"], "unstated"),
        (["understanding.nothing=true"], "names no flag"),
        (["understanding.recalled=perhaps", "understanding.stories=no"], "no true or false"),
    ):
        with pytest.raises(replay_tool.ReplayError, match=defect):
            replay_tool.parse_flags(stated, declared)
    assert replay_tool.parse_flags(
        ["understanding.recalled=yes", "understanding.stories=0", "understanding.person=no"],
        declared,
    ) == {"understanding": {"recalled": True, "stories": False, "person": False}}


# --- §8: the bound -------------------------------------------------------------------------------


def test_a_run_past_its_bound_sends_nothing_after_printing_its_count(tmp_path: Path) -> None:
    copy = make_copy(tmp_path)
    model = Model()
    reports: list[str] = []

    status = _replay(copy, model, reports, bound=3)

    assert status == 1
    assert "4 calls to send (bound 3); 0 under stated flags" in reports
    assert "refused: 4 calls exceed the bound of 3" in reports
    assert model.systems == []
    assert _results(copy) == {}


def test_a_count_only_run_sends_nothing(tmp_path: Path) -> None:
    copy = make_copy(tmp_path)
    model = Model()
    reports: list[str] = []

    assert _replay(copy, model, reports, count_only=True) == 0

    assert "4 calls to send (bound 100); 0 under stated flags" in reports
    assert model.systems == []


# --- §4:7, §5:3: failures, and what is printed ----------------------------------------------------


def test_a_call_the_model_fails_is_recorded_as_failed_and_printed_by_class(
    tmp_path: Path,
) -> None:
    copy = make_copy(tmp_path)
    reports: list[str] = []

    _replay(copy, Model(fail=RuntimeError(PRIVATE)), reports, sources=frozenset({"digesting"}))

    (only,) = _results(copy)[f"{ACT_A}.replay.jsonl"]
    assert only["body"]["failure"]["class"] == "ModelError"
    assert "reply" not in only["body"]
    assert "failed: 1 (ModelError)" in reports


@pytest.mark.usefixtures("flagged")
def test_nothing_printed_comes_from_an_entry_or_a_reply(tmp_path: Path) -> None:
    copy = make_copy(tmp_path)
    reports: list[str] = []

    _replay(
        copy,
        Model(),
        reports,
        candidates=(str(_template(tmp_path)), "recorded"),
        flags=(
            "understanding.recalled=true",
            "understanding.stories=true",
            "understanding.person=false",
        ),
    )
    _replay(copy, Model(fail=RuntimeError(PRIVATE)), reports)

    assert reports
    assert not any(PRIVATE in one for one in reports)
    assert not any("Candidate understanding" in one for one in reports)


def test_main_prints_a_refusal_and_exits_one(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()

    status = replay_tool.main(["replay", str(plain), "--model", "anthropic:claude-test"])

    assert status == 1
    assert f"refused: {plain} carries no replay copy's marker" in capsys.readouterr().out


def test_main_copies_and_deletes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    live = write_live(tmp_path)
    copy = tmp_path / "copy"

    assert replay_tool.main(["copy", str(live), str(copy), "--retention-days", "2"]) == 0
    assert replay_tool.read_mark(copy).retention == timedelta(days=2)
    assert replay_tool.main(["delete", str(copy)]) == 0

    out = capsys.readouterr().out
    assert "1 databases, 4 record files, 1 other files" in out
    assert f"deleted {copy}" in out
    assert not copy.exists()


# --- ADR-0416 §3:1, §5:1: no rerun, and no observer call replayed ------------------------


def test_the_rerun_is_gone_and_an_observer_file_replays_nothing(tmp_path: Path) -> None:
    """The observer is removed, and with it the rerun that ran it over a copy; a copy's
    observer file is passed over rather than read as an activation of its own name."""
    assert not hasattr(replay_tool, "rerun")
    assert not hasattr(replay_tool, "CountedProvider")
    assert "observer" not in replay_tool.SOURCES
    copy = make_copy(tmp_path)

    _replay(copy, Model(), candidates=("recorded",))

    assert not [name for name in _results(copy) if ".observer" in name]


# --- §2:2: nothing in the package names it -------------------------------------------------------


def test_nothing_in_the_package_names_the_tool() -> None:
    # A claim about something not happening, so checked over the source, as the seam's own
    # test checks that no stage names it.
    root = Path(ai_assistant.__file__).resolve().parent

    naming = [
        path.relative_to(root)
        for path in sorted(root.rglob("*"))
        if path.is_file()
        and path.suffix in {".py", ".txt", ".toml", ".service", ".sh"}
        and "prompt_replay" in path.read_text(encoding="utf-8", errors="replace")
    ]

    assert naming == []


def test_the_prompt_key_the_package_writes_is_read_for_its_flags(
    tmp_path: Path, flagged: dict[str, Any]
) -> None:
    # ADR-0335 §9:1's key as the package itself builds it, for a prompt with flags and
    # for one that declares none, which records an empty object.
    declared = flagged
    shipped = {
        name: replay_tool.load_candidate(
            str(Path(planning.__file__).parent / f"{name}.txt"), declared
        ).template
        for name in ("understanding", "digesting")
    }
    understood = shipped["understanding"].rendered(
        flags={"recalled": True, "stories": False, "person": False}
    )
    digested = shipped["digesting"].rendered()
    live = write_live(tmp_path)
    record = live / "diagnostics" / f"{ACT_A}.jsonl"
    text = record.read_text()
    text = text.replace(
        '"prompt":{"name":"understanding","version":"0123456789ab","origin":"default"}',
        '"prompt":' + json.dumps(understood.provenance(), separators=(",", ":")),
    )
    text = text.replace(
        '"part":1,"parts":1,',
        '"part":1,"parts":1,"prompt":'
        + json.dumps(digested.provenance(), separators=(",", ":"))
        + ",",
    )
    record.write_text(text)
    copy = tmp_path / "copy"
    replay_tool.copy_data_dir(live, copy, retention=timedelta(days=1), now=now)
    understanding = _template(tmp_path)
    digesting = _template(tmp_path, "A candidate digest instruction.\n", name="digesting.txt")
    model = Model()

    _replay(
        copy,
        model,
        candidates=(str(understanding), str(digesting)),
        activations=frozenset({ACT_A}),
    )

    bodies = {one["body"]["prompt"]: one["body"] for one in _results(copy)[f"{ACT_A}.replay.jsonl"]}
    assert bodies["understanding"]["flags"] == {
        "recalled": True,
        "stories": False,
        "person": False,
    }
    assert bodies["understanding"]["flags_from"] == "recorded"
    assert bodies["understanding"]["candidate"]["instruction"] == (
        "Candidate understanding instruction.\nRecalled memories are shown.\nNo stories are shown."
    )
    assert bodies["understanding"]["recorded_prompt"] == {
        "version": understood.template.version,
        "origin": "default",
    }
    assert bodies["digesting"]["flags"] == {}
    assert bodies["digesting"]["flags_from"] == "recorded"
    assert bodies["digesting"]["candidate"]["instruction"] == "A candidate digest instruction."


def _given(
    source: str,
    line: int,
    prompt: dict[str, Any] | None,
    *,
    activation: str = ACT_A,
    seconds: float = 0,
    **body: Any,
) -> Any:
    held = {
        "messages": [
            {"role": "system", "content": "told", "name": None},
            {"role": "user", "content": "the same request", "name": None},
        ],
        **body,
    }
    if prompt is not None:
        held["prompt"] = prompt
    return replay_tool.Given(
        file=f"{activation}.jsonl",
        activation_id=activation,
        line=line,
        recorded_at=(now() + timedelta(seconds=seconds)).isoformat(),
        source=source,
        body=held,
    )


def _calls(plan: Any) -> dict[tuple[str, tuple[tuple[str, int], ...]], Any]:
    return {
        (call.candidate.origin, tuple((one.activation_id, one.line) for one in call.givens)): call
        for call in plan.calls
    }


def test_no_entry_is_rendered_from_another_entrys_flags(
    tmp_path: Path, flagged: dict[str, Any]
) -> None:
    declared = flagged
    flagged = {
        "name": "understanding",
        "version": "v",
        "origin": "default",
        "flags": {"recalled": False, "stories": True, "person": False},
    }
    unflagged = {"name": "understanding", "version": "v", "origin": "default"}
    givens = [_given("understanding", 0, unflagged), _given("understanding", 1, flagged)]
    template = replay_tool.load_candidate(str(_template(tmp_path)), declared)

    plan = replay_tool.plan_run(givens, [template], declared=declared, stated={})

    ((key, call),) = _calls(plan).items()
    assert key == ("override", ((ACT_A, 1),))
    assert call.flags == {"recalled": False, "stories": True, "person": False}
    assert call.flags_from == "recorded"
    assert plan.left_out == {"no flags recorded or stated": 1}


def _empty_then_text(requests: list[int]) -> Any:
    def answer(messages: list[Any], info: Any) -> Any:
        del messages, info
        requests.append(1)
        return ModelResponse(parts=[TextPart("" if len(requests) == 1 else "a repair")])

    return answer


def test_a_replay_sends_no_repair_after_an_empty_reply(tmp_path: Path) -> None:
    # pydantic-ai's agent asks again of its own accord after an empty reply; a replay sends
    # each call once and no repair (§4:10), so the call is recorded as failed.
    copy = make_copy(tmp_path)
    requests: list[int] = []
    caller = replay_tool.ModelCaller(FunctionModel(_empty_then_text(requests)), timeout=10)
    reports: list[str] = []

    asyncio.run(
        replay_tool.replay(
            replay_tool.ReplayOptions(
                copy=copy, model="fake:model", sources=frozenset({"digesting"})
            ),
            report=reports.append,
            caller=caller,
            now=now,
        )
    )

    assert len(requests) == 1
    (only,) = _results(copy)[f"{ACT_A}.replay.jsonl"]
    assert "reply" not in only["body"]
    assert only["body"]["failure"]["class"] == "ModelError"
    assert "failed: 1 (ModelError)" in reports


# --- ADR-0354 §8:6-§8:7: understanding's structured calls ----------------------------------


def _with_reply_shape(tmp_path: Path, name: str, version: str) -> Path:
    """A copy whose activation A's understanding entry records ``reply_shape`` (§7:1)."""
    live = write_live(tmp_path)
    record = live / "diagnostics" / f"{ACT_A}.jsonl"
    record.write_text(
        record.read_text().replace(
            '"prompt":{"name":"understanding","version":"0123456789ab","origin":"default"}',
            '"prompt":{"name":"understanding","version":"0123456789ab","origin":"default"},'
            f'"reply_shape":{{"name":"{name}","version":"{version}"}}',
        )
    )
    copy = tmp_path / "copy"
    replay_tool.copy_data_dir(live, copy, retention=timedelta(days=1), now=now)
    return copy


def test_a_recorded_call_with_no_reply_shape_replays_as_a_plain_completion_marked_so(
    tmp_path: Path,
) -> None:
    """§8:7: written before the move, so sent as it was made, and marked as sent plain."""
    copy = make_copy(tmp_path)

    _replay(copy, Model(), candidates=("recorded",), sources=frozenset({"understanding"}))

    bodies = [one["body"] for each in _results(copy).values() for one in each]
    assert len(bodies) == 2
    assert all(one["sent_plain"] is True for one in bodies)
    assert all("structured" not in one for one in bodies)


def test_a_recorded_structured_call_replays_with_the_packages_shape_and_marks_its_version(
    tmp_path: Path,
) -> None:
    """§8:7: sent as a structured call with the shape of its recorded name, the result
    marked where the recorded version differs from the package's."""
    copy = _with_reply_shape(tmp_path, "ProposedActivationUnderstanding", "000000000000")
    model = Model(reply=json.dumps({"understanding": "Means what it says."}))

    _replay(
        copy,
        model,
        candidates=("recorded",),
        sources=frozenset({"understanding"}),
        activations=frozenset({ACT_A}),
    )

    (only,) = _results(copy)[f"{ACT_A}.replay.jsonl"]
    body = only["body"]
    assert body["structured"]["shape"] == "ProposedActivationUnderstanding"
    assert body["structured"]["version"] == reply_shape_version(ProposedActivationUnderstanding)
    assert body["structured"]["failure"] is None
    assert (body["recorded_shape_version"], body["shape_version_differs"]) == (
        "000000000000",
        True,
    )
    assert "sent_plain" not in body


def test_a_recorded_shape_the_package_holds_none_of_fails_that_call_naming_the_defect(
    tmp_path: Path,
) -> None:
    copy = _with_reply_shape(tmp_path, "NoSuchShape", "000000000000")
    model = Model()

    _replay(
        copy,
        model,
        candidates=("recorded",),
        sources=frozenset({"understanding"}),
        activations=frozenset({ACT_A}),
    )

    (only,) = _results(copy)[f"{ACT_A}.replay.jsonl"]
    failure = only["body"]["failure"]
    assert "the recorded reply shape is none the package holds" in failure["message"]
    assert model.systems == []


# --- ADR-0354 §9:8: the digest's and the observer's structured calls ------------------------


def _with_shapes(tmp_path: Path, shapes: dict[str, tuple[str, str]]) -> Path:
    """A copy whose given entries record a ``reply_shape``, by source (§7:1).

    ``shapes`` maps a source to the shape's name and version its given entries record.
    """
    live = write_live(tmp_path)
    for path in (live / "diagnostics").glob("*.jsonl"):
        written = []
        for line in path.read_text().splitlines():
            entry = json.loads(line)
            held = shapes.get(entry["source"])
            if held is not None and entry["kind"] == "given":
                entry["body"]["reply_shape"] = {"name": held[0], "version": held[1]}
            written.append(json.dumps(entry, separators=(",", ":")))
        path.write_text("".join(one + "\n" for one in written))
    copy = tmp_path / "copy"
    replay_tool.copy_data_dir(live, copy, retention=timedelta(days=1), now=now)
    return copy


def test_a_digest_call_recorded_before_the_move_replays_plain_marked_so(
    tmp_path: Path,
) -> None:
    """§9:8, §8:7: a recording with no ``reply_shape`` is sent as it was made, and marked."""
    copy = make_copy(tmp_path)

    _replay(copy, Model(), candidates=("recorded",), sources=frozenset({"digesting"}))

    bodies = [one["body"] for each in _results(copy).values() for one in each]
    # The digest part.
    assert len(bodies) == 1
    assert all(one["sent_plain"] is True for one in bodies)
    assert all("structured" not in one for one in bodies)


@pytest.mark.parametrize(
    ("source", "shape"),
    [
        ("digesting", DigestReply),
    ],
)
def test_a_recorded_structured_digest_call_replays_with_its_shape(
    tmp_path: Path, source: str, shape: type[Any]
) -> None:
    """§9:8, §8:7: sent with the package's shape of the recorded name, its version marked."""
    copy = _with_shapes(tmp_path, {source: (shape.__name__, reply_shape_version(shape))})
    model = Model(reply=json.dumps({"evidence": []} if source == "digesting" else {}))

    _replay(copy, model, candidates=("recorded",), sources=frozenset({source}))

    bodies = [one["body"] for each in _results(copy).values() for one in each]
    assert bodies
    for body in bodies:
        assert body["structured"]["shape"] == shape.__name__
        assert body["structured"]["failure"] is None
        assert body["shape_version_differs"] is False
        assert "sent_plain" not in body


def test_every_moved_consumers_shape_is_one_a_recording_can_name() -> None:
    """§8:7, §9:8: each shape a moved stage records is found by its recorded name."""
    for shape in (
        DigestReply,
        MattersPassReply,
        TidyUpReply,
    ):
        assert replay_tool.REPLY_SHAPES_BY_NAME[shape.__name__] is shape


def test_a_suite_case_is_sent_with_the_shape_its_stage_sends() -> None:
    """§8:6, §9:8: a structured stage's shape, and none for planning or a removed prompt."""
    shape = replay_tool.structured_shape

    assert shape("digesting") is DigestReply
    assert shape("understanding") is ProposedActivationUnderstanding
    assert shape("planning") is None
    assert shape("observer_scout") is None


def test_the_suites_reader_and_the_stage_read_one_reply_alike() -> None:
    """§8:6, §12:6: both read by ``core``'s one rule with the proposal as the shape."""
    replies = [
        json.dumps({"understanding": "Fine.", "cites": ["H1"]}),
        "```json\n" + json.dumps({"understanding": "Fenced."}) + "\n```",
        json.dumps({"understanding": "Extra.", "answers": []}),
        "not json",
        "",
    ]
    for reply in replies:
        read = read_reply(ProposedActivationUnderstanding, reply)
        stage = None if isinstance(read, ReplyFailure) else read.model_dump(mode="json")
        assert replay_tool.completion_reply("understanding", reply).reading == stage
