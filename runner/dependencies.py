"""Softfield's dependencies, updated once a week (ADR 71): the coding programs (`runner.tools`),
Node, Python, the Python packages and uv, each to its latest. At the week's first pick on
Softfield itself, in a copy of main: every check runs on the new versions, then they reach main as
one commit. When a check or an install fails, main stays as it was and the desk says which.
Offline, the week is skipped. It never stops the work.

On any project, a set of programs that isn't the one this Softfield names is brought first."""

import json
import os
import re
import shutil
import sqlite3
import tempfile
from pathlib import Path

from runner import metrics, notify, self_update, session, tools
from runner.checks import check_all
from runner.gitops import Git, GitError, with_trailers
from runner.procs import run_bounded
from runner.session import RUNNER_AGENT, Session, doing

KIND = SUBJECT = "dependencies"  # the desk item, one for the machine
UPDATED = "dependencies:"  # `metrics.once` names: a week's update
BROUGHT = "tools:"  # and a day's try at bringing the programs
TIMEOUT = 600  # seconds, each command
NODE = Path("runner") / "node"
MESSAGE = "The week's updates of what Softfield depends on"
ERROR_MAX = 300  # characters


class Offline(Exception):
    """An index that didn't answer: nothing is wrong with the versions."""


def check_dependencies(s: Session) -> None:
    """At a pick: the programs this Softfield names, then the week's update when it is due."""
    if s.db is None or s.state.owner_pause is not None:
        return
    try:
        _bring(s, s.db)
        _weekly(s, s.db)
    except Exception as exc:  # housekeeping never stops the work
        _say(s, f"the dependencies' update failed ({type(exc).__name__}: {exc})")


def _say(s: Session, words: str) -> None:
    s.log(f"[{RUNNER_AGENT}] {words}")


def _bring(s: Session, db: sqlite3.Connection) -> None:
    """The programs the running code names, before any job starts: after `live` followed an
    update, or on a machine that has none yet. One try a day; until it works, the set in use
    or the machine's own programs go on."""
    used = {a.harness for ids in s.cfg.roles.values() for i in ids if (a := s.cfg.agents.get(i))}
    if not tools.stale(used):
        return
    at = session.now()
    if not metrics.once(db, f"{BROUGHT}{at.date()}:{tools.wanted()}", at.isoformat()):
        return
    with doing(s, "installing pi, OpenCode and Copilot"):
        try:
            tools.follow()
        except tools.ToolsError as exc:
            _say(s, f"the coding programs couldn't be installed, so the ones before stay: {exc}")
            return
    found = ", ".join(f"{name} {tools.version(name)}" for name in tools.PACKAGES)
    _say(s, f"the coding programs are installed: {found}")


def _weekly(s: Session, db: sqlite3.Connection) -> None:
    home = self_update.softfield_repo()
    if home is None or home.resolve() != s.repo.resolve() or not s.git.is_clean():
        return
    if s.git.current_branch() != s.git.main:
        return
    at = session.now()
    year, week, _ = at.date().isocalendar()
    if not metrics.once(db, f"{UPDATED}{year}-{week:02}", at.isoformat()):
        return
    with doing(s, "updating what Softfield depends on"):
        try:
            words = update(s.repo, s.cfg.gate_timeout)
        except Offline as exc:
            _say(s, f"no update of the dependencies this week: {exc}")
            return
        except (tools.ToolsError, GitError, OSError, ValueError) as exc:
            _tell(s, db, " ".join(str(exc).split())[:ERROR_MAX])
            return
    _say(s, words)
    metrics.resolve_machine_items(db, KIND, session.now().isoformat())


def _tell(s: Session, db: sqlite3.Connection, why: str) -> None:
    _say(s, f"the dependencies' update was dropped: {why}")
    if s.project_id is None:
        return
    text = (
        f"This week's update of what Softfield depends on was dropped: {why}. Everything stays on"
        " the versions before, and next week tries again. If the same check fails twice, plant"
        " a card for it."
    )
    at = session.now().isoformat()
    metrics.upsert_owner_item(db, s.project_id, KIND, SUBJECT, text=text, command="", created=at)
    session._notify(s, *notify.item_message(KIND, SUBJECT))


def update(repo: Path, timeout: int) -> str:
    """The latest of everything, checked in a copy of ``repo``'s main, then main moved to it.
    What happened, in one line; `ToolsError` with the reason when nothing was updated."""
    git = Git(repo)
    base = git.head()
    with tempfile.TemporaryDirectory(prefix="softfield-update-") as folder:
        tree = Path(folder) / "tree"
        git.run("worktree", "add", "-q", "--detach", str(tree), base)
        try:
            bump(tree)
            copy = Git(tree)
            if copy.is_clean():
                return "everything Softfield depends on is the latest already"
            tools.bring(tree / NODE)  # an install that fails is known before main moves
            results = check_all(tree, timeout, fix=True)
            if failed := [r.name for r in results if not r.ok]:
                raise tools.ToolsError(f"{', '.join(failed)} failed on the new versions")
            copy.commit_all(with_trailers(MESSAGE, agent=RUNNER_AGENT))
            if git.head() != base or not git.is_clean():
                raise tools.ToolsError("main moved while the checks ran")
            git.run("merge", "-q", "--ff-only", copy.head())
        finally:
            git.run("worktree", "remove", "--force", str(tree), check=False)
            git.run("worktree", "prune", check=False)
    return "what Softfield depends on is updated, and every check passes on it"


# --- the latest of each ---------------------------------------------------------------------


def bump(tree: Path) -> None:
    """Write the latest versions in ``tree``'s files. Installs uv and Python only."""
    _uv_itself()
    _python(tree)
    _run(["uv", "lock", "--upgrade", "--quiet"], tree)
    node = tree / NODE
    _node(node)
    _programs(node)


def _run(command: list[str], cwd: Path) -> str:
    code, out, err = run_bounded(command, cwd, TIMEOUT)
    if code == 0:
        return out
    why = f"{command[0]} {command[1]}: {err.strip() or out.strip() or 'no answer'}"
    raise Offline(why[-ERROR_MAX:]) if _no_network(why) else tools.ToolsError(why[-ERROR_MAX:])


def _no_network(words: str) -> bool:
    signs = ("dns error", "error sending request", "failed to fetch", "ENOTFOUND", "EAI_AGAIN")
    return any(sign.lower() in words.lower() for sign in signs)


def _uv_itself() -> None:
    """uv (the owner, 2026-12-31): by its own installer's way, else in the Python environment it
    was put in. One from a package manager is that manager's. Best effort."""
    if run_bounded(["uv", "self", "update", "--quiet"], Path.home(), TIMEOUT)[0] == 0:
        return
    python = Path(os.path.realpath(shutil.which("uv") or "")).parent / "python"
    if (python.parent.parent / "pyvenv.cfg").is_file():
        install = ["uv", "pip", "install", "--quiet", "--python", str(python)]
        run_bounded([*install, "--exclude-newer", "3 days", "-U", "uv"], Path.home(), TIMEOUT)


def _python(tree: Path) -> None:
    """The latest Python uv offers, in `.python-version` and wherever `pyproject.toml` says it."""
    listed = json.loads(
        _run(["uv", "python", "list", "--only-downloads", "--output-format", "json"], tree)
    )
    offered = [
        tuple(int(n) for n in found["version"].split("."))
        for found in listed
        if found["implementation"] == "cpython" and re.fullmatch(r"[\d.]+", found["version"])
    ]
    if not offered:
        raise Offline("uv offers no Python")
    major, minor, *_ = max(offered)
    file, project = tree / ".python-version", tree / "pyproject.toml"
    before = file.read_text(encoding="utf-8").strip()
    if before != f"{major}.{minor}":
        old_major, old_minor = (int(n) for n in before.split(".")[:2])
        text = project.read_text(encoding="utf-8")
        for old, new in (
            (
                f">={old_major}.{old_minor},<{old_major}.{old_minor + 1}",
                f">={major}.{minor},<{major}.{minor + 1}",
            ),
            (f'python_version = "{before}"', f'python_version = "{major}.{minor}"'),
            (f'"py{old_major}{old_minor}"', f'"py{major}{minor}"'),
        ):
            text = text.replace(old, new)
        project.write_text(text, encoding="utf-8")
        file.write_text(f"{major}.{minor}\n", encoding="utf-8")
    # the latest patch of it: `.python-version` names none, so any installed one would do
    _run(["uv", "python", "install", "--upgrade", f"{major}.{minor}"], tree)


def _node(folder: Path) -> None:
    """Node's latest long-term version."""
    try:
        listed = json.loads(tools.fetch(f"{tools.NODE_SITE}/index.json"))
    except tools.ToolsError as exc:
        raise Offline(str(exc)) from exc
    versions = [found["version"].removeprefix("v") for found in listed if found["lts"]]
    latest = max(versions, key=lambda version: tuple(int(n) for n in version.split(".")))
    (folder / ".node-version").write_text(f"{latest}\n", encoding="utf-8")


def _programs(folder: Path) -> None:
    """The three programs and what they bring, the latest that has been out three days (npm's own
    wait, in `.npmrc`). One written without ``^`` stays at its version (ADR 71 item 8)."""
    wanted = json.loads((folder / "package.json").read_text(encoding="utf-8"))["dependencies"]
    latest = [f"{name}@latest" for name, asked in wanted.items() if asked.startswith("^")]
    # from nothing, as `npm update` leaves what the programs bring where the lock has it
    (folder / "package-lock.json").unlink(missing_ok=True)
    try:
        tools.npm(["install", "--package-lock-only", "--ignore-scripts", *latest], folder)
    except tools.ToolsError as exc:
        raise Offline(str(exc)) if _no_network(str(exc)) else exc from exc
