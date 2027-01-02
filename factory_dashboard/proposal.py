"""A proposal's review page (f6-08) and the mock-up route: ``/planning/{thread}/proposals/{id}``
and ``/planning/mockups/{thread}/{path}``. What the thread page shares with them stays in
``planning``."""

import json
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse

from factory_dashboard.bar import render
from factory_dashboard.coming import _card_titles, _writing, reply_line
from factory_dashboard.merges import (
    Names,
    _adr_titles,
    _known_cards,
    _merge_words,
    _text_with_links,
)
from factory_dashboard.overview import running_jobs
from factory_dashboard.planning import (
    _ADR_NUMBER,
    _MOCKUP_RE,
    _adr_waits,
    _resolve_mockup_path,
    desk,
    desk_trail,
    waiting_for_you,
)
from factory_dashboard.queries import _repo
from factory_dashboard.thread_proposals import _KIND_COLOR, _has_proposals, _proposals, _standing
from factory_dashboard.web import Db, Now, Project
from runner import metrics
from runner.approvals import plan_clash
from runner.planner import KINDS, draft, plan_changes
from runner.tasks import split_frontmatter

router = APIRouter()


@router.get("/planning/mockups/{thread}/{path:path}", response_class=HTMLResponse)
def mockup_file(thread: str, path: str, conn: Db, project: Project) -> HTMLResponse:
    """A mock-up's file from the card's plan branch (``planner.draft``), for a sandboxed
    ``<iframe>``; anything outside ``.softfield/cards/*-mockup/`` is 404. Its CSP sandboxes it
    when opened on its own too: an origin of its own, so it can't post to ``/requests``."""
    repo = _repo(conn, project)
    content = draft(repo, thread, path) if repo and _MOCKUP_RE.fullmatch(path) else None
    if content is None:
        raise HTTPException(404, "no such mock-up")
    return HTMLResponse(
        content.decode("utf-8", errors="replace"),
        headers={"Content-Security-Policy": "sandbox allow-scripts"},
    )


@dataclass(frozen=True)
class PlanChange:
    path: str
    word: str  # "added", "changed", "set aside" or "removed"
    text: str | None  # from the plan branch, through ``draft``; None when gone or not a draft
    who: str = ""  # a ticket's builder, lead or developer (F31 D8); "" for another file
    difficulty: str = ""  # a ticket's difficulty, as its frontmatter gives it


def _plan_clash(repo: Path | None, thread: str, kind: str) -> str | None:
    """What to press when a ``plan`` or ``replan``'s branch clashes with main (F139-F1): its
    diff would be everything since it left main, so it shows in place of the changes."""
    return plan_clash(repo, thread) if repo is not None and kind in ("plan", "replan") else None


def _plan_changes(repo: Path | None, thread: str, kind: str) -> list[PlanChange]:
    """What approving a ``plan`` or ``replan`` changes (f6-24), each with its text from the
    branch; none for another kind, with no plan branch, or one that clashes (``_plan_clash``)."""
    if repo is None or kind not in ("plan", "replan") or _plan_clash(repo, thread, kind):
        return []
    found = []
    for change in plan_changes(repo, thread):
        content = draft(repo, thread, change.source) if change.source else None
        text = content.decode("utf-8", errors="replace") if content is not None else None
        found.append(PlanChange(change.path, change.word, text, *_who(change.path, text)))
    return found


# F73 D6: Refresh against main is Send back with these words, so the owner types nothing
REFRESH_WORDS = (
    "Check this against main as it is now: renumber what is taken, drop what is done or gone,"
    " and update the tickets."
)

_WORD_COLOR = {"added": "--good", "changed": "--a7"}  # set aside and removed: --muted (D8)


def _who(path: str, text: str | None) -> tuple[str, str]:
    """A ticket's builder and difficulty from its frontmatter (F31 D8); ("", "") for any other
    file, or a ticket that won't read."""
    if text is None or not path.startswith(".softfield/tasks/"):
        return "", ""
    try:
        meta, _ = split_frontmatter(text)
    except ValueError, yaml.YAMLError:
        return "", ""
    agent = meta.get("agent") or "developer"
    who = "lead" if agent == "lead" else "developer"
    difficulty = meta.get("difficulty")
    return who, str(difficulty) if isinstance(difficulty, int) else ""


def _kind_of(point: dict[str, Any]) -> str:
    """What the point asks of the owner; one without a ``kind`` goes with ``attention``."""
    kind = point.get("kind")
    return str(kind) if kind in KINDS else "attention"


def _by_kind(points: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """F67 D3: information first, then what needs a look, then the choices, each by ``n``. A
    proposal from before kinds keeps the lead's order."""
    if not any(p.get("kind") in KINDS for p in points):
        return points
    return sorted(points, key=lambda p: (KINDS.index(_kind_of(p)), p["n"]))


def _point_links(point: dict[str, Any], q: str, names: Names) -> dict[str, Any]:
    """A key point with its title and text as linked HTML (``title_html`` and ``text_html``)."""
    linked: dict[str, Any] = {}
    if point.get("title"):
        linked["title_html"] = _text_with_links(str(point["title"]), q, names)
    if point.get("text"):
        linked["text_html"] = _text_with_links(str(point["text"]), q, names)
    return {**point, **linked}


@router.get("/planning/{thread}/proposals/{id}", response_class=HTMLResponse)
def proposal_review(
    request: Request, thread: str, id: str, conn: Db, project: Project, now: Now
) -> HTMLResponse:
    """A proposal's review page: its key points, agreed by default, with Comment… on each,
    and Send back, Accept ADR, Approve plan or Plant it."""
    project_id = metrics.find_project(conn, project)
    proposal = None if project_id is None else metrics.find_proposal(conn, project_id, thread, id)
    if project_id is None or proposal is None:
        raise HTTPException(404, "no such proposal")
    rows = conn.execute(
        "SELECT m.* FROM planner_messages m JOIN planner_threads t ON t.id = m.thread_id"
        " WHERE t.project_id = ? AND t.card = ? ORDER BY m.id",
        (project_id, thread),
    ).fetchall()
    lead = [r for r in rows if r["author"] == "lead" and _has_proposals(r["proposals"])]
    listed = [p for p in json.loads(lead[-1]["proposals"]) if isinstance(p, dict)] if lead else []
    kind = str(proposal.get("kind") or "")
    key_points = proposal.get("key_points")
    listed_points = key_points if isinstance(key_points, list) else []
    points = _by_kind([p for p in listed_points if isinstance(p, dict)])
    number = _ADR_NUMBER.match(str(proposal.get("path") or ""))
    path = str(proposal.get("path") or "")
    repo = _repo(conn, project)
    q = f"?project={project}" if project else ""
    names = Names(
        _card_titles(conn, project_id),
        _known_cards(repo) or set(),
        {
            r["ticket"]
            for r in conn.execute(
                "SELECT ticket FROM tickets WHERE project_id = ?", (project_id,)
            ).fetchall()
        },
        _adr_titles(repo),
    )
    points = _by_kind([_point_links(p, q, names) for p in listed_points if isinstance(p, dict)])
    adr_number: str | None = None
    if number:
        if path.startswith("docs/adr/"):
            if repo is not None:
                main_path = repo / path
                if main_path.exists():
                    adr_number = str(int(number[1]))
        else:
            adr_number = str(int(number[1]))
    resolved = _resolve_mockup_path(path) if path else None
    mockup: str | None = None
    mockup_gone: str | None = None
    if resolved is not None:
        content = draft(repo, thread, resolved) if repo else None
        if content is not None:
            mockup = f"/planning/mockups/{thread}/{resolved}"
        else:
            mockup_gone = path
    accepting = frozenset(
        int(r["value"])
        for r in metrics.open_requests(conn, project_id)
        if r["kind"] == "accept_adr"
        and r["subject"] == thread
        and str(r["value"] or "").isascii()
        and str(r["value"] or "").isdigit()
    )
    waits = _adr_waits(repo, listed, accepting)
    archived = conn.execute(
        "SELECT archived FROM planner_threads WHERE project_id = ? AND card = ?",
        (project_id, thread),
    ).fetchone()
    setting_aside = conn.execute(
        "SELECT 1 FROM owner_requests WHERE project_id = ? AND kind = 'archive' AND subject = ?"
        " AND value = 'on' AND done IS NULL",
        (project_id, thread),
    ).fetchone()
    drafted = (now - datetime.fromisoformat(lead[-1]["at"])).days if lead else 0
    waiting = waiting_for_you(desk(conn, project, now))
    standing = _standing(conn, project_id, thread, proposal, lead, _known_cards(repo))
    # F308 D3: a note joins the reply until the lead starts writing it (F267 D2), taken or not
    writing_now = standing.sent is not None and thread == _writing(
        reply_line(conn, project, now, [j for j in running_jobs(conn, project, now) if j.live])
    )
    return render(
        request,
        conn,
        project,
        "proposal.html",
        {
            "active": "/planning",
            "q": q,
            "adr_on_its_way": (
                ", ".join(str(n) for n in sorted(accepting))
                if accepting and not waits and _adr_waits(repo, listed)
                else ""
            ),
            "thread": thread,
            "proposal": proposal,
            "tldr": _text_with_links(str(proposal.get("tldr") or ""), q, names),
            "kind": kind,
            "color": _KIND_COLOR.get(kind, "--ink-2"),
            "key_points": points,
            "kinded": any(p.get("kind") in KINDS for p in points),
            "kind_of": _kind_of,
            "proposals": _proposals(conn, project_id, thread, rows, _known_cards(repo)),
            "adr_number": adr_number,
            "merge": _merge_words(proposal),
            "mockup": mockup,
            "mockup_gone": mockup_gone,
            "adr_waits": waits,
            "changes": _plan_changes(repo, thread, kind),
            "clash": _plan_clash(repo, thread, kind),
            "word_color": _WORD_COLOR,
            "standing": standing,
            "writing_now": writing_now,
            "trail": desk_trail(waiting, request.url.path),
            "planning_count": len(waiting),
            "archived": bool(archived and archived["archived"]),
            "setting_aside": setting_aside is not None,
            "drafted_days": drafted,
            "refresh_words": REFRESH_WORDS,
        },
    )
