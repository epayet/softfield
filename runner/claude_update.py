"""Claude Code keeps itself up to date (F407 D1–D3): the runner runs `claude update` at a pick,
once a UTC day for the whole machine. Quiet: a console line either way, and one desk item only
once no update has worked for ``LASTING`` days. It never stops the work."""

import os
import sqlite3
from datetime import date, timedelta
from pathlib import Path

from runner import metrics, notify, session
from runner.claude import claude_env
from runner.procs import run_bounded
from runner.session import RUNNER_AGENT, Session, doing

COMMAND = ("claude", "update")
TIMEOUT = 300  # seconds
KIND = "claude-update"  # the desk item, one for the machine
SUBJECT = "claude"
LASTING = 3  # days without an update that worked before the owner hears of it
TEXT = "Claude Code hasn't been able to update itself for three days. The last error: {error}"
ERROR_MAX = 200  # characters of the last error kept
# `metrics.once` names, one a day: the day's try, and that it worked
TRIED = "claude-update:"
WORKED = "claude-updated:"


def check_update(s: Session) -> None:
    """The day's update, unless it was tried already or `[claude] update` is off. Without the
    metrics database the day can't be claimed, so nothing runs."""
    if not s.cfg.claude_update or s.db is None:
        return
    try:
        _update(s, s.db)
    except Exception as exc:  # housekeeping never stops the work
        s.log(f"[{RUNNER_AGENT}] the Claude Code update failed ({type(exc).__name__}: {exc})")


def _update(s: Session, db: sqlite3.Connection) -> None:
    at = session.now()
    today = at.date()
    if not metrics.once(db, f"{TRIED}{today}", at.isoformat()):
        return
    with doing(s, "updating Claude Code"):
        # from the home folder: no project's own Claude settings pick the release channel
        code, out, err = run_bounded(list(COMMAND), Path.home(), TIMEOUT, claude_env(os.environ))
    if code == 0:
        s.log(f"[{RUNNER_AGENT}] Claude Code update: {_last_line(out) or 'done'}")
        metrics.once(db, f"{WORKED}{today}", at.isoformat())
        for row in _open_items(db):
            metrics.resolve_owner_item(db, row["id"], at.isoformat())
        return
    if code is None:
        error = f"it took over {TIMEOUT // 60} minutes"
    else:
        error = _last_line(err) or _last_line(out) or f"exit code {code}"
    if len(error) > ERROR_MAX:
        error = f"{error[:ERROR_MAX]}…"
    s.log(f"[{RUNNER_AGENT}] Claude Code couldn't update itself: {error}")
    if s.project_id is None or not _lasting(db, today) or _open_items(db):
        return
    metrics.upsert_owner_item(
        db,
        s.project_id,
        KIND,
        SUBJECT,
        text=TEXT.format(error=error),
        command="",
        created=at.isoformat(),
    )
    session._notify(s, *notify.item_message(KIND, SUBJECT))


def _last_line(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else ""


def _lasting(db: sqlite3.Connection, today: date) -> bool:
    """Whether the updates have been tried for ``LASTING`` days, none of the last ``LASTING``
    working: a first day's failure on a new machine says nothing yet (D3)."""
    worked = [f"{WORKED}{today - timedelta(days=n)}" for n in range(LASTING)]
    marks = ", ".join("?" for _ in worked)
    if db.execute(f"SELECT 1 FROM once_steps WHERE name IN ({marks})", worked).fetchone():  # noqa: S608
        return False
    since = f"{TRIED}{today - timedelta(days=LASTING - 1)}"
    found = db.execute(
        "SELECT 1 FROM once_steps WHERE name LIKE ? AND name <= ?", (f"{TRIED}%", since)
    ).fetchone()
    return found is not None


def _open_items(db: sqlite3.Connection) -> list[sqlite3.Row]:
    """The open item of any project: Claude Code is the machine's, and so the item."""
    rows: list[sqlite3.Row] = db.execute(
        "SELECT id FROM owner_items WHERE kind = ? AND resolved IS NULL", (KIND,)
    ).fetchall()
    return rows
