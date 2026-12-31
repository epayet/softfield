"""What a lead ticket's job and a developer's share (F447 D1): the checks run and judged, a red
main, a ticket merged or blocked."""

import re
import sqlite3
from collections.abc import Iterable, Sequence
from pathlib import Path

from runner import checks, config, console, metrics, notify, planner, router, session
from runner.config import read_protected
from runner.gates import GateResult, grown
from runner.gitops import GitError
from runner.rating_store import rate_finished
from runner.report import TaskRecord
from runner.session import (
    PLANNER,
    RUNNER_AGENT,
    Session,
    _has_branch,
    _record,
    _rel,
    doing,
    record_ticket,
    runner_commit,
)
from runner.state import State, save_state
from runner.tasks import Task, TaskError, append_footer, blocked_ids, load_dir, parse_task

# The structure gates, and what a failure of each needs planned (ADR 55 item 6)
STRUCTURE_NEEDS = {"size": "a planned split", "imports": "a planned move of the shared code"}


def _block_structure(s: Session, task: Task, rec: TaskRecord, failed: GateResult) -> None:
    """A ticket never fixes a structure check itself: blocked at once, its work kept on its
    branch. "stopped", as a lead ticket's block is, so no escalation is queued. Code that got
    better needs only a smaller number, in a file a developer can't edit."""
    s.git.checkout(s.git.main)
    rec.result = "stopped"
    lines = failed.output.splitlines()
    worse = grown(lines)
    needs = STRUCTURE_NEEDS[failed.name] if worse else f"that change in {config.PROJECT_TOML}"
    rec.note = f"{(worse or lines)[0]}; it needs {needs}"
    block(s, task.path, rec.note)


def waiting_behind(s: Session, task_id: str) -> int:
    """How many ready tickets wait, directly or not, on a stopped one."""
    return len(blocked_ids(load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff), {task_id}))


def _logs_dir(run_dir: Path, task_id: str) -> Path:
    """A fresh log folder, so a requeued task's second run doesn't overwrite the first."""
    logs, n = run_dir / task_id, 1
    while logs.exists():
        n += 1
        logs = run_dir / f"{task_id}-run{n}"
    logs.mkdir(parents=True)
    return logs


def merge_ticket(
    s: Session, branch: str, message: str, ticket: Path, footer: dict[str, object]
) -> tuple[str, Path]:
    """A ticket's one commit on main (F453 D1): ``branch`` squashed, with the ticket moved to
    done/ and its result ``footer`` added. Returns the commit and where the ticket is now."""
    done = s.tasks_dir("done") / ticket.name

    def close() -> Path:
        s.git.move(ticket, done)
        append_footer(done, footer)
        return done

    return s.git.squash_merge(branch, s.git.main, message, close), done


def _merged_line(s: Session, agent: str, task_id: str, rec: TaskRecord) -> None:
    lines = s.git.commit_size(rec.commit) if rec.commit else None
    s.log(console.merged(agent, task_id, rec.attempts, lines, session.clock() - s.ticket_started))


def _check_results(s: Session, task_id: str | None, logs: Path, name: str) -> list[checks.Check]:
    with doing(s, f"check-all · {task_id}" if task_id else "check-all on main"):
        results = checks.check_all(s.repo, s.cfg.gate_timeout, task_id=task_id)
    (logs / name).write_text(checks.render(results), encoding="utf-8")
    return results


def _check_all(s: Session, task_id: str | None, logs: Path, name: str) -> bool:
    return all(r.ok for r in _check_results(s, task_id, logs, name))


def _on_main(s: Session, names: Sequence[str], logs: Path) -> list[checks.Check]:
    """Only the checks ``names``, on main (F106 D5)."""
    with doing(s, f"{', '.join(names)} on main"):
        results = checks.check_all(s.repo, s.cfg.gate_timeout, only=names)
    (logs / "check-main.txt").write_text(checks.render(results), encoding="utf-8")
    return results


MAIN_RED_KIND = "main-red"  # main fails a lead ticket's checks too; its subject is the check
FIRST_LINES = 3  # of the failing check's output, in the owner's item


MAIN_TESTS = "tests"  # check-all's name for the test suite


def red_main_text(
    failing: checks.Check,
    task_id: str,
    branch: str,
    mender: str | None,
    names: Sequence[str] = (),
) -> str:
    """The owner's item when main fails a check a lead ticket failed (F106 D5); ``names`` are
    the checks main fails, and with the tests among them no ticket runs but the mender (ADR 47)."""
    lines = " / ".join(line for line in failing.output.splitlines()[:FIRST_LINES] if line.strip())
    text = f"main fails {failing.name}" + (f": {lines}" if lines else "")
    held = "no other ticket" if MAIN_TESTS in names else "no other lead ticket"
    text += f" · {task_id}'s work waits on {branch}; {held} runs until main passes"
    return text + (f" · {mender} would mend it" if mender else " · nothing would mend it yet")


SAID_LIMIT = 4000  # characters of the failing checks' output that main_red keeps (F202 D4)


def _mender(s: Session, task_id: str, failing: Sequence[checks.Check]) -> str | None:
    """The first ready ticket whose ``files:`` names a file the failing checks name."""
    said = "\n".join(c.output for c in failing)
    return _mender_in(load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff), task_id, said)


def _mender_in(ready: Iterable[Task], task_id: str, said: str) -> str | None:
    for t in ready:
        if t.id != task_id and any(f in said for f in t.files):
            return t.id
    return None


def _is_mender(s: Session, task: Task) -> bool:
    """The ticket that would mend a red main never waits for main itself (F202 D3)."""
    red = s.state.main_red
    return red is not None and red.get("mender") == task.id


def look_for_mender(s: Session, ready: Sequence[Task]) -> None:
    """F202 D4: while main is red and no ready ticket is its mender, look again in what the
    failing checks said: a repair ticket queued after main went red is found at the next pick."""
    red = s.state.main_red
    if red is None or any(t.id == red.get("mender") for t in ready):
        return
    found = _mender_in(ready, str(red.get("ticket")), str(red.get("said") or ""))
    if found is None:
        return
    red["mender"] = found
    save_state(s.state, s.state_path)


def _main_is_red(s: Session, task: Task, failed: Sequence[str], logs: Path) -> bool:
    """F106 D5: a lead ticket failed ``failed``; whether main fails every one of them too. Then
    the ticket isn't blocked: its work waits on its branch for main to pass, the owner has one
    item saying what fails and which ticket would mend it, and no other lead ticket runs."""
    on_main = _on_main(s, failed, logs)
    if any(r.ok for r in on_main):
        return False
    branch = f"task/{task.id}"
    mender = _mender(s, task.id, on_main)
    red = s.state.main_red
    if red is None:
        red = {
            "checks": [],
            "head": session._main_head(s),
            "ticket": task.id,
            "mender": mender,
        }
    # main already failing others: its head, ticket and mender stay, the checks add up (F202 D2)
    red["checks"] = [*red["checks"], *(n for n in failed if n not in red["checks"])]
    said = "\n".join(c.output for c in on_main)
    red["said"] = "\n".join(p for p in (str(red.get("said") or ""), said) if p)[:SAID_LIMIT]
    s.state.main_red = red
    s.state.waits_on_main[task.id] = branch
    save_state(s.state, s.state_path)
    text = red_main_text(on_main[0], task.id, branch, red["mender"], red["checks"])
    if s.project_id is not None:
        _record(
            s,
            metrics.upsert_owner_item,
            s.project_id,
            MAIN_RED_KIND,
            on_main[0].name,
            text=text,
            command="",
            created=session.now().isoformat(),
        )
    s.report.notes.append(f"Main is red: {text}")
    s.log(f"⚠ [{RUNNER_AGENT}] {text}")
    return True


ALL_TESTS = "all-tests"
# The gates main itself can fail, by check-all's name for each: the others judge the diff alone.
MAIN_CHECKS = {ALL_TESTS: MAIN_TESTS, "e2e": "e2e", **{name: name for name in STRUCTURE_NEEDS}}


def _waits_for_red_main(
    s: Session,
    task: Task,
    logs: Path,
    attempt: int,
    job_id: int | None,
    agent: str,
    check: str,
    timed_out: bool = False,
) -> bool:
    """F80 F1: a developer attempt failed only ``check`` (all its tests, the end-to-end ones,
    ADR 63, or a structure check, ADR 55); whether main fails it too. Then it waits on its
    branch as a lead ticket does (F106 D5), costing no attempt and no game: once main passes,
    only its gates run again, and its job gets their outcome."""
    s.git.checkout(s.git.main)
    if not _main_is_red(s, task, [check], logs):
        s.git.checkout(f"task/{task.id}")
        return False
    s.state.regate[task.id] = {
        "attempt": attempt,
        "agent": agent,
        "job_id": job_id,
        "note": "gates run again once main passed",
        **({"timed_out": True} if timed_out else {}),
    }
    save_state(s.state, s.state_path)
    return True


def _look_at_main(s: Session) -> None:
    """While main is red, each commit on it that could change a check (not docs or tickets
    alone) runs the checks it failed again; once it passes them all, the owner's item
    resolves and the lead's tickets run again (F106 D5)."""
    red = s.state.main_red
    head = session._main_head(s)
    if red is None or head is None or head == red["head"]:
        return
    try:
        changed = s.git.run("diff", "--name-only", str(red["head"]), head).split()
    except GitError:
        changed = []  # its old head is gone: look again
    red["head"] = head
    save_state(s.state, s.state_path)
    if checks.hook_can_skip(changed):
        return
    names = list(red["checks"])
    results = _on_main(s, names, _logs_dir(s.run_dir, "main"))
    if not all(r.ok for r in results):
        # a check main passes again leaves the list: once its tests pass, the developers'
        # tickets go on while the rest is mended (ADR 47 item 1, F202 review)
        red["checks"] = [r.name for r in results if not r.ok]
        save_state(s.state, s.state_path)
        return
    s.state.main_red = None
    save_state(s.state, s.state_path)
    _resolve_item(s, MAIN_RED_KIND, "")
    s.log(f"[{RUNNER_AGENT}] main passes {', '.join(names)} again: the lead's tickets run again")


def waits_for_main(s: Session, ready: Iterable[Task]) -> set[str]:
    """The tickets held while main is red, all but the one that would mend it: the lead's, and
    a developer's whose work waits on its branch (F80 F1)."""
    return _held_by_red_main(s.repo, s.state, ready)


def _held_by_red_main(repo: Path, state: State, ready: Iterable[Task]) -> set[str]:
    red = state.main_red
    if red is None:
        return set()
    protected = tuple(read_protected(repo))
    every = MAIN_TESTS in red["checks"]  # every ticket fails its tests on this main (ADR 47)
    return {
        t.id
        for t in ready
        if (every or router.lead_only(t.agent, t.files, protected) or t.id in state.waits_on_main)
        and t.id != red.get("mender")
    }


LAST_WORDS = 400  # characters of a job's last message that a block keeps (F457 D1)

_FENCE = re.compile(r"\s*(`{3,}(?=[^`]*$)|~{3,})")
_TABLE_RULE = re.compile(r"\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*")
_DIVIDER = re.compile(r"\s*(=+|-+|(\*\s*){3,}|(_\s*){3,}|(-\s*){3,})\s*")
_LINK_DEFINITION = re.compile(r"\s*\[[^\]]+\]:\s*\S+\s*")
_QUOTE = re.compile(r"^\s*(>\s?)+")
_HEADING = re.compile(r"^\s*#{1,6}\s+(.*?)(\s+#+)?\s*$")
_LIST_MARK = re.compile(r"^\s*([-*+]|\d{1,9}[.)])\s+(\[[ xX]\]\s+)?")
_CODE_SPAN = re.compile(r"(`+)(?!`)(.+?)(?<!`)\1(?!`)")
_LINK = re.compile(r"!?\[((?:[^\[\]]|\[[^\[\]]*\])*)\](\((?:[^()]|\([^()]*\))*\)|\[[^\]]*\])")
# not the ``**`` of a path (``tests/**/x.py``)
_BOLD = re.compile(r"(?<![\w/*])\*\*(?=[^\s/*])(.+?)(?<=[^\s/*])\*\*(?![\w/*])")
_UNDERLINED_BOLD = re.compile(r"(?<!\w)__(?=\S)(.+?)(?<=\S)__(?!\w)")


def _prose(text: str) -> Iterable[str]:
    """``text``'s lines outside its code blocks and tables, their line marks removed."""
    fence = ""
    lines = text.splitlines()
    table = False
    for i, line in enumerate(lines):
        if fence:
            if line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = ""
            continue
        if opened := _FENCE.match(line):
            fence = opened[1]
            continue
        below = lines[i + 1] if i + 1 < len(lines) else ""
        # a table is its rows, or a line over its rule and every line with a bar after that
        table = "|" in line and (table or ("|" in below and bool(_TABLE_RULE.fullmatch(below))))
        if table or line.lstrip().startswith("|"):
            continue
        if _DIVIDER.fullmatch(line) or _LINK_DEFINITION.fullmatch(line):
            continue
        line = _QUOTE.sub("", line)
        line = _HEADING.sub(r"\1", line)
        yield _LIST_MARK.sub("", line)


def last_words(message: str) -> str:
    """A job's last message as a block keeps it (F457 D1): plain text on one line, at most
    ``LAST_WORDS`` characters, cut between words with "…"; empty for an empty message."""
    text = "".join(c for c in message if c.isprintable() or c.isspace())
    text = " ".join(_prose(text))
    code: list[str] = []

    def aside(span: re.Match[str]) -> str:  # what code holds is no mark: `__init__`
        code.append(span[2])
        return f"\0{len(code) - 1}\0"

    text = _CODE_SPAN.sub(aside, text)
    for mark in (_LINK, _BOLD, _UNDERLINED_BOLD):
        text = mark.sub(r"\1", text)
    text = re.sub("\0(\\d+)\0", lambda m: code[int(m[1])], text)
    text = " ".join(text.replace("`", "").split())  # a backtick would end the footer's fence
    if len(text) <= LAST_WORDS:
        return text
    end = text.rfind(" ", 0, LAST_WORDS)
    return text[: end if end > 0 else LAST_WORDS - 1] + "…"


BLOCKED_KIND = "blocked"  # a blocked ticket's owner item; its subject is the ticket's id


def blocked_text(task_id: str, reason: str, waiting: int, said: str = "") -> str:
    """A blocked ticket's owner item (F106 D1), as ``block`` and the verdict write it; the
    job's last words are its second line (F457 D2)."""
    text = f"{task_id} blocked: {reason}"
    if waiting:
        behind = f"{waiting} ticket waits" if waiting == 1 else f"{waiting} tickets wait"
        text += f" · {behind} behind it"
    return f"{text}\n{said}" if said else text


def block(s: Session, task_path: Path, reason: str, *, said: str = "") -> None:
    """Move a task to blocked/ with its reason; its dependants pause (ADR 12 item 10). The owner
    has it on their desk at once (F106 D1), with no command: the desk's buttons answer it.
    ``said`` is the job's last words (``last_words``)."""
    target = s.tasks_dir("blocked") / task_path.name
    s.git.move(task_path, target)
    footer: dict[str, object] = {"result": "blocked", "reason": reason}
    append_footer(target, {**footer, "said": said} if said else footer)
    runner_commit(s, f"runner: {task_path.stem} blocked: {reason}")
    record_ticket(s, target)
    rate_finished(s, task_path.stem)
    s.report.notes.append(f"Blocked {task_path.stem}: {reason}")
    waiting = waiting_behind(s, target.stem)
    if s.project_id is not None:
        was_open = _record(s, notify.open_items, s.project_id)
        _record(
            s,
            metrics.upsert_owner_item,
            s.project_id,
            BLOCKED_KIND,
            target.stem,
            text=blocked_text(target.stem, reason, waiting, said),
            command="",  # an older item's rerun command goes too
            created=session.now().isoformat(),
        )
        if was_open is not None and (BLOCKED_KIND, target.stem) not in was_open:
            session._notify(s, *notify.item_message(BLOCKED_KIND, target.stem))  # ADR 31 item 3
    where = f"ticket in {target.relative_to(s.repo).as_posix()}"
    s.log(console.stopped(task_path.stem, "blocked", reason, where, waiting))
    _look_at_block(s, target, reason, said, escalated=task_path.parent.name == "escalated")


def _look_at_block(s: Session, ticket: Path, reason: str, said: str, *, escalated: bool) -> None:
    """ADR 29 items 1, 4–6: one look each time a ticket of a card is blocked. The runner's own
    message on the card's thread (an archived one opens again) and its planner row; none for a
    bug, which has no card, nor without the metrics database."""
    if s.project_id is None or s.db is None:
        return
    try:
        thread = planner.thread_key(parse_task(ticket, s.cfg.default_max_diff).milestone)
    except TaskError, planner.PlannerError:  # a bug's thread key is refused: no card
        return
    branches = ([f"escalation/{ticket.stem}"] if escalated else []) + [f"task/{ticket.stem}"]
    branch = next((b for b in branches if _has_branch(s.git, b)), None)
    runs = [p for p in s.run_dir.glob(f"{ticket.stem}*") if _run_of(p.name, ticket.stem)]
    logs = max(runs, key=lambda p: _run_of(p.name, ticket.stem) or 0, default=s.run_dir)
    text = planner.look_text(ticket.stem, reason, branch, _rel(s, logs), said)
    _record(s, _queue_look, s.project_id, thread, text, session.now().isoformat())


def _run_of(name: str, task_id: str) -> int | None:
    """Which run of ``task_id`` a log folder is (``_logs_dir``'s names): 1, 2, …, else None."""
    if name == task_id:
        return 1
    n = name.removeprefix(f"{task_id}-run")
    return int(n) if n != name and n.isdigit() else None


def _queue_look(conn: sqlite3.Connection, project_id: int, thread: str, text: str, at: str) -> None:
    found = metrics.planner_thread(conn, project_id, thread, at)
    if found["archived"] is not None:  # as an owner's message does
        metrics.set_thread_archived(conn, found["id"], None)
    said = metrics.add_planner_message(conn, found["id"], planner.RUNNER, at, text)
    reason = f"a ticket blocked on {planner.thread_name(thread)}"
    metrics.queue_job(conn, project_id, PLANNER, planner.look_subject(thread, said), reason, at)


def _resolve_items(conn: sqlite3.Connection, project_id: int, kind: str, subject: str) -> None:
    """``kind``'s open items about ``subject`` (every one, for an empty subject) resolved."""
    at = session.now().isoformat()
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] == kind and subject in ("", row["subject"]):
            metrics.resolve_owner_item(conn, row["id"], at)


def _resolve_item(s: Session, kind: str, subject: str) -> None:
    if s.project_id is not None:
        _record(s, _resolve_items, s.project_id, kind, subject)
