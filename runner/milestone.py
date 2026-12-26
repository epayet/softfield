"""The milestone review loop (docs/workflow.md) and milestone metrics."""

import json
import re
import sqlite3
import textwrap
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from functools import partial
from pathlib import Path
from typing import NamedTuple

import yaml

from runner import console, dispatch, look, memory, metrics, prompts, router, shots, stacks
from runner.agents import ANY, GIT_READ_COMMANDS, JobSpec, check_commands
from runner.claude_job import Parked, call_claude
from runner.config import Config, project_checks, read_protected
from runner.gates import NO_E2E, GateResult, run_e2e
from runner.gitops import Git, GitError, parse_trailers
from runner.loop import skippable, work_queue
from runner.rating_store import rate_verdicts, starting_ratings
from runner.report import ClaudeRunRecord
from runner.review import (
    RECURRED,
    ReviewFileError,
    ReviewRound,
    own_findings,
    parse_review,
    recurring_for_claude,
    stop_reason,
    update_seen,
)
from runner.review_job import idea_answers, merge_card, record_findings, review_reason
from runner.runs import close_session, open_session
from runner.session import (
    CHECK_TICKETS,
    REVIEW,
    RUNNER_AGENT,
    RunnerError,
    Session,
    _record,
    claude_commit,
    clock,
    enqueue,
    finish_row,
    job_key,
    now,
    runner_commit,
    with_progress,
)
from runner.state import State, load_state, save_state
from runner.tasks import (
    BUGS,
    STOPPED,
    TaskError,
    full_key,
    held_ids,
    load_dir,
    milestone_file,
    milestone_key,
    milestone_order,
    named_keys,
    next_milestone_key,
    short_key,
    split_frontmatter,
    task_ids,
)
from runner.usage import claude_tokens, transcripts_dir, work_summary
from runner.waits import _passed_over, _windows_now, park_review, wait_for_room

_FOOTER_RE = re.compile(r"# --- runner ---\n(.*?)```", re.DOTALL)
_TOKENS_RE = re.compile(r"^tokens: (\d+)\b", re.MULTILINE)


@dataclass(frozen=True)
class MilestoneMetrics:
    done: int
    escalated: int  # tasks escalated at least once, merged since or not
    attempts: list[int]  # per task, over every run of it
    tasks: list[str] = field(default_factory=list)  # short names of the merged tasks
    local_tokens: int = 0
    total: int = 0  # tasks in done/ and escalated/

    @property
    def escalation_rate(self) -> float:
        return self.escalated / self.total if self.total else 0.0


def all_footers(text: str) -> list[dict[str, str]]:
    """Every runner footer of a task file, oldest first (a requeued task has several)."""
    footers = []
    for match in _FOOTER_RE.findall(text):
        fields = {}
        for line in match.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
        footers.append(fields)
    return footers


def footer_fields(text: str) -> dict[str, str]:
    """The last runner footer of a task file as a dict."""
    footers = all_footers(text)
    return footers[-1] if footers else {}


def footer_tokens(text: str) -> int:
    """Local-model tokens over every runner footer (a requeued task has several)."""
    return sum(int(n) for n in _TOKENS_RE.findall(text))


def milestone_metrics(repo: Path, milestone: str) -> MilestoneMetrics:
    done = escalated = tokens = total = 0
    attempts: list[int] = []
    tasks: list[str] = []
    for folder in ("done", "escalated"):
        for path in sorted(
            (repo / ".softfield" / "tasks" / folder).glob(f"{short_key(milestone)}-*.md")
        ):
            text = path.read_text(encoding="utf-8")
            footers = all_footers(text)
            tokens += footer_tokens(text)
            counts = [int(f["attempts"]) for f in footers if f.get("attempts", "").isdigit()]
            if counts:
                attempts.append(sum(counts))
            if folder == "escalated" or any(f.get("result") == "escalated" for f in footers):
                escalated += 1
            if folder == "done":
                done += 1
                tasks.append(re.sub(r"^[a-z]+\d+-\d+-", "", path.stem))
            total += 1
    return MilestoneMetrics(done, escalated, attempts, tasks, tokens, total)


def _commit_time(repo: Path, ref: str) -> datetime | None:
    try:
        return datetime.fromisoformat(Git(repo).run("log", "-1", "--format=%cI", ref).strip())
    except GitError:
        return None


def milestone_summary(repo: Path, milestone: str, base: str | None = None) -> str:
    """The "who did the work" paragraph: local tokens from the task footers, Claude's from
    its transcripts from the milestone's base commit (default: the ``<key>-start`` tag) to the
    next milestone's start tag, if there is one."""
    m = milestone_metrics(repo, milestone)
    ref = base or f"{milestone}-start"
    label = milestone.upper()
    started = _commit_time(repo, ref)
    if started is None:
        return f"**Who did the work in {label}.** Unknown: there's no `{ref}` yet."
    following = full_key(repo, next_milestone_key(milestone))
    claude = claude_tokens(transcripts_dir(repo), started, _commit_time(repo, f"{following}-start"))
    return work_summary(label, m.tasks, m.local_tokens, claude)


def _write_metrics(s: Session, milestone: str, base: str, rounds: list[int], stop: str) -> None:
    m = milestone_metrics(s.repo, milestone)
    path = s.repo / ".softfield" / "reviews" / f"{milestone}-metrics.md"
    path.parent.mkdir(parents=True, exist_ok=True)  # a new project's first review
    avg = sum(m.attempts) / len(m.attempts) if m.attempts else 0
    path.write_text(
        "\n".join(
            [
                f"# Milestone {milestone.upper()}: runner metrics",
                "",
                f"- Tasks merged: {m.done}; escalated at least once: {m.escalated}"
                f" (escalation rate {m.escalation_rate:.0%})",
                f"- Attempts per task: {m.attempts or '-'} (average {avg:.1f})",
                f"- Review rounds: {len(rounds)}; actionable findings per round: {rounds or '-'}",
                f"- Headless Claude runs: {s.state.runs_used(milestone)}",
                f"- Loop stopped because: {stop}",
                "",
                milestone_summary(s.repo, milestone, base),
                "",
            ]
        ),
        encoding="utf-8",
    )


# --- the milestone's row in the metrics database (f1 D2) ----------------------------------

_TITLE_RE = re.compile(r"^# (?:Milestone \w+: )?(.+?)\s*$", re.MULTILINE)
_SUBHEADING_RE = re.compile(r"^### (?:\d+\. )?(.+?)[ \t]*\n(.*?)(?=^#{1,3} |\Z)", re.M | re.S)
# The same sheet as a numbered list, `1. **What changed**`, with a colon or words after the
# title: F26's and F12's reviews wrote it so, as lead.md lays it out, and nothing was stored.
_LIST_ITEM_RE = re.compile(
    r"^\d+\. \*\*(.+?):?\*\*:?[ \t]*(.*?)(?=^\d+\. \*\*|^#{1,3} |\Z)", re.M | re.S
)
# The sign-off sheet's sections (lead.md, "Sign-off sheet"; f1 D8) and their keys.
SIGNOFF_SECTIONS = {
    "In short": "in_short",
    "This round": "round",  # F65 D3: a new round's answer to the owner's messages
    "What changed": "changed",
    "How to test it yourself": "how_to_test",
    "What next": "what_next",
    "Left for later": "later",
    "Decisions waiting for you": "decisions",
    "Done when, as of now": "done_check",
    "Decisions made along the way": "along_the_way",
    "How the work went": "lessons",
    "What clogged the factory line": "clogged",
}


def _section(text: str, name: str) -> str | None:
    match = re.search(rf"^## {re.escape(name)}[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
    return match.group(1).strip() if match else None


def milestone_doc(text: str) -> dict[str, str]:
    """A milestone doc's title, ``Outcome`` and ``Done when``; a part it lacks is left out."""
    title = _TITLE_RE.search(text)
    parts = {
        "title": title.group(1) if title else None,
        "outcome": _section(text, "Outcome"),
        "done_when": _section(text, "Done when"),
    }
    return {key: value for key, value in parts.items() if value}


# ADR 17 item 4: `> **After:** f3-factory-line signed off`, in the header or under the title.
_AFTER_RE = re.compile(
    r"\bAfter:(?:\*\*)?\s*`?([a-z]+\d+(?:-[a-z][a-z0-9]*(?:-[a-z0-9]+)*)?)`?\s+signed off"
)
# `> **Status: done.** …`, what `runner signoff` writes (backfill reads it the same way).
_STATUS_RE = re.compile(r"^>\s*\*\*Status:\s*(.+?)\.?\*\*", re.MULTILINE)


def _header(text: str) -> str:
    """A milestone doc's header: the text above its first ``## `` section."""
    return re.split(r"^## ", text, maxsplit=1, flags=re.M)[0]


def milestone_after(text: str) -> str | None:
    """The milestone a milestone doc waits for (``After: <key> signed off``), if any. Only
    its header counts."""
    match = _AFTER_RE.search(_header(text))
    return match.group(1) if match else None


# f5 D4 (ADR 19 item 1): `> **State:** building`. An old header's `**Priority:** N` is ignored
# (the queue's list orders the cards, ADR 45), and so is its `**Area:**` (F133 D4).
CARD_STATES = ("idea", "planning", "ready", "building", "needs sign-off", "done")
_CARD_STATE_RE = re.compile(r"\*\*State:\*\*[ \t]*([^·*\n]+)")
# F172 D1, D10: the fast lane's mark; the old ``**Reserve:**`` counts as the same
CARD_RESERVE_RE = re.compile(r"\*\*(?:Fast lane|Reserve):\*\*[ \t]*([^·*\n]*)")
# F299 D1: where the card's idea came from, read from the header's quoted lines only, so a
# title's words never set it
_CARD_ORIGIN_RE = re.compile(r"^>.*?\*\*Origin:\*\*[ \t]*([^·*\n]*)", re.MULTILINE)
_CARD_FROM_RE = re.compile(r"^>.*?\*\*From:\*\*[ \t]*([^·*\n]*)", re.MULTILINE)
_CARD_EDITED_RE = re.compile(r"^>.*?\*\*Edited:\*\*[ \t]*([^·*\n]*)", re.MULTILINE)
_ORIGINS = ("owner", "review", "lead", "projects")


@dataclass(frozen=True)
class Card:
    state: str
    reserve: bool = False  # the owner's fast lane (ADR 34, ADR 35): may use Claude's reserve
    origin: str = "owner"  # one of ``_ORIGINS``; a card with no field is the owner's
    origin_from: str = ""  # a review's: the reviewed card's short key, `F286`
    edited: bool = False  # the owner edited the suggestion before planting it


def card(key: str, text: str) -> Card:
    """A milestone doc's card, from its header. A missing (or unknown) state is derived: done
    once its doc says "Status: done", else building. It may use the reserve only when it says
    ``**Fast lane:** yes`` (or the old ``**Reserve:** yes``). A missing (or unknown) origin is
    the owner's (F299 D1)."""
    header = _header(text)
    state = _CARD_STATE_RE.search(header)
    reserve = CARD_RESERVE_RE.search(header)
    origin, source, edited = (
        found[1].strip() if (found := pattern.search(header)) else ""
        for pattern in (_CARD_ORIGIN_RE, _CARD_FROM_RE, _CARD_EDITED_RE)
    )
    named = state.group(1).strip() if state else ""
    if named not in CARD_STATES:
        status = _STATUS_RE.search(text)
        named = "done" if status and status.group(1).strip() == "done" else "building"
    return Card(
        state=named,
        reserve=reserve is not None and reserve.group(1).strip() == "yes",
        origin=origin if origin in _ORIGINS else "owner",
        origin_from=source,
        edited=edited == "yes",
    )


def signed_off(repo: Path, key: str) -> bool:
    """Whether the owner signed ``key`` off: its doc says "Status: done", or failing that a
    ``<full key>-done`` tag exists. Only the full key's tag counts: a short one can be another
    milestone's, left from before the split (coucou's F1 and the old factory's ``f1-done``)."""
    key = full_key(repo, key)
    doc = milestone_file(repo, "cards", key)
    status = _STATUS_RE.search(doc.read_text(encoding="utf-8")) if doc.is_file() else None
    if status and status.group(1).strip() == "done":
        return True
    try:
        return bool(Git(repo).run("tag", "--list", f"{key}-done").strip())
    except GitError:
        return False


def waits_for(repo: Path, milestones: Iterable[str]) -> dict[str, str]:
    """Short key -> the milestone it waits for, for each of ``milestones`` whose doc says
    ``After: <key> signed off`` and whose ``<key>`` isn't signed off yet."""
    waits = {}
    for key in set(milestones):
        doc = milestone_file(repo, "cards", key)
        after = milestone_after(doc.read_text(encoding="utf-8")) if doc.is_file() else None
        if after and not signed_off(repo, after):
            waits[short_key(key)] = after
    return waits


def signoff_sections(text: str) -> dict[str, str]:
    """The sign-off sheet of a review report by key; a heading missing leaves its key out.
    Its sections are `### 1. What changed` headings, or, in a report with none of them, the
    items of a numbered list, `1. **What changed**`; `### In short` and `### This round` may
    head either."""
    found = {}
    for match in _SUBHEADING_RE.finditer(text):
        key = SIGNOFF_SECTIONS.get(match.group(1))
        if key and key not in found:
            found[key] = match.group(2).strip()
    above = ("in_short", "round")  # headed even over a list
    if found.keys() - set(above):
        return found
    for key in above:  # a heading's body ends where the list starts
        for item in _LIST_ITEM_RE.finditer(found.get(key, "")):
            if item.group(1) in SIGNOFF_SECTIONS:
                found[key] = found[key][: item.start()].strip()
                break
    for match in _LIST_ITEM_RE.finditer(text):  # no numbered heading: the list form
        key = SIGNOFF_SECTIONS.get(match.group(1))
        if key and key not in found:
            found[key] = textwrap.dedent(_first_line_in(match.group(2))).strip()
    return found


def _first_line_in(body: str) -> str:
    """A list item's body with the words after its title indented like the lines under it,
    so one dedent brings both to the margin."""
    first, sep, rest = body.partition("\n")
    indent = re.match(r"[ \t]*", rest)
    return f"{indent[0] if indent and rest.strip() else ''}{first}{sep}{rest}"


def _record_milestone_doc(s: Session, milestone: str) -> None:
    if s.project_id is None:
        return
    path = milestone_file(s.repo, "cards", milestone)
    doc = milestone_doc(path.read_text(encoding="utf-8")) if path.is_file() else {}
    # A sheet written outside the runner (an interactive review) reaches the dashboard too
    review = milestone_file(s.repo, "reviews", milestone)
    sheet = signoff_sections(review.read_text(encoding="utf-8")) if review.is_file() else {}
    started = _commit_time(s.repo, f"{milestone}-start")
    _record(
        s,
        metrics.upsert_milestone,
        s.project_id,
        milestone,
        title=doc.get("title"),
        outcome=doc.get("outcome"),
        done_when=doc.get("done_when"),
        signoff=sheet or None,
        status="in progress",
        started=started.isoformat() if started else None,
    )


def _milestone_findings(
    conn: sqlite3.Connection, project_id: int, milestone: str
) -> list[sqlite3.Row]:
    """Every finding of the milestone so far, with the role of the job that found it."""
    return conn.execute(
        "SELECT f.key, f.severity, f.file, f.line, f.summary, j.role FROM findings f"
        " JOIN milestones m ON m.id = f.milestone_id LEFT JOIN jobs j ON j.id = f.job_id"
        " WHERE m.project_id = ? AND m.key = ? ORDER BY f.id",
        (project_id, milestone),
    ).fetchall()


def _findings_so_far(s: Session, milestone: str) -> list[sqlite3.Row]:
    if s.project_id is None:
        return []
    return _record(s, _milestone_findings, s.project_id, milestone) or []


def _checkpoint_list(s: Session, milestone: str) -> str:
    """The checkpoints' findings for the review to judge, one line each."""
    lines = []
    for row in _findings_so_far(s, milestone):
        if row["role"] != "checkpoint":
            continue
        where = row["file"] + (f":{row['line']}" if row["line"] else "") if row["file"] else ""
        about = ", ".join(part for part in (row["severity"], where) if part)
        lines.append(f"- {row['key']} ({about}): {row['summary']}")
    return "\n".join(lines) or "none"


def _record_judging(s: Session, milestone: str, round_: ReviewRound) -> None:
    """A round's verdicts on the findings it names, and its score on the milestone; a key
    with no finding is left out. A later round's replace an earlier one's."""
    if s.project_id is None:
        return
    known = {row["key"] for row in _findings_so_far(s, milestone)}
    milestone_id = _record(
        s, metrics.upsert_milestone, s.project_id, milestone, review_score=round_.score
    )
    if milestone_id is None:
        return
    for key, verdict in round_.checkpoint_verdicts.items():
        if key in known:
            _record(s, metrics.add_finding, milestone_id, key, verdict=verdict)


def _rate_verdicts(s: Session, milestone: str) -> None:
    """The final review's verdicts, as they stand when its loop stops, move the reviewers'
    and authors' ratings (ADR 15 item 9); a missed finding is the checkpoint's."""
    if s.project_id is None:
        return
    checkpoint = next(iter(s.cfg.roles.get("checkpoint", ())), None)
    start = starting_ratings(s.cfg)
    _record(s, rate_verdicts, s.project_id, milestone, start, checkpoint, now())


class _NewRound(NamedTuple):
    """A sign-off round a review runs (F65 D2): the card's latest round tag, its n, and the
    owner's messages on the card's thread since that tag's commit, oldest first."""

    number: int
    tag: str
    asked: list[dict[str, str]]


def _new_round(s: Session, milestone: str) -> _NewRound | None:
    """None on a first review: the card has no ``<key>-round-<n>-start`` tag."""
    tags = _round_tags(s.git, milestone)
    if not tags:
        return None
    number, tag = tags[-1]
    since = datetime.fromisoformat(s.git.run("log", "-1", "--format=%cI", tag).strip())
    said: list[sqlite3.Row] = []
    if s.project_id is not None:
        thread = _record(s, metrics.find_thread, s.project_id, short_key(milestone))
        if thread is not None:
            said = _record(s, metrics.planner_messages, thread["id"]) or []
    asked = [
        {"at": str(m["at"]), "text": _words(m)}
        for m in said
        if m["author"] == "owner" and datetime.fromisoformat(str(m["at"])) > since
    ]
    return _NewRound(number, tag, asked)


def _words(message: sqlite3.Row) -> str:
    """An owner's message: its text, then their comments on the lead's points."""
    lines = [str(message["text"]).strip()]
    lines += [
        f"On your point {c['n']}: {c['comment']}" for c in json.loads(message["points"] or "[]")
    ]
    return "\n".join(line for line in lines if line)


def _round_brief(milestone: str, told: _NewRound) -> str:
    """What a new round's prompt adds (F65 D2, D3)."""
    quoted = [
        f"At {m['at']}:\n" + "\n".join(f"> {line}".rstrip() for line in m["text"].splitlines())
        for m in told.asked
    ]
    none = "none: the work was approved without a message, so say what changed for each ticket."
    return prompts.REVIEW_ROUND.format(
        number=told.number, milestone=milestone, messages="\n\n".join(quoted) or none
    )


def _round_before(s: Session, tag: str, review: Path) -> str | None:
    """``This round`` as the report had it when the round started."""
    try:
        text = s.git.run("show", f"{tag}:{review.relative_to(s.repo).as_posix()}")
    except GitError:  # no report then
        return None
    return signoff_sections(text).get("round")


def _record_review(s: Session, milestone: str, rounds: int, told: _NewRound | None = None) -> None:
    if s.project_id is None:
        return
    if signed_off(s.repo, milestone):  # during the review: it stays done, its sheet as signed
        _record(s, metrics.upsert_milestone, s.project_id, milestone, review_rounds=rounds)
        return
    review = milestone_file(s.repo, "reviews", milestone)
    sheet: dict[str, object] = {}
    if review.is_file():
        sheet.update(signoff_sections(review.read_text(encoding="utf-8")))
    # a round that stopped before writing leaves the last one's text, and so its number
    if told and "round" in sheet and sheet["round"] != _round_before(s, told.tag, review):
        sheet.update(round_no=told.number, asked=told.asked)
    _record(
        s,
        metrics.upsert_milestone,
        s.project_id,
        milestone,
        status="review",
        review_rounds=rounds,
        signoff=sheet or None,
    )


def _e2e(s: Session) -> GateResult:
    """The end-to-end run, with its start, progress and end on the console (f1-42)."""
    s.log(console.start(RUNNER_AGENT, "e2e tests"))
    started = clock()
    result: GateResult = with_progress(
        partial(run_e2e, s.repo, s.cfg.gate_timeout),
        lambda elapsed: s.log(console.running(RUNNER_AGENT, "e2e tests", elapsed)),
    )
    outcome = "passed" if result.ok else "failed"
    if result.output == NO_E2E:
        outcome = f"skipped ({NO_E2E})"
    s.log(f"■ [{RUNNER_AGENT}] e2e tests {outcome} · {console.duration(clock() - started)}")
    return result


RESTART = "restart"
E2E_STOP = "end-to-end tests fail on staging"
PAUSED = "tickets paused behind a blocked or escalated one: "
WAITS = "waits for "


def run_milestone(cfg: Config, milestone: str, base: str) -> str:
    """ADR 12 item 12: the queue, then the review loop with its fix tickets. Returns the
    review's stop reason, or RESTART when an escalation changed the runner."""
    s = open_session(cfg, f"milestone {milestone}")
    # The review diffs from `<key>-start`: the first run tags the plan's commit if the plan
    # session didn't (f2 review); a rerun keeps it.
    if base == f"{milestone}-start" and not s.git.run("tag", "--list", base).strip():
        s.git.run("tag", base)
    _record_milestone_doc(s, milestone)
    restart = work_queue(s, milestone=milestone)
    close_session(s)
    if restart:
        return RESTART
    # Tickets still in ready/ after the queue ran are waiting on a stopped one: the milestone
    # isn't built, so the verdict asks the owner instead of reviewing half of it (f1-16).
    ready = [
        t
        for t in load_dir(s.tasks_dir("ready"), cfg.default_max_diff)
        if short_key(t.milestone) == short_key(milestone)
    ]
    # Waiting for another milestone's sign-off (ADR 17 item 4) is all of its tickets' reason.
    held = held_ids(ready, waits_for(s.repo, [milestone]))
    if held:
        return f"{WAITS}{next(iter(held.values()))}'s sign-off: " + ", ".join(sorted(held))
    waiting = sorted(t.id for t in ready)
    if waiting:
        return PAUSED + ", ".join(waiting)
    return review_milestone(cfg, milestone, base)


# --- the reviews `runner run` starts (f4-20) -----------------------------------------------

# A ticket in one of these isn't built yet; one set aside in later/ isn't part of the build.
_BUILDING = ("ready", *STOPPED)


def _ticket_milestones(repo: Path, folder: str) -> set[str]:
    """The short keys of the milestones with a ticket in ``.softfield/tasks/<folder>``; ``bugs``,
    and
    a
    ticket that doesn't parse, are left out."""
    found = set()
    for path in (repo / ".softfield" / "tasks" / folder).glob("*.md"):
        try:
            meta, _ = split_frontmatter(path.read_text(encoding="utf-8"))
            if meta.get("milestone") != BUGS:
                found.add(short_key(milestone_key(meta.get("milestone"))))
        except (TaskError, yaml.YAMLError, UnicodeDecodeError):
            continue
    return found


def _reviewed(repo: Path, state: State, key: str) -> bool:
    """Whether ``key`` has its review: the loop recorded its stop (a restart's carries on), or
    a report was written outside the runner, with no rounds of its own in state.json. An
    end-to-end stop in a project that names no end-to-end tests is stale: F28's and F19's
    came from the `tests/e2e` the split removed (F135 D2)."""
    stop = state.review_stop.get(key)
    if stop == E2E_STOP:
        return bool(project_checks(repo).e2e)
    if stop is not None:
        return stop != RESTART
    return key not in state.review_counts and milestone_file(repo, "reviews", key).is_file()


def forget_wrong_stops(repo: Path, state: State) -> list[str]:
    """bug-65: until 2026-11-25 a review stopped as RECURRED when any milestone's finding had
    come back a third time, so M3's m3-F7 stopped 15 reviews at their first round. Such a stop
    whose own findings never reached 3 is forgotten, unless the card is signed off: its review
    is under way again and goes on from its next round once its fixes are done. Returns their
    keys; the caller saves ``state``."""
    wrong = [
        key
        for key, stop in state.review_stop.items()
        if stop == RECURRED
        and not any(n >= 3 for n in own_findings(state.finding_seen, key).values())
        and not signed_off(repo, key)
    ]
    for key in wrong:
        del state.review_stop[key]
    return wrong


def due_reviews(repo: Path, state: State) -> list[str]:
    """The milestones whose review `runner run` starts, in milestone order, by full key: every
    ticket in done/, not signed off, and no review yet or a new round due (F65 D1)."""
    names = named_keys(repo)
    building = set().union(*(_ticket_milestones(repo, folder) for folder in _BUILDING))
    built = sorted(_ticket_milestones(repo, "done") - building, key=milestone_order)
    keys = [
        key for key in (names.get(short, short) for short in built) if not signed_off(repo, key)
    ]
    rounds = _new_rounds(repo, [key for key in keys if _reviewed(repo, state, key)])
    return [key for key in keys if key in rounds or not _reviewed(repo, state, key)]


def _new_rounds(repo: Path, keys: list[str]) -> dict[str, str]:
    """Those of ``keys`` (reviewed, not signed off) with a new round due, each with its last
    review round's commit (F65 D1): main has, after that commit, an approval of the card's plan
    and then a merge of one of its tickets. One reading of the log serves every card. A round
    that was started and stopped with no round's commit (its findings unreadable) counts only
    what came after its stop, or it would be due again at once, for ever."""
    if not keys:
        return {}
    git = Git(repo)
    wanted = "^(review [^ ]+ round [0-9]|[^ ]+ plan approved|Task: )"
    log = _commits(git, git.main, "-E", f"--grep={wanted}")
    done = repo / ".softfield" / "tasks" / "done"
    cards: dict[str, str | None] = {}  # a merged ticket's card, read once

    def card_of(ticket: str) -> str | None:
        if ticket not in cards:
            cards[ticket] = merge_card(done, ticket)
        return cards[ticket]

    def built_since(key: str, commits: list[tuple[str, str, str]]) -> bool:
        approved = False
        for _, subject, body in commits:
            if _names_card(_PLAN_APPROVED.match(subject), key):
                approved = True
            elif approved and (ticket := parse_trailers(body).get("Task")):
                card_key = card_of(ticket)
                if card_key is not None and short_key(card_key) == short_key(key):
                    return True
        return False

    found = {}
    for key in keys:
        rounds = [
            i
            for i, (_, subject, _) in enumerate(log)
            if _names_card(_REVIEW_SUBJECT.fullmatch(subject), key)
        ]
        if not rounds:  # reviewed outside the runner, or stopped before its first round
            continue
        last, since = log[rounds[-1]][0], log[rounds[-1] + 1 :]
        if not built_since(key, since):
            continue
        if _round_tags(git, key, "--points-at", last):  # started from this commit already
            report = f".softfield/reviews/{key}-metrics.md"  # written at every stop
            stop = git.run("log", "-1", "--format=%H", git.main, "--", report).strip()
            if stop:
                after = set(git.run("rev-list", f"{stop}..{git.main}").split())
                if not built_since(key, [entry for entry in since if entry[0] in after]):
                    continue
        found[key] = last
    return found


def _names_card(found: re.Match[str] | None, key: str) -> bool:
    """Whether a commit subject's match names the card ``key``, in either form: F5 isn't F59."""
    return found is not None and found[1].lower() in (key, short_key(key))


def _round_tags(git: Git, key: str, *extra: str) -> list[tuple[int, str]]:
    """The card's ``<key>-round-<n>-start`` tags with their n, in order (F65 D2)."""
    pattern = re.compile(rf"{re.escape(key)}-round-(\d+)-start")
    tags = git.run("tag", *extra, "--list", f"{key}-round-*-start").split()
    return sorted((int(m[1]), tag) for tag in tags if (m := pattern.fullmatch(tag)))


def _done_tickets(repo: Path, milestone: str) -> list[str]:
    """The ids of the milestone's tickets in done/."""
    found = []
    for path in (repo / ".softfield" / "tasks" / "done").glob("*.md"):
        try:
            meta, _ = split_frontmatter(path.read_text(encoding="utf-8"))
        except (TaskError, yaml.YAMLError, UnicodeDecodeError):
            continue
        if short_key(milestone_key(meta.get("milestone"))) == short_key(milestone):
            found.append(path.stem)
    return found


_TICKET_ID = re.compile(r"\b(?:f\d+|bug|m\d+)-\d+\b")
# A round's commit: `review F305 round 1` (F312 D1), `review f305-… round 1 (by Claude)` before
_REVIEW_SUBJECT = re.compile(r"review (\S+) round \d+(?: \(by Claude\))?")
# `_approve_plan`'s commit: `F59 plan approved`, `… by the owner` in October 2026
_PLAN_APPROVED = re.compile(r"(\S+) plan approved\b")


def _round_subject(milestone: str, round_no: int) -> str:
    """A review round's commit subject (F312 D1): ``review F305 round 1``."""
    return f"review {short_key(milestone).upper()} round {round_no}"


def _short_id(ticket: str) -> str:
    """``f104-01`` for ``f104-01-mockups``: how a commit subject names a ticket."""
    found = re.match(r"[a-z]+\d*-\d+", ticket)
    return found[0] if found else ticket


def _named_in(subject: str, tickets: list[str]) -> list[str]:
    """The tickets a commit subject names, by id or short id."""
    return [t for t in tickets if re.search(rf"(?<![\w-]){re.escape(_short_id(t))}(?!\d)", subject)]


def _is_runner_commit(subject: str) -> bool:
    return subject.startswith("runner:") or bool(_REVIEW_SUBJECT.fullmatch(subject))


def _commits(git: Git, spec: str, *extra: str) -> list[tuple[str, str, str]]:
    """``(sha, subject, body)`` of the commits in ``spec``, oldest first."""
    log = git.run("log", "--reverse", "--format=%H%x1f%s%x1f%b%x1e", *extra, spec)
    out = []
    for entry in log.split("\x1e"):
        sha, _, rest = entry.strip().partition("\x1f")
        subject, _, body = rest.partition("\x1f")
        if sha:
            out.append((sha, subject, body))
    return out


def _plan_commit(git: Git, repo: Path, milestone: str) -> str:
    """Where the milestone's work starts: the parent of its first ticket's merge (a `Task:`
    trailer), else of the first commit whose subject names one of its tickets (built in a
    terminal session, bug-01), else the commit that added its doc, else HEAD (where
    `run_milestone` tags). A replanned milestone's doc can be far older than its work: F3's
    dated from F1, and its review read all of F2 and F4 (f3-F5)."""
    tickets = _done_tickets(repo, milestone)
    if tickets:
        trailer = "^Task: (" + "|".join(re.escape(t) for t in tickets) + ")$"
        merges = git.run("log", "-E", f"--grep={trailer}", "--format=%H").split()
        if merges and git.run("rev-list", "--parents", "-n", "1", merges[-1]).split()[1:]:
            return f"{merges[-1]}^"
        for sha, subject, _ in _commits(git, "HEAD"):
            if not _is_runner_commit(subject) and _named_in(subject, tickets):
                if git.run("rev-list", "--parents", "-n", "1", sha).split()[1:]:
                    return f"{sha}^"
                break
    doc = milestone_file(repo, "cards", milestone)
    if not doc.is_file():
        return "HEAD"
    path = doc.relative_to(repo).as_posix()
    added = git.run("log", "--follow", "--diff-filter=A", "--format=%H", "--", path).split()
    return added[-1] if added else "HEAD"


def run_due_review(cfg: Config, milestone: str, run_now_from: frozenset[int] = frozenset()) -> str:
    """A review `runner run` found due, as `run_milestone` runs it after its queue, from the
    card's latest ``<key>-round-<n>-start`` (F65 D2), else ``<key>-start``. No plan session
    tagged that one (F3, F4): the plan's commit is tagged."""
    git = Git(cfg.repo)
    _start_round(cfg, git, milestone)
    if rounds := _round_tags(git, milestone):
        base = rounds[-1][1]
    else:
        base = f"{milestone}-start"
        if not git.run("tag", "--list", base).strip():
            git.run("tag", base, _plan_commit(git, cfg.repo, milestone))
    return review_milestone(cfg, milestone, base, park=True, run_now_from=run_now_from)


def _start_round(cfg: Config, git: Git, milestone: str) -> None:
    """A new round due on a reviewed card (F65 D2): its last review round's commit tagged, and
    its rounds and its stop forgotten, so the review starts from round 1. Nothing when none is
    due: one parked or restarted goes on from its own tag."""
    state_path = cfg.runs_dir / "state.json"
    state = load_state(state_path)
    if not _reviewed(cfg.repo, state, milestone) or signed_off(cfg.repo, milestone):
        return
    last = _new_rounds(cfg.repo, [milestone]).get(milestone)
    if last is None:
        return
    # tagged already when a round from it stopped with no commit, or the runner died just here
    if not _round_tags(git, milestone, "--points-at", last):
        tags = _round_tags(git, milestone)
        git.run("tag", f"{milestone}-round-{tags[-1][0] + 1 if tags else 2}-start", last)
    # empty, not dropped: with no key, `_reviewed` takes the report for a finished review
    state.review_counts[milestone] = []
    state.review_stop.pop(milestone, None)
    save_state(state, state_path)


def _bring_findings(s: Session, out: Path, since: float) -> None:
    """A round's findings file it wrote, from ``since`` on, under an earlier run's folder, moved
    to ``out``: a session resumed after a limit still reads its first prompt's paths (F97's
    review, 2026-11-24). Nothing when ``out`` is there or no such file is."""
    if out.is_file():
        return
    found = [
        p
        for p in out.parent.parent.glob(f"*/{out.name}")
        if p != out and p.stat().st_mtime >= since
    ]
    if found:
        max(found, key=lambda p: p.stat().st_mtime).replace(out)
        s.log(f"The review's findings were in an earlier run's folder: moved to {out.name}.")


def _last_round(git: Git, milestone: str, rounds: int, base: str) -> str:
    """Where a review that goes on (parked, restarted) left off: the commit before its last
    round's, as a round under way keeps it; ``base`` with no round yet or no such commit. History
    is never rewritten: a round committed before F312 reads ``review <key> round N (by Claude)``."""
    if not rounds:
        return base
    # A key's letters, digits and hyphens are literal in a POSIX regex; only brackets are escaped
    new = _round_subject(milestone, rounds)
    old = f"review {milestone} round {rounds} \\(by Claude\\)"
    found = git.run("log", "-1", "-E", f"--grep=^({new}|{old})$", "--format=%H", git.main).strip()
    return f"{found}^" if found else base


def _fix_scope(s: Session, milestone: str, since: str) -> str:
    """What a later round re-reads: the fix diffs since the last round. When another
    milestone's ticket merged meanwhile (a review parked between rounds, F53 D1), its own
    milestone's merges by name instead, so it doesn't read the others' as its fixes."""
    log = s.git.run("log", "--reverse", "--format=%H%x1f%B%x1e", f"{since}..{s.git.main}")
    merges = []
    for entry in log.split("\x1e"):
        sha, _, body = entry.strip().partition("\x1f")
        if ticket := parse_trailers(body).get("Task"):
            merges.append((ticket, sha))
    mine = set(_done_tickets(s.repo, milestone))
    own = [(ticket, sha) for ticket, sha in merges if ticket in mine]
    if len(own) == len(merges):
        return (
            f"Re-review only the fix diffs `git diff {since}..{s.git.main}` and whether each"
            " earlier finding is resolved. New should-fix points about untouched code take the"
            " route `later` or `report`."
        )
    listed = "\n".join(f"- {ticket}: `git show {sha[:9]}`" for ticket, sha in own)
    return (
        "Re-review only this milestone's fix merges since the last round and whether each"
        " earlier finding is resolved. Other milestones' tickets merged meanwhile: leave them"
        " out. New should-fix points about untouched code take the route `later` or `report`."
        " The fix merges:\n" + (listed or "none")
    )


def review_pictures(repo: Path, milestone: str) -> str:
    """The review's line on the card's after pictures, the failed ones with their reason, and
    its mock-up, or "none" (ADR 40 item 6, F434 D6)."""
    folder = repo / shots.SHOTS_DIR / milestone
    listed_pictures = shots.read_list(folder).get("pictures")
    pictures = {
        name: picture
        for name, picture in (listed_pictures if isinstance(listed_pictures, dict) else {}).items()
        if name.startswith("after-") and isinstance(picture, dict)
    }
    after = [
        p
        for p in sorted(folder.glob("after-*.png"))
        if pictures.get(p.name, {}).get("state") == shots.TAKEN
    ]
    failed = [
        f"{name} ({' '.join(str(picture.get('reason', '')).split())})"
        for name, picture in sorted(pictures.items())
        if picture.get("state") == shots.FAILED
    ]
    if not after and not failed:
        return "none"
    # a mock-up's folder goes by the short key, `f85-mockup` (lead.md)
    mockups = sorted(
        (repo / ".softfield" / "cards" / f"{short_key(milestone)}-mockup").glob("*.html")
    )
    paths = ", ".join(p.relative_to(repo).as_posix() for p in after) or "none taken"
    mockup = ", ".join(p.relative_to(repo).as_posix() for p in mockups) or "none"
    listed = (folder / shots.LIST_FILE).relative_to(repo).as_posix()
    lost = f"; failed: {', '.join(failed)}" if failed else ""
    return f"after pictures: {paths} (what each is: {listed}){lost}; mock-up: {mockup}"


def _first_scope(s: Session, milestone: str, base: str) -> str:
    """What round 1 reads: the whole diff from ``base``, or, when commits of other work sit in
    the range (another milestone's merge, a terminal session's commit), this milestone's own
    commits one by one. The runner's own commits count for neither."""
    mine = _done_tickets(s.repo, milestone)
    own = []
    others = False
    for sha, subject, body in _commits(s.git, f"{base}..{s.git.main}"):
        if _is_runner_commit(subject):
            continue
        task = parse_trailers(body).get("Task")
        named = _named_in(subject, mine)
        tickets = [task] if task in mine else named
        if not tickets:
            others = True
            continue
        mixed = any(t not in {_short_id(m) for m in mine} for t in _TICKET_ID.findall(subject))
        own.append((sha, tickets, mixed))
    if not others:
        return f"Review the whole milestone diff: `git diff {base}..{s.git.main}`."
    lines = []
    for sha, tickets, mixed in own:
        line = f"- {', '.join(tickets)}: `git show {sha[:9]}`"
        if mixed:
            line += (
                f" (holds other tickets' work too: only {', '.join(tickets)} is this milestone's)"
            )
        lines.append(line)
    found = "\n".join(lines) or (
        "none by ticket id. A terminal session may have named the card instead: find them with"
        f" `git log -i --grep={milestone.split('-')[0]}`, review those, and say so in the report."
    )
    return (
        "Review this milestone's own commits: other work was committed in the same range, so"
        " the range's diff is not the milestone's. Read only these, and leave the other commits"
        " out. The milestone's commits:\n" + found
    )


PARKED = "parked"  # no stop: the review waits in the queue for Claude (F53 D1)


def _fix_held_by_the_week(s: Session, milestone: str) -> bool:
    """Whether a lead ticket of ``milestone`` is ready to run, its dependencies done, and the
    week's pace line passes it over now (ADR 44 item 6)."""
    protected = tuple(read_protected(s.repo))
    done = task_ids(s.tasks_dir("done"))
    held = [
        t
        for t in load_dir(s.tasks_dir("ready"), s.cfg.default_max_diff)
        if short_key(t.milestone) == short_key(milestone)
        and router.lead_only(t.agent, t.files, protected)
        and all(d in done for d in t.depends_on)
    ]
    if not held:
        return False
    at = now()
    return _passed_over(_windows_now(s, at), at) is not None


def _hand_over(s: Session, row: dispatch.Queued) -> None:
    """End the review's turn between rounds, its row done and no stop recorded: `due_reviews`
    makes it due again once its card's tickets are done, and it goes on from the next round."""
    s.running_row = None
    finish_row(s, row)
    close_session(s)


def review_milestone(
    cfg: Config,
    milestone: str,
    base: str,
    *,
    park: bool = False,
    run_now_from: frozenset[int] = frozenset(),
) -> str:
    """Run review rounds until a stop rule fires. Returns the stop reason. The review is a
    queued job (ADR 22 item 1): `runner run` queued it, else it is queued here, and its row
    is done with its last round's job once the loop stops (a restart's carries on).

    Claude's room is checked before each round, e2e run included. With ``park`` (`runner
    run`), a round Claude can't take now parks the review's row and returns PARKED: no stop
    is recorded, and it goes on from that round once the queue picks it again (F53 D1); so does
    a round a certain limit or an expired login stops half-way, its session resumed (F191 D4),
    and a round the owner skips (F416): no stop, no round counted, its row open. So does a round
    their Run this now stops, for a row of a project in ``run_now_from`` (those the run serves),
    or of this one alone when none is given.
    Also with ``park``, a round runs no queue of its own (F191 D7): one that leaves its card
    tickets in ready/ and no stop returns PARKED, its row done, and the main queue runs the
    fixes first among tickets (`review_job.under_review`); a last round's fixes run there in the
    board's order. Without ``park`` (`runner milestone`) there is no queue to go back to: it
    waits for the reset, and runs each round's fixes itself; a round whose lead fix the week
    holds returns PARKED too, its row done (F219 D3)."""
    s = open_session(cfg, f"review {milestone}")
    if park and s.project_id is not None:  # only with a queue to go back to (F416)
        s.run_now_from = run_now_from or frozenset({s.project_id})
    s.running_row = row = enqueue(s, REVIEW, milestone, review_reason(milestone))
    rounds = s.state.review_counts.setdefault(milestone, [])
    seen = s.state.finding_seen
    since = _last_round(s.git, milestone, len(rounds), base)
    stop = "not started"
    told = None
    for round_no in range(len(rounds) + 1, cfg.review_rounds + 1):
        if park and park_review(s, milestone):
            s.running_row = None
            close_session(s)
            return PARKED
        if not park:
            wait_for_room(s, "the review")
        s.log("")
        s.log(
            console.ticket_header(
                f"{milestone} review", f"round {round_no}/{cfg.review_rounds}", None
            )
        )
        s.log("The whole milestone diff." if round_no == 1 else "The fixes since the last round.")
        told = _new_round(s, milestone)
        e2e = _e2e(s)
        if not e2e.ok:
            stop = E2E_STOP
            (s.run_dir / "e2e.txt").write_text(e2e.output, encoding="utf-8")
            break
        shots.take(s.repo, milestone, base, s.log)  # ADR 40: for the owner's sign-off
        out = s.run_dir / f"review-{milestone}-r{round_no}.json"
        scope = (
            _first_scope(s, milestone, base) if round_no == 1 else _fix_scope(s, milestone, since)
        )
        project = project_checks(s.repo)
        # ADR 52 item 7: on Softfield the factory is the product
        template = prompts.REVIEW_FACTORY if stacks._is_softfield(s.repo) else prompts.REVIEW
        prompt = template.format(
            milestone=milestone,
            round=round_no,
            max_rounds=cfg.review_rounds,
            scope=scope,
            pictures=review_pictures(s.repo, milestone),
            tests=prompts.check_line(project),
            recurring=", ".join(recurring_for_claude(seen, milestone)) or "none",
            checkpoints=_checkpoint_list(s, milestone),
            answers=_record(s, idea_answers, s.cfg.project_name) or "none yet",
            out=out.relative_to(cfg.repo).as_posix(),
        )
        # F435 D3: after the format, so a brace in a reason breaks nothing
        prompt += prompts.dropped_lines(_record(s, memory.drops, s.cfg.project_name) or [])
        job = JobSpec(
            role="review",
            prompt=prompt + (_round_brief(milestone, told) if told else ""),
            timeout=cfg.review_timeout,
            edit=(ANY,),
            # ADR 28: its times and counts from the database, read-only
            commands=(*check_commands(project), *GIT_READ_COMMANDS, look.COMMAND, CHECK_TICKETS),
        )
        since = s.git.head()
        # under way: off the line's queue (f4-20); one signed off meanwhile stays done (F186 D1)
        if s.project_id is not None and not signed_off(s.repo, milestone):
            _record(s, metrics.upsert_milestone, s.project_id, milestone, status="review")
        name = f"{milestone}-review-r{round_no}"
        # a resumed round may have written its findings before it was stopped (F331)
        started = 0.0 if job_key(REVIEW, name) in s.state.interrupted else time.time()
        run = partial(call_claude, s, job, milestone, name, park=park)
        try:  # a limit or a lost login inside the round parks it too (F191 D4)
            if not park:  # no queue to go back to: a skip is answered `SKIP_NOT_HERE`
                run()
            elif skippable(s, run) is None:  # the owner skipped it (F416): put away, its row open
                # in the session report, as a parked job is, with its "skipped by you" note
                s.report.claude_runs.append(ClaudeRunRecord("review", name, 0.0, 0, 0, 0, False))
                s.running_row = None
                close_session(s)
                return PARKED
        except Parked:
            s.running_row = None
            close_session(s)
            return PARKED
        _bring_findings(s, out, started)
        try:
            round_ = parse_review(out)
        except ReviewFileError as exc:
            stop = f"review output unusable: {exc}"
            # its edits are the review's, not the session report's (F97's went in db8dcf40)
            claude_commit(s, f"{_round_subject(milestone, round_no)}, its findings unread")
            break
        record_findings(s, milestone, round_.findings, cfg.agent_for(job.role).id)
        _record_judging(s, milestone, round_)
        claude_commit(s, _round_subject(milestone, round_no))
        seen.update(update_seen(seen, round_))
        count = sum(f.holds_review for f in round_.findings)
        previous = rounds[-1] if rounds else None
        rounds.append(count)
        save_state(s.state, s.state_path)
        reason = stop_reason(
            round_no, round_, previous, seen, cfg.review_rounds, milestone=milestone
        )
        if park:  # the main queue runs the fixes (F191 D7): nothing here waits or sleeps
            if reason:
                stop = reason
                break
            if short_key(milestone) in _ticket_milestones(s.repo, "ready"):
                _hand_over(s, row)
                return PARKED
            continue
        # no round follows: a checkpoint reads this round's fixes, not the review (ADR 38)
        s.last_round = short_key(milestone) if reason else None
        restarted = work_queue(s, milestone=milestone)
        s.last_round = None
        if restarted:
            stop = RESTART
            break
        if reason:
            stop = reason
            break
        if _fix_held_by_the_week(s, milestone):
            # a round that reads no fixes is paid for twice: no stop, it goes on from the
            # next round once the fix is done (F219 D3)
            _hand_over(s, row)
            return PARKED
    if stop == "not started":  # no rounds left: a rerun after the owner decided something
        stop = s.state.review_stop.get(milestone, RESTART)
        if stop == RESTART:  # a restart with no round left would restart for ever
            stop = "review rounds used up"
    s.state.review_stop[milestone] = stop
    save_state(s.state, s.state_path)
    s.running_row = None
    if stop != RESTART:  # a restarted review goes on judging
        _rate_verdicts(s, milestone)
        finish_row(s, row)
    _write_metrics(s, milestone, base, rounds, stop)
    _record_review(s, milestone, len(rounds), told)
    runner_commit(s, f"runner: {milestone} review metrics")  # first: `_new_rounds` reads it
    close_session(s)  # which commits only a stray change
    if s.git.current_branch() != s.git.main:
        raise RunnerError(f"review loop ended off {s.git.main}")
    return stop
