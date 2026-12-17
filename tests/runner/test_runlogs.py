"""Compressing old run folders (ADR 39, F325). Every test builds its own runs folder in tmp_path."""

import gzip
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from runner import runlogs

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=UTC)


def _file(path: Path, text: str, age_days: float) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    at = (NOW - timedelta(days=age_days)).timestamp()
    os.utime(path, (at, at))
    return path


def test_an_old_folders_files_are_gzipped_and_read_back_the_same(tmp_path):
    text = "line of a log\n" * 500
    log = _file(tmp_path / "20261101-100000" / "claude-x.log", text, 20)
    nested = _file(tmp_path / "20261101-100000" / "f1-01-a" / "opencode-1.jsonl", "{}\n", 20)
    result = runlogs.compress_old_runs(tmp_path, NOW)
    assert not log.exists() and not nested.exists()
    assert gzip.decompress(log.with_name("claude-x.log.gz").read_bytes()).decode() == text
    assert nested.with_name("opencode-1.jsonl.gz").is_file()
    assert (result.files, result.folders, result.skipped) == (2, 1, 0)
    assert result.freed > 0


def test_the_compressed_file_keeps_its_age(tmp_path):
    log = _file(tmp_path / "20261101-100000" / "a.log", "x" * 100, 20)
    before = log.stat().st_mtime
    runlogs.compress_old_runs(tmp_path, NOW)
    assert log.with_name("a.log.gz").stat().st_mtime == pytest.approx(before)


def test_a_folder_with_one_recent_file_is_left_whole(tmp_path):
    old = _file(tmp_path / "20261101-100000" / "old.log", "old", 30)
    new = _file(tmp_path / "20261101-100000" / "sub" / "new.log", "new", 13)
    result = runlogs.compress_old_runs(tmp_path, NOW)
    assert old.is_file() and new.is_file()
    assert result == runlogs.Compressed()


def test_fourteen_days_exactly_is_old_enough(tmp_path):
    log = _file(tmp_path / "20261101-100000" / "a.log", "x", 14)
    runlogs.compress_old_runs(tmp_path, NOW)
    assert not log.exists()


def test_the_sessions_own_folder_is_never_touched(tmp_path):
    mine = _file(tmp_path / "20261101-100000" / "a.log", "x", 30)
    other = _file(tmp_path / "20261102-100000" / "a.log", "x", 30)
    runlogs.compress_old_runs(tmp_path, NOW, keep=mine.parent)
    assert mine.is_file()
    assert not other.exists()


def test_state_json_and_gz_files_are_never_touched(tmp_path):
    state = _file(tmp_path / "state.json", "{}", 90)
    stray = _file(tmp_path / "notes.log", "x", 90)
    gz = tmp_path / "20261101-100000" / "a.log.gz"
    _file(gz.with_name("b.log"), "b", 30)
    gz.write_bytes(gzip.compress(b"a"))
    at = (NOW - timedelta(days=30)).timestamp()
    os.utime(gz, (at, at))
    runlogs.compress_old_runs(tmp_path, NOW)
    assert state.read_text() == "{}" and stray.is_file()
    assert gzip.decompress(gz.read_bytes()) == b"a"
    assert not gz.with_name("a.log.gz.gz").exists()


def test_a_second_pass_changes_nothing(tmp_path):
    _file(tmp_path / "20261101-100000" / "a.log", "x" * 50, 30)
    runlogs.compress_old_runs(tmp_path, NOW)
    assert runlogs.compress_old_runs(tmp_path, NOW) == runlogs.Compressed()


def test_a_file_that_cannot_be_written_is_skipped_and_counted(tmp_path, monkeypatch):
    bad = _file(tmp_path / "20261101-100000" / "bad.log", "bad", 30)
    good = _file(tmp_path / "20261101-100000" / "good.log", "good", 30)
    real = runlogs._gzip_one

    def flaky(path: Path) -> int:
        if path.name == "bad.log":
            raise PermissionError("denied")
        return real(path)

    monkeypatch.setattr(runlogs, "_gzip_one", flaky)
    result = runlogs.compress_old_runs(tmp_path, NOW)
    assert bad.is_file() and not good.exists()
    assert (result.files, result.skipped) == (1, 1)


def test_the_original_stays_when_the_gz_cannot_be_written(tmp_path, monkeypatch):
    log = _file(tmp_path / "20261101-100000" / "a.log", "keep me", 30)

    def boom(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(gzip, "GzipFile", boom)
    result = runlogs.compress_old_runs(tmp_path, NOW)
    assert log.read_text() == "keep me"
    assert not list(log.parent.glob("*.gz*"))
    assert result.skipped == 1


def test_one_line_is_logged_with_the_count_and_the_space_freed(tmp_path):
    _file(tmp_path / "20261101-100000" / "a.log", "x" * 200_000, 30)
    lines: list[str] = []
    runlogs.compress_old_runs(tmp_path, NOW, log=lines.append)
    assert len(lines) == 1
    assert "1 old log file" in lines[0] and "1 run folder" in lines[0] and "MB" in lines[0]


def test_nothing_is_logged_when_nothing_was_compressed(tmp_path):
    _file(tmp_path / "20261201-100000" / "a.log", "x", 2)
    lines: list[str] = []
    runlogs.compress_old_runs(tmp_path, NOW, log=lines.append)
    assert lines == []


def test_a_missing_runs_folder_is_fine(tmp_path):
    assert runlogs.compress_old_runs(tmp_path / "nope", NOW) == runlogs.Compressed()


def test_existing_and_read_take_either_form(tmp_path):
    plain = _file(tmp_path / "a.log", "hello", 1)
    assert runlogs.existing(plain) == plain
    assert runlogs.read_text(plain) == "hello"
    plain.with_name("a.log.gz").write_bytes(gzip.compress(b"hello"))
    plain.unlink()
    assert runlogs.existing(plain) == plain.with_name("a.log.gz")
    assert runlogs.read_text(plain.with_name("a.log.gz")) == "hello"
    assert runlogs.existing(tmp_path / "none.log") is None


# --- opening a session ---------------------------------------------------------------------


def test_opening_a_session_compresses_old_folders_and_says_so(repo, capsys):
    from runner import session
    from tests.runner.test_loop import _config

    cfg = _config(repo)
    old = cfg.runs_dir / "20200101-000000" / "claude-x.log"
    old.parent.mkdir(parents=True)
    old.write_text("x" * 5000, encoding="utf-8")
    long_ago = datetime(2020, 1, 1, tzinfo=UTC).timestamp()
    os.utime(old, (long_ago, long_ago))
    s = session.open_session(cfg, None)
    assert not old.exists() and old.with_name("claude-x.log.gz").is_file()
    assert s.run_dir.is_dir()
    assert "compressed 1 old log file" in capsys.readouterr().out


def test_a_failing_compression_never_stops_the_session(repo, monkeypatch, capsys):
    from runner import session
    from tests.runner.test_loop import _config

    def boom(*args, **kwargs):
        raise RuntimeError("nope")

    monkeypatch.setattr(runlogs, "compress_old_runs", boom)
    s = session.open_session(_config(repo), None)
    assert s.run_dir.is_dir()
    assert "could not compress old run logs" in capsys.readouterr().out
