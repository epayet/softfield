"""A review's sheet wherever it shows, on the card's page and its thread (F342 D1): its
Behind it gists, what the review caught, what the card cost, its ideas as plates, and the
thread's review section."""

import contextlib
import json
import re
import sqlite3
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from factory_dashboard import queries
from factory_dashboard.app import templates
from factory_dashboard.coming import GENERAL
from factory_dashboard.line import live_line
from factory_dashboard.markup import _to_html
from runner import memory, planner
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
    state: str  # "plant", "on its way", "planted", "refused"
    card: str | None  # the planted card's short key, else None
    said: str | None  # a refusal's words, else None
    sent: str | None = None  # F327: the plant's words when the owner changed them, else None
    gathered: bool = False  # F398: planted on a clean-up card, not on one of its own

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


def idea_vals(idea: Idea, ask: bool, *, build: bool = False) -> str:
    """The JSON ``hx-vals`` of an idea's Plant (``ask`` false) or Plant and ask the lead: a
    ``plant`` request whose value is ``{text, ask, area, from}`` (D4), to the idea's project.
    When ``build`` is true, the value also carries ``"build": true`` (D1).
    For a Simpler: line the value is ``{text, area, from}`` only (F398 D3)."""
    value: dict[str, object] = {
        "text": f"{idea.text} From {idea_source(idea)}.",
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
        source=idea_source(idea),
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


def asks_nothing(decisions: str) -> bool:
    """Whether a sheet's "Decisions waiting for you" starts "none", in any case (F216 D4): it
    shows no plate, on the card's page or its thread."""
    return re.match(r"none\b", decisions.strip(), re.I) is not None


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


def stored_sheet(signoff: str | None) -> dict[str, str] | None:
    """A milestone's stored sign-off sheet, its sections that are text; None before one."""
    if not signoff:
        return None
    return {k: v for k, v in json.loads(signoff).items() if isinstance(v, str)}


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
    now = next((g for g in grew if g.current), None)
    done = sum(1 for t in detail.tickets if t.mark == "done")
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

    # Developer roles with jobs but no dollars
    dev_rows = conn.execute(
        "SELECT 1 FROM jobs WHERE milestone_id = ? AND role = 'developer' LIMIT 1",
        (milestone_id,),
    ).fetchone()

    # Build list of (role, usd)
    spend: list[tuple[str, float]] = []
    seen_roles: set[str] = set()
    for r in rows:
        role = str(r["role"] or "")
        usd = float(r["total_cost"] or 0)
        spend.append((role, usd))
        seen_roles.add(role)

    # Add developer row if it has jobs but no dollars
    if dev_rows and "developer" not in seen_roles:
        spend.append(("developer", 0.0))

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
    plants in and whether it is planted, on its way or refused (D2, D3). Memory lines are
    not ideas: they are drawn as memory plates (``sheet_memories``)."""
    m = queries._milestone(conn, project, key)
    sheet = None if m is None else stored_sheet(m["signoff"])
    if sheet is None:
        return []

    ideas: list[Idea] = []
    n = 0
    factory: str | None = None  # looked up once, on the first factory idea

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
                # Simpler: lines always plant on the review's own project (D1).
                if planner.is_simpler(text):
                    # Area is product unless the review's project is the factory's.
                    if factory is None:
                        factory = _factory_project(conn, project)
                    area = "factory" if project == factory else "product"
                    target_project = project
                else:
                    # Area: product when the nearest bullet above starts with **Product
                    area = "product" if last_bullet.startswith("- **Product") else "factory"
                    # Project: product → the review's own; factory → the factory's own
                    if area == "factory" and factory is None:
                        factory = _factory_project(conn, project)
                    target_project = project if area == "product" else str(factory)
                ideas.append(
                    Idea(
                        id=f"{short_key(key)}/{n}",
                        text=text,
                        area=area,
                        project=target_project,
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


def _update_idea_state(idea: Idea, req: sqlite3.Row) -> Idea:
    """Update an idea's state based on a plant request, returning a new Idea."""
    idea = replace(idea, sent=_sent_words(idea, req))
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
    """Look up each idea's state from ``owner_requests`` of kind ``plant``,
    setting ``sent`` (the owner's own words) where they differ from the idea's text."""
    plants: dict[str, list[tuple[sqlite3.Row, dict[str, Any]]]] = {}
    for name in {idea.project for idea in ideas}:
        plants[name] = []
        for req in conn.execute(
            "SELECT r.* FROM owner_requests r JOIN projects p ON p.id = r.project_id"
            " WHERE p.name = ? AND r.kind = 'plant' ORDER BY r.id DESC",
            (name,),
        ):
            with contextlib.suppress(json.JSONDecodeError):
                value = json.loads(req["value"] or "{}")
                if isinstance(value, dict):
                    plants[name].append((req, value))

    def matching(idea: Idea) -> sqlite3.Row | None:
        """The latest request whose ``from`` is the idea's id, else the latest hand-made one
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


_SHEET = (  # what the owner acts on (F50 D2); the rest stays on the milestone page
    ("changed", "What changed"),
    ("how_to_test", "How to test"),
    ("decisions", "Decisions waiting for you"),
    ("along_the_way", "Decisions made along the way"),  # F216 D13
)


@dataclass(frozen=True)
class Review:
    """A card's written review on its page (F50 D2, D3): its sheet's sections, and whether
    the owner can sign it off now or a sign-off is on its way."""

    key: str  # the card's full key: the milestone page's and the signoff request's
    sections: list[tuple[str, str]]  # (heading, HTML from the lead's Markdown)
    ripe: bool
    signing_off: bool
    refused: str | None = None  # the runner's word on the last sign-off, the card still ripe
    ideas: list[str] = field(default_factory=list)  # its ideas as plates' HTML (F164 D4)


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
                "SELECT key, signoff FROM milestones WHERE project_id = ? AND signoff IS NOT NULL",
                (project_id,),
            ).fetchall()
            if short_key(r["key"]) == thread
        ),
        None,
    )
    if row is None:
        return None
    sheet = json.loads(row["signoff"])
    ideas = [idea_plate(i) for i in review_ideas(conn, project, row["key"])]
    memories = iter(sheet_memories(sheet, row["key"]))
    factory = _factory_project(conn, project)
    sections = [
        (
            heading,
            _to_html(
                sheet[key],
                memories=memories if key in _IDEA_SECTIONS else None,
                conn=conn,
                factory_project=factory,
            ),
        )
        for key, heading in _SHEET
        if isinstance(sheet.get(key), str)
        and sheet[key].strip()
        and not (key == "decisions" and asks_nothing(sheet[key]))  # F216 D4
    ]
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
    return Review(row["key"], sections, ripe, signing_off, refused, ideas)
