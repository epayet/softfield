import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from factory_dashboard.app import HOST, PORT
from factory_dashboard.queries import connect
from factory_dashboard.reports import LastAttempts, Week
from runner import claude, cli, metrics, prompts
from runner.agents import JobResult
from runner.claude import ClaudeJob
from runner.config import read_protected
from runner.gates import touching_protected
from runner.gitops import Git
from runner.report import (
    DASHBOARD_URL,
    REPORT_END,
    REPORT_START,
    ClaudeRunRecord,
    SessionReport,
    TaskRecord,
    milestone_report,
    observations,
    render,
    sessions_dir,
    with_report,
)
from runner.runs import close_session, open_session
from runner.usage import ClaudeUsage
from tests.factory_dashboard.conftest import OPUS, PROJECT, SONNET, _job, write_fixture
from tests.factory_dashboard.test_queries import _make_lead_db, write_sonnet_ticket
from tests.runner.conftest import git
from tests.runner.test_loop import (
    _config,
    _rows,
    _run,
)
from tests.runner.test_planner_job import REPORT_FILE, _on_wednesday, _writes_the_report

T0 = datetime(2026, 9, 27, 14, 0, tzinfo=UTC)


def test_a_sessions_title_and_address_are_local(paris):
    """F187 D4: the run's folder is named in local time, so its address is too."""
    text = render(SessionReport(started=T0, ended=T0 + timedelta(minutes=30)))
    assert "# Session 2026-09-27 16:00" in text
    assert f"{DASHBOARD_URL}/runs/20260927-160000" in text


@pytest.mark.parametrize("stray", [False, True])
def test_a_closed_session_keeps_its_report_out_of_git(repo, stray):
    """F453 D3, D4: no commit for the report; a change left over is still committed."""
    s = open_session(_config(repo))
    s.report.tasks.append(TaskRecord("m1-01-a", "m1", "done"))
    if stray:
        (repo / "stray.txt").write_text("left over\n")
    before = git(repo, "rev-parse", "HEAD").strip()
    close_session(s)
    [report] = sessions_dir(repo).glob("*.md")
    assert sessions_dir(repo) == repo / ".softfield" / "var" / "sessions"
    assert "`m1-01-a`" in report.read_text()
    assert git(repo, "status", "--porcelain") == ""
    changed = git(repo, "log", "--name-only", "--format=", f"{before}..").split()
    assert changed == (["stray.txt"] if stray else [])
    # its subject says what it holds: the report isn't in it
    subjects = git(repo, "log", "--format=%s", f"{before}..").splitlines()
    assert subjects == (["runner: changes left over at a session's end"] if stray else [])


def _report() -> SessionReport:
    report = SessionReport(started=T0, ended=T0 + timedelta(minutes=30))
    report.tasks = [
        TaskRecord(
            "m1-01-a",
            "m1",
            "done",
            attempts=1,
            model_s=300,
            tokens_in=1_000_000,
            tokens_out=100_000,
            steps=40,
            warmup_s=35,
        ),
        TaskRecord(
            "m1-02-b", "m1", "escalated", attempts=3, gate_failures=["mypy", "mypy", "ruff"]
        ),
    ]
    report.claude_runs = [ClaudeRunRecord("escalation", "m1-02-b", 120, 5000, 800, 20000, True)]
    return report


def test_local_and_claude_tokens_are_compared():
    usage = ClaudeUsage(input=0, cache_write=100_000, cache_read=9_000_000, output=40_000, steps=30)
    text = render(_report(), usage)
    assert "processed **1.1M tokens** (1,000,000 in, 100,000 out) on 2 task(s)" in text
    # 125k writes + 900k reads + 200k output = 1.2M; reads are 73% of it
    assert "Claude spent **≈1.2M token-equivalents** over 30 steps (≈41k a step; 73%" in text


def test_a_session_report_is_a_summary_with_the_runs_dashboard_link():
    text = render(_report())
    assert "- **Tasks:** 2 attempted: 1 merged (`m1-01-a`), 1 not (`m1-02-b`: escalated)" in text
    assert "- **Headless Claude runs:** 1" in text
    # the run's folder is named after its start; its page has every task, job and gate
    assert f"{DASHBOARD_URL}/runs/20260927-140000" in text
    assert "`softfield dashboard`" in text
    assert "| Task |" not in text and "## Headless Claude runs" not in text
    assert f"http://{HOST}:{PORT}" == DASHBOARD_URL


def test_observations():
    obs = observations(_report())
    assert "First-attempt pass rate: 1/2." in obs
    assert "Most frequent gate failure: `mypy` (2x)." in obs
    assert any("25,000 tokens" in o for o in obs)
    assert any("cold for 1 task" in o for o in obs)


def test_empty_session():
    assert observations(SessionReport(started=T0)) == ["No tasks ran."]


def test_observations_point_the_review_at_widened_tasks_and_edited_tests():
    report = SessionReport(started=T0)
    report.tasks = [
        TaskRecord(
            "m4-01-a",
            "m4",
            "done",
            attempts=1,
            outside_files=["coucou/helper.py"],
            changed_tests=["tests/unit/test_a.py"],
        )
    ]
    obs = observations(report)
    assert "`m4-01-a` changed files outside `files:`: coucou/helper.py." in obs
    assert "`m4-01-a` edited existing tests (review these): tests/unit/test_a.py." in obs


# --- `runner report <key>`: a milestone review's numbers (f1-05, ADR 14 item 16) ----------


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    path = tmp_path / "metrics.sqlite"
    conn = metrics.open_db(path)
    write_fixture(conn)
    conn.close()
    return path


def _numbers(db_path: Path, key: str = "f1") -> str:
    conn = connect(db_path)
    try:
        return milestone_report(conn, PROJECT, key)
    finally:
        conn.close()


def test_the_report_pins_the_milestones_numbers(db_path):
    text = _numbers(db_path)
    assert text.startswith(REPORT_START + "\n") and text.endswith(REPORT_END + "\n")
    assert "| Tickets merged | 3 of 3 |" in text
    assert "| First-attempt pass rate | 1/2 (50%) |" in text
    assert "| Local attempts | 4 |" in text
    assert "| Escalations, directions, checkpoints | 1, 1, 1 |" in text
    assert "| Review rounds | 1 |" in text
    assert "| Findings | 1 blocking, 2 should-fix, 1 nit |" in text
    assert "| Local model | 525k tokens (500,000 in, 25,000 out) |" in text
    assert "| Claude | $7.80 (150k token-equivalents) |" in text


def test_the_report_shows_savings_in_dollars_with_tokens_underneath(db_path):
    text = _numbers(db_path)
    # doing it itself $1.50 (15k equivalents), supporting $4.20 (100k), net -$2.70
    assert "| **All** | 2 | 100 | $1.50 | $4.20 | **-$2.70** |" in text
    assert "| local-qwen3.6-35b-a3b | 2 | 100 | $1.50 | $4.20 | **-$2.70** |" in text
    assert "doing it itself ≈15k token-equivalents, supporting ≈100k" in text
    assert "| claude-opus | 4 | 120k | $7.50 |" in text


def test_the_report_credits_sonnets_lines_and_leaves_removed_tickets_out(db_path):
    write_sonnet_ticket(db_path)
    text = _numbers(db_path)
    assert "| Tickets merged | 4 of 4 |" in text
    # 60 lines at $3 per 200; its own $0.40 job and a fifth of the review and checkpoint
    assert "| claude-sonnet | 1 | 60 | $0.90 | $0.76 | **$0.14** |" in text


def test_the_report_has_the_trend_across_milestones(db_path):
    text = _numbers(db_path)
    trend = text[text.index("### Trends") :]
    assert trend.index("| m4 |") < trend.index("| f1 |")
    assert "| f1 | 3 | 1/2 (50%) | 4 | $7.80 | -$2.70 | +0 |" in trend


@pytest.fixture
def lead_db(tmp_path: Path) -> Path:
    """f1: Opus merged two difficulty-3 lead tickets ($1.60, $1.80) and Sonnet one ($0.50),
    which drew two should-fix findings and a blocking one. f2: Sonnet failed one ($0.10) and
    Opus stepped up ($0.30). f3: no lead ticket."""
    _make_lead_db(tmp_path).close()
    path = tmp_path / "lead.sqlite"
    conn = metrics.open_db(path)
    project = metrics.upsert_project(conn, PROJECT)
    f1 = metrics.upsert_milestone(conn, project, "f1")
    sonnets = metrics.upsert_ticket(conn, project, "f1-03-lead")
    for n, severity in enumerate(["should-fix", "should-fix", "blocking"]):
        metrics.add_finding(conn, f1, f"f1-{n}", ticket_id=sonnets, severity=severity)
    f2 = metrics.upsert_milestone(conn, project, "f2", started="2026-10-02T09:00:00+02:00")
    run = metrics.upsert_run(conn, project, "20261002-100000")
    stepped = metrics.upsert_ticket(
        conn, project, "f2-01-lead", milestone_id=f2, kind="lead", difficulty=3, commit="d" * 40
    )
    for attempt, agent, outcome, cost in [(1, SONNET, "failed", 0.1), (2, OPUS, "passed", 0.3)]:
        _job(conn, run, f2, stepped, "lead-ticket", agent, attempt, outcome, cost_usd=cost)
    f3 = metrics.upsert_milestone(conn, project, "f3", started="2026-10-03T09:00:00+02:00")
    metrics.upsert_ticket(conn, project, "f3-01", milestone_id=f3, kind="developer")
    conn.close()
    return path


def _lead_section(db_path: Path, key: str) -> str:
    text = _numbers(db_path, key)
    start = text.index("### Lead tickets by model")
    assert text.index("### Savings from delegating") < start < text.index("### By agent")
    return text[start : text.index("### By agent")]


def test_the_report_splits_the_milestones_lead_tickets_by_model(lead_db):
    section = _lead_section(lead_db, "f1")
    assert (
        "| Agent | Band | Merged | First time | Step-ups | Dollars | Would-have | Saved |"
        " Should-fix | Blocking |" in section
    )
    assert (
        "| claude-sonnet | difficulty 4 or below | 1 of 1 | 1/1 (100%) | 0 | $0.50 | $1.70"
        " | $1.20 | 2 | 1 |" in section
    )
    assert (
        "| claude-opus | difficulty 4 or below | 2 of 2 | 2/2 (100%) | 0 | $3.40 | - | -"
        " | 0 | 0 |" in section
    )
    assert (
        "| claude-sonnet | difficulty 4 or below | 1 of 1 | 0/1 (0%) | 1 | $0.40 | $1.70"
        " | $1.30 | 0 | 0 |" in _lead_section(lead_db, "f2")
    )


def test_the_report_gives_the_projects_lead_saving_to_date(lead_db):
    # f1's $1.20 and f2's $1.30, whichever milestone is reported
    for key in ("f1", "f2", "f3"):
        assert "**All milestones:** $2.50 saved to date." in _lead_section(lead_db, key), key


def test_the_report_gives_each_agents_faults_beside_the_projects_so_far(lead_db):
    """f1's three findings on Sonnet's ticket, once f1 is reviewed; f2 has no review."""

    def section(key: str) -> str:
        return _lead_section(lead_db, key).split("### Faults per ticket\n", 1)[1]

    assert "No reviewed tickets." in section("f1")
    conn = metrics.open_db(lead_db)
    project = metrics.upsert_project(conn, PROJECT)
    run = metrics.upsert_run(conn, project, "20261002-120000")
    f1 = metrics.upsert_milestone(conn, project, "f1")
    metrics.upsert_ticket(conn, project, "f1-03-lead", merged_by=SONNET)
    _job(conn, run, f1, None, "review", OPUS, 1, "passed")
    conn.close()
    assert "| claude-sonnet | 1 | 3.00 | 1 | 3.0 | 3.00 over 1 |" in section("f1")
    assert "No reviewed tickets." in section("f2")


def test_the_report_says_when_a_milestone_has_no_lead_ticket(lead_db):
    section = _lead_section(lead_db, "f3")
    assert section.startswith("### Lead tickets by model\n\nNo lead tickets.\n")
    assert "| Agent |" not in section


def _commit(git: Git, files: dict[str, str], message: str) -> str:
    for name, text in files.items():
        path = git.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git.run("add", "-A")
    git.run("-c", "user.name=t", "-c", "user.email=t@t.invalid", "commit", "-m", message)
    return git.run("rev-parse", "HEAD").strip()


def _lines(n: int, tag: str) -> str:
    return "".join(f"{tag}{i}\n" for i in range(n))


def test_the_report_counts_code_lines_added_and_removed(db_path, tmp_path):
    git = Git(tmp_path / "code")
    git.repo.mkdir()
    git.run("init", "-q")
    _commit(git, {"runner/x.py": _lines(10, "old")}, "base")
    one = _commit(
        git,
        {"runner/x.py": _lines(30, "new"), "tests/runner/test_x.py": _lines(50, "t")},
        "one",
    )
    two = _commit(git, {"docs/x.md": _lines(5, "d"), "README.md": "r\n"}, "two")
    conn = metrics.open_db(db_path)
    project = metrics.upsert_project(conn, PROJECT)
    f9 = metrics.upsert_milestone(conn, project, "f9")
    for name, commit in [("f9-01", one), ("f9-02", two), ("f9-03", "c" * 40), ("f9-04", None)]:
        added, removed = git.commit_code_lines(commit) if commit else (None, None)
        metrics.upsert_ticket(
            conn, project, name, milestone_id=f9, state="done", commit=commit,
            code_added=added, code_removed=removed,
        )  # fmt: skip
    # another project's f9 is its own milestone: its lines never count here
    other = metrics.upsert_project(conn, "elsewhere")
    theirs = metrics.upsert_milestone(conn, other, "f9")
    metrics.upsert_ticket(
        conn, other, "f9-01", milestone_id=theirs, commit=one, code_added=700, code_removed=1
    )
    conn.close()
    text = _numbers(db_path, "f9")
    assert "| Code lines | +30 −10 (net +20) |" in text
    trend = text[text.index("### Trends") :]
    assert "| f9 |" in trend and trend.count("| +20 |") == 2
    assert "| **All** |" in trend and trend.rstrip().splitlines()[-2].endswith("| +20 |")


def test_the_report_replaces_only_the_text_between_the_markers():
    block = f"{REPORT_START}\nnew\n{REPORT_END}\n"
    doc = f"# Review\n\nBefore.\n\n{REPORT_START}\nold\nnumbers\n{REPORT_END}\n\nAfter.\n"
    assert with_report(doc, block) == f"# Review\n\nBefore.\n\n{block}\nAfter.\n"
    assert with_report(with_report(doc, block), block) == with_report(doc, block)


def test_the_report_goes_at_the_end_when_the_markers_are_missing():
    block = f"{REPORT_START}\nnew\n{REPORT_END}\n"
    assert with_report("# Review\n\nText.\n", block) == f"# Review\n\nText.\n\n{block}"
    assert with_report("", block) == block
    # a lone start marker isn't a block: nothing after it is lost
    lone = f"# Review\n{REPORT_START}\nkept\n"
    assert with_report(lone, block) == f"{lone}\n{block}"


@pytest.fixture
def in_repo(repo, monkeypatch, machine):
    toml = (cli._repo() / ".softfield" / "project.toml").read_text()
    toml = re.sub(r'^name = ".*"\n', "", toml, count=1, flags=re.M)  # its folder's name
    (repo / ".softfield" / "project.toml").write_text(toml)
    monkeypatch.chdir(repo)
    return repo


def test_runner_report_writes_the_review(in_repo, tmp_path, capsys):
    db = tmp_path / "metrics.sqlite"
    conn = metrics.open_db(db)
    write_fixture(conn)
    conn.execute("UPDATE projects SET name = ?", (in_repo.name,))
    conn.close()
    review = in_repo / ".softfield" / "reviews" / "f1.md"
    review.parent.mkdir(parents=True)
    review.write_text(f"# F1 review\n\n{REPORT_START}\nstale\n{REPORT_END}\n\n## Findings\n")
    assert cli.main(["report", "f1", "--db", str(db)]) == 0
    text = review.read_text()
    assert text.startswith("# F1 review\n\n" + REPORT_START)
    assert "stale" not in text and "| Tickets merged | 3 of 3 |" in text
    assert text.endswith(f"{REPORT_END}\n\n## Findings\n")
    assert ".softfield/reviews/f1.md" in capsys.readouterr().out


def test_the_reports_numbers_are_protected_and_the_queries_are_not():
    protected = read_protected(cli._repo())
    assert touching_protected(
        ["tests/runner/test_report.py", "factory_dashboard/queries.py", "runner/report.py"],
        protected,
    ) == ["runner/report.py", "tests/runner/test_report.py"]


# --- the weekly report's item on the desk (F59 D14) ------------------------------------------


@pytest.mark.usefixtures("fake_model")
def test_a_weekly_report_that_lands_opens_one_item_on_the_desk(repo, monkeypatch):
    _on_wednesday(repo, monkeypatch)
    _writes_the_report(monkeypatch, [])
    _run(repo)
    [item] = _rows(repo, "owner_items")
    [project] = [p for p in _rows(repo, "projects") if p["name"] == repo.name]
    assert (item["project_id"], item["kind"], item["subject"], item["text"], item["resolved"]) == (
        project["id"],
        "report",
        "2026-10-26",
        "A weekly report is in: the week of 26 Oct",
        None,
    )
    _run(repo)  # the same week again: no second item
    assert len(_rows(repo, "owner_items")) == 1


@pytest.mark.usefixtures("fake_model")
@pytest.mark.parametrize("case", ["wrote nothing", "failed after writing"])
def test_a_weekly_report_job_that_failed_opens_no_item(repo, monkeypatch, case):
    _on_wednesday(repo, monkeypatch)
    jobs: list[ClaudeJob] = []
    if case == "wrote nothing":
        _writes_the_report(monkeypatch, jobs, text="")
    else:
        _fails_after_writing_the_report(monkeypatch, jobs)
    _run(repo)
    assert len(jobs) == 1
    assert _rows(repo, "owner_items") == []


def _fails_after_writing_the_report(monkeypatch, jobs: list[ClaudeJob]) -> None:
    """Headless Claude as a report's lead that writes the week's file, then fails."""

    def run_claude(job, repo_, timeout, log_path, now, resume=None):
        jobs.append(job)
        (repo_ / REPORT_FILE).parent.mkdir(parents=True, exist_ok=True)
        (repo_ / REPORT_FILE).write_text("## The whole factory\n")
        return JobResult(ok=False, text="it broke", duration_s=1.0)

    monkeypatch.setattr(claude, "run_claude", run_claude)


# --- the weekly report reads in a minute (F59 D15) --------------------------------------------


def _brief(last_attempts: bool = False) -> str:
    """The weekly report's prompt, unwrapped, up to its numbers."""
    monday = date(2026, 12, 14)
    rows = [LastAttempts("claude-sonnet", None, attempts=1, passed=1, dollars=1.0)]
    week = Week(monday=monday, last_attempts=rows if last_attempts else [])
    text = prompts.report_prompt(monday, "r.md", [("The whole factory", week)])
    return " ".join(text.split("### Numbers:")[0].split())


def test_the_weekly_report_is_asked_for_in_short_first_then_bullets():
    text = _brief()
    asked = [
        "`### In short`",
        "`### What changed`",
        "`### What went wrong`",
        "`### Ideas for the factory`",
        "`### Memory`",
    ]
    assert [text.index(heading) for heading in asked] == sorted(map(text.index, asked))
    short, changed, wrong = (text.index(heading) for heading in asked[:3])
    in_short = text[short:changed]
    for limit in ("at most three bullets", "one sentence each", "verdict first"):
        assert limit in in_short, limit
    for part in (text[changed:wrong], text[wrong : text.index(asked[3])]):
        assert "at most six bullets, one line each" in part
    assert "`130 merged (119)`" in text
    assert "no paragraphs" in text.lower()
    assert "about 300 words a scope, the ideas and Memory lines not counted" in text


def test_the_last_attempts_are_one_bullet_under_what_changed():
    """F456 D6: one bullet, to leave room for who is steering."""
    assert "Under What changed, in one bullet" in _brief(last_attempts=True)


def test_runner_report_refuses_an_unknown_milestone_or_database(in_repo, tmp_path, capsys):
    assert cli.main(["report", "f1", "--db", str(tmp_path / "none.sqlite")]) == 1
    db = tmp_path / "metrics.sqlite"
    metrics.open_db(db).close()
    assert cli.main(["report", "f1", "--db", str(db)]) == 1
    assert "no milestone f1" in capsys.readouterr().err
    assert not (in_repo / ".softfield" / "reviews" / "f1.md").exists()
