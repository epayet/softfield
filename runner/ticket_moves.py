"""A ticket's file moved between its folders in a commit of its own, to ready/ or later/, and the
branch of its failed work kept (F106 D3)."""

from pathlib import Path

from runner.gitops import Git
from runner.session import _has_branch
from runner.tasks import LATER, TaskError, find_ticket


def move_to_ready(repo: Path, wanted: str) -> str:
    """`loop.queue_ticket`'s move and commit, for a caller that is git's one writer: the command
    once no run is live, or the run itself applying the owner's request (f5 D2). A ticket in
    later/ first, else one in blocked/, tried again (F106 D3): its ``task/<id>`` is copied to
    ``blocked/<id>`` first, since a lead ticket starts again from main and resets its branch."""
    tasks = repo / ".softfield" / "tasks"
    try:
        src = find_ticket(tasks, LATER, wanted)
    except TaskError as later:
        try:
            src = find_ticket(tasks, "blocked", wanted)
        except TaskError:
            raise later from None
    git = Git(repo)
    if src.parent.name == "blocked":
        keep_blocked_work(git, src.stem)
    _move_alone(git, src, tasks / "ready", f"queue {src.stem}")
    return src.stem


def keep_blocked_work(git: Git, task_id: str) -> None:
    """A ticket leaving blocked/ (tried again, set aside, or brought back by a replan): its
    ``task/<id>`` copied to ``blocked/<id>``, replacing an older copy, since a lead ticket
    starts again from main and resets its branch (F106 D3)."""
    if _has_branch(git, f"task/{task_id}"):
        git.run("branch", "-f", f"blocked/{task_id}", f"task/{task_id}")


def set_aside(repo: Path, wanted: str) -> str:
    """A blocked ticket moved to later/ in a commit of its own, the owner's ``set_aside``
    request (F106 D3); its branch stays as it is, copied too (``keep_blocked_work``) for when
    it is queued again from later/."""
    src = find_ticket(repo / ".softfield" / "tasks", "blocked", wanted)
    git = Git(repo)
    keep_blocked_work(git, src.stem)
    later = repo / ".softfield" / "tasks" / LATER
    _move_alone(git, src, later, f"set aside {src.stem}")
    return src.stem


def _move_alone(git: Git, src: Path, folder: Path, message: str) -> None:
    """A ticket moved to ``folder``, the move alone committed. Tasks only: the commit skips the
    hook."""
    dst = folder / src.name
    git.move(src, dst)
    paths = (src.relative_to(git.repo).as_posix(), dst.relative_to(git.repo).as_posix())
    git.run("commit", "-q", "--no-verify", "-m", message, "--", *paths)
