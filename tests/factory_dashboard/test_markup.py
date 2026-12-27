"""The lead's text as HTML (``factory_dashboard/markup.py``)."""

import re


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
