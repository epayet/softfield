"""The factory's memory (F180 D1 to D4, ADR 59 items 2 and 3): the suggestion lines, the file a
scope writes, a kept line applied to a file's text, and a suggestion's state."""

import hashlib
import json
import os
import subprocess
from datetime import date, datetime
from pathlib import Path

import pytest

from runner import config, memory, metrics, prompts

TODAY = date(2026, 12, 9)


def _one(line: str, source: str = "f290") -> memory.Suggestion:
    [found] = memory.suggestions(line, source)
    return found


def test_each_line_form_parses_with_its_scope_and_text():
    text = "\n".join(
        [
            "- **How the work went:** slow.",
            "> Remember (you): show savings in dollars",
            "  > Forget (engineering): - Low ceremony",
            "> Change (travel-companion): The app is blue → The app is green",
        ]
    )
    found = memory.suggestions(text, "f290")
    assert found == [
        memory.Suggestion("f290/r1", "remember", "you", "show savings in dollars", "", "f290"),
        memory.Suggestion("f290/r2", "forget", "engineering", "", "- Low ceremony", "f290"),
        memory.Suggestion(
            "f290/r3", "change", "travel-companion", "The app is green", "The app is blue", "f290"
        ),
    ]


def test_ids_count_the_suggestions_alone_and_keep_the_source():
    text = "> Plant a check for it\n> Remember (you): a\n> Simpler: one file\n> Remember (you): b"
    assert [s.id for s in memory.suggestions(text, "f180/m512")] == ["f180/m512/r1", "f180/m512/r2"]


@pytest.mark.parametrize(
    "line",
    [
        "> Add a check that ticket paths are repo-relative",  # a plant idea
        "> Simpler: one module, not three",  # a plant idea too
        "> Remember to run the gates",  # no scope
        "> Remember (you):",  # no rule
        "> Forget (you):   ",
        "> Change (you): no arrow here",
        "> Change (you): → only the new side",
        "> Change (you): only the old side →",
        "> Keep (you): not a verb",
        "Remember (you): not quoted",
        "> Remember (two words): a scope is one name",
    ],
)
def test_a_quoted_line_that_isnt_one_of_the_three_is_no_suggestion(line):
    assert memory.suggestions(line, "f290") == []


def test_you_and_engineering_write_the_owners_own_files(tmp_path, monkeypatch):
    monkeypatch.setenv(config.MACHINE_ENV, str(tmp_path / "machine" / "factory.toml"))
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        assert memory.target("you", conn) == tmp_path / "machine" / "owner.md"
        assert memory.target("engineering", conn) == tmp_path / "machine" / "engineering.md"
    finally:
        conn.close()


def test_a_project_scope_writes_its_project_md_and_an_unknown_one_is_refused(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        metrics.upsert_project(conn, "bird-log", repo=str(tmp_path / "bird-log"))
        assert memory.target("bird-log", conn) == tmp_path / "bird-log" / ".softfield/project.md"
        with pytest.raises(memory.Refused, match="no-such-app"):
            memory.target("no-such-app", conn)
    finally:
        conn.close()


def test_a_remember_appends_under_its_heading_adding_it_once_at_the_end():
    rule = _one("> Remember (you): show savings in dollars")
    first = memory.edit("# Owner\n\n- old rule\n", rule, TODAY)
    assert first == (
        "# Owner\n\n- old rule\n\n## Remembered\n\n"
        "- show savings in dollars (owner, 2026-12-09, from F290's review)\n"
    )
    again = memory.edit(first, _one("> Remember (you): one send", "backfill"), TODAY)
    assert again.count("## Remembered") == 1
    assert again.endswith(
        "- show savings in dollars (owner, 2026-12-09, from F290's review)\n"
        "- one send (owner, 2026-12-09, from the backfill)\n"
    )


def test_a_remember_goes_inside_its_section_when_one_follows_it():
    text = (
        "# Owner\n\n## Remembered\n\n- a (owner, 2026-12-01, from F1's review)\n\n## Later\n- b\n"
    )
    found = memory.edit(text, _one("> Remember (you): c", "report-2026-11-23"), TODAY)
    assert found == (
        "# Owner\n\n## Remembered\n\n- a (owner, 2026-12-01, from F1's review)\n"
        "- c (owner, 2026-12-09, from the report of 2026-11-23)\n\n## Later\n- b\n"
    )


def test_a_source_in_words():
    assert memory.source_words("f290") == "F290's review"
    assert memory.source_words("backfill") == "the backfill"
    assert memory.source_words("report-2026-11-23") == "the report of 2026-11-23"
    assert memory.source_words("f180/m512") == "F180's thread"
    assert memory.source_words("general/m12") == "the general thread"


def test_forget_removes_its_one_line_whitespace_and_a_bullet_ignored():
    text = "# Owner\n- Low ceremony, always.\n  - Simplest structure first\n"
    found = memory.edit(text, _one("> Forget (you):   - Simplest structure"), TODAY)
    assert found == "# Owner\n- Low ceremony, always.\n"


def test_change_replaces_its_one_line_keeping_its_bullet():
    text = "# Owner\n- CPU at 90 °C is accepted.\n"
    found = memory.edit(text, _one("> Change (you): CPU at 90 → CPU at 95 °C is accepted."), TODAY)
    assert found == "# Owner\n- CPU at 95 °C is accepted.\n"


def test_forget_or_change_with_no_line_or_several_is_refused_and_says_which():
    text = "- Low ceremony\n- Low ceremony, really\n"
    with pytest.raises(memory.Refused) as none:
        memory.edit(text, _one("> Forget (you): High"), TODAY)
    assert str(none.value) == 'no line starts with "High"'
    with pytest.raises(memory.Refused) as two:
        memory.edit(text, _one("> Change (you): Low ceremony → x"), TODAY)
    assert str(two.value) == '2 lines start with "Low ceremony"'


def test_a_start_without_bold_or_code_marks_finds_the_line_that_has_them():
    text = "# Owner\n  - **Show what was asked** at once, on `the desk`.\n"
    line = "> Change (you): Show what was asked at once, on the desk → Show it at once."
    assert memory.edit(text, _one(line), TODAY) == "# Owner\n  - Show it at once.\n"
    assert memory.edit(text, _one("> Forget (you): Show what was"), TODAY) == "# Owner\n"
    marked = _one("> Forget (you): **Low** `ceremony`")  # the marks are the suggestion's
    assert memory.edit("- Low ceremony\n", marked, TODAY) == ""


def test_the_line_as_written_wins_over_one_that_matches_only_without_its_marks():
    text = "- **Low** ceremony, bold\n- Low ceremony, plain\n"
    found = memory.edit(text, _one("> Forget (you): Low ceremony"), TODAY)
    assert found == "- **Low** ceremony, bold\n"


def test_lines_that_match_only_without_their_marks_are_refused_as_several():
    text = "- **Low** ceremony\n- `Low` ceremony\n"
    with pytest.raises(memory.Refused) as two:
        memory.edit(text, _one("> Forget (you): Low ceremony"), TODAY)
    assert str(two.value) == '2 lines start with "Low ceremony"'
    with pytest.raises(memory.Refused, match="no line starts with"):
        memory.edit("- plain\n", _one("> Forget (you): **"), TODAY)  # marks alone find none


def test_the_current_line_is_the_whole_line_from_the_owners_file_or_the_default(
    tmp_path, monkeypatch
):
    monkeypatch.setenv(config.MACHINE_ENV, str(tmp_path / "machine" / "factory.toml"))
    monkeypatch.setattr(config, "HOME", tmp_path / "home")
    _write(memory.default("you"), "# The author's\n  - **Low** ceremony, the default.\n")
    change = _one("> Change (you): Low ceremony → x")
    forget = _one("> Forget (you): Low ceremony")
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        for suggestion in (change, forget):
            assert memory.current_line(conn, suggestion) == "**Low** ceremony, the default."
        mine = _write(tmp_path / "machine" / "owner.md", "- Low ceremony, mine, all of it.\n")
        assert memory.current_line(conn, change) == "Low ceremony, mine, all of it."
        assert mine.read_text() == "- Low ceremony, mine, all of it.\n"  # only read
    finally:
        conn.close()


def test_the_current_line_of_a_project_is_from_its_project_md_or_refused(tmp_path):
    repo = tmp_path / "bird-log"
    _write(repo / ".softfield/project.md", "- The app is blue, all over.\n- Twice a\n- Twice b\n")
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        metrics.upsert_project(conn, "bird-log", repo=str(repo))
        blue = _one("> Change (bird-log): The app is blue → The app is green")
        assert memory.current_line(conn, blue) == "The app is blue, all over."
        for line, why in (
            ("> Forget (bird-log): Red", 'no line starts with "Red"'),
            ("> Forget (bird-log): Twice", '2 lines start with "Twice"'),
            ("> Forget (no-such-app): Red", "no project named no-such-app is registered"),
        ):
            with pytest.raises(memory.Refused) as refused:
                memory.current_line(conn, _one(line))
            assert str(refused.value) == why
    finally:
        conn.close()


def test_apply_starts_from_the_default_and_never_writes_it(tmp_path):
    default = tmp_path / "package" / "owner.md"
    default.parent.mkdir()
    default.write_text("# The author's\n- a rule\n")
    mine = tmp_path / "machine" / "owner.md"
    result = memory.apply(mine, _one("> Forget (you): a rule"), TODAY, default=default)
    assert result.startswith(memory.KEPT)
    assert mine.read_text() == "# The author's\n"
    assert default.read_text() == "# The author's\n- a rule\n"


def test_a_refused_apply_writes_nothing(tmp_path):
    default = tmp_path / "owner.md"
    default.write_text("# The author's\n")
    mine = tmp_path / "machine" / "owner.md"
    result = memory.apply(mine, _one("> Forget (you): nothing"), TODAY, default=default)
    assert result == 'no line starts with "nothing"'
    assert not mine.exists()


def _remember(conn, project: int, subject: str, done: str | None, result: str | None) -> None:
    request = metrics.add_request(conn, project, memory.REMEMBER, subject, "{}", "2026-12-09")
    if done is not None and result is not None:
        metrics.finish_request(conn, request, done, result)


def test_a_suggestions_state_comes_from_its_latest_request(tmp_path):
    rule = _one("> Remember (you): a")
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        project = metrics.upsert_project(conn, "softfield", repo=str(tmp_path))
        assert memory.state(conn, rule) == memory.WAITING
        _remember(conn, project, "f290/r2", "2026-12-09", "dropped")  # another suggestion's
        assert memory.state(conn, rule) == memory.WAITING
        _remember(conn, project, rule.id, "2026-12-09", 'no line starts with "a"')
        assert memory.state(conn, rule) == 'refused: no line starts with "a"'
        _remember(conn, project, rule.id, None, None)
        assert memory.state(conn, rule) == memory.ON_ITS_WAY
        conn.execute("UPDATE owner_requests SET done = 'x', result = 'kept in owner.md'")
        assert memory.state(conn, rule) == memory.KEPT
        _remember(conn, project, rule.id, "2026-12-10", memory.DROPPED)
        assert memory.state(conn, rule) == memory.DROPPED
    finally:
        conn.close()


# --- what the owner dropped, which the jobs read (F435 D1, D2) ----------------------------------


def _asked(
    conn,
    subject: str,
    scope: str = "you",
    *,
    keep: object = False,
    why: str | None = None,
    result: str | None = memory.DROPPED,
    value: str | None = None,
) -> None:
    """One ``remember`` request, open with ``result`` None; ``value`` replaces the built one."""
    project = metrics.upsert_project(conn, "softfield")
    data = {"keep": keep, "verb": "remember", "scope": scope, "text": f"line {subject}", "old": ""}
    if why is not None:
        data["why"] = why
    said = json.dumps(data) if value is None else value
    request = metrics.add_request(conn, project, memory.REMEMBER, subject, said, "2026-12-25")
    if result is not None:
        metrics.finish_request(conn, request, "2026-12-25", result)


def test_the_drops_shown_keep_those_with_a_reason_over_newer_ones_without(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        for n in range(1, 4):  # the three oldest say why
            _asked(conn, f"f{n}/r1", why=f"  too narrow {n} ")
        for n in range(4, 21):
            _asked(conn, f"f{n}/r1")
        found = memory.drops(conn)
        assert [d.suggestion.id for d in found] == [
            *(f"f{n}/r1" for n in (3, 2, 1)),
            *(f"f{n}/r1" for n in range(20, 8, -1)),
        ]
        assert [d.why for d in found[:4]] == [
            "too narrow 3",
            "too narrow 2",
            "too narrow 1",
            "",
        ]
        assert found[0].suggestion == memory.Suggestion(
            "f3/r1", "remember", "you", "line f3/r1", "", "f3"
        )
        assert len(memory.drops(conn, limit=40)) == 20
    finally:
        conn.close()


def test_a_named_project_leaves_out_other_projects_lines(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        for n, scope in enumerate(("you", "engineering", "softfield", "bird-log"), 1):
            _asked(conn, f"f{n}/r1", scope)
        assert [d.suggestion.scope for d in memory.drops(conn, "softfield")] == [
            "softfield",
            "engineering",
            "you",
        ]
        assert {d.suggestion.scope for d in memory.drops(conn)} == {
            "you",
            "engineering",
            "softfield",
            "bird-log",
        }
    finally:
        conn.close()


def test_only_the_latest_request_says_whether_a_suggestion_was_dropped(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        _asked(conn, "f1/r1", keep=True, result='no line starts with "a"')  # refused, then dropped
        _asked(conn, "f1/r1", why="narrow")
        _asked(conn, "f2/r1")  # dropped, then kept
        _asked(conn, "f2/r1", keep=True, result="kept in owner.md")
        _asked(conn, "f3/r1", result=None)  # a drop on its way
        _asked(conn, "f4/r1")  # its latest can't be read: nothing older stands in
        _asked(conn, "f4/r1", value="not json")
        _asked(conn, "f5/r1", value="[]")
        _asked(conn, "f6/r1", value='{"keep": false, "verb": "nonsense"}')
        _asked(conn, "f7/r1", value=None, result="refused for some reason")
        assert [(d.suggestion.id, d.why) for d in memory.drops(conn)] == [
            ("f1/r1", "narrow"),
            ("f3/r1", ""),
        ]
    finally:
        conn.close()


def test_a_dropped_forget_is_read_with_the_line_it_named(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        value = '{"keep": false, "verb": "forget", "scope": "you", "old": "Low ceremony"}'
        _asked(conn, "f1/r1", value=value)
        [found] = memory.drops(conn)
        assert (found.suggestion.verb, found.suggestion.old, found.why) == (
            "forget",
            "Low ceremony",
            "",
        )
    finally:
        conn.close()


def test_a_drop_reason_is_none_until_the_suggestion_is_dropped(tmp_path):
    rule = _one("> Remember (you): a")
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        assert memory.drop_reason(conn, rule) is None
        _asked(conn, rule.id, keep=True, result=None)
        assert memory.drop_reason(conn, rule) is None
        _asked(conn, rule.id, keep=True, result="kept in owner.md")
        assert memory.drop_reason(conn, rule) is None
        _asked(conn, rule.id)  # no why, as every drop before this card
        assert memory.drop_reason(conn, rule) == ""
        _asked(conn, rule.id, why="too narrow", result=None)
        assert memory.drop_reason(conn, rule) == "too narrow"
    finally:
        conn.close()


# --- a file saved whole from the Memory page (F401 D2 to D4) ------------------------------------


def test_a_fingerprint_is_the_texts_sha256():
    assert memory.fingerprint("é\n") == hashlib.sha256("é\n".encode()).hexdigest()
    assert memory.fingerprint("a") != memory.fingerprint("a\n")


def test_the_files_the_owner_may_edit_and_the_default_each_starts_from(tmp_path, monkeypatch):
    monkeypatch.setenv(config.MACHINE_ENV, str(tmp_path / "machine" / "factory.toml"))
    author = config.HOME / "runner" / "instructions" / "author"
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        metrics.upsert_project(conn, "bird-log", repo=str(tmp_path / "bird-log"))
        metrics.upsert_project(conn, "gone", repo=str(tmp_path / "gone"))
        metrics.set_project_paused(conn, "gone", metrics.FORGOTTEN)
        for key in ("you", "engineering", "known-range"):
            name = "owner.md" if key == "you" else f"{key}.md"
            assert memory.editable(key, conn) == (tmp_path / "machine" / name, author / name)
        assert memory.editable("bird-log", conn) == (
            tmp_path / "bird-log" / ".softfield/project.md",
            None,
        )
        for key in ("", "gone", "lead.md", "../bird-log", "owner.md"):
            with pytest.raises(memory.Refused):
                memory.editable(key, conn)
    finally:
        conn.close()


def test_a_registered_projects_readme_may_be_edited_and_no_other_file_of_it(tmp_path):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        metrics.upsert_project(conn, "bird-log", repo=str(tmp_path / "bird-log"))
        metrics.upsert_project(conn, "gone", repo=str(tmp_path / "gone"))
        metrics.set_project_paused(conn, "gone", metrics.FORGOTTEN)
        assert memory.editable("bird-log/README.md", conn) == (
            tmp_path / "bird-log" / "README.md",
            None,
        )
        refused = (
            "bird-log/",
            "bird-log/AGENTS.md",
            "bird-log/readme.md",
            "bird-log/docs/README.md",
            "bird-log/../README.md",
            "nowhere/README.md",
            "gone/README.md",
            "you/README.md",
            "../README.md",
            "/README.md",
        )
        for key in refused:
            with pytest.raises(memory.Refused):
                memory.editable(key, conn)
    finally:
        conn.close()


def test_a_readmes_key_names_its_file():
    assert memory.file_name("bird-log/README.md") == "README.md"
    assert memory.file_name("bird-log") == "project.md"
    assert memory.file_name("you") == "owner.md"


@pytest.mark.parametrize(
    ("kind", "subject", "value", "why"),
    [
        ("save_memory", "softfield/README.md", "{}", "A save of this file is on its way"),
        ("save_memory", "softfield", "{}", None),
        ("save_memory", "other/README.md", "{}", None),
        # an open Remember for the project's rules writes project.md, never the README
        ("remember", "f1/r1", '{"keep": true, "verb": "remember", "scope": "softfield"}', None),
    ],
)
def test_a_readme_is_held_only_by_a_save_of_itself(tmp_path, kind, subject, value, why):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        project = metrics.upsert_project(conn, "softfield", repo=str(tmp_path))
        metrics.add_request(conn, project, kind, subject, value, "2026-12-24")
        assert memory.held(conn, "softfield/README.md") == why
    finally:
        conn.close()


def _line(verb: str, scope: str, keep: bool = True) -> str:
    return json.dumps({"keep": keep, "verb": verb, "scope": scope, "text": "a", "old": "b"})


@pytest.mark.parametrize(
    ("kind", "subject", "value", "why"),
    [
        ("remember", "f1/r1", _line("remember", "you"), "A Remember for this file is on its way"),
        ("remember", "f1/r1", _line("forget", "you"), "A Forget for this file is on its way"),
        ("remember", "f1/r1", _line("change", "you"), "A Change for this file is on its way"),
        ("save_memory", "you", "{}", "A save of this file is on its way"),
        ("remember", "f1/r1", _line("remember", "you", keep=False), None),  # a Drop writes nothing
        ("remember", "f1/r1", _line("remember", "engineering"), None),  # another file
        ("remember", "f1/r1", "not json", None),
        ("remember", "f1/r1", "[]", None),
        ("save_memory", "engineering", "{}", None),
        ("plan_message", "you", "{}", None),
    ],
)
def test_a_save_is_held_while_something_for_its_file_is_on_its_way(
    tmp_path, kind, subject, value, why
):
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        assert memory.held(conn, "you") is None
        project = metrics.upsert_project(conn, "softfield", repo=str(tmp_path))
        asked = metrics.add_request(conn, project, kind, subject, value, "2026-12-24")
        assert memory.held(conn, "you") == why
        metrics.finish_request(conn, asked, "2026-12-24", "done")
        assert memory.held(conn, "you") is None
    finally:
        conn.close()


def test_a_forgotten_projects_request_holds_nothing(tmp_path):
    """No pick applies it, so it would hold the owner's file for ever."""
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        project = metrics.upsert_project(conn, "gone", repo=str(tmp_path))
        metrics.add_request(conn, project, "save_memory", "you", "{}", "2026-12-24")
        assert memory.held(conn, "you") is not None
        metrics.set_project_paused(conn, "gone", metrics.FORGOTTEN)
        assert memory.held(conn, "you") is None
    finally:
        conn.close()


# --- the files a job is told (D7) and what waits for the owner (D5) -----------------------------


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A package with every file a job is told, each with its own marker, and an empty machine
    folder: the owner has none of their own files yet."""
    monkeypatch.setenv(config.MACHINE_ENV, str(tmp_path / "machine" / "factory.toml"))
    (tmp_path / "machine").mkdir()
    home = tmp_path / "home"
    lead = "".join(
        f"## {name}\nmarker-lead\n\n" for names in prompts.SECTIONS.values() for name in names
    )
    _write(home / prompts.LEAD_DOC, lead)
    _write(home / prompts.OWNER_DOC, "# The author's\nmarker-owner\n")
    _write(home / prompts.ENGINEERING_DOC, "# Taste\nmarker-engineering\n")
    _write(home / prompts.KNOWN_RANGE_DOC, "## Known range\nmarker-known\n")
    for name in ("rules.md", "developer.md", "task-writing.md"):
        _write(home / "runner/instructions" / name, f"marker-{name}\n")
    return home


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "travel-companion"
    _write(repo / ".softfield/project.md", "# Travel\nmarker-project\n")
    _write(repo / ".softfield/developer.md", "marker-project-developer\n")
    _write(repo / "AGENTS.md", "marker-agents\n")
    return repo


def test_the_files_come_in_three_parts_named_for_whose_they_are(home, repo):
    found = memory.files(home, repo)
    machine = config.author_override("x").parent  # not under ~ here: shown in full
    assert [(f.part, f.name) for f in found] == [
        (memory.YOURS, f"{machine}/owner.md"),
        (memory.YOURS, f"{machine}/engineering.md"),
        (memory.YOURS, f"{machine}/known-range.md"),
        (memory.SHIPPED, "runner/instructions/lead.md"),
        (memory.SHIPPED, "runner/instructions/rules.md"),
        (memory.SHIPPED, "runner/instructions/task-writing.md"),
        (memory.SHIPPED, "runner/instructions/developer.md"),
        (memory.PROJECT, ".softfield/project.md"),
        (memory.PROJECT, ".softfield/developer.md"),
        (memory.PROJECT, "AGENTS.md"),
    ]
    owner, engineering = found[0], found[1]
    assert owner.what.startswith("Working with you")
    assert owner.who == "every Claude job"
    assert engineering.what.startswith("Your engineering taste")
    assert "read by the developers too" in engineering.what
    assert found[7].text == "# Travel\nmarker-project\n"
    assert found[7].who == "every job in this project"


def test_an_own_file_not_there_yet_shows_the_authors_default_and_one_there_is_yours(home, repo):
    mine = config.author_override("engineering.md")
    mine.write_text("my taste\n", encoding="utf-8")
    owner, engineering, known = memory.files(home, repo)[:3]
    assert (owner.mine, owner.path, owner.text) == (
        False,
        home / prompts.OWNER_DOC,
        "# The author's\nmarker-owner\n",
    )
    assert (engineering.mine, engineering.path, engineering.text) == (True, mine, "my taste\n")
    assert known.mine is False
    assert all(f.mine is None for f in memory.files(home, repo)[3:])


def test_a_files_words_and_budget(home, repo):
    config.author_override("owner.md").write_text("word " * 4_001, encoding="utf-8")
    config.author_override("engineering.md").write_text("word " * 1_000, encoding="utf-8")
    (repo / ".softfield/project.md").write_text("word " * 2_001, encoding="utf-8")
    by_name = {
        f.path.name if f.part == memory.YOURS else f.name: f for f in memory.files(home, repo)
    }
    owner, engineering = by_name["owner.md"], by_name["engineering.md"]
    project = by_name[".softfield/project.md"]
    assert (owner.words, owner.budget, owner.over) == (4_001, 4_000, True)
    assert (engineering.words, engineering.budget, engineering.over) == (1_000, 1_000, False)
    assert (project.words, project.budget, project.over) == (2_001, 2_000, True)
    lead = by_name["runner/instructions/lead.md"]
    assert (lead.budget, lead.over) == (None, False)


def test_a_files_last_change_is_its_last_commit_else_its_own_date(home, repo):
    agents = repo / "AGENTS.md"
    os.utime(agents, (datetime(2026, 11, 2, 12).timestamp(),) * 2)
    by_name = {f.name: f for f in memory.files(home, repo)}
    assert by_name["AGENTS.md"].changed == date(2026, 11, 2)
    env = {**os.environ, "GIT_COMMITTER_DATE": "2026-11-25T10:00:00+00:00"}
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", str(repo)]
    subprocess.run([*git, "init", "-q"], check=True)
    subprocess.run([*git, "add", "AGENTS.md"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "x"], check=True, env=env)
    by_name = {f.name: f for f in memory.files(home, repo)}
    assert by_name["AGENTS.md"].changed == date(2026, 11, 25)


def test_a_project_without_a_repo_or_a_file_lists_only_what_is_there(home, repo):
    (repo / ".softfield/developer.md").unlink()
    names = [f.name for f in memory.files(home, repo) if f.part == memory.PROJECT]
    assert names == [".softfield/project.md", "AGENTS.md"]
    assert [f for f in memory.files(home, None) if f.part == memory.PROJECT] == []


def test_a_projects_own_guide_is_listed_as_the_projects_file(home, repo):
    """F204 D7: named by where it is, never as one Softfield ships."""
    (repo / ".softfield/project.toml").write_text('[project]\nstacks = ["ruby"]\n')
    _write(repo / ".softfield/stacks/ruby.md", "# Ruby\n")
    [guide] = [f for f in memory.files(home, repo) if f.path.name == "ruby.md"]
    assert (guide.part, guide.name) == (memory.PROJECT, ".softfield/stacks/ruby.md")
    assert guide.what == "How to write and test ruby code here"


def test_the_files_a_suggestion_writes_come_with_their_scope(home, repo, tmp_path):
    """f180-08: your two files, then each registered project's project.md; not a forgotten
    project's, nor one without the file, and no file no scope writes."""
    bare, gone = tmp_path / "bare", tmp_path / "gone"
    bare.mkdir()
    _write(gone / ".softfield/project.md", "gone\n")
    conn = metrics.open_db(tmp_path / "m.sqlite")
    try:
        metrics.upsert_project(conn, "travel-companion", repo=str(repo))
        metrics.upsert_project(conn, "bare", repo=str(bare))
        metrics.upsert_project(conn, "gone", repo=str(gone))
        conn.execute("UPDATE projects SET paused = ? WHERE name = 'gone'", (metrics.FORGOTTEN,))
        found = memory.scoped_files(conn, home)
    finally:
        conn.close()
    assert [(scope, f.path) for scope, f in found] == [
        ("you", home / prompts.OWNER_DOC),
        ("engineering", home / prompts.ENGINEERING_DOC),
        ("travel-companion", repo / ".softfield/project.md"),
    ]


def test_every_file_a_job_is_told_is_listed(home, repo):
    """The list and what ``prompts.brief`` and ``prompts.developer_instructions`` read can't
    drift apart: every file either one reads is on the Memory page."""
    listed = {f.path for f in memory.files(home, repo)}
    said = "".join(prompts.brief(home, role)[0] for role in prompts.SECTIONS).splitlines()

    def marker(path: Path) -> str:
        return next(x for x in path.read_text(encoding="utf-8").splitlines() if "marker-" in x)

    on_disk = [p for root in (home, repo) for p in root.rglob("*.md")]
    read = {p for p in on_disk if marker(p) in said}
    read |= {Path(p) for p in prompts.developer_instructions(home, repo)}
    assert read - listed == set()
    # each of yours and the shipped files is read by a prompt, but task-writing.md, which the
    # lead opens itself; AGENTS.md comes along by itself
    assert {p.name for p in listed - read} == {"task-writing.md", "AGENTS.md"}
    # and with the owner's own files, theirs are read, not the defaults
    config.author_override("owner.md").write_text("mine-owner\n", encoding="utf-8")
    config.author_override("engineering.md").write_text("mine-engineering\n", encoding="utf-8")
    listed = {f.path for f in memory.files(home, repo)}
    assert "mine-owner" in prompts.brief(home, "planner")[0]
    assert config.author_override("owner.md") in listed
    assert str(config.author_override("engineering.md")) in prompts.developer_instructions(
        home, repo
    )
    assert config.author_override("engineering.md") in listed


def test_a_replys_remember_points_are_numbered_in_order_by_their_place():
    points = [
        {"n": 1, "outcome": "remember", "action": "Remember (you): first"},
        {"n": 2, "outcome": "info", "action": "> Remember (you): not one"},
        {"n": 3, "outcome": "remember", "action": "> Forget (engineering): second"},
        {"n": 4, "outcome": "remember", "action": "not a line"},
        "not a point",
    ]
    found = memory.reply_suggestions(points, "f180/m7")
    assert {at: (s.id, s.verb) for at, s in found.items()} == {
        0: ("f180/m7/r1", "remember"),
        2: ("f180/m7/r2", "forget"),
    }
    assert found[2].source == "f180/m7"


def _lines(sheet: dict[str, object], key: str) -> list[memory.Suggestion]:
    return memory.suggestions(str(sheet.get("lessons") or ""), key.split("-")[0])


def test_waiting_gathers_every_source_and_leaves_out_what_was_settled(tmp_path):
    factory = tmp_path / "softfield"
    _write(factory / ".softfield/reports/2026-11-30.md", "## Ideas\n> Forget (you): CPU\n")
    _write(
        factory / ".softfield/memory/backfill.md",
        "> Remember (softfield): one\n> Remember (you): two\n",
    )
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        project = metrics.upsert_project(conn, "softfield", repo=str(factory))
        lessons = "- slow\n> Remember (engineering): a check anyone can run\n"
        metrics.upsert_milestone(conn, project, "f290-runner-loop", signoff={"lessons": lessons})
        metrics.upsert_milestone(conn, project, "f1-no-sheet")
        thread = metrics.planner_thread(conn, project, "f180", "2026-12-01")
        points = [
            {"n": 1, "outcome": "info", "action": "> Remember (you): not a remember point"},
            {"n": 2, "outcome": "remember", "action": "Remember (you): answer from the code"},
        ]
        reply = metrics.add_planner_message(
            conn, thread["id"], "lead", "2026-12-01", "", points=points
        )
        metrics.add_planner_message(
            conn, thread["id"], "owner", "2026-12-01", "> Remember (you): x"
        )
        found = memory.waiting(conn, factory, _lines)
        assert [s.id for s in found] == [
            "f290/r1",
            f"f180/m{reply}/r1",
            "report-2026-11-30/r1",
            "backfill/r1",
            "backfill/r2",
        ]
        assert found[1].text == "answer from the code"
        _remember(conn, project, "backfill/r1", "2026-12-09", "kept in project.md")
        _remember(conn, project, "f290/r1", "2026-12-09", memory.DROPPED)
        _remember(conn, project, "backfill/r2", "2026-12-09", 'no line starts with "x"')
        _remember(conn, project, "report-2026-11-30/r1", None, None)  # on its way: still shown
        found = memory.waiting(conn, factory, _lines)
        # a refused one stays, its plate saying why, until it is kept again or dropped
        assert [s.id for s in found] == [
            f"f180/m{reply}/r1",
            "report-2026-11-30/r1",
            "backfill/r2",
        ]
        # no factory folder: the sheets and the replies alone
        assert [s.id for s in memory.waiting(conn, None, _lines)] == [f"f180/m{reply}/r1"]
    finally:
        conn.close()


# --- the backfill (f180-09, ADR 59 item 2) --------------------------------------------------------

REPO = Path(__file__).resolve().parents[2]
SHIPPED = "## For the shipped instructions"
# The file each backfill scope writes, as the owner has none of their own yet (the defaults)
BACKFILL_FILES = {
    "you": REPO / prompts.OWNER_DOC,
    "engineering": REPO / prompts.ENGINEERING_DOC,
}


def _backfill() -> tuple[str, str]:
    """The backfill's memory part, then its shipped part (plant ideas and developers' notes)."""
    mine, heading, rest = (REPO / memory.BACKFILL).read_text(encoding="utf-8").partition(SHIPPED)
    assert heading, f"the backfill has its {SHIPPED!r} part"
    return mine, rest


def test_every_quoted_line_of_the_backfill_is_a_suggestion_naming_its_sources():
    mine, rest = _backfill()
    lines = mine.splitlines()
    quoted = [n for n, line in enumerate(lines) if line.lstrip().startswith(">")]
    found = memory.suggestions(mine, "backfill")
    assert len(found) == len(quoted) >= 20
    for n in quoted:
        assert lines[n + 1].startswith("From "), f"no source under {lines[n]!r}"
    assert {s.scope for s in found} == {"you", "engineering", "softfield"}
    # the shipped part's quoted lines are plant ideas, never memory lines
    assert sum(line.startswith("> ") for line in rest.splitlines()) >= 10
    assert memory.suggestions(rest, "backfill") == []


def test_every_backfill_line_keeps_cleanly_and_all_kept_stay_within_budget():
    """Kept one after another, each Forget and Change finds its one line (none twice), and the
    files stay under ADR 59 item 7's budgets. Only the package defaults are read: a keep never
    writes them (the owner's copies are outside the repo), and project.md is the owner's (F388)."""
    texts = {scope: path.read_text(encoding="utf-8") for scope, path in BACKFILL_FILES.items()}
    for suggestion in memory.suggestions(_backfill()[0], "backfill"):
        if suggestion.scope not in BACKFILL_FILES:
            continue
        texts[suggestion.scope] = memory.edit(texts[suggestion.scope], suggestion, TODAY)
    for scope, path in BACKFILL_FILES.items():
        assert len(texts[scope].split()) <= memory.BUDGETS[path.name], scope
    assert "about 130k" in texts["you"]


def test_no_backfill_remember_repeats_a_line_the_files_hold():
    held = "\n".join(
        path.read_text(encoding="utf-8")
        for path in [
            *BACKFILL_FILES.values(),
            *(REPO / "runner/instructions").glob("*.md"),
            REPO / prompts.KNOWN_RANGE_DOC,
            REPO / ".softfield/developer.md",
        ]
    )
    for suggestion in memory.suggestions(_backfill()[0], "backfill"):
        if suggestion.scope not in BACKFILL_FILES:
            continue
        if suggestion.verb == "remember":
            assert suggestion.text not in held
            assert suggestion.text.split(":")[0] not in held, suggestion.text


def test_the_memory_page_waits_on_every_backfill_line(tmp_path):
    expected = [s.id for s in memory.suggestions(_backfill()[0], "backfill")]
    conn = metrics.open_db(tmp_path / "db.sqlite")
    try:
        found = memory.waiting(conn, REPO, lambda sheet, key: [])
        assert [s.id for s in found if s.source == "backfill"] == expected
        project = metrics.upsert_project(conn, "softfield", repo=str(REPO))
        _remember(conn, project, expected[0], "2026-12-10", memory.DROPPED)
        found = memory.waiting(conn, REPO, lambda sheet, key: [])
        assert [s.id for s in found if s.source == "backfill"] == expected[1:]
    finally:
        conn.close()


def test_memory_stays_free_of_the_dashboard():
    source = (Path(memory.__file__)).read_text(encoding="utf-8")
    assert "factory_dashboard" not in source
