"""The shared ordering script, ``static/order.js``: alone, and on ``/board`` as it moves cards
and sends their order (F15 D1, D3)."""

import json

from factory_dashboard.queries import connect
from tests.factory_dashboard.conftest import ORIGIN, STATIC, _client, open_page
from tests.factory_dashboard.test_board import (
    STARTED,
    _bar,
    _drag,
    _order,
    _planted,
    _requests,
    _three_planted,
    _words,
    read,
    write,
)
from tests.layout import DISPLAY, PHONE


def test_the_shared_order_script_works_on_a_blank_page_alone(page):
    """order.js on a page with nothing else, as the Projects page will load it (F123 D5)."""
    errors: list[str] = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.set_content(
        '<ul><li class="movable" data-key="a">A</li><li class="movable" data-key="b">B</li>'
        '<li class="movable" data-key="c">C</li></ul>'
    )
    page.add_script_tag(content=(STATIC / "order.js").read_text(encoding="utf-8"))
    got = page.evaluate(
        """() => {
            const line = [...document.querySelectorAll("li")].map((li) => li.dataset.key);
            const back = Order.move(Order.move(line, "c", { before: "a" }), "c", { after: "b" });
            return {
                moved: Order.outOfPlace(line, ["c", "a", "b"]),
                swapped: Order.outOfPlace(line, ["b", "a", "c"]),
                putBack: Order.outOfPlace(line, back),
                back,
                toTop: Order.move(line, "c", { before: "a" }),
                toEnd: Order.move(line, "a", { after: "c" }),
                same: Order.move(line, "b", { before: "b" }) === line,
                untouched: line,
                top: Order.menuMove(line, "c", "top"),
                up: Order.menuMove(line, "b", "up"),
                down: Order.menuMove(line, "b", "down"),
                bottom: Order.menuMove(line, "a", "bottom"),
                firstTop: Order.menuMove(line, "a", "top"),
                firstUp: Order.menuMove(line, "a", "up"),
                lastDown: Order.menuMove(line, "c", "down"),
                lastBottom: Order.menuMove(line, "c", "bottom"),
                stranger: Order.menuMove(line, "z", "down"),
            };
        }"""
    )
    assert errors == []
    assert got["moved"] == ["c"]
    assert got["swapped"] == ["b"]  # one of two neighbours swapped, as board.py's tie
    assert got["back"] == ["a", "b", "c"] and got["putBack"] == []
    assert got["toTop"] == ["c", "a", "b"] and got["toEnd"] == ["b", "c", "a"]
    assert got["same"] is True and got["untouched"] == ["a", "b", "c"]
    assert got["top"] == {"before": "a"} and got["up"] == {"before": "a"}
    assert got["down"] == {"after": "c"} and got["bottom"] == {"after": "c"}
    assert got["firstTop"] is None and got["firstUp"] is None
    assert got["lastDown"] is None and got["lastBottom"] is None
    assert got["stranger"] is None


def test_dragging_a_card_by_its_grip_moves_it_and_back_again(page, board_db):
    _three_planted(page, board_db)
    _drag(page, "f27", "f24")  # a card not started, above a started one (F154 D1)
    assert _order(page, "planted") == ["f27", "f24", "f23", "bug-02-stale", *STARTED]
    moved = page.locator('.slot[data-key="f27"] .card')
    assert "moved" in (moved.get_attribute("class") or "").split()
    assert moved.evaluate("el => getComputedStyle(el).borderTopStyle") == "dashed"
    assert _words(page, "f27").startswith("#1 F27")
    assert "moved · was #4 · not sent yet" in _words(page, "f27")
    # the cards it passed are not moved, but their places change
    assert page.locator(".card.moved").count() == 1
    # F24's live job heads its card (F209 D1): its place comes after "Working now"
    assert _words(page, "f24").startswith("WORKING NOW · A DEVELOPER #2 F24")
    assert _bar(page) == "1 card moved. Nothing is sent yet."
    assert page.get_by_role("button", name="Send new order").is_visible()
    assert page.get_by_role("button", name="Cancel").is_visible()

    _drag(page, "f27", "bug-02-stale", below=True)  # back to fourth
    assert _order(page, "planted") == ["f24", "f23", "bug-02-stale", "f27", *STARTED]
    assert page.locator(".card.moved").count() == 0
    assert "moved" not in _words(page, "f27")
    assert _words(page, "f27").startswith("#4 F27")
    assert _bar(page) is None


def test_the_menu_does_the_same_moves_by_keyboard_too(page, board_db):
    _three_planted(page, board_db)
    more = page.locator('.slot[data-key="f27"] .more')
    assert more.get_attribute("aria-label") == "Actions for F27"
    more.focus()
    page.keyboard.press("Enter")
    sheet = page.locator("#order-sheet")
    assert sheet.is_visible()
    page.keyboard.press("Enter")  # Top, the first button, has the focus
    assert not sheet.is_visible()
    assert _order(page, "planted") == ["f27", "f24", "f23", "bug-02-stale", *STARTED]
    assert page.evaluate("() => document.activeElement.closest('.slot').dataset.key") == "f27"
    for move, order in (
        ("Down", ["f24", "f27", "f23", "bug-02-stale", *STARTED]),
        ("Bottom", ["f24", "f23", "bug-02-stale", *STARTED, "f27"]),
        ("Up", ["f24", "f23", "bug-02-stale", *STARTED[:2], "f27", "f25"]),
    ):
        page.keyboard.press("Enter")  # the focus is back on F27's ⋯
        page.get_by_role("button", name=move, exact=True).focus()
        page.keyboard.press("Enter")
        assert _order(page, "planted") == order, move
    assert "moved · was #4 · not sent yet" in _words(page, "f27")
    page.keyboard.press("Enter")
    page.keyboard.press("Escape")
    assert not sheet.is_visible()


def test_cancel_puts_the_order_back(page, board_db):
    _three_planted(page, board_db)
    _drag(page, "f27", "f23")
    _drag(page, "f23", "bug-02-stale", below=True)  # the two ends swapped
    assert _order(page, "planted") == ["f24", "f27", "bug-02-stale", "f23", *STARTED]
    assert page.locator(".card.moved").count() == 2
    assert _bar(page) == "2 cards moved. Nothing is sent yet."
    page.get_by_role("button", name="Cancel").click()
    assert _order(page, "planted") == ["f24", "f23", "bug-02-stale", "f27", *STARTED]
    assert page.locator(".card.moved").count() == 0
    assert _bar(page) is None


def test_send_posts_the_whole_open_order_once_and_the_board_shows_it_on_its_way(page, board_db):
    _three_planted(page, board_db)
    line = [key for key, _ in read(board_db).line]
    posts: list[str] = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    _drag(page, "f27", "f23")
    page.get_by_role("button", name="Send new order").click()
    page.locator(".slot[data-key=f27] .card.on-its-way").wait_for()
    assert posts == [f"{ORIGIN}/requests"]
    conn = connect(board_db)
    try:
        rows = conn.execute("SELECT kind, subject, value, done FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r["kind"], r["subject"], r["done"]) for r in rows] == [("reorder", None, None)]
    sent = json.loads(rows[0]["value"])
    line.remove("f27")
    line.insert(line.index("f23"), "f27")
    assert sent == line  # every open card once, F27 just before the card it was dropped above
    assert "on its way · was #4 · at the runner's next pick" in _words(page, "f27")
    assert _words(page, "f27").startswith("#2 F27")
    assert _bar(page) is None
    # the cards stay draggable: a second order is held until it is sent
    _drag(page, "f23", "f27")
    assert _bar(page) == "1 card moved. Nothing is sent yet."
    assert posts == [f"{ORIGIN}/requests"]


def test_a_refused_send_keeps_the_moves_and_a_second_press_sends_them(page, board_db):
    _three_planted(page, board_db)
    _drag(page, "f27", "f23")
    moved = ["f24", "f27", "f23", "bug-02-stale", *STARTED]
    assert _order(page, "planted") == moved
    page.route("**/requests", lambda route: route.fulfill(status=500))
    send = page.get_by_role("button", name="Send new order")
    send.click()
    refused = "Not sent: the dashboard didn't take it. Your moves are kept; try again."
    page.wait_for_function(
        "(words) => document.querySelector('#order-bar p').textContent === words", arg=refused
    )
    assert _bar(page) == refused
    assert send.is_enabled()
    assert _order(page, "planted") == moved
    assert "moved · was #4 · not sent yet" in _words(page, "f27")
    assert page.locator(".slot[data-key=f27] .card.on-its-way").count() == 0
    assert _requests(board_db) == []
    # the dashboard takes it now: the same moves go at the second press
    page.unroute("**/requests")
    send.click()
    page.locator(".slot[data-key=f27] .card.on-its-way").wait_for()
    assert _requests(board_db) == [("reorder", None)]
    assert "on its way · was #4 · at the runner's next pick" in _words(page, "f27")


def test_a_card_stays_in_its_stage_and_a_ripe_or_harvested_one_has_no_grip(page, board_db):
    _three_planted(page, board_db, DISPLAY)
    sprouting = _order(page, "sprouting")
    _drag(page, "f23", "f22")  # over the sprouting column: it lands in its own
    assert sorted(_order(page, "planted")) == sorted(
        ["f24", "f23", "bug-02-stale", "f27", *STARTED]
    )
    assert _order(page, "sprouting") == sprouting
    for stage in ("ripe", "harvested"):
        assert page.locator(f"#stage-{stage} .card").count()
        assert page.locator(f"#stage-{stage} .grip, #stage-{stage} .more").count() == 0
    for stage in ("seed", "sprouting", "planted"):
        assert (
            page.locator(f"#stage-{stage} .grip").count()
            == page.locator(f"#stage-{stage} .card").count()
        )
    assert page.locator(".grip").first.evaluate("el => getComputedStyle(el).touchAction") == "none"


def test_a_drag_near_the_bottom_edge_scrolls_the_page(page, board_db):
    write(board_db, _planted(*((f"f{n}-more", 9) for n in range(40, 56))))
    page.set_viewport_size(PHONE)
    open_page(page, _client(board_db), "/board")
    assert page.evaluate("() => scrollY") == 0
    grip = page.locator(".slot[data-key=f23] .grip").bounding_box()
    assert grip
    page.mouse.move(grip["x"] + 20, grip["y"] + 20)
    page.mouse.down()
    page.mouse.move(grip["x"] + 20, PHONE["height"] - 10, steps=4)
    page.wait_for_function("() => scrollY > 200")
    page.mouse.up()
