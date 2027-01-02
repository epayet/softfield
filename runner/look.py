"""``softfield look``: what a planner or a review job may read (ADR 28). No AI in it.

Three forms, all read-only (``look disk`` says where the disk space went, f175, Docker's with
it, f344, and what each disk wrote since boot, f305):
- ``look sql "<one SELECT>"`` prints rows of the metrics database. The file is opened
  read-only, and SQLite's authorizer allows reads only: a write, an ``ATTACH`` (which makes a
  file even on a read-only connection) or a ``PRAGMA`` that changes anything is refused by
  SQLite itself, whatever the statement's text looks like. With ``--app``, the same of the
  database of the project's app instead (ADR 56), or with ``--app <project>`` of another
  registered project's (ADR 60), from a temporary copy when reading it in place would fail or
  make a file in its data folder.
- ``look page <address>`` prints a dashboard page as plain text, or its data as is when the
  address serves JSON. It asks the dashboard's own app, in this process: no server, no port,
  and only ever a GET, so no form is sent and nothing can be approved or signed off. A long
  page is read in parts (F427): ``--from`` starts at a line's words or at a number of
  characters, and an address ending in ``#<id>`` at that element.

Rows, cells and pages are capped, and the output says when it cut.
"""

import getpass
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import time
import warnings
from contextlib import closing, suppress
from html.parser import HTMLParser
from pathlib import Path

from factory_dashboard.queries import connect  # the dashboard's read-only open
from runner import config, metrics, stacks
from runner.gitops import Git

COMMAND = "softfield look"  # the prefix in a planner's and a review's tool list, no other's
MAX_ROWS = 200
MAX_CELL = 500  # characters of one cell
MAX_PAGE = 40_000  # characters of one page

# What SQLite may do for a look: read rows, call functions, recurse in a WITH. Anything else
# (INSERT, UPDATE, DELETE, CREATE, DROP, ATTACH, DETACH, a transaction…) is denied.
_READS = frozenset(
    {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
)
# The PRAGMAs that only describe the schema; their argument is a table's or an index's name.
_PRAGMAS = frozenset(
    {
        "table_list",
        "table_info",
        "table_xinfo",
        "index_list",
        "index_info",
        "index_xinfo",
        "foreign_key_list",
    }
)


class LookError(Exception):
    """A look that can't be answered, in one plain line."""


def _reads_only(action: int, first: str | None, *_: str | None) -> int:
    """SQLite's authorizer: asked for each thing a statement would do, as it is compiled."""
    if action in _READS:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_PRAGMA and first in _PRAGMAS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def _one_line(text: object) -> str:
    return " ".join(str(text).split())


def _present(db: Path) -> None:
    if not db.is_file():  # asked first: a read-only open never makes one
        raise LookError(f"no metrics database at {db}")


def _cell(value: object) -> tuple[str, bool]:
    """A cell on one line, and whether it was cut."""
    if value is None:
        return "NULL", False
    if isinstance(value, bytes):
        return f"<{len(value)} bytes>", False
    shown = str(value).replace("\\", "\\\\").replace("\n", "\\n").replace("\t", "\\t")
    shown = shown.replace("\r", "\\r")
    if len(shown) > MAX_CELL:
        return shown[:MAX_CELL] + "…", True
    return shown, False


def sql(db: Path, query: str) -> str:
    """The rows of one SELECT on the metrics database: a line of column names, then a line a
    row, cells apart by a tab. At most ``MAX_ROWS`` rows and ``MAX_CELL`` characters a cell,
    with a last line saying what was cut."""
    _present(db)
    return _rows(connect(db), query)


def _rows(conn: sqlite3.Connection, query: str) -> str:
    """``query``'s rows as ``sql`` prints them, reads only; ``conn`` is closed."""
    try:
        conn.set_authorizer(_reads_only)
        cursor = conn.execute(query)
        names = [column[0] for column in cursor.description or ()]
        rows = cursor.fetchmany(MAX_ROWS + 1)
    except (sqlite3.Error, sqlite3.Warning) as exc:  # two statements in one is a Warning
        raise LookError(f"the query was refused: {_one_line(exc)}") from None
    finally:
        conn.close()
    if not names:
        raise LookError("the query was refused: it gives no rows, and a look only reads")
    lines, cut = ["\t".join(names)], 0
    for row in rows[:MAX_ROWS]:
        cells = [_cell(value) for value in row]
        cut += sum(1 for _, was_cut in cells if was_cut)
        lines.append("\t".join(shown for shown, _ in cells))
    if len(rows) > MAX_ROWS:
        lines.append(f"(cut: the first {MAX_ROWS} rows; there are more)")
    if cut:
        cells_cut = "1 cell" if cut == 1 else f"{cut} cells"
        lines.append(f"(cut: {cells_cut} longer than {MAX_CELL} characters, ending in …)")
    return "\n".join(lines)


# --- a project's app database (ADR 56) --------------------------------------------------------

APP_ENDINGS = (".sqlite3", ".sqlite", ".db")
_BESIDE = ("-wal", "-shm", "-journal")  # the files SQLite opens next to a database
_WAL = 2  # the header's read version (its 20th byte) of a database in WAL mode


def _file_itself(path: Path) -> None:
    """The app writes its data folder: a link there could name any file of the owner's."""
    for here in (path, *(path.with_name(path.name + end) for end in _BESIDE)):
        if here.is_symlink():
            raise LookError(
                f"{_one_line(here)} is a link: a look reads only files in the data folder itself"
            )


# Where a database's name says nothing of what the app opens: notes, and lists of files to leave
_NOT_CODE = (
    ":(exclude)*.md",
    *(f":(exclude,glob)**/{name}/**" for name in (".softfield", "docs")),
    *(f":(exclude,glob)**/{name}" for name in (".gitignore", ".dockerignore")),
)
_MAX_NAMING = 3  # files listed as naming the database read; the rest are counted


def _naming(repo: Path, name: str) -> list[str]:
    """The code and config files at ``repo``'s main that hold ``name`` as a whole file name, not
    as a part of a longer one (``myapp.db`` doesn't name ``app.db``). None without a main."""
    if "\n" in name:  # git would read it as two patterns
        return []
    word = re.sub(r"([.\[\](){}*+?^$|\\])", r"\\\1", name)
    pattern = rf"(^|[^[:alnum:]_.-]){word}($|[^[:alnum:]_.-]|\.($|[^[:alnum:]_]))"
    git = Git(repo)
    out = git.run(
        *("-c", "core.quotePath=false", "grep", "-I", "-l", "-E", "-e", pattern),
        *(git.main, "--", ".", *_NOT_CODE),
        check=False,  # 1 when nothing matches, 128 without a main
    )
    return [line.removeprefix(f"{git.main}:") for line in out.splitlines()]


def _named_by_code(repo: Path, files: list[Path]) -> tuple[Path, str]:
    """The one file of several the app's own code names, and the line saying so; the refusal
    when it names none or more than one (F346 D1, D3)."""
    naming = {path: where for path in files if (where := _naming(repo, path.name))}
    names = _one_line(", ".join(p.name for p in files))
    if len(naming) != 1:
        said = f"; the code names {_one_line(', '.join(p.name for p in naming))}" if naming else ""
        raise LookError(
            f"several databases in {files[0].parent}: {names}; name one with [run] db in "
            f"{config.PROJECT_TOML}{said}"
        )
    [(db, where)] = naming.items()
    shown = ", ".join(where[:_MAX_NAMING])
    if len(where) > _MAX_NAMING:
        shown += f" and {len(where) - _MAX_NAMING} more"
    others = ", ".join(p.name for p in files if p != db)
    return db, _one_line(f"(read {db.name}, named in {shown}; also in the data folder: {others})")


def app_database(repo: Path) -> tuple[Path, str]:
    """The SQLite file of the app the Projects page runs for ``repo``: ``[run] db`` in its data
    folder, else the only database file directly there, else the one its code names. Never a
    guess. With it, the line a look ends with when the code chose, else ``""``."""
    stack = stacks.stack_for(repo)
    run = config.project_run(repo)
    if stack is None or run is None:
        raise LookError(
            f"no app database for {repo}: it has no stack (no [run] in {config.PROJECT_TOML}, "
            f"or it is Softfield itself); `{COMMAND} sql` alone reads the metrics database"
        )
    folder = stack.data
    try:
        there = sorted(folder.iterdir())
    except FileNotFoundError:
        raise LookError(f"no app database in {folder}: no such folder") from None
    except OSError as exc:
        raise LookError(f"no app database in {folder}: {_one_line(exc)}") from None
    found = _one_line(", ".join(p.name for p in there) or "nothing")
    if run.db:
        named = folder / run.db
        _file_itself(named)
        if not named.is_file():
            raise LookError(f"no database file {run.db} in {folder}; found: {found}")
        return named, ""
    files = [p for p in there if p.name.endswith(APP_ENDINGS) and not p.is_symlink()]
    files = [p for p in files if p.is_file()]
    if not files:
        endings = ", ".join(APP_ENDINGS)
        raise LookError(f"no app database in {folder}: no {endings} file there; found: {found}")
    db, note = (files[0], "") if len(files) == 1 else _named_by_code(repo, files)
    _file_itself(db)
    return db, note


def _open_in_place(db: Path) -> sqlite3.Connection | None:
    """``db`` opened read-only where it is; None when only a copy can be read: SQLite can't
    open it so, or would have to make a file in the app's folder to (a WAL database missing
    its ``-wal`` or ``-shm``)."""
    with db.open("rb") as handle:
        header = handle.read(20)
    beside = (db.with_name(db.name + end) for end in ("-wal", "-shm"))
    if len(header) == 20 and header[19] == _WAL and not all(p.exists() for p in beside):
        return None
    conn = connect(db)
    try:
        conn.execute("SELECT count(*) FROM sqlite_master")  # SQLite opens the files only now
    except sqlite3.Error as exc:
        conn.close()
        name = getattr(exc, "sqlite_errorname", "")
        # a rollback journal left by a crash: a copy without it would show a half-made write
        if name != "SQLITE_READONLY_ROLLBACK" and name.startswith(
            ("SQLITE_CANTOPEN", "SQLITE_READONLY")
        ):
            return None
        raise LookError(f"{db} can't be read: {_one_line(exc)}") from None
    return conn


def _copied(db: Path, folder: Path, query: str) -> str:
    """``query``'s rows from a copy of ``db`` and its ``-wal`` in ``folder``. The ``-shm`` is
    left: SQLite builds the copy's own."""
    copy = folder / db.name
    shutil.copyfile(db, copy)
    with suppress(FileNotFoundError):  # no -wal, or the app has just folded it in
        shutil.copyfile(db.with_name(db.name + "-wal"), copy.with_name(copy.name + "-wal"))
    try:
        return _rows(connect(copy), query)
    except LookError as exc:
        raise LookError(f"{exc} (reading a copy of {db})") from None


def app_sql(repo: Path, query: str) -> str:
    """``sql``'s rows from the database of ``repo``'s app, never writing to its folder: read
    in place when SQLite can, else from a temporary copy that goes with the look."""
    db, note = app_database(repo)
    try:
        if (conn := _open_in_place(db)) is not None:
            rows = _rows(conn, query)
        else:
            with tempfile.TemporaryDirectory() as folder:
                rows = _copied(db, Path(folder), query)
    except OSError as exc:
        raise LookError(f"{db} can't be read: {_one_line(exc)}") from None
    return f"{rows}\n{note}" if note else rows


def app_sql_named(db: Path, name: str, query: str) -> str:
    """``app_sql`` of the project called ``name`` in the machine's metrics database ``db``,
    which is only read (ADR 60): any project that isn't forgotten, an archived one too."""
    _present(db)
    try:
        with closing(connect(db)) as conn:
            projects = {row.name: row.repo for row in metrics.projects_in_order(conn)}
    except sqlite3.Error as exc:
        raise LookError(f"{db} can't be read: {_one_line(exc)}") from None
    if name not in projects:
        known = _one_line(", ".join(projects) or "none")
        raise LookError(f"no project named {name!r}; the projects are: {known}")
    if not (repo := projects[name]):
        raise LookError(f"no app database for {_one_line(name)}: no folder is recorded for it")
    try:
        return app_sql(Path(repo), query)
    except config.ConfigError as exc:  # another project's project.toml, not loaded until now
        raise LookError(f"no app database for {_one_line(name)}: {_one_line(exc)}") from None


# --- where the disk went ----------------------------------------------------------------------

TMP_LABEL = "/tmp, all of it"  # noqa: S108 - a label, not a path used
MAX_HELD = 20  # deleted-but-open files listed; the rest are counted
BLOCK = 512  # the unit of st_blocks, whatever the filesystem's own block
_TMP_ROOT = "softfield-"  # the runner's own folder in /tmp, then the user id (f175-02)


def _size(path: Path) -> tuple[int, int]:
    """Bytes on the disk and files under ``path`` (itself, when a file), folders' own blocks
    counted, links not followed, anything that can't be read skipped. A path that isn't there
    is 0 and 0. Not the files' length: a million small ones take far more than theirs."""
    total = files = 0
    pending = [path]
    while pending:
        here = pending.pop()
        try:
            info = here.lstat()
            total += info.st_blocks * BLOCK
            if not stat.S_ISDIR(info.st_mode):
                files += 1
                continue
            with os.scandir(here) as entries:
                pending.extend(Path(entry.path) for entry in entries)
        except OSError:
            continue
    return total, files


def _amount(size: tuple[int, int]) -> str:
    nbytes, files = size
    shown = f"{nbytes / 1e9:.1f} GB" if nbytes >= 1e9 else f"{nbytes / 1e6:.1f} MB"
    return f"{shown}, {files} files"


def _holding(proc: Path, uid: int) -> list[tuple[int, int, str]]:
    """Files deleted but still open in the user's processes: bytes on the disk, pid, command;
    the largest first. A file held by two descriptors, or two processes, counts once."""
    seen: set[tuple[int, int]] = set()
    found: list[tuple[int, int, str]] = []
    try:
        pids = [p for p in proc.iterdir() if p.name.isdigit()]
    except OSError:
        return []
    for pid in pids:
        try:
            if pid.stat().st_uid != uid:
                continue
            links = list((pid / "fd").iterdir())
        except OSError:
            continue
        for link in links:
            try:
                if not os.readlink(link).endswith(" (deleted)"):
                    continue
                info = link.stat()
                key = (info.st_dev, info.st_ino)
                if key in seen:
                    continue
                seen.add(key)
                try:
                    command = (pid / "comm").read_text().strip()
                except OSError:
                    command = "?"
                found.append((info.st_blocks * BLOCK, int(pid.name), command))
            except OSError:
                continue
    return sorted(found, reverse=True)


_NOT_DISKS = ("loop", "ram", "zram", "dm-")  # files, memory and mapped devices, not a drive
SECTOR = 512  # /proc/diskstats counts in 512-byte sectors, whatever the drive's own


def written(proc: Path = Path("/proc"), block: Path = Path("/sys/class/block")) -> dict[str, int]:
    """Bytes written since boot per whole disk, from ``/proc/diskstats`` (its tenth field,
    sectors written): partitions (a ``partition`` file under ``block/<name>``) and loop, RAM
    and mapped devices are left out. Nothing when it can't be read (F305 D1)."""
    try:
        text = (proc / "diskstats").read_text()
    except OSError:
        return {}
    found: dict[str, int] = {}
    for line in text.splitlines():
        fields = line.split()
        if len(fields) < 10 or not fields[9].isdigit():
            continue
        name = fields[2]
        if name.startswith(_NOT_DISKS) or (block / name / "partition").exists():
            continue
        found[name] = int(fields[9]) * SECTOR
    return found


def _hours_up(proc: Path) -> float | None:
    try:
        return float((proc / "uptime").read_text().split()[0]) / 3600
    except OSError, ValueError, IndexError:
        return None


def _writes(proc: Path, block: Path) -> list[str]:
    """A line per whole disk: GB written since boot, the hours since and GB a day (F305 D2)."""
    hours = _hours_up(proc)
    lines = []
    for name, nbytes in written(proc, block).items():
        line = f"{name + ' written since boot':32} {nbytes / 1e9:.1f} GB"
        if hours:
            line += f" in {hours:.1f} hours, {nbytes / 1e9 / hours * 24:.1f} GB a day"
        lines.append(line)
    return lines


def disk(
    db: Path,
    bench: Path,
    runs: Path,
    *,
    tmp: Path = Path("/tmp"),  # noqa: S108 - the place being measured, never written to
    shm: Path = Path("/dev/shm"),  # noqa: S108 - the same
    proc: Path = Path("/proc"),
    block: Path = Path("/sys/class/block"),
    uid: int | None = None,
    user: str | None = None,
) -> str:
    """Where the factory's disk space went, a line a place with its size and file count, then
    Docker's own account of its space (F344), the deleted files still held open, largest first,
    and what each whole disk wrote since boot. Read-only; what can't be read is skipped."""
    uid = os.getuid() if uid is None else uid
    user = user or getpass.getuser()
    try:
        names = sorted(p.name for p in tmp.iterdir())
    except OSError:
        names = []
    # each top-level entry is walked once, then counted in the group that names it
    groups: dict[str, list[int]] = {
        f"{_TMP_ROOT}{uid}": [0, 0, 0],
        f"pytest-of-{user}": [0, 0, 0],
        "Chromium temp folders": [0, 0, 0],
        "Playwright folders": [0, 0, 0],
        "tmp*.sqlite databases": [0, 0, 0],
    }
    everything = [0, 0]
    for name in names:
        nbytes, files = _size(tmp / name)
        everything[0] += nbytes
        everything[1] += files
        if name == f"{_TMP_ROOT}{uid}" or name == f"pytest-of-{user}":
            group = name
        elif name.lstrip(".").startswith(("org.chromium.", "com.google.", "chromium")):
            group = "Chromium temp folders"
        elif name.lstrip(".").startswith("playwright"):
            group = "Playwright folders"
        elif name.startswith("tmp") and name.endswith(".sqlite"):
            group = "tmp*.sqlite databases"
        else:
            continue
        counts = groups[group]
        counts[0], counts[1], counts[2] = counts[0] + nbytes, counts[1] + files, counts[2] + 1
    lines = [f"{TMP_LABEL:32} {_amount((everything[0], everything[1]))}"]
    for group, (nbytes, files, folders) in groups.items():
        label = f"  {group}" + (f" ({folders})" if folders > 1 else "")
        lines.append(f"{label:32} {_amount((nbytes, files))}")
    root = shm / f"{_TMP_ROOT}{uid}"  # the factory's temp root when it is in memory (f305 D3)
    lines += [
        f"{str(root) + ' (memory)':32} {_amount(_size(root))}",
        f"{'the bench folder':32} {_amount(_size(bench))}",
        f"{'.softfield/var/runs/':32} {_amount(_size(runs))}",
        f"{'the metrics database':32} {_amount(_size(db))}",
        f"{'its write-ahead log (-wal)':32} {_amount(_size(db.with_name(db.name + '-wal')))}",
    ]
    if docker := stacks.docker_space():
        lines += ["Docker's space:", *(f"  {line}" for line in docker)]
    held = _holding(proc, uid)
    if not held:
        lines.append("deleted files still held open: none")
    else:
        lines.append(f"deleted files still held open: {len(held)}, largest first")
        lines += [
            f"  {_amount((n, 1)).split(',')[0]:>10}  pid {pid}  {cmd}"
            for n, pid, cmd in held[:MAX_HELD]
        ]
        if len(held) > MAX_HELD:
            rest = sum(n for n, _, _ in held[MAX_HELD:])
            lines.append(f"  (and {len(held) - MAX_HELD} more, {_amount((rest, 0)).split(',')[0]})")
    return "\n".join(lines + _writes(proc, block))


# --- a page as text ---------------------------------------------------------------------------

_UNSEEN = frozenset({"script", "style", "template"})  # nothing in them is on the page
# The tags that start a new line; everything else runs on in its line.
_BLOCKS = frozenset(
    {
        *("address", "article", "aside", "blockquote", "br", "caption", "dd", "details"),
        *("dialog", "div", "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form"),
        *("h1", "h2", "h3", "h4", "h5", "h6", "header", "hr", "li", "main", "nav", "ol"),
        *("option", "p", "pre", "section", "summary", "table", "tbody", "td", "tfoot", "th"),
        *("thead", "title", "tr", "ul"),
    }
)


class _Text(HTMLParser):
    """A page's words, a line a block: no tag, script or style, no blank line. ``ids`` is the
    index of the line each ``id`` starts at, the first when one is there twice."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self.ids: dict[str, int] = {}
        self._line: list[str] = []
        self._unseen = 0

    def _end_line(self) -> None:
        words = " ".join("".join(self._line).split())
        self._line = []
        if words:
            self.lines.append(words)

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _UNSEEN:
            self._unseen += 1
        elif tag in _BLOCKS:
            self._end_line()
        if tag not in _UNSEEN and not self._unseen and (element := dict(attrs).get("id")):
            self.ids.setdefault(element, len(self.lines))  # the line being built

    def handle_endtag(self, tag: str) -> None:
        if tag in _UNSEEN:
            self._unseen = max(0, self._unseen - 1)
        elif tag in _BLOCKS:
            self._end_line()

    def handle_data(self, data: str) -> None:
        if not self._unseen:
            self._line.append(data)

    def close(self) -> None:
        super().close()
        self._end_line()


def _parsed(html: str) -> _Text:
    parser = _Text()
    parser.feed(html)
    parser.close()
    return parser


def text(html: str) -> str:
    """An HTML page as plain text: its words, without tags, scripts or styles, blank runs
    collapsed."""
    return "\n".join(_parsed(html).lines)


def _starts_at(shown: str, ids: dict[str, int], section: str | None, start: str | None) -> int:
    """The character of ``shown`` a look starts at: ``start`` when it is a number, else the
    first line from the section on that is its words, or else begins with them."""
    lines = shown.split("\n")
    first, where = 0, ""
    if section is not None:
        if section not in ids:
            raise LookError(f"no section #{_one_line(section)} on that page")
        first, where = ids[section], f" from #{_one_line(section)} on"
    if start is not None and re.fullmatch("[0-9]+", start):
        if int(start) >= len(shown):
            raise LookError(
                f"--from {start} is past the end: the page is {len(shown)} characters long"
            )
        return int(start)
    if start is not None:
        wanted = " ".join(start.split()).casefold()
        if not wanted:
            raise LookError("--from is empty: give the words a line begins with, or a number")
        rest = [line.casefold() for line in lines[first:]]
        exact = (i for i, line in enumerate(rest) if line == wanted)
        begins = (i for i, line in enumerate(rest) if line.startswith(wanted))
        found = next(exact, next(begins, None))
        if found is None:
            raise LookError(f"no line{where} begins with {_one_line(start)!r}")
        first += found
    return min(sum(len(line) + 1 for line in lines[:first]), len(shown))


def _part(shown: str, at: int) -> str:
    """At most ``MAX_PAGE`` characters of ``shown`` from ``at``, then where they are in it,
    unless that is the whole of it."""
    end, total = min(at + MAX_PAGE, len(shown)), len(shown)
    if end < total:
        return (
            f"{shown[at:end]}\n(cut: characters {at} to {end} of {total}; go on with --from {end})"
        )
    if at:
        return f"{shown[at:]}\n(characters {at} to {total} of {total})"
    return shown


def page(db: Path, project: str, address: str, start: str | None = None) -> str:
    """The dashboard's page at ``address`` (``/``, ``/planning``, ``/milestones/f95``, with its
    query if any) over ``db``, showing ``project``: an HTML page as ``text``, a JSON answer as
    is, at most ``MAX_PAGE`` characters, then a line saying how long the answer took. It starts
    at the element ``#<id>`` of the address, and at ``start`` (``--from``: words or a number of
    characters). One GET on the dashboard's app in this process, its own redirects followed;
    nothing listens and nothing leaves the machine."""
    with warnings.catch_warnings():  # the import's own warnings aren't the page's words
        warnings.simplefilter("ignore")
        from fastapi.testclient import TestClient  # FastAPI loads only for this command

    from factory_dashboard.app import HOST, create_app

    if not address.startswith("/") or address.startswith("//"):
        raise LookError(f"an address is a page's path, like /planning, not {_one_line(address)!r}")
    _present(db)
    path, named, section = address.partition("#")
    client = TestClient(
        create_app(db, project),
        base_url=f"http://{HOST}",
        raise_server_exceptions=False,  # a page that breaks is one line, not a traceback
        follow_redirects=True,
    )
    # the floor's data address answers JSON when asked for it (`/line/live`)
    started = time.perf_counter()  # the app's answer alone: not the command's start-up
    response = client.get(path, headers={"accept": "application/json, text/html"})
    took = time.perf_counter() - started
    if response.status_code >= 400:
        raise LookError(f"no page at {address} (the dashboard answered {response.status_code})")
    kind = response.headers.get("content-type", "")
    if "html" in kind:
        parsed = _parsed(response.text)
        shown, ids = "\n".join(parsed.lines), parsed.ids
    else:
        shown, ids = response.text, {}
    at = _starts_at(shown, ids, section if named else None, start)
    return f"{_part(shown, at)}\n(answered in {took:.2f} s)"
