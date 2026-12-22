"""The lead's text as HTML (``factory_dashboard/markup.py``)."""

import re


def test_to_html_numbered_becomes_ol():
    """``1. x`` lines become ``<ol><li>x</li>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("1. First step\n2. Second step\n3. Third step")
    assert "<ol>" in result
    assert "<li>First step</li>" in result
    assert "<li>Second step</li>" in result
    assert "<li>Third step</li>" in result
    assert "</ol>" in result


def test_to_html_nested_bullet_becomes_nested_ul():
    """An indented ``- x`` under a bullet becomes a nested ``<ul>`` inside the parent's ``<li>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top level\n  - Nested item\n- Another top")
    assert "<ul>" in result
    # Should have two <ul> tags (outer and nested)
    assert result.count("<ul>") == 2
    # Nested <ul> sits inside the parent's <li>, not between </li> and <ul>
    assert "<li>Top level<ul>" in result
    assert "<li>Nested item</li>" in result
    assert "<li>Another top</li>" in result


def test_to_html_bold_works_everywhere():
    """`` **x** `` becomes ``<strong>x</strong>`` in paragraphs and list items."""
    from factory_dashboard.markup import _to_html

    # In a paragraph
    result = _to_html("This is **bold** text.")
    assert "<strong>bold</strong>" in result

    # In a list item
    result2 = _to_html("- Item with **bold**")
    assert "<strong>bold</strong>" in result2


def test_to_html_inline_code():
    """`` `x` `` becomes ``<code>x</code>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("Use `run_order` for the list.")
    assert "<code>run_order</code>" in result


def test_to_html_http_link_becomes_anchor():
    """``[text](https://x)`` becomes a link."""
    from factory_dashboard.markup import _to_html

    result = _to_html("See [ADR 1](https://example.com/adr1).")
    assert '<a href="https://example.com/adr1">ADR 1</a>' in result


def test_to_html_non_http_link_becomes_text():
    """``[text](../sessions/x.md)`` and ``[text](javascript:x)`` become text alone."""
    from factory_dashboard.markup import _to_html

    result1 = _to_html("See [session](../sessions/1.md).")
    assert "session" in result1
    assert "href=" not in result1

    result2 = _to_html("Run [this](javascript:alert(1)).")
    assert "this" in result2
    assert "href=" not in result2


def test_to_html_script_stays_escaped():
    """``<script>`` in the sheet's text still comes out escaped, inside ``code`` too."""
    from factory_dashboard.markup import _to_html

    result = _to_html("Run <script>alert(1)</script>.")
    assert "&lt;script&gt;" in result
    assert "<script>" not in result

    result2 = _to_html("Use ``<script>`` in code.")
    assert "&lt;script&gt;" in result2


def test_to_html_ideas_still_work():
    """With ``ideas``, quoted lines become idea plates in place."""
    from factory_dashboard.markup import _to_html
    from factory_dashboard.milestones import Idea

    ideas = iter(
        [
            Idea(
                id="f1/1",
                text="Idea one",
                area="factory",
                project="coucou",
                state="plant",
                card=None,
                said=None,
            )
        ]
    )
    result = _to_html("- Before\n> Idea text\n- After", ideas=ideas)
    assert "Idea one" in result
    assert "&gt;" not in result


def test_to_html_mixed_numbered_and_bullets():
    """A bullet between numbered items closes the <ol>, creates a <ul>, then reopens <ol>.
    Output has balanced, well-formed tags checked on the full string."""
    from factory_dashboard.markup import _to_html

    result = _to_html("1. First\n- Bullet\n2. Second")
    # Bullet closes <ol>, creates <ul>, then <ol> reopens
    first_ol_close = result.rindex("</ol>", 0, result.index("<ul>"))
    ul_open = result.index("<ul>")
    second_ol_open = result.index("<ol>", ul_open)
    assert first_ol_close < ul_open < second_ol_open, (
        f"<ul> must be between two </ol> and <ol>; got: {result}"
    )
    assert result.count("<ol>") == 2
    assert result.count("</ol>") == 2
    assert result.count("<ul>") == 1
    assert result.count("</ul>") == 1
    assert "<li>First</li>" in result
    assert "<li>Bullet</li>" in result
    assert "<li>Second</li>" in result


def test_to_html_inline_code_and_bold_together():
    """`` `code` `` and `` **bold** `` work together in one line."""
    from factory_dashboard.markup import _to_html

    result = _to_html("Use **`run_order`** for the list.")
    assert "<strong>" in result
    assert "<code>run_order</code>" in result


def test_to_html_link_with_bold_and_code():
    """Links work alongside bold and code."""
    from factory_dashboard.markup import _to_html

    result = _to_html("See **`ADR 1`** at [link](https://example.com).")
    assert "<strong>" in result
    assert "<code>ADR 1</code>" in result
    assert '<a href="https://example.com">link</a>' in result


def test_to_html_consecutive_indented_bullets_nest_in_one_ul():
    """Two or more consecutive indented bullets under a bullet all sit in one nested
    <ul>, which is inside the parent's <li>."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top\n  - Nested 1\n  - Nested 2\n- Another top")
    # Nested <ul> must be inside the first <li> (opens before, closes after).
    first_li_end = result.index("</li>")
    ul_open = result.index("<ul>")
    ul_close = result.index("</ul>")
    assert ul_open < first_li_end, f"nested <ul> must open inside parent <li>; got: {result}"
    assert ul_close > first_li_end, f"nested </ul> must close after parent </li>; got: {result}"
    # Both nested items are inside the nested <ul>
    nested_1_start = result.index("Nested 1")
    nested_2_start = result.index("Nested 2")
    assert ul_open < nested_1_start < ul_close
    assert ul_open < nested_2_start < ul_close
    # Exactly one nested <ul>
    assert result.count("<ul>") == 2
    assert result.count("</ul>") == 2
    # Second top-level item is after </ul>
    after_nested = result[ul_close + len("</ul>") :]
    assert "<li>Another top</li>" in after_nested


def test_to_html_three_consecutive_indented_bullets_in_one_ul():
    """Three consecutive indented bullets under a bullet all sit in one nested <ul>."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top\n  - A\n  - B\n  - C\n- Bottom")
    assert result.count("<ul>") == 2
    assert result.count("</ul>") == 2
    # All three nested items are inside the single nested <ul>
    ul_open = result.index("<ul>")
    ul_close = result.index("</ul>")  # first </ul> closes the nested <ul>
    for item in ("A", "B", "C"):
        pos = result.index(item)
        assert ul_open < pos < ul_close, f"{item} not inside nested <ul>: {result}"
    # Bottom is after the nested </ul> but before the outer </ul>
    after_nested = result[ul_close + len("</ul>") :]
    assert "<li>Bottom</li>" in after_nested


def test_to_html_url_with_quote_does_not_break_href():
    """A url containing \\\" never produces an attribute other than href; it is encoded."""
    from factory_dashboard.markup import _to_html

    result = _to_html('See [link](https://a\\"onmouseover="y).')
    # The href must only contain the url with encoded quotes (backslash preserved)
    assert 'href="https://a\\%22onmouseover=%22y"' in result
    # onmouseover= is inside the URL string, not a separate attribute
    href_match = re.search(r'href="([^"]*)"', result)
    assert href_match
    url = href_match.group(1)
    # The URL should not have an unencoded quote that breaks the attribute
    assert url.count("%22") == 2, f"Expected 2 encoded quotes in URL, got: {url}"


def test_to_html_code_is_protected_from_bold_and_links():
    """Text inside `` `code` `` isn't turned into bold or links."""
    from factory_dashboard.markup import _to_html

    # Bold inside code should not be applied
    result = _to_html("Use **`bold inside code`** here.")
    assert "<code>bold inside code</code>" in result
    # The word "bold" inside code should not be wrapped in <strong>
    code_start = result.index("<code>")
    code_end = result.index("</code>") + len("</code>")
    code_content = result[code_start:code_end]
    assert "<strong>" not in code_content, f"bold should not be applied inside code: {code_content}"

    # Link inside code should not be applied
    result2 = _to_html("See [`link`](https://example.com) here.")
    assert "<code>link</code>" in result2
    code_start2 = result2.index("<code>")
    code_end2 = result2.index("</code>") + len("</code>")
    code_content2 = result2[code_start2:code_end2]
    assert "href=" not in code_content2, f"link should not be applied inside code: {code_content2}"


def test_to_html_nested_list_inside_parent_li():
    """A nested ``<ul>`` sits inside its parent's ``<li>``, not between ``</li>`` and ``<ul>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top\n  - A\n  - B\n- Bottom")
    assert result == "<ul><li>Top<ul><li>A</li><li>B</li></ul></li><li>Bottom</li></ul>"


def test_to_html_nested_list_ends_text():
    """A nested list that ends the text closes ``</ul></li>`` before the outer ``</ul>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top\n  - A\n  - B")
    assert result == "<ul><li>Top<ul><li>A</li><li>B</li></ul></li></ul>"


def test_to_html_nested_list_followed_by_plain_line():
    """A nested list followed by a plain line closes ``</ul></li>`` before the outer ``</ul>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top\n  - A\n  - B\nplain text")
    assert result == "<ul><li>Top<ul><li>A</li><li>B</li></ul></li></ul><p>plain text</p>"


def test_to_html_plain_line_after_simple_bullet():
    """``- a\nplain`` gives ``<ul><li>a</li></ul><p>plain</p>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- a\nplain")
    assert result == "<ul><li>a</li></ul><p>plain</p>"


def test_to_html_plain_line_after_numbered_list():
    """``1. a\nplain`` gives ``<ol><li>a</li></ol><p>plain</p>``."""
    from factory_dashboard.markup import _to_html

    result = _to_html("1. a\nplain")
    assert result == "<ol><li>a</li></ol><p>plain</p>"


def test_to_html_blank_line_closes_list():
    """A blank line after a list still closes it."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- a\n\nplain")
    assert result == "<ul><li>a</li></ul><p>plain</p>"


def test_to_html_numbered_and_bullet_whole_string():
    """``1. a``, ``- b``, ``2. c`` produces balanced tags on the full string."""
    from factory_dashboard.markup import _to_html

    result = _to_html("1. a\n- b\n2. c")
    assert result == "<ol><li>a</li></ol><ul><li>b</li></ul><ol><li>c</li></ol>"


def test_to_html_url_with_quote():
    """A URL with a ``\\\"`` is encoded and the whole string is correct."""
    from factory_dashboard.markup import _to_html

    result = _to_html('See [link](https://a\\"onmouseover="y).')
    assert result == '<p>See <a href="https://a\\%22onmouseover=%22y">link</a>.</p>'


def test_to_html_nested_bullet_then_numbered():
    """A nested bullet followed by a numbered item closes the nested list before the
    numbered one starts, checked on the full string."""
    from factory_dashboard.markup import _to_html

    result = _to_html("- Top\n  - A\n1. n")
    assert result == "<ul><li>Top<ul><li>A</li></ul></li></ul><ol><li>n</li></ol>"


def test_to_html_a_bullet_under_a_step_sits_inside_the_step():
    """F216 review: a bullet indented under a numbered step nests in the step's ``<li>``,
    and the steps stay one ``<ol>``, so the next one isn't numbered 1 again."""
    from factory_dashboard.markup import _to_html

    result = _to_html("1. Open it\n   - a detail\n2. Then this")
    assert result == "<ol><li>Open it<ul><li>a detail</li></ul></li><li>Then this</li></ol>"


def test_to_html_a_wrapped_step_stays_one_step():
    """F216 review: m12's How to test, as stored, wraps a step on indented lines; they are
    the step's text, and the steps after it stay in the same list."""
    from factory_dashboard.markup import _to_html

    text = (
        "1. On your phone, open Me.\n"
        "2. Tap **COASTER RANKER**: the train runs under the letters\n"
        "   (each one jumps), loops and leaves.\n"
        "3. Tap the title again."
    )
    assert _to_html(text) == (
        "<ol><li>On your phone, open Me.</li><li>Tap <strong>COASTER RANKER</strong>: the"
        " train runs under the letters (each one jumps), loops and leaves.</li>"
        "<li>Tap the title again.</li></ol>"
    )


def test_to_html_uneven_indents_still_nest_inside_an_li():
    """F216 review: a dedent to an indent no list has opens a list in the open item, never
    a stray ``</li>``."""
    from factory_dashboard.markup import _to_html

    assert _to_html("- a\n    - deep\n  - mid\n- c") == (
        "<ul><li>a<ul><li>deep</li></ul><ul><li>mid</li></ul></li><li>c</li></ul>"
    )


def test_to_html_a_link_keeps_brackets_in_its_url():
    """F216 review: ``(…)`` inside a url stays in the href."""
    from factory_dashboard.markup import _to_html

    assert _to_html("[x](https://e.com/a_(b)) here") == (
        '<p><a href="https://e.com/a_(b)">x</a> here</p>'
    )


def test_to_html_single_stars_are_emphasis_as_d2_ends_a_choice():
    from factory_dashboard.markup import _to_html

    assert _to_html("- **Kept it.** Why. *The review.*") == (
        "<ul><li><strong>Kept it.</strong> Why. <em>The review.</em></li></ul>"
    )
    # a lone star, or stars inside a word or a sum, stay as they are
    assert _to_html("2 * 3 * 4, a*b*c") == "<p>2 * 3 * 4, a*b*c</p>"


def test_inline_html_code_becomes_code_tag():
    from factory_dashboard.markup import inline_html

    result = inline_html("`git show x`")
    assert "<code>git show x</code>" in str(result)


def test_inline_html_bold_becomes_strong():
    from factory_dashboard.markup import inline_html

    result = inline_html("**x**")
    assert "<strong>x</strong>" in str(result)


def test_inline_html_http_link_becomes_anchor():
    from factory_dashboard.markup import inline_html

    result = inline_html("[a](https://x)")
    assert '<a href="https://x">a</a>' in str(result)


def test_inline_html_non_http_link_becomes_text():
    from factory_dashboard.markup import inline_html

    result1 = inline_html("[a](javascript:x)")
    assert "a" in str(result1)
    assert "href=" not in str(result1)

    result2 = inline_html("[a](../x.md)")
    assert "a" in str(result2)
    assert "href=" not in str(result2)


def test_inline_html_script_is_escaped():
    from factory_dashboard.markup import inline_html

    result = inline_html("<script>")
    assert "&lt;script&gt;" in str(result)
    assert "<script>" not in str(result)


def test_inline_html_code_inside_backticks_is_escaped():
    from factory_dashboard.markup import inline_html

    result = inline_html("`<b>`")
    assert "<code>&lt;b&gt;</code>" in str(result)


def test_inline_html_stars_inside_backticks_stay_as_typed():
    from factory_dashboard.markup import inline_html

    result = inline_html("`**not from the code**`")
    assert "<code>" in str(result)
    code_match = re.search(r"<code>(.*?)</code>", str(result), re.S)
    assert code_match
    assert "**" in code_match.group(1)
