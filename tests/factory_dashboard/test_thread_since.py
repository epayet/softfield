"""The since-the-review plate on a thread's page (F382): its lines, its sign-off sentence and
how it is drawn on a phone."""

import json
import re
import sqlite3
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest

from runner import metrics
from tests.factory_dashboard.conftest import NOW, OPUS, PROJECT, _at, open_page
from tests.factory_dashboard.test_planning import _text, _thread, _write
from tests.layout import PHONE


def _say_on_m4(
    db_path: Path, planning: int, who: str, ago: timedelta, words: str, *ids: str
) -> None:
    """A message on m4's thread as the planner stores it, a lead's listing drafts ``ids``."""
    drafts: list[dict[str, Any]] = [
        {
            "id": i,
            "kind": i,
            "title": i,
            "path": ".softfield/adr/0007-x.md" if i == "adr" else None,
            "key_points": [],
        }
        for i in ids
    ]

    def write(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]
        metrics.add_planner_message(conn, thread, who, _at(ago), words, proposals=drafts or None)

    _write(db_path, write)


def _plate_lines(plate: str) -> list[str]:
    """The words of the plate's lines, each without its time."""
    return [_text(li).split(" ", 1)[1] for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]


def test_an_owner_message_then_a_lead_reply_with_replan_gives_two_lines(planning, db_path, serve):
    """An owner message then a lead reply with a replan after the review give two lines,
    oldest first, the reply's line linking the replan as open, and D3's open-replan words."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "owner", timedelta(hours=1), "Looking good.")
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "I have a replan.", "replan")
    plate = _plate(_thread(serve(), "m4"))
    assert _plate_lines(plate) == [
        "You wrote “Looking good.”",
        "The lead replied I have a replan. Replan · open · 0 key points",
    ]
    assert f'<a href="/planning/m4/proposals/replan?project={PROJECT}">' in plate
    assert _stands(plate) == (
        "Still open, but the replan adds tickets: "
        "approve it and they are built before you sign off."
    )


def test_each_lead_line_shows_only_its_own_proposals(planning, db_path, serve):
    """Each lead line in the since-review plate links only the drafts of that lead message,
    not all the thread's (f180-03 fix)."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(hours=1), "I have a plan.", "plan")
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "I have a mockup.", "mockup")
    plate = _plate(_thread(serve(), "m4"))
    first, second = re.findall(r"<li[^>]*>.*?</li>", plate, re.S)
    assert re.findall(r"proposals/(\w+)", first) == ["plan"]
    assert re.findall(r"proposals/(\w+)", second) == ["mockup"]


def test_an_approved_adr_stays_on_its_line_and_the_review_stands(planning, db_path, serve):
    """A reply's draft the owner approved keeps its line, as approved (D2); an ADR adds no
    tickets, so the review stands with nothing left to approve."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "Here is the ADR.", "adr")

    def approve(conn: sqlite3.Connection) -> None:
        asked = metrics.add_request(
            conn, planning, "accept_adr", "m4", "7", _at(timedelta(minutes=20))
        )
        metrics.finish_request(conn, asked, _at(timedelta(minutes=10)), "accepted ADR 7")

    _write(db_path, approve)
    plate = _plate(_thread(serve(), "m4"))
    assert _plate_lines(plate) == [
        "The lead replied Here is the ADR. ADR · approved · 0 key points"
    ]
    assert _stands(plate) == "The review stands: an answer only, nothing new to approve."


@pytest.mark.parametrize("kind", ["replan", "plan"])
def test_an_approved_replan_since_the_review_says_its_tickets_are_built(
    planning, db_path, serve, kind
):
    """F180's case: the lead replied with a mock-up and a replan, the owner approved them, and
    the runner's approval note followed. Both drafts stay on the reply's line as approved, and
    the sign-off line says the new tickets are built (the card is ripe), "plan" for a plan."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=2), "Should Keep say Forget?"))
    _say_on_m4(
        db_path,
        planning,
        "lead",
        timedelta(hours=1),
        "That suggestion is written in code terms, so I explain it below and recommend"
        " dropping it. I also planned what you asked for.",
        "mockup",
        kind,
    )

    def approve(conn: sqlite3.Connection) -> None:
        asked = metrics.add_request(
            conn, planning, "approve_plan", "m4", None, _at(timedelta(minutes=40))
        )
        metrics.finish_request(conn, asked, _at(timedelta(minutes=35)), "approved plan/m4")
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]
        metrics.add_planner_message(
            conn,
            thread,
            "lead",
            _at(timedelta(minutes=35)),
            "Approved by the owner on 2026-10-02: approved plan/m4: queued m4-05-a, m4-06-b",
        )

    _write(db_path, approve)
    plate = _plate(_thread(serve(), "m4"))
    reply = _plate_lines(plate)[1]
    assert "Mock-up · approved" in reply and f"{kind.capitalize()} · approved" in reply
    assert _stands(plate) == (
        f"The {kind} was approved and its tickets are built, after the review: "
        "try them before you sign off."
    )
    # M17's case: a later reply's plan, still open, is the one to answer
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=20), "The colours, then.", "plan")
    assert _stands(_plate(_thread(serve(), "m4"))) == (
        "Still open, but the plan adds tickets: approve it and they are built before you sign off."
    )


def test_waiting_owner_shows_waiting_standing(planning, db_path, serve):
    """An owner message still waiting for the lead gives the waiting standing text, over an
    open replan's."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "A replan.", "replan")
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "m4",
            json.dumps({"text": "Still there?"}),
            _at(timedelta(minutes=5)),
        ),
    )
    plate = _plate(_thread(serve(), "m4"))
    assert _stands(plate) == (
        "Your message waits for the lead: the sign-off can wait for the answer."
    )


def test_messages_before_review_are_excluded(planning, db_path, serve):
    """Messages before the review time are excluded from the since-review plate."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "owner", timedelta(hours=5), "Before review.")
    _say_on_m4(db_path, planning, "owner", timedelta(hours=1), "After review.")
    assert _plate_lines(_plate(_thread(serve(), "m4"))) == ["You wrote “After review.”"]


def test_lead_reply_with_no_proposals_gives_answer_only(planning, db_path, serve):
    """A reply that only answers stays answer-only, though the thread's latest drafts, from
    before the review, are still open: they are not put on its line."""
    _since_m4(db_path, planning)
    _say_on_m4(db_path, planning, "lead", timedelta(hours=5), "An old plan.", "plan")
    _say_on_m4(db_path, planning, "lead", timedelta(minutes=30), "Just an answer.")
    html = _thread(serve(), "m4")
    plate = _plate(html)
    assert f"/planning/m4/proposals/plan?project={PROJECT}" in html  # still the thread's
    assert _plate_lines(plate) == ["The lead replied Just an answer."]
    assert "proposals/plan" not in plate
    assert _stands(plate) == "The review stands: an answer only, nothing new to approve."


def _since_m4(db_path: Path, planning: int, *messages: tuple[str, timedelta, str]) -> None:
    """m4 is ripe (its sheet stored, every ticket done): its review job ended 3 hours ago,
    then ``messages`` (author, how long ago, words) on its thread, the lead's last with a
    mock-up of 4 key points."""

    def write(conn: sqlite3.Connection) -> None:
        m4 = conn.execute("SELECT id FROM milestones WHERE key = 'm4'").fetchone()
        metrics.upsert_run(conn, planning, "20261002-140000", command="test")
        run = conn.execute("SELECT id FROM runs WHERE run_dir = '20261002-140000'").fetchone()
        job = metrics.start_job(
            conn,
            run["id"],
            ticket_id=None,
            milestone_id=m4["id"],
            role="review",
            agent=OPUS,
            attempt=1,
            started=_at(timedelta(hours=4)),
        )
        metrics.finish_job(conn, job, ended=_at(timedelta(hours=3)), outcome="done")
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]
        lead = [i for i, (who, _, _) in enumerate(messages) if who == "lead"]
        for i, (who, ago, words) in enumerate(messages):
            mockup: dict[str, Any] = {
                "id": "mockup",
                "kind": "mockup",
                "title": "A mock-up",
                "path": None,
                "key_points": ["a", "b", "c", "d"],
            }
            drafts = [mockup] if lead and i == lead[-1] else None
            metrics.add_planner_message(conn, thread, who, _at(ago), words, proposals=drafts)

    _write(db_path, write)


def _plate(html: str) -> str:
    found = re.search(r'<section class="since".*?</section>', html, re.S)
    assert found, "no since plate"
    return found[0]


def _stands(plate: str) -> str:
    """The whole of the plate's sign-off sentence, without its "Sign-off" label."""
    [said] = re.findall(r'<p class="stands"><b>Sign-off</b>(.*?)</p>', plate, re.S)
    return _text(said)


def test_a_ripe_cards_plate_lists_what_came_since_the_review_above_the_steps(
    planning, db_path, serve
):
    """F382 D4: in the card head, above "This card's steps", one line per message since the
    review, oldest first, with its time, who and words; the reply's draft links to its page
    with its state; a message from before the review has no line."""
    _since_m4(
        db_path,
        planning,
        ("owner", timedelta(hours=5), "Before the review."),
        ("owner", timedelta(hours=1), "Why Keep?"),
        ("lead", timedelta(minutes=30), "Keep means do it."),
    )
    html = _thread(serve(), "m4")
    header = html.split('<header id="card"', 1)[1].split("</header>", 1)[0]
    plate = _plate(header)
    assert header.index('class="since"') < header.index('id="card-steps"')
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert len(lines) == 2
    assert re.fullmatch(r"\d\d:\d\d You wrote “Why Keep\?”", lines[0])
    assert re.fullmatch(
        r"\d\d:\d\d The lead replied Keep means do it\. Mock-up · open · 4 key points", lines[1]
    )
    assert f'<a href="/planning/m4/proposals/mockup?project={PROJECT}">' in plate
    head = _text(plate.split("<ol>")[0])
    assert re.fullmatch(r"Since the review reviewed today \d\d:\d\d", head)
    assert _stands(plate) == "The review stands; the new drafts wait for your approval."


def test_a_leads_first_sentence_over_120_is_cut_at_last_space_with_ellipsis(
    planning, db_path, serve
):
    """A lead reply whose first sentence exceeds 120 characters is cut at the last space
    before 120 and ends in "…"; the second sentence is not shown."""
    _since_m4(
        db_path,
        planning,
        (
            "lead",
            timedelta(hours=1),
            (
                "That suggestion is written in code terms, so I explain it below and "
                "recommend dropping it because it is too technical for the project team. "
                "I also planned what you asked for the factory."
            ),
        ),
    )
    plate = _plate(_thread(serve(), "m4"))
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert len(lines) == 1
    assert re.fullmatch(
        (
            r"\d\d:\d\d The lead replied That suggestion is written in code terms, "
            r"so I explain it below and recommend dropping it because it is too "
            r"technical… Mock-up · open · 4 key points"
        ),
        lines[0],
    )


def test_a_lead_line_is_its_first_sentence_and_a_long_owner_message_is_cut(
    planning, db_path, serve
):
    """F382 D2: a reply's first sentence that fits shows whole, without "…" or the rest; an
    owner message over 120 characters is cut at the last space before 120, with "…"."""
    long = (
        "I read the replan and I am not sure the second ticket is needed, since the first one "
        "already moves the desk row and its words. Can you check?"
    )
    _since_m4(
        db_path,
        planning,
        ("owner", timedelta(hours=2), long),
        (
            "lead",
            timedelta(hours=1),
            "Yes, it can go! I folded its test into the first ticket. The replan is updated.",
        ),
    )
    assert _plate_lines(_plate(_thread(serve(), "m4"))) == [
        "You wrote “I read the replan and I am not sure the second ticket is needed, since the"
        " first one already moves the desk row and its…”",
        "The lead replied Yes, it can go! Mock-up · open · 4 key points",
    ]


def test_an_owner_message_of_120_characters_shows_whole(planning, db_path, serve):
    """An owner message of 120 characters or fewer shows in full, without "…"."""
    _since_m4(
        db_path,
        planning,
        (
            "owner",
            timedelta(hours=1),
            (
                "This is exactly one hundred twenty characters long and should "
                "display in full without any truncation. Please confirm now"
            ),
        ),
    )
    plate = _plate(_thread(serve(), "m4"))
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert len(lines) == 1
    assert re.fullmatch(
        (
            "\\d\\d:\\d\\d You wrote \u201cThis is exactly one hundred twenty "
            "characters long and should display in full without any truncation. "
            "Please confirm now\u201d"
        ),
        lines[0],
    )


def test_every_lead_reply_since_the_review_keeps_its_own_drafts(planning, db_path, serve):
    """An earlier reply's drafts stay on its line, as replaced by the newer reply; one the
    owner approved before that reply stays approved; an answer has none."""
    _since_m4(db_path, planning)

    def write(conn: sqlite3.Connection) -> None:
        thread = metrics.planner_thread(conn, planning, "m4", _at(timedelta(hours=6)))["id"]

        def reply(ago: timedelta, words: str, *ids: str) -> None:
            drafts: list[dict[str, Any]] = [
                {
                    "id": i,
                    "kind": i,
                    "title": i,
                    "path": ".softfield/adr/0007-x.md" if i == "adr" else None,
                    "key_points": ["a"],
                }
                for i in ids
            ]
            metrics.add_planner_message(
                conn, thread, "lead", _at(ago), words, proposals=drafts or None
            )

        reply(timedelta(hours=2), "A plan and an ADR.", "plan", "adr")
        approval = metrics.add_request(
            conn, planning, "accept_adr", "m4", "7", _at(timedelta(minutes=90))
        )
        metrics.finish_request(conn, approval, _at(timedelta(minutes=80)), "accepted ADR 7")
        reply(timedelta(hours=1), "A mock-up.", "mockup")
        reply(timedelta(minutes=30), "Just an answer.")

    _write(db_path, write)
    plate = _plate(_thread(serve(), "m4"))
    lines = [_text(li) for li in re.findall(r"<li[^>]*>.*?</li>", plate, re.S)]
    assert [line.split(" ", 1)[1] for line in lines] == [
        "The lead replied A plan and an ADR. ADR · approved · 1 key point"
        " Plan · replaced by a newer reply · 1 key point",
        "The lead replied A mock-up. Mock-up · open · 1 key point",
        "The lead replied Just an answer.",
    ]
    assert _stands(plate) == "The review stands; the new drafts wait for your approval."


def test_with_nothing_since_the_review_the_plate_says_it_waits(planning, db_path, serve):
    """F382 D4: no message since the review: the plate's header and its one line, with no
    lines and no Read the reply link."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=5), "Before the review."))
    plate = _plate(_thread(serve(), "m4"))
    assert re.fullmatch(
        r"Since the review reviewed today \d\d:\d\d Sign-off"
        r" Nothing since the review: it waits for your sign-off\.",
        _text(plate),
    )
    assert "<ol>" not in plate and "latest-reply" not in plate


@pytest.mark.parametrize(
    ("ago", "said"),
    [
        # NOW is 14:00 on 2 Oct in Paris; 23:30 UTC on 1 Oct is 01:30 there, the same day
        (timedelta(hours=12, minutes=30), "reviewed today 01:30"),
        (timedelta(days=4), "reviewed 28 Sep 14:00"),
    ],
)
def test_the_plate_says_the_reviews_local_day_when_not_today(
    paris, planning, db_path, serve, ago, said
):
    """F382 D4: the header's time is local, "today" by the local day, else with its day."""
    _since_m4(db_path, planning)

    def write(conn: sqlite3.Connection) -> None:
        conn.execute(
            "UPDATE jobs SET ended = ? WHERE role = 'review' AND milestone_id IN ("
            "  SELECT id FROM milestones WHERE key = 'm4')",
            (_at(ago),),
        )

    _write(db_path, write)
    plate = _plate(_thread(serve(), "m4"))
    assert _text(plate.split('<p class="stands">')[0]) == f"Since the review {said}"


def test_read_the_reply_jumps_to_the_leads_latest_message_only(planning, db_path, serve):
    """F382 D4: "Read the reply ↓" links to #latest-reply, which is the lead's latest message
    and no other; with only the owner's line since the review, there is no link."""
    _since_m4(
        db_path,
        planning,
        ("lead", timedelta(hours=5), "An older reply."),
        ("owner", timedelta(hours=1), "Why Keep?"),
        ("lead", timedelta(minutes=30), "The latest reply."),
    )
    html = _thread(serve(), "m4")
    assert '<a class="jump" href="#latest-reply">Read the reply ↓</a>' in _plate(html)
    [target] = re.findall(r'<article [^>]*id="latest-reply"[^>]*>.*?</article>', html, re.S)
    assert "The latest reply." in target and "An older reply." not in target


def test_with_only_the_owners_line_there_is_no_read_the_reply(planning, db_path, serve):
    _since_m4(
        db_path,
        planning,
        ("lead", timedelta(hours=5), "An older reply."),
        ("owner", timedelta(hours=1), "Why Keep?"),
    )
    html = _thread(serve(), "m4")
    assert "Why Keep?" in _text(_plate(html))
    assert "latest-reply" not in html


def test_an_owner_line_still_waiting_is_dashed(page, planning, db_path, serve):
    """F382: the owner's message still waiting for the lead is dashed in hazard, as its message
    is, and a line the lead already has is not."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=1), "Why Keep?"))
    _write(
        db_path,
        lambda conn: metrics.add_request(
            conn,
            planning,
            "plan_message",
            "m4",
            json.dumps({"text": "Still there?"}),
            _at(timedelta(minutes=5)),
        ),
    )
    url = serve()
    plate = _plate(_thread(url, "m4"))
    [waiting] = re.findall(r"<li data-waiting>.*?</li>", plate, re.S)
    # the waiting line carries the conversation's next_reply words; the other line none
    words = "after f1-04-live, any minute now"
    assert f"Next for the lead · {words}" in _text(_thread(url, "m4"))
    assert _text(waiting).split(" ", 1)[1] == f"You wrote “Still there?” {words}"
    assert _plate_lines(plate) == [
        "You wrote “Why Keep?”",
        f"You wrote “Still there?” {words}",
    ]
    assert _stands(plate) == (
        "Your message waits for the lead: the sign-off can wait for the answer."
    )
    open_page(page, url, "/planning/m4")
    hazard = page.evaluate(
        "() => { const p = document.createElement('p'); p.style.color = 'var(--hazard)';"
        " document.body.append(p); const c = getComputedStyle(p).color; p.remove(); return c; }"
    )
    sides = (
        "e => ['Top', 'Right', 'Bottom', 'Left'].map(s =>"
        " [getComputedStyle(e)[`border${s}Style`], getComputedStyle(e)[`border${s}Color`]])"
    )
    had, still = page.locator("section.since li").all()
    assert still.evaluate(sides) == [["dashed", hazard]] * 4
    assert "dashed" not in [style for style, _ in had.evaluate(sides)]


def test_no_plate_without_a_review_with_tickets_left_or_signing_off(planning, db_path, serve):
    """F382 D4: f6 has no review, f1 has tickets left, and m4 with its sign-off on its way
    shows none either."""
    _since_m4(db_path, planning, ("owner", timedelta(hours=1), "Why Keep?"))
    assert 'class="since"' in _thread(serve(), "m4")
    _write(
        db_path,
        lambda conn: metrics.add_request(conn, planning, "signoff", "m4", None, NOW.isoformat()),
    )
    for card in ("f6", "f1", "m4"):
        assert 'class="since"' not in _thread(serve(), card), card


def test_the_since_plate_fits_a_phone(page, planning, db_path, serve):
    """F382: at 390 px the plate, its drafts and a long word run off nothing."""
    _since_m4(
        db_path,
        planning,
        ("owner", timedelta(hours=1), "x" * 120),
        ("lead", timedelta(minutes=30), "A reply that runs on for a while about the plate."),
    )
    page.set_viewport_size(PHONE)
    open_page(page, serve(), "/planning/m4")
    plate = page.locator("section.since")
    assert plate.is_visible()
    box = plate.bounding_box()
    assert box is not None and box["x"] >= 0 and box["x"] + box["width"] <= PHONE["width"]
