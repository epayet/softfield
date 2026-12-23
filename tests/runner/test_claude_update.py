"""F407 D1–D3: the runner updates Claude Code once a day, quietly. No test runs the real
command: ``conftest.py`` blocks it, and ``_Command`` stands for it here."""

import sqlite3
from dataclasses import replace
from datetime import UTC, datetime, timedelta

import pytest

from runner import claude_update, loop, metrics, procs, session
from tests.runner.test_loop import _config, _rows

UP_TO_DATE = "Claude Code is up to date (2.1.355)"
UPDATED = "Successfully updated from 2.1.355 to version 2.1.356"
TEXT = (
    "Claude Code hasn't been able to update itself for three days. The last error: no network here"
)


class _Command:
    """`claude update` as the runner runs it: each call kept, and how it ends."""

    def __init__(self, monkeypatch) -> None:
        self.calls: list[tuple[list[str], float, dict[str, str]]] = []
        self.told: list[tuple[str, str]] = []
        self.works(UP_TO_DATE)
        monkeypatch.setattr(claude_update, "run_bounded", self._run)
        monkeypatch.setattr(
            session, "_notify", lambda s, words, path: self.told.append((words, path))
        )

    def works(self, line: str) -> None:
        self.result: tuple[int | None, str, str] = (0, f"Current version: 2.1.355\n{line}\n\n", "")

    def fails(self, code: int | None = 1, err: str = "no network here") -> None:
        self.result = (code, "Checking for updates\n", f"{err}\n" if err else "")

    def _run(self, args, cwd, timeout, env=None):
        self.calls.append((args, timeout, dict(env)))
        return self.result


@pytest.fixture
def command(monkeypatch) -> _Command:
    return _Command(monkeypatch)


def _session(repo, **changes) -> session.Session:
    s = session.open_session(replace(_config(repo), **changes))
    assert s.db is not None
    return s


def _items(repo) -> list[dict[str, object]]:
    return [i for i in _rows(repo, "owner_items") if i["kind"] == claude_update.KIND]


def _days(s, clock, count: int) -> None:
    """A pick on each of the next ``count`` days, today's first."""
    for n in range(count):
        if n:
            clock[0] += timedelta(days=1)
        claude_update.check_update(s)


def test_the_first_pick_of_a_utc_day_runs_the_update_and_no_later_one_does(
    repo, fake_clock, command, monkeypatch
):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "not-for-claude")
    s = _session(repo)
    claude_update.check_update(s)
    claude_update.check_update(s)
    other = _session(repo, name="other")  # another project on the same database
    claude_update.check_update(other)

    [(args, timeout, env)] = command.calls
    assert (args, timeout) == (["claude", "update"], 300)  # no channel: the owner's is followed
    assert "ANTHROPIC_API_KEY" not in env and env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"

    fake_clock[0] += timedelta(days=1)
    claude_update.check_update(other)
    claude_update.check_update(s)
    assert len(command.calls) == 2


def test_the_day_is_utcs_not_the_machines(repo, fake_clock, command, paris):
    s = _session(repo)
    fake_clock[0] = datetime(2026, 10, 1, 21, 30, tzinfo=UTC)  # 23:30 in Paris
    claude_update.check_update(s)
    fake_clock[0] = datetime(2026, 10, 1, 22, 30, tzinfo=UTC)  # the 2nd in Paris, not in UTC
    claude_update.check_update(s)
    assert len(command.calls) == 1
    fake_clock[0] = datetime(2026, 10, 2, 0, 0, tzinfo=UTC)
    claude_update.check_update(s)
    assert len(command.calls) == 2


@pytest.mark.parametrize("line", [UP_TO_DATE, UPDATED])
def test_an_update_that_works_is_one_console_line_and_nothing_else(
    repo, fake_clock, command, capsys, line
):
    command.works(line)
    s = _session(repo)
    capsys.readouterr()
    claude_update.check_update(s)

    [said] = capsys.readouterr().out.splitlines()
    assert said.endswith(f"[runner] Claude Code update: {line}")
    assert _rows(repo, "owner_items") == [] and command.told == [] and s.report.notes == []


@pytest.mark.parametrize(
    ("code", "err", "why"),
    [
        (1, "no network here", "no network here"),
        (None, "", "it took over 5 minutes"),
        (3, "", "Checking for updates"),
    ],
)
def test_a_failure_is_a_console_line_and_opens_nothing_the_first_day(
    repo, fake_clock, command, capsys, code, err, why
):
    command.fails(code, err)
    s = _session(repo)
    capsys.readouterr()
    claude_update.check_update(s)

    [said] = capsys.readouterr().out.splitlines()
    assert said.endswith(f"[runner] Claude Code couldn't update itself: {why}")
    assert _items(repo) == [] and command.told == [] and s.report.notes == []


def test_with_no_claude_command_the_pick_goes_on(repo, fake_clock, monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(claude_update, "run_bounded", procs.run_bounded)  # the real runner of it
    s = session.open_session(_config(repo))
    monkeypatch.setenv("PATH", str(tmp_path / "nothing-here"))  # which finds no `claude`
    capsys.readouterr()
    claude_update.check_update(s)

    said = capsys.readouterr().out
    assert "couldn't update itself" in said and "claude" in said


@pytest.mark.parametrize("broken", [OSError("no room"), sqlite3.OperationalError("locked")])
def test_an_error_on_the_way_is_a_console_line_and_the_pick_goes_on(
    repo, fake_clock, command, monkeypatch, capsys, broken
):
    def fail(*a, **k):
        raise broken

    s = _session(repo)
    if isinstance(broken, OSError):
        monkeypatch.setattr(claude_update, "run_bounded", fail)
    else:
        monkeypatch.setattr(metrics, "once", fail)
    capsys.readouterr()
    claude_update.check_update(s)
    assert str(broken) in capsys.readouterr().out


def test_three_days_with_none_that_worked_open_one_item_told_once(repo, fake_clock, command):
    command.fails()
    s = _session(repo)
    _days(s, fake_clock, 2)
    assert _items(repo) == []

    fake_clock[0] += timedelta(days=1)
    claude_update.check_update(s)
    [item] = _items(repo)
    assert (item["subject"], item["command"], item["resolved"]) == ("claude", "", None)
    assert item["text"] == TEXT
    assert command.told == [("Something needs you", "/")]

    other = _session(repo, name="other")
    fake_clock[0] += timedelta(days=1)
    claude_update.check_update(other)
    assert len(_items(repo)) == 1 and len(command.told) == 1


def test_a_long_error_is_cut_in_the_item(repo, fake_clock, command):
    command.fails(err="x" * 500)
    _days(_session(repo), fake_clock, 3)
    [item] = _items(repo)
    assert str(item["text"]).endswith(": " + "x" * 200 + "…")


def test_a_failure_within_three_days_of_one_that_worked_opens_nothing(repo, fake_clock, command):
    s = _session(repo)
    claude_update.check_update(s)  # worked
    command.fails()
    fake_clock[0] += timedelta(days=1)
    _days(s, fake_clock, 2)  # the day after, and the next
    assert _items(repo) == [] and command.told == []

    fake_clock[0] += timedelta(days=1)  # the third day without one that worked
    claude_update.check_update(s)
    assert len(_items(repo)) == 1 and len(command.told) == 1


def test_days_the_runner_was_off_are_no_failures(repo, fake_clock, command):
    s = _session(repo)
    claude_update.check_update(s)  # worked, then the runner is off for ten days
    command.fails()
    fake_clock[0] += timedelta(days=10)
    _days(s, fake_clock, 2)
    assert _items(repo) == [] and command.told == []

    fake_clock[0] += timedelta(days=1)  # the third try that failed
    claude_update.check_update(s)
    assert len(_items(repo)) == 1 and len(command.told) == 1


def test_one_that_works_clears_the_item_whichever_project_opened_it(repo, fake_clock, command):
    command.fails()
    first = _session(repo)
    _days(first, fake_clock, 3)
    command.works(UPDATED)
    fake_clock[0] += timedelta(days=1)
    claude_update.check_update(_session(repo, name="other"))

    [item] = _items(repo)
    assert item["project_id"] == first.project_id and item["resolved"] is not None


def test_turned_off_the_command_never_runs(repo, fake_clock, command):
    s = _session(repo, claude_update=False)
    _days(s, fake_clock, 3)
    assert command.calls == [] and _items(repo) == []


def test_turned_off_the_open_item_goes(repo, fake_clock, command):
    """No update will run again to clear it."""
    command.fails()
    _days(_session(repo), fake_clock, 3)
    claude_update.check_update(_session(repo, claude_update=False))
    [item] = _items(repo)
    assert item["resolved"] is not None and len(command.calls) == 3


def test_the_queue_asks_at_its_pick_and_goes_on_past_a_failure(
    repo, fake_clock, command, monkeypatch
):
    monkeypatch.setattr(loop, "check_update", claude_update.check_update)  # conftest's stand-in
    command.fails()
    s = _session(repo)
    assert loop.work_queue(s, wait=False) is False
    assert loop.work_queue(s, wait=False) is False
    assert len(command.calls) == 1


def test_the_idle_line_names_the_item_in_words(repo, fake_clock, command):
    command.fails()
    s = _session(repo)
    _days(s, fake_clock, 3)
    assert "1 failing Claude Code update" in loop._idle_line(s, [], set(), {})
