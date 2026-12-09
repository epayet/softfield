"""The factory's memory (F180 D1 to D4, ADR 59 items 2 and 3): the suggestion lines, the file a
scope writes, a kept line applied to a file's text, and a suggestion's state."""

from datetime import date
from pathlib import Path

import pytest

from runner import config, memory, metrics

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


def test_memory_stays_free_of_the_dashboard():
    source = (Path(memory.__file__)).read_text(encoding="utf-8")
    assert "factory_dashboard" not in source
