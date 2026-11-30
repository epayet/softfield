"""The owner's side of a milestone (ADR 12 items 13 and 14).

``verdict`` is what ``runner milestone N`` prints last: ready for sign-off, or exactly what
needs the owner. ``signoff`` and ``decide_adr`` are the owner's own commands; headless jobs
never get them (only the owner accepts ADRs and signs off, lead.md "Authority").
"""

import re
import sqlite3
import sys
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import yaml

from runner import metrics, notify
from runner.config import project_name
from runner.developer_job import BLOCKED_KIND, blocked_text
from runner.gitops import RUNNER_AUTHOR, Git, with_trailers
from runner.milestone import WAITS, footer_fields, signed_off, signoff_sections
from runner.state import State
from runner.tasks import (
    STOPPED,
    TaskError,
    blocked_ids,
    command_arg,
    load_dir,
    milestone_file,
    milestone_key,
    short_key,
    split_frontmatter,
)

# Review stops that need the owner, not another run (docs/workflow.md, review loop).
OWNER_STOPS = ("adr-needed", "security-unresolved", "unforeseen-cross-milestone")
_UNFINISHED = ("ready", *STOPPED)
_STATUS_MILESTONE = re.compile(r"^> \*\*Status:.*$", re.MULTILINE)
_STATUS_LINE = re.compile(r"^- \*\*Status:\*\*.*$", re.MULTILINE)
# As planner.is_proposed
_PROPOSED_STATUS = re.compile(r"^- \*\*Status:\*\*[ \t]*Proposed\b", re.MULTILINE)
_CARD_STATE_LINE = re.compile(r"^> \*\*State:\*\*.*$", re.MULTILINE)  # a planning-room card
# ` · **Fast lane:** yes` (or the old `**Reserve:**`), keeping the space before a field after it
_CARD_RESERVE = re.compile(r"[ \t]*·[ \t]*\*\*(?:Fast lane|Reserve):\*\*[^·\n]*?(?=[ \t]*(?:·|$))")
_TEST_STEPS = re.compile(r"^### \d+\. How to test it yourself\n(.*?)(?=^#|\Z)", re.M | re.S)


class OwnerError(RuntimeError):
    pass


def _milestone_of(repo: Path, task_id: str) -> str:
    """The short key of the milestone a ticket's ``milestone:`` names: a re-homed ticket keeps
    its old id. One with no file, or whose frontmatter won't parse, counts by its id."""
    for path in sorted((repo / ".softfield" / "tasks").glob(f"*/{task_id}.md")):
        try:
            meta, _ = split_frontmatter(path.read_text(encoding="utf-8"))
            return short_key(milestone_key(meta["milestone"]))
        except (TaskError, KeyError, yaml.YAMLError):
            break
    return task_id.split("-", 1)[0]


def _ids(repo: Path, folder: str, milestone: str) -> list[str]:
    """The tickets in ``folder`` that count for ``milestone`` (``_milestone_of``)."""
    paths = sorted((repo / ".softfield" / "tasks" / folder).glob("*.md"))
    return [p.stem for p in paths if _milestone_of(repo, p.stem) == short_key(milestone)]


def _needs_owner(stop: str) -> bool:
    return stop in OWNER_STOPS or stop.startswith(
        ("end-to-end", "review output unusable", "tickets paused", WAITS)
    )


# --- owner items in the metrics database (f1 D8): best effort ----------------------------

_ADR_NUMBER = re.compile(r"(?:^|/)(\d+)-[^/]*$")
# The items a rerun of ``runner milestone`` can clear, by kind: whether the subject is a
# ticket of the milestone (``m4-06-…``) or the milestone itself.
_RERUN_KINDS = {
    "escalated": True,
    "blocked": True,
    "reserve": True,
    "five-hour": True,  # a lead ticket waiting for the owner's 25% (ADR 16 item 3)
    "review-stop": False,
    "signoff": False,
}


def _reserve_waits(repo: Path, state: State, milestone: str) -> list[tuple[str, str]]:
    """The milestone's tickets parked at Claude's reserve with no answer (ADR 15 item 5), with
    what the loop told the owner; a rerun asks again."""
    return sorted(
        (task_id, str(entry.get("text") or f"{task_id} waits for Claude's reserve"))
        for task_id, entry in state.parked.items()
        if entry.get("kind") == "reserve" and _milestone_of(repo, task_id) == short_key(milestone)
    )


@dataclass(frozen=True)
class OwnerItem:
    kind: str  # adr, escalated, blocked, reserve, review-stop, signoff
    subject: str  # the ADR's path, the ticket, or the milestone
    text: str
    command: str


def owner_items(repo: Path, milestone: str, state: State, review_stop: str) -> list[OwnerItem]:
    """What the verdict asks of the owner, each with the command that answers it."""
    rerun = f"softfield milestone {command_arg(milestone)}"
    items = []
    for task_id in _ids(repo, "escalated", milestone):
        decision = state.owner.get(task_id)
        if decision:
            number = _ADR_NUMBER.search(decision["adr"])
            command = f"softfield accept {int(number[1])}" if number else rerun
            adr = decision["adr"] or task_id
            items.append(OwnerItem("adr", adr, decision["question"], command))
        else:
            text = f"{task_id} escalated with no decision: see its logs"
            items.append(OwnerItem("escalated", task_id, text, rerun))
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 1000)
    for task_id in _ids(repo, "blocked", milestone):
        # as ``block`` wrote it, with no command: the desk's buttons answer it (F106 D1, D3)
        path = repo / ".softfield" / "tasks" / "blocked" / f"{task_id}.md"
        reason = footer_fields(path.read_text(encoding="utf-8")).get("reason", "see its logs")
        text = blocked_text(task_id, reason, len(blocked_ids(ready, {task_id})))
        items.append(OwnerItem(BLOCKED_KIND, task_id, text, ""))
    for task_id, text in _reserve_waits(repo, state, milestone):
        items.append(OwnerItem("reserve", task_id, text, rerun))
    if _needs_owner(review_stop):
        items.append(OwnerItem("review-stop", milestone, review_stop, rerun))
    return items


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _write(repo: Path, db: Path | None, write: Callable[[sqlite3.Connection, int], None]) -> None:
    """One write to the metrics database; the owner's commands work on without it. Only to a
    project that is registered: a folder still being set up has no row, and nothing on the desk
    to write to (F236 D3: `softfield create` is what adds the project)."""
    if db is None:
        return
    try:
        conn = metrics.open_db(db)
        try:
            project = metrics.find_project(conn, project_name(repo))
            if project is not None:
                write(conn, project)
        finally:
            conn.close()
    except Exception as exc:
        print(
            f"runner: the metrics database failed ({type(exc).__name__}: {exc});"
            " the owner items weren't updated.",
            file=sys.stderr,
        )


def _cleared_by_rerun(repo: Path, milestone: str) -> Callable[[str, str], bool]:
    """Whether an item is one of ``milestone``'s that a rerun of it clears: a ticket's, by the
    milestone it counts for (``_milestone_of``)."""

    def wanted(kind: str, subject: str) -> bool:
        if kind not in _RERUN_KINDS:
            return False
        if _RERUN_KINDS[kind]:
            return _milestone_of(repo, subject) == short_key(milestone)
        return subject == milestone

    return wanted


def _record_items(
    repo: Path,
    milestone: str,
    said: str,
    items: list[OwnerItem],
    conn: sqlite3.Connection,
    project: int,
) -> str | None:
    """The verdict's items open; this milestone's earlier ones a rerun cleared, resolved.
    Those it opened, new or again, are one notification to the phone (ADR 31 item 2): why it
    wasn't sent, if it wasn't."""
    at = _now()
    metrics.upsert_milestone(conn, project, milestone, verdict=said)
    was_open = notify.open_items(conn, project)
    for item in items:
        metrics.upsert_owner_item(
            conn, project, item.kind, item.subject, text=item.text, command=item.command, created=at
        )
    current = {(item.kind, item.subject) for item in items}
    cleared = _cleared_by_rerun(repo, milestone)
    _resolve(
        conn,
        project,
        lambda kind, subject: (kind, subject) not in current and cleared(kind, subject),
    )
    opened = [(i.kind, i.subject) for i in items if (i.kind, i.subject) not in was_open]
    message = notify.items_message(list(dict.fromkeys(opened)), milestone)
    return None if message is None else notify.to_owner(project_name(repo), *message)


def _resolve(conn: sqlite3.Connection, project: int, wanted: Callable[[str, str], bool]) -> None:
    at = _now()
    for row in metrics.open_owner_items(conn, project):
        if wanted(row["kind"], row["subject"]):
            metrics.resolve_owner_item(conn, row["id"], at)


def rerun_started(repo: Path, milestone: str, db: Path | None = None) -> None:
    """``runner milestone <key>`` is starting: the milestone's items a rerun answers are
    resolved now, not at its verdict (f1 D8, amended); the verdict reopens what still applies."""
    _write(
        repo, db, lambda conn, project: _resolve(conn, project, _cleared_by_rerun(repo, milestone))
    )


def _recorded(
    repo: Path, db: Path | None, milestone: str, said: str, items: list[OwnerItem]
) -> list[str]:
    """The verdict's items recorded; a notification that wasn't sent is a line of the
    verdict, and so of the session's report (``record_verdict``)."""
    notes: list[str] = []

    def write(conn: sqlite3.Connection, project: int) -> None:
        if (note := _record_items(repo, milestone, said, items, conn, project)) is not None:
            notes.append(note)

    _write(repo, db, write)
    return ["", f"  Note: {notes[0]}"] if notes else []


def verdict(
    repo: Path, milestone: str, state: State, review_stop: str, db: Path | None = None
) -> tuple[int, str]:
    """The last thing ``runner milestone`` prints, and its exit code: 0 ready or fixes still
    to run, 2 needs you.
    With a metrics ``db``, its items become owner items there (f1 D8)."""
    items = owner_items(repo, milestone, state, review_stop)
    ready = [
        t
        for t in load_dir(repo / ".softfield" / "tasks" / "ready", 1000)
        if short_key(t.milestone) == short_key(milestone)
    ]
    needs = []
    for task_id in _ids(repo, "escalated", milestone):
        paused = sorted(blocked_ids(ready, {task_id}))
        behind = f"\n    paused behind it: {', '.join(paused)}" if paused else ""
        decision = state.owner.get(task_id)
        if decision:
            needs.append(f"  • {decision['adr']}: {decision['question']}{behind}")
        else:
            needs.append(f"  • {task_id} escalated with no decision: see its logs{behind}")
    for task_id in _ids(repo, "blocked", milestone):
        path = repo / ".softfield" / "tasks" / "blocked" / f"{task_id}.md"
        reason = footer_fields(path.read_text(encoding="utf-8")).get("reason", "see its logs")
        needs.append(f"  • {task_id} blocked: {reason}")
    needs += [f"  • {text}" for _, text in _reserve_waits(repo, state, milestone)]
    if review_stop.startswith(WAITS):  # another milestone's sign-off (ADR 17 item 4)
        needs.append(f"  • {milestone} {review_stop}")
    elif _needs_owner(review_stop):
        needs.append(f"  • review stopped: {review_stop}")
    if needs:
        lines = ["⚠ NEEDS YOU", *needs, ""]
        rerun = f"softfield milestone {command_arg(milestone)}"
        lines.append(f"  Next: decide the above, then rerun  {rerun}")
        lines += _recorded(repo, db, milestone, "needs you", items)
        return 2, "\n".join(lines) + "\n"
    if ready:  # bug-65: its review stopped with fixes queued; the desk offers it once they're done
        lines = ["⏳ FIXES TO RUN FIRST", *(f"  • {t.id}" for t in ready), ""]
        lines.append("  Then it waits for your sign-off on the dashboard.")
        lines += _recorded(repo, db, milestone, "fixes to run", items)
        return 0, "\n".join(lines) + "\n"
    review = milestone_file(repo, "reviews", milestone)
    lines = ["✅ READY FOR SIGN-OFF", f"  Review: {review.relative_to(repo)} ({review_stop})"]
    match = _TEST_STEPS.search(review.read_text(encoding="utf-8")) if review.is_file() else None
    steps = match.group(1).strip() if match else ""
    if steps:
        lines.append("  Test on your devices:")
        lines += [f"    {line}" for line in steps.splitlines()]
    signoff_command = f"softfield signoff {command_arg(milestone)}"
    lines += ["", f"  Then: {signoff_command}"]
    text = f"Test on your devices:\n{steps}" if steps else f"Review: {review.relative_to(repo)}"
    items.append(OwnerItem("signoff", milestone, text, signoff_command))
    lines += _recorded(repo, db, milestone, "ready", items)
    return 0, "\n".join(lines) + "\n"


def record_verdict(repo: Path, text: str) -> Path | None:
    """Append the verdict to the latest session report and commit it."""
    reports = sorted((repo / ".softfield" / "sessions").glob("*.md"))
    if not reports:
        return None
    with reports[-1].open("a", encoding="utf-8") as fh:
        fh.write(f"\n## Verdict\n\n```\n{text}```\n")
    Git(repo).commit_all(
        with_trailers("runner: milestone verdict", agent="runner"), author=RUNNER_AUTHOR
    )
    return reports[-1]


def _signed_doc(doc: Path, status: str) -> str:
    """The milestone doc with its status line done. A planning-room card has a State line
    instead (``> **State:** ready · …``): its state becomes done, and the status line goes
    under it (2026-10-08: F41 and F55 couldn't be signed off). Its reserve mark goes: the
    mark ends with the work (F172 D5)."""
    text = doc.read_text(encoding="utf-8")
    if (state := _CARD_STATE_LINE.search(text)) is not None:
        unmarked = _CARD_RESERVE.sub("", state[0])
        text = f"{text[: state.start()]}{unmarked}{text[state.end() :]}"
    if _STATUS_MILESTONE.search(text):
        return _STATUS_MILESTONE.sub(lambda _: status, text, count=1)
    if (found := _CARD_STATE_LINE.search(text)) is None:
        raise OwnerError(f"no status line in {doc}")
    line = re.sub(r"(\*\*State:\*\*\s*)[^·\n]*?(\s*(?:·|$))", r"\1done\2", found[0], count=1)
    return f"{text[: found.start()]}{line}\n{status}{text[found.end() :]}"


def _signed_review(review: Path, line: str) -> str:
    """The review with its status line done; a review written without one (the sign-off
    sheet first) gets it under its title."""
    text = review.read_text(encoding="utf-8")
    if _STATUS_LINE.search(text):
        return _STATUS_LINE.sub(lambda _: line, text, count=1)
    title, newline, rest = text.partition("\n")
    return f"{title}\n\n{line}\n{rest}" if newline else f"{title}\n\n{line}\n"


def _replace_line(path: Path, pattern: re.Pattern[str], line: str) -> None:
    text = path.read_text(encoding="utf-8")
    if not pattern.search(text):
        raise OwnerError(f"no status line in {path}")
    path.write_text(pattern.sub(line, text, count=1), encoding="utf-8")


_MILESTONE_KINDS = ("signoff", "review-stop")  # items whose subject is a milestone key


def _signed_off(
    milestone: str,
    score: int | None,
    sheet: dict[str, str],
    conn: sqlite3.Connection,
    project: int,
) -> None:
    """The milestone's row done and its items resolved. The first write that finds no end sets
    it: that day decides the reports' weeks, and settling later doesn't move it (F186)."""
    row = conn.execute(
        "SELECT ended FROM milestones WHERE project_id = ? AND key = ?", (project, milestone)
    ).fetchone()
    metrics.upsert_milestone(
        conn,
        project,
        milestone,
        status="done",
        ended=None if row and row[0] else _now(),
        owner_score=score,
        signoff=sheet or None,
    )
    # every item about the milestone: its sign-off, and a review stop the owner has settled.
    # Other kinds name a ticket, not a milestone key (f8-03's reserve item broke F7's, f7-F2).
    _resolve(
        conn,
        project,
        lambda kind, subject: (
            kind in _MILESTONE_KINDS and short_key(subject) == short_key(milestone)
        ),
    )


def heal_signed_off(repo: Path, conn: sqlite3.Connection, project: int) -> None:
    """Open sign-off and review-stop items whose milestone is signed off are resolved, and the
    milestone is done: a verdict that came after the sign-off had reopened them (F186 D3)."""
    for row in metrics.open_owner_items(conn, project):
        subject = row["subject"]
        if row["kind"] in _MILESTONE_KINDS and subject and signed_off(repo, subject):
            _signed_off(subject, None, {}, conn, project)


def signoff(
    repo: Path,
    milestone: str,
    today: date,
    force: bool = False,
    db: Path | None = None,
    score: int | None = None,
) -> None:
    """Mark a milestone done: its doc and review, the ``<key>-done`` tag, one commit. With a
    metrics ``db``, the milestone's row is done and its sign-off item resolved. The owner's
    optional ``score`` (1-10, ADR 14 item 14) is how the result felt on the devices."""
    if score is not None and not 1 <= score <= 10:
        raise OwnerError(f"a score is 1 to 10, not {score}")
    if signed_off(repo, milestone):  # a second sign-off settles; it commits and tags nothing
        _write(repo, db, lambda conn, project: _signed_off(milestone, score, {}, conn, project))
        return
    left = [f"{t} ({f})" for f in _UNFINISHED for t in _ids(repo, f, milestone)]
    if left and not force:
        raise OwnerError(
            "work is left: " + ", ".join(left) + ". Finish it, or sign off with --force."
        )
    doc = milestone_file(repo, "cards", milestone)
    review = milestone_file(repo, "reviews", milestone)
    status = (
        f"> **Status: done.** Signed off by the owner on {today.isoformat()}."
        f" Base: git tag `{milestone}-start`."
        f" Report: [`.softfield/reviews/{review.name}`](../reviews/{review.name})."
    )
    # Both files are checked before either is written: a refusal leaves no half sign-off
    new_doc = _signed_doc(doc, status)
    sheet = signoff_sections(review.read_text(encoding="utf-8")) if review.is_file() else {}
    new_review = (
        _signed_review(review, f"- **Status:** done, signed off by the owner on {today}.")
        if review.is_file()
        else None
    )
    doc.write_text(new_doc, encoding="utf-8")
    if new_review is not None:
        review.write_text(new_review, encoding="utf-8")
    git = Git(repo)
    git.commit_all(f"{short_key(milestone).upper()} signed off")  # F312 D1: the author says who
    git.run("tag", f"{milestone}-done")
    _write(repo, db, lambda conn, project: _signed_off(milestone, score, sheet, conn, project))


def _is_adr(number: int) -> Callable[[str, str], bool]:
    def wanted(kind: str, subject: str) -> bool:
        found = _ADR_NUMBER.search(subject)
        return kind == "adr" and found is not None and int(found[1]) == number

    return wanted


def _adr_file(repo: Path, number: int) -> Path:
    """ADR N's file. Two plan branches can draft the same number, so the number alone names the
    one still undecided (2026-11-02: an Accept went to the wrong ADR 39), and refuses to guess."""
    found = sorted((repo / ".softfield" / "adr").glob(f"{number:02d}-*.md"))
    if not found:
        raise OwnerError(f"ADR {number} not found in .softfield/adr/")
    open_ = [p for p in found if _PROPOSED_STATUS.search(p.read_text(encoding="utf-8"))]
    if len(found) == 1 or len(open_) == 1:
        return found[0] if len(found) == 1 else open_[0]
    names = ", ".join(p.name for p in found)
    raise OwnerError(f"ADR {number} could be any of {names}: not guessing")


def decide_adr(
    repo: Path,
    number: int,
    status: str,
    today: date,
    db: Path | None = None,
    path: Path | None = None,
    asked_as: int | None = None,
) -> Path:
    """Set an ADR's status ("Accepted" or "Rejected") with the date, in one commit: ``path``
    when the caller knows the file, else ``_adr_file``. With a metrics ``db``, the owner items
    asking about it are resolved, under ``asked_as`` too when it was renumbered on landing."""
    file = path if path is not None else _adr_file(repo, number)
    _replace_line(file, _STATUS_LINE, f"- **Status:** {status} (by the owner, {today.isoformat()})")
    Git(repo).commit_all(f"ADR {number} {status.lower()}")
    _write(repo, db, lambda conn, project: _resolve(conn, project, _is_adr(number)))
    if asked_as is not None and asked_as != number:
        _write(repo, db, lambda conn, project: _resolve(conn, project, _is_adr(asked_as)))
    return file
