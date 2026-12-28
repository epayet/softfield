"""Approving a plan, a replan or an ADR, and merging a card into another: the card's drafts
reach main only here (ADR 20 items 6 and 7, f6 D4)."""

import json
import re
import sqlite3
import tempfile
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import NamedTuple

import yaml

from runner import (
    card_docs,
    dispatch,
    metrics,
    notify,
    order,
    owner,
    planner,
    session,
    setup,
    ticket_checks,
    ticket_moves,
)
from runner.agents import Agent
from runner.board import (
    _BUILDING,
    _MAX_DIFF,
    _PLANNING,
    _first,
    _free_parked,
    _goes_first,
    _last,
)
from runner.config import project_name
from runner.gitops import Git, GitError, with_trailers
from runner.planner import BUILD, BUILD_FIRST, PLAN_MESSAGE, WITH_NOTE
from runner.session import RUNNER_AGENT, _has_branch
from runner.state import State
from runner.tasks import (
    LATER,
    carry_footers,
    full_key,
    milestone_file,
    parse_task,
    preflight,
)
from runner.threads import _carry_on, _plan_message, _rejected, _resolve_items, _setup_thread

FIRST = "first"  # an approval's value: the card also goes first, in the fast lane (F224)
BUILT = "Approved on its own: you planted it to build"  # the thread's runner line (F321 D4)
IN_THE_LANE = "; in the fast lane"  # what follows BUILT for a BUILD_FIRST (F380 D4)
# the runner line of a WITH_NOTE (F450 D4); never starts as BUILT, which marks the card built
NOTED = "Approved with your note"
_GOES_FIRST = " goes first on the board, in the fast lane"  # an approval FIRST's last words
_PLAIN = ("100644", "100755", "000000")  # a draft's mode: a file, or none (deleted)


def _undo(git: Git, *made: Path | None) -> None:
    """Main as it was before an approval that failed: it was clean (``requests._waits``).
    ``made``, the files it wrote that main hadn't, which the reset leaves (untracked)."""
    git.run("reset", "-q", "--hard", "HEAD")
    Path(git.repo, git.run("rev-parse", "--git-path", "SQUASH_MSG").strip()).unlink(missing_ok=True)
    for path in made:
        if path is not None:
            path.unlink(missing_ok=True)


def _drafts(git: Git, branch: str) -> list[tuple[str, str]]:
    """Each path approving the plan branch changes, with its mode there (``planner.plan_range``)."""
    changes = []
    span = planner.plan_range(Path(git.repo), branch)
    for line in git.run("diff", "--raw", "--no-renames", *span).splitlines():
        meta, _, path = line.partition("\t")
        changes.append((meta.split()[1], path))
    return changes


_OUTSIDE = "outside docs/, .softfield/cards/, .softfield/adr/ and .softfield/tasks/later/"


def _why_not_blocked(path: str, mode: str, card: str, replan: bool, placed: set[str]) -> str:
    """Why the plan branch may not change a blocked ticket: a ``replan`` only removes its card's,
    written again in .softfield/tasks/ready/ or .softfield/tasks/later/ (ADR 29 item 3)."""
    if not planner.is_ready_ticket(path, card, planner.BLOCKED_DIR):
        return "another card's blocked ticket"
    if not replan:
        return "a blocked ticket only a replan brings back"
    if mode != "000000":
        return "a blocked ticket edited but left in .softfield/tasks/blocked/"
    return "" if Path(path).name in placed else "a blocked ticket removed and put nowhere"


def _why_not(
    path: str,
    mode: str,
    card: str,
    replan: bool,
    running: str | None,
    later: set[str],
    placed: set[str],
) -> str | None:
    """Why the plan branch may not change ``path``: a draft may change, and a ``replan`` its
    card's ready tickets too (f6-13), but not the running one, and one it removes only to set
    it aside in .softfield/tasks/later/; its card's blocked ones only to bring them back to one of
    the ``placed`` names, in ready/ or later/ (``_why_not_blocked``)."""
    if planner.is_draft(path):
        return None
    if path.startswith(planner.BLOCKED_DIR):
        return _why_not_blocked(path, mode, card, replan, placed) or None
    if not path.startswith(planner.READY_DIR):
        return _OUTSIDE
    if not planner.is_draft(path, card):
        return "another milestone's ticket"
    if not replan:
        return "a ready ticket only a replan changes"
    name = Path(path).name
    if name.removesuffix(".md") == running:
        return "the running ticket"
    if mode == "000000" and name not in later:
        return "a ready ticket removed, not set aside in .softfield/tasks/later/"
    return None


def _outside(
    branch: str, changes: list[tuple[str, str]], card: str, replan: bool, running: str | None
) -> str | None:
    """Why the branch can't be merged, if it changes more than it may (``_why_not``), or as
    other than plain files (a link would lead an edit out of them)."""
    later = {
        Path(path).name
        for mode, path in changes
        if path.startswith(f".softfield/tasks/{LATER}/") and mode != "000000"
    }
    placed = later | {
        Path(path).name
        for mode, path in changes
        if path.startswith(planner.READY_DIR) and mode != "000000"
    }
    stray: dict[str, list[str]] = {}
    for mode, path in changes:
        if (why := _why_not(path, mode, card, replan, running, later, placed)) is not None:
            stray.setdefault(why, []).append(path)
    if stray:  # the first reason found, with every path it holds for
        why, paths = next(iter(stray.items()))
        return f"{branch} changes {', '.join(paths)}, {why}: not approved"
    links = [path for mode, path in changes if mode not in _PLAIN]
    if links:
        return f"{branch} changes {', '.join(links)}, not a plain file: not approved"
    return None


_ADR_STATUS_RE = re.compile(r"^- \*\*Status:\*\*.*$", re.MULTILINE)  # as owner.decide_adr
_CARD_DOC_RE = re.compile(r"\.softfield/cards/[^/]+\.md")


def _owners_mark(path: str, before: str | None, after: str | None) -> bool:
    """Whether a draft sets what only the owner sets: an ADR's status (a new ADR may only be
    Proposed; ``accept_adr``), or a card's sign-off (``signoff``)."""
    if path.startswith(".softfield/adr/"):
        status = [_ADR_STATUS_RE.search(t or "") for t in (before, after)]
        was, now = (m[0] if m else None for m in status)
        return was != now and not (before is None and planner.is_proposed(after or ""))
    if _CARD_DOC_RE.fullmatch(path) and after is not None:
        done = [
            t is not None and card_docs.card(Path(path).stem, t).state == "done"
            for t in (before, after)
        ]
        return done[1] and not done[0]
    return False


def _owners_marks(git: Git, branch: str, changes: list[tuple[str, str]]) -> str | None:
    """Why the branch can't be merged, if a draft sets what only the owner sets."""
    marked = []
    # the merged tree: a file main renamed is at its new name there, and not on the branch
    source = planner.merged_tree(Path(git.repo), branch) or branch
    for mode, path in changes:
        on_main = Path(git.repo, path)
        before = on_main.read_text(encoding="utf-8") if on_main.is_file() else None
        after = None if mode == "000000" else git.run("show", f"{source}:{path}")
        if _owners_mark(path, before, after):
            marked.append(path)
    if not marked:
        return None
    said = ", ".join(marked)
    return f"{branch} changes {said}, which only the owner sets (accept_adr, signoff): not approved"


def _proposed(repo: Path, number: int) -> bool:
    found = sorted((repo / ".softfield" / "adr").glob(f"{number:02d}-*.md"))
    return bool(found) and planner.is_proposed(found[0].read_text(encoding="utf-8"))


def _proposed_adrs(repo: Path, changes: list[tuple[str, str]]) -> list[int]:
    """The numbers of the ADRs in ``changes`` (the ones a branch drafted, new to main) that are
    still Proposed on the merged tree: a failed accept must not let their plan merge (F51 D3)."""
    found = []
    for mode, path in changes:
        name = re.fullmatch(r"\.softfield/adr/(\d+)-[^/]+\.md", path)
        file = repo / path
        if (
            name
            and mode != "000000"
            and file.is_file()
            and planner.is_proposed(file.read_text(encoding="utf-8"))
        ):
            found.append(int(name[1]))
    return sorted(found)


def ticket_problems(repo: Path, tickets: list[str]) -> list[str]:
    """Each merged ticket's pre-flight problems, and an ADR it relies on that is still
    Proposed, by ticket: one in .softfield/tasks/later/ to be queued, or a ready one a replan
    changed.
    """
    problems = []
    for rel in tickets:
        path = repo / rel
        try:
            task = parse_task(path, _MAX_DIFF)
        except (ValueError, yaml.YAMLError, OSError) as exc:  # TaskError, or one that won't read
            problems.append(f"{path.stem}: {exc}")
            continue
        found = preflight(task, repo)
        elsewhere = [
            p.parent.name
            for p in (repo / ".softfield" / "tasks").glob(f"*/{task.id}.md")
            if p.parent.name not in (LATER, path.parent.name)
        ]
        found += [f"already in .softfield/tasks/{folder}/" for folder in sorted(elsewhere)]
        adrs = planner.named_adrs(path.read_text(encoding="utf-8"))
        found += [
            f"relies on ADR {n}, still Proposed: accept it first"
            for n in sorted(adrs)
            if _proposed(repo, n)
        ]
        problems += [f"{task.id}: {problem}" for problem in found]
    return problems


def _merges(proposals: list[dict[str, object]]) -> list[tuple[str, str]]:
    """The ``merge`` proposals among the thread's open ones: each duplicate and the card it
    joins."""
    return [
        planner.merge_cards(proposal)
        for proposal in proposals
        if proposal.get("kind") == planner.MERGE and not proposal.get(planner.APPLIED)
    ]


class _Moved(NamedTuple):
    """What a merge moved: the duplicate's notes, what the kept thread's line says of it (the
    lead's summary, else its title), and its thread's export when the merge made the file."""

    notes: str
    said: str
    made: Path | None


def _summary(proposal: Mapping[str, object]) -> str | None:
    """A ``merge``'s summary of the duplicate's thread (F49 D3), when it gives one."""
    summary = proposal.get("summary")
    return summary.strip() or None if isinstance(summary, str) else None


def _merge(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    duplicate: str,
    kept: str,
    by: str = "owner",
    summary: str | None = None,
) -> _Moved:
    """The duplicate's notes appended to the kept card's Notes, saying where they came from,
    then the lead's ``summary`` of its thread (F49 D3); its doc removed (``git rm``) and its
    thread exported to .softfield/planning/ (F49 D4), for the merge's one commit. A card with
    tickets isn't merged away: they would be left without their milestone."""
    names = (planner.thread_name(duplicate), planner.thread_name(kept))
    docs = [milestone_file(repo, "cards", full_key(repo, key)) for key in (duplicate, kept)]
    for name, path in zip(names, docs, strict=True):
        if not path.is_file():
            raise planner.PlannerError(f"{name} has no card in .softfield/cards/: not merged")
    tickets = sorted(
        p.relative_to(repo).as_posix() for p in repo.glob(f".softfield/tasks/*/{duplicate}-*.md")
    )
    if tickets:
        raise planner.PlannerError(
            f"{names[0]} has tickets ({', '.join(tickets)}): it can't be merged away"
        )
    text = docs[0].read_text(encoding="utf-8")
    title = card_docs.milestone_doc(text).get("title") or duplicate
    source = (
        f"From {names[0]}: {title} (merged by the {by} on {now.astimezone().date().isoformat()})"
    )
    doc = docs[1].read_text(encoding="utf-8")
    notes = planner.card_notes(text)
    docs[1].write_text(planner.merged_card(doc, notes, source, summary=summary), "utf-8")
    Git(repo).run("rm", "-q", "--", docs[0].relative_to(repo).as_posix())
    made = _export(repo, conn, project_id, duplicate, docs[0].stem, title, into=names[1])
    return _Moved(notes, summary or title, made)


def _merged(
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    merges: list[tuple[str, str, str]],
    by: str = "owner",
) -> None:
    """Each merged card's thread points to the kept card's, and it leaves the board; the kept
    card's thread says what was merged (each merge's duplicate, kept card and what ``_merge``
    said of it), and its next job reads the duplicate's thread (F49 D4). When the owner
    approved the merge, the thread is archived and its item answered: they have seen it. When
    the lead merged on its own (F49 D1), the thread stays on the desk until the owner reads the
    reply: F63, F64 and F65's answers were archived unseen (2026-10-08)."""
    at = now.isoformat()
    for duplicate, kept, said in merges:
        metrics.remove_cards(conn, project_id, gone=duplicate)
        name, there = planner.thread_name(duplicate), planner.thread_name(kept)
        text = (
            f"The {by} merged {name} into {there}: its notes are on {there}'s card now. "
            f"The conversation goes on on {there}'s thread: /planning/{kept}"
        )
        thread_id = metrics.planner_thread(conn, project_id, duplicate, at)["id"]
        metrics.add_planner_message(conn, thread_id, "lead", at, text)
        if by == "owner":  # a message from the owner opens it again
            metrics.set_thread_archived(conn, thread_id, at, planner.APPROVED)
        kept_id = metrics.planner_thread(conn, project_id, kept, at)["id"]
        metrics.add_planner_message(conn, kept_id, "lead", at, f"Merged {name} here: {said}")
        unread = metrics.unread_merges(conn, kept_id)
        if duplicate not in unread:
            metrics.set_unread_merges(conn, kept_id, [*unread, duplicate])
    if by == "owner":
        _resolve_items(conn, project_id, now, [d for d, _, _ in merges])


def auto_merge(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    proposal: Mapping[str, object],
    thread: str | None = None,
    by: Agent | None = None,
) -> str | None:
    """F49 D1, D2: a planner reply's ``merge``, applied by the runner straight after the job,
    in one commit on main by the lead, co-authored ``by`` the agent the job ran on. None when it
    is applied (or its duplicate is gone already); otherwise why not, main unchanged, and the
    proposal waits for the owner. The lead then carries on on the kept card (f49-03), unless
    ``thread``, the reply's, is it."""
    try:
        duplicate, kept = planner.merge_cards(proposal)
    except planner.PlannerError as exc:
        return str(exc)
    if not milestone_file(repo, "cards", full_key(repo, duplicate)).is_file():
        return None
    git = Git(repo)
    name = planner.thread_name(duplicate)
    branch = planner.plan_branch(duplicate)
    if branch is not None and _has_branch(git, branch) and _drafts(git, branch):
        return f"{name} has drafts on {branch}"
    moved: _Moved | None = None
    try:
        moved = _merge(
            repo, conn, project_id, now, duplicate, kept, by="lead", summary=_summary(proposal)
        )
        message = f"{name} merged into {planner.thread_name(kept)}"
        git.commit_all(with_trailers(message, by=by, agent=session.CLAUDE_HEADLESS_AGENT))
    except planner.PlannerError as exc:
        _undo(git, None if moved is None else moved.made)
        return str(exc)
    except Exception:
        _undo(git, None if moved is None else moved.made)
        raise
    _merged(conn, project_id, now, [(duplicate, kept, moved.said)], by="lead")
    if kept != thread:
        _carry_on(conn, project_id, now, duplicate, kept, moved.notes)
    return None


def _ready_changes(
    repo: Path, changes: list[tuple[str, str]]
) -> tuple[list[str], list[str], list[str]]:
    """A replan's ready tickets, by path, read before the merge while main is checked out: those it
    adds, changes, and sets aside (removed from .softfield/tasks/ready/: ``_outside`` has checked
    each
    goes to .softfield/tasks/later/)."""
    added: list[str] = []
    changed: list[str] = []
    aside: list[str] = []
    for mode, path in sorted(changes, key=lambda change: change[1]):
        if not path.startswith(planner.READY_DIR):
            continue
        if mode == "000000":
            aside.append(path)
        elif (repo / path).is_file():
            changed.append(path)
        else:
            added.append(path)
    return added, changed, aside


def _brought_back(repo: Path, changes: list[tuple[str, str]], card: str) -> dict[str, str]:
    """A replan's blocked tickets brought back (ADR 29 item 3), read while main is checked out:
    each of ``card``'s tickets in .softfield/tasks/blocked/ on main, by path, to the path the branch
    wrote it at again, in .softfield/tasks/ready/ or .softfield/tasks/later/."""
    placed = {
        Path(path).name: path
        for mode, path in changes
        if path.startswith((planner.READY_DIR, f".softfield/tasks/{LATER}/")) and mode != "000000"
    }
    brought = {}
    for found in sorted((repo / planner.BLOCKED_DIR).glob(f"{card}-*.md")):
        rel = found.relative_to(repo).as_posix()
        if planner.is_ready_ticket(rel, card, planner.BLOCKED_DIR) and found.name in placed:
            brought[rel] = placed[found.name]
    return brought


def _unblock(git: Git, brought: Mapping[str, str]) -> None:
    """After the plan branch's merge: each blocked copy's runner footers carried onto the ticket
    the replan wrote again, and the copy removed (``git rm``), whether the branch removed it or not:
    a planner job can't. Its failed work is kept as for a Try again
    (``ticket_moves.keep_blocked_work``)."""
    for blocked, back in brought.items():
        ticket_moves.keep_blocked_work(git, Path(blocked).stem)
        source = Path(git.repo, blocked)
        if not source.is_file():  # the branch removed it: main's copy holds the footers
            git.run("checkout", "-q", "HEAD", "--", blocked)
        carry_footers(source, Path(git.repo, back))
        git.run("rm", "-q", "--", blocked)


def _put_back(
    git: Git, branch: str, changes: list[tuple[str, str]], card: str, running: str | None
) -> dict[str, str]:
    """A replan's tickets that a Try again put back in .softfield/tasks/ready/ on main after the
    branch was drafted (f170 D2): each of ``card``'s tickets the branch adds in ready/ or later/
    that its base lacks while main holds the name in ready/, by main's path, to the branch's path.
    The running ticket is not one: its clash is refused as any other."""
    base = git.run("merge-base", git.main, branch).strip()
    found = {}
    removed = {path for mode, path in changes if mode == "000000"}
    for mode, path in changes:
        name = Path(path).name
        if mode == "000000" or not name.startswith(f"{card}-") or Path(name).stem == running:
            continue
        if not path.startswith((planner.READY_DIR, f".softfield/tasks/{LATER}/")):
            continue
        mine = f"{planner.READY_DIR}{name}"
        if mine in removed:
            continue
        if Path(git.repo, mine).is_file() and not git.run(
            "ls-tree", "--name-only", base, "--", path
        ):
            found[mine] = path
    return found


def _replace_put_back(git: Git, put_back: Mapping[str, str]) -> None:
    """After the squash: main's ready copy (read from ``HEAD``) gives its runner footers to the
    branch's ticket, which wins; a ticket the replan set aside in later/ loses the ready copy."""
    for mine, path in put_back.items():
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "main.md")
            source.write_text(git.run("show", f"HEAD:{mine}"), encoding="utf-8")
            carry_footers(source, Path(git.repo, path))
        if path != mine:
            git.run("rm", "-q", "-f", "--", mine)


def clash_words(branch: str, main: str) -> str:
    """What a plan branch that clashes with ``main``, the project's, asks of the owner
    (F139-F1): its planner job rebuilds it there. The button says main for every project."""
    return f"{branch} clashes with {main}: press Refresh against main on its page"


def plan_clash(repo: Path, thread: str) -> str | None:
    """``clash_words`` when the card's plan branch exists and clashes with main, for its page."""
    try:
        branch = planner.plan_branch(planner.thread_key(thread))
    except planner.PlannerError:
        return None
    git = Git(repo)
    if branch is None or not _has_branch(git, branch):
        return None
    return None if planner.merged_tree(repo, branch) is not None else clash_words(branch, git.main)


def _clash_settles(git: Git, branch: str, put_back: Mapping[str, str]) -> bool:
    """Whether ``branch`` merges with main, or clashes only on tickets ``_settle_clash`` takes."""
    if planner.merged_tree(Path(git.repo), branch) is not None:
        return True
    # exit 1 on a clash: the tree's id, then each clashing path
    out = git.run(
        "merge-tree",
        "--write-tree",
        "--name-only",
        "--no-messages",
        git.main,
        branch,
        check=False,
    )
    clashing = set(out.splitlines()[1:]) - {""}
    return bool(clashing) and clashing <= set(put_back)


def _settle_clash(git: Git, put_back: Mapping[str, str]) -> bool:
    """A squash that stopped on conflicts: true when every one is a ticket in ``put_back``, now
    taken as the branch wrote it."""
    unmerged = git.run("diff", "--name-only", "--diff-filter=U").split()
    if not unmerged or not set(unmerged) <= set(put_back):
        return False
    for path in unmerged:
        git.run("checkout", "-q", "--theirs", "--", path)
        git.run("add", "--", path)
    return True


def catch_up_plan(git: Git, branch: str, card: str) -> bool:
    """Merge main into the card's plan branch, staying on it (f6 D4). A clash only in the card's
    own doc, where each conflict is text both sides added at one place (a note main merged in, the
    plan's new sections), keeps both, main's first: before this, every merged note left its plan
    refused for good (F210, F211, F231, F235 on 2026-11-09). False, back on main with the branch
    as it was, on any other clash."""
    git.checkout(branch)
    doc = milestone_file(git.repo, "cards", full_key(git.repo, card))
    who = git.identity()
    message = with_trailers(f"runner: merge {git.main} into {branch}", agent=RUNNER_AGENT)
    try:
        git.run(*who, "-c", "merge.conflictStyle=diff3", "merge", "-q", "--no-verify",
                "--no-edit", "-m", message, git.main)  # fmt: skip
        return True
    except GitError:
        pass
    rel = doc.relative_to(git.repo).as_posix()
    unmerged = git.run("diff", "--name-only", "--diff-filter=U").split()
    # merging main into the branch, git's "theirs" is main
    text = doc.read_text(encoding="utf-8") if unmerged == [rel] else ""
    both = both_added(text, theirs_first=True) if text else None
    if both is None:
        git.run("merge", "--abort", check=False)
        git.checkout(git.main)
        return False
    doc.write_text(both, encoding="utf-8")
    git.run("add", "--", rel)
    git.run(*who, "commit", "-q", "--no-verify", "--no-edit")
    return True


def both_added(text: str, theirs_first: bool = False) -> str | None:
    """A file with diff3 conflict marks, each conflict settled as both sides' lines, ours first
    unless ``theirs_first``; None when a conflict changed a line its base held (then both edits
    can't stand)."""
    out: list[str] = []
    sides: dict[str, list[str]] = {"ours": [], "theirs": []}
    part = ""  # "", then "ours", "base", "theirs" inside a conflict
    for line in text.splitlines(keepends=True):
        if line.startswith("<<<<<<< ") and part == "":
            part = "ours"
        elif line.startswith("||||||| ") and part == "ours":
            part = "base"
        elif line.rstrip("\r\n") == "=======" and part == "base":
            part = "theirs"
        elif line.startswith(">>>>>>> ") and part == "theirs":
            first, then = ("theirs", "ours") if theirs_first else ("ours", "theirs")
            out += sides[first] + sides[then]
            sides, part = {"ours": [], "theirs": []}, ""
        elif part == "base":
            return None
        elif part:
            sides[part].append(line)
        else:
            out.append(line)
    return None if part else "".join(out)


def _export(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    thread: str,
    key: str,
    title: str | None,
    into: str | None = None,
) -> Path | None:
    """The card's thread written whole to ``.softfield/planning/<card's full key>.md`` (f20 D2), for
    the approval's commit, or the merge's ``into`` a card (F49 D4); the file, when this made it,
    for an undo to remove (``_undo`` restores one main had). None when the card has no thread."""
    found = metrics.find_thread(conn, project_id, thread)
    if found is None:
        return None
    messages = metrics.planner_messages(conn, found["id"])
    text = planner.export(planner.thread_name(thread), title, messages, into)
    path = repo / ".softfield" / "planning" / f"{key}.md"
    made = not path.exists()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path if made else None


def _approve_plan(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
    value: object = None,
) -> str:
    """Merge a card's plan branch into main, queue its tickets and set the card ready, apply the
    thread's ``merge`` proposals, and write the card's thread to .softfield/planning/ (``_export``),
    in one commit; the branch then goes. Refused, with main as it was, when the branch changes more
    than drafts, clashes with main, a ticket fails pre-flight (the planner fixes it next), or a
    merge can't be applied. A thread with merges and no branch (the general one too) approves its
    merges alone.

    A ``replan`` (f6-13) may change its card's ready tickets too, but not the running one: a changed
    one is pre-flighted, and one moved to .softfield/tasks/later/ stays there. The owner's pause is
    left as it is: nothing is approved during one (ADR 54 item 5). A building card keeps its
    state. It may bring back its card's blocked tickets too (ADR 29 item 3): the blocked copy
    goes (``_unblock``), its item answered.

    With the value ``first`` (F224), a plan whose card has a ticket in ready after the approval
    also goes first in the queue's list and in the fast lane, in the same commit; with none, or
    with merges alone, it is approved as plain. With ``build``, the runner's own for a plan the
    owner planted to build (ADR 57), as plain, told on the thread (``_built``); with
    ``build-first``, one planted to build in the fast lane (ADR 62), as ``first``; with
    ``with-note``, one the owner approved with a note (ADR 67), as plain. Any other value is
    refused before a change."""
    if value in (BUILD, BUILD_FIRST, WITH_NOTE):
        return _built(repo, conn, project_id, state, now, subject, value)
    if value is not None and value != FIRST:
        return f"an approval is plain or {FIRST}, not {value!r}"
    thread = planner.thread_key(subject)
    branch = planner.plan_branch(thread)
    git = Git(repo)
    # Won't do holds (F31 D2): a merge the owner rejected is not applied with the plan
    rejected = _rejected(conn, project_id, thread)
    proposals = [
        proposal
        for proposal in metrics.latest_proposals(conn, project_id, thread)
        if proposal.get("id") not in rejected
    ]
    merges = _merges(proposals)
    summaries = {
        planner.merge_cards(p)[0]: _summary(p)
        for p in proposals
        if p.get("kind") == planner.MERGE and not p.get(planner.APPLIED)
    }
    # A duplicate whose card left the repo was merged (or dropped) already: approving its merge
    # again settles it rather than refusing it forever (F24, F45, F47 on 2026-10-08)
    gone = [d for d, _ in merges if not milestone_file(repo, "cards", full_key(repo, d)).is_file()]
    merges = [(d, k) for d, k in merges if d not in gone]
    already = [f"{planner.thread_name(d)} merged already" for d in gone]
    if gone and not merges and not (branch is not None and _has_branch(git, branch)):
        _resolve_items(conn, project_id, now, gone)
        return f"approved: {'; '.join(already)}"
    replan = any(proposal.get("kind") == planner.REPLAN for proposal in proposals)
    running = (state.in_flight or {}).get("ticket") or None
    if branch is None and not merges:
        raise planner.PlannerError("the general thread has no plan to approve")
    planned = branch is not None and _has_branch(git, branch)
    if branch is not None and not planned and not merges:
        raise planner.PlannerError(f"there is no {branch} to approve")
    name = planner.thread_name(thread)
    if planned and (into := dict(merges).get(thread)) is not None:
        there = planner.thread_name(into)
        return f"{branch} has drafts for {name}, which merges into {there}: send it back"
    joined = [f"{planner.thread_name(d)} into {planner.thread_name(k)}" for d, k in merges]
    tickets: list[str] = []
    added: list[str] = []
    changed: list[str] = []
    aside: list[str] = []
    brought: dict[str, str] = {}
    put_back: dict[str, str] = {}
    drafted: list[tuple[str, str]] = []
    if planned and branch is not None:
        # a note main merged into the card while the plan was drafted is kept with it, not refused
        if planner.merged_tree(repo, branch) is None and catch_up_plan(git, branch, thread):
            git.checkout(git.main)
        changes = _drafts(git, branch)
        if replan:
            put_back = _put_back(git, branch, changes, thread, running)
        # a clash lists everything since the branch left main (F139-F1): its planner job
        # rebuilds it; one ``_settle_clash`` takes is approved (f170 D2)
        if not _clash_settles(git, branch, put_back):
            return clash_words(branch, git.main)
        if (refused := _outside(branch, changes, thread, replan, running)) is not None:
            return refused
        if (refused := _owners_marks(git, branch, changes)) is not None:
            return refused
        # an ADR already on main may stay Proposed: only a drafted one waits for its accept
        drafted = [(mode, path) for mode, path in changes if not (repo / path).exists()]
        added, changed, aside = _ready_changes(repo, changes)
        if replan:
            brought = _brought_back(repo, changes, thread)
        # a blocked ticket brought back to later/ stays there, set aside (ADR 29 item 3)
        aside += sorted(
            back
            for back in [*brought.values(), *put_back.values()]
            if not back.startswith(planner.READY_DIR)
        )
        set_aside = {Path(path).name for path in aside}
        tickets = sorted(
            path
            for mode, path in changes
            if path.startswith(f".softfield/tasks/{LATER}/")
            and path.endswith(".md")
            and mode != "000000"
            and Path(path).name not in set_aside
        )
        try:
            git.run("merge", "-q", "--squash", branch)
        except GitError:
            if not _settle_clash(git, put_back):
                _undo(git)
                return f"{branch} clashes with {git.main}: not approved"
    made: Path | None = None
    moved: dict[tuple[str, str], _Moved] = {}
    entering = False  # F222 D2: the card enters the line, last
    going: bool | None = False  # F224: the card goes first, marked (None: its mark won't take)
    nothing_first = False  # F224 D4: asked to go first with no ticket to run
    line: list[str] = []
    try:
        if planned:
            _replace_put_back(git, put_back)
            _unblock(git, brought)
            checked = sorted([*tickets, *added, *changed], key=lambda path: Path(path).name)
            if problems := ticket_problems(repo, checked):
                _undo(git)
                return "not approved: " + "; ".join(problems)
            if waiting := _proposed_adrs(repo, drafted):
                _undo(git)
                return "not approved: " + "; ".join(
                    f"relies on ADR {n}, still Proposed: accept it first" for n in waiting
                )
            doc = milestone_file(repo, "cards", full_key(repo, thread))
            if not doc.is_file():
                _undo(git)
                return f"{name} has no card in .softfield/cards/: not approved"
            text = doc.read_text(encoding="utf-8")
            # a plan of docs alone leaves a card with no ticket as it was (f196-02)
            state_was = card_docs.card(doc.stem, text).state
            if state_was != _BUILDING and _has_tickets(git, None, thread):
                doc.write_text(planner.ready_card(text), encoding="utf-8")
                # F222 D2: a first plan's approval puts the card last in line
                entering = not replan and state_was in (planner.IDEA, _PLANNING)
            for rel in tickets:
                git.move(repo / rel, repo / ".softfield" / "tasks" / "ready" / Path(rel).name)
            if value == FIRST:
                going = _goes_first(repo, doc, thread)
                if going is None:
                    _undo(git)
                    return f"{name}'s header can't take the fast lane's mark: not approved"
                nothing_first = not going
        for d, kept in merges:
            summary = summaries.get(d)
            moved[d, kept] = _merge(repo, conn, project_id, now, d, kept, summary=summary)
        merged = [words.replace(" into ", " merged into ", 1) for words in joined]
        if planned:
            if going or entering:  # read after the squash: the tickets and the card are in it
                line = _first(repo, state, thread) if going else _last(repo, state, thread)
                (listed := order.order_path(repo)).write_text(order.order_text(line), "utf-8")
                git.run("add", "--", listed.relative_to(repo).as_posix())
            title = card_docs.milestone_doc(doc.read_text(encoding="utf-8")).get("title")
            made = _export(repo, conn, project_id, thread, doc.stem, title)
            git.commit_all("; ".join([f"{name} plan approved", *merged]))
        else:
            git.commit_all("; ".join(merged))
    except Exception:
        _undo(git, made, *(m.made for m in moved.values()))  # untracked: the reset leaves them
        raise
    if going or entering:
        metrics.set_board_order(conn, project_id, line)
    if going:
        _free_parked(repo, conn, project_id, state, now)
    _merged(conn, project_id, now, [(d, k, m.said) for (d, k), m in moved.items()])
    _resolve_items(conn, project_id, now, gone)
    for blocked in brought:
        _answered_block(conn, project_id, now, Path(blocked).stem)
    for (duplicate, kept), m in moved.items():
        if kept != thread:  # there the lead is on the kept card already
            _carry_on(conn, project_id, now, duplicate, kept, m.notes)
    said = [f"merged {words}" for words in joined] + already
    if not planned:
        return f"approved: {'; '.join(said)}"
    git.run("branch", "-q", "-D", str(branch))
    queued = ", ".join(sorted(Path(t).stem for t in [*tickets, *added])) or "nothing"
    parts = [f"approved {branch}: queued {queued}"]
    parts += [
        f"{what} {', '.join(Path(t).stem for t in found)}"
        for what, found in (
            ("changed", changed),
            ("set aside", aside),
        )
        if found
    ]
    parts += [
        f"{Path(path).stem}: the lead's fix replaced the ticket Try again put back"
        for path in put_back.values()
    ]
    parts += said
    if nothing_first:
        parts.append(f"{name} has no ticket in ready: nothing goes first")
    if entering and not going:
        parts.append(f"{name} goes last on the board")
    if going:
        parts.append(f"{name}{_GOES_FIRST}")
    return "; ".join(parts)


def _built(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    state: State,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """A plan the owner planted to build, approved by the runner as plain (ADR 57 items 1, 2
    and 4, F321 D4), or, planted in the fast lane, as ``first`` (ADR 62 item 1, F380 D4); or one
    they approved with a note, now worked in, as plain (ADR 67, F450 D4). Approved: the thread's
    runner line says so, with nothing on the desk; only a note's approval notifies (ADR 67
    item 6, F470 D1, D3). Refused, main unchanged: the desk item says why, the phone is told
    (F470 D2), and the plan waits for Approve (a lane plant's says Approve first puts it
    there)."""
    first, noted = value == BUILD_FIRST, value == WITH_NOTE
    thread = planner.thread_key(subject)
    try:
        result = _approve_plan(
            repo, conn, project_id, state, now, subject, FIRST if first else None
        )
    except planner.PlannerError as exc:
        result = str(exc)
    except GitError as exc:  # main undone: it waits as a refusal does, never in silence
        result = f"GitError: {exc}"
    at = now.isoformat()
    if not result.startswith("approved"):
        name = planner.thread_name(thread)
        did = planner.NOTE_ITEM if noted else "The lead planned "
        how = "approving it" if noted else "approving it on its own"
        text = f"{did}{name}{planner.HELD}{how} didn't go through: {result}"
        metrics.upsert_owner_item(
            conn,
            project_id,
            planner.PLANNING,
            thread,
            text=f"{text}.{planner.LANE_NOTE}" if first else text,
            created=at,
        )
        message = notify.item_message(planner.PLANNING, thread)
    else:
        found = metrics.planner_thread(conn, project_id, thread, at)
        # a plan with no ticket to run is approved as plain (F224 D4): no lane to tell of
        line = BUILT + IN_THE_LANE if result.endswith(_GOES_FIRST) else NOTED if noted else BUILT
        metrics.add_planner_message(conn, found["id"], planner.RUNNER, at, line)
        if not noted:
            return result
        message = notify.built_message(thread)
    if (why := notify.to_owner(project_name(repo), *message)) is not None:
        result += f"; {why}"
    return result


def _adr_number(value: object) -> int:
    text = str(value) if type(value) is int else value
    if not (isinstance(text, str) and text.isascii() and text.isdigit() and len(text) <= 4):
        raise planner.PlannerError(f"an ADR is named by its number, not {value!r}")
    return int(text)


def _adr_draft(git: Git, branch: str, number: int) -> str | None:
    """The branch's draft of ADR N: the file main doesn't have, else the one still Proposed. A
    branch that merged main also holds main's ADRs of that number (2026-11-02: the first in
    name order took an Accept meant for the draft)."""
    names = git.run("ls-tree", "--name-only", branch, ".softfield/adr/").splitlines()
    wanted = re.compile(rf"\.softfield/adr/{number:02d}-[^/]+\.md")
    found = [name for name in names if wanted.fullmatch(name)]
    new = [name for name in found if not Path(git.repo, name).is_file()]
    own = new or [n for n in found if planner.is_proposed(git.run("show", f"{branch}:{n}"))]
    if len(own) > 1:
        raise planner.PlannerError(f"{branch} has several ADR {number}s: {', '.join(own)}")
    return own[0] if own else None


def _adr_path(draft: str, number: int) -> str:
    """The draft's path under another number."""
    folder, name = draft.rsplit("/", 1)
    return f"{folder}/{number:02d}-{name.split('-', 1)[1]}"


def _free_adr_number(repo: Path) -> int:
    numbers = [int(p.name.split("-")[0]) for p in (repo / ".softfield" / "adr").glob("[0-9]*-*.md")]
    return max(numbers, default=0) + 1


def _renumber_draft(repo: Path, draft: str, target: str, old: int, new: int) -> None:
    """Move the checked out draft to its free number, its heading with it."""
    Git(repo).run("mv", draft, target)
    path = repo / target
    text = path.read_text(encoding="utf-8")
    path.write_text(re.sub(rf"^# ADR {old}\b", f"# ADR {new}", text, flags=re.M), encoding="utf-8")


def _renumber_mentions(git: Git, draft: str, target: str, old: int, new: int) -> None:
    """On the plan branch: what this branch alone drafted says the ADR's new number."""
    changed = git.run("diff", "--name-only", f"{git.main}...HEAD").splitlines()
    for name in changed:
        path = Path(git.repo, name)
        if not name.startswith((".softfield/cards/", ".softfield/tasks/")) or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        moved = re.sub(rf"\bADR {old}\b", f"ADR {new}", text).replace(
            Path(draft).name, Path(target).name
        )
        if moved != text:
            path.write_text(moved, encoding="utf-8")


def _has_tickets(git: Git, branch: str | None, thread: str) -> bool:
    """Whether the card has a ticket anywhere: on main in any folder, or drafted on its branch."""
    found = list(Path(git.repo, ".softfield", "tasks").glob(f"*/{thread}-*.md"))
    if found or branch is None or not _has_branch(git, branch):
        return bool(found)
    names = git.run("ls-tree", "-r", "--name-only", branch, ".softfield/tasks/").splitlines()
    return any(Path(name).name.startswith(f"{thread}-") for name in names)


def _ask_for_the_plan(
    conn: sqlite3.Connection, project_id: int, now: datetime, thread: str, adr: str
) -> None:
    """Accepting an ADR queues no work, so a card with an ADR and no tickets would wait for ever
    (F127, 2026-11-02): its thread's lead is asked for the plan."""
    said = json.dumps(
        {
            "text": f"(Sent by the runner.) {adr} is accepted and this card has no tickets yet."
            " Draft the plan and its tickets.",
            "comments": {},
        }
    )
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, PLAN_MESSAGE, thread, said, at)
    message = metrics.find_request(conn, request_id)
    if message is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(thread)} is gone")
    metrics.finish_request(conn, request_id, at, _plan_message(conn, project_id, now, message))


def _accept_adr(
    repo: Path,
    db: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """Merge ADR N's draft from the card's plan branch into main and accept it (``decide_adr``,
    one commit). The branch takes main's accepted copy, so approving the plan merges cleanly.
    An ADR already on main is accepted as it is. A number main already gave another ADR moves
    to the next free one, and a card left with no tickets asks its lead for the plan."""
    thread = planner.thread_key(subject)
    number = _adr_number(value)
    git = Git(repo)
    branch = planner.plan_branch(thread)
    draft = _adr_draft(git, branch, number) if branch and _has_branch(git, branch) else None
    if branch is None or draft is None:
        path = owner.decide_adr(repo, number, "Accepted", now.astimezone().date(), db=db)
        accepted = path.relative_to(repo).as_posix()
        result = f"accepted {accepted}"
    else:
        git.run("checkout", branch, "--", draft)
        new = number
        target = draft
        others = (repo / ".softfield" / "adr").glob(f"{number:02d}-*.md")
        if any(p.relative_to(repo).as_posix() != draft for p in others):
            new = _free_adr_number(repo)
            target = _adr_path(draft, new)
        try:
            if target != draft:
                _renumber_draft(repo, draft, target, number, new)
            owner.decide_adr(
                repo,
                new,
                "Accepted",
                now.astimezone().date(),
                db=db,
                path=repo / target,
                asked_as=number,
            )
        except Exception:
            _undo(git)
            raise
        git.checkout(branch)
        try:
            if target != draft:
                git.run("rm", "-q", draft)
                _renumber_mentions(git, draft, target, number, new)
            git.run("checkout", git.main, "--", target)
            message = f"runner: ADR {new} accepted on {git.main}"
            git.commit_all(with_trailers(message, agent="runner"))
        finally:
            git.checkout(git.main)
        result = f"accepted {target}"
        if target != draft:
            result += f" (number {number} was taken, so it is ADR {new})"
    if number == 0 and (first := _setup_thread(conn, project_id)):  # its setup's end (F122 D4)
        where = thread if thread != planner.GENERAL else first
        return f"{result}; {_setup_checked(repo, db, conn, project_id, now, where)}"
    if thread != planner.GENERAL and not _has_tickets(git, branch, thread):
        _ask_for_the_plan(conn, project_id, now, thread, f"ADR {number}")
    return result


SETUP_STOPPED = "setup_stopped"  # the owner item when a setup's checks failed too often
_SETUP_FAILED = "(Sent by the runner.) ADR 00 is accepted, but the factory's checks on {name}"
_SETUP_TRIES = 2  # the setup jobs a row of failed checks queues before it stops (F122 D4)


def _failures_in_a_row(conn: sqlite3.Connection, thread_id: int) -> int:
    """The runner's failed-checks messages on the thread since the owner last wrote there."""
    count = 0
    for message in reversed(metrics.planner_messages(conn, thread_id)):
        if message["author"] == "owner":
            break
        if message["author"] == planner.RUNNER and str(message["text"]).startswith(
            _SETUP_FAILED.split("{", 1)[0]
        ):
            count += 1
    return count


def _setup_checked(
    repo: Path,
    db: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    thread: str,
) -> str:
    """ADR 00 approved on a project being set up (F122 D4, ADR 48 item 6): `create`'s checks.
    Passed, it joins the factory (``setup.join``) and a stopped setup's item clears. Failed, the
    runner says what failed on the thread and the lead's setup is sent back to it, at most twice
    in a row; after that only an owner item says where it stopped."""
    row = conn.execute("SELECT name FROM projects WHERE id = ?", (project_id,)).fetchone()
    name = str(row["name"])
    at = now.isoformat()
    failed = setup.join(repo, db, name, at)
    if not failed:
        for item in metrics.open_owner_items(conn, project_id):
            if item["kind"] == SETUP_STOPPED:
                metrics.resolve_owner_item(conn, item["id"], at)
        return f"{name} is in the factory; the lead is asked to plan its first card"
    found = metrics.planner_thread(conn, project_id, thread, at)
    if found["archived"] is not None:
        metrics.set_thread_archived(conn, found["id"], None)
    lines = "\n".join(f"- {f.what}" for f in failed)
    text = (
        f"{_SETUP_FAILED.format(name=name)} didn't pass:\n{lines}\n"
        "Set them right; ADR 00 then waits for the owner's yes again."
    )
    said = metrics.add_planner_message(conn, found["id"], planner.RUNNER, at, text)
    what = "; ".join(f.what for f in failed)
    if _failures_in_a_row(conn, found["id"]) > _SETUP_TRIES:
        stopped = f"{name}'s setup stopped at: {what}"
        metrics.upsert_owner_item(conn, project_id, SETUP_STOPPED, thread, text=stopped, created=at)
        return stopped
    reason = f"{name}'s checks after ADR 00"
    metrics.queue_job(
        conn, project_id, dispatch.SETUP, planner.look_subject(thread, said), reason, at
    )
    return f"the checks failed, so the setup goes back to the lead: {what}"


def _answered_block(conn: sqlite3.Connection, project_id: int, now: datetime, ticket: str) -> None:
    """A ticket out of blocked/, tried again or set aside: its item leaves the desk (F106 D3)."""
    for row in metrics.open_owner_items(conn, project_id):
        if row["kind"] == ticket_checks.BLOCKED_KIND and row["subject"] == ticket:
            metrics.resolve_owner_item(conn, row["id"], now.isoformat())
