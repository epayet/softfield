import json
import os
import re
import sqlite3
from datetime import timedelta
from html import unescape
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import stacks_routes
from runner import config, metrics, stacks
from runner.requests import home_path
from runner.stacks import Result
from tests.factory_dashboard import test_stacks_routes
from tests.factory_dashboard.conftest import (
    NOW,
    ORIGIN,
    PROJECT,
    _at,
    open_page,
    poll,
    requests_until,
    watch_requests,
)
from tests.factory_dashboard.test_stacks_routes import (
    APP,
    HTMX,
    _crashed,
    _register,
    _repo,
    _running,
)
from tests.layout import DISPLAY, PHONE, layout_problems

# The app's fixtures: Docker replaced, and coaster-ranker registered with a `[run]`
docker = test_stacks_routes.docker
app_repo = test_stacks_routes.app_repo


def section(html: str, name: str) -> str:
    """The text of the page's ``<section id="name">``, tags stripped."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


CARDS = (
    ("f2-the-factory-reviews-itself", "The factory reviews itself", "review"),
    ("f3-the-factory-ships-itself", "The factory ships itself", None),
)


def add_run(conn: sqlite3.Connection, project: int, run_dir: str, ago: timedelta, **facts) -> None:
    """A run started ``ago`` with one job in it."""
    run = metrics.upsert_run(conn, project, run_dir, command="run", started=_at(ago), **facts)
    metrics.start_job(
        conn,
        run,
        ticket_id=None,
        milestone_id=None,
        role="developer",
        agent="local-qwen3.6-35b-a3b",
        attempt=1,
        started=_at(ago),
    )


def write_project(conn: sqlite3.Connection) -> None:
    """On top of ``write_fixture``: a project with description and repo, and, as the runner
    writes them, two cards with long keys and no ``started``, and a run of each kind."""
    project = metrics.upsert_project(
        conn,
        PROJECT,
        repo="https://github.com/example/coucou",
        description="A factory dashboard that measures itself.",
    )
    metrics.upsert_milestone(
        conn, project, "f1", status="done", started=_at(timedelta(hours=1))
    )  # one of the few with a start
    for key, title, status in CARDS:
        metrics.upsert_milestone(conn, project, key, title=title, status=status)
    hour = timedelta(hours=1)
    add_run(conn, project, "20261002-070000", 5 * hour, ended=_at(4 * hour), verdict="2 merged")
    add_run(conn, project, "20261002-090000", 3 * hour, heartbeat=_at(2 * hour))  # it died
    add_run(conn, project, "20261002-110000", hour, heartbeat=_at(timedelta(0)))
    metrics.upsert_run(
        conn, project, "20261002-100000", command="run", started=_at(2 * hour), ended=_at(hour)
    )  # nothing to do


@pytest.fixture
def project_client(db_path: Path) -> TestClient:
    """A client over the fixture plus ``write_project``'s rows."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        write_project(conn)
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_project_page_answers_200(project_client):
    resp = project_client.get("/projects/coucou")
    assert resp.status_code == 200


def test_project_shows_description_and_repo(project_client):
    html = project_client.get("/projects/coucou").text
    about = section(html, "about")
    assert "A factory dashboard that measures itself." in about
    assert "https://github.com/example/coucou" in about


def body_rows(html: str, name: str) -> list[list[str]]:
    """Each row of the ``name`` section's table: its cells' text."""
    found = re.search(rf'<section id="{name}".*?</section>', html, re.S)
    assert found, f"no section {name}"
    return [
        [
            " ".join(re.sub(r"<[^>]+>", " ", cell).split())
            for cell in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)
        ]
        for row in re.findall(r"<tr>(.*?)</tr>", found[0], re.S)
    ]


def test_project_shows_milestones_newest_first_with_status(project_client):
    """The last planted first, whichever has a ``started``, each by its short key."""
    html = project_client.get("/projects/coucou").text
    assert body_rows(html, "milestones") == [
        ["F3", "The factory ships itself", "–"],
        ["F2", "The factory reviews itself", "review"],
        ["F1", "The factory measures itself", "done"],
        ["M4", "The web app", "–"],
    ]
    assert "latest" not in section(html, "milestones")  # they are all there


def test_every_link_of_the_projects_lists_opens_its_page(project_client):
    """F440 review: a short key in a card's link answered 404."""
    html = project_client.get("/projects/coucou").text
    links = re.findall(r'href="(/(?:milestones|runs)/[^"]+)"', html)
    assert f"/milestones/{CARDS[0][0]}?project=coucou" in links
    assert len(links) == 4 + 5
    for link in links:
        assert project_client.get(link).status_code == 200, link


def test_project_shows_runs(project_client):
    """The last started first, the running one on top; a run with no job isn't there."""
    html = project_client.get("/projects/coucou").text
    rows = body_rows(html, "runs")
    assert [how for _, how in rows] == ["running", "stopped", "2 merged", "stopped", "stopped"]
    assert [bool(re.fullmatch(r"2 Oct \d\d:00", when)) for when, _ in rows[:3]] == [True] * 3
    links = re.findall(r'href="/runs/([\d-]+)\?project=coucou"', html)
    assert links[:3] == ["20261002-110000", "20261002-090000", "20261002-070000"]
    assert "20261002-100000" not in links
    assert '<a href="/runs?project=coucou">All runs ›</a>' in html


def test_project_page_title_and_breadcrumb_and_topbar(project_client):
    """The title, breadcrumb text/href and top-bar option show the project name."""
    html = project_client.get("/projects/coucou").text
    # Title: ``coucou · Project · SoftField``.
    assert "coucou · Project · SoftField" in html
    # Breadcrumb text and href.
    assert 'href="/projects/coucou?project=coucou">coucou</a>' in html
    # Selected top-bar project option.
    assert '<option value="coucou" selected>coucou</option>' in html


def test_project_with_no_milestones_says_so(db_path):
    """A project with no milestones yet says so."""
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    path = db_path
    conn = metrics.open_db(path)
    try:
        project_id = metrics.upsert_project(conn, "empty")
        metrics.upsert_run(conn, project_id, "20261001-000000")
    finally:
        conn.close()

    app = create_app(path, "empty")
    app.dependency_overrides[get_now] = lambda: datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects/empty").text
    milestones = section(html, "milestones")
    assert "No milestones yet" in milestones


def test_project_with_more_than_10_runs_shows_only_10(db_path):
    """When a project has more than 10 runs, only the newest 10 are displayed."""
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    path = db_path
    conn = metrics.open_db(path)
    try:
        project_id = metrics.upsert_project(conn, "coucou")
        metrics.upsert_milestone(conn, project_id, "f1")
        for i in range(15):
            ago = timedelta(days=15 - i)
            add_run(conn, project_id, f"202609{i + 1:02d}-100000", ago, ended=_at(ago))
        conn.commit()
    finally:
        conn.close()

    app = create_app(path, "coucou")
    app.dependency_overrides[get_now] = lambda: datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects/coucou").text
    # Exactly 10 links in the HTML.
    run_links = re.findall(r'href="/runs/\d{8}-\d{6}\?project=', html)
    assert len(run_links) == 10, f"expected 10 run links, got {len(run_links)}"
    # The oldest run (20260901) must not appear.
    assert "20260901-100000" not in html
    # The newest run (20260915) must appear.
    assert "20260915-100000" in html


def test_unknown_project_is_404(project_client):
    resp = project_client.get("/projects/nonexistent")
    assert resp.status_code == 404


def test_project_page_has_page_plate_with_name(project_client):
    """The project page opens with a page plate carrying the project name."""
    html = project_client.get("/projects/coucou").text
    plate = re.search(r'<div class="page-plate">(.*?)</div>', html, re.S)
    assert plate
    assert "coucou" in plate.group(1)


def test_about_shows_description_and_folder_without_name(project_client):
    """About shows the description and the folder, without repeating the name."""
    html = project_client.get("/projects/coucou").text
    about = section(html, "about")
    assert "A factory dashboard that measures itself." in about
    assert "https://github.com/example/coucou" in about
    # No "Name" label in About (the name is in the page plate).
    assert "Name" not in about


def test_every_panel_of_the_project_page_has_a_heading_plate(project_client):
    """The panels' names are ``h2``, which ``.panel > h2`` draws as a plate, like other pages."""
    html = project_client.get("/projects/coucou").text
    for name, heading in (("about", "About"), ("milestones", "Milestones"), ("runs", "Runs")):
        assert re.search(rf'<section id="{name}" class="panel">\s*<h2>{heading}\b', html), name


def test_the_project_page_fits_a_phone_under_a_low_plate(page, project_client):
    """F440 D1: the plate is at most 72 px high at 390 px, and nothing scrolls sideways."""
    page.set_viewport_size(PHONE)
    open_page(page, project_client, "/projects/coucou")
    page.evaluate("() => document.fonts.ready")
    assert page.locator(".page-plate").bounding_box()["height"] <= 72
    heading = page.locator("#runs > h2")
    assert heading.bounding_box()["width"] >= page.locator("#runs").bounding_box()["width"] - 2
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_milestones_no_all_link_when_exactly_ten(db_path):
    """When there are exactly ten milestones, no 'All milestones' link is shown."""
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    path = db_path
    conn = metrics.open_db(path)
    try:
        project_id = metrics.upsert_project(conn, "tenmilestones")
        for i in range(10):
            metrics.upsert_milestone(
                conn,
                project_id,
                f"m{i + 1}",
                title=f"Milestone {i + 1}",
                status="idea",
                started=_at(timedelta(days=i)),
            )
        conn.commit()
    finally:
        conn.close()

    app = create_app(path, "tenmilestones")
    app.dependency_overrides[get_now] = lambda: datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects/tenmilestones").text
    milestones = section(html, "milestones")
    # Exactly 10 rows.
    milestone_keys = re.findall(r'<td class="id"><a[^>]*>([^<]+)</a></td>', html)
    assert len(milestone_keys) == 10, f"expected 10 milestone rows, got {len(milestone_keys)}"
    # Each row has key, title and status.
    for i in range(1, 11):
        assert f"M{i}" in milestones, f"missing M{i}"
        assert f"Milestone {i}" in milestones, f"missing Milestone {i}"
        assert "idea" in milestones, "missing status idea"
    # No "All milestones" link when there are exactly 10.
    assert "All milestones" not in milestones


def test_milestones_shows_all_link_when_more_than_ten(db_path):
    """When there are more than ten milestones, an 'All milestones \u203a' link is shown."""
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    path = db_path
    conn = metrics.open_db(path)
    try:
        project_id = metrics.upsert_project(conn, "coucou")
        metrics.upsert_milestone(conn, project_id, "f1")
        for i in range(12):
            metrics.upsert_milestone(
                conn,
                project_id,
                f"b{i + 2}",
                title=f"Milestone {i}",
                status="idea",
            )
        conn.commit()
    finally:
        conn.close()

    app = create_app(path, "coucou")
    app.dependency_overrides[get_now] = lambda: datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects/coucou").text
    milestones = section(html, "milestones")
    assert "All milestones" in milestones
    assert "\u203a" in milestones
    assert 'href="/milestones?project=' in html
    # Exactly 10 rows rendered (oldest milestones omitted).
    milestone_keys = re.findall(r'<td class="id"><a[^>]*>([^<]+)</a></td>', html)
    assert len(milestone_keys) == 10, f"expected 10 milestone rows, got {len(milestone_keys)}"
    # The 10 last planted, the last first; F1, B2 and B3 are left out.
    assert milestone_keys == [f"B{i}" for i in range(13, 3, -1)]
    assert "the 10 latest" in milestones


def test_milestone_summaries_falls_back_to_original_key_for_unidentifiable_milestone(db_path):
    """f440-23: a key that is no card's shows as it is."""
    from factory_dashboard.projects_page import milestone_summaries

    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_milestone(conn, metrics.upsert_project(conn, "coucou"), "loose", title="L")
        [first, *_], _ = milestone_summaries(conn, "coucou")
    finally:
        conn.close()
    assert (first.key, first.short, first.title) == ("loose", "LOOSE", "L")


def test_the_running_run_is_first_among_more_than_ten(project_client, db_path):
    """F440 review: ordered by their end, a run with none was last, so the ten left it out."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        for n in range(1, 13):
            ago = timedelta(days=n)
            add_run(conn, project, f"old-{n}", ago, ended=_at(ago), verdict="0 merged")
    finally:
        conn.close()
    rows = body_rows(project_client.get("/projects/coucou").text, "runs")
    assert len(rows) == 10
    assert rows[0][1] == "running"


def test_project_with_no_runs_says_so(db_path):
    """A project with no runs yet says so."""
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    path = db_path
    conn = metrics.open_db(path)
    try:
        project_id = metrics.upsert_project(conn, "noruns")
        metrics.upsert_milestone(conn, project_id, "f1")
    finally:
        conn.close()

    app = create_app(path, "noruns")
    app.dependency_overrides[get_now] = lambda: datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects/noruns").text
    runs = section(html, "runs")
    assert "No runs yet" in runs


def test_project_crumb(project_client):
    """The project crumb area holds exactly one element for the project."""
    html = project_client.get("/projects/coucou").text
    crumbs = re.findall(r'<nav[^>]*class="crumbs"[^>]*>(.*?)</nav>', html, re.S)
    assert len(crumbs) == 1
    elements = re.findall(r"<(a|span)[^>]*>", crumbs[0])
    assert len(elements) == 1


# --- the Projects page (ADR 30 item 6) ------------------------------------------------------


@pytest.fixture
def projects_client(serve, db_path, tmp_path):
    """The fixture's project, a second one first in the order with two ready tickets in its
    repo, and the fixture's live job running in the first."""
    repo = tmp_path / "softfield"
    (repo / ".softfield" / "tasks" / "ready").mkdir(parents=True)
    for name in ("f1-01-a.md", "f1-02-b.md"):
        (repo / ".softfield" / "tasks" / "ready" / name).write_text("x")
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "softfield", repo=str(repo), description="The factory.")
        metrics.set_project_order(conn, ["softfield", PROJECT])
    finally:
        conn.close()
    return serve()


def test_the_projects_come_in_the_owners_order_with_what_waits_in_each(projects_client):
    html = projects_client.get("/projects").text
    order = section(html, "projects-order")
    assert order.index("softfield") < order.index(PROJECT)
    assert "The factory. 2 ready" in order
    assert 'href="/board?project=softfield"' in html
    assert 'aria-current="page"><b>Projects</b>' in html  # lit in the sub menu (F194)
    assert "Send new order" in order and "On its way" not in order


def test_now_names_the_job_running_in_any_project(projects_client):
    now = section(projects_client.get("/projects").text, "projects-now")
    assert now.startswith(f"Now {PROJECT} ·")


def test_an_order_not_taken_yet_shows_as_sent_on_every_row(projects_client, db_path):
    """When a project_order waits, rows show the sent order and each reads "on its way · at the
    runner's next pick"; the script reads the section's data-asked to keep them so (F123 D4)."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        value = json.dumps([PROJECT, "softfield"])
        metrics.add_request(conn, project, "project_order", None, value, NOW.isoformat())
    finally:
        conn.close()
    html = projects_client.get("/projects").text
    order = section(html, "projects-order")
    assert order.index(PROJECT) < order.index("softfield")  # as sent
    rows = re.findall(r'<li class="proj"[^>]*data-key="([^"]*)"', html)
    assert set(rows) == {"coucou", "softfield", "other"}
    assert order.count("on its way · at the runner's next pick") == len(rows)
    assert '<section id="projects-order" class="panel" data-asked="true"' in html


def test_no_order_waiting_shows_no_on_its_way(projects_client):
    """Without a project_order waiting, no row says "on its way"."""
    html = projects_client.get("/projects").text
    order = section(html, "projects-order")
    assert "on its way" not in order


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_projects_page_lays_out_at_phone_and_display_sizes(page, projects_client, size):
    page.set_viewport_size(size)
    open_page(page, projects_client, "/projects")
    page.evaluate("() => document.fonts.ready")
    assert layout_problems(page) == []
    grip = page.locator("#projects-order .grip")
    assert grip.count() > 0
    box = grip.first.bounding_box()
    assert box and box["height"] >= 44
    more = page.locator("#projects-order .more")
    assert more.count() > 0
    box = more.first.bounding_box()
    assert box and box["height"] >= 44


def _projects_three(page, client, db_path):
    """Three projects: travel-companion, softfield, coucou."""
    repo_tc = db_path.parent / "travel-companion"
    repo_tc.mkdir(exist_ok=True)
    repo_cc = db_path.parent / "coucou"
    repo_cc.mkdir(exist_ok=True)
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, "travel-companion", repo=str(repo_tc), description="Travel.")
        metrics.upsert_project(conn, "coucou", repo=str(repo_cc), description="Coucou.")
        metrics.set_project_order(conn, ["travel-companion", "softfield", "coucou"])
    finally:
        conn.close()
    open_page(page, client, "/projects")


def _drag(page, key: str, onto: str, *, below: bool = False) -> None:
    """Drag ``key``'s grip and drop it over the top (or bottom) of ``onto``."""
    page.evaluate(
        """([a, b]) => {
            const box = (k) =>
                document.querySelector(`li.proj[data-key="${k}"]`).getBoundingClientRect();
            const top = Math.min(box(a).top, box(b).top);
            const bottom = Math.max(box(a).bottom, box(b).bottom);
            scrollBy(0, (top + bottom) / 2 - innerHeight / 2);
        }""",
        [key, onto],
    )
    grip = page.locator(f'li.proj[data-key="{key}"] .grip').bounding_box()
    target = page.locator(f'li.proj[data-key="{onto}"]').bounding_box()
    assert grip and target
    page.mouse.move(grip["x"] + grip["width"] / 2, grip["y"] + grip["height"] / 2)
    page.mouse.down()
    y = target["y"] + target["height"] * (0.8 if below else 0.2)
    page.mouse.move(target["x"] + target["width"] / 2, y, steps=8)
    page.mouse.up()


def _menu(page, key: str, move: str) -> None:
    """Move ``key`` with its ⋯ menu."""
    page.locator(f'li.proj[data-key="{key}"] .more').click()
    page.locator(f'#order-sheet [data-move="{move}"]').click()


def _bar(page) -> str | None:
    bar = page.locator("#order-bar")
    return " ".join(bar.locator("p").inner_text().split()) if bar.is_visible() else None


def test_dragging_softfield_above_travel_companion_shows_the_moved_mark(
    page, projects_client, db_path
):
    _projects_three(page, projects_client, db_path)
    _drag(page, "softfield", "travel-companion")
    moved = page.locator('li.proj[data-key="softfield"]')
    assert "moved" in (moved.get_attribute("class") or "").split()
    assert "moved · was #2 · not sent yet" in moved.inner_text()
    assert _bar(page) == "1 project moved. Nothing is sent yet."
    assert page.locator("#order-bar").is_visible()

    # dragging it back removes the mark and hides the bar
    _drag(page, "softfield", "coucou")
    assert (
        "moved"
        not in (page.locator('li.proj[data-key="softfield"]').get_attribute("class") or "").split()
    )
    assert _bar(page) is None


def test_the_menu_top_moves_a_project_to_number_one(page, projects_client, db_path):
    _projects_three(page, projects_client, db_path)
    _menu(page, "softfield", "top")
    assert page.locator('li.proj[data-key="softfield"] .rankno').text_content() == "#1"
    assert (
        "moved"
        in (page.locator('li.proj[data-key="softfield"]').get_attribute("class") or "").split()
    )
    assert (
        "moved · was #2 · not sent yet"
        in page.locator('li.proj[data-key="softfield"]').inner_text()
    )
    assert _bar(page) == "1 project moved. Nothing is sent yet."


def test_cancel_puts_every_project_back_and_sends_nothing(page, projects_client, db_path):
    _projects_three(page, projects_client, db_path)
    _menu(page, "coucou", "top")
    _menu(page, "softfield", "bottom")
    assert _bar(page) == "2 projects moved. Nothing is sent yet."
    page.get_by_role("button", name="Cancel").click()
    assert _bar(page) is None
    keys = page.locator("#rows > li.proj").evaluate_all("rows => rows.map((r) => r.dataset.key)")
    assert keys == ["travel-companion", "softfield", "coucou", "other"]
    assert page.locator("#rows > li.proj .rankno").all_inner_texts() == ["#1", "#2", "#3", "#4"]
    assert page.locator("#rows > li.proj.moved").count() == 0
    assert _sent_orders(db_path) == []


def _sent_orders(db_path) -> list[list[str]]:
    """Every `project_order` posted, oldest first."""
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT value FROM owner_requests WHERE kind = 'project_order' ORDER BY id"
        )
        return [json.loads(r[0]) for r in rows]
    finally:
        conn.close()


def test_send_posts_the_whole_project_order_once_and_projects_show_it_on_its_way(
    page, projects_client, db_path
):
    _projects_three(page, projects_client, db_path)
    _drag(page, "softfield", "travel-companion")
    posts: list[str] = []
    page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    page.get_by_role("button", name="Send new order").click()
    page.locator("#order-bar").wait_for(state="hidden")
    assert posts == [f"{ORIGIN}/requests"]
    assert _sent_orders(db_path) == [["softfield", "travel-companion", "coucou", "other"]]
    ways = page.locator("#rows > li.proj .order-way")
    assert ways.all_inner_texts() == ["on its way · at the runner's next pick"] * 4


def _settle_and_follow(page) -> None:
    """What every 5 s brings: the top bar's poll settles, and the order's follow runs."""
    page.evaluate("document.dispatchEvent(new Event('htmx:afterSettle'))")
    page.evaluate("document.dispatchEvent(new Event('visibilitychange'))")


def test_a_sent_order_stays_on_its_way_until_the_runner_takes_it(page, projects_client, db_path):
    """f123-03: the marks go by themselves once the runner takes the order, not before (the
    page-wide #live-poll settles every 5 s; bug in round 2 cleared them on the first one)."""
    from playwright.sync_api import expect

    _projects_three(page, projects_client, db_path)
    _drag(page, "softfield", "travel-companion")
    page.get_by_role("button", name="Send new order").click()
    page.locator("#order-bar").wait_for(state="hidden")
    ways = page.locator("#rows > li.proj .order-way")
    _settle_and_follow(page)
    page.wait_for_timeout(500)
    assert ways.all_inner_texts() == ["on its way · at the runner's next pick"] * 4
    _project_order_takes(db_path)
    _settle_and_follow(page)
    expect(ways).to_have_count(0, timeout=15_000)
    keys = page.locator("#rows > li.proj").evaluate_all("rows => rows.map((r) => r.dataset.key)")
    assert keys == ["softfield", "travel-companion", "coucou", "other"]  # the order sent
    assert page.locator("#rows > li.proj.sent").count() == 0
    assert page.locator("#rows > li.proj > .grip").count() == 4  # the new section is set up


def test_a_move_not_sent_is_never_redrawn_and_an_idle_page_asks_nothing(
    page, projects_client, db_path
):
    _projects_three(page, projects_client, db_path)
    gets: list[str] = []
    asks = f"{ORIGIN}/projects"
    page.on("request", lambda r: gets.append(r.url) if r.url.startswith(asks) else None)
    _settle_and_follow(page)
    page.wait_for_timeout(300)
    assert gets == []  # no order sent: nothing asked
    _drag(page, "softfield", "travel-companion")
    page.get_by_role("button", name="Send new order").click()
    page.locator("#order-bar").wait_for(state="hidden")
    _menu(page, "coucou", "top")
    _settle_and_follow(page)
    page.wait_for_timeout(300)
    assert gets == []  # moved and not sent: not redrawn
    assert _bar(page) == "1 project moved. Nothing is sent yet."


def test_with_an_order_waiting_a_project_is_dragged_and_sent_again(page, projects_client, db_path):
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        value = json.dumps(["travel-companion", "softfield", "coucou", "other"])
        metrics.add_request(conn, project, "project_order", None, value, NOW.isoformat())
    finally:
        conn.close()
    _projects_three(page, projects_client, db_path)
    _drag(page, "softfield", "travel-companion")
    assert _bar(page) == "1 project moved. Nothing is sent yet."
    page.get_by_role("button", name="Send new order").click()
    page.locator("#order-bar").wait_for(state="hidden")
    assert _sent_orders(db_path)[-1] == ["softfield", "travel-companion", "coucou", "other"]
    assert len(_sent_orders(db_path)) == 2


def test_the_page_has_no_input_type_number(projects_client):
    html = projects_client.get("/projects").text
    assert 'type="number"' not in html


# --- starting a project from the page (F122 D6, .softfield/cards/f122-mockup/projects-new.html) --


def _setting_up(db_path, tmp_path, name="ducks") -> int:
    """A project the runner registered from a `new_project` request: paused `setting up`."""
    (tmp_path / name).mkdir()
    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.upsert_project(conn, name, repo=str(tmp_path / name))
        metrics.set_project_paused(conn, name, metrics.SETTING_UP)
        conn.commit()
    finally:
        conn.close()
    return project_id


def _series_b(tmp_path, name="ducks") -> None:
    """The project's own card letters, as `init` writes them (F133 D3)."""
    (tmp_path / name / ".softfield").mkdir()
    (tmp_path / name / ".softfield/project.toml").write_text('[project]\nseries = "b"\n')


def lit(row: str) -> list[str]:
    """The stations lit (``here``) in a plate's line of four."""
    return re.findall(r'<span class="st here">([^<]*)</span>', row)


def test_the_start_panel_asks_the_idea_name_built_with_and_app_and_says_where(
    projects_client, db_path
):
    html = projects_client.get("/projects").text
    start = re.search(r'<section id="projects-start".*?</section>', html, re.S)
    assert start, "no Start a project panel"
    panel = start.group(0)
    assert 'hx-post="/requests"' in panel
    assert '<input type="hidden" name="kind" value="new_project">' in panel
    assert f'<input type="hidden" name="project" value="{PROJECT}">' in panel
    assert '<textarea name="idea"' in panel
    assert '<input type="text" name="name"' in panel
    assert '<input type="text" name="built_with"' in panel
    assert '<input type="checkbox" name="app" checked>' in panel
    root = home_path(config.projects_root(db_path))  # `~/…` for a folder in the home
    assert f'data-root="{root}" data-taken="' in panel and f'">{root}/</span>' in panel
    assert home_path(Path.home() / "code" / "x") == "~/code/x"
    assert "A new project is set up on its computer" not in html


def test_the_start_slip_is_hidden_under_start_it_with_the_request_line_as_its_words(
    projects_client,
):
    """F360 D1: the slip waits hidden in the form, with its tag, the four setup stations, then
    ``#start-sent`` (the form's htmx target, so the request line lands inside it) and links."""
    html = projects_client.get("/projects").text
    slip = re.search(r'<div id="start-slip" class="slip-wrap" hidden>(.*?)</form>', html, re.S)
    assert slip, "no hidden start slip in the form"
    parts = re.findall(r'class="(slip-tag|stations|words|slip-links)"', slip.group(1))
    assert parts == ["slip-tag", "stations", "words", "slip-links"]
    assert '<div id="start-sent" class="words">' in slip.group(1)
    assert re.findall(r'<span class="st">([^<]*)</span>', slip.group(1)) == [
        "Asked",
        "Set up by the lead",
        "ADR 00 for you",
        "In the factory",
    ]


def test_a_waiting_new_project_draws_its_plate_on_its_way_until_the_runner_takes_it(
    projects_client, db_path
):
    idea = "Note the birds from the balcony, with the date and a photo."
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        value = json.dumps({"name": "bird-log", "idea": idea, "built_with": "", "app": True})
        request = metrics.add_request(conn, project, "new_project", None, value, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    html = projects_client.get("/projects").text
    match = re.search(r'<li class="proj-asked">(.*?)</li>', html, re.S)
    assert match, "no waiting plate"
    row = match.group(1)
    assert "way-plate" in row
    assert words(row) == (
        f"bird-log {idea} Asked Set up by the lead ADR 00 for you In the factory"
        " On its way: the runner makes its folder at its next pick"
    )
    assert lit(row) == ["Asked"]
    assert "<input" not in row  # no place to change
    assert html.index('<li class="proj-asked">') < html.index(
        '<li class="proj"'
    )  # before the first
    assert "bird-log" in section(html, "projects-order")
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE owner_requests SET done = ? WHERE id = ?", (NOW.isoformat(), request))
        conn.commit()
    finally:
        conn.close()
    after = section(projects_client.get("/projects").text, "projects-order")
    assert "bird-log" not in after and "On its way" not in after


def test_a_project_being_set_up_stays_first_while_an_order_sent_without_it_waits(
    projects_client, db_path, tmp_path
):
    """F275 D2: the page draws the waiting order as the runner will take it."""
    _setting_up(db_path, tmp_path)
    sent = [PROJECT, "softfield"]
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_order(conn, ["ducks", "softfield", PROJECT])
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        value = json.dumps(sent)
        metrics.add_request(conn, project, "project_order", None, value, NOW.isoformat())
    finally:
        conn.close()
    drawn = re.findall(
        r'<li class="proj"[^>]*data-key="([^"]*)"', projects_client.get("/projects").text
    )
    assert drawn == ["ducks", PROJECT, "softfield", "other"]
    _project_order_takes(db_path)
    conn = metrics.open_db(db_path)
    try:
        assert [p.name for p in metrics.projects_in_order(conn)] == drawn
    finally:
        conn.close()


def test_a_project_set_up_by_the_lead_lights_that_station_and_links_to_m1(
    projects_client, db_path, tmp_path
):
    project_id = _setting_up(db_path, tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.queue_job(conn, project_id, "setup", "m1", "new project", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    row = plate(projects_client.get("/projects").text, "ducks")
    assert lit(row) == ["Set up by the lead"]
    assert '<span class="st past">Asked</span>' in row
    assert 'href="/planning/m1?project=ducks">Answer on its first card →</a>' in row
    assert "/board?project=ducks" not in row and 'href="/?project=ducks"' not in row


def test_a_setting_up_projects_pages_name_and_link_its_first_card_in_its_series(
    projects_client, db_path, tmp_path
):
    """F133 D3: the plate and the strip say B1 for a project whose series is b."""
    project_id = _setting_up(db_path, tmp_path)
    _series_b(tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.queue_job(conn, project_id, "setup", "b1", "new project", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    row = plate(projects_client.get("/projects").text, "ducks")
    assert 'href="/planning/b1?project=ducks">Answer on its first card →</a>' in row
    strip = _strip(projects_client.get("/planning?project=ducks").text)
    assert 'href="/planning/b1?project=ducks">B1 →</a>' in strip
    assert "The lead is setting it up. Its answer comes on B1" in words(strip)
    assert "M1" not in words(strip)


def test_a_project_whose_adr_00_waits_lights_adr_00_for_you(
    projects_client, db_path, tmp_path, monkeypatch
):
    """After the setup job's reply its row is done, and M1's thread with ADR 00 waits on the
    desk (one item, as `test_a_crashed_app_and_desk_items_are_two_lines_counted_once` stands
    it in)."""
    from factory_dashboard import planning

    project_id = _setting_up(db_path, tmp_path)
    conn = metrics.open_db(db_path)
    try:
        job = metrics.queue_job(conn, project_id, "setup", "m1", "new project", NOW.isoformat())
        metrics.finish_queued(conn, job, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setattr(planning, "desk", lambda conn, name, now: ["m1"] if name == "ducks" else [])
    monkeypatch.setattr(planning, "waiting_for_you", lambda items: items)
    row = plate(projects_client.get("/projects").text, "ducks")
    assert lit(row) == ["ADR 00 for you"]
    past = re.findall(r'<span class="st past">([^<]*)</span>', row)
    assert past == ["Asked", "Set up by the lead"]
    assert 'href="/planning/m1?project=ducks"' in row


def _strip(html: str) -> str:
    match = re.search(r'<section id="setup-strip".*?</section>', html, re.S)
    return match.group(0) if match else ""


def test_a_project_being_set_up_says_so_on_its_other_pages_with_what_is_next(
    projects_client, db_path, tmp_path, monkeypatch
):
    """bug-67: Planning and M1's thread carry the plate's line at the top, the same station lit,
    and one line on what's next; the Projects page keeps it on the plate only."""
    from factory_dashboard import planning

    project_id = _setting_up(db_path, tmp_path)
    conn = metrics.open_db(db_path)
    try:
        job = metrics.queue_job(conn, project_id, "setup", "m1", "new project", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    for path in ("/planning?project=ducks", "/planning/m1?project=ducks"):
        strip = _strip(projects_client.get(path).text)
        assert lit(strip) == ["Set up by the lead"], path
        assert "The lead is setting it up. Its answer comes on M1" in words(strip)
        assert 'href="/planning/m1?project=ducks"' in strip
    assert not _strip(projects_client.get("/projects").text)
    conn = metrics.open_db(db_path)
    try:
        metrics.finish_queued(conn, job, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    monkeypatch.setattr(planning, "desk", lambda conn, name, now: ["m1"] if name == "ducks" else [])
    monkeypatch.setattr(planning, "waiting_for_you", lambda items: items)
    strip = _strip(projects_client.get("/planning?project=ducks").text)
    assert lit(strip) == ["ADR 00 for you"]
    assert "Next: read ADR 00 on M1 and approve it. Then the lead plans M1" in words(strip)


def test_a_project_in_the_factory_has_no_setup_strip(projects_client):
    assert not _strip(projects_client.get("/planning?project=softfield").text)


def test_a_live_projects_plate_has_no_stations_and_keeps_board_and_overview(projects_client):
    row = plate(projects_client.get("/projects").text, "softfield")
    assert "stations" not in row and "Answer on its first card" not in row
    assert 'href="/board?project=softfield">Board</a>' in row
    assert 'href="/?project=softfield">Overview</a>' in row


def test_start_it_is_off_for_a_name_whose_folder_exists_and_says_why(page, projects_client):
    """bug-68 (the owner, 2026-11-19): Start it makes new projects only. A name whose folder
    is taken (here a live project's) turns it off with a line, before it is pressed."""
    open_page(page, projects_client, "/projects")
    root = page.locator("#goes-in").get_attribute("data-root")
    start = page.get_by_role("button", name="Start it")
    warning = page.locator("#name-taken")
    page.get_by_label("The idea").fill("Another factory.")
    page.get_by_label("Name").fill("SoftField")
    assert page.locator("#goes-in").inner_text() == f"{root}/softfield"
    assert start.is_disabled()
    assert warning.inner_text() == (
        f"{root}/softfield already exists. Start it makes new projects only: pick another name."
    )
    page.get_by_label("Name").fill("softfield two")
    assert page.locator("#goes-in").inner_text() == f"{root}/softfield-two"
    assert start.is_enabled() and warning.is_hidden()


def test_start_it_sends_the_forms_json_and_shows_the_plate_at_once(page, projects_client, db_path):
    open_page(page, projects_client, "/projects")
    root = page.locator("#goes-in").get_attribute("data-root")
    page.get_by_label("The idea").fill("A tiny app for the birds on the balcony.")
    page.get_by_label("Name").fill("bird-log")
    assert page.locator("#goes-in").inner_text() == f"{root}/bird-log"
    page.get_by_role("button", name="Start it").click()
    plate_ = page.locator("#projects-order .proj-asked")
    plate_.get_by_text("On its way: the runner makes its folder at its next pick").wait_for()
    assert plate_.count() == 1, "expected exactly one plate"
    # The plate is prepended: the first child of #projects-order .rank (before project rows)
    assert plate_.evaluate("el => el === el.parentElement.firstElementChild")
    assert plate_.locator(".name").inner_text() == "bird-log"
    assert page.get_by_label("The idea").is_disabled()
    page.locator("#start-sent").get_by_text("Asked").wait_for()
    # F360 D1: the dashed slip under Start it, at step 1, the request line as its words
    slip = page.locator("#start-slip .slip.way")
    assert slip.is_visible()
    assert slip.locator(".slip-tag").inner_text().lower() == "sent · bird-log"
    assert slip.locator(".st.here").inner_text().lower() == "asked"
    assert "On its way: the runner makes its folder" in slip.inner_text()
    assert slip.locator("#start-sent").count() == 1
    # the form is disabled (fields and button)
    assert page.get_by_label("The idea").is_disabled()
    assert page.get_by_label("Name").is_disabled()
    assert page.get_by_label("Built with").is_disabled()
    assert page.get_by_role("button", name="Start it").is_disabled()
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT kind, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r[0], json.loads(r[1])) for r in rows] == [
        (
            "new_project",
            {
                "name": "bird-log",
                "idea": "A tiny app for the birds on the balcony.",
                "built_with": "",
                "app": True,
            },
        )
    ]


def test_the_start_form_htmx_listeners_guard_on_their_own_target(page, projects_client):
    """bug-68 (2026-11-19): the start form's htmx listeners must act only on the form's
    own request, so polling from the request partial inside #start-sent doesn't bubble up
    and append duplicate plates (the order form's listeners already have this guard).

    A poll's request events are fired on an element inside #start-sent and bubble through
    the form: they must leave its parameters, the plates and the fields alone."""
    open_page(page, projects_client, "/projects")
    parameters = page.evaluate("""() => {
        const poll = document.createElement('div');
        document.getElementById('start-sent').append(poll);
        const fire = (name) => {
            const detail = {parameters: {}};
            poll.dispatchEvent(new CustomEvent(name, {bubbles: true, detail}));
            return detail.parameters;
        };
        fire('htmx:beforeRequest');
        return fire('htmx:configRequest');
    }""")
    assert parameters == {}
    assert page.locator("#projects-order .proj-asked").count() == 0
    assert page.get_by_label("The idea").is_enabled()


def _start_bird_log(page, client) -> None:
    open_page(page, client, "/projects")
    page.get_by_label("The idea").fill("A tiny app for the birds on the balcony.")
    page.get_by_label("Name").fill("bird-log")
    page.get_by_role("button", name="Start it").click()
    page.locator("#start-sent").get_by_text("Asked").wait_for()


def _new_project_takes(db_path, tmp_path, *, started: bool) -> None:
    """Take the open ``new_project`` request as the runner does: register bird-log "setting
    up" and answer with its real words (request 2153's), or refuse as a taken folder does."""
    if started:
        _setting_up(db_path, tmp_path, "bird-log")
        _series_b(tmp_path, "bird-log")
        result = "set up in ~/projects/bird-log; its setup comes on B1's thread"
    else:
        result = f"{tmp_path}/bird-log is a project already: `softfield doctor` says what"
    conn = metrics.open_db(db_path)
    try:
        (request_id,) = conn.execute(
            "SELECT id FROM owner_requests WHERE kind = 'new_project' AND done IS NULL"
        ).fetchone()
        assert metrics.finish_request(conn, request_id, NOW.isoformat(), result)
        conn.commit()
    finally:
        conn.close()


def test_a_start_the_runner_takes_reads_started_redraws_the_list_and_empties_the_form(
    page, projects_client, db_path, tmp_path
):
    """F360 D2: the request's own poll brings the runner's lowercase "set up in …" line; the
    slip reads "Started · bird-log" at step 2 with its first card, the list shows its real
    plate (no dashed one left), and the form is empty and open."""
    from playwright.sync_api import expect

    _start_bird_log(page, projects_client)
    _new_project_takes(db_path, tmp_path, started=True)
    slip = page.locator("#start-slip .slip")
    expect(slip).to_have_class(re.compile(r"\bstarted\b"), timeout=15_000)
    expect(slip.locator(".slip-tag")).to_have_text(re.compile("Started · bird-log", re.I))
    expect(slip.locator(".st.here")).to_have_text(re.compile("Set up by the lead", re.I))
    expect(slip).to_contain_text("set up in ~/projects/bird-log")
    expect(slip.get_by_role("link", name="Answer on its first card →")).to_have_attribute(
        "href", "/planning/b1?project=bird-log"
    )
    expect(page.locator('#projects-order li.proj[data-key="bird-log"]')).to_have_count(1)
    expect(page.locator("#projects-order .proj-asked")).to_have_count(0)
    expect(page.get_by_label("The idea")).to_have_value("")
    expect(page.get_by_label("Name")).to_have_value("")
    expect(page.get_by_label("The idea")).to_be_enabled()
    expect(page.get_by_role("button", name="Start it")).to_be_enabled()
    expect(page.get_by_label("It's an app I open in a browser")).to_be_checked()


def test_a_start_with_an_order_held_unsent_reads_started_and_keeps_the_moves(
    page, projects_client, db_path, tmp_path
):
    """F360 D2: with moves not sent, the list isn't redrawn (it would lose them), yet the slip
    still finds the new project from the page as the dashboard draws it."""
    from playwright.sync_api import expect

    _start_bird_log(page, projects_client)
    _menu(page, "softfield", "bottom")
    _new_project_takes(db_path, tmp_path, started=True)
    slip = page.locator("#start-slip .slip")
    expect(slip).to_have_class(re.compile(r"\bstarted\b"), timeout=15_000)
    expect(page.locator("#order-bar")).to_be_visible()
    expect(page.locator('.proj[data-key="softfield"] .rankno')).to_have_text("#3")
    expect(page.locator('#projects-order li.proj[data-key="bird-log"]')).to_have_count(0)


def test_a_start_the_runner_refuses_reads_not_started_with_its_words_and_keeps_the_form(
    page, projects_client, db_path, tmp_path
):
    """F360 D3: no new project in the list: "Not started", the runner's words, the fail edge,
    and the form open again with the owner's words kept."""
    from playwright.sync_api import expect

    _start_bird_log(page, projects_client)
    _new_project_takes(db_path, tmp_path, started=False)
    slip = page.locator("#start-slip .slip")
    expect(slip).to_have_class(re.compile(r"\bfail\b"), timeout=15_000)
    expect(slip.locator(".slip-tag")).to_have_text(re.compile("Not started", re.I))
    expect(slip).to_contain_text("is a project already")
    expect(slip.locator(".stations")).to_be_hidden()
    expect(page.get_by_label("The idea")).to_be_enabled()
    expect(page.get_by_label("The idea")).to_have_value("A tiny app for the birds on the balcony.")
    expect(page.get_by_label("Name")).to_have_value("bird-log")


def test_the_projects_template_has_no_inline_script():
    """F347: the page's own script lives in projects.js, loaded after order.js."""
    template = (
        Path(__file__).resolve().parents[2] / "factory_dashboard" / "templates" / "projects.html"
    ).read_text()
    assert "<script>" not in template
    assert re.findall(r"<script src=\"\{\{ static\('([\w.]+)'\) \}\}\"", template) == [
        "order.js",
        "projects.js",
    ]


# --- each plate's app (F239 D6, f239-05) -----------------------------------------------------


def plate(html: str, name: str) -> str:
    """The HTML of project ``name``'s plate on the Projects page."""
    key = re.escape(name)
    match = re.search(rf'<li class="proj[^"]*"[^>]*data-key="{key}"[^>]*>(.*?)</li>', html, re.S)
    assert match, f"no plate for {name}"
    return match.group(1)


def words(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def plant_of(html: str, button: str) -> dict[str, str]:
    """The ``hx-vals`` of the plant button whose text is ``button``, read as htmx reads it."""
    match = re.search(rf"hx-vals='([^']*)'[^>]*>{re.escape(button)}</button>", html)
    assert match, f"no button {button!r}"
    found: dict[str, str] = json.loads(match.group(1))
    return found


def test_a_running_app_shows_running_stop_open_and_logs(projects_client, docker, app_repo):
    docker.ps = _running()
    row = plate(projects_client.get("/projects").text, APP)
    assert "App Running" in words(row)
    assert f'hx-post="/projects/{APP}/stop"' in row
    assert f'hx-post="/projects/{APP}/run"' not in row
    # the page's host, the main service's published port, `[run]`'s path ("/" by default)
    assert '<a class="btn go" href="http://127.0.0.1:8123/" target="_blank" rel="noopener">' in row
    assert "Logs ▸" in row
    assert 'aria-expanded="false"' in row
    assert "Plant and ask" not in row


def test_open_follows_the_run_tables_path(projects_client, docker, app_repo):
    toml = app_repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text() + 'path = "/app/"\n', encoding="utf-8")
    docker.ps = _running()
    row = plate(projects_client.get("/projects").text, APP)
    assert 'href="http://127.0.0.1:8123/app/"' in row


def test_a_stopped_app_shows_stopped_and_run_without_open(projects_client, docker, app_repo):
    docker.ps = ""  # no containers
    row = plate(projects_client.get("/projects").text, APP)
    assert "App Stopped" in words(row)
    assert f'hx-post="/projects/{APP}/run"' in row
    assert f'hx-post="/projects/{APP}/stop"' not in row
    assert "Open" not in row
    assert "Plant and ask" not in row


def test_a_crashed_app_shows_why_run_logs_and_a_fix_plant(projects_client, docker, app_repo):
    docker.ps = _crashed()
    row = plate(projects_client.get("/projects").text, APP)
    text = words(row)
    assert "App Crashed" in text
    assert f"{APP}-web-1: Exited (1) 3 minutes ago" in text  # `state`'s detail
    assert 'class="app-row broken"' in row
    assert f'hx-post="/projects/{APP}/run"' in row
    assert f'hx-post="/projects/{APP}/stop"' not in row
    assert "Open" not in row
    assert "Logs" in text
    plant = plant_of(row, "Plant and ask the lead to fix it")
    assert plant["kind"] == "plant" and plant["project"] == APP
    assert json.loads(plant["value"])["text"].startswith(f"{APP}'s app crashed")
    assert json.loads(plant["value"])["ask"] is True


@pytest.fixture
def crashed_project(projects_client, docker, app_repo, db_path, tmp_path, monkeypatch):
    """A project with a stack whose app is crashed."""
    _register(db_path, APP, app_repo)
    docker.ps = _crashed()
    return projects_client


def test_a_crashed_project_adds_its_line_to_needs_you(crashed_project):
    """A crashed project adds its line to the Needs you panel."""
    html = crashed_project.get("/projects").text
    needs_you = section(html, "projects-needs-you")
    assert "coaster-ranker" in needs_you
    assert "app crashed" in needs_you
    assert "Logs" in needs_you
    # The count includes both desk items and the crashed project.
    assert "in all" in needs_you


def test_a_crashed_app_and_desk_items_are_two_lines_counted_once(crashed_project, monkeypatch):
    """A project with desk items and a crashed app shows both lines, once each; the first draft
    drew its desk line twice and hid the crash."""
    from factory_dashboard import planning

    monkeypatch.setattr(planning, "desk", lambda conn, name, now: ["a", "b"] if name == APP else [])
    monkeypatch.setattr(planning, "waiting_for_you", lambda items: items)
    needs_you = section(crashed_project.get("/projects").text, "projects-needs-you")
    assert needs_you.count(f"{APP} 's app crashed") == 1  # `section` spaces out the link
    assert needs_you.count(f"{APP} · 2 items on the Planning desk") == 1
    assert "3 in all" in needs_you


def test_needs_you_shows_even_with_no_desk_items(crashed_project, db_path):
    """The Needs you panel shows when there are no items on any desk, only a crashed app."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute("DELETE FROM owner_requests")
        conn.commit()
    finally:
        conn.close()
    html = crashed_project.get("/projects").text
    needs_you = section(html, "projects-needs-you")
    assert "coaster-ranker" in needs_you
    assert "app crashed" in needs_you


def test_running_or_stopped_adds_no_needs_you_line(projects_client, docker, app_repo, db_path):
    """A running or stopped project adds no line to Needs you."""
    _register(db_path, APP, app_repo)
    docker.ps = _running()
    html = projects_client.get("/projects").text
    needs_you = section(html, "projects-needs-you")
    assert "coaster-ranker" not in needs_you
    docker.ps = ""  # stopped
    html = projects_client.get("/projects").text
    needs_you = section(html, "projects-needs-you")
    assert "coaster-ranker" not in needs_you


@pytest.fixture
def update_failed(docker, monkeypatch):
    """`state` as it reads a failed update's result file (runner/stacks.py's tests cover that)."""
    tail = "Step 4/9 : RUN pip install\nERROR: no matching distribution for nope==9"
    failed = stacks.StackState(
        stacks.UPDATE_FAILED, 8123, "2026-11-12T14:02:00+00:00", tail, "a8c3fae1d2b4c5e6"
    )
    monkeypatch.setattr(stacks, "state", lambda stack: failed)
    docker.logs = "".join(f"web-1  | line {n}\n" for n in range(1, 31))
    return failed


def test_a_failed_update_shows_its_commit_and_the_fix_plant(
    projects_client, docker, app_repo, update_failed
):
    row = plate(projects_client.get("/projects").text, APP)
    text = words(row)
    assert "App Update failed" in text
    assert "ERROR: no matching distribution for nope==9 · main a8c3fae" in text
    assert "Step 4/9" not in text  # only the build output's last line on the row
    assert "Plant and ask the lead to fix it" in text


def test_the_fix_plant_holds_the_project_the_commit_and_the_last_30_log_lines(
    projects_client, docker, app_repo, update_failed, db_path
):
    plant = plant_of(
        plate(projects_client.get("/projects").text, APP), "Plant and ask the lead to fix it"
    )
    value = json.loads(plant["value"])
    assert value["ask"] is True
    head, detail, logs = value["text"].split("\n\n")
    assert head == (
        f"{APP}'s app didn't update at 2026-11-12T14:02:00+00:00 on main a8c3fae1d2b4c5e6:"
        " find out why and fix it"
    )
    assert detail == update_failed.detail
    assert logs.splitlines()[0] == logs.splitlines()[-1] == "```"
    assert logs.splitlines()[1:-1] == [f"web-1  | line {n}" for n in range(1, 31)]
    assert next(c for c in docker.calls if "logs" in c)[-2:] == ["--tail", "30"]
    # posted as the button posts it, it is the Plant box's request
    response = projects_client.post("/requests", data=plant, headers=HTMX)
    assert response.status_code == 200
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT kind, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r[0], json.loads(r[1])) for r in rows] == [("plant", value)]


def test_a_project_without_run_offers_a_stack_plant_and_no_run(
    projects_client, docker, db_path, tmp_path
):
    _register(db_path, APP, _repo(tmp_path / "Coaster Ranker", run=False))
    row = plate(projects_client.get("/projects").text, APP)
    assert "No stack yet: the factory can't run it." in words(row)
    assert f'/projects/{APP}/run"' not in row and "Logs" not in row
    plant = plant_of(row, "Plant and ask the lead for a stack")
    assert plant["kind"] == "plant" and plant["project"] == APP
    assert json.loads(plant["value"]) == {
        "text": f"Give {APP} a Docker Compose stack the Projects page can run"
        " (ADR 46; what it needs: runner/instructions/run-stack.md)",
        "ask": True,
        "from": "projects",
    }
    assert docker.calls == []  # no stack, no Docker


def test_a_setting_up_project_shows_no_stack_row(projects_client, db_path, tmp_path):
    """A project without [run] that is setting up shows neither 'No stack yet' nor the plant
    button (F361 D1)."""
    _register(db_path, APP, _repo(tmp_path / "Coaster Ranker", run=False))
    metrics.set_project_paused(metrics.open_db(db_path), APP, metrics.SETTING_UP)
    row = plate(projects_client.get("/projects").text, APP)
    assert "No stack yet" not in words(row)
    assert "Plant and ask the lead for a stack" not in row


def test_a_project_shows_stack_row_again_once_setup_ends(projects_client, db_path, tmp_path):
    """The same project, once no longer setting up (paused cleared), shows the row and the
    button again (F361 D1)."""
    _register(db_path, APP, _repo(tmp_path / "Coaster Ranker", run=False))
    conn = metrics.open_db(db_path)
    metrics.set_project_paused(conn, APP, metrics.SETTING_UP)
    conn.commit()
    conn.close()
    # while setting up: no row
    row = plate(projects_client.get("/projects").text, APP)
    assert "No stack yet" not in words(row)
    # after setup ends: the row and button return
    conn = metrics.open_db(db_path)
    metrics.set_project_paused(conn, APP, None)
    conn.commit()
    conn.close()
    row = plate(projects_client.get("/projects").text, APP)
    assert "No stack yet: the factory can't run it." in words(row)
    plant = plant_of(row, "Plant and ask the lead for a stack")
    assert plant["kind"] == "plant" and plant["project"] == APP


def test_a_setting_up_project_with_stack_plant_on_its_way_shows_no_way_row(
    projects_client, db_path, tmp_path
):
    """A setting-up project with an earlier stack plant on its way shows no 'on its way'
    stack row either (F361 D1)."""
    _register(db_path, APP, _repo(tmp_path / "Coaster Ranker", run=False))
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_paused(conn, APP, metrics.SETTING_UP)
        project_id = metrics.find_project(conn, APP)
        assert project_id is not None
        stack_plant = stacks_routes.plant_value(stacks_routes.STACK_PLANT.format(name=APP))
        metrics.add_request(conn, project_id, "plant", None, stack_plant, NOW.isoformat())
        row = plate(projects_client.get("/projects").text, APP)
        assert "No stack yet" not in words(row)
        assert "way-row" not in row
        # once setup ends, the same plant shows on its way: the fixture is the real shape
        metrics.set_project_paused(conn, APP, None)
    finally:
        conn.close()
    assert "way-row" in plate(projects_client.get("/projects").text, APP)


# --- F284 D6: busy app row on /projects --------------------------------------------------------


def test_a_busy_starting_row_says_starting_with_doing_elapsed_and_trigger(
    projects_client, docker, app_repo, tmp_path, monkeypatch
):
    """A busy app's row on /projects says 'Starting', shows 'Building the image' and its
    elapsed time, has no Run or Stop button, and carries the 5 s trigger (Done when 1)."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "start", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    row = plate(projects_client.get("/projects").text, APP)
    text = words(row)
    assert "busy" in row
    assert "Starting" in text
    assert "Building the image" in text
    assert "hx-get=" in row
    assert "every 5s" in row
    assert "window.liveIdle()" in row
    # no Run or Stop while busy
    assert f'/projects/{APP}/run"' not in row
    assert f'/projects/{APP}/stop"' not in row
    # Logs stays, closed until pressed
    assert f'aria-controls="tail-{APP}" aria-expanded="false">Logs ▸' in row


def test_a_running_row_carries_no_trigger(projects_client, docker, app_repo):
    """A running app's row carries no trigger (Done when 2), and its closed logs box asks for
    nothing (D7: its trigger reads ``hidden``)."""
    docker.ps = _running()
    plate_text = plate(projects_client.get("/projects").text, APP)
    row_start = plate_text.index('<div class="app-row running"')
    row_tag = plate_text[row_start : plate_text.index(">", row_start) + 1]
    assert "hx-trigger" not in row_tag
    assert "hx-get=" not in row_tag
    assert f'<div class="tail" id="tail-{APP}" hidden>' in plate_text
    trigger = (
        "tail-open, every 5s "
        "[!document.hidden &amp;&amp; !this.closest('.tail').hidden "
        "&amp;&amp; (!getSelection()?.rangeCount "
        "|| !this.closest('.tail').contains(getSelection()?.getRangeAt(0)"
        "?.commonAncestorContainer))]"
    )
    assert f'hx-trigger="{trigger}"' in plate_text


def _busy(app_repo, doing: str = "start", build: str = "") -> stacks.Stack:
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": doing, "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    stack.build_log.write_text(build, encoding="utf-8")
    return stack


def test_logs_open_and_close_in_the_plate_and_stay_open_through_the_rows_refresh(
    page, projects_client, docker, app_repo
):
    """D7 in the browser: Logs opens the box under the row with the build's and the app's lines,
    the busy row's own refresh keeps one box, still open, and a second press closes it."""
    from playwright.sync_api import expect

    docker.ps = _running()
    docker.logs = "web-1 | Uvicorn running"
    stack = _busy(app_repo, build="#7 [web 4/5] RUN pip install\n")
    page.clock.install()
    open_page(page, projects_client, "/projects")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    box = page.locator(f"#tail-{APP}")
    expect(box).to_be_hidden()
    logs.click()
    expect(logs).to_have_attribute("aria-expanded", "true")
    expect(logs).to_have_text("Logs ▾")
    expect(box.locator("pre")).to_contain_text("#7 [web 4/5] RUN pip install")
    expect(box.locator("pre")).to_contain_text("web-1 | Uvicorn running")
    expect(box.locator("pre pre")).to_have_count(0)  # the lines alone, not a page
    # the page's own "It's an app" box, ticked as it came, holds no poll (liveIdle read its
    # value, "on", against its missing value attribute); the click's scroll holds them 10 s
    page.clock.run_for(10_001)
    assert page.evaluate("() => window.liveIdle()") is True
    stack.doing_file.unlink()  # the start is over: the next refresh settles the row
    poll(page)
    expect(page.locator(f'.proj[data-key="{APP}"] .app-row.running')).to_have_count(1)
    expect(page.locator(".tail")).to_have_count(1)
    expect(box).to_be_visible()
    expect(logs).to_have_text("Logs ▾")
    logs.click()
    expect(box).to_be_hidden()
    expect(logs).to_have_attribute("aria-expanded", "false")
    # closed, it asks for nothing more
    page.clock.run_for(10_001)
    watch_requests(page)
    poll(page)  # the page's other live parts
    assert not [r for r in page.evaluate("() => window.requests") if "/logs/tail" in r]


def test_the_logs_box_shows_new_lines_after_five_seconds(page, projects_client, docker, app_repo):
    """F265 D9: the box brings its new lines every 5 s while open, without a reload."""
    from playwright.sync_api import expect

    docker.ps = _running()
    docker.logs = "web-1 | first line"
    page.clock.install()
    open_page(page, projects_client, "/projects")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    box = page.locator(f"#tail-{APP}")
    logs.click()
    expect(box.locator("pre")).to_contain_text("web-1 | first line")
    # change the logs while the box is open
    docker.logs = "web-1 | first line\nweb-1 | second line"
    page.clock.run_for(5_001)
    expect(box.locator("pre")).to_contain_text("web-1 | second line")


def test_the_logs_box_keeps_its_height_with_no_lines_one_or_fifty(
    page, projects_client, docker, app_repo
):
    """F422 D: the open box is 12 lines tall from the moment it opens,
    so lines arriving push nothing down."""
    from playwright.sync_api import expect

    docker.ps = _running()
    docker.logs = ""
    page.clock.install()
    open_page(page, projects_client, "/projects")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    box = page.locator(f"#tail-{APP}")
    logs.click()
    expect(box).to_be_visible()

    # measure with no lines
    pre_no = box.locator("pre").first
    height_no = pre_no.bounding_box()["height"]

    # change the logs to one line
    docker.logs = "web-1 | first line"
    page.clock.run_for(5_001)
    expect(box.locator("pre")).to_contain_text("web-1 | first line")
    height_one = pre_no.bounding_box()["height"]

    # change the logs to 50 lines
    docker.logs = "\n".join(f"web-1 | line {i}" for i in range(50))
    page.clock.run_for(5_001)
    expect(box.locator("pre")).to_contain_text("web-1 | line 49")
    height_fifty = pre_no.bounding_box()["height"]

    # the height is the same at every step
    assert height_no == pytest.approx(height_one, rel=1e-2)
    assert height_no == pytest.approx(height_fifty, rel=1e-2)

    # the height matches the 12-line calculation: 12 * 1.5em + 16px padding
    # at 12px font: 12 * 18 + 16 = 232
    assert height_no == pytest.approx(232, rel=1e-2)

    # with 50 lines it scrolls inside
    pre_fifty = box.locator("pre").first
    assert pre_fifty.evaluate("el => el.scrollHeight > el.clientHeight") is True


def test_live_idle_stays_true_after_the_box_scroll(page, projects_client, docker, app_repo):
    """F265 D9: after the box's own scroll to the bottom, liveIdle() is still true."""
    from playwright.sync_api import expect

    docker.ps = _running()
    docker.logs = "\n".join(f"web-1 | line {i}" for i in range(50))
    page.clock.install()
    open_page(page, projects_client, "/projects")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    box = page.locator(f"#tail-{APP}")
    logs.click()
    expect(box).to_be_visible()
    # wait for the page scroll from opening to settle (liveIdle checks lastScroll)
    page.clock.run_for(2_001)
    assert page.evaluate("() => window.liveIdle()") is True
    # change logs so the next poll brings new content and scrolls the box
    docker.logs = "\n".join(f"web-1 | line {i}" for i in range(50)) + "\nweb-1 | new"
    page.clock.run_for(5_001)
    # wait for the box scroll to settle (liveIdle checks lastScroll)
    page.clock.run_for(2_001)
    # the box scrolled to the bottom inside .tail pre; liveIdle must still be true
    assert page.evaluate("() => window.liveIdle()") is True


def test_selected_text_inside_the_box_holds_its_lines(page, projects_client, docker, app_repo):
    """F265 D9: with text selected inside the box, a 5 s tick leaves its lines as they were."""
    from playwright.sync_api import expect

    docker.ps = _running()
    docker.logs = "web-1 | first line"
    page.clock.install()
    open_page(page, projects_client, "/projects")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    box = page.locator(f"#tail-{APP}")
    logs.click()
    expect(box).to_be_visible()
    # wait for the page scroll from opening to settle
    page.clock.run_for(2_001)
    # select all text inside the box
    box.locator("pre").evaluate(
        "el => { const r = document.createRange(); r.selectNodeContents(el); "
        "window.getSelection().addRange(r); }"
    )
    # liveIdle is false because text is selected
    assert page.evaluate("() => window.liveIdle()") is False
    # change the logs
    docker.logs = "web-1 | first line\nweb-1 | second line"
    page.clock.run_for(5_001)
    # the lines should not have changed because text is selected
    expect(box.locator("pre")).to_contain_text("web-1 | first line")
    expect(box.locator("pre")).not_to_contain_text("web-1 | second line")


def test_selected_text_outside_the_box_allows_new_lines(page, projects_client, docker, app_repo):
    """F265 D9: with text selected elsewhere on the page, a 5 s tick brings the box's new lines."""
    from playwright.sync_api import expect

    docker.ps = _running()
    docker.logs = "web-1 | first line"
    page.clock.install()
    open_page(page, projects_client, "/projects")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    box = page.locator(f"#tail-{APP}")
    logs.click()
    expect(box).to_be_visible()
    # wait for the page scroll from opening to settle
    page.clock.run_for(2_001)
    # select text on the page (not inside the box)
    page.evaluate(
        "() => { const r = document.createRange(); "
        "r.selectNodeContents(document.querySelector('main')); "
        "window.getSelection().addRange(r); }"
    )
    # liveIdle is false: text is selected on the page (D5)
    assert page.evaluate("() => window.liveIdle()") is False
    # change the logs
    docker.logs = "web-1 | first line\nweb-1 | second line"
    page.clock.run_for(5_001)
    # the lines should have changed because selection is outside the box
    expect(box.locator("pre")).to_contain_text("web-1 | second line")


def test_run_opens_the_logs_box_and_the_build_shows_there_without_another_press(
    page, projects_client, docker, app_repo
):
    """F352 D2 and D3 in the browser: one press of Run opens the box under the row, which asks
    for its lines at once; the build's lines come by the box's own poll; a second Run keeps an
    open box open, and Logs still closes it."""
    from playwright.sync_api import expect

    docker.ps = ""  # stopped: the row offers Run
    docker.logs = "web-1 | Uvicorn running"
    stack = stacks.stack_for(app_repo)
    assert stack is not None

    def run(route) -> None:  # the start, as `run` records it, without launching anything
        _busy(app_repo, build="#7 [web 4/5] RUN pip install\n")
        body = projects_client.get(f"/projects/{APP}/app").text
        route.fulfill(status=200, body=body, content_type="text/html; charset=utf-8")

    page.clock.install()
    open_page(page, projects_client, "/projects")
    page.route(f"{ORIGIN}/projects/{APP}/run", run)
    box = page.locator(f"#tail-{APP}")
    logs = page.locator(f'[aria-controls="tail-{APP}"]')
    row = page.locator(f'.proj[data-key="{APP}"] .app-row')
    expect(box).to_be_hidden()
    watch_requests(page)
    row.get_by_role("button", name="Run").click()
    expect(box).to_be_visible()
    expect(logs).to_have_attribute("aria-expanded", "true")
    expect(logs).to_have_text("Logs ▾")
    requests_until(page, f"afterRequest get /projects/{APP}/logs/tail")
    expect(row).to_have_class(re.compile(r"\bbusy\b"))
    page.clock.run_for(10_001)  # the click's scroll holds the polls 10 s
    poll(page)
    expect(box.locator("pre")).to_contain_text("#7 [web 4/5] RUN pip install")
    # the start is over and the app stopped again: Run shows, and pressing it keeps the box open
    stack.doing_file.unlink()
    poll(page)
    row.get_by_role("button", name="Run").click()
    expect(row).to_have_class(re.compile(r"\bbusy\b"))
    expect(box).to_be_visible()
    expect(logs).to_have_text("Logs ▾")
    logs.click()
    expect(box).to_be_hidden()
    expect(logs).to_have_attribute("aria-expanded", "false")


def test_only_run_names_the_logs_box_to_open(projects_client, docker, app_repo):
    """F352 D1: Run carries `data-opens-tail` with the box's id; Stop and Open never do."""
    docker.ps = ""
    row = plate(projects_client.get("/projects").text, APP)
    assert re.search(rf'hx-post="/projects/{APP}/run"[^>]*data-opens-tail="tail-{APP}"', row)
    assert row.count("data-opens-tail") == 1
    docker.ps = _running()
    row = plate(projects_client.get("/projects").text, APP)
    assert "Open ↗" in row and f'hx-post="/projects/{APP}/stop"' in row
    assert "data-opens-tail" not in row


# --- F422: the app row keeps one height, its buttons their places, inside its plate ------------

# The row's height, and each of its buttons' place and size inside it
_ROW_SHAPE = """row => {
    const at = row.getBoundingClientRect();
    return {height: Math.round(at.height), keys: [...row.querySelectorAll(".btn")].map((button) => {
        const box = button.getBoundingClientRect();
        return [box.x - at.x, box.y - at.y, box.width, box.height].map(Math.round);
    })};
}"""

LONG_BUILD = "#7 [web 4/5] RUN pip install --no-cache-dir -r requirements.txt --no-deps --quiet"


def _app_row(page):
    return page.locator(f'.proj[data-key="{APP}"] .app-row')


def _coming_up() -> str:
    """Its command over, its container up and not healthy yet."""
    web = json.loads(_running())
    web.update(Health="starting", Status="Up 3 seconds (health: starting)")
    return json.dumps(web) + "\n"


@pytest.mark.parametrize("size", [PHONE, DISPLAY], ids=["phone", "display"])
def test_the_app_row_keeps_one_height_and_its_buttons_their_places_through_run_and_stop(
    page, projects_client, docker, app_repo, size
):
    from playwright.sync_api import expect

    stack = stacks.stack_for(app_repo)
    assert stack is not None
    held: list[object] = []  # Run's and Stop's answers, which never come
    shapes: dict[str, dict[str, object]] = {}
    page.set_viewport_size(size)
    open_page(page, projects_client, "/projects")
    page.route(f"{ORIGIN}/projects/{APP}/run", lambda route: held.append(route))
    page.route(f"{ORIGIN}/projects/{APP}/stop", lambda route: held.append(route))
    row = _app_row(page)

    def measure(step: str, first: str, on: tuple[bool, bool], says: str) -> None:
        """``on``: whether Run or Open, and Stop, can be pressed."""
        page.evaluate("() => document.fonts.ready")
        keys = row.locator(".btn")
        expect(keys).to_have_count(3)
        for n in range(3):
            expect(keys.nth(n)).to_be_visible()
        expect(keys.nth(0)).to_contain_text(re.compile(first, re.I))
        expect(keys.nth(1)).to_have_text(re.compile("stop", re.I))
        expect(keys.nth(2)).to_contain_text(re.compile("logs", re.I))
        assert (keys.nth(0).is_enabled(), keys.nth(1).is_enabled()) == on, step
        expect(keys.nth(2)).to_be_enabled()
        status = row.locator(".app-status")
        if says:  # what is drawn: a press's words are in the page, hidden, all along
            expect(status).to_contain_text(says, use_inner_text=True)
        else:
            expect(status).to_have_text("", use_inner_text=True)
        shapes[step] = row.evaluate(_ROW_SHAPE)

    def reload() -> None:
        page.reload()
        expect(row).to_have_count(1)

    docker.ps = ""
    reload()
    measure("stopped", "run", (True, False), "")
    row.get_by_role("button", name="Run").click()
    expect(row).to_have_class(re.compile(r"\bhtmx-request\b"))
    measure("run pressed", "run", (False, False), "starting…")
    _busy(app_repo)
    reload()
    measure("starting", "run", (False, False), "Building the image")
    _busy(app_repo, build=LONG_BUILD + "\n")
    reload()
    measure("building", "run", (False, False), "RUN pip install")
    stack.doing_file.unlink()
    docker.ps = _coming_up()
    reload()
    measure("not healthy yet", "run", (False, True), "Up 3 seconds (health: starting)")
    docker.ps = _running()
    reload()
    measure("running", "open ↗ :8123", (True, True), "")
    row.get_by_role("button", name="Stop").click()
    expect(row).to_have_class(re.compile(r"\bhtmx-request\b"))
    measure("stop pressed", "open", (True, False), "stopping…")
    _busy(app_repo, "stop")
    reload()
    measure("stopping", "run", (False, False), "Stopping")

    assert len(held) == 2
    for step, shape in shapes.items():
        assert shape == shapes["stopped"], step


def test_a_busy_rows_own_refresh_hides_no_button_and_changes_no_word(
    page, projects_client, docker, app_repo
):
    from playwright.sync_api import expect

    docker.ps = _running()
    _busy(app_repo, build=LONG_BUILD + "\n")
    held: list[object] = []
    page.clock.install()
    open_page(page, projects_client, "/projects")
    page.route(f"{ORIGIN}/projects/{APP}/app", lambda route: held.append(route))
    row = _app_row(page)
    words_before = row.inner_text()
    page.clock.run_for(5_001)
    expect(row).to_have_class(re.compile(r"\bhtmx-request\b"))
    assert row.inner_text() == words_before
    for n in range(row.locator(".btn").count()):
        expect(row.locator(".btn").nth(n)).to_be_visible()


def _long_work_order(db_path) -> None:
    """A fix already asked for the app, its card under a long title."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, APP)
        assert project is not None
        title = "Fix the crash that stops the app on every start " * 4
        card = "m7-fix-the-crash"
        metrics.upsert_milestone(conn, project, card, title=title, state="ready")
        value = json.dumps({"text": f"{APP}'s app crashed: find out why", "ask": True})
        request = metrics.add_request(conn, project, "plant", card, value, NOW.isoformat())
        result = f"planted .softfield/cards/{card}.md"
        assert metrics.finish_request(conn, request, NOW.isoformat(), result)
        conn.commit()
    finally:
        conn.close()


@pytest.mark.parametrize("where", ["list", "archived"])
@pytest.mark.parametrize(
    "why", ["a long build line", "a long reason", "a long work order", "a long project name"]
)
def test_the_app_row_stays_inside_its_plate_on_a_phone(
    page, projects_client, docker, app_repo, db_path, where, why
):
    from playwright.sync_api import expect

    name = APP
    docker.ps = _running()
    if why == "a long build line":
        _busy(app_repo, build=LONG_BUILD + "\n")
    elif why == "a long project name":  # one word: it can't wrap, as coaster-ranker does
        name = "epayet.github.io"
        _register(db_path, name, app_repo)
    else:
        web = json.loads(_crashed())
        web.update(Status="Exited (1) " + "x" * 120)
        docker.ps = json.dumps(web) + "\n"
    if why == "a long work order":
        _long_work_order(db_path)
    if where == "archived":
        _archive(db_path, name)
    page.set_viewport_size(PHONE)
    open_page(page, projects_client, "/projects")
    page.evaluate("() => document.fonts.ready")
    if where == "archived":
        page.locator("#projects-archived > summary").click()
    plate_ = page.locator(f'.crate[data-key="{name}"], .proj[data-key="{name}"] .plate').first
    row = plate_.locator(".app-row")
    expect(row).to_be_visible()
    right = plate_.bounding_box()["x"] + plate_.bounding_box()["width"]
    for part in [row, *row.locator("> *").all(), *plate_.locator(".head > *").all()]:
        box = part.bounding_box()
        if box:
            assert box["x"] + box["width"] <= right + 0.5, part.get_attribute("class")
    assert page.evaluate("document.documentElement.scrollWidth") <= PHONE["width"]


def test_a_plant_press_is_its_own_request_not_the_orders(page, projects_client, db_path, tmp_path):
    """The plate's buttons sit inside the ordered list: a plant sends a plant, says so, and moves
    nothing."""
    _register(db_path, APP, _repo(tmp_path / "Coaster Ranker", run=False))
    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj[data-key="{APP}"]')
    row.get_by_role("button", name="Plant and ask the lead for a stack").click()
    row.locator(".app-sent").get_by_text("Asked: the runner will do it.").wait_for()
    assert row.get_by_role("button", name="Plant and ask the lead for a stack").is_hidden()
    assert page.get_by_role("button", name="Drag softfield").is_enabled()
    assert page.locator("#order-bar").is_hidden()
    assert page.locator("#rows .order-way").count() == 0
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute("SELECT kind, value FROM owner_requests").fetchall()
    finally:
        conn.close()
    assert [(r[0], json.loads(r[1])["text"]) for r in rows] == [
        ("plant", stacks_routes.STACK_PLANT.format(name=APP))
    ]


def test_softfields_plate_has_neither_run_nor_a_plant(
    projects_client, docker, tmp_path, monkeypatch
):
    home = _repo(tmp_path / "softfield")  # Softfield's repo, with a `[run]` even
    monkeypatch.setattr(config, "HOME", home)
    row = plate(projects_client.get("/projects").text, "softfield")
    assert "app-row" not in row
    assert "Plant and ask" not in row and '/projects/softfield/run"' not in row
    assert docker.calls == []


def test_docker_missing_shows_its_reason_and_the_page_still_draws(
    projects_client, docker, app_repo, monkeypatch
):
    def missing(args, cwd, env, log=None) -> Result:
        return Result(127, "", "docker is not installed on this machine")

    monkeypatch.setattr(stacks, "_docker", missing)
    response = projects_client.get("/projects")
    assert response.status_code == 200
    text = words(plate(response.text, APP))
    assert "App Docker isn't available docker is not installed on this machine" in text
    assert "Run" not in text and "Stop" not in text and "starting" not in text
    assert "Plant and ask" not in text


# --- savings on the project page (f132-04) ---------------------------------------------------


def test_project_page_shows_savings_heading_with_project_name(project_client):
    """The heading reads "Savings from delegating on <project>, so far"."""
    html = project_client.get("/projects/coucou").text
    savings = section(html, "savings")
    assert "Savings from delegating on coucou, so far" in savings


def test_project_page_shows_savings_sums_over_all_delegated_tickets(project_client):
    """The sums cover all of the project's delegated tickets, not just one milestone."""
    html = project_client.get("/projects/coucou").text
    savings = section(html, "savings")
    # All milestones summed: 3 delegated tickets, net is negative
    assert "3 delegated tickets" in savings
    assert "-$4.13" in savings


def test_project_page_no_chart_in_savings_section(project_client):
    """The savings section has no chart, only the three figures."""
    html = project_client.get("/projects/coucou").text
    savings_section = re.search(r'<section[^>]*\bid="savings"[^>]*>(.*?)</section>', html, re.S)
    assert savings_section
    assert "data-chart" not in savings_section[1]


def test_project_with_no_delegated_tickets_says_so(db_path):
    """A project with no delegated tickets says the message."""
    from datetime import UTC, datetime

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    path = db_path
    conn = metrics.open_db(path)
    try:
        project_id = metrics.upsert_project(conn, "empty")
        metrics.upsert_run(conn, project_id, "20261001-000000")
    finally:
        conn.close()

    app = create_app(path, "empty")
    app.dependency_overrides[get_now] = lambda: datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects/empty").text
    savings = section(html, "savings")
    assert "No delegated tickets yet." in savings


def test_a_running_ticketless_review_names_the_card_on_projects_page(serve, db_path):
    """A running review on f158-… names the card: "review F158" with its title, the key
    linked to its planning page (F62 D1)."""
    from datetime import timedelta

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        project_id = metrics.find_project(conn, PROJECT)
        assert project_id is not None
        m = metrics.upsert_milestone(
            conn,
            project_id,
            "f158-milestones-don-t-show-me-their",
            title="Milestones show their reviews",
        )
        run = metrics.upsert_run(
            conn,
            project_id,
            "20261002-120000",
            command="milestone f158",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=m,
            role="review",
            agent="claude-opus",
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects").text
    now_section = section(html, "projects-now")
    assert "review F158" in now_section
    assert "Milestones show their reviews" in now_section
    # The running line itself carries the link, to that job's own project
    lines = [
        line for line in re.findall(r"<div>(.*?)</div>", html, re.S) if "Milestones show" in line
    ]
    assert len(lines) == 1
    link = f'<a href="/planning/f158?project={PROJECT}">review F158</a>'
    assert f"{link} · Milestones show their reviews" in lines[0]


def test_a_running_card_of_another_project_links_to_that_projects_planning(db_path):
    """f62-04: the card key of a live job in another project opens that project's planning,
    not the page's own."""
    from datetime import timedelta

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from runner import metrics

    conn = metrics.open_db(db_path)
    try:
        other = metrics.upsert_project(conn, "elsewhere")
        m = metrics.upsert_milestone(conn, other, "f7-geese", title="Geese")
        run = metrics.upsert_run(
            conn,
            other,
            "20261002-120500",
            command="milestone f7",
            started=(NOW - timedelta(minutes=25)).isoformat(),
            heartbeat=(NOW - timedelta(seconds=30)).isoformat(),
        )
        metrics.start_job(
            conn,
            run,
            ticket_id=None,
            milestone_id=m,
            role="review",
            agent="claude-opus",
            attempt=1,
            started=(NOW - timedelta(minutes=12)).isoformat(),
        )
    finally:
        conn.close()

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects").text
    assert 'href="/planning/f7?project=elsewhere">review F7</a>' in html
    assert f"/planning/f7?project={PROJECT}" not in html


# --- pause / resume on the Projects page (F124 D5, f124-02) -------------------------------------


WAY = "On its way: the runner takes it at its next pick, after the job it is on"
PAUSE_WAY = "On its way: if its job is running, it stops and its work is kept"  # F420


def _way_shown(row: str, way: str = PAUSE_WAY) -> bool:
    """Whether the plate's on-its-way line is drawn (its ``div`` without ``hidden``), saying
    *way*: a pause's words, or a resume's."""
    match = re.search(
        rf'<div id="pause-way-[^"]*" class="way" data-way="{way}"( hidden)?>([^<]*)</div>', row
    )
    assert match, "no on-its-way line on the plate"
    shown = match.group(1) is None
    assert match.group(2) == (way if shown else "")
    return shown


def _open_requests(db_path) -> list[tuple[str, str | None]]:
    """The open pause, resume, archive, unarchive and forget rows, as (kind, project name)."""
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT r.kind, p.name FROM owner_requests r JOIN projects p ON p.id = r.project_id"
            " WHERE r.kind IN ('pause_project', 'resume_project', 'archive_project',"
            " 'unarchive_project', 'forget_project') AND r.done IS NULL"
        ).fetchall()
    finally:
        conn.close()
    return [(kind, name) for kind, name in rows]


def test_a_running_project_shows_a_pause_button(projects_client):
    """A running project shows a Pause button, not paused by you, and no way line drawn."""
    row = plate(projects_client.get("/projects").text, "coucou")
    assert '<button type="button" class="hold"' in row
    assert ">Pause</button>" in row
    assert "hold resume" not in row
    assert "hold asked" not in row
    assert "Paused by you" not in row
    assert not _way_shown(row)
    posts = re.search(r"hx-vals='([^']*)'", row)
    assert posts and json.loads(posts.group(1)) == {"kind": "pause_project", "project": "coucou"}


def test_a_project_paused_by_you_shows_hazard_edge_and_resume(projects_client, db_path):
    """A project paused by you shows a hazard left edge, the pause line, and Resume."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.set_project_paused(conn, PROJECT, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    html = projects_client.get("/projects").text
    row = plate(html, PROJECT)
    assert "proj held" in html
    assert "Paused by you since" in row
    assert "Its tickets wait; its planning still answers you." in row
    assert ">Resume</button>" in row
    assert 'class="hold resume"' in row
    assert "Paused: the runner leaves it alone." not in row
    posts = re.search(r"hx-vals='([^']*)'", row)
    assert posts and json.loads(posts.group(1)) == {"kind": "resume_project", "project": PROJECT}


def test_a_project_paused_by_you_says_the_time_local(projects_client, db_path):
    """The pause time is shown local (HH:MM), not the raw ISO string."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.set_project_paused(conn, PROJECT, "2026-10-02T21:40:00")
        conn.commit()
    finally:
        conn.close()
    html = projects_client.get("/projects").text
    assert "Paused by you since 21:40." in html


def test_pressing_pause_turns_button_to_pausing_and_dashed(page, projects_client, db_path):
    """Pressing Pause turns the button to 'Pausing…', dashed orange, disabled, with the way line."""
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    button = row.locator(".hold")
    way = row.locator("#pause-way-coucou")
    expect(way).to_be_hidden()
    button.click()
    expect(way).to_be_visible()
    expect(way).to_have_text(PAUSE_WAY)
    expect(button).to_have_text("Pausing…")
    expect(button).to_be_disabled()
    expect(button).to_have_css("border-top-style", "dashed")
    row.locator("#pause-sent-coucou").get_by_text("Asked").wait_for()
    assert _open_requests(db_path) == [("pause_project", PROJECT)]


def test_a_pause_on_its_way_shows_the_way_line(projects_client, db_path):
    """A pause_project request on its way shows the way line on the project."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.add_request(conn, project, "pause_project", None, None, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    row = plate(projects_client.get("/projects").text, PROJECT)
    assert _way_shown(row)
    assert '<button type="button" class="hold asked" disabled>Pausing…</button>' in row
    assert "hx-post" not in row.split("</div>")[0]  # the head's button posts nothing again


def test_a_resume_on_its_way_shows_the_way_line(projects_client, db_path):
    """A resume_project request on its way shows the way line on the project."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.set_project_paused(conn, PROJECT, "2026-10-02T10:00:00+00:00")
        metrics.add_request(conn, project, "resume_project", None, None, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    row = plate(projects_client.get("/projects").text, PROJECT)
    assert _way_shown(row, WAY)
    assert '<button type="button" class="hold asked" disabled>Resuming…</button>' in row
    assert ">Resume</button>" not in row


def test_pressing_resume_turns_button_to_resuming_and_dashed(page, projects_client, db_path):
    """Pressing Resume turns the button to 'Resuming…', dashed orange, disabled, with
    the way line."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.set_project_paused(conn, PROJECT, "2026-10-02T10:00:00+00:00")
        conn.commit()
    finally:
        conn.close()
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj.held[data-key="{PROJECT}"]')
    button = row.locator(".hold")
    way = row.locator("#pause-way-coucou")
    expect(way).to_be_hidden()
    button.click()
    expect(way).to_be_visible()
    expect(way).to_have_text(WAY)
    expect(button).to_have_text("Resuming…")
    expect(button).to_be_disabled()
    row.locator("#pause-sent-coucou").get_by_text("Asked").wait_for()
    assert _open_requests(db_path) == [("resume_project", PROJECT)]


def test_a_project_being_set_up_keeps_its_line_and_has_no_button(
    projects_client, db_path, tmp_path
):
    """A project being set up keeps its stations line and has no Pause/Resume button."""
    project_id = _setting_up(db_path, tmp_path)
    conn = metrics.open_db(db_path)
    try:
        metrics.queue_job(conn, project_id, "setup", "m1", "new project", NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    row = plate(projects_client.get("/projects").text, "ducks")
    assert "stations" in row
    assert ">Pause</button>" not in row
    assert ">Resume</button>" not in row
    assert "hold" not in row


def _runner_takes(db_path, kind: str, paused: str | None) -> None:
    """Take the open ``kind`` request as the runner does: set the project's pause, finish it."""
    conn = metrics.open_db(db_path)
    try:
        (request_id,) = conn.execute(
            "SELECT id FROM owner_requests WHERE kind = ? AND done IS NULL", (kind,)
        ).fetchone()
        metrics.set_project_paused(conn, PROJECT, paused)
        assert metrics.finish_request(conn, request_id, NOW.isoformat(), "taken")
        conn.commit()
    finally:
        conn.close()


def _project_order_takes(db_path) -> None:
    """Take the open ``project_order`` request as the runner does: apply it, then finish it."""
    conn = metrics.open_db(db_path)
    try:
        request_id, value = conn.execute(
            "SELECT id, value FROM owner_requests WHERE kind = ? AND done IS NULL",
            ("project_order",),
        ).fetchone()
        metrics.set_project_order(conn, json.loads(value))
        assert metrics.finish_request(conn, request_id, NOW.isoformat(), "taken")
        conn.commit()
    finally:
        conn.close()


def test_the_pause_plate_redraws_when_done(page, projects_client, db_path):
    """After Pause is pressed and the runner finishes the request, the plate shows the pause
    line, its hazard edge and a Resume button, with no on-its-way line, without a reload."""
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    button = row.locator(".hold")
    button.click()
    row.locator("#pause-sent-coucou").get_by_text("Asked").wait_for()
    _runner_takes(db_path, "pause_project", NOW.isoformat())
    # the request's own 5 s poll sees it done, and the page's listener redraws the plate
    expect(row.locator(".held-line")).to_have_text(
        re.compile(r"Paused by you since \d\d:\d\d\. Its tickets wait"), timeout=15_000
    )
    expect(page.locator(f'li.proj.held[data-key="{PROJECT}"]')).to_have_count(1)
    expect(row.locator(".hold")).to_have_text("Resume")
    expect(row.locator(".hold")).to_be_enabled()
    expect(row.locator("#pause-way-coucou")).to_be_hidden()
    # the new Resume button is htmx's: it posts a resume_project
    row.locator(".hold").click()
    row.locator("#pause-sent-coucou").get_by_text("Asked").wait_for()
    assert _open_requests(db_path) == [("resume_project", PROJECT)]


def test_the_resume_plate_redraws_when_done(page, projects_client, db_path):
    """After Resume is pressed and the runner finishes the request, the plate goes back to a
    Pause button, without the paused line, without the hazard edge."""
    from playwright.sync_api import expect

    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.set_project_paused(conn, PROJECT, "2026-10-02T10:00:00+00:00")
        conn.commit()
    finally:
        conn.close()
    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj.held[data-key="{PROJECT}"]')
    button = row.locator(".hold")
    button.click()
    row.locator("#pause-sent-coucou").get_by_text("Asked").wait_for()
    _runner_takes(db_path, "resume_project", None)
    plate_now = page.locator(f'li.proj[data-key="{PROJECT}"]')
    expect(plate_now.locator(".hold")).to_have_text("Pause", timeout=15_000)
    expect(plate_now.locator(".hold")).to_be_enabled()
    expect(plate_now.locator(".held-line")).to_have_count(0)
    expect(page.locator(f'li.proj.held[data-key="{PROJECT}"]')).to_have_count(0)
    expect(plate_now.locator("#pause-way-coucou")).to_be_hidden()


def test_a_drafted_order_on_another_plate_survives_the_redraw(page, projects_client, db_path):
    """softfield moved to the bottom, not sent, stays there after coucou's plate redraws, and the
    redrawn plate has its place, grip and ⋯."""
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    _menu(page, "softfield", "bottom")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    row.locator(".hold").click()
    row.locator("#pause-sent-coucou").get_by_text("Asked").wait_for()
    _runner_takes(db_path, "pause_project", NOW.isoformat())
    expect(row.locator(".held-line")).to_be_visible(timeout=15_000)  # the redraw came
    expect(row.locator(".grip")).to_have_count(1)
    expect(row.locator(".more")).to_have_count(1)
    expect(row.locator(".rankno")).to_have_text("#1")
    expect(page.locator('.proj[data-key="softfield"] .rankno')).to_have_text("#3")
    expect(page.locator("#order-bar")).to_be_visible()


# --- archive a project (F262 D5, .softfield/cards/f262-mockup/projects.html) -------------------


def _archive(db_path, name: str, kind: str | None = None) -> None:
    """Archive ``name`` (as the runner does on `archive_project`), and open a request ``kind``."""
    conn = metrics.open_db(db_path)
    try:
        metrics.set_project_paused(conn, name, metrics.ARCHIVED)
        if kind:
            project = metrics.find_project(conn, name)
            assert project is not None
            metrics.add_request(conn, project, kind, None, None, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()


def _bay(html: str) -> str | None:
    """The HTML of the Archived bay's ``<details>``, or None when there is none."""
    match = re.search(r'<details id="projects-archived"[^>]*>(.*?)</details>', html, re.S)
    return match.group(0) if match else None


def _order_list(html: str) -> str:
    match = re.search(r'<ol id="rows".*?</ol>', html, re.S)
    assert match
    return match.group(0)


def test_with_none_archived_there_is_no_bay(projects_client):
    html = projects_client.get("/projects").text
    assert _bay(html) is None
    assert "projects-archived" not in html


def test_an_archived_project_leaves_the_list_for_the_folded_bay(projects_client, db_path):
    """softfield archived: off the ordered list, in a closed bay under it with its description,
    "Archived by you", its counts, Planning, Board and Unarchive."""
    _archive(db_path, "softfield")
    html = projects_client.get("/projects").text
    ordered = _order_list(html)
    assert 'data-key="softfield"' not in ordered and "The factory." not in ordered
    listed = re.findall(r'<li class="proj[^"]*" data-key="([^"]+)"', ordered)
    assert listed == [PROJECT, "other"]
    assert re.findall(r'class="rankno">#(\d+)<', ordered) == ["1", "2"]  # the listed only
    bay = _bay(html)
    assert bay is not None
    assert html.index(ordered) + len(ordered) <= html.index('<details id="projects-archived"')
    assert re.match(r'<details id="projects-archived" class="archived">', bay)  # closed
    summary = re.search(r"<summary>.*?</summary>", bay, re.S)
    assert summary and words(summary.group(0)).startswith("Archived · 1")
    assert re.findall(r'class="crate" data-key="([^"]+)"', bay) == ["softfield"]
    assert "proj" not in re.findall(r'class="([^"]*)"', bay)  # the order script reads `.proj`
    text = words(bay)
    assert "The factory." in text
    assert "Archived by you. 2 ready · 0 done, kept as they are." in text
    assert 'href="/planning?project=softfield"' in bay and 'href="/board?project=softfield"' in bay
    assert ">Unarchive</button>" in bay and ">Archive</button>" not in bay
    posts = re.search(r"hx-vals='([^']*)'", bay)
    assert posts and json.loads(posts.group(1)) == {
        "kind": "unarchive_project",
        "project": "softfield",
    }


def test_needs_you_still_lists_an_archived_project_s_items(projects_client, db_path, monkeypatch):
    from factory_dashboard import planning

    _archive(db_path, "softfield")
    monkeypatch.setattr(
        planning, "desk", lambda conn, name, now: ["a"] if name == "softfield" else []
    )
    monkeypatch.setattr(planning, "waiting_for_you", lambda items: items)
    needs_you = section(projects_client.get("/projects").text, "projects-needs-you")
    assert "softfield · 1 item on the Planning desk" in needs_you


def test_each_listed_project_has_archive_at_the_foot_of_its_plate(projects_client):
    html = projects_client.get("/projects").text
    for name in ("softfield", PROJECT):
        row = plate(html, name)
        links = re.search(r'<div class="links">(.*?)</div>', row, re.S)
        assert links and '<button type="button" class="shelve"' in links.group(1)
        posts = re.search(r"hx-vals='([^']*)'[^>]*>Archive</button>", links.group(1))
        assert posts and json.loads(posts.group(1)) == {"kind": "archive_project", "project": name}
        assert f'id="archive-way-{name}" class="way" data-way="{WAY}" hidden></div>' in row


def test_a_project_being_set_up_has_no_archive(projects_client, db_path, tmp_path):
    _setting_up(db_path, tmp_path)
    row = plate(projects_client.get("/projects").text, "ducks")
    assert "Archive" not in row and "archive-way" not in row


def test_an_open_archive_request_shows_archiving_after_a_reload(projects_client, db_path):
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, PROJECT)
        assert project is not None
        metrics.add_request(conn, project, "archive_project", None, None, NOW.isoformat())
        conn.commit()
    finally:
        conn.close()
    html = projects_client.get("/projects").text
    row = plate(html, PROJECT)
    assert '<button type="button" class="shelve asked" disabled>Archiving…</button>' in row
    assert f'id="archive-way-{PROJECT}" class="way" data-way="{WAY}">{WAY}</div>' in row
    assert ">Archive</button>" in plate(html, "softfield")  # only the asked project's


def test_an_open_unarchive_request_shows_unarchiving_after_a_reload(projects_client, db_path):
    _archive(db_path, "softfield", "unarchive_project")
    bay = _bay(projects_client.get("/projects").text)
    assert bay is not None
    assert '<button type="button" class="unshelve asked" disabled>Unarchiving…</button>' in bay
    assert f'id="unarchive-way-softfield" class="way" data-way="{WAY}">{WAY}</div>' in bay


def test_pressing_archive_turns_it_archiving_dashed_at_once(page, projects_client, db_path):
    """Archive: "Archiving…", dashed orange and disabled, with the way line, before the answer."""
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    button = row.locator(".shelve")
    way = row.locator(f"#archive-way-{PROJECT}")
    expect(way).to_be_hidden()
    page.route("**/requests", lambda route: None)  # the answer never comes
    button.click()
    expect(button).to_have_text("Archiving…")
    expect(button).to_be_disabled()
    expect(button).to_have_css("border-top-style", "dashed")
    expect(button).to_have_css("color", "rgb(255, 150, 64)")  # --opus
    expect(way).to_have_text(WAY)
    page.unroute("**/requests")


def test_pressing_archive_asks_the_runner(page, projects_client, db_path):
    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    row.locator(".shelve").click()
    row.locator(f"#archive-sent-{PROJECT}").get_by_text("Asked").wait_for()
    assert _open_requests(db_path) == [("archive_project", PROJECT)]


def test_pressing_unarchive_turns_it_unarchiving_and_asks_the_runner(
    page, projects_client, db_path
):
    from playwright.sync_api import expect

    _archive(db_path, "softfield")
    open_page(page, projects_client, "/projects")
    page.locator("#projects-archived > summary").click()
    row = page.locator('#projects-archived .crate[data-key="softfield"]')
    button = row.locator(".unshelve")
    way = row.locator("#unarchive-way-softfield")
    expect(way).to_be_hidden()
    button.click()
    expect(button).to_have_text("Unarchiving…")
    expect(button).to_be_disabled()
    expect(button).to_have_css("border-top-style", "dashed")
    expect(way).to_have_text(WAY)
    row.locator("#unarchive-sent-softfield").get_by_text("Asked").wait_for()
    assert _open_requests(db_path) == [("unarchive_project", "softfield")]


def test_archive_redraws_the_bay_when_done(page, projects_client, db_path):
    """After Archive is pressed and the runner finishes, coucou has no plate in #rows and
    a crate in #projects-archived (closed, "Archived · 1"), without a reload."""
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    row.locator(".shelve").click()
    row.locator(f"#archive-sent-{PROJECT}").get_by_text("Asked").wait_for()
    _runner_takes(db_path, "archive_project", metrics.ARCHIVED)
    expect(row).to_be_hidden(timeout=15_000)
    bay = page.locator("#projects-archived")
    expect(bay).to_be_visible(timeout=15_000)
    expect(bay.locator("summary")).to_have_text(re.compile(r"Archived · 1"), timeout=15_000)
    assert bay.evaluate("el => el.open") is False
    crate = bay.locator(".crate")
    expect(crate).to_have_count(1)
    expect(crate.locator(".name")).to_have_text(PROJECT)
    assert PROJECT not in page.locator("#rows").inner_text()
    # only the section is swapped, not the whole page into it
    for section in ("#projects-now", "#projects-order", "#projects-start", "#rows"):
        expect(page.locator(section)).to_have_count(1)


def test_unarchive_redraws_the_plate_when_done(page, projects_client, db_path):
    """After Unarchive is pressed and the runner finishes, the project's plate is back in
    #rows with an enabled Archive button, and with no other archived project there is no bay."""
    from playwright.sync_api import expect

    _archive(db_path, "softfield")
    open_page(page, projects_client, "/projects")
    page.locator("#projects-archived > summary").click()
    crate = page.locator('#projects-archived .crate[data-key="softfield"]')
    crate.locator(".unshelve").click()
    crate.locator("#unarchive-sent-softfield").get_by_text("Asked").wait_for()
    conn = metrics.open_db(db_path)
    try:
        (request_id,) = conn.execute(
            "SELECT id FROM owner_requests WHERE kind = ? AND done IS NULL",
            ("unarchive_project",),
        ).fetchone()
        metrics.set_project_paused(conn, "softfield", None)
        assert metrics.finish_request(conn, request_id, NOW.isoformat(), "taken")
        conn.commit()
    finally:
        conn.close()
    plate = page.locator(f'li.proj[data-key="{PROJECT}"]')
    expect(plate).to_be_visible(timeout=15_000)
    expect(plate.locator(".shelve")).to_have_text("Archive", timeout=15_000)
    expect(plate.locator(".shelve")).to_be_enabled(timeout=15_000)
    bay = page.locator("#projects-archived")
    expect(bay).to_be_hidden(timeout=15_000)
    for section in ("#projects-now", "#projects-order", "#projects-start", "#rows"):
        expect(page.locator(section)).to_have_count(1)
    # the redrawn section is a new element: its rows still move and post the new order
    expect(page.locator("#rows li.proj .grip")).to_have_count(3)
    first, second = page.locator("#rows li.proj").evaluate_all(
        "rows => rows.slice(0, 2).map((row) => row.dataset.key)"
    )
    _menu(page, first, "down")
    page.get_by_role("button", name="Send new order").click()
    expect(page.locator("#order-bar")).to_be_hidden()
    assert _sent_orders(db_path)[-1][:2] == [second, first]


def test_a_drafted_order_on_another_plate_survives_the_archive_redraw(
    page, projects_client, db_path
):
    """With another project moved and not sent, the archive's done line shows and the move and
    its bar stay."""
    from playwright.sync_api import expect

    open_page(page, projects_client, "/projects")
    _menu(page, "softfield", "bottom")
    row = page.locator(f'.proj[data-key="{PROJECT}"]')
    row.locator(".shelve").click()
    row.locator(f"#archive-sent-{PROJECT}").get_by_text("Asked").wait_for()
    _runner_takes(db_path, "archive_project", metrics.ARCHIVED)
    row.locator(f"#archive-sent-{PROJECT} p.request.done").wait_for(timeout=15_000)
    expect(page.locator('.proj[data-key="softfield"] .rankno')).to_have_text("#3")
    expect(page.locator("#order-bar")).to_be_visible()


# --- forget a project from the Archived bay (F273 D5, f273-02) -------------------------------


def _crate(html: str, name: str) -> str:
    """The HTML of ``name``'s crate in the Archived bay, up to the next crate or the bay's end."""
    match = re.search(
        rf'<div class="crate" data-key="{re.escape(name)}">.*?(?=<div class="crate"|</details>)',
        html,
        re.S,
    )
    assert match, f"no crate for {name}"
    return match.group(0)


def _question(crate: str) -> str:
    match = re.search(r'<div class="confirm"[^>]*>.*?Keep it</button>', crate, re.S)
    assert match, "no Forget question in the crate"
    return match.group(0)


def test_an_archived_project_has_forget_before_unarchive_and_it_posts_nothing(
    projects_client, db_path
):
    """Forget sits beside Unarchive in the crate's head; it only opens the question, so the
    crate's one post from the head is still Unarchive's."""
    _archive(db_path, "softfield")
    crate = _crate(projects_client.get("/projects").text, "softfield")
    head = re.search(r'<div class="head">.*?</div>', crate, re.S)
    assert head
    assert re.findall(r">(Forget|Unarchive)</button>", head.group(0)) == ["Forget", "Unarchive"]
    forget = re.search(r'<button type="button" class="forget"[^>]*>', head.group(0))
    assert forget and "hx-post" not in forget.group(0) and "disabled" not in forget.group(0)
    assert re.findall(r"hx-vals='([^']*)'", head.group(0)) == [
        json.dumps({"kind": "unarchive_project", "project": "softfield"})
    ]
    # no request open: the way line is drawn hidden and empty
    assert f'<div id="forget-way-softfield" class="way" data-way="{WAY}" hidden></div>' in crate


def test_the_forget_question_names_the_project_its_folder_and_how_to_bring_it_back(
    projects_client, db_path, docker, app_repo
):
    """Drawn hidden under the crate: "Forget <name>?", what leaves, nothing deleted, the repo's
    own folder (here "Coaster Ranker", not the name's slug), `softfield create`, and Yes / Keep it;
    Yes posts `forget_project` for this project."""
    docker.ps = ""  # stopped: Forget can be pressed
    _archive(db_path, APP)
    crate = _crate(projects_client.get("/projects").text, APP)
    question = _question(crate)
    assert question.startswith(f'<div class="confirm" id="confirm-{APP}" hidden>')
    assert words(question) == (
        f"Forget {APP}? It leaves every page: the Archived bay, Needs you, its Planning and Board."
        " Nothing is deleted: its cards, threads and history stay in the factory's records,"
        f" and its folder stays at {app_repo} ."  # `words` spaces the folder's span
        " To bring it back, run softfield create in that folder."
        " Yes, forget it Keep it"
    )
    assert f'<span class="mono">{app_repo}</span>' in question
    posts = re.search(r"hx-vals='([^']*)'[^>]*>Yes, forget it</button>", question)
    assert posts and json.loads(posts.group(1)) == {"kind": "forget_project", "project": APP}
    assert crate.index('class="links"') < crate.index('class="confirm"')  # under the crate


@pytest.mark.parametrize(
    ("count", "line"),
    [(0, None), (1, "1 item for you goes with it."), (2, "2 items for you go with it.")],
)
def test_the_forget_question_counts_the_items_for_you_when_there_are_any(
    projects_client, db_path, monkeypatch, count, line
):
    from factory_dashboard import planning

    _archive(db_path, "softfield")
    monkeypatch.setattr(
        planning, "desk", lambda conn, name, now: ["a"] * count if name == "softfield" else []
    )
    monkeypatch.setattr(planning, "waiting_for_you", lambda items: items)
    text = words(_question(_crate(projects_client.get("/projects").text, "softfield")))
    if line is None:
        assert "for you" not in text
    else:
        assert text.endswith(f"in that folder. {line} Yes, forget it Keep it")


def test_an_open_forget_request_shows_forgetting_after_a_reload(projects_client, db_path):
    _archive(db_path, "softfield", "forget_project")
    html = projects_client.get("/projects").text
    crate = _crate(html, "softfield")
    assert '<button type="button" class="forget asked" disabled>Forgetting…</button>' in crate
    assert ">Forget</button>" not in crate
    assert f'<div id="forget-way-softfield" class="way" data-way="{WAY}">{WAY}</div>' in crate
    # only the forget line: Unarchive's stays hidden
    assert f'<div id="unarchive-way-softfield" class="way" data-way="{WAY}" hidden>' in crate


def test_a_forget_request_of_another_project_leaves_this_one_s_forget(projects_client, db_path):
    _archive(db_path, "softfield")
    _archive(db_path, PROJECT, "forget_project")
    html = projects_client.get("/projects").text
    assert ">Forget</button>" in _crate(html, "softfield")
    assert "Forgetting…" in _crate(html, PROJECT)


def test_pressing_forget_asks_on_the_page_and_keep_it_posts_nothing(page, projects_client, db_path):
    from playwright.sync_api import expect

    _archive(db_path, "softfield")
    open_page(page, projects_client, "/projects")
    page.on("dialog", lambda dialog: pytest.fail(f"a browser pop-up: {dialog.message}"))
    page.locator("#projects-archived > summary").click()
    crate = page.locator('#projects-archived .crate[data-key="softfield"]')
    forget = crate.locator(".forget")
    question = crate.locator(".confirm")
    expect(question).to_be_hidden()
    # quieter than Unarchive: no fill, where Unarchive is filled hazard yellow
    expect(forget).to_have_css("background-color", "rgba(0, 0, 0, 0)")
    expect(crate.locator(".unshelve")).not_to_have_css("background-color", "rgba(0, 0, 0, 0)")
    forget.click()
    expect(question).to_be_visible()
    expect(question.locator(".q")).to_have_text("Forget softfield?")
    question.get_by_role("button", name="Keep it").click()
    expect(question).to_be_hidden()
    expect(forget).to_have_text("Forget")
    expect(forget).to_be_enabled()
    expect(crate.locator("#forget-way-softfield")).to_be_hidden()
    assert _open_requests(db_path) == []


def test_yes_forget_it_turns_forget_forgetting_at_once_and_asks_the_runner(
    page, projects_client, db_path
):
    from playwright.sync_api import expect

    _archive(db_path, "softfield")
    open_page(page, projects_client, "/projects")
    page.locator("#projects-archived > summary").click()
    crate = page.locator('#projects-archived .crate[data-key="softfield"]')
    forget = crate.locator(".forget")
    way = crate.locator("#forget-way-softfield")
    forget.click()
    crate.get_by_role("button", name="Yes, forget it").click()
    expect(forget).to_have_text("Forgetting…")
    expect(forget).to_be_disabled()
    expect(forget).to_have_css("border-top-style", "dashed")
    expect(forget).to_have_css("color", "rgb(255, 150, 64)")  # --opus
    expect(crate.locator(".confirm")).to_be_hidden()
    expect(way).to_have_text(WAY)
    crate.locator("#forget-sent-softfield").get_by_text("Asked").wait_for()
    assert _open_requests(db_path) == [("forget_project", "softfield")]
    expect(crate.locator(".unshelve")).to_have_text("Unarchive")  # only Forget turned


RUNNING_WHY = "Its app is running: stop it first, then Forget."


def test_an_archived_project_whose_app_runs_holds_forget(
    projects_client, db_path, docker, app_repo
):
    """Its app row (Running, Stop, Logs) shows in its crate; Forget is disabled, opens nothing,
    and the crate says why."""
    docker.ps = _running()
    _archive(db_path, APP)
    crate = _crate(projects_client.get("/projects").text, APP)
    assert "App Running" in words(crate)
    assert f'hx-post="/projects/{APP}/stop"' in crate and "Logs ▸" in crate
    assert '<button type="button" class="forget" disabled>Forget</button>' in crate
    assert f'<div class="why">{RUNNING_WHY}</div>' in crate


def test_an_archived_project_whose_app_is_stopped_can_be_forgotten(
    projects_client, db_path, docker, app_repo
):
    docker.ps = ""
    _archive(db_path, APP)
    crate = _crate(projects_client.get("/projects").text, APP)
    assert "App Stopped" in words(crate)
    assert re.search(
        r'<button type="button" class="forget"\s+hx-on:click="[^"]*">Forget</button>', crate
    )
    assert RUNNING_WHY not in crate


def _asked_client(
    db_path: Path,
    tmp_path: Path,
    card_state: str | None = None,
    card_title: str = "Give Coaster a stack",
) -> TestClient:
    """A client over the fixture plus a done plant request pointing to a milestone."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        # Register a project without a stack
        repo = _repo(tmp_path / "Coaster Ranker", run=False)
        metrics.upsert_project(conn, APP, repo=str(repo))
        # Create the milestone the plant points to
        if card_state is not None:
            metrics.upsert_milestone(
                conn,
                conn.execute("SELECT id FROM projects WHERE name = ?", (APP,)).fetchone()["id"],
                "m13-give-coaster-ranker-a-docker-compose",
                title=card_title,
                state=card_state,
            )
        # Write a done plant request
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (APP,)).fetchone()["id"]
        metrics.add_request(
            conn,
            project_id,
            "plant",
            "m13-give-coaster-ranker-a-docker-compose",
            json.dumps({"text": stacks_routes.STACK_PLANT.format(name=APP), "ask": True}),
            NOW.isoformat(),
        )
        # Update the request result
        conn.execute(
            "UPDATE owner_requests SET result = ?, done = ?"
            " WHERE kind = 'plant' AND project_id = ?",
            (
                "planted .softfield/cards/m13-give-coaster-ranker-a-docker-compose.md",
                NOW.isoformat(),
                project_id,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    app = create_app(db_path, APP)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def _unasked_client(db_path: Path, tmp_path: Path) -> TestClient:
    """A client over the fixture plus a project without a stack and no plant request."""
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    conn = metrics.open_db(db_path)
    try:
        repo = _repo(tmp_path / "Coaster Ranker", run=False)
        metrics.upsert_project(conn, APP, repo=str(repo))
    finally:
        conn.close()

    app = create_app(db_path, APP)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_done_stack_plant_its_card_is_ready_says_you_asked_the_lead(db_path, tmp_path):
    """A project with a done stack plant whose card is ready shows "You asked the lead", the
    card's key, title and "ready", linking to /planning/<short key>?project=<name>, and no plant
    button (Done when 1)."""
    client = _asked_client(db_path, tmp_path, card_state="ready", card_title="Give Coaster a stack")
    html = client.get("/projects").text
    assert "You asked the lead" in html
    assert "M13" in html
    assert "Give Coaster a stack" in html
    assert "ready" in html
    assert f'href="/planning/m13?project={APP}"' in html
    assert "Plant and ask the lead for a stack" not in html


def test_a_done_stack_plant_its_card_is_done_shows_the_button(db_path, tmp_path):
    """A project whose stack card is done shows the button as today (Done when 3)."""
    client = _asked_client(db_path, tmp_path, card_state="done", card_title="Give Coaster a stack")
    html = client.get("/projects").text
    assert "You asked the lead" not in html
    assert '<button type="button"' in html and "Plant and ask the lead for a stack" in html


def test_an_open_stack_plant_shows_on_its_way_and_no_button(db_path, tmp_path):
    """A project with an open stack plant shows the on-its-way line and no button (Done when 2)."""
    from runner import metrics as metrics_mod

    conn = metrics.open_db(db_path)
    try:
        repo = _repo(tmp_path / "Coaster Ranker", run=False)
        project_id = metrics.upsert_project(conn, APP, repo=str(repo))
        # Write an open (undone) plant request
        metrics_mod.add_request(
            conn,
            project_id,
            "plant",
            "m13-give-coaster-ranker-a-docker-compose",
            json.dumps({"text": stacks_routes.STACK_PLANT.format(name=APP), "ask": True}),
            NOW.isoformat(),
        )
    finally:
        conn.close()

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    app = create_app(db_path, APP)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    html = client.get("/projects").text
    assert "On its way: the runner plants it and asks the lead at its next pick" in html
    assert "Plant and ask the lead for a stack" not in html


def test_a_project_never_asked_shows_the_button(db_path, tmp_path):
    """A project never asked shows the button as today (Done when 3)."""
    client = _unasked_client(db_path, tmp_path)
    html = client.get("/projects").text
    assert "Plant and ask the lead for a stack" in html


def test_a_done_stack_plant_its_card_is_removed_shows_the_button(db_path, tmp_path):
    """A project whose stack card is removed shows the button as today (Done when 3)."""
    client = _asked_client(
        db_path, tmp_path, card_state="removed", card_title="Give Coaster a stack"
    )
    html = client.get("/projects").text
    assert "You asked the lead" not in html
    assert "Plant and ask the lead for a stack" in html


def test_the_stack_button_writes_the_on_its_way_words_when_pressed(db_path, tmp_path):
    """F318: the macro's button swaps itself for the shared on-its-way sentence when pressed."""
    html = _unasked_client(db_path, tmp_path).get("/projects").text
    assert (
        "this.nextElementSibling.textContent = "
        "'On its way: the runner plants it and asks the lead at its next pick'"
    ) in html


def test_the_on_its_way_sentence_appears_in_exactly_one_template_file():
    """The on-its-way sentence is written once in the template files (Done when 2)."""
    from pathlib import Path

    templates_dir = Path(__file__).resolve().parents[2] / "factory_dashboard" / "templates"
    count = 0
    for file in templates_dir.rglob("*.html"):
        text = file.read_text()
        if "On its way: the runner plants it and asks the lead at its next pick" in text:
            count += 1
    assert count == 1, f"expected 1, found {count}"
