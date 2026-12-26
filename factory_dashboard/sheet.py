"""A review's sheet wherever it shows, on the card's page and its thread (F342 D1): its
Behind it gists, what the review caught, what the card cost, its ideas as plates, and the
thread's review section."""

import contextlib
import json
import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime
from itertools import takewhile
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

from markupsafe import Markup

from factory_dashboard import queries
from factory_dashboard.app import templates
from factory_dashboard.coming import GENERAL
from factory_dashboard.line import live_line, rounding
from factory_dashboard.markup import _to_html
from runner import memory, metrics, planner
from runner.report import REPORT_START
from runner.requests import PLANT, TURN_DOWN, TURNED_DOWN
from runner.tasks import short_key

if TYPE_CHECKING:  # card.py imports this module
    from factory_dashboard.card import Grown, MilestoneDetail


@dataclass(frozen=True)
class Idea:
    """One idea from a review's sign-off sheet (D1, D2, D3)."""

    id: str
    text: str
    area: str  # "product" or "factory"
    project: str  # where it plants
    state: str  # "plant", "on its way", "planted", "refused", "turned down"
    card: str | None  # the planted card's short key, else None
    said: str | None  # a refusal's words, or a turn-down's why ("" when none), else None
    sent: str | None = None  # F327: the plant's words when the owner changed them, else None
    gathered: bool = False  # F398: planted on a clean-up card, not on one of its own
    lane: bool = False  # F380: its plant asked for the fast lane

    @property
    def is_simpler(self) -> bool:
        """Whether the runner gathers it on a clean-up card (F398 D3), wherever it is shown."""
        return planner.is_simpler(self.text)


REPORT_IDEA = "report-"  # a weekly report's idea's id: `report-2026-10-19/1` (F59 D7)


def idea_source(idea: Idea) -> str:
    """Where an idea comes from, as its plant's last line says it: ``F28's review``, or for a
    weekly report's ``the report of the week of 19 Oct`` (f59-04)."""
    origin = idea.id.split("/")[0]
    if origin.startswith(REPORT_IDEA):
        with contextlib.suppress(ValueError):
            monday = datetime.fromisoformat(origin.removeprefix(REPORT_IDEA))
            return f"the report of the week of {monday.day} {monday:%b}"
    return f"{origin.upper()}'s review"


def _source_line(idea: Idea) -> str:
    """What a planted idea's words end with: nothing for a review's, whose card says it in its
    header (F299 D5); which report for a report's, as no field does; which review for a
    Simpler: line's, as a clean-up card gathers several reviews' and its header names one."""
    said = idea.is_simpler or idea.id.startswith(REPORT_IDEA)
    return f" From {idea_source(idea)}." if said else ""


def idea_vals(idea: Idea, ask: bool, *, build: bool = False) -> str:
    """The JSON ``hx-vals`` of an idea's Plant (``ask`` false) or Plant and ask the lead: a
    ``plant`` request whose value is ``{text, ask, area, from}`` (D4), to the idea's project.
    When ``build`` is true, the value also carries ``"build": true`` (D1).
    For a Simpler: line the value is ``{text, area, from}`` only (F398 D3)."""
    value: dict[str, object] = {
        "text": idea.text + _source_line(idea),
        "area": idea.area,
        "from": idea.id,
    }
    if not idea.is_simpler:
        value["ask"] = ask
        if build:
            value["build"] = True
    return json.dumps({"kind": "plant", "project": idea.project, "value": value})


def idea_plate(idea: Idea) -> str:
    """The idea drawn as a plate (``_partials/idea.html``), as HTML."""
    return templates.get_template("_partials/idea.html").render(
        idea=idea,
        source_line=_source_line(idea),
        vals_plant=idea_vals(idea, False),
        vals_ask=idea_vals(idea, True),
        vals_build=idea_vals(idea, True, build=True),
    )


_IDEA_SECTIONS = (  # a sheet's sections, in reading order, that hold quoted lines
    "changed",
    "how_to_test",
    "decisions",
    "what_next",
    "later",
    "lessons",
    "clogged",
)


def sheet_memories(sheet: dict[str, Any], key: str) -> list[memory.Suggestion]:
    """The memory lines in a sheet's sections, in reading order, numbered ``<key>/r<n>``."""
    text = "\n".join(str(sheet.get(k) or "") for k in _IDEA_SECTIONS)
    return memory.suggestions(text, short_key(key))


def _quoted(line: str) -> bool:
    return line.strip().startswith(">")


def _unquoted(text: str | None) -> str:
    """``text`` without its quoted lines: the thread draws each in its own fold (F261 D8)."""
    return "\n".join(line for line in (text or "").split("\n") if not _quoted(line))


def asks_nothing(decisions: str) -> bool:
    """Whether a sheet's "Decisions waiting for you" starts "none", in any case, a bullet or
    not (F216 D4): it shows no plate, on the card's page or its thread."""
    return re.match(r"(?:- )?none\b", decisions.strip(), re.I) is not None


_ITEM = re.compile(r"(- |\d+\. )")


def _items(text: str | None) -> int | None:
    """How many top-level bullets or numbered steps ``text`` holds; None when it isn't in
    bullets (D9: then a fold shows its name alone)."""
    count = sum(1 for line in (text or "").splitlines() if _ITEM.match(line))
    return count or None


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


_CAUGHT_WORDS = (  # an outcome's words in the gist, in the gist's order
    ("fixed", "fixed", "fixed"),
    ("ticket", "for a ticket", "for tickets"),
    ("for you", "for you", "for you"),
    ("left", "left as it is", "left as they are"),
)


@dataclass(frozen=True)
class Gists:
    """The Behind it folds' one-line gists, counted or derived by the page (F216 D9); "" for
    a fold that shows its name alone."""

    later: str
    caught: str
    lessons: str
    clogged: str
    cost: str
    grew: str
    tickets: str
    runs: str
    meant: str


def stored_sheet(signoff: str | None) -> dict[str, Any] | None:
    """A milestone's stored sign-off sheet; None before one. The last section was stored with
    the runner's numbers block that follows it, so each is cut where that block starts."""
    if not signoff:
        return None
    sheet = cast(dict[str, Any], json.loads(signoff))
    return {
        key: said.split(REPORT_START)[0].rstrip() if isinstance(said, str) else said
        for key, said in sheet.items()
    }


def gists(detail: "MilestoneDetail", grew: "list[Grown]") -> Gists:
    sheet = detail.signoff or {}
    later = _items(sheet.get("later"))
    lessons = _items(sheet.get("lessons"))
    clogged = _items(sheet.get("clogged"))
    caught = ""
    if detail.caught:
        counts = [
            (sum(1 for c in detail.caught if c.outcome == outcome), one, many)
            for outcome, one, many in _CAUGHT_WORDS
        ]
        caught = f"{len(detail.caught)}: " + ", ".join(
            f"{n} {one if n == 1 else many}" for n, one, many in counts if n
        )
    cost = ""
    if detail.spend:
        cost = f"${sum(s.usd for s in detail.spend):,.2f}"
        review = next((s for s in detail.spend if s.label == _ROLE_LABELS["review"]), None)
        if review is not None:
            cost += f", of which the review ${review.usd:,.2f}"
    if detail.code:  # F296 D4: the net only, in the rules' ink
        net = queries.net_lines(detail.code[0] - detail.code[1])
        code = Markup('<span class="code">code {}</span>').format(net)
        cost = Markup(" · ").join([cost, code]) if cost else code
    now = next((g for g in grew if g.current), None)
    done = sum(1 for t in detail.tickets if t.mark == "done")
    tally, _ = done_when_tally(sheet.get("done_check", ""))
    return Gists(
        later=_plural(later, "point", "points") if later else "",
        caught=caught,
        lessons=str(lessons) if lessons else "",
        clogged=(f"{clogged}, with its fix" if clogged == 1 else f"{clogged}, each with its fix")
        if clogged
        else "",
        cost=cost,
        grew=" · ".join(x for x in (now.name, now.when) if x) if now else "",
        tickets=f"{done} of {len(detail.tickets)} done" if detail.tickets else "",
        runs=str(len(detail.runs)) if detail.runs else "",
        meant=f"Done when: {tally}" if tally else "",  # F301 D3
    )


@dataclass(frozen=True)
class CaughtRow:
    """One finding from a milestone's review: its severity, summary, and what happened."""

    severity: str
    summary: str
    outcome: str


@dataclass(frozen=True)
class SpendRow:
    """One row of a milestone's spend by role: label, dollars, and share of the largest."""

    label: str
    usd: float
    share: float


_SEVERITY_ORDER = {"blocking": 0, "should-fix": 1, "nit": 2}

_ROLE_LABELS: dict[str, str] = {
    "review": "The review",
    "escalation": "The lead finishing a developer's ticket",
    "planner": "Planning",
    "lead-ticket": "The lead's tickets",
    "direction": "Directions for developers",
    "checkpoint": "Checkpoints",
    "pre-review": "Copilot's pre-reviews",
}


def _outcome(finding: sqlite3.Row) -> str:
    """The outcome word for a finding, per D11."""
    if finding["resolved"]:
        return "fixed"
    route = str(finding["route"] or "")
    if route == "report":
        return "left"
    if route in ("local", "later", "backlog"):
        return "ticket"
    if route == "adr":
        return "for you"
    return "left"


def _caught(conn: sqlite3.Connection, milestone_id: int) -> list[CaughtRow]:
    """The milestone's findings, ordered by severity then key (D11)."""
    rows = conn.execute(
        "SELECT severity, summary, route, resolved, key FROM findings"
        " WHERE milestone_id = ? ORDER BY severity, key",
        (milestone_id,),
    ).fetchall()

    def _sev_key(r: sqlite3.Row) -> tuple[int, str]:
        return (_SEVERITY_ORDER.get(r["severity"], 99), r["key"])

    found: list[sqlite3.Row] = sorted(rows, key=_sev_key)
    return [
        CaughtRow(
            severity=str(r["severity"] or ""),
            summary=str(r["summary"] or ""),
            outcome=_outcome(r),
        )
        for r in found
    ]


def _spend_label(role: str) -> str:
    """The plain label for a job role (D10)."""
    label = _ROLE_LABELS.get(role, role)
    if role == "developer":
        return "Developers, on your GPU"
    return label


def _milestone_spend(conn: sqlite3.Connection, milestone_id: int) -> list[SpendRow]:
    """The milestone's dollars by role, largest first, with share (D10)."""
    rows = conn.execute(
        "SELECT j.role, sum(j.cost_usd) as total_cost"
        " FROM jobs j WHERE j.milestone_id = ?"
        " GROUP BY j.role",
        (milestone_id,),
    ).fetchall()

    # Build list of (role, usd)
    spend: list[tuple[str, float]] = []
    for r in rows:
        role = str(r["role"] or "")
        usd = float(r["total_cost"] or 0)
        spend.append((role, usd))

    # Sort by dollars descending
    spend.sort(key=lambda x: -x[1])

    # Compute share
    max_usd = spend[0][1] if spend else 0.0
    if max_usd == 0:
        return []

    return [
        SpendRow(
            label=_spend_label(role),
            usd=round(usd, 2),
            share=round(usd / max_usd, 2),
        )
        for role, usd in spend
    ]


def _factory_project(conn: sqlite3.Connection, review_project: str) -> str:
    """The factory's own project: the registered project whose repo folder holds the
    factory's code (``runner/loop.py`` and ``factory_dashboard/app.py``); the review's
    own project when no such project exists."""
    try:
        rows = conn.execute("SELECT repo, name FROM projects").fetchall()
    except Exception:
        return review_project
    for row in rows:
        repo = row["repo"]
        if not repo:
            continue
        with contextlib.suppress(Exception):
            p = Path(repo)
            if (
                p.is_dir()
                and (p / "runner" / "loop.py").is_file()
                and (p / "factory_dashboard" / "app.py").is_file()
            ):
                return str(row["name"])
    return review_project


def _normalise_idea_text(text: str) -> str:
    """Whitespace collapsed, one final full stop dropped."""
    norm = re.sub(r"\s+", " ", text).strip()
    return norm[:-1] if norm.endswith(".") else norm


def _same_text(idea_text: str, request_text: str) -> bool:
    """Whether a plant request's text is the idea's (a request may add to it); an idea with
    no text once normalised matches no request."""
    norm_idea = _normalise_idea_text(idea_text)
    return bool(norm_idea) and _normalise_idea_text(request_text).startswith(norm_idea)


def review_ideas(
    conn: sqlite3.Connection,
    project: str,
    key: str,
) -> list[Idea]:
    """The review's ideas from its stored sign-off sheet, each with its area, the project it
    plants in and whether it is planted, on its way, refused (D2, D3) or turned down
    (F357 D2). Memory lines are not ideas: they are drawn as memory plates (``sheet_memories``)."""
    m = queries._milestone(conn, project, key)
    sheet = None if m is None else stored_sheet(m["signoff"])
    if sheet is None:
        return []

    ideas: list[Idea] = []
    n = 0
    factory = _factory_project(conn, project)

    for section_key in _IDEA_SECTIONS:
        section_text = sheet.get(section_key, "")
        if not section_text:
            continue
        last_bullet = ""  # the nearest bullet above, in this section only (D2)
        for line in section_text.split("\n"):
            stripped = line.strip()
            if stripped.startswith("- "):
                last_bullet = stripped
                continue
            if stripped.startswith(">") and len(stripped) > 1:
                n += 1
                text = stripped[1:].strip()
                if memory.suggestions(stripped, ""):
                    continue  # a memory line: a plate of its own, never an idea
                # A Simpler: line names the review's own project's code, whatever bullet it
                # sits under (F377 D1); any other line goes by the nearest bullet above.
                if planner.is_simpler(text):
                    product = project != factory
                else:
                    product = last_bullet.startswith("- **Product")
                ideas.append(
                    Idea(
                        id=f"{short_key(key)}/{n}",
                        text=text,
                        area="product" if product else "factory",
                        project=project if product else factory,
                        state="plant",
                        card=None,
                        said=None,
                    )
                )

    return _update_idea_states(conn, ideas)


def _sent_words(idea: Idea, req: sqlite3.Row) -> str | None:
    """The plant's words without its "From <key>'s review" line (any dots), when
    they differ from the idea's text under ``_normalise_idea_text`` (F327 D1, D2); else None."""
    try:
        value = json.loads(req["value"] or "{}")
    except json.JSONDecodeError:
        return None
    text = value.get("text") if isinstance(value, dict) else None
    if not isinstance(text, str):
        return None
    source = re.escape(idea_source(idea))
    # Wherever it stands: the owner may write on after it (M19's idea 2, request 1986).
    words = re.sub(rf"\s*From {source}[.…]*", "", text, flags=re.IGNORECASE).strip()
    if not words or _normalise_idea_text(words) == _normalise_idea_text(idea.text):
        return None
    return words


def _why(req: sqlite3.Row) -> str:
    """A turn-down's ``why``; "" when it gives none."""
    try:
        value = json.loads(req["value"] or "{}")
    except json.JSONDecodeError:
        return ""
    why = value.get("why") if isinstance(value, dict) else None
    return why if isinstance(why, str) else ""


def _update_idea_state(idea: Idea, req: sqlite3.Row) -> Idea:
    """Update an idea's state based on its latest request, returning a new Idea."""
    if req["kind"] == TURN_DOWN:
        state = "on its way" if req["done"] is None else "turned down"
        return replace(idea, state=state, said=_why(req))
    idea = replace(idea, sent=_sent_words(idea, req), lane=planner.lanes(req["value"]))
    if req["done"] is None:
        return replace(idea, state="on its way")
    result = str(req["result"] or "")
    if result.startswith("planted "):
        card_path = result[len("planted ") :]
        # a Simpler: line planted before F398 has a card of its own: it was never gathered
        gathered = f"-{planner.slug(planner.CLEAN_UPS)}" in card_path
        card = short_key(Path(card_path).stem)
        return replace(idea, state="planted", card=card, gathered=gathered)
    return replace(idea, state="refused", said=result)


def _update_idea_states(conn: sqlite3.Connection, ideas: list[Idea]) -> list[Idea]:
    """Look up each idea's state from the latest of its ``plant`` and ``turn_down``
    ``owner_requests``, setting ``sent`` (the owner's own words) where a plant's differ from
    the idea's text. A refused turn-down changes nothing."""
    plants: dict[str, list[tuple[sqlite3.Row, dict[str, Any]]]] = {}
    turns: dict[str, list[sqlite3.Row]] = {}
    for name in {idea.project for idea in ideas}:
        plants[name] = []
        turns[name] = []
        for req in conn.execute(
            "SELECT r.* FROM owner_requests r JOIN projects p ON p.id = r.project_id"
            " WHERE p.name = ? AND r.kind IN (?, ?) ORDER BY r.id DESC",
            (name, PLANT, TURN_DOWN),
        ):
            if req["kind"] == TURN_DOWN:
                if req["done"] is None or req["result"] == TURNED_DOWN:
                    turns[name].append(req)
                continue
            with contextlib.suppress(json.JSONDecodeError):
                value = json.loads(req["value"] or "{}")
                if isinstance(value, dict):
                    plants[name].append((req, value))

    def matching(idea: Idea) -> sqlite3.Row | None:
        """The later of the idea's plant and its turn-down, by request id."""
        turned = next((r for r in turns[idea.project] if r["subject"] == idea.id), None)
        found = [r for r in (planting(idea), turned) if r is not None]
        return max(found, key=lambda r: int(r["id"]), default=None)

    def planting(idea: Idea) -> sqlite3.Row | None:
        """The latest plant whose ``from`` is the idea's id, else the latest hand-made one
        (no ``from``) whose text is the idea's: a press of another idea never counts (D3)."""
        found = plants[idea.project]
        return next((r for r, v in found if v.get("from") == idea.id), None) or next(
            (
                r
                for r, v in found
                if not v.get("from") and _same_text(idea.text, str(v.get("text") or ""))
            ),
            None,
        )

    return [_update_idea_state(i, req) if (req := matching(i)) else i for i in ideas]


def _plain(line: str) -> str:
    """One line of the lead's Markdown as words: no list marker, link, emphasis or code marks."""
    line = re.sub(r"^\s*(?:[-*] |\d+\. |#+ |> )", "", line)
    line = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", line)
    line = re.sub(r"(?<!\w)(\*\*|__|\*|_)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", line)
    return line.replace("`", "").strip()


def _in_short(sheet: dict[str, Any]) -> str:
    """The ``in_short`` section, or the first sentence of ``changed`` (F261 D3), which may run
    over wrapped lines."""
    own = sheet.get("in_short", "")
    if own.strip():
        return " ".join(_plain(line) for line in own.splitlines() if line.strip())
    changed = _unquoted(sheet.get("changed")).strip()
    first, *rest = [line.strip() for line in changed.splitlines()] or [""]
    wrapped = takewhile(lambda line: line and not _ITEM.match(line), rest)
    return re.split(r"(?<=\.) ", _plain(" ".join([first, *wrapped])), maxsplit=1)[0]


_DONE_LABELS = ("met", "your check", "not yet")
_DONE_LINE = re.compile(rf"- \*\*({'|'.join(_DONE_LABELS)}):?\*\*:?\s*(.*)", re.I)


def _done_check(text: str) -> tuple[list[tuple[int, str]], list[tuple[str, str]]]:
    """``done_check``'s bullets counted by their first label, as (count, label), and its Your
    check and Not yet lines as (label, words) (F261 D2)."""
    lines: list[tuple[str, str]] = []
    for line in text.splitlines():
        if found := _DONE_LINE.match(line):
            lines.append((found[1].lower(), found[2]))
        elif lines and line.startswith(" "):  # a wrapped line of the bullet above
            lines[-1] = (lines[-1][0], f"{lines[-1][1]} {line.strip()}")
    counts = [(sum(1 for label, _ in lines if label == name), name) for name in _DONE_LABELS]
    return (
        [(n, name) for n, name in counts if n],
        [(label.capitalize(), _plain(words)) for label, words in lines if label != "met"],
    )


def done_when_tally(text: str) -> tuple[str, list[str]]:
    """``done_check`` as the card's page says it: its tally, "4 met · 2 your check", and its
    Not yet lines as plain words (F301 D2, D3)."""
    counts, checks = _done_check(text)
    return (
        " · ".join(f"{n} {name}" for n, name in counts),
        [words for label, words in checks if label == "Not yet"],
    )


def _review_gist(sheet: dict[str, Any], cost: bool, done_check: str) -> str:
    """What the card's page holds, for the link to the whole review (F261 D2, D4, D6, D7)."""
    along = _items(sheet.get("along_the_way"))
    parts = [
        "Done when, line by line" if done_check.strip() else "",
        _plural(along, "decision", "decisions") + " made along the way" if along else "",
        "what it cost" if cost else "",
    ]
    return " · ".join(part for part in parts if part)


@dataclass(frozen=True)
class Review:
    """A card's written review on its thread, as one short plate (F50 D2, D3, F261 D2), and
    whether the owner can sign it off now or a sign-off is on its way."""

    key: str  # the card's full key: the milestone page's and the signoff request's
    round_no: int | None  # the latest round number; None before a round
    round_text: str  # the lead's round Markdown; "" when there is no round
    asked: list[dict[str, str]]  # owner's messages since last review: [{at, text}]
    decisions: str  # HTML of what waits for the owner; "" when nothing does
    in_short: str
    changed: str  # HTML; "" when no changed content
    changed_items: int | None  # bullet count of changed; None when no changed content
    not_yet: list[str]  # Not yet lines from done_check, as plain words; [] when none
    how_to_test: str  # HTML; "" for a sheet without it
    steps: int | None  # None when How to test isn't in steps
    ideas: list[str]  # its ideas as plates' HTML (F164 D4)
    memories: str  # HTML of every memory suggestion's plate (F261 D8); "" with none
    lessons: str  # HTML of the lessons, without quoted lines; "" with none
    lessons_gist: str  # the "Lessons and memory" fold's count
    gist: str  # what the card's page holds
    ripe: bool
    signing_off: bool
    refused: str | None  # the runner's word on the last sign-off, the card still ripe
    round_plate: "RoundPlate | None"  # None when not in a round


@dataclass(frozen=True)
class RoundPlate:
    """What stands where Sign off was while a card is in a round (F65 D7)."""

    step: str  # the lit step: Approved, Building or Review
    approved_at: str | None  # the latest approval's time, as stored
    tickets: list[tuple[str, str]]  # ready, running or blocked: (ticket, state)
    dropping: bool  # Drop this round is on its way


def _round_plate(
    conn: sqlite3.Connection, project: str, project_id: int, key: str, now: datetime
) -> RoundPlate | None:
    """The card's round plate; None when it is in no round or is signed off."""
    thread = short_key(key)
    approved, reviewing = rounding(conn, project, now)
    status = conn.execute(
        "SELECT status FROM milestones WHERE project_id = ? AND key = ?", (project_id, key)
    ).fetchone()["status"]
    tickets = [
        (r["ticket"], r["state"])
        for r in conn.execute(
            "SELECT t.ticket, t.state FROM tickets t JOIN milestones m ON m.id = t.milestone_id"
            " WHERE m.project_id = ? AND m.key = ? AND t.state IN ('ready', 'running', 'blocked')"
            " ORDER BY t.id",
            (project_id, key),
        )
    ]
    # a blocked ticket keeps the card off To sign off too, so the plate stays, with its Drop
    if tickets:
        step = "Building"
    elif thread in approved:  # before a review still due: Drop can stop this one
        step = "Approved"
    elif status == metrics.REVIEW_DUE or thread in reviewing:
        step = "Review"
    else:
        return None
    if status == "done":
        return None
    approval = conn.execute(
        "SELECT created FROM owner_requests WHERE project_id = ? AND kind = 'approve_plan'"
        " AND subject = ? ORDER BY id DESC LIMIT 1",
        (project_id, thread),
    ).fetchone()
    dropping = conn.execute(
        "SELECT 1 FROM owner_requests WHERE project_id = ? AND kind = 'set_aside'"
        " AND subject = ? AND value = 'round' AND done IS NULL",
        (project_id, thread),
    ).fetchone()
    return RoundPlate(
        step=step,
        approved_at=approval["created"] if approval else None,
        tickets=tickets,
        dropping=dropping is not None,
    )


def _lessons_gist(
    conn: sqlite3.Connection, suggested: list[memory.Suggestion], lessons: int | None
) -> str:
    """The suggestions that wait for the owner, waiting or refused; with none, the lessons."""
    states = [memory.state(conn, s) for s in suggested]
    waiting = sum(1 for s in states if s == memory.WAITING or s.startswith(memory.REFUSED))
    if waiting:
        return f"{waiting} to keep or drop"
    return _plural(lessons, "lesson", "lessons") if lessons else ""


def _review(
    conn: sqlite3.Connection, project: str, project_id: int, thread: str, now: datetime
) -> Review | None:
    """The card's review once its sign-off sheet is stored; None before."""
    if thread == GENERAL:
        return None
    row = next(
        (
            r
            for r in conn.execute(
                "SELECT id, key, signoff FROM milestones"
                " WHERE project_id = ? AND signoff IS NOT NULL",
                (project_id,),
            ).fetchall()
            if short_key(r["key"]) == thread
        ),
        None,
    )
    if row is None or (sheet := stored_sheet(row["signoff"])) is None:
        return None
    ideas = [idea_plate(i) for i in review_ideas(conn, project, row["key"])]
    factory = _factory_project(conn, project)
    html = {
        key: _to_html(_unquoted(sheet.get(key)))
        for key in ("changed", "how_to_test", "decisions", "lessons")
    }
    suggested = sheet_memories(sheet, row["key"])
    quoted = [
        line
        for k in _IDEA_SECTIONS
        for line in str(sheet.get(k) or "").splitlines()
        if memory.suggestions(line, "")
    ]
    plates = _to_html(
        "\n".join(quoted), memories=iter(suggested), conn=conn, factory_project=factory
    )
    ripe = any(m["key"] == row["key"] for m in live_line(conn, project, now)["field"]["ripe"])
    last = conn.execute(
        "SELECT done, result FROM owner_requests WHERE project_id = ? AND kind = 'signoff'"
        " AND subject IN (?, ?) ORDER BY id DESC LIMIT 1",
        (project_id, row["key"], thread),
    ).fetchone()
    signing_off = last is not None and last["done"] is None
    # a done sign-off on a card still ripe was refused (a dirty main, tickets left): its word
    # stays under the button after a reload (F50 D3)
    refused = last["result"] if last is not None and last["done"] and ripe else None
    done_check = sheet.get("done_check", "")
    _, not_yet = done_when_tally(done_check)
    round_plate = _round_plate(conn, project, project_id, row["key"], now)
    return Review(
        key=row["key"],
        round_no=sheet.get("round_no"),
        round_text=_to_html(sheet.get("round")),  # not among sheet_memories' sections
        asked=sheet.get("asked", []),
        decisions="" if asks_nothing(sheet.get("decisions", "")) else html["decisions"],  # F216 D4
        in_short=_in_short(sheet),
        changed=html["changed"],
        changed_items=_items(sheet.get("changed")),
        not_yet=not_yet,
        how_to_test=html["how_to_test"],
        steps=_items(sheet.get("how_to_test")),
        ideas=ideas,
        memories=plates,
        lessons=html["lessons"],
        lessons_gist=_lessons_gist(conn, suggested, _items(sheet.get("lessons"))),
        gist=_review_gist(sheet, bool(_milestone_spend(conn, row["id"])), done_check),
        ripe=ripe,
        signing_off=signing_off,
        refused=refused,
        round_plate=round_plate,
    )
