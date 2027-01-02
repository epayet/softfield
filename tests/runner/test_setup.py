import json
import re
import shutil
import subprocess
import tomllib
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from runner import checks, cli, config, metrics, owner, prompts, setup, tools
from runner.config import load_config
from tests.runner.conftest import MACHINE, git, shell_project


def _projects(db: Path) -> list[tuple[str, str | None, int]]:
    conn = metrics.open_db(db)
    try:
        return [(p.name, p.repo, p.priority) for p in metrics.projects_in_order(conn)]
    finally:
        conn.close()


def test_init_sets_up_an_empty_folder_as_a_new_project_on_main(tmp_path, machine):
    """ADR 30 item 7: the factory's files, committed on main, the hook on, and no row for the
    project: `softfield create` adds it (F236 D1)."""
    db = tmp_path / "m.sqlite"
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "softfield", repo="/r/softfield")
        metrics.set_project_order(conn, ["softfield"])
    finally:
        conn.close()
    folder = tmp_path / "ducks"
    folder.mkdir()
    origin, written = setup.init(folder, db)
    assert origin == "new"
    for rel in (".softfield/project.toml", ".softfield/README.md", ".softfield/.gitignore"):
        assert rel in written and (folder / rel).is_file()
    for rel in ("AGENTS.md", "CLAUDE.md", "opencode.json", ".gitignore", "docs"):  # ADR 41 item 1
        assert not (folder / rel).exists()
    (folder / ".softfield/var").mkdir()
    (folder / ".softfield/var/x").write_text("x")
    (folder / "BLOCKED.md").write_text("x")
    assert git(folder, "status", "--porcelain") == ""  # neither shows in git
    (folder / ".softfield/var/x").unlink()
    (folder / ".softfield/var").rmdir()
    (folder / "BLOCKED.md").unlink()
    assert (folder / ".softfield/tasks/ready").is_dir() and (folder / ".softfield/cards").is_dir()
    assert 'name = "ducks"' in (folder / ".softfield/project.toml").read_text()
    assert 'origin = "new"' in (folder / ".softfield/project.toml").read_text()
    assert load_config(folder).project_name == "ducks"  # it loads, caps and timeouts included
    # F373 D3: a new project's end-to-end line is plain pytest, no browsers or marker
    assert config.project_checks(folder).e2e_command == ("uv", "run", "pytest", "-q")
    assert git(folder, "branch", "--show-current").strip() == "main"
    assert git(folder, "status", "--porcelain") == ""
    assert git(folder, "config", "core.hooksPath").strip() == ".softfield/hooks"
    assert (folder / ".softfield/hooks/pre-commit").stat().st_mode & 0o111
    assert _projects(db) == [("softfield", "/r/softfield", 1)]  # F236: no row until `create`
    assert _row(db, "ducks") is None


def _using(db: Path, root: Path, name: str, series: str | None) -> Path:
    """A project in the factory whose project.toml names ``series``, or none."""
    repo = root / "others" / name
    (repo / ".softfield").mkdir(parents=True)
    line = "" if series is None else f'series = "{series}"\n'
    (repo / ".softfield/project.toml").write_text(f'[project]\nname = "{name}"\n{line}')
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, name, repo=str(repo))
    finally:
        conn.close()
    return repo


def _series_of(tmp_path: Path, db: Path, name: str) -> str:
    folder = tmp_path / name
    folder.mkdir()
    setup.init(folder, db)
    data = tomllib.loads((folder / ".softfield/project.toml").read_text())
    return str(data["project"]["series"])


@pytest.mark.parametrize(
    ("name", "used", "series"),
    [
        ("hello", [], "h"),
        ("Hello", [], "h"),
        ("hello-2", ["h"], "he"),
        ("2-éclair", [], "e"),  # only the name's letters, accents off
        ("maps", [], "ma"),  # never `m`, the series of a project that names none
        ("fern", [], "fe"),  # never `f`, Softfield's
        ("hello", ["h", "he"], "a"),  # the first free letter
        ("h", ["h", "a", "b"], "c"),
        ("m", [], "a"),
        ("123", ["a"], "b"),
    ],
)
def test_init_picks_a_series_no_project_in_the_factory_uses(tmp_path, name, used, series):
    """F133 D3."""
    db = tmp_path / "m.sqlite"
    _using(db, tmp_path, "softfield", "f")
    _using(db, tmp_path, "coucou", None)
    for number, taken in enumerate(used):
        _using(db, tmp_path, f"other-{number}", taken)
    assert _series_of(tmp_path, db, name) == series


def test_init_still_picks_a_series_when_every_letter_is_taken(tmp_path):
    db = tmp_path / "m.sqlite"
    for letter in "abcdefghijklmnopqrstuvwxyz":
        _using(db, tmp_path, f"other-{letter}", letter)
    assert _series_of(tmp_path, db, "z") == "aa"


def test_a_project_whose_repo_cannot_be_read_counts_as_m_and_never_stops_init(tmp_path):
    """F133 D3, isolation: another project's missing or broken files hold nothing back, and
    nothing is written there."""
    db = tmp_path / "m.sqlite"
    gone = _using(db, tmp_path, "gone", "h")
    shutil.rmtree(gone)
    broken = _using(db, tmp_path, "broken", "h")
    (broken / ".softfield/project.toml").write_bytes(b"\xff[project\n")
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "nowhere")  # no repo
    finally:
        conn.close()
    assert _series_of(tmp_path, db, "hello") == "h"
    assert not gone.exists()
    assert (broken / ".softfield/project.toml").read_bytes() == b"\xff[project\n"


def test_a_forgotten_projects_series_is_free_again(tmp_path):
    db = tmp_path / "m.sqlite"
    _using(db, tmp_path, "old", "h")
    conn = metrics.open_db(db)
    try:
        metrics.set_project_paused(conn, "old", metrics.FORGOTTEN)
    finally:
        conn.close()
    assert _series_of(tmp_path, db, "hello") == "h"


def test_the_guides_first_card_takes_the_projects_series():
    """F133 D3, D4: `<series>1-<slug>`, its header with no area."""
    guide = setup.bootstrap().read_text(encoding="utf-8")
    both = guide.split("\n## Both\n")[1].split("\n## ")[0]
    assert "`.softfield/cards/<series>1-<slug>.md`" in both
    assert "# Milestone <SERIES>1: <title>" in both
    assert "> **State:** idea\n" in both and "**Area:**" not in both


def test_init_keeps_what_an_existing_repo_has_and_says_existing(tmp_path):
    folder = tmp_path / "shop"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    (folder / "AGENTS.md").write_text("our own rules\n")
    (folder / "app.py").write_text("X = 1\n")
    (folder / ".gitignore").write_text("node_modules/\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "init")
    origin, written = setup.init(folder, tmp_path / "m.sqlite")
    assert origin == "existing" and "AGENTS.md" not in written
    assert (folder / "AGENTS.md").read_text() == "our own rules\n"
    assert (folder / ".gitignore").read_text() == "node_modules/\n"
    assert not (folder / "CLAUDE.md").exists() and not (folder / "opencode.json").exists()
    # F312 D3: the owner's git user authors it, not a made-up runner
    assert git(folder, "log", "--format=%an", "-1").strip() == "Test"


def test_init_after_a_fresh_git_init_on_master_works_on_main(tmp_path):
    folder = tmp_path / "fresh"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "master")
    assert setup.init(folder, tmp_path / "m.sqlite")[0] == "new"
    assert git(folder, "branch", "--show-current").strip() == "main"


def _existing(tmp_path: Path, branch: str) -> Path:
    """A repo of someone's own on ``branch``, with one commit."""
    folder = tmp_path / "busy"
    folder.mkdir()
    git(folder, "init", "-q", "-b", branch)
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    (folder / "a.py").write_text("A = 1\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "init")
    return folder


@pytest.mark.parametrize("branch", ["main", "master"])
@pytest.mark.parametrize("why", ["a project already", "no branch", "commit or stash"])
def test_init_refuses_what_it_would_get_wrong(tmp_path, why, branch):
    folder = _existing(tmp_path, branch)
    if why == "a project already":
        setup.init(folder, tmp_path / "m.sqlite")
    elif why == "no branch":
        git(folder, "checkout", "-q", "--detach")
    else:
        (folder / "a.py").write_text("A = 2\n")
    before = git(folder, "rev-parse", "HEAD")
    with pytest.raises(setup.SetupError, match=why):
        setup.init(folder, tmp_path / "m.sqlite")
    assert git(folder, "rev-parse", "HEAD") == before
    assert (folder / ".softfield").exists() == (why == "a project already")


def test_init_on_another_branch_makes_it_the_projects_main(tmp_path, machine):
    """F121 D1: the repo keeps its branch, and project.toml names it."""
    folder = _existing(tmp_path, "master")
    assert setup.init(folder, tmp_path / "m.sqlite")[0] == "existing"
    text = (folder / ".softfield/project.toml").read_text()
    assert tomllib.loads(text)["project"]["main"] == "master"
    # In the commented line's place; `\b` leaves `fails_on_main` out
    assert len(re.findall(r"\bmain = ", text)) == 1
    assert config.project_main(folder) == "master"
    assert load_config(folder).project_name == "busy"
    assert git(folder, "branch", "--format=%(refname:short)").split() == ["master"]
    assert git(folder, "status", "--porcelain") == ""


def test_init_on_main_leaves_the_key_commented(tmp_path):
    folder = _existing(tmp_path, "main")
    setup.init(folder, tmp_path / "m.sqlite")
    text = (folder / ".softfield/project.toml").read_text()
    assert '# main = "main"' in text and "main" not in tomllib.loads(text)["project"]


def _no_question(question: str) -> str:
    raise AssertionError(f"no question expected: {question}")


def _as_it_was(folder: Path) -> tuple[object, ...]:
    """What a refused `init` must leave: the commit, the branches, git's status, its settings and
    exclude file, and no `.softfield` folder."""
    assert not (folder / ".softfield").exists()
    exclude = folder / ".git/info/exclude"
    return (
        git(folder, "rev-parse", "HEAD"),
        git(folder, "branch", "--format=%(refname:short)"),
        git(folder, "status", "--porcelain"),
        (folder / ".git/config").read_text(),
        exclude.read_text() if exclude.is_file() else None,
    )


@pytest.mark.parametrize("other", [None, "main", "master"])
@pytest.mark.parametrize("answer", ["y", "yes", " Y "])
def test_init_asks_before_it_takes_another_branch_and_yes_takes_it(tmp_path, other, answer):
    """F426 D1, D2: the question names the branch, where the commits land, and main or master
    when the repo has one too."""
    folder = _existing(tmp_path, "my-feature")
    if other:
        git(folder, "branch", other)
    asked: list[str] = []

    def confirm(question: str) -> str:
        assert not (folder / ".softfield").exists()  # asked before anything is written
        asked.append(question)
        return str(answer)

    setup.init(folder, tmp_path / "m.sqlite", confirm=confirm)
    [question] = asked
    assert "my-feature" in question and "factory's commits" in question
    assert question.rstrip().endswith("[y/N]")
    assert set(re.findall(r"\b(?:main|master)\b(?=\s+too)", question)) == ({other} - {None})
    text = (folder / ".softfield/project.toml").read_text()
    assert tomllib.loads(text)["project"]["main"] == "my-feature"
    assert git(folder, "branch", "--show-current").strip() == "my-feature"


@pytest.mark.parametrize("answer", ["", "n", "no", "yess", "my-feature"])
def test_anything_but_yes_refuses_and_leaves_the_repo_and_database_as_they_were(tmp_path, answer):
    """F426 D1, isolation: an old entry answered "fresh" is not deleted either."""
    db = tmp_path / "m.sqlite"
    old = _old_hello(db, metrics.FORGOTTEN)
    folder = _existing(tmp_path, "my-feature").rename(tmp_path / "hello")
    before = _as_it_was(folder)
    with pytest.raises(setup.SetupError, match=r"check your main branch out.*`softfield init`"):
        setup.init(folder, db, previous="fresh", yes=True, confirm=lambda question: answer)
    assert _as_it_was(folder) == before
    assert _row(db, "hello") == ("/r/hello", metrics.FORGOTTEN) and _row(db, "hello-1") is None
    conn = metrics.open_db(db)
    try:
        assert metrics.find_project(conn, "hello") == old
    finally:
        conn.close()


def test_without_a_terminal_another_branch_is_refused_until_main_names_it(
    tmp_path, monkeypatch, capsys
):
    """F426 D3, D5."""
    _init_env(tmp_path, monkeypatch)
    folder = _existing(tmp_path, "my-feature")
    monkeypatch.chdir(folder)
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    monkeypatch.setattr("builtins.input", _no_question)
    before = _as_it_was(folder)
    assert cli.main(["init", "--no-claude"]) == 1
    assert "`softfield init --main my-feature`" in capsys.readouterr().out
    assert _as_it_was(folder) == before
    assert cli.main(["init", "--no-claude", "--main", "my-feature"]) == 0
    assert "The factory works on my-feature." in capsys.readouterr().out
    assert config.project_main(folder) == "my-feature"


def test_in_a_terminal_the_command_asks_and_the_flag_answers(tmp_path, monkeypatch, capsys):
    _init_env(tmp_path, monkeypatch)
    busy = _existing(tmp_path, "my-feature")
    monkeypatch.chdir(busy)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    asked: list[str] = []

    def enter(question: str) -> str:
        asked.append(question)
        return ""

    monkeypatch.setattr("builtins.input", enter)
    assert cli.main(["init", "--no-claude"]) == 1
    assert len(asked) == 1 and "my-feature" in asked[0]
    assert not (busy / ".softfield").exists()
    monkeypatch.setattr("builtins.input", _no_question)
    assert cli.main(["init", "--no-claude", "--main", "my-feature"]) == 0


@pytest.mark.parametrize("stop", [EOFError, KeyboardInterrupt])
def test_stopping_at_the_branch_question_leaves_the_repo_as_it_was(
    tmp_path, monkeypatch, capsys, stop
):
    """Ctrl-D and Ctrl-C are a No too, in a line rather than a traceback."""
    _init_env(tmp_path, monkeypatch)
    folder = _existing(tmp_path, "my-feature")
    monkeypatch.chdir(folder)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)

    def stopped(question: str) -> str:
        raise stop

    monkeypatch.setattr("builtins.input", stopped)
    before = _as_it_was(folder)
    assert cli.main(["init", "--no-claude"]) == 1
    assert "softfield: stopped" in capsys.readouterr().out
    assert _as_it_was(folder) == before


@pytest.mark.parametrize(
    ("start", "named"),
    [
        ("new folder", "my-feature"),
        ("no commit yet", "my-feature"),
        ("main", "master"),
        ("my-feature", "main"),
        ("my-feature", ""),
    ],
)
def test_main_naming_another_branch_is_refused_before_anything_is_written(tmp_path, start, named):
    """F426 D3, isolation."""
    if start in ("new folder", "no commit yet"):
        folder = _hello_folder(tmp_path)
        if start == "no commit yet":
            git(folder, "init", "-q", "-b", "my-feature")
    else:
        folder = _existing(tmp_path, start)

    def state() -> list[tuple[str, bytes]]:
        return sorted(
            (str(p.relative_to(folder)), p.read_bytes() if p.is_file() else b"")
            for p in folder.rglob("*")
        )

    before = state()
    with pytest.raises(setup.SetupError, match="--main"):
        setup.init(folder, tmp_path / "m.sqlite", main=named, confirm=_no_question)
    assert state() == before


@pytest.mark.parametrize("start", ["new folder", "no commit yet", "main", "master"])
def test_init_asks_nothing_where_it_was_settled(tmp_path, start):
    """F426 D4."""
    if start in ("new folder", "no commit yet"):
        folder = _hello_folder(tmp_path)
        if start == "no commit yet":
            git(folder, "init", "-q", "-b", "my-feature")
    else:
        folder = _existing(tmp_path, start)
    setup.init(folder, tmp_path / "m.sqlite", confirm=_no_question)
    assert config.project_main(folder) == ("master" if start == "master" else "main")


def test_a_kept_project_toml_that_names_the_branch_is_not_asked_about(tmp_path):
    """F426 D4."""
    db = tmp_path / "m.sqlite"
    folder = _existing(tmp_path, "my-feature")
    setup.init(folder, db, main="my-feature")
    setup.register(folder, db, "busy", paused=metrics.FORGOTTEN)
    with pytest.raises(setup.SetupError, match="--main"):
        setup.init(folder, db, previous="continue", main="main")
    assert setup.init(folder, db, previous="keep", confirm=_no_question) == ("existing", [])


@pytest.mark.parametrize("branch", ["main", "master"])
def test_the_command_says_which_branch_the_factory_works_on(tmp_path, monkeypatch, capsys, branch):
    """F426 D5."""
    _init_env(tmp_path, monkeypatch)
    monkeypatch.chdir(_existing(tmp_path, branch))
    assert cli.main(["init", "--no-claude"]) == 0
    assert f"The factory works on {branch}." in capsys.readouterr().out
    assert cli.main(["init", "--no-claude", "--main", "other"]) == 1  # set up already (F236 D6)
    assert "--main names 'other'" in capsys.readouterr().out


def test_init_refuses_a_project_toml_kept_from_before_that_names_another_main(tmp_path):
    """A forgotten project's file stays as it is, so it must name the branch the repo is on."""
    db = tmp_path / "m.sqlite"
    folder = _existing(tmp_path, "main")
    setup.init(folder, db)
    setup.register(folder, db, "busy", paused=metrics.FORGOTTEN)
    git(folder, "branch", "-m", "master")
    with pytest.raises(setup.SetupError, match='main = "master"'):
        setup.init(folder, db, previous="keep")
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text().replace('# main = "main"', 'main = "master"'))
    git(folder, "commit", "-qam", "our main", "--no-verify")
    assert setup.init(folder, db, previous="keep") == ("existing", [])


def test_doctor_names_the_projects_main_branch(tmp_path, machine):
    db = tmp_path / "m.sqlite"
    folder = _existing(tmp_path, "master")
    setup.init(folder, db)

    def committed() -> setup.Finding:
        found = setup.doctor(folder, db, run_checks=False)
        return next(f for f in found if f.what.startswith("everything committed"))

    assert committed() == setup.Finding(True, "everything committed, on master")
    (folder / "stray.py").write_text("X = 1\n")
    assert not committed().ok
    (folder / "stray.py").unlink()
    git(folder, "checkout", "-q", "-b", "main")  # not this project's main
    assert committed() == setup.Finding(False, "everything committed, on master")


def test_a_project_on_master_with_no_python_passes_doctor(tmp_path, machine):
    """F121's proof: `init` names master, and `doctor`, `check-all` run for real among its
    checks, passes with shell commands."""
    db = tmp_path / "m.sqlite"
    folder = shell_project(tmp_path / "scripts", db)
    assert config.project_main(folder) == "master"
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text().replace('description = ""', 'description = "Scripts."'))
    (folder / ".softfield/adr/00-how-things-are.md").write_text(
        "# ADR 00: How things are\n\n- **Status:** Proposed\n"
    )
    (folder / ".softfield/cards/m1-tidy.md").write_text("# Milestone M1: Tidy\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--no-verify", "-m", "set up")
    owner.decide_adr(folder, 0, "Accepted", date(2026, 12, 24))
    found = setup.doctor(folder, db)
    assert setup.passes(found), [f.what for f in found if not f.ok]
    assert setup.Finding(True, "softfield check-all passes") in found
    assert setup.Finding(True, "everything committed, on master") in found
    (folder / "src/app.sh").write_text("echo broken\n")  # its own tests are the ones run
    git(folder, "commit", "-qam", "broken", "--no-verify")
    assert _missing_after_checks(folder, db) == ["softfield check-all passes: tests failed"]


@pytest.mark.parametrize(
    "line",
    ['lint = "npm run lint"', 'test = "npm test"', "fails_on_main = [0]", "skip_patterns = ['(']"],
)
def test_doctor_says_which_check_setting_is_broken(tmp_path, machine, line):
    """The setup writes `[checks]` by hand in any stack but Python: a mistake there is a finding,
    never a traceback from the check-all that follows."""
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text().replace("[checks]\n", f"[checks]\n{line}\n"))
    [finding] = setup.doctor(folder, db)
    assert not finding.ok and line.split()[0] in finding.what


def test_the_templates_commented_lines_are_the_defaults_and_its_example_loads(tmp_path):
    """D2 and D4: what `init` shows a project is what the runner does when a key is unset."""
    text = (setup.TEMPLATES / "project.toml").read_text(encoding="utf-8")
    python, javascript = text.split("# In JavaScript, for example")
    keys = ("lint", "fix", "test", "fix_suffixes", "test_files", "fails_on_main", "skip_patterns")
    for block in (python, javascript):
        lines = [x[2:] for x in block.splitlines() if x.startswith(tuple(f"# {k} =" for k in keys))]
        assert [x.split(" =")[0] for x in lines] == list(keys)
        (tmp_path / ".softfield").mkdir(exist_ok=True)
        (tmp_path / ".softfield/project.toml").write_text("[checks]\n" + "\n".join(lines))
        loaded = config.project_checks(tmp_path)
        assert (loaded == config.Checks()) is (block is python)


def _missing_after_checks(folder: Path, db: Path) -> list[str]:
    return [f.what for f in setup.doctor(folder, db) if f.needed and not f.ok]


def _missing(folder: Path, db: Path) -> list[str]:
    """What the web still needs: the failed checks a project waits for."""
    return [f.what for f in setup.doctor(folder, db, run_checks=False) if f.needed and not f.ok]


def test_doctor_says_what_the_web_still_needs_then_passes(tmp_path, machine):
    """ADR 30 item 8, with the owner's ADR 00 accepted in the setup session."""
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    assert _missing(folder, db) == [
        "a one-line description in [project]",
        "the idea in .softfield/seed.md",
        "ADR 00 accepted: none in .softfield/adr/",
        "a first card in .softfield/cards/",
    ]
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text().replace('description = ""', 'description = "Ducks."'))
    (folder / ".softfield/seed.md").write_text("# Seed\n\nA duck counter.\n")
    adr = "# ADR 00: Initial decisions\n\n- **Status:** Accepted (by the owner, 2026-10-14)\n"
    (folder / ".softfield/adr/00-initial.md").write_text(adr)  # written Accepted by hand
    (folder / ".softfield/cards/m1-count.md").write_text("# Milestone M1: Count\n")
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--no-verify", "-m", "set up")
    assert _missing(folder, db) == [
        "ADR 00 accepted: only `softfield accept 0` accepts it, on your yes"
    ]
    (folder / ".softfield/adr/00-initial.md").write_text(
        adr.replace("Accepted (by the owner, 2026-10-14)", "Proposed")
    )
    git(folder, "commit", "-qam", "proposed", "--no-verify")
    owner.decide_adr(folder, 0, "Accepted", date(2026, 10, 14))  # the owner's yes
    (folder / "stray.py").write_text("X = 1\n")  # untracked work fails it too
    assert _missing(folder, db) == ["everything committed, on main"]
    (folder / "stray.py").unlink()
    found = setup.doctor(folder, db, run_checks=False)
    assert setup.passes(found)  # the phone's notifications aren't set up: they don't hold it
    assert [f.ok for f in found if not f.needed] == [False, False, False]
    assert _row(db, "ducks") is None  # doctor only checks: no row, passing or not


@pytest.mark.parametrize(
    ("subject", "ok"),
    [
        ("ADR 0 accepted", True),  # since F312 D1
        ("ADR 0 accepted by the owner", True),  # before it: history is never rewritten
        ("ADR 0 accepted, by hand", False),
    ],
)
def test_adr_00_counts_as_accepted_under_the_old_and_the_new_subject(tmp_path, subject, ok):
    folder = tmp_path / "ducks"
    (folder / ".softfield/adr").mkdir(parents=True)
    adr = "# ADR 00: Initial decisions\n\n- **Status:** Accepted (by the owner, 2026-10-14)\n"
    (folder / ".softfield/adr/00-initial.md").write_text(adr)
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--no-verify", "-m", subject)
    assert setup._adr_00_finding(folder).ok is ok


def test_doctor_says_whether_the_phones_notifications_are_set_up(tmp_path, monkeypatch, capsys):
    """ADR 31 item 5, f142-03: read from the machine's `[notify] ntfy`; nothing is sent."""
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    machine = tmp_path / "factory.toml"
    machine.write_text(MACHINE.read_text())
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))

    def no_request(*args, **kwargs):
        raise AssertionError("doctor sent a request")

    monkeypatch.setattr("runner.notify._post", no_request)
    monkeypatch.setattr("urllib.request.urlopen", no_request)

    def phone() -> setup.Finding:
        return setup.doctor(folder, db, run_checks=False)[-1]  # said last

    off = phone()
    assert not off.ok
    # an installed copy has no docs/: the page's address on the web, after the command
    address = "https://github.com/epayet/softfield/blob/main/"
    command, _, steps = off.what.partition("softfield notify setup")
    assert command and address in steps
    page = steps.split(address)[1]  # to the end: nothing after the address to break the link
    assert (Path(setup.__file__).parents[1] / page).is_file()  # a moved page fails here
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text() + f'\n[metrics]\ndb = "{db}"\n')
    machine.write_text(MACHINE.read_text() + '\n[notify]\nntfy = "https://ntfy.sh/abc123"\n')
    on = phone()
    assert on.ok and "set up" in on.what and "abc123" not in on.what  # the topic is the lock
    monkeypatch.chdir(folder)
    cli.main(["doctor", "--quick"])
    assert f"ok  {on.what}" in capsys.readouterr().out


SHOTS = '\n[shots]\nprepare = "make data"\nserve = "serve --port {port}"\n'
RUN = '\n[run]\nservice = "web"\n'


def _later(folder: Path, db: Path) -> list[setup.Finding]:
    """doctor's findings for the later steps: after the checks, before the phone's."""
    found = setup.doctor(folder, db, run_checks=False)
    assert "phone" in found[-1].what
    return found[-1 - len(setup.LATER_STEPS) : -1]


def test_the_later_steps_are_one_list_with_their_adr_and_bootstrap_step():
    """F336 D1: the runner reuses it, and each step named is one the guide has."""
    assert [(s.name, s.adr) for s in setup.LATER_STEPS] == [
        ("shots", "ADR 40"),
        ("run", "ADR 48 item 7"),
    ]
    both = setup.bootstrap().read_text(encoding="utf-8").split("\n## Both\n")[1]
    for step, heading in zip(setup.LATER_STEPS, ("**Pictures", "**The stack"), strict=True):
        assert step.what
        assert f"\n{step.step}. {heading}" in both  # the step its finding points at


def test_each_table_the_setup_guide_asks_for_is_a_later_step():
    """f336-F1: a step added to the guide alone would never reach the projects set up before it.
    ``[checks]`` is no later step: a project can't join without it."""
    guide = setup.bootstrap().read_text(encoding="utf-8")
    both = guide.split("\n## Both\n")[1].split("\n## ")[0]
    assert set(re.findall(r"`\[(\w+)\]`", both)) - {"checks"} == {s.name for s in setup.LATER_STEPS}


def test_doctor_names_the_later_steps_a_project_lacks(tmp_path, machine):
    """F336 D2: said, never waited for."""
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    assert _later(folder, db) == [
        setup.Finding(
            False, "pictures for reviews ([shots], ADR 40): not set up, bootstrap step 4", False
        ),
        setup.Finding(
            False,
            "Run on the Projects page ([run], ADR 48 item 7): not set up, bootstrap step 5",
            False,
        ),
    ]
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text() + SHOTS + RUN)
    assert _later(folder, db) == [
        setup.Finding(True, "pictures for reviews ([shots], ADR 40): set up", False),
        setup.Finding(True, "Run on the Projects page ([run], ADR 48 item 7): set up", False),
    ]


@pytest.mark.parametrize(
    ("table", "at", "words"),
    [
        ('\n[shots]\nprepare = "x"\nserve = "no port"\n', 0, "serve must say {port}"),
        ('\n[shots]\nserve = "x {port}"\n', 0, "'prepare' is missing"),
        ('\n[run]\npath = "/"\n', 1, "service, the main service, is missing"),
    ],
)
def test_a_broken_later_step_is_said_with_the_config_errors_words(
    tmp_path, machine, table, at, words
):
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text() + table)
    finding = _later(folder, db)[at]
    assert not finding.ok and not finding.needed
    assert words in finding.what and f"bootstrap step {4 + at}" in finding.what


@pytest.mark.parametrize("tables", ["", '\n[shots]\nserve = "no port"\n'])
def test_a_later_step_never_holds_a_project_back(tmp_path, monkeypatch, machine, tables):
    db = tmp_path / "m.sqlite"
    folder = _ready_ducks(tmp_path, db)
    if tables:
        toml = folder / ".softfield/project.toml"
        toml.write_text(toml.read_text() + tables)
        git(folder, "commit", "-qam", "tables", "--no-verify")
    monkeypatch.setattr(checks, "check_all", lambda where, timeout: [])
    assert [f.ok for f in _later(folder, db)] == [False, False]
    assert setup.passes(setup.doctor(folder, db))
    setup.register(folder, db, "ducks", paused=metrics.SETTING_UP)
    assert setup.join(folder, db, "ducks", "2026-12-22T10:00:00+00:00") == []
    assert _row(db, "ducks") == (str(folder), None)


def test_the_phone_steps_name_the_commands_as_the_cli_has_them():
    steps = (Path(setup.__file__).parents[1] / "docs/notifications-on-the-phone.md").read_text()
    for command in ("softfield notify setup", "softfield notify test"):
        assert f"`{command}`" in steps
    assert "1. " in steps and "Use another server" in steps


def test_the_setup_session_has_claude_auto_memory_off(monkeypatch):
    monkeypatch.setenv("HOME_MARKER", "kept")
    env = setup.claude_environment()
    assert env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] == "1"
    assert env["HOME_MARKER"] == "kept"


def test_the_setup_session_gets_the_guide_as_its_instructions(monkeypatch):
    """The owner, 2026-10-14: told to read the guide, the first try said nothing and then
    built the idea. The guide is its instructions now, and it opens with the steps."""
    monkeypatch.setattr("runner.config.HOME", Path(setup.__file__).parents[1])
    command = setup.claude_command(Path("/r/ducks"), "new")
    assert command[:3] == ["claude", "--add-dir", str(config.INSTRUCTIONS)]
    guide = command[command.index("--append-system-prompt") + 1]
    assert "**Never build the idea.**" in guide and "Your first message" in guide
    assert "Never mark ADR 00 Accepted yourself" in guide
    assert command[-1].startswith("Start the setup of ducks, a new project")


def test_doctor_hands_over_with_where_to_go_next():
    text = setup.hand_over("hello", "m1-hello-world", "192.168.1.5")
    assert text.splitlines() == [
        "Done: hello is in the factory.",
        "  The Projects page: http://192.168.1.5:8765/projects",
        "  Its first card, m1-hello-world, on its Planning desk:",
        "  http://192.168.1.5:8765/planning/m1?project=hello",
        "Write to the card to plan it there; the runner builds it once you approve the plan.",
    ]
    planning = setup.hand_over("hello", "m1-hello-world", "192.168.1.5", planning=True)
    assert planning.splitlines()[-1].startswith("The lead plans it once the runner is running")


def test_the_hand_over_asks_the_lead_to_plan_the_first_card_once(tmp_path):
    """The owner, 2026-10-15: the first card sat unplanned until they wrote to it."""
    db = tmp_path / "m.sqlite"
    at = "2026-10-15T09:00:00+01:00"
    assert not setup.plan_first_card("hello", "m1-hello-world", db, at)  # no such project
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, "hello", repo="/r/hello")
    finally:
        conn.close()
    assert setup.plan_first_card("hello", "m1-hello-world", db, at)
    assert not setup.plan_first_card("hello", "m1-hello-world", db, at)  # one waits already
    conn = metrics.open_db(db)
    try:
        rows = conn.execute("SELECT * FROM owner_requests").fetchall()
        assert [(r["project_id"], r["kind"], r["subject"]) for r in rows] == [
            (project, "plan_message", "m1")
        ]
        assert json.loads(rows[0]["value"]) == {"text": "Plan this card.", "comments": {}}
        conn.execute("UPDATE owner_requests SET done = ?", (at,))
        metrics.planner_thread(conn, project, "m1", at)
        conn.commit()
    finally:
        conn.close()
    assert not setup.plan_first_card("hello", "m1-hello-world", db, at)  # its thread began
    # a project set up from the Projects page talked on it: asked all the same (F122 D4)
    assert setup.plan_first_card("hello", "m1-hello-world", db, at, begun=True)


def test_forget_takes_a_project_off_every_list_but_keeps_its_rows(tmp_path, monkeypatch, capsys):
    db = tmp_path / "m.sqlite"
    machine = tmp_path / "factory.toml"
    machine.write_text(f'[metrics]\ndb = "{db}"\n')
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "hello", repo="/r/hello")
        metrics.upsert_project(conn, "coucou", repo="/r/coucou")
    finally:
        conn.close()
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    assert cli.main(["forget", "hello"]) == 1  # not confirmed
    assert cli.main(["forget", "hello", "--yes"]) == 0
    assert "hello: forgotten. Its folder stays: /r/hello" in capsys.readouterr().out
    assert [name for name, *_ in _projects(db)] == ["coucou"]
    conn = metrics.open_db(db)
    try:
        assert metrics.find_project(conn, "hello") is not None  # its history stays
    finally:
        conn.close()
    assert cli.main(["forget", "nope", "--yes"]) == 1


def _row(db: Path, name: str) -> tuple[str | None, str | None] | None:
    conn = metrics.open_db(db)
    try:
        return metrics.project_state(conn, name)
    finally:
        conn.close()


def _old_hello(db: Path, paused: str | None, repo: str = "/r/hello") -> int:
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, "hello", repo=repo)
        metrics.upsert_milestone(conn, project, "m1", title="old")
        metrics.set_project_paused(conn, "hello", paused)
        return project
    finally:
        conn.close()


def _hello_folder(tmp_path: Path) -> Path:
    folder = tmp_path / "hello"
    folder.mkdir()
    return folder


def test_init_asks_about_a_forgotten_project_and_keep_renames_the_old_one(tmp_path):
    """F136 D1, D2: the old row is kept as hello-1, forgotten, with its history."""
    db = tmp_path / "m.sqlite"
    old = _old_hello(db, metrics.FORGOTTEN)
    folder = _hello_folder(tmp_path)
    asked = []

    def ask(said: str, choices: list[str]) -> str:
        asked.append(choices)
        assert not any(folder.iterdir())  # nothing is written before the question
        return "keep"

    setup.init(folder, db, ask=ask)
    assert asked == [["keep", "fresh"]]  # no continue: the folder doesn't hold the old project
    assert _row(db, "hello-1") == ("/r/hello", metrics.FORGOTTEN)
    assert _row(db, "hello") is None  # the new project is registered by `create`
    conn = metrics.open_db(db)
    try:
        assert metrics.find_project(conn, "hello-1") == old
        kept = conn.execute("SELECT key FROM milestones WHERE project_id = ?", (old,)).fetchall()
    finally:
        conn.close()
    assert [k[0] for k in kept] == ["m1"]


def test_keep_takes_the_first_free_number(tmp_path):
    db = tmp_path / "m.sqlite"
    _old_hello(db, metrics.FORGOTTEN)
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "hello-1", repo="/r/x")
    finally:
        conn.close()
    setup.init(_hello_folder(tmp_path), db, previous="keep")
    assert _row(db, "hello-2") == ("/r/hello", metrics.FORGOTTEN)


def test_continue_is_offered_when_the_folder_names_the_project_and_writes_nothing(tmp_path):
    db = tmp_path / "m.sqlite"
    old = _old_hello(db, metrics.FORGOTTEN)
    folder = _hello_folder(tmp_path)
    setup.init(folder, tmp_path / "other.sqlite")  # the folder's files, under another database
    head = git(folder, "rev-parse", "HEAD")
    offered = []

    def ask(said: str, choices: list[str]) -> str:
        offered.append(choices)
        return "continue"

    setup.init(folder, db, ask=ask)
    assert offered == [["keep", "continue", "fresh"]]
    assert git(folder, "rev-parse", "HEAD") == head and git(folder, "status", "--porcelain") == ""
    assert _row(db, "hello") == ("/r/hello", metrics.FORGOTTEN)  # `create` brings it back
    conn = metrics.open_db(db)
    try:
        assert metrics.find_project(conn, "hello") == old
    finally:
        conn.close()


def _fat_hello(db: Path) -> int:
    old = _old_hello(db, metrics.FORGOTTEN)
    conn = metrics.open_db(db)
    try:
        run = metrics.upsert_run(conn, old, "r1", command="x", started="2026-01-01T00:00:00+00:00")
        ticket = metrics.upsert_ticket(conn, old, "t1")
        metrics.start_job(
            conn, run, ticket_id=ticket, milestone_id=None, role="developer", agent="a", attempt=1,
            started="2026-01-01T00:00:00+00:00",
        )  # fmt: skip
        thread = metrics.planner_thread(conn, old, "m1", "2026-01-01T00:00:00+00:00")
        metrics.add_planner_message(conn, thread["id"], "owner", "2026-01-01T00:00:00+00:00", "hi")
        metrics.add_rating_change(
            conn, "a", "s", 1, 2, at="2026-01-01T00:00:00+00:00", ticket_id=ticket
        )
    finally:
        conn.close()
    return old


def _count_rows(db: Path, table: str) -> int:
    conn = metrics.open_db(db)
    try:
        return int(conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0])  # noqa: S608
    finally:
        conn.close()


def test_start_fresh_deletes_the_old_entry_once_its_name_is_typed(tmp_path):
    db = tmp_path / "m.sqlite"
    old = _fat_hello(db)
    folder = _hello_folder(tmp_path)
    prompts = []

    def confirm(prompt: str) -> str:
        prompts.append(prompt)
        return "hello"

    setup.init(folder, db, ask=lambda said, choices: "fresh", confirm=confirm)
    assert "cards" in prompts[0] and "runs" in prompts[0]
    assert _row(db, "hello") is None
    conn = metrics.open_db(db)
    try:
        for table in ("runs", "tickets", "jobs", "planner_threads", "planner_messages"):
            assert _count_rows(db, table) == 0, table
        assert (
            conn.execute("SELECT count(*) FROM milestones WHERE project_id = ?", (old,)).fetchone()[
                0
            ]
            == 0
        )
        assert conn.execute("SELECT ticket_id FROM rating_changes").fetchone()[0] is None
    finally:
        conn.close()


def test_a_wrong_name_typed_back_cancels_with_nothing_written(tmp_path):
    db = tmp_path / "m.sqlite"
    _fat_hello(db)
    folder = _hello_folder(tmp_path)
    with pytest.raises(setup.SetupError, match="nothing was changed"):
        setup.init(folder, db, ask=lambda said, choices: "fresh", confirm=lambda prompt: "nope")
    assert not any(folder.iterdir())
    assert _row(db, "hello") == ("/r/hello", metrics.FORGOTTEN)
    assert _count_rows(db, "runs") == 1


def test_previous_fresh_needs_yes_before_anything_is_written(tmp_path):
    db = tmp_path / "m.sqlite"
    _fat_hello(db)
    folder = _hello_folder(tmp_path)
    with pytest.raises(setup.SetupError, match="--yes"):
        setup.init(folder, db, previous="fresh")
    assert not any(folder.iterdir()) and _count_rows(db, "runs") == 1
    setup.init(folder, db, previous="fresh", yes=True)
    assert _count_rows(db, "runs") == 0


def test_fresh_is_never_offered_for_a_live_project(tmp_path):
    db = tmp_path / "m.sqlite"
    _old_hello(db, None)
    with pytest.raises(setup.SetupError, match="isn't possible"):
        setup.init(_hello_folder(tmp_path), db, previous="fresh", yes=True)


def test_a_live_project_of_the_name_means_a_new_one_called_name_2(tmp_path, machine):
    db = tmp_path / "m.sqlite"
    _old_hello(db, None)
    folder = _hello_folder(tmp_path)
    with pytest.raises(setup.SetupError, match="continue"):
        setup.init(folder, db, previous="continue")
    setup.init(folder, db, previous="keep")
    assert load_config(folder).project_name == "hello-2"
    assert _row(db, "hello") == ("/r/hello", None)  # the live row is unchanged
    assert _row(db, "hello-2") is None


def test_without_an_old_row_init_asks_nothing(tmp_path):
    def ask(said: str, choices: list[str]) -> str:
        raise AssertionError("no question expected")

    setup.init(_hello_folder(tmp_path), tmp_path / "m.sqlite", ask=ask)


def test_init_without_a_terminal_or_a_flag_writes_nothing_and_exits_1(
    tmp_path, monkeypatch, capsys
):
    db = tmp_path / "m.sqlite"
    machine = tmp_path / "factory.toml"
    machine.write_text(f'[metrics]\ndb = "{db}"\n')
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    _old_hello(db, metrics.FORGOTTEN)
    folder = _hello_folder(tmp_path)
    monkeypatch.chdir(folder)
    assert cli.main(["init", "--no-claude"]) == 1
    assert "--previous keep" in capsys.readouterr().out
    assert not any(folder.iterdir())
    assert _row(db, "hello") == ("/r/hello", metrics.FORGOTTEN)
    assert cli.main(["init", "--no-claude", "--previous", "fresh"]) == 1  # f136-03
    assert not any(folder.iterdir())
    assert cli.main(["init", "--no-claude", "--previous", "keep"]) == 0
    assert _row(db, "hello-1") == ("/r/hello", metrics.FORGOTTEN)


def test_forget_says_a_later_init_will_ask(tmp_path, monkeypatch, capsys):
    db = tmp_path / "m.sqlite"
    machine = tmp_path / "factory.toml"
    machine.write_text(f'[metrics]\ndb = "{db}"\n')
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    _old_hello(db, None)
    assert cli.main(["forget", "hello", "--yes"]) == 0
    assert "later `softfield init` under the name hello will ask" in capsys.readouterr().out


def test_the_units_run_softfield_with_the_installers_path(tmp_path):
    """ADR 30 item 5: a service doesn't get the shell's PATH, and the runner needs claude,
    opencode, uv and git from it."""
    written = setup.install_units(tmp_path, Path("/home/me"), path="/home/me/.local/bin:/usr/bin")
    assert sorted(p.name for p in written) == [
        "softfield-dashboard.service",
        "softfield-runner.service",
    ]
    runner = (tmp_path / "softfield-runner.service").read_text()
    assert "ExecStart=" in runner and runner.split("ExecStart=")[1].split("\n")[0].endswith(" run")
    assert "Environment=PATH=/home/me/.local/bin:/usr/bin" in runner
    assert "Restart=on-failure" in runner and "WantedBy=default.target" in runner
    assert "dashboard --lan" in (tmp_path / "softfield-dashboard.service").read_text()


def test_the_units_never_run_softfield_from_a_virtualenv(tmp_path):
    """2026-12-16: `softfield service` run with the work tree's .venv first on PATH wrote
    ExecStart=.venv/bin/softfield, so the runner ran the checked-out branch, never moved
    ``live`` (`update_live` skips a run from the work tree) and the dashboard fell 80 commits
    behind. A virtualenv's bin leaves the unit's PATH, and its softfield the ExecStart."""
    venv = tmp_path / "work" / ".venv"
    (venv / "bin").mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin\n")
    (venv / "bin" / "softfield").write_text("#!/bin/sh\n")
    (venv / "bin" / "softfield").chmod(0o755)
    tool = tmp_path / "local" / "bin"
    tool.mkdir(parents=True)
    (tool / "softfield").write_text("#!/bin/sh\n")
    (tool / "softfield").chmod(0o755)
    units = tmp_path / "units"
    setup.install_units(units, Path("/home/me"), path=f"{venv / 'bin'}:{tool}:/usr/bin")
    for name in ("softfield-runner", "softfield-dashboard"):
        text = (units / f"{name}.service").read_text()
        assert f"ExecStart={tool / 'softfield'} " in text
        assert f"Environment=PATH={tool}:/usr/bin\n" in text


def test_the_runner_unit_keeps_the_installers_ssh_agent(tmp_path):
    """A runner started at boot gets the session's agent only after the owner logs in: on
    2026-12-14 it got GnuPG's empty one and every push was refused (publickey)."""
    setup.install_units(
        tmp_path, Path("/home/me"), path="/usr/bin", ssh_agent="/run/user/1000/keyring/ssh"
    )
    runner = (tmp_path / "softfield-runner.service").read_text()
    assert "Environment=SSH_AUTH_SOCK=/run/user/1000/keyring/ssh\n" in runner


def test_the_units_name_no_ssh_agent_when_the_installer_has_none(tmp_path, monkeypatch):
    monkeypatch.delenv("SSH_AUTH_SOCK", raising=False)
    setup.install_units(tmp_path, Path("/home/me"), path="/usr/bin")
    assert "SSH_AUTH_SOCK" not in (tmp_path / "softfield-runner.service").read_text()


def test_a_local_service_keeps_the_dashboard_on_this_computer(tmp_path):
    """F204 D9, isolation: the dashboard has no login. Without `--lan` it listens on 127.0.0.1
    only, also when written over units that had it on the network. The runner's is the same."""

    def units(name: str, **how: bool) -> dict[str, str]:
        written = setup.install_units(
            tmp_path / name, Path("/home/me"), path="/usr/bin", ssh_agent="", **how
        )
        return {p.name: p.read_text() for p in written}

    before = units("units")
    local = units("units", local=True)
    dashboard = local["softfield-dashboard.service"]
    assert re.search(r"^ExecStart=\S+ dashboard$", dashboard, re.MULTILINE)
    assert "--lan" not in dashboard and "--host" not in dashboard
    assert local["softfield-runner.service"] == before["softfield-runner.service"]
    assert units("units") == before  # and `service install` alone is as it was


@pytest.mark.parametrize(
    ("flags", "who", "lan"),
    [
        ([], "anyone on the same network can open the dashboard, with no password", True),
        (["--local"], "only this computer can open the dashboard", False),
    ],
)
def test_service_install_says_who_can_open_the_dashboard(
    tmp_path, monkeypatch, machine, capsys, flags, who, lan
):
    """F204 D9: one line, after the files are written."""
    monkeypatch.setenv("HOME", str(tmp_path))
    # its own systemctl on the PATH, so it also passes on a computer with none
    (tmp_path / "bin").mkdir()
    (tmp_path / "bin/systemctl").write_text("#!/bin/sh\n")
    (tmp_path / "bin/systemctl").chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    ran: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: ran.append(cmd))
    assert cli.main(["service", "install", *flags]) == 0
    assert ran == [["systemctl", "--user", "daemon-reload"]]
    out = capsys.readouterr().out
    [line] = [line for line in out.splitlines() if "can open the dashboard" in line]
    assert who in line.lower()
    assert out.index("Wrote ") < out.index(line)
    unit = (tmp_path / ".config/systemd/user/softfield-dashboard.service").read_text()
    assert ("dashboard --lan" in unit) is lan
    # one already running keeps its old address until restarted
    assert "systemctl --user restart softfield-dashboard" in out


def test_service_install_writes_in_the_one_systemd_folder(tmp_path, monkeypatch, machine):
    """F429: the folder the restart after a reinstall looks in is the one written here."""
    monkeypatch.setenv("HOME", str(tmp_path))
    assert setup.unit_dir() == tmp_path / ".config" / "systemd" / "user"
    monkeypatch.setattr(setup, "unit_dir", lambda: tmp_path / "elsewhere")
    monkeypatch.setattr(shutil, "which", lambda name, **kw: f"/bin/{name}")
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: None)
    assert cli.main(["service", "install"]) == 0
    assert (tmp_path / "elsewhere" / "softfield-dashboard.service").is_file()


@pytest.mark.parametrize("flags", [[], ["--local"]])
def test_service_install_without_systemd_writes_nothing_and_says_why(
    tmp_path, monkeypatch, machine, capsys, flags
):
    """F204 D8: a Mac, or a Linux without systemd. No units, no traceback."""
    home = tmp_path / "home"
    home.mkdir()
    (tmp_path / "bin").mkdir()  # a PATH with no systemctl
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    ran: list[list[str]] = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **kw: ran.append(cmd))
    assert cli.main(["service", "install", *flags]) == 1
    assert ran == [] and list(home.iterdir()) == []
    out = capsys.readouterr().out
    for words in ("needs Linux with systemd", "`softfield run`", "`softfield dashboard`"):
        assert words in out
    assert "two terminals do the same work" in out and "Wrote " not in out


def test_the_help_says_service_install_needs_systemd(capsys):
    with pytest.raises(SystemExit) as stopped:
        cli.main(["--help"])
    assert stopped.value.code == 0
    listed = " ".join(capsys.readouterr().out.split())  # argparse wraps its lines
    assert "as systemd services (needs Linux with systemd)" in listed
    [line] = [line for line in cli.GUIDE.splitlines() if "softfield service install" in line]
    assert "needs Linux with systemd" in line


def _init_env(tmp_path, monkeypatch):
    db = tmp_path / "m.sqlite"
    machine = tmp_path / "factory.toml"
    machine.write_text(f'[metrics]\ndb = "{db}"\n')
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    folder = tmp_path / "ducks"
    folder.mkdir()
    monkeypatch.chdir(folder)
    return db, folder


def _stub_claude(monkeypatch, ran, effect=None):
    real = subprocess.run

    def run(cmd, **kw):
        if cmd[0] != "claude":  # git and the rest are real
            return real(cmd, **kw)
        ran.append(cmd)
        if effect:
            effect()
        return subprocess.CompletedProcess(cmd, 1)

    monkeypatch.setattr(subprocess, "run", run)


def _head(folder: Path) -> str:
    return subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=folder, capture_output=True, text=True, check=True
    ).stdout.strip()


def test_init_runs_claude_as_a_child_and_says_how_to_finish_when_left_early(
    tmp_path, monkeypatch, capsys
):
    """F236 D5: Claude exits at once (or fails): no row, and two lines say how to finish."""
    db, _folder = _init_env(tmp_path, monkeypatch)
    ran: list[list[str]] = []
    _stub_claude(monkeypatch, ran)
    assert cli.main(["init"]) == 0
    out = capsys.readouterr().out
    assert ran and ran[0][0] == "claude"
    assert "ducks isn't in the factory yet." in out
    assert "To finish: `softfield init` here again carries on with Claude" in out
    assert "`softfield create` adds it if it's ready." in out
    assert _projects(db) == []


def test_init_announces_the_folder_claude_will_ask_about_before_opening_it(
    tmp_path, monkeypatch, capsys
):
    """F204: a first install stopped at Claude's question about a path nobody had announced."""
    _init_env(tmp_path, monkeypatch)
    ran: list[list[str]] = []
    said: list[str] = []  # what was on screen when Claude opened
    _stub_claude(monkeypatch, ran, lambda: said.append(capsys.readouterr().out))
    for _ in range(2):  # the first init, then the one that carries the setup on
        assert cli.main(["init"]) == 0
    assert len(said) == 2
    for out in said:
        assert "Claude may ask to add a folder" in out
        assert f"\n  {config.INSTRUCTIONS}\n" in out
        assert "Softfield's own instructions" in out and "Answer yes" in out
    for command in ran:  # what `claude` is given stays as it was
        assert command[:4] == [
            "claude",
            "--add-dir",
            str(config.INSTRUCTIONS),
            "--append-system-prompt",
        ]
        assert len(command) == 6
    capsys.readouterr()
    cli.main(["init", "--no-claude"])
    assert "ask to add a folder" not in capsys.readouterr().out


def test_init_without_claude_announces_no_folder(tmp_path, monkeypatch, capsys):
    _init_env(tmp_path, monkeypatch)
    assert cli.main(["init", "--no-claude"]) == 0
    out = capsys.readouterr().out
    assert "ask to add a folder" not in out


def test_init_says_nothing_more_when_claude_registered_the_project(tmp_path, monkeypatch, capsys):
    db, folder = _init_env(tmp_path, monkeypatch)
    ran: list[list[str]] = []
    _stub_claude(monkeypatch, ran, lambda: setup.register(folder, db, "ducks"))
    assert cli.main(["init"]) == 0
    out = capsys.readouterr().out
    assert "isn't in the factory yet" not in out and "To finish" not in out


def test_a_second_init_in_an_unregistered_folder_carries_on_and_writes_nothing(
    tmp_path, monkeypatch, capsys
):
    """F236 D6."""
    _db, folder = _init_env(tmp_path, monkeypatch)
    assert cli.main(["init", "--no-claude"]) == 0
    before = _head(folder)
    ran: list[list[str]] = []
    _stub_claude(monkeypatch, ran)
    assert cli.main(["init"]) == 0
    assert "Carry on the setup of ducks: run `softfield doctor` first" in ran[0][-1]
    assert _head(folder) == before
    capsys.readouterr()
    ran.clear()
    cli.main(["init", "--no-claude"])  # what doctor finds, and no session
    assert not ran and "project.toml" in capsys.readouterr().out


@pytest.mark.parametrize("answer", ["continue", "keep"])
def test_init_on_a_forgotten_project_set_up_here_carries_on(tmp_path, monkeypatch, capsys, answer):
    """Its files are here already: Claude doesn't ask for the idea again, and the words are true
    whether the old entry comes back or is kept aside."""
    db, folder = _init_env(tmp_path, monkeypatch)
    assert cli.main(["init", "--no-claude"]) == 0
    setup.register(folder, db, "ducks")
    conn = metrics.open_db(db)
    try:
        metrics.set_project_paused(conn, "ducks", metrics.FORGOTTEN)
    finally:
        conn.close()
    before = _head(folder)
    ran: list[list[str]] = []
    _stub_claude(monkeypatch, ran)
    capsys.readouterr()
    assert cli.main(["init", "--previous", answer]) == 0
    assert ran[0][-1] == setup.carry_on_opening("ducks")
    assert "ducks: set up here already, nothing written." in capsys.readouterr().out
    assert _head(folder) == before


def test_bootstrap_asks_before_create_and_says_the_owner_can_leave():
    guide = setup.bootstrap().read_text(encoding="utf-8")
    assert "Ready to add" in guide and "softfield create" in guide
    assert "You can leave this session now (/exit)." in guide


def test_softfield_init_without_claude_from_the_folder(tmp_path, monkeypatch, capsys):
    machine = tmp_path / "factory.toml"
    machine.write_text(f'[metrics]\ndb = "{tmp_path / "m.sqlite"}"\n')
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    folder = tmp_path / "ducks"
    folder.mkdir()
    monkeypatch.chdir(folder)
    assert cli.main(["init", "--no-claude"]) == 0
    out = capsys.readouterr().out
    assert "ducks: set up as a new project" in out
    assert "`softfield create` adds ducks to the factory" in out
    assert _projects(tmp_path / "m.sqlite") == []
    assert subprocess.run(["git", "status", "--porcelain"], cwd=folder, capture_output=True,
                          text=True).stdout == ""  # fmt: skip


def test_doctor_offers_to_accept_adr_00_first(tmp_path, monkeypatch, machine, capsys):
    """The owner, 2026-10-14: accepting ADR 00 is part of getting ready, one yes away."""
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    adr = folder / ".softfield/adr/00-initial.md"
    adr.write_text("# ADR 00: Initial decisions\n\n- **Status:** Proposed\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--no-verify", "-m", "ADR 00")
    assert setup.proposed_adr_00(folder) == adr
    toml = folder / ".softfield/project.toml"
    toml.write_text(toml.read_text() + f'\n[metrics]\ndb = "{db}"\n')
    git(folder, "commit", "-qam", "db", "--no-verify")
    monkeypatch.chdir(folder)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    cli.main(["doctor", "--quick"])
    out = capsys.readouterr().out
    assert "ADR 00 waits for you: .softfield/adr/00-initial.md" in out
    assert "- **Status:** Accepted" in adr.read_text()
    assert setup.proposed_adr_00(folder) is None
    assert "ok  ADR 00 accepted" in out
    assert _row(db, "ducks") is None  # neither the question nor the accept made a row


def _ready_ducks(tmp_path: Path, db: Path) -> Path:
    """A folder everything `doctor` needs passes in, with its database in project.toml."""
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    toml = folder / ".softfield/project.toml"
    toml.write_text(
        toml.read_text().replace('description = ""', 'description = "Ducks."')
        + f'\n[metrics]\ndb = "{db}"\n'
    )
    (folder / ".softfield/seed.md").write_text("# Seed\n\nA duck counter.\n")
    (folder / ".softfield/adr/00-initial.md").write_text(
        "# ADR 00: Initial decisions\n\n- **Status:** Proposed\n"
    )
    card = "# Milestone M1: Count\n\n> **State:** idea · **Area:** product\n"
    (folder / ".softfield/cards/m1-count.md").write_text(card)
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "--no-verify", "-m", "set up")
    owner.decide_adr(folder, 0, "Accepted", date(2026, 11, 19))
    return folder


def test_a_project_set_up_from_the_page_joins_only_when_check_all_passes_in_its_folder(
    tmp_path, monkeypatch, machine
):
    """F122 D4, ADR 48 item 6: `create`'s checks, `check-all` in the project's folder among
    them (stubbed); failed, it stays setting up and the failures come back; passed, it is
    unpaused, its cards on its board and its first card's planning asked for on a begun
    thread."""
    db = tmp_path / "m.sqlite"
    folder = _ready_ducks(tmp_path, db)
    setup.register(folder, db, "ducks", paused=metrics.SETTING_UP)
    conn = metrics.open_db(db)
    try:
        project = metrics.find_project(conn, "ducks")
        assert project is not None
        metrics.planner_thread(conn, project, "m1", "2026-11-19T09:00:00+00:00")  # it talked
    finally:
        conn.close()
    ran: list[Path] = []
    failed = ["tests"]

    def check_all(where, timeout):
        ran.append(where)
        return [SimpleNamespace(name=n, ok=False) for n in failed]

    monkeypatch.setattr(checks, "check_all", check_all)
    at = "2026-11-19T10:00:00+00:00"
    assert [f.what for f in setup.join(folder, db, "ducks", at)] == [
        "softfield check-all passes: tests failed"
    ]
    assert ran == [folder]
    assert _row(db, "ducks") == (str(folder), metrics.SETTING_UP)
    failed.clear()
    assert setup.join(folder, db, "ducks", at) == []
    assert _row(db, "ducks") == (str(folder), None)
    conn = metrics.open_db(db)
    try:
        cards = [r["key"] for r in conn.execute("SELECT key FROM milestones")]
        asked = [(r["kind"], r["subject"]) for r in conn.execute("SELECT * FROM owner_requests")]
    finally:
        conn.close()
    assert cards == ["m1-count"]
    assert asked == [("plan_message", "m1")]


def test_doctor_passing_on_an_unregistered_project_points_to_create(
    tmp_path, monkeypatch, machine, capsys
):
    db = tmp_path / "m.sqlite"
    folder = _ready_ducks(tmp_path, db)
    monkeypatch.chdir(folder)
    assert cli.main(["doctor", "--quick"]) == 0
    assert capsys.readouterr().out.splitlines()[-1] == (
        "Ready: `softfield create` adds ducks to the factory."
    )
    assert _row(db, "ducks") is None


def test_create_registers_the_project_last_and_hands_it_over(
    tmp_path, monkeypatch, machine, capsys
):
    db = tmp_path / "m.sqlite"
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "softfield", repo="/r/softfield")
        metrics.set_project_order(conn, ["softfield"])
    finally:
        conn.close()
    folder = _ready_ducks(tmp_path, db)
    monkeypatch.chdir(folder)
    assert cli.main(["create", "--quick"]) == 0
    out = capsys.readouterr().out
    assert "Done: ducks is in the factory." in out
    assert _projects(db) == [("softfield", "/r/softfield", 1), ("ducks", str(folder), 2)]
    assert _row(db, "ducks") == (str(folder), None)  # not paused
    conn = metrics.open_db(db)
    try:
        keys = [r[0] for r in conn.execute("SELECT key FROM milestones").fetchall()]
        asked = conn.execute("SELECT kind, subject FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert keys == ["m1-count"]
    assert [tuple(r) for r in asked] == [("plan_message", "m1")]
    assert cli.main(["create", "--quick"]) == 0  # again: says so, changes nothing
    assert "in the factory already" in capsys.readouterr().out
    assert _count_rows(db, "owner_requests") == 1 and len(_projects(db)) == 2


def test_create_with_a_needed_check_failing_writes_no_row(tmp_path, monkeypatch, machine, capsys):
    db = tmp_path / "m.sqlite"
    folder = _ready_ducks(tmp_path, db)
    (folder / "stray.py").write_text("X = 1\n")  # uncommitted: "everything committed" fails
    monkeypatch.chdir(folder)
    assert cli.main(["create", "--quick"]) == 1
    out = capsys.readouterr().out
    assert "--  everything committed, on main" in out
    assert out.rstrip().endswith("Nothing was added to the factory.")
    assert _row(db, "ducks") is None and _count_rows(db, "milestones") == 0


def test_create_refuses_a_name_another_folder_holds(tmp_path, monkeypatch, machine, capsys):
    db = tmp_path / "m.sqlite"
    folder = _ready_ducks(tmp_path, db)
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "ducks", repo="/r/other-ducks")
    finally:
        conn.close()
    monkeypatch.chdir(folder)
    assert cli.main(["create", "--quick"]) == 1
    assert "/r/other-ducks" in capsys.readouterr().out
    assert _row(db, "ducks") == ("/r/other-ducks", None)
    assert _count_rows(db, "milestones") == 0


@pytest.mark.parametrize("moved", [False, True])
def test_create_brings_a_forgotten_project_back(tmp_path, monkeypatch, machine, capsys, moved):
    """F136's "continue": the old row, history included, un-forgotten only by `create`, and
    pointed at this folder when it has moved since."""
    db = tmp_path / "m.sqlite"
    folder = _ready_ducks(tmp_path, db)
    conn = metrics.open_db(db)
    try:
        repo = "/r/old-ducks" if moved else str(folder)
        old = metrics.upsert_project(conn, "ducks", repo=repo)
        metrics.set_project_paused(conn, "ducks", metrics.FORGOTTEN)
    finally:
        conn.close()
    monkeypatch.chdir(folder)
    assert cli.main(["create", "--quick"]) == 0
    assert _row(db, "ducks") == (str(folder), None)
    conn = metrics.open_db(db)
    try:
        assert metrics.find_project(conn, "ducks") == old
    finally:
        conn.close()


def test_doctor_puts_the_first_card_on_the_desk_at_once(tmp_path):
    """2026-10-14: the hand-over said "its first card, on its Planning desk", but the card
    reached the database only at the runner's next round, after a developer's job."""
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "hello"
    folder.mkdir()
    setup.init(folder, db)
    card = "# Milestone M1: Say hi\n\n> **State:** idea · **Priority:** 1 · **Area:** product\n"
    (folder / ".softfield/cards/m1-say-hi.md").write_text(card)
    assert setup.publish_cards(folder, "hello", db) == ["m1-say-hi"]
    conn = metrics.open_db(db)
    try:
        rows = conn.execute(
            "SELECT m.key, m.title, m.state FROM milestones m JOIN projects p"
            " ON p.id = m.project_id WHERE p.name = 'hello'"
        ).fetchall()
    finally:
        conn.close()
    assert [tuple(r) for r in rows] == [("m1-say-hi", "Say hi", "idea")]


IDEA = "A log of the birds I see.\r\n\r\n> From the kitchen window, mostly.  \n"
TODAY = date(2026, 11, 19)


def _start(tmp_path: Path, name: str = "Bird log", idea: str = IDEA) -> tuple[Path, str]:
    return setup.start_project(
        tmp_path / "root", tmp_path / "m.sqlite", name, idea, "Django", True, TODAY
    )


def test_a_project_from_the_page_is_made_committed_and_registered_setting_up(tmp_path):
    """F122 D2, ADR 48 items 1 and 3: the folder, the owner's words byte for byte, the first card,
    one commit on main; then the row, paused "setting up", with the card on its board."""
    folder, name = _start(tmp_path)
    assert (folder, name) == (tmp_path / "root" / "bird-log", "bird-log")
    seed = (folder / ".softfield/seed.md").read_bytes()
    assert seed.startswith(b"# Seed\n\n2026-11-19\n\n")
    assert IDEA.encode() in seed
    card = (folder / ".softfield/cards/b1-first-version.md").read_text(encoding="utf-8")
    assert card.startswith("# Milestone B1: First version of Bird log\n")
    assert "**State:** idea" in card and "**Area:**" not in card
    notes = card.split("## Notes\n", 1)[1]
    assert "A log of the birds I see." in notes and "Built with: Django" in notes
    assert "an app, opened in a browser" in notes
    assert 'name = "bird-log"' in (folder / ".softfield/project.toml").read_text()
    assert 'origin = "new"' in (folder / ".softfield/project.toml").read_text()
    assert git(folder, "rev-list", "--count", "HEAD").strip() == "1"
    assert git(folder, "branch", "--show-current").strip() == "main"
    assert git(folder, "status", "--porcelain") == ""
    assert _row(tmp_path / "m.sqlite", "bird-log") == (str(folder), metrics.SETTING_UP)
    conn = metrics.open_db(tmp_path / "m.sqlite")
    try:
        keys = conn.execute(
            "SELECT m.key, m.state FROM milestones m JOIN projects p ON p.id = m.project_id"
            " WHERE p.name = 'bird-log'"
        ).fetchall()
    finally:
        conn.close()
    assert [tuple(k) for k in keys] == [("b1-first-version", "idea")]


def test_a_project_being_set_up_answers_on_its_first_card_in_its_series(tmp_path):
    """F133 D3: the thread of the setup is the first card's, from the row's repo and paused; a
    project with no series, or a row with no repo, reads as M1."""
    folder, _ = _start(tmp_path)
    assert setup.first_card_name(folder) == "b1-first-version"
    assert setup.setup_thread(str(folder), metrics.SETTING_UP) == "b1"
    assert setup.setup_thread(str(folder), None) is None
    assert setup.setup_thread(str(folder), metrics.FORGOTTEN) is None
    (tmp_path / "old" / ".softfield").mkdir(parents=True)
    (tmp_path / "old" / ".softfield/project.toml").write_text('[project]\nname = "old"\n')
    assert setup.setup_thread(str(tmp_path / "old"), metrics.SETTING_UP) == "m1"
    assert setup.setup_thread(None, metrics.SETTING_UP) == "m1"


def test_a_row_with_no_repo_never_reads_the_current_folder(tmp_path, monkeypatch):
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield/project.toml").write_text('[project]\nseries = "z"\n')
    monkeypatch.chdir(tmp_path)
    assert setup.setup_thread(None, metrics.SETTING_UP) == "m1"
    assert setup.setup_thread("", metrics.SETTING_UP) == "m1"


def test_a_project_from_the_page_goes_first_and_the_others_move_down(tmp_path):
    """F275 D1: the owner wants it now; the projects that were there keep their order."""
    db = tmp_path / "m.sqlite"
    conn = metrics.open_db(db)
    try:
        for name in ("coucou", "softfield"):
            metrics.upsert_project(conn, name, repo=f"/r/{name}")
        metrics.set_project_order(conn, ["softfield", "coucou"])
    finally:
        conn.close()
    folder, name = _start(tmp_path)
    assert _projects(db) == [
        (name, str(folder), 1),
        ("softfield", "/r/softfield", 2),
        ("coucou", "/r/coucou", 3),
    ]


def test_only_a_new_row_from_the_page_is_moved_to_the_front(tmp_path):
    """F275 D1: `register` without ``paused`` puts last; a forgotten row keeps its place."""
    db = tmp_path / "m.sqlite"
    setup.register(tmp_path / "a", db, "a")
    setup.register(tmp_path / "b", db, "b")
    setup.register(tmp_path / "c", db, "c")
    assert [p[0] for p in _projects(db)] == ["a", "b", "c"]
    conn = metrics.open_db(db)
    try:
        metrics.set_project_paused(conn, "b", metrics.FORGOTTEN)
    finally:
        conn.close()
    setup.register(tmp_path / "b", db, "b", paused=metrics.SETTING_UP)
    assert [(p[0], p[2]) for p in _projects(db)] == [("a", 1), ("b", 2), ("c", 3)]


def test_the_setup_reads_the_form_back_from_the_projects_files(tmp_path):
    """F122 D3: the setup job's prompt carries the form's values, read from what
    `start_project` wrote: the idea byte for byte, the name, the stack and whether it's an app."""
    folder, name = _start(tmp_path)
    assert setup.form(folder, name) == setup.Form("Bird log", IDEA, "Django", True)
    other, _ = setup.start_project(
        tmp_path / "root", tmp_path / "m.sqlite", "", "Built with: Rust · an app, opened in a"
        " browser", "", False, TODAY,
    )  # fmt: skip
    assert setup.form(other, "built-with-rust-an") == setup.Form(
        "built-with-rust-an", "Built with: Rust · an app, opened in a browser\n", "", False
    )
    (folder / ".softfield/seed.md").unlink()
    (folder / ".softfield/cards/b1-first-version.md").unlink()
    assert setup.form(folder, name) == setup.Form(name, "", "", False)


def test_the_form_of_a_project_with_no_series_is_read_from_its_m1_card(tmp_path):
    cards = tmp_path / ".softfield" / "cards"
    cards.mkdir(parents=True)
    (tmp_path / ".softfield/project.toml").write_text('[project]\nname = "old"\n')
    (cards / "m1-first-version.md").write_text(
        "# Milestone M1: First version of Old one\n\n## Notes\nx\n\nBuilt with: Go · an app,"
        " opened in a browser\n"
    )
    assert setup.form(tmp_path, "old") == setup.Form("Old one", "", "Go", True)


def test_a_taken_folder_or_live_name_takes_the_first_free_number(tmp_path):
    """F122 D2: never refused for its name."""
    (tmp_path / "root" / "bird-log").mkdir(parents=True)
    conn = metrics.open_db(tmp_path / "m.sqlite")
    try:
        metrics.upsert_project(conn, "bird-log-2", repo="/r/elsewhere")
    finally:
        conn.close()
    folder, name = _start(tmp_path)
    assert name == "bird-log-3" and folder == tmp_path / "root" / "bird-log-3"
    assert 'name = "bird-log-3"' in (folder / ".softfield/project.toml").read_text()


def test_a_forgotten_project_of_the_name_is_kept_under_another(tmp_path):
    """F122 D2: F136's "keep"."""
    db = tmp_path / "m.sqlite"
    conn = metrics.open_db(db)
    try:
        metrics.upsert_project(conn, "bird-log", repo="/r/old-birds")
        metrics.set_project_paused(conn, "bird-log", metrics.FORGOTTEN)
    finally:
        conn.close()
    folder, name = _start(tmp_path)
    assert name == "bird-log"
    assert _row(db, "bird-log-1") == ("/r/old-birds", metrics.FORGOTTEN)
    assert _row(db, "bird-log") == (str(folder), metrics.SETTING_UP)


@pytest.mark.parametrize(
    ("name", "folder"),
    [
        ("", "a-log-of-the"),  # the idea's first words
        ("  Ça va? Les Oiseaux!! ", "ca-va-les-oiseaux"),
        ("x" * 60, "x" * 40),
        ("🐦", "a-log-of-the"),  # nothing left of the name
        ("../../.ssh", "ssh"),  # a name never leaves the root
    ],
)
def test_the_folder_is_the_name_made_a_slug(tmp_path, name, folder):
    made, project = _start(tmp_path, name=name)
    assert project == folder and made.parent == tmp_path / "root"


def test_an_empty_idea_is_refused_and_nothing_is_written(tmp_path):
    with pytest.raises(setup.SetupError, match="idea"):
        _start(tmp_path, idea=" \n ")
    assert not (tmp_path / "root").exists()
    assert not (tmp_path / "m.sqlite").exists() or _projects(tmp_path / "m.sqlite") == []


# --- `softfield setup` (F204 D2 to D4) --------------------------------------------------------

QWEN, GEMMA = "qwen/qwen3.6-35b-a3b", "google/gemma-4-31b"
MODELS = "http://127.0.0.1:1234/v1/models"
ALL_FLAGS = ["--developer", "claude", "--opinions", "mine", "--backup", "/mnt/copies"]


class Computer:
    """A computer that has never seen Softfield: its home, what is installed on it, and what
    LM Studio serves. `softfield setup` sees it through `setup._outside` alone."""

    def __init__(self, home: Path) -> None:
        self.home = home
        self.folder = home / ".config" / "softfield"
        self.machine, self.owner = self.folder / "factory.toml", self.folder / "owner.md"
        self.missing: set[str] = set()  # commands by their first words
        self.models: list[str] | None = None  # None: LM Studio doesn't answer
        self.asked: list[str] = []

    def outside(self, call: list[str] | str) -> str | None:
        if isinstance(call, str):
            assert call == MODELS
            if self.models is None:
                return None
            return json.dumps({"object": "list", "data": [{"id": m} for m in self.models]})
        line = " ".join(call)
        return None if any(line.startswith(gone) for gone in self.missing) else "something\n"

    def answers(self, monkeypatch, *typed: str) -> None:
        """The owner at a terminal, typing these."""
        left = iter(typed)

        def answer(prompt: str) -> str:
            self.asked.append(prompt)
            return next(left)

        monkeypatch.setattr("sys.stdin.isatty", lambda: True)
        monkeypatch.setattr("builtins.input", answer)

    def config(self, monkeypatch) -> config.Config:
        """Its settings over a fresh project's, as `softfield init` writes it."""
        project = self.home / "ducks"
        project.mkdir()
        setup.init(project, self.home / "m.sqlite")
        return load_config(project)


@pytest.fixture
def computer(tmp_path, monkeypatch) -> Computer:
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SOFTFIELD_CONFIG")  # the default: ~/.config/softfield, in this home
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    found = Computer(home)
    monkeypatch.setattr(setup, "_outside", found.outside)
    return found


def _line(out: str, words: str) -> str:
    return next(line for line in out.splitlines() if words in line)


def test_setup_lists_each_need_with_how_to_get_what_is_missing(computer, capsys):
    assert cli.main(["setup", *ALL_FLAGS]) == 0  # the optional ones hold nothing back
    out = capsys.readouterr().out
    needed, optional = out.split("Optional:")
    for words in ("git", "your name and email in git", "uv", "Claude Code", "Claude Code's login"):
        assert f"  ok  {words}" in needed
    assert "  ok  Docker" in optional and "OpenCode" not in out  # Softfield brings it
    assert _line(optional, "local model in LM Studio").startswith("  --")

    computer.machine.unlink()
    computer.missing = {"git", "uv", "claude", "docker"}
    assert cli.main(["setup", *ALL_FLAGS]) == 1  # written all the same, and says what to get
    out = capsys.readouterr().out
    assert "  ok" not in out and computer.machine.is_file()
    assert "what is marked -- under Needed" in out
    for words, how in (
        ("  git:", "https://git-scm.com"),
        ("name and email", 'git config --global user.email "your email"'),
        ("  uv:", "https://docs.astral.sh/uv/"),
        ("  Claude Code:", "https://code.claude.com/docs"),
        ("local model in LM Studio, which saves", "https://lmstudio.ai"),
        ("Docker with Compose, which runs your projects", "https://docs.docker.com"),
    ):
        assert how in _line(out, words)


def test_setup_brings_the_programs_only_for_agents_that_use_them(computer, monkeypatch, capsys):
    brought = []
    monkeypatch.setattr(tools, "follow", lambda: brought.append(1))
    monkeypatch.setattr(tools, "version", {"pi": "1.12.0"}.get)
    assert cli.main(["setup", *ALL_FLAGS]) == 0  # Claude alone
    assert brought == [] and "OpenCode" not in capsys.readouterr().out

    computer.models = [QWEN]
    flags = [*ALL_FLAGS, "--developer", "local", "--model", QWEN]
    assert cli.main(["setup", "--again", *flags]) == 0
    assert brought == [1] and "Installed: pi 1.12.0, " in capsys.readouterr().out

    def offline() -> None:
        raise tools.ToolsError("https://nodejs.org didn't answer")

    monkeypatch.setattr(tools, "follow", offline)
    assert cli.main(["setup"]) == 0  # the machine's own copies go on
    assert "couldn't be installed (https://nodejs.org didn't answer)" in capsys.readouterr().out


def test_setup_tells_a_missing_login_or_git_email_apart(computer, capsys):
    computer.missing = {"claude auth status", "git config --global user.email"}
    assert cli.main(["setup", *ALL_FLAGS]) == 1
    out = capsys.readouterr().out
    assert "  ok  Claude Code\n" in out
    assert "run `claude` and log in" in _line(out, "Claude Code's login")
    assert "user.name" not in out and "user.email" in _line(out, "name and email")


def test_enter_at_each_question_is_claude_alone_with_a_page_of_your_own(
    computer, monkeypatch, capsys
):
    computer.answers(monkeypatch, "", "", "", "", "", "")
    assert cli.main(["setup"]) == 0
    out = capsys.readouterr().out
    assert len(computer.asked) == 6
    questions = (
        *("Who leads", "How hard", "Who writes the code?", "Whose opinions"),
        *("Which folder should the copies", "Which folder gets the projects"),
    )
    places = [out.index(f"\n{words}") for words in questions]
    assert places == sorted(places)
    assert "on this same disk" in out  # no ~/Dropbox here
    cfg = computer.config(monkeypatch)
    assert {role: cfg.roles[role] for role in ("developer", "last-attempt", "checkpoint")} == {
        "developer": ("claude-sonnet",),
        "last-attempt": ("claude-sonnet",),
        "checkpoint": ("claude-sonnet",),
    }
    others = set(cfg.roles) - {"developer", "last-attempt", "checkpoint"}
    assert others == {"escalation", "lead-ticket", "review", "narrative", "planner"}
    assert {cfg.roles[role] for role in others} == {("claude-opus",)}
    assert set(cfg.agents) == {"claude-sonnet", "claude-opus"} and cfg.lm_model == ""
    assert {agent.effort for agent in cfg.agents.values()} == {""}
    assert "[local_model]" not in computer.machine.read_text()
    assert cfg.backup is not None
    assert cfg.backup.dir == computer.home / ".local/share/software-factory/backups"
    assert computer.owner.read_text() == (setup.TEMPLATES / "owner.md").read_text()
    # it ends with what to do next
    assert out.index("softfield init") < out.index("softfield notify setup") > out.index("Wrote")


def test_the_copies_go_to_dropbox_by_default_when_there_is_one(computer, monkeypatch, capsys):
    (computer.home / "Dropbox").mkdir()
    computer.answers(monkeypatch, "", "", "", "", "", "")
    assert cli.main(["setup"]) == 0
    assert "on this same disk" not in capsys.readouterr().out
    cfg = computer.config(monkeypatch)
    assert cfg.backup is not None
    assert cfg.backup.dir == computer.home / "Dropbox/software-factory-backups"


def test_a_local_model_develops_first_when_chosen(computer, monkeypatch, capsys):
    computer.models = ["text-embedding-nomic-embed-text-v1.5", QWEN, GEMMA]
    # 5 isn't on the list of who writes the code: asked again
    computer.answers(monkeypatch, "", "", "5", "4", "2", "~/copies", "")
    assert cli.main(["setup"]) == 0
    out = capsys.readouterr().out
    assert "  1. Claude Sonnet\n  2. Claude Opus" in out
    assert f"  3. {QWEN} on this computer, then Claude" in out
    assert f"  4. {GEMMA} on this computer, then Claude" in out
    assert f"Who writes the code: {GEMMA}, then Claude when it fails." in out
    assert "text-embedding" not in out  # it can't write code
    cfg = computer.config(monkeypatch)
    local = cfg.agent_for("developer")
    assert (local.harness, local.model) == ("opencode", f"lmstudio/{GEMMA}")
    assert (cfg.lm_base_url, cfg.lm_model) == ("http://127.0.0.1:1234", GEMMA)
    assert cfg.roles["developer"] == (local.id,)
    assert cfg.roles["last-attempt"] == ("claude-sonnet", local.id)  # ADR 58
    assert cfg.roles["checkpoint"] == ("claude-sonnet", "claude-opus")
    assert cfg.backup is not None and cfg.backup.dir == computer.home / "copies"
    assert not computer.owner.exists()  # the author's opinions are the package's own


@pytest.mark.parametrize(
    "models", [None, [], ["text-embedding-x"]], ids=["no server", "no model", "no coder"]
)
def test_a_local_model_is_offered_only_when_one_can_run(computer, monkeypatch, capsys, models):
    computer.models = models
    computer.answers(monkeypatch, "", "", "", "", "", "")
    assert cli.main(["setup"]) == 0
    assert "on this computer, then Claude" not in capsys.readouterr().out
    computer.machine.unlink()
    flags = ["--lead", "opus", "--effort", "default", "--developer", "local", "--model", QWEN]
    assert cli.main(["setup", *ALL_FLAGS, *flags]) == 1
    assert "no local model can develop here yet" in capsys.readouterr().out
    assert not computer.machine.exists()


def test_with_every_answer_in_a_flag_nothing_is_asked(computer, monkeypatch, tmp_path):
    computer.models = [QWEN]
    computer.answers(monkeypatch)  # any question fails: nobody types
    monkeypatch.chdir(tmp_path)
    flags = ["--developer", "local", "--model", QWEN, "--opinions", "author", "--backup", "copies"]
    flags += ["--projects", "/srv/p"]
    assert cli.main(["setup", *flags, "--lead", "sonnet", "--effort", "xhigh"]) == 0
    assert computer.asked == [] and not computer.owner.exists()
    cfg = computer.config(monkeypatch)
    assert cfg.roles["planner"] == ("claude-sonnet",)
    assert cfg.agents["claude-sonnet"].effort == "xhigh"
    assert cfg.agent_for("developer").model == f"lmstudio/{QWEN}"
    # a folder given from where you are is that one from anywhere
    assert cfg.backup is not None and cfg.backup.dir == tmp_path / "copies"


@pytest.mark.parametrize(
    ("flags", "says"),
    [
        ([], ["--developer sonnet|opus|local", "--opinions mine|author", "--backup <folder>"]),
        (ALL_FLAGS[2:], ["--developer sonnet|opus|local"]),
        (ALL_FLAGS[:4], ["--backup <folder>"]),
        ([*ALL_FLAGS, "--developer", "local"], [f"--model <{QWEN}>"]),
        ([*ALL_FLAGS, "--developer", "local", "--model", "typo"], ["LM Studio has no typo"]),
        ([*ALL_FLAGS, "--model", QWEN], ["--model goes with `--developer local`"]),
        ([*ALL_FLAGS, "--backup", ""], ["--backup needs a folder"]),
        ([*ALL_FLAGS, "--projects", ""], ["--projects needs a folder"]),
        ([*ALL_FLAGS, "--projects", "  "], ["--projects needs a folder"]),
    ],
)
def test_without_a_terminal_a_missing_or_wrong_flag_writes_nothing(computer, capsys, flags, says):
    computer.models = [QWEN]
    assert cli.main(["setup", *flags]) == 1
    last = capsys.readouterr().out.splitlines()[-1]
    assert all(words in last for words in says)
    if "no terminal" in last:  # the missing ones, and no other
        assert last.endswith(f"add {' '.join(says)}")
    assert not computer.folder.exists()


@pytest.mark.parametrize("stop", [EOFError, KeyboardInterrupt])
def test_stopping_at_a_question_writes_nothing(computer, monkeypatch, capsys, stop):
    computer.answers(monkeypatch)

    def leave(prompt: str) -> str:
        raise stop

    monkeypatch.setattr("builtins.input", leave)
    assert cli.main(["setup"]) == 1
    assert "nothing was written" in capsys.readouterr().out
    assert not computer.folder.exists()


def test_a_machine_file_already_there_is_checked_and_never_changed(computer, capsys):
    computer.folder.mkdir(parents=True)
    computer.machine.write_text(MACHINE.read_text())
    assert cli.main(["setup", *ALL_FLAGS]) == 0
    out = capsys.readouterr().out
    assert "  ok  git" in out and f"  ok  {computer.machine} loads" in out
    assert "nothing was changed" in out and "softfield init" in out
    assert computer.machine.read_text() == MACHINE.read_text()
    assert not computer.owner.exists()


@pytest.mark.parametrize(
    ("text", "says"),
    [
        ('[notify]\nntfy = "https://ntfy.sh/x"\n', "has no claude"),  # `notify setup` came first
        ("[claude\n", "doesn't load"),
        (MACHINE.read_text().replace("\nreview = ", "\n# review = "), "says nobody for review"),
    ],
)
def test_a_machine_file_no_project_runs_on_is_said_with_the_way_out(computer, capsys, text, says):
    computer.folder.mkdir(parents=True)
    computer.machine.write_text(text)
    assert cli.main(["setup"]) == 1
    line = _line(capsys.readouterr().out, f"--  {computer.machine}")
    way_out = "softfield setup --again" if says != "doesn't load" else "run `softfield setup` again"
    assert says in line and way_out in line
    assert computer.machine.read_text() == text


LEAD_ROLES = ("planner", "review", "lead-ticket", "escalation", "narrative")


@pytest.mark.parametrize("lead", ["opus", "sonnet"])
@pytest.mark.parametrize("developer", ["claude", "sonnet", "opus", "local"])
def test_the_roles_follow_who_leads_and_who_writes_the_code(computer, monkeypatch, lead, developer):
    """F204 D15."""
    computer.models = [QWEN]
    flags = [*ALL_FLAGS, "--lead", lead, "--developer", developer]
    if developer == "local":
        flags += ["--model", QWEN]
    assert cli.main(["setup", *flags]) == 0
    cfg = computer.config(monkeypatch)
    leader, local = f"claude-{lead}", "local-qwen3-6-35b-a3b"
    assert {cfg.roles[role] for role in LEAD_ROLES} == {(leader,)}
    if developer == "local":
        assert cfg.roles["developer"] == (local,)
        assert cfg.roles["last-attempt"] == ("claude-sonnet", local)  # ADR 58
        both = ("claude-sonnet", "claude-opus")
        assert cfg.roles["checkpoint"] == (both if lead == "opus" else ("claude-sonnet",))
    else:
        coder = "claude-opus" if developer == "opus" else "claude-sonnet"
        assert cfg.roles["developer"] == cfg.roles["last-attempt"] == (coder,)
        assert cfg.roles["checkpoint"] == ("claude-sonnet",)
    assert all(len(set(agents)) == len(agents) for agents in cfg.roles.values())


def test_the_lead_and_its_effort_are_asked_and_said_at_the_end(computer, monkeypatch, capsys):
    computer.answers(monkeypatch, "2", "6", "2", "", "", "")  # Sonnet, max; Opus writes the code
    assert cli.main(["setup"]) == 0
    out = capsys.readouterr().out
    assert "More effort uses more of Claude's allowance" in out
    levels = ["Claude Code's own choice", "low", "medium", "high", "xhigh", "max"]
    assert "\n".join(f"  {n}. {level}" for n, level in enumerate(levels, 1)) in out
    assert "Who leads: Claude Sonnet, at max effort." in out
    assert "Who writes the code: Claude Opus." in out and "applies to both" not in out
    agents = computer.config(monkeypatch).agents
    assert (agents["claude-sonnet"].effort, agents["claude-opus"].effort) == ("max", "")


@pytest.mark.parametrize(
    ("flags", "both"),
    [
        (["--lead", "opus", "--developer", "opus", "--effort", "high"], True),
        (["--lead", "sonnet", "--developer", "claude"], True),
        (["--lead", "opus", "--developer", "sonnet", "--effort", "high"], False),
        (["--lead", "sonnet", "--developer", "local", "--model", QWEN], False),
    ],
)
def test_setup_says_when_one_effort_applies_to_both(computer, capsys, flags, both):
    computer.models = [QWEN]
    assert cli.main(["setup", *ALL_FLAGS, *flags]) == 0
    assert ("the effort applies to both" in capsys.readouterr().out) is both


def test_without_a_terminal_a_missing_lead_and_effort_take_their_defaults(computer, capsys):
    assert cli.main(["setup", *ALL_FLAGS]) == 0
    text = computer.machine.read_text()
    assert text == setup.machine_settings(None, "/mnt/copies")
    out = capsys.readouterr().out
    assert "Who leads: Claude Opus, at the effort Claude Code chooses." in out
    computer.machine.unlink()
    assert cli.main(["setup", *ALL_FLAGS, "--lead", "opus", "--effort", "default"]) == 0
    assert computer.machine.read_text() == text


def test_an_owner_page_already_there_is_kept_and_not_asked_about(computer, monkeypatch, capsys):
    computer.folder.mkdir(parents=True)
    computer.owner.write_text("mine already\n")
    assert cli.main(["setup", *ALL_FLAGS[:3], "author", *ALL_FLAGS[4:]]) == 1  # it would do nothing
    assert "stands in for the author's opinions" in capsys.readouterr().out
    computer.answers(monkeypatch, "", "", "", "", "")  # all but the opinions
    assert cli.main(["setup"]) == 0
    assert computer.owner.read_text() == "mine already\n" and computer.machine.is_file()


@pytest.mark.parametrize("name", ["factory.toml", "owner.md"])
def test_a_link_to_a_file_that_is_away_is_never_written_through(computer, capsys, name):
    """Isolation: settings kept elsewhere and linked here (dotfiles, a disk not mounted)."""
    computer.folder.mkdir(parents=True)
    away = computer.home / "away" / name
    away.parent.mkdir()
    (computer.folder / name).symlink_to(away)
    cli.main(["setup", *ALL_FLAGS])
    assert not away.exists() and (computer.folder / name).is_symlink()


def test_a_machine_file_made_during_the_questions_is_not_written_over(computer):
    computer.folder.mkdir(parents=True)
    computer.machine.write_text("theirs")
    with pytest.raises(FileExistsError):
        setup.write_machine(setup.Answers("claude", None, "author", "/mnt/copies"))
    assert computer.machine.read_text() == "theirs"


def test_a_name_with_quotes_stays_one_value_in_the_settings(computer):
    """Isolation: what LM Studio or a flag says is a value, never more lines of settings."""
    model = 'odd"\n[claude]\nx = "{backup}'
    folder = '/mnt/a "b"\n{model}'
    data = tomllib.loads(setup.machine_settings(model, folder))
    assert data["local_model"]["model"] == model and data["backup"]["dir"] == folder
    assert data["claude"]["reserve"] == 0.3
    assert data["agents"][data["roles"]["developer"][0]]["model"] == f"lmstudio/{model}"


@pytest.mark.parametrize("model", [None, QWEN])
def test_the_settings_are_plain_and_say_what_each_line_is(model):
    text = setup.machine_settings(model, "/mnt/copies")
    assert not re.search(r"ADR|\bF\d|ollama|copilot|20\d\d-|<local>|[{}]", text, re.IGNORECASE)
    for line in text.splitlines():
        if " = " in line and not line.startswith("#"):
            assert re.search(r"  # \w", line), line


def test_the_neutral_owner_page_is_short_and_nobodys_history():
    text = (setup.TEMPLATES / "owner.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 25
    for words in ("Ask me only for", "Plain words", "Push back", "Add your own"):
        assert words in text
    assert not re.search(r"20\d\d-|LM Studio|Dropbox|CPU", text)


def test_the_one_look_outside_takes_failure_for_missing(monkeypatch):
    """`_outside` itself: exit codes, a command that isn't there, an address nobody serves."""
    assert setup._outside(["git", "--version"])
    assert setup._outside(["git", "no-such-command"]) is None
    assert setup._outside(["no-such-command-here"]) is None

    def refused(*args, **kwargs):
        raise ConnectionRefusedError

    monkeypatch.setattr("urllib.request.urlopen", refused)
    assert setup._outside(MODELS) is None
    for answer in ("not json", "[]", '{"data": [1]}', '{"error": "x"}'):
        monkeypatch.setattr(setup, "_outside", lambda call, answer=answer: answer)
        assert setup._served_models() == []


def test_removing_the_dot_folder_leaves_the_repo_as_it_was(tmp_path):
    """ADR 41 item 1: the factory's footprint is its folder."""
    folder = tmp_path / "shop"
    folder.mkdir()
    git(folder, "init", "-q", "-b", "main")
    git(folder, "config", "user.email", "t@example.com")
    git(folder, "config", "user.name", "Test")
    (folder / "AGENTS.md").write_text("ours\n")
    (folder / "CLAUDE.md").write_text("ours too\n")
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", "init")
    before = git(folder, "rev-parse", "HEAD").strip()
    setup.init(folder, tmp_path / "m.sqlite")
    readme = (folder / ".softfield/README.md").read_text()
    git(folder, "rm", "-rq", ".softfield")
    assert git(folder, "diff", "--stat", before).strip() == ""
    assert (folder / "AGENTS.md").read_text() == "ours\n"
    # The one thing outside the folder, a setting in .git, and the README owns up to it (F3)
    assert git(folder, "config", "core.hooksPath").strip() == ".softfield/hooks"
    assert "git config --unset core.hooksPath" in readme and "softfield check-all" in readme


def test_softfield_lead_starts_claude_with_the_factorys_context(tmp_path, monkeypatch):
    """ADR 41 item 3: a plain `claude` stays plain; this one has the brief."""
    monkeypatch.setattr("runner.config.HOME", Path(setup.__file__).parents[1])
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "project.md").write_text("# Project rule\n")
    command = setup.lead_command(tmp_path, ["--model", "opus"])
    assert command[0] == "claude" and command[-2:] == ["--model", "opus"]
    system = command[command.index("--append-system-prompt") + 1]
    assert "Challenge the owner" in system and "# Project rule" in system
    assert "When the lead is Claude" in system
    assert command[command.index("--add-dir") + 1] == str(config.INSTRUCTIONS)


def test_a_new_projects_developers_and_lead_read_the_python_guide(tmp_path, monkeypatch):
    """F121 D7: injected, as the factory's other files are (ADR 41 item 2)."""
    home = Path(setup.__file__).parents[1]
    monkeypatch.setattr("runner.config.HOME", home)
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, tmp_path / "m.sqlite")
    guide = home / "runner/instructions/stacks/python.md"
    instructions = prompts.developer_instructions(home, folder)
    # before the project's own rules, which win
    project = str(folder / ".softfield/project.md")
    assert instructions.index(str(guide)) < instructions.index(project)
    command = setup.lead_command(folder, [])
    system = command[command.index("--append-system-prompt") + 1]
    assert guide.read_text(encoding="utf-8").strip() in system


def test_doctor_names_a_missing_guide(tmp_path, machine):
    db = tmp_path / "m.sqlite"
    folder = tmp_path / "ducks"
    folder.mkdir()
    setup.init(folder, db)
    toml = folder / ".softfield/project.toml"
    text = toml.read_text()
    toml.write_text(text.replace("[project]\n", '[project]\nstacks = ["javascript"]\n'))
    [found] = setup.doctor(folder, db)
    assert not found.ok and "runner/instructions/stacks/javascript.md" in found.what
    assert ".softfield/stacks/javascript.md" in found.what
    # the project's own guide is enough (F204 D7), and `softfield lead` reads it
    guide = folder / ".softfield/stacks/javascript.md"
    guide.parent.mkdir()
    guide.write_text("# JavaScript here\n")
    assert setup.doctor(folder, db, run_checks=False)[0].ok
    command = setup.lead_command(folder, [])
    assert "# JavaScript here" in command[command.index("--append-system-prompt") + 1]


# --- `softfield setup --again` (F204 D13) -----------------------------------------------------

NOTIFY = '\n[notify]\nntfy = "https://ntfy.sh/s3cr3t-topic"\n'
MINE = (
    '\n[agents."my.agent"]\nharness = "claude"\nmodel = "haiku"\nrating = 3\n'
    'windows = [{ name = "month", capacity = 200 }]\nco_author = "Me <me@example.com>"\n'
)
FLAGS_CLAUDE = ["--developer", "claude", "--backup", "/mnt/copies"]


def _settled(computer: Computer, model: str | None = None) -> str:
    """A computer already set up, as `softfield setup` leaves it."""
    computer.folder.mkdir(parents=True)
    text = setup.machine_settings(model, "/mnt/copies")
    computer.machine.write_text(text)
    computer.owner.write_text("my opinions\n")
    return text


def _kept(computer: Computer) -> list[Path]:
    return sorted(computer.folder.glob("factory-*.toml"))


def _new(computer: Computer) -> dict[str, Any]:
    return tomllib.loads(computer.machine.read_text())


def _unchanged(computer: Computer, old: str) -> None:
    assert computer.machine.read_text() == old
    assert _kept(computer) == []


def test_again_asks_with_the_present_answers_as_defaults(computer, monkeypatch, capsys):
    computer.models = [GEMMA, QWEN]
    old = _settled(computer, QWEN)
    computer.answers(
        monkeypatch, "", "", "", "", ""
    )  # Enter at all but the opinions: a page is there
    assert cli.main(["setup", "--again"]) == 0
    out = capsys.readouterr().out
    assert computer.asked == ["[1] ", "[1] ", "[4] ", "[/mnt/copies] ", "[~/projects] "]
    assert _new(computer) == tomllib.loads(old)
    [kept] = _kept(computer)
    assert kept.read_text() == old and str(kept) in out
    assert computer.owner.read_text() == "my opinions\n"
    assert "not carried over" not in out.lower() and "put one back" not in out


def test_again_dates_the_old_file_by_the_owners_day(computer, monkeypatch):
    """Not the UTC day: the owner looks for the file by the date they ran it."""
    _settled(computer)
    monkeypatch.setattr(cli, "_today", lambda: date(2026, 1, 2))
    assert cli.main(["setup", "--again", *FLAGS_CLAUDE]) == 0
    assert [path.name for path in _kept(computer)] == ["factory-2026-01-02.toml"]


def test_again_adds_a_local_model_and_takes_the_flags(computer, capsys):
    computer.models = [QWEN]
    _settled(computer)
    flags = ["--developer", "local", "--model", QWEN, "--backup", "/mnt/other"]
    assert cli.main(["setup", "--again", *flags]) == 0
    assert _new(computer) == tomllib.loads(setup.machine_settings(QWEN, "/mnt/other"))
    # an answer's own changes are not a value of yours that was lost
    assert "put one back" not in capsys.readouterr().out


def test_again_keeps_a_local_model_that_nothing_serves_now(computer, monkeypatch):
    old = _settled(computer, QWEN)
    computer.answers(monkeypatch, "", "", "", "", "")
    assert cli.main(["setup", "--again"]) == 0
    assert _new(computer) == tomllib.loads(old)


def test_again_asks_about_opinions_only_without_a_page(computer, monkeypatch):
    _settled(computer)
    computer.owner.unlink()
    computer.answers(monkeypatch, "", "", "", "", "", "")
    assert cli.main(["setup", "--again"]) == 0
    assert computer.asked[3] == "[2] " and not computer.owner.exists()  # the author's, as now


def test_again_carries_the_tables_the_new_file_lacks(computer, capsys):
    computer.models = [QWEN]
    text = _settled(computer, QWEN)
    extra = NOTIFY + MINE + "\n[[seen]]\nwhen = 2026-01-02\n"
    computer.machine.write_text(text.replace('"~/projects"', '"/srv/p"') + extra)
    before = _new(computer)
    assert cli.main(["setup", "--again", *FLAGS_CLAUDE]) == 0
    out = capsys.readouterr().out
    new = _new(computer)
    for name in ("notify", "projects", "seen"):
        assert new[name] == before[name]
    assert new["agents"]["my.agent"] == before["agents"]["my.agent"]
    # the answer drops the local model: its agent and its table go, and it is said
    assert set(new["agents"]) == {"claude-sonnet", "claude-opus", "my.agent"}
    assert "local_model" not in new
    assert "[agents.local-qwen3-6-35b-a3b]" in _line(out, "Not carried over")
    assert "s3cr3t" not in out  # the topic is the only lock on the notifications


def test_again_keeps_the_local_model_table_for_an_agent_of_your_own(computer):
    computer.models = [QWEN]
    text = _settled(computer, QWEN)
    own = '\n[agents.mine]\nharness = "opencode"\nmodel = "lmstudio/other"\nrating = 4\n'
    computer.machine.write_text(text + own)
    assert cli.main(["setup", "--again", *FLAGS_CLAUDE]) == 0
    assert _new(computer)["agents"]["mine"]["model"] == "lmstudio/other"
    assert _new(computer)["local_model"]["model"] == QWEN


def test_again_lists_each_value_of_yours_that_it_does_not_carry(computer, capsys):
    text = _settled(computer)
    text = text.replace("reserve = 0.3  ", "reserve = 0.5  ")
    text = text.replace('review = ["claude-opus"]', 'review = ["claude-sonnet"]')
    text = text.replace("[claude]\n", "[claude]\nlead_first_up_to = 2\n")
    computer.machine.write_text(text)
    assert cli.main(["setup", "--again", *FLAGS_CLAUDE]) == 0
    out = capsys.readouterr().out
    assert "softfield config edit" in _line(out, "put one back")
    assert "was 0.5, now 0.3" in _line(out, "[claude] reserve")
    assert 'was ["claude-sonnet"], now ["claude-opus"]' in _line(out, "[roles] review")
    assert "was 2, now not set" in _line(out, "[claude] lead_first_up_to")
    assert _new(computer)["claude"]["reserve"] == 0.3


@pytest.mark.parametrize("terminal", [True, False])
def test_again_keeps_the_present_lead_effort_and_developer(computer, monkeypatch, capsys, terminal):
    _settled(computer)
    old = setup.machine_settings(None, "/mnt/copies", "sonnet", "xhigh", "opus")
    computer.machine.write_text(old)
    flags: list[str] = []
    if terminal:
        computer.answers(monkeypatch, "", "", "", "", "")
    else:
        flags = ["--developer", "opus", "--backup", "/mnt/copies"]
    assert cli.main(["setup", "--again", *flags]) == 0
    if terminal:
        assert computer.asked == ["[2] ", "[5] ", "[2] ", "[/mnt/copies] ", "[~/projects] "]
    assert computer.machine.read_text() == old
    assert "put one back" not in capsys.readouterr().out


def test_again_lists_a_lead_and_a_developer_setup_does_not_offer(computer, monkeypatch, capsys):
    text = _settled(computer) + MINE
    text = text.replace('planner = ["claude-opus"]', 'planner = ["my.agent"]')
    text = text.replace('developer = ["claude-sonnet"]', 'developer = ["my.agent"]')
    computer.machine.write_text(text)
    computer.answers(monkeypatch, "", "", "", "", "")
    assert cli.main(["setup", "--again"]) == 0
    assert computer.asked[:3] == ["[1] ", "[1] ", "[1] "]
    out = capsys.readouterr().out
    assert 'was ["my.agent"], now ["claude-opus"]' in _line(out, "[roles] planner")
    assert 'was ["my.agent"], now ["claude-sonnet"]' in _line(out, "[roles] developer")
    assert _new(computer)["agents"]["my.agent"]["model"] == "haiku"  # the agent itself stays


def test_again_lists_a_model_of_your_own_under_the_leads_name(computer, capsys):
    text = _settled(computer)
    computer.machine.write_text(text.replace('model = "opus"', 'model = "fable"'))
    assert cli.main(["setup", "--again", *FLAGS_CLAUDE]) == 0
    line = _line(capsys.readouterr().out, "[agents.claude-opus] model")
    assert 'was "fable", now "opus"' in line


def test_again_with_another_lead_says_the_old_ones_effort_is_gone(computer, capsys):
    _settled(computer)
    old = setup.machine_settings(None, "/mnt/copies", "opus", "high")
    computer.machine.write_text(old)
    flags = [*FLAGS_CLAUDE, "--effort", "max"]
    assert cli.main(["setup", "--again", *flags]) == 0
    assert "put one back" not in capsys.readouterr().out  # the effort was answered anew
    computer.machine.write_text(old)
    assert cli.main(["setup", "--again", *flags, "--lead", "sonnet"]) == 0
    line = _line(capsys.readouterr().out, "[agents.claude-opus] effort")
    assert 'was "high", now not set' in line
    assert _new(computer)["agents"]["claude-sonnet"]["effort"] == "max"


def test_the_old_file_never_replaces_another_and_keeps_who_may_read_it(computer):
    old = _settled(computer)
    computer.machine.chmod(0o600)
    taken = computer.folder / "factory-2026-12-25.toml"
    taken.write_text("an earlier one")
    present = setup.present_answers()
    done = setup.write_again(present, present, date(2026, 12, 25))
    assert done.kept == computer.folder / "factory-2026-12-25-2.toml"
    assert taken.read_text() == "an earlier one" and done.kept.read_text() == old
    assert computer.machine.stat().st_mode & 0o777 == 0o600
    assert done.kept.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("stop", [EOFError, KeyboardInterrupt])
def test_again_stopped_at_a_question_changes_nothing(computer, monkeypatch, capsys, stop):
    old = _settled(computer)
    computer.answers(monkeypatch)

    def leave(prompt: str) -> str:
        raise stop

    monkeypatch.setattr("builtins.input", leave)
    assert cli.main(["setup", "--again"]) == 1
    assert "nothing was changed" in capsys.readouterr().out
    _unchanged(computer, old)


@pytest.mark.parametrize(
    ("text", "flags", "says"),
    [
        (None, [], "add --developer sonnet|opus|local --backup <folder>"),
        (None, [*ALL_FLAGS, "--model", QWEN], "--model goes with"),
        ("[claude\n", ALL_FLAGS, "softfield config edit"),
        # an agent of your own that no project loads: carried, so the new file wouldn't either
        ('[agents.mine]\nharness = "claude"\n', ALL_FLAGS, "rating"),
    ],
)
def test_again_refused_changes_nothing(computer, capsys, text, flags, says):
    old = _settled(computer)
    if text is not None:
        old = text
        computer.machine.write_text(text)
    assert cli.main(["setup", "--again", *flags]) == 1
    assert says in capsys.readouterr().out
    _unchanged(computer, old)


@pytest.mark.parametrize("step", ["write_machine", "settings_finding"])
@pytest.mark.parametrize("failure", [OSError, KeyboardInterrupt])
def test_again_failing_at_any_point_puts_the_old_file_back(computer, monkeypatch, step, failure):
    old = _settled(computer)
    computer.owner.unlink()
    present = setup.present_answers()
    real = getattr(setup, step)

    def fail(*args, **kwargs):
        real(*args, **kwargs)  # done, then stopped
        raise failure

    monkeypatch.setattr(setup, step, fail)
    mine = setup.Answers("claude", None, "mine", "/mnt/new")
    with pytest.raises(failure):
        setup.write_again(mine, present, date(2026, 12, 25))
    _unchanged(computer, old)
    assert not computer.owner.exists()


def test_again_puts_the_old_file_back_when_a_page_appears_meanwhile(computer, monkeypatch):
    old = _settled(computer)
    computer.owner.unlink()
    present = setup.present_answers()

    def theirs(*args, **kwargs):
        computer.owner.write_text("theirs\n")
        raise FileExistsError(computer.owner)

    monkeypatch.setattr(setup, "write_machine", theirs)
    with pytest.raises(FileExistsError):
        setup.write_again(present, present, date(2026, 12, 25))
    _unchanged(computer, old)
    assert computer.owner.read_text() == "theirs\n"


@pytest.mark.parametrize("there", [True, False])
def test_again_never_writes_through_a_link(computer, there):
    """Isolation: settings kept elsewhere and linked here."""
    computer.folder.mkdir(parents=True)
    away = computer.home / "away.toml"
    old = setup.machine_settings(None, "/mnt/copies")
    if there:
        away.write_text(old)
    computer.machine.symlink_to(away)
    assert cli.main(["setup", "--again", *ALL_FLAGS]) == (0 if there else 1)
    if there:
        assert away.read_text() == old and not computer.machine.is_symlink()
        [kept] = _kept(computer)
        assert kept.is_symlink() and kept.readlink() == away
    else:
        assert not away.exists() and computer.machine.is_symlink() and _kept(computer) == []


def test_setup_alone_names_again_and_again_with_no_settings_is_a_first_setup(computer, capsys):
    assert cli.main(["setup", "--again", *ALL_FLAGS]) == 0
    assert computer.machine.is_file() and computer.owner.is_file() and _kept(computer) == []
    old = computer.machine.read_text()
    capsys.readouterr()
    assert cli.main(["setup"]) == 0
    assert "softfield setup --again" in _line(capsys.readouterr().out, "nothing was changed")
    _unchanged(computer, old)


# --- where the dashboard's new projects go (f204-17) -------------------------------------------


def _root(computer: Computer) -> str:
    return str(_new(computer)["projects"]["root"])


def test_the_projects_folder_is_the_last_question_and_is_not_made(computer, monkeypatch, capsys):
    computer.answers(monkeypatch, "", "", "", "", "", "~/work")
    assert cli.main(["setup"]) == 0
    out = capsys.readouterr().out
    assert computer.asked[-1] == "[~/projects] "
    question = out.split("Which folder gets the projects")[1].split("\n\n")[0]
    assert "dashboard" in question and "`softfield init` uses the folder it is run in" in question
    assert "Projects started from the dashboard go to ~/work." in out
    assert _root(computer) == "~/work" and not (computer.home / "work").exists()
    assert config.projects_root() == computer.home / "work"
    assert "# Where a project started from the dashboard" in computer.machine.read_text()


def test_without_a_terminal_the_projects_folder_takes_its_default(computer, capsys):
    assert cli.main(["setup", *ALL_FLAGS]) == 0
    assert _root(computer) == "~/projects" and not (computer.home / "projects").exists()
    assert "Projects started from the dashboard go to ~/projects." in capsys.readouterr().out


@pytest.mark.parametrize("given", ["work", "~/work"])
def test_the_projects_flag_is_written_whole_and_keeps_the_tilde(
    computer, monkeypatch, tmp_path, given
):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["setup", *ALL_FLAGS, "--projects", given]) == 0
    assert _root(computer) == (given if given.startswith("~") else str(tmp_path / "work"))


def _live_project(computer: Computer, repo: Path) -> None:
    db = computer.home / ".local/share/software-factory/factory-metrics.sqlite"
    db.parent.mkdir(parents=True, exist_ok=True)
    setup.register(repo, db, repo.name)


@pytest.mark.parametrize("line", [True, False])
def test_again_offers_the_present_projects_folder(computer, monkeypatch, line):
    """The setting; without one, the folder the projects share."""
    old = _settled(computer)
    _live_project(computer, computer.home / "work" / "ducks")
    assert '[projects]\nroot = "~/projects"' in old
    if line:
        old = old.replace('root = "~/projects"', 'root = "/srv/p"')
    else:
        old = old.split("\n# Where a project started")[0]
    computer.machine.write_text(old)
    computer.answers(monkeypatch, "", "", "", "", "")
    assert cli.main(["setup", "--again"]) == 0
    expected = "/srv/p" if line else "~/work"
    assert computer.asked[-1] == f"[{expected}] " and _root(computer) == expected


def test_a_project_right_in_the_home_folder_offers_the_home_folder(computer, monkeypatch):
    old = _settled(computer)
    _live_project(computer, computer.home / "ducks")
    computer.machine.write_text(old.split("\n# Where a project started")[0])
    computer.answers(monkeypatch, "", "", "", "", "")
    assert cli.main(["setup", "--again"]) == 0
    assert computer.asked[-1] == "[~] " and _root(computer) == "~"
    assert config.projects_root() == computer.home


def test_again_keeps_or_lists_what_else_is_under_projects(computer, capsys):
    old = _settled(computer)
    old = old.replace('root = "~/projects"', 'root = "~/projects"\nmine = 3')
    computer.machine.write_text(old + "\n[projects.extra]\nkept = true\n")
    assert cli.main(["setup", "--again", *FLAGS_CLAUDE, "--projects", "/srv/new"]) == 0
    out = capsys.readouterr().out
    assert "was 3, now not set" in _line(out, "[projects] mine")
    assert "[projects] root" not in out  # answered anew
    assert _new(computer)["projects"] == {"root": "/srv/new", "extra": {"kept": True}}


def test_a_database_that_cannot_be_read_never_stops_setup(computer):
    db = computer.home / ".local/share/software-factory/factory-metrics.sqlite"
    db.parent.mkdir(parents=True)
    db.write_text("not a database, and long enough to be read as one " * 20)
    assert cli.main(["setup", *ALL_FLAGS]) == 0
    assert _root(computer) == "~/projects"
