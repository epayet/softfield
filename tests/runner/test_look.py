"""`softfield look` (ADR 28): a planner or review job reads the metrics database and the
dashboard's pages, and can change neither."""

import importlib
import json
import os
import pkgutil
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import pytest

from runner import claude, cli, config, look, metrics, milestone, planner, stacks
from runner.agents import JobResult
from runner.gates import GateResult
from runner.state import load_state
from tests.factory_dashboard.conftest import PROJECT, write_fixture, write_planning
from tests.runner.conftest import git
from tests.runner.test_loop import _config
from tests.runner.test_milestone import REVIEW_DOC, _milestone_repo


@pytest.fixture
def db(tmp_path: Path) -> Path:
    """The dashboard's fixture database with the planning room's rows (``write_planning``)."""
    path = tmp_path / "db" / "factory-metrics.sqlite"
    path.parent.mkdir()
    conn = metrics.open_db(path)
    try:
        write_fixture(conn)
        write_planning(conn)
    finally:
        conn.close()
    return path


# --- look sql ---------------------------------------------------------------------------------


def test_sql_prints_a_selects_rows_under_their_column_names(db):
    out = look.sql(db, "SELECT ticket, state FROM tickets WHERE ticket LIKE 'f1-0%' ORDER BY 1")
    assert out.splitlines() == [
        "ticket\tstate",
        "f1-01-first\tdone",
        "f1-02-escalated\tdone",
        "f1-03-lead\tdone",
    ]


def test_sql_can_list_the_tables_and_a_tables_columns(db):
    """What a job needs to write its SELECT: the schema, with no list kept anywhere."""
    assert "owner_requests" in look.sql(db, "SELECT name FROM sqlite_master WHERE type = 'table'")
    assert "difficulty" in look.sql(db, "PRAGMA table_info(tickets)")


def test_sql_shows_an_empty_cell_and_keeps_a_row_on_one_line(db):
    out = look.sql(db, "SELECT NULL AS empty, 'a' || char(10) || 'b' AS two_lines")
    assert out.splitlines() == ["empty\ttwo_lines", "NULL\ta\\nb"]


@pytest.mark.parametrize(
    "query",
    [
        "INSERT INTO projects (name) VALUES ('made')",
        "UPDATE tickets SET state = 'ready'",
        "DELETE FROM jobs",
        "DROP TABLE jobs",
        "CREATE TABLE made (x)",
        "ATTACH DATABASE '{made}' AS made",
        "VACUUM INTO '{made}'",
        "PRAGMA user_version = 5",
        "PRAGMA journal_mode = DELETE",
        "PRAGMA wal_checkpoint(TRUNCATE)",
        "SELECT 1; SELECT 2",
        "SELECT 1; DELETE FROM jobs",
        "BEGIN",
    ],
)
def test_sql_refuses_everything_but_one_read_and_the_file_is_unchanged(db, tmp_path, query):
    """ADR 28 item 1: SQLite refuses it (its authorizer), whatever the text looks like. An
    ATTACH would make a file even on a read-only connection."""
    made = tmp_path / "made.sqlite"
    before = db.read_bytes()
    jobs = look.sql(db, "SELECT count(*) AS n FROM jobs")
    with pytest.raises(look.LookError) as refused:
        look.sql(db, query.format(made=made))
    assert len(str(refused.value).splitlines()) == 1
    assert db.read_bytes() == before
    assert look.sql(db, "SELECT count(*) AS n FROM jobs") == jobs
    assert not made.exists()


def test_sql_refuses_a_write_hidden_in_a_read(db):
    """Not by matching the text: this one starts with SELECT's own keyword."""
    before = db.read_bytes()
    with pytest.raises(look.LookError):
        look.sql(db, "WITH gone AS (SELECT 1) DELETE FROM jobs")
    assert db.read_bytes() == before


def test_sql_prints_the_cap_and_says_it_cut_the_rows(db):
    numbers = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 250)"
        " SELECT i FROM n"
    )
    lines = look.sql(db, numbers).splitlines()
    assert lines[: look.MAX_ROWS + 1] == ["i", *(str(i) for i in range(1, look.MAX_ROWS + 1))]
    assert lines[look.MAX_ROWS + 1 :] == ["(cut: the first 200 rows; there are more)"]
    whole = look.sql(db, numbers + " LIMIT 200").splitlines()
    assert len(whole) == 201 and "cut" not in whole[-1]


def test_sql_cuts_a_long_cell_and_says_so(db):
    header, row, note = look.sql(db, "SELECT hex(zeroblob(2000)) AS long").splitlines()
    assert header == "long" and row == "0" * look.MAX_CELL + "…"
    assert note == f"(cut: 1 cell longer than {look.MAX_CELL} characters, ending in …)"


def test_sql_on_a_missing_database_or_a_bad_query_is_one_plain_line(db, tmp_path):
    with pytest.raises(look.LookError, match="no metrics database at"):
        look.sql(tmp_path / "none.sqlite", "SELECT 1")
    assert not (tmp_path / "none.sqlite").exists()
    with pytest.raises(look.LookError, match="no such table: unknown_table"):
        look.sql(db, "SELECT * FROM unknown_table")


# --- look sql --app (ADR 56) ------------------------------------------------------------------

# Stampu's shape: a process of its own, in WAL mode, holding the database open, its rows still
# in the -wal only
_WRITER = """\
import sqlite3, sys
conn = sqlite3.connect(sys.argv[1], isolation_level=None)
conn.execute("PRAGMA journal_mode = WAL")
conn.execute("PRAGMA wal_autocheckpoint = 0")
conn.execute("CREATE TABLE asks (id INTEGER PRIMARY KEY, words TEXT)")
conn.execute("INSERT INTO asks (words) VALUES ('Lille')")
print("ready", flush=True)
sys.stdin.read()
"""


@contextmanager
def _writing(path: Path) -> Iterator[None]:
    path.parent.mkdir(parents=True, exist_ok=True)
    writer = subprocess.Popen(
        [sys.executable, "-I", "-c", _WRITER, str(path)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert writer.stdout and writer.stdout.readline() == "ready\n"
        yield
    finally:
        writer.communicate("", timeout=30)


def _with_run(repo: Path, more: str = "") -> None:
    toml = repo / ".softfield" / "project.toml"
    text = re.sub(r"\n\[run\]\n(.+\n)*", "", toml.read_text())
    toml.write_text(f'{text}\n[run]\nservice = "web"\n{more}')


@pytest.fixture
def data(repo, tmp_path_factory, monkeypatch) -> Path:
    """The data folder of the temporary repo's stack, not made yet."""
    share = tmp_path_factory.mktemp("share")
    monkeypatch.setattr(stacks, "SHARE", share)
    _with_run(repo)
    stack = stacks.stack_for(repo)
    assert stack
    return stack.data


@pytest.fixture
def temp(tmp_path_factory, monkeypatch) -> Path:
    """The temp folder a copy would be made in, empty."""
    folder: Path = tmp_path_factory.mktemp("temp")
    monkeypatch.setattr(tempfile, "tempdir", str(folder))
    return folder


def _app_db(path: Path, word: str = "Lille") -> Path:
    """A database in rollback-journal mode, closed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    with conn:
        conn.execute("CREATE TABLE asks (id INTEGER PRIMARY KEY, words TEXT)")
        conn.execute("INSERT INTO asks (words) VALUES (?)", (word,))
    conn.close()
    return path


def _left_behind(folder: Path, shm: bool) -> Path:
    """A WAL database whose rows are in its -wal, nobody holding it: what a stopped writer that
    never checkpointed leaves, with or without its -shm."""
    source = folder.parent / "source" / "app.sqlite3"
    folder.mkdir(parents=True, exist_ok=True)
    with _writing(source):
        for end in ("", "-wal", *(["-shm"] if shm else [])):
            shutil.copyfile(f"{source}{end}", folder / f"app.sqlite3{end}")
    return folder / "app.sqlite3"


def _held(folder: Path) -> dict[str, bytes | None]:
    """Every file of a folder and its bytes; None for one this user can't read."""
    return {
        p.name: p.read_bytes() if os.access(p, os.R_OK) else None for p in sorted(folder.iterdir())
    }


def test_app_sql_reads_a_database_in_wal_mode_while_its_app_writes(repo, data, temp):
    with _writing(data / "stampu.sqlite3"):
        before = sorted(p.name for p in data.iterdir())
        assert look.app_sql(repo, "SELECT words FROM asks") == "words\nLille"
        assert "asks" in look.app_sql(repo, "SELECT name FROM sqlite_master")
        assert "words" in look.app_sql(repo, "PRAGMA table_info(asks)")
        assert sorted(p.name for p in data.iterdir()) == before
    assert not list(temp.iterdir())


@pytest.mark.parametrize(
    "query",
    [
        "DELETE FROM asks",
        "ATTACH DATABASE '{made}' AS made",
        "PRAGMA user_version = 5",
        "PRAGMA journal_mode = DELETE",
        "SELECT 1; DELETE FROM asks",
    ],
)
def test_app_sql_refuses_what_the_metrics_database_refuses(repo, data, tmp_path, query):
    made = tmp_path / "made.sqlite"
    with _writing(data / "stampu.sqlite3"):
        with pytest.raises(look.LookError, match="the query was refused"):
            look.app_sql(repo, query.format(made=made))
        assert look.app_sql(repo, "SELECT count(*) AS n FROM asks") == "n\n1"
    assert not made.exists()


def test_app_sql_has_the_same_caps(repo, data):
    _app_db(data / "app.db")
    long = look.app_sql(repo, "SELECT hex(zeroblob(2000)) AS long").splitlines()
    assert long[1] == "0" * look.MAX_CELL + "…"
    numbers = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i + 1 FROM n WHERE i < 250)"
        " SELECT i FROM n"
    )
    assert look.app_sql(repo, numbers).splitlines()[-1].startswith("(cut: the first 200 rows")


@pytest.mark.parametrize("name", ["app.sqlite3", "app.sqlite", "app.db"])
def test_the_only_database_file_of_the_data_folder_is_the_apps(repo, data, name):
    _app_db(data / name)
    (data / "photo.jpg").write_bytes(b"x")
    _app_db(data / "uploads" / "deeper.sqlite3", "not this")
    assert look.app_sql(repo, "SELECT words FROM asks") == "words\nLille"


def test_run_db_picks_the_database_among_several(repo, data):
    _app_db(data / "cache.sqlite3", "not this")
    _app_db(data / "stampu.sqlite3")
    _with_run(repo, 'db = "stampu.sqlite3"\n')
    assert look.app_sql(repo, "SELECT words FROM asks") == "words\nLille"


def _commit(repo: Path, files: dict[str, str]) -> None:
    """``files`` written and committed on the branch the repo is on."""
    for name, words in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(words)
        git(repo, "add", "-f", name)
    git(repo, "commit", "-q", "-m", "name the database")


def _renamed(data: Path) -> None:
    """travel-companion's data folder: the live database and one left over from a rename."""
    _app_db(data / "stampu.sqlite3")
    _app_db(data / "tabi.sqlite3", "not this")


SETTINGS = 'DATABASES = {"default": {"NAME": DATA / "stampu.sqlite3"}}\n'


def test_the_database_the_code_names_is_read_and_the_others_are_said(repo, data):
    _renamed(data)
    old = "the old tabi.sqlite3\n"
    _commit(
        repo,
        {
            "config/settings.py": SETTINGS,
            "README.md": old,
            "web/notes.md": old,
            ".softfield/cards/f1.md": old,
            ".softfield/notes.txt": old,
            "docs/setup.txt": old,
            "web/docs/setup.txt": old,
            ".gitignore": "tabi.sqlite3\n",
            "web/.dockerignore": "tabi.sqlite3\n",
        },
    )
    assert look.app_sql(repo, "SELECT words FROM asks") == (
        "words\nLille\n"
        "(read stampu.sqlite3, named in config/settings.py; "
        "also in the data folder: tabi.sqlite3)"
    )


def test_a_name_in_many_files_lists_three_and_counts_the_rest(repo, data):
    """travel-companion's shape: three modules and four test files name the live database."""
    _renamed(data)
    modules = [f"stampu/{name}.py" for name in ("sample", "serve", "settings")]
    tests = [f"tests/test_{name}.py" for name in ("backup", "sample", "serve", "settings")]
    _commit(repo, dict.fromkeys(modules + tests, SETTINGS))
    assert look.app_sql(repo, "SELECT words FROM asks").splitlines()[-1] == (
        "(read stampu.sqlite3, named in stampu/sample.py, stampu/serve.py, stampu/settings.py "
        "and 4 more; also in the data folder: tabi.sqlite3)"
    )


@pytest.mark.parametrize(
    ("code", "also"),
    [
        ("DEBUG = True\n", ""),
        ('OLD, NEW = "tabi.sqlite3", "stampu.sqlite3"\n', "stampu.sqlite3, tabi.sqlite3"),
    ],
)
def test_code_that_names_none_or_both_is_still_refused(repo, data, code, also):
    _renamed(data)
    _commit(repo, {"config/settings.py": code})
    with pytest.raises(look.LookError) as refused:
        look.app_sql(repo, "SELECT 1")
    line = str(refused.value)
    assert len(line.splitlines()) == 1
    assert line.startswith(f"several databases in {data}: stampu.sqlite3, tabi.sqlite3;")
    said = line.partition(".softfield/project.toml")[2]
    assert said == (f"; the code names {also}" if also else "")


@pytest.mark.parametrize("where", ["uncommitted", "untracked", "another branch", "no main"])
def test_a_name_that_is_not_on_main_does_not_count(repo, data, where):
    _renamed(data)
    if where == "uncommitted":
        _commit(repo, {"config/settings.py": "DEBUG = True\n"})
        (repo / "config" / "settings.py").write_text(SETTINGS)
    elif where == "untracked":
        (repo / "settings.py").write_text(SETTINGS)
    elif where == "another branch":
        git(repo, "checkout", "-q", "-b", "other")
        _commit(repo, {"config/settings.py": SETTINGS})
    else:
        _commit(repo, {"config/settings.py": SETTINGS})
        git(repo, "branch", "-m", "elsewhere")
    with pytest.raises(look.LookError, match="several databases") as refused:
        look.app_sql(repo, "SELECT 1")
    assert "the code names" not in str(refused.value)


def test_run_db_wins_over_the_code(repo, data):
    _renamed(data)
    _commit(repo, {"config/settings.py": SETTINGS})
    _with_run(repo, 'db = "tabi.sqlite3"\n')
    assert look.app_sql(repo, "SELECT words FROM asks") == "words\nnot this"


@pytest.mark.parametrize(
    "line",
    ["myapp.sqlite", "my-app.sqlite", "app.sqlite3", "app.sqlite-journal", "app.sqlite.bak"],
)
def test_a_longer_file_name_does_not_name_a_database(repo, data, line):
    _app_db(data / "app.sqlite", "not this")
    _app_db(data / "live.db")
    _commit(repo, {"settings.py": f'NAME = "{line}"\n'})
    with pytest.raises(look.LookError, match="several databases"):
        look.app_sql(repo, "SELECT 1")
    _commit(repo, {"compose.yaml": "DATABASE_URL: sqlite:////data/app.sqlite.\n"})
    assert look.app_sql(repo, "SELECT words FROM asks").startswith("words\nnot this\n")


@pytest.mark.parametrize("name", ["../x.sqlite3", "a/x.sqlite3", "/etc/x.db", "..", "x..db", 5])
def test_run_db_is_a_bare_file_name(repo, data, name):
    _with_run(repo, f"db = {json.dumps(name)}\n")
    with pytest.raises(config.ConfigError, match=r"\[run\].*db"):
        config.project_run(repo)


@pytest.mark.parametrize(
    ("files", "db_line", "said"),
    [
        (None, "", "no such folder"),
        ([], "", "nothing"),
        (["photo.jpg"], "", "photo.jpg"),
        (["a.sqlite3", "b.db"], "", "a.sqlite3, b.db"),
        (["a.sqlite3"], 'db = "x.sqlite3"\n', "a.sqlite3"),
    ],
)
def test_no_one_database_is_one_line_naming_the_folder(repo, data, files, db_line, said):
    if files is not None:
        data.mkdir(parents=True)
        for name in files:
            (data / name).write_bytes(b"")
    _with_run(repo, db_line)
    with pytest.raises(look.LookError) as refused:
        look.app_sql(repo, "SELECT 1")
    line = str(refused.value)
    assert len(line.splitlines()) == 1 and str(data) in line and said in line
    assert data.exists() == (files is not None)
    if files is not None:
        assert sorted(p.name for p in data.iterdir()) == files


def test_a_project_without_a_stack_has_no_app_database(repo, data, monkeypatch):
    _app_db(data / "app.sqlite3")
    monkeypatch.setattr(config, "HOME", repo)  # as in Softfield itself
    with pytest.raises(look.LookError, match="`softfield look sql` alone"):
        look.app_sql(repo, "SELECT 1")
    monkeypatch.undo()
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(re.sub(r"\n\[run\]\n(.+\n)*", "", toml.read_text()))
    with pytest.raises(look.LookError) as refused:
        look.app_sql(repo, "SELECT 1")
    assert "[run]" in str(refused.value) and str(repo) in str(refused.value)
    assert len(str(refused.value).splitlines()) == 1


@pytest.mark.parametrize("end", ["", "-wal", "-shm", "-journal"])
def test_app_sql_follows_no_link_out_of_the_data_folder(repo, data, tmp_path, end):
    """Isolation: the app writes its data folder, so a link there could name any file of the
    owner's, and a look's rows go to Claude."""
    secret = _app_db(tmp_path / "elsewhere" / "secret.sqlite3", "secret")
    if end:
        _app_db(data / "app.sqlite3")
    data.mkdir(parents=True, exist_ok=True)
    (data / f"app.sqlite3{end}").symlink_to(secret)
    with pytest.raises(look.LookError) as refused:
        look.app_sql(repo, "SELECT words FROM asks")
    assert "link" in str(refused.value) or "nothing" in str(refused.value)
    _with_run(repo, 'db = "app.sqlite3"\n')
    with pytest.raises(look.LookError, match="link"):
        look.app_sql(repo, "SELECT words FROM asks")


def test_a_wal_database_without_its_shm_is_read_from_a_copy(repo, data, temp):
    """Opened where it is, SQLite would make the -shm in the app's folder (ADR 56 item 3)."""
    _left_behind(data, shm=False)
    before = _held(data)
    assert look.app_sql(repo, "SELECT words FROM asks") == "words\nLille"
    assert _held(data) == before
    assert not list(temp.iterdir())


def test_a_closed_wal_database_gains_no_file(repo, data, temp):
    path = _app_db(data / "app.sqlite3")
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.close()
    before = _held(data)
    assert list(before) == ["app.sqlite3"]
    assert look.app_sql(repo, "SELECT words FROM asks") == "words\nLille"
    assert _held(data) == before
    assert not list(temp.iterdir())


def test_a_database_sqlite_cannot_open_read_only_is_read_from_a_copy(repo, data, temp, monkeypatch):
    """Stampu's files may belong to its container's user: here the -shm can't be opened."""
    path = _left_behind(data, shm=True)
    Path(f"{path}-shm").chmod(0)
    copies: list[list[str]] = []
    cleanup = tempfile.TemporaryDirectory.__exit__

    def seen(self, *exc):
        copies.append(sorted(p.name for p in Path(self.name).iterdir()))
        return cleanup(self, *exc)

    monkeypatch.setattr(tempfile.TemporaryDirectory, "__exit__", seen)
    before = _held(data)
    assert look.app_sql(repo, "SELECT words FROM asks") == "words\nLille"
    assert copies and "app.sqlite3-wal" in copies[0]
    assert not list(temp.iterdir())
    with pytest.raises(look.LookError, match="the query was refused"):
        look.app_sql(repo, "DELETE FROM asks")
    assert len(copies) == 2 and not list(temp.iterdir())
    assert _held(data) == before


@pytest.mark.parametrize("made", ["unreadable", "not a database"])
def test_an_app_file_that_cannot_be_read_is_one_plain_line(repo, data, temp, made):
    data.mkdir(parents=True)
    path = data / "app.sqlite3"
    path.write_bytes(b"not a database, whatever its name says " * 20)
    if made == "unreadable":
        path.chmod(0)
    with pytest.raises(look.LookError) as refused:
        look.app_sql(repo, "SELECT 1")
    assert len(str(refused.value).splitlines()) == 1 and str(path) in str(refused.value)
    assert not list(temp.iterdir())


# --- look page --------------------------------------------------------------------------------


def test_text_keeps_a_pages_words_and_drops_its_tags_scripts_and_styles():
    html = (
        "<html><head><title>Desk</title><style>p { color: red }</style>"
        "<script>var hidden = 1 < 2;</script></head>"
        "<body><h1>Your   desk</h1>\n\n\n\n<p>One <b>bold</b>\n word &amp; more</p>"
        "<template><p>unseen</p></template><ul><li>a</li><li>b</li></ul></body></html>"
    )
    assert look.text(html) == "Desk\nYour desk\nOne bold word & more\na\nb"


def _body(out: str) -> str:
    """A look's page without its last line, which says how long the answer took."""
    body, _, last = out.rpartition("\n")
    assert re.fullmatch(r"\(answered in \d+\.\d\d s\)", last), last
    return body


@pytest.mark.parametrize("address", ["/planning", "/line/live"])
def test_page_ends_with_how_long_the_answer_alone_took(db, monkeypatch, address):
    """F324 D1: the clock stands still except inside the app's answer and, to show that isn't
    counted, while the app is built."""
    from fastapi.testclient import TestClient

    from factory_dashboard import app

    now = [100.0]
    get, create_app = TestClient.get, app.create_app

    def slow_get(self, *args, **kwargs):
        now[0] += 1.234
        return get(self, *args, **kwargs)

    def slow_create(*args, **kwargs):
        now[0] += 50.0
        return create_app(*args, **kwargs)

    monkeypatch.setattr(time, "perf_counter", lambda: now[0])
    monkeypatch.setattr(TestClient, "get", slow_get)
    monkeypatch.setattr(app, "create_app", slow_create)
    out = look.page(db, PROJECT, address)
    assert out.splitlines()[-1] == "(answered in 1.23 s)"
    assert out.count("(answered in") == 1


def test_page_prints_the_desks_words_with_no_tag_or_script(db):
    out = look.page(db, PROJECT, "/planning")
    assert "Seeds, not asked about yet" in out and "Parallel developers" in out
    assert not re.search(r"<[a-zA-Z/!]", out)
    assert "htmx" not in out and "function" not in out and "{" not in out
    assert "\n\n" not in out and not [line for line in out.splitlines() if line != line.strip()]


def test_page_prints_the_floors_data_as_json(db):
    floor = json.loads(_body(look.page(db, PROJECT, "/line/live")))
    assert isinstance(floor, dict) and floor
    assert isinstance(json.loads(_body(look.page(db, PROJECT, "/line/replay"))), dict)


def test_page_follows_a_pages_own_redirect(db):
    assert _body(look.page(db, PROJECT, "/line")) == _body(look.page(db, PROJECT, "/"))


def test_page_cuts_a_long_page_and_says_so(db, monkeypatch):
    whole = _body(look.page(db, PROJECT, "/planning"))
    monkeypatch.setattr(look, "MAX_PAGE", 100)
    out = _body(look.page(db, PROJECT, "/planning"))
    total = len(whole)
    assert out == f"{whole[:100]}\n(cut: characters 0 to 100 of {total}; go on with --from 100)"


# A page of our own: the words and sections are known, and no file of the owner's is read.
_SECTIONS = """<html><head><title>Memory</title><script id="in-script">var a;</script></head><body>
<p>Known range of things</p>
<section id="part-yours"><h2>Yours</h2><div>owner.md</div></section>
<div>known   RANGE</div>
<section id="part-project"><h2>The project's</h2><p>project.md</p>
<p>Known range, here</p><p>Known range</p></section>
<p>before <span id="mid">the middle</span> after</p>
<div id="twice">first</div><div id="twice">second</div>
<template><div id="in-template">unseen</div></template>
<p>The end</p></body></html>"""


def _serve(monkeypatch, body: str, kind: str = "text/html") -> None:
    """The dashboard answers every GET with ``body``."""
    import httpx
    from fastapi.testclient import TestClient

    def get(self, url, **kwargs):
        return httpx.Response(200, headers={"content-type": kind}, content=body.encode())

    monkeypatch.setattr(TestClient, "get", get)


def _look(db: Path, address: str = "/memory", start: str | None = None) -> str:
    return _body(look.page(db, PROJECT, address, start))


def _from_line(line: str) -> str:
    """The sample page from its first line that is exactly ``line`` to its end, as a look
    prints it."""
    whole = look.text(_SECTIONS)
    lines = whole.split("\n")
    rest = "\n".join(lines[lines.index(line) :])
    at = len(whole) - len(rest)
    return f"{rest}\n(characters {at} to {len(whole)} of {len(whole)})"


@pytest.mark.parametrize("size", [1, 7, 40])
def test_following_each_from_gives_back_the_whole_page(db, monkeypatch, size):
    _serve(monkeypatch, _SECTIONS)
    whole = look.text(_SECTIONS)
    monkeypatch.setattr(look, "MAX_PAGE", size)
    got, start = "", None
    while True:
        part, _, note = _look(db, start=start).rpartition("\n")
        got += part
        cut = re.fullmatch(
            rf"\(cut: characters (\d+) to (\d+) of {len(whole)}; go on with --from (\d+)\)", note
        )
        if not cut:
            break
        assert cut[1] == (start or "0") and cut[2] == cut[3]
        start = cut[3]
    assert note == f"(characters {start} to {len(whole)} of {len(whole)})"
    assert got == whole


def test_a_page_printed_whole_has_no_position_line(db, monkeypatch):
    _serve(monkeypatch, _SECTIONS)
    assert _look(db) == _look(db, start="0") == look.text(_SECTIONS)


def test_from_words_prefers_the_exact_line_whatever_its_case(db, monkeypatch):
    _serve(monkeypatch, _SECTIONS)
    assert _look(db, start="Known Range") == _from_line("known RANGE")


def test_from_words_falls_back_to_the_first_line_that_begins_with_them(db, monkeypatch):
    _serve(monkeypatch, _SECTIONS)
    # four lines begin with these words, and none is exactly them
    assert _look(db, start="known ran") == _from_line("Known range of things")


@pytest.mark.parametrize(
    ("section", "line"),
    [
        ("part-yours", "Yours"),
        ("part-project", "The project's"),
        ("mid", "before the middle after"),
        ("twice", "first"),
    ],
)
def test_a_section_starts_at_its_elements_first_line(db, monkeypatch, section, line):
    _serve(monkeypatch, _SECTIONS)
    assert _look(db, f"/memory#{section}") == _from_line(line)


def test_a_section_is_cut_like_a_page(db, monkeypatch):
    _serve(monkeypatch, _SECTIONS)
    whole = look.text(_SECTIONS)
    at = whole.index("Yours")
    monkeypatch.setattr(look, "MAX_PAGE", 10)
    assert _look(db, "/memory#part-yours") == (
        f"{whole[at : at + 10]}\n"
        f"(cut: characters {at} to {at + 10} of {len(whole)}; go on with --from {at + 10})"
    )


def test_from_words_are_looked_for_from_the_section_on(db, monkeypatch):
    _serve(monkeypatch, _SECTIONS)
    assert _look(db, "/memory#part-project", "known range") == _from_line("Known range")


def test_from_a_number_decides_alone_whatever_the_section(db, monkeypatch):
    _serve(monkeypatch, _SECTIONS)
    assert _look(db, "/memory#part-project", "3") == _look(db, start="3")


def test_a_number_works_on_json(db, monkeypatch):
    _serve(monkeypatch, '{"a": 12345}', "application/json")
    assert _look(db, "/line/live", "6") == "12345}\n(characters 6 to 12 of 12)"


@pytest.mark.parametrize(
    ("address", "start", "said"),
    [
        ("/memory#nowhere", None, "#nowhere"),
        ("/memory#nowhere", "3", "#nowhere"),
        ("/memory#in-script", None, "#in-script"),
        ("/memory#in-template", None, "#in-template"),
        ("/memory#", None, "#"),
        ("/memory", "no such words", "no such words"),
        ("/memory#part-project", "Yours", "part-project"),
        ("/memory", "", "empty"),
        ("/memory", "  ", "empty"),
        ("/memory", "{total}", "{total} characters"),
        ("/memory", "999999", "{total} characters"),
    ],
)
def test_a_start_that_is_not_there_is_one_plain_line(db, monkeypatch, address, start, said):
    _serve(monkeypatch, _SECTIONS)
    total = len(look.text(_SECTIONS))
    start = start if start is None else start.format(total=total)
    with pytest.raises(look.LookError) as refused:
        look.page(db, PROJECT, address, start)
    line = str(refused.value)
    assert len(line.splitlines()) == 1 and said.format(total=total) in line


def test_a_section_of_a_json_address_is_refused(db):
    with pytest.raises(look.LookError, match="#part-project"):
        look.page(db, PROJECT, "/line/live#part-project")


@pytest.mark.parametrize(
    "address", ["/nowhere", "planning", "//example.com/planning", "http://example.com/"]
)
def test_page_on_an_unknown_address_is_one_plain_line(db, address):
    with pytest.raises(look.LookError) as refused:
        look.page(db, PROJECT, address)
    assert len(str(refused.value).splitlines()) == 1


def test_page_on_a_missing_database_says_so(tmp_path):
    with pytest.raises(look.LookError, match="no metrics database at"):
        look.page(tmp_path / "none.sqlite", PROJECT, "/")


def _routes() -> list[tuple[str, set[str]]]:
    """Every route of the dashboard as (path, methods): the app's own and each page module's
    router's, so a page added later is here without being listed."""
    import factory_dashboard
    from factory_dashboard.app import create_app

    found = list(create_app(Path("unused"), PROJECT).routes)
    for info in pkgutil.iter_modules(factory_dashboard.__path__):
        module = importlib.import_module(f"factory_dashboard.{info.name}")
        found += getattr(getattr(module, "router", None), "routes", [])
    return [
        (route.path, set(route.methods))  # type: ignore[attr-defined]
        for route in found
        if getattr(route, "methods", None)
    ]


def _get_addresses() -> list[str]:
    """Every GET route of the dashboard, a ``{parameter}`` filled with a value of the fixture."""
    values = {
        "run_dir": "20260930-100000",
        "ticket_id": "f1-01-first",
        "name": PROJECT,
        "job_id": "1",
        "thread": "f6",
        "path:path": ".softfield/cards/f6-mockup/desk.html",
        "id": "adr-20",
        "request_id": "1",
        "key": "f1",
        "file": "after-phone-1.png",
        "file_id": "1",
        "monday": "2026-09-28",
    }
    return [
        re.sub(r"\{([^}]+)\}", lambda m: values[m[1]], path)
        for path, methods in _routes()
        if "GET" in methods
    ]


def test_only_the_request_and_app_routes_are_not_a_get():
    """`look page` only ever sends a GET, and the dashboard's writes are POSTs: a request row,
    and an app's Run and Stop (ADR 46 item 6)."""
    others = {(path, method) for path, methods in _routes() for method in methods - {"GET", "HEAD"}}
    assert others == {
        ("/requests", "POST"),
        ("/projects/{name}/run", "POST"),
        ("/projects/{name}/stop", "POST"),
    }


def test_no_get_route_of_the_dashboard_writes(db, tmp_path):
    """ADR 28 item 1: opening any page changes nothing, in the database or beside it."""
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.add_request(conn, project, "pause", None, None, "2026-10-02T12:00:00+00:00")
    finally:
        conn.close()
    addresses = _get_addresses()
    assert {"/", "/planning", "/planning/f6", "/requests/1", "/line/live"} <= set(addresses)
    before = db.read_bytes()
    opened = 0
    for address in addresses:
        try:
            look.page(db, PROJECT, address)
            opened += 1
        except look.LookError:
            pass  # a page the fixture doesn't hold: its answer wrote nothing either
        assert db.read_bytes() == before, address
    assert opened >= 15
    assert sorted(p.name for p in tmp_path.iterdir()) == ["db"]


# --- look disk --------------------------------------------------------------------------------


@pytest.fixture(autouse=True)
def docker_df(monkeypatch) -> list[stacks.Result]:
    """No test runs Docker: ``_docker`` answers with the last result put in this list, at first
    a machine without Docker."""
    answers = [stacks.Result(127, "", "docker is not installed on this machine")]
    monkeypatch.setattr(stacks, "_docker", lambda args, cwd, env, log=None: answers[-1])
    return answers


def test_disk_shows_dockers_space_when_docker_answers(tmp_path, docker_df):
    def out() -> list[str]:
        return look.disk(
            tmp_path / "m", tmp_path / "b", tmp_path / "r", tmp=tmp_path / "t",
            proc=tmp_path / "noproc", uid=1, user="sam",
        ).splitlines()  # fmt: skip

    without = out()
    table = [
        "TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE",
        "Images          247       4         121.4GB   58.05GB (47%)",
        "Build Cache     1067      0         76.45GB   42.65GB",
    ]
    docker_df.append(stacks.Result(0, "\n".join(table) + "\n", ""))
    shown = out()
    assert [line for line in shown if line not in without] == [
        "Docker's space:",
        *("  " + t for t in table),
    ]
    assert shown[-1] == without[-1] == "deleted files still held open: none"


def _fill(path: Path, nbytes: int) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x" * nbytes)
    return path


def test_disk_sizes_each_place_and_the_factorys_parts_of_tmp(tmp_path):
    tmp = tmp_path / "tmp"
    _fill(tmp / "softfield-1000" / "1-1" / "a", 2_000_000)
    _fill(tmp / "pytest-of-sam" / "pytest-3" / "b", 1_000_000)
    _fill(tmp / "org.chromium.Chromium.x" / "c", 500_000)
    _fill(tmp / "tmpabc.sqlite", 300_000)
    _fill(tmp / "someone-elses" / "d", 4_000_000)
    _fill(tmp_path / "bench" / "e", 10_000)
    _fill(tmp_path / "runs" / "f", 20_000)
    db = _fill(tmp_path / "m.sqlite", 30_000)
    _fill(tmp_path / "m.sqlite-wal", 40_000)
    _fill(tmp_path / "shm" / "softfield-1000" / "1-2" / "g", 3_000_000)
    out = look.disk(
        db, tmp_path / "bench", tmp_path / "runs", tmp=tmp, shm=tmp_path / "shm",
        proc=tmp_path / "noproc", uid=1000, user="sam",
    )  # fmt: skip
    lines = {line[:32].strip(): line for line in out.splitlines()}
    in_memory = f"{tmp_path / 'shm' / 'softfield-1000'} (memory) 3.0 MB, 1 files"
    assert in_memory in out.splitlines()
    assert "7.8 MB, 5 files" in lines[look.TMP_LABEL]
    assert "2.0 MB, 1 files" in lines["softfield-1000"]
    assert "1.0 MB, 1 files" in lines["pytest-of-sam"]
    assert "0.5 MB, 1 files" in lines["Chromium temp folders"]
    assert "0.3 MB, 1 files" in lines["tmp*.sqlite databases"]
    assert "0.0 MB, 0 files" in lines["Playwright folders"]
    assert "someone-elses" not in out
    assert "0.0 MB, 1 files" in lines["the bench folder"]
    assert "0.0 MB, 1 files" in lines[".softfield/var/runs/"]
    assert "0.0 MB, 1 files" in lines["the metrics database"]
    assert "0.0 MB, 1 files" in lines["its write-ahead log (-wal)"]
    assert "none" in out.splitlines()[-1]


def test_disk_reads_a_missing_folder_as_zero_and_skips_what_it_cannot_read(tmp_path):
    tmp = tmp_path / "tmp"
    _fill(tmp / "pytest-of-sam" / "ok", 1000)
    locked = tmp / "pytest-of-sam" / "locked"
    _fill(locked / "hidden", 1000)
    locked.chmod(0)
    try:
        out = look.disk(
            tmp_path / "none.sqlite", tmp_path / "nobench", tmp_path / "noruns", tmp=tmp,
            proc=tmp_path / "noproc", uid=1000, user="sam",
        )  # fmt: skip
    finally:
        locked.chmod(0o700)
    lines = {line[:32].strip(): line for line in out.splitlines()}
    for place in ("the bench folder", ".softfield/var/runs/", "the metrics database"):
        assert lines[place].endswith("0.0 MB, 0 files")
    assert lines["pytest-of-sam"].endswith("0.0 MB, 1 files")  # the locked folder is skipped


def test_disk_lists_deleted_files_held_open_largest_first(tmp_path):
    proc = tmp_path / "proc"
    for pid, command, nbytes in ((11, "small", 100), (22, "big", 5_000_000)):
        (proc / str(pid) / "fd").mkdir(parents=True)
        (proc / str(pid) / "comm").write_text(command + "\n")
        gone = _fill(tmp_path / f"{command} (deleted)", nbytes)
        (proc / str(pid) / "fd" / "3").symlink_to(gone)
        (proc / str(pid) / "fd" / "4").symlink_to(tmp_path)  # not deleted
    (proc / "self").mkdir()  # not a pid
    out = look.disk(
        tmp_path / "m.sqlite", tmp_path / "b", tmp_path / "r", tmp=tmp_path / "t", proc=proc,
        uid=Path(proc).stat().st_uid, user="sam",
    )  # fmt: skip
    held = out.splitlines()[-3:]
    assert held[0] == "deleted files still held open: 2, largest first"
    assert "pid 22  big" in held[1] and "5.0 MB" in held[1]
    assert "pid 11  small" in held[2]


def test_disk_counts_a_file_held_by_two_processes_once(tmp_path):
    """Chrome's processes share a memory file: counted per process, it looked many times bigger."""
    proc = tmp_path / "proc"
    gone = _fill(tmp_path / "shared (deleted)", 5_000_000)
    for pid in (11, 22):
        (proc / str(pid) / "fd").mkdir(parents=True)
        for fd in ("3", "4"):
            (proc / str(pid) / "fd" / fd).symlink_to(gone)
    out = look.disk(
        tmp_path / "m", tmp_path / "b", tmp_path / "r", tmp=tmp_path / "t", proc=proc,
        uid=proc.stat().st_uid, user="sam",
    )  # fmt: skip
    assert "deleted files still held open: 1, largest first" in out.splitlines()


def test_disk_says_what_files_take_on_the_disk_not_their_length(tmp_path):
    """A million small files take far more than their length, and a sparse file far less."""
    small = tmp_path / "small"
    for n in range(300):
        _fill(small / f"{n % 10}" / str(n), 1)
    (tmp_path / "runs").mkdir()
    sparse = tmp_path / "runs" / "sparse"
    sparse.touch()
    os.truncate(sparse, 5_000_000)
    takes = sum(p.lstat().st_blocks for p in (small, *small.rglob("*"))) * 512
    assert takes >= 300  # the length alone
    out = look.disk(
        tmp_path / "m", small, tmp_path / "runs", tmp=tmp_path / "t", proc=tmp_path / "noproc",
        uid=1, user="sam",
    )  # fmt: skip
    lines = {line[:32].strip(): line for line in out.splitlines()}
    assert lines["the bench folder"].endswith(f"{takes / 1e6:.1f} MB, 300 files")
    assert lines[".softfield/var/runs/"].endswith("0.0 MB, 1 files")


def test_disk_caps_the_deleted_files_listed_and_counts_the_rest(tmp_path, monkeypatch):
    monkeypatch.setattr(look, "MAX_HELD", 1)
    proc = tmp_path / "proc"
    for pid, nbytes in ((11, 100), (22, 5_000_000), (33, 2_000_000)):
        (proc / str(pid) / "fd").mkdir(parents=True)
        gone = _fill(tmp_path / f"g{pid} (deleted)", nbytes)
        (proc / str(pid) / "fd" / "3").symlink_to(gone)
    out = look.disk(
        tmp_path / "m", tmp_path / "b", tmp_path / "r", tmp=tmp_path / "t", proc=proc,
        uid=proc.stat().st_uid, user="sam",
    )  # fmt: skip
    assert out.splitlines()[-3:] == [
        "deleted files still held open: 3, largest first",
        "      5.0 MB  pid 22  ?",
        "  (and 2 more, 2.0 MB)",
    ]


def test_disk_writes_nothing(tmp_path):
    _fill(tmp_path / "tmp" / "pytest-of-sam" / "a", 10)
    before = sorted(p.as_posix() for p in tmp_path.rglob("*"))
    look.disk(
        tmp_path / "m", tmp_path / "b", tmp_path / "r", tmp=tmp_path / "tmp", uid=1, user="sam"
    )
    assert sorted(p.as_posix() for p in tmp_path.rglob("*")) == before


# F305: what is written, not what is left, wears an SSD; /proc/diskstats counts it since boot
_DISKSTATS = """\
 259       0 nvme0n1 100 0 2000 50 300 0 {nvme} 900 0 400 950 0 0 0 0
 259       1 nvme0n1p1 10 0 200 5 30 0 999999999 90 0 40 95 0 0 0 0
   8       0 sda 5 0 100 1 2 0 {sda} 3 0 4 5
   8       1 sda1 5 0 100 1 2 0 888888888 3 0 4 5
   7       0 loop0 5 0 100 1 2 0 777777777 3 0 4 5
 252       0 zram0 5 0 100 1 2 0 666666666 3 0 4 5
   1       0 ram0 5 0 100 1 2 0 555555555 3 0 4 5
 253       0 dm-0 5 0 100 1 2 0 444444444 3 0 4 5
"""


def _machine(tmp_path: Path, nvme: int, sda: int, hours: float = 48.0) -> tuple[Path, Path]:
    """A sample /proc (diskstats, uptime) and /sys/class/block, sectors written per disk."""
    proc, block = tmp_path / "proc", tmp_path / "block"
    proc.mkdir(exist_ok=True)
    (proc / "diskstats").write_text(_DISKSTATS.format(nvme=nvme, sda=sda))
    (proc / "uptime").write_text(f"{hours * 3600:.2f} 1234.56\n")
    for name in ("nvme0n1", "nvme0n1p1", "sda", "sda1", "loop0", "zram0", "ram0", "dm-0"):
        (block / name).mkdir(parents=True, exist_ok=True)
    for name in ("nvme0n1p1", "sda1"):
        (block / name / "partition").write_text("1\n")
    return proc, block


def test_written_counts_whole_disks_only_in_bytes(tmp_path):
    proc, block = _machine(tmp_path, nvme=200_000_000, sda=2_000_000)
    assert look.written(proc, block) == {"nvme0n1": 200_000_000 * 512, "sda": 2_000_000 * 512}


def test_written_of_an_unreadable_diskstats_is_nothing(tmp_path):
    assert look.written(tmp_path / "noproc", tmp_path / "noblock") == {}


def test_disk_ends_with_what_each_whole_disk_wrote_since_boot(tmp_path):
    proc, block = _machine(tmp_path, nvme=200_000_000, sda=2_000_000, hours=48.0)
    out = look.disk(
        tmp_path / "m", tmp_path / "b", tmp_path / "r", tmp=tmp_path / "t", proc=proc,
        block=block, uid=1, user="sam",
    )  # fmt: skip
    # 200M sectors × 512 = 102.4 GB in 48 h: 51.2 GB a day
    assert out.splitlines()[-2:] == [
        f"{'nvme0n1 written since boot':32} 102.4 GB in 48.0 hours, 51.2 GB a day",
        f"{'sda written since boot':32} 1.0 GB in 48.0 hours, 0.5 GB a day",
    ]
    for skipped in ("nvme0n1p1", "sda1", "loop0", "zram0", "ram0", "dm-0"):
        assert skipped not in out


def test_check_all_ends_with_what_the_machine_wrote_while_it_ran(repo: Path, monkeypatch):
    from runner import checks

    counters = iter([{"nvme0n1": 1_000_000_000, "sda": 5}, {"nvme0n1": 4_500_000_000, "sda": 5}])
    monkeypatch.setattr(look, "written", lambda *a, **k: next(counters))
    monkeypatch.setattr(checks, "_exec", lambda repo, args, timeout: (0, ""))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    text = checks.render(checks.check_all(repo, 60))
    assert text.rstrip().splitlines()[-2:] == [
        "check-all: OK",
        "wrote 3.5 GB to disk while it ran (the whole machine's writes)",
    ]


def test_check_all_without_diskstats_says_nothing_of_writes(repo: Path, monkeypatch):
    from runner import checks

    monkeypatch.setattr(look, "written", lambda *a, **k: {})
    monkeypatch.setattr(checks, "_exec", lambda repo, args, timeout: (0, ""))
    monkeypatch.setattr(checks, "_i18n_problems", lambda repo, timeout: [])
    text = checks.render(checks.check_all(repo, 60))
    assert text.rstrip().endswith("check-all: OK")


def test_a_test_repo_holds_no_sample_hooks(tmp_path):
    """F175: a run makes thousands of repos; each copied git's template (fifteen sample
    hooks) and /tmp/pytest-of-<user> grew past a million files."""
    git(tmp_path, "init", "-q", "-b", "main")
    assert not list((tmp_path / ".git" / "hooks").glob("*"))


# --- the command ------------------------------------------------------------------------------


@pytest.fixture
def in_repo(repo, monkeypatch, machine):
    """The temporary repo as the command's, its metrics database under its ``var/``."""
    toml = (cli._repo() / ".softfield" / "project.toml").read_text()
    test_db = (repo / "var" / "factory-metrics.sqlite").as_posix()
    metrics_db = f'\n[metrics]\ndb = "{test_db}"\n'  # over the machine's real one
    # the project is its folder's name
    toml = re.sub(r'^name = ".*"\n', "", toml, count=1, flags=re.M)
    (repo / ".softfield" / "project.toml").write_text(toml + metrics_db)
    monkeypatch.chdir(repo)
    conn = metrics.open_db(repo / "var" / "factory-metrics.sqlite")
    try:
        project = metrics.upsert_project(conn, repo.name, repo=str(repo))
        metrics.upsert_milestone(conn, project, "f9-parallel", title="Parallel work", state="idea")
        metrics.add_request(conn, project, "pause", None, None, "2026-10-02T12:00:00+00:00")
    finally:
        conn.close()
    return repo


def test_the_command_prints_a_select_and_a_page(in_repo, capsys):
    assert cli.main(["look", "sql", "SELECT key, title FROM milestones"]) == 0
    assert capsys.readouterr().out == "key\ttitle\nf9-parallel\tParallel work\n"
    assert cli.main(["look", "page", "/planning"]) == 0
    out = capsys.readouterr().out
    assert "Parallel work" in out and "<" not in out


def test_the_command_starts_a_page_from_words_or_a_number(in_repo, capsys):
    assert cli.main(["look", "page", "/planning", "--from", "0"]) == 0
    whole = _body(capsys.readouterr().out.removesuffix("\n"))
    assert cli.main(["look", "page", "/planning", "--from", "Parallel work"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("Parallel work") and "(characters " in out
    at = whole.index("Parallel work")
    assert cli.main(["look", "page", "/planning", "--from", str(at)]) == 0
    assert capsys.readouterr().out.startswith("Parallel work")


@pytest.mark.parametrize(
    ("argv", "said"),
    [
        (["sql", "DELETE FROM milestones"], "not authorized"),
        (["sql", "SELECT * FROM unknown_table"], "no such table"),
        (["page", "/nowhere"], "no page at /nowhere"),
    ],
)
def test_the_command_fails_with_one_plain_line(in_repo, capsys, argv, said):
    assert cli.main(["look", *argv]) == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert said in captured.err and len(captured.err.splitlines()) == 1


def test_the_command_reads_the_apps_database_with_app(
    in_repo, capsys, monkeypatch, tmp_path_factory
):
    monkeypatch.setattr(stacks, "SHARE", tmp_path_factory.mktemp("share"))
    assert cli.main(["look", "sql", "--app", "SELECT 1"]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and "[run]" in captured.err
    assert len(captured.err.splitlines()) == 1
    _with_run(in_repo)
    stack = stacks.stack_for(in_repo)
    assert stack
    _app_db(stack.data / "stampu.sqlite3")
    assert cli.main(["look", "sql", "--app", "SELECT words FROM asks"]) == 0
    assert capsys.readouterr().out == "words\nLille\n"
    assert cli.main(["look", "sql", "--app", "DELETE FROM asks"]) == 1
    assert "not authorized" in capsys.readouterr().err


@pytest.fixture
def two_projects(in_repo, monkeypatch, tmp_path_factory) -> Path:
    """The current project and travel-companion, both with an app database, registered in a
    temporary machine metrics database, with a forgotten project and an archived one."""
    monkeypatch.setattr(stacks, "SHARE", tmp_path_factory.mktemp("share"))
    machine_db: Path = tmp_path_factory.mktemp("machine") / "factory-metrics.sqlite"
    machine = tmp_path_factory.mktemp("machine-file") / "factory.toml"
    text = Path(os.environ["SOFTFIELD_CONFIG"]).read_text()
    machine.write_text(re.sub(r"(?m)^db = .*$", f'db = "{machine_db.as_posix()}"', text, count=1))
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    assert config.machine_metrics_db() == machine_db

    other = tmp_path_factory.mktemp("other") / "travel-companion"
    (other / ".softfield").mkdir(parents=True)
    (other / ".softfield" / "project.toml").write_text('[project]\nname = "travel-companion"\n')
    _with_run(other)
    _with_run(in_repo)
    for repo, word in ((in_repo, "here"), (other, "Lille")):
        stack = stacks.stack_for(repo)
        assert stack
        _app_db(stack.data / "app.sqlite3", word)
    conn = metrics.open_db(machine_db)
    try:
        metrics.upsert_project(conn, in_repo.name, repo=str(in_repo))
        metrics.upsert_project(conn, "travel-companion", repo=str(other))
        metrics.upsert_project(conn, "old-shelf", repo=str(other))
        metrics.upsert_project(conn, "gone-away", repo=str(other))
        with conn:
            for name, paused in (("old-shelf", metrics.ARCHIVED), ("gone-away", metrics.FORGOTTEN)):
                conn.execute("UPDATE projects SET paused = ? WHERE name = ?", (paused, name))
    finally:
        conn.close()
    return machine_db


_WORDS = "SELECT words FROM asks"


@pytest.mark.parametrize(
    ("argv", "word"),
    [
        (["--app", "travel-companion", _WORDS], "Lille"),
        ([_WORDS, "--app", "travel-companion"], "Lille"),
        (["--app=travel-companion", _WORDS], "Lille"),
        (["--app", "old-shelf", _WORDS], "Lille"),  # archived: its data is still there
        (["--app", _WORDS], "here"),
        ([_WORDS, "--app"], "here"),
    ],
)
def test_app_takes_a_projects_name(two_projects, capsys, argv, word):
    """F348 D1: `--app` takes an optional name; with no query, its word is the query."""
    before = two_projects.read_bytes()
    assert cli.main(["look", "sql", *argv]) == 0
    assert capsys.readouterr().out == f"words\n{word}\n"
    assert two_projects.read_bytes() == before


@pytest.mark.parametrize("name", ["travel", "gone-away", ""])
def test_app_with_a_name_it_doesnt_know_lists_the_names(two_projects, in_repo, capsys, name):
    assert cli.main(["look", "sql", "--app", name, _WORDS]) == 1
    captured = capsys.readouterr()
    assert captured.out == "" and len(captured.err.splitlines()) == 1
    known = captured.err.split("the projects are: ")[1].strip().split(", ")
    assert sorted(known) == sorted([in_repo.name, "travel-companion", "old-shelf"])


def test_another_projects_app_is_only_read(two_projects, capsys):
    assert cli.main(["look", "sql", "--app", "travel-companion", "DELETE FROM asks"]) == 1
    assert "not authorized" in capsys.readouterr().err
    assert cli.main(["look", "sql", "--app", "travel-companion", _WORDS]) == 0
    assert capsys.readouterr().out == "words\nLille\n"


@pytest.mark.parametrize(
    ("toml", "said"),
    [
        (None, "it has no stack"),
        ('[run]\nservice = "web"\ndb = "../x.db"\n', "db is a file's name"),
    ],
)
def test_another_project_that_cant_be_read_is_one_line(two_projects, capsys, toml, said):
    conn = metrics.open_db(two_projects)
    try:
        [row] = [r for r in metrics.projects_in_order(conn) if r.name == "travel-companion"]
    finally:
        conn.close()
    assert row.repo
    project = Path(row.repo) / ".softfield" / "project.toml"
    if toml is None:
        project.unlink()
    else:
        project.write_text(toml)
    assert cli.main(["look", "sql", "--app", "travel-companion", _WORDS]) == 1
    captured = capsys.readouterr()
    assert said in captured.err and len(captured.err.splitlines()) == 1


def test_a_named_look_without_a_machine_database_makes_none(two_projects, capsys):
    two_projects.unlink()
    assert cli.main(["look", "sql", "--app", "travel-companion", _WORDS]) == 1
    assert "no metrics database" in capsys.readouterr().err
    assert not two_projects.exists()


def test_the_command_has_only_its_two_forms(in_repo, capsys):
    for argv in (
        ["look"],
        ["look", "post", "/requests"],
        ["look", "page", "/", "--method", "POST"],
    ):
        with pytest.raises(SystemExit) as exit_:
            cli.main(argv)
        assert exit_.value.code == 2


def test_looking_applies_no_owner_request_and_changes_nothing(in_repo, capsys):
    """ADR 28 item 3: every other command applies the owner's requests first (here, a pause
    made from the dashboard). A look runs inside a job, and leaves them to the runner."""
    db = in_repo / "var" / "factory-metrics.sqlite"
    state_path = in_repo / ".softfield" / "var" / "runs" / "state.json"
    before, status = db.read_bytes(), git(in_repo, "status", "--porcelain")
    head = git(in_repo, "rev-parse", "HEAD")
    assert cli.main(["look", "sql", "SELECT kind, done FROM owner_requests"]) == 0
    assert capsys.readouterr().out == "kind\tdone\npause\tNULL\n"
    assert cli.main(["look", "page", "/"]) == 0
    assert cli.main(["look", "sql", "DELETE FROM owner_requests"]) == 1
    capsys.readouterr()
    assert db.read_bytes() == before
    assert not state_path.exists()
    assert git(in_repo, "status", "--porcelain") == status
    assert git(in_repo, "rev-parse", "HEAD") == head
    # the same request, at the next command that isn't a look
    assert cli.main(["queue", "none"]) == 1
    assert load_state(state_path).owner_pause is not None


# --- who may look (ADR 28 items 4 and 5) ------------------------------------------------------

LOOK = "Bash(softfield look:*)"


def test_the_review_job_may_look_and_is_told_so(repo, monkeypatch):
    """Allowed since f95-02, but its prompt never said so: F19's, F28's and F135's reviews
    wrote that they couldn't read the metrics database (2026-10-21)."""
    _milestone_repo(repo)
    tools: list[tuple[str, ...]] = []
    prompts: list[str] = []

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        tools.append(job.allowed_tools)
        prompts.append(job.prompt)
        out = re.search(r"Write (\S+) as:", job.prompt)
        assert out
        (repo_ / out[1]).write_text(json.dumps({"findings": [], "stop": None}))
        (repo_ / ".softfield" / "reviews").mkdir(parents=True, exist_ok=True)
        (repo_ / ".softfield" / "reviews" / "m1.md").write_text(REVIEW_DOC)
        return JobResult(ok=True, text="", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)
    monkeypatch.setattr(milestone, "run_e2e", lambda *a: GateResult("e2e", True, ""))
    assert milestone.review_milestone(_config(repo), "m1", "m1-start") == "clean"
    assert tools and all(LOOK in job for job in tools)
    assert all('`softfield look sql "<one SELECT>"`' in prompt for prompt in prompts)
    assert all("the project's app database with `--app`" in prompt for prompt in prompts)
    assert all("with `--app <project>`" in " ".join(prompt.split()) for prompt in prompts)


@pytest.mark.parametrize("thread", ["f7", "general"])
def test_the_planners_prompt_says_it_can_look_in_one_line(thread):
    prompt = planner.prompt(thread, "What is on my desk?", {})
    [line] = [line for line in prompt.splitlines() if "softfield look" in line]
    assert '`softfield look sql "<one SELECT>"`' in line
    assert "`softfield look page <address>`" in line
    assert "the project's app database with `--app`" in line
    assert "another project's with `--app <project>`" in line
    assert "look before answering what the owner sees" in line
    assert prompt.index(line) < prompt.index("What is on my desk?")
