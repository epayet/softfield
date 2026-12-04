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

from factory_dashboard.app import create_app, get_now
from runner import config, metrics, stacks
from runner.stacks import Result
from tests.factory_dashboard.conftest import NOW, PROJECT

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
    assert 'hx-trigger="every 5s [!window.logsPaused]"' in page
    assert 'hx-select="#logs-live"' in page and 'id="logs-live"' in page
    assert 'name="service"' in page  # the chooser sends its choice
    assert 'id="logs-pause"' in page


def test_an_unknown_service_answers_404(client, docker, app_repo):
    docker.ps = _running()
    assert client.get(f"/projects/{APP}/logs?service=ghost").status_code == 404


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


def test_a_busy_row_says_what_it_is_doing_with_elapsed_and_no_run_stop(
    client, docker, app_repo, monkeypatch
):
    """A busy app's row says what it is doing, shows elapsed time, has no Run or Stop
    button, and carries the 5 s trigger (Done when 1)."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "start", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    html = response.text
    assert "busy" in html
    assert "Starting" in html
    assert "Building the image" in html
    assert "hx-get=" in html
    assert "every 5s" in html
    assert "window.liveIdle()" in html
    # no Run or Stop while busy
    assert f'hx-post="/projects/{APP}/run"' not in html
    assert f'hx-post="/projects/{APP}/stop"' not in html
    # Logs stays as a button
    assert "Logs ▾" in html
    assert 'aria-expanded="true"' in html


def test_a_busy_stopping_row_shows_stopping(client, docker, app_repo, monkeypatch):
    """A stopping busy row shows 'Stopping' with elapsed time."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "stop", "since": NOW.isoformat(), "pid": os.getpid(), "commit": ""}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    response = client.get(f"/projects/{APP}/app")
    assert "Stopping" in response.text
    assert "Building the image" not in response.text


def test_a_busy_update_row_shows_commit(client, docker, app_repo, monkeypatch):
    """An updating busy row shows 'Updating to main <commit>'."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "update", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "a1b2c3d"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    response = client.get(f"/projects/{APP}/app")
    assert "Updating" in response.text
    assert "a1b2c3d" in response.text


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


def test_logs_tail_busy_app_shows_build_lines(client, docker, app_repo):
    """The tail of a busy app shows the build's lines under a "Build" label (Done when 1)."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "start", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    stack.build_log.write_text(
        "#7 [web 4/5] RUN pip install --no-cache-dir -r requirements.txt\n", encoding="utf-8"
    )
    response = client.get(f"/projects/{APP}/logs/tail")
    assert response.status_code == 200
    assert "BUILD" in response.text
    assert "pip install" in response.text


def test_the_busy_row_logs_button_says_opened(client, docker, app_repo):
    """A busy app's row has a Logs button with aria-expanded="true" and data-tail (Done when 2)."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "start", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    assert 'aria-expanded="true"' in response.text
    assert "data-tail=" in response.text
    assert "Logs ▾" in response.text


def test_the_settled_row_logs_button_says_closed(client, docker, app_repo):
    """A settled row's Logs button has aria-expanded="false" (Done when 2)."""
    docker.ps = _running()
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    assert 'aria-expanded="false"' in response.text
    assert "Logs ▸" in response.text


def test_the_logs_box_survives_the_row_refresh(client, docker, app_repo):
    """The tail box is outside the .app-row element so a refresh doesn't close it (Done when 3)."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "start", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    response = client.get(f"/projects/{APP}/app")
    assert response.status_code == 200
    assert 'class="tail"' in response.text
    assert "tail-" in response.text


def test_the_logs_page_of_a_busy_app_shows_the_build(client, docker, app_repo):
    """The logs page of a busy app shows the build's lines (Done when 3)."""
    docker.ps = _running()
    stack = stacks.stack_for(app_repo)
    assert stack is not None
    record = {"doing": "start", "since": NOW.isoformat(), "pid": os.getpid(), "commit": "5e1d2c7"}
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")
    stack.build_log.write_text(
        "#7 [web 4/5] RUN pip install --no-cache-dir -r requirements.txt\n", encoding="utf-8"
    )
    response = client.get(f"/projects/{APP}/logs")
    assert response.status_code == 200
    assert "BUILD" in response.text
    assert "pip install" in response.text


def test_the_logs_page_of_an_app_with_no_lines_says_so(client, docker, app_repo):
    """The logs page of an app with no lines says "No lines yet: the app hasn't started."
    (Done when 3)."""
    docker.ps = _running()
    docker.logs = ""
    response = client.get(f"/projects/{APP}/logs")
    assert response.status_code == 200
    assert "No lines yet: the app hasn't started." in response.text
