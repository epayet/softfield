"""The notifications' script, ``factory_dashboard/static/notify.js``, and the service worker it
registers."""

import json
import re
from datetime import timedelta
from html import unescape
from pathlib import Path

import pytest

from factory_dashboard.queries import connect
from runner import metrics
from tests.factory_dashboard.conftest import NOW, ORIGIN, PROJECT, STATIC, open_page, poll
from tests.factory_dashboard.test_app import PAGES, _plan_of, _store_plan
from tests.factory_dashboard.test_base import SET_HIDDEN, _paths_asked
from tests.factory_dashboard.test_overview import REFRESH, open_overview
from tests.layout import DISPLAY


@pytest.mark.parametrize(("path", "polled"), [("/", "/live"), ("/planning", "/live/bar")])
def test_a_hidden_page_looks_at_live_for_notifications_every_30_s(
    page, serve_between, db_path, path, polled
):
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.clock.install()
    open_page(page, client, path)
    poll(page)
    _seen_first_look(page)
    page.evaluate(SET_HIDDEN, True)
    seen = _paths_asked(page)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "adr", "ADR 33", text="Asked in the back.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    page.clock.run_for(30_100)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)
    assert page.evaluate("window.shown[0].body") == "Asked in the back."
    assert [p for p in seen if p != "/version"] == [polled]


def test_a_look_four_minutes_after_the_last_is_still_news(page, serve_between, db_path):
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)
    page.evaluate(
        "() => { const seen = JSON.parse(localStorage.getItem('notify:seen'));"
        " seen.at = Date.now() - 4 * 60_000; seen.ids = [];"
        " localStorage.setItem('notify:seen', JSON.stringify(seen)); }"
    )
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "adr", "ADR 34", text="Asked a while ago.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    _next_look(page, client)
    assert page.evaluate("window.shown.length") > 0


# --- notifications (f5-12, ADR 18 item 4) ---------------------------------------------------


def _facts(html: str) -> tuple[dict[str, dict[str, str]], str]:
    """What ``notify.js`` compares: the open needs (id -> {title, body, link}), and "all done"."""
    tag = re.search(r'<div id="live-facts"[^>]*>', html)
    assert tag, "no #live-facts"
    notices = re.search(r"data-notices='([^']*)'", tag[0])
    done = re.search(r'data-all-done="(true|false)"', tag[0])
    assert notices and done, tag[0]
    return json.loads(unescape(notices[1])), done[1]


def _owner_item_ids(db_path: Path) -> dict[str, int]:
    conn = connect(db_path)
    try:
        rows = conn.execute("SELECT subject, id FROM owner_items").fetchall()
    finally:
        conn.close()
    return {row["subject"]: row["id"] for row in rows}


def test_the_live_partial_carries_the_open_items_and_whether_work_is_running(serve, db_path):
    notices, done = _facts(serve().get("/live").text)
    ids = _owner_item_ids(db_path)
    # only the open item: the resolved "ollama" one is not there
    assert set(notices) == {f"coucou/owner-{ids['ADR 15']}"}
    assert done == "false"  # a job runs and two tickets wait


def test_what_the_dashboard_sees_itself_has_an_id_too(serve, db_path):
    notices, done = _facts(serve(heartbeat_age=timedelta(minutes=3)).get("/live").text)
    ids = _owner_item_ids(db_path)
    assert set(notices) == {
        f"coucou/owner-{ids['ADR 15']}",
        "coucou/runner-20261002-113500",
        "coucou/queue",
    }
    assert notices["coucou/runner-20261002-113500"]["title"] == "The runner stopped"
    assert notices["coucou/queue"]["title"] == "The runner is idle"
    assert done == "false"  # a job stopped mid-way isn't done


def test_all_done_when_nothing_waits_or_runs(serve_between, db_path):
    client = serve_between(activity="check-all on main")
    assert _facts(client.get("/live").text) == ({}, "true")
    _plan_of(db_path)  # a plan with no line is no work
    assert _facts(client.get("/live").text) == ({}, "true")
    _plan_of(db_path, PROJECT)
    assert _facts(client.get("/live").text) == ({}, "false")  # a plan line is work left


def test_another_projects_plan_line_is_work_left(serve_between, db_path):
    """F132: all done is the whole factory's; F339 D3: work is a line of the stored plan."""
    client = serve_between(activity="check-all on main")
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "other")
        _store_plan(conn, "other")
    finally:
        conn.close()
    assert _facts(client.get("/live").text) == ({}, "false")
    assert _facts(client.get(f"/live?project={PROJECT}").text) == ({}, "false")


def test_every_page_has_the_notify_bar_and_polls_live_whether_or_not_allowed(client):
    for path in PAGES:
        html = client.get(path).text
        assert re.search(r'<script src="/static/notify\.js\?v=[0-9a-f]+" defer></script>', html), (
            path
        )
        # no #notify-me button
        assert re.search(r'<button[^>]*id="notify-me"', html) is None, path
        # notification bar is present (hidden)
        assert re.search(r'<div id="notify-bar"[^>]*hidden', html), path
        # the top bar's status and Planning count refresh on every page (f6-16), so the poll no
        # longer waits for notifications; notify.js compares the facts only once they're on
        # the Overview has its own single poller (f19-02), not #live-poll
        if path != "/":
            poll = re.search(r'<div id="live-poll"[^>]*>', html)
            assert poll, path
            assert 'hx-get="/live/bar?project=coucou"' in poll[0] and "hidden" in poll[0]
            assert 'hx-trigger="every 5s [!document.hidden], live-resume from:document"' in poll[0]
            assert 'hx-select="#live-facts"' in poll[0]
    assert re.search(r"/static/notify\.js\?v=[0-9a-f]", html)
    assert client.get("/static/notify.js").status_code == 200
    assert client.get("/static/sw.js").status_code == 200


# A stand-in for the browser's Notification: it records what the page asks and shows.
FAKE_NOTIFICATION = """
window.shown = []; window.asked = 0;
class FakeNotification {
  constructor(title, options) { window.shown.push({ title, body: options && options.body }); }
}
FakeNotification.permission = "default";
FakeNotification.requestPermission = async () => {
  window.asked += 1; FakeNotification.permission = "granted"; return "granted";
};
window.Notification = FakeNotification;
"""


def test_the_page_notifies_once_per_new_item_and_once_when_all_is_done(
    page, serve_between, db_path
):
    page.add_init_script(FAKE_NOTIFICATION)
    page.clock.install()
    open_overview(page, serve_between(activity="check-all on main"))
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    poll(page)
    assert page.locator("#live-facts").count() == 1
    poll(page)  # another poll: nothing asked, nothing shown before it's on
    assert page.evaluate("window.asked") == 0
    assert page.evaluate("window.shown") == []
    assert page.evaluate("localStorage.getItem('notify:seen')") is None  # nothing compared
    page.locator('[data-action="yes"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("window.asked") == 1
    poll(page)
    assert page.evaluate("localStorage.getItem('notify:seen')") is not None
    assert page.evaluate("window.shown") == []  # what was there before isn't news

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 30",
            text="A question that came later.",
            created=NOW.isoformat(),
        )
        _store_plan(conn, PROJECT)
    finally:
        conn.close()
    poll(page)
    assert page.evaluate("window.shown.length") == 1
    assert page.locator('#live-facts[data-all-done="false"]').count() == 1
    poll(page)  # the next poll sees the same item: no second notification
    shown = page.evaluate("window.shown")
    assert len(shown) == 1 and shown[0]["title"] == "A decision for you"
    assert "A question that came later." in shown[0]["body"]

    _plan_of(db_path)  # the runner's next plan: nothing left
    poll(page)
    assert page.evaluate("window.shown.length") == 2
    poll(page)  # and no third
    shown = page.evaluate("window.shown")
    assert len(shown) == 2 and "done" in shown[1]["title"].lower()


# --- service worker path (f12-05) ----------------------------------------------------------

FAKE_SERVICE_WORKER = """
window.sw_registered = null; window.sw_notifications = [];
Object.defineProperty(navigator, "serviceWorker", {
  value: {
    addEventListener: () => {},
    register: async (url) => {
      window.sw_registered = url;
      return {
        showNotification: async (title, options) => {
          window.sw_notifications.push({
            title, body: options && options.body,
            tag: options && options.tag,
            data: options && options.data
          });
        }
      };
    }
  },
  configurable: true,
  writable: true
});
"""


def _first_look(page, facts: str = "#live-facts") -> None:
    """The page's first poll, on its clock (``page.clock.install()`` before it opens): the
    Overview's ``#live-needs-you``, or another page's ``#live-poll``, gets ``facts``."""
    poll(page)
    assert page.locator(facts).count() == 1


def _seen_first_look(page) -> None:
    """notify.js compared the page's own facts on load: what the next look adds is news."""
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)


def _next_look(page, client, html: str | None = None) -> None:
    """The next poll at once: ``/live`` (or ``html``) swapped into the Overview's
    ``#live-needs-you`` with the bubbling ``htmx:afterSwap`` htmx sends."""
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        html if html is not None else client.get("/live?project=coucou").text,
    )


FAKE_SERVICE_WORKER_REJECTS = """
window.sw_registered = null; window.sw_notifications = [];
Object.defineProperty(navigator, "serviceWorker", {
  value: {
    addEventListener: () => {},
    register: async (url) => {
      window.sw_registered = url;
      return {
        showNotification: async (title, options) => {
          throw new Error("no");
        }
      };
    }
  },
  configurable: true,
  writable: true
});
"""


def test_notifications_go_through_service_worker_on_android(page, serve_between, db_path):
    """With a service worker registered the dashboard shows through it (the Android path).
    register is called once with /static/sw.js, the notification lands in the stand-in's list,
    and window.shown stays empty."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 31",
            text="A follow-up question.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    assert page.evaluate("window.sw_registered") == "/static/sw.js"
    assert page.evaluate("window.sw_notifications.length") == 1
    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "A decision for you"
    assert entry["body"] == "A follow-up question."
    assert entry["tag"] and entry["tag"] != ""
    assert entry["data"]["link"] == "/?project=coucou"
    assert page.evaluate("window.shown") == []


def test_fallback_to_direct_notification_when_showNotification_rejects(
    page, serve_between, db_path
):
    """When showNotification rejects the item falls back to new Notification."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER_REJECTS)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 32",
            text="A fallback question.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)

    shown = page.evaluate("window.shown")
    assert len(shown) == 1 and "A fallback question." in shown[0]["body"]


def test_bundled_notifications_include_the_project_context(page, serve_between, db_path):
    """f114-05: bundled (multi-item) notifications keep the page's project in their link."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 33",
            text="First bundled item.",
            created=NOW.isoformat(),
        )
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 34",
            text="Second bundled item.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "2 things need you"
    assert entry["data"]["link"] == "/planning?project=coucou"
    assert page.evaluate("window.shown") == []


def test_three_items_become_one_bundle_with_titles_in_body(page, serve_between, db_path):
    """Three new items produce one notification whose title names the count and whose body
    lists each title on its own line (f69). Uses distinct kinds so each notice has a
    different title, verifying the exact ordered body."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        # Use three different kinds so each notice has a distinct title
        metrics.upsert_owner_item(
            conn, project, "signoff", "f1", text="Signoff item.", created=NOW.isoformat()
        )
        metrics.upsert_owner_item(
            conn, project, "planning", "m4", text="Planning item.", created=NOW.isoformat()
        )
        metrics.upsert_owner_item(
            conn, project, "adr", "bundle-c", text="ADR item.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "3 things need you"
    body_lines = entry["body"].split("\n")
    assert len(body_lines) == 3
    # Three distinct notice titles, in the database order (oldest first)
    assert body_lines[0] == "Ready for your sign-off: The factory measures itself"
    assert body_lines[1] == "The lead replied: The web app"
    assert body_lines[2] == "A decision for you"
    # Multi-item bundle links to /planning with the project
    assert entry["data"]["link"] == "/planning?project=coucou"
    assert page.evaluate("window.shown") == []


def test_bundled_notification_silent_on_next_look(page, serve_between, db_path):
    """After a bundled notification fires, the next poll sees the same items and produces
    no second notification."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for owner_id, _adr, text in [
            ("silent-a", "ADR 50", "Item one."),
            ("silent-b", "ADR 51", "Item two."),
        ]:
            metrics.upsert_owner_item(
                conn,
                project,
                "adr",
                owner_id,
                text=text,
                created=NOW.isoformat(),
            )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    initial_count = page.evaluate("window.sw_notifications.length")
    assert initial_count == 1

    # Wait for the next poll cycle: same items, no new notification
    poll(page)
    final_count = page.evaluate("window.sw_notifications.length")
    assert final_count == initial_count


def test_a_sign_off_in_the_same_look_as_all_done_is_not_lost(page, serve_between, db_path):
    """F114 review F2: the last review's verdict opens a sign-off as the queue empties. Both
    arrive in one look and make one bundle that names each; all done never hides the
    sign-off."""
    client = serve_between(activity="check-all on main")
    _plan_of(db_path, PROJECT)
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page, '#live-facts[data-all-done="false"]')
    _seen_first_look(page)

    _plan_of(db_path)  # the runner's next plan: nothing left
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn, project, "signoff", "f1", text="Signoff item.", created=NOW.isoformat()
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    assert entry["title"] == "2 things need you"
    assert entry["body"].split("\n") == [
        "Ready for your sign-off: The factory measures itself",
        "All work done",
    ]
    assert entry["data"]["link"] == "/planning?project=coucou"


def test_bundled_link_encodes_special_characters_in_project(page, serve_between, db_path):
    """f69: the bundled link URL-encodes the project so names with & or # are not truncated."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for owner_id, _adr, text in [
            ("enc-a", "ADR 70", "Encoded item one."),
            ("enc-b", "ADR 71", "Encoded item two."),
        ]:
            metrics.upsert_owner_item(
                conn,
                project,
                "adr",
                owner_id,
                text=text,
                created=NOW.isoformat(),
            )
    finally:
        conn.close()
    # The next look names a project with special characters, whose first look is coucou's,
    # so enc-a and enc-b are news
    html = client.get("/live?project=coucou").text
    _next_look(page, client, html.replace('data-project="coucou"', 'data-project="my&amp;proj#2"'))
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)

    entry = page.evaluate("window.sw_notifications[0]")
    link = entry["data"]["link"]
    assert "?project=my%26proj%232" in link, f"expected encoded project in link, got {link}"


def test_compare_uses_per_project_done(page, serve_between, db_path):
    """Moving between projects' pages never notifies "All work done" again: what a browser
    saw of all the work being done is kept per project, inside the one notify:seen key."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    # Wait for the first look to store in notify:seen
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)

    # Add an item on coucou (project A)
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR cross-A",
            text="Item on A.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    assert page.evaluate("window.sw_notifications.length") == 1

    # Switch to the other project: load /live?project=other with the page's data-project
    # "other" has no open items (data-all-done="true") but has never been seen,
    # so no "All work done" notification fires.
    other_live = client.get("/live?project=other").text
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        other_live,
    )
    poll(page)  # and the next poll's compare
    assert page.evaluate("window.sw_notifications.length") == 1

    # Now switch back to coucou: load /live?project=coucou with the page's data-project
    coucou_live = client.get("/live?project=coucou").text
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        coucou_live,
    )
    poll(page)  # and the next poll's compare
    # No new notification: coucou's item was already seen
    assert page.evaluate("window.sw_notifications.length") == 1


def test_all_done_still_notifies_after_a_look_at_another_project(page, serve_between, db_path):
    """F142 review C1347-1: a look at another project between keeps this project's own
    "not done", so its work ending still says "All work done", once."""
    client = serve_between(activity="check-all on main")
    _plan_of(db_path, PROJECT)
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page, '#live-facts[data-all-done="false"]')
    _seen_first_look(page)

    # Since F132 "all done" is the whole factory's on every project's look; a look kept from
    # an older page could still say another project is done, so notify.js must keep each
    # project's own: that look is drawn here
    other_live = client.get("/live?project=other").text
    assert 'data-all-done="false"' in other_live
    other_live = other_live.replace('data-all-done="false"', 'data-all-done="true"')
    _next_look(page, client, other_live)
    poll(page)
    assert page.evaluate("window.sw_notifications.length") == 0

    _plan_of(db_path)  # the runner's next plan: nothing left
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    poll(page)
    assert [n["title"] for n in page.evaluate("window.sw_notifications")] == ["All work done"]


def test_compare_ignores_old_plain_boolean_done(page, serve_between, db_path):
    """A stored notify:seen with done: false (the old shape), then a look with all done:
    no notification and no error."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)

    # Overwrite notify:seen with the old shape (plain boolean done)
    page.evaluate(
        "localStorage.setItem('notify:seen', JSON.stringify({ "
        "ids: [], done: false, at: Date.now() }))"
    )

    # Load a page where all work is done (coucou has no open items after check-all)
    # We need to clear the existing item first
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        metrics.upsert_ticket(conn, project, "f1-20-next", milestone_id=f1, state="done")
    finally:
        conn.close()
    all_done_html = client.get("/live?project=coucou").text
    # Make sure data-all-done is true
    assert 'data-all-done="true"' in all_done_html
    page.evaluate(
        "(html) => { const el = document.querySelector('#live-needs-you'); el.innerHTML = html;"
        " el.dispatchEvent(new Event('htmx:afterSwap', { bubbles: true })); }",
        all_done_html,
    )
    poll(page)
    # No notification and no error (the old shape is handled gracefully)
    assert page.evaluate("window.sw_notifications.length") == 0


def test_new_item_on_other_project_notifies(page, serve_between, db_path):
    """A new item on project B while a page on A is open: one notification."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    # Wait for the first look to store in notify:seen
    page.wait_for_function("localStorage.getItem('notify:seen') !== null", timeout=REFRESH)

    # Add a new item on 'other' project
    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, "other")
        metrics.upsert_owner_item(
            conn,
            other,
            "adr",
            "ADR new-other",
            text="New item on other.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.sw_notifications.length > 0", timeout=REFRESH)
    entry = page.evaluate("window.sw_notifications[0]")
    assert "other:" in entry["title"]
    assert entry["body"] == "New item on other."


def test_fallback_notification_has_onclick_handler(page, serve_between, db_path):
    """f69: when the service worker rejects, the fallback notification has an onclick
    handler so the owner can navigate on tap. Taps the notification notify.js created
    and asserts the page navigates to the item's link."""
    client = serve_between(activity="check-all on main")
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER_REJECTS)
    page.clock.install()
    open_overview(page, client)
    _first_look(page)
    _seen_first_look(page)

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 80",
            text="Fallback navigation test.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)

    assert len(page.evaluate("window.shown")) == 1
    assert "Fallback navigation test." in page.evaluate("window.shown[0].body")
    # Tap the notification notify.js created and verify navigation to the item's link.
    assert page.evaluate("typeof window.shown[0].onclick") == "function"
    page.evaluate("window.shown[0].onclick({})")
    page.wait_for_url(ORIGIN + "/?project=coucou", timeout=REFRESH)  # the decision's link


# --- notification bar (f12-01, ADR 26 item 2) ----------------------------------------------

# A stand-in for the browser's Notification: it records what the page asks and shows.
FAKE_NOTIFICATION_GRANTED = """
window.shown = []; window.asked = 0;
class FakeNotification {
  constructor(title, options) {
    this.title = title;
    this.body = options && options.body;
    this.options = options || {};
    window.shown.push(this);
  }
}
FakeNotification.permission = "granted";
FakeNotification.requestPermission = async () => {
  window.asked += 1; FakeNotification.permission = "granted"; return "granted";
};
window.Notification = FakeNotification;
"""

FAKE_NOTIFICATION_DENIED = """
window.shown = []; window.asked = 0;
class FakeNotification {
  constructor(title, options) { window.shown.push({ title, body: options && options.body }); }
}
FakeNotification.permission = "denied";
FakeNotification.requestPermission = async () => {
  window.asked += 1; FakeNotification.permission = "denied"; return "denied";
};
window.Notification = FakeNotification;
"""


def test_notification_bar_shows_when_permission_is_default(page, client):
    """With permission 'default' and nothing stored, the bar shows."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    assert page.evaluate("localStorage.getItem('notify:asked')") is None


def test_notification_bar_no_thanks_hides_it_and_stays_hidden(page, client):
    """No thanks hides the bar and it stays hidden after a reload."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    page.locator('[data-action="no"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("localStorage.getItem('notify:asked')") == "1"
    # reload: bar should stay hidden
    page.reload()
    bar.wait_for(state="hidden", timeout=REFRESH)


def test_notification_bar_yes_calls_request_permission_once(page, client):
    """Yes calls requestPermission once."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/")
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    page.locator('[data-action="yes"]').click()
    assert page.evaluate("window.asked") == 1
    assert page.evaluate("localStorage.getItem('notify:asked')") == "1"
    bar.wait_for(state="hidden", timeout=REFRESH)


LAN = "http://192.168.1.20:8765"  # how the owner opens the dashboard: plain http, not trusted


def test_notification_bar_shows_steps_on_insecure_origin(page, client):
    """On the LAN address, with Chrome's own Notification (no stand-in: there it answers
    "denied", not "default"), the bar gives the steps with the page's address, and Got it
    hides them for good without answering the question (f12 review, F1 to F3)."""
    page.clock.install()
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=LAN)
    assert page.evaluate("[window.isSecureContext, Notification.permission]") == [False, "denied"]
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    body = bar.locator("[role=body]").text_content()
    assert "can't show notifications yet" in body
    assert "1. open chrome://flags/#unsafely-treat-insecure-origin-as-secure" in body
    assert f"2. paste this address in its box: {LAN}" in body
    assert "3. set it to Enabled and tap Relaunch" in body
    assert bar.locator(".copy-link").count() == 2
    # the question's buttons answer nothing here, so only Got it shows;
    # the two Copy buttons are also visible
    visible = bar.locator("button:visible").all_text_contents()
    assert visible.count("Got it") == 1
    assert visible.count("Copy") == 2
    page.locator('[data-action="got-it"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("localStorage.getItem('notify:steps')") == "1"
    assert page.evaluate("localStorage.getItem('notify:asked')") is None
    page.reload()
    _first_look(page)
    assert bar.is_hidden()


FAKE_CLIPBOARD = """
window.clipboard_received = [];
window.navigator.clipboard = {
  writeText: async (text) => { window.clipboard_received.push(text); }
};
"""


def test_notification_bar_copy_buttons_are_buttons_and_say_copied(page, client):
    """On the LAN address the Copy controls are real buttons that say "Copied"
    after tapping (F6)."""
    page.add_init_script(FAKE_CLIPBOARD)
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=LAN)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    buttons = bar.locator("button.copy-link")
    assert buttons.count() == 2
    assert buttons.nth(0).text_content() == "Copy"
    assert buttons.nth(1).text_content() == "Copy"
    buttons.nth(0).click()
    page.wait_for_function(
        "document.querySelectorAll('button.copy-link')[0].textContent === 'Copied'", timeout=REFRESH
    )
    assert buttons.nth(0).text_content() == "Copied"
    assert buttons.nth(1).text_content() == "Copy"
    assert page.evaluate("window.clipboard_received") == [
        "chrome://flags/#unsafely-treat-insecure-origin-as-secure"
    ]
    buttons.nth(1).click()
    page.wait_for_function(
        "document.querySelectorAll('button.copy-link')[1].textContent === 'Copied'", timeout=REFRESH
    )
    assert buttons.nth(1).text_content() == "Copied"
    assert page.evaluate("window.clipboard_received") == [
        "chrome://flags/#unsafely-treat-insecure-origin-as-secure",
        LAN,
    ]


def test_notification_bar_asks_after_got_it_once_the_address_is_trusted(page, client):
    """Got it on the steps doesn't answer the question: on a secure address it is still asked."""
    page.add_init_script(FAKE_NOTIFICATION)
    page.add_init_script("localStorage.setItem('notify:steps', '1')")
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=ORIGIN)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    assert bar.locator("button:visible").all_text_contents() == ["Yes", "No thanks"]


def test_notification_bar_asks_again_when_the_browser_prompt_was_closed(page, client):
    """Yes, then Chrome's prompt closed without an answer: the bar goes, and comes back on the
    next page, since nothing else can turn notifications on."""
    page.add_init_script(
        FAKE_NOTIFICATION.replace(
            'FakeNotification.permission = "granted"; return "granted"', 'return "default"'
        )
    )
    page.set_viewport_size(DISPLAY)
    open_page(page, client, "/", origin=ORIGIN)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="visible", timeout=REFRESH)
    page.locator('[data-action="yes"]').click()
    bar.wait_for(state="hidden", timeout=REFRESH)
    assert page.evaluate("[window.asked, Notification.permission]") == [1, "default"]
    assert page.evaluate("localStorage.getItem('notify:asked')") is None
    page.reload()
    bar.wait_for(state="visible", timeout=REFRESH)


def test_sw_finds_open_dashboard_tab_on_notification_tap():
    """sw.js uses includeUncontrolled so a tap focuses an open dashboard page and posts the link.
    Also verifies the worker closes the notification (Android) and falls back to openWindow."""
    sw = (STATIC / "sw.js").read_text()
    # Must find all clients, not just controlled ones (Android / background tabs)
    assert "includeUncontrolled" in sw
    # Android keeps a tapped notification otherwise
    assert "event.notification.close()" in sw
    # With a client: focus it, then post the link
    # The worker iterates clients, calls focus(), then postMessage({ link })
    assert sw.index("focus()") < sw.index("postMessage"), "focus must happen before postMessage"
    # Without a client: openWindow is the fallback
    assert "openWindow" in sw
    # openWindow is called only after the client loop (after the first return)
    client_loop = sw.index("for (const client")
    open_window = sw.index("openWindow")
    first_return = sw.index("return;", client_loop)
    assert first_return < open_window, "openWindow must be after the client loop"


FAKE_SERVICE_WORKER_LISTENER = """
window.sw_messages = [];
Object.defineProperty(navigator, 'serviceWorker', {
  value: {
    addEventListener: function(type, handler) {
      if (type === 'message') {
        window._sw_message_handler = handler;
      }
    }
  },
  configurable: true,
  writable: true
});
"""


def test_service_worker_listener_rejects_external_links(page, client):
    """notify.js only accepts postMessage links starting with / and not // (safe vs external).
    External and null links are rejected; a safe local link navigates."""
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.add_init_script(FAKE_SERVICE_WORKER_LISTENER)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    poll(page)

    # External link: should be rejected (no navigation)
    before = page.evaluate("window.location.href")
    page.evaluate("() => window._sw_message_handler({ data: { link: '//evil.com' } })")
    after = page.evaluate("window.location.href")
    assert before == after  # no navigation for external links

    # A backslash after the slash is another host to Chrome: rejected too
    page.evaluate("() => window._sw_message_handler({ data: { link: '/\\\\evil.com' } })")
    assert before == page.evaluate("window.location.href")

    # Null link: should be rejected
    page.evaluate("() => window._sw_message_handler({ data: { link: null } })")
    assert before == page.evaluate("window.location.href")

    # Safe local link: should navigate
    page.evaluate("() => window._sw_message_handler({ data: { link: '/planning/f1' } })")
    page.wait_for_url(ORIGIN + "/planning/f1", timeout=REFRESH)


def test_notification_bar_never_shows_when_permission_granted(page, client):
    """With permission 'granted' the bar never shows."""
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    page.set_viewport_size(DISPLAY)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="hidden", timeout=REFRESH)


def test_notification_bar_never_shows_when_permission_denied(page, client):
    """With permission 'denied' the bar never shows."""
    page.add_init_script(FAKE_NOTIFICATION_DENIED)
    page.set_viewport_size(DISPLAY)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    bar = page.locator("#notify-bar")
    bar.wait_for(state="hidden", timeout=REFRESH)


def test_direct_notification_click_navigates_to_link(page, client, db_path):
    """When a notification is clicked, the dashboard navigates to the link stored in the
    notification data. Taps the notification notify.js created and fails if its onclick
    is removed (f69)."""
    page.add_init_script(FAKE_NOTIFICATION_GRANTED)
    # Force the direct-notification path: service worker available but rejects.
    page.add_init_script(FAKE_SERVICE_WORKER_REJECTS)
    page.clock.install()
    open_page(page, client, "/")
    _first_look(page)
    _seen_first_look(page)

    # Seed a new item so compare() produces a notification.
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        metrics.upsert_owner_item(
            conn,
            project,
            "adr",
            "ADR 90",
            text="Direct click test.",
            created=NOW.isoformat(),
        )
    finally:
        conn.close()
    _next_look(page, client)
    page.wait_for_function("window.shown.length > 0", timeout=REFRESH)

    # Tap the notification notify.js created and assert navigation to the item's link.
    assert page.evaluate("typeof window.shown[0].onclick") == "function"
    page.evaluate("window.shown[0].onclick({})")
    page.wait_for_url(ORIGIN + "/?project=coucou", timeout=REFRESH)  # the decision's link
