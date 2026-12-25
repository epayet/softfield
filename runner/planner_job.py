"""The planner's and the setup's jobs (ADR 20, f6, F122, ADR 48): a card's plan branch and its
drafts, the merges a reply applies, where the work stands, a card's name, setting a project
up, and the weekly report (F59). `runner/loop.py` schedules them."""

import json
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path

from factory_dashboard import reports
from factory_dashboard.queries import display_name
from runner import (
    allowance,
    config,
    dispatch,
    look,
    memory,
    metrics,
    notify,
    order,
    planner,
    prompts,
    rating_store,
    session,
)
from runner import setup as project_setup
from runner.agents import ANY, GIT_READ_COMMANDS, JobSpec
from runner.config import Config
from runner.gitops import Git, GitError, with_trailers
from runner.session import (
    CHECK_TICKETS,
    CLAUDE,
    CLAUDE_HEADLESS_AGENT,
    PLANNER,
    REPORT,
    REVIEW,
    RUNNER_AGENT,
    SETUP,
    Parked,
    Session,
    _at,
    _has_branch,
    _record,
    _rel,
    claude_commit,
    finish_row,
    first_agent,
    job_key,
    row_key,
    waiting_rows,
)
from runner.state import State, save_state
from runner.tasks import (
    BUGS,
    TaskError,
    blocked_ids,
    full_key,
    load_dir,
    milestone_file,
    milestone_key,
    milestone_order,
    short_key,
    stopped_ids,
    task_ids,
)
from runner.waits import _park_support, claude_hold

# --- plan branches (f6 D4) -------------------------------------------------------------------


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


def _plan_branch(s: Session, branch: str) -> bool:
    """Check out a card's plan branch for its planner job (f6 D4): caught up with main, or
    new from main. Returns whether it is new. One that clashes with main is used as it is."""
    if not _has_branch(s.git, branch):
        s.git.run("checkout", "-q", "-b", branch, s.git.main)
        return True
    if not catch_up_plan(s.git, branch, branch.removeprefix("plan/")):
        if kept := _rebuild(s.git, branch):
            s.report.notes.append(
                f"{branch} clashed with {s.git.main}: rebuilt on it from its own commits,"
                f" its old tip kept as {kept}."
            )
        else:
            s.report.notes.append(
                f"{branch} clashes with {s.git.main}: the planner drafted on it as it is."
            )
            s.git.checkout(branch)
    return False


# The commit F139 gave each plan branch that left main before its move (F139-F1): main has the
# move already, so a rebuild leaves it out.
F139_MOVE = "F139: this branch's folder moves to .softfield"


def _rebuild(git: Git, branch: str) -> str:
    """A plan branch that clashes with main, rebuilt on main from its own commits, oldest first
    (F139-F1): merges and F139's move left out, its drafts under .factory/ carried to their new
    folder, and where a draft and main both changed a line, the draft's wins. The branch moves
    only when every commit replays, checked out, its old tip kept as ``superseded/plan-<card>``,
    which is returned; otherwise "", on main, with the branch and main as they were."""
    log = git.run("log", "--reverse", "--no-merges", "--format=%H%x1f%s", f"{git.main}..{branch}")
    commits = [
        sha
        for sha, _, subject in (line.partition("\x1f") for line in log.splitlines())
        if subject != F139_MOVE
    ]
    who = git.identity()
    git.run("checkout", "-q", "--detach", git.main)
    for sha in commits:
        try:
            git.run(
                *who,
                *("-c", "merge.directoryRenames=true"),
                *("cherry-pick", "--allow-empty", "--keep-redundant-commits", "-X", "theirs", sha),
            )
        except GitError:
            git.run("cherry-pick", "--abort", check=False)
            git.run("reset", "-q", "--hard", check=False)
            git.checkout(git.main)
            return ""
    kept = f"superseded/{branch.replace('/', '-')}"
    git.run("branch", "-f", kept, branch)
    git.run("checkout", "-q", "-B", branch)
    return kept


def _commit_drafts(s: Session, thread: str, branch: str, subject: str, new: bool) -> dict[str, str]:
    """After a planner job: commit its drafts on ``branch`` and go back to main (f6 D4). What
    it changed outside the drafts' folders and its card's ready tickets (a replan's, f6-13) is
    dropped; a new branch with no drafts goes. Returns the mock-up pages the commit added or
    changed, path to text (F152)."""
    if s.git.current_branch() != branch:  # never commit drafts anywhere else
        s.git.checkout(s.git.main)
        return {}
    status = s.git.run("status", "--porcelain", "--untracked-files=all").splitlines()
    stray = [(line[:2], line[3:]) for line in status if not planner.is_draft(line[3:], thread)]
    for code, path in stray:
        if code == "??":
            (s.repo / path).unlink(missing_ok=True)
        else:
            s.git.run("checkout", "-q", "HEAD", "--", path)
    if stray:
        dropped = ", ".join(path for _, path in stray)
        s.report.notes.append(f"The planner's {subject} changed {dropped}, outside its drafts.")
    pages: dict[str, str] = {}
    if claude_commit(s, f"planner {planner.thread_name(thread)} drafts"):
        # -z: paths unquoted; --no-renames: a moved mock-up is added at its new path
        changed = s.git.run(
            "diff", "--name-only", "-z", "--no-renames", "--diff-filter=AM", "HEAD~1", "HEAD"
        )
        for path in changed.split("\0"):
            if planner.is_mockup_file(path):
                pages[path] = (s.repo / path).read_text(encoding="utf-8", errors="replace")
    s.git.checkout(s.git.main)
    if new and not s.git.run("rev-list", f"{s.git.main}..{branch}").strip():
        s.git.run("branch", "-q", "-D", branch)
    return pages


def _auto_merge(s: Session, reply: planner.Reply, thread: str) -> planner.Reply:
    """F49 D1: the reply's merges, applied on main now (the planner job left it there): each
    one applied is stored as such, so the owner is never asked; one the runner can't apply
    waits for the owner's Approve, and the reply says why."""
    from runner.requests import auto_merge  # runner.requests imports this module

    if s.db is None or s.project_id is None or s.git.current_branch() != s.git.main:
        return reply
    proposals, why = [], []
    for proposal in reply.proposals:
        if proposal.get("kind") == planner.MERGE:
            try:
                refused = auto_merge(
                    s.repo, s.db, s.project_id, session.now(), proposal, thread, s.last_agent
                )
            except Exception as exc:  # a merge never stops the run: the owner can approve it
                refused = f"{type(exc).__name__}: {exc}"
            if refused is None:
                proposal = {**proposal, planner.APPLIED: True}
            else:
                what = str(proposal.get("title") or proposal.get("id") or "a merge")
                why.append((f"The runner didn't apply {what}", refused))
        proposals.append(proposal)
    if why and reply.points:  # F41 D2: the text folds under the points, so this is one too
        said = tuple(
            {
                "n": len(reply.points) + i,
                "title": title,
                "answer": f"{refused}.",
                "action": "It waits for your Approve.",
            }
            for i, (title, refused) in enumerate(why, 1)
        )
        return replace(reply, points=reply.points + said, proposals=tuple(proposals))
    lines = [f"{title}: {refused}. It waits for your Approve." for title, refused in why]
    text = "\n\n".join([reply.text.rstrip(), *lines]) if why else reply.text
    return replace(reply, text=text, proposals=tuple(proposals))


def waiting_sheet(
    conn: sqlite3.Connection, project_id: int, thread: str, at: datetime
) -> dict[str, str] | None:
    """The sign-off sheet of the thread's card while it waits for sign-off (F65 D4), else None.
    Which cards wait is the dashboard's own rule, its field's ripe ones."""
    from factory_dashboard.line import _project_field  # it imports runner.loop, which imports this

    (name,) = conn.execute("SELECT name FROM projects WHERE id = ?", (project_id,)).fetchone()
    tickets = conn.execute(
        "SELECT ticket, state FROM tickets WHERE project_id = ?", (project_id,)
    ).fetchall()
    states = {str(r["ticket"]): str(r["state"]) for r in tickets}
    for card in _project_field(conn, name, states, at)["ripe"]:
        if short_key(card["key"]) == thread:
            (sheet,) = conn.execute(
                "SELECT signoff FROM milestones WHERE project_id = ? AND key = ?",
                (project_id, card["key"]),
            ).fetchone()
            found: dict[str, str] = json.loads(sheet)
            return found
    return None


MERGED_LATELY = 20  # the merged tickets whose durations give the planner its median (F21 D1)


def ticket_minutes(conn: sqlite3.Connection, project_id: int) -> list[float]:
    """The minutes of work each of the project's last 20 merged tickets took, the latest
    first: its finished jobs added up (attempts, directions, escalations). A read."""
    rows = conn.execute(
        "SELECT j.ticket_id, j.started, j.ended FROM jobs j"
        " JOIN tickets t ON t.id = j.ticket_id"
        " WHERE t.project_id = ? AND t.state = 'done'"
        " AND j.started IS NOT NULL AND j.ended IS NOT NULL"
        " ORDER BY j.ended DESC, j.id DESC",
        (project_id,),
    ).fetchall()
    minutes: dict[int, float] = {}
    for row in rows:
        ticket = row["ticket_id"]
        if ticket not in minutes and len(minutes) == MERGED_LATELY:
            continue
        took = (_at(row["ended"]) - _at(row["started"])).total_seconds() / 60
        minutes[ticket] = minutes.get(ticket, 0.0) + took
    return list(minutes.values())


def scores_played(
    conn: sqlite3.Connection, project_id: int, developer: str, now: datetime
) -> planner.Scores:
    """The project's jobs of the last 60 days that test its difficulty scores (F351 D2): the
    local ``developer``'s first attempts (counted as the ratings count one, ADR 14 item 10)
    and the lead-ticket jobs. A ticket with no difficulty has no band. A read."""
    rows = conn.execute(
        "SELECT j.ticket_id, j.role, j.agent, j.started, j.outcome, j.cost_usd, t.difficulty"  # noqa: S608
        " FROM jobs j JOIN tickets t ON t.id = j.ticket_id"
        " WHERE t.project_id = ? AND t.difficulty IS NOT NULL AND j.started IS NOT NULL"
        " AND (j.role = 'lead-ticket' AND j.outcome NOT IN ('running', 'refused')"
        f" OR j.role = 'developer' AND j.agent = ? AND j.attempt = 1 AND {rating_store.COUNTED})"
        " ORDER BY j.started, j.id",
        (project_id, developer),
    ).fetchall()
    since = now - timedelta(days=planner.SCORED_DAYS)
    firsts: list[tuple[int, bool]] = []
    lead: list[tuple[int, int, str, float | None]] = []
    for row in rows:
        if _at(row["started"]) < since:
            continue
        if row["role"] == "lead-ticket":
            name = display_name(row["agent"]) or row["agent"]
            lead.append((row["ticket_id"], row["difficulty"], name, row["cost_usd"]))
        else:
            firsts.append((row["difficulty"], row["outcome"] == "passed"))
    name = display_name(developer) or developer
    return planner.Scores(name[:1].upper() + name[1:], firsts, lead)


def _all_cards(repo: Path) -> list[tuple[str, str]]:
    """Every milestone doc's card as (short key, state), as `sync_cards` reads them, in the
    queue's order (ADR 45): the list's, then what it doesn't name by card number."""
    from runner.milestone import card  # runner.milestone imports this module

    found = []
    for path in sorted((repo / ".softfield" / "cards").glob("*.md")):
        try:
            key = milestone_key(path.stem)
            text = path.read_text(encoding="utf-8")
        except (TaskError, OSError, UnicodeDecodeError):
            continue
        if key != BUGS:
            found.append((short_key(key), card(key, text).state, milestone_order(key)))
    places = {key: n for n, key in enumerate(order.read_order(repo) or [])}
    found.sort(key=lambda c: (places.get(c[0], len(places)), c[2]))
    return [(key, state) for key, state, _ in found]


def work_stands(
    cfg: Config,
    state: State,
    minutes: Sequence[float],
    behind: Mapping[str, str] | None = None,
    scores: planner.Scores | None = None,
) -> str:
    """Where the work stands, for a planner job's prompt (F21 D1), from `dry_run_plan`'s
    inputs: the job in flight, the ready tickets in run order with what each waits for
    (``behind`` its queued direction or escalation), every card, ``minutes``
    (`ticket_minutes`) and ``scores`` (`scores_played`). It reads .softfield/tasks/ and
    .softfield/cards/ and writes nothing."""
    from runner.loop import _dispatch_tickets  # runner.loop imports this module

    tasks = cfg.repo / ".softfield" / "tasks"
    ready = load_dir(tasks / "ready", cfg.default_max_diff)
    done = task_ids(tasks / "done")
    paused = blocked_ids(ready, stopped_ids(tasks))
    by_id = {t.id: t for t in ready}
    listed = [
        planner.ReadyTicket(
            ticket.id,
            by_id[ticket.id].milestone,
            "lead" if ticket.lead else "developer",
            # a dependency in the block's words: "waits for <id>"
            ticket.waits and ticket.waits.replace("waiting on ", "waits for ", 1),
            ticket.early_for,
        )
        for ticket in _dispatch_tickets(
            cfg.repo, ready, done, paused, state.parked, session.now(), behind, state.regate.keys()
        )
    ]
    return planner.where_it_stands(state.in_flight, listed, _all_cards(cfg.repo), minutes, scores)


def _name_card(s: Session, thread: str, title: str) -> None:
    """F31 D7: the lead's ``title`` for a card still an idea on main: its doc's heading alone,
    rewritten in a commit of its own, and its board row's title; the file and the key stay.
    On any other card, nothing. A title that would set the card (its state, what it
    waits for) is ignored, with a note. The heading is the only line of main a planner's reply
    changes."""
    from runner.milestone import card, milestone_after, milestone_doc  # it imports this module

    if thread == planner.GENERAL or s.git.current_branch() != s.git.main:
        return
    path = milestone_file(s.repo, "cards", full_key(s.repo, thread))
    if not path.is_file():
        return
    before = path.read_text(encoding="utf-8")
    was = card(path.stem, before)
    if was.state != planner.IDEA:
        return
    doc = planner.named_card(before, title)
    if doc is None or doc == before:
        return
    name = planner.thread_name(thread)
    same = card(path.stem, doc) == was and milestone_after(doc) == milestone_after(before)
    if not same or milestone_doc(doc).get("title") != title:
        s.report.notes.append(f"The lead's title {title!r} can't be {name}'s heading: ignored.")
        return
    rel = _rel(s, path)
    path.write_text(doc, encoding="utf-8")
    try:
        s.git.run("add", "--", rel)
        message = with_trailers(f"{name} named", by=s.last_agent, agent=CLAUDE_HEADLESS_AGENT)
        s.git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError as exc:  # a name never stops the run: the card keeps its heading
        s.git.run("reset", "-q", "--", rel, check=False)
        path.write_text(before, encoding="utf-8")
        s.report.notes.append(f"The lead's title for {name} wasn't committed: {exc}.")
        return
    if s.project_id is not None:
        _record(s, metrics.upsert_milestone, s.project_id, path.stem, title=title)


def build_hold(repo: Path, thread: str, reply: planner.Reply) -> str | None:
    """Why the plan a reply to a "Plant and build" message drafts waits for the owner (ADR 57
    item 2), checked in F321 D3's order; None when the runner may approve it on its own."""
    if reply.note is not None:
        return f"its points weren't read ({reply.note})"
    kinds = {str(p.get("kind")): p for p in reversed(reply.proposals)}
    if (merge := kinds.get(planner.MERGE)) is not None:
        return f"it repeats another card: {planner.merge_words(merge)}"
    if (adr := kinds.get("adr")) is not None:
        number = planner.named_adrs(str(adr.get("path") or ""))
        drafted = f"ADR {min(number)}" if number else f"an ADR ({adr.get('title')})"
        return f"it drafts {drafted}, which only you accept"
    asked = [str(p["n"]) for p in reply.points if p.get("outcome") == "question"]
    if asked:
        return f"it asks you a question (point {', '.join(asked)})"
    if not planner.plan_changes(repo, thread):
        return f"nothing is on {planner.plan_branch(thread)}"
    return None


JOINED = "joined"  # in ``State.queued``: the rows a planner job answers with its own


@dataclass(frozen=True)
class _Said:
    """One of the owner's waiting messages: its row, and what its request holds."""

    row: dispatch.Queued
    text: str
    comments: Mapping[int, str]
    build: bool
    lane: bool


def _said(s: Session, row: dispatch.Queued) -> tuple[str, _Said]:
    """An owner's row's thread and message; PlannerError when it can't be read."""
    thread, request_id = planner.request_of(row.subject)
    request = _record(s, metrics.find_request, request_id)
    value = request["value"] if request else None
    text, comments = planner.message(value)
    card = thread != planner.GENERAL
    build, lane = card and planner.builds(value), card and planner.lanes(value)
    return thread, _Said(row, text, comments, build, lane)


def _waiting(s: Session, own: _Said, thread: str) -> list[_Said]:
    """The messages ``own``'s job answers (F267 D2), in the order sent: its own, and every other
    owner's message waiting on the thread, not started and not held for a Claude limit. A job
    that resumes its session takes only the rows it first joined: the session never saw a later
    one, which waits for the next job."""
    if s.project_id is None:
        return [own]
    earlier = s.state.interrupted.get(job_key(PLANNER, own.row.subject))
    resumes = bool(earlier and earlier.get("session_id"))
    before = set(s.state.queued.get(row_key(own.row), {}).get(JOINED, ()))
    at = session.now()
    found: list[_Said] = []
    for other in _record(s, metrics.open_jobs, s.project_id) or []:
        if other["id"] == own.row.id:
            found.append(own)
            continue
        if other["kind"] != PLANNER or planner.look_of(other["subject"] or "") is not None:
            continue
        if other["id"] not in before:
            held = other["not_before"] is not None and _at(other["not_before"]) > at
            if resumes or held or other["started_job"] is not None:
                continue
        try:
            theirs, said = _said(s, dispatch.Queued.from_row(other))
        except planner.PlannerError:
            continue  # its own job says why it can't run
        if theirs == thread:
            found.append(said)
    return found if own in found else [own]


def run_planner(s: Session, row: dispatch.Queued) -> None:
    """Answer the owner's messages waiting on one thread (ADR 20 items 1–4, f6 D1–D3, F267 D2):
    a planner job in a fresh Claude session holding the thread's history (F177 D2), its reply's
    points and proposals recorded, and a Needs-you item until the owner answers. The rows it
    answers with its own are done with it; the caller finishes its own. A card's job drafts on
    its plan branch, which the runner commits (f6 D4). It may use the owner's 25% of the 5-hour
    window; at a limit its row parks and the messages wait. A message whose request or project
    is gone is done."""
    if s.project_id is None:
        return
    try:
        if (looked := planner.look_of(row.subject)) is not None:  # the runner's (ADR 29)
            thread, message_id = looked
            runners = _record(s, metrics.find_planner_message, message_id)
            if runners is None or runners["author"] != planner.RUNNER:
                raise planner.PlannerError(f"the runner's message {message_id} is gone")
            own = _Said(row, str(runners["text"]), {}, build=False, lane=False)
        else:
            thread, own = _said(s, row)
    except planner.PlannerError as exc:
        s.report.notes.append(f"The planner's {row.subject} can't run: {exc}.")
        return
    if (hold := claude_hold(s, session.now())) is not None:
        _park_support(s, PLANNER, row.subject, hold)
        return
    at = session.now().isoformat()
    found = _record(s, metrics.planner_thread, s.project_id, thread, at)
    if found is None:
        return
    branch = planner.plan_branch(thread)
    threads = _record(s, metrics.thread_cards, s.project_id) or []
    # F177 D2: every reply starts a fresh session holding the thread's history, never resumes
    said = list(_record(s, metrics.planner_messages, found["id"]) or [])
    # up to the lead's last reply: the owner's or the runner's after it are this message
    # or queued ones
    while said and said[-1]["author"] != "lead":
        said.pop()
    earlier = planner.history(said)
    # F49 D4: the threads of the cards merged into this one; every reply reads them, as it
    # reads its own, since no session remembers them (F177 review)
    merged = _record(s, metrics.unread_merges, found["id"]) or []
    for card in merged:
        gone = _record(s, metrics.find_thread, s.project_id, card)
        if gone is not None:
            said = list(_record(s, metrics.planner_messages, gone["id"]) or [])
            earlier += planner.history(said, merged=card)
    try:  # on main, before the plan branch: the runner's order, not a draft's
        ready = load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff)
        minutes = _record(s, ticket_minutes, s.project_id) or []
        developer = session.local_agent(s.cfg)
        scores = _record(s, scores_played, s.project_id, developer, session.now())
        stands = work_stands(s.cfg, s.state, minutes, waiting_rows(s, ready), scores)
    except Exception as exc:  # the block never costs the owner their answer
        s.report.notes.append(
            f"The planner's {row.subject} ran without where the work stands: {exc}."
        )
        stands = ""
    messages = [own] if looked is not None else _waiting(s, own, thread)
    joined = [m.row for m in messages if m is not own]
    if joined:  # kept for a job stopped mid-way, which resumes with these alone
        entry = s.state.queued.setdefault(row_key(row), {})
        entry[JOINED] = [other.id for other in joined]
        save_state(s.state, s.state_path)
    # "Plant and build" (ADR 57) and the fast lane (ADR 62): a plant's first message asks them
    build = any(m.build for m in messages)
    lane = any(m.lane for m in messages)
    sheet = _record(s, waiting_sheet, s.project_id, thread, session.now())
    job = JobSpec(
        role=PLANNER,
        prompt=planner.prompt(
            thread,
            messages[0].text,
            messages[0].comments,
            threads,
            earlier,
            stands,
            blocked=looked is not None,
            build=build,
            later=[(m.text, m.comments) for m in messages[1:]],
            sheet=sheet,
            drops=_record(s, memory.drops, s.cfg.project_name) or [],
        ),
        timeout=s.cfg.claude_timeout,
        # A card's drafts, on its plan branch only; the general thread only talks (f6 D4)
        edit=planner.drafts(thread) if branch else (),
        commands=(
            *GIT_READ_COMMANDS,
            look.COMMAND,  # ADR 28: the database and the dashboard's pages, read-only
            *((CHECK_TICKETS, f"git checkout {branch}") if branch else ()),
        ),
        resume=None,
        title=f"planning: {row.reason}",
        web=True,  # ADR 33
    )
    milestone = "" if thread == planner.GENERAL else full_key(s.repo, thread)
    new = branch is not None and _plan_branch(s, branch)
    pages: dict[str, str] = {}
    try:
        result = session.call_claude(s, job, milestone, row.subject, park=True)
    except Parked:
        return
    finally:
        if branch is not None:
            pages = _commit_drafts(s, thread, branch, row.subject, new)
    if result.ok:
        reply = planner.parse_reply(
            result.text, planner.cards(s.repo)
        )  # main's: merges apply there
        reply = planner.with_mockups(reply, pages)
    else:  # its message is the owner's to send again
        failed = f"the lead's job failed ({result.text.strip()[:200]}): send the message again"
        reply = planner.Reply("", note=failed)
    if reply.note is not None:
        s.report.notes.append(f"The planner's reply on {row.subject}: {reply.note}.")
    reply = _auto_merge(s, reply, thread)
    if reply.ignored is not None:
        s.report.notes.append(f"The planner's reply on {row.subject}: {reply.ignored}.")
    if reply.title is not None:  # after the merges: a card merged away has no heading left
        _name_card(s, thread, reply.title)
    if result.session_id:
        _record(s, metrics.set_thread_session, found["id"], result.session_id)
    _record(
        s,
        metrics.add_planner_message,
        found["id"],
        "lead",
        session.now().isoformat(),
        planner.stored_text(reply),
        points=None if reply.note else reply.points,
        proposals=None if reply.note and not reply.proposals else reply.proposals,
        job_id=s.last_job_id,
    )
    for other in joined:  # answered, or told to send again: done as its own row is (F267 D2)
        finish_row(s, other)
    name = planner.thread_name(thread)
    held = build_hold(s.repo, thread, reply) if build and result.ok else None
    if build and result.ok and held is None:  # ADR 57 item 1: the runner approves, nothing asked
        _record(
            s,
            metrics.add_request,
            s.project_id,
            planner.APPROVE_PLAN,
            thread,
            planner.BUILD_FIRST if lane else planner.BUILD,  # ADR 62 item 1, F380 D4
            session.now().isoformat(),
        )
        return  # the approval's own notification tells the owner (ADR 57 item 4)
    if looked is not None:
        item = (
            f"The lead looked at a ticket blocked on {name}: your answers are wanted."
            if result.ok
            else f"The lead couldn't look at the ticket blocked on {name}: it waits on your desk."
        )
    else:
        item = (
            f"The lead answered your message on {name}: your answers are wanted."
            if result.ok
            else f"The lead couldn't answer your message on {name}: send it again."
        )
    if held is not None:
        item += f"{planner.HELD}{held}"
    if lane and result.ok:  # ADR 62 items 3 and 4: plain Approve still puts it last
        item += ("." if held is not None else "") + planner.LANE_NOTE
    _record(
        s,
        metrics.upsert_owner_item,
        s.project_id,
        planner.PLANNING,
        thread,
        text=item,
        created=session.now().isoformat(),
    )
    # each reply is news, said as what happened
    session._notify(s, *notify.planner_message(thread, looked=looked is not None, ok=result.ok))


# ADR 48 item 4 and ADR 65 (`npm` and `npx`), exactly: it may edit anything in the new project's
# folder and run these. Never `docker` (ADR 46 item 7), never `softfield accept` or `create`: the
# owner's yes does those.
SETUP_COMMANDS = (
    "uv",
    "git status",
    "git diff",
    "git log",
    "git add",
    "git commit",
    "softfield check-all",
    "softfield doctor",
    "ss -ltn",
    "npm",
    "npx",
)
ADR_00 = ".softfield/adr/00-initial.md"


def setting_up(s: Session) -> bool:
    """Whether the session's project was started from the Projects page and is still being set
    up (ADR 48): the runner gives it nothing but its ``setup`` jobs until it passes."""
    found = _record(s, metrics.project_state, s.cfg.project_name)
    return found is not None and found[1] == metrics.SETTING_UP


def _setup_said(s: Session, subject: str) -> tuple[str, str, dict[int, str], bool]:
    """A setup row's thread, and what was said on it this round: nothing for the first round
    (``m1``), the owner's message (``m1#41``) or the runner's (``m1#m12``, True)."""
    if "#" not in subject:
        return planner.thread_key(subject), "", {}, False
    if (looked := planner.look_of(subject)) is not None:
        thread, message_id = looked
        runners = _record(s, metrics.find_planner_message, message_id)
        if runners is None or runners["author"] != planner.RUNNER:
            raise planner.PlannerError(f"the runner's message {message_id} is gone")
        return thread, str(runners["text"]), {}, True
    thread, request_id = planner.request_of(subject)
    request = _record(s, metrics.find_request, request_id)
    text, comments = planner.message(request["value"] if request else None)
    return thread, text, comments, False


def _with_adr_00(s: Session, reply: planner.Reply) -> planner.Reply:
    """The setup's reply with ADR 00 as an ``adr`` proposal, which its Approve needs (F122 D4):
    one the lead wrote on main without listing it is listed by the runner."""
    if reply.note is not None or not (s.repo / ADR_00).is_file():
        return reply
    if any(p.get("kind") == "adr" and p.get("path") == ADR_00 for p in reply.proposals):
        return reply
    listed = {
        "id": "adr-00",
        "kind": "adr",
        "title": "ADR 00: Initial decisions",
        "path": ADR_00,
        "key_points": [
            {
                "n": 1,
                "title": "Listed by the runner",
                "text": "The lead wrote ADR 00 without listing it: read it before you approve.",
            }
        ],
    }
    return replace(reply, proposals=(*reply.proposals, listed))


def run_setup(s: Session, row: dispatch.Queued) -> None:
    """Set a project started from the Projects page up (F122 D3, ADR 48 items 4 and 5): the
    lead, headless, in its folder on main, with ``prompts.SETUP`` (bootstrap.md and the form)
    and ADR 48's tools, on the planner's agents and under its reserve. It commits its own work.
    Its reply is the lead's message on its first card's thread, as a planner's is, with ADR 00
    as an ``adr`` proposal; a later round (the owner's message, the runner's) resumes its
    session. A message whose request is gone is done."""
    if s.project_id is None:
        return
    if not setting_up(s):  # its tools never reach a project already in the factory
        s.report.notes.append(f"The setup's {row.subject}: the project isn't being set up.")
        return
    try:
        thread, said, comments, runners = _setup_said(s, row.subject)
    except planner.PlannerError as exc:
        s.report.notes.append(f"The setup's {row.subject} can't run: {exc}.")
        return
    if (hold := claude_hold(s, session.now())) is not None:
        _park_support(s, SETUP, row.subject, hold)
        return
    found = _record(s, metrics.planner_thread, s.project_id, thread, session.now().isoformat())
    if found is None:
        return
    form = project_setup.form(s.repo, s.cfg.project_name)
    job = JobSpec(
        role=SETUP,
        prompt=prompts.setup_prompt(
            config.HOME,
            form.name,
            form.idea,
            form.built_with,
            form.app,
            said,
            comments,
            runner=runners,
        ),
        timeout=s.cfg.claude_timeout,
        edit=(ANY,),
        commands=SETUP_COMMANDS,
        resume=found["session_id"] or None,
        title=f"setting up: {row.reason}",
    )
    try:
        result = session.call_claude(
            s,
            job,
            full_key(s.repo, thread),
            row.subject,
            park=True,
            routed=first_agent(s, PLANNER),  # Opus, as the planner's jobs (ADR 48 item 4)
        )
    except Parked:
        return
    _left_on_main(s, row.subject)
    if result.ok:
        reply = _with_adr_00(s, planner.parse_reply(result.text, planner.cards(s.repo)))
    else:  # the owner's words, or the form, are there to try again
        failed = f"the lead's setup failed ({result.text.strip()[:200]}): send a message to retry"
        reply = planner.Reply("", note=failed)
    if reply.note is not None:
        s.report.notes.append(f"The setup's reply on {row.subject}: {reply.note}.")
    if result.session_id:
        _record(s, metrics.set_thread_session, found["id"], result.session_id)
    _record(
        s,
        metrics.add_planner_message,
        found["id"],
        "lead",
        session.now().isoformat(),
        planner.stored_text(reply),
        points=None if reply.note else reply.points,
        proposals=None if reply.note and not reply.proposals else reply.proposals,
        job_id=s.last_job_id,
    )
    name = s.cfg.project_name
    item = (
        f"The lead set {name} up: ADR 00 waits for your yes on its first card."
        if result.ok
        else f"The lead couldn't set {name} up: write on its first card to try again."
    )
    _record(
        s,
        metrics.upsert_owner_item,
        s.project_id,
        planner.PLANNING,
        thread,
        text=item,
        created=session.now().isoformat(),
    )
    session._notify(s, *notify.planner_message(thread, looked=False, ok=result.ok))


# --- the weekly report (F59 D5, D6) ----------------------------------------------------------

REPORTS = reports.REPORTS.as_posix()  # the page reads them where the job writes them
REPORT_ITEM = "report"  # the owner item of a new report; subject: its week's Monday (D14)
SEVEN_DAY = "seven_day"  # Claude's seven-day window, as its readings name it


def factorys_own(repo: Path) -> bool:
    """Whether ``repo`` is the factory's own project (F164 D2): it holds runner/loop.py and
    factory_dashboard/app.py."""
    return (repo / "runner" / "loop.py").is_file() and (repo / "factory_dashboard/app.py").is_file()


def report_path(monday: date) -> str:
    """The week of ``monday``'s written report, from the repo's root (D5)."""
    return f"{REPORTS}/{monday.isoformat()}.md"


def _report_queued(conn: sqlite3.Connection, project_id: int, subject: str) -> bool:
    """Whether a report job was ever queued for the week ``subject``, done or not."""
    found = conn.execute(
        "SELECT 1 FROM work_queue WHERE project_id = ? AND kind = ? AND subject = ? LIMIT 1",
        (project_id, REPORT, subject),
    ).fetchone()
    return found is not None


def report_due(s: Session) -> date | None:
    """The Monday of the week whose report is due (F59 D6), or None. Only the factory's own
    project writes one, once Claude's seven-day window has come back since this week's Monday
    began (its latest reading's window started after it), for the week before: never when
    that week has its file, or had a report job queued, so it runs once a week, restarts
    included, and a failed one isn't run again."""
    if s.db is None or s.project_id is None or not factorys_own(s.repo):
        return None
    at = session.now()
    monday = reports.monday_of(at)
    reading = (_record(s, metrics.latest_readings, f"{CLAUDE}-") or {}).get(SEVEN_DAY)
    if reading is None or not reading["resets_at"]:
        return None
    began = _at(reading["resets_at"]) - allowance.WEEK
    if not datetime(monday.year, monday.month, monday.day).astimezone() <= began <= at:
        return None
    week = monday - timedelta(days=7)
    if (s.repo / report_path(week)).is_file():
        return None
    if _record(s, _report_queued, s.project_id, week.isoformat()) is not False:
        return None  # queued before, or the database can't say: never twice
    return week


def report_scopes(
    conn: sqlite3.Connection, project: str, monday: date
) -> list[tuple[str, reports.Week]]:
    """The week's numbers for the whole factory, then for each project with jobs that week,
    in the owner's order (F59 D3, D5)."""
    projects = [p.name for p in metrics.projects_in_order(conn)] or [project]
    scopes = [(reports.WHOLE_FACTORY, reports.week(conn, projects, monday))]
    for name in projects:
        numbers = reports.week(conn, [name], monday)
        if numbers.jobs:
            scopes.append((name, numbers))
    return scopes


def run_report(s: Session, row: dispatch.Queued) -> None:
    """Write the week's report (F59 D5, D6): the lead, headless on main, with ``prompts.REPORT``
    and the week's numbers, may write only the reports' folder and read the database. It runs
    on the agent ``[roles] report`` names, else the first ``[roles] review`` names, under
    Claude's reserve as a planner job does: at a limit its row parks. The runner commits its
    file on main; anything else it changed is dropped, and one that wrote nothing is a failed
    job. A row whose week has its file already is done."""
    if s.project_id is None or s.db is None:
        return
    try:
        monday = date.fromisoformat(row.subject)
    except ValueError:
        s.report.notes.append(f"The report {row.subject!r} can't run: not a Monday's date.")
        return
    path = report_path(monday)
    if (s.repo / path).is_file():
        return
    if s.git.current_branch() != s.git.main:  # its file is committed on main only
        s.report.notes.append(
            f"The report of {row.subject} can't run: the repo isn't on {s.git.main}."
        )
        return
    if (hold := claude_hold(s, session.now())) is not None:
        _park_support(s, REPORT, row.subject, hold)
        return
    try:
        scopes = report_scopes(s.db, s.cfg.project_name, monday)
        files = memory.scoped_files(s.db, config.HOME)
    except Exception as exc:  # the numbers are the report's ground: none, no report
        s.report.notes.append(f"The report of {row.subject} can't run: its numbers failed: {exc}.")
        return
    job = JobSpec(
        role=REPORT,
        prompt=prompts.report_prompt(
            monday, path, scopes, files, _record(s, memory.drops, None, 40) or []
        ),
        timeout=s.cfg.claude_timeout,
        edit=(f"{REPORTS}/*",),
        commands=(*GIT_READ_COMMANDS, look.COMMAND),
        title=f"report: {row.reason}",
    )
    agent = first_agent(s, REPORT if s.cfg.roles.get(REPORT) else REVIEW)
    try:
        result = session.call_claude(s, job, "", row.subject, park=True, routed=agent)
    except Parked:
        return
    _commit_report(s, monday, path, ok=result.ok)


def _commit_report(s: Session, monday: date, path: str, *, ok: bool) -> None:
    """After a report job, on main: its file committed alone and the owner told, what it left
    anywhere else dropped. With no file, or a job that failed, nothing is committed and the
    job is failed."""
    if s.git.current_branch() != s.git.main:
        s.report.notes.append(f"The report of {monday} left {s.git.main}: nothing committed.")
        return
    status = s.git.run("status", "--porcelain", "--untracked-files=all").splitlines()
    stray = [(line[:2], line[3:]) for line in status if line[3:] != path or not ok]
    for code, rel in stray:
        if code == "??":
            (s.repo / rel).unlink(missing_ok=True)
        else:
            s.git.run("checkout", "-q", "HEAD", "--", rel)
    if ok and stray:
        dropped = ", ".join(rel for _, rel in stray)
        s.report.notes.append(f"The report of {monday} changed {dropped}, outside its file.")
    if not ok:
        s.report.notes.append(f"The report of {monday}: the lead's job failed, nothing committed.")
        return
    if (s.repo / path).is_file():
        week = f"the week of {monday.day} {monday:%b}"
        if claude_commit(s, f"Report for {week}"):
            _report_is_in(s, monday, week)
        return
    if s.last_job_id is not None:
        at = session.now().isoformat()
        note = "wrote no report"
        _record(s, metrics.finish_job, s.last_job_id, ended=at, outcome="failed", note=note)
    s.report.notes.append(f"The report of {monday}: the lead's job wrote no report.")


def _report_is_in(s: Session, monday: date, week: str) -> None:
    """A report just committed goes on the owner's desk and to their phone (F59 D14), until a
    ``read_report`` request says they opened it."""
    if s.project_id is None:
        return
    subject = monday.isoformat()
    _record(
        s,
        metrics.upsert_owner_item,
        s.project_id,
        REPORT_ITEM,
        subject,
        text=f"{notify.REPORT}: {week}",
        created=session.now().isoformat(),
    )
    session._notify(s, *notify.item_message(REPORT_ITEM, subject))


def _left_on_main(s: Session, subject: str) -> None:
    """After a setup job: back on main, and what it left uncommitted committed as its own, so
    the folder stays a clean main the next pick and the owner's approval can work on."""
    try:
        if s.git.current_branch() != s.git.main:
            s.report.notes.append(f"The setup's {subject} left {s.git.main}: back on it.")
            s.git.checkout(s.git.main)
        if not s.git.is_clean():
            claude_commit(s, "setup: what the lead left uncommitted")
            s.report.notes.append(f"The setup's {subject} left work uncommitted: committed.")
    except GitError as exc:
        s.report.notes.append(f"The setup's {subject} left its folder unsettled: {exc}.")
