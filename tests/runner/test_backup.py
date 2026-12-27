"""F20 D1: the metrics database's daily copy into a Dropbox folder."""

import os
import sqlite3
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path

import pytest

from runner import backup, loop, runs, session
from runner.config import Backup, Config, ConfigError, load_config
from runner.report import TaskRecord
from tests.runner.conftest import THURSDAY, git, write_task
from tests.runner.test_config import MINIMAL_TOML, REPO

# `_config` reads this repo's project.toml over the machine file (ADR 30 item 3)
pytestmark = pytest.mark.usefixtures("machine")


def _name(at: datetime) -> str:
    return f"factory-metrics-{at.astimezone():%Y%m%d-%H%M}.sqlite"


def _source(path: Path) -> Path:
    """A database in WAL mode, as the live one is, with a few rows."""
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("CREATE TABLE threads (id INTEGER PRIMARY KEY, text TEXT)")
    conn.executemany("INSERT INTO threads (text) VALUES (?)", [("coucou",), ("Mum",)])
    conn.commit()
    conn.close()
    return path


def _dump(path: Path) -> list[tuple[object, ...]]:
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    try:
        names = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        query = 'SELECT * FROM "{}"'  # the database's own table names
        return [(name, *row) for name in names for row in conn.execute(query.format(name))]
    finally:
        conn.close()


def _backups(tmp_path: Path, keep: int = 14, every_hours: float = 24) -> backup.Backups:
    db = _source(tmp_path / "live.sqlite")
    return backup.Backups(db, Backup(tmp_path / "Dropbox" / "backups", keep, every_hours))


# --- the copy, when it is due, and the pruning ---------------------------------------------


def test_with_no_copy_one_is_written_with_the_same_tables_and_rows(tmp_path):
    backups = _backups(tmp_path)
    path = backups.check(THURSDAY)
    assert path is not None
    assert path == tmp_path / "Dropbox" / "backups" / _name(THURSDAY)
    # only the finished copy: no temporary file, no -wal or -shm, live or the copy's own
    assert [p.name for p in path.parent.iterdir()] == [path.name]
    assert _dump(path) == _dump(tmp_path / "live.sqlite") != []
    conn = sqlite3.connect(path)
    assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    conn.close()


def test_a_copy_carries_nothing_the_live_database_let_go(tmp_path):
    """ADR 49 item 3: a file's bytes emptied at the pick are in no later copy."""
    backups = _backups(tmp_path)
    sent = b"the owner's picture " * 5000
    conn = sqlite3.connect(backups.db)
    conn.execute("PRAGMA secure_delete = OFF")  # some builds of SQLite turn it on
    conn.execute("CREATE TABLE files (bytes BLOB)")
    conn.execute("INSERT INTO files VALUES (?)", (sent,))
    conn.commit()
    conn.execute("UPDATE files SET bytes = NULL")
    conn.commit()
    conn.close()
    assert sent[:20] in backups.db.read_bytes()  # still in the live one's free pages
    path = backups.check(THURSDAY)
    assert path is not None and sent[:20] not in path.read_bytes()
    assert path.stat().st_size < len(sent)


def test_a_copy_newer_than_every_hours_means_none_then_one_once_older(tmp_path):
    backups = _backups(tmp_path)
    first = backups.check(THURSDAY)
    assert backups.check(THURSDAY + timedelta(hours=23, minutes=59)) is None
    later = THURSDAY + timedelta(hours=24)
    second = backups.check(later)
    assert second is not None and second != first
    assert sorted(p.name for p in second.parent.iterdir()) == [_name(THURSDAY), _name(later)]


def test_a_copy_already_in_the_folder_counts(tmp_path):
    backups = _backups(tmp_path)
    folder = tmp_path / "Dropbox" / "backups"
    folder.mkdir(parents=True)
    (folder / _name(THURSDAY - timedelta(hours=2))).write_bytes(b"")
    assert backups.check(THURSDAY) is None
    assert backups.check(THURSDAY + timedelta(hours=23)) is not None


def test_past_keep_the_oldest_copies_go_and_nothing_else_in_the_folder(tmp_path):
    backups = _backups(tmp_path, keep=2)
    folder = tmp_path / "Dropbox" / "backups"
    folder.mkdir(parents=True)
    old = [_name(THURSDAY - timedelta(days=d)) for d in (3, 2)]
    others = ["notes.txt", "factory-metrics-old.sqlite", ".dropbox"]
    for name in old + others:
        (folder / name).write_bytes(b"x")
    newest = backups.check(THURSDAY)
    assert newest is not None
    assert sorted(p.name for p in folder.iterdir()) == sorted([old[1], newest.name, *others])


def test_a_missing_folder_is_created(tmp_path):
    backups = _backups(tmp_path)
    assert not (tmp_path / "Dropbox").exists()
    assert backups.check(THURSDAY) is not None


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes anywhere")
def test_a_folder_not_writable_raises_and_leaves_nothing_behind(tmp_path):
    backups = _backups(tmp_path)
    folder = tmp_path / "Dropbox" / "backups"
    folder.mkdir(parents=True)
    folder.chmod(0o500)
    try:
        with pytest.raises((OSError, sqlite3.Error)):
            backups.check(THURSDAY)
        assert list(folder.iterdir()) == []
        # tried again, but not at every second's poll
        assert backups.check(THURSDAY + timedelta(seconds=5)) is None
        folder.chmod(0o700)
        assert backups.check(THURSDAY + backup.RETRY_AFTER) is not None
    finally:
        folder.chmod(0o700)


def test_while_none_is_due_a_check_does_not_list_the_folder(tmp_path, monkeypatch):
    backups = _backups(tmp_path)
    backups.check(THURSDAY)
    listed: list[Path] = []
    real = backup.copies

    def copies(folder: Path) -> list[Path]:
        listed.append(folder)
        return real(folder)

    monkeypatch.setattr(backup, "copies", copies)
    for minutes in range(1, 4):
        assert backups.check(THURSDAY + timedelta(minutes=minutes)) is None
    assert listed == []


# --- the owner's preference files (ADR 59 item 9) -------------------------------------------

OWN = ("owner.md", "engineering.md", "known-range.md")


def _own_name(name: str, at: datetime) -> str:
    return f"{name.removesuffix('.md')}-{at.astimezone():%Y%m%d-%H%M}.md"


@pytest.fixture
def own_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A machine folder of the test's own: its factory.toml and nothing else yet."""
    folder = tmp_path / "machine"
    folder.mkdir()
    (folder / "factory.toml").write_text('[notify]\nntfy = "secret-topic"\n', encoding="utf-8")
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(folder / "factory.toml"))
    return folder


def _write_own(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).write_text(f"- mine, {name}\n", encoding="utf-8")


def test_each_preference_file_is_copied_beside_the_databases(tmp_path, own_folder):
    _write_own(own_folder, *OWN)
    path = _backups(tmp_path).check(THURSDAY)
    assert path is not None
    # the finished copies only: no temporary file
    assert _copies(path.parent) == sorted([path.name, *(_own_name(n, THURSDAY) for n in OWN)])
    for name in OWN:
        copied = path.parent / _own_name(name, THURSDAY)
        assert copied.read_text(encoding="utf-8") == f"- mine, {name}\n"


def test_nothing_else_in_the_machine_folder_is_copied(tmp_path, own_folder):
    # factory.toml holds the ntfy topic, the only lock on what it shows: it stays off Dropbox
    _write_own(own_folder, "owner.md", "notes.md", "owner.md.bak", "secrets.env")
    path = _backups(tmp_path).check(THURSDAY)
    assert path is not None
    assert _copies(path.parent) == sorted([path.name, _own_name("owner.md", THURSDAY)])


def test_with_no_preference_file_only_the_database_is_copied(tmp_path, own_folder):
    path = _backups(tmp_path).check(THURSDAY)
    assert path is not None
    assert _copies(path.parent) == [path.name]


def test_each_kind_keeps_its_own_count_and_no_other_kinds_files_go(tmp_path, own_folder):
    backups = _backups(tmp_path, keep=2)
    folder = tmp_path / "Dropbox" / "backups"
    folder.mkdir(parents=True)
    days = [THURSDAY - timedelta(days=d) for d in (3, 2)]
    # engineering.md is gone from the machine folder: its two copies stay
    others = [_own_name("engineering.md", d) for d in days]
    others += ["notes.md", "owner-old.md", f"my-{_own_name('owner.md', days[0])}"]
    old = [_own_name("owner.md", d) for d in days] + [_name(d) for d in days]
    for name in old + others:
        (folder / name).write_bytes(b"x")
    _write_own(own_folder, "owner.md")
    newest = backups.check(THURSDAY)
    assert newest is not None
    kept = [_own_name("owner.md", days[1]), _own_name("owner.md", THURSDAY), _name(days[1])]
    assert _copies(folder) == sorted([*kept, newest.name, *others])


def test_a_preference_copy_that_fails_is_tried_again_without_a_second_database_copy(
    tmp_path, own_folder, monkeypatch
):
    _write_own(own_folder, "owner.md")
    backups = _backups(tmp_path)
    real = os.replace

    def no_markdown(src: Path, dst: Path) -> None:
        if str(dst).endswith(".md"):
            raise OSError("disk full")
        real(src, dst)

    monkeypatch.setattr(os, "replace", no_markdown)
    with pytest.raises(OSError, match="disk full"):
        backups.check(THURSDAY)
    folder = tmp_path / "Dropbox" / "backups"
    assert _copies(folder) == [_name(THURSDAY)]  # the database's is there, no part left
    monkeypatch.setattr(os, "replace", real)
    later = THURSDAY + backup.RETRY_AFTER
    assert backups.check(later) is None
    assert _copies(folder) == sorted([_name(THURSDAY), _own_name("owner.md", later)])


# --- the config ----------------------------------------------------------------------------


def _toml(tmp_path: Path, extra: str = "") -> Path:
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "project.toml").write_text(MINIMAL_TOML + extra, encoding="utf-8")
    return tmp_path


def test_the_machines_toml_has_d1s_backup_section():
    expected = Backup(Path.home() / "Dropbox" / "software-factory-backups", 14, 24)
    assert load_config(REPO).backup == expected


def test_a_config_without_backup_uses_d1s_defaults(tmp_path):
    expected = Backup(Path.home() / "Dropbox" / "software-factory-backups", 14, 24)
    assert load_config(_toml(tmp_path)).backup == expected


def test_backup_is_read_from_the_toml(tmp_path):
    repo = _toml(tmp_path, '[backup]\ndir = "~/elsewhere"\nkeep = 3\nevery_hours = 6\n')
    assert load_config(repo).backup == Backup(Path.home() / "elsewhere", 3, 6)


@pytest.mark.parametrize("extra", ["keep = 0", "every_hours = 0", 'keep = "many"'])
def test_a_backup_that_keeps_nothing_or_never_waits_is_a_config_error(tmp_path, extra):
    with pytest.raises(ConfigError, match="backup"):
        load_config(_toml(tmp_path, f"[backup]\n{extra}\n"))


# --- the run: at its start, at each pick and while it waits ---------------------------------


def _config(repo: Path, folder: Path) -> Config:
    cfg = load_config(REPO)
    return replace(
        cfg,
        repo=repo,
        metrics_db=repo / "var" / "factory-metrics.sqlite",  # never the real one
        backup=Backup(folder, 14, 24),
        backoff_min=1,
    )


def _copies(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir()) if folder.is_dir() else []


def test_a_runs_start_writes_a_copy_of_the_metrics_database(repo, tmp_path, fake_clock):
    folder = tmp_path / "Dropbox"
    loop.run_session(_config(repo, folder), once=False, dry_run=False, escalate=False)
    assert _copies(folder) == [_name(THURSDAY)]
    copied = {row[0] for row in _dump(folder / _name(THURSDAY))}  # tables with rows
    assert {"projects", "runs"} <= copied


def test_a_config_with_no_backup_writes_none(repo, tmp_path, fake_clock):
    cfg = replace(_config(repo, tmp_path / "Dropbox"), backup=None)
    loop.run_session(cfg, once=False, dry_run=False, escalate=False)
    assert not (tmp_path / "Dropbox").exists()


def _ticket_runs(monkeypatch, then=None) -> list[str]:
    ran: list[str] = []

    def run_task(s, task, directing=None):
        ran.append(task.id)
        if then is not None:
            then()
        return TaskRecord(task.id, task.milestone, result="blocked", note="faked")

    monkeypatch.setattr(loop, "run_task", run_task)
    return ran


def test_once_the_copy_is_old_the_next_pick_writes_one(repo, tmp_path, fake_clock, monkeypatch):
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-thing")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "ticket")
    folder = tmp_path / "Dropbox"

    def a_day_passes() -> None:
        fake_clock[0] += timedelta(hours=25)

    ran = _ticket_runs(monkeypatch, a_day_passes)
    loop.run_session(_config(repo, folder), once=True, dry_run=False, escalate=False)
    assert ran == ["m1-01-thing"]
    later = THURSDAY + timedelta(hours=25)
    assert _copies(folder) == [_name(THURSDAY), _name(later)]


@pytest.mark.skipif(os.geteuid() == 0, reason="root writes anywhere")
def test_a_folder_not_writable_is_one_note_and_the_run_goes_on(
    repo, tmp_path, fake_clock, monkeypatch, capsys
):
    write_task(repo / ".softfield" / "tasks" / "ready", "m1-01-thing")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "ticket")
    folder = tmp_path / "Dropbox"
    folder.mkdir()
    folder.chmod(0o500)
    ran = _ticket_runs(monkeypatch)
    try:
        report = loop.run_session(_config(repo, folder), once=True, dry_run=False, escalate=False)
    finally:
        folder.chmod(0o700)
    assert ran == ["m1-01-thing"]
    assert report is not None
    notes = [n for n in report.notes if "backup" in n]
    assert len(notes) == 1 and "failed" in notes[0]
    assert "backup failed" in capsys.readouterr().out
    assert _copies(folder) == []


def test_a_long_wait_writes_a_copy_without_a_pick(repo, tmp_path, fake_clock):
    folder = tmp_path / "Dropbox"
    s = runs.open_session(_config(repo, folder))
    session.check_backup(s)
    assert _copies(folder) == [_name(THURSDAY)]
    resumes = THURSDAY + timedelta(hours=30)
    session.wait_for_claude(s, 30 * 3600, resumes, "m1-01-lead", limit=False)
    assert len(_copies(folder)) == 2
    runs.close_session(s)


def test_a_wait_watching_a_switch_writes_a_copy_too(repo, tmp_path, fake_clock):
    folder = tmp_path / "Dropbox"
    s = runs.open_session(_config(repo, folder))
    session.check_backup(s)
    resumes = THURSDAY + timedelta(hours=30)
    session.wait_for_claude(s, 30 * 3600, resumes, "m1-01-lead", limit=False, until=lambda: False)
    assert len(_copies(folder)) == 2
    runs.close_session(s)


def test_the_owners_pause_writes_a_copy_while_it_holds(repo, tmp_path, fake_clock, monkeypatch):
    folder = tmp_path / "Dropbox"
    s = runs.open_session(_config(repo, folder))
    session.check_backup(s)
    s.state.owner_pause = THURSDAY.isoformat()
    polls = [0]

    def apply(s_: session.Session) -> None:
        fake_clock[0] += timedelta(hours=13)
        polls[0] += 1
        if polls[0] == 2:
            s_.state.owner_pause = None

    monkeypatch.setattr(loop, "apply_owner_requests", apply)
    assert loop._hold_for_the_owner(s)
    assert len(_copies(folder)) == 2
    runs.close_session(s)
