"""``POST /requests`` (f5 D3, ADR 18 items 2 and 3): the dashboard's only write, a request row
for the runner, from the dashboard's own page only."""

import base64
import json
import re
from datetime import timedelta
from urllib.parse import urlencode

import pytest

from factory_dashboard import requests
from factory_dashboard.queries import connect
from factory_dashboard.web import get_now
from runner import metrics
from tests.factory_dashboard.conftest import NOW, PROJECT

SAME = "http://127.0.0.1:8765"  # the test client's own origin
HTMX = {"HX-Request": "true", "Origin": SAME}
FORM = {"Content-Type": "application/x-www-form-urlencoded"}


def _rows(db_path):
    conn = connect(db_path)
    try:
        return [dict(row) for row in conn.execute("SELECT * FROM owner_requests ORDER BY id")]
    finally:
        conn.close()


def _project_id(db_path, name):
    conn = connect(db_path)
    try:
        return conn.execute("SELECT id FROM projects WHERE name = ?", (name,)).fetchone()[0]
    finally:
        conn.close()


def _post(client, body, headers):
    return client.post("/requests", content=body, headers={**FORM, **headers})


def test_a_post_from_the_dashboards_page_writes_one_row_and_answers_asked(client, db_path):
    response = _post(client, "kind=signoff&subject=f1", HTMX)
    assert response.status_code == 200
    [row] = _rows(db_path)
    assert row == {
        "id": row["id"],
        "project_id": _project_id(db_path, PROJECT),
        "kind": "signoff",
        "subject": "f1",
        "value": None,
        "created": NOW.isoformat(),
        "done": None,
        "result": None,
        "dismissed": None,
    }
    assert "Asked: the runner will do it." in response.text
    # it asks for the request's status every 5 s, in its own place
    poll = re.search(r"<[^>]*hx-get=\"/requests/(\d+)\"[^>]*>", response.text)
    assert poll and int(poll[1]) == row["id"]
    trigger = "every 5s [!document.hidden], live-resume from:document"
    assert f'hx-trigger="{trigger}"' in poll[0] and 'hx-swap="outerHTML"' in poll[0]


def test_each_kind_keeps_its_subject_or_value(client, db_path):
    for body in ("kind=reserve&subject=week&value=on", "kind=queue&subject=f5-09-queue-button"):
        assert _post(client, body, HTMX).status_code == 200
    assert [(r["kind"], r["subject"], r["value"]) for r in _rows(db_path)] == [
        ("reserve", "week", "on"),
        ("queue", "f5-09-queue-button", None),
    ]


def test_starting_a_project_writes_one_row_with_the_owners_words(client, db_path):
    """F122 D2: the Projects page's Start, on Softfield's own row; the runner makes the folder."""
    value = '{"name": "Bird log", "idea": "Birds I saw.", "built_with": "", "app": true}'
    assert _post(client, _body("new_project", None, value), HTMX).status_code == 200
    assert [(r["kind"], r["subject"], r["value"]) for r in _rows(db_path)] == [
        ("new_project", None, value)
    ]


def test_setting_a_blocked_ticket_aside_writes_one_row(client, db_path):
    """F106 D3: the blocked item's "Set aside"."""
    assert _post(client, "kind=set_aside&subject=f21-01-planner", HTMX).status_code == 200
    assert [(r["kind"], r["subject"], r["value"]) for r in _rows(db_path)] == [
        ("set_aside", "f21-01-planner", None),
    ]


PLANNING = [  # the planning room's six requests (f6 D1); the runner checks their values
    ("plan_message", "f7", '{"text": "Draft it.", "comments": {}}'),
    ("plant", None, '{"title": "One queue", "thoughts": "", "area": "factory"}'),
    ("send_back", "f7/adr-23", '{"text": "Not yet.", "comments": {"1": "Why?"}}'),
    ("accept_adr", "f7", "23"),
    ("approve_plan", "f7", None),
    ("drop_seed", "f11", None),  # f6-17
    ("drop_ticket", "f11-01-a", None),  # F231 D1: a set-aside ticket
    ("split", "f307", None),  # F311 D2: a merged-away card back out
    ("read_report", "2026-12-07", None),  # F59 D14: the Reports page's own post, on load
    ("read_update", "2027-01-09T09:00:00+00:00", None),  # the packages' update, seen
    ("reject", "f7/plan", None),  # F31 D2: won't do
    ("change", "41", '{"title": "Two queues", "thoughts": ""}'),  # F14 D1: a waiting plant's
    ("change", "41", '{"cancel": true}'),
    ("reorder", None, '["f8", "bug-07-queue-order", "f7"]'),  # F15 D3: the board's order
    (  # F180 D3: a review's memory plate, kept
        "remember",
        "f180/r1",
        '{"keep": true, "verb": "remember", "scope": "you", "text": "Replan.", "old": null}',
    ),
    ("save_memory", "you", '{"text": "# Mine\\n", "base": "0a1b"}'),  # F401 D2: a file, whole
]


def _body(kind, subject, value):
    fields = {"kind": kind, "subject": subject, "value": value}
    return urlencode({k: v for k, v in fields.items() if v is not None})


@pytest.mark.parametrize(("kind", "subject", "value"), PLANNING)
def test_each_planning_request_writes_one_row_with_its_subject_and_value(
    client, db_path, kind, subject, value
):
    assert _post(client, _body(kind, subject, value), HTMX).status_code == 200
    assert [(r["kind"], r["subject"], r["value"]) for r in _rows(db_path)] == [
        (kind, subject, value)
    ]


@pytest.mark.parametrize(("kind", "subject", "value"), PLANNING)
def test_a_planning_request_from_another_site_gets_403_and_writes_nothing(
    client, db_path, kind, subject, value
):
    headers = {"HX-Request": "true", "Origin": "http://attacker.example"}
    assert _post(client, _body(kind, subject, value), headers).status_code == 403
    assert _rows(db_path) == []


def _post_at(client, seconds, body):
    """A press from the dashboard's page, ``seconds`` after ``NOW`` on the app's clock."""
    client.app.dependency_overrides[get_now] = lambda: NOW + timedelta(seconds=seconds)
    response = _post(client, body, HTMX)
    assert response.status_code == 200
    return response


def _asked(response):
    """The request an answer names: the one its partial polls."""
    found = re.search(r"hx-get=\"/requests/(\d+)\"", response.text)
    assert found, response.text
    return int(found[1])


# as the Plant box sends it (plantValue in planning.html): JSON.stringify, no spaces
PLANT = _body("plant", None, '{"text":"One queue for every project","ask":true,"build":true}')


@pytest.mark.parametrize("body", [PLANT, "kind=signoff&subject=f1", "kind=pause"])
def test_the_same_press_sent_again_is_stored_once(client, db_path, body):
    first = _post_at(client, 0, body)
    again = _post_at(client, 5, body)
    [row] = _rows(db_path)
    assert _asked(first) == _asked(again) == row["id"]
    assert row["created"] == NOW.isoformat()


def test_a_press_taken_already_answers_with_what_came_of_it(client, db_path):
    _post_at(client, 0, PLANT)
    [row] = _rows(db_path)
    conn = metrics.open_db(db_path)
    metrics.finish_request(conn, row["id"], NOW.isoformat(), "planted f99")
    conn.close()
    assert "planted f99" in _post_at(client, 5, PLANT).text
    assert len(_rows(db_path)) == 1


@pytest.mark.parametrize(("seconds", "rows"), [(59, 1), (60, 2), (61, 2)])
def test_the_same_press_is_stored_again_a_minute_later(client, db_path, seconds, rows):
    _post_at(client, 0, PLANT)
    _post_at(client, seconds, PLANT)
    assert len(_rows(db_path)) == rows


def test_only_the_most_recent_request_counts(client, db_path):
    for seconds, kind in enumerate(("pause", "resume", "pause")):
        _post_at(client, seconds, f"kind={kind}")
    assert [r["kind"] for r in _rows(db_path)] == ["pause", "resume", "pause"]


@pytest.mark.parametrize(
    "other",
    [
        "kind=reserve&subject=week&value=off",  # another value
        "kind=reserve&subject=five_hour&value=on",  # another subject
        "kind=reserve&subject=week",  # no value is not "on"
    ],
)
def test_a_press_that_differs_is_stored(client, db_path, other):
    _post_at(client, 0, "kind=reserve&subject=week&value=on")
    _post_at(client, 1, other)
    assert len(_rows(db_path)) == 2


def test_the_same_press_on_another_project_is_that_projects_own(client, db_path):
    """Each project is compared with its own requests only, and never answers with another's."""
    mine = _asked(_post_at(client, 0, "kind=pause_project"))
    theirs = _asked(_post_at(client, 1, "kind=pause_project&project=other"))
    again = _asked(_post_at(client, 2, "kind=pause_project"))
    assert [(r["id"], r["project_id"]) for r in _rows(db_path)] == [
        (mine, _project_id(db_path, PROJECT)),
        (theirs, _project_id(db_path, "other")),
    ]
    assert again == mine != theirs


def test_the_console_asking_twice_is_two_requests(db_path):
    conn = metrics.open_db(db_path)
    try:
        project = _project_id(db_path, PROJECT)
        for _ in range(2):
            metrics.add_request(conn, project, "pause", None, None, NOW.isoformat())
    finally:
        conn.close()
    assert len(_rows(db_path)) == 2


def test_a_referer_from_the_same_host_will_do_without_an_origin(client, db_path):
    headers = {"HX-Request": "true", "Referer": f"{SAME}/milestones/f1?project=coucou"}
    assert _post(client, "kind=signoff&subject=f1", headers).status_code == 200
    assert len(_rows(db_path)) == 1


def test_the_project_is_the_one_asked_for(client, db_path):
    assert (
        _post(client, "kind=queue&subject=m1-01-elsewhere&project=other", HTMX).status_code == 200
    )
    assert [r["project_id"] for r in _rows(db_path)] == [_project_id(db_path, "other")]


@pytest.mark.parametrize(
    "headers",
    [
        {},  # a plain form post from anywhere
        {"Origin": SAME},  # no htmx header
        {"HX-Request": "true"},  # neither Origin nor Referer
        {"HX-Request": "true", "Origin": "http://attacker.example"},
        {"HX-Request": "true", "Origin": "http://127.0.0.1:9999"},  # another port, another site
        {"HX-Request": "true", "Origin": "null"},  # a sandboxed frame or a file
        {"HX-Request": "true", "Referer": "http://attacker.example/page"},
        # Origin wins over a Referer that would pass
        {"HX-Request": "true", "Origin": "http://attacker.example", "Referer": f"{SAME}/"},
        {"HX-Request": "false", "Origin": SAME},
    ],
)
@pytest.mark.parametrize("body", ["kind=signoff&subject=f1", "kind=reserve&subject=week&value=on"])
def test_a_post_not_from_the_dashboards_page_gets_403_and_writes_nothing(
    client, db_path, headers, body
):
    response = _post(client, body, headers)
    assert response.status_code == 403
    assert _rows(db_path) == []


def test_a_refused_post_never_opens_the_database_for_writing(client, monkeypatch):
    monkeypatch.setattr(requests, "writable", lambda request: pytest.fail("opened for writing"))
    assert _post(client, "kind=signoff&subject=f1", {"Origin": SAME}).status_code == 403


@pytest.mark.parametrize(
    ("body", "status"),
    [
        ("kind=rm&subject=f1", 400),  # not a request the runner knows
        ("kind=five_hour&value=yes", 400),  # f5-10's Yes and No, replaced by the switches
        ("kind=priority&subject=f7&value=0", 400),  # f6-18's, gone with the number (ADR 45)
        ("subject=f1", 400),
        ("kind=signoff&subject=f1&project=nowhere", 404),  # the dashboard makes no project
    ],
)
def test_a_request_the_runner_cant_take_writes_nothing(client, db_path, body, status):
    assert _post(client, body, HTMX).status_code == status
    assert _rows(db_path) == []
    conn = connect(db_path)
    try:
        assert (
            conn.execute("SELECT count(*) FROM projects WHERE name = 'nowhere'").fetchone()[0] == 0
        )
    finally:
        conn.close()


def test_the_status_shows_the_result_once_the_request_is_done_and_stops_polling(client, db_path):
    _post(client, "kind=signoff&subject=f1", HTMX)
    [row] = _rows(db_path)
    waiting = client.get(f"/requests/{row['id']}")
    assert waiting.status_code == 200
    assert "Asked: the runner will do it." in waiting.text
    assert f'hx-get="/requests/{row["id"]}"' in waiting.text

    conn = metrics.open_db(db_path)
    metrics.finish_request(conn, row["id"], NOW.isoformat(), "signed off <f1> & tagged")
    conn.close()
    done = client.get(f"/requests/{row['id']}")
    assert "signed off &lt;f1&gt; &amp; tagged" in done.text  # the runner's text, escaped
    assert "hx-get" not in done.text and "hx-trigger" not in done.text
    assert "Asked" not in done.text


def test_the_status_of_an_unknown_request_is_404(client):
    assert client.get("/requests/999").status_code == 404


# --- pause and resume on Now (f5-18) -----------------------------------------------------------


def _buttons(html: str) -> dict[str, str]:
    """Now's buttons that post a request: their words -> the kind they post."""
    found = {}
    for attrs, words in re.findall(r"<button([^>]*)>([^<]*)</button>", html):
        if 'hx-post="/requests"' in attrs:
            kind = re.search(r"&#34;kind&#34;: &#34;(\w+)&#34;|\"kind\": \"(\w+)\"", attrs)
            assert kind, attrs
            found[words.strip()] = kind[1] or kind[2]
    return found


def _now_section(client) -> str:
    html = str(client.get("/live").text)
    return html[html.index('<section id="now"') : html.index("</section>", html.index('id="now"'))]


def _paused_at(db_path, since, until=None):
    conn = metrics.open_db(db_path)
    try:
        metrics.add_usage_event(conn, "runner", since, "pause", resets_at=until)
    finally:
        conn.close()


def _now_pause(client) -> tuple[list[str], str]:
    """Now's pause line(s) and the top bar's words, from one /live poll (f28-02). With two
    projects the bar names the one it speaks of; Now, on that project's page, doesn't."""
    html = str(client.get("/live").text)
    now = html[html.index('<section id="now"') : html.index("</section>", html.index('id="now"'))]
    bar = re.search(r'<span class="words" role="status"[^>]*>([^<]*)', html)  # F272: a title
    assert bar, "the top bar's status"
    words = bar[1].removesuffix(f" · {PROJECT}")
    return re.findall(r'<span class="pill warn">([^<]*)</span>', now), words


# The top bar is the one Pause/Resume (f28-02 D3): Now shows the pause in its words, no button.


def test_now_has_no_pause_line_or_button_while_the_runner_runs(serve, db_path):
    client = serve()
    lines, bar = _now_pause(client)
    assert lines == [] and bar.startswith("Running: ")
    assert _buttons(_now_section(client)) == {}


def test_a_pause_asked_shows_on_now_in_the_top_bars_words(serve, db_path):
    client = serve()
    # the top bar's button posts this, as htmx sends it
    assert _post(client, "kind=pause", HTMX).status_code == 200
    assert [(r["kind"], r["subject"], r["value"]) for r in _rows(db_path)] == [
        ("pause", None, None)
    ]
    lines, bar = _now_pause(client)
    assert bar.startswith("Pausing: stopping ")
    assert lines == [bar]
    assert _buttons(_now_section(client)) == {}


def test_now_shows_the_pause_held_without_a_resume_button(serve, db_path):
    client = serve()
    _paused_at(db_path, "2026-10-02T11:40:00+00:00")
    lines, bar = _now_pause(client)
    assert lines == [bar]
    assert bar.startswith("Paused by you since 11:40")
    assert _buttons(_now_section(client)) == {}


def test_a_resume_asked_shows_resuming_on_now_without_a_resume_button(serve, db_path):
    """The owner (F29): the top said "Resuming…" while Now still offered Resume."""
    client = serve()
    _paused_at(db_path, "2026-10-02T11:40:00+00:00")
    assert _post(client, "kind=resume", HTMX).status_code == 200
    assert [r["kind"] for r in _rows(db_path)] == ["resume"]
    lines, bar = _now_pause(client)
    assert lines == [bar] == ["Resuming…"]
    assert _buttons(_now_section(client)) == {}


def test_a_pause_that_ended_shows_no_more(serve, db_path):
    client = serve()
    _paused_at(db_path, "2026-10-02T11:00:00+00:00", "2026-10-02T11:30:00+00:00")
    lines, _ = _now_pause(client)
    assert lines == []
    assert "Paused by you" not in _now_section(client)


def test_no_pause_line_or_button_while_nothing_runs(serve):
    client = serve(live=False)
    lines, _ = _now_pause(client)
    assert lines == []
    assert _buttons(_now_section(client)) == {}


def test_reading_a_status_writes_nothing_and_needs_no_guard(client, db_path):
    _post(client, "kind=reserve&subject=five_hour&value=off", HTMX)
    before = _rows(db_path)
    assert client.get(f"/requests/{before[0]['id']}").status_code == 200
    assert _rows(db_path) == before


# --- files with the owner's words (F268, ADR 49) -----------------------------------------------

PNG = b"\x89PNG\r\n\x1a\n\x00\xff+/ the rest"
PDF = b"%PDF-1.7\n\x00\x01\xfe"
SVG = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
BINARY = "application/octet-stream"


def _sent(name, data, label="image/png"):
    """A file as the page sends it (D1)."""
    return {"name": name, "data": f"data:{label};base64,{base64.b64encode(data).decode()}"}


def _with_files(*files, kind="plant", subject=None):
    return _body(kind, subject, json.dumps({"text": "Look – at this", "files": list(files)}))


def _files(db_path):
    conn = connect(db_path)
    try:
        return [dict(row) for row in conn.execute("SELECT * FROM owner_files ORDER BY id")]
    finally:
        conn.close()


@pytest.mark.parametrize(("kind", "subject"), [("plant", None), ("plan_message", "f7")])
def test_files_are_stored_byte_for_byte_beside_their_request(client, db_path, kind, subject):
    body = _with_files(
        _sent("C:\\shots\\my screen é.png", PNG, "text/plain"),  # the label is never trusted
        _sent("../../etc/spec.pdf", PDF, "application/pdf"),
        _sent("run.log", b"a line\r\n", "text/plain"),
        kind=kind,
        subject=subject,
    )
    assert _post(client, body, HTMX).status_code == 200
    [row] = _rows(db_path)
    files = _files(db_path)
    assert (row["kind"], row["subject"]) == (kind, subject)
    assert json.loads(row["value"]) == {"text": "Look – at this", "files": [f["id"] for f in files]}
    assert [(f["name"], f["mime"], f["size"], f["bytes"]) for f in files] == [
        ("my-screen--.png", "image/png", len(PNG), PNG),
        ("spec.pdf", BINARY, len(PDF), PDF),
        ("run.log", BINARY, 8, b"a line\r\n"),
    ]
    for file in files:
        assert (file["request_id"], file["path"]) == (row["id"], None)
        assert file["created"] == NOW.isoformat()


@pytest.mark.parametrize(
    ("name", "kept"),
    [
        ("", "file"),
        ("folder/", "file"),
        ('a"\r\nX-Evil: 1.png', "a---X-Evil--1.png"),
        ("x" * 100 + ".png", "x" * 76 + ".png"),  # what kind of file it is survives the cut
    ],
)
def test_a_files_name_is_cleaned(client, db_path, name, kept):
    assert _post(client, _with_files(_sent(name, PNG)), HTMX).status_code == 200
    assert [f["name"] for f in _files(db_path)] == [kept]


GOOD = _sent("a.png", PNG)


@pytest.mark.parametrize(
    ("files", "reason"),
    [
        ([GOOD] * 7, "6 files"),
        ("a.png", "list"),
        (None, "list"),
        ({"name": "a.png"}, "list"),
        ([GOOD, 12], "data: URL"),  # an id is the route's to give, never the page's
        ([GOOD, {"name": "a.png"}], "data: URL"),
        ([{"name": 3, "data": GOOD["data"]}], "data: URL"),
        ([{"name": "a.png", "data": "https://example.com/a.png"}], "data: URL"),
        ([{"name": "a.png", "data": "data:text/plain,hello"}], "data: URL"),
        ([{"name": "a.png", "data": "data:image/png;base64,not*base64"}], "data: URL"),
        ([{"name": "a.png", "data": "data:image/png;base64,é"}], "data: URL"),
    ],
)
def test_files_that_cant_be_taken_are_400_and_write_nothing(client, db_path, files, reason):
    body = _body("plant", None, json.dumps({"text": "Look", "files": files}))
    response = _post(client, body, HTMX)
    assert response.status_code == 400
    assert reason in response.json()["detail"]
    assert _rows(db_path) == [] and _files(db_path) == []


def test_a_file_over_the_limit_is_400_and_one_at_the_limit_is_taken(client, db_path, monkeypatch):
    assert requests.MAX_FILE_BYTES == 25 * 1024 * 1024
    monkeypatch.setattr(requests, "MAX_FILE_BYTES", len(PNG))
    response = _post(client, _with_files(GOOD, _sent("big.png", PNG + b"!")), HTMX)
    assert response.status_code == 400
    assert "big.png" in response.json()["detail"] and "25 MB" in response.json()["detail"]
    assert _rows(db_path) == [] and _files(db_path) == []
    assert _post(client, _with_files(*[GOOD] * 6), HTMX).status_code == 200
    assert len(_files(db_path)) == 6


@pytest.mark.parametrize("kind", [k for k in requests.KINDS if k not in ("plant", "plan_message")])
def test_files_on_any_other_kind_are_400_and_write_nothing(client, db_path, kind):
    response = _post(client, _with_files(GOOD, kind=kind, subject="f7"), HTMX)
    assert response.status_code == 400
    assert kind in response.json()["detail"]
    assert _rows(db_path) == [] and _files(db_path) == []


def test_files_from_another_site_get_403_and_write_nothing(client, db_path):
    headers = {"HX-Request": "true", "Origin": "http://attacker.example"}
    assert _post(client, _with_files(GOOD), headers).status_code == 403
    assert _rows(db_path) == [] and _files(db_path) == []


def test_a_write_that_fails_halfway_keeps_neither_the_request_nor_a_file(client, db_path):
    conn = metrics.open_db(db_path)
    conn.execute(
        "CREATE TRIGGER full BEFORE INSERT ON owner_files WHEN NEW.name = 'b.png'"
        " BEGIN SELECT RAISE(ABORT, 'disk full'); END"
    )
    conn.close()
    with pytest.raises(Exception, match="disk full"):
        _post(client, _with_files(GOOD, _sent("b.png", PNG)), HTMX)
    assert _rows(db_path) == [] and _files(db_path) == []


def test_the_same_press_with_the_same_files_is_stored_once(client, db_path):
    first = _asked(_post_at(client, 0, _with_files(GOOD)))
    assert _asked(_post_at(client, 5, _with_files(GOOD))) == first
    assert len(_rows(db_path)) == len(_files(db_path)) == 1
    # the same words with another picture of the same name and size, or with none, are new
    other = _asked(_post_at(client, 6, _with_files(_sent("a.png", PNG[:-1] + b"!"))))
    bare = _asked(_post_at(client, 7, _body("plant", None, '{"text": "Look – at this"}')))
    assert len({first, other, bare}) == 3


def _served(client, db_path, name, data, label="image/png"):
    assert _post(client, _with_files(_sent(name, data, label)), HTMX).status_code == 200
    return client.get(f"/files/{_files(db_path)[-1]['id']}")


@pytest.mark.parametrize(
    ("data", "mime"),
    [
        (PNG, "image/png"),
        (b"\xff\xd8\xff\xe0 jpeg", "image/jpeg"),
        (b"GIF87a gif", "image/gif"),
        (b"GIF89a gif", "image/gif"),
        (b"RIFF\x04\x00\x00\x00WEBP webp", "image/webp"),
    ],
)
def test_a_picture_is_served_inline_with_the_type_of_its_bytes(client, db_path, data, mime):
    response = _served(client, db_path, "a.html", data, "text/html")
    assert (response.status_code, response.content) == (200, data)
    assert response.headers["content-type"] == mime
    assert response.headers["x-content-type-options"] == "nosniff"
    assert "content-disposition" not in response.headers


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("a.svg", SVG),
        ("a.html", b"<script>alert(1)</script>"),
        ("a.png", b"<script>alert(1)</script>"),
        ("a.wav", b"RIFF\x04\x00\x00\x00WAVE"),
        ("spec.pdf", PDF),
        ("empty.txt", b""),
    ],
)
def test_anything_but_a_picture_is_a_download_whatever_its_label(client, db_path, name, data):
    response = _served(client, db_path, name, data, "image/png")
    assert (response.status_code, response.content) == (200, data)
    assert response.headers["content-type"] == BINARY
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-disposition"] == f'attachment; filename="{name}"'


def _moved(db_path, repo, path):
    """The runner's pick (D5): the project's repo, the row's bytes emptied and its path set."""
    conn = metrics.open_db(db_path)
    try:
        metrics.upsert_project(conn, PROJECT, repo=str(repo))
        conn.execute("UPDATE owner_files SET bytes = NULL, path = ?", (str(path),))
    finally:
        conn.close()


def test_after_the_pick_the_file_at_the_rows_path_is_served(client, db_path, tmp_path):
    repo = tmp_path / "repo"
    folder = repo / ".softfield" / "var" / "files" / "f7"
    folder.mkdir(parents=True)
    _served(client, db_path, "a.svg", SVG)
    [file] = _files(db_path)
    stored = folder / "1-1-a.svg"
    stored.write_bytes(SVG)
    for path in (stored, stored.relative_to(repo)):
        _moved(db_path, repo, path)
        response = client.get(f"/files/{file['id']}")
        assert (response.status_code, response.content) == (200, SVG)
        assert response.headers["content-type"] == BINARY
        assert response.headers["x-content-type-options"] == "nosniff"
        assert response.headers["content-disposition"] == 'attachment; filename="a.svg"'
    # the same press again is still the same one, its bytes moved or not (F98 D2)
    assert _post(client, _with_files(_sent("a.svg", SVG)), HTMX).status_code == 200
    assert len(_rows(db_path)) == 1
    stored.unlink()
    assert client.get(f"/files/{file['id']}").status_code == 404


def test_a_path_outside_the_projects_files_is_404(client, db_path, tmp_path):
    repo = tmp_path / "repo"
    files = repo / ".softfield" / "var" / "files"
    files.mkdir(parents=True)
    other = tmp_path / "other" / ".softfield" / "var" / "files" / "a.png"  # another project's
    other.parent.mkdir(parents=True)
    secret = repo / ".softfield" / "var" / "secret.png"
    for path in (other, secret):
        path.write_bytes(PNG)
    (files / "link.png").symlink_to(secret)
    _served(client, db_path, "a.png", PNG)
    [file] = _files(db_path)
    for path in (other, secret, files / ".." / "secret.png", files / "link.png", files, "a\0b"):
        _moved(db_path, repo, path)
        assert client.get(f"/files/{file['id']}").status_code == 404, path


def test_an_unknown_file_or_one_whose_project_has_no_folder_is_404(client, db_path):
    assert client.get("/files/999").status_code == 404
    _served(client, db_path, "a.png", PNG)
    conn = metrics.open_db(db_path)
    conn.execute("UPDATE owner_files SET bytes = NULL, path = '/etc/hostname'")
    conn.close()
    assert client.get(f"/files/{_files(db_path)[0]['id']}").status_code == 404


@pytest.mark.parametrize(
    "value", ['{"text":"a","ask":true}', '{ "text" : "\\u00e9" }', "files", ""]
)
def test_a_value_without_files_is_stored_as_it_came(client, db_path, value):
    body = urlencode({"kind": "plant", "value": value})
    assert _post(client, body, HTMX).status_code == 200
    assert [r["value"] for r in _rows(db_path)] == [value or None]
    assert _files(db_path) == []
