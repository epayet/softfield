"""An idea's plate, a memory line's plate and the lead's text that holds them: lists, and plates
where a sheet quotes a line (F342 D1). All of it is escaped."""

import json
import re
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from typing import Any
from urllib.parse import quote

from markupsafe import Markup, escape

from factory_dashboard import queries
from factory_dashboard.compare import compare
from factory_dashboard.markup import inline_html
from factory_dashboard.web import Db, templates
from runner import memory, planner, requests
from runner.planner import GENERAL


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


def report_name(monday: str) -> str:
    """``the report of the week of 19 Oct``; "" when ``monday`` is no date."""
    try:
        day = date.fromisoformat(monday)
    except ValueError:
        return ""
    return f"the report of the week of {day.day} {day:%b}"


def idea_source(idea: Idea) -> str:
    """Where an idea comes from, as a Simpler: line's plant says it: ``F28's review``, or for a
    weekly report's ``the report of the week of 19 Oct`` (f59-04)."""
    origin = idea.id.split("/")[0]
    if origin.startswith(REPORT_IDEA) and (name := report_name(origin.removeprefix(REPORT_IDEA))):
        return name
    return f"{origin.upper()}'s review"


def _source_line(idea: Idea) -> str:
    """What a planted idea's words end with: its source for a Simpler: line, as a clean-up card
    gathers several and its header names one; nothing else, as the card's header says it
    (F299 D5, F456 D8)."""
    return f" From {idea_source(idea)}." if idea.is_simpler else ""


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
        gather=planner.GATHER,
    )


def memory_vals(suggestion: memory.Suggestion, keep: bool, factory_project: str) -> str:
    """The JSON ``hx-vals`` of a memory Keep (``keep`` true) or Drop: a ``remember`` request
    whose value is ``{keep, verb, scope, text, old}`` (D3), to the factory's project for its
    own scopes, else to the named project."""
    value = {
        "keep": keep,
        "verb": suggestion.verb,
        "scope": suggestion.scope,
        "text": suggestion.text,
        "old": suggestion.old,
    }
    return json.dumps(
        {
            "kind": memory.REMEMBER,
            "subject": suggestion.id,
            "project": factory_project
            if suggestion.scope in memory.OWN_FILES
            else suggestion.scope,
            "value": json.dumps(value),
        }
    )


def _memory_file(scope: str) -> str:
    """The file a scope writes, as the plate's tag names it."""
    if scope in memory.OWN_FILES:
        return memory.OWN_FILES[scope]
    return "project.md"


def ask_thread(source: str) -> str:
    """The thread an Ask the lead goes to: a reply's (``<thread>/m<n>``) thread, a card's own
    thread for a review's, and ``general`` for the backfill's and a report's."""
    if source == "backfill" or source.startswith("report-"):
        return "general"
    if found := memory.THREAD_SOURCE.fullmatch(source):
        return found[1]
    return source


def _asked_state(conn: Db, suggestion: memory.Suggestion) -> tuple[str | None, str]:
    """Whether the owner already asked the lead about this suggestion (F180-20 D16): the first
    words of the value's ``text`` from the latest open ``plan_message`` request whose value's
    ``about`` is the suggestion's id, and the thread it went to. Returns ``(None, "")`` when
    nothing was asked."""
    row = conn.execute(
        "SELECT value FROM owner_requests "
        "WHERE kind = ? AND done IS NULL "
        "AND json_extract(value, '$.about') = ? "
        "ORDER BY id DESC LIMIT 1",
        (requests.PLAN_MESSAGE, suggestion.id),
    ).fetchone()
    if row is None:
        return None, ""
    try:
        value = json.loads(row[0])
    except json.JSONDecodeError, TypeError:
        return None, ""
    text = value.get("text", "")
    if not text:
        return None, ""
    # The text starts with the quoted line ("> ...\\n\\n"), then the owner's words.
    # Skip the quoted prefix to get the owner's first words.
    lines = text.split("\n")
    first_words = ""
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("> "):
            first_words = stripped
            break
    if not first_words:
        return None, ""
    return first_words, ask_thread(suggestion.source)


_CARD_WORDS = re.compile(r"([a-z]+\d+)'s (review|thread)", re.I)
_REPORT_WORDS = re.compile(r"the report of (\d{4}-\d{2}-\d{2})")


def _only_one(rows: list[Any]) -> Any | None:
    """The first of the (key, project) ``rows`` when they are all one project's, else None:
    a key is unique per project only, and a link never guesses which."""
    return rows[0] if len({row[1] for row in rows}) == 1 else None


def _thread_href(thread: str, project: str) -> str:
    return f"/planning/{quote(thread)}?project={quote(project)}"


def _source_href(conn: Db, words: str, project: str | None, message: int | None) -> str | None:
    """The page "from <words>" names, None when there is none or it can't be told."""
    if found := _REPORT_WORDS.fullmatch(words):
        return f"/reports/{found[1]}"
    card = _CARD_WORDS.fullmatch(words)
    if card is None and words != "the general thread":
        return None
    key = card[1].lower() if card else GENERAL
    if card and card[2].lower() == "review":
        row = _only_one(
            conn.execute(
                "SELECT m.key, p.name FROM milestones m JOIN projects p ON p.id = m.project_id"
                " WHERE (m.key = ? OR m.key LIKE ?) AND p.name = coalesce(?, p.name)"
                " ORDER BY m.id",
                (key, f"{key}-%", project),
            ).fetchall()
        )
        return f"/milestones/{quote(row[0])}?project={quote(row[1])}" if row else None
    if message is not None:
        row = conn.execute(
            "SELECT t.card, p.name FROM planner_messages m"
            " JOIN planner_threads t ON t.id = m.thread_id"
            " JOIN projects p ON p.id = t.project_id WHERE m.id = ? AND t.card = ?",
            (message, key),
        ).fetchone()
        return _thread_href(key, row[1]) if row else None
    if card is None:  # every project has a general thread: the file's own, else the factory's
        owner = project or queries._factory_project(conn, "")
        return _thread_href(GENERAL, owner) if owner else None
    row = _only_one(
        conn.execute(
            "SELECT t.card, p.name FROM planner_threads t JOIN projects p ON p.id = t.project_id"
            " WHERE t.card = ? AND p.name = coalesce(?, p.name)",
            (key, project),
        ).fetchall()
    )
    return _thread_href(key, row[1]) if row else None


def source_link(conn: Db, words: str, project: str | None, message: int | None = None) -> Markup:
    """A memory line's "from <words>" (``memory.source_words``) as HTML, linked to the review,
    thread or report it names, else plain. ``project``: the one whose project.md holds the
    line; None (the owner's own files, a plate) links only a key that one project has.
    ``message``: a plate's thread message, which names its project exactly."""
    said = f"from {words}"
    href = _source_href(conn, words, project, message)
    return Markup('<a href="{}">{}</a>').format(href, said) if href else escape(said)


def _plate_lines(
    conn: Db, suggestion: memory.Suggestion, state: str
) -> tuple[Markup | None, Markup | None, str]:
    """A plate's "Now" words, its "Would become" words, and why the old line can't be found
    (F436 D4, D6). All empty for a Remember, and for a kept or dropped one, whose file has
    moved on."""
    if suggestion.verb == "remember" or state in (memory.KEPT, memory.DROPPED):
        return None, None, ""
    change = suggestion.verb == "change"
    new = memory.bare(suggestion.text)  # as the runner writes it
    try:
        line = memory.current_line(conn, suggestion)
    except memory.Refused as exc:
        start = Markup("<del>{} …</del>").format(inline_html(memory.bare(suggestion.old)))
        return start, inline_html(new) if change else None, str(exc)
    now, becomes = compare(line, new)  # a Forget's new line is empty
    return now, becomes if change else None, ""


def memory_plate(
    suggestion: memory.Suggestion,
    state: str,
    factory_project: str,
    conn: Db,
    *,
    link_source: bool = False,
) -> str:
    """The memory suggestion drawn as a plate (``_partials/memory_line.html``), as HTML.
    ``link_source``: when True, ``from_html`` is a link; when False, plain words."""
    asked_text, asked_thread = _asked_state(conn, suggestion)
    thread = ask_thread(suggestion.source)
    ask_project = factory_project if suggestion.scope in memory.OWN_FILES else suggestion.scope
    said = memory.THREAD_SOURCE.fullmatch(suggestion.source)
    words = memory.source_words(suggestion.source)
    from_html = (
        source_link(conn, words, None, int(said[2]) if said else None)
        if link_source
        else escape(f"from {words}")
    )
    now_html, next_html, lost = _plate_lines(conn, suggestion, state)
    return templates.get_template("_partials/memory_line.html").render(
        now_html=now_html,
        next_html=next_html,
        lost=lost,
        memory=suggestion,
        text_html=inline_html(suggestion.text),
        old_html=inline_html(suggestion.old),
        state=state,
        why=memory.drop_reason(conn, suggestion),
        refused=state.startswith(memory.REFUSED),
        file=_memory_file(suggestion.scope),
        from_html=from_html,
        vals_keep=memory_vals(suggestion, True, factory_project),
        vals_drop=memory_vals(suggestion, False, factory_project),
        asked_text=asked_text,
        asked_thread=asked_thread,
        thread=thread,
        ask_project=ask_project,
    )


def _to_html(
    text: str | None,
    ideas: Iterator[Idea] | None = None,
    memories: Iterator[memory.Suggestion] | None = None,
    *,
    conn: sqlite3.Connection | None = None,
    factory_project: str | None = None,
) -> str:
    """Turn ``1. x`` numbered lines into ``<ol>``, an indented ``- x`` under a bullet into a
    nested ``<ul>``, `` **x** `` into ``<strong>x</strong>``, `` `x` `` into ``<code>x</code>``,
    and ``[text](url)`` into links (http/https only). With *ideas*, each
    quoted line (``> …``) is drawn in place as the next idea's plate (F164 D5); with none
    left it stays a plain line. With *memories*, memory lines are drawn as memory plates."""
    if text is None:
        return ""
    out: list[str] = []
    # the lists open now, outermost first: their tag and indent; each has an <li> open, and
    # a deeper list sits inside its parent's open <li>
    open_lists: list[tuple[str, int]] = []

    def close(deeper_than: int = -1) -> None:
        while open_lists and open_lists[-1][1] > deeper_than:
            out.append(f"</li></{open_lists.pop()[0]}>")

    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith(">") and len(stripped) > 1:
            if memory.suggestions(stripped, ""):
                # a memory line is a plate where the quote stood, never an idea
                if memories is not None and (ms := next(memories, None)) is not None:
                    close()
                    if conn is None:
                        raise AssertionError("conn is required for memory plates")
                    state = memory.state(conn, ms)
                    out.append(memory_plate(ms, state, factory_project or "", conn))
                    continue
            elif ideas is not None and (idea := next(ideas, None)) is not None:
                close()
                out.append(idea_plate(idea))
                continue
        item = _LIST_LINE.match(line)
        if item:
            indent, tag = len(item["indent"]), "ol" if item["number"] else "ul"
            close(indent)
            if open_lists and open_lists[-1] == (tag, indent):
                out.append("</li>")  # the next item of the same list
            else:
                if open_lists and open_lists[-1][1] == indent:  # a bullet after a step
                    close(indent - 1)
                out.append(f"<{tag}>")
                open_lists.append((tag, indent))
            out.append(f"<li>{inline_html(item['text'])}")
        elif stripped and open_lists and line[:1].isspace():
            out.append(f" {inline_html(stripped)}")  # an item's text, wrapped
        else:
            close()
            if stripped:
                out.append(f"<p>{inline_html(stripped)}</p>")
    close()
    return "".join(out)


# a bullet or a numbered step, at any indent (D12)
_LIST_LINE = re.compile(r"^(?P<indent>[ \t]*)(?:- |(?P<number>\d+)\.[ \t]+)(?P<text>.*)$")
