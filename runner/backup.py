"""The metrics database's copies in a Dropbox folder (F20 D1): what lives only there (planning
threads, the owner's requests, ratings) survives a lost disk. The owner's preference files on
this machine are copied beside them (ADR 59 item 9)."""

import os
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from runner.config import Backup, author_override

NAME = re.compile(r"factory-metrics-(\d{8}-\d{4})\.sqlite")
STAMP = "%Y%m%d-%H%M"
# The only files taken from the machine folder: its factory.toml holds the ntfy topic
OWN_FILES = ("owner.md", "engineering.md", "known-range.md")
# After a failed copy, the checks within this time skip it: a wait polls every few seconds
RETRY_AFTER = timedelta(minutes=5)


def copies(folder: Path, name: re.Pattern[str] = NAME) -> list[Path]:
    """One kind's copies in ``folder`` (the database's by default), oldest first; nothing else
    there counts."""
    return sorted(p for p in folder.iterdir() if name.fullmatch(p.name) and p.is_file())


def taken_at(path: Path) -> datetime:
    """When a copy (a name ``NAME`` matches) was taken: local time, to the minute."""
    stamp = path.name.removeprefix("factory-metrics-").removesuffix(".sqlite")
    return datetime.strptime(stamp, STAMP).astimezone()


def copy(db: Path, folder: Path, at: datetime) -> Path:
    """Copy ``db`` into ``folder`` with SQLite's online backup, safe while the run and the
    dashboard use it. The copy is written under a temporary name, out of WAL mode, then
    renamed: Dropbox only ever sees a finished file, and never the live one's -wal or -shm."""
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"factory-metrics-{at.astimezone():{STAMP}}.sqlite"
    part = folder / f".{target.name}.part"
    try:
        # read-only: a missing database is an error, never an empty one made here
        with (
            closing(sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True)) as source,
            closing(sqlite3.connect(part)) as dest,
        ):
            source.backup(dest)
            dest.execute("PRAGMA journal_mode = DELETE")
            # what the live one deleted goes too: a file the runner took leaves its bytes in
            # free pages, and each copy would carry them (ADR 49 item 3)
            dest.execute("VACUUM")
        os.replace(part, target)
    except BaseException:
        for leftover in (part, *(Path(f"{part}{end}") for end in ("-journal", "-wal", "-shm"))):
            leftover.unlink(missing_ok=True)
        raise
    return target


def copy_own(folder: Path, at: datetime) -> None:
    """A stamped copy in ``folder`` of each preference file this machine has, written under a
    temporary name then renamed, like the database's."""
    for own in map(Path, OWN_FILES):
        try:
            text = author_override(own.name).read_bytes()
        except FileNotFoundError:
            continue
        target = folder / f"{own.stem}-{at.astimezone():{STAMP}}{own.suffix}"
        part = folder / f".{target.name}.part"
        try:
            part.write_bytes(text)
            os.replace(part, target)
        except BaseException:
            part.unlink(missing_ok=True)
            raise


def prune(folder: Path, keep: int) -> None:
    """Past ``keep`` of a kind, its oldest copies go; any other file in ``folder`` stays."""
    kinds = [NAME]
    for own in map(Path, OWN_FILES):
        stamped = rf"{re.escape(own.stem)}-\d{{8}}-\d{{4}}{re.escape(own.suffix)}"
        kinds.append(re.compile(stamped))
    for kind in kinds:
        for path in copies(folder, kind)[:-keep]:
            path.unlink()


class Backups:
    """When the next copy is due: the newest copy older than ``every_hours``, or none. While
    the folder is unchanged since it was last listed, a check costs one ``stat`` of it."""

    def __init__(self, db: Path, settings: Backup) -> None:
        self.db, self.settings = db, settings
        self._listed: int | None = None  # the folder's mtime when it was last listed
        self._newest: datetime | None = None
        self._retry_at: datetime | None = None
        self._own_owed = False  # a database copy whose preference files are still to copy

    def due(self, at: datetime) -> bool:
        folder = self.settings.dir
        try:
            mtime = folder.stat().st_mtime_ns
        except FileNotFoundError:
            return True
        if mtime != self._listed:
            found = copies(folder)
            self._listed, self._newest = mtime, taken_at(found[-1]) if found else None
        if self._newest is None:
            return True
        return at - self._newest >= timedelta(hours=self.settings.every_hours)

    def check(self, at: datetime) -> Path | None:
        """The database's new copy when one is due, else None; the preference files go with it.
        A failure raises (``OSError``, ``sqlite3.Error``), and the checks within ``RETRY_AFTER``
        of it skip."""
        if self._retry_at is not None and at < self._retry_at:
            return None
        path = None
        try:
            if self.due(at):
                path = copy(self.db, self.settings.dir, at)
                self._own_owed = True
                self._newest = taken_at(path)
            if not self._own_owed:
                return None
            # after the database's: a preference file that can't be read never holds it back
            try:
                copy_own(self.settings.dir, at)
                self._own_owed = False
            finally:
                prune(self.settings.dir, self.settings.keep)
            self._listed = self.settings.dir.stat().st_mtime_ns
        except Exception:
            self._retry_at = at + RETRY_AFTER
            raise
        self._retry_at = None
        return path
