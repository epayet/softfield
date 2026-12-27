"""The lead's inline markdown as HTML (F342 D1). All of it is escaped."""

import re

from markupsafe import Markup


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
