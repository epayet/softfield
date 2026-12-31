"""A thread's proposals (f6-07, f31-02, f210, f321): the strip of steps, where each proposal
stands, the card head's build plates, and the open thread's redraw. The helpers the page's tests
also use stay in ``test_thread``."""

import json
import re
import sqlite3
from datetime import timedelta

import pytest

from factory_dashboard.queries import local
from runner import metrics
from tests.factory_dashboard.conftest import NOW, POLL, _at, open_page, poll
from tests.factory_dashboard.test_planning import (
    _REVIEW_ADR,
    _REVIEW_MERGE,
    _REVIEW_PLAN,
    CAUGHT_UP,
    LOOK,
    _finished,
    _lead_says,
    _page,
    _refused_items,
    _review,
    _review_page,
    _scroll,
    _scroll_on,
    _seven_points,
    _text,
    _thread,
    _write,
)
from tests.factory_dashboard.test_thread import _card_section, _dashed_links
from tests.layout import PHONE, layout_problems
from tests.runner.conftest import git

# The thread reads its page again with a plain fetch (thread.html): count them, called or not
_COUNT_READS = """() => {
    window.reads = 0;
    const read = window.fetch;
    window.fetch = (...args) => { window.reads += 1; return read(...args); };
}"""


def test_the_strip_shows_each_proposal_open_or_answered(planning, db_path, serve):
    """The latest listing's proposals, each linking to its review page; one the owner approved
    since is answered (D6) and drawn as waiting."""
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "approve_plan", "f6", None, _at(timedelta(minutes=30))
        ),
    )
    html = _thread(serve(), "f6")
    steps = [(link, words.split(" · ")[0], mark) for link, words, mark in _steps(html)]
    assert steps == [
        ("/planning/f6", "Conversation", "current"),
        ("/planning/f6/proposals/adr-20", "ADR open", ""),
        ("/planning/f6/proposals/plan", "Plan on its way", "waits"),
    ]


# --- one strip of steps (F210 D3, D8) ------------------------------------------------------------

_PLAN_2 = {**_REVIEW_PLAN, "key_points": [*_REVIEW_PLAN["key_points"]] * 2}
_STRIP_MOCKUP = {**_REVIEW_PLAN, "id": "mock", "kind": "mockup", "title": "The strip, drawn"}
_STRIP_ADR = {**_REVIEW_ADR, "id": "adr-9"}
_STRIP_MERGE = {**_REVIEW_MERGE, "id": "merge-f3"}


def _steps(html: str) -> list[tuple[str, str, str]]:
    """The strip's steps: (link, words, "current" or "waits" or "")."""
    nav = html.split('<nav id="card-steps"', 1)[1].split("</nav>", 1)[0]
    return [
        (
            link,
            _text(body),
            "current" if 'aria-current="page"' in attrs else "waits" if "waits" in attrs else "",
        )
        for link, attrs, body in re.findall(r'<a href="([^"?]+)[^"]*"([^>]*)>(.*?)</a>', nav, re.S)
    ]


def test_the_strip_reads_conversation_mock_up_plan_under_the_reply(planning, db_path, serve):
    """A reply listing a plan then a mock-up: in the card's header, under its title, a strip
    reads Conversation (current), Mock-up, Plan, each with its state and key points and
    linking to its page; nothing of the strip is left inside #conversation; the note stays
    under the strip."""
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    html = _thread(serve(), "f85")
    assert _steps(html) == [
        ("/planning/f85", "Conversation", "current"),
        ("/planning/f85/proposals/mock", "Mock-up open · 1 key point", ""),
        ("/planning/f85/proposals/plan", "Plan open · 2 key points", ""),
    ]
    header = html.split('<header id="card"', 1)[1].split("</header>", 1)[0]
    assert header.index("<h2>") < header.index('id="card-steps"') < header.index('id="steps-note"')
    assert 'id="card-steps"' not in html.split('<div id="conversation">', 1)[1]
    assert 'id="proposals"' not in html
    note = html.split('id="steps-note"', 1)[1].split("</p>", 1)[0]
    assert "Nothing becomes a ticket until you approve it." in note


def test_the_strip_reads_adr_mock_up_plan_merge_whatever_the_listing(planning, db_path, serve):
    """D8: a reply listing a plan, a merge, a mock-up and an ADR reads Conversation, ADR,
    Mock-up, Plan, Merge."""
    listed = (_REVIEW_PLAN, _STRIP_MERGE, _STRIP_MOCKUP, _STRIP_ADR)
    _write(db_path, lambda conn: _review(conn, planning, "f85", *listed))
    assert [words.split()[0] for _, words, _ in _steps(_thread(serve(), "f85"))] == [
        "Conversation",
        "ADR",
        "Mock-up",
        "Plan",
        "Merge",
    ]


def test_a_thread_with_no_proposals_has_no_strip(planning, db_path, serve):
    _lead_says(db_path, planning, "f85", "No proposal yet.")
    html = _thread(serve(), "f85")
    assert "No proposal yet." in _text(html)
    assert 'id="card-steps"' not in html and 'id="steps-note"' not in html


def test_on_a_phone_the_strip_comes_before_the_reply_box(page, planning, db_path, serve):
    """At 390 px the strip's top is above the lead's latest reply, each step at least
    44 px tall, nothing overflows."""
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/f85")
    strip = page.locator("#card-steps").bounding_box()
    page.evaluate("() => document.querySelector('.dock').style.position = 'static'")
    lead = page.locator(".message.lead-message").bounding_box()
    assert strip and lead and strip["y"] + strip["height"] <= lead["y"]
    steps = page.locator("#card-steps a").all()
    assert len(steps) == 3
    for step in steps:
        box = step.bounding_box()
        assert box and box["height"] >= 44 and box["x"] + box["width"] <= PHONE["width"]
    assert page.evaluate("() => document.documentElement.scrollWidth") <= PHONE["width"]
    assert layout_problems(page) == []


def test_the_owners_message_dashes_the_open_steps_without_a_reload(page, planning, db_path, serve):
    """F100 in the strip: the owner sends a message, and the open proposals' steps say "being
    revised", dashed in hazard, on the same load."""
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    open_page(page, serve(), "/planning/f85")
    page.evaluate("() => { window.loadedOnce = true; }")
    assert page.locator("#card-steps a.waits").count() == 0
    page.fill('#reply textarea[name="text"]', "Why two?")
    page.click('#reply button[type="submit"]')
    page.locator("#card-steps a.waits").nth(1).wait_for()
    waits = page.locator("#card-steps a.waits").all()
    assert [w.inner_text().split("\n", 1)[1] for w in waits] == [
        "being revised · 1 key point",
        "being revised · 2 key points",
    ]
    hazard = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--hazard)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    for step in waits:
        border = step.evaluate(
            "e => [getComputedStyle(e).borderTopStyle, getComputedStyle(e).borderTopColor]"
        )
        assert border == ["dashed", hazard]
    assert page.evaluate("() => window.loadedOnce") is True


def test_a_first_proposal_brings_the_strip_into_the_header_through_the_poll(
    page, planning, db_path, serve
):
    """F248 D2: a thread with no proposal is open; the lead's reply listing a plan and a
    mock-up arrives through the 5 s poll, and the strip and its note show in the card's
    header, under the title, without a reload."""
    page.clock.install()
    open_page(page, serve(), "/planning/f85")
    page.evaluate("() => { window.loadedOnce = true; }")
    assert page.locator("#card-steps").count() == 0
    _write(db_path, lambda conn: _review(conn, planning, "f85", _PLAN_2, _STRIP_MOCKUP))
    page.clock.run_for(POLL)  # the thread's own 5 s read (a fetch, not htmx)
    page.locator("header#card #card-steps").wait_for()
    assert page.locator("#card-steps a").count() == 3
    assert page.locator("#conversation #card-steps").count() == 0
    order = page.evaluate(
        "() => Array.from(document.querySelectorAll('#card > h2, #card-steps, #steps-note'),"
        " e => e.id || e.tagName)"
    )
    assert order == ["H2", "card-steps", "steps-note"]
    assert page.evaluate("() => window.loadedOnce") is True


# --- a proposal says where it stands (F31 D3, f31-02) ----------------------------------------


def test_pressing_approve_shows_it_on_its_way_at_once_and_after_a_reload(
    page, planning, db_path, serve
):
    """The owner (F47): after Approve plan and a refresh, the button was back and could be
    pressed again. Now the dock turns into the dashed "on its way" box at once, and a reload
    shows the same box with no button and no Comment…."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    client = serve()
    open_page(page, client, "/planning/f9/proposals/merge-f9")
    assert page.locator("#approve-merge").is_visible()
    assert page.locator("#reject summary").is_visible()
    page.click("#approve-merge")
    page.wait_for_selector("#review-status >> text=Asked")
    assert page.locator("#actions.on-its-way .way-title").is_visible()
    assert not page.locator("#approve-merge").is_visible()
    page.reload()
    assert page.locator("#actions.on-its-way .way-title").is_visible()
    assert "Asked" in page.locator("#review-status").inner_text()
    assert page.locator("#approve-merge").count() == 0
    assert page.locator(".change-btn").count() == 0


@pytest.mark.parametrize(
    ("result", "words", "buttons"),
    [
        (
            "approved: merged F9 into F7",
            ["Approved", "The runner said: approved: merged F9 into F7"],
            False,
        ),
        ("rejected merge-f9", ["Rejected", "The runner said: rejected merge-f9"], False),
        (
            "F9 has no card in .softfield/cards/: not merged",
            ["The runner said: F9 has no card"],
            True,
        ),
    ],
)
def test_a_settled_proposal_shows_its_word_and_the_runners_result(
    planning, db_path, serve, result, words, buttons
):
    """Approved or rejected: the word and the result, no button. A refused approval: its
    reason, and the buttons again."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    kind = "reject" if result.startswith("rejected") else "approve_plan"
    subject = "f9/merge-f9" if kind == "reject" else "f9"
    _finished(db_path, planning, kind, subject, None, result)
    dock = _text(
        _review_page(serve(), "/planning/f9/proposals/merge-f9")
        .split('id="actions"', 1)[1]
        .split("</section>", 1)[0]
    )
    for word in words:
        assert word in dock
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert ('id="approve-merge"' in html) is buttons
    found = re.search(r'class="[^"]*change-btn[^"]*"', html) is not None
    assert found is buttons


def test_a_sent_back_proposal_says_so_with_no_buttons(planning, db_path, serve):
    """f31-02's Done when: sent back shows its word, with no button, no Reject and no
    Comment…, on its page and on the thread's card."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    said = json.dumps({"text": "", "comments": {"1": "Keep both."}})
    _finished(db_path, planning, "send_back", "f9/merge-f9", said, "queued for the lead")
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    dock = _text(html.split('id="actions"', 1)[1].split("</section>", 1)[0])
    assert "Sent back" in dock
    for gone in ('id="approve-merge"', 'id="send-back"', 'id="reject"', 'class="change-btn"'):
        assert gone not in html
    thread = _thread(serve(), "f9")
    assert re.findall(r'<span class="state">([^<]*)</span>', thread) == ["sent back"]


def test_a_proposal_from_an_older_reply_is_replaced(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    newer = {**_REVIEW_MERGE, "id": "merge-f9-again"}
    _write(db_path, lambda conn: _review(conn, planning, "f9", newer))
    html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert "Replaced by a newer reply" in _text(html)
    assert 'id="approve-merge"' not in html


def test_a_lead_message_with_empty_proposals_keeps_earlier_on_thread_and_review(
    planning, db_path, serve
):
    """A lead message whose proposals are ``'[]'`` leaves the thread's earlier proposals
    open, with their buttons on the thread and on each proposal's review page."""
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    # A later lead reply with no proposals (stored as '[]')
    conn = metrics.open_db(db_path)
    f9 = metrics.planner_thread(conn, planning, "f9", _at(timedelta(hours=5)))["id"]
    conn.close()
    _write(
        db_path,
        lambda conn: metrics.add_planner_message(
            conn, f9, "lead", _at(timedelta(minutes=15)), "No replan.", proposals=[]
        ),
    )
    # The thread should still show the earlier proposal with its approve button
    thread_html = _thread(serve(), "f9")
    # The link to the proposal's review page is on the thread, its step named by its title
    # (F210 D3: the strip names the kind, the title is the link's)
    assert 'href="/planning/f9/proposals/merge-f9?' in thread_html
    assert 'title="Parallel, said twice"' in thread_html
    # The proposal card shows it is still open
    assert '<span class="state">open</span>' in thread_html
    # The review page should show the proposal as open, not "replaced"
    review_html = _review_page(serve(), "/planning/f9/proposals/merge-f9")
    assert "Replaced by a newer reply" not in _text(review_html)
    assert 'id="approve-merge"' in review_html


def test_the_threads_cards_say_the_same_word(planning, db_path, serve):
    _write(db_path, lambda conn: _review(conn, planning, "f9", _REVIEW_MERGE))
    _finished(db_path, planning, "reject", "f9/merge-f9", None, "rejected merge-f9")
    html = _thread(serve(), "f9")
    assert re.findall(r'<span class="state">([^<]*)</span>', html) == ["rejected"]


def test_a_plans_ticket_rows_say_who_builds_them_and_colour_the_word(
    planning, db_path, serve, checkout
):
    """F31 D8: each ticket's builder (lead, or developer when its frontmatter names none) and
    difficulty beside its word, the word in its colour; another file shows neither."""
    git(checkout, "checkout", "-q", "-b", "plan/f7")
    for rel, text in (
        (
            ".softfield/tasks/later/f7-01-a.md",
            "---\nid: f7-01-a\nagent: lead\ndifficulty: 6\n---\nx\n",
        ),
        (".softfield/tasks/later/f7-02-b.md", "---\nid: f7-02-b\ndifficulty: 2\n---\nx\n"),
        (".softfield/cards/f7-x.md", "# Milestone F7: x\n"),
    ):
        (checkout / rel).parent.mkdir(parents=True, exist_ok=True)
        (checkout / rel).write_text(text)
    git(checkout, "add", "-A")
    git(checkout, "commit", "-q", "-m", "plan")
    git(checkout, "checkout", "-q", "main")
    _write(db_path, lambda conn: _review(conn, planning, "f7", _REVIEW_PLAN))
    html = _review_page(serve(), "/planning/f7/proposals/plan")
    section = html.split('id="plan-changes"', 1)[1].split("</section>", 1)[0]
    rows = re.findall(r'<li class="plan-change"[^>]*>(.*?)</li>', section, re.S)
    found = {
        re.search(r'<code class="path"[^>]*>([^<]*)</code>', r)[1]: (  # type: ignore[index]
            re.search(r'class="word"[^>]*style="[^"]*--c:\s*var\((--[\w-]+)\)', r)[1],  # type: ignore[index]
            _text(m[1]) if (m := re.search(r'<span class="who"[^>]*>(.*?)</span>', r)) else "",
        )
        for r in rows
    }
    assert found == {
        ".softfield/cards/f7-x.md": ("--good", ""),
        ".softfield/tasks/later/f7-01-a.md": ("--good", "lead · difficulty 6"),
        ".softfield/tasks/later/f7-02-b.md": ("--good", "developer · difficulty 2"),
    }


def test_the_leads_answer_appears_on_an_open_thread(page, planning, db_path, serve):
    """With F6's thread open, the lead's new answer shows in the conversation within a poll,
    and its points come back as a deck (deck.js binds the drawn-again conversation)."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    _lead_says(db_path, planning, "f6", "A second answer.")
    page.clock.run_for(POLL)
    page.locator("#conversation >> text=A second answer.").wait_for()
    assert page.locator("#conversation").count() == 1
    assert page.locator(".deck").count() == page.locator(".deck[data-up]").count() > 0


def test_a_reply_that_lands_while_a_thread_scrolls_shows_once_it_stops(
    page, planning, db_path, serve
):
    """F375: a reply finished while its thread was read by scrolling, and only a reload showed
    it. It shows as soon as the scrolling stops."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    reply = page.locator("#conversation >> text=A second answer.")
    _scroll(page)
    _lead_says(db_path, planning, "f6", "A second answer.")
    _scroll_on(page, 4)
    assert reply.count() == 0  # held while the thread moves under a finger
    page.clock.run_for(CAUGHT_UP - 2_000)
    reply.wait_for(timeout=3_000)


def test_a_thread_asks_on_resume_and_not_while_the_owner_types(page, planning, db_path, serve):
    """live-resume reads the thread at once, without waiting for the 5 s read; with words in
    the reply box it reads nothing."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    page.evaluate(_COUNT_READS)
    resume = "() => document.dispatchEvent(new Event('live-resume'))"
    _lead_says(db_path, planning, "f6", "A second answer.")
    page.evaluate(resume)  # the page's clock hasn't moved: no 5 s read has run
    page.locator("#conversation >> text=A second answer.").wait_for(timeout=3_000)
    box = '#reply textarea[name="text"]'
    page.fill(box, "Half a thought")
    reads = page.evaluate("() => window.reads")
    page.evaluate(resume)
    assert page.evaluate("() => window.reads") == reads
    assert page.input_value(box) == "Half a thought"


def test_an_open_thread_waits_while_the_owner_types(page, planning, db_path, serve):
    """Text in the reply box holds the conversation as it is (the text stays); emptied and
    left, the lead's answer arrives."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    page.clock.install()
    open_page(page, serve(), "/planning/f6")
    page.fill('#reply textarea[name="text"]', "Half a thought")
    _lead_says(db_path, planning, "f6", "A second answer.")
    page.evaluate(_COUNT_READS)
    # the fill scrolled the box into view, which holds the reads 2 s by itself (liveIdle):
    # past that hold, only the typed text keeps the thread's own read from starting
    page.clock.run_for(2 * POLL)
    poll(page)  # the top bar's poll runs; the thread's own read holds: it never starts
    assert page.evaluate("() => window.reads") == 0
    assert page.locator("#conversation >> text=A second answer.").count() == 0
    assert page.input_value('#reply textarea[name="text"]') == "Half a thought"
    page.fill('#reply textarea[name="text"]', "")
    page.evaluate("() => document.activeElement.blur()")
    page.evaluate("() => window.getSelection().removeAllRanges()")
    # the fill scrolled again: the next read after its hold brings the answer
    page.clock.run_for(2 * POLL)
    page.locator("#conversation >> text=A second answer.").wait_for()


def test_a_comment_folded_away_still_holds_the_refresh(page, planning, db_path, serve):
    """A comment typed on a point, its box then closed, is still sent with the message: the
    page doesn't count as idle while it waits, though the box is hidden."""
    _write(db_path, lambda conn: _seven_points(conn, planning))
    open_page(page, serve(), "/planning/f6")
    page.click('li[data-point="2"] summary')
    page.fill('li[data-point="2"] textarea', "Inside, but say how it stops.")
    page.click('li[data-point="2"] summary')
    page.evaluate("() => document.activeElement.blur()")
    assert not page.locator('li[data-point="2"] textarea').is_visible()
    assert page.evaluate("() => window.liveIdle()") is False


def test_the_runners_look_shows_as_the_runners_and_waits_for_the_lead(planning, db_path, serve):
    """The runner's message on F9's thread, its planner row open: drawn as the runner's, not
    as the owner's words; nowhere under "Didn't go through" or "Your answers wanted"; the
    thread waits for the lead."""

    def look(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "f9", _at(timedelta(minutes=5)))["id"]
        said = metrics.add_planner_message(conn, thread, "runner", _at(timedelta(minutes=5)), LOOK)
        metrics.queue_job(
            conn, planning, "planner", f"f9#m{said}", "a blocked ticket", _at(timedelta(minutes=5))
        )

    _write(db_path, look)
    client = serve()
    page = _thread(client, "f9")
    [drawn] = re.findall(r'<article class="message[^"]*"[^>]*>(.*?)</article>', page, re.S)
    assert _text(drawn).startswith("The runner · ") and LOOK in _text(drawn)
    assert "You ·" not in _text(drawn) and "Edit" not in _text(drawn)
    assert 'id="waiting"' in page  # the lead's reply is next
    html = _page(client)
    assert not _refused_items(html)
    assert _dashed_links(html) == ["/planning/f9"]  # one dashed box, nothing asks for the owner
    assert 'id="desk-coming"' not in html.replace('id="live-desk-coming"', "")


# --- F321: thread card head plates for build plants ---------------------------------------


_BUILT = "Approved on its own: you planted it to build"
_HELD = "The lead answered your message on F6: your answers are wanted. · held for you: "


def _runner_says(conn, project_id: int, text: str) -> None:
    thread = metrics.planner_thread(conn, project_id, "f6", NOW.isoformat())
    metrics.add_planner_message(conn, thread["id"], "runner", NOW.isoformat(), text)


def _owner_item(conn, project_id: int, text: str) -> int:
    return metrics.upsert_owner_item(
        conn, project_id, "planning", "f6", text=text, created=NOW.isoformat()
    )


def test_approved_on_its_own_shows_built_plate(db_path, planning, serve):
    """A thread whose last runner line is "Approved on its own…" shows the "Planted to build"
    plate with its time, in place of "Nothing becomes a ticket until you approve it"."""

    def write(conn):
        _seven_points(conn, planning)
        _runner_says(conn, planning, _BUILT)
        card = metrics.upsert_milestone(conn, planning, "f6", title="Card f6")
        for ticket in ("f6-01-one", "f6-02-two"):
            metrics.upsert_ticket(conn, planning, ticket, milestone_id=card, state="ready")

    _write(db_path, write)
    card = _card_section(_thread(serve(), "f6"))
    assert 'class="built"' in card
    assert "Planted to build" in _text(card)
    assert re.search(r"Approved on its own on \d\d \w{3} at \d\d:\d\d: 2 tickets", _text(card))
    assert "Nothing becomes a ticket" not in card


def test_a_later_runner_line_takes_the_built_plate_away(db_path, planning, serve):
    def write(conn):
        _seven_points(conn, planning)
        _runner_says(conn, planning, _BUILT)
        _runner_says(conn, planning, "Something else happened")

    _write(db_path, write)
    card = _card_section(_thread(serve(), "f6"))
    assert 'class="built"' not in card
    assert "Nothing becomes a ticket" in card


def test_held_for_you_shows_hold_plate_until_the_item_is_resolved(db_path, planning, serve):
    """A thread with an open item ending "held for you: …" shows the "held for you" plate
    with that reason."""
    items: list[int] = []

    def write(conn):
        _seven_points(conn, planning)
        items.append(_owner_item(conn, planning, _HELD + "the plan drafts ADR 57"))

    _write(db_path, write)
    client = serve()
    card = _card_section(_thread(client, "f6"))
    assert 'class="hold"' in card
    assert "Planted to build · held for you the plan drafts ADR 57" in " ".join(_text(card).split())
    assert "Nothing becomes a ticket" not in card

    _write(db_path, lambda conn: metrics.resolve_owner_item(conn, items[0], NOW.isoformat()))
    card = _card_section(_thread(client, "f6"))
    assert 'class="hold"' not in card
    assert "Nothing becomes a ticket" in card


def test_a_refused_build_approval_shows_the_hold_plate_with_why(db_path, planning, serve):
    """F321 Done when 3: a refused approval's desk item, as `approvals._built` writes it, also
    says why on the thread."""
    refused = "not approved: f6-01-a: referenced path does not exist: conftest.py"
    said = "The lead planned F6 · held for you: approving it on its own didn't go through: "
    said += refused

    def write(conn):
        _seven_points(conn, planning)
        _owner_item(conn, planning, said)

    _write(db_path, write)
    card = " ".join(_text(_card_section(_thread(serve(), "f6"))).split())
    assert f"held for you approving it on its own didn't go through: {refused}" in card


def test_a_built_thread_shows_the_card_built_tag_in_the_stamp(planning, db_path, serve):
    """F368 D4: a thread whose card is in built_cards has the card-built tag inside its
    stamp line; other threads have none."""
    from runner.approvals import BUILT
    from runner.planner import RUNNER

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], RUNNER, NOW.isoformat(), BUILT)

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text
    stamp_match = re.search(r'<span class="stamp">(.*?)</span>', page, re.S)
    assert stamp_match, "no stamp found"
    stamp_text = stamp_match.group(1)
    assert 'class="card-built"' in stamp_text, "built thread should have card-built class in stamp"
    assert "planted to build" in stamp_text, (
        "built thread should have planted to build text in stamp"
    )


def test_a_non_built_thread_has_no_card_built_tag_in_stamp(planning, serve):
    """F368 D4: a non-built thread has no card-built tag in its stamp."""
    client = serve()
    page = client.get("/planning/f6").text
    card_header = re.search(r'<header id="card"[^>]*>(.*?)</header>', page, re.S)
    assert card_header, "no card header"
    assert 'class="card-built"' not in card_header.group(1), (
        "non-built thread should not have card-built class"
    )


def test_a_built_thread_shows_the_card_built_tag_when_card_meta_is_absent(planning, db_path, serve):
    """F368 D4: when card_meta is empty but the card is built, the stamp still
    shows the card-built tag."""
    from runner.approvals import BUILT
    from runner.planner import RUNNER

    def write(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], RUNNER, NOW.isoformat(), BUILT)

    _write(db_path, write)
    client = serve()
    page = client.get("/planning/f6").text
    stamp_match = re.search(r'<span class="stamp">(.*?)</span>', page, re.S)
    assert stamp_match, "no stamp found"
    stamp_text = stamp_match.group(1)
    assert 'class="card-built"' in stamp_text, (
        "built thread with no card_meta should have card-built class in stamp"
    )
    assert "planted to build" in stamp_text, (
        "built thread with no card_meta should have planted to build text in stamp"
    )


_WORKING_IN = (
    "You approved this with changes: the lead is working them in, then its tickets are queued."
)


def _sent_back(db_path, project_id: int, approve: bool, result: str | None) -> None:
    """f6's plan, sent back 20 min ago with a note."""
    _write(db_path, lambda conn: _review(conn, project_id, "f6", _REVIEW_PLAN))
    said = json.dumps({"text": "Look at the limits.", "comments": {}, "approve": approve})
    _finished(db_path, project_id, "send_back", "f6/plan", said, result)


@pytest.mark.parametrize("result", [None, "queued for the lead"])
def test_a_plan_approved_with_a_note_says_so_on_its_thread_until_the_lead_replies(
    planning, db_path, serve, result
):
    _sent_back(db_path, planning, True, result)
    client = serve()
    card = _text(_card_section(_thread(client, "f6")))
    assert _WORKING_IN in card
    assert "approved with a note" in card and "sent back" not in card

    def reply(conn):
        thread = metrics.planner_thread(conn, planning, "f6", NOW.isoformat())
        metrics.add_planner_message(conn, thread["id"], "lead", NOW.isoformat(), "One question.")

    _write(db_path, reply)
    card = _text(_card_section(_thread(client, "f6")))
    assert _WORKING_IN not in card and "sent back" not in card


def test_a_plain_send_back_shows_as_sent_back_on_its_thread(planning, db_path, serve):
    _sent_back(db_path, planning, False, "queued for the lead")
    card = _text(_card_section(_thread(serve(), "f6")))
    assert "sent back" in card and "Nothing becomes a ticket" in card
    assert "approved" not in card


def test_a_plan_approved_with_a_note_shows_when_and_what_is_queued(db_path, planning, serve):
    def write(conn):
        _seven_points(conn, planning)
        _runner_says(conn, planning, "Approved with your note")
        card = metrics.upsert_milestone(conn, planning, "f6", title="Card f6")
        for ticket in ("f6-01-one", "f6-02-two"):
            metrics.upsert_ticket(conn, planning, ticket, milestone_id=card, state="ready")

    _write(db_path, write)
    card = " ".join(_text(_card_section(_thread(serve(), "f6"))).split())
    assert re.search(r"Approved with your note ?On \d\d \w{3} at \d\d:\d\d: 2 tickets", card)
    assert "Planted to build" not in card


def test_a_held_plan_approved_with_a_note_says_why(db_path, planning, serve):
    held = "The lead worked your note into F6 · held for you: the plan drafts ADR 57"

    def write(conn):
        _seven_points(conn, planning)
        _owner_item(conn, planning, held)

    _write(db_path, write)
    card = " ".join(_text(_card_section(_thread(serve(), "f6"))).split())
    assert "Approved with your note · held for you the plan drafts ADR 57" in card
    assert "Planted to build" not in card


# --- F448: a press the runner refused says so above the buttons --------------------------------

_REFUSED = "f6-01-a: referenced path does not exist"


def _refuse_last(planning: int, result: str):
    """A writer that finishes the project's latest request (the one a press just made) with
    ``result``, a minute after NOW."""

    def write(conn: sqlite3.Connection) -> None:
        last = metrics.last_request(conn, planning)
        assert last is not None
        metrics.finish_request(conn, last["id"], _at(timedelta(minutes=1)), result)

    return write


def test_a_refused_press_shows_its_plate_above_the_buttons(planning, db_path, serve):
    """F448 D1: the open proposal whose latest press the runner refused shows the plate above
    its buttons: the button's name, the runner's reason whole, when it was pressed, and "Nothing
    changed. Press again." The buttons are there to press again."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    _finished(db_path, planning, "approve_plan", "f6", None, _REFUSED)
    dock = _text(
        _review_page(serve(), "/planning/f6/proposals/plan")
        .split('id="actions"', 1)[1]
        .split("</section>", 1)[0]
    )
    assert "Approve plan didn't go through" in dock
    assert f"The runner said: {_REFUSED}" in dock
    assert "Nothing changed. Press again." in dock
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    plate = html.index('class="press-refused"')
    buttons = html.index('class="action-buttons"')
    assert plate < buttons  # the plate sits above the buttons
    assert 'id="approve-plan"' in html  # the buttons are there to press again


def test_a_refused_press_does_not_repeat_in_the_grey_line_while_open(planning, db_path, serve):
    """F448 D1: the grey line (``#review-status``) no longer repeats the reason while the
    proposal is open; the plate says it. Approved or rejected, the grey line keeps "The runner
    said: …"."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    _finished(db_path, planning, "approve_plan", "f6", None, _REFUSED)
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    status = html.split('id="review-status"', 1)[1].split("</span>", 1)[0]
    assert "The runner said" not in status
    assert 'class="press-refused"' in html


@pytest.mark.parametrize(
    ("kind", "subject", "result"),
    [("approve_plan", "f6", "approved plan/f6"), ("reject", "f6/plan", "rejected")],
)
def test_a_settled_proposal_keeps_the_runners_word_and_has_no_plate(
    planning, db_path, serve, kind, subject, result
):
    """F448 D1: approved or rejected, the grey line keeps "The runner said: …"."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    _finished(db_path, planning, kind, subject, None, result)
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    status = html.split('id="review-status"', 1)[1].split("</span>", 1)[0]
    assert f"The runner said: {result}" in status
    assert 'class="press-refused"' not in html


def test_a_refused_press_plate_leaves_while_the_proposal_is_being_revised(planning, db_path, serve):
    """F448 D3: while the owner's message waits for the lead, "Being revised" shows and the
    plate does not."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    _finished(db_path, planning, "approve_plan", "f6", None, _REFUSED)
    value = '{"text": "Why?"}'
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "plan_message", "f6", value, _at(timedelta(minutes=5))
        ),
    )
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    assert "Being revised" in html
    assert 'class="press-refused"' not in html


def test_a_refused_press_then_a_later_press_on_its_way_hides_the_plate(planning, db_path, serve):
    """F448 D2: when a later press is on its way, the plate is not shown."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    _finished(db_path, planning, "approve_plan", "f6", None, _REFUSED)
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn, planning, "approve_plan", "f6", None, _at(timedelta(minutes=5))
        ),
    )
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    assert 'class="press-refused"' not in html


def test_a_press_the_runner_refuses_shows_its_plate_without_a_reload(
    page, planning, db_path, serve
):
    """F448 D1: on the open page, a press the runner then refuses shows the plate, once, and the
    buttons again, with the time of the press and not of the answer; a comment typed meanwhile
    stays. Pressed again, the plate leaves until the runner answers."""
    pressed = _at(timedelta(minutes=25))

    def age(conn: sqlite3.Connection) -> None:
        conn.execute("UPDATE owner_requests SET created = ?", (pressed,))

    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.clock.install()
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#approve-plan")
    page.wait_for_selector("#review-status >> text=Asked")
    _write(db_path, age)
    _write(db_path, _refuse_last(planning, _REFUSED))
    with page.expect_navigation():
        page.clock.run_for(POLL)
    plate = page.locator(".press-refused")
    assert plate.count() == 1
    words = plate.evaluate(r"el => el.textContent.replace(/\s+/g, ' ')")
    assert "Approve plan didn't go through" in words
    assert f"The runner said: {_REFUSED}" in words
    assert f"You pressed it on {local(pressed):%d %b at %H:%M}." in words
    assert _REFUSED not in page.locator("#review-status").evaluate("el => el.textContent")
    assert page.locator("#approve-plan").is_visible()
    page.click("#approve-plan")
    page.wait_for_selector("#review-status >> text=Asked")
    assert not plate.is_visible()
    page.evaluate(
        """() => { const box = document.querySelector("textarea.comment"); box.value = "Why two?";
        box.dispatchEvent(new Event("input", { bubbles: true })); }"""
    )
    _write(db_path, _refuse_last(planning, "a second reason"))
    with page.expect_navigation():
        page.clock.run_for(POLL)
    assert plate.count() == 1
    assert "a second reason" in plate.evaluate("el => el.textContent")
    assert page.locator("textarea.comment").first.input_value() == "Why two?"


def test_a_press_the_runner_approves_shows_approved_without_a_reload(
    page, planning, db_path, serve
):
    """F448 D1: on the open page, a press the runner then approves shows "Approved" and the
    buttons go, without the owner reloading."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.clock.install()
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#approve-plan")
    page.wait_for_selector("#review-status >> text=Asked")
    _write(db_path, _refuse_last(planning, "approved plan/f6"))
    with page.expect_navigation():
        page.clock.run_for(POLL)
    assert page.locator("#settled").text_content() == "Approved"
    assert not page.locator("#approve-plan").is_visible()


def test_a_press_answered_after_a_reload_shows_its_plate(page, planning, db_path, serve):
    """F448 D1: a page opened while the press is on its way shows the answer too, the plate and
    the buttons, without the owner reloading."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.clock.install()
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.click("#approve-plan")
    page.wait_for_selector("#review-status >> text=Asked")
    page.reload()
    page.wait_for_selector("#review-status >> text=Asked")
    _write(db_path, _refuse_last(planning, _REFUSED))
    with page.expect_navigation():
        page.clock.run_for(POLL)
    assert _REFUSED in page.locator(".press-refused").evaluate("el => el.textContent")
    assert page.locator("#approve-plan").is_visible()


def test_a_refused_set_aside_keeps_its_reason_on_the_page(page, planning, db_path, serve):
    """F448: Set aside is no press on the proposal, so no plate would say its refusal: the
    page stays as it is, with the runner's reason."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.clock.install()
    open_page(page, serve(), "/planning/f6/proposals/plan")
    page.evaluate("() => { window.loadedOnce = true; }")
    page.click("#set-aside-button")
    page.wait_for_selector("#review-status >> text=Asked")
    _write(db_path, _refuse_last(planning, "f6 has a ticket running"))
    poll(page)
    page.wait_for_selector("#review-status >> text=f6 has a ticket running")
    assert page.evaluate("() => window.loadedOnce") is True


def test_a_refused_send_back_says_why_in_the_grey_line(planning, db_path, serve):
    """F448 D1: a refused Send back or Refresh has no plate, so the grey line gives the reason."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    value = '{"text": "Look at main again", "comments": {}}'
    _finished(db_path, planning, "send_back", "f6/plan", value, "f6 is archived")
    html = _review_page(serve(), "/planning/f6/proposals/plan")
    status = html.split('id="review-status"', 1)[1].split("</span>", 1)[0]
    assert "The runner said: f6 is archived" in status
    assert 'class="press-refused"' not in html


def test_a_note_being_added_stays_when_the_runner_answers(page, planning, db_path, serve):
    """F448, F308 D3: the runner takes a send-back while the owner types one more note; the page
    doesn't reload under them, and the words stay."""
    _write(db_path, lambda conn: _review(conn, planning, "f6", _REVIEW_PLAN))
    page.clock.install()
    client = serve()
    open_page(page, client, "/planning/f6/proposals/plan")
    page.click("#refresh-button")
    page.wait_for_selector("#review-status >> text=Asked")
    page.reload()
    page.fill("#add-note textarea", "One more thing")
    _write(db_path, _refuse_last(planning, "queued for the lead"))
    poll(page)
    page.wait_for_selector("#review-status .request.done")
    assert page.locator("#add-note textarea").input_value() == "One more thing"
