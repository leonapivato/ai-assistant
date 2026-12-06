"""The hub's internal scheduler (ADR-0083 §§7-9).

Four properties carry the ADR and everything here is one of them.

**Completion-scheduled, not rate-scheduled.** A job's next run is armed from its
*completion*, which is what makes it structurally unable to overlap itself — and
the only way to prove that is with a job whose body outlasts its own interval, so
the two schedules give visibly different answers rather than the same one.

**Serial.** A long job delays its siblings and nothing runs concurrently, so there
is never a question of two jobs contending on one store's connection.

**A failing job never takes the process down** — with one exception, and the
exception is the interesting half: the ``RuntimeError`` ``_reject_if_closing``
raises means *stop*, and every other ``RuntimeError`` still means *retry*. A test
that only checked the first would pass for an implementation that swallowed every
bug as a clean exit, so both are asserted.

**Stopping is prompt.** ``aclose`` cancels rather than waits, because the join
happens before phase A's budget starts (ADR-0083 §8), and cancelling is safe only
because a job's underlying work is the engine's tracked, shielded task.

Timings here are short real durations rather than a virtual clock: ``asyncio``
offers no clock to fake, and the margins below are chosen so the property under
test is what fails, not the machine's mood.
"""

from __future__ import annotations

import asyncio
import math
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

import pytest
import structlog

from ai_assistant.app import build_engine
from ai_assistant.core.config import EmbedderKind, Settings, load_settings
from ai_assistant.orchestration.engine import ENGINE_SHUTTING_DOWN, Engine
from ai_assistant.service.scheduler import Job, Scheduler, jobs_for

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping, Sequence
    from pathlib import Path

#: Short enough to keep the suite quick, long enough that a scheduler which
#: re-armed from a job's *start* would land visibly inside a running job.
_TICK = timedelta(milliseconds=40)


def _job(name: str, body: Callable[[], Awaitable[object]], *, every: timedelta = _TICK) -> Job:
    return Job(name=name, interval=every, run=body)


def _events(captured: Sequence[Mapping[str, Any]]) -> list[str]:
    return [str(entry["event"]) for entry in captured]


async def _drive(scheduler: Scheduler, *, until: asyncio.Event) -> None:
    """Start the scheduler, wait for the test's own signal, then stop and join."""
    scheduler.start()
    try:
        await asyncio.wait_for(until.wait(), timeout=5)
    finally:
        await scheduler.aclose()


# --- The job table (§7) ------------------------------------------------------


async def test_the_job_table_is_the_adr_s_enabled_defaults_in_the_adr_s_order(
    tmp_path: Path,
) -> None:
    """§7's table, built over a real engine: two jobs armed by default.

    A real ``Engine`` rather than a stand-in, because the claim being made is about
    *which methods the jobs are bound to* — and a fake with the right attribute
    names would satisfy that assertion while proving nothing about the façade the
    hub actually holds.

    **Two enabled by default**, the purge and the sweep (ADR-0416 §4:1, §4:2). The
    observer and the four other jobs ADR-0416 §3:1 names have no row: they are removed
    while it stands (§5:1).
    """
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        jobs = jobs_for(engine, Settings())

        assert [job.name for job in jobs] == ["retention_purge", "conversation_sweep"]
        assert [job.interval for job in jobs] == [timedelta(hours=1), timedelta(hours=1)]
    finally:
        await engine.aclose()


async def test_no_retired_observation_job_is_scheduled_even_where_the_old_variable_is_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0285 §3:1: the retired observer's job stays retired.

    Through production composition: the hub's own ``load_settings``, ``build_engine``
    and ``jobs_for``, over an environment that still carries the variable a
    pre-change deployment set to arm it — which is the cutover ADR-0285 §5 warns
    about, where a setting naming no field is ignored without an error. Every
    interval is armed beside it, so the table this reads is the widest a deployment
    can build, and the check is over every row's name *and* every row's bound method.
    The table is the purge and the sweep alone, since ADR-0416 §3:1's jobs are removed.

    No row is about observing: ADR-0329 §7:6's observer, which had one, is removed
    while ADR-0416 stands (§3:1, §5:1).
    """
    monkeypatch.setenv("ASSISTANT_OBSERVATION_INTERVAL", "PT6H")
    monkeypatch.setenv("ASSISTANT_EMBEDDER", "hashing")
    monkeypatch.setenv("ASSISTANT_CONSOLIDATION_INTERVAL", "PT6H")
    settings = load_settings()
    engine = build_engine(settings, data_dir=tmp_path)
    try:
        jobs = jobs_for(engine, settings)

        assert [job.name for job in jobs] == ["retention_purge", "conversation_sweep"]
        assert [job for job in jobs if "observ" in job.name] == []
        assert [job for job in jobs if "observ" in getattr(job.run, "__name__", "")] == []
        assert not hasattr(engine, "observe_episodes")
        assert not hasattr(engine, "observe_due")
        assert not hasattr(engine, "observe")
    finally:
        await engine.aclose()


async def test_the_retention_job_is_the_engine_method_the_sweep_guard_permits(
    tmp_path: Path,
) -> None:
    """The job table and ``tests/app``'s static guard have to name the same thing.

    That guard pins ``Engine._purge_expired`` as the only place either Tier 1 store
    may be swept (ADR-0083 §11), and it would pass just as happily over a
    ``_purge_expired`` nobody ever called — which is precisely the state ADR-0078
    §10 item 8 left behind and #493 exists to end. Nothing mechanical connects "the
    only permitted sweeper" to "something actually calls it", so the link is
    asserted here: the armed job **is** the public method that delegates into that
    permitted body, by identity and not by name.
    """
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        jobs = {job.name: job for job in jobs_for(engine, Settings())}

        assert jobs["retention_purge"].run == engine.purge_expired
        # ADR-0076 §5: the scheduler "inherits this method unchanged" — the
        # conversation sweep is `Engine.start()` itself, not a copy of its pair.
        assert jobs["conversation_sweep"].run == engine.start
    finally:
        await engine.aclose()


async def test_a_disabled_job_is_absent_from_the_table_not_present_and_skipped(
    tmp_path: Path,
) -> None:
    """ "Disabled" is ``None`` and it means *not armed* (§7).

    ``hub_ready``'s ``jobs`` field is read by an operator as "these are running", so
    a disabled job that stayed in the table and was skipped each tick would make
    that line a lie.
    """
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    try:
        none_at_all = jobs_for(
            engine,
            Settings(retention_purge_interval=None, conversation_sweep_interval=None),
        )
        assert none_at_all == ()

        without_purge = jobs_for(engine, Settings(retention_purge_interval=None))
        assert [job.name for job in without_purge] == ["conversation_sweep"]
    finally:
        await engine.aclose()


async def test_no_ingestion_job_is_scheduled_even_where_the_old_variables_are_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0294 §1 and §5: no job reads a source to propose what it read into memory.

    Through production composition, on the shape ADR-0285 §3's observation case
    uses: the hub's own ``load_settings``, ``build_engine`` and ``jobs_for``, over
    an environment that still carries the two variables a pre-change deployment set
    to arm ingestion. ``Settings`` ignores a variable that names no field, so the
    hub starts without an error and arms nothing from them — which is the cutover
    ADR-0294 §5 names. The calendar is configured and every interval a deployment
    sets is set, so the table read here is the widest a deployment can build; the
    check is over every row's name *and* every row's bound method. The email variables
    name no field either, since email left the grantable sources (ADR-0320 §3).
    """
    _write_one_event_calendar(tmp_path / "calendar.ics")
    monkeypatch.setenv("ASSISTANT_CALENDAR_READER_INTERVAL", "PT6H")
    monkeypatch.setenv("ASSISTANT_EMAIL_READER_INTERVAL", "PT6H")
    monkeypatch.setenv("ASSISTANT_EMBEDDER", "hashing")
    monkeypatch.setenv("ASSISTANT_CALENDAR_READER_PATH", str(tmp_path / "calendar.ics"))
    monkeypatch.setenv("ASSISTANT_EMAIL_SOURCE_PATH", str(tmp_path / "mail.mbox"))
    monkeypatch.setenv("ASSISTANT_CALENDAR_UPCOMING_INTERVAL", "PT5M")
    monkeypatch.setenv("ASSISTANT_CONSOLIDATION_INTERVAL", "PT6H")
    settings = load_settings()
    engine = build_engine(settings, data_dir=tmp_path)
    try:
        jobs = jobs_for(engine, settings)

        assert [job.name for job in jobs] == ["retention_purge", "conversation_sweep"]
        assert not any("reader" in job.name for job in jobs)
        assert not any("ingest" in getattr(job.run, "__name__", "") for job in jobs)
        assert not hasattr(engine, "ingest_calendar")
        assert not hasattr(engine, "ingest_email")
        assert not hasattr(settings, "calendar_reader_interval")
        assert not hasattr(settings, "email_reader_interval")
    finally:
        await engine.aclose()


def _write_one_event_calendar(path: Path, *, starts_in: timedelta = timedelta(hours=1)) -> None:
    """Put one event ``starts_in`` from now at ``path`` — a source a granted job can read.

    Duplicated from ``tests/app/test_composition.py`` rather than shared, and
    deliberately: a test of the *scheduler* should not reach into the composition
    root's test module for its fixture, and the two subjects happen to need the
    same three lines of iCalendar rather than sharing a concern.

    **Anchored on the real clock, which is a known dependency rather than an
    oversight (#658).** ``CalendarReader``'s window is clock-relative by definition
    (ADR-0093 §5) and the composition root deliberately injects no clock into it —
    nothing at that layer has a second clock to hand it, and inventing one would be
    the second time source ADR-0093 §7b refuses. So an hour's lead inside the
    seven-day default window (§7a) is a margin and not a guarantee, and only a
    suspension longer than that between writing the file and the tick can breach
    it. The eventual fix is a clock seam in ``build_engine``, which is a design
    change owing its own decision; #658 names this site among those that move with
    it.
    """
    begins = datetime.now(UTC) + starts_in
    ends = begins + timedelta(minutes=30)
    stamp = "%Y%m%dT%H%M%SZ"
    path.write_bytes(
        (
            "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//ai-assistant tests//EN\r\n"
            "BEGIN:VEVENT\r\nUID:e1\r\nDTSTAMP:20260101T000000Z\r\n"
            f"DTSTART:{begins.strftime(stamp)}\r\nDTEND:{ends.strftime(stamp)}\r\n"
            "SUMMARY:Dentist\r\nEND:VEVENT\r\nEND:VCALENDAR\r\n"
        ).encode()
    )


@pytest.mark.parametrize("bad", [timedelta(0), timedelta(seconds=-1)])
def test_a_job_refuses_a_non_positive_interval(bad: timedelta) -> None:
    """The guard restated where the invariant is used, not only at load (§7).

    On a completion-scheduled loop a zero interval makes a job due again the instant
    it finishes, which turns a retention purge into a hot loop against SQLite. A
    ``Scheduler`` built in a test, or from a future table that reads no setting,
    must not be able to arm one.
    """
    with pytest.raises(ValueError, match="strictly positive interval"):
        _job("bad", _nothing, every=bad)


def test_an_interval_that_is_not_exactly_a_timedelta_is_refused() -> None:
    """A positivity check alone cannot make ADR-0083 §7's "finite" true.

    ``timedelta`` is subclassable, and a subclass whose ``total_seconds()`` returns
    ``nan`` clears every comparison a positivity guard can make — ``nan <= 0`` is
    ``False``. It then poisons the due instant it is added to, so ``due > now`` and
    ``delay > 0`` are both ``False`` and the loop spins without ever sleeping: the
    SQLite hot loop §7 refuses zero intervals to prevent, arrived at by a route no
    zero-check covers.

    A *native* ``timedelta`` cannot hold a non-finite value, so the exact-type
    requirement is what makes "finite" true — the same argument, in the same words,
    that ``core.config``'s ``_only_a_duration`` already makes with
    ``type(value) is timedelta``.

    The lie is asserted as well as the refusal, so this stays a test about a
    *bypass* rather than about a type annotation.
    """

    class _Lying(timedelta):
        def total_seconds(self) -> float:
            return math.nan

    lying = _Lying(hours=1)
    assert math.isnan(lying.total_seconds())
    assert not lying.total_seconds() <= 0  # what a positivity-only guard would see

    with pytest.raises(TypeError, match="exactly a timedelta"):
        _job("spinner", _nothing, every=lying)


def test_two_jobs_may_not_share_a_name() -> None:
    """A name is the table's **key**, so a duplicate is a job that never runs.

    Due instants are held per name. With two jobs called ``purge``, the first
    re-arms the shared entry before the loop reaches the second, so the second is
    skipped at every tick — forever — while ``hub_ready`` lists it and nothing logs
    its absence. §7 says the loop "runs every due job", and *silently never ran* is
    the single worst failure available to a maintenance job: ADR-0078 §1's exposure
    cap would go unkept by a hub reporting itself healthy.

    Refused at construction rather than survived at runtime, because the loop
    cannot report a job it does not know it is missing.
    """
    with pytest.raises(ValueError, match=r"job names must be unique.*'purge'"):
        Scheduler([_job("purge", _nothing), _job("sweep", _nothing), _job("purge", _nothing)])


async def _nothing() -> None:
    return None


# --- The loop (§7, §9) -------------------------------------------------------


async def test_every_job_runs_on_the_first_tick_in_the_table_s_order() -> None:
    """Jobs are due at start, and the fixed order is the table's.

    Due at start rather than one interval out, deliberately: a hub restarted more
    often than its longest interval would otherwise never sweep at all, and the
    retention purge is exactly the job whose absence ADR-0078 §1's exposure cap is
    measured by (#493).
    """
    ran: list[str] = []
    both = asyncio.Event()

    async def record(name: str) -> None:
        ran.append(name)
        if len(ran) >= 2:
            both.set()

    scheduler = Scheduler(
        [
            _job("first", lambda: record("first"), every=timedelta(hours=1)),
            _job("second", lambda: record("second"), every=timedelta(hours=1)),
        ]
    )
    await _drive(scheduler, until=both)

    assert ran == ["first", "second"]


async def test_a_job_is_re_armed_from_its_completion_not_from_its_start() -> None:
    """§7's fixed delay, proven with a job that outlasts its own interval.

    "A fixed-rate schedule would let a long walk be re-entered by the next tick; a
    fixed delay after completion cannot." The body sleeps for **four** intervals, so
    under fixed-rate scheduling the job would be due the instant it returned and the
    gap between one completion and the next start would be ~0. Under fixed delay it
    is a whole interval. Asserting the *gap* rather than the period is what makes
    the two answers different rather than merely differently rounded.
    """
    loop = asyncio.get_running_loop()
    starts: list[float] = []
    ends: list[float] = []
    twice = asyncio.Event()

    async def slow() -> None:
        starts.append(loop.time())
        await asyncio.sleep(_TICK.total_seconds() * 4)
        ends.append(loop.time())
        if len(starts) >= 2:
            twice.set()

    await _drive(Scheduler([_job("slow", slow)]), until=twice)

    assert len(starts) == 2
    gap = starts[1] - ends[0]
    # A fixed-*rate* loop yields a gap of ~0 here, because the job is already
    # overdue by three intervals when it finishes. 0.75 of an interval leaves room
    # for scheduling jitter without admitting that answer.
    assert gap >= _TICK.total_seconds() * 0.75, f"re-armed from the start, not the end: {gap}s"


async def test_jobs_never_overlap_each_other() -> None:
    """Serial, in §7's words: "one at a time".

    Each body brackets a suspension point, so a concurrent loop would interleave the
    markers. Serialising is what "removes any question of two jobs contending on one
    store's connection", and it is also why starvation is accepted rather than
    engineered away — a property only worth accepting if it is actually there.
    """
    marks: list[str] = []
    enough = asyncio.Event()

    def body(name: str) -> Callable[[], Awaitable[None]]:
        async def run() -> None:
            marks.append(f"{name}-in")
            await asyncio.sleep(_TICK.total_seconds() / 2)
            marks.append(f"{name}-out")
            if len(marks) >= 8:
                enough.set()

        return run

    await _drive(
        Scheduler([_job("a", body("a")), _job("b", body("b"))]),
        until=enough,
    )

    pairs = [marks[i : i + 2] for i in range(0, len(marks) - 1, 2)]
    assert all(pair[0].endswith("-in") and pair[1].endswith("-out") for pair in pairs), marks
    assert all(pair[0][0] == pair[1][0] for pair in pairs), marks


async def test_a_failing_job_is_logged_with_its_class_and_retried() -> None:
    """§7: "A failing job never takes the process down."

    Logged with its class (ADR-0004 §5) and retried at its next due instant. Nothing
    in the job list is load-bearing for correctness, so escalating a sweep failure to
    a process exit would trade a harmless backlog for an outage — and a sibling job
    must keep running too, or one broken sweep would silently stop the rest.
    """
    attempts = 0
    sibling = 0
    twice = asyncio.Event()

    async def always_fails() -> None:
        nonlocal attempts
        attempts += 1
        if attempts >= 2:
            twice.set()
        msg = "the store is on fire"
        raise ZeroDivisionError(msg)

    async def healthy() -> None:
        nonlocal sibling
        sibling += 1

    with structlog.testing.capture_logs() as captured:
        await _drive(
            Scheduler([_job("broken", always_fails), _job("healthy", healthy)]),
            until=twice,
        )

    assert attempts >= 2, "the job was not retried after failing"
    assert sibling >= 1, "a failing job stopped its sibling"
    failures = [entry for entry in captured if entry["event"] == "hub_scheduler_job_failed"]
    assert failures, _events(captured)
    assert failures[0]["job"] == "broken"
    assert failures[0]["error_class"] == "ZeroDivisionError"
    assert failures[0]["cause"] == "the store is on fire"


async def test_a_job_s_result_is_never_logged() -> None:
    """ADR-0004 §5: the operational log carries no Tier 0/1 content.

    The scheduler is generic over jobs and cannot know which results are safe to
    render — a result naming beliefs is Tier 1 content — so it renders none of them. A
    completion line says the job's name and how long it took, and nothing else.
    """
    done = asyncio.Event()

    async def returns_something_sensitive() -> str:
        done.set()
        return "the user's mother is called Marion"

    with structlog.testing.capture_logs() as captured:
        await _drive(Scheduler([_job("leaky", returns_something_sensitive)]), until=done)

    completed = [entry for entry in captured if entry["event"] == "hub_scheduler_job_completed"]
    assert completed, _events(captured)
    assert set(completed[0]) >= {"job", "elapsed_seconds"}
    assert not any("Marion" in str(value) for entry in captured for value in entry.values())


# --- Stopping (§8) -----------------------------------------------------------


async def test_the_engine_s_shutting_down_error_stops_the_loop() -> None:
    """§8's belt and braces: that ``RuntimeError`` means stop, not retry.

    It closes the window between ``Engine.aclose()`` setting ``_closing`` and this
    loop being joined. A scheduler that logged it and retried would spend that
    window failing once per tick against an engine that will never accept work
    again.

    The loop must end **on its own** — nothing cancels it here — and the job later
    in the table must not run in the same pass, because the engine that refused the
    first will refuse it too.
    """
    later = 0

    async def refuses() -> None:
        raise RuntimeError(ENGINE_SHUTTING_DOWN)

    async def after() -> None:
        nonlocal later
        later += 1

    scheduler = Scheduler([_job("refused", refuses), _job("after", after)])
    with structlog.testing.capture_logs() as captured:
        scheduler.start()
        await asyncio.sleep(_TICK.total_seconds() * 3)
        # Ended on its own: nobody cancelled it, and it is not still sleeping
        # towards the next tick.
        assert scheduler._task is not None
        assert scheduler._task.done()
        assert not scheduler._task.cancelled()
        await scheduler.aclose()

    assert later == 0, "the loop kept going after the engine refused work"
    assert "hub_scheduler_stopping" in _events(captured)
    assert "hub_scheduler_job_failed" not in _events(captured)


async def test_any_other_runtime_error_is_a_failure_and_not_a_stop() -> None:
    """The discriminating half: only *that* message stops the loop.

    Treating every ``RuntimeError`` as a shutdown would turn a real bug — a loop
    already running, a re-entered store — into a silent clean exit, which is the
    failure mode a resident process can least afford. The message is matched against
    the engine's own constant, so the two sides cannot drift.
    """
    attempts = 0
    twice = asyncio.Event()

    async def buggy() -> None:
        nonlocal attempts
        attempts += 1
        if attempts >= 2:
            twice.set()
        msg = "Event loop is closed"
        raise RuntimeError(msg)

    with structlog.testing.capture_logs() as captured:
        await _drive(Scheduler([_job("buggy", buggy)]), until=twice)

    assert attempts >= 2, "an unrelated RuntimeError stopped the loop"
    assert "hub_scheduler_stopping" not in _events(captured)
    failed = [entry for entry in captured if entry["event"] == "hub_scheduler_job_failed"]
    assert failed, _events(captured)
    assert failed[0]["error_class"] == "RuntimeError"


async def test_aclose_joins_promptly_even_while_a_job_is_running() -> None:
    """The join precedes phase A's budget, so it cannot wait for a long job (§8).

    Cancelling is safe precisely because a job is a public engine call:
    ``Engine._tracked`` runs the underlying work as a shielded task the engine
    holds, so cancelling this loop abandons only the *await* and the drain that
    follows still waits for the work (ADR-0042 §2, ADR-0054). This asserts the
    promptness half — that ``aclose`` does not sit through a job that would outlast
    any sensible stop timeout.
    """
    entered = asyncio.Event()
    finished = False

    async def forever() -> None:
        nonlocal finished
        entered.set()
        await asyncio.sleep(30)
        finished = True

    scheduler = Scheduler([_job("forever", forever)])
    scheduler.start()
    await asyncio.wait_for(entered.wait(), timeout=5)

    await asyncio.wait_for(scheduler.aclose(), timeout=1)

    assert not finished
    assert not scheduler.running


async def test_aclose_is_idempotent_and_safe_before_a_start() -> None:
    """Shutdown runs it unconditionally from a ``finally``, so both must be no-ops."""
    scheduler = Scheduler([_job("unused", _nothing)])
    await scheduler.aclose()  # never started
    scheduler.start()
    await scheduler.aclose()
    await scheduler.aclose()  # twice


async def test_starting_twice_is_refused() -> None:
    """Two loops over one engine would run every job twice.

    Which is exactly the self-overlap §7's completion-scheduling exists to make
    impossible, arrived at from the other direction.
    """
    scheduler = Scheduler([_job("once", _nothing)])
    scheduler.start()
    try:
        with pytest.raises(RuntimeError, match="already running"):
            scheduler.start()
    finally:
        await scheduler.aclose()


async def test_an_empty_table_starts_and_stops_without_spinning() -> None:
    """A deployment that disabled every job asked for a scheduler that does nothing.

    It must not become a loop with no sleep in it, which is what a table-driven
    ``min()`` over an empty set would be if the emptiness were not handled.
    """
    scheduler = Scheduler([])
    scheduler.start()
    await asyncio.sleep(0)
    assert scheduler.job_names == ()
    await asyncio.wait_for(scheduler.aclose(), timeout=1)


async def test_a_loop_that_fails_outright_is_logged_rather_than_raised() -> None:
    """Shutdown must not be derailed by the thing it is shutting down.

    Jobs cannot reach here — ``_run_job`` absorbs them — so a loop that ends with an
    exception is a fault in the loop itself, and it is worth seeing rather than
    worth raising into a ``finally`` that still has an engine to close.
    """

    class _Exploding(Scheduler):
        async def _run(self) -> None:
            msg = "the loop itself broke"
            raise ValueError(msg)

    scheduler = _Exploding([_job("unused", _nothing)])
    with structlog.testing.capture_logs() as captured:
        scheduler.start()
        await asyncio.sleep(0)
        await scheduler.aclose()

    failure = [entry for entry in captured if entry["event"] == "hub_scheduler_loop_failed"]
    assert failure, _events(captured)
    assert failure[0]["error_class"] == "ValueError"


async def test_a_job_calling_a_closing_engine_gets_the_shared_message(tmp_path: Path) -> None:
    """The constant the scheduler matches is the one the engine actually raises.

    Two spellings of one message is a seam that fails silently: the scheduler would
    log a shutdown as a job failure and retry against an engine that will never
    accept work again. Asserted end to end against the real façade rather than
    against the constant, because comparing the constant to itself proves nothing.
    """
    engine = build_engine(Settings(embedder=EmbedderKind.HASHING), data_dir=tmp_path)
    await engine.aclose()

    with pytest.raises(RuntimeError) as raised:
        await engine.purge_expired()

    assert str(raised.value) == ENGINE_SHUTTING_DOWN
    assert isinstance(engine, Engine)


async def test_the_observer_has_no_row_and_its_old_interval_arms_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0416 §3:1, §5:1: removed, not disabled: no row, and no setting arms one.

    The live hub's configuration names ``observer_interval``; ``Settings`` ignores a
    name it does not know (ADR-0416 §10), so it loads and arms nothing.
    """
    monkeypatch.setenv("ASSISTANT_OBSERVER_INTERVAL", "PT15M")
    monkeypatch.setenv("ASSISTANT_EMBEDDER", "hashing")
    settings = load_settings()
    assert "observer_interval" not in Settings.model_fields
    engine = build_engine(settings, data_dir=tmp_path)
    try:
        jobs = jobs_for(engine, settings)
        assert "observer" not in {job.name for job in jobs}
        assert not hasattr(engine, "observe_episodes")
    finally:
        await engine.aclose()


async def test_the_four_other_jobs_have_no_row_and_their_old_settings_arm_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """ADR-0416 §3:1, §5:1: the notification reconsideration, the upcoming-event producer,
    the scheduled story tidy-up and the matters pass are removed, not disabled.

    Through production composition, over an environment carrying every setting that
    armed one of them: the live hub's configuration names
    ``ASSISTANT_CONSOLIDATION_INTERVAL``, which armed the last two. The configuration
    loads, the hub builds, and the table is the purge and the sweep alone, with no
    engine body for a row to bind (§5:1: "no setting arms it").
    """
    _write_one_event_calendar(tmp_path / "calendar.ics")
    monkeypatch.setenv("ASSISTANT_EMBEDDER", "hashing")
    monkeypatch.setenv("ASSISTANT_CONSOLIDATION_INTERVAL", "PT6H")
    monkeypatch.setenv("ASSISTANT_NOTIFICATION_RECONSIDER_INTERVAL", "PT5M")
    monkeypatch.setenv("ASSISTANT_CALENDAR_READER_PATH", str(tmp_path / "calendar.ics"))
    monkeypatch.setenv("ASSISTANT_CALENDAR_UPCOMING_INTERVAL", "PT5M")
    monkeypatch.setenv("ASSISTANT_CALENDAR_UPCOMING_LEAD", "PT1M")
    settings = load_settings()
    assert "calendar_upcoming_interval" not in Settings.model_fields
    assert "calendar_upcoming_lead" not in Settings.model_fields
    engine = build_engine(settings, data_dir=tmp_path)
    try:
        jobs = jobs_for(engine, settings)
        assert [job.name for job in jobs] == ["retention_purge", "conversation_sweep"]
        for removed in (
            "reconsider_notifications",
            "notice_upcoming_events",
            "tidy_stories",
            "decide_story_flags",
        ):
            assert not hasattr(engine, removed), removed
    finally:
        await engine.aclose()
