"""``POST /projects/{name}/run`` and ``/stop`` (ADR 46 items 6 and 8, F239 D5): the dashboard's
first write that isn't a request row. It runs a fixed Compose command on a project from the
registry, behind the same guard as ``/requests``. No test runs Docker: ``_docker`` is replaced."""

import json
import os
import re
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from factory_dashboard import stacks_routes
from factory_dashboard.app import create_app
from factory_dashboard.web import get_now
from runner import config, metrics, stacks
from runner.gitops import Git
from runner.stacks import Result
from tests.factory_dashboard.conftest import NOW, PROJECT, open_page

SAME = "http://127.0.0.1:8765"  # the test client's own origin
HTMX = {"HX-Request": "true", "Origin": SAME}
APP = "coaster-ranker"


class Docker:
    """``_docker`` replaced: records each call; ``ps`` answers with ``self.ps``, ``logs`` with
    ``self.logs``, ``config --services`` with ``self.config_services``."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []
        self.ps = ""
        self.logs = ""
        self.config_services = ""

    def __call__(self, args, cwd, env, log=None) -> Result:
        self.calls.append(list(args))
        if "ps" in args:
            return Result(0, self.ps, "")
        if "config" in args and "--services" in args:
            return Result(0, self.config_services, "")
        return Result(0, self.logs if "logs" in args else "", "")

    def commands(self) -> list[str]:
        """The Compose verb of each call: ``up``, ``stop``, ``ps``."""
        return [c[3] for c in self.calls if c[:1] == ["compose"]]


class Child:
    """What ``_launch`` gives back, for a command no process of its own runs."""

    def __init__(self, thread: threading.Thread | None = None) -> None:
        self.pid = os.getpid()  # the command's record carries this process's pid
        self.thread = thread

    def poll(self) -> int | None:
        return None if self.thread and self.thread.is_alive() else 0


def _entry(args: list[str]) -> list[str]:
    """The module entry's own arguments, out of the launched command line."""
    return args[args.index("runner.stacks") + 1 :]


@pytest.fixture(autouse=True)
def launched(monkeypatch) -> list[list[str]]:
    """``_launch`` replaced: no child process. The entry runs here, to its end."""
    calls: list[list[str]] = []

    def inline(args, out) -> Child:
        calls.append(_entry(args))
        stacks.main(_entry(args))
        return Child()

    monkeypatch.setattr(stacks, "_launch", inline)
    return calls


@pytest.fixture
def docker(monkeypatch, tmp_path: Path) -> Docker:
    fake = Docker()
    monkeypatch.setattr(stacks, "_docker", fake)
    monkeypatch.setattr(stacks, "SHARE", tmp_path / "share")
    # an app that is already checked out, so `start` needs no git
    (tmp_path / "share" / "run" / APP).mkdir(parents=True)
    return fake


def _repo(folder: Path, run: bool = True) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / ".softfield").mkdir(exist_ok=True)
    toml = f'[project]\nname = "{APP}"\n' + ('\n[run]\nservice = "web"\n' if run else "")
    (folder / ".softfield" / "project.toml").write_text(toml, encoding="utf-8")
    return folder


def _register(db_path: Path, name: str, repo: Path) -> None:
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, name, repo=str(repo))
    finally:
        conn.close()


@pytest.fixture
def app_repo(db_path: Path, tmp_path: Path) -> Path:
    repo = _repo(tmp_path / "Coaster Ranker")
    _register(db_path, APP, repo)
    return repo


def _crashed() -> str:
    """The main service exited 1: crashed, not stopped (`STOPPED_CODES`)."""
    web = json.loads(_running())
    web.update(State="exited", ExitCode=1, Status="Exited (1) 3 minutes ago", Publishers=[])
    return json.dumps(web) + "\n"


def _running() -> str:
    web = {
        "ID": "id-web",
        "Name": f"{APP}-web-1",
        "Service": "web",
        "State": "running",
        "Health": "",
        "ExitCode": 0,
        "Status": "Up 2 seconds",
        "Publishers": [{"PublishedPort": 8123, "TargetPort": 8000}],
    }
    return json.dumps(web) + "\n"


@pytest.mark.parametrize("action", ["run", "stop"])
@pytest.mark.parametrize(
    "headers",
    [
        {},  # no HX-Request: a plain form or a script
        {"Origin": SAME},
        {"HX-Request": "true", "Origin": "http://evil.example"},  # another site's page
        {"HX-Request": "true"},  # neither Origin nor Referer
    ],
)
def test_without_the_guard_it_is_403_and_docker_never_runs(
    client, docker, app_repo, action, headers
):
    response = client.post(f"/projects/{APP}/{action}", headers=headers)
    assert response.status_code == 403
    assert docker.calls == []


@pytest.mark.parametrize("action", ["run", "stop"])
def test_an_unknown_project_is_404(client, docker, action):
    assert client.post(f"/projects/nowhere/{action}", headers=HTMX).status_code == 404
    assert docker.calls == []


def test_a_project_without_run_is_404(client, docker, db_path, tmp_path):
    _register(db_path, PROJECT, _repo(tmp_path / "coucou", run=False))
    assert client.post(f"/projects/{PROJECT}/run", headers=HTMX).status_code == 404
    assert docker.calls == []


def test_softfield_itself_is_404_even_with_a_run_table(
    client, docker, db_path, tmp_path, monkeypatch
):
    home = _repo(tmp_path / "softfield")
    monkeypatch.setattr(config, "HOME", home)
    _register(db_path, "softfield", home)
    assert client.post("/projects/softfield/run", headers=HTMX).status_code == 404
    assert docker.calls == []


def test_a_guarded_run_starts_the_app_once_and_answers_its_row(client, docker, app_repo):
    docker.ps = _running()
    response = client.post(f"/projects/{APP}/run", headers=HTMX)
    assert response.status_code == 200
    assert docker.commands().count("up") == 1
    assert "Running" in response.text
    # the row's button is now Stop, posting back to its own row
    assert f'hx-post="/projects/{APP}/stop"' in response.text
    assert f'hx-post="/projects/{APP}/run"' not in response.text


def test_a_run_whose_app_is_still_coming_up_says_starting(client, docker, app_repo):
    docker.ps = _running().replace('"Health": ""', '"Health": "starting"')
    response = client.post(f"/projects/{APP}/run", headers=HTMX)
    assert response.status_code == 200
    assert "Starting" in response.text


def test_a_guarded_stop_stops_the_app_and_offers_run(client, docker, app_repo):
    response = client.post(f"/projects/{APP}/stop", headers=HTMX)
    assert response.status_code == 200
    assert docker.commands().count("stop") == 1
    assert "up" not in docker.commands()
    assert "Stopped" in response.text
    assert f'hx-post="/projects/{APP}/run"' in response.text


def test_a_crashed_apps_row_offers_run_not_stop(client, docker, app_repo):
    """f239-05: a crashed app is brought back with Run; Stop is for an app that is up."""
    docker.ps = _crashed()
    response = client.post(f"/projects/{APP}/stop", headers=HTMX)
    assert "Crashed" in response.text
    assert f'hx-post="/projects/{APP}/run"' in response.text
    assert f'hx-post="/projects/{APP}/stop"' not in response.text


def test_a_failed_start_keeps_why_in_the_build_log(client, docker, app_repo, monkeypatch):
    """The start outlives the request, so why it failed is written down, not answered."""

    def failing(args, cwd, env, log=None) -> Result:
        docker.calls.append(list(args))
        if "up" in args:
            log.write_text("port is already allocated\n", encoding="utf-8")
            return Result(1, "port is already allocated", "")
        return Result(0, "", "")

    monkeypatch.setattr(stacks, "_docker", failing)
    response = client.post(f"/projects/{APP}/run", headers=HTMX)
    assert response.status_code == 200
    assert "Stopped" in response.text
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    assert "port is already allocated" in stacks.build_lines(stack)


def test_a_command_that_cannot_be_launched_answers_the_row_with_why(
    client, docker, app_repo, monkeypatch
):
    def broken(args, out):
        raise OSError("no more processes")

    monkeypatch.setattr(stacks, "_launch", broken)
    response = client.post(f"/projects/{APP}/run", headers=HTMX)
    assert response.status_code == 200
    assert "no more processes" in response.text


def test_run_answers_before_the_up_ends_and_a_second_press_launches_nothing(
    client, docker, app_repo, monkeypatch
):
    release = threading.Event()
    threads: list[threading.Thread] = []

    def slow(args, cwd, env, log=None) -> Result:
        if "up" in args:
            release.wait(30)
        answer: Result = docker(args, cwd, env, log)
        return answer

    def in_a_thread(args, out) -> Child:
        threads.append(threading.Thread(target=stacks.main, args=(_entry(args),)))
        threads[-1].start()
        return Child(threads[-1])

    monkeypatch.setattr(stacks, "_docker", slow)
    monkeypatch.setattr(stacks, "_launch", in_a_thread)
    try:
        first = client.post(f"/projects/{APP}/run", headers=HTMX)
        assert threads[0].is_alive() and "up" not in docker.commands()  # the up hasn't ended
        assert first.status_code == 200
        assert "Starting" in first.text
        for action in ("run", "stop"):
            again = client.post(f"/projects/{APP}/{action}", headers=HTMX)
            assert again.status_code == 200
            assert "Starting" in again.text
        assert len(threads) == 1
        assert "Starting" in client.get("/projects").text  # a refresh keeps it
    finally:
        release.set()
        for thread in threads:
            thread.join(30)
    assert docker.commands().count("up") == 1
    assert "stop" not in docker.commands()


@pytest.mark.parametrize(("doing", "word"), [("stop", "Stopping"), ("update", "Updating")])
def test_a_busy_row_says_what_the_app_is_doing(client, docker, app_repo, launched, doing, word):
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": doing, "since": NOW.isoformat(), "pid": os.getpid(), "commit": "a1b2c3d"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    response = client.post(f"/projects/{APP}/run", headers=HTMX)
    assert word in response.text
    assert launched == []
    # no Run or Stop while busy (F284 D5)
    assert f'hx-post="/projects/{APP}/run"' not in response.text
    assert f'hx-post="/projects/{APP}/stop"' not in response.text


def _with_services(services: list[str]) -> str:
    """``docker compose config --services`` output for a list of service names."""
    return "\n".join(services) + "\n"


def test_the_page_shows_logs_lines_and_service_chooser_lists_services(client, docker, app_repo):
    docker.ps = _running()
    docker.config_services = "web\nworker\n"
    docker.logs = "web-1 | line one\nweb-1 | line two\n"
    response = client.get(f"/projects/{APP}/logs")
    assert response.status_code == 200
    assert "line one" in response.text
    assert "line two" in response.text
    assert 'value="web"' in response.text
    assert 'value="worker"' in response.text
    assert '<option value="">' in response.text or "<option value=''>" in response.text


def test_service_param_asks_logs_for_that_service_only(client, docker, app_repo):
    docker.ps = _running()
    docker.config_services = "web\nworker\n"
    docker.logs = "worker-1 | worker log\n"
    response = client.get(f"/projects/{APP}/logs?service=web")
    assert response.status_code == 200
    assert docker.calls[-1][:5] == ["compose", "-p", "coaster-ranker", "logs", "--no-color"]
    assert "web" in docker.calls[-1]
    assert "worker" not in "".join(docker.calls[-1])


def test_an_unknown_project_answers_404(client, docker):
    assert client.get("/projects/nowhere/logs").status_code == 404


def test_the_logs_page_escapes_lines_and_takes_dockers_own_time(client, docker, app_repo):
    """Docker's ``CreatedAt`` isn't ISO ("2026-11-12 09:00:00 +0100 CET"): the page never
    parses it (the first draft did, and answered 500 for every real app)."""
    web = json.loads(_running())
    web["CreatedAt"] = "2026-11-12 09:00:00 +0100 CET"
    docker.ps = json.dumps(web) + "\n"
    docker.logs = "web-1 | <script>alert(1)</script>\n"
    response = client.get(f"/projects/{APP}/logs")
    assert response.status_code == 200
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in response.text
    assert "updated at" in response.text


def test_the_logs_page_polls_itself_for_its_service_and_can_pause(client, docker, app_repo):
    docker.ps = _running()
    docker.config_services = "web\nworker\n"
    page = client.get(f"/projects/{APP}/logs?service=worker").text
    assert f'hx-get="/projects/{APP}/logs?service=worker"' in page
    assert 'hx-trigger="every 5s [!window.logsPaused && !document.hidden]"' in page
    assert 'hx-select="#logs-live"' in page and 'id="logs-live"' in page
    assert 'name="service"' in page  # the chooser sends its choice
    assert 'id="logs-pause"' in page


def test_an_unknown_service_answers_404(client, docker, app_repo):
    docker.ps = _running()
    assert client.get(f"/projects/{APP}/logs?service=ghost").status_code == 404


def test_a_projects_page_plant_says_it_is_the_pages_words():
    """F299 D2: the card it plants is marked as the Projects page's."""
    value = json.loads(stacks_routes.plant_value("Fix it"))
    assert value == {"text": "Fix it", "ask": True, "from": "projects"}


# --- F300: fix card shown in place of plant button ------------------------------------------


def _section(html: str, name: str) -> str:
    """The text of the page's ``<section id="name">``, tags stripped."""
    match = re.search(rf'<section[^>]*\bid="{name}"[^>]*>(.*?)</section>', html, re.S)
    assert match, f"no section {name}"
    return " ".join(re.sub(r"<[^>]+>", " ", match.group(1)).split())


def _fix_asked_client(
    db_path: Path, tmp_path: Path, card_state: str | None = None, card_title: str = "Fix the crash"
) -> TestClient:
    """A client over the fixture plus a crashed app and a done plant request
    pointing to a milestone."""
    conn = metrics.open_db(db_path)
    try:
        repo = _repo(tmp_path / "Coaster Ranker")
        metrics.upsert_project(conn, APP, repo=str(repo))
        if card_state is not None:
            metrics.upsert_milestone(
                conn,
                conn.execute("SELECT id FROM projects WHERE name = ?", (APP,)).fetchone()["id"],
                "m7-fix-the-crash",
                title=card_title,
                state=card_state,
            )
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (APP,)).fetchone()["id"]
        metrics.add_request(
            conn,
            project_id,
            "plant",
            "m7-fix-the-crash",
            json.dumps({"text": f"{APP}'s app crashed: find out why and fix it", "ask": True}),
            NOW.isoformat(),
        )
        conn.execute(
            "UPDATE owner_requests SET result = ?, done = ?"
            " WHERE kind = 'plant' AND project_id = ?",
            (
                "planted .softfield/cards/m7-fix-the-crash.md",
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


def _fix_open_client(db_path: Path, tmp_path: Path) -> TestClient:
    """A client over the fixture plus a crashed app and an open (undone) plant request."""
    conn = metrics.open_db(db_path)
    try:
        repo = _repo(tmp_path / "Coaster Ranker")
        metrics.upsert_project(conn, APP, repo=str(repo))
        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (APP,)).fetchone()["id"]
        metrics.add_request(
            conn,
            project_id,
            "plant",
            "m7-fix-the-crash",
            json.dumps({"text": f"{APP}'s app crashed: find out why and fix it", "ask": True}),
            NOW.isoformat(),
        )
        conn.commit()
    finally:
        conn.close()

    app = create_app(db_path, APP)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


def test_a_crashed_app_with_a_live_fix_card_shows_the_card_key_title_and_state(
    db_path, tmp_path, docker
):
    """A crashed app with a live fix card shows the card's key, title and state in its row,
    no fix button, and no line in Needs you (Done when 1)."""
    client = _fix_asked_client(
        db_path, tmp_path, card_state="ready", card_title="Give Coaster a stack"
    )
    docker.ps = _crashed()
    html = client.get("/projects").text
    assert "M7" in html
    assert "Give Coaster a stack" in html
    assert "ready" in html
    assert f'href="/planning/m7?project={APP}"' in html
    assert "Plant and ask the lead to fix it" not in html
    # the mock-up keeps Run and Logs beside the card: the app is still down
    assert f'hx-post="/projects/{APP}/run"' in html
    assert f'href="/projects/{APP}/logs"' in html
    needs_you = _section(html, "projects-needs-you")
    assert APP not in needs_you


def test_a_crashed_app_whose_fix_card_is_done_shows_the_button_again(db_path, tmp_path, docker):
    """The fix card is done and the app still crashes: the button and the Needs you line are
    back (D2)."""
    client = _fix_asked_client(db_path, tmp_path, card_state="done")
    docker.ps = _crashed()
    html = client.get("/projects").text
    assert "You asked the lead" not in html
    assert "Plant and ask the lead to fix it" in html
    assert APP in _section(html, "projects-needs-you")


def test_a_crashed_app_with_an_open_fix_plant_shows_on_its_way_and_no_fix_button(
    db_path, tmp_path, docker
):
    """A crashed app with an open fix plant shows the on-its-way line and no fix button
    (Done when 2)."""
    client = _fix_open_client(db_path, tmp_path)
    docker.ps = _crashed()
    html = client.get("/projects").text
    assert "On its way: the runner plants it and asks the lead at its next pick" in html
    assert "Plant and ask the lead to fix it" not in html
    needs_you = _section(html, "projects-needs-you")
    assert APP not in needs_you


def test_a_crashed_app_with_no_fix_shows_button_and_needs_you_line(db_path, tmp_path, docker):
    """A crashed app with no fix asked, or whose fix card is done, shows the button and its
    Needs you line as today (Done when 3)."""
    repo = _repo(tmp_path / "Coaster Ranker")
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, APP, repo=str(repo))
        conn.commit()
    finally:
        conn.close()

    app = create_app(db_path, APP)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")
    docker.ps = _crashed()
    html = client.get("/projects").text
    assert "Plant and ask the lead to fix it" in html
    needs_you = _section(html, "projects-needs-you")
    assert APP in needs_you


# --- GET /projects/{name}/app (F284 D6) -------------------------------------------------------


def test_get_app_row_answers_the_row(client, docker, app_repo):
    """GET /projects/{name}/app answers the app row (Done when 3)."""
    docker.ps = _running()
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    assert "App" in response.text
    assert "Running" in response.text


def test_get_app_row_answers_404_for_unknown_project(client, docker):
    """GET /projects/{name}/app answers 404 for an unknown project (Done when 3)."""
    assert client.get("/projects/nowhere/app").status_code == 404


BUILD_LINE = "#7 [web 4/5] RUN pip install --no-cache-dir -r requirements.txt"


def _busy(app_repo: Path, doing: str = "start", commit: str = "5e1d2c7", build: str = "") -> None:
    """A command at work on the app, as `stacks._note` writes it, with its build's output."""
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": doing, "since": NOW.isoformat(), "pid": os.getpid(), "commit": commit}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    stack.build_log.write_text(build, encoding="utf-8")


def _row_tag(html: str) -> str:
    start = html.index('<div class="app-row')
    return html[start : html.index(">", start) + 1]


def test_a_busy_row_says_what_it_is_doing_with_elapsed_and_no_run_stop(client, docker, app_repo):
    """A busy app's row says what it is doing, shows elapsed time, has no Run or Stop
    button, and carries the 5 s trigger (Done when 1); its build's last line shows once."""
    docker.ps = _running()
    _busy(app_repo, build=f"#6 [web 3/5] COPY requirements.txt .\n{BUILD_LINE}\n")
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    html = response.text
    tag = _row_tag(html)
    assert 'class="app-row busy"' in tag
    assert f'hx-get="/projects/{APP}/app"' in tag
    assert (
        'hx-trigger="every 5s [window.liveIdle()], live-resume[window.liveIdle()] from:document"'
        in tag
    )
    # the refresh takes only the row: the logs box under it stays as it is (D7)
    assert 'hx-select=".app-row"' in tag and 'hx-disinherit="*"' in tag
    # with no hx-indicator htmx puts `htmx-request` on the row itself while it asks: the
    # styles skip a `.busy` row, so its own refresh changes nothing on screen
    assert "hx-indicator" not in tag
    # one status line says it all, the build's last line in it (F422 D2)
    status = re.search(
        r'<span class="app-status">(.*?)</span>\s*<div class="app-keys">', html, re.S
    )
    assert status and "Building the image" in status[1] and "RUN pip install" in status[1]
    assert 'class="doing"' not in html and "lastline" not in html
    # Run and Stop keep their places, switched off (F422 D1)
    assert '<button type="button" class="btn go" disabled>Run</button>' in html
    assert '<button type="button" class="btn plain" disabled>Stop</button>' in html
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert "Starting" in text
    assert "Building the image · " in text and " min " in text
    assert text.count("main 5e1d2c7") == 1
    assert text.count("RUN pip install") == 1
    # no Run or Stop while busy; Logs stays, closed
    assert f'hx-post="/projects/{APP}/run"' not in html
    assert f'hx-post="/projects/{APP}/stop"' not in html
    assert 'aria-expanded="false">Logs ▸' in html


def test_a_busy_stopping_row_shows_stopping(client, docker, app_repo):
    """A stopping busy row shows 'Stopping' with elapsed time."""
    docker.ps = _running()
    _busy(app_repo, "stop", commit="")
    response = client.get(f"/projects/{APP}/app")
    assert "Stopping · " in response.text
    assert "Building the image" not in response.text


def test_a_busy_update_row_shows_commit_once_and_opens_the_old_app(client, docker, app_repo):
    """An updating busy row shows 'Updating to main <commit>', and Open while the old app
    still answers (the mock-up's travel-companion)."""
    docker.ps = _running()
    _busy(app_repo, "update", commit="a1b2c3d")
    html = client.get(f"/projects/{APP}/app").text
    text = " ".join(re.sub(r"<[^>]+>", " ", html).split())
    assert "Updating to main a1b2c3d · " in text and "the old app still answers" in text
    assert text.count("a1b2c3d") == 1
    assert "Open ↗ :8123" in text


@pytest.mark.parametrize("action", ["run", "stop"])
def test_a_press_swaps_only_the_row(client, docker, app_repo, action):
    """Run and Stop answer the row and the box under it: they take the row alone (D7)."""
    docker.ps = "" if action == "run" else _running()
    html = client.get(f"/projects/{APP}/app").text
    press = re.search(rf'<button[^>]*hx-post="/projects/{APP}/{action}"[^>]*>', html)
    assert press, html
    assert 'hx-select=".app-row"' in press.group(0)
    assert 'hx-indicator="closest .app-row"' in press.group(0)


@pytest.mark.parametrize(
    "since",
    [
        "2099-01-01T00:00:00+00:00",  # a clock behind the record's
        "2026-11-23T10:00:00",  # a time without its zone: not guessed
        "",
        "not a time",
    ],
)
def test_elapsed_never_fails(since):
    assert stacks_routes.elapsed(since) == "0 s"


def test_elapsed_reads_seconds_then_minutes():
    from datetime import UTC, datetime, timedelta

    now = datetime.now(UTC)
    assert stacks_routes.elapsed((now - timedelta(seconds=42)).isoformat()) in ("42 s", "43 s")
    assert stacks_routes.elapsed((now - timedelta(seconds=100)).isoformat()) in (
        "1 min 40 s",
        "1 min 41 s",
    )


def test_a_settled_running_row_carries_no_trigger(client, docker, app_repo):
    """A running app's row carries no trigger (Done when 2)."""
    docker.ps = _running()
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    html = response.text
    # the app-row div itself has no trigger (the logs box does)
    row_start = html.index('<div class="app-row running"')
    row_end = html.index(">", row_start) + 1
    row_tag = html[row_start:row_end]
    assert "hx-trigger" not in row_tag
    assert "hx-get=" not in row_tag


# --- F284-03: logs in the plate --------------------------------------------------------------


def test_logs_tail_unknown_project_answers_404(client, docker):
    """An unknown project answers 404 on the tail (Done when 4)."""
    assert client.get("/projects/nowhere/logs/tail").status_code == 404


def test_logs_tail_busy_app_shows_build_lines_then_the_apps(client, docker, app_repo):
    """The tail of a busy app: the build's lines under "Build", then the app's under "App"
    (Done when 1), escaped, and nothing of the page around them."""
    docker.ps = _running()
    docker.logs = "web-1 | <b>up</b>\n"
    _busy(app_repo, build=f"{BUILD_LINE}\n")
    response = client.get(f"/projects/{APP}/logs/tail")
    assert response.status_code == 200
    html = response.text
    assert html.index('<span class="part">Build</span>') < html.index(BUILD_LINE)
    assert html.index(BUILD_LINE) < html.index('<span class="part app">App</span>')
    assert "web-1 | &lt;b&gt;up&lt;/b&gt;" in html
    assert "<pre" not in html and "<html" not in html and "<nav" not in html
    assert docker.calls[-1][3:6] == ["logs", "--no-color", "--tail"]
    assert docker.calls[-1][6] == "40"


def test_logs_tail_of_a_settled_app_shows_its_lines_alone(client, docker, app_repo):
    docker.ps = _running()
    docker.logs = "web-1 | line\n"
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    stack.build_log.write_text(f"{BUILD_LINE}\n", encoding="utf-8")  # a start that went well
    html = client.get(f"/projects/{APP}/logs/tail").text
    assert "web-1 | line" in html
    assert "Build" not in html and BUILD_LINE not in html


def test_a_stopped_apps_failed_start_shows_its_build(client, docker, app_repo, monkeypatch):
    """D7: "or its last start failed": the row says Stopped, the box says why."""
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    commit = "c" * 40
    monkeypatch.setattr(Git, "head", lambda self: commit)  # the checkout's commit
    stack.result_file.write_text(
        json.dumps({"commit": commit, "ok": False, "at": "", "tail": "boom"}), encoding="utf-8"
    )
    stack.build_log.write_text("port is already allocated\n", encoding="utf-8")
    assert "Stopped" in client.get(f"/projects/{APP}/app").text
    html = client.get(f"/projects/{APP}/logs/tail").text
    assert "port is already allocated" in html
    assert "No lines yet: the app hasn't started." in html


def test_each_apps_logs_box_has_its_own_id(client, docker, app_repo, db_path, tmp_path):
    """Two projects whose names start alike don't share a box (the first draft keyed the box
    by the name's first word)."""
    other = "coaster-other"
    _register(db_path, other, _repo(tmp_path / "Other"))
    ids = {
        name: re.findall(r'id="(tail-[^"]+)"', client.get(f"/projects/{name}/app").text)
        for name in (APP, other)
    }
    assert ids == {APP: [f"tail-{APP}"], other: [f"tail-{other}"]}


def test_the_logs_page_of_a_busy_app_shows_the_build_and_how_long(client, docker, app_repo):
    """D8: the busy word and time, and the build's lines."""
    docker.ps = _running()
    _busy(app_repo, build=f"{BUILD_LINE}\n")
    response = client.get(f"/projects/{APP}/logs")
    assert response.status_code == 200
    html = response.text
    assert '<span class="app-state busy" role="status">' in html
    assert "starting for " in html
    assert '<span class="part">Build</span>' in html and BUILD_LINE in html


def test_the_logs_page_of_an_app_with_no_lines_says_so(client, docker, app_repo):
    """The logs page of an app with no lines says "No lines yet: the app hasn't started."
    (Done when 3), and no Build or App label when nothing is building."""
    docker.ps = _running()
    docker.logs = ""
    response = client.get(f"/projects/{APP}/logs")
    assert response.status_code == 200
    assert "No lines yet: the app hasn't started." in response.text
    assert 'class="part' not in response.text


# --- F390-02: shared tail-stay-at-bottom script ---------------------------------------------


def test_a_tail_pre_box_stays_at_bottom_without_projects_js_handlers(
    page, client, docker, app_repo
):
    """F390-02 D5: a .tail pre box on /projects stays at the bottom after each refresh,
    and stays where the owner scrolled when they scrolled up. The handler lives in
    base.html now, not in projects.js."""
    from playwright.sync_api import expect

    docker.ps = _running()
    many = "".join(f"web-1 | line {i}\n" for i in range(200))
    docker.logs = many
    page.clock.install()
    open_page(page, client, "/projects")
    page.locator(f'[aria-controls="tail-{APP}"]').click()
    pre = page.locator(f"#tail-{APP} pre")
    expect(pre).to_contain_text("line 199")
    el = "document.querySelector('#tail-coaster-ranker pre')"
    gap = f"{el}.scrollHeight - {el}.scrollTop - {el}.clientHeight"
    # the box really overflows, else scrolling proves nothing
    assert page.evaluate(f"{el}.scrollHeight > {el}.clientHeight + 100") is True
    assert page.evaluate(gap) < 8
    # at the bottom: a refresh with new lines brings the box to the new bottom
    fresh = many + "web-1 | fresh one\n" * 20
    docker.logs = fresh
    page.clock.run_for(15_100)
    expect(pre).to_contain_text("fresh one")
    page.wait_for_function(f"() => {gap} < 8")
    assert page.evaluate(f"{el}.scrollTop > 0") is True
    # scrolled up: a refresh with new lines leaves the box where the owner put it
    page.evaluate(f"{el}.scrollTop = 40")
    docker.logs = fresh + "web-1 | later two\n" * 20
    page.clock.run_for(15_100)
    page.clock.run_for(15_100)
    expect(pre).to_contain_text("later two")
    assert page.evaluate(f"{el}.scrollTop") == 40
    assert page.evaluate(gap) > 100


def test_a_tail_pre_box_on_a_page_without_projects_js_follows_the_same_rules(
    page, client, docker, app_repo
):
    """F390-02 D5: the handlers live in base.html, so a .tail pre box on a page that does
    not load projects.js stays at the bottom, or where the owner scrolled up to."""
    open_page(page, client, "/queue")
    assert page.evaluate("document.querySelector('script[src*=\"projects.js\"]') === null")
    page.evaluate(
        """() => {
        const box = document.createElement('div');
        box.className = 'tail';
        box.innerHTML = '<pre id="t" style="height:60px;overflow:auto"></pre>';
        document.body.appendChild(box);
        window.refresh = (prefix, n) => {
            const pre = document.getElementById('t');
            const detail = {target: pre};
            document.dispatchEvent(new CustomEvent('htmx:beforeSwap', {detail}));
            pre.textContent = Array.from({length: n}, (_, i) => prefix + i).join('\\n');
            document.dispatchEvent(new CustomEvent('htmx:afterSwap', {detail}));
        };
        window.refresh('a', 100);
    }"""
    )
    el = "document.getElementById('t')"
    gap = f"{el}.scrollHeight - {el}.scrollTop - {el}.clientHeight"
    assert page.evaluate(f"{el}.scrollHeight > 100") is True
    # the first fill happened while at the bottom (an empty box): it follows
    assert page.evaluate(gap) < 8
    page.evaluate("window.refresh('b', 150)")
    assert page.evaluate(gap) < 8
    # scrolled up: a refresh stays put
    page.evaluate(f"{el}.scrollTop = 30")
    page.evaluate("window.refresh('c', 200)")
    assert page.evaluate(f"{el}.scrollTop") == 30


def test_projects_js_no_longer_holds_tail_pre_handlers():
    """F390-02 D3: projects.js no longer holds htmx:beforeSwap or htmx:afterSwap handlers
    for .tail pre boxes."""
    js = (Path(__file__).parents[2] / "factory_dashboard" / "static" / "projects.js").read_text()
    assert "tail pre" not in js
