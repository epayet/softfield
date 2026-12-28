"""What a card's files say: its doc's header, title and sections, whether it is signed off, its
review's sign-off sheet, and its tickets with their runner footers. It imports only git and the
tickets (`runner.gitops`, `runner.tasks`), so any module can read it."""

import re
import textwrap
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import yaml

from runner.gitops import Git, GitError
from runner.tasks import (
    BUGS,
    STOPPED,
    TaskError,
    full_key,
    milestone_file,
    milestone_key,
    short_key,
    split_frontmatter,
)

_FOOTER_RE = re.compile(r"# --- runner ---\n(.*?)```", re.DOTALL)
_TOKENS_RE = re.compile(r"^tokens: (\d+)\b", re.MULTILINE)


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


def _commit_time(repo: Path, ref: str) -> datetime | None:
    try:
        return datetime.fromisoformat(Git(repo).run("log", "-1", "--format=%cI", ref).strip())
    except GitError:
        return None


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
_ORIGINS = ("owner", "review", "lead", "projects", "report")


@dataclass(frozen=True)
class Card:
    state: str
    reserve: bool = False  # the owner's fast lane (ADR 34, ADR 35): may use Claude's reserve
    origin: str = "owner"  # one of ``_ORIGINS``; a card with no field is the owner's
    origin_from: str = ""  # a review's card key, `F286`, or a report's Monday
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


WAITS = "waits for "
# A ticket in one of these isn't built yet; one set aside in later/ isn't part of the build.
_BUILDING = ("ready", *STOPPED)


def merge_card(done: Path, ticket: str) -> str | None:
    """The full key of a merged ticket's milestone, from its file in ``done``."""
    try:
        text = (done / f"{ticket}.md").read_text(encoding="utf-8")
        meta, _ = split_frontmatter(text)
        return milestone_key(meta.get("milestone"))
    except (OSError, TaskError, yaml.YAMLError, UnicodeDecodeError):
        return None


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
