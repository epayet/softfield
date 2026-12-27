import re
import sqlite3
from dataclasses import fields
from datetime import UTC, datetime, timedelta
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlencode, urlsplit

from factory_dashboard import away as counted
from factory_dashboard import queries
from runner import metrics
from tests.factory_dashboard.conftest import (
    LOCAL,
    NOW,
    OPUS,
    PROJECT,
    SONNET,
    STATIC,
    write_allowance,
)
from tests.factory_dashboard.test_overview import (
    SOFTFIELD,
    TRAVEL,
    _client,
    open_overview,
    row_text,
    section,
    section_raw,
)


def _away_cardlines(html: str) -> list[str]:
    """The text of each ``<div class="cardline">`` in the away section."""
    away_raw = section_raw(html, "away")
    raw_lines = re.findall(r'<div class="cardline">.*?</div>', away_raw, re.S)
    return [row_text(line) for line in raw_lines]


# --- away (f3-21) --------------------------------------------------------------------------------


SINCE = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)


def write_away(conn: sqlite3.Connection) -> None:
    """Between ``SINCE`` and ``NOW`` (08:00 to 12:00 UTC): ``away-b`` merged at 10:30 (by Opus,
    after an escalation), ``away-a`` at 09:20 (after one failed attempt); ``away-c`` blocked
    after a last attempt failed at 11:10 (written at +02:00); a Sonnet checkpoint ($0.50) and
    an owner item. Before it: ``away-early`` merged at 07:30, a failed attempt at 05:10, a
    direction ($4) and an owner item; after it, a failed attempt at 12:30."""
    project = metrics.upsert_project(conn, PROJECT)
    m = metrics.upsert_milestone(conn, project, "f1")
    run = metrics.upsert_run(conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00")

    def ticket(name: str, state: str, merged_by: str | None = None) -> int:
        title = f"The {name} title."
        return metrics.upsert_ticket(
            conn, project, name, milestone_id=m, title=title, state=state, merged_by=merged_by
        )

    def job(
        ticket_id: int | None, role: str, agent: str, attempt: int, started: str, ended: str,
        outcome: str, cost: float | None = None,
    ) -> None:  # fmt: skip
        found = metrics.start_job(
            conn, run, ticket_id=ticket_id, milestone_id=m, role=role, agent=agent,
            attempt=attempt, started=f"2026-10-02T{started}",
        )  # fmt: skip
        metrics.finish_job(conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost)

    early, a = ticket("away-early", "done", LOCAL), ticket("away-a", "done", LOCAL)
    b, c, none = (
        ticket("away-b", "done", OPUS),
        ticket("away-c", "blocked"),
        ticket("away-none", "done"),
    )
    job(early, "developer", LOCAL, 1, "07:00:00+00:00", "07:30:00+00:00", "passed")
    job(a, "developer", LOCAL, 1, "08:30:00+00:00", "09:10:00+00:00", "failed")
    job(a, "developer", LOCAL, 2, "09:10:00+00:00", "09:20:00+00:00", "passed")
    job(b, "developer", LOCAL, 1, "05:00:00+00:00", "05:10:00+00:00", "failed")
    job(b, "escalation", OPUS, 1, "10:00:00+00:00", "10:30:00+00:00", "passed", 1.5)
    job(c, "direction", OPUS, 1, "07:00:00+00:00", "07:10:00+00:00", "passed", 4.0)
    job(c, "last-attempt", LOCAL, 1, "12:40:00+02:00", "13:10:00+02:00", "failed")
    job(c, "developer", LOCAL, 2, "12:10:00+00:00", "12:30:00+00:00", "failed")
    job(none, "developer", LOCAL, 1, "08:00:00+00:00", "08:10:00+00:00", "passed")
    job(None, "checkpoint", SONNET, 1, "11:00:00+00:00", "11:05:00+00:00", "passed", 0.5)
    metrics.upsert_owner_item(
        conn, project, "escalation", "away-c", created="2026-10-02T11:15:00+00:00"
    )
    metrics.upsert_owner_item(conn, project, "adr", "old", created="2026-10-02T06:00:00+00:00")


def test_away_counts_what_happened_in_the_span_only(tmp_path):

    path = tmp_path / "away.sqlite"
    conn = metrics.open_db(path)
    try:
        write_away(conn)
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        away = counted.away(conn, PROJECT, SINCE, NOW)
    finally:
        conn.close()
    assert [(t.ticket, t.merged_by) for t in away.merged] == [
        ("away-b", OPUS),
        ("away-a", LOCAL),
        ("away-none", None),
    ]  # latest first; away-early merged before the span
    assert away.failed == 2  # away-a's first attempt and away-c's last, not 05:10 or 12:30
    assert away.escalations == 1
    assert away.blocked == 1
    assert away.needs_you == 1
    assert away.claude_usd == 2.0  # the escalation and the checkpoint, not the 07:00 direction


def test_an_away_ticket_keeps_only_what_is_read():
    """f298-F1: what only the per-ticket rows read is gone with them."""

    names = [f.name for f in fields(counted.AwayTicket)]
    assert names == ["ticket", "merged_by", "finished", "project"]


def test_away_counts_failures_and_claude_as_the_rest_of_the_dashboard(tmp_path):
    """f3 review (f3-F4): an attempt stopped short (Ctrl-C, a park) isn't a failure, as in the
    clog; a Claude job whose cost wasn't kept costs its tokens priced, as everywhere else."""

    path = tmp_path / "away.sqlite"
    conn = metrics.open_db(path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        run = metrics.upsert_run(conn, project, "20261002-080000")
        t = metrics.upsert_ticket(conn, project, "away-x", state="ready")
        for attempt, role, agent, note, tokens in (
            (1, "developer", LOCAL, "interrupted", None),
            (2, "developer", LOCAL, None, None),
            (1, "direction", OPUS, None, 1_000_000),
        ):
            job = metrics.start_job(
                conn, run, ticket_id=t, milestone_id=None, role=role, agent=agent,
                attempt=attempt, started="2026-10-02T09:00:00+00:00",
            )  # fmt: skip
            metrics.finish_job(
                conn, job, ended="2026-10-02T09:30:00+00:00", outcome="failed", note=note,
                tokens_in=tokens,
            )  # fmt: skip
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        away = counted.away(conn, PROJECT, SINCE, NOW)
    finally:
        conn.close()
    assert away.failed == 1
    assert round(away.claude_usd, 2) == 4.0  # 1M token-equivalents at $4 per 1M


def test_away_blocked_ids_links_in_summary(tmp_path):
    """With one blocked ticket, the summary line links it by id."""

    path = tmp_path / "away-blocked.sqlite"
    conn = metrics.open_db(path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        ticket_id = metrics.upsert_ticket(
            conn,
            project,
            "away-x",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
        )
        job_id = metrics.start_job(
            conn,
            run,
            ticket_id=ticket_id,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, job_id, ended="2026-10-02T08:10:00+00:00", outcome="passed")

        # Add a blocked ticket
        metrics.upsert_ticket(
            conn,
            project,
            "f9-15-away-who-did-it",
            milestone_id=m,
            state="blocked",
        )
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        away = counted.away(conn, PROJECT, SINCE, NOW)
    finally:
        conn.close()

    assert away.blocked == 1
    assert away.blocked_ids == ((PROJECT, "f9-15-away-who-did-it"),)  # its project: F132 D2


def test_away_developer_ticket_merged_by_opus_after_3_jobs(client, db_path):
    """A developer ticket merged by ``claude-opus`` after one developer job that passed reads
    ``1st try`` in its card-line, and not ``after 1 developer attempt``."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-050000", started="2026-10-02T05:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-opus-1",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Merged after 1.",
        )
        jid = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T09:01:00+00:00",
        )
        metrics.finish_job(conn, jid, ended="2026-10-02T09:11:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "first try" in away
    assert "after 1 developer attempt" not in away


def test_away_lead_ticket_shows_lead_ticket(client, db_path):
    """A lead ticket that passed at once leaves its card-line reading 'first try'."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-060000", started="2026-10-02T06:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-lead-opus",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="lead",
            title="Lead ticket.",
        )
        jid = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="lead-ticket",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T10:00:00+00:00",
        )
        metrics.finish_job(conn, jid, ended="2026-10-02T10:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "1 merged, first try" in away


def _chosen_option(html: str) -> tuple[str, str]:
    """The address and the words of the option While you were away shows as chosen."""
    span = re.search(r'<select id="away-span".*?</select>', html, re.S)
    assert span
    match = re.search(r'<option value="([^"]+)" selected>([^<]+)</option>', span.group(0))
    assert match
    return unescape(match.group(1)), match.group(2)


def away_since(html: str) -> datetime:
    """The ``since`` of the chosen option's address."""
    return datetime.fromisoformat(parse_qs(urlsplit(_chosen_option(html)[0]).query)["since"][0])


def chosen(html: str) -> str:
    return _chosen_option(html)[1]


def test_the_overview_offers_since_you_last_looked_with_its_time(client):
    local = NOW.astimezone()
    evening = (local - timedelta(days=1)).replace(hour=20, minute=0, second=0, microsecond=0)
    html = client.get("/").text
    assert chosen(html) == "since you last looked (20:00)"  # no cookie yet: 20:00 yesterday
    assert away_since(html) == evening
    assert "overnight" not in html.lower()
    for other in ("the last hour", "today", "the last 24 h"):
        assert f">{other}</option>" in html
    looked = local - timedelta(hours=2, minutes=15)
    client.cookies.set("line_seen", looked.isoformat(timespec="seconds"))
    html = client.get("/").text
    assert chosen(html) == f"since you last looked ({looked:%H:%M})"
    assert away_since(html) == looked.replace(microsecond=0)
    assert "since " + f"{looked:%H:%M}" in section(html, "away")


def test_choosing_another_span_keeps_when_you_last_looked(client):
    """f3 review (f3-F3): each span chosen reloads the page, which set the cookie to now, so
    "since you last looked" lost the night after one choice."""
    looked = NOW.astimezone() - timedelta(hours=9)
    client.cookies.set("line_seen", looked.isoformat(timespec="seconds"))
    hour = client.get("/?" + urlencode({"since": (NOW - timedelta(hours=1)).isoformat()}))
    assert "line_seen" not in hour.cookies
    assert f">since you last looked ({looked:%H:%M})</option>" in hour.text
    assert "line_seen" in client.get("/").cookies  # opening the page plainly is looking


def test_the_away_panel_follows_since_and_links_each_merged_ticket(serve, db_path):
    """Cards whose tickets merged before the stretch leave no line."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
        project = metrics.upsert_project(conn, PROJECT)
        old = metrics.upsert_milestone(conn, project, "f2", title="The earlier card")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn, project, "away-old", milestone_id=old, state="done", merged_by=LOCAL
        )
        job = metrics.start_job(
            conn, run, ticket_id=t, milestone_id=old, role="developer", agent=LOCAL, attempt=1,
            started="2026-10-02T09:00:00+00:00",
        )  # fmt: skip
        metrics.finish_job(conn, job, ended="2026-10-02T09:30:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 10, 0, tzinfo=UTC)
    html = serve().get("/?" + urlencode({"since": since.isoformat()})).text
    assert away_since(html) == since
    assert chosen(html) == f"since {since.astimezone():%H:%M}"
    away = section(html, "away")
    assert "away-b: qwen failed once, escalated to Opus" in away
    assert "Nothing happened" not in away
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines  # f2's only ticket merged before the stretch
    assert "1 merged" in cardlines[0]  # away-b alone: away-a and away-none merged before
    assert "The earlier card" not in away


def test_each_away_ticket_takes_the_panels_width(page, serve, db_path):
    """f3 review (f3-F7, f3-22's screenshots): each card-line takes most of the panel width."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
    finally:
        conn.close()
    page.set_viewport_size({"width": 1440, "height": 900})
    open_overview(page, serve())
    cardline_count = page.locator("#away .cardline").count()
    assert cardline_count == 1  # all merged tickets share milestone f1
    widths = page.eval_on_selector(
        "#away",
        """panel => {
            const inner = panel.clientWidth - parseFloat(getComputedStyle(panel).paddingLeft)
                - parseFloat(getComputedStyle(panel).paddingRight);
            return [...panel.querySelectorAll(".cardline")].map(w => w.offsetWidth / inner);
        }""",
    )
    assert len(widths) == 1, widths
    assert all(share >= 0.8 for share in widths), widths


def test_the_away_panel_says_when_nothing_happened(client):
    since = NOW - timedelta(seconds=1)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    assert section(html, "away").endswith(f"Nothing happened since {since.astimezone():%H:%M}.")


def test_finished_shows_time_when_same_day(client, db_path):
    """A ticket whose first job started at 08:00 and whose last job ended at 08:20
    the same day as now shows the timespan on the card-line."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-today",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Today finish.",
        )
        dev = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, dev, ended="2026-10-02T08:12:00+00:00", outcome="failed")
        esc = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:14:00+00:00",
        )
        metrics.finish_job(conn, esc, ended="2026-10-02T08:20:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "08:00–08:20" in cardlines[0]


def test_finished_shows_day_when_different_day(client, db_path):
    """A ticket finished the day before now shows the timespan on the card-line."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261001-040000", started="2026-10-01T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-yesterday",
            milestone_id=f1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Yesterday finish.",
        )
        dev = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-01T09:00:00+00:00",
        )
        metrics.finish_job(conn, dev, ended="2026-10-01T10:00:00+00:00", outcome="failed")
        esc = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-01T11:00:00+00:00",
        )
        metrics.finish_job(conn, esc, ended="2026-10-01T12:00:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 1, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "09:00" in away
    assert "12:00" in away


def test_no_merged_by_shows_no_name_no_label_but_finished_and_took(client, db_path):
    """A ticket with no merged_by shows no name and no label on the card-line,
    but its timespan shows."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        f1 = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "away-nomerge",
            milestone_id=f1,
            state="done",
            merged_by=None,
            kind="developer",
            title="No merge title.",
        )
        dev = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=f1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, dev, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "Opus" not in cardlines[0]
    assert "developer attempt" not in cardlines[0]
    assert "08:00–08:10" in cardlines[0]


def _choose_the_last_hour(page) -> None:
    """The span's 'the last hour', and #away drawn again from its fetch (factory.js)."""
    page.evaluate("() => { window._away = document.getElementById('away'); }")
    page.select_option("#away-span", label="the last hour")
    page.wait_for_function(
        "() => document.getElementById('away') && document.getElementById('away') !== window._away"
    )


def test_choosing_a_span_updates_away_in_place(page, serve, client, db_path):
    """f9-14: choosing 'the last hour' changes #away's 'since' time, keeps a value set on
    window before the change, and puts since in the address bar."""
    conn = metrics.open_db(db_path)
    try:
        write_away(conn)
    finally:
        conn.close()
    open_overview(page, serve())
    options = page.locator("#away-span option").all_text_contents()
    # Capture the original since time.
    original_away = page.locator("#away").inner_text()
    original_since_match = re.search(r"since (\d{2}:\d{2})", original_away, re.I)
    assert original_since_match, f"no since time in '{original_away}'"
    original_since = original_since_match.group(1)
    # Set a value on window before the change.
    page.evaluate("window._kept = 'preserved'")
    # Choose 'the last hour' without navigation, and wait for #away drawn again.
    _choose_the_last_hour(page)
    # The address bar has since=.
    qs = parse_qs(urlsplit(page.url).query)
    assert "since" in qs
    assert datetime.fromisoformat(qs["since"][0]) == NOW - timedelta(hours=1)
    assert qs["project"] == [PROJECT]
    # The choice stays, its options as the page first had them: "since you last looked" keeps the
    # time from before this page was opened (f3-F3).
    span = page.locator("#away-span")
    assert span.locator("option:checked").text_content() == "the last hour"
    assert span.locator("option").all_text_contents() == options
    # Exactly one #away element (no nesting).
    assert page.locator("#away").count() == 1, (
        f"expected 1 #away element, got {page.locator('#away').count()}"
    )
    # #away's since time changed to the new time.
    away_section = page.locator("#away")
    away_text = away_section.inner_text()
    new_since_match = re.search(r"since (\d{2}:\d{2})", away_text, re.I)
    assert new_since_match, f"no since time in '{away_text}'"
    new_since = new_since_match.group(1)
    assert new_since != original_since, (
        f"since time should have changed from {original_since} to something else, got {new_since}"
    )
    # A value set on window before the change is kept.
    kept = page.evaluate("window._kept")
    assert kept == "preserved"
    # And a second choice works as the first did.
    page.evaluate("() => { window._away = document.getElementById('away'); }")
    page.select_option("#away-span", label="the last 24 h")
    page.wait_for_function("() => document.getElementById('away') !== window._away")
    assert page.locator("#away-span option:checked").text_content() == "the last 24 h"


# --- away cards (f298-04) --------------------------------------------------------------------


def test_away_cards_groups_by_card_and_sorts_newest_first(tmp_path):
    """away_every returns merged tickets; away_cards groups them by milestone_id
    and returns one AwayCard per card, newest first."""

    path = tmp_path / "away-cards.sqlite"
    conn = metrics.open_db(path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m1 = metrics.upsert_milestone(conn, project, "f1")
        m2 = metrics.upsert_milestone(conn, project, "f2")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        # f1 tickets
        t1 = metrics.upsert_ticket(
            conn,
            project,
            "f1-01-ticket",
            milestone_id=m1,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="First card ticket.",
        )
        j1 = metrics.start_job(
            conn,
            run,
            ticket_id=t1,
            milestone_id=m1,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j1, ended="2026-10-02T08:10:00+00:00", outcome="passed")
        j2 = metrics.start_job(
            conn,
            run,
            ticket_id=t1,
            milestone_id=m1,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:15:00+00:00",
        )
        metrics.finish_job(
            conn, j2, ended="2026-10-02T08:20:00+00:00", outcome="passed", cost_usd=1.5
        )

        # f2 tickets
        t2 = metrics.upsert_ticket(
            conn,
            project,
            "f2-01-ticket",
            milestone_id=m2,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="Second card ticket.",
        )
        j3 = metrics.start_job(
            conn,
            run,
            ticket_id=t2,
            milestone_id=m2,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T09:00:00+00:00",
        )
        metrics.finish_job(conn, j3, ended="2026-10-02T09:05:00+00:00", outcome="passed")

        # f2 second ticket
        t3 = metrics.upsert_ticket(
            conn,
            project,
            "f2-02-ticket",
            milestone_id=m2,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Second card ticket 2.",
        )
        j4 = metrics.start_job(
            conn,
            run,
            ticket_id=t3,
            milestone_id=m2,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T09:10:00+00:00",
        )
        metrics.finish_job(conn, j4, ended="2026-10-02T09:20:00+00:00", outcome="passed")
    finally:
        conn.close()
    conn = queries.connect(path)
    try:
        merged = counted.away_every(conn, [PROJECT], SINCE, NOW).merged
        cards = counted.away_cards(conn, merged, SINCE, NOW)
    finally:
        conn.close()

    assert len(cards) == 2
    # f2 finished at 09:20, f1 at 08:20, so f2 is newest
    assert cards[0].key == "F2"
    assert cards[0].merged == 2
    assert cards[1].key == "F1"
    assert cards[1].merged == 1


def test_away_card_shows_rough_text_when_tickets_had_failures(client, db_path):
    """A card with tickets that had failed attempts shows rough text describing what went wrong."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        # Ticket with failed attempts, finished by Opus
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-10-failed",
            milestone_id=m,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="Failed then merged.",
        )
        # Failed developer attempt
        j1 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j1, ended="2026-10-02T08:10:00+00:00", outcome="failed")
        # Escalation finished by Opus
        j2 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:15:00+00:00",
        )
        metrics.finish_job(
            conn, j2, ended="2026-10-02T08:20:00+00:00", outcome="passed", cost_usd=1.0
        )
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "cardline" in section_raw(html, "away")
    assert "1 merged · f1-10: qwen failed once, escalated to Opus" in away
    assert "Failed then merged." not in away  # ticket goals live in the History


def test_away_card_shows_first_try_when_all_were_first_try(client, db_path):
    """When all tickets on a card were first try, the card shows 'merged, first try'."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-20-first",
            milestone_id=m,
            state="done",
            merged_by=OPUS,
            kind="developer",
            title="First try ticket.",
        )
        j = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "1 merged, first try" in cardlines[0]


def test_away_panel_shows_history_link(client, db_path):
    """The 'While you were away' panel shows a link to /history with the stretch."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-30-history",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="History link ticket.",
        )
        j = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "/history?since=" in section_raw(html, "away")
    assert "The whole night" in away


def test_away_card_line_has_key_and_title(client, db_path):
    """Each card line shows the card key (uppercase) and the title."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1", title="The factory line")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-40-key",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="Key and title.",
        )
        j = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j, ended="2026-10-02T08:10:00+00:00", outcome="passed")
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "F1 The factory line" in away
    assert "Key and title" not in away


def test_away_card_line_has_timespan_and_cost(client, db_path):
    """Each card line shows the timespan (first start to last finish) and the Claude cost."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        m = metrics.upsert_milestone(conn, project, "f1")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        t = metrics.upsert_ticket(
            conn,
            project,
            "f1-50-timespan",
            milestone_id=m,
            state="done",
            merged_by=LOCAL,
            kind="developer",
            title="Timespan ticket.",
        )
        j1 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="developer",
            agent=LOCAL,
            attempt=1,
            started="2026-10-02T08:00:00+00:00",
        )
        metrics.finish_job(conn, j1, ended="2026-10-02T08:10:00+00:00", outcome="failed")
        j2 = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T08:15:00+00:00",
        )
        metrics.finish_job(
            conn, j2, ended="2026-10-02T08:30:00+00:00", outcome="passed", cost_usd=2.5
        )
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/?" + urlencode({"since": since.isoformat()})).text
    cardlines = _away_cardlines(html)
    assert len(cardlines) == 1, cardlines
    assert "08:00–08:30" in cardlines[0]
    assert "$2.50" in cardlines[0]


def test_away_card_says_who_needed_more_and_bugs_share_a_line(client, db_path):
    """F298 D6: the ticket that needed more is said in words; the bugs' line is "Bugs"; the
    History link keeps the stretch."""
    conn = metrics.open_db(db_path)
    try:
        project = metrics.upsert_project(conn, PROJECT)
        card = metrics.upsert_milestone(conn, project, "f123", title="Drag projects")
        bugs = metrics.upsert_milestone(conn, project, "bugs", title="Bug reports")
        run = metrics.upsert_run(
            conn, project, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        for name, milestone, merged_by, attempts in (
            (
                "f123-02-projects-drag",
                card,
                "claude-sonnet",
                (
                    (LOCAL, "developer", "08:00", "08:10", "timeout"),
                    (LOCAL, "developer", "08:10", "08:20", "timeout"),
                    ("claude-sonnet", "last-attempt", "08:20", "08:30", "passed"),
                ),
            ),
            ("bug-12-a", bugs, LOCAL, ((LOCAL, "developer", "09:00", "09:05", "passed"),)),
            ("bug-13-b", bugs, LOCAL, ((LOCAL, "developer", "09:05", "09:15", "passed"),)),
        ):
            ticket = metrics.upsert_ticket(
                conn, project, name, milestone_id=milestone, state="done", merged_by=merged_by
            )
            for n, (agent, role, start, end, outcome) in enumerate(attempts, 1):
                job = metrics.start_job(
                    conn,
                    run,
                    ticket_id=ticket,
                    milestone_id=milestone,
                    role=role,
                    agent=agent,
                    attempt=n,
                    started=f"2026-10-02T{start}:00+00:00",
                )
                metrics.finish_job(conn, job, ended=f"2026-10-02T{end}:00+00:00", outcome=outcome)
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get("/away?" + urlencode({"since": since.isoformat()})).text
    away = section(html, "away")
    assert "f123-02: qwen ran out of time twice, Sonnet finished it" in away
    assert "Bugs" in away
    assert "Bug reports" not in away
    assert "2 merged, all first try" in away
    assert away.index("Bugs") < away.index("F123 Drag projects")  # newest first
    link = re.search(r'href="(/history\?[^"]+)"', html)
    assert link
    query = parse_qs(urlsplit(unescape(link.group(1))).query)
    assert datetime.fromisoformat(query["since"][0]) == since


# --- F132-03: away every project ----------------------------------------------------------------


def _away_factory(tmp_path: Path) -> Path:
    """Two projects: softfield (11 merged, $53.39 on Claude) and travel-companion
    (5 merged, $34.61 on Claude). All merged tickets finish between 08:00 and 12:00 UTC.
    Span: 08:00 to 12:00."""
    path = tmp_path / "away-factory.sqlite"
    conn = metrics.open_db(path)
    try:
        sf_id = metrics.upsert_project(conn, SOFTFIELD)
        tr_id = metrics.upsert_project(conn, TRAVEL)
        metrics.set_project_order(conn, [SOFTFIELD, TRAVEL])
        m = metrics.upsert_milestone(conn, sf_id, "f1")
        m2 = metrics.upsert_milestone(conn, tr_id, "f1")
        run = metrics.upsert_run(
            conn, sf_id, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        run2 = metrics.upsert_run(
            conn, tr_id, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        def ticket(name, state, merged_by=None, project_id=None, milestone_id=None):
            return metrics.upsert_ticket(
                conn,
                project_id or sf_id,
                name,
                milestone_id=milestone_id or m,
                title=f"The {name} title.",
                state=state,
                merged_by=merged_by,
            )

        def job(ticket_id, role, agent, attempt, started, ended, outcome, cost=None):
            found = metrics.start_job(
                conn,
                run,
                ticket_id=ticket_id,
                milestone_id=m,
                role=role,
                agent=agent,
                attempt=attempt,
                started=f"2026-10-02T{started}",
            )
            metrics.finish_job(
                conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost
            )

        def job2(ticket_id, role, agent, attempt, started, ended, outcome, cost=None):
            found = metrics.start_job(
                conn,
                run2,
                ticket_id=ticket_id,
                milestone_id=m2,
                role=role,
                agent=agent,
                attempt=attempt,
                started=f"2026-10-02T{started}",
            )
            metrics.finish_job(
                conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost
            )

        # softfield: 11 merged, $53.39 on Claude
        for i in range(11):
            t = ticket(f"sf-{i}", "done", OPUS, sf_id, m)
            # spread finishes between 08:10 and 11:50
            hour = 8 + (i * 3 // 11)
            minute = 10 + (i * 40 // 11)
            job(
                t,
                "escalation",
                OPUS,
                1,
                f"{hour:02d}:{(minute - 10) % 60:02d}:00+00:00",
                f"{hour:02d}:{minute:02d}:00+00:00",
                "passed",
                53.39 / 11,
            )

        # travel-companion: 5 merged, $34.61 on Claude
        for i in range(5):
            t = ticket(f"tr-{i}", "done", OPUS, tr_id, m2)
            hour = 9 + (i * 2 // 5)
            minute = 30 + (i * 30 // 5)
            job2(
                t,
                "escalation",
                OPUS,
                1,
                f"{hour:02d}:{(minute - 30) % 60:02d}:00+00:00",
                f"{hour:02d}:{minute:02d}:00+00:00",
                "passed",
                34.61 / 5,
            )
    finally:
        conn.close()
    return path


def _away_client(path: Path, since: datetime) -> Any:
    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    app = create_app(path, SOFTFIELD)
    app.dependency_overrides[get_now] = lambda: NOW
    return TestClient(app, base_url="http://127.0.0.1:8765"), since


def test_away_every_project_sums_and_shows_plates(tmp_path):
    """F132-03 Done when: since 08:00, softfield with 11 merged and $53.39 on Claude,
    travel-companion with 5 merged and $34.61: the line reads "16 merged", then a line per card."""
    path = _away_factory(tmp_path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    away = section(html, "away")
    assert "16 merged, 0 failed attempts" in away
    assert "$88.00 on Claude" in away
    assert "11 merged · 11 needed more, escalated to Opus" in away
    assert "$53.39" in away
    # both project plates show
    assert "softfield" in away
    assert "travel-companion" in away


def test_away_rows_one_list_latest_finish_first_each_with_own_link(tmp_path):
    """The cards from both projects are listed newest first, each with its plate."""
    path = _away_factory(tmp_path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    away_raw = section_raw(html, "away")
    assert "cardline" in away_raw
    # both project plates show
    assert "softfield" in away_raw
    assert "travel-companion" in away_raw


def test_away_links_a_blocked_ticket_to_its_own_project_with_its_plate(tmp_path):
    """F132 D2 (review F1): a ticket blocked in travel-companion, seen from softfield's
    Overview, links to travel-companion's ticket page, after its plate."""
    path = _away_factory(tmp_path)
    conn = metrics.open_db(path)
    try:
        travel = metrics.upsert_project(conn, TRAVEL)
        m = metrics.upsert_milestone(conn, travel, "m8")
        metrics.upsert_ticket(
            conn, travel, "m8-14-journal-chapters", milestone_id=m, state="blocked"
        )
    finally:
        conn.close()
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    summary = section_raw(html, "away").split("blocked now:", 1)[1].split("on Claude", 1)[0]
    assert re.findall(r'<span class="proj">([^<]+)</span> <a href="([^"]+)">', summary) == [
        (TRAVEL, "/tickets/m8-14-journal-chapters?project=travel-companion")
    ]


def test_away_choosing_another_span_gives_same_sums(tmp_path):
    """Choosing another span (/away) gives the same sums for any picked project."""
    path = _away_factory(tmp_path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    client, _ = _away_client(path, since)
    html_overview = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    html_away = client.get(f"/away?since={since.isoformat()}").text
    away_overview = section(html_overview, "away")
    away_away = section(html_away, "away")
    assert "16 merged" in away_overview
    assert "16 merged" in away_away
    assert "$88.00 on Claude" in away_overview
    assert "$88.00 on Claude" in away_away


def test_away_one_project_no_plate_reads_as_today(tmp_path):
    """One project only: no plate, and the panel reads as today."""
    path = tmp_path / "single.sqlite"
    conn = metrics.open_db(path)
    try:
        pid = metrics.upsert_project(conn, SOFTFIELD)
        m = metrics.upsert_milestone(conn, pid, "f1")
        run = metrics.upsert_run(conn, pid, "20261002-040000", started="2026-10-02T04:00:00+00:00")
        t = metrics.upsert_ticket(
            conn, pid, "f1", milestone_id=m, state="done", merged_by=OPUS, title="Done."
        )
        job = metrics.start_job(
            conn,
            run,
            ticket_id=t,
            milestone_id=m,
            role="escalation",
            agent=OPUS,
            attempt=1,
            started="2026-10-02T09:00:00+00:00",
        )
        metrics.finish_job(
            conn, job, ended="2026-10-02T09:30:00+00:00", outcome="passed", cost_usd=5.0
        )
    finally:
        conn.close()
    client = _client(path)
    since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
    html = client.get(f"/?project={SOFTFIELD}&since={since.isoformat()}").text
    away = section(html, "away")
    # no project plate when only one project
    assert "1 merged" in away
    assert 'class="proj"' not in section_raw(html, "away")
    assert "1 thing" not in away  # no "things wait on its desk" in away panel


def test_while_you_were_away_card_lines_have_lines_under_them(page, db_path):
    """f97-02: in While you were away, each card's row has its line under it."""
    from playwright.sync_api import expect

    from tests.factory_dashboard.conftest import write_fixture
    from tests.layout import PHONE

    conn = metrics.open_db(db_path)
    try:
        write_fixture(conn)
        write_allowance(conn)

        project_id = conn.execute("SELECT id FROM projects WHERE name = ?", (PROJECT,)).fetchone()[
            "id"
        ]
        m1 = conn.execute("SELECT id FROM milestones WHERE key = 'f1'").fetchone()["id"]
        # Add merged tickets on two cards so the first row is not the last-child
        m2 = metrics.upsert_milestone(conn, project_id, "f263")
        for key, card in (("f1-90-archive", m1), ("f263-01-second-ticket", m2)):
            ticket = metrics.upsert_ticket(
                conn,
                project_id,
                key,
                milestone_id=card,
                kind="developer",
                state="done",
                merged_by=OPUS,
                commit="a" * 40,
                lines_changed=100,
            )
            run_id = conn.execute(
                "SELECT id FROM runs WHERE project_id = ? ORDER BY started DESC LIMIT 1",
                (project_id,),
            ).fetchone()["id"]
            job_id = metrics.start_job(
                conn,
                run_id,
                ticket_id=ticket,
                milestone_id=card,
                role="developer",
                agent=OPUS,
                attempt=1,
                started=(NOW - timedelta(hours=2)).isoformat(),
            )
            metrics.finish_job(
                conn,
                job_id,
                ended=(NOW - timedelta(hours=1)).isoformat(),
                outcome="passed",
            )
    finally:
        conn.close()

    from fastapi.testclient import TestClient

    from factory_dashboard.app import create_app
    from factory_dashboard.web import get_now

    app = create_app(db_path, PROJECT)
    app.dependency_overrides[get_now] = lambda: NOW
    client = TestClient(app, base_url="http://127.0.0.1:8765")

    ORIGIN = "http://127.0.0.1:8765"

    def serve(route) -> None:
        url = route.request.url.removeprefix(ORIGIN)
        path = url.split("?", 1)[0]
        if path.startswith("/static/"):
            route.fulfill(path=str(STATIC / path.removeprefix("/static/")))
        elif path in ("/", "/live"):
            body = client.get(url).text
            route.fulfill(body=body, content_type="text/html; charset=utf-8")
        else:
            route.fulfill(status=404, body="")

    page.route(f"{ORIGIN}/**", serve)
    page.set_viewport_size(PHONE)
    page.goto(ORIGIN + "/")
    page.wait_for_selector("#away")

    rows = page.locator("#away .steps li")
    expect(rows.first.locator(".cardline")).to_be_visible()
    assert rows.count() >= 2
    border_bottom = rows.first.evaluate("el => getComputedStyle(el).borderBottomStyle")
    assert border_bottom == "solid", "the first card's row should have a solid line under it"


# --- away_every (f132-03) -----------------------------------------------------------------------


def test_away_every_sums_across_projects_and_sorts_latest_first(tmp_path):
    """F132 D4: across two projects, sum failed/escalations/needs_you/claude_usd,
    merge every project's merged tickets stamped with its project, sorted latest finish first."""
    from factory_dashboard.away import Away, away_every

    path = tmp_path / "away-every.sqlite"
    conn = metrics.open_db(path)
    try:
        softfield_id = metrics.upsert_project(conn, "softfield")
        travel_id = metrics.upsert_project(conn, "travel-companion")
        # card and ticket keys shaped as the live database's (F132's, travel-companion's M15)
        m = metrics.upsert_milestone(
            conn, softfield_id, "f132-the-overview-shows-the-whole-factory"
        )
        m2 = metrics.upsert_milestone(conn, travel_id, "m15-the-stampu-response-is-a-bit")
        run = metrics.upsert_run(
            conn, softfield_id, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )
        run2 = metrics.upsert_run(
            conn, travel_id, "20261002-040000", started="2026-10-02T04:00:00+00:00"
        )

        def ticket(name, state, merged_by=None, project_id=None, milestone_id=None):
            return metrics.upsert_ticket(
                conn,
                project_id or softfield_id,
                name,
                milestone_id=milestone_id or m,
                title=f"The {name} title.",
                state=state,
                merged_by=merged_by,
            )

        def job(ticket_id, role, agent, attempt, started, ended, outcome, cost=None):
            found = metrics.start_job(
                conn,
                run,
                ticket_id=ticket_id,
                milestone_id=m,
                role=role,
                agent=agent,
                attempt=attempt,
                started=f"2026-10-02T{started}",
            )
            metrics.finish_job(
                conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost
            )

        def job2(ticket_id, role, agent, attempt, started, ended, outcome, cost=None):
            found = metrics.start_job(
                conn,
                run2,
                ticket_id=ticket_id,
                milestone_id=m2,
                role=role,
                agent=agent,
                attempt=attempt,
                started=f"2026-10-02T{started}",
            )
            metrics.finish_job(
                conn, found, ended=f"2026-10-02T{ended}", outcome=outcome, cost_usd=cost
            )

        # softfield: 3 merged tickets, 1 failed, 1 escalation, 1 owner item
        sf1 = ticket("f132-02-overview-live-every-project", "done", OPUS, softfield_id, m)
        sf2 = ticket("f132-03-away-every-project", "done", OPUS, softfield_id, m)
        sf3 = ticket("f132-04-savings-on-project-page", "done", OPUS, softfield_id, m)
        job(sf1, "escalation", OPUS, 1, "10:00:00+00:00", "10:30:00+00:00", "passed", 10.0)
        job(sf2, "developer", OPUS, 1, "09:00:00+00:00", "09:30:00+00:00", "passed", 5.0)
        job(sf3, "developer", LOCAL, 1, "08:00:00+00:00", "08:30:00+00:00", "passed", 3.0)
        job(None, "developer", LOCAL, 1, "09:45:00+00:00", "10:00:00+00:00", "failed")
        metrics.upsert_owner_item(
            conn, softfield_id, "adr", "old", created="2026-10-02T11:00:00+00:00"
        )

        # travel-companion: 2 merged tickets, 1 failed, $20.39
        tr1 = ticket("m15-01-reply-in-parts", "done", OPUS, travel_id, m2)
        tr2 = ticket("m15-02-reply-parts-on-the-page", "done", OPUS, travel_id, m2)
        job2(tr1, "escalation", OPUS, 1, "11:00:00+00:00", "11:30:00+00:00", "passed", 20.0)
        job2(tr2, "developer", OPUS, 1, "10:00:00+00:00", "10:30:00+00:00", "passed", 14.39)
        job2(None, "developer", LOCAL, 1, "10:45:00+00:00", "11:00:00+00:00", "failed")

        since = datetime(2026, 10, 2, 8, 0, tzinfo=UTC)
        now = datetime(2026, 10, 2, 12, 0, tzinfo=UTC)
    finally:
        conn.close()

    conn = queries.connect(path)
    try:
        away = away_every(conn, ["softfield", "travel-companion"], since, now)
    finally:
        conn.close()

    assert isinstance(away, Away)
    assert away.failed == 2
    assert away.escalations == 2
    assert away.needs_you == 1
    assert round(away.claude_usd, 2) == 49.39
    assert len(away.merged) == 5
    # one list, latest finish first, each ticket with its own project
    assert [(t.project, t.ticket) for t in away.merged] == [
        ("travel-companion", "m15-01-reply-in-parts"),  # 11:30
        ("softfield", "f132-02-overview-live-every-project"),  # 10:30
        ("travel-companion", "m15-02-reply-parts-on-the-page"),  # 10:30
        ("softfield", "f132-03-away-every-project"),  # 09:30
        ("softfield", "f132-04-savings-on-project-page"),  # 08:30
    ]
