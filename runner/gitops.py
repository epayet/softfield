"""Thin git wrapper. Everything the runner does to the repo goes through here."""

import re
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from runner.agents import Agent, is_local
from runner.config import project_main

# Who made a commit (ADR 00 A4, F312 D3). Every automated commit carries an ``Agent:`` trailer
# and is authored by the repo's git user, the owner; the agent that did the work, if any, is a
# ``Co-Authored-By:`` trailer (`co_author`).
LOCAL_MODEL_AGENT = "local-model"
CO_AUTHOR = "Co-Authored-By"
# The profiles GitHub links a co-author to, by email (F312 "What we know")
CLAUDE_EMAIL = "noreply@anthropic.com"
COPILOT_CO_AUTHOR = "Copilot <198982749+Copilot@users.noreply.github.com>"
# Only where git has no identity configured (a fresh clone, a test's repo): never an author
# the runner picks over the owner's
FALLBACK_NAME, FALLBACK_EMAIL = "Softfield runner", "runner@softfield.invalid"
FALLBACK_IDENTITY = ("-c", f"user.name={FALLBACK_NAME}", "-c", f"user.email={FALLBACK_EMAIL}")

NOT_CODE_DIRS = ("tests/", "docs/", ".softfield/")

_TRAILER_RE = re.compile(r"^([A-Za-z][A-Za-z-]*): (.+)$")
_LEGACY_ATTEMPTS_RE = re.compile(r"in (\d+) attempt")


class GitError(RuntimeError):
    pass


@dataclass(frozen=True)
class AgentCommit:
    sha: str
    author: str
    task: str
    attempts: str
    size: int


def co_author(agent: Agent) -> str:
    """The ``Name <email>`` an agent's work is co-authored by (F312 D3): its own ``co_author``
    if set; Claude and Copilot as GitHub knows them; any other model by its name, local or cloud
    (no account anywhere, so no profile)."""
    if agent.co_author:
        return agent.co_author
    if agent.harness == "claude":
        name = agent.model.removeprefix("claude-").replace("-", " ").title()
        return f"Claude {name} <{CLAUDE_EMAIL}>"
    if agent.harness == "copilot":
        return COPILOT_CO_AUTHOR
    where = "local" if is_local(agent) else "cloud"
    model = agent.model.split("/", 1)[-1]  # without its provider (`lmstudio/`, `ollama/`)
    return f"{model} ({where}) <{agent.id}@softfield.invalid>"


def with_trailers(message: str, by: Agent | None = None, **trailers: str) -> str:
    """Append git trailers (``Agent: runner``) after a blank line; ``by``, the agent that did
    the work, adds its ``Co-Authored-By:`` line last."""
    lines = [f"{key.replace('_', '-').capitalize()}: {value}" for key, value in trailers.items()]
    if by is not None:
        lines.append(f"{CO_AUTHOR}: {co_author(by)}")
    return message.rstrip() + "\n\n" + "\n".join(lines)


def parse_trailers(body: str) -> dict[str, str]:
    """Trailers from a commit message's last paragraph."""
    last = body.strip().split("\n\n")[-1]
    found = {}
    for line in last.splitlines():
        match = _TRAILER_RE.match(line.strip())
        if match:
            found[match[1]] = match[2]
    return found


def _legacy_attempts(body: str) -> str:
    match = _LEGACY_ATTEMPTS_RE.search(body)
    return match[1] if match else "?"


class Git:
    def __init__(self, repo: Path) -> None:
        self.repo = repo

    @cached_property
    def main(self) -> str:
        """The project's main branch (F121 D1), read once: a session keeps one ``Git``, so its
        branch can't change under a job."""
        return project_main(self.repo)

    def run(self, *args: str, check: bool = True) -> str:
        proc = subprocess.run(
            ["git", *args], cwd=self.repo, capture_output=True, text=True, check=False
        )
        if check and proc.returncode != 0:
            raise GitError(f"git {' '.join(args)} failed: {proc.stderr.strip()}")
        return proc.stdout

    def identity(self) -> tuple[str, ...]:
        """``-c`` options for a commit or merge: none when git has an identity here (the
        owner's, who authors every commit, F312 D3), else ``FALLBACK_IDENTITY``."""
        known = subprocess.run(
            ["git", "var", "GIT_COMMITTER_IDENT"], cwd=self.repo, capture_output=True, check=False
        )
        return () if known.returncode == 0 else FALLBACK_IDENTITY

    def current_branch(self) -> str:
        return self.run("rev-parse", "--abbrev-ref", "HEAD").strip()

    def head(self) -> str:
        return self.run("rev-parse", "HEAD").strip()

    def is_clean(self) -> bool:
        return not self.uncommitted()

    def uncommitted(self) -> list[str]:
        """The paths git reports as not committed; a new folder is one path, ending in ``/``.
        An accent stays a letter: the owner reads these (`loop._why_cant_start`)."""
        status = self.run("-c", "core.quotePath=false", "status", "--porcelain")
        return [line[3:] for line in status.splitlines()]

    def fresh_branch(self, name: str, base: str) -> None:
        """Create or reset ``name`` to ``base`` and check it out, dropping untracked files."""
        self.run("checkout", "-q", "-B", name, base)
        self.run("clean", "-q", "-fd")

    def checkout(self, name: str) -> None:
        self.run("checkout", "-q", name)

    def commit_all(self, message: str) -> bool:
        """Stage everything and commit. Returns False if there was nothing to commit.

        The runner's commits skip the pre-commit hook (ADR 12 item 15): a wip commit holds a
        developer's unchecked work, and everything else the runner commits is gated its own way.
        """
        self.run("add", "-A")
        if self.run("diff", "--cached", "--name-only").strip() == "":
            return False
        self.run("commit", "-q", "--no-verify", "-m", message)
        return True

    def staged_files(self) -> list[str]:
        return [line for line in self.run("diff", "--cached", "--name-only").splitlines() if line]

    def changed_files(self, base: str) -> list[str]:
        """Every path changed since ``base``; a rename lists both its old and new path."""
        out = self.run("diff", "--name-only", "--no-renames", f"{base}...HEAD")
        return [line for line in out.splitlines() if line]

    def diff_size(self, base: str) -> int:
        total = 0
        for line in self.run("diff", "--numstat", f"{base}...HEAD").splitlines():
            added, removed, _ = line.split("\t", 2)
            total += (int(added) if added != "-" else 0) + (int(removed) if removed != "-" else 0)
        return total

    def diff(self, base: str) -> str:
        return self.run("diff", f"{base}...HEAD")

    def exists_at(self, ref: str, path: str) -> bool:
        proc = subprocess.run(
            ["git", "cat-file", "-e", f"{ref}:{path}"],
            cwd=self.repo,
            capture_output=True,
            check=False,
        )
        return proc.returncode == 0

    def squash_merge(
        self, branch: str, into: str, message: str, close: Callable[[], Path] | None = None
    ) -> str:
        """Squash ``branch`` into ``into`` as one commit and return its sha. ``close`` runs on
        the merged tree before the commit; the file it returns goes into the commit too, as does
        what it staged itself."""
        self.checkout(into)
        self.run("merge", "-q", "--squash", branch)
        if close is not None:
            self.run("add", str(close().relative_to(self.repo)))
        self.run("commit", "-q", "--no-verify", "-m", message)
        return self.head()

    def local_model_commits(self, base: str) -> list["AgentCommit"]:
        """Commits the local model made since ``base``, oldest first (ADR 00 A4). Its author is
        the commit's co-author when it has one (F312 D3), else its git author.

        Before A4, merges carried no trailer; their body said "Implemented by the local model".
        """
        out = self.run(
            "log",
            "--reverse",
            "--format=%H%x1f%an%x1f%B%x1e",
            f"{base}..HEAD",
        )
        commits = []
        for record in out.split("\x1e"):
            if not record.strip():
                continue
            sha, author, body = record.strip("\n").split("\x1f", 2)
            trailers = parse_trailers(body)
            legacy = "Implemented by the local model" in body
            if trailers.get("Agent") != LOCAL_MODEL_AGENT and not legacy:
                continue
            subject = body.splitlines()[0] if body else ""
            commits.append(
                AgentCommit(
                    sha=sha,
                    author=trailers.get(CO_AUTHOR, author),
                    task=trailers.get("Task") or subject.split(":", 1)[0],
                    attempts=trailers.get("Attempts", _legacy_attempts(body)),
                    size=self.commit_size(sha),
                )
            )
        return commits

    def _numstat(
        self, sha: str, *flags: str, paths: tuple[str, ...] = (), check: bool = True
    ) -> list[tuple[int, int, str]]:
        """One commit's added and removed lines per path; a binary file counts 0."""
        only = ("--", *paths) if paths else ()
        out = self.run("show", *flags, "--numstat", "--format=", sha, *only, check=check)
        rows = []
        for line in out.splitlines():
            parts = line.split("\t", 2)
            if len(parts) == 3:
                added, removed, path = parts
                rows.append(
                    (0 if added == "-" else int(added), 0 if removed == "-" else int(removed), path)
                )
        return rows

    def commit_size(self, sha: str) -> int:
        """Added + removed lines of one commit, without the file of its own ticket (its ``Task:``
        trailer): the merge moves it to done/ and adds its footer (F453 D2)."""
        task = parse_trailers(self.run("log", "-1", "--format=%B", sha)).get("Task")
        paths = (".", f":(exclude,glob).softfield/tasks/*/{task}.md") if task else ()
        return sum(added + removed for added, removed, _ in self._numstat(sha, paths=paths))

    def commit_code_lines(self, sha: str) -> tuple[int, int]:
        """Lines one commit added and removed in code: not under ``tests/``, ``docs/`` or
        ``.softfield/``, and not ``*.md``. A commit git doesn't have counts as nothing."""
        code = self._code(sha)
        return sum(a for a, _, _ in code), sum(r for _, r, _ in code)

    def commit_largest_file(self, sha: str) -> int:
        """The lines of the longest code file (as ``commit_code_lines`` says it) one commit
        changed, as it left it; 0 with none, or for a commit git doesn't have."""
        if not (paths := [path for *_, path in self._code(sha)]):
            return 0
        # -I leaves pictures and other binary files out
        count = ("grep", "-I", "-c", "-e", "", sha, "--")
        out = self.run("--literal-pathspecs", *count, *paths, check=False)
        return max((int(line.rpartition(":")[2]) for line in out.splitlines()), default=0)

    def _code(self, sha: str) -> list[tuple[int, int, str]]:
        return [
            row
            for row in self._numstat(sha, "--no-renames", check=False)
            if not row[2].startswith(NOT_CODE_DIRS) and not row[2].endswith(".md")
        ]

    def move(self, src: Path, dst: Path) -> None:
        dst.parent.mkdir(parents=True, exist_ok=True)
        self.run("mv", str(src.relative_to(self.repo)), str(dst.relative_to(self.repo)))
