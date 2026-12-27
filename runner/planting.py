"""A card made or unmade without Claude (ADR 20 item 8, f6 D5): a plant, a clean-up gathered on
its card (F398), the set-up steps a project missed (F336), a seed dropped (f6-17) and a merged
card split off again (F311).

``runner.requests`` reads the owner's request and applies one of these; ``runner.runs`` plants
the missed steps as a session opens.
"""

import json
import re
import sqlite3
import textwrap
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any, NamedTuple

from runner import card_docs, metrics, planner, session, setup
from runner.approvals import _drafts, _undo
from runner.board import _commit_file
from runner.gitops import Git, GitError, with_trailers
from runner.session import _has_branch
from runner.tasks import full_key, milestone_file
from runner.threads import (
    FILES,
    QUEUED_FOR_THE_LEAD,
    Copies,
    _plan_message,
    _tell_the_lead,
    files_kept,
    remove_files,
    write_files,
)

# a plant's result when it asked for the lane with neither ask nor build (ADR 62 item 4)
LANE_LEFT_OUT = "the fast lane left out: it is for Ask the lead or Build"
_PROPOSAL_ID_RE = re.compile(r"[\w.-]{1,64}")


# --- planting: a seed card without Claude (ADR 20 item 8, f6 D5) -----------------------------


def _seed(conn: sqlite3.Connection, project_id: int, subject: str) -> tuple[str, str]:
    """An approved seed of a thread's: its title and its key points as thoughts."""
    thread, wanted = planner.proposal_of(subject)
    name = planner.thread_name(thread)
    proposal = (
        metrics.find_proposal(conn, project_id, thread, wanted)
        if _PROPOSAL_ID_RE.fullmatch(wanted)
        else None
    )
    if proposal is None:
        raise planner.PlannerError(f"{name} has no proposal {wanted}")
    kind = str(proposal.get("kind"))
    if kind != planner.SEED:
        article = "an" if kind[:1] in "aeiou" else "a"
        raise planner.PlannerError(f"proposal {wanted} is {article} {kind}, not a seed")
    return planner.seed_words(proposal)


class _Planted(NamedTuple):
    """A planted card: its short key, its doc's path in the repo, and whether it was there."""

    key: str
    rel: str
    already: bool = False


# Writes a plant's files to the folder of the card whose key it is given, and returns what the
# card's Notes say of them (F268 D5); empty for a plant with none
type _Attach = Callable[[str], str]


def _no_files(key: str) -> str:
    return ""


def _and_files(words: str, noted: str) -> str:
    return "\n\n".join(filter(None, [words, noted]))


def _plant_card(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    title: str,
    thoughts: str,
    note: str,
    origin: planner.Origin | None = None,
    attach: _Attach = _no_files,
) -> _Planted:
    """An idea's seed card written, committed alone and put on the board: the owner's plant
    (`_plant`) and the runner's own (`plant_missed_steps`). Nothing is left if git refuses."""
    # A taken slug is no refusal (F48 D1): the same words again are planted already, and a
    # note that only starts like a card takes the slug's first free -2, -3, …
    slug = name = planner.slug(title)
    n = 1
    while (taken := planner.card_named(repo, name)) is not None:
        there = repo / ".softfield" / "cards" / f"{taken}.md"
        if planner.holds(there.read_text(encoding="utf-8"), title, thoughts):
            rel = there.relative_to(repo).as_posix()
            return _Planted(taken.partition("-")[0], rel, already=True)
        n += 1
        name = f"{slug}-{n}"
    key = planner.next_key(repo, metrics.thread_cards(conn, project_id))
    full = f"{key}-{name}"
    doc = planner.seed_card(key, title, _and_files(thoughts, attach(key)), note, origin)
    found = card_docs.card(full, doc)
    if found.state != planner.IDEA or card_docs.milestone_after(doc):
        raise planner.PlannerError(f"an idea's title can't set its card: {title!r}")
    if card_docs.milestone_doc(doc).get("title") != title:
        raise planner.PlannerError(f"an idea's title can't set its card: {title!r}")
    path = repo / ".softfield" / "cards" / f"{full}.md"
    rel = path.relative_to(repo).as_posix()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(doc, encoding="utf-8")
    git = Git(repo)
    try:
        git.run("add", "--", rel)
        message = with_trailers(f"{key.upper()} planted", agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        path.unlink(missing_ok=True)
        raise
    metrics.upsert_milestone(conn, project_id, full, title=title, state=found.state)
    return _Planted(key, rel)


# Projects the runner offers no missed step to (F336 D3); one being set up meets them in its setup
_NOT_OFFERED = (metrics.FORGOTTEN, metrics.ARCHIVED, metrics.SETTING_UP)
_MISSED_NOTE = "Planted by the runner: set-up steps this project missed."


def plant_missed_steps(
    repo: Path, db: Path, conn: sqlite3.Connection, name: str, now: datetime
) -> str | None:
    """One card for the set-up steps the project ``name`` lacks and was never offered (F336
    D3), the lead asked to plan it, then each step recorded as offered: a removed or done card
    is never planted again. What it did, in words; None with nothing to offer. Raises, nothing
    recorded, when it can't plant: a later session tries again, and finds a card it had
    planted."""
    project_id = metrics.find_project(conn, name)
    state = metrics.project_state(conn, name)
    if project_id is None or state is None or state[1] in _NOT_OFFERED:
        return None
    steps = setup.missed_steps(repo, conn, name)
    if not steps:
        return None
    git = Git(repo)
    if git.current_branch() != git.main or not git.is_clean():
        raise session.RunnerError(f"the repo isn't on a clean {git.main}")
    title, notes = setup.missed_words(repo, steps)
    planted = _plant_card(repo, conn, project_id, title, notes, _MISSED_NOTE)
    at = now.isoformat()
    setup.plan_first_card(name, planted.key, db, at)
    for step in steps:
        metrics.once(conn, setup.offer_name(name, step), at)
    return f"planted {planted.rel}: set-up steps this project missed"


def _gather(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    line: str,
    note: str,
    origin: planner.Origin,
    attach: _Attach,
) -> tuple[_Planted, bool]:
    """A ``Simpler:`` line added to the project's open clean-up card, committed alone, or
    planted on a new one (F398 D1, D2): the card, and whether this line filled it. Open: still
    an idea, with room, and no planner thread. A line any clean-up card holds is there
    already."""
    threads = set(metrics.thread_cards(conn, project_id))
    found: tuple[str, Path, str] | None = None
    for path in planner.clean_up_cards(repo):
        key = path.stem.partition("-")[0]
        doc = path.read_text(encoding="utf-8")
        if planner.holds(doc, "", line):
            return _Planted(key, path.relative_to(repo).as_posix(), already=True), False
        if (
            found is None
            and key not in threads
            and card_docs.card(path.stem, doc).state == planner.IDEA
            and planner.gathered(doc) < planner.GATHER
        ):
            found = (key, path, doc)
    if found is None:
        bullet = planner.clean_up_bullet(line)

        def inside(key: str) -> str:  # the bullet, as `clean_up_bullet` indents a line's own
            return textwrap.indent(attach(key), "  ")

        title = planner.CLEAN_UPS
        planted = _plant_card(repo, conn, project_id, title, bullet, note, origin, inside)
        return planted, False
    key, path, doc = found
    changed = planner.with_clean_up(doc, _and_files(line, attach(key)))
    _commit_file(Git(repo), path, changed, f"{key.upper()} gathers a clean-up")
    full = planner.gathered(changed) >= planner.GATHER
    return _Planted(key, path.relative_to(repo).as_posix()), full


def _send_planted(
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    row: sqlite3.Row,
    planted: _Planted,
    words: dict[str, object],
) -> str:
    """A planted card's first planner message, ``words``, queued as any message is; in the
    fast lane when the plant asked for it (ADR 62). The plant's result."""
    key = planted.key
    lane = planner.lanes(row["value"])
    if lane:  # ADR 62: approved first when built, Approve first's when asked
        words = {**words, planner.LANE: True}
    said = json.dumps(words)
    at = now.isoformat()
    request_id = metrics.add_request(conn, project_id, planner.PLAN_MESSAGE, key, said, at)
    asked = metrics.find_request(conn, request_id)
    if asked is None:  # just written
        raise planner.PlannerError(f"the message for {planner.thread_name(key)} is gone")
    metrics.finish_request(conn, request_id, at, _plan_message(conn, project_id, now, asked))
    if lane:  # ADR 62 item 2: starred when the owner asked, as F333's star is
        starred = metrics.planner_thread(conn, project_id, key, at)
        metrics.set_thread_starred(conn, starred["id"], str(row["created"]))
    return f"planted {planted.rel}, {QUEUED_FOR_THE_LEAD}"


def _plant(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    row: sqlite3.Row,
    copies: Copies,
) -> str:
    """Write the idea's seed card and commit it alone (f6 D5): the next free key in the
    project's series, the slug from its title, the owner's words under Notes. No Claude, so it
    goes on at a limit. The board has the card at once. The value's ``again`` (F48 D2) is the
    desk's: nothing here reads it. A ``Simpler:`` line gathers on a clean-up card instead
    (F398), whatever its ``ask`` and ``build`` say, and the line that fills it sends the card
    to the lead to plan and build. Files sent with it go to the card's folder and are listed in
    its Notes (F268 D5); they leave the database once the card is committed."""
    subject, value = row["subject"], row["value"]
    if subject:  # an approved seed is the lead's idea (F299 D2)
        title, thoughts = _seed(conn, project_id, str(subject))
        origin = planner.Origin(planner.LEAD)
    else:
        title, thoughts = planner.planting(value)
        origin = planner.plant_origin(value)
    note = f"Planted by the owner on {now.astimezone().date().isoformat()}."
    line = None if subject else planner.simpler_line(value)
    full = False
    files: list[dict[str, Any]] = []

    def attach(key: str) -> str:
        files.extend(write_files(repo, conn, row["id"], key))
        return planner.file_notes(files)

    try:
        if line is None:
            planted = _plant_card(repo, conn, project_id, title, thoughts, note, origin, attach)
        else:
            planted, full = _gather(repo, conn, project_id, line, note, origin, attach)
    except Exception:
        remove_files(repo, files)  # the database still holds them
        raise
    if planted.already:  # its doc stays as it is, but the files are kept with it
        files = write_files(repo, conn, row["id"], planted.key)
    files_kept(repo, conn, files, planted.key, copies)
    rel = planted.rel
    if planted.already:
        where = f"; its files are in {FILES}/{planted.key}/" if files else ""
        return f"planted already: {rel}{where}"
    if subject:  # a seed the lead wrote
        return f"planted {rel}"
    # one the owner sends later, or a clean-up card with room: nothing runs, so no lane (ADR 62)
    if not (full if line is not None else planner.asks(value)):
        return f"planted {rel}; {LANE_LEFT_OUT}" if planner.lanes(value) else f"planted {rel}"
    if line is not None:  # F398 D3: the line that fills the card is the owner's go
        go: dict[str, object] = {
            "text": planner.GATHERED_WORDS,
            "comments": {},
            planner.BUILD: True,
        }
        return _send_planted(conn, project_id, now, row, planted, go)
    # "Plant and ask the lead": the owner's words are also the card thread's first message, so
    # the lead answers them (the owner, 2026-10-07 and 2026-10-08). It waits at a limit.
    words: dict[str, object] = {"text": planner.plant_words(value, title, thoughts), "comments": {}}
    if planner.builds(value):  # "Plant and build": the reply's plan is approved on its own
        words[planner.BUILD] = True
    if files:  # the lead opens them as it would a message's
        words["files"] = [file["id"] for file in files]
    return _send_planted(conn, project_id, now, row, planted, words)


def _drop_seed(
    repo: Path, conn: sqlite3.Connection, project_id: int, now: datetime, subject: object
) -> str:
    """Remove an idea card the owner no longer wants (f6-17): its doc ``git rm``ed in a commit
    of its own, its thread told, its pending planner rows closed, its reply's item answered,
    and the card off the board. Refused, main unchanged, for a card that isn't an idea or that
    a ticket in .softfield/tasks/ belongs to."""
    thread = planner.thread_key(subject)
    name = planner.thread_name(thread)
    if thread == planner.GENERAL:
        return f"{name} is not a seed: not removed"
    doc = milestone_file(repo, "cards", full_key(repo, thread))
    if not doc.is_file():
        return f"{name} has no card in .softfield/cards/: not removed"
    state = card_docs.card(doc.stem, doc.read_text(encoding="utf-8")).state
    if state != planner.IDEA:
        return f"{name} is {state}, not an idea: not removed"
    tickets = sorted(
        p.relative_to(repo).as_posix() for p in repo.glob(f".softfield/tasks/*/{thread}-*.md")
    )
    if tickets:
        return f"{name} has tickets ({', '.join(tickets)}): not removed"
    rel = doc.relative_to(repo).as_posix()
    git = Git(repo)
    try:
        git.run("rm", "-q", "--", rel)
        message = with_trailers(f"{name} removed", agent="runner")
        git.run("commit", "-q", "--no-verify", "-m", message, "--", rel)
    except GitError:
        git.run("reset", "-q", "--", rel, check=False)
        git.run("checkout", "-q", "--", rel, check=False)
        raise
    at = now.isoformat()
    if thread in metrics.thread_cards(conn, project_id):
        thread_id = metrics.planner_thread(conn, project_id, thread, at)["id"]
        text = f"Removed by the owner on {now.astimezone().date().isoformat()}."
        metrics.add_planner_message(conn, thread_id, "lead", at, text)
    for row in metrics.open_jobs(conn, project_id):
        if row["kind"] == planner.PLANNER and str(row["subject"]).rpartition("#")[0] == thread:
            metrics.finish_queued(conn, row["id"], at)
    for item in metrics.open_owner_items(conn, project_id):
        if item["kind"] == planner.PLANNING and item["subject"] == thread:
            metrics.resolve_owner_item(conn, item["id"], at)
    metrics.remove_cards(conn, project_id, gone=thread)
    return f"removed {rel}"


def _merge_commit(git: Git, duplicate: str, into: str | None) -> tuple[str, str, str] | None:
    """The latest commit on main that merged ``duplicate`` away: its sha, the card it joined and
    the path of the doc it removed. The one that joined ``into`` first: a key reused before
    f109-02 was merged more than once (F64, F107); with none there, as in a chain (F24 into F16
    into F51), the latest. Its subject names the merge, alone or after a plan's approval, with
    who made it before F312."""
    latest = None
    words = f"{planner.thread_name(duplicate)} merged into "
    merge = re.compile(rf"(?:^|; ){words}([A-Z]+\d+)(?: by the (?:lead|owner))?(?=;|$)")
    log = git.run("log", "--format=%H %s", "--fixed-strings", f"--grep={words}", git.main)
    for line in log.splitlines():
        sha, _, subject = line.partition(" ")
        if (found := merge.search(subject)) is None:
            continue
        removed = git.run(
            "show", "--format=", "--name-only", "--no-renames", "--diff-filter=D", sha
        )
        for path in removed.splitlines():
            if re.fullmatch(rf"{duplicate}(?:-.*)?\.md", Path(path).name):
                merge_made = (sha, found[1].lower(), path)
                if into is None or merge_made[1] == into:
                    return merge_made
                latest = latest or merge_made
    return latest


def _split(
    repo: Path,
    conn: sqlite3.Connection,
    project_id: int,
    now: datetime,
    subject: object,
    value: object,
) -> str:
    """A card merged away comes back as its own card (F311 D2), the inverse of ``_merge`` and
    ``_merged``, with no Claude job: in one commit its doc as it was before the merge, its
    section out of the kept card's notes and its thread's export removed; then the board and
    both threads. ``value`` is the kept card whose merge is undone, None for the latest. The
    lead is asked to check the kept card's drafts, when it has some. Refused, nothing changed,
    with no merge to undo or the card on main already."""
    duplicate = planner.thread_key(subject)
    into = None if value is None else planner.thread_key(value)
    name = planner.thread_name(duplicate)
    if duplicate == planner.GENERAL:
        return f"{name} is not a card: not split"
    doc = milestone_file(repo, "cards", full_key(repo, duplicate))
    if doc.is_file():
        return f"{name} has its card already ({doc.relative_to(repo).as_posix()}): not split"
    git = Git(repo)
    if (merge := _merge_commit(git, duplicate, into)) is None:
        return f"no merge of {name} into another card was found: not split"
    sha, kept, was = merge
    there = planner.thread_name(kept)
    doc = repo / ".softfield" / "cards" / Path(was).name
    kept_doc = milestone_file(repo, "cards", full_key(repo, kept))
    branch = planner.plan_branch(kept)
    drafted = (  # read before the commit, which may clash with them
        kept_doc.is_file()
        and branch is not None
        and _has_branch(git, branch)
        and bool(_drafts(git, branch))
    )
    left = ""
    try:
        git.run("checkout", "-q", f"{sha}^", "--", was)
        if repo / was != doc:  # merged before the cards' folder moved
            git.move(repo / was, doc)
        text = doc.read_text(encoding="utf-8")
        if not kept_doc.is_file():
            left = f"; {there} has no card any more: nothing removed there"
        else:
            before = kept_doc.read_text(encoding="utf-8")
            without = planner.without_merged(before, duplicate, planner.card_notes(text))
            if without is None:
                left = f"; its section wasn't found in {there}'s notes: nothing removed there"
            else:
                kept_doc.write_text(without, encoding="utf-8")
        export = f".softfield/planning/{doc.name}"
        git.run("rm", "-q", "--ignore-unmatch", "--", export)
        message = f"{name} split back out of {there} by the owner"
        git.commit_all(with_trailers(message, agent="runner"))
    except Exception:
        _undo(git)  # the doc is staged: the reset removes it
        raise
    at = now.isoformat()
    found = card_docs.card(doc.stem, text)
    title = card_docs.milestone_doc(text).get("title")
    metrics.upsert_milestone(conn, project_id, doc.stem, title=title, state=found.state)
    thread_id = metrics.planner_thread(conn, project_id, duplicate, at)["id"]
    metrics.set_thread_archived(conn, thread_id, None)
    line = f"Split back out of {there}: this is its own card again"
    metrics.add_planner_message(conn, thread_id, "lead", at, line)
    kept_id = metrics.planner_thread(conn, project_id, kept, at)["id"]
    line = f"{name} split back out: its notes are on its own card again"
    metrics.add_planner_message(conn, kept_id, "lead", at, line)
    unread = [card for card in metrics.unread_merges(conn, kept_id) if card != duplicate]
    metrics.set_unread_merges(conn, kept_id, unread)
    if drafted:
        said = (
            f"{name} was split back out of this card: check this card's drafts still fit "
            "without its notes."
        )
        _tell_the_lead(conn, project_id, now, kept, said)
    rel = doc.relative_to(repo).as_posix()
    return f"{name} is its own card again, split back out of {there}: {rel}{left}"
