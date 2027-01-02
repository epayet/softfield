"""The Memory page (F180 D5, D7, D8; ADR 59 item 5): what waits for the owner, then every file a
job is told, factory-wide and for the project the picker names."""

import json
import re
import struct
import subprocess
import zlib
from html import unescape
from pathlib import Path
from urllib.parse import quote, unquote

import pytest
from fastapi.testclient import TestClient

from runner import config, memory, metrics
from tests.factory_dashboard.conftest import MACHINE, ORIGIN, STATIC, dropped_looks, open_page

ROOT = Path(__file__).resolve().parents[2]
LONG = "x" * 300  # one unbroken word, wider than a phone


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """This machine's folder: the fixture's factory.toml, and none of the owner's own files."""
    folder = tmp_path / "machine"
    _write(folder / "factory.toml", MACHINE.read_text(encoding="utf-8"))
    monkeypatch.setenv(config.MACHINE_ENV, str(folder / "factory.toml"))
    return folder


@pytest.fixture
def steered(machine: Path) -> Path:
    """The owner's own file, holding the lines the backfill's Change and the report's Forget
    act on."""
    return _write(
        machine / "owner.md",
        "- **Steering from the planning room:** the owner plans and redirects work from the"
        " dashboard, rather than stopping the runner for a chat in a terminal.\n"
        "- **CPU temperature:** about 90 °C is accepted.\n",
    )


@pytest.fixture
def repos(tmp_path: Path) -> dict[str, Path]:
    factory = tmp_path / "softfield"
    _write(factory / "runner/loop.py", "")
    _write(factory / "factory_dashboard/app.py", "")
    _write(
        factory / ".softfield/project.md", f"# Softfield: the rules that hold here only\n{LONG}\n"
    )
    _write(factory / ".softfield/developer.md", "# Notes for developers on Softfield\n")
    _write(factory / "AGENTS.md", "# Softfield's code rules\n")
    _write(factory / ".softfield/reports/2026-11-30.md", "> Forget (you): CPU temperature\n")
    _write(
        factory / ".softfield/memory/backfill.md",
        "> Change (you): Steering from the planning room → Plan from /planning\n"
        "> Remember (softfield): a kept one\n"
        "> Remember (softfield): a dropped one\n",
    )
    travel = tmp_path / "travel-companion"
    _write(travel / ".softfield/project.md", "# Travel: maps first\n")
    return {"softfield": factory, "travel-companion": travel}


@pytest.fixture
def memory_client(db_path, machine, repos) -> TestClient:
    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now
    from tests.factory_dashboard.conftest import NOW

    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, "softfield", repo=str(repos["softfield"]))
        metrics.upsert_project(conn, "travel-companion", repo=str(repos["travel-companion"]))
        lessons = "- moves\n> Remember (engineering): a move is proved by a check anyone can run\n"
        metrics.upsert_milestone(conn, project, "f290-runner-loop", signoff={"lessons": lessons})
        at = "2026-10-01T10:00:00+00:00"
        thread = metrics.planner_thread(conn, project, "f180", at)
        points = [{"n": 1, "outcome": "remember", "action": "Remember (you): answer from the code"}]
        metrics.add_planner_message(conn, thread["id"], "lead", at, "", points=points)
        for subject, result in (("backfill/r2", "kept in project.md"), ("backfill/r3", "dropped")):
            request = metrics.add_request(
                conn, project, memory.REMEMBER, subject, "{}", "2026-12-09"
            )
            metrics.finish_request(conn, request, "2026-12-09", result)
    finally:
        conn.close()
    app = create_app(db_path, "softfield")
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765")


@pytest.fixture
def reply(memory_client: TestClient, db_path: Path) -> int:
    """The id of the lead's message whose point is a remember."""
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT id FROM planner_messages WHERE points LIKE '%answer from the code%'"
        ).fetchone()
        return int(row[0])
    finally:
        conn.close()


def _one(pattern: str, text: str, group: int = 1) -> str:
    found = re.search(pattern, text, re.S)
    assert found, pattern
    return found[group]


def _parts(html: str) -> dict[str, str]:
    """Each part's plate by its heading, in order."""
    plates = re.findall(
        r'<section class="card-plate[^"]*" id="([\w-]+)">(.*?)</section>', html, re.S
    )
    return {_one(r"<h2>([^<]*)</h2>", body): body for _, body in plates}


def _files(part: str) -> list[dict[str, str]]:
    """A part's files: name, who, changed, words (and its classes), whose, open, formatted, raw."""
    found = []
    for block in re.findall(r'<div class="mem-file"[^>]*>(.*?)</details>', part, re.S):
        whose = re.search(r'<span class="whose">([^<]*)</span>', block)
        found.append(
            {
                "name": _one(r'<div class="name">([^<]*)</div>', block),
                "who": _one(r'<span class="who">([^<]*)</span>', block),
                "changed": _one(r'<span class="changed">([^<]*)</span>', block),
                "words": _one(r'<span class="(words[^"]*)">([^<]*)</span>', block, 2),
                "class": _one(r'<span class="(words[^"]*)">', block),
                "whose": whose[1] if whose else "",
                "open": "open" if "<details open>" in block else "",
                "formatted": _one(r'<div class="text formatted">(.*?)</div>', block),
                "raw": _one(r'<div class="text raw">(.*?)</div>', block),
            }
        )
    return found


def test_the_page_shows_waiting_for_you_then_the_three_parts(memory_client):
    html = memory_client.get("/memory?project=softfield").text
    parts = _parts(html)
    assert list(parts) == [
        "Waiting for you",
        "Your preferences",
        "Shipped with Softfield",
        "This project",
    ]
    assert re.search(r'<span class="count">4</span>', parts["Waiting for you"])
    yours = _files(parts["Your preferences"])
    assert [f["name"].rsplit("/", 1)[1] for f in yours] == [
        "owner.md",
        "engineering.md",
        "known-range.md",
    ]
    assert yours[0]["who"] == "read by every Claude job"
    assert "read by the developers too" in parts["Your preferences"]
    shipped = _files(parts["Shipped with Softfield"])
    assert [f["name"] for f in shipped] == [
        "runner/instructions/lead.md",
        "runner/instructions/rules.md",
        "runner/instructions/task-writing.md",
        "runner/instructions/developer.md",
    ]
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    assert shipped[0]["words"] == f"{len(lead.split()):,} words"
    assert re.fullmatch(r"changed \d{1,2} \w{3} \d{4}", shipped[0]["changed"])
    here = _files(parts["This project"])
    assert [f["name"] for f in here] == [
        ".softfield/project.md",
        ".softfield/developer.md",
        "AGENTS.md",
    ]
    assert here[0]["raw"].startswith("# Softfield: the rules that hold here only")
    assert here[0]["words"] == "9 words of 2,000"
    assert here[2]["who"] == "read by every developer and terminal session here"
    # the first file of each part is open, the others folded
    for part in ("Your preferences", "Shipped with Softfield", "This project"):
        assert [f["open"] for f in _files(parts[part])][:2] == ["open", ""]
    # the picker comes back to this page; Memory is lit, fourth in More
    assert '<form class="filters" method="get" action="/memory">' in html
    panel = _one(r'<div class="more-panel">(.*?)</details>', html)
    links = re.findall(r'<a data-i="(\d+)" href="([^"?]*)[^"]*"([^>]*)><b>([^<]*)</b>', panel)
    assert [link[0] for link in links] == [str(i) for i in range(1, 10)]
    assert links[3][1:] == ("/memory", ' aria-current="page"', "Memory")
    assert links[3][0] == "4"


def test_an_own_file_shows_the_authors_default_until_the_owner_has_one(memory_client, machine):
    default = (
        "The author's, shipped as a default: your first Keep, or your own file put in its place,"
        " makes it yours"
    )
    yours = _files(_parts(memory_client.get("/memory?project=softfield").text)["Your preferences"])
    assert [unescape(f["whose"]) for f in yours] == [default] * 3
    owner = (ROOT / "runner/instructions/author/owner.md").read_text(encoding="utf-8")
    assert yours[0]["words"] == f"{len(owner.split()):,} words of 4,000"
    _write(machine / "engineering.md", "- Low ceremony, mine.\n")
    yours = _files(_parts(memory_client.get("/memory?project=softfield").text)["Your preferences"])
    assert [f["whose"].startswith("The author") for f in yours] == [True, False, True]
    assert yours[1]["whose"] == "yours"
    assert yours[1]["name"] == f"{machine}/engineering.md"
    assert yours[1]["raw"] == "- Low ceremony, mine.\n"


@pytest.mark.parametrize(
    ("where", "words", "over"),
    [
        ("engineering.md", 1_001, True),
        ("engineering.md", 1_000, False),
        ("owner.md", 4_001, True),
        ("project.md", 2_001, True),
        ("project.md", 2_000, False),
    ],
)
def test_a_file_past_its_budget_shows_its_count_in_the_warn_ink(
    memory_client, machine, repos, where, words, over
):
    path = (
        repos["softfield"] / ".softfield/project.md" if where == "project.md" else machine / where
    )
    _write(path, "word " * words)
    html = memory_client.get("/memory?project=softfield").text
    found = [
        f
        for part in _parts(html).values()
        for f in _files(part)
        if f["name"].endswith("/" + where) or f["name"] == f".softfield/{where}"
    ]
    assert len(found) == 1
    assert found[0]["words"].startswith(f"{words:,} words of ")
    assert ("over" in found[0]["class"].split()) == over
    css = (STATIC / "dashboard.css").read_text(encoding="utf-8")
    assert re.search(r"\.mem-file \.words\.over \{[^}]*color: var\(--warn-ink\)", css)


def test_the_picker_changes_this_project_only(memory_client):
    ours = _parts(memory_client.get("/memory?project=softfield").text)
    theirs = _parts(memory_client.get("/memory?project=travel-companion").text)
    for part in ("Waiting for you", "Your preferences", "Shipped with Softfield"):
        assert theirs[part] == ours[part], part
    here = _files(theirs["This project"])
    assert [(f["name"], f["raw"]) for f in here] == [
        (".softfield/project.md", "# Travel: maps first\n")
    ]
    assert "travel-companion" in theirs["This project"]


@pytest.mark.usefixtures("steered")
def test_waiting_for_you_shows_each_source_and_not_what_was_kept_or_dropped(
    memory_client: TestClient, reply: int
):
    """D5: every suggestion not yet kept or dropped shows on the Memory page."""
    html = memory_client.get("/memory?project=softfield").text
    waiting = _parts(html)["Waiting for you"]
    plates = re.findall(r'<div class="idea memory[^"]*" id="memory-([^"]+)"[^>]*>', waiting)
    # Debug: print the waiting section if plates is empty
    if not plates:
        # Check if "Nothing waits for you" is rendered
        assert "Nothing waits for you" not in waiting, "No suggestions are waiting"
        # Show what's in the waiting section
        raise AssertionError(f"No plates found. waiting[:1000]={waiting[:1000]!r}")
    assert plates == [
        "f290-r1",  # a sheet's line
        f"f180-m{reply}-r1",  # a planner reply's remember point
        "report-2026-11-30-r1",  # the weekly report
        "backfill-r1",  # the backfill
    ]
    assert "a move is proved by a check anyone can run" in waiting
    assert "a kept one" not in waiting and "a dropped one" not in waiting
    # each a plate with the verb as button text and Drop
    plate_ids = re.findall(r'<div class="idea memory[^"]*" id="memory-([^"]+)"[^>]*>', waiting)
    btn_texts: list[str] = []
    plates_html = _plates(html)
    for pid in plate_ids:
        btn = re.search(r"<button[^>]*>([^<]*)</button>", plates_html[pid], re.S)
        assert btn, pid
        btn_texts.append(btn.group(1))
    assert btn_texts.count("Forget") == 1
    assert btn_texts.count("Remember") == 2
    assert btn_texts.count("Use the new line") == 1
    assert "Keep" not in btn_texts
    for pid in plate_ids:
        # hx-vals is on the button inside the actions div
        vals_match = re.search(r"hx-vals='((?:[^'\\]|\\.)*)'", plates_html[pid])
        assert vals_match, "hx-vals not found on button"
        vals = json.loads(unescape(vals_match.group(1)))
        assert vals["kind"] == "remember"
        assert vals["project"] == "softfield"
    assert unescape(waiting).count('"project": "softfield"') == 8


def test_a_refused_plate_says_verb_again(memory_client, repos, db_path):
    """D4: a refused suggestion's button reads 'Verb again'."""
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT id FROM owner_requests WHERE kind = ? AND subject = ? ORDER BY id DESC LIMIT 1",
            (memory.REMEMBER, "backfill/r2"),
        ).fetchone()
        assert row is not None
        conn.execute(
            "UPDATE owner_requests SET done = '2026-12-09', "
            "result = 'refused: old text' WHERE id = ?",
            (row[0],),
        )
        conn.commit()
    finally:
        conn.close()
    waiting = _parts(memory_client.get("/memory?project=softfield").text)["Waiting for you"]
    assert "Remember again" in waiting


def test_nothing_waiting_says_so(memory_client, repos, db_path):
    conn = metrics.open_db(db_path)
    try:
        conn.execute("UPDATE milestones SET signoff = NULL")
        conn.execute("DELETE FROM planner_messages")
    finally:
        conn.close()
    for name in (".softfield/reports/2026-11-30.md", ".softfield/memory/backfill.md"):
        (repos["softfield"] / name).unlink()
    waiting = _parts(memory_client.get("/memory?project=softfield").text)["Waiting for you"]
    assert re.search(r'<span class="count">0</span>', waiting)
    assert "Nothing waits for you" in waiting


def test_the_page_it_replaces_is_gone():
    """D8: this page replaces f127-02, The files each job gets."""
    assert not (ROOT / ".softfield/tasks/later/f127-02-who-reads-what.md").exists()


def test_remembered_lines_are_drawn_in_the_memory_colour_and_link_their_review(
    memory_client, repos, db_path
):
    """D7: each line under ``## Remembered`` sits in the ``rem`` span; "from F290's review" links
    to that card's page, and a line from the backfill has no link."""
    conn = metrics.open_db(db_path)
    try:
        # the card's full key, as a real review's milestone has it
        conn.execute(
            "UPDATE milestones SET key = 'f290-runner-loop-py-is-6-500'"
            " WHERE key = 'f290-runner-loop'"
        )
        conn.commit()
    finally:
        conn.close()
    _write(
        repos["softfield"] / ".softfield/project.md",
        "# Rules <here>\n- Answer from the code (owner, 2026-10-06, from F290's review)\n\n"
        "## Remembered\n\n"
        "- Prove a move with a check (owner, 2026-12-02, from F290's review)\n"
        "- Plan from /planning (owner, 2026-12-02, from the backfill)\n"
        "- A & B (owner, 2026-12-03, from F999's review)\n\n"
        "## After\n- not remembered\n",
    )
    html = memory_client.get("/memory?project=softfield").text
    text = _files(_parts(html)["This project"])[0]["raw"]
    drawn = re.fullmatch(r'(.*)<span class="rem">(.*)</span>(.*)', text, re.S)
    assert drawn, text
    above, rem, below = drawn.groups()
    # the text above the heading is drawn as before: escaped, no span, no link
    assert above == (
        "# Rules &lt;here&gt;\n"
        "- Answer from the code (owner, 2026-10-06, from F290&#39;s review)\n\n"
    )
    assert below == "\n## After\n- not remembered\n"
    assert rem.startswith("## Remembered\n")
    links = re.findall(r'<a href="([^"]*)">([^<]*)</a>', rem)
    assert links == [
        ("/milestones/f290-runner-loop-py-is-6-500?project=softfield", "from F290&#39;s review")
    ]
    assert re.search(r"Prove a move with a check \(owner, 2026-12-02, <a ", rem)
    backfill = _one(r"(- Plan from /planning[^\n]*)", rem)
    assert backfill == "- Plan from /planning (owner, 2026-12-02, from the backfill)"
    # a review whose card isn't known: words, no link
    assert "- A &amp; B (owner, 2026-12-03, from F999&#39;s review)" in rem
    css = (STATIC / "dashboard.css").read_text(encoding="utf-8")
    assert re.search(r"\.mem-file \.text \.rem \{[^}]*color: var\(--memory\)", css)


OWNER = (
    "# The owner: what they want from the lead\n"
    "\n"
    "> These are the author's, shipped as a default:\n"
    "> one person's opinions.\n"
    "\n"
    "- **Asked only for:**\n"
    "  - accepting ADRs\n"
    "- Read `lead.md`, see [the guide](https://example.com/guide)\n"
    "\n"
    "Plain words & no marks.\n"
)


def test_read_it_opens_on_formatted_and_raw_shows_the_text_as_typed(memory_client, machine):
    """f180-21 (D19): owner.md's ``#`` line is a heading, its ``>`` lines one quote, its
    bullets a list with **bold**, code and a link; Raw is the file escaped, character for
    character; the Formatted tab is the one on."""
    _write(machine / "owner.md", OWNER)
    html = memory_client.get("/memory?project=softfield").text
    owner = _files(_parts(html)["Your preferences"])[0]
    assert owner["name"] == f"{machine}/owner.md"
    assert owner["formatted"] == (
        "<h4>The owner: what they want from the lead</h4>"
        "<blockquote><p>These are the author's, shipped as a default:</p>"
        "<p>one person's opinions.</p></blockquote>"
        "<ul><li><strong>Asked only for:</strong><ul><li>accepting ADRs</li></ul></li>"
        '<li>Read <code>lead.md</code>, see <a href="https://example.com/guide">the guide</a>'
        "</li></ul>"
        "<p>Plain words &amp; no marks.</p>"
    )
    assert unescape(owner["raw"]) == OWNER
    assert "<" not in owner["raw"]
    block = _one(r"<summary>(Read it[^<]*)</summary>(.*?)</details>", html, 0)
    assert "<summary>Read it · as it is now</summary>" in block
    tabs = re.findall(r'<button type="button"( class="on")? data-view="(\w+)"[^>]*>(\w+)<', block)
    assert tabs == [(' class="on"', "formatted", "Formatted"), ("", "raw", "Raw")]
    lede = _one(r'<p class="mem-lede">([^<]*)</p>', html)
    assert unescape(lede) == (
        "What every job is told, as it is now: yours, Softfield's, and this project's. You can"
        " edit your own files, this project's rules and its README here or by hand; for the rest,"
        " say so on any card's thread, or press a suggestion's yellow button below."
    )


def test_a_script_in_a_file_shows_as_text_in_both_tabs(memory_client, repos):
    """A ``<script>`` in a heading, a quote, a bullet, a line and a remembered line is text in
    Formatted and in Raw, never a tag."""
    script = "<script>alert(1)</script>"
    _write(
        repos["softfield"] / ".softfield/project.md",
        f"# {script}\n> {script}\n- {script}\n{script}\n\n## Remembered\n- {script}\n",
    )
    here = _files(_parts(memory_client.get("/memory?project=softfield").text)["This project"])[0]
    for tab in ("formatted", "raw"):
        assert "<script" not in here[tab], tab
        assert here[tab].count("&lt;script&gt;alert(1)&lt;/script&gt;") == 5, tab


def test_formatted_keeps_the_remembered_section_in_the_memory_colour_with_its_links(
    memory_client, repos, db_path
):
    """D19: under Formatted, the ``## Remembered`` heading and its list carry ``rem`` (the
    memory colour); "from F290's review" links to its card as in Raw, the backfill's line has
    no link, and the section after it is drawn plain."""
    conn = metrics.open_db(db_path)
    try:
        conn.execute(
            "UPDATE milestones SET key = 'f290-runner-loop-py-is-6-500'"
            " WHERE key = 'f290-runner-loop'"
        )
        conn.commit()
    finally:
        conn.close()
    _write(
        repos["softfield"] / ".softfield/project.md",
        "# Rules\n\n## Remembered\n\n"
        "- **Prove a move:** with a check (owner, 2026-12-02, from F290's review)\n"
        "- Plan from /planning (owner, 2026-12-02, from the backfill)\n\n"
        "## After\n- not remembered\n",
    )
    here = _files(_parts(memory_client.get("/memory?project=softfield").text)["This project"])[0]
    link = '<a href="/milestones/f290-runner-loop-py-is-6-500?project=softfield">'
    assert here["formatted"] == (
        "<h4>Rules</h4>"
        '<h5 class="rem">Remembered</h5><ul class="rem">'
        f"<li><strong>Prove a move:</strong> with a check (owner, 2026-12-02, {link}"
        "from F290&#39;s review</a>)</li>"
        "<li>Plan from /planning (owner, 2026-12-02, from the backfill)</li></ul>"
        "<h5>After</h5><ul><li>not remembered</li></ul>"
    )
    assert link in here["raw"]
    css = (STATIC / "dashboard.css").read_text(encoding="utf-8")
    assert re.search(r"\.mem-file \.formatted h5\.rem, [^{]*ul\.rem \{[^}]*var\(--memory\)", css)


def _mine(part: str) -> list[str]:
    """The names of a part's files whose facts say "yours"."""
    blocks = re.split(r'<div class="mem-file"[^>]*>', part)[1:]
    return [
        _one(r'<div class="name">([^<]*)</div>', block)
        for block in blocks
        if '<span class="whose">yours</span>' in block
    ]


def test_your_own_files_show_their_path_yours_and_edit_with_no_line_about_it(
    memory_client, machine
):
    """F440 D11: engineering.md, once the owner has their own, says "yours" beside its path and
    Edit, and no sentence explains that; the others don't say "yours"."""
    _write(machine / "engineering.md", "- Low ceremony, mine.\n")
    html = memory_client.get("/memory?project=softfield").text
    parts = _parts(html)
    mine = f"{machine}/engineering.md"
    assert _mine(parts["Your preferences"]) == [mine]
    assert "engineering.md" in _editable(parts["Your preferences"])
    assert _mine(parts["Shipped with Softfield"]) == []
    assert _mine(parts["This project"]) == []
    for gone in ("This file is yours", "The next job reads it", "change it in any editor"):
        assert gone not in html, gone


def test_the_tabs_switch_in_place_with_no_request(page, memory_client, machine):
    _write(machine / "owner.md", OWNER)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator("#part-yours .mem-file").first
    formatted, raw = file.locator(".text.formatted"), file.locator(".text.raw")
    assert formatted.is_visible() and not raw.is_visible()
    asked: list[str] = []
    page.on("request", lambda r: asked.append(r.url))
    file.get_by_role("button", name="Raw").click()
    assert raw.is_visible() and not formatted.is_visible()
    assert file.get_by_role("button", name="Raw").get_attribute("aria-pressed") == "true"
    assert raw.inner_text().startswith("# The owner: what they want")
    file.get_by_role("button", name="Formatted").click()
    assert formatted.is_visible() and not raw.is_visible()
    assert file.locator(".formatted h4").inner_text() != ""
    assert asked == []


def test_nothing_on_a_phone_scrolls_sideways(page, memory_client):
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, memory_client, "/memory?project=softfield")
    page.evaluate("() => document.querySelectorAll('details').forEach((d) => { d.open = true; })")
    wide = page.evaluate("() => document.documentElement.scrollWidth")
    assert wide <= 390


def _plates(html: str) -> dict[str, str]:
    """Each waiting memory plate's HTML by its id, up to its "on its way" line."""
    waiting = _parts(html)["Waiting for you"]
    return dict(
        re.findall(
            r'<div class="idea memory[^"]*" id="memory-([^"]+)"[^>]*>(.*?)<span class="way"',
            waiting,
            re.S,
        )
    )


@pytest.mark.usefixtures("steered")
def test_a_remember_or_change_plate_has_edit_and_a_forget_plate_has_none(memory_client, reply):
    """f180-19 D15: Edit on each Remember and Change plate, none on the Forget one; the verb
    button carries the words it takes while the box is open."""
    plates = _plates(memory_client.get("/memory?project=softfield").text)
    edits = {key: ">Edit</button>" in plate for key, plate in plates.items()}
    assert edits == {
        "f290-r1": True,  # Remember
        f"f180-m{reply}-r1": True,  # Remember
        "report-2026-11-30-r1": False,  # Forget
        "backfill-r1": True,  # Change
    }
    labels = {
        key: re.findall(r'data-editing-label="([^"]*)"', plate) for key, plate in plates.items()
    }
    assert labels["f290-r1"] == ["Remember this"]
    assert labels["backfill-r1"] == ["Use my words"]
    assert labels["report-2026-11-30-r1"] == []
    assert 'data-editing"' not in plates["report-2026-11-30-r1"]


@pytest.mark.usefixtures("steered")
def test_edit_opens_the_change_plates_new_line_and_cancel_leaves_it_as_it_was(page, memory_client):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    box = plate.locator("textarea[data-editing]")
    go = plate.locator(".actions .btn.go[data-press]")
    assert not box.is_visible() and go.text_content() == "Use the new line"
    plate.get_by_role("button", name="Edit").click()
    # the box holds the new line, not the struck-through old one
    assert box.is_visible() and box.input_value() == "Plan from /planning"
    assert go.text_content() == "Use my words"
    assert plate.locator(".hint[data-editing]").inner_text() == (
        "Your words replace the line under Now."
    )
    assert not plate.get_by_text("Would become").is_visible()
    assert plate.get_by_role("button", name="Cancel").is_visible()
    assert not plate.locator("summary", has_text="Drop…").is_visible()
    assert not plate.locator("q").is_visible()
    assert plate.locator(".old").is_visible()
    box.fill("something else")
    plate.get_by_role("button", name="Cancel").click()
    assert not box.is_visible() and go.text_content() == "Use the new line" and go.is_enabled()
    assert plate.get_by_role("button", name="Edit").is_visible()
    assert plate.locator("summary", has_text="Drop…").is_visible()
    assert (
        plate.locator("q").is_visible()
        and not plate.get_by_role("button", name="Cancel").is_visible()
    )
    # a Remember plate's box holds its line, and its button says Remember this
    remember = page.locator("#memory-f290-r1")
    remember.get_by_role("button", name="Edit").click()
    assert (
        remember.locator("textarea[data-editing]").input_value()
        == "a move is proved by a check anyone can run"
    )
    assert remember.locator(".actions .btn.go[data-press]").text_content() == "Remember this"


def _requests(db_path: Path, subject: str) -> list[tuple[str, dict[str, object]]]:
    """The open requests posted for one plate's subject: kind and value, oldest first."""
    conn = metrics.open_db(db_path)
    try:
        rows = conn.execute(
            "SELECT kind, value FROM owner_requests WHERE subject = ? AND done IS NULL ORDER BY id",
            (subject,),
        ).fetchall()
    finally:
        conn.close()
    return [(kind, json.loads(value)) for kind, value in rows]


@pytest.mark.usefixtures("steered")
def test_use_my_words_posts_the_box_words_and_keeps_verb_scope_and_old(
    page, memory_client, db_path
):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    plate.get_by_role("button", name="Edit").click()
    plate.locator("textarea[data-editing]").fill("Plan and steer from /planning")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.get_by_role("button", name="Use my words").click()
    assert "on-its-way" in (plate.get_attribute("class") or "")
    # its own words, not an idea plate's "planted" (F380's review)
    assert plate.locator(".way").inner_text() == "On its way · written at the runner's next pick"
    assert _requests(db_path, "backfill/r1") == [
        (
            memory.REMEMBER,
            {
                "keep": True,
                "verb": "change",
                "scope": "you",
                "text": "Plan and steer from /planning",
                "old": "Steering from the planning room",
            },
        )
    ]


@pytest.mark.usefixtures("steered")
def test_after_cancel_the_verb_button_sends_the_lines_own_words(page, memory_client, db_path):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    plate.get_by_role("button", name="Edit").click()
    plate.locator("textarea[data-editing]").fill("not these words")
    plate.get_by_role("button", name="Cancel").click()
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.get_by_role("button", name="Use the new line", exact=True).click()
    assert [value["text"] for _, value in _requests(db_path, "backfill/r1")] == [
        "Plan from /planning"
    ]


NEW_LINE = (
    "Steering from the planning room: the owner plans from **the dashboard**, not a terminal."
)


def _change(repos: dict[str, Path]) -> None:
    """The backfill's Change, its new line close enough to the old one to mark single words."""
    _write(
        repos["softfield"] / ".softfield/memory/backfill.md",
        f"> Change (you): Steering from the planning room → {NEW_LINE}\n",
    )


@pytest.mark.usefixtures("steered")
def test_struck_words_are_struck_and_new_words_are_washed(page, memory_client, repos):
    _change(repos)
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    struck = plate.locator("del").first
    assert struck.evaluate("(el) => getComputedStyle(el).textDecorationLine") == "line-through"
    washed = plate.locator("ins").first.evaluate("(el) => getComputedStyle(el).backgroundColor")
    ground = plate.evaluate("(el) => getComputedStyle(el).backgroundColor")
    assert washed not in (ground, "rgba(0, 0, 0, 0)")


@pytest.mark.usefixtures("steered")
@pytest.mark.parametrize("width", [390, 1280])
def test_the_two_lines_stack_on_a_phone_and_sit_side_by_side_on_a_desk(
    page, memory_client, repos, width
):
    _change(repos)
    page.set_viewport_size({"width": width, "height": 844})
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    now, becomes = (box.bounding_box() for box in plate.locator(".mem-line").all())
    if width == 390:
        assert becomes["y"] >= now["y"] + now["height"]
        assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
    else:
        assert becomes["y"] == now["y"] and becomes["x"] >= now["x"] + now["width"]


@pytest.mark.usefixtures("steered")
def test_ask_the_lead_quotes_the_new_line_in_full_without_tags(page, memory_client, repos):
    _change(repos)
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    plate.get_by_role("button", name="Ask the lead").click()
    quoted = plate.locator("textarea[data-ask-box]").input_value()
    assert quoted == f"> Change (you): {NEW_LINE.replace('**', '')}\n\n"


def test_an_empty_box_or_only_spaces_sends_nothing(page, memory_client, db_path):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    plate.get_by_role("button", name="Edit").click()
    box, go = (
        plate.locator("textarea[data-editing]"),
        plate.get_by_role("button", name="Remember this"),
    )
    for words in ("", "  \n "):
        box.fill(words)
        assert go.is_disabled(), repr(words)
        go.click(force=True)
    box.fill("a move is proved by a check")
    assert go.is_enabled()
    assert _requests(db_path, "f290/r1") == []
    assert "on-its-way" not in (plate.get_attribute("class") or "")


def test_every_waiting_plate_shows_ask_the_lead_button(memory_client):
    """Every waiting plate has "Ask the lead"."""
    plates = _plates(memory_client.get("/memory?project=softfield").text)
    for plate_id, plate_html in plates.items():
        assert ">Ask the lead</button>" in plate_html, f"plate {plate_id} missing Ask the lead"


def test_ask_the_lead_posts_plan_message_to_the_right_thread_for_a_reviews_suggestion(
    page, memory_client, db_path
):
    """Ask the lead on a review's suggestion posts plan_message to that card's thread,
    with the quoted line first and about set."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    # Click "Ask the lead" to open the box
    plate.get_by_role("button", name="Ask the lead").click()
    box = plate.locator("textarea[data-ask-box]")
    assert box.is_visible()
    # The box starts with the quoted line (f290-r1 has scope "engineering")
    assert (
        "> Remember (engineering): a move is proved by a check anyone can run" in box.input_value()
    )
    # Type a question
    box.fill("What does this mean for the factory?")
    # Send
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.get_by_role("button", name="Send").click()
    # Check the request
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT kind, subject, value FROM owner_requests "
            "WHERE done IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row[0] == "plan_message"
        assert row[1] == "f290"  # the card's short key is the thread
        value = json.loads(row[2])
        assert "What does this mean for the factory?" in value["text"]
        assert "Remember (engineering): a move is proved by a check anyone can run" in value["text"]
        assert value["about"] == "f290/r1"
        assert value["comments"] == {}
    finally:
        conn.close()


def test_ask_the_lead_posts_plan_message_to_a_replies_thread(page, memory_client, db_path, reply):
    """Ask the lead on a reply's suggestion posts to that thread."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator(f"#memory-f180-m{reply}-r1")
    plate.get_by_role("button", name="Ask the lead").click()
    box = plate.locator("textarea[data-ask-box]")
    box.fill("Can you clarify?")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.get_by_role("button", name="Send").click()
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT kind, subject, value FROM owner_requests "
            "WHERE done IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row[0] == "plan_message"
        assert row[1] == "f180"  # the thread
        value = json.loads(row[2])
        assert value["about"] == f"f180/m{reply}/r1"
    finally:
        conn.close()


def test_ask_the_lead_posts_plan_message_to_general_for_backfill(page, memory_client, db_path):
    """Ask the lead on the backfill's suggestion posts to the general thread."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    plate.get_by_role("button", name="Ask the lead").click()
    box = plate.locator("textarea[data-ask-box]")
    box.fill("About this one?")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.get_by_role("button", name="Send").click()
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT kind, subject, value FROM owner_requests "
            "WHERE done IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row[0] == "plan_message"
        assert row[1] == "general"
        value = json.loads(row[2])
        assert value["about"] == "backfill/r1"
    finally:
        conn.close()


def test_after_sending_ask_the_lead_shows_asked_with_thread_link(page, memory_client, db_path):
    """After sending, the plate shows "Asked the lead · <first words> · <thread> ›"
    with a link to /planning/<thread>, and its other buttons stay."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    plate.get_by_role("button", name="Ask the lead").click()
    box = plate.locator("textarea[data-ask-box]")
    box.fill("What does this mean?")
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        plate.get_by_role("button", name="Send").click()
    # Verify the request was stored with the right about value
    conn = metrics.open_db(db_path)
    try:
        # Check all plan_message requests
        all_rows = conn.execute(
            "SELECT id, kind, value FROM owner_requests WHERE kind = 'plan_message' ORDER BY id"
        ).fetchall()
        # Find the one with about='f290/r1'
        found = None
        for rid, kind, value in all_rows:
            import json as _json

            try:
                v = _json.loads(value)
            except json.JSONDecodeError, TypeError:
                continue
            if v.get("about") == "f290/r1":
                found = (rid, kind, value)
                break
        assert found, (
            f"plan_message request with about='f290/r1' not found. "
            f"All plan_message rows: {all_rows}"
        )
    finally:
        conn.close()
    # Re-fetch to see the asked state
    html = memory_client.get("/memory?project=softfield").text
    parts = _parts(html)
    waiting = parts["Waiting for you"]
    plate_html = re.search(
        r'<div class="idea memory[^"]*" id="memory-f290-r1"[^>]*>(.*?)<span class="way"',
        waiting,
        re.S,
    )
    assert plate_html, "f290-r1 plate not found"
    # The plate should show the asked state
    asked = re.search(r'<span class="asked">(.*)</span>', plate_html.group(1), re.S)
    assert asked, "Asked span not found"
    text = asked.group(1)
    assert "Asked the lead" in text
    assert "What does this mean" in text
    assert "›" in text
    # Check the link
    link = re.search(r'<a href="([^"]*)">[^<]*›</a>', plate_html.group(1))
    assert link, "Thread link not found"
    assert "/planning/f290" in link.group(1)
    # Other buttons should stay
    assert ">Remember</button>" in plate_html.group(1)
    assert ">Edit</button>" in plate_html.group(1)
    assert "<summary>Drop…</summary>" in plate_html.group(1)
    assert ">Drop it</button>" in plate_html.group(1)


def test_an_empty_question_sends_nothing(page, memory_client, db_path):
    """An empty question sends nothing."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    plate.get_by_role("button", name="Ask the lead").click()
    box = plate.locator("textarea[data-ask-box]")
    assert box.is_visible()
    # Clear the box to simulate an empty question
    box.fill("")
    # The send button should be disabled for empty input
    send = plate.get_by_role("button", name="Send")
    assert send.is_disabled()
    # Try to force click
    send.click(force=True)
    # No new request should be posted
    count_before = len(_requests(db_path, "f290/r1"))
    assert count_before == 0
    # The box should still be visible
    assert box.is_visible()


def test_cancel_hides_the_box_and_asks_again_opens_on_quote(page, memory_client):
    """On the plate #memory-f290-r1: Ask the lead, then Cancel, hides the box,
    Send and the hint and shows Ask the lead again; pressing it again opens
    the box on the quoted line alone."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    ask_btn = plate.get_by_role("button", name="Ask the lead")
    box = plate.locator("textarea[data-ask-box]")
    send_btn = plate.get_by_role("button", name="Send")
    hint = plate.locator("[data-ask-hint]")
    # Open the box
    ask_btn.click()
    assert box.is_visible()
    assert send_btn.is_visible()
    assert hint.is_visible()
    assert not ask_btn.is_visible()
    # Cancel
    plate.get_by_role("button", name="Cancel").click()
    assert not box.is_visible()
    assert not send_btn.is_visible()
    assert not hint.is_visible()
    assert ask_btn.is_visible()
    # Press Ask the lead again
    ask_btn.click()
    assert box.is_visible()
    value = box.input_value()
    assert value == "> Remember (engineering): a move is proved by a check anyone can run\n\n"


def test_send_posts_quote_once_with_words(page, memory_client, db_path):
    """Words typed after the quote, then Send, post a text that is exactly
    the quoted line, a blank line and those words, the quote once; the box
    is then hidden and Ask the lead shows again."""
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    ask_btn = plate.get_by_role("button", name="Ask the lead")
    box = plate.locator("textarea[data-ask-box]")
    send_btn = plate.get_by_role("button", name="Send")
    # Open the box
    ask_btn.click()
    assert box.is_visible()
    # Type words after the quote
    box.fill("What does this mean for the factory?")
    # Send
    with page.expect_response(lambda r: r.url.endswith("/requests")):
        send_btn.click()
    # Check the request value
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT kind, subject, value FROM owner_requests "
            "WHERE done IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row[0] == "plan_message"
        value = json.loads(row[2])
        quote = "> Remember (engineering): a move is proved by a check anyone can run\n\n"
        expected_text = quote + "What does this mean for the factory?"
        assert value["text"] == expected_text
        # The quote appears exactly once
        assert (
            value["text"].count(
                "Remember (engineering): a move is proved by a check anyone can run"
            )
            == 1
        )
    finally:
        conn.close()
    # The box should be hidden and Ask the lead should show again
    assert not box.is_visible()
    assert ask_btn.is_visible()


def _second_project_shares_the_keys(db_path: Path) -> int:
    """travel-companion gets a card f290 and a thread f180, keys softfield has too, and a
    thread m18 of its own; the id of a remember reply in its f180 thread."""
    conn = metrics.open_db(db_path)
    try:
        travel = metrics.upsert_project(conn, "travel-companion")
        metrics.upsert_milestone(conn, travel, "f290-maps")
        at = "2026-10-02T10:00:00+00:00"
        metrics.planner_thread(conn, travel, "m18", at)
        thread = metrics.planner_thread(conn, travel, "f180", at)
        points = [{"n": 1, "outcome": "remember", "action": "Remember (you): maps first"}]
        return metrics.add_planner_message(conn, thread["id"], "lead", at, "", points=points)
    finally:
        conn.close()


def _links(html: str) -> list[tuple[str, str]]:
    return [
        (unescape(href), unescape(text))
        for href, text in re.findall(r'<a href="([^"]*)">(from [^<]*)</a>', html)
    ]


def _lines(*words: str) -> str:
    return "## Remembered\n\n" + "".join(f"- A rule (owner, 2026-12-02, from {w})\n" for w in words)


def test_each_kind_of_source_links_in_formatted_and_raw_and_the_backfill_does_not(
    memory_client, repos
):
    words = (
        "F290's review",
        "F180's thread",
        "the general thread",
        "the report of 2026-11-23",
        "the backfill",
        "F999's thread",
    )
    _write(repos["softfield"] / ".softfield/project.md", _lines(*words))
    here = _files(_parts(memory_client.get("/memory?project=softfield").text)["This project"])[0]
    for tab in ("formatted", "raw"):
        assert _links(here[tab]) == [
            ("/milestones/f290-runner-loop?project=softfield", "from F290's review"),
            ("/planning/f180?project=softfield", "from F180's thread"),
            ("/planning/general?project=softfield", "from the general thread"),
            ("/reports/2026-11-23", "from the report of 2026-11-23"),
        ], tab
        text = unescape(here[tab])
        assert "from the backfill)" in text and "from F999's thread)" in text, tab


def test_a_key_two_projects_share_links_from_a_project_file_only(
    memory_client, repos, machine, db_path
):
    _second_project_shares_the_keys(db_path)
    words = ("F290's review", "F180's thread", "M18's thread", "the general thread")
    _write(machine / "owner.md", _lines(*words))
    for repo in repos.values():
        _write(repo / ".softfield/project.md", _lines(*words))
    m18 = ("/planning/m18?project=travel-companion", "from M18's thread")
    general = ("/planning/general?project=softfield", "from the general thread")
    for project, card in (("softfield", "f290-runner-loop"), ("travel-companion", "f290-maps")):
        parts = _parts(memory_client.get(f"/memory?project={project}").text)
        own = _files(parts["Your preferences"])[0]
        here = _files(parts["This project"])[0]
        expected = [
            (f"/milestones/{card}?project={project}", "from F290's review"),
            (f"/planning/f180?project={project}", "from F180's thread"),
            *([m18] if project == "travel-companion" else []),
            (f"/planning/general?project={project}", "from the general thread"),
        ]
        for tab in ("formatted", "raw"):
            assert _links(own[tab]) == [m18, general], (project, tab)
            assert _links(here[tab]) == expected, (project, tab)


def test_a_general_threads_plate_links_and_asks_on_that_thread(memory_client, db_path):
    conn = metrics.open_db(db_path)
    try:
        at = "2026-10-02T10:00:00+00:00"
        travel = metrics.upsert_project(conn, "travel-companion")
        thread = metrics.planner_thread(conn, travel, "general", at)
        action = "Remember (travel-companion): maps first"
        points = [{"n": 1, "outcome": "remember", "action": action}]
        said = metrics.add_planner_message(conn, thread["id"], "lead", at, "", points=points)
    finally:
        conn.close()
    html = memory_client.get("/memory?project=softfield").text
    assert _links(_plates(html)[f"general-m{said}-r1"]) == [
        ("/planning/general?project=travel-companion", "from the general thread")
    ]
    # Ask the lead goes to the thread, not to "general/m<n>", which names none
    opening = _one(rf'(<div class="idea memory[^>]* id="memory-general-m{said}-r1"[^>]*>)', html)
    assert 'data-thread="general"' in opening


def test_a_plates_source_links_to_the_messages_project(memory_client, reply, db_path):
    theirs = _second_project_shares_the_keys(db_path)
    plates = _plates(memory_client.get("/memory?project=softfield").text)
    assert _links(plates[f"f180-m{reply}-r1"]) == [
        ("/planning/f180?project=softfield", "from F180's thread")
    ]
    assert _links(plates[f"f180-m{theirs}-r1"]) == [
        ("/planning/f180?project=travel-companion", "from F180's thread")
    ]
    # a review's key that both projects have: words, no link; a report's week links
    assert _links(plates["f290-r1"]) == []
    assert "from F290&#39;s review" in plates["f290-r1"]
    assert _links(plates["report-2026-11-30-r1"]) == [
        ("/reports/2026-11-30", "from the report of 2026-11-30")
    ]
    assert _links(plates["backfill-r1"]) == []
    assert "from the backfill" in plates["backfill-r1"]


def _editable(part: str) -> list[str]:
    """The names, last step only, of a part's files that carry an Edit button."""
    return [
        _one(r'<div class="name">([^<]*)</div>', block).rsplit("/", 1)[-1]
        for block in re.split(r'<div class="mem-file[ "]', part)[1:]
        if "data-edit " in block
    ]


def test_only_the_files_the_owner_may_change_have_edit(memory_client):
    parts = _parts(memory_client.get("/memory?project=softfield").text)
    assert _editable(parts["Your preferences"]) == [
        "owner.md",
        "engineering.md",
        "known-range.md",
    ]
    assert _editable(parts["Shipped with Softfield"]) == []
    assert _editable(parts["This project"]) == ["project.md", "README.md"]


def test_this_project_says_once_that_a_change_is_saved_on_its_main(memory_client, repos):
    _write(repos["softfield"] / "README.md", "# Softfield\n")
    html = unescape(memory_client.get("/memory?project=softfield").text)
    assert html.count("Saved on softfield's main") == 1
    here = unescape(_parts(memory_client.get("/memory?project=softfield").text)["This project"])
    assert here.index(SAVED_ON) < here.index('class="mem-file')


def _ask(db_path: Path, kind: str, subject: str, value: object, result: str | None = None) -> None:
    conn = metrics.open_db(db_path)
    try:
        project = metrics.find_project(conn, "softfield")
        assert project is not None
        request = metrics.add_request(
            conn, project, kind, subject, json.dumps(value), "2026-12-24T10:00:00+00:00"
        )
        if result is not None:
            metrics.finish_request(conn, request, "2026-12-24T10:05:00+00:00", result)
    finally:
        conn.close()


def test_a_held_file_has_edit_off_with_the_reason(page, memory_client, machine, db_path):
    kept = {"keep": True, "verb": "remember", "scope": "engineering", "text": "x", "old": ""}
    _ask(db_path, memory.REMEMBER, "backfill/r9", kept)
    open_page(page, memory_client, "/memory?project=softfield")
    owner = page.locator("#part-yours .mem-file").nth(0)
    engineering = page.locator("#part-yours .mem-file").nth(1)
    assert owner.locator("[data-edit]").is_enabled()
    assert engineering.locator("[data-edit]").is_disabled()
    assert engineering.locator(".held").inner_text() == (
        "Held: a Remember for this file is on its way. Edit after the runner's next pick."
    )


HELD = "Held: a Remember for this file is on its way. Edit after the runner's next pick."


def test_a_line_kept_above_holds_its_file_at_the_press(page, memory_client, machine):
    """The owner's rule (F401 D4) without a reload: Remember, then that file's Edit is off."""
    open_page(page, memory_client, "/memory?project=softfield")
    owner = page.locator('.mem-file[data-key="you"]')
    engineering = page.locator('.mem-file[data-key="engineering"]')
    page.locator('.idea.memory[data-scope="engineering"] .btn.go[data-press]').click()
    engineering.locator(".held").wait_for()
    assert engineering.locator(".held").inner_text() == HELD
    assert engineering.locator("[data-edit]").is_disabled()
    assert owner.locator("[data-edit]").is_enabled() and not owner.locator(".held").is_visible()


def test_a_line_kept_while_the_box_is_open_loses_no_words(page, memory_client, machine):
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator('.mem-file[data-key="engineering"]')
    file.locator("[data-edit]").click()
    file.locator("textarea").fill("my words")
    with page.expect_response("**/requests"):
        page.locator('.idea.memory[data-scope="engineering"] .btn.go[data-press]').click()
    assert file.locator("textarea").input_value() == "my words"
    assert file.locator("[data-save]").is_enabled()
    file.get_by_role("button", name="Cancel").click()
    assert file.locator(".held").inner_text() == HELD
    assert file.locator("[data-edit]").is_disabled()


def test_a_dropped_line_holds_nothing(page, memory_client, machine):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator('.idea.memory[data-scope="engineering"]')
    plate.locator("summary", has_text="Drop…").click()
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Drop it").click()
    assert page.locator('.mem-file[data-key="engineering"] [data-edit]').is_enabled()


def _drop(page, key: str, why: str):
    """Press "Drop…", type ``why``, press "Drop it"; the plate."""
    plate = page.locator(f"#memory-{key}")
    plate.locator("summary", has_text="Drop…").click()
    plate.get_by_label("Why not? (optional)").fill(why)
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Drop it").click()
    return plate


SAID = 'too <b>narrow</b>, a "one-off"'
DROPPING = "On its way · dropped at the runner's next pick"


@pytest.mark.parametrize(
    ("typed", "why"),
    [(f"  {SAID}  ", SAID), ("", ""), ("   ", "")],
    ids=["words", "empty", "spaces"],
)
def test_drop_it_posts_the_reason_and_the_plate_says_so_at_once_and_after_a_reload(
    page, memory_client, db_path, typed, why
):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = _drop(page, "backfill-r1", typed)
    way = f"{DROPPING} · “{why}”" if why else DROPPING
    for _ in ("at the press", "after a reload"):
        assert "on-its-way" in (plate.get_attribute("class") or "")
        assert plate.locator(".actions").count() == 0
        assert plate.locator(".way").inner_text() == way
        assert plate.locator(".way b").count() == 0
        page.reload()
    assert _requests(db_path, "backfill/r1") == [
        (
            memory.REMEMBER,
            {
                "keep": False,
                "verb": "change",
                "scope": "you",
                "text": "Plan from /planning",
                "old": "Steering from the planning room",
                "why": why,
            },
        )
    ]


def test_a_kept_lines_on_its_way_words_stay_after_a_reload(page, memory_client):
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-f290-r1")
    with page.expect_response("**/requests"):
        plate.locator(".actions .btn.go[data-press]").click()
    for _ in ("at the press", "after a reload"):
        assert plate.locator(".way").inner_text() == (
            "On its way · written at the runner's next pick"
        )
        page.reload()


def test_a_dropped_line_leaves_the_memory_page_and_is_grey_on_the_report(
    page, memory_client, db_path, repos
):
    _write(
        repos["softfield"] / ".softfield/reports/2026-11-30.md",
        "# Week\n\n## The whole factory\n\nQuiet.\n\n> Forget (you): CPU temperature\n",
    )
    open_page(page, memory_client, "/memory?project=softfield")
    _drop(page, "report-2026-11-30-r1", SAID)
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute("SELECT id FROM owner_requests WHERE done IS NULL").fetchone()
        metrics.finish_request(conn, row[0], "2026-12-25", memory.DROPPED)
    finally:
        conn.close()
    page.reload()
    assert page.locator("#memory-report-2026-11-30-r1").count() == 0
    open_page(page, memory_client, "/reports/2026-11-30")
    plate = page.locator("#memory-report-2026-11-30-r1")
    assert plate.locator(".verdict").inner_text().lower().startswith("dropped")
    assert plate.locator(".verdict q").inner_text() == f"“{SAID}”"
    assert plate.locator("b b, .verdict b").count() == 0
    assert plate.locator("button, summary").count() == 0
    assert dropped_looks(plate) == {
        "grey": True,
        "sunk": True,
        "muted": True,
        "struck": True,
        "words": 1,
    }


def test_the_open_box_and_drop_it_fit_a_phones_plate(page, memory_client):
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, memory_client, "/memory?project=softfield")
    plate = page.locator("#memory-backfill-r1")
    plate.locator("summary", has_text="Drop…").click()
    edge = plate.bounding_box()
    for inside in (
        plate.get_by_label("Why not? (optional)"),
        plate.get_by_role("button", name="Drop it"),
    ):
        box = inside.bounding_box()
        assert box["x"] >= edge["x"] and box["x"] + box["width"] <= edge["x"] + edge["width"]
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
    # a reason that is one long word wraps on the plate on its way
    plate.get_by_label("Why not? (optional)").fill(LONG)
    with page.expect_response("**/requests"):
        plate.get_by_role("button", name="Drop it").click()
    assert page.evaluate("() => document.documentElement.scrollWidth") <= 390
    way = plate.locator(".way")
    assert way.evaluate("(el) => el.scrollWidth <= el.parentElement.clientWidth")
    box = way.bounding_box()
    assert box["x"] + box["width"] <= edge["x"] + edge["width"]


def test_a_refused_save_keeps_the_text_and_saves_against_the_file_now(
    page, memory_client, machine, db_path
):
    _write(machine / "owner.md", "the file now\n")
    result = "not saved: owner.md changed after you opened it"
    _ask(db_path, memory.SAVE_MEMORY, "you", {"text": "\nmy words\n", "base": "old"}, result)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator("#part-yours .mem-file").first
    assert file.locator(".refused").inner_text() == (
        "Not saved: owner.md changed after you opened it"
    )
    assert file.locator("textarea").input_value() == "\nmy words\n"
    with page.expect_response("**/requests"):
        file.locator("[data-save]").click()
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute("SELECT value FROM owner_requests ORDER BY id DESC LIMIT 1").fetchone()
    finally:
        conn.close()
    assert json.loads(row[0]) == {
        "text": "\nmy words\n",
        "base": memory.fingerprint("the file now\n"),
    }


def test_edit_opens_the_box_with_the_file_text_and_cancel_closes_it(page, memory_client, machine):
    """Edit opens the raw text in a monospace box with Save and Cancel; Cancel closes it."""
    _write(machine / "owner.md", OWNER)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator("#part-yours .mem-file").first
    edit_btn = file.get_by_role("button", name="Edit")
    assert not file.locator("[data-editor-text]").is_visible()
    assert not file.locator("[data-save]").is_visible()
    edit_btn.click()
    box = file.locator("[data-editor-text]")
    save = file.locator("[data-save]")
    assert box.is_visible()
    assert box.input_value().startswith("# The owner: what they want")
    assert save.is_visible() and save.text_content() == "Save"
    assert save.is_disabled()
    file.get_by_role("button", name="Cancel").click()
    assert not box.is_visible()
    assert not save.is_visible()
    assert edit_btn.is_visible()


def test_save_is_off_until_the_text_changes_and_when_empty(page, memory_client, machine):
    """Save is off until the text changes and when it is empty."""
    _write(machine / "owner.md", OWNER)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator("#part-yours .mem-file").first
    file.get_by_role("button", name="Edit").click()
    box = file.locator("[data-editor-text]")
    save = file.locator("[data-save]")
    assert save.is_disabled()
    box.fill("changed text")
    assert save.is_enabled()
    box.fill("")
    assert save.is_disabled()
    box.fill("   ")
    assert save.is_disabled()
    box.fill("a")
    assert save.is_enabled()


def test_save_posts_save_memory_with_text_and_fingerprint(page, memory_client, machine, db_path):
    """Save posts save_memory with the text and the fingerprint of the text the page drew."""
    _write(machine / "owner.md", OWNER)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator("#part-yours .mem-file").first
    file.get_by_role("button", name="Edit").click()
    box = file.locator("[data-editor-text]")
    box.fill(OWNER + "# new line\n")
    with page.expect_response("**/requests") as resp_info:
        file.locator("[data-save]").click()
    resp = resp_info.value
    assert resp.status == 200
    conn = metrics.open_db(db_path)
    try:
        row = conn.execute(
            "SELECT kind, subject, value FROM owner_requests "
            "WHERE done IS NULL ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert row[0] == "save_memory"
        assert row[1] == "you"
        value = json.loads(row[2])
        assert value["text"] == OWNER + "# new line\n"
        assert value["base"] == memory.fingerprint(OWNER)
    finally:
        conn.close()


def test_after_save_the_file_shows_saving_at_once(page, memory_client, machine, db_path):
    """After Save, the file shows the new text with the dashed edge and
    'Saving at the runner's next pick', and no box."""
    _write(machine / "owner.md", OWNER)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator("#part-yours .mem-file").first
    file.get_by_role("button", name="Edit").click()
    box = file.locator("[data-editor-text]")
    box.fill(OWNER + "# new line\n")
    file.locator("[data-save]").click()
    for _ in ("at once", "after a reload"):
        file.locator(".saving-note").wait_for()
        assert file.locator(".saving-note").inner_text() == "Saving at the runner's next pick"
        assert file.locator(".text.pending").inner_text().rstrip().endswith("# new line")
        assert not box.is_visible()
        assert not file.locator("[data-edit]").is_visible()
        page.reload()


README_TEXT = (
    "# Softfield\n\nOne person, one factory.\n\n```sh\nuv tool install softfield  # "
    + LONG
    + "\n```\n\n| To | Do |\n|---|---|\n| Run | `softfield run` |\n"
)
PEOPLE = '<div class="mem-people"><h3>For people</h3><span class="note">no job is told this</span>'
SAVED_ON = "Saved on softfield's main."
TO_GITHUB = "A change here reaches GitHub with the project's next sign-off."


def _here(client, project: str = "softfield") -> str:
    return unescape(_parts(client.get(f"/memory?project={project}").text)["This project"])


def test_this_project_ends_with_the_readme_marked_for_people(memory_client, repos):
    _write(repos["softfield"] / "README.md", "word " * 5_000)
    here = _here(memory_client)
    files = _files(here)
    assert [f["name"] for f in files][-2:] == ["AGENTS.md", "README.md"]
    readme = files[-1]
    assert readme["who"] == "read by people who open the repo"
    assert (readme["words"], readme["class"]) == ("5,000 words", "words")
    assert re.fullmatch(r"changed \d{1,2} \w{3} \d{4}", readme["changed"])
    assert here.index("AGENTS.md") < here.index(PEOPLE) < here.index(">README.md<")
    assert here.count(PEOPLE) == 1
    assert _editable(here)[-1] == "README.md"
    assert SAVED_ON in here and TO_GITHUB not in here


def test_a_readme_of_a_project_with_an_origin_reaches_github_later(memory_client, repos):
    repo = repos["softfield"]
    _write(repo / "README.md", "# Softfield\n")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "remote", "add", "origin", str(repo)], cwd=repo, check=True)
    here = _here(memory_client)
    assert f"{TO_GITHUB}</p>" in here.split(PEOPLE)[1]  # under the README
    assert here.count(SAVED_ON) == 1


def test_the_picker_changes_which_readme_shows(memory_client, repos):
    _write(repos["softfield"] / "README.md", "# Ours\n")
    _write(repos["travel-companion"] / "README.md", "# Theirs\n")
    ours = _parts(memory_client.get("/memory?project=softfield").text)
    theirs = _parts(memory_client.get("/memory?project=travel-companion").text)
    assert _files(ours["This project"])[-1]["raw"] == "# Ours\n"
    assert _files(theirs["This project"])[-1]["raw"] == "# Theirs\n"
    for part in ("Your preferences", "Shipped with Softfield"):
        assert _files(ours[part]) == _files(theirs[part])


@pytest.mark.parametrize("why", ["no folder", "not text"])
def test_a_readme_this_machine_cant_read_is_not_shown(memory_client, repos, why):
    repo = repos["softfield"]
    if why == "no folder":
        repo.rename(repo.with_name("moved"))
    else:
        (repo / "README.md").write_bytes(b"\xff\xfe\x00")
    here = _here(memory_client)
    assert "README.md" not in here and PEOPLE not in here


def test_with_no_readme_edit_opens_an_empty_box_and_saves_it(page, memory_client, db_path):
    here = _here(memory_client)
    assert "No README yet: press Edit to write one" in here
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator('.mem-file[data-key="softfield/README.md"]')
    assert file.locator("details, .facts").count() == 0
    file.get_by_role("button", name="Edit").click()
    box = file.locator("textarea")
    assert box.is_visible() and box.input_value() == ""
    box.fill("# New\n")
    with page.expect_response("**/requests"):
        file.locator("[data-save]").click()
    assert _requests(db_path, "softfield/README.md") == [
        ("save_memory", {"text": "# New\n", "base": memory.fingerprint("")})
    ]
    file.locator(".saving-note").wait_for()


@pytest.mark.parametrize(
    ("saved", "other"), [("softfield/README.md", "softfield"), ("softfield", "softfield/README.md")]
)
def test_a_save_on_its_way_leaves_the_other_file_to_edit(
    page, memory_client, repos, db_path, saved, other
):
    _write(repos["softfield"] / "README.md", "# Softfield\n")
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator(f'.mem-file[data-key="{saved}"]')
    file.locator("[data-edit]").click()
    file.locator("textarea").fill("# Mine\n")
    with page.expect_response("**/requests"):
        file.locator("[data-save]").click()
    page.reload()
    assert file.locator(".text.pending").inner_text().strip() == "# Mine"
    assert not file.locator("[data-edit]").is_visible()
    assert page.locator(f'.mem-file[data-key="{other}"] [data-edit]').is_enabled()


def test_a_refused_readme_save_keeps_the_text(page, memory_client, repos, db_path):
    _write(repos["softfield"] / "README.md", "the file now\n")
    result = "not saved: README.md changed after you opened it"
    value = {"text": "my words\n", "base": "old"}
    _ask(db_path, memory.SAVE_MEMORY, "softfield/README.md", value, result)
    open_page(page, memory_client, "/memory?project=softfield")
    file = page.locator('.mem-file[data-key="softfield/README.md"]')
    assert file.locator(".refused").inner_text() == (
        "Not saved: README.md changed after you opened it"
    )
    assert file.locator("textarea").input_value() == "my words\n"
    assert file.locator("[data-save]").inner_text().lower() == "save again"


@pytest.mark.parametrize("width", [390, 1280])
def test_the_readme_fits_the_page(page, memory_client, repos, width):
    page.set_viewport_size({"width": width, "height": 844})
    for readme in (None, README_TEXT):
        if readme:
            _write(repos["softfield"] / "README.md", readme)
        open_page(page, memory_client, "/memory?project=softfield")
        page.evaluate("() => document.querySelectorAll('details').forEach((d) => d.open = true)")
        assert page.evaluate("() => document.documentElement.scrollWidth") <= width
        file = page.locator('.mem-file[data-key="softfield/README.md"]')
        edit = file.locator("[data-edit]").bounding_box()
        name = file.locator(".what").bounding_box()
        assert edit["y"] >= name["y"] + name["height"] and edit["x"] >= name["x"]


def _formatted(client, repos, text: str) -> str:
    """``text`` as softfield's project.md, drawn Formatted."""
    _write(repos["softfield"] / ".softfield/project.md", text)
    html = client.get("/memory?project=softfield").text
    return _files(_parts(html)["This project"])[0]["formatted"]


def test_formatted_draws_code_blocks_as_typed(memory_client, repos):
    typed = "# comment\n- dash\n\n**stars** ![x](y)\n## Remembered"
    fmt = _formatted(memory_client, repos, f"Before\n```python\n{typed}\n```\nAfter")
    assert fmt == f"<p>Before</p><pre>{typed}</pre><p>After</p>"
    # a > quote too; a fence never closed runs to the end
    fmt = _formatted(memory_client, repos, "```\n> quote\n## line two")
    assert fmt == "<pre>&gt; quote\n## line two</pre>"


def test_formatted_draws_tables_with_header(memory_client, repos):
    typed = (
        "| **A** | `B` |\n|---|:-:|\n| [c](https://example.com/) | `d` |\n| e \\| f | **g** |\n"
        "After\n\n| no rule |\n| under it |"
    )
    assert _formatted(memory_client, repos, typed) == (
        "<table><tr><th><strong>A</strong></th><th><code>B</code></th></tr>"
        '<tr><td><a href="https://example.com/">c</a></td><td><code>d</code></td></tr>'
        "<tr><td>e | f</td><td><strong>g</strong></td></tr></table>"
        "<p>After</p><p>| no rule | | under it |</p>"
    )


def test_formatted_joins_typed_lines_into_paragraphs(memory_client, repos):
    typed = "one\ntwo\n\nthree\n## H\nfour\n- item\n  wrapped\nfive\n> quote\nsix"
    assert _formatted(memory_client, repos, typed) == (
        "<p>one two</p><p>three</p><h5>H</h5><p>four</p><ul><li>item wrapped</li></ul>"
        "<p>five</p><blockquote><p>quote</p></blockquote><p>six</p>"
    )


def test_formatted_draws_star_and_plus_bullets_as_a_list(memory_client, repos):
    typed = "Features:\n* one\n  * **two**\n+ three\n\n**bold** and *italic*\n*all of it*"
    assert _formatted(memory_client, repos, typed) == (
        "<p>Features:</p><ul><li>one<ul><li><strong>two</strong></li></ul></li><li>three</li></ul>"
        "<p><strong>bold</strong> and <em>italic</em> <em>all of it</em></p>"
    )


def test_formatted_draws_images_as_their_words_in_italics(memory_client, repos):
    typed = "![a cat](https://example.com/c.png)\n\n- ![dog](d.png) `![as](typed)`"
    assert _formatted(memory_client, repos, typed) == (
        "<p><em>a cat</em></p><ul><li><em>dog</em> <code>![as](typed)</code></li></ul>"
    )
    # an <img> tag, for a width Markdown can't give; its words are escaped, and so is one without
    typed = '<img src="p.png" width="390" alt="a <b> & c">\n\n`<img alt="d">` <img src="e.png">'
    assert _formatted(memory_client, repos, typed) == (
        "<p><em>a &lt;b&gt; &amp; c</em></p>"
        '<p><code>&lt;img alt="d"&gt;</code> &lt;img src="e.png"&gt;</p>'
    )


def _png(width: int, height: int) -> bytes:
    """A plain grey picture of that size."""

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    head = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    rows = (b"\x00" + b"\x80" * width) * height
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", head)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def _picture(repo: Path, name: str, data: bytes | None = None) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data or _png(4, 3))


def _readme(client, repo: Path, text: str) -> str:
    """``text`` as softfield's README.md, drawn Formatted."""
    _write(repo / "README.md", text)
    html = client.get("/memory?project=softfield").text
    return _files(_parts(html)["This project"])[-1]["formatted"]


def _drawn(html: str) -> list[tuple[str, str]]:
    """Each picture drawn: its address and its words."""
    found = re.findall(r'<img src="([^"]*)" alt="([^"]*)">', html)
    return [(unescape(src), unescape(alt)) for src, alt in found]


def _address(name: str, project: str = "softfield") -> str:
    return f"/memory/picture?project={project}&file={quote(name)}"


def _asked_for(client, name: str, project: str = "softfield") -> int:
    answer = client.get("/memory/picture", params={"project": project, "file": name})
    return int(answer.status_code)


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("docs/a.png", "image/png"),
        ("docs/b.jpg", "image/jpeg"),
        ("docs/c.JPEG", "image/jpeg"),
        ("d.gif", "image/gif"),
        ("docs/deep/e.webp", "image/webp"),
        ("docs/a picture.png", "image/png"),
    ],
)
@pytest.mark.parametrize(
    "typed", ['![the words](<{}> "a title")', '<img src="{}" alt="the words">']
)
def test_a_picture_of_the_project_named_by_its_readme_is_drawn(
    memory_client, repos, name, kind, typed
):
    repo = repos["softfield"]
    _picture(repo, name, b"the bytes")
    html = _readme(memory_client, repo, typed.format(name))
    assert _drawn(html) == [(_address(name), "the words")]
    link = f'<a class="pic" href="{_address(name)}" target="_blank" rel="noopener"><img '
    assert link.replace("&", "&amp;") in html
    answer = memory_client.get(_address(name))
    assert (answer.status_code, answer.content) == (200, b"the bytes")
    assert answer.headers["content-type"] == kind
    assert answer.headers["x-content-type-options"] == "nosniff"


@pytest.mark.parametrize("typed", ["docs/a.png", "./docs/a.png", "/docs/a.png"])
def test_three_spellings_of_a_path_name_the_same_picture(memory_client, repos, typed):
    repo = repos["softfield"]
    _picture(repo, "docs/a.png")
    html = _readme(memory_client, repo, f"![w]({typed})")
    assert _drawn(html) == [(_address("docs/a.png"), "w")]
    assert _asked_for(memory_client, "docs/a.png") == 200


def test_a_picture_is_drawn_wherever_the_readme_puts_it(memory_client, repos):
    repo = repos["softfield"]
    for n in range(7):
        _picture(repo, f"{n}.png")
    typed = (
        "# ![0](0.png)\n\n- ![1](1.png)\n\n> ![2](2.png)\n\n"
        "| ![3](3.png) |\n|---|\n| **![4](4.png)** |"
        "\n\n## Remembered\n\n- ![5](5.png)\n\n## After\n\n<img\n  src='6.png' width=\"390\">"
    )
    html = _readme(memory_client, repo, typed)
    assert _drawn(html) == [(_address(f"{n}.png"), str(n) if n < 6 else "") for n in range(7)]
    assert all(_asked_for(memory_client, f"{n}.png") == 200 for n in range(7))


def test_a_linked_picture_keeps_its_link_and_nests_no_other(memory_client, repos):
    repo = repos["softfield"]
    _picture(repo, "a.png")
    html = _readme(memory_client, repo, "[![w](a.png)](https://example.com/)")
    assert html == (
        '<p><a href="https://example.com/">'
        f'<img src="{_address("a.png").replace("&", "&amp;")}" alt="w"></a></p>'
    )


NOT_DRAWN = [
    "https://example.com/a.png",
    "//example.com/a.png",
    "data:image/png;base64,AAAA",
    "docs/a.svg",
    "docs/missing.png",
    "../outside.png",
    "docs/../docs/a.png",
    "%2e%2e/outside.png",
    "linked.png",
    "linked-inside.png",
    "linkdir/a.png",
    "docs/a.png/..",
    "docs\\a.png",
    "folder.png",
]


def _traps(repo: Path) -> None:
    """A project with one good picture and every kind of trap beside it."""
    _picture(repo, "docs/a.png")
    _picture(repo, "ok.png")
    _picture(repo, "docs/a.svg", b"<svg/>")
    _picture(repo.parent, "outside.png")
    (repo / "linked.png").symlink_to(repo.parent / "outside.png")
    (repo / "linked-inside.png").symlink_to(repo / "docs/a.png")
    (repo / "linkdir").symlink_to(repo / "docs")
    (repo / "folder.png").mkdir()


@pytest.mark.parametrize("path", NOT_DRAWN)
def test_anything_else_stays_as_its_words_and_is_not_served(memory_client, repos, path):
    repo = repos["softfield"]
    _traps(repo)
    for typed in (f"![the words]({path})", f'<img src="{path}" alt="the words">'):
        html = _readme(memory_client, repo, f"{typed} ![ok](ok.png)")
        assert html.startswith("<p><em>the words</em> <a "), typed
        assert _drawn(html) == [(_address("ok.png"), "ok")], typed
        for asked in (path, unquote(path)):
            assert _asked_for(memory_client, asked) == 404, asked
    assert _asked_for(memory_client, "ok.png") == 200


def test_a_picture_by_its_full_path_on_this_machine_is_not_served(memory_client, repos):
    repo = repos["softfield"]
    _traps(repo)
    outside = str(repo.parent / "outside.png")
    _readme(memory_client, repo, f"![w]({outside}) ![ok](ok.png)")
    assert _asked_for(memory_client, outside) == 404
    assert _asked_for(memory_client, "ok.png") == 200


def test_only_what_the_projects_own_readme_names_is_served(memory_client, repos):
    ours, theirs = repos["softfield"], repos["travel-companion"]
    for repo in (ours, theirs):
        _picture(repo, "named.png")
        _picture(repo, "unnamed.png")
        _picture(repo, "span.png")
        _picture(repo, "block.png")
    _write(ours / ".softfield/project.md", "![w](unnamed.png)\n")
    _readme(memory_client, ours, "![w](named.png) `![w](span.png)`\n```\n![w](block.png)\n```\n")
    assert _asked_for(memory_client, "named.png") == 200
    for name in ("unnamed.png", "span.png", "block.png", "./named.png", "README.md"):
        assert _asked_for(memory_client, name) == 404, name
    # another project, with no README; and one nobody registered
    assert _asked_for(memory_client, "named.png", "travel-companion") == 404
    assert _asked_for(memory_client, "named.png", "nobody") == 404
    _write(theirs / "README.md", "![w](unnamed.png)\n")
    assert _asked_for(memory_client, "unnamed.png", "travel-companion") == 200
    assert _asked_for(memory_client, "unnamed.png") == 404


def test_code_raw_and_the_other_files_are_unchanged(memory_client, repos):
    repo = repos["softfield"]
    _picture(repo, "a.png")
    typed = '`![w](a.png)`\n\n```\n<img src="a.png" alt="w">\n```\n'
    html = _readme(memory_client, repo, typed)
    assert html == (
        "<p><code>![w](a.png)</code></p><pre>&lt;img src=&#34;a.png&#34; alt=&#34;w&#34;&gt;</pre>"
    )
    _write(repo / "README.md", "![w](a.png)\n")
    _write(repo / ".softfield/project.md", "![w](a.png)\n")
    _write(repo / "AGENTS.md", '<img src="a.png" alt="w">\n')
    files = _files(_parts(memory_client.get("/memory?project=softfield").text)["This project"])
    assert files[-1]["raw"] == "![w](a.png)\n"
    assert [f["formatted"] for f in files if f["name"] != "README.md"].count(
        "<p><em>w</em></p>"
    ) == 2
    assert [len(_drawn(f["formatted"])) for f in files][-1] == 1
    assert sum(len(_drawn(f["formatted"])) for f in files) == 1


def test_a_pictures_words_and_path_make_no_tag(memory_client, repos):
    repo = repos["softfield"]
    name = "a'<b>.png"
    _picture(repo, name)
    html = _readme(memory_client, repo, f'![x" <i onerror=y>]({name})')
    assert _drawn(html) == [(_address(name), 'x" <i onerror=y>')]
    assert "<i " not in html and "<b>" not in html and html.count('"') == 12
    html = _readme(memory_client, repo, f'<img src="{name}" alt=\'say "hi" <i>\'>')
    assert _drawn(html) == [(_address(name), 'say "hi" <i>')]
    assert "<i>" not in html and html.count('"') == 12
    # a picture typed inside a link's address adds no tag there
    html = _readme(memory_client, repo, f"[x](https://e.com/![o onclick=z]({name}))")
    assert "<img" not in html and html.count("<a ") == 1
    assert re.search(r'<a href="https://e\.com/[^"<>]*">x</a>', html), html


def _show(page, client) -> None:
    """The Memory page with its pictures loaded: ``open_page`` answers in text only."""

    def serve(route) -> None:
        answer = client.get(route.request.url.removeprefix(ORIGIN))
        kind = answer.headers["content-type"]
        route.fulfill(status=answer.status_code, body=answer.content, content_type=kind)

    open_page(page, client, "/memory?project=softfield")
    page.route("**/memory/picture*", serve)
    page.context.route("**/memory/picture*", serve)  # the new tab's
    page.reload()
    page.evaluate("() => document.querySelectorAll('details').forEach((d) => { d.open = true; })")


@pytest.mark.parametrize("width", [390, 1280])
def test_a_picture_is_drawn_whole_in_the_reading_box_and_a_tap_opens_it(
    page, memory_client, repos, width
):
    repo = repos["softfield"]
    _picture(repo, "wide.png", _png(1440, 900))
    _picture(repo, "tall.png", _png(390, 844))
    _write(
        repo / "README.md",
        "![w](wide.png)\n\n![t](tall.png)\n\n- ![w](wide.png)\n\n| ![w](wide.png) |\n|---|\n",
    )
    asked: list[str] = []
    page.on("request", lambda r: asked.append(r.url))
    page.set_viewport_size({"width": width, "height": 844})
    _show(page, memory_client)
    pictures = page.locator('.mem-file[data-key="softfield/README.md"] .formatted img')
    assert pictures.count() == 4
    for picture in pictures.all():
        picture.scroll_into_view_if_needed()
        picture.evaluate("(i) => i.decode()")
        size = picture.evaluate(
            "(i) => { const box = i.closest('.text'), r = i.getBoundingClientRect();"
            " const b = box.getBoundingClientRect();"
            " return {w: r.width, h: r.height, left: r.left - b.left, right: b.right - r.right,"
            " room: box.clientHeight, ratio: i.naturalWidth / i.naturalHeight}; }"
        )
        assert size["w"] > 50 and size["h"] > 50, size
        assert size["h"] <= size["room"] and size["left"] >= 0 and size["right"] >= 0, size
        assert abs(size["w"] / size["h"] - size["ratio"]) < 0.05, size
    assert page.evaluate("() => document.documentElement.scrollWidth") <= width
    first = pictures.first
    first.scroll_into_view_if_needed()
    with page.expect_popup() as tab:
        first.click()
    tab.value.wait_for_load_state()
    assert tab.value.url == ORIGIN + _address("wide.png")
    assert tab.value.evaluate("() => document.images[0].naturalWidth") == 1440
    assert all(url.startswith(ORIGIN) for url in asked), asked


def test_the_page_asks_no_other_site_for_a_picture(page, memory_client, repos):
    _write(
        repos["softfield"] / "README.md",
        '![w](https://example.com/a.png) <img src="//example.com/b.png" alt="w">\n',
    )
    asked: list[str] = []
    page.on("request", lambda r: asked.append(r.url))
    _show(page, memory_client)
    page.wait_for_load_state("networkidle")
    assert asked and all(url.startswith(ORIGIN) for url in asked), asked


def test_formatted_shows_a_script_tag_as_text_in_code_and_cells(memory_client, repos):
    typed = "```\n<script>x</script>\n```\n| <script> |\n|---|\n| <script>y</script> |"
    fmt = _formatted(memory_client, repos, typed)
    assert "<script" not in fmt
    assert fmt.count("&lt;script&gt;") == 3


def test_nothing_scrolls_sideways_on_a_phone_with_code_and_tables(page, memory_client, repos):
    """On a phone (390 px) a wide table or a long command scrolls sideways inside itself,
    and the page doesn't."""
    _write(
        repos["softfield"] / ".softfield/project.md",
        "# Title\n\n| "
        + " | ".join("col" + str(i) for i in range(15))
        + " |\n|"
        + "---|" * 15
        + "\n| "
        + " | ".join("data" + str(i) for i in range(15))
        + " |\n\n```\n"
        + "x" * 200
        + "\n```\n",
    )
    page.set_viewport_size({"width": 390, "height": 844})
    open_page(page, memory_client, "/memory?project=softfield")
    page.evaluate("() => document.querySelectorAll('details').forEach((d) => { d.open = true; })")
    wide = page.evaluate("() => document.documentElement.scrollWidth")
    assert wide <= 390
