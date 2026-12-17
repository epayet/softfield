"""Bound the run logs under ``.softfield/var/runs/`` (ADR 39, F325).

A run folder in which nothing changed for ``AGE_DAYS`` days has each file gzipped on its own
(``x.log`` becomes ``x.log.gz``), so ``zgrep -r`` and ``zcat`` still read it. Nothing is deleted.
Readers of old logs use ``existing`` and ``read_text``, which take either form."""

import gzip
import os
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

AGE_DAYS = 14
GZ = ".gz"


@dataclass(frozen=True)
class Compressed:
    files: int = 0
    folders: int = 0
    freed: int = 0  # bytes
    skipped: int = 0  # files that couldn't be read or written


def existing(path: Path) -> Path | None:
    """``path`` if it is a file, else its compressed twin, else None."""
    if path.is_file():
        return path
    gz = path.with_name(path.name + GZ)
    return gz if gz.is_file() else None


def read_text(path: Path) -> str:
    """A log's text, plain or ``.gz``, undecodable bytes replaced."""
    if path.suffix == GZ:
        return gzip.decompress(path.read_bytes()).decode("utf-8", errors="replace")
    return path.read_text(encoding="utf-8", errors="replace")


def _files(folder: Path) -> list[Path]:
    return [p for p in folder.rglob("*") if p.is_file() and not p.is_symlink()]


def _gzip_one(path: Path) -> int:
    """Gzip one file next to itself, keeping its modification time; the original goes only
    once the ``.gz`` is written. Returns the bytes freed."""
    target = path.with_name(path.name + GZ)
    partial = path.with_name(path.name + GZ + ".part")
    stat = path.stat()
    try:
        with path.open("rb") as src, gzip.GzipFile(partial, "wb", mtime=int(stat.st_mtime)) as dst:
            shutil.copyfileobj(src, dst)
        os.utime(partial, ns=(stat.st_atime_ns, stat.st_mtime_ns))
        partial.replace(target)
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    freed = stat.st_size - target.stat().st_size
    path.unlink()
    return freed


def compress_old_runs(
    runs_dir: Path,
    now: datetime,
    *,
    keep: Path | None = None,
    log: Callable[[str], None] | None = None,
) -> Compressed:
    """Gzip the plain files of every run folder whose newest file is ``AGE_DAYS`` old or more.
    ``keep`` (the session's own folder) and anything directly in ``runs_dir`` are never touched.
    A file that can't be read or written is skipped and counted. One line goes to ``log`` when
    anything was compressed."""
    cutoff = (now - timedelta(days=AGE_DAYS)).timestamp()
    files = folders = freed = skipped = 0
    try:
        entries = sorted(p for p in runs_dir.iterdir() if p.is_dir() and not p.is_symlink())
    except OSError:
        return Compressed()
    for folder in entries:
        if keep is not None and folder == keep:
            continue
        try:
            found = _files(folder)
            if not found or max(p.stat().st_mtime for p in found) > cutoff:
                continue
        except OSError:
            skipped += 1
            continue
        did = 0
        for path in found:
            if path.suffix == GZ:
                continue
            try:
                freed += _gzip_one(path)
                did += 1
            except OSError:
                skipped += 1
        files += did
        folders += bool(did)
    if log is not None and files:
        extra = f", {skipped} skipped" if skipped else ""
        log(
            f"compressed {files} old log file(s) in {folders} run folder(s),"
            f" freed {freed / 1_000_000:.1f} MB{extra}"
        )
    return Compressed(files=files, folders=folders, freed=freed, skipped=skipped)
