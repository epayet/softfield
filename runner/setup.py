"""`softfield setup`, `softfield init`, `softfield doctor` and `softfield service install`
(ADR 30 items 5, 7, 8; F204).

``setup`` checks what is installed on a new computer and writes its settings, once.
``init`` writes the factory's files into the folder it runs in, new or existing, and hands over
to an interactive Claude session that sets the rest up with the owner
(``runner/instructions/bootstrap.md``). ``doctor`` says whether a project is ready for the web;
``create`` adds it to the factory once it is (F236). ``service``
writes the systemd user units that keep the runner and the dashboard up.
"""

import json
import os
import re
import shutil
import sqlite3
import subprocess
import tomllib
import unicodedata
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import date, time
from http.client import HTTPException
from pathlib import Path
from string import ascii_lowercase
from tempfile import TemporaryDirectory
from typing import Any

from runner import card_docs, checks, config, metrics, planner, prompts, tools
from runner.claude import MEMORY_OFF
from runner.config import PROJECT_TOML, ConfigError, load_config
from runner.gitops import Git, GitError
from runner.tasks import TaskError, milestone_key

TEMPLATES = Path(__file__).parent / "templates"
FACTORY_DIRS = (
    "adr",
    "cards",
    "reviews",
    "tasks/ready",
    "tasks/later",
    "tasks/done",
    "tasks/blocked",
    "tasks/escalated",
)
# What `init` writes, from `templates/`: (template, path in the project), all in the dot folder
# (ADR 41 item 1). An existing file stays as it is.
FILES = (
    ("project.toml", ".softfield/project.toml"),
    ("protected-paths.txt", ".softfield/protected-paths.txt"),
    ("project.md", ".softfield/project.md"),
    ("pre-commit", ".softfield/hooks/pre-commit"),
    ("README.md", ".softfield/README.md"),
    ("gitignore", ".softfield/.gitignore"),
    ("developer.md", ".softfield/developer.md"),
)
_STATUS_RE = re.compile(r"^- \*\*Status:\*\*\s*(\w+)", re.MULTILINE)


class SetupError(RuntimeError):
    pass


def is_new(folder: Path) -> bool:
    """A folder with nothing in it but git's own files is a new project."""
    return not [p for p in folder.iterdir() if p.name not in (".git", ".gitignore")]


def project_name(folder: Path) -> str | None:
    """The name in the folder's project.toml; None without one, or when it can't be read."""
    try:
        text = (folder / PROJECT_TOML).read_text(encoding="utf-8")
        return str(tomllib.loads(text)["project"]["name"])
    except OSError, KeyError, ValueError:
        return None


def carrying_on(folder: Path, db: Path) -> str | None:
    """The origin ("new" or "existing") of a folder set up by `init` whose project no row of the
    database holds: `init` there again carries the setup on and writes nothing (F236 D6). None
    for any other folder."""
    if not (folder / PROJECT_TOML).is_file():
        return None
    conn = metrics.open_db(db)
    try:
        state = metrics.project_state(conn, project_name(folder) or folder.name)
    finally:
        conn.close()
    if state is not None:
        return None
    try:
        data = tomllib.loads((folder / PROJECT_TOML).read_text(encoding="utf-8"))
        return str(data["project"].get("origin", "existing"))
    except OSError, KeyError, ValueError:
        return "existing"


def carry_on_opening(name: str) -> str:
    return (
        f"Carry on the setup of {name}: run `softfield doctor` first and pick up from what it says."
    )


def _decide(
    folder: Path,
    db: Path,
    previous: str | None,
    ask: Callable[[str, list[str]], str] | None,
    yes: bool = False,
    confirm: Callable[[str], str] | None = None,
) -> tuple[str, str, str | None]:
    """What ``init`` does about a project the database already holds under the folder's name
    (F136 D1, D2, D4), before it writes anything. Returns (the new project's name, "new",
    "continue" or "keep", the old row to rename)."""
    named = project_name(folder)
    name = named or folder.name
    is_project = (folder / PROJECT_TOML).is_file()
    conn = metrics.open_db(db)
    try:
        state = metrics.project_state(conn, name)
        if state is None:
            if is_project:
                raise SetupError(f"{folder} is a project already: `softfield doctor` says what")
            return name, "new", None
        repo, paused = state
        if paused == metrics.FORGOTTEN:
            choices = ["keep"] + (["continue"] if named else [])
            said = f"{name} is a forgotten project in the database (its folder: {repo})."
            old = name
            new_name = name
            goes = _what_goes(conn, name)
        elif is_project:
            raise SetupError(
                f"{folder} is a project already: `softfield doctor` says what it needs"
            )
        elif repo == str(folder):
            return name, "new", None
        else:
            choices = ["keep"]
            new_name = metrics.free_name(conn, name, 2)
            said = f"{name} is a project already, in {repo}; this one would be {new_name}."
            old = None
            goes = ""
    finally:
        conn.close()
    if old is not None:
        choices.append("fresh")
    if previous is not None and previous not in choices:
        raise SetupError(f"--previous {previous} isn't possible here: {' or '.join(choices)}")
    if previous is None:
        if ask is None:
            raise SetupError(
                f"{said} Say what to do with it: `softfield init --previous {'|'.join(choices)}`"
            )
        previous = ask(said, choices)
        if previous not in choices:
            raise SetupError(f"no such choice: {previous}")
        if previous == "fresh":
            typed = (
                confirm(f"Start fresh deletes {goes}.\nType {name} to do it: ") if confirm else ""
            )
            if typed.strip() != name:
                raise SetupError("not confirmed: nothing was changed")
    elif previous == "fresh" and not yes:
        raise SetupError(f"`--previous fresh` deletes {goes}: add --yes to say so")
    return new_name, previous, old


def _what_goes(conn: sqlite3.Connection, name: str) -> str:
    """What "start fresh" deletes of a project, in words."""
    row = conn.execute(
        "SELECT"
        " (SELECT count(*) FROM milestones WHERE project_id = p.id),"
        " (SELECT count(*) FROM tickets WHERE project_id = p.id),"
        " (SELECT count(*) FROM planner_threads WHERE project_id = p.id),"
        " (SELECT count(*) FROM runs WHERE project_id = p.id)"
        " FROM projects p WHERE p.name = ?",
        (name,),
    ).fetchone()
    cards, tickets, threads, runs = row
    return (
        f"{name}'s old entry for good: {cards} cards, {tickets} tickets, {threads} threads,"
        f" {runs} runs and their costs"
    )


_MAIN_LINE = '# main = "main"'  # the template's, uncommented for a repo on another branch


def _main_here(folder: Path, git: Git, named: str) -> str:
    """The branch a repo with commits is on: the project's main (F121 D1). Refused: no branch, a
    dirty tree, or a project.toml already there that has the project on another (``named``)."""
    branch = git.current_branch()
    if branch == "HEAD":
        raise SetupError("this repo is on no branch: check its main branch out first")
    if (folder / PROJECT_TOML).is_file() and branch != named:
        raise SetupError(
            f"{PROJECT_TOML} has this project on {named}, and the repo is on {branch}: check"
            f' {named} out, or write `main = "{branch}"` under [project] there and commit it'
        )
    if not git.is_clean():
        raise SetupError("commit or stash your changes first: init commits what it writes")
    return branch


USUAL_MAINS = ("main", "master")  # taken without a question (F426 D1)


def same_main(flag: str | None, branch: str) -> None:
    """Refuses a `--main` that names another branch than the one the project gets (F426 D3)."""
    if flag is not None and flag != branch:
        raise SetupError(
            f"nothing was changed: --main names {flag!r}, and the project's main would be {branch}."
            " `init` never switches branches: check out the one you want, or leave --main out"
        )


def _agree_to(git: Git, branch: str, confirm: Callable[[str], str] | None) -> None:
    """The owner's yes before a branch that isn't a usual main becomes the project's (F426 D1,
    D2). ``confirm`` is None without a terminal: no guess (D3)."""
    if confirm is None:
        raise SetupError(
            f"this repo is on {branch}, not main or master: check your main branch out and run"
            f" `softfield init` again, or `softfield init --main {branch}` to make {branch} the"
            " project's main"
        )
    also = [
        name
        for name in USUAL_MAINS
        if git.run("rev-parse", "--verify", "-q", f"refs/heads/{name}", check=False).strip()
    ]
    known = f", and has {' and '.join(also)} too" if also else ""
    answer = confirm(
        f"The repo is on {branch}{known}. The factory's commits would land on {branch}.\n"
        f"Make {branch} the project's main? [y/N] "
    )
    if answer.strip().lower() not in ("y", "yes"):
        raise SetupError(
            "nothing was changed: check your main branch out, then run `softfield init` again"
        )


_KEPT_SERIES = ("f", "m")  # Softfield's, and that of a project that names none (F133 D3)


def _free_series(folder: Path, db: Path) -> str:
    """The new project's card letters: the folder name's first letter, else its first two, else
    the first free letter of a to z (two, should all be taken). Never ``f``, ``m`` or the series
    of a project in the factory, read from its repo (F133 D3)."""
    conn = metrics.open_db(db)
    try:
        repos = [p.repo for p in metrics.projects_in_order(conn)]
    finally:
        conn.close()
    used = {*_KEPT_SERIES, *(planner.project_series(Path(repo)) for repo in repos if repo)}
    letters = "".join(c for c in _slug(folder.name) if c in ascii_lowercase)
    candidates: list[str] = [letters[:1], letters[:2], *ascii_lowercase]
    candidates += [a + b for a in ascii_lowercase for b in ascii_lowercase]
    free: str = next(series for series in candidates if series and series not in used)
    return free


def init(
    folder: Path,
    db: Path,
    previous: str | None = None,
    ask: Callable[[str, list[str]], str] | None = None,
    yes: bool = False,
    confirm: Callable[[str], str] | None = None,
    main: str | None = None,
) -> tuple[str, list[str]]:
    """The factory's files in ``folder`` (``git init`` first if needed), committed. The project
    is not registered: `softfield create` does that once `doctor` passes. Returns ("new" or
    "existing", the paths written). The branch an existing repo is on becomes the project's main
    (F121 D1): one that isn't ``USUAL_MAINS`` only on ``confirm``'s yes, or when ``main``
    (`--main`) or a kept project.toml names it (F426). Refuses a folder that is a project
    already, or a dirty repo. A project of the same name in the database means a choice first
    (``previous``, or ``ask``)."""
    name, action, old = _decide(folder, db, previous, ask, yes, confirm)
    if action == "continue":  # nothing written or committed; `create` brings the old entry back
        same_main(main, config.project_main(folder))
        origin = tomllib.loads((folder / PROJECT_TOML).read_text(encoding="utf-8"))["project"].get(
            "origin", "existing"
        )
        return str(origin), []
    origin = "new" if is_new(folder) else "existing"
    git = Git(folder)
    branch = config.project_main(folder)  # a project.toml kept from before may name another
    repo = (folder / ".git").exists()
    born = repo and bool(git.run("rev-parse", "--verify", "-q", "HEAD", check=False).strip())
    if born:
        branch = _main_here(folder, git, branch)
    same_main(main, branch)
    settled = main is not None or (folder / PROJECT_TOML).is_file()  # F426 D3, D4
    if born and not settled and branch not in USUAL_MAINS:
        _agree_to(git, branch, confirm)
    if not repo:
        git.run("init", "-q", "-b", branch)
    elif not born:
        git.run("symbolic-ref", "HEAD", f"refs/heads/{branch}")  # a fresh `git init`: no commit
    written = []
    for directory in FACTORY_DIRS:
        (folder / ".softfield" / directory).mkdir(parents=True, exist_ok=True)
        keep = folder / ".softfield" / directory / ".gitkeep"
        if not any((folder / ".softfield" / directory).iterdir()):
            keep.write_text("")
    for template, rel in FILES:
        path = folder / rel
        if path.exists():
            continue
        path.parent.mkdir(parents=True, exist_ok=True)
        text = (TEMPLATES / template).read_text(encoding="utf-8")
        if path == folder / PROJECT_TOML and branch != config.DEFAULT_MAIN:
            text = text.replace(_MAIN_LINE, f"main = {json.dumps(branch, ensure_ascii=False)} ")
        if path == folder / PROJECT_TOML:
            text = text.replace("{series}", _free_series(folder, db))
        path.write_text(text.replace("{name}", name).replace("{origin}", origin), encoding="utf-8")
        written.append(rel)
    (folder / ".softfield/hooks/pre-commit").chmod(0o755)
    # A developer's BLOCKED.md stays out of git without touching the repo's own .gitignore
    exclude = Path(folder, git.run("rev-parse", "--git-path", "info/exclude").strip())
    exclude.parent.mkdir(parents=True, exist_ok=True)
    kept = exclude.read_text(encoding="utf-8") if exclude.is_file() else ""
    if "BLOCKED.md" not in kept.splitlines():
        exclude.write_text(kept + "BLOCKED.md\n", encoding="utf-8")
    git.run("config", "core.hooksPath", ".softfield/hooks")
    git.run("add", "-A")
    if not git.is_clean():
        git.run(  # the owner's, as every commit is (F312 D3)
            *git.identity(),
            "commit", "-q", "--no-verify", "-m", "softfield init: the factory's files (ADR 30)",
        )  # fmt: skip
    if old is not None:  # forgotten: kept under the first free name-N, or deleted for good
        conn = metrics.open_db(db)
        try:
            if action == "fresh":
                if (old_id := metrics.find_project(conn, old)) is not None:
                    metrics.delete_project(conn, old_id)
            else:
                metrics.rename_project(conn, old, metrics.free_name(conn, old, 1))
        finally:
            conn.close()
    return origin, written


def register(folder: Path, db: Path, name: str | None = None, paused: str | None = None) -> None:
    """The project in the metrics database, last in the owner's order and not paused: the
    runner takes it from its next round. `create` calls it once `doctor`'s checks pass (F236
    D1). A project started from the Projects page comes in ``paused`` "setting up" (ADR 48
    item 3) and goes first, the others one place down (F275 D1). A forgotten row of the same
    folder comes back, history and place included. ``name`` is the one in its project.toml."""
    name = name or folder.name
    conn = metrics.open_db(db)
    try:
        last = max((p.priority for p in metrics.projects_in_order(conn)), default=0)
        metrics.upsert_project(conn, name, repo=str(folder))
        with conn:
            placed = conn.execute(
                "UPDATE projects SET priority = ? WHERE name = ? AND priority = 100",
                (min(last + 1, 99), name),
            ).rowcount  # 0: a row that has its place
        metrics.set_project_paused(conn, name, paused)
        if placed and paused == metrics.SETTING_UP:
            others = [p.name for p in metrics.projects_in_order(conn) if p.name != name]
            metrics.set_project_order(conn, [name, *others])
    finally:
        conn.close()


# --- a project started from the Projects page (F122 D2, ADR 48 items 1 to 3) ------------------

_FIRST_SLUG = "first-version"
_MAX_SLUG = 40
_MAX_TITLE = 120  # the card's title, as a planted one's
_IDEA_WORDS = 4  # an unnamed project's folder: its idea's first words
NO_IDEA = "a new project needs its idea: nothing was made"
# The form's values on the first card, where `form` reads them back for the setup job (F122 D3)
_FIRST_VERSION = "First version of "
_BUILT_WITH = "Built with: "
_LEADS_CHOICE = "what the lead recommends"
_AND = " ·"
_AN_APP = "an app, opened in a browser"
_NOT_AN_APP = "not an app opened in a browser"
_SEED_RE = re.compile(r"# Seed\n\n[^\n]*\n\n(.*)", re.DOTALL)


@dataclass(frozen=True)
class Form:
    """What the owner wrote on the Projects page's form (F122 D2)."""

    name: str
    idea: str
    built_with: str  # empty: the lead recommends
    app: bool


def first_card_name(folder: Path) -> str:
    """The card of a project started from the Projects page, the first of its series (F133 D3);
    a project that names none reads as M1."""
    return f"{planner.project_series(folder)}1-{_FIRST_SLUG}"


def setup_thread(repo: str | None, paused: str | None) -> str | None:
    """The thread a project's setup answers on while it is being set up, from its ``projects``
    row; None otherwise. A row with no repo reads as ``m1``."""
    if paused != metrics.SETTING_UP:
        return None
    return planner.thread_key(first_card_name(Path(repo))) if repo else "m1"


def form(folder: Path, project: str) -> Form:
    """The form a project started from the Projects page was made from, read back from its
    files (`start_project`): the idea word for word from `.softfield/seed.md`, the name, what
    it's built with and whether it's an app from its first card. What's missing (a seed or card
    the setup changed) is left empty, and the name is ``project``'s."""
    seed = folder / ".softfield/seed.md"
    name = first_card_name(folder)
    card = folder / ".softfield/cards" / f"{name}.md"
    key = planner.thread_key(name).upper()
    try:
        found = _SEED_RE.match(seed.read_bytes().decode("utf-8"))  # its line ends as written
    except OSError, UnicodeDecodeError:
        found = None
    idea = found[1] if found else ""
    try:
        text = card.read_text(encoding="utf-8")
    except OSError, UnicodeDecodeError:
        text = ""
    pattern = rf"^# Milestone {key}: {re.escape(_FIRST_VERSION)}(.+)$"
    heading = re.search(pattern, text, re.MULTILINE)
    # the last such line: the idea above it is the owner's, and may hold one of its own
    lines = re.findall(rf"^{re.escape(_BUILT_WITH)}(.*){re.escape(_AND)} (.+)$", text, re.MULTILINE)
    stack = lines[-1] if lines else None
    built_with = stack[0].strip() if stack else ""
    return Form(
        name=heading[1].strip() if heading else project,
        idea=idea,
        built_with="" if built_with == _LEADS_CHOICE else built_with,
        app=stack is not None and stack[1].strip() == _AN_APP,
    )


def _slug(text: str, words: int | None = None) -> str:
    plain = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    found = re.findall(r"[a-z0-9]+", plain)
    return "-".join(found[:words])[:_MAX_SLUG].strip("-")


def _free_folder(root: Path, db: Path, base: str) -> str:
    """``base``, or ``base-N`` for the first N from 2 that is neither a folder in ``root`` nor
    a live project's name. A forgotten project's name is free: `init` keeps the old one aside."""
    conn = metrics.open_db(db)
    try:
        live = {p.name for p in metrics.projects_in_order(conn)}
    finally:
        conn.close()
    name, number = base, 2
    while (root / name).exists() or name in live:
        name, number = f"{base}-{number}", number + 1
    return name


def start_project(
    root: Path,
    db: Path,
    name: str,
    idea: str,
    built_with: str,
    app: bool,
    today: date,
) -> tuple[Path, str]:
    """What `init` and the setup's first steps do, without Claude: ``<root>/<slug>`` with the
    factory's files, the idea byte for byte in `.softfield/seed.md`, the first card of its
    series, in one commit on main; then the project registered paused "setting up", its card on
    its board. The name is never refused (taken: ``-2``; empty: the idea's first words); only
    an empty idea is, before anything is written. Returns (the folder, the project's name)."""
    if not idea.strip():
        raise SetupError(NO_IDEA)
    base = _slug(name) or _slug(idea, _IDEA_WORDS) or "project"
    project = _free_folder(root, db, base)
    folder = root / project
    folder.mkdir(parents=True)
    try:
        init(folder, db, previous="keep")
        seed = f"# Seed\n\n{today.isoformat()}\n\n{idea}" + ("" if idea.endswith("\n") else "\n")
        (folder / ".softfield/seed.md").write_bytes(seed.encode("utf-8"))
        title = " ".join(name.split())[:_MAX_TITLE] or project
        stack = f"{_BUILT_WITH}{' '.join(built_with.split()) or _LEADS_CHOICE}"
        kind = _AN_APP if app else _NOT_AN_APP
        notes = f"{idea.strip()}\n\n{stack}{_AND} {kind}"
        note = f"Started by the owner from the Projects page on {today.isoformat()}."
        first = first_card_name(folder)
        key = planner.thread_key(first)
        card = planner.seed_card(key, f"{_FIRST_VERSION}{title}", notes, note)
        (folder / ".softfield/cards" / f"{first}.md").write_text(card, encoding="utf-8")
        git = Git(folder)
        git.run("add", "-A")
        git.run(
            *git.identity(),
            "commit", "-q", "--amend", "--no-verify", "-m",
            f"softfield init: {project}'s factory files, its idea and its first card (ADR 48)",
        )  # fmt: skip
    except BaseException:
        shutil.rmtree(folder)  # made here a moment ago: a failure leaves no half project
        raise
    register(folder, db, project, paused=metrics.SETTING_UP)
    publish_cards(folder, project, db)
    return folder, project


CREATE_NOTHING = "Nothing was added to the factory."


def in_factory(folder: Path, db: Path, name: str) -> bool:
    """Whether ``folder``'s project has joined already, so `create` has nothing to do. A
    forgotten row is `create`'s to bring back, wherever its folder was: `init`'s "keep" and
    "fresh" leave none, so the owner chose "continue" (F136 D1). Raises SetupError naming the
    other folder when a live project there holds the name (F236 D1)."""
    conn = metrics.open_db(db)
    try:
        state = metrics.project_state(conn, name)
    finally:
        conn.close()
    if state is None or state[1] == metrics.FORGOTTEN:
        return False
    repo, paused = state
    if repo != str(folder):
        raise SetupError(
            f"{name} is held by {repo or 'another folder'}, not this one: nothing was written."
            " Change `name` in .softfield/project.toml, or `softfield forget` that project first"
        )
    return paused != metrics.SETTING_UP


def registered(db: Path, name: str) -> bool:
    """Whether a live (not forgotten) project of this name is in the factory's list."""
    conn = metrics.open_db(db)
    try:
        return any(p.name == name for p in metrics.projects_in_order(conn))
    finally:
        conn.close()


def publish_cards(folder: Path, name: str, db: Path) -> list[str]:
    """The project's cards on its Planning desk and board at once, as the runner's `sync_cards`
    puts them there at a session's start: the hand-over shouldn't wait for the runner's next
    round, which comes only between jobs (2026-10-14: the first card stayed off the desk while a
    developer job ran). Returns the keys it put there."""
    conn = metrics.open_db(db)
    try:
        project = metrics.upsert_project(conn, name, repo=str(folder))
        published = []
        for path in sorted((folder / ".softfield" / "cards").glob("*.md")):
            try:
                key = milestone_key(path.stem)
                text = path.read_text(encoding="utf-8")
            except TaskError, OSError, UnicodeDecodeError:
                continue
            found = card_docs.card(key, text)
            metrics.upsert_milestone(
                conn,
                project,
                key,
                title=card_docs.milestone_doc(text).get("title"),
                state=found.state,
            )
            published.append(key)
        return published
    finally:
        conn.close()


def plan_first_card(name: str, card: str, db: Path, at: str, *, begun: bool = False) -> bool:
    """The hand-over asks the lead to plan the first card, as the owner's "Plan this card." on
    its thread, so a proposal waits on the desk (2026-10-15: the card sat unplanned until the
    owner wrote to it). Not when a message waits for it, nor when the card's thread has begun,
    unless ``begun`` says it has and asks all the same: a project set up from the Projects page
    talked on it (F122 D4). The runner asks the same for its card of missed steps (F336 D3).
    Whether it asked."""
    thread = planner.thread_key(card)
    conn = metrics.open_db(db)
    try:
        project = metrics.find_project(conn, name)
        if project is None:
            return False
        if not begun and metrics.find_thread(conn, project, thread) is not None:
            return False
        waiting = conn.execute(
            "SELECT 1 FROM owner_requests WHERE project_id = ? AND kind = ? AND subject = ?"
            " AND done IS NULL",
            (project, planner.PLAN_MESSAGE, thread),
        ).fetchone()
        if waiting is not None:
            return False
        value = json.dumps({"text": planner.PLAN_THE_CARD, "comments": {}})
        metrics.add_request(conn, project, planner.PLAN_MESSAGE, thread, value, at)
        return True
    finally:
        conn.close()


def bootstrap() -> Path:
    """The setup session's guide, in the Softfield checkout this runs from."""
    return config.INSTRUCTIONS / "bootstrap.md"


NEXT = """What happens now: Claude asks for your idea and how to build it, keeps your words as
the project's seed, drafts ADR 00 (the starting decisions) for your yes, and puts the first
piece of work on a card. It doesn't build the idea: the factory does, from the card, and you
plan and follow it on the dashboard. Claude asks before adding the project to the factory, and
tells you when you can leave (/exit)."""


def folder_notice() -> str:
    """Said before the setup session opens: Claude Code asks about the folder its `--add-dir`
    names, a long path the owner has never seen (F204)."""
    return (
        "Claude may ask to add a folder outside your project:\n"
        f"  {config.INSTRUCTIONS}\n"
        "It holds Softfield's own instructions, which the setup reads. Answer yes."
    )


def lead_command(folder: Path, args: list[str]) -> list[str]:
    """A terminal lead session in ``folder``: a plain ``claude`` stays plain (ADR 41 item 3)."""
    guides = config.stack_guides(config.HOME, folder)
    system = prompts.lead_session(config.HOME, folder / config.PROJECT_MD, guides)
    add = ["--add-dir", str(config.INSTRUCTIONS)]
    return ["claude", *add, "--append-system-prompt", system, *args]


def claude_environment() -> dict[str, str]:
    """The setup session's environment: the owner's own, with Claude's auto memory off (ADR 59)."""
    return {**os.environ, **MEMORY_OFF}


def claude_command(
    folder: Path, origin: str, name: str | None = None, carry_on: bool = False
) -> list[str]:
    """The interactive Claude session that sets the project up with the owner: the setup guide
    is its instructions (not a file it may read), and it opens with the steps (the owner,
    2026-10-14: the first try said nothing, then built the idea)."""
    guide = bootstrap().read_text(encoding="utf-8") if bootstrap().is_file() else ""
    name = name or folder.name
    opening = f"Start the setup of {name}, a {origin} project: your first message, then the idea."
    if origin == "existing":
        opening = f"Start the setup of {name}, an existing project: your first message."
    if carry_on:
        opening = carry_on_opening(name)
    return [
        "claude",
        "--add-dir",
        str(config.INSTRUCTIONS),
        "--append-system-prompt",
        guide,
        opening,
    ]


# --- doctor -----------------------------------------------------------------------------------


@dataclass(frozen=True)
class Finding:
    ok: bool
    what: str
    needed: bool = True  # the project waits for it; else it's only said


def passes(findings: list[Finding]) -> bool:
    """Every check the project waits for passed: the web can take over."""
    return all(f.ok for f in findings if f.needed)


# on the web: an installed copy has no docs/
PHONE_STEPS = "https://github.com/epayet/softfield/blob/main/docs/notifications-on-the-phone.md"


def _phone_finding() -> Finding:
    """The phone's notifications (ADR 31 item 5): the machine's `[notify] ntfy`, read, never
    sent to. Not needed: without it nothing is sent, and the dashboard still shows it all."""
    try:
        address = config.machine_ntfy()
    except (OSError, tomllib.TOMLDecodeError) as exc:
        return Finding(False, f"notifications on your phone: the machine's settings: {exc}", False)
    if address is not None:
        return Finding(True, "notifications on your phone set up (ntfy)", False)
    return Finding(
        False,
        "notifications on your phone, if you want them: run `softfield notify setup`,"
        f" then the steps at {PHONE_STEPS}",
        False,
    )


@dataclass(frozen=True)
class LaterStep:
    """A set-up step added after some projects were set up (F336 D1)."""

    name: str
    adr: str
    # reads it in a folder: None without it, ConfigError when it's broken
    check: Callable[[Path], object]
    what: str  # for the owner
    step: int  # of bootstrap.md's "Both"


LATER_STEPS = (
    LaterStep("shots", "ADR 40", config.project_shots, "pictures for reviews", 4),
    LaterStep("run", "ADR 48 item 7", config.project_run, "Run on the Projects page", 5),
)


def _later_finding(folder: Path, later: LaterStep) -> Finding:
    """Not needed (F336 D2): a project without pages still joins."""
    said = f"{later.what} ([{later.name}], {later.adr})"
    missing = f"bootstrap step {later.step}"
    try:
        found = later.check(folder)
    except ConfigError as exc:
        return Finding(False, f"{said}: {exc}, {missing}", False)
    if found is None:
        return Finding(False, f"{said}: not set up, {missing}", False)
    return Finding(True, f"{said}: set up", False)


def offer_name(project: str, later: LaterStep) -> str:
    """The ``once_steps`` record that ``project`` was offered the step (F336 D3)."""
    return f"setup {project} {later.name}"


def missed_steps(folder: Path, conn: sqlite3.Connection, project: str) -> list[LaterStep]:
    """The later steps ``project`` lacks and the runner never offered it (F336 D3)."""
    offered = {str(row[0]) for row in conn.execute("SELECT name FROM once_steps")}
    return [
        later
        for later in LATER_STEPS
        if offer_name(project, later) not in offered and not _later_finding(folder, later).ok
    ]


def missed_words(folder: Path, steps: list[LaterStep]) -> tuple[str, str]:
    """The title and the notes of the card that offers ``steps``: all the lead needs to plan it."""
    title = "Set up what the factory added since: " + ", ".join(s.what for s in steps)
    lines = "\n".join(f"- {_later_finding(folder, later).what}" for later in steps)
    notes = (
        "This project was set up before the factory had these steps, or without them:\n\n"
        f"{lines}\n\n"
        'Each step is the one of that number under "Both" in Softfield\'s'
        " `runner/instructions/bootstrap.md`, which says how to do it. If the project has no"
        " pages, say so on this card's thread: the owner then removes the card, and it isn't"
        " planted again."
    )
    return title, notes


def _adr_00(folder: Path) -> Path | None:
    found = sorted((folder / ".softfield" / "adr").glob("00-*.md"))
    return found[0] if found else None


# `softfield accept 0`'s commit (owner.decide_adr): its subject since F312 D1, and before it
# (history is never rewritten, so a project accepted earlier still passes)
ACCEPTED_00 = ("ADR 0 accepted", "ADR 0 accepted by the owner")


def _adr_00_finding(folder: Path) -> Finding:
    """ADR 00 accepted by the owner: its status says so and `softfield accept 0` committed it.
    A status written Accepted by hand (the setup session must not) doesn't count."""
    adr = _adr_00(folder)
    if adr is None:
        return Finding(False, "ADR 00 accepted: none in .softfield/adr/")
    status = _STATUS_RE.search(adr.read_text(encoding="utf-8"))
    if status is None or status[1] != "Accepted":
        return Finding(False, "ADR 00 accepted: it waits for your yes")
    try:
        log = Git(folder).run("log", "--format=%s", "--", adr.relative_to(folder).as_posix())
    except GitError:
        log = ""
    if not set(ACCEPTED_00) & set(log.splitlines()):
        return Finding(False, "ADR 00 accepted: only `softfield accept 0` accepts it, on your yes")
    return Finding(True, "ADR 00 accepted")


def first_card(folder: Path) -> str | None:
    """The project's first card's file name, without .md (``h1-hello``)."""
    cards = sorted(p.stem for p in (folder / ".softfield" / "cards").glob("*.md"))
    return cards[0] if cards else None


def hand_over(name: str, card: str | None, host: str, *, planning: bool = False) -> str:
    """What `create` says when the project is in the factory: where it is and what to do next."""
    base = f"http://{host}:8765"
    lines = [f"Done: {name} is in the factory.", f"  The Projects page: {base}/projects"]
    if card:
        key = card.split("-", 1)[0]
        lines.append(f"  Its first card, {card}, on its Planning desk:")
        lines.append(f"  {base}/planning/{key}?project={name}")
    if planning:
        lines.append(
            "The lead plans it once the runner is running (`softfield run`): its proposal comes"
            " on the card's thread. Answer there; the runner builds it once you approve the plan."
        )
    else:
        lines.append(
            "Write to the card to plan it there; the runner builds it once you approve the plan."
        )
    return "\n".join(lines)


def proposed_adr_00(folder: Path) -> Path | None:
    """ADR 00 while it waits for the owner (Proposed), else None."""
    adr = _adr_00(folder)
    status = _STATUS_RE.search(adr.read_text(encoding="utf-8")) if adr else None
    return adr if adr is not None and status is not None and status[1] == "Proposed" else None


def doctor(
    folder: Path, db: Path, *, run_checks: bool = True, timeout: int = 1200
) -> list[Finding]:
    """Whether the web can take over (ADR 30 item 8): each check, passed or not, in order."""
    found: list[Finding] = []
    try:
        load_config(folder)
        project = tomllib.loads((folder / PROJECT_TOML).read_text(encoding="utf-8"))["project"]
        found.append(Finding(True, f"{PROJECT_TOML} loads"))
    except (OSError, KeyError, ValueError, ConfigError) as exc:
        return [Finding(False, f"{PROJECT_TOML} doesn't load: {exc}")]
    found.append(Finding(bool(project.get("description")), "a one-line description in [project]"))
    protected = folder / ".softfield" / "protected-paths.txt"
    found.append(Finding(protected.is_file(), "protected paths in .softfield/protected-paths.txt"))
    if project.get("origin") == "new":
        found.append(
            Finding((folder / ".softfield/seed.md").is_file(), "the idea in .softfield/seed.md")
        )
    found.append(_adr_00_finding(folder))
    cards = [p for p in (folder / ".softfield" / "cards").glob("*.md")]
    found.append(Finding(bool(cards), "a first card in .softfield/cards/"))
    git = Git(folder)
    try:
        on_main = git.current_branch() == git.main
        clean = git.is_clean()
        hooked = git.run("config", "core.hooksPath", check=False).strip() == ".softfield/hooks"
    except GitError:
        on_main = clean = hooked = False
    found.append(Finding(on_main and clean, f"everything committed, on {git.main}"))
    found.append(Finding(hooked, "the commit hook (git config core.hooksPath .softfield/hooks)"))
    if run_checks and on_main:
        failed = [c.name for c in checks.check_all(folder, timeout) if not c.ok]
        found.append(Finding(not failed, "softfield check-all passes" + (
            f": {', '.join(failed)} failed" if failed else "")))  # fmt: skip
    found.extend(_later_finding(folder, later) for later in LATER_STEPS)
    found.append(_phone_finding())
    return found


def join(folder: Path, db: Path, name: str, at: str) -> list[Finding]:
    """A project set up from the Projects page joins the factory once its ADR 00 is approved
    (F122 D4, ADR 48 item 6), on `create`'s checks (``doctor``, `check-all` in its folder):
    when every needed one passes, it is unpaused, its cards published and its first card's
    planning asked for, though its thread has begun. Returns the needed checks that failed,
    none when it joined."""
    failed = [f for f in doctor(folder, db) if f.needed and not f.ok]
    if failed:
        return failed
    register(folder, db, name)
    publish_cards(folder, name, db)
    if (card := first_card(folder)) is not None:
        plan_first_card(name, card, db, at, begun=True)
    return []


# --- the machine: `softfield setup` (F204 D2 to D4) -------------------------------------------

LM_STUDIO = "http://127.0.0.1:1234"  # its default address, the template's `[local_model]`
LOOK_TIMEOUT = 30  # seconds; a command's first start can be slow
_EMBEDDING = "text-embedding-"  # LM Studio lists these too, and none can write code
DROPBOX_COPIES = config.DEFAULT_BACKUP_DIR
DISK_COPIES = "~/.local/share/software-factory/backups"
SETTINGS_FIRST = "this computer isn't set up yet: run `softfield setup` first"
SETUP_NEXT = """What next:
  softfield init            in a project's folder, new or existing: sets it up
  softfield notify setup    notifications on your phone, if you want them"""

Ask = Callable[[str, str], str]  # a question and its default: the answer, the default on Enter


def _outside(call: list[str] | str) -> str | None:
    """The one way `softfield setup` looks outside this program, so the tests replace it: what
    a command prints, or an address answers. None when it isn't there, fails or takes too long."""
    try:
        if isinstance(call, str):
            with urllib.request.urlopen(call, timeout=LOOK_TIMEOUT) as page:  # noqa: S310 - localhost
                return str(page.read().decode("utf-8"))
        ran = subprocess.run(
            call,
            capture_output=True,
            text=True,
            check=False,
            stdin=subprocess.DEVNULL,
            timeout=LOOK_TIMEOUT,
        )
    except OSError, ValueError, HTTPException, subprocess.SubprocessError:
        return None
    return ran.stdout if ran.returncode == 0 else None


def _served_models() -> list[str]:
    """The models LM Studio lists that could write code; none when it doesn't answer."""
    try:
        listed = json.loads(_outside(f"{LM_STUDIO}/v1/models") or "{}")["data"]
        names = [str(model["id"]) for model in listed]
    except KeyError, TypeError, ValueError:
        return []
    return [name for name in names if not name.startswith(_EMBEDDING)]


def machine_needs() -> tuple[list[Finding], list[str]]:
    """What is installed on this computer, each found or missing with how to get it, and the
    local models that can develop here: LM Studio's. The programs they run in aren't asked for:
    Softfield brings them (`bring_programs`)."""

    def has(*command: str) -> bool:
        return _outside(list(command)) is not None

    def finding(ok: bool, what: str, missing: str, needed: bool = True) -> Finding:
        return Finding(ok, what if ok else f"{what}: {missing}", needed)

    def in_git(key: str) -> bool:
        return bool((_outside(["git", "config", "--global", f"user.{key}"]) or "").strip())

    unset = [key for key in ("name", "email") if not in_git(key)]
    commands = " and ".join(f'`git config --global user.{key} "your {key}"`' for key in unset)
    claude = has("claude", "--version")
    served = _served_models()
    model = "a local model in LM Studio" + (f" ({', '.join(served)})" if served else "")
    found = [
        finding(has("git", "--version"), "git", "install it from https://git-scm.com"),
        finding(not unset, "your name and email in git, for the commits", f"run {commands}"),
        finding(has("uv", "--version"), "uv", "install it from https://docs.astral.sh/uv/"),
        finding(claude, "Claude Code", "install it from https://code.claude.com/docs"),
        finding(
            claude and has("claude", "auth", "status"),
            "Claude Code's login",
            "run `claude` and log in" if claude else "once Claude Code is installed",
        ),
        finding(
            bool(served),
            f"{model}, which saves Claude's allowance",
            "install it from https://lmstudio.ai, download a model and start its server",
            False,
        ),
        finding(
            has("docker", "compose", "version"),
            "Docker with Compose, which runs your projects from the dashboard",
            "install it from https://docs.docker.com",
            False,
        ),
    ]
    return found, served


def machine_config() -> config.Config:
    """This computer's settings as a project reads them: loaded over a fresh project's, with
    the factory's default for each one left out."""
    with TemporaryDirectory() as folder:
        project = Path(folder) / PROJECT_TOML
        project.parent.mkdir()
        project.write_text((TEMPLATES / "project.toml").read_text(encoding="utf-8"))
        return load_config(Path(folder))


def bring_programs() -> str | None:
    """pi, OpenCode and Copilot, brought or updated when this computer's agents use one (ADR
    71): a line saying how it went, None when there was nothing to do."""
    try:
        roles, agents = (cfg := machine_config()).roles, cfg.agents
        used = {agents[i].harness for ids in roles.values() for i in ids if i in agents}
        if not tools.stale(used):
            return None
        print("Installing pi, OpenCode and Copilot in the factory's own folder: a few minutes.")
        tools.follow()
    except (tools.ToolsError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        return (
            f"They couldn't be installed ({exc}). The runner tries again when it starts work;"
            " until then your own copies are used."
        )
    return f"Installed: {', '.join(f'{name} {tools.version(name)}' for name in tools.PACKAGES)}."


def settings_finding() -> Finding:
    """Whether the machine's file, there already, is one a project can run on."""
    machine = config.machine_file()
    again = "run `softfield setup --again`"
    roles = tomllib.loads(machine_settings(None, DISK_COPIES))["roles"]
    try:
        cfg = machine_config()
    except KeyError as exc:
        return Finding(False, f"{machine} has no {exc.args[0]}: {again}")
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        try:
            read_machine()
        except SetupError:  # `--again` has nothing to read its answers and tables from
            again = "move it away, run `softfield setup` again, then copy your own lines back"
        return Finding(False, f"{machine} doesn't load ({exc}): correct it, or {again}")
    if missing := [role for role in roles if not cfg.roles.get(role)]:
        return Finding(False, f"{machine} says nobody for {', '.join(missing)}: {again}")
    return Finding(True, f"{machine} loads")


CLAUDE_AGENTS = {"opus": "claude-opus", "sonnet": "claude-sonnet"}  # the template's, by model
OWN_EFFORT = "default"  # Claude Code's own choice: no `effort` is written


@dataclass(frozen=True)
class Answers:
    """The questions' (F204 D3, D15). As the flags gave them, None is still to ask."""

    developer: str | None = None  # "sonnet" ("claude" means it too), "opus" or "local"
    model: str | None = None  # the local model's name in LM Studio
    opinions: str | None = None  # "mine" or "author"
    backup: str | None = None  # the folder the database's copies go to
    lead: str | None = None  # "opus" or "sonnet"
    effort: str | None = None  # how hard the lead thinks: one of `config.EFFORTS`, or OWN_EFFORT
    projects: str | None = None  # the folder that gets the projects started from the dashboard


def projects_folder() -> Path:
    """`config.projects_root`, for `setup` and `config`: a database that can't be read stops
    neither, and reads as no projects."""
    try:
        return config.projects_root()
    except sqlite3.Error:
        return Path(config.DEFAULT_PROJECTS_ROOT).expanduser()


def _projects_default() -> str:
    """The folder used today, as the settings write it, else with ``~`` for the home folder."""
    there = config.machine_file().is_file()
    if there and (written := _table(read_machine(), "projects").get("root")):
        return str(written)
    folder = projects_folder()
    if folder.is_relative_to(Path.home()):
        return (Path("~") / folder.relative_to(Path.home())).as_posix()  # the home itself: "~"
    return str(folder)


def _whole(folder: str) -> str:
    """A folder as the settings keep it: the runner starts from any folder."""
    return folder if folder.startswith("~") else os.path.abspath(folder)


def _choice(ask: Ask, question: str, options: list[str], default: int = 0) -> int:
    """The place of the option chosen, ``default``'s on Enter; asked again until it is one."""
    listed = "\n".join(f"  {n}. {option}" for n, option in enumerate(options, 1))
    while True:
        answer = ask(f"{question}\n{listed}", str(default + 1)).strip()
        if answer in {str(n) for n in range(1, len(options) + 1)}:
            return int(answer) - 1
        question = f"Answer with a number from 1 to {len(options)}."


def _check_flags(given: Answers, models: list[str], own_page: bool) -> None:
    if given.model is not None and given.developer != "local":
        raise SetupError("--model goes with `--developer local`")
    if given.developer == "local":
        if not models:
            raise SetupError(
                "no local model can develop here yet: it takes OpenCode, and LM Studio's server"
                " running with a model. Or use `--developer sonnet`"
            )
        if given.model is not None and given.model not in models:
            raise SetupError(f"LM Studio has no {given.model}: it has {', '.join(models)}")
    if given.opinions == "author" and own_page:
        raise SetupError(
            f"{config.author_override('owner.md')} is there and stands in for the author's"
            " opinions: move it away first, or use `--opinions mine`"
        )
    if given.backup is not None and not given.backup.strip():
        raise SetupError("--backup needs a folder")
    if given.projects is not None and not given.projects.strip():
        raise SetupError("--projects needs a folder")


def machine_answers(
    given: Answers, models: list[str], ask: Ask | None, present: Answers | None = None
) -> Answers:
    """Every answer: the flags', then ``ask``'s for the rest. Without a terminal (``ask`` None),
    a missing lead, effort or projects folder takes its default, and any other is refused with
    the flag to give.
    ``models``: the local ones found. ``present``: the answers of the settings there, each
    question's default (`--again`)."""
    if present and present.model and present.model not in models:
        models = [*models, present.model]  # yours already, though nothing serves it just now
    own_page = os.path.lexists(config.author_override("owner.md"))  # answered already: kept
    _check_flags(given, models, own_page)
    developer, model, opinions, backup = (
        given.developer, given.model, given.opinions, given.backup,
    )  # fmt: skip
    if developer == "claude":  # the flag's name for it before Opus could write the code too
        developer = "sonnet"
    if own_page:
        opinions = "mine"
    lead, effort = _lead_answers(given, ask, present)
    if ask is None:
        flags = [
            ("--developer sonnet|opus|local", developer is None),
            (f"--model <{'|'.join(models)}>", developer == "local" and model is None),
            ("--opinions mine|author", opinions is None),
            ("--backup <folder>", backup is None),
        ]
        if missing := [flag for flag, needed in flags if needed]:
            raise SetupError(f"no terminal to ask in: add {' '.join(missing)}")
    else:
        if developer is None or (developer == "local" and model is None):
            question = "Who writes the code?"
            if not models:
                question += "\n  A local model can do it too, once OpenCode and LM Studio are here."
            options = ["Claude Sonnet", "Claude Opus: uses more of Claude's allowance"]
            chosen: list[tuple[str | None, str | None]] = [("sonnet", None), ("opus", None)]
            if developer == "local":
                options, chosen = [], []
            options += [f"{name} on this computer, then Claude when it fails" for name in models]
            chosen += [("local", name) for name in models]
            now = (present.developer, present.model) if present else None
            default = chosen.index(now) if now in chosen else 0
            developer, model = chosen[_choice(ask, question, options, default)]
        if opinions is None:
            options = [
                "your own: a short neutral page, yours to change",
                "the Softfield author's: long and personal, as an example",
            ]
            question = "Whose opinions on how to work with you should the lead start from?"
            default = 1 if present and present.opinions == "author" else 0
            opinions = ("mine", "author")[_choice(ask, question, options, default)]
        if backup is None:
            synced = Path("~/Dropbox").expanduser().is_dir()
            question = "Which folder should the copies of the factory's database go to?"
            if not synced and present is None:
                question += (
                    "\n  The default is on this same disk: if the disk is lost, so are they."
                )
            usual = DROPBOX_COPIES if synced else DISK_COPIES
            backup = ask(question, (present and present.backup) or usual).strip()
    assert backup is not None  # noqa: S101 - asked or refused above
    projects = given.projects
    if projects is None:
        projects = (present and present.projects) or _projects_default()
        if ask is not None:
            question = (
                "Which folder gets the projects started from the dashboard's Projects page?"
                "\n  `softfield init` uses the folder it is run in instead."
            )
            projects = ask(question, projects).strip()
    return Answers(developer, model, opinions, _whole(backup), lead, effort, _whole(projects))


def _lead_answers(given: Answers, ask: Ask | None, present: Answers | None) -> tuple[str, str]:
    """Who leads and how hard it thinks (F204 D15); the defaults where nobody can be asked."""
    lead = given.lead
    now = (present and present.lead) or "opus"
    if lead is None and ask is not None:
        options = ["Claude Opus", "Claude Sonnet: uses less of Claude's allowance"]
        question = "Who leads: plans with you, reviews the work and does the hardest tickets?"
        leads = ("opus", "sonnet")
        lead = leads[_choice(ask, question, options, leads.index(now))]
    effort = given.effort
    thinks = (present and present.effort) or OWN_EFFORT
    if effort is None and ask is not None:
        question = "How hard should the lead think? More effort uses more of Claude's allowance."
        efforts = (OWN_EFFORT, *config.EFFORTS)
        options = ["Claude Code's own choice", *config.EFFORTS]
        effort = efforts[_choice(ask, question, options, efforts.index(thinks))]
    return lead or now, effort or thinks


def who_does_what(answers: Answers) -> list[str]:
    """Setup's closing words on who leads, at which effort, and who writes the code."""
    lead = f"Claude {(answers.lead or 'opus').capitalize()}"
    own = answers.effort in (None, OWN_EFFORT)
    effort = "the effort Claude Code chooses" if own else f"{answers.effort} effort"
    coder = f"Claude {(answers.developer or 'sonnet').capitalize()}"
    if answers.model:
        coder = f"{answers.model}, then Claude when it fails"
    lines = [f"Who leads: {lead}, at {effort}.", f"Who writes the code: {coder}."]
    if coder == lead:
        lines.append(f"{lead} does both, so the effort applies to both.")
    return lines


def machine_settings(
    model: str | None,
    backup: str,
    lead: str = "opus",
    effort: str = OWN_EFFORT,
    developer: str = "sonnet",
    projects: str = config.DEFAULT_PROJECTS_ROOT,
) -> str:
    """The machine's factory.toml in one of its two shapes (F204 D4): Claude alone, where
    ``developer`` writes the code, or with ``model``, the local one first and Sonnet at the last
    attempt (ADR 58). ``lead`` takes the lead's jobs and thinks at ``effort`` (D15)."""

    def effort_line(agent: str) -> str:
        chosen = agent == lead and effort != OWN_EFFORT
        return f"effort = {toml_value(effort)}" if chosen else '# effort = "high"'

    sonnet, leader = CLAUDE_AGENTS["sonnet"], CLAUDE_AGENTS[lead]
    coder = CLAUDE_AGENTS.get(developer, sonnet)
    local = f"local-{_slug((model or '').rsplit('/', 1)[-1]) or 'model'}"
    values = {
        "model": toml_value(model or ""),
        "opencode_model": toml_value(f"lmstudio/{model}"),
        "local": local,
        "sonnet_effort": effort_line("sonnet"),
        "opus_effort": effort_line("opus"),
        "lead": toml_value([leader]),
        "developer": toml_value([local] if model else [coder]),
        "last_attempt": toml_value([sonnet, local] if model else [coder]),
        "checkpoint": toml_value(list(dict.fromkeys([sonnet, leader])) if model else [sonnet]),
        "backup": toml_value(backup),
        "projects": toml_value(projects),
    }
    text = (TEMPLATES / "factory.toml").read_text(encoding="utf-8")
    kept = r"\1" if model else ""
    text = re.sub(r"^# <local>\n(.*?)^# </local>\n", kept, text, flags=re.MULTILINE | re.DOTALL)
    return re.sub(r"\{(\w+)\}", lambda found: values[found[1]], text)


def _settings_for(answers: Answers) -> str:
    return machine_settings(
        answers.model,
        answers.backup or DISK_COPIES,
        answers.lead or "opus",
        answers.effort or OWN_EFFORT,
        answers.developer or "sonnet",
        answers.projects or config.DEFAULT_PROJECTS_ROOT,
    )


def write_machine(
    answers: Answers, head: str = "", tail: str = "", mode: int | None = None
) -> list[Path]:
    """The machine's file, and the neutral owner.md for "mine"; returns those written. One that
    exists is never written over, whatever made it since the checks. The settings go last: once
    they are there, `softfield setup` changes nothing. ``head`` and ``tail``: what `--again`
    carries over from the old file; ``mode``: who may read it, the old file's."""
    machine, owner = config.machine_file(), config.author_override("owner.md")
    settings = head + _settings_for(answers) + tail
    tomllib.loads(settings)  # a file that didn't load would stay: no later setup touches it
    machine.parent.mkdir(parents=True, exist_ok=True)
    written = []
    if answers.opinions == "mine" and not os.path.lexists(owner):
        with owner.open("x", encoding="utf-8") as file:
            file.write((TEMPLATES / "owner.md").read_text(encoding="utf-8"))
        written.append(owner)
    create = 0o666 if mode is None else mode  # never readable by more, not even for a moment
    with open(machine, "x", encoding="utf-8", opener=lambda p, f: os.open(p, f, create)) as file:
        if mode is not None:
            os.chmod(machine, mode)  # what the umask took off
        file.write(settings)
    return [*written, machine]


# --- `softfield setup --again` (F204 D13) -----------------------------------------------------


def read_machine() -> dict[str, Any]:
    """The tables of the machine's file there now; SetupError when it can't be read."""
    machine = config.machine_file()
    try:
        return tomllib.loads(machine.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise SetupError(
            f"{machine} doesn't load ({exc}), so nothing was changed: correct it with"
            " `softfield config edit`, or move it away and run `softfield setup`"
        ) from exc


def _table(data: dict[str, Any], name: str) -> dict[str, Any]:
    found = data.get(name)
    return found if isinstance(found, dict) else {}


def _local_agents(agents: dict[str, Any], model: str | None = None) -> set[str]:
    """The agents that run on LM Studio's models, or on ``model`` alone."""
    ids = set()
    for agent_id, agent in agents.items():
        name = str(agent.get("model", "")) if isinstance(agent, dict) else ""
        if name == f"lmstudio/{model}" if model else name.startswith("lmstudio/"):
            ids.add(agent_id)
    return ids


def _first_agent(data: dict[str, Any], role: str) -> tuple[str | None, str]:
    """The Claude model of ``role``'s first agent, None when setup doesn't offer it, and the
    agent's effort."""
    named = _table(data, "roles").get(role)
    first = str(named[0]) if isinstance(named, list) and named else ""
    agent = _table(_table(data, "agents"), first)
    model, effort = agent.get("model"), agent.get("effort")
    offered = agent.get("harness") == "claude" and model in list(CLAUDE_AGENTS)
    return str(model) if offered else None, str(effort) if effort in config.EFFORTS else OWN_EFFORT


def present_answers() -> Answers:
    """What the settings there now answer to setup's questions; None for a lead or developer
    that setup doesn't offer."""
    data = read_machine()
    developers = _table(data, "roles").get("developer")
    local = _local_agents(_table(data, "agents"))
    model = None
    if isinstance(developers, list) and local.intersection(map(str, developers)):
        model = str(_table(data, "local_model").get("model") or "") or None
    own_page = os.path.lexists(config.author_override("owner.md"))
    lead, effort = _first_agent(data, "planner")
    return Answers(
        "local" if model else _first_agent(data, "developer")[0],
        model,
        "mine" if own_page else "author",
        str(_table(data, "backup").get("dir") or DROPBOX_COPIES),
        lead,
        effort,
        _projects_default(),
    )


def _toml_key(key: str) -> str:
    return key if re.fullmatch(r"[A-Za-z0-9_-]+", key) else toml_value(key)


def toml_value(value: Any) -> str:
    """A value tomllib read, as TOML."""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False).replace("\x7f", "\\u007f")
    if isinstance(value, dict):
        pairs = (f"{_toml_key(k)} = {toml_value(v)}" for k, v in value.items())
        return "{" + ", ".join(pairs) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(map(toml_value, value)) + "]"
    if isinstance(value, date | time):  # a datetime is a date
        return value.isoformat()
    return repr(value)  # a whole number or a float


def _toml_tables(path: tuple[str, ...], table: dict[str, Any]) -> list[str]:
    """``table`` under its header, then the tables inside it under theirs."""
    lines = [
        f"{_toml_key(key)} = {toml_value(value)}"
        for key, value in table.items()
        if not isinstance(value, dict)
    ]
    header = f"[{'.'.join(map(_toml_key, path))}]"
    blocks = ["\n".join([header, *lines])] if lines or not table else []
    for key, value in table.items():
        if isinstance(value, dict):
            blocks += _toml_tables((*path, key), value)
    return blocks


def _name(path: tuple[str, ...]) -> str:
    *tables, key = path
    return f"[{'.'.join(map(_toml_key, tables))}] {key}" if tables else key


@dataclass(frozen=True)
class Again:
    """What `setup --again` did: where the old file is, and what of it the new one has."""

    kept: Path
    written: list[Path]
    carried: list[str]  # tables, as their headers
    dropped: list[str]  # the old local model's
    changed: list[str]  # your values that the new file doesn't have, old and new


def _left_out(
    old: dict[str, Any],
    new: dict[str, Any],
    usual: dict[str, Any],
    skip: set[tuple[str, ...]],
    path: tuple[str, ...] = (),
) -> tuple[list[tuple[tuple[str, ...], Any]], list[str]]:
    """What ``new`` lacks of ``old``, to carry over, and the values of a table both have that
    differ: those you had changed from ``usual``, what setup writes for your old answers."""
    carried: list[tuple[tuple[str, ...], Any]] = []
    changed: list[str] = []
    for key, value in old.items():
        here = (*path, key)
        if here in skip:
            continue
        if key not in new and (isinstance(value, dict) or not path):
            carried.append((here, value))
        elif isinstance(value, dict) and isinstance(new[key], dict):
            inner = _left_out(value, new[key], _table(usual, key), skip, here)
            carried += inner[0]
            changed += inner[1]
        elif (key not in new or value != new[key]) and (key not in usual or value != usual[key]):
            now = toml_value(new[key]) if key in new else "not set"
            changed.append(f"{_name(here)}: was {toml_value(value)}, now {now}")
    return carried, changed


def _set_aside(machine: Path, today: date) -> Path:
    """An empty file under a dated name that was free, for the old one to move onto."""
    number = 1
    while True:
        tail = "" if number == 1 else f"-{number}"
        dated = machine.with_name(f"{machine.stem}-{today.isoformat()}{tail}{machine.suffix}")
        try:
            dated.open("x").close()
        except FileExistsError:
            number += 1
        else:
            return dated


def write_again(answers: Answers, present: Answers, today: date) -> Again:
    """The new settings in the old one's place, the old file kept under a dated name, with every
    table the new one lacks carried over. Refused, failed or stopped, the old file is back."""
    machine, owner = config.machine_file(), config.author_override("owner.md")
    old = read_machine()
    new = tomllib.loads(_settings_for(answers))
    # with another lead, the old one's effort is lost rather than answered anew: it is listed
    effort = present.effort if answers.lead == present.lead else None
    usual = tomllib.loads(_settings_for(replace(present, effort=effort)))
    agents = _table(old, "agents")
    old_model = str(_table(old, "local_model").get("model") or "")
    gone = set()
    if old_model and old_model != answers.model:
        gone = _local_agents(agents, old_model) - set(_table(new, "agents"))
    skip: set[tuple[str, ...]] = {("agents", agent_id) for agent_id in gone}
    dropped = [f"[agents.{_toml_key(agent_id)}]" for agent_id in sorted(gone)]
    # `[local_model]` is for local agents: with none left, it describes the dropped one
    if "local_model" in old and "local_model" not in new and not _local_agents(agents) - gone:
        skip.add(("local_model",))
        dropped.append("[local_model]")
    carried, changed = _left_out(old, new, usual, skip)
    # a value outside any table has to come before the first one
    head = "".join(
        f"{_toml_key(path[0])} = {toml_value(value)}\n"
        for path, value in carried
        if not isinstance(value, dict)
    )
    tables = [(path, value) for path, value in carried if isinstance(value, dict)]
    tail = "".join(f"\n{block}\n" for path, value in tables for block in _toml_tables(path, value))
    names = [_name(path) for path, value in carried if not isinstance(value, dict)]
    names += [f"[{'.'.join(map(_toml_key, path))}]" for path, _ in tables]

    had_page = os.path.lexists(owner)
    before = os.lstat(machine).st_ino
    mode = machine.stat().st_mode & 0o777
    kept = _set_aside(machine, today)
    try:
        os.replace(machine, kept)  # a link moves as a link: nothing is written through it
        written = write_machine(answers, head, tail, mode)
        finding = settings_finding()
        if not finding.ok:
            raise SetupError(f"nothing was changed: the new settings wouldn't load. {finding.what}")
    except BaseException as exc:
        theirs = isinstance(exc, FileExistsError)  # made this instant: never written over
        if theirs and os.path.lexists(machine):
            raise SetupError(f"{machine} was made meanwhile: yours is kept as {kept}") from exc
        if os.lstat(kept).st_ino == before:
            os.replace(kept, machine)
        else:
            kept.unlink()  # still the empty one: the old file never moved
        if not had_page and not theirs:
            owner.unlink(missing_ok=True)
        raise
    return Again(kept, written, names, dropped, changed)


# --- service ----------------------------------------------------------------------------------

UNITS = {
    "softfield-runner": ("The Softfield runner, for every project", "run"),
    "softfield-dashboard": ("The Softfield dashboard", "dashboard --lan"),
}


def unit_dir() -> Path:
    """The user's systemd folder, where `service install` writes the units."""
    return Path.home() / ".config" / "systemd" / "user"


def unit(description: str, args: str, workdir: Path, path: str, ssh_agent: str = "") -> str:
    """A systemd user unit for one `softfield` command, with the PATH it was installed from:
    a service doesn't get the shell's, and the runner calls claude, opencode, uv and git. The
    SSH agent too: started at boot, before the login sets the session's, it gets one without
    the owner's key, and every push is refused (2026-12-14). Never a virtualenv's bin: a
    work tree's .venv runs its checked-out branch and never moves ``live`` (2026-12-16)."""
    path = os.pathsep.join(
        d for d in path.split(os.pathsep) if d and not (Path(d).parent / "pyvenv.cfg").is_file()
    )
    command = shutil.which("softfield", path=path) or str(Path.home() / ".local/bin/softfield")
    agent = f"Environment=SSH_AUTH_SOCK={ssh_agent}\n" if ssh_agent else ""
    return (
        "[Unit]\n"
        f"Description={description} (ADR 30 item 5)\n"
        "After=network-online.target\n\n"
        "[Service]\n"
        f"ExecStart={command} {args}\n"
        f"WorkingDirectory={workdir}\n"
        f"Environment=PATH={path}\n"
        f"{agent}"
        "Restart=on-failure\n"
        "RestartSec=30\n\n"
        "[Install]\n"
        "WantedBy=default.target\n"
    )


def install_units(
    folder: Path,
    workdir: Path,
    path: str | None = None,
    ssh_agent: str | None = None,
    local: bool = False,
) -> list[Path]:
    """The units in ``folder`` (`unit_dir`); returns the files written. ``local``:
    the dashboard, which has no login, listens on this computer only (F204 D9)."""
    folder.mkdir(parents=True, exist_ok=True)
    written = []
    for name, (description, args) in UNITS.items():
        target = folder / f"{name}.service"
        if local:
            args = args.removesuffix(" --lan")  # without it, `dashboard` listens on 127.0.0.1
        target.write_text(
            unit(
                description,
                args,
                workdir,
                path or os.environ.get("PATH", ""),
                os.environ.get("SSH_AUTH_SOCK", "") if ssh_agent is None else ssh_agent,
            )
        )
        written.append(target)
    return written
