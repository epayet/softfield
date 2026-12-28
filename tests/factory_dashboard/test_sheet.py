"""A review's sheet wherever it shows (F342 D1): its ideas and their plates, on the card's page
and the thread, what the review caught, what the card cost, and the thread's review section
with Sign off."""

import json
import re
import sqlite3
from collections.abc import Mapping
from html import unescape
from pathlib import Path
from typing import Any

import pytest

from factory_dashboard import plates, sheet
from runner import metrics
from tests.factory_dashboard.conftest import LOCAL, NOW, OPUS, PROJECT, SONNET, _job, open_page
from tests.factory_dashboard.test_planning import _finished, _group, _posts, _text, _thread, _write
from tests.runner.conftest import git

# --- a finished card shows its review, and Sign off (F50) ------------------------------------


def _review_section(html: str) -> str:
    found = re.search(r'<section id="review".*?</section>', html, re.S)
    assert found, "no #review"
    return found[0]


def _open_ideas(page, client, path: str) -> None:
    """The card's thread with its "Ideas from this review" fold open (F261 D2)."""
    open_page(page, client, path)
    page.click("#review summary:has-text('Ideas from this review')")


def test_a_ripe_cards_page_shows_its_sheet_and_signs_off(planning, db_path, db, serve):
    """F50 D2, D3: m4's review is written and every ticket done: its page opens on In
    short, links the whole review, and Sign off posts a signoff with its full key."""
    html = _thread(serve(), "m4")
    review = _review_section(html)
    assert "In short" in review
    assert "The web app." in _text(review)
    assert "/milestones/m4?project=" in review
    assert _posts(review, "signoff-button") == {
        "kind": "signoff",
        "project": PROJECT,
        "subject": "m4",
    }
    assert html.index('id="review"') < html.index('id="conversation"')
    [item] = _group(db, "ripe")
    assert re.fullmatch(
        r"reviewed [0-9.]+ (s|min|h|days?) ago · waits for your sign-off", item.words
    )


def test_a_sign_off_on_its_way_shows_and_the_button_goes(planning, db_path, serve):
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "signoff", "m4", None, NOW.isoformat()),
    )
    review = _review_section(_thread(serve(), "m4"))
    assert "Signing off at the runner's next pick" in _text(review)
    assert 'id="signoff-button"' not in review


def test_a_card_with_tickets_left_shows_its_sheet_but_no_sign_off(planning, db_path, serve):
    """f1's sheet is stored but it has a ticket left: nothing to sign off yet."""
    review = _review_section(_thread(serve(), "f1"))
    assert "The factory measures itself." in _text(review)
    assert "In short" in review
    assert 'id="signoff-button"' not in review


def test_a_card_with_no_review_has_no_review_section(planning, serve):
    assert 'id="review"' not in _thread(serve(), "f6")


def test_the_thread_s_review_shows_the_choices_made_along_the_way_and_no_none(
    planning, db_path, serve
):
    """F216 D13: Decisions waiting for you; a ``decisions`` starting "None" (any case) is left
    out (no "Needs your answer"), and a non-none one shows open. The whole review link names
    what is there (D4). How to test folds with its step count."""

    def write(conn):
        for key, decisions in (("f8-none", "None. ADR 31 was settled."), ("f9-asks", "ADR 39?")):
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                key,
                title=f"Card {key}",
                status="done",
                signoff={
                    "changed": "- It changed.",
                    "how_to_test": "1. Open it.",
                    "decisions": decisions,
                    "along_the_way": "- **Kept the old name.** Fewer links break. *The review.*",
                    "later": "- Not on the thread.",
                },
            )

    _write(db_path, write)
    client = serve()
    f8_review = _text(_review_section(_thread(client, "f8")))
    # f8: decisions starts "None", so no "Needs your answer"
    assert "Needs your answer" not in f8_review
    assert "None." not in f8_review
    assert "In short" in f8_review
    assert "It changed" in f8_review
    assert "How to test" in f8_review
    # The whole review link names only what the thread doesn't show (F261 D7)
    link = f8_review[f8_review.index("The whole review ›") :]
    assert link.strip() == "The whole review › 1 decision made along the way"
    f9_review = _text(_review_section(_thread(client, "f9")))
    # f9: decisions doesn't start "None", so "Needs your answer" shows open
    assert "Needs your answer" in f9_review
    assert "ADR 39?" in f9_review


# --- F261: the review on the thread as a short plate ----------------------------------------


def _drawn(db_path, serve, key: str, **sheet: Any) -> str:
    """The thread's review section for a card with this stored sheet."""
    _write(
        db_path,
        lambda conn: metrics.upsert_milestone(
            conn, _project_id(conn), key, title=f"Card {key}", status="done", signoff=sheet
        ),
    )
    return _review_section(_thread(serve(), key.split("-")[0]))


def test_a_sheet_with_in_short_shows_it_in_the_in_short_plate(planning, db_path, serve):
    """D2: a sheet with ``in_short`` shows it in the In short plate."""
    review = _drawn(
        db_path, serve, "f262-short-plate", in_short="It does X and Y.", changed="- Long text."
    )
    assert "In short" in review
    assert "It does X and Y." in review


@pytest.mark.parametrize(
    ("changed", "short"),
    [
        ("- Prices show: best in green,\n  the others plain. More.\n- B.", "in green, the others"),
        ("It says what the\nmachine needs. More.\n\nB.", "It says what the machine needs."),
        ("The tile shows the pace:\n- the bar gets a post. More.", "The tile shows the pace:"),
        ("- **It has a front page.** `README.md` says so.", "It has a front page."),
        ("", ""),
    ],
)
def test_the_first_sentence_runs_over_wrapped_lines_and_stops_at_the_next_item(changed, short):
    """F261 D3: as M65's, F2's, F259's and M14's real sheets are written."""
    said = sheet._in_short({"changed": changed})
    assert short in said
    assert "More" not in said and "B." not in said and "README" not in said


def test_a_sheet_without_in_short_shows_first_sentence_of_changed(planning, db_path, serve):
    """D3: a sheet without ``in_short`` shows the first sentence of What changed as In short."""
    changed = "- First sentence here. And more after the dot."
    review = _drawn(db_path, serve, "f263-fallback", changed=changed)
    assert "In short" in review
    assert "<p>First sentence here.</p>" in review  # no list marker


def test_what_changed_is_on_the_thread_and_along_the_way_is_not(planning, db_path, serve):
    """The What changed fold is on the thread (closed); Decisions made along the way are not."""
    review = _drawn(
        db_path,
        serve,
        "f264-no-sections",
        in_short="Short.",
        changed="- Changed.",
        along_the_way="- **Kept the old name.**",
    )
    assert '<details class="part">' in review  # What changed is a closed fold
    assert "Decisions made along the way" not in review
    assert "Kept the old name" not in _text(review)


def test_the_whole_review_link_has_a_gist(planning, db_path, serve):
    """D4: \"The whole review ›\" links to the card's page and its gist names what is there."""
    review = _drawn(
        db_path,
        serve,
        "f265-gist",
        changed="- Changed.",
        along_the_way="- **A.**\n- **B.**",
        done_check="- **Met:** a.",
    )
    assert "/milestones/f265-gist" in review
    assert "Done when, line by line" in review
    assert "2 decisions made along the way" in review


def test_what_changed_is_a_closed_fold_with_point_count(planning, db_path, serve):
    """What changed is a closed fold above How to test, its summary counting points."""
    changed_four = "- A.\n- B.\n- C.\n- D."
    review = _drawn(
        db_path, serve, "f276", in_short="Short.", changed=changed_four, how_to_test="1. Open."
    )
    assert '<details class="part">' in review
    assert "What changed 4 points" in _text(review)
    assert "A." in review  # holds its points
    assert review.index("What changed") < review.index("How to test")  # comes above How to test
    changed_one = "- A."
    review = _drawn(db_path, serve, "f277", in_short="Short.", changed=changed_one)
    assert "What changed 1 point" in _text(review)
    no_changed = _drawn(db_path, serve, "f278", in_short="Short.")
    assert "What changed" not in no_changed


def test_how_to_test_is_a_closed_fold_with_step_count(planning, db_path, serve):
    """How to test is a closed fold whose summary says \"n steps\"."""
    review = _drawn(db_path, serve, "f266-steps", how_to_test="1. A.\n2. B.\n3. C.")
    assert '<details class="part">' in review  # closed
    assert "How to test 3 steps" in _text(review)


def test_how_to_test_not_in_steps_is_still_a_fold(planning, db_path, serve):
    review = _drawn(db_path, serve, "f273-prose", how_to_test="Open the page.")
    assert "How to test Open the page." in _text(review)
    assert 'class="gist"' not in review


def test_the_short_plate_has_no_horizontal_scroll_on_a_phone(page, planning, db_path, serve):
    long = "a_very_long_name_" * 8
    _write(
        db_path,
        lambda conn: metrics.upsert_milestone(
            conn,
            _project_id(conn),
            "f274-phone",
            title="F261 phone",
            status="done",
            signoff={
                "in_short": "Short.",
                "changed": f"- {long}",
                "done_check": f"- **Met:** a.\n- **Your check:** b.\n- **Not yet:** `{long}`",
                "how_to_test": "1. A.",
                "along_the_way": "- **B.**",
            },
        ),
    )
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning/f274")
    assert page.locator("#review .not-done-yet").is_visible()
    assert long in page.inner_text("#review .not-done-yet")
    page.click("#review summary:has-text('What changed')")
    assert page.locator("#review details.part[open]").is_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 390


def test_ideas_from_review_are_a_closed_fold_with_count(planning, db_path, serve):
    """Ideas from the review are a closed fold with their count, only when there are some."""
    what_next = "- **Factory:**\n  > An idea."
    review = _drawn(db_path, serve, "f267-ideas", in_short="Short.", what_next=what_next)
    assert '<details class="part">' in review
    assert "Ideas from this review 1" in _text(review)
    none = _drawn(db_path, serve, "f275-no-ideas", in_short="Short.")
    assert "Ideas from this review" not in none


def test_decisions_starting_none_shows_nothing(planning, db_path, serve):
    """A ``decisions`` starting \"None\" shows nothing, a bullet too, as F210's stored one."""
    for key, said in (("f268", "- None."), ("f269", "none."), ("f270", "NONE.")):
        review = _drawn(db_path, serve, key, in_short="Short.", decisions=said)
        assert "Needs your answer" not in review


def test_decisions_not_none_shows_needs_your_answer_open(planning, db_path, serve):
    """Any other ``decisions`` shows \"Needs your answer\" open, above In short."""
    review = _drawn(db_path, serve, "f269-asks", in_short="Short.", decisions="ADR 39?")
    assert '<details open><summary class="fold">Needs your answer' in review
    # Needs your answer comes before In short
    assert review.index("Needs your answer") < review.index("In short")


def test_only_the_not_yet_lines_of_done_check_show_on_the_thread(planning, db_path, serve):
    """F261 D6: as "Not done yet"; no count, no Met line, no Your check line."""
    done_check = (
        "- **Met:** the finished part.\n"
        "- **Your check:** the tapped line\n  on a phone.\n"
        "- **Not yet:** the stored times at 0 not in UTC."
    )
    text = _text(_drawn(db_path, serve, "f272-done-check", done_check=done_check))
    assert "Not done yet" in text
    assert "the stored times at 0 not in UTC" in text  # Not yet words show
    assert "finished part" not in text and "1 met" not in text
    assert "the tapped line" not in text and "your check" not in text.lower()


def test_a_sheet_without_done_check_shows_no_not_done_yet(planning, db_path, serve):
    review = _drawn(db_path, serve, "f271-no-done", in_short="Short.")
    assert "In short" in review
    assert "Not done yet" not in review


def test_not_done_yet_shows_with_a_rounds_fold_closed(page, planning, db_path, serve):
    """F261 D6: signing off closes the card without it, so no closed fold hides it."""
    _drawn(
        db_path,
        serve,
        "f287-round",
        round_no=2,
        round="- Changed.",
        in_short="Short.",
        done_check="- **Not yet:** the phone view.",
    )
    open_page(page, serve(), "/planning/f287")
    assert not page.locator("#review .in-short").is_visible()
    assert page.locator("#review .not-done-yet").count() == 1
    assert page.locator("#review .not-done-yet").is_visible()


@pytest.mark.parametrize("block", ["\n<!-- /runner report -->", ""])
def test_the_runners_report_markers_never_show(planning, db_path, serve, block):
    """As F420's sheet is stored: its last section holds the markers of the numbers block, or
    the first one alone once the numbers are written."""
    lessons = f"- A lesson.\n\n<!-- runner report -->{block}"
    on_thread = _drawn(db_path, serve, "f288-markers", lessons=lessons)
    on_card = serve().get(f"/milestones/f288-markers?project={PROJECT}").text
    for html in (on_thread, on_card):
        assert "A lesson." in html
        assert "runner report" not in html


def test_a_refused_sign_off_keeps_its_word_under_the_button(planning, db_path, serve):
    """F50 D3: the runner refused (a dirty main): after a reload the button is back, and the
    runner's word stays under it."""
    _finished(db_path, planning, "signoff", "m4", None, "main has uncommitted changes")
    review = _review_section(_thread(serve(), "m4"))
    assert 'id="signoff-button"' in review
    assert "The runner said: main has uncommitted changes" in _text(review)


def test_sign_off_shows_on_its_way_at_once(page, planning, db_path, serve):
    """The owner (2026-10-07): the press shows the dashed "Signing off" at once, as a reload
    would, and the button goes."""
    open_page(page, serve(), "/planning/m4")
    page.click("#signoff-button")
    page.wait_for_selector("#signoff-status >> text=Asked")
    assert page.locator("#signing-off").is_visible()
    assert page.locator("#signoff-button").count() == 0
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT * FROM owner_requests WHERE project_id = ?", (planning,))
        asked = [(r["kind"], r["subject"]) for r in rows]
    finally:
        conn.close()
    assert asked == [("signoff", "m4")]


# --- a review's ideas are plates, with Plant (F164 D4, D5) -----------------------------------

_IDEA = "Plans: every Done-when line is carried by a ticket."
_WHAT_NEXT = f"- **Factory:**\n  - Worth a planted card:\n    > {_IDEA}\n"


def _sheet(db_path, key: str, what_next: str = _WHAT_NEXT) -> None:
    def write(conn):
        metrics.upsert_milestone(
            conn,
            _project_id(conn),
            key,
            title=f"Card {key}",
            status="done",
            signoff={"changed": "- It changed.", "what_next": what_next},
        )

    _write(db_path, write)


def _project_id(conn) -> int:
    pid = metrics.find_project(conn, PROJECT)
    assert pid is not None
    return pid


def _plant(db_path, value: Mapping[str, object], done=None, result=None) -> None:
    def write(conn):
        metrics.add_request(
            conn, _project_id(conn), "plant", "", json.dumps(value), NOW.isoformat()
        )
        if done:
            conn.execute("UPDATE owner_requests SET done = ?, result = ?", (done, result))
            conn.commit()

    _write(db_path, write)


def _idea_buttons(html: str) -> dict[str, dict[str, Any]]:
    """Each button of the plates by its label: what it posts, its value parsed."""
    found = {}
    for vals, label in re.findall(r"<button[^>]*hx-vals='([^']*)'[^>]*>([^<]*)</button>", html):
        posted = json.loads(unescape(vals))
        if isinstance(posted["value"], str):
            posted["value"] = json.loads(posted["value"])
        found[label] = posted
    return found


def test_an_idea_with_no_plant_has_both_buttons_that_post_it(planning, db_path, serve):
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert "Ideas from this review 1" in _text(review)
    assert f"for {PROJECT}" in _text(review)
    buttons = _idea_buttons(review)
    plant, ask = buttons["Plant"], buttons["Plant and ask the lead"]
    assert plant["kind"] == "plant" and plant["project"] == PROJECT
    assert plant["value"] == {
        "text": _IDEA,
        "ask": False,
        "area": "factory",
        "from": "f28/1",
    }
    assert ask["value"]["ask"] is True
    assert review.index("Ideas from this review") < review.index("The whole review")


def test_an_idea_plate_puts_plant_and_ask_before_plant_with_the_right_classes(
    planning, db_path, serve
):
    """F197-02 D2, F321: on an idea with no plant, "Plant and ask the lead" comes first with btn go,
    "Plant and build" comes second with btn build, and "Plant" comes third with btn plain;
    ask is true on the first two, false on the last. build is true only on the second."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    buttons = _idea_buttons(review)
    plant, ask, build = (
        buttons["Plant"],
        buttons["Plant and ask the lead"],
        buttons["Plant and build"],
    )
    assert ask["value"]["ask"] is True
    assert build["value"]["ask"] is True
    assert build["value"]["build"] is True
    assert plant["value"]["ask"] is False
    assert "build" not in plant["value"]
    actions = re.findall(r'<button[^>]*class="([^"]*)"[^>]*>([^<]*)</button>', review)
    labels = [b[1] for b in actions]
    assert labels.index("Plant and ask the lead") < labels.index("Plant and build")
    assert labels.index("Plant and build") < labels.index("Plant")
    classes = {b[1]: b[0] for b in actions}
    assert classes["Plant and ask the lead"] == "btn go"
    assert classes["Plant and build"] == "btn build"
    assert classes["Plant"] == "btn plain"


def test_a_planted_idea_links_to_its_card_with_no_buttons(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(
        db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "planted f166-plans"
    )
    review = _review_section(_thread(serve(), "f28"))
    assert "Ideas from this review 1" in _text(review)
    assert 'href="/planning/f166?project=' in review
    assert "F166 Planted · open its thread" in _text(review)
    assert "<button" not in review.replace("signoff-button", "")


def test_an_idea_on_its_way_shows_so_with_no_buttons_after_a_reload(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"})
    client = serve()
    for _ in range(2):
        review = _review_section(_thread(client, "f28"))
        assert "On its way · planted at the runner's next pick" in _text(review)
        assert "idea factory on-its-way" in review
        assert "Plant and ask the lead" not in review


def test_a_refused_idea_says_why_and_has_its_buttons_back(planning, db_path, serve):
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "no room")
    review = _review_section(_thread(serve(), "f28"))
    assert "Didn't go through: no room" in _text(review)
    assert set(_idea_buttons(review)) == {
        "Plant",
        "Plant and ask the lead",
        "Plant and build",
        "Turn it down",
    }


def test_an_editable_idea_shows_edit_first_button(planning, db_path, serve):
    """An idea that can still be planted shows "Edit first" beside Plant and ask
    the lead, Plant and build, and Plant."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert "Plant and ask the lead" in _text(review)
    assert "Plant and build" in _text(review)
    assert "Plant Edit first" in _text(review)


def test_pressing_edit_first_shows_the_box_with_the_leads_words(page, planning, db_path, serve):
    """D4: Edit first hides the quote, shows a textarea filled with the plant's text, the
    "your words" indicator, and the lead's words with "Put them back"."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    textarea = page.locator("#idea-f28-1 textarea")
    textarea.wait_for(state="visible")
    assert textarea.input_value() == _IDEA
    assert page.locator("#idea-f28-1 q[data-view]").is_hidden()
    assert page.locator("#idea-f28-1 [data-edit]").is_hidden()
    assert page.locator("#idea-f28-1 .yours").is_visible()
    assert "The lead wrote:" in page.locator("#idea-f28-1").inner_text()
    assert "Put them back" in page.locator("#idea-f28-1").inner_text()


def _plants(db_path) -> list[dict[str, Any]]:
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT value FROM owner_requests WHERE kind = 'plant'").fetchall()
    finally:
        conn.close()
    return [json.loads(r["value"]) for r in rows]


@pytest.mark.parametrize(
    ("label", "ask", "build"),
    [
        ("Plant", False, {}),
        ("Plant and ask the lead", True, {}),
        ("Plant and build", True, {"build": True}),
    ],
)
def test_after_edit_first_a_plant_button_sends_the_edited_words(
    page, planning, db_path, serve, label, ask, build
):
    """F302 D3: after editing the box, each Plant button stores one plant whose text is the
    edited words, with the idea's ask, area and from."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.\n\nMy own note.")
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-1").get_by_role("button", name=label, exact=True).click()
    assert _plants(db_path) == [
        {"text": "Changed words.\n\nMy own note.", "ask": ask, "area": "factory", "from": "f28/1"}
        | build
        | {"edited": True}  # F299 D2
    ]
    assert page.locator("#idea-f28-1 textarea").input_value() == "Changed words.\n\nMy own note."
    assert page.locator("#idea-f28-1 button").count() == 0


def test_edit_first_with_no_word_changed_is_no_edit(page, planning, db_path, serve):
    """F299 D2: the box opened, and changed then put back, still plants the review's words."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.")
    page.click("#idea-f28-1 [data-undo]")
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-1").get_by_role("button", name="Plant", exact=True).click()
    [plant] = _plants(db_path)
    assert plant["text"] == _IDEA and "edited" not in plant


def test_an_emptied_box_disables_both_plant_buttons(page, planning, db_path, serve):
    """An emptied box greys out both Plant buttons; "Put them back" restores the original text."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    textarea = page.locator("#idea-f28-1 textarea")
    buttons = page.locator("#idea-f28-1 [data-press]")
    textarea.fill("  ")
    assert all(buttons.nth(i).is_disabled() for i in range(3))
    # F364 D3: all three drawn dashed, Plant and build too
    style = "b => getComputedStyle(b).borderTopStyle"
    assert [buttons.nth(i).evaluate(style) for i in range(3)] == ["dashed"] * 3
    page.click("#idea-f28-1 [data-undo]")
    assert textarea.input_value() == _IDEA
    assert all(buttons.nth(i).is_enabled() for i in range(3))


def test_a_lit_idea_plant_keeps_its_button_edges(page, planning, db_path, serve):
    """Before any edit, the idea plate's Plant has a solid border
    and Plant and build has the hazard colour."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plant = page.locator("#idea-f28-1").get_by_role("button", name="Plant", exact=True)
    plant_build = page.locator("#idea-f28-1").get_by_role(
        "button", name="Plant and build", exact=True
    )
    style = "b => getComputedStyle(b).borderTopStyle"
    assert plant.evaluate(style) == "solid"
    # --hazard is #f2b10a which the browser resolves to rgb(242, 177, 10)
    plant_build_color = plant_build.evaluate("b => getComputedStyle(b).borderTopColor")
    assert plant_build_color == "rgb(242, 177, 10)"


def test_pressing_plant_without_edit_first_stores_the_leads_words(page, planning, db_path, serve):
    """Pressing Plant without Edit first still stores the lead's words, as today."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-1").get_by_role("button", name="Plant", exact=True).click()
    assert [p["text"] for p in _plants(db_path)] == [_IDEA]


def test_edit_first_on_one_plate_leaves_its_neighbour_as_it_was(page, planning, db_path, serve):
    """A review has several plates (F290's has two): Edit first opens only its own, and the
    neighbour's Plant still sends the lead's words."""
    other = "Reviews: every finding names its file."
    _sheet(db_path, "f28", f"{_WHAT_NEXT}    > {other}\n")
    _open_ideas(page, serve(), "/planning/f28")
    page.click("#idea-f28-1 [data-edit]")
    page.locator("#idea-f28-1 textarea").fill("Changed words.")
    assert page.locator("#idea-f28-2 textarea").is_hidden()
    assert page.locator("#idea-f28-2 q[data-view]").is_visible()
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-2").get_by_role("button", name="Plant", exact=True).click()
    assert [p["text"] for p in _plants(db_path)] == [other]
    assert page.locator("#idea-f28-1 textarea").input_value() == "Changed words."


def test_a_planted_plate_shows_no_edit_first(planning, db_path, serve):
    """A planted plate shows none of the edit controls."""
    _sheet(db_path, "f28")
    _plant(
        db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "planted f166-plans"
    )
    review = _review_section(_thread(serve(), "f28"))
    for gone in ("Edit first", "your words", "<textarea", "Put them back"):
        assert gone not in review
    assert "F166 Planted · open its thread" in _text(review)


def test_an_on_its_way_plate_shows_no_edit_first(planning, db_path, serve):
    """An on-its-way plate shows none of the edit controls."""
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"})
    review = _review_section(_thread(serve(), "f28"))
    for gone in ("Edit first", "your words", "<textarea", "Put them back"):
        assert gone not in review


# --- F327: a plate planted with the owner's words keeps them ---------------------------------

_MINE = "Plans: every Done-when line is carried by its own ticket.\n\nMy own note."
_MINE_PLANT = {"text": f"{_MINE}\n\nFrom F28's review.", "from": "f28/1"}


@pytest.mark.parametrize(
    ("done", "result", "end"),
    [
        ("x", "planted f166-plans", "F166 Planted · open its thread"),
        (None, None, "On its way · planted at the runner's next pick"),
        ("x", "no room", "Didn't go through: no room"),
    ],
)
def test_a_plate_planted_with_changed_words_shows_them_and_the_leads(
    planning, db_path, serve, done, result, end
):
    """F327 D2, D3, D4: the quote holds the words sent (class mine, no source line), the tag
    says "your words", and the lead's first line shows."""
    _sheet(db_path, "f28")
    _plant(db_path, _MINE_PLANT, done, result)
    review = _review_section(_thread(serve(), "f28"))
    [quote] = re.findall(r'<q data-view class="mine">(.*?)</q>', review, re.S)
    assert unescape(quote) == _MINE
    text = _text(review)
    assert f"for {PROJECT} · your words" in text
    assert text.count("The lead wrote:") == 1  # F341 D1: one line, whichever branch draws it
    assert f"The lead wrote: “{_IDEA}”" in text
    assert "From F28's review" not in text
    assert text.index("The lead wrote:") > text.index("My own note.")
    assert end in text


def test_a_plate_with_changed_words_cuts_the_leads_line_at_80(planning, db_path, serve):
    long = "Plans: " + "every Done-when line is carried by a ticket, " * 3 + "always."
    _sheet(db_path, "f28", f"- **Factory:**\n  - Worth a planted card:\n    > {long}\n")
    _plant(db_path, _MINE_PLANT, "x", "planted f166-plans")
    text = _text(_review_section(_thread(serve(), "f28")))
    assert f"The lead wrote: “{long[:79]}…”" in text


@pytest.mark.parametrize(
    "words",
    [
        f"{_IDEA} From F28's review.",
        f"{_IDEA}  From F28's review...",
        f"  {_IDEA[:-1]}\n\nFrom F28's review.",
    ],
)
def test_a_plate_planted_with_the_leads_words_draws_as_today(planning, db_path, serve, words):
    """F327 D2: words equal to the lead's but for spaces, a full stop or the source line's
    dots draw the plate exactly as the lead's own plant does."""
    _sheet(db_path, "f28")
    _plant(db_path, {"text": f"{_IDEA} From F28's review.", "from": "f28/1"}, "x", "no room")
    today = _review_section(_thread(serve(), "f28"))
    _write(db_path, lambda conn: (conn.execute("DELETE FROM owner_requests"), conn.commit()))
    _plant(db_path, {"text": words, "from": "f28/1"}, "x", "no room")
    assert _review_section(_thread(serve(), "f28")) == today
    assert "mine" not in today


def test_edit_first_on_a_refused_plate_starts_from_the_words_sent(page, planning, db_path, serve):
    """F327 D5: a refused plate's Edit first opens with the words sent, with no source line
    (F299 D5); Put them back gives the lead's plant."""
    _sheet(db_path, "f28")
    _plant(db_path, _MINE_PLANT, "x", "no room")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    assert plate.locator("[data-undo]").is_hidden()
    page.click("#idea-f28-1 [data-edit]")
    textarea = plate.locator("textarea")
    textarea.wait_for(state="visible")
    assert textarea.input_value() == _MINE
    assert plate.locator("q[data-view]").is_hidden()
    page.click("#idea-f28-1 [data-undo]")
    assert textarea.input_value() == _IDEA


def test_pressing_plant_turns_the_plate_on_its_way_at_once_and_posts_it(
    page, planning, db_path, serve
):
    """D4: the press makes the plate dashed "On its way" and takes its buttons away before the
    answer comes, and the plant request is stored for the idea."""
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Plant", exact=True).click()
    page.wait_for_selector("#idea-f28-1.on-its-way")
    assert plate.locator(".way").is_visible()
    assert plate.locator("button").count() == 0
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT kind, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r["kind"], json.loads(r["value"])["from"]) for r in rows] == [("plant", "f28/1")]


# --- F357 D3: Turn down… on the plate, and the turned-down plate -------------------------------


def _turn_down(db_path, why: str, result: str | None = "turned down") -> None:
    def write(conn):
        value = json.dumps({"text": _IDEA, "why": why})
        asked = metrics.add_request(
            conn, _project_id(conn), "turn_down", "f28/1", value, NOW.isoformat()
        )
        if result is not None:
            metrics.finish_request(conn, asked, NOW.isoformat(), result)

    _write(db_path, write)


def test_a_plantable_plate_shows_turn_down_after_edit_first(planning, db_path, serve):
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    assert review.index("Edit first") < review.index("Turn down…")
    assert 'placeholder="Why not? (optional)"' in review
    assert _idea_buttons(review)["Turn it down"] == {
        "kind": "turn_down",
        "project": PROJECT,
        "subject": "f28/1",
        "value": {"text": _IDEA, "why": ""},
    }


@pytest.mark.parametrize(
    ("typed", "why"), [("Not another gate, it's noise.", None), ("", ""), ("   ", "")]
)
def test_pressing_turn_it_down_stores_the_reason_and_is_on_its_way_at_once(
    page, planning, db_path, serve, typed, why
):
    _sheet(db_path, "f28")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    box = plate.get_by_label("Why not? (optional)")
    assert box.is_hidden()
    plate.locator("summary", has_text="Turn down…").click()
    box.fill(typed)
    # the lane and an open Edit first box have no say in a turn-down
    plate.locator("[data-lane]").click()
    plate.locator("[data-edit]").click()
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Turn it down").click()
    page.wait_for_selector("#idea-f28-1.on-its-way")
    assert (
        plate.locator(".way").inner_text() == "On its way · turned down at the runner's next pick"
    )
    assert plate.locator("button").count() == 0
    assert plate.locator("textarea").is_hidden()
    assert plate.locator("q[data-view]").is_visible()
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT kind, subject, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r["kind"], r["subject"], json.loads(r["value"])) for r in rows] == [
        ("turn_down", "f28/1", {"text": _IDEA, "why": typed if why is None else why})
    ]


def test_an_open_turn_down_says_so_after_a_reload(planning, db_path, serve):
    _sheet(db_path, "f28")
    _turn_down(db_path, "no", None)
    review = _review_section(_thread(serve(), "f28"))
    assert "On its way · turned down at the runner's next pick" in _text(review)
    assert "idea factory on-its-way" in review
    assert "<button" not in review.replace("signoff-button", "")


@pytest.mark.parametrize("why", ["not another gate", ""])
def test_a_turned_down_plate_folds_its_buttons(page, planning, db_path, serve, why):
    _sheet(db_path, "f28")
    _turn_down(db_path, why)
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    verdict = plate.locator(".verdict")
    assert "turned down" in verdict.inner_text().lower()
    assert verdict.locator("q").all_inner_texts() == ([f"“{why}”"] if why else [])
    idea = plate.locator("q[data-view]")
    assert idea.evaluate("e => getComputedStyle(e).textDecorationLine") == "line-through"
    muted = "e => getComputedStyle(e).color"
    assert idea.evaluate(muted) == plate.locator(".tag").evaluate(muted)
    assert plate.locator("button:visible").count() == 0
    assert plate.locator("summary", has_text="Turn down…").count() == 0
    plate.locator("summary", has_text="Plant after all…").click()
    for label in ("Plant and ask the lead", "Plant and build", "Plant", "Edit first"):
        assert plate.get_by_role("button", name=label, exact=True).is_visible()


@pytest.mark.parametrize(("result", "gist"), [("turned down", "1 · 1 turned down"), (None, "1")])
def test_the_ideas_fold_counts_the_turned_down_ones(planning, db_path, serve, result, gist):
    """F357's mock-up; one still on its way isn't counted yet."""
    _sheet(db_path, "f28")
    _turn_down(db_path, "no", result)
    review = _review_section(_thread(serve(), "f28"))
    assert f'Ideas from this review <span class="gist">{gist}</span>' in review


def test_planting_after_all_turns_the_plate_on_its_way_with_the_words_edited(
    page, planning, db_path, serve
):
    _sheet(db_path, "f28")
    _turn_down(db_path, "not yet")
    _open_ideas(page, serve(), "/planning/f28")
    plate = page.locator("#idea-f28-1")
    plate.locator("summary", has_text="Plant after all…").click()
    plate.locator("[data-edit]").click()
    plate.locator("textarea").fill("Changed words.")
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Plant", exact=True).click()
    page.wait_for_selector("#idea-f28-1.on-its-way:not(.declined)")
    assert plate.locator(".verdict, details").count() == 0
    assert plate.locator(".way").inner_text() == "On its way · planted at the runner's next pick"
    assert [p["text"] for p in _plants(db_path)] == ["Changed words."]


def test_a_sheet_with_no_quoted_line_shows_no_ideas_heading(planning, db_path, serve):
    _sheet(db_path, "f28", "- **Factory:** nothing.")
    assert "Ideas from this review" not in _thread(serve(), "f28")


# --- review_ideas (f164-02) -------------------------------------------------------------------


def _make_milestone_with_what_next(db_path, project_name, key, what_next):
    """Create a milestone with a signoff sheet containing a what_next section."""

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, project_name)
        if pid is None:
            pid = metrics.upsert_project(conn, project_name)
        metrics.upsert_milestone(
            conn,
            pid,
            key,
            title=f"Milestone {key}",
            status="in progress",
            signoff={"what_next": what_next},
        )
    finally:
        conn.close()
    return db_path


def _make_plant_request(db_path, project_name, value, done=None, result=None):
    """Create a plant request in owner_requests."""
    from tests.factory_dashboard.conftest import NOW

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, project_name)
        assert pid is not None
        metrics.add_request(conn, pid, "plant", "", json.dumps(value), NOW.isoformat())
        if done is not None:
            # Get the last request id
            last = conn.execute(
                "SELECT max(id) FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
                (pid,),
            ).fetchone()
            if last and last[0]:
                conn.execute(
                    "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                    (done, result or "", last[0]),
                )
                conn.commit()
    finally:
        conn.close()


def _factory_repo(tmp_path: Path) -> Path:
    """The folder that holds the factory's code."""
    factory_repo = tmp_path / "factory_repo"
    (factory_repo / "runner").mkdir(parents=True)
    (factory_repo / "factory_dashboard").mkdir(parents=True)
    (factory_repo / "runner" / "loop.py").write_text("# loop", encoding="utf-8")
    (factory_repo / "factory_dashboard" / "app.py").write_text("# app", encoding="utf-8")
    return factory_repo


def test_a_sheet_with_what_next_holding_factory_gives_one_factory_idea(db_path):
    """A sheet whose what_next holds \"- **Factory:**\" then an indented \"> Plans: …\" line
    gives one factory idea with id \"f19/1\" and that text, without the \">\"."""
    from factory_dashboard.sheet import review_ideas

    what_next = (
        "- **Product:** on hold, as you asked.\n"
        "- **Factory:**\n"
        "  - A plan check that each Done-when line is named by a ticket's Done when.\n"
        "    This is the third milestone where an outcome fell between tickets.\n"
        "    Worth a planted card:\n"
        "    > Plans: every Done-when line of a card is carried by at least one\n"
        "    ticket's Done when, checked when the plan is approved, so no outcome\n"
        "    falls between tickets.\n"
    )
    _make_milestone_with_what_next(db_path, PROJECT, "f19", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f19")
    assert len(ideas) == 1
    idea = ideas[0]
    assert idea.id == "f19/1"
    assert "Plans: every Done-when line" in idea.text
    assert idea.area == "factory"
    assert idea.state == "plant"
    assert idea.card is None
    assert idea.said is None


def test_a_quoted_line_under_product_is_a_product_idea(db_path):
    """A quoted line under \"- **Product:**\" is a product idea."""
    from factory_dashboard.sheet import review_ideas

    what_next = (
        "- **Product:**\n  > A new feature for users.\n- **Factory:**\n  > A factory improvement.\n"
    )
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert len(ideas) == 2
    assert ideas[0].area == "product"
    assert ideas[1].area == "factory"


def test_a_factory_idea_plants_in_the_factory_s_own_project(db_path):
    """A factory idea from another project's review plants in the project whose folder
    holds the factory's code."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Factory:**\n  > A factory idea.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert len(ideas) == 1
    # Since the review's project (coucou) doesn't have the factory code,
    # it should default to the review's own project
    assert ideas[0].project == PROJECT


def test_a_product_idea_plants_in_the_review_s_own_project(db_path):
    """A product idea plants in the review's own project."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Product:**\n  > A product idea.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert len(ideas) == 1
    assert ideas[0].project == PROJECT


def test_no_plant_request_gives_plant_state(db_path):
    """No plant request: \"plant\"."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Factory:**\n  > A factory idea.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert len(ideas) == 1
    assert ideas[0].state == "plant"


def test_done_with_planted_result_gives_planted_state(db_path):
    """One whose ``from`` is the id and ``done`` is not NULL with \"planted .softfield/cards/…\":
    \"planted\" with card \"f166\"."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Factory:**\n  > Plans: every Done-when line of a card.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f19", what_next)
    _make_plant_request(
        db_path,
        PROJECT,
        {"text": "Plans: every Done-when line of a card.", "from": "f19/1"},
        done="2026-10-01T10:00:00+00:00",
        result="planted .softfield/cards/f166-plans-every-done-when-line-of.md",
    )
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f19")
    assert len(ideas) == 1
    assert ideas[0].state == "planted"
    assert ideas[0].card == "f166"
    assert ideas[0].said is None


def test_done_with_other_result_gives_refused_state(db_path):
    """Done with any other result: \"refused\" with that result."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Factory:**\n  > A factory idea.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    _make_plant_request(
        db_path,
        PROJECT,
        {"text": "A factory idea.", "from": "f28/1"},
        done="2026-10-01T10:00:00+00:00",
        result="not enough time",
    )
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert len(ideas) == 1
    assert ideas[0].state == "refused"
    assert ideas[0].said == "not enough time"


def test_hand_made_plant_counts_as_planted(db_path):
    """A hand-made plant whose text is the idea's without its final full stop counts as planted."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Factory:**\n  > Plans: every Done-when line of a card.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f19", what_next)
    _make_plant_request(
        db_path,
        PROJECT,
        {"text": "Plans: every Done-when line of a card"},  # no final full stop
        done="2026-10-01T10:00:00+00:00",
        result="planted .softfield/cards/f166-plans-every-done-when-line-of.md",
    )
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f19")
    assert len(ideas) == 1
    assert ideas[0].state == "planted"
    assert ideas[0].card == "f166"


def test_no_quoted_line_gives_no_ideas(db_path):
    """A sheet with no quoted line gives no ideas."""
    from factory_dashboard.sheet import review_ideas

    what_next = "- **Factory:**\n  - A plain bullet.\n"
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert ideas == []


def test_no_sheet_gives_no_ideas(db_path):
    """No sheet gives no ideas."""
    from factory_dashboard.sheet import review_ideas

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_milestone(conn, pid, "f99-no-sheet", title="No sheet", status="in progress")
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f99-no-sheet")
    assert ideas == []


def test_no_what_next_gives_no_ideas(db_path):
    """A sheet with no what_next gives no ideas."""
    from factory_dashboard.sheet import review_ideas

    what_next = ""
    _make_milestone_with_what_next(db_path, PROJECT, "f28", what_next)
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert ideas == []


def test_factory_idea_uses_factory_project_when_it_has_the_code(tmp_path):
    """A factory idea from a review whose project has no factory code uses the
    project whose folder holds the factory's code."""
    from factory_dashboard.sheet import review_ideas
    from runner import metrics

    factory_repo = _factory_repo(tmp_path)
    db_path = tmp_path / "factory-metrics.sqlite"
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        metrics.upsert_project(conn, "review_proj")
        review_pid = metrics.find_project(conn, "review_proj")
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f30",
            title="Milestone f30",
            status="in progress",
            signoff={"what_next": "- **Factory:**\n  > A factory idea.\n"},
        )
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), "review_proj", "f30")
    assert len(ideas) == 1
    assert ideas[0].project == "factory"


@pytest.mark.parametrize("bullet", ["Product", "Factory"])
@pytest.mark.parametrize(("project", "area"), [("review_proj", "product"), ("factory", "factory")])
def test_a_simpler_line_plants_on_the_review_s_own_project(tmp_path, project, area, bullet):
    """F377 D1: whichever bullet it sits under; its area is factory on the factory's own project
    only. The line above it keeps its bullet's rule. The sheet is M49's, shortened."""
    factory_repo = _factory_repo(tmp_path)
    db_path = tmp_path / "simpler-metrics.sqlite"
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        metrics.upsert_project(conn, "review_proj")
    finally:
        conn.close()
    what_next = (
        f"- **{bullet}:** the card's own plan found the real bug.\n"
        "  > An album page.\n"
        "  > Simpler: in `stampu/remember.py`, find the next place with one `next()`.\n"
    )
    _make_milestone_with_what_next(db_path, project, "f377", what_next)
    other, simpler = sheet.review_ideas(metrics.open_db(db_path), project, "f377")
    assert (simpler.project, simpler.area) == (project, area)
    assert other.project == (project if bullet == "Product" else "factory")
    assert other.area == bullet.lower()


def test_factory_idea_state_from_factory_project_requests(db_path, tmp_path):
    """A factory idea whose plant request is stored on the factory's project shows
    its state from the review's page."""
    from factory_dashboard.sheet import review_ideas
    from runner import metrics
    from tests.factory_dashboard.conftest import NOW

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f31",
            title="Milestone f31",
            status="in progress",
            signoff={"what_next": "- **Factory:**\n  > Plans: every Done-when line of a card.\n"},
        )
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "Plans: every Done-when line of a card.", "from": "f31/1"}),
            NOW.isoformat(),
        )
        last = conn.execute(
            "SELECT max(id) FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
            (factory_pid,),
        ).fetchone()
        if last and last[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                (
                    "2026-10-01T10:00:00+00:00",
                    "planted .softfield/cards/f166-plans-every-done-when-line-of.md",
                    last[0],
                ),
            )
            conn.commit()
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f31")
    assert len(ideas) == 1
    assert ideas[0].state == "planted"
    assert ideas[0].card == "f166"


def test_two_ideas_each_with_own_plant_request(db_path, tmp_path):
    """Two ideas of one review, each with its own plant request in the same project,
    each show their own state."""
    from factory_dashboard.sheet import review_ideas
    from runner import metrics
    from tests.factory_dashboard.conftest import NOW

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f32",
            title="Milestone f32",
            status="in progress",
            signoff={
                "what_next": ("- **Factory:**\n  > First idea.\n- **Factory:**\n  > Second idea.\n")
            },
        )
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "First idea.", "from": "f32/1"}),
            NOW.isoformat(),
        )
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "Second idea.", "from": "f32/2"}),
            NOW.isoformat(),
        )
        req1 = conn.execute(
            "SELECT id FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
            (factory_pid,),
        ).fetchone()
        if req1 and req1[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                (
                    "2026-10-01T10:00:00+00:00",
                    "planted .softfield/cards/f166-first.md",
                    req1[0],
                ),
            )
        last = conn.execute(
            "SELECT max(id) FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
            (factory_pid,),
        ).fetchone()
        if last and last[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                ("2026-10-01T10:00:00+00:00", "planted .softfield/cards/f167-second.md", last[0]),
            )
            conn.commit()
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f32")
    assert len(ideas) == 2
    assert ideas[0].state == "planted"
    assert ideas[0].card == "f166"
    assert ideas[1].state == "planted"
    assert ideas[1].card == "f167"


def test_idea_on_its_way_when_done_is_null(db_path, tmp_path):
    """An idea whose request has ``from`` equal to its id and ``done`` NULL is
    \"on its way\"."""
    from factory_dashboard.sheet import review_ideas
    from runner import metrics
    from tests.factory_dashboard.conftest import NOW

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f33",
            title="Milestone f33",
            status="in progress",
            signoff={"what_next": "- **Factory:**\n  > A factory idea.\n"},
        )
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "A factory idea.", "from": "f33/1"}),
            NOW.isoformat(),
        )
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f33")
    assert len(ideas) == 1
    assert ideas[0].state == "on its way"


@pytest.mark.parametrize(
    ("planted", "sent"),
    [
        # F327 D2: edited, the source line left off
        (
            "A sharper idea.\n\nMy own note.\n\nFrom F34's review.",
            "A sharper idea.\n\nMy own note.",
        ),
        # written on after the source line, as M19's idea 2 was (request 1986)
        (
            "A factory idea. From F34's review. Or maybe part of doctor?",
            "A factory idea. Or maybe part of doctor?",
        ),
        # unedited, as the plate's Plant sends it
        ("A factory idea. From F34's review.", None),
        # only the source line's dots changed (F302's idea 1)
        ("A factory idea.  From F34's review...", None),
        # spaces and the final full stop alone
        ("  A factory   idea\nFrom F34's review.", None),
    ],
)
def test_an_idea_s_sent_holds_the_plant_s_words_only_when_changed(db_path, tmp_path, planted, sent):
    """F327 D1, D2: ``sent`` is the matched plant's words without its "From <key>'s review"
    line, and None when they equal the idea's text but for spaces, a full stop or dots."""
    from factory_dashboard.sheet import review_ideas
    from runner import metrics
    from tests.factory_dashboard.conftest import NOW

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f34",
            title="Milestone f34",
            status="in progress",
            signoff={"what_next": "- **Factory:**\n  > A factory idea.\n"},
        )
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": planted, "from": "f34/1"}),
            NOW.isoformat(),
        )
    finally:
        conn.close()
    [idea] = review_ideas(metrics.open_db(db_path), PROJECT, "f34")
    assert idea.state == "on its way"
    assert idea.sent == sent


def test_an_idea_with_no_plant_has_no_sent_words(db_path):
    from factory_dashboard.sheet import review_ideas
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_milestone(
            conn,
            pid,
            "f34",
            title="M",
            status="done",
            signoff={"what_next": "- **Product:**\n  > A product idea.\n"},
        )
    finally:
        conn.close()
    [idea] = review_ideas(metrics.open_db(db_path), PROJECT, "f34")
    assert idea.state == "plant" and idea.sent is None


def test_mixed_product_factory_ideas_match_independently(db_path, tmp_path):
    """Two ideas of one review, each with its own plant request in a different project,
    each show their own state.

    Product requests are stored in the review project; factory requests in the factory project.
    The old code chose one target project for the whole review, so Product requests
    stored in the review project were ignored when a Factory idea existed.
    """
    from factory_dashboard.sheet import review_ideas
    from runner import metrics
    from tests.factory_dashboard.conftest import NOW

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f34",
            title="Milestone f34",
            status="in progress",
            signoff={
                "what_next": (
                    "- **Product:**\n  > A product idea.\n- **Factory:**\n  > A factory idea.\n"
                )
            },
        )
        # Product idea's plant request is stored in the review project
        metrics.add_request(
            conn,
            review_pid,
            "plant",
            "",
            json.dumps({"text": "A product idea.", "from": "f34/1"}),
            NOW.isoformat(),
        )
        req_prod = conn.execute(
            "SELECT id FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
            (review_pid,),
        ).fetchone()
        if req_prod and req_prod[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                (
                    "2026-10-01T10:00:00+00:00",
                    "planted .softfield/cards/f168-product.md",
                    req_prod[0],
                ),
            )
        # Factory idea's plant request is stored in the factory project
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "A factory idea.", "from": "f34/2"}),
            NOW.isoformat(),
        )
        req_fact = conn.execute(
            "SELECT id FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
            (factory_pid,),
        ).fetchone()
        if req_fact and req_fact[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                (
                    "2026-10-01T10:00:00+00:00",
                    "planted .softfield/cards/f169-factory.md",
                    req_fact[0],
                ),
            )
            conn.commit()
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f34")
    assert len(ideas) == 2
    assert ideas[0].state == "planted"
    assert ideas[0].card == "f168"
    assert ideas[1].state == "planted"
    assert ideas[1].card == "f169"


def test_id_less_idea_matches_by_text_not_project_fallback(db_path, tmp_path):
    """An idea without a ``from`` field must match its own request by text similarity,
    not grab the first request for the target project.

    Without the fix, the project-name fallback selects the newest request first,
    which may belong to another idea, causing both ideas to match to the wrong request.
    """
    from factory_dashboard.sheet import review_ideas
    from runner import metrics

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        # Two factory ideas
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f164",
            title="Milestone f164",
            status="in progress",
            signoff={
                "what_next": (
                    "- **Factory:**\n  > First idea for the factory.\n"
                    "- **Factory:**\n  > Second idea for the factory.\n"
                )
            },
        )
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        # Request 1 (lower ID): text matches idea1, no ``from`` field
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "First idea for the factory."}),
            NOW.isoformat(),
        )
        # Request 2 (higher ID): has ``from`` for idea2, will be returned first
        metrics.add_request(
            conn,
            factory_pid,
            "plant",
            "",
            json.dumps({"text": "Second idea for the factory.", "from": "f164/2"}),
            NOW.isoformat(),
        )
        # Mark request1 as planted (lower ID, so it's older)
        req1 = conn.execute(
            "SELECT id FROM owner_requests WHERE project_id = ? AND kind = 'plant'"
            " ORDER BY id ASC LIMIT 1",
            (factory_pid,),
        ).fetchone()
        if req1 and req1[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                ("2026-10-01T10:00:00+00:00", "planted .softfield/cards/f164-first.md", req1[0]),
            )
        # Mark request2 as planted (higher ID, so it's newer)
        last = conn.execute(
            "SELECT max(id) FROM owner_requests WHERE project_id = ? AND kind = 'plant'",
            (factory_pid,),
        ).fetchone()
        if last and last[0]:
            conn.execute(
                "UPDATE owner_requests SET done = ?, result = ? WHERE id = ?",
                ("2026-10-01T10:00:00+00:00", "planted .softfield/cards/f170-second.md", last[0]),
            )
            conn.commit()
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f164")
    assert len(ideas) == 2
    assert ideas[0].state == "planted"
    assert ideas[0].card == "f164"
    assert ideas[1].state == "planted"
    assert ideas[1].card == "f170"


def test_idea_with_empty_text_matches_no_request(db_path, tmp_path):
    """An idea whose text is empty once normalised (just a full stop) matches no request."""
    from factory_dashboard.sheet import _same_text, review_ideas
    from runner import metrics

    assert not _same_text(" . ", "Anything at all")
    assert _same_text("First idea.", "First   idea for the factory.")

    factory_repo = _factory_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "factory", repo=str(factory_repo))
        review_pid = metrics.find_project(conn, PROJECT)
        assert review_pid is not None
        metrics.upsert_milestone(
            conn,
            review_pid,
            "f164",
            title="Milestone f164",
            status="in progress",
            signoff={"what_next": "- **Factory:**\n  > .\n"},
        )
        factory_pid = metrics.find_project(conn, "factory")
        assert factory_pid is not None
        metrics.add_request(
            conn, factory_pid, "plant", "", json.dumps({"text": "Anything."}), NOW.isoformat()
        )
        conn.commit()
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f164")
    assert len(ideas) == 1
    assert ideas[0].state == "plant"


def test_a_press_of_another_idea_never_counts_for_one_its_text_starts_with(db_path):
    """Idea 2's press, "Add X to Y. From F28's review.", starts with idea 1's text "Add X":
    it is idea 2's alone, and idea 1 keeps its buttons."""
    from factory_dashboard.sheet import review_ideas

    _make_milestone_with_what_next(
        db_path, PROJECT, "f28", "- **Factory:**\n  > Add X.\n  > Add X to Y.\n"
    )
    _make_plant_request(
        db_path, PROJECT, {"text": "Add X to Y. From F28's review.", "from": "f28/2"}
    )
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert [(i.id, i.state) for i in ideas] == [("f28/1", "plant"), ("f28/2", "on its way")]


def test_a_quoted_line_takes_its_area_from_its_own_section_only(db_path):
    """What next ends under Product; a quoted line in What clogged with no bullet above it in
    its own section is a factory idea, not product (D2: "in its section")."""
    from factory_dashboard.sheet import review_ideas

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_milestone(
            conn,
            pid,
            "f28",
            title="Milestone f28",
            status="in progress",
            signoff={
                "what_next": "- **Product:**\n  > A product idea.\n",
                "clogged": "> Log why the runner skipped each ready ticket.\n",
            },
        )
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert [(i.id, i.area) for i in ideas] == [("f28/1", "product"), ("f28/2", "factory")]


def test_a_sheet_with_ideas_outside_what_next_still_gives_them(db_path):
    """D2: any section's quoted lines are ideas, even with no What next at all."""
    from factory_dashboard.sheet import review_ideas

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        metrics.upsert_milestone(
            conn,
            pid,
            "f28",
            title="Milestone f28",
            status="in progress",
            signoff={"clogged": "- Twelve idle hours.\n  > Say why a ready ticket waits.\n"},
        )
    finally:
        conn.close()
    ideas = review_ideas(metrics.open_db(db_path), PROJECT, "f28")
    assert [i.text for i in ideas] == ["Say why a ready ticket waits."]


# --- f216-02: caught, spend, and _to_html -----------------------------------------------


def test_caught_lists_findings_with_outcomes_ordered_by_severity(db_path):
    """The card's ``caught`` lists findings with "fixed", "left", "ticket" or "for you"
    as D11 says, blocking first, should-fix second, nit third, then by key."""
    from factory_dashboard.sheet import _caught

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        m_id = metrics.upsert_milestone(conn, pid, "f216-test")
        # Add findings with different severities and routes
        metrics.add_finding(
            conn,
            m_id,
            "F1",
            severity="blocking",
            route="local",
            summary="A blocking bug",
        )
        metrics.add_finding(
            conn,
            m_id,
            "F2",
            severity="blocking",
            route="report",
            summary="A blocking issue",
        )
        metrics.add_finding(
            conn,
            m_id,
            "F3",
            severity="should-fix",
            route="later",
            summary="Should fix this",
        )
        metrics.add_finding(
            conn,
            m_id,
            "F4",
            severity="nit",
            route="adr",
            summary="A nit",
        )
        metrics.add_finding(
            conn,
            m_id,
            "F5",
            severity="should-fix",
            route="backlog",
            summary="Old backlog",
        )
        # A resolved finding
        metrics.add_finding(
            conn,
            m_id,
            "F6",
            severity="blocking",
            route="local",
            summary="Was fixed",
            resolved=True,
        )
        conn.commit()
    finally:
        conn.close()
    caught = _caught(metrics.open_db(db_path), m_id)
    # Blocking first, then should-fix, then nit; within same severity by key
    assert len(caught) == 6
    assert caught[0].severity == "blocking"
    assert caught[0].outcome == "ticket"  # F1, route "local"
    assert caught[1].severity == "blocking"
    assert caught[1].outcome == "left"  # F2, route "report"
    assert caught[2].severity == "blocking"
    assert caught[2].outcome == "fixed"  # F6, resolved
    assert caught[3].severity == "should-fix"
    assert caught[3].outcome == "ticket"  # F3, route "later"
    assert caught[4].severity == "should-fix"
    assert caught[4].outcome == "ticket"  # F5, route "backlog"
    assert caught[5].severity == "nit"
    assert caught[5].outcome == "for you"  # F4, route "adr"


def test_caught_handles_backlog_route_as_ticket(db_path):
    """The old route ``backlog`` reads "ticket" (D11)."""
    from factory_dashboard.sheet import _caught

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        m_id = metrics.upsert_milestone(conn, pid, "f216-bl")
        metrics.add_finding(
            conn,
            m_id,
            "F1",
            severity="should-fix",
            route="backlog",
            summary="Old finding",
        )
        conn.commit()
    finally:
        conn.close()
    caught = _caught(metrics.open_db(db_path), m_id)
    assert len(caught) == 1
    assert caught[0].outcome == "ticket"


def test_spend_gives_dollars_by_role_largest_first_with_share(db_path):
    """The card's ``spend`` gives dollars by role with plain labels, largest first,
    and share to scale."""
    from factory_dashboard.sheet import _milestone_spend

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        m_id = metrics.upsert_milestone(conn, pid, "f216-spend")
        run = metrics.upsert_run(conn, pid, "20261001-100000")
        # Different roles with different costs
        _job(conn, run, m_id, None, "review", OPUS, 1, "passed", cost_usd=3.0)
        _job(conn, run, m_id, None, "escalation", OPUS, 1, "passed", cost_usd=1.5)
        _job(conn, run, m_id, None, "checkpoint", SONNET, 1, "passed", cost_usd=0.5)
        _job(conn, run, m_id, None, "planner", OPUS, 1, "passed", cost_usd=2.0)
        conn.commit()
    finally:
        conn.close()
    spend = _milestone_spend(metrics.open_db(db_path), m_id)
    assert len(spend) == 4
    # Largest first
    assert spend[0].label == "The review"
    assert spend[0].usd == 3.0
    assert spend[0].share == 1.0
    assert spend[1].label == "Planning"
    assert spend[1].usd == 2.0
    assert spend[1].share == pytest.approx(0.67)
    assert spend[2].label == "The lead finishing a developer's ticket"
    assert spend[2].usd == 1.5
    assert spend[2].share == pytest.approx(0.5)
    assert spend[3].label == "Checkpoints"
    assert spend[3].usd == 0.5
    assert spend[3].share == pytest.approx(0.17)


def test_spend_labels_role_names_per_d10(db_path):
    """D10's plain labels: review, escalation, planner, lead-ticket, direction, checkpoint."""
    from factory_dashboard.sheet import _milestone_spend

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        m_id = metrics.upsert_milestone(conn, pid, "f216-labels")
        run = metrics.upsert_run(conn, pid, "20261001-110000")
        _job(conn, run, m_id, None, "lead-ticket", OPUS, 1, "passed", cost_usd=1.0)
        _job(conn, run, m_id, None, "direction", OPUS, 1, "passed", cost_usd=1.0)
        conn.commit()
    finally:
        conn.close()
    spend = _milestone_spend(metrics.open_db(db_path), m_id)
    labels = [s.label for s in spend]
    assert "The lead's tickets" in labels
    assert "Directions for developers" in labels


def test_spend_developer_with_jobs_no_dollars(db_path):
    """A developer role with jobs and no dollars is "Developers, on your GPU" at $0."""
    from factory_dashboard.sheet import _milestone_spend

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        m_id = metrics.upsert_milestone(conn, pid, "f216-dev")
        run = metrics.upsert_run(conn, pid, "20261001-120000")
        ticket = metrics.upsert_ticket(
            conn,
            pid,
            "f216-01",
            milestone_id=m_id,
            kind="developer",
            state="done",
        )
        _job(conn, run, m_id, ticket, "developer", LOCAL, 1, "passed", tokens_in=10_000)
        _job(conn, run, m_id, None, "review", OPUS, 1, "passed", cost_usd=2.0)
        conn.commit()
    finally:
        conn.close()
    spend = _milestone_spend(metrics.open_db(db_path), m_id)
    labels = [s.label for s in spend]
    assert "Developers, on your GPU" in labels
    dev_row = next(s for s in spend if s.label == "Developers, on your GPU")
    assert dev_row.usd == 0.0
    assert dev_row.share == 0.0


def test_spend_includes_pre_review_label(db_path):
    """A milestone with a pre-review job lists it under "Copilot's pre-reviews"."""
    from factory_dashboard.sheet import _milestone_spend

    conn = metrics.open_db(db_path)
    try:
        pid = metrics.find_project(conn, PROJECT)
        assert pid is not None
        m_id = metrics.upsert_milestone(conn, pid, "f285-pre")
        run = metrics.upsert_run(conn, pid, "20261001-130000")
        _job(conn, run, m_id, None, "pre-review", "copilot-auto", 1, "passed", cost_usd=1.5)
        conn.commit()
    finally:
        conn.close()
    spend = _milestone_spend(metrics.open_db(db_path), m_id)
    labels = [s.label for s in spend]
    assert "Copilot's pre-reviews" in labels


# --- F398: a Simpler: idea's clean-up plate -----------------------------------------------

_SIMPLER = "Simpler: in stampu/static/stampu.css, drop the .tag.again rule."


def test_a_simpler_idea_plate_shows_add_to_cleanups_and_edit_first(planning, db_path, serve):
    """F398 D6: on a review page, a Simpler: idea shows "Add to clean-ups" and "Edit first"
    only, with no Plant buttons, and the hint text."""
    _sheet(db_path, "f28", what_next=f"- **Factory:**\n  > {_SIMPLER}\n")
    review = _review_section(_thread(serve(), "f28"))
    assert "Add to clean-ups" in _text(review)
    assert "Edit first" in _text(review)
    assert "Plant and ask the lead" not in _text(review)
    assert "Plant and build" not in _text(review)
    assert "Plant" not in _text(review)
    assert "The card goes to the lead to plan and build when it holds 3 lines." in _text(review)


def test_add_to_cleanups_sends_a_plant_with_text_area_and_from(page, planning, db_path, serve):
    """F398 D6: "Add to clean-ups" sends a plant request with the idea's text, area and from,
    without ask or build."""
    _sheet(db_path, "f28", what_next=f"- **Factory:**\n  > {_SIMPLER}\n")
    _open_ideas(page, serve(), "/planning/f28?project=" + PROJECT)
    with page.expect_response("**/requests"):
        page.locator("#idea-f28-1").get_by_role(
            "button", name="Add to clean-ups", exact=True
        ).click()
    plants = _plants(db_path)
    assert len(plants) == 1
    val = plants[0]
    # F299: its card gathers several reviews' lines, so each line says its own
    assert val["text"] == f"{_SIMPLER} From F28's review."
    assert val["area"] == "factory"
    assert val["from"] == "f28/1"
    assert "ask" not in val
    assert "build" not in val


def test_edit_first_sends_the_owners_words_with_add_to_cleanups(page, planning, db_path, serve):
    """F398 D6: the words typed after "Edit first" go with "Add to clean-ups"."""
    _sheet(db_path, "f28", what_next=f"- **Factory:**\n  > {_SIMPLER}\n")
    _open_ideas(page, serve(), "/planning/f28?project=" + PROJECT)
    plate = page.locator("#idea-f28-1")
    plate.get_by_role("button", name="Edit first", exact=True).click()
    plate.locator("textarea").fill("Simpler: my own words.")
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Add to clean-ups", exact=True).click()
    [val] = _plants(db_path)
    assert val["text"] == "Simpler: my own words."


@pytest.mark.parametrize(
    ("result", "word"),
    [
        ("planted .softfield/cards/f166-clean-ups-from-reviews.md", "Gathered"),
        ("planted already: .softfield/cards/f166-clean-ups-from-reviews.md", "Gathered"),
        (
            "planted .softfield/cards/f166-clean-ups-from-reviews-2.md, queued for the lead",
            "Gathered",
        ),
        # request 2536's, before F398: a card of its own, which gathered nothing
        (
            "planted .softfield/cards/f166-simpler-in-stampu-static-stampu-css-3.md,"
            " queued for the lead",
            "Planted",
        ),
    ],
)
def test_a_simpler_idea_reads_gathered_only_on_a_clean_up_card(
    planning, db_path, serve, result, word
):
    """F398 D6: on a clean-up card it reads "<key> Gathered · open its thread"; one planted
    before F398 still says Planted."""
    _sheet(db_path, "f28", what_next=f"- **Factory:**\n  > {_SIMPLER}\n")
    _plant(
        db_path,
        {"text": f"{_SIMPLER} From F28's review.", "from": "f28/1", "area": "factory"},
        done="2026-10-01T10:00:00+00:00",
        result=result,
    )
    review = _review_section(_thread(serve(), "f28"))
    assert f"F166 {word} · open its thread" in _text(review)
    assert 'href="/planning/f166?project=' in review


def test_other_idea_plates_are_unchanged(planning, db_path, serve):
    """F398: every other idea's plate is unchanged: three Plant buttons plus Edit first."""
    _sheet(db_path, "f28")
    review = _review_section(_thread(serve(), "f28"))
    buttons = _idea_buttons(review)
    assert set(buttons) == {"Plant", "Plant and ask the lead", "Plant and build", "Turn it down"}
    assert "Plant and ask the lead" in _text(review)
    assert "Plant and build" in _text(review)


# --- F65 D3: round section on the card's page -------------------------------------------


def test_a_round_with_asked_shows_its_heading_and_quoted_messages(planning, db_path, serve):
    """F65 D3: with a round in the sheet, the review section starts with "Round N: what
    changed since your comment", each message in asked quoted with its local time, then the
    rest of the sheet under a closed fold."""
    review = _drawn(
        db_path,
        serve,
        "f65-round",
        round_no=2,
        round="- Changed.",
        in_short="Short.",
        asked=[
            {
                "at": "2026-10-09T08:12:00+00:00",
                "text": "The sign off button doesn't say what it does.",
            },
            {"at": "2026-10-09T11:40:00+00:00", "text": "I'd also like to see the review."},
        ],
    )
    # Round heading with "your comment"
    assert "Round 2: what changed since your comment" in _text(review)
    # Messages quoted
    review_text = _text(review)
    assert "The sign off button doesn't say what it does." in review_text
    assert "I'd also like to see the review." in review_text
    # Rest of the sheet in a closed fold
    assert "The whole card, as it is now" in _text(review)
    assert 'class="fold"' in review


def test_a_round_with_empty_asked_shows_different_heading(planning, db_path, serve):
    """F65 D3: with an empty asked, the heading is "Round N: what changed since the last review"""
    review = _drawn(
        db_path,
        serve,
        "f65-empty",
        round_no=3,
        round="- More changed.",
        asked=[],
    )
    assert "Round 3: what changed since the last review" in _text(review)
    assert "your comment" not in review


def test_a_message_with_html_is_escaped(planning, db_path, serve):
    """F65 D3: a message with HTML in it shows as text."""
    review = _drawn(
        db_path,
        serve,
        "f65-html",
        round_no=1,
        round="- Changed.",
        asked=[{"at": "2026-10-09T08:12:00+00:00", "text": "Use <script> tag."}],
    )
    assert "&lt;script&gt;" in review
    assert "<script>" not in review


def test_a_round_shows_its_text_formatted_as_html(planning, db_path, serve):
    """F65 D8: a round of ``"- **Sign off** says what it does.\n- Use <b>.\"` shows as a list
    of two items, "Sign off" in bold, and ``<b>`` as escaped text."""
    review = _drawn(
        db_path,
        serve,
        "f65-format",
        round_no=1,
        round="- **Sign off** says what it does.\n- Use <b>.",
    )
    # Shows as a list (ul with li elements)
    assert "<ul>" in review
    # "Sign off" in <strong> tags
    assert "<strong>Sign off</strong>" in review
    # <b> as escaped text (the input literal <b> is escaped, not the HTML tag)
    assert "&lt;b&gt;" in review
    # The raw markdown stars are gone
    assert "**Sign off**" not in review


def test_needs_your_answer_is_open_and_visible_with_a_round(planning, db_path, serve, page):
    """F65 D8: with a round and decisions that asks something, "Needs your answer" is open,
    after the round's text and before the closed "The whole card, as it is now" fold; a browser
    test sees it with is_visible() while In short, inside the fold, is not visible until the
    fold is opened."""
    _drawn(
        db_path,
        serve,
        "f65-needs-answer",
        round_no=1,
        round="- Changed.",
        decisions="- **ADR 39:** accept `it`?",
        in_short="Short text.",
    )
    # _drawn splits the key on "-", so the thread is "f65"
    open_page(page, serve(), "/planning/f65")
    assert page.locator(".needs-answer").is_visible()
    assert "needs your answer" in page.locator(".needs-answer > b").inner_text().lower()
    # drawn, its tags not shown as text
    assert page.locator(".needs-answer .sheet li").inner_text() == "ADR 39: accept it?"
    below = "([a, b]) => a.getBoundingClientRect().bottom <= b.getBoundingClientRect().top"
    places = [page.query_selector(s) for s in (".round", ".needs-answer", "#review details")]
    assert page.evaluate(below, places[:2]) and page.evaluate(below, places[1:])
    # "In short" is inside the closed fold
    assert not page.locator(".in-short").is_visible()
    page.click("#review details > summary")
    assert page.locator(".in-short").is_visible()


def test_sign_off_and_whole_review_stay_outside_the_fold(planning, db_path, serve, page):
    """F65 D8: Sign off and "The whole review" show with the fold closed."""
    sheet = {"round": "- Changed.", "round_no": 2, "in_short": "Short.", "how_to_test": "1. Try."}
    _write(
        db_path, lambda conn: metrics.upsert_milestone(conn, planning, "m4", signoff=dict(sheet))
    )
    open_page(page, serve(), "/planning/m4")
    assert not page.locator("#review .in-short").is_visible()
    assert page.locator("#signoff-button").is_visible()
    assert page.locator("#review .whole").is_visible()


@pytest.mark.usefixtures("paris")
def test_quoted_messages_show_local_time_and_keep_their_lines(planning, db_path, serve, page):
    """F65 D8: each quoted message shows its local time as "09 Oct 10:12", and keeps its line
    breaks."""
    _drawn(
        db_path,
        serve,
        "f65-time",
        round_no=1,
        round="- Changed.",
        asked=[
            {
                "at": "2026-10-09T08:12:00+00:00",
                "text": "First line.\nSecond line.",
            },
        ],
    )
    open_page(page, serve(), "/planning/f65")
    quote = page.locator("#review blockquote")
    assert quote.locator("b").inner_text() == "You, 09 Oct 10:12:"
    assert quote.locator(".text").inner_text() == "“First line.\nSecond line.”"


def test_a_round_at_390px_does_not_scroll_sideways(planning, db_path, serve, page):
    """F65 D8: at 390 px, a round with a quoted message holding one very long word doesn't
    scroll sideways."""
    long_word = "x" * 200
    _drawn(
        db_path,
        serve,
        "f65-narrow",
        round_no=1,
        round="- Changed.",
        asked=[
            {
                "at": "2026-10-09T08:12:00+00:00",
                "text": long_word,
            },
        ],
    )
    # _drawn splits the key on "-", so the thread is "f65"
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning/f65")
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    # wrapped, not cut off
    fits = "e => e.scrollWidth <= e.clientWidth"
    assert page.locator("#review .round").evaluate(fits)
    assert page.locator("#review blockquote").evaluate(fits)


def test_round_heading_and_quotes_use_tokens(planning, db_path, serve, page):
    """F65 D8: the round's heading and the quotes' left edge follow the picture, in the tokens
    at the top of dashboard.css, under .thread-page #review."""
    _drawn(
        db_path,
        serve,
        "f65-tokens",
        round_no=1,
        round="- Changed.",
        asked=[
            {
                "at": "2026-10-09T08:12:00+00:00",
                "text": "Hello.",
            },
        ],
    )
    # _drawn splits the key on "-", so the thread is "f65"
    open_page(page, serve(), "/planning/f65")
    hazard = page.evaluate(
        "() => { const e = document.body.appendChild(document.createElement('i'));"
        " e.style.color = 'var(--hazard)'; return getComputedStyle(e).color; }"
    )
    heading = page.locator("#review .round > h2")
    assert heading.evaluate("e => getComputedStyle(e).color") == hazard
    assert "Chakra Petch" in heading.evaluate("e => getComputedStyle(e).fontFamily")
    quote = page.locator("#review blockquote")
    assert quote.evaluate("e => getComputedStyle(e).borderLeftColor") == hazard
    assert quote.evaluate("e => getComputedStyle(e).marginLeft") == "0px"


def test_without_a_round_the_section_is_unchanged(planning, db_path, serve):
    """F65 D8: without a round, the section is unchanged: no round div, no fold, but
    "Needs your answer" still shows for decisions (the old behavior)."""
    review = _drawn(
        db_path,
        serve,
        "f65-no-round",
        in_short="Short.",
        decisions="ADR 39?",
    )
    assert 'class="round"' not in review
    assert "Needs your answer" in review
    assert "The whole card, as it is now" not in review
    assert "In short" in review


# --- F65 D7: off To sign off at once; the plate and Drop this round --------------------------


def test_an_approve_plan_waiting_takes_a_ripe_card_off_the_desk(db, planning, db_path, serve):
    """With an ``approve_plan`` waiting for a ripe card, the desk's To sign off doesn't list it."""
    from factory_dashboard.planning import desk
    from tests.factory_dashboard.test_planning import _write

    html = _thread(serve(), "m4")
    # First verify m4 is on the desk
    assert "waits for your sign-off" in html
    # Now add an approve_plan request for m4
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
            " VALUES (?, 'approve_plan', ?, '', ?)",
            (planning, "m4", NOW.isoformat()),
        ),
    )
    groups = desk(db, PROJECT, NOW)
    ripe_group = next(g for g in groups if g.key == "ripe")
    ripe_keys = {i.link.removeprefix("/planning/") for i in ripe_group.items}
    assert "m4" not in ripe_keys


def test_the_round_plate_shows_when_a_card_is_in_a_round(planning, db_path, serve):
    """With an ``approve_plan`` waiting for a ripe card, its page shows the round plate
    with "More work approved" and "queued at the runner's next pick"."""
    from tests.factory_dashboard.test_planning import _write

    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
            " VALUES (?, 'approve_plan', ?, '', ?)",
            (planning, "m4", NOW.isoformat()),
        ),
    )
    html = _thread(serve(), "m4")
    assert "More work approved" in html
    assert "queued at the runner's next pick" in html  # no tickets yet
    assert 'class="round-plate"' in html
    assert 'id="signoff-button"' not in html


def test_the_round_plate_lists_tickets_when_they_are_ready(planning, db_path, serve):
    """With tickets ready, the plate lists them, each a link."""
    from runner import metrics
    from tests.factory_dashboard.test_planning import _write

    # Add an approve_plan request
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
            " VALUES (?, 'approve_plan', ?, '', ?)",
            (planning, "m4", "2026-10-09T08:00:00+00:00"),
        ),
    )
    # Add a ticket in ready state for m4
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        m4 = conn.execute("SELECT id FROM milestones WHERE key = 'm4'").fetchone()
        assert m4 is not None
        metrics.upsert_ticket(
            conn,
            project,
            "m4-01-ticket",
            milestone_id=m4["id"],
            kind="developer",
            state="ready",
            difficulty=3,
            title="A ticket.",
        )
    finally:
        conn.close()

    html = _thread(serve(), "m4")
    assert '<a class="id" href="/tickets/m4-01-ticket?' in html
    assert "m4-01-ticket" in html
    assert '<span class="crate-state">ready</span>' in html
    assert "queued at the runner's next pick" not in html


@pytest.mark.parametrize("why", ["due", "open"])
def test_a_card_with_its_review_due_or_open_is_not_ripe(planning, db_path, db, serve, why):
    from factory_dashboard.planning import desk
    from tests.factory_dashboard.test_planning import _write

    def write(conn):
        if why == "due":
            metrics.upsert_milestone(conn, planning, "m4", status=metrics.REVIEW_DUE)
        else:
            metrics.queue_job(conn, planning, "review", "m4", "a round", NOW.isoformat())

    client = serve()
    _write(db_path, write)
    ripe = [i.link for g in desk(db, PROJECT, NOW) if g.key == "ripe" for i in g.items]
    assert "/planning/m4" not in ripe
    html = _thread(client, "m4")
    assert '<span class="now" aria-current="step">Review</span>' in html
    assert 'id="signoff-button"' not in html
    assert 'id="drop-round"' not in html  # all of it is merged: nothing left to set aside


def test_a_new_approval_before_a_due_review_can_be_dropped(planning, db_path, serve):
    def write(conn):
        metrics.upsert_milestone(conn, planning, "m4", status=metrics.REVIEW_DUE)
        metrics.add_request(conn, planning, "approve_plan", "m4", None, NOW.isoformat())

    client = serve()
    _write(db_path, write)
    html = _thread(client, "m4")
    assert '<span class="now" aria-current="step">Approved</span>' in html
    assert 'id="drop-round"' in html


@pytest.mark.usefixtures("paris")
def test_a_round_with_only_a_blocked_ticket_keeps_its_plate(planning, db_path, serve):
    """The card isn't ripe, so its page still says why and how to bring it back."""

    def write(conn):
        [m4] = conn.execute("SELECT id FROM milestones WHERE key = 'm4'").fetchall()
        metrics.upsert_ticket(conn, planning, "m4-09-b", milestone_id=m4["id"], state="blocked")
        at = "2026-09-30T22:30:00+00:00"
        metrics.add_request(conn, planning, "approve_plan", "m4", None, at)
        conn.execute("UPDATE owner_requests SET done = ? WHERE created = ?", (at, at))

    client = serve()
    _write(db_path, write)
    html = _thread(client, "m4")
    assert '<span class="crate-state">blocked</span>' in html
    assert "you approved it 01 Oct 00:30" in html  # the day too: a round can wait for weeks
    assert 'id="drop-round"' in html and 'id="signoff-button"' not in html


def test_sign_off_shows_when_no_review_due_or_open(planning, db_path, serve):
    """With every ticket done and no review due or open, Sign off shows as today."""
    html = _thread(serve(), "m4")
    assert 'id="signoff-button"' in html
    assert "Sign off" in html
    assert 'class="round-plate"' not in html


def test_dropping_posts_one_set_aside_with_value_round(planning, db_path, serve, page):
    """Pressing Drop this round shows "dropping at the runner's next pick" with the dashed
    edge at once, and posts one ``set_aside`` with the value ``round``."""
    from tests.factory_dashboard.conftest import open_page
    from tests.factory_dashboard.test_planning import _write

    # Add an approve_plan request
    _write(
        db_path,
        lambda conn: conn.execute(
            "INSERT INTO owner_requests (project_id, kind, subject, value, created)"
            " VALUES (?, 'approve_plan', ?, '', ?)",
            (planning, "m4", NOW.isoformat()),
        ),
    )
    client = serve()
    open_page(page, client, "/planning/m4")
    page.set_viewport_size({"width": 1024, "height": 768})
    # Press Drop this round
    page.click("#drop-round")
    asked = page.locator("#round .pill.asked")
    asked.wait_for()
    assert asked.text_content() == "Dropping this round at the runner's next pick"
    assert asked.evaluate("e => getComputedStyle(e).borderTopStyle") == "dashed"
    assert page.locator("#drop-round").count() == 0
    page.wait_for_function("() => !document.querySelector('.htmx-request')")
    conn = metrics.open_db(db_path)
    try:
        posted = conn.execute(
            "SELECT subject, value FROM owner_requests WHERE kind = 'set_aside'"
        ).fetchall()
    finally:
        conn.close()
    assert [tuple(r) for r in posted] == [("m4", "round")]
    # and it is still on its way after a reload
    assert 'id="drop-round"' not in _thread(client, "m4")


# --- an idea turned down (F357 D2) -------------------------------------------------------------


def _ask_of_idea(db_path, kind: str, value: str, result: str | None, *, project: str = PROJECT):
    """A ``plant`` or ``turn_down`` of the idea f357/1; with no ``result``, still open."""
    conn = metrics.open_db(db_path)
    try:
        pid = metrics.upsert_project(conn, project)
        subject = "f357/1" if kind == "turn_down" else ""
        asked = metrics.add_request(conn, pid, kind, subject, value, NOW.isoformat())
        if result is not None:
            metrics.finish_request(conn, asked, NOW.isoformat(), result)
    finally:
        conn.close()


def _turned(db_path, result: str | None = "turned down", why: str = "not another gate", **more):
    value = json.dumps({"text": "A factory idea.", "why": why})
    _ask_of_idea(db_path, "turn_down", value, result, **more)


def _planted(db_path, result: str | None) -> None:
    value = json.dumps({"text": "A factory idea. From F357's review.", "from": "f357/1"})
    _ask_of_idea(db_path, "plant", value, result)


def _the_idea(db_path) -> plates.Idea:
    conn = metrics.open_db(db_path)
    try:
        [idea] = sheet.review_ideas(conn, PROJECT, "f357")
        return idea
    finally:
        conn.close()


@pytest.fixture
def one_idea(db_path):
    _make_milestone_with_what_next(
        db_path, PROJECT, "f357", "- **Factory:**\n  > A factory idea.\n"
    )
    return db_path


def test_a_turned_down_idea_says_why(one_idea):
    _turned(one_idea)
    idea = _the_idea(one_idea)
    assert (idea.state, idea.said, idea.card) == ("turned down", "not another gate", None)


@pytest.mark.parametrize("value", ['{"text": "x"}', '{"text": "x", "why": ""}'])
def test_a_turn_down_with_no_reason_says_nothing(one_idea, value):
    _ask_of_idea(one_idea, "turn_down", value, "turned down")
    idea = _the_idea(one_idea)
    assert (idea.state, idea.said) == ("turned down", "")


def test_an_open_turn_down_is_on_its_way(one_idea):
    _turned(one_idea, None)
    idea = _the_idea(one_idea)
    assert (idea.state, idea.said) == ("on its way", "not another gate")


@pytest.mark.parametrize(
    ("result", "state"),
    [(None, "on its way"), ("planted .softfield/cards/f9-a.md", "planted"), ("no room", "refused")],
)
def test_a_plant_sent_after_a_turn_down_wins(one_idea, result, state):
    _turned(one_idea)
    _planted(one_idea, result)
    assert _the_idea(one_idea).state == state


def test_a_turn_down_after_a_refused_plant_wins(one_idea):
    _planted(one_idea, "no room")
    _turned(one_idea)
    idea = _the_idea(one_idea)
    assert (idea.state, idea.said) == ("turned down", "not another gate")


def test_a_refused_turn_down_leaves_the_idea_as_it_was(one_idea):
    _turned(one_idea, "a turn_down is JSON")
    assert _the_idea(one_idea).state == "plant"


def test_another_projects_turn_down_leaves_the_idea_alone(one_idea):
    _turned(one_idea, project="elsewhere")
    idea = _the_idea(one_idea)
    assert (idea.state, idea.said) == ("plant", None)


# --- the thread's "Lessons and memory" fold (F261 D8) ----------------------------------------


def _lessons_fold(review: str) -> str:
    """The fold, the last one of the plate; the memory plates hold folds of their own."""
    start = review.index('<details class="part" id="lessons-memory">')
    return review[start : review.index('<a class="whole"', start)]


def _fold_summary(review: str) -> str:
    found = re.search(r"<summary[^>]*>Lessons and memory.*?</summary>", review, re.S)
    assert found, "no Lessons and memory fold"
    return _text(found[0])


def test_lessons_and_memory_is_a_closed_fold_suggestions_first(planning, db_path, serve):
    review = _drawn(
        db_path,
        serve,
        "f280-fold",
        what_next="> An idea.",
        lessons="- First lesson.\n> Remember (you): A rule.\n- Second lesson.",
    )
    assert '<details class="part" id="lessons-memory">' in review  # closed
    assert review.index("Ideas from this review") < review.index("Lessons and memory")
    fold = _lessons_fold(review)
    assert fold.index('id="memory-f280-r1"') < fold.index("First lesson.")
    assert re.search(r"<ul><li>First lesson\.</li><li>Second lesson\.</li></ul>", fold)
    assert "data-press" in fold  # its buttons


def test_no_lessons_and_no_suggestions_has_no_fold(planning, db_path, serve):
    review = _drawn(db_path, serve, "f281-bare", changed="- Changed.", what_next="> An idea.")
    assert "Lessons and memory" not in review


def test_a_suggestion_in_any_section_shows_once_in_the_fold(planning, db_path, serve):
    sections = ("changed", "how_to_test", "decisions", "what_next", "later", "lessons", "clogged")
    said = {k: f"- Words.\n> Remember (you): Rule of {k}." for k in sections}
    fold = _lessons_fold(_drawn(db_path, serve, "f282-every", **said))
    page = _thread(serve(), "f282")
    for n, key in enumerate(sections, start=1):
        assert page.count(f'id="memory-f282-r{n}"') == 1, key
        assert f'id="memory-f282-r{n}"' in fold, key
        assert page.count(f"Rule of {key}.</q>") == 1, key
    assert f"{len(sections)} to keep or drop" in _fold_summary(page)


def test_an_idea_quoted_in_the_lessons_shows_in_ideas_only(planning, db_path, serve):
    review = _drawn(db_path, serve, "f283-idea", lessons="- A lesson.\n> Quoted idea words.")
    assert review.count("Quoted idea words.") >= 1
    assert "Quoted idea words." not in _lessons_fold(review)
    assert "Ideas from this review 1" in _text(review)


@pytest.mark.parametrize(
    ("lessons", "gist"),
    [("- A.", "1 lesson"), ("- A.\n- B.\n- C.", "3 lessons")],
)
def test_with_nothing_to_keep_the_fold_counts_the_lessons(planning, db_path, serve, lessons, gist):
    review = _drawn(db_path, serve, "f284-count", lessons=lessons)
    assert _fold_summary(review) == f"Lessons and memory {gist}"


@pytest.mark.parametrize(
    ("result", "gist", "said"),
    [
        ("kept owner.md", "1 lesson", "Kept"),
        ("dropped", "1 lesson", "Dropped"),
        ("no such file", "1 to keep or drop", "no such file"),
    ],
)
def test_an_answered_suggestion_still_shows(planning, db_path, serve, result, gist, said):
    at = NOW.isoformat()

    def answered(conn) -> None:
        value = {"keep": result != "dropped", "verb": "remember", "scope": "you", "text": "A rule."}
        pid = _project_id(conn)
        rid = metrics.add_request(conn, pid, "remember", "f285/r1", json.dumps(value), at)
        metrics.finish_request(conn, rid, at, result)

    _write(db_path, answered)
    review = _drawn(db_path, serve, "f285-said", lessons="- A.\n> Remember (you): A rule.")
    assert _fold_summary(review) == f"Lessons and memory {gist}"
    assert said.lower() in _text(_lessons_fold(review)).lower()


def test_pressing_remember_in_the_fold_stores_it_without_scrolling_sideways(
    page, planning, db_path, serve
):
    long = "a_very_long_name_" * 8
    _drawn(db_path, serve, "f286-press", lessons=f"- `{long}`\n> Remember (you): `{long}`")
    page.set_viewport_size({"width": 390, "height": 800})
    open_page(page, serve(), "/planning/f286")
    page.click("#lessons-memory > summary")
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
    plate = page.locator("#lessons-memory #memory-f286-r1")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.locator(".actions .btn.go[data-press]").click()
    assert "on-its-way" in (plate.get_attribute("class") or "")
    assert plate.locator(".way").inner_text().startswith("On its way")
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT subject, value, done FROM owner_requests WHERE kind = 'remember'"
        ).fetchall()
    finally:
        conn.close()
    assert [(r["subject"], r["done"]) for r in rows] == [("f286/r1", None)]
    assert json.loads(rows[0]["value"])["keep"] is True


# --- F464: code fold on the conversation ---------------------------------------------------


def _code_part(conn, project, repo, key):
    """Call code_part and return the result."""
    return sheet.code_part(conn, project, repo, key)


def test_code_part_returns_none_when_no_milestone(db):
    """code_part returns None when the milestone doesn't exist."""
    result = _code_part(db, PROJECT, None, "f999-gone")
    assert result is None


def test_code_part_returns_none_when_no_counted_ticket(tmp_path):
    """code_part returns None when the milestone has no counted ticket."""
    conn = metrics.open_db(tmp_path / "test.sqlite")
    try:
        project_id = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project_id, "f464-no-code", title="No code")
        metrics.upsert_ticket(
            conn,
            project_id,
            "f464-01-uncounted",
            milestone_id=m,
            state="done",
            commit="a" * 40,
            lines_changed=100,
        )
        result = _code_part(conn, PROJECT, None, "f464-no-code")
        assert result is None
    finally:
        conn.close()


def test_code_part_returns_part_with_added_and_removed_both_zero(tmp_path):
    """Added and removed both 0: the fold without the bar still shows."""
    conn = metrics.open_db(tmp_path / "test.sqlite")
    try:
        project_id = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project_id, "f464-zero", title="Zero")
        metrics.upsert_ticket(
            conn,
            project_id,
            "f464-01-zero",
            milestone_id=m,
            state="done",
            commit="a" * 40,
            code_added=0,
            code_removed=0,
        )
        result = _code_part(conn, PROJECT, None, "f464-zero")
        assert result is not None
        assert result.added == 0
        assert result.removed == 0
        assert len(result.rows) == 1
        assert result.rows[0].added == 0
        assert result.rows[0].removed == 0
        assert result.waiting is False
    finally:
        conn.close()


def test_code_part_returns_part_with_totals_and_rows(db, tmp_path):
    """code_part returns CodePart with correct totals and rows."""
    conn = metrics.open_db(tmp_path / "test.sqlite")
    try:
        project_id = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project_id, "f464-totals", title="Totals")
        metrics.upsert_ticket(
            conn,
            project_id,
            "f464-01-first",
            milestone_id=m,
            state="done",
            title="First ticket",
            commit="a" * 40,
            code_added=100,
            code_removed=20,
        )
        metrics.upsert_ticket(
            conn,
            project_id,
            "f464-02-second",
            milestone_id=m,
            state="done",
            title="Second ticket",
            commit="b" * 40,
            code_added=57,
            code_removed=61,
        )
        result = _code_part(conn, PROJECT, None, "f464-totals")
        assert result is not None
        assert result.added == 157
        assert result.removed == 81
        assert len(result.rows) == 2
        assert result.rows[0].ticket == "f464-01-first"
        assert result.rows[0].sha == "a" * 7
        assert result.rows[0].added == 100
        assert result.rows[0].removed == 20
        assert result.rows[1].ticket == "f464-02-second"
        assert result.rows[1].sha == "b" * 7
        assert result.rows[1].added == 57
        assert result.rows[1].removed == 61
    finally:
        conn.close()


def _github_repo(path: Path) -> tuple[Path, str, str]:
    """A checkout with a GitHub ``origin`` whose main has the first of two commits only. No
    network: the remote's main is the local ref a push would have moved."""
    repo = path / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "Test")
    shas = []
    for message in ("pushed", "not pushed"):
        git(repo, "commit", "-q", "--allow-empty", "-m", message)
        shas.append(git(repo, "rev-parse", "HEAD").strip())
    git(repo, "remote", "add", "origin", "git@github.com:owner/repo.git")
    git(repo, "update-ref", "refs/remotes/origin/main", shas[0])
    return repo, shas[0], shas[1]


def _two_tickets(conn: sqlite3.Connection, key: str, shas: tuple[str, str]) -> None:
    pid = _project_id(conn)
    m = metrics.upsert_milestone(conn, pid, key, title="Code", signoff={"changed": "Changed."})
    for n, sha in enumerate(shas, 1):
        metrics.upsert_ticket(
            conn,
            pid,
            f"{key}-0{n}-part",
            milestone_id=m,
            state="done",
            commit=sha,
            code_added=1000 * n,
            code_removed=5,
        )


def test_code_part_links_the_commits_on_github(tmp_path, planning, db_path):
    repo, pushed, unpushed = _github_repo(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        _two_tickets(conn, "f464-github", (pushed, unpushed))
        result = _code_part(conn, PROJECT, repo, "f464-github")
    finally:
        conn.close()

    assert result is not None
    assert result.rows[0].link == f"https://github.com/owner/repo/commit/{pushed}"
    assert result.rows[1].link is None
    assert result.waiting is True


@pytest.mark.parametrize("remote", [None, "git@example.com:owner/repo.git"])
def test_code_part_off_github_has_no_link_and_waits_for_none(tmp_path, planning, db_path, remote):
    repo, pushed, unpushed = _github_repo(tmp_path)
    git(repo, "remote", "remove", "origin")
    if remote:
        git(repo, "remote", "add", "origin", remote)
    conn = metrics.open_db(db_path)
    try:
        _two_tickets(conn, "f464-elsewhere", (pushed, unpushed))
        result = _code_part(conn, PROJECT, repo, "f464-elsewhere")
    finally:
        conn.close()

    assert result is not None
    assert [r.link for r in result.rows] == [None, None]
    assert result.waiting is False


def test_code_fold_lists_commits_and_links_those_on_github(tmp_path, planning, db_path, serve):
    repo, pushed, unpushed = _github_repo(tmp_path)

    def seed(conn: sqlite3.Connection) -> None:
        metrics.upsert_project(conn, PROJECT, repo=str(repo))
        _two_tickets(conn, "f466", (pushed, unpushed))

    _write(db_path, seed)

    html = _thread(serve(), "f466")

    found = re.search(
        r'<details class="part">\s*<summary class="fold">Code .*?</details>', html, re.S
    )
    assert found, "no closed Code fold"
    fold = unescape(found[0])
    assert "+3,000 −10 · 2 commits" in fold
    assert "net +2,990 lines" in fold
    assert 'class="codebar"' in fold
    assert "added, removed: tests, docs and Markdown left out" in fold
    assert re.search(r'href="/tickets/f466-01-part\?project=[^"]*">f466-01-part</a>', fold)
    link = f"https://github.com/owner/repo/commit/{pushed}"
    assert f'href="{link}" target="_blank" rel="noopener">{pushed[:7]} on GitHub ↗</a>' in fold
    assert f'<span class="sha">{unpushed[:7]}</span>' in fold
    assert "+2,000 −5" in fold
    assert "Each commit links to GitHub once a sign-off has pushed it." in fold


def test_code_part_with_no_origin_shows_no_links(tmp_path, planning):
    """With no GitHub origin, no links and no GitHub note."""
    conn = metrics.open_db(tmp_path / "test.sqlite")
    try:
        project_id = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project_id, "f464-no-origin", title="No origin")
        metrics.upsert_ticket(
            conn,
            project_id,
            "f464-01-no-origin",
            milestone_id=m,
            state="done",
            title="No origin ticket",
            commit="a" * 40,
            code_added=10,
            code_removed=5,
        )
        result = _code_part(conn, PROJECT, None, "f464-no-origin")
        assert result is not None
        assert result.waiting is False
        assert result.rows[0].link is None
    finally:
        conn.close()


def test_code_part_with_no_checkout_shows_no_links(tmp_path, planning):
    """With no checkout, no links and no GitHub note."""
    conn = metrics.open_db(tmp_path / "test.sqlite")
    try:
        project_id = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project_id, "f464-no-checkout", title="No checkout")
        metrics.upsert_ticket(
            conn,
            project_id,
            "f464-01-no-checkout",
            milestone_id=m,
            state="done",
            title="No checkout ticket",
            commit="a" * 40,
            code_added=10,
            code_removed=5,
        )
        result = _code_part(conn, PROJECT, None, "f464-no-checkout")
        assert result is not None
        assert result.waiting is False
        assert result.rows[0].link is None
    finally:
        conn.close()


def test_code_part_another_projects_card_same_key(tmp_path, planning):
    """Another project's card with the same key adds nothing to the numbers."""
    conn = metrics.open_db(tmp_path / "test.sqlite")
    try:
        for project, lines in ((PROJECT, 10), ("other", 999)):
            pid = metrics.upsert_project(conn, project)
            m = metrics.upsert_milestone(conn, pid, "f464-same", title="Same")
            metrics.upsert_ticket(
                conn,
                pid,
                "f464-01-same",
                milestone_id=m,
                state="done",
                commit="a" * 40,
                code_added=lines,
                code_removed=lines,
            )
        result = _code_part(conn, PROJECT, None, "f464-same")
    finally:
        conn.close()

    assert result is not None
    assert (result.added, result.removed, len(result.rows)) == (10, 10, 1)


def test_code_fold_gist_shows_commits_count(planning, db_path, serve):
    """The closed fold reads 'Code +157 −81 · 2 commits'."""
    _write(
        db_path,
        lambda conn: (
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                "f464",
                title="Gist",
                signoff={"changed": "Changed."},
            ),
            metrics.upsert_ticket(
                conn,
                _project_id(conn),
                "f464-01-one",
                milestone_id=_milestone_id(conn, "f464"),
                state="done",
                commit="a" * 40,
                code_added=100,
                code_removed=20,
            ),
            metrics.upsert_ticket(
                conn,
                _project_id(conn),
                "f464-02-two",
                milestone_id=_milestone_id(conn, "f464"),
                state="done",
                commit="b" * 40,
                code_added=57,
                code_removed=61,
            ),
        ),
    )

    html = _thread(serve(), "f464")
    found = re.search(r'<details class="part".*?Code.*?</details>', html, re.S)
    assert found, "no Code fold"
    gist = re.search(r'class="gist">(.*?)</span>', found[0])
    assert gist
    assert "+157 −81" in gist[1]
    assert "2 commits" in gist[1]


def _milestone_id(conn, key):
    """The milestone id for a key."""
    row = conn.execute("SELECT id FROM milestones WHERE key = ?", (key,)).fetchone()
    assert row is not None
    return row["id"]


def test_code_fold_one_commit_shows_singular(planning, db_path, serve):
    """The closed fold reads 'Code +100 −20 · 1 commit' for one."""
    _write(
        db_path,
        lambda conn: (
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                "f465",
                title="One",
                signoff={"changed": "Changed."},
            ),
            metrics.upsert_ticket(
                conn,
                _project_id(conn),
                "f465-01-only",
                milestone_id=_milestone_id(conn, "f465"),
                state="done",
                commit="a" * 40,
                code_added=100,
                code_removed=20,
            ),
        ),
    )

    html = _thread(serve(), "f465")
    found = re.search(r'<details class="part".*?Code.*?</details>', html, re.S)
    assert found, "no Code fold"
    gist = re.search(r'class="gist">(.*?)</span>', found[0])
    assert gist
    assert "1 commit" in gist[1]


def test_code_fold_no_github_note_when_no_links(planning, db_path, serve):
    """No GitHub note when no commits have links."""
    _write(
        db_path,
        lambda conn: (
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                "f467",
                title="No note",
                signoff={"changed": "Changed."},
            ),
            metrics.upsert_ticket(
                conn,
                _project_id(conn),
                "f467-01-only",
                milestone_id=_milestone_id(conn, "f467"),
                state="done",
                commit="a" * 40,
                code_added=10,
                code_removed=5,
            ),
        ),
    )

    html = _thread(serve(), "f467")
    assert "Each commit links to GitHub once a sign-off has pushed it." not in html


def test_code_fold_no_fold_when_no_counted_ticket(planning, db_path, serve):
    """With no counted ticket: no fold."""
    _write(
        db_path,
        lambda conn: (
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                "f468",
                title="No fold",
                signoff={"changed": "Changed."},
            ),
            metrics.upsert_ticket(
                conn,
                _project_id(conn),
                "f468-01-uncounted",
                milestone_id=_milestone_id(conn, "f468"),
                state="done",
                commit="a" * 40,
                lines_changed=100,
            ),
        ),
    )

    html = _thread(serve(), "f468")
    assert "Code" not in html


def test_code_fold_on_phone_no_scroll(planning, db_path, serve, page):
    """On a phone (390 px) a long ticket name wraps and nothing scrolls sideways."""
    long = "f469-01-" + "averylongticketname" * 8
    _write(
        db_path,
        lambda conn: (
            metrics.upsert_milestone(
                conn,
                _project_id(conn),
                "f469",
                title="Phone",
                signoff={"changed": "Changed."},
            ),
            metrics.upsert_ticket(
                conn,
                _project_id(conn),
                long,
                milestone_id=_milestone_id(conn, "f469"),
                state="done",
                commit="a" * 40,
                code_added=10,
                code_removed=5,
            ),
        ),
    )

    open_page(page, serve(), "/planning/f469")
    page.set_viewport_size({"width": 390, "height": 800})
    page.click("#review summary:has-text('Code')")
    assert page.evaluate("document.documentElement.scrollWidth") <= 390
