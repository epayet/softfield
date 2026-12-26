"""F204 D11: a newer Softfield is said in the terminal, never installed by itself, and
`softfield update` moves an install from GitHub to it. What is installed comes from the
package's own record (direct_url.json, PEP 610): a checkout or a folder's install has no
commit there, so it never asks the network. Asking sends git's own request, never a prompt.
Last, how a checkout follows Softfield's own main: ``live`` moves, is reinstalled, restarts the
dashboard, and the runner notices its new code."""

import hashlib
import json
import os
import shutil
import tempfile
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from runner import config, metrics, session, setup, stacks
from runner.gitops import Git, GitError
from runner.procs import run_bounded
from runner.session import RUNNER_AGENT, Session, local_clock

ASK_TIMEOUT = 5  # seconds: a slow answer is no answer
UPGRADE = ("uv", "tool", "upgrade", "softfield")
UPGRADE_TIMEOUT = 600  # seconds
NEWER = "A newer Softfield is out: run `softfield update`."
ASKED = "softfield-newer:"  # `metrics.once` names, one a day
# git, and uv's git, fail rather than ask for a password, in the terminal or in a window
QUIET = {
    "GIT_TERMINAL_PROMPT": "0",
    "GIT_ASKPASS": "",
    "GCM_INTERACTIVE": "never",
    "GIT_SSH_COMMAND": "ssh -o BatchMode=yes",
}


@dataclass(frozen=True)
class Record:
    """Where the installed package says it came from; None for what it doesn't say."""

    url: str | None = None
    commit: str | None = None
    revision: str | None = None  # the branch or tag asked for at the install
    vcs: str | None = None

    @property
    def followed(self) -> bool:
        """Whether it is an install from a git address, so there is something to compare with."""
        return bool(self.url and self.commit) and self.vcs in (None, "git")


def read_record() -> Record:
    """The package's record; an empty one when there is none or it can't be read."""
    try:
        text = metadata.distribution("softfield").read_text("direct_url.json")
        direct = json.loads(text or "{}")
        vcs = direct.get("vcs_info", {})
        found = (
            direct.get("url"),
            vcs.get("commit_id"),
            vcs.get("requested_revision"),
            vcs.get("vcs"),
        )
    except (metadata.PackageNotFoundError, OSError, ValueError, AttributeError):
        return Record()
    return Record(*(value if isinstance(value, str) else None for value in found))


def _latest(record: Record) -> str | None:
    """The commit the address has now for the revision the install asked for, else its HEAD."""
    revision = record.revision
    wanted = ["HEAD"] if revision is None else [revision, f"{revision}^{{}}"]
    args = ["git", "ls-remote", "--", str(record.url), *wanted]
    code, out, _ = run_bounded(args, Path.home(), ASK_TIMEOUT, {**os.environ, **QUIET})
    if code != 0:
        return None
    refs = {}
    for line in out.splitlines():
        sha, _, ref = line.partition("\t")
        refs[ref] = sha
    if revision is None:
        return refs.get("HEAD")
    # a branch, then a tag (an annotated one's commit is its `^{}`), then a full ref's name
    for ref in (f"refs/heads/{revision}", f"refs/tags/{revision}^{{}}"):
        if ref in refs:
            return refs[ref]
    return refs.get(f"refs/tags/{revision}") or refs.get(revision)


def newer() -> bool:
    """Whether a newer Softfield is out. False when it can't tell; it never fails."""
    try:
        record = read_record()
        if not record.followed:
            return False
        latest = _latest(record)
    except Exception:  # a hint only: offline, no git, anything
        return False
    return latest is not None and latest != record.commit


def check_newer(s: Session) -> None:
    """The run's line, at most once a UTC day for the whole machine (the metrics database's
    claim, as `claude_update.check_update`). It never stops the work."""
    if s.db is None:
        return
    try:
        at = session.now()
        if metrics.once(s.db, f"{ASKED}{at.date()}", at.isoformat()) and newer():
            s.log(f"[{RUNNER_AGENT}] {NEWER}")
    except Exception as exc:  # housekeeping never stops the work
        s.log(f"[{RUNNER_AGENT}] the look for a newer Softfield failed ({type(exc).__name__})")


def upgrade() -> str | None:
    """`uv tool upgrade softfield`: None when it worked, else uv's words."""
    try:
        code, out, err = run_bounded(
            list(UPGRADE), Path.home(), UPGRADE_TIMEOUT, {**os.environ, **QUIET}
        )
    except OSError as exc:
        return str(exc)
    if code == 0:
        return None
    if code is None:
        return f"uv took over {UPGRADE_TIMEOUT // 60} minutes"
    return err.strip() or out.strip() or f"uv ended with exit code {code}"


# --- following Softfield's own main (ADR 30 item 5) ----------------------------------------


def _runner_code(repo: Path) -> str:
    """A fingerprint of the runner's source, to notice an escalation changing it: the repo's
    own runner/ (Softfield's, when it works on itself) and the code this process runs from."""
    digest = hashlib.sha256()
    for path in sorted({*(repo / "runner").rglob("*.py"), *(config.HOME / "runner").rglob("*.py")}):
        digest.update(path.as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


_CODE_AT_START: dict[Path, str] = {}  # the runner's code as this process first saw it, by repo


def code_at_start(repo: Path) -> str:
    """The fingerprint this process runs on, taken the first time ``repo``'s turn comes: not at
    each turn, or `run_projects` calling `work_queue` again after ``live`` moved would compare
    the new code with itself and never restart (2026-10-14: it ran an hour on old code)."""
    return _CODE_AT_START.setdefault(repo, _runner_code(repo))


def _new_code(s: Session, code: str) -> bool:
    """Whether the runner must restart: ``live`` followed a merge into Softfield's main (only
    when ``s`` is Softfield's session: `update_live`), or Claude changed this repo's runner/.
    m4-07: Python keeps the old modules, so new code only runs in a new process; stop rather
    than run the next job stale. Called when a job ends, so the factory updates at the end
    of its own work, and before each pick, for a commit made outside the run."""
    update_live(s.repo)
    _follow_main(s.repo)
    if _runner_code(s.repo) == code:
        return False
    s.report.notes.append(RESTART_NOTE)
    session.set_activity(s, "restarting after a runner change")
    return True


def update_live(repo: Path) -> bool:
    """ADR 30 item 5: Softfield runs from ``live``, a checkout of its main of its own. When
    ``repo`` is Softfield and its main has moved, ``live`` follows (detached, as main stays
    checked out in ``repo``); the runner then restarts on the new code, and the dashboard
    reloads. Whether it moved. Never from a branch: only main's merged, checked commits."""
    home = config.HOME
    if home == repo.resolve():
        return False  # run from the work tree itself (`uv run softfield`, tests)
    try:
        here, there = Git(home), Git(repo)
        common = ("rev-parse", "--path-format=absolute", "--git-common-dir")
        if here.run(*common).strip() != there.run(*common).strip():
            return False  # another project
        main = there.run("rev-parse", there.main).strip()
        if here.head() == main:
            return False
        changed = here.run("diff", "--name-only", "HEAD", main).split()
        here.run("checkout", "-q", "--detach", main)
    except (GitError, OSError):
        return False
    if {"pyproject.toml", "uv.lock"} & set(changed):
        _reinstall(home)  # the new code's dependencies, before the restart imports it
    return True


def _follow_main(repo: Path) -> None:
    """ADR 46 item 3: the session's project's running app follows its main. Never raises."""
    try:
        stack = stacks.stack_for(repo)
        if stack is not None:
            stacks.follow_main(stack)
    except Exception as exc:
        stamp = f"{local_clock():%H:%M:%S}"
        print(f"[{stamp}] [{RUNNER_AGENT}] following main failed for {repo.name}: {exc}")


def softfield_repo() -> Path | None:
    """The Softfield work tree ``live`` is a checkout of (its main work tree), or None when
    this code runs from somewhere else."""
    # an installed package's folder may sit inside someone's own repo: only a checkout's own
    if not (config.HOME / ".git").exists():
        return None
    try:
        common = Git(config.HOME).run("rev-parse", "--path-format=absolute", "--git-common-dir")
    except (GitError, OSError):
        return None
    repo = Path(common.strip()).parent
    return None if repo.resolve() == config.HOME.resolve() else repo


def _reinstall(home: Path) -> None:
    """`uv tool install` of ``live`` again, for a merge that changed its dependencies, on the
    versions in its ``uv.lock`` and the Python they were locked for; then the dashboard's restart
    (F429). Best effort: a failure is one line on the console, and the runner's restart tries the
    new code anyway."""
    what = "softfield's reinstall"
    try:
        # said outright: left to itself, uv put the tool on 3.14 and the tests run on 3.13
        python = (home / ".python-version").read_text(encoding="utf-8").strip()
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
            pins = str(Path(folder) / "constraints.txt")  # outside ``live``: nothing written there
            export = ["uv", "export", "--frozen", "--no-dev", "--no-emit-project", "--no-hashes"]
            install = ["uv", "tool", "install", "-e", str(home), "--reinstall"]
            # an export that failed installs nothing: the old environment stays whole (D1)
            installed = _step(what, [*export, "-o", pins], home, 600) and _step(
                what, [*install, "--python", python, "--constraints", pins], home, 600
            )
    except OSError as exc:  # no `.python-version`, or no temporary folder to be had
        _say_failed(what, str(exc))
        return
    if installed:
        _restart_dashboard(home)


def _restart_dashboard(home: Path) -> None:
    """The dashboard's service, restarted when it is installed: its main process still has the
    old dependencies, and its next reload would kill every page (F429). ``try-restart`` leaves a
    service the owner stopped as it is."""
    what = "the dashboard's restart"
    name = "softfield-dashboard"
    try:
        if not (setup.unit_dir() / f"{name}.service").is_file():
            return
    except OSError as exc:
        _say_failed(what, str(exc))
        return
    _step(what, ["systemctl", "--user", "try-restart", name], home, 120)


def _step(what: str, command: list[str], cwd: Path, timeout: int) -> bool:
    """Run one of the reinstall's commands: whether it worked, and one line saying why not."""
    # looked up first: `run_bounded` answers a missing command with its watcher's traceback
    if shutil.which(command[0]) is None:
        why = f"{command[0]} isn't on PATH"
    else:
        try:
            code, out, err = run_bounded(command, cwd, timeout)
        except OSError as exc:
            why = str(exc)
        else:
            if code == 0:
                return True
            slow = f"{command[0]} took over {timeout} seconds"
            why = slow if code is None else err or out or f"{command[0]} exited with {code}"
    _say_failed(what, why)
    return False


def _say_failed(what: str, why: str) -> None:
    stamp = f"{local_clock():%H:%M:%S}"
    print(f"[{stamp}] [{RUNNER_AGENT}] {what} failed: {' '.join(why.split())}")


RESTART_NOTE = (
    "Stopped: Claude changed runner/ (a lead ticket or an escalation), "
    "so the runner needs a fresh process."
)
