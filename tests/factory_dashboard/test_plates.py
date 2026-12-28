"""An idea's plate, a memory line's plate and the lead's text that holds them
(``factory_dashboard/plates.py``)."""

import html
import json
import re
from pathlib import Path

import pytest

from factory_dashboard import plates, sheet
from runner import memory, metrics
from tests.factory_dashboard.conftest import MACHINE, PROJECT
from tests.factory_dashboard.test_card import _make_milestone_with_lessons
from tests.factory_dashboard.test_sheet import _IDEA, _SIMPLER, _idea_buttons


def test_a_sheet_whose_lessons_hold_a_remember_shows_one_memory_plate(db_path):
    """A sheet whose lessons hold \"> Remember (you): Keep a replan ticket
    after any chain of moves.\" shows one memory plate with Keep and Drop, and no
    Plant idea for it."""
    from factory_dashboard.plates import _to_html
    from factory_dashboard.sheet import review_ideas, sheet_memories

    lessons = (
        "- The replan after the first two moves corrected five of the later tickets.\n"
        "> Remember (you): Keep a replan ticket after any chain of moves.\n"
    )
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        ideas = review_ideas(conn, PROJECT, "f1")
        assert len(ideas) == 0, "memory lines should not appear as ideas"

        memories = sheet_memories({"lessons": lessons}, "f1")
        assert len(memories) == 1
        mem = memories[0]
        assert mem.verb == "remember"
        assert mem.scope == "you"
        assert "Keep a replan ticket" in mem.text

        html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        assert 'class="idea memory"' in html, "memory plate not rendered"
        assert 'class="verb"' in html, "verb not in tag"
        assert _button_labels(html) == [
            "Remember",
            "Edit",
            "Cancel",
            "Ask the lead",
            "Send",
            "Cancel",
            "Drop it",
        ]
        # No idea plate for the memory line
        assert 'class="idea factory"' not in html
        assert 'class="idea product"' not in html
        # On a review the "from …" is plain words, not a link
        from_span = re.search(r'<span class="from">(.*?)</span>', html, re.S)
        assert from_span, "from span not found"
        assert "<a href=" not in from_span[1], "from should not be a link on a review"
        assert "from F1&#39;s review" in from_span[1]
    finally:
        conn.close()


def _button_labels(plate: str) -> list[str]:
    """Every button's whole text, in the order drawn."""
    return [" ".join(t.split()) for t in re.findall(r"<button\b[^>]*>(.*?)</button>", plate, re.S)]


@pytest.fixture
def owned(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """This machine's folder, with an owner.md of the test's own; the file."""
    folder = tmp_path / "machine"
    folder.mkdir()
    (folder / "factory.toml").write_text(MACHINE.read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(folder / "factory.toml"))
    path = folder / "owner.md"
    path.write_text(
        "- **CPU temperature:** about 90 °C is accepted.\n"
        "- the old words, and more after them\n"
        "- **Planning sessions:** start by hand\n",
        encoding="utf-8",
    )
    return path


@pytest.mark.parametrize("refused", [False, True], ids=["waiting", "refused"])
@pytest.mark.parametrize(
    ("line", "label", "editable"),
    [
        ("> Remember (you): answer from the code", "Remember", True),
        ("> Forget (you): CPU temperature", "Forget", False),
        ("> Change (you): the old words → the new words", "Use the new line", True),
    ],
    ids=["remember", "forget", "change"],
)
def test_a_memory_plates_buttons_read_its_verb_or_use_the_new_line(
    db_path, owned, line, label, editable, refused
):
    """F180-18, F436 D5: the main button reads the verb, a Change's "Use the new line",
    ``… again`` once refused, never Keep."""
    from factory_dashboard.plates import memory_plate

    [s] = memory.suggestions(line, "backfill")
    state = memory.REFUSED + "old text" if refused else memory.WAITING
    conn = metrics.open_db(db_path)
    try:
        plate = memory_plate(s, state, PROJECT, conn)
    finally:
        conn.close()
    main = f"{label} again" if refused else label
    edit = ["Edit", "Cancel"] if editable else []
    assert _button_labels(plate) == [main, *edit, "Ask the lead", "Send", "Cancel", "Drop it"]
    # F435 D5: "Drop…" is last, a fold holding the box and "Drop it"
    fold = re.search(r'<details class="no" data-view>(.*?)</details>\s*</div>', plate, re.S)
    assert fold, "no Drop… fold at the end of the buttons"
    assert "<summary>Drop…</summary>" in fold[1]
    assert 'placeholder="Why not? (optional)"' in fold[1]


def _plate(db_path, line: str, state: str) -> str:
    """The plate of one suggestion line, in ``state``."""
    from factory_dashboard.plates import memory_plate

    [s] = memory.suggestions(line, "backfill")
    conn = metrics.open_db(db_path)
    try:
        return memory_plate(s, state, PROJECT, conn)
    finally:
        conn.close()


def _boxes(plate: str) -> dict[str, str]:
    """The words of the "Now" and "Would become" boxes, as HTML, by their caption."""
    found = re.findall(
        r'<span class="cap">([^<]*)</span>\s*<(span|q) class="words[^"]*">(.*?)</\2>', plate, re.S
    )
    return {caption: words for caption, _, words in found}


@pytest.mark.parametrize("state", ["waiting", "refused: a hook said no", "on its way"])
def test_a_change_shows_the_whole_line_now_and_the_one_it_would_become(db_path, owned, state):
    plate = _plate(
        db_path, "> Change (you): the old words → the old words, and less after them", state
    )
    assert _boxes(plate) == {
        "Now": "the old words, and <del>more</del> after them",
        "Would become": "the old words, and <ins>less</ins> after them",
    }
    assert 'class="words old"' in plate


@pytest.mark.parametrize("found", [True, False], ids=["found", "lost"])
def test_a_bullet_in_the_suggestion_is_not_a_new_word(db_path, owned, found):
    """As the report of 2026-12-14 wrote its Change: the runner drops the bullets (F436's
    review)."""
    if not found:
        owned.write_text("", encoding="utf-8")
    line = "> Change (you): - the old words → - the old words, and less after them"
    assert _boxes(_plate(db_path, line, "waiting")) == (
        {
            "Now": "the old words, and <del>more</del> after them",
            "Would become": "the old words, and <ins>less</ins> after them",
        }
        if found
        else {
            "Now": "<del>the old words …</del>",
            "Would become": "the old words, and less after them",
        }
    )


def test_a_forget_strikes_the_whole_line_that_goes(db_path, owned):
    plate = _plate(db_path, "> Forget (you): the old words", "waiting")
    assert _boxes(plate) == {"Now": "<del>the old words, and more after them</del>"}
    assert "<q>" not in plate and "<ins>" not in plate


@pytest.mark.parametrize("verb", ["Change", "Forget"])
@pytest.mark.parametrize("refused", [False, True], ids=["waiting", "refused"])
def test_a_line_that_cant_be_found_says_so_and_offers_nothing_that_would_fail(
    db_path, owned, verb, refused
):
    """F436 D6."""
    words = "Gone **since** → the new words" if verb == "Change" else "Gone **since**"
    reason = 'no line starts with "Gone **since**"'
    state = f"refused: {reason}" if refused else "waiting"
    plate = _plate(db_path, f"> {verb} (you): {words}", state)
    boxes = _boxes(plate)
    assert boxes.pop("Now") == "<del>Gone <strong>since</strong> …</del>"
    assert boxes == ({"Would become": "the new words"} if verb == "Change" else {})
    said = html.unescape(plate)
    assert said.count(reason) == 1 and f"Can't be done: {reason}" in said
    assert "refused:" not in said
    assert _button_labels(plate) == ["Ask the lead", "Send", "Cancel", "Drop it"]
    assert "data-editing" not in plate


@pytest.mark.parametrize("state", ["kept", "dropped"])
@pytest.mark.parametrize("verb", ["Change", "Forget"])
def test_a_kept_or_dropped_plate_shows_the_old_lines_start(db_path, owned, verb, state):
    """The file has moved on: no boxes, and nothing is looked up."""
    words = "Gone since → the new words" if verb == "Change" else "Gone since"
    plate = _plate(db_path, f"> {verb} (you): {words}", state)
    assert '<del class="old">Gone since …</del>' in plate
    assert _boxes(plate) == {} and "Can&#39;t be done" not in plate
    assert ("<q>the new words</q>" in plate) == (verb == "Change")


@pytest.mark.parametrize("found", [True, False], ids=["found", "lost"])
def test_a_lines_html_is_text_on_the_plate(db_path, owned, found):
    """The file's line and the suggestion's words are never tags."""
    owned.write_text("- <img src=x> stays\n" if found else "", encoding="utf-8")
    plate = _plate(db_path, "> Change (you): <img src=x> → <script>alert(1)</script>", "waiting")
    assert "<img" not in plate and "<script" not in plate
    assert "&lt;img" in plate and "&lt;script&gt;" in plate


def test_a_refused_plate_says_why_and_can_be_kept_again_or_dropped(db_path, owned):
    """The review of F180: a refused line vanished from the Memory page without its reason.
    Its words render as the sheet's do, not as raw ``**``."""
    from factory_dashboard.plates import memory_plate

    line = "> Change (you): **Planning sessions:** → **Planning sessions** start from `/planning`"
    [s] = memory.suggestions(line, "backfill")
    conn = metrics.open_db(db_path)
    try:
        plate = memory_plate(s, memory.REFUSED + 'no line starts with "**Planning"', PROJECT, conn)
        assert "refused: no line starts with" in plate
        assert ">Use the new line again</button>" in plate and ">Drop it</button>" in plate
        # the two lines are compared as plain words (F436 D3)
        assert "**" not in "".join(_boxes(plate).values()) and len(_boxes(plate)) == 2
        kept = memory_plate(s, memory.KEPT, PROJECT, conn)
        assert "<button" not in kept and ">kept<" in kept
    finally:
        conn.close()


def test_keep_hx_vals_parses_as_remember_with_factory_project(db_path):
    """Keep's ``hx-vals`` parse as JSON with kind ``remember``, the line's id,
    ``keep: true`` and the factory's project."""
    from factory_dashboard.plates import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (you): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        # Extract the main button's hx-vals
        go_match = re.search(
            r'<button[^>]*class="btn go"[^>]*hx-vals=\'(.*?)\'[^>]*>[^<]*</button>',
            page_html,
            re.S,
        )
        assert go_match, "go button not found"
        vals = json.loads(html.unescape(go_match.group(1)))
        assert vals["kind"] == "remember"
        assert vals["subject"] == "f1/r1"
        inner = json.loads(vals["value"])
        assert inner["keep"] is True
        assert inner["verb"] == "remember"
        assert inner["scope"] == "you"
        assert vals["project"] == PROJECT
    finally:
        conn.close()


def test_drop_hx_vals_parses_as_remember_with_keep_false(db_path):
    """Drop's ``hx-vals`` parse as JSON with kind ``remember``, the line's id
    and ``keep: false``."""
    from factory_dashboard.plates import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (engineering): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        # Extract the Drop button's hx-vals
        drop_match = re.search(
            r'<button[^>]*class="btn plain"[^>]*hx-vals=\'(.*?)\'[^>]*>Drop it</button>',
            page_html,
            re.S,
        )
        assert drop_match, "Drop button not found"
        vals = json.loads(html.unescape(drop_match.group(1)))
        assert vals["kind"] == "remember"
        assert json.loads(vals["value"])["keep"] is False
    finally:
        conn.close()


@pytest.mark.parametrize(
    ("result", "done", "shown"),
    [
        (None, None, "On its way"),
        ("kept in ~/owner.md", "2026-01-01", "kept"),
        ("dropped", "2026-01-01", "Dropped"),
    ],
)
def test_a_memory_plate_shows_its_state_without_buttons(db_path, result, done, shown):
    """An open request shows the plate on its way (dashed); a kept or dropped one shows its
    state, without buttons. A refused one keeps them: the review of F180's test above."""
    from factory_dashboard.plates import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (you): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        rid = metrics.add_request(conn, pid, "remember", "f1/r1", "{}", "2026-01-01")
        if done:
            metrics.finish_request(conn, rid, done, result or "")
        conn.commit()
        page = _to_html(
            lessons,
            memories=iter(sheet_memories({"lessons": lessons}, "f1")),
            conn=conn,
            factory_project=PROJECT,
        )
        assert shown in page
        assert _button_labels(page) == []
        assert ("on-its-way" in page) == (done is None)
    finally:
        conn.close()


def test_an_engineering_remember_tag_names_engineering_md(db_path):
    """A ``> Remember (engineering): …`` plate's tag reads ``engineering.md``."""
    from factory_dashboard.plates import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (engineering): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        assert "engineering.md" in page_html
        assert 'class="idea memory"' in page_html
    finally:
        conn.close()


def test_a_project_scope_remember_posts_to_that_project(db_path):
    """A ``> Remember (travel-companion): …`` plate posts to ``travel-companion``
    and its tag names ``project.md``."""
    from factory_dashboard.plates import _to_html
    from factory_dashboard.sheet import sheet_memories

    lessons = "> Remember (travel-companion): Keep a replan ticket after any chain of moves.\n"
    _make_milestone_with_lessons(db_path, PROJECT, "f1", lessons)
    conn = metrics.open_db(db_path)
    try:
        memories = sheet_memories({"lessons": lessons}, "f1")
        assert len(memories) == 1
        assert memories[0].scope == "travel-companion"

        page_html = _to_html(
            lessons,
            memories=iter(memories),
            conn=conn,
            factory_project=PROJECT,
        )
        # Extract the main button's hx-vals
        go_match = re.search(
            r'<button[^>]*class="btn go"[^>]*hx-vals=\'(.*?)\'[^>]*>[^<]*</button>',
            page_html,
            re.S,
        )
        assert go_match, "go button not found"
        vals = json.loads(html.unescape(go_match.group(1)))
        assert vals["kind"] == "remember"
        assert vals["project"] == "travel-companion"
        assert "project.md" in page_html
    finally:
        conn.close()


def test_to_html_numbered_becomes_ol():
    """``1. x`` lines become ``<ol><li>x</li>``."""
    from factory_dashboard.plates import _to_html

    result = _to_html("1. First step\n2. Second step\n3. Third step")
    assert "<ol>" in result
    assert "<li>First step</li>" in result
    assert "<li>Second step</li>" in result
    assert "<li>Third step</li>" in result
    assert "</ol>" in result


def test_to_html_nested_bullet_becomes_nested_ul():
    """An indented ``- x`` under a bullet becomes a nested ``<ul>`` inside the parent's ``<li>``."""
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

    # In a paragraph
    result = _to_html("This is **bold** text.")
    assert "<strong>bold</strong>" in result

    # In a list item
    result2 = _to_html("- Item with **bold**")
    assert "<strong>bold</strong>" in result2


def test_to_html_inline_code():
    """`` `x` `` becomes ``<code>x</code>``."""
    from factory_dashboard.plates import _to_html

    result = _to_html("Use `run_order` for the list.")
    assert "<code>run_order</code>" in result


def test_to_html_http_link_becomes_anchor():
    """``[text](https://x)`` becomes a link."""
    from factory_dashboard.plates import _to_html

    result = _to_html("See [ADR 1](https://example.com/adr1).")
    assert '<a href="https://example.com/adr1">ADR 1</a>' in result


def test_to_html_non_http_link_becomes_text():
    """``[text](../sessions/x.md)`` and ``[text](javascript:x)`` become text alone."""
    from factory_dashboard.plates import _to_html

    result1 = _to_html("See [session](../sessions/1.md).")
    assert "session" in result1
    assert "href=" not in result1

    result2 = _to_html("Run [this](javascript:alert(1)).")
    assert "this" in result2
    assert "href=" not in result2


def test_to_html_script_stays_escaped():
    """``<script>`` in the sheet's text still comes out escaped, inside ``code`` too."""
    from factory_dashboard.plates import _to_html

    result = _to_html("Run <script>alert(1)</script>.")
    assert "&lt;script&gt;" in result
    assert "<script>" not in result

    result2 = _to_html("Use ``<script>`` in code.")
    assert "&lt;script&gt;" in result2


def test_to_html_ideas_still_work():
    """With ``ideas``, quoted lines become idea plates in place."""
    from factory_dashboard.plates import Idea, _to_html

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
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

    result = _to_html("Use **`run_order`** for the list.")
    assert "<strong>" in result
    assert "<code>run_order</code>" in result


def test_to_html_link_with_bold_and_code():
    """Links work alongside bold and code."""
    from factory_dashboard.plates import _to_html

    result = _to_html("See **`ADR 1`** at [link](https://example.com).")
    assert "<strong>" in result
    assert "<code>ADR 1</code>" in result
    assert '<a href="https://example.com">link</a>' in result


def test_to_html_consecutive_indented_bullets_nest_in_one_ul():
    """Two or more consecutive indented bullets under a bullet all sit in one nested
    <ul>, which is inside the parent's <li>."""
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

    result = _to_html("- Top\n  - A\n  - B\n- Bottom")
    assert result == "<ul><li>Top<ul><li>A</li><li>B</li></ul></li><li>Bottom</li></ul>"


def test_to_html_nested_list_ends_text():
    """A nested list that ends the text closes ``</ul></li>`` before the outer ``</ul>``."""
    from factory_dashboard.plates import _to_html

    result = _to_html("- Top\n  - A\n  - B")
    assert result == "<ul><li>Top<ul><li>A</li><li>B</li></ul></li></ul>"


def test_to_html_nested_list_followed_by_plain_line():
    """A nested list followed by a plain line closes ``</ul></li>`` before the outer ``</ul>``."""
    from factory_dashboard.plates import _to_html

    result = _to_html("- Top\n  - A\n  - B\nplain text")
    assert result == "<ul><li>Top<ul><li>A</li><li>B</li></ul></li></ul><p>plain text</p>"


def test_to_html_plain_line_after_simple_bullet():
    """``- a\nplain`` gives ``<ul><li>a</li></ul><p>plain</p>``."""
    from factory_dashboard.plates import _to_html

    result = _to_html("- a\nplain")
    assert result == "<ul><li>a</li></ul><p>plain</p>"


def test_to_html_plain_line_after_numbered_list():
    """``1. a\nplain`` gives ``<ol><li>a</li></ol><p>plain</p>``."""
    from factory_dashboard.plates import _to_html

    result = _to_html("1. a\nplain")
    assert result == "<ol><li>a</li></ol><p>plain</p>"


def test_to_html_blank_line_closes_list():
    """A blank line after a list still closes it."""
    from factory_dashboard.plates import _to_html

    result = _to_html("- a\n\nplain")
    assert result == "<ul><li>a</li></ul><p>plain</p>"


def test_to_html_numbered_and_bullet_whole_string():
    """``1. a``, ``- b``, ``2. c`` produces balanced tags on the full string."""
    from factory_dashboard.plates import _to_html

    result = _to_html("1. a\n- b\n2. c")
    assert result == "<ol><li>a</li></ol><ul><li>b</li></ul><ol><li>c</li></ol>"


def test_to_html_url_with_quote():
    """A URL with a ``\\\"`` is encoded and the whole string is correct."""
    from factory_dashboard.plates import _to_html

    result = _to_html('See [link](https://a\\"onmouseover="y).')
    assert result == '<p>See <a href="https://a\\%22onmouseover=%22y">link</a>.</p>'


def test_to_html_nested_bullet_then_numbered():
    """A nested bullet followed by a numbered item closes the nested list before the
    numbered one starts, checked on the full string."""
    from factory_dashboard.plates import _to_html

    result = _to_html("- Top\n  - A\n1. n")
    assert result == "<ul><li>Top<ul><li>A</li></ul></li></ul><ol><li>n</li></ol>"


def test_to_html_a_bullet_under_a_step_sits_inside_the_step():
    """F216 review: a bullet indented under a numbered step nests in the step's ``<li>``,
    and the steps stay one ``<ol>``, so the next one isn't numbered 1 again."""
    from factory_dashboard.plates import _to_html

    result = _to_html("1. Open it\n   - a detail\n2. Then this")
    assert result == "<ol><li>Open it<ul><li>a detail</li></ul></li><li>Then this</li></ol>"


def test_to_html_a_wrapped_step_stays_one_step():
    """F216 review: m12's How to test, as stored, wraps a step on indented lines; they are
    the step's text, and the steps after it stay in the same list."""
    from factory_dashboard.plates import _to_html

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
    from factory_dashboard.plates import _to_html

    assert _to_html("- a\n    - deep\n  - mid\n- c") == (
        "<ul><li>a<ul><li>deep</li></ul><ul><li>mid</li></ul></li><li>c</li></ul>"
    )


def test_to_html_a_link_keeps_brackets_in_its_url():
    """F216 review: ``(…)`` inside a url stays in the href."""
    from factory_dashboard.plates import _to_html

    assert _to_html("[x](https://e.com/a_(b)) here") == (
        '<p><a href="https://e.com/a_(b)">x</a> here</p>'
    )


def test_to_html_single_stars_are_emphasis_as_d2_ends_a_choice():
    from factory_dashboard.plates import _to_html

    assert _to_html("- **Kept it.** Why. *The review.*") == (
        "<ul><li><strong>Kept it.</strong> Why. <em>The review.</em></li></ul>"
    )
    # a lone star, or stars inside a word or a sum, stay as they are
    assert _to_html("2 * 3 * 4, a*b*c") == "<p>2 * 3 * 4, a*b*c</p>"


def test_ask_the_lead_button_is_hidden_when_already_asked(db_path):
    """The "Ask the lead" button is hidden when the plate is already in asked state."""
    from factory_dashboard.plates import memory_plate

    [s] = memory.suggestions("> Remember (you): a test line", "backfill")
    conn = metrics.open_db(db_path)
    try:
        # Without asked state
        plate = memory_plate(s, "waiting", "softfield", conn)
        assert ">Ask the lead</button>" in plate
        # With asked state: insert an open plan_message with about matching the suggestion id
        project_id = metrics.upsert_project(conn, "softfield")
        metrics.add_request(
            conn,
            project_id,
            "plan_message",
            "f290",
            json.dumps({"text": "test", "comments": {}, "about": "backfill/r1"}),
            "2026-12-10",
        )
        conn.commit()
        plate_asked = memory_plate(s, "waiting", "softfield", conn)
        # The button should be hidden
        ask_btn = re.search(r"<button[^>]*Ask the lead</button>", plate_asked)
        assert ask_btn is None, "Ask the lead button should be hidden when already asked"
    finally:
        conn.close()


def test_a_plant_of_the_leads_words_is_not_the_owners_own():
    """f59 review: an unedited plant, from a review or a weekly report, holds what `idea_vals`
    wrote, so its plate never says "your words" (F327 D1). Both are the idea alone, as the
    card's header says where it came from (F299 D5, F456 D8)."""
    for idea_id in ("f28/1", "report-2026-10-19/1"):
        idea = plates.Idea(idea_id, _IDEA, "factory", PROJECT, "plant", None, None)
        sent = json.loads(plates.idea_vals(idea, False))["value"]["text"]
        assert sent == _IDEA
        row = {"value": json.dumps({"text": sent, "from": idea_id})}
        assert sheet._sent_words(idea, row) is None, sent  # type: ignore[arg-type]
    # a plant sent before F456 ends with the report's name: still the lead's words
    old = f"{_IDEA} From the report of the week of 19 Oct."
    idea = plates.Idea("report-2026-10-19/1", _IDEA, "factory", PROJECT, "plant", None, None)
    row = {"value": json.dumps({"text": old, "from": idea.id})}
    assert sheet._sent_words(idea, row) is None  # type: ignore[arg-type]
    report = plates.Idea("report-2026-10-19/1", _IDEA, "factory", PROJECT, "plant", None, None)
    assert plates.idea_source(report) == "the report of the week of 19 Oct"


# --- F321: idea_vals with build parameter -----------------------------------------------


def test_idea_vals_without_build_has_no_build_key(db_path):
    """idea_vals without build: the value dict has no 'build' key."""
    from factory_dashboard.plates import Idea, idea_vals

    idea = Idea(
        id="f28/1",
        text="A test idea.",
        area="factory",
        state="plant",
        project=PROJECT,
        card=None,
        said=None,
        sent=None,
    )
    vals = json.loads(idea_vals(idea, False))
    assert "build" not in vals["value"]


def test_idea_vals_with_build_has_build_true(db_path):
    """idea_vals with build=True: the value dict carries "build": true."""
    from factory_dashboard.plates import Idea, idea_vals

    idea = Idea(
        id="f28/1",
        text="A test idea.",
        area="factory",
        state="plant",
        project=PROJECT,
        card=None,
        said=None,
        sent=None,
    )
    vals = json.loads(idea_vals(idea, True, build=True))
    assert vals["value"]["build"] is True


def test_idea_vals_build_sets_ask_to_true(db_path):
    """idea_vals with build=True also sets ask to true (D1: build implies ask)."""
    from factory_dashboard.plates import Idea, idea_vals

    idea = Idea(
        id="f28/1",
        text="A test idea.",
        area="factory",
        state="plant",
        project=PROJECT,
        card=None,
        said=None,
        sent=None,
    )
    vals = json.loads(idea_vals(idea, True, build=True))
    assert vals["value"]["ask"] is True


def test_a_weekly_reports_simpler_idea_has_the_clean_up_plate_too():
    """F398 D3: the runner gathers any Simpler: plant, so no plate of one offers "build"."""
    idea = plates.Idea("report-2026-10-19/1", _SIMPLER, "factory", PROJECT, "plant", None, None)
    assert set(_idea_buttons(plates.idea_plate(idea))) == {"Add to clean-ups", "Turn it down"}
    # a clean-up card gathers several sources, so the line keeps naming its own (F456 D8)
    sent = json.loads(plates.idea_vals(idea, False))["value"]["text"]
    assert sent == f"{_SIMPLER} From the report of the week of 19 Oct."
