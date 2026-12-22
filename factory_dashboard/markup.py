"""The lead's text as HTML: inline markdown, and lists and plates where a sheet quotes a line
(F342 D1). All of it is escaped."""

import re
import sqlite3
from collections.abc import Iterator
from typing import TYPE_CHECKING

from markupsafe import Markup

from runner import memory

if TYPE_CHECKING:
    from factory_dashboard.sheet import Idea


def inline_html(text: str) -> Markup:
    """Escape *text* and render inline markdown: `` `code` ``, `` **bold** `` and
    `` [text](url) ``.

    Code blocks are protected: bold and links are not applied inside them.
    Quotes in http/https URLs are percent-encoded to prevent attribute breaking.
    Non-http/https links become plain text.
    """
    escaped = text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    # Extract code blocks first so bold and links don't apply inside them.
    code_blocks: list[str] = []

    def _replace_code(m: re.Match[str]) -> str:
        code_blocks.append(m.group(1))
        return f"\x00CODE_{len(code_blocks) - 1}\x00"

    escaped = re.sub(r"`([^`]+)`", _replace_code, escaped)

    if not escaped.strip():
        for i, block in enumerate(code_blocks):
            escaped = escaped.replace(f"\x00CODE_{i}\x00", f"<code>{block}</code>")
        return Markup(escaped)  # noqa: S704

    # Links: http/https only become <a>; others become plain text
    def _replace_link(m: re.Match[str]) -> str:
        link_text = m.group(1)
        url = m.group(2)
        if url.startswith(("http://", "https://")):
            safe_url = url.replace('"', "%22")
            return f'<a href="{safe_url}">{link_text}</a>'
        return link_text

    # a url may hold one level of brackets, as a Wikipedia address does
    escaped = re.sub(r"\[([^\]]+)\]\(((?:[^()]|\([^()]*\))+)\)", _replace_link, escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escaped)
    # *Who.*, as "Decisions made along the way" ends each choice (F216 D2)
    escaped = re.sub(r"(?<![*\w])\*(?=\S)([^*]+?)(?<=\S)\*(?![*\w])", r"<em>\1</em>", escaped)
    # Restore code blocks.
    for i, block in enumerate(code_blocks):
        escaped = escaped.replace(f"\x00CODE_{i}\x00", f"<code>{block}</code>")
    return Markup(escaped)  # noqa: S704


def _inline_markup(text: str) -> str:
    """Process inline markdown in *text* (called by ``_to_html`` per line)."""
    return str(inline_html(text))


def _to_html(
    text: str | None,
    ideas: "Iterator[Idea] | None" = None,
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
    # milestones and sheet import this module
    from factory_dashboard.milestones import memory_plate
    from factory_dashboard.sheet import idea_plate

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
