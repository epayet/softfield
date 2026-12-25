"""F204 D11: a newer Softfield is said in the terminal, never installed by itself, and
`softfield update` moves an install from GitHub to it. What is installed comes from the
package's own record (direct_url.json, PEP 610): a checkout or a folder's install has no
commit there, so it never asks the network. Asking sends git's own request, never a prompt."""

import json
import os
from dataclasses import dataclass
from importlib import metadata
from pathlib import Path

from runner import metrics, session
from runner.procs import run_bounded
from runner.session import RUNNER_AGENT, Session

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
