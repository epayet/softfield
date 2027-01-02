"""The developer's prompt (ADR 12 item 1): one finish line, last before any retry text."""

import inspect
import json
import re
import shlex
import time
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from factory_dashboard.quality import Quality
from factory_dashboard.queries import LeadRow
from factory_dashboard.reports import ClaudeWeek, Fall, LastAttempts, Steering, Week
from runner import allowance, memory, milestone, planner, prompts, shots
from runner.config import Checks
from runner.prompts import local_prompt
from runner.tasks import parse_task
from tests.runner.conftest import write_task


def test_a_prompts_test_line_is_the_projects_command_then_the_tests():
    vitest = Checks(test=("npx", "vitest", "run"), test_dirs=("src",))
    assert prompts.check_line(vitest, ("src/a.test.js",)) == "npx vitest run src/a.test.js"
    assert prompts.check_line(vitest) == "npx vitest run src"  # no ticket's tests: the suite
    assert prompts.check_line(Checks()) == "uv run pytest -q -p no:cacheprovider tests"
    script = Checks(test=("sh", "-c", 'for t; do sh "$t"; done', "sh"), test_dirs=("src",))
    assert shlex.split(prompts.check_line(script)) == [*script.test, "src"]  # pasted, it runs


def test_a_prompts_test_line_runs_on_the_projects_workers():
    checks = Checks(test=("uv", "run", "pytest"), test_dirs=("tests", "apps"), test_workers=16)
    assert prompts.check_line(checks) == "uv run pytest -n 16 tests apps"
    assert prompts.check_line(checks, ("tests/test_a.py",)) == "uv run pytest -n 16 tests/test_a.py"
    alone = replace(checks, test_workers=0)
    assert prompts.check_line(alone) == "uv run pytest tests apps"


@pytest.mark.parametrize("name", ["ESCALATION", "REVIEW", "REVIEW_FACTORY"])
def test_no_prompt_names_pytest_itself(name):
    text = getattr(prompts, name)
    assert "uv run pytest" not in text and "`{tests}`" in text


def test_the_finish_line_is_one_check_all_command(tmp_path: Path):
    task = parse_task(write_task(tmp_path, "m1-01-thing"), 1000)
    prompt = local_prompt(task)
    assert prompt.rstrip().endswith(
        "Finish by running `softfield check-all --fix --task m1-01-thing` and fixing what it"
        " reports."
    )
    assert "pipes (`|`), redirections\nand unknown flags are refused" in prompt


def _file(repo: Path, name: str, length: int, at: dict[int, str] | None = None) -> None:
    """A file of ``length`` lines, with ``at``'s lines by number."""
    lines = [(at or {}).get(n, f"# {n}") for n in range(1, length + 1)]
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def _ticket(repo: Path, files: list[str], tests: list[str], context: str):
    path = write_task(repo / ".softfield/tasks/ready", "m1-01-thing")
    task = parse_task(path, 1000)
    return replace(
        task, files=tuple(files), tests=tuple(tests), sections=task.sections | {"Context": context}
    )


def _todays(task, extra: str = "") -> str:
    """The prompt without a map, as before F338."""
    text = task.path.read_text(encoding="utf-8")
    return (
        "Implement the task below in this repository. Start from the files under `files:`;\n"
        "change other files only if the goal needs it. Write or update tests for what"
        ' "Done when"\n'
        "asks, in the test files under `tests:`. Never edit protected paths\n"
        "(.softfield/protected-paths.txt) and never run git. If you're stuck, write BLOCKED.md"
        " as\n"
        "your rules describe, then stop. Run commands exactly as written: pipes (`|`),"
        " redirections\n"
        "and unknown flags are refused, and a refused command returns nothing.\n"
        f"\n{text}\n\n"
        "Finish by running `softfield check-all --fix --task m1-01-thing` and fixing what it"
        " reports.\n"
        f"{extra}"
    )


READ_IN_PARTS = (
    "These files are long: Grep for what you need and Read it with offset and limit, 200 lines"
    " at a time; reading them whole fills your room and what you read first is lost."
)


def test_the_prompt_maps_the_long_files_and_the_names_context_backticks(tmp_path: Path):
    """F338 D3: each long file of `files:` and `tests:`, its length, and where the names are."""
    _file(
        tmp_path,
        "app/milestones.py",
        1200,
        {412: "def review_ideas(conn):", 500: "    async def idea_vals(self) -> list[str]:"},
    )
    _file(tmp_path, "tests/test_thread.py", 2336, {7: "class FakeThread:", 90: "def test_it():"})
    task = _ticket(
        tmp_path,
        ["app/milestones.py"],
        ["tests/test_thread.py"],
        "- Change `review_ideas` and `idea_vals()`; see `FakeThread` and `test_it` in"
        " `app/milestones.py`.",
    )
    prompt = local_prompt(task, "RETRY WORDS\n")
    mapped = (
        "- app/milestones.py (1,200 lines): `review_ideas` line 412, `idea_vals` line 500\n"
        "- tests/test_thread.py (2,336 lines): `FakeThread` line 7, `test_it` line 90\n"
        f"{READ_IN_PARTS}\n"
    )
    finish = "Finish by running `softfield check-all --fix --task m1-01-thing`"
    assert mapped in prompt
    assert prompt.count(READ_IN_PARTS) == 1
    assert prompt.index(task.path.read_text(encoding="utf-8")) < prompt.index(mapped)
    assert prompt.index(mapped) < prompt.index(finish)
    # the finish line stays the last instruction before the retry's words
    assert prompt.endswith(f"{finish} and fixing what it reports.\nRETRY WORDS\n")
    # nothing else changed: without the map it is today's prompt
    start = prompt.index(mapped)
    end = prompt.index(finish)
    assert prompt[:start] + prompt[end:] == _todays(task, "RETRY WORDS\n")


def test_a_long_file_with_no_name_found_is_listed_with_its_length_alone(tmp_path: Path):
    """A name that is only called, only part of a longer one, or absent adds nothing."""
    _file(
        tmp_path,
        "app/big.py",
        401,
        {3: "x = missing()", 4: "def missing_too():", 5: "# def gone(): a comment"},
    )
    task = _ticket(tmp_path, ["app/big.py"], ["app/big.py"], "`missing` and `gone`")
    prompt = local_prompt(task)
    assert f"- app/big.py (401 lines)\n{READ_IN_PARTS}\n" in prompt
    assert prompt.count("app/big.py (401 lines)") == 1  # in `files:` and `tests:`: once


def test_without_a_long_file_the_prompt_is_todays_word_for_word(tmp_path: Path):
    """A short file (400 lines is not over 400), one that doesn't exist yet, and a folder."""
    _file(tmp_path, "app/short.py", 400, {2: "def thing():"})
    (tmp_path / "tests").mkdir()
    task = _ticket(tmp_path, ["app/short.py", "app/new.py", "tests"], ["tests/test_new.py"], "x")
    assert local_prompt(task) == _todays(task)
    assert local_prompt(task, "MORE\n") == _todays(task, "MORE\n")


def test_the_map_reads_no_file_outside_the_repo(tmp_path: Path):
    """A ticket's path may not name, by `..`, an absolute path or a link, a file elsewhere."""
    repo = tmp_path / "repo"
    _file(tmp_path, "outside.py", 900, {5: "def secret():"})
    repo.mkdir()
    (repo / "link.py").symlink_to(tmp_path / "outside.py")
    paths = ["../outside.py", str(tmp_path / "outside.py"), "link.py"]
    task = _ticket(repo, paths, paths, "`secret`")
    assert local_prompt(task) == _todays(task)


def test_a_ticket_outside_a_tasks_folder_gets_no_map(tmp_path: Path):
    task = parse_task(write_task(tmp_path, "m1-01-thing"), 1000)
    assert local_prompt(replace(task, files=(str(Path(__file__)),))) == _todays(task)


def test_developers_are_told_to_read_any_long_file_in_parts():
    """F338 D3: the same for files the ticket doesn't name, within the 15 notes."""
    text = (ROOT / "runner/instructions/developer.md").read_text(encoding="utf-8")
    notes = re.findall(r"^\d+\. .*$", text, re.MULTILINE)
    assert len(notes) <= 15
    [note] = [n for n in notes if "f327-01" in n]
    for said in ("over 400 lines", "ticket's or not", "Grep", "offset", "limit", "200 lines"):
        assert said in note, said


def test_the_lead_may_reset_the_branch_and_an_escalation_may_finish_first():
    """ADR 15 items 7 and 8: the next attempt builds on the branch unless the lead says reset."""
    assert "reset: true" in prompts.DIRECTION
    assert '"reset": true' in prompts.ESCALATION
    options = prompts.ESCALATION.split("Do exactly one of:", 1)[1]
    assert options.index("finish") < options.index("requeue") < options.index("implemented")
    assert "git checkout task/{id}" in prompts.ESCALATION
    assert "has been reset" not in prompts.RETRY


def test_a_lead_ticket_is_told_it_has_no_web_and_names_a_missing_fact():
    """F376 D2 (ADR 33 item 3): it stops as it does for any ticket that can't be done."""
    text = " ".join(prompts.LEAD_TICKET.split())
    assert "You have no web" in text
    assert "a fact from a page that it doesn't give, change nothing" in text
    assert "say which fact in your final message, never guess it" in text


def test_a_lead_ticket_that_changes_nothing_opens_with_why():
    """F457 D4: the owner reads those words."""
    text = " ".join(prompts.LEAD_TICKET.split())
    assert "When you change nothing, open your final message with the reason" in text
    assert "two or three plain sentences the owner will read" in text


def test_an_old_lead_tickets_note_says_when_to_correct_and_when_to_stop():
    """F483 D3: a moved detail is corrected and built; a met goal or a later decision stops."""
    text = " ".join(prompts.LEAD_OLD_NOTE.split())
    assert "at the ADRs accepted since" in text
    moved, gone, against = text.split(" - ")[1:]
    assert "A detail moved" in moved and "correct it, build the ticket" in moved
    assert "add one line to its card's doc" in moved and "is a pointer, not a limit" in moved
    assert "already met" in gone and "is gone: change nothing and say so" in gone
    assert "later decision of the owner's" in against
    assert "change nothing and say which" in against


def test_the_planner_prompt_names_the_block_the_branch_and_the_approval_rule():
    """f6-02: the planner plans as the lead did with the owner (ADR 20 items 4–7, f6 D2, D4)."""
    text = prompts.PLANNER
    # The block (D2): last, with the points and the proposals' key points
    block = text.split("```json", 1)[1]
    for field in ('"points"', '"answer"', '"action"', '"proposals"', '"key_points"', '"flag"'):
        assert field in block
    assert "nothing after it" in text and text.rstrip().endswith("```")
    # The branch (D4): drafts on plan/<card> only, in the drafts' folders, committed by the runner
    assert "plan/{card} only, never main" in text and "`git checkout plan/{card}`" in text
    for folder in (".softfield/adr/", ".softfield/cards/{card}-mockup/", ".softfield/tasks/later/"):
        assert folder in text
    assert "self-contained HTML" in text and "don't commit" in text
    # The frame the owner reads a mock-up in runs its scripts and nothing else (F104 D1)
    for refused in ("no localStorage", "no alert or confirm", "no request to the dashboard"):
        assert refused in text
    # The approval rule (item 7): nothing queued until the owner approves; only a replan's
    # branch touches .softfield/tasks/ready/ (f6-13)
    assert "Nothing is queued without their approval" in text
    assert "Only a `replan` may touch .softfield/tasks/ready/" in text
    # Questions first, every point agreed by default, and push back (owner.md)
    assert text.index("questions and comments first") < text.index("then revise")
    assert "counts as agreed" in text and "Challenge them" in text


def test_the_planner_plans_a_split_or_a_move_first():
    """ADR 55 item 8: a file near its size limit, or a cycle ahead, gets its own lead ticket
    before the work, so the block is only the backstop."""
    text = prompts.PLANNER.format(
        thread="F1", card="f1", comments="", text="x", threads="none"
    ).split("```json", 1)[0]
    assert "within 10% of its `[checks]` limit" in text
    assert "from a module that imports theirs" in text
    assert "the split or the move first, as its own move-only lead ticket" in text


def test_the_planner_answers_a_size_or_imports_block_with_a_move_only_ticket_first():
    """ADR 55 item 6: the look at a blocked ticket never has it fix a structure check itself."""
    text = prompts.PLANNER.format(
        thread="F1", card="f1", comments="", text="x", threads="none"
    ).split("```json", 1)[0]
    [rule] = [bullet for bullet in text.split("\n- ") if "`size` or `imports` block" in bullet]
    assert "with a move-only lead ticket first, the blocked ticket after it" in rule
    assert "ADR 55 item 6" in rule
    assert "only asks to lower a number in .softfield/project.toml needs no move" in rule


def test_the_general_thread_has_no_branch_and_proposes_seeds():
    text = prompts.PLANNER_GENERAL
    assert "plan/" not in text and "change nothing" in text and "`seed`" in text
    assert "Nothing is queued without their approval" in text and "```json" in text


@pytest.mark.parametrize("text", [prompts.PLANNER, prompts.PLANNER_GENERAL])
def test_both_planner_prompts_look_for_duplicates_and_propose_a_merge(text):
    """f6-12: before answering, the cards in .softfield/cards/ (every state, F25 D2) and the
    other threads; a repeat is a point and a `merge` proposal, which the runner applies at
    once (F49 D1), keeping the more advanced card (D2)."""
    looks = text.index("Before answering")
    assert ".softfield/cards/ in every state (building and done too)" in text[looks:]
    assert "idea, planning or ready" not in text
    assert "{threads}" in text and "repeats another" in text
    assert "`merge`" in text and '"into"' in text.split("```json", 1)[1]
    assert "applies the merge on its own" in text and "once the owner approves" not in text
    assert "building over ready over planning over idea" in text
    assert text.index("Before answering") < text.index("```json")


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_the_planner_checks_a_seed_is_still_needed_before_answering(text):
    """F25 D1-D3: against the code and `git log`; done is dropped, a building card merged into.
    Before approval only: a message on a built card is no seed to drop. A done one gets no
    draft, which "Plant and build" would approve on its own."""
    rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
    [check] = [part for part in rendered.split("\n") if part.startswith("Before answering")]
    when = check.split("check the seed is still needed")[0]
    assert "while the card is an idea or being planned" in when
    assert "on the general thread, when their message brings an idea" in when
    assert "(never a `merge` into a done card), and draft nothing" in check
    assert "read the code it is about and `git log`, not only the plan" in check
    assert "done already, made moot by later work, or open" in check
    assert "your first point, naming the commit or card" in check
    assert "suggestion to drop it" in check
    assert "one a building card covers is a `merge` into that card" in check


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_the_planner_merges_only_the_same_ask_and_names_a_related_card(text):
    """f311-01 (D1): a merge is for the same change or question; a card that is only related
    is named in a point, and a kept card's title still covers its own note."""
    rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
    assert "asks for the same change or the same question" in rendered
    assert "leads into, builds on or relates to another isn't a repeat" in rendered
    assert "name that card in a point and propose no `merge`" in rendered
    assert "title still covers its own note" in rendered


ROOT = Path(__file__).resolve().parents[2]
LEAD_PROMPTS = {
    "planner": (prompts.PLANNER, prompts.PLANNER_GENERAL),
    "lead-ticket": (prompts.LEAD_TICKET,),
    "escalation": (prompts.ESCALATION,),
    "checkpoint": (prompts.CHECKPOINT,),
    "review": (prompts.REVIEW,),
    "setup": (prompts.SETUP,),
    "report": (prompts.REPORT,),
}


def test_the_factorys_own_instructions_name_no_project_and_no_mum():
    files = sorted((ROOT / "runner" / "instructions").rglob("*.md"))
    files += [ROOT / "runner" / "prompts.py", ROOT / "runner" / "gates.py"]
    files.append(ROOT / "docs" / "workflow.md")
    leaks = [
        f"{path.relative_to(ROOT)}:{n}: {line.strip()[:80]}"
        for path in files
        for n, line in enumerate(path.read_text().splitlines(), 1)
        if re.search(r"coucou|\bmum\b", line, re.IGNORECASE)
    ]
    assert not leaks, "\n".join(leaks)


def _lead_doc(repo: Path, headings: tuple[str, ...]) -> None:
    (repo / prompts.OWNER_DOC).parent.mkdir(parents=True, exist_ok=True)
    (repo / prompts.OWNER_DOC).write_text("# The owner\n\n- Low ceremony.\n")
    body = "".join(f"## {h}\nWhat {h} says.\n- ### not a section\n\n" for h in headings)
    (repo / prompts.LEAD_DOC).write_text("# The lead\n\nThe model.\n\n" + body)


def test_every_section_a_lead_role_needs_is_a_heading_of_the_real_lead_md():
    """f21 D2: a renamed section fails here, at commit, not in a run."""
    assert set(prompts.SECTIONS) == set(LEAD_PROMPTS)
    headings = set(prompts.sections((ROOT / prompts.LEAD_DOC).read_text(encoding="utf-8")))
    headings |= set(prompts.sections((ROOT / prompts.KNOWN_RANGE_DOC).read_text(encoding="utf-8")))
    for role, names in prompts.SECTIONS.items():
        assert names and set(names) <= headings, role
        text, missing = prompts.brief(ROOT, role)
        assert missing == []
        assert text.startswith((ROOT / prompts.OWNER_DOC).read_text(encoding="utf-8").strip())


@pytest.mark.parametrize("role", ["lead-ticket", "escalation"])
def test_a_lead_that_writes_code_is_told_the_rules_a_developers_file_holds(role):
    """rules.md reaches developers only, and a lead's job can't take it whole: it may edit
    protected paths (f127 review, F4). ADR 41: what a lead is asked to do doesn't change."""
    text = prompts.brief(ROOT, role)[0]
    for rule in ("no new dependencies", "Accepted ADR", "Never skip, xfail or delete a test"):
        assert rule in text, rule


def test_the_roles_get_the_sections_f21_d2_lists():
    escalations, review = "Escalations (headless or interactive)", "Review"
    assert {
        "planner": ("Authority", "Plan", "Planning room", "Tickets"),
        "lead-ticket": ("Your own work", "Tickets"),
        "escalation": ("Known range", escalations, "Your own work"),
        "checkpoint": (review, "Sign-off sheet", "Reporting"),
        "review": (review, "Sign-off sheet", "Reporting"),
        "setup": ("Authority", "ADRs"),  # F122 D3: bootstrap.md is its prompt
        "report": ("Reporting",),  # F59 D6
    } == prompts.SECTIONS


def _a_week(monday: date, merged: int, timeouts: int) -> Week:
    before = Week(
        monday=monday - timedelta(days=7),
        milestones_done=3,
        merged={"local-m": 20},
        dollars={"planner": 50.0},
        attempts={"local-m": 50},
        passed={"local-m": 18},
        timeouts=14,
    )
    return Week(
        monday=monday,
        milestones_done=22,
        merged={"local-m": merged, "claude-opus": 42},
        dollars={"planner": 150.0, "lead-ticket": 77.0, "review": 58.0},
        hours={"local-m": 40.0, "claude-opus": 12.5},
        attempts={"local-m": 104},
        passed={"local-m": 80},
        timeouts=timeouts,
        escalations=3,
        savings=120.0,
        previous=before,
        jobs=200,
    )


def test_the_weeks_faults_are_beside_the_week_befores_and_only_when_there_are_some():
    monday = date(2026, 10, 19)
    plain = _a_week(monday, 80, 4)
    assert "Faults" not in prompts.report_prompt(monday, "x.md", [("softfield", plain)])
    assert plain.previous is not None
    then = replace(plain.previous, faults={"local-m": Quality(4, 2.5, 1, 1)})
    week = replace(plain, faults={"local-m": Quality(10, None, 2, 13)}, previous=then)
    text = " ".join(prompts.report_prompt(monday, "x.md", [("softfield", week)]).split())
    assert "say how each agent did beside the week before" in text
    assert (
        "local-m 1.50 over 10 tickets, 2 blocking"
        " (the week before: local-m 0.50 over 4 tickets, 1 blocking, difficulty 2.5)" in text
    )
    alone = prompts.week_numbers(replace(week, previous=None))
    assert "2 blocking (the week before: none reviewed)" in alone


def test_the_report_prompt_carries_every_scopes_numbers_its_sections_and_quoted_ideas():
    """F59 D6, D7: the week's numbers for the whole factory and each project, as text; the
    sections it writes, and its ideas as quoted lines under their headings."""
    monday = date(2026, 10, 19)
    scopes = [
        ("The whole factory", _a_week(monday, 80, 4)),
        ("travel-companion", _a_week(monday, 31, 1)),
    ]
    text = prompts.report_prompt(monday, ".softfield/reports/2026-10-19.md", scopes)
    assert "week of 19 Oct" in text and ".softfield/reports/2026-10-19.md" in text
    whole, project = text.split("### Numbers: The whole factory", 1)[1].split(
        "### Numbers: travel-companion"
    )
    assert "Tickets merged: 122 (the week before: 20)" in whole
    assert "Tickets merged: 73 (the week before: 20)" in project
    assert "Timeouts: 4 (the week before: 14)" in whole and "Timeouts: 1 " in project
    assert "Claude's dollars: $285.00 (the week before: $50.00)" in whole
    assert "planner $150.00, lead-ticket $77.00, review $58.00" in whole
    assert "80 passed of 104 (77%) (the week before: 18 of 50, 36%)" in whole
    assert "Milestones done: 22 (the week before: 3)" in whole
    assert "Escalations: 3" in whole and "Savings: $120.00" in whole
    assert "local-m 40.0" in whole
    # D5, D6: its sections and what each says; D7: an idea is one quoted sentence
    assert "`## The whole factory`" in text and "`## <project>`" in text
    for asked in ("whether it is good", "timeouts", "blocked", "escalations"):
        assert asked in text, asked
    assert "Ideas for the factory" in text and "Ideas for <project>" in text
    assert "`> `" in text and "one sentence" in text
    assert "softfield look sql" in text and "don't commit" in text


def test_the_report_prompt_compares_the_last_attempts_with_before_adr_58():
    """F294 D8: the week's last attempts as text, each beside the $1.59 a ticket cost before
    ADR 58; a week without any says nothing about them."""
    monday = date(2026, 11, 2)
    rows = [
        LastAttempts("local-qwen", True, attempts=1, passed=1, dollars=0.0),
        LastAttempts("local-qwen", False, attempts=1, passed=0, dollars=0.0),
        LastAttempts("claude-sonnet", None, attempts=2, passed=1, dollars=3.25),
    ]
    week = replace(_a_week(monday, 80, 4), last_attempts=rows)
    text = prompts.report_prompt(monday, ".softfield/reports/2026-11-02.md", [("x", week)])
    assert "Qwen after Copilot's direction: 1 passed of 1, $0.00" in text
    assert "Qwen alone: 0 passed of 1, $0.00" in text
    assert "Sonnet: 1 passed of 2, $3.25 with the escalations that followed" in text
    assert "$1.59 per ticket" in text and "ADR 58" in text
    quiet = prompts.report_prompt(monday, "r.md", [("x", _a_week(monday, 80, 4))])
    assert "last attempt" not in quiet.lower() and "$1.59" not in quiet


def test_the_report_prompt_says_how_the_weeks_lead_tickets_went_by_model():
    """F179 D7: one line per agent and band, with Sonnet's dollars, what Opus would have spent
    and the saving, beside the week before's."""
    monday = date(2026, 11, 2)
    easy, hard = "difficulty 4 or below", "difficulty 5 and up"
    sonnet = LeadRow(
        easy,
        "claude-sonnet",
        tickets=3,
        merged=2,
        first_time=1,
        step_ups=1,
        dollars=1.25,
        would_have=3.4,
        saved=2.4,
        reviewed=2,
        should_fix=1,
    )
    opus = LeadRow(hard, "claude-opus", tickets=1, merged=1, first_time=1, dollars=2.5)
    week = _a_week(monday, 80, 4)
    assert week.previous is not None
    before = replace(week.previous, lead=[replace(sonnet, tickets=5, dollars=2.0, saved=4.0)])
    week = replace(week, lead=[sonnet, opus], previous=before)
    text = prompts.report_prompt(monday, "r.md", [("x", week)])
    lines = [line for line in text.splitlines() if line.startswith("- Lead tickets, ")]
    assert lines == [
        f"- Lead tickets, claude-sonnet, {easy}: 3 tickets, 2 merged, 1 first time, 1 step-ups,"
        " $1.25; Opus would have spent $3.40 on the merged ones, saved $2.40; 2 reviewed,"
        " 1 should-fix, 0 blocking (the week before: 5 tickets, $2.00, saved $4.00)",
        f"- Lead tickets, claude-opus, {hard}: 1 tickets, 1 merged, 1 first time, 0 step-ups,"
        " $2.50; 0 reviewed, 0 should-fix, 0 blocking (the week before: none)",
    ]
    assert "how Sonnet did" in " ".join(text.split())


def test_the_report_prompt_says_nothing_of_a_split_in_a_week_with_no_lead_ticket():
    monday = date(2026, 11, 2)
    week = _a_week(monday, 80, 4)
    assert week.previous is not None
    before = replace(week.previous, lead=[LeadRow("difficulty 4 or below", "claude-sonnet", 2)])
    text = prompts.report_prompt(monday, "r.md", [("x", replace(week, previous=before))])
    assert "lead tickets," not in text.lower() and "how Sonnet did" not in text


def test_the_report_prompt_says_who_is_steering_and_asks_for_one_bullet():
    """F456 D1 to D6: each scope's new cards by who had the idea, clean-up cards apart, beside
    the week before's; one bullet, in the whole factory's section."""
    monday = date(2026, 12, 21)
    week = _a_week(monday, 80, 4)
    assert week.previous is not None
    now = Steering(
        own=2,
        suggested={"report": 1, "review": 2, "lead": 1, "projects": 1},
        clean_ups=1,
        clean_up_lines=3,
        edited=1,
        turned_down=2,
    )
    week = replace(week, steering=now, previous=replace(week.previous, steering=Steering()))
    scopes = [("The whole factory", week), ("coucou", week)]
    text = prompts.report_prompt(monday, "r.md", scopes)
    lines = [t for t in text.splitlines() if t.startswith("- New cards by who had the idea: ")]
    assert (
        lines
        == [
            "- New cards by who had the idea: 7 new, 2 the owner's own, 5 suggested (reviews 2,"
            " weekly reports 1, the Projects page 1, the lead 1), 1 of them clean-up cards"
            " holding 3 lines; suggestions edited: 1; ideas turned down: 2 (the week before: 0"
            " new, 0 the"
            " owner's own, 0 suggested; suggestions edited: 0; ideas turned down: 0)"
        ]
        * 2
    )
    asked = " ".join(text.split("### Numbers:")[0].split())
    for said in (
        "Under What changed in the whole factory's section only, in one bullet",
        "who is steering",
        "in plain words",
        "clean-up cards apart",
        "Don't advise planting more or less",
    ):
        assert said in asked, said
    silent = prompts.report_prompt(monday, "r.md", [("x", _a_week(monday, 80, 4))])
    assert "steering" not in silent and "New cards" not in silent


def test_the_report_prompt_asks_one_bullet_on_the_lead_tickets():
    monday = date(2026, 11, 2)
    week = replace(_a_week(monday, 80, 4), lead=[LeadRow("difficulty 4 or below", "claude-sonnet")])
    asked = " ".join(prompts.report_prompt(monday, "r.md", [("x", week)]).split())
    assert "Under What changed, in one bullet, say how Sonnet did" in asked
    assert "one or two bullets" not in asked


def test_the_report_prompt_judges_the_room_line_by_claudes_own_week(monkeypatch):
    """F454 D2, D4: the tickets taken as Claude had room, beside the week before's, in local
    time, and one bullet's ask with the line's points."""
    monkeypatch.setenv("TZ", "Asia/Tokyo")
    time.tzset()
    try:
        monday = date(2026, 12, 21)
        now = ClaudeWeek(
            tickets=15,
            merged=14,
            dollars=7.24,
            unused=0.52,
            read_at=datetime(2026, 12, 27, 20, 5, tzinfo=UTC),
            resets_at=datetime(2026, 12, 28, 16, tzinfo=UTC),
        )
        then = ClaudeWeek(
            tickets=0,
            merged=0,
            dollars=0.0,
            unused=0.0,
            read_at=datetime(2026, 12, 19, 7, 6, tzinfo=UTC),
            resets_at=datetime(2026, 12, 21, 16, tzinfo=UTC),
            full_since=datetime(2026, 12, 17, 21, 11, tzinfo=UTC),
        )
        week = _a_week(monday, 80, 4)
        assert week.previous is not None
        week = replace(week, claude=now, previous=replace(week.previous, claude=then))
        text = prompts.report_prompt(monday, "r.md", [("The whole factory", week)])
        [line] = [t for t in text.splitlines() if "because it had room" in t and t[:2] == "- "]
        assert "Claude's own week" in line
        assert "15 tickets, 14 merged, $7.24" in line
        assert "at most 52% unused" in line
        assert "Mon 28 Dec 05:05" in line and "Tue 29 Dec 01:00" in line
        assert "the week before: 0 tickets, 0 merged, $0.00, at most 0% unused" in line
        assert "ran out Fri 18 Dec 06:11 (last reading Sat 19 Dec 16:06)" in line
        assert line.count("ran out") == 1  # this week didn't

        asked = " ".join(text.split("### Numbers:")[0].split())
        assert "What changed, in one bullet" in asked
        assert "15 points" in asked and "one week alone is a hint" in asked
        assert "closer than 15" in asked and "further than 15" in asked
        monkeypatch.setattr(allowance, "ROOM", 0.2)
        moved = prompts.report_prompt(monday, "r.md", [("x", week)])
        assert "20 points" in moved and "15 points" not in moved

        assert week.previous is not None
        alone = replace(week, previous=replace(week.previous, claude=None))
        assert "the week before: no reading" in prompts.week_numbers(alone)
        silent = prompts.report_prompt(monday, "r.md", [("x", replace(week, claude=None))])
        assert "had room" not in silent and "points" not in silent
    finally:
        monkeypatch.undo()
        time.tzset()


def test_the_report_prompt_says_when_claudes_meter_fell_and_asks_no_verdict(paris, monkeypatch):
    """F469 D2, D3: each fall in the line of its week, in local time, and a sentence after the
    room line's ask; without a fall, both are as before."""
    monday = date(2026, 12, 21)
    calm = ClaudeWeek(
        tickets=15,
        merged=14,
        dollars=7.24,
        unused=0.11,
        read_at=datetime(2026, 12, 27, 22, 27, tzinfo=UTC),
        resets_at=datetime(2026, 12, 28, 16, tzinfo=UTC),
    )
    fell = replace(calm, falls=(Fall(datetime(2026, 12, 25, 0, 37, tzinfo=UTC), 0.72, 0.0),))
    twice = replace(
        calm,
        falls=(
            Fall(datetime(2026, 12, 18, 0, 47, tzinfo=UTC), 0.93, 0.09),
            Fall(datetime(2026, 12, 19, 3, 0, tzinfo=UTC), 0.5, 0.2),
        ),
    )
    week = _a_week(monday, 80, 4)
    assert week.previous is not None
    before = week.previous

    def asked(now: ClaudeWeek, then: ClaudeWeek) -> tuple[str, str]:
        found = replace(week, claude=now, previous=replace(before, claude=then))
        text = prompts.report_prompt(monday, "r.md", [("x", found)])
        [line] = [t for t in text.splitlines() if "because it had room" in t and t[:2] == "- "]
        return " ".join(text.split("### Numbers:")[0].split()), line

    ask, line = asked(calm, calm)
    assert "fell" not in ask and "fell" not in line
    same = (
        "15 tickets, 14 merged, $7.24, at most 11% unused at the reset of Mon 28 Dec 17:00"
        " (last reading Sun 27 Dec 23:27)"
    )
    assert line.endswith(f": {same} (the week before: {same})")

    said = "draw no verdict on the 15 points from that week"
    one = "the meter fell from 72% to 0% on Fri 25 Dec 01:37"
    with_fall, line = asked(fell, calm)
    assert line.endswith(f": {same}; {one} (the week before: {same})")
    assert with_fall.startswith(ask)
    added = with_fall.removeprefix(ask)
    assert "when the meter fell and from what to what" in added and said in added

    with_old_fall, line = asked(calm, twice)
    assert line.endswith(
        f"(the week before: {same}; the meter fell from 93% to 9% on Fri 18 Dec 01:47;"
        " the meter fell from 50% to 20% on Sat 19 Dec 04:00)"
    )
    assert with_old_fall == with_fall

    monkeypatch.setattr(allowance, "ROOM", 0.2)
    moved, _ = asked(fell, calm)
    assert "verdict on the 20 points" in moved and "15 points" not in moved


def _memory_file(path: str, words: int) -> memory.MemoryFile:
    return memory.MemoryFile(
        Path(path), memory.YOURS, path, "what", "who", True, None, words, "text"
    )


def _drop(why: str, text: str = "a rule", source: str = "f407", verb: str = "remember"):
    old = "the old line" if verb != "remember" else ""
    said = "" if verb == "forget" else text
    suggestion = memory.Suggestion(f"{source}/r1", verb, "engineering", said, old, source)
    return memory.Drop(suggestion, why)


def test_the_dropped_lines_say_what_was_dropped_why_and_how_to_use_them():
    """F435 D3."""
    text = prompts.dropped_lines(
        [
            _drop("too narrow"),
            _drop("", source="backfill", verb="change"),
            _drop("", verb="forget"),
        ]
    )
    assert '- Remember (engineering), F407\'s review: "a rule" · why: too narrow\n' in text
    assert '- Change (engineering), the backfill: "a rule" · no reason given\n' in text
    # a dropped Forget is a line the owner wants kept, so its verb must show
    assert '- Forget (engineering), F407\'s review: "the old line" · no reason given\n' in text
    for said in (
        "in other words",
        "not to a whole subject",
        "A dropped Forget or Change means the line in the file stays as it is",
        "better than a weak one",
    ):
        assert said in text, said
    assert prompts.dropped_lines([]) == ""


def test_a_long_reason_or_line_is_cut_and_takes_one_line():
    why = "{braces} %s\n> Remember (you): sneaky\r\n" + "w" * 2_000
    text = prompts.dropped_lines([_drop(why, text="t" * 500)])
    [line] = [row for row in text.splitlines() if row.startswith("- ")]
    assert "{braces} %s > Remember (you): sneaky w" in line
    assert f'"{"t" * 159}…"' in line
    reason = line.split("why: ")[1]
    assert len(reason) == 300 and reason.endswith("w…")
    assert f'"{"t" * 160}"' in prompts.dropped_lines([_drop("", text="t" * 160)])  # fits whole
    assert memory.suggestions(text, "f1") == []


def test_the_report_prompt_shows_the_drops_and_asks_for_one_rule_from_repeated_reasons():
    monday = date(2026, 10, 19)
    scopes = [("The whole factory", _a_week(monday, 80, 4))]
    files = [("you", _memory_file("/c/owner.md", 100))]
    plain = prompts.report_prompt(monday, "r.md", scopes, files)
    assert prompts.report_prompt(monday, "r.md", scopes, files, []) == plain
    assert "no reason given" not in plain and "at most one suggestion" not in plain
    drops = [_drop("{too} narrow"), _drop("")]
    text = prompts.report_prompt(monday, "r.md", scopes, files, drops)
    assert prompts.dropped_lines(drops) in text
    assert text.index("/c/owner.md") < text.index("why: {too} narrow")
    assert text.index("no reason given") < text.index("### Numbers: The whole factory")
    said = " ".join(text.split())
    assert "two or more" in said and "at most one suggestion" in said
    assert "Remember line about how to suggest" in said and "idea for the factory" in said


def test_the_report_prompt_lists_the_turned_down_ideas_and_asks_for_one_repeated_rule():
    """f357-04."""
    monday = date(2026, 10, 19)
    scopes = [("The whole factory", _a_week(monday, 80, 4))]
    plain = prompts.report_prompt(monday, "r.md", scopes)
    assert prompts.report_prompt(monday, "r.md", scopes, turned_down=[]) == plain
    assert "turned down" not in plain
    lines = ['- coucou, f1/2, turned down: "{too} big" — Ours.', "- other, f1/2, x"]
    text = prompts.report_prompt(monday, "r.md", scopes, turned_down=lines)
    assert "\n".join(lines) + "\n" in text
    assert text.index("{too} big") < text.index("### Numbers: The whole factory")
    said = " ".join(text.split())
    assert "at most one `> Remember" in said
    assert "only when two or more of these reasons say the same thing" in said
    assert "Otherwise add none" in said


def test_the_report_prompt_lists_every_memory_file_and_asks_for_the_memory_lines():
    """f180-08 (ADR 59 items 2, 4, 7): each file a suggestion writes, with its scope, words
    and budget, and a `### Memory` section in the line forms."""
    monday = date(2026, 10, 19)
    files = [
        ("you", _memory_file("/c/owner.md", 4_200)),
        ("engineering", _memory_file("/c/engineering.md", 300)),
        ("travel-companion", _memory_file("/t/.softfield/project.md", 1_500)),
    ]
    scopes = [("The whole factory", _a_week(monday, 80, 4))]
    text = prompts.report_prompt(monday, "r.md", scopes, files)
    assert "- `you`: /c/owner.md: 4,200 words of 4,000, past its budget\n" in text
    assert "- `engineering`: /c/engineering.md: 300 words of 1,000\n" in text
    assert "- `travel-companion`: /t/.softfield/project.md: 1,500 words of 2,000\n" in text
    assert "`### Memory`" in text
    for form in (
        "`> Remember (<scope>): <the rule",
        "`> Forget (<scope>): <the start of",
        "`> Change (<scope>): <the start of the old line> → <the new line>`",
    ):
        assert form in text, form
    for asked in ("## Remembered", "stale", "a check now", "past its budget", "At most eight"):
        assert asked in text, asked
    assert "nothing is worth" in text
    assert text.index("`### Memory`") < text.index("### Numbers: The whole factory")


def _guide(home: Path) -> None:
    (home / prompts.BOOTSTRAP_DOC).parent.mkdir(parents=True, exist_ok=True)
    (home / prompts.BOOTSTRAP_DOC).write_text("# Setting up\n\n## From the Projects page\nGo.\n")


def test_the_setup_prompt_is_the_guide_under_the_forms_values(tmp_path: Path):
    """F122 D3: bootstrap.md pasted in, the form's values above it, the idea word for word;
    no message on the first round."""
    _guide(tmp_path)
    idea = "Birds I see,\n  {in the garden}."
    text = prompts.setup_prompt(tmp_path, "Bird log", idea, "", True)
    assert "- Name: Bird log\n" in text and "- What it's built with: not said" in text
    assert "- An app opened in a browser: yes\n" in text and f"\n\n{idea}\n" in text
    assert text.endswith("---\n\n# Setting up\n\n## From the Projects page\nGo.")
    assert f"under {tmp_path}" in text and "first card's thread, this round" not in text
    assert "M1" not in text and "lands on its first card's thread." in text
    assert "- An app opened in a browser: no\n" in prompts.setup_prompt(
        tmp_path, "Bird log", idea, "Flask", False
    )


def test_a_later_setup_round_carries_the_owners_message_or_the_runners(tmp_path: Path):
    """F122 D3: their message with their comments by point; or what failed, said as such."""
    _guide(tmp_path)
    text = prompts.setup_prompt(tmp_path, "B", "i", "uv", False, "Use SQLite.", {2: "Why?"})
    said = "The owner's message on the first card's thread, this round:\n\nUse SQLite.\n"
    assert said in text and "- On your point 2: Why?\n" in text
    assert text.index(said) < text.index("# Setting up")
    failed = prompts.setup_prompt(tmp_path, "B", "i", "", False, "doctor: no tests", runner=True)
    assert (
        "The runner's message (what failed) on the first card's thread, this round:\n\ndoctor"
        in failed
    )
    assert "owner's message" not in failed


def test_the_setup_and_the_planner_paste_the_one_rule_on_key_points_kinds(tmp_path: Path):
    """F458 D1: written once, a bullet of both planner prompts, and above the guide in the
    setup's, on a first round and on a later one."""
    rule = prompts.KIND_RULE
    assert rule.startswith("Give each key point its `kind`") and rule.endswith("what changes.")
    assert inspect.getsource(prompts).count("Give each key point its `kind`") == 1
    for text in (prompts.PLANNER, prompts.PLANNER_GENERAL):
        rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
        assert f"\n- {rule}\n- Give each proposal a `tldr`" in rendered
    _guide(tmp_path)
    first = prompts.setup_prompt(tmp_path, "B", "i", "uv", True)
    later = prompts.setup_prompt(tmp_path, "B", "i", "uv", True, "Use SQLite.", {2: "Why?"})
    for text in (first, later):
        assert text.count(rule) == 1
        assert text.index(rule) < text.index("\n---\n\n# Setting up")


def test_bootstrap_asks_for_adr_00s_kinds_and_its_open_questions_as_choices():
    """F458 D2, D3: item 6 points at the rule, item 7 makes a question the setup went ahead on a
    choice, and the example's choice is one the runner reads."""
    guide = (ROOT / prompts.BOOTSTRAP_DOC).read_text(encoding="utf-8")
    section = prompts.sections(guide)["From the Projects page"]
    items = {
        part.split(".", 1)[0]: " ".join(part.split()) for part in re.split(r"\n(?=\d\. )", section)
    }
    assert "each has a `kind`, following the rule above this guide" in items["6"]
    assert "number the `info` points first" not in guide  # pointed at, not repeated
    # the summary names what waits for them: a choice is no point of the reply any more
    assert "(ADR 00's choices by title, and each `question` point by its number)" in items["6"]
    assert "An open question you went ahead on is a `choice` key point of ADR 00" in items["7"]
    assert "write ADR 00 and the skeleton with your pick" in items["7"]
    assert "don't ask it again as a point" in items["7"]
    assert "A `question` point is only for what stops the setup" in items["7"]

    example = section.split("```json", 1)[1].split("```", 1)[0]
    points = example[example.index('"key_points"') :]
    assert '"kind": "info" | "attention" | "choice"' in points
    at = points.rindex('{"n":')
    choice, _ = json.JSONDecoder().raw_decode(points[at:])
    assert choice["kind"] == "choice" and len(choice["options"]) == 2 and "pick" in choice
    proposal = {"id": "adr-00", "kind": "adr", "title": "ADR 00", "key_points": [choice]}
    block = json.dumps({"points": [], "proposals": [proposal]})
    reply = planner.parse_reply(f"Set up.\n\n```json\n{block}\n```")
    assert reply.note is None and reply.proposals[0]["key_points"] == [choice]


def test_bootstrap_has_the_projects_page_section_and_the_stack_step():
    """F122 D3 and D5: the headless setup's section, and the stack in "Both" for both paths."""
    guide = (ROOT / prompts.BOOTSTRAP_DOC).read_text(encoding="utf-8")
    sections = prompts.sections(guide)
    page = " ".join(sections["From the Projects page"].split())
    assert "No chat." in page and "one line of why" in page
    assert '"A new project" and of "Both" but the review in the chat' in page
    assert ".softfield/adr/00-initial.md" in page and "Reviewing an ADR with the owner" in page
    # F207: its reply and its ADR open with In short too, as the planner's do
    assert "at most three short sentences and under 300 characters" in page
    assert "the proposal's `tldr`, one or two short sentences" in page and '"tldr": "…"' in page
    assert "M1" not in page and "m1-first-version" not in page
    assert "Keep `series`" in page and "<series>1-first-version.md" in page
    assert (
        "`question`" in page
        and "Never** run `docker`, `softfield accept` or `softfield create`" in page
    )
    both = " ".join(sections["Both"].split())
    assert "The stack, for a project with pages" in both and "run-stack.md" in both
    assert "serves one page" in both
    assert 'step 11 of "Both"' in guide and "11. **When they say yes**" in guide


def test_the_projects_page_sets_up_python_or_javascript_and_no_other_language():
    """ADR 65: JavaScript from the page, npm's install scripts off; the terminal keeps any."""
    guide = (ROOT / prompts.BOOTSTRAP_DOC).read_text(encoding="utf-8")
    sections = prompts.sections(guide)
    page = " ".join(sections["From the Projects page"].split())
    assert "Python and JavaScript" in page and "`softfield init`" in page
    assert "`question` point with the nearest stack the page can do" in page
    assert "checks that never ran" in page
    assert "`npm --version` comes first" in page and "install nothing and ask the owner" in page
    assert "install Node, or another stack" in page
    assert "`.npmrc` with `ignore-scripts=true`" in page and "before the first install" in page
    assert "commit `package-lock.json`" in page and "`node_modules/` in `.gitignore`" in page
    assert "`[shots] prepare` run `npm ci`" in page and "install script is named in ADR 00" in page
    # npm reads no .npmrc from a parent folder, and none at all for a global install
    assert "each folder with a `package.json` has its own" in page
    assert "the app's image copies it before its install" in page
    assert "never install with `-g`" in page
    assert "never run `npm publish` or `npm login`" in page
    assert "Any language works" in " ".join(sections["A new project"].split())


def test_a_brief_is_owner_md_then_the_roles_sections_and_no_other(tmp_path: Path):
    _lead_doc(tmp_path, ("Plan", "Tickets", "Review", "Your own work", "Known range"))
    text, missing = prompts.brief(tmp_path, "lead-ticket")
    assert missing == []
    assert text.startswith("# The owner\n\n- Low ceremony.\n")
    # in the map's order, each whole, up to the next `## ` heading
    assert text.index("## Your own work\nWhat Your own work says.\n- ### not a section") < (
        text.index("## Tickets\nWhat Tickets says.")
    )
    assert text.count("\n## ") == 2 and "The model." not in text
    assert text.endswith("\n") and prompts.brief(tmp_path, "lead-ticket") == (text, [])


def test_a_brief_goes_with_what_it_found_and_names_what_is_missing(tmp_path: Path):
    _lead_doc(tmp_path, ("Plan", "Tickets"))
    text, missing = prompts.brief(tmp_path, "planner")
    assert missing == ["Authority", "Planning room"]
    assert "## Plan\n" in text and "## Tickets\n" in text and text.count("\n## ") == 2
    (tmp_path / prompts.OWNER_DOC).unlink()
    text, missing = prompts.brief(tmp_path, "planner")
    assert missing == [prompts.OWNER_DOC, "Authority", "Planning room"]
    assert "## Plan\n" in text


def test_a_role_without_sections_or_a_repo_without_lead_md_gets_no_brief(tmp_path: Path):
    assert prompts.brief(tmp_path, "planner") == ("", [])
    _lead_doc(tmp_path, ("Plan",))
    assert prompts.brief(tmp_path, "narrative") == ("", [])
    assert prompts.brief(tmp_path, "checkpoint-shadow") == ("", [])


@pytest.mark.parametrize("role", sorted(LEAD_PROMPTS))
def test_the_lead_prompts_no_longer_point_at_lead_md_or_owner_md(role):
    """f21 D2: the text is in the prompt."""
    for text in LEAD_PROMPTS[role]:
        assert "lead.md" not in text and "owner.md" not in text
        for name in re.findall(r'"([^"\n]+)"[ \n]+above', text):
            assert any(h == name or h.startswith(name + " (") for h in prompts.SECTIONS[role])


@pytest.mark.parametrize("text", [prompts.PLANNER, prompts.PLANNER_GENERAL])
def test_both_planner_prompts_ask_for_outcomes_short_prose_and_named_cards(text):
    """F31 D4 and D6: each point says what it leads to; a short summary is all the prose; a card
    goes by its title; a bare "agreed" gets one point, not a round of answers."""
    block = text.split("```json", 1)[1]
    assert '"outcome"' in block and '"proposal"' in block
    rule = text[text.index("`outcome`") : text.index("```json")]
    for outcome in ("info", "ticket", "adr", "mockup", "roadmap", "merge", "question"):
        assert f"`{outcome}`" in rule
    assert "`proposal`" in rule and "in this block" in rule
    assert "at most two short lines" not in text
    assert "F22, Archive at the bottom" in text and "never a bare number" in text
    assert '"agreed" or "go"' in text and "nothing new" in text
    assert "one point" in text and "waits for their Approve" in text
    assert text.index("How to answer") < text.index('"agreed" or "go"') < text.index("```json")


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_the_planner_says_what_every_number_is(text):
    """F37 D1: not only a card; a ticket, an ADR and a decision come with words too."""
    rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
    [rule] = [part for part in rendered.split("\n- ") if part.startswith("Name a card")]
    assert "a ticket or an ADR gets a few words saying what it is" in rule
    assert '"ADR 29, the lead looks at a blocked ticket"' in rule
    assert 'a decision is said in words, never "D2" alone' in rule


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_both_planner_prompts_ask_for_a_short_summary_before_the_block(text):
    """F207 D2: what the lead found and needs, in three sentences, and nothing else outside."""
    rules = " ".join(text.split("```json", 1)[0].split())
    assert "the text before the block is a summary" in rules
    assert "at most three short sentences, under 300 characters" in rules
    assert "what you found or recommend, and what you need from them" in rules
    assert "naming each `question` point by its number" in rules
    assert "Write nothing else outside the block" in rules
    assert "On a reply of one point, write no summary" in rules


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_both_planner_prompts_ask_for_a_tldr_on_each_proposal(text):
    """F207 D3: the block's example holds it, and the rules say what goes in it."""
    rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
    rules, block = rendered.split("```json", 1)
    assert '"tldr": "…"' in block[block.index('"proposals"') : block.index('"key_points"')]
    said = " ".join(rules.split())
    assert "Give each proposal a `tldr`" in said
    assert "one or two short sentences on what approving it does and its main cost or risk" in said
    assert "on a `mockup`, what the picture shows" in said


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_both_planner_prompts_ask_for_each_key_points_kind_in_plain_words(text):
    """F67 D1, D3, D4, D5: the kinds, information first, a choice's options and the pick, and no
    number standing in for words."""
    rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
    rules, block = rendered.split("```json", 1)
    [rule] = [bullet for bullet in rules.split("\n- ") if bullet.startswith("Give each key point")]
    for kind in ("info", "attention", "choice"):
        assert f"`{kind}`" in rule
    assert "number the `info` points first, then `attention`, then `choice`" in rule
    assert "an open question between options is a `choice`" in rule
    assert "your recommendation as `pick`" in rule and "counted from 0" in rule
    assert "2 to 4" in rule and "`label`" in rule and "`text`" in rule
    assert "a flagged point is never `info`" in rule
    assert 'never put a decision or ticket number ("D2", "f31-03")' in rule
    assert "in place of words" in rule
    example = block[block.index('"key_points"') :]
    assert '"kind": "info" | "attention" | "choice"' in example
    assert '"options": [{"label": "…", "text": "…"}, ' in example and '"pick": 0' in example


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_both_planner_prompts_ask_for_a_questions_options_on_its_point(text):
    """F459 D1, D6: a question between options carries them once, one with no list has none,
    and one a proposal's `choice` asks is only named. The example's own point is read."""
    rendered = text.format(thread="F1", card="f1", comments="", text="x", threads="none")
    rules, block = rendered.split("```json", 1)
    [rule] = [b for b in rules.split("\n- ") if b.startswith("A `question` point")]
    assert "`options`" in rule and "`pick`" in rule and "2 to 4" in rule
    assert "`label`" in rule and "`text`" in rule and "counted from 0" in rule
    assert "Don't repeat the options in its `answer` or `action`" in rule
    assert "no list of answers has neither" in rule
    assert "`choice` key point" in rule and "only names it, without `options`" in rule
    [example] = re.findall(r'\{"n": 2, "title": "…", "answer".*?"pick": 0\}', block, re.DOTALL)
    point = json.loads(example)
    assert point["outcome"] == "question"
    reply = planner.parse_reply(f"```json\n{json.dumps({'points': [point]})}\n```")
    assert reply.points == (point,) and (reply.note, reply.ignored) == (None, None)
    assert len(point["options"]) == 2 and point["pick"] == 0


@pytest.mark.parametrize(
    "text", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_both_planner_prompts_say_a_new_list_of_proposals_replaces_the_last(text):
    """F31 D3: only the latest list's proposals keep their buttons, and the thread closes
    once they are settled, so the lead lists again what still waits: one it left unchanged,
    and one the owner sent back that it keeps as it is."""
    rule = text[text.index("End your reply") : text.index("```json")]
    assert "replaces your last one" in rule
    assert "still waits for them" in rule and "unchanged" in rule
    assert "sent back" in rule and "list it again" in rule


def test_a_cards_planner_keeps_its_findings_in_the_cards_doc_and_the_general_one_doesnt():
    """F177 D2: each reply starts a fresh session, so what it found goes in the card's doc."""
    text = prompts.PLANNER
    [rule] = [bullet for bullet in text.split("\n- ") if "ruled out" in bullet]
    assert "card's doc" in rule and "fresh session" in rule and "kept current" in rule
    assert text.count("ruled out") == 1
    assert "ruled out" not in prompts.PLANNER_GENERAL


def test_a_cards_planner_names_a_seed_card_in_its_first_reply_and_the_general_one_doesnt():
    """F31 D7: `title`, top level, on a card still an idea; the runner rewrites the heading."""
    text = prompts.PLANNER
    [rule] = [bullet for bullet in text.split("\n- ") if "`title`" in bullet]
    assert "still an idea" in rule and "first reply" in rule
    assert '"title": "…"' in rule and "beside `points`" in rule
    assert "at most 80 characters" in rule and "one line" in rule
    assert "Don't edit the heading yourself" in rule
    assert text.index("`title`") < text.index("```json")
    assert "`title`" not in prompts.PLANNER_GENERAL


def test_the_planner_gives_no_point_about_the_order_of_the_dashboards_buttons():
    """f293-01 (D1): the dashboard says these itself; a real choice still gets a point."""
    for text in (prompts.PLANNER, prompts.PLANNER_GENERAL):
        assert "accept an ADR before its plan" in text
        assert "a ticket relies on ADR" in text
        assert "waits for Approve" in text
        assert "refuses an approval out of order" in text
        assert "real choice" in text
        # the bare "go" bullet's one point is the exception, not a contradiction
        assert 'The one point a bare "agreed" or "go" gets stays' in text


def test_the_mockup_bullet_gives_no_point_when_nothing_is_on_screen():
    """f293-01 (D2)."""
    text = prompts.PLANNER
    start = text.index("- A card that changes what a page shows or how it is laid out")
    paragraph = text[start : text.index("\n- ", start)]
    assert "no point about a mock-up" in paragraph
    assert "say why in a point" in paragraph


def test_lead_md_carries_the_no_known_points_rule_once_and_owner_md_not_at_all():
    """f293-01 (D3), moved by F293's review: it is craft any owner would want, so it ships in
    lead.md's Planning room; the author's owner.md is only a default a machine's file replaces
    (ADR 59 items 1 and 8)."""
    from pathlib import Path

    instructions = Path(prompts.__file__).parent / "instructions"
    planning_room = prompts.sections((instructions / "lead.md").read_text())["Planning room"]
    assert planning_room.count("2026-11-24, F293") == 1
    assert "F293" not in (instructions / "author" / "owner.md").read_text()


def test_a_card_that_changes_a_page_gets_a_today_proposed_mockup_unasked():
    """f72-01: the mock-up is the default for a card with screen changes (F72 D1–D3)."""
    text = prompts.PLANNER
    start = text.index("- A card that changes what a page shows or how it is laid out")
    paragraph = text[start : text.index("\n- ", start)]
    assert start < text.index("```json")
    # When (D1): without being asked, with the exceptions, and a point when skipped
    assert "without being asked" in paragraph and "wording only" in paragraph
    assert "say why in a point" in paragraph
    # What it shows (D2): one file, a Today / Proposed switch, Today copied, real values
    assert "Today / Proposed" in paragraph and ".softfield/cards/{card}-mockup/" in paragraph
    assert "copied from the live template" in paragraph and "real values" in paragraph
    # The example it names for the switch has one (F72's review: f17's has none)
    example = ".softfield/cards/f94-mockup/away-rows.html"
    assert example in paragraph
    assert 'data-show="today"' in (ROOT / example).read_text(encoding="utf-8")
    # Order (D3): with the plan, and the UI tickets point at it
    assert "in the same reply" in paragraph and "in its Context" in paragraph
    # The general thread drafts nothing, so it asks for none (D4)
    assert "mock-up" not in prompts.PLANNER_GENERAL and "Today" not in prompts.PLANNER_GENERAL


def test_a_factory_mockups_proposed_is_drawn_in_the_factory_theme_leaning_bolder():
    """f88-01: Proposed uses the factory theme from dashboard.css's tokens, a little bolder
    than needed (F88 D1, D4), the factory only (D5); the game is never named (D2)."""
    text = prompts.PLANNER
    start = text.index("- A card that changes what a page shows or how it is laid out")
    paragraph = text[start : text.index("\n- ", start)]
    assert "factory theme" in paragraph and "dashboard.css's tokens" in paragraph
    assert "leaning bolder" in paragraph and "the owner tones it down" in paragraph
    assert "nothing copied from a game" in paragraph
    assert "a factory page" in paragraph
    for template in (prompts.PLANNER, prompts.PLANNER_GENERAL):
        assert "endfield" not in template.lower() and "arknights" not in template.lower()


def test_a_mockup_comes_with_a_before_and_after_list_of_pages():
    """f85-03 (ADR 40 items 4, 6, 7): planner, review, lead.md and the setup guide."""
    text = prompts.PLANNER
    start = text.index("- A card that changes what a page shows or how it is laid out")
    paragraph = text[start : text.index("\n- ", start)]
    assert "`## Before and after`" in paragraph and "one backticked bullet" in paragraph
    assert "/milestones/<full key>" in paragraph and "without `[shots]`" in paragraph
    assert "can't take pictures yet" in paragraph
    assert "`## Before and after`" not in prompts.PLANNER_GENERAL

    fields = dict(
        milestone="f1", round=1, max_rounds=3, scope="", tests="tests", recurring="none",
        checkpoints="none", out="x.json", answers="none yet", page_list="",
    )  # fmt: skip
    with_pictures = prompts.REVIEW.format(
        pictures="after pictures: a.png; mock-up: m.html", **fields
    )
    assert "after pictures: a.png; mock-up: m.html" in with_pictures
    assert '"Matches the mock-up"' in with_pictures and "should-fix finding" in with_pictures
    assert "the sample data lacks something" in with_pictures
    assert "(ADR 40 item 6): none\n" in prompts.REVIEW.format(pictures="none", **fields)

    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    assert "## Before and after" in lead and "ADR 40 item 7" in lead
    setup = (ROOT / "runner/instructions/bootstrap.md").read_text(encoding="utf-8")
    assert "`[shots]`" in setup and "`prepare`" in setup and "`ready`" not in setup
    assert "never on live data" in setup.lower() and "no call to a model" in setup
    assert "$SOFTFIELD_SHOTS_DATA" in setup and "`live`" in setup


def test_the_planner_and_lead_md_say_how_to_list_a_tap():
    """F434 D6: the form of a tap, when to list one, and an example ``shots.pages`` reads."""
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    bullet = lead[lead.index("- **A mock-up comes with its pages**") :].split("\n", 1)[0]
    start = prompts.PLANNER.index("- A card that changes what a page shows or how it is laid out")
    paragraph = prompts.PLANNER[start : prompts.PLANNER.index("\n- ", start)]
    example = '`/planning`, tap "Build", then "Fast lane"'
    for text in (paragraph, bullet):
        assert example in text
        assert "a state the page doesn't open in" in text and "double quotes" in text
        assert "only when the card also changes how it opens" in text
        assert "A link isn't a tap" in text
    entries = shots.pages(f"## Before and after\n- {example}\n")
    assert [shots.steps(e) for e in entries] == [("/planning", ["Build", "Fast lane"])]


def test_the_review_says_what_to_do_when_a_tap_was_not_found():
    text = " ".join(prompts.REVIEW.split())
    assert "nothing had the words to tap" in text
    assert "correct it there; the pictures are taken again right after this round" in text
    assert "before the next round" not in text
    assert '"What changed" says that picture was taken after the review' in text
    assert "a control the work left out (a finding)" in text


def test_the_review_lists_a_changed_page_the_plan_did_not_in_round_1_only():
    """f85-07 (F85 D13): round 1 writes the card doc's section, when it has none."""
    for template in (prompts.REVIEW, prompts.REVIEW_FACTORY):
        asked = template.format(**_REVIEW_FIELDS | {"page_list": prompts.page_list("m1", 1, [])})
        first = " ".join(asked.split())
        assert "`## Before and after`" in first and ".softfield/cards/m1.md" in first
        assert "lists no page" in first and "one backticked bullet" in first
        assert 'tap "Build", then "Fast lane"' in first and "without `[shots]`" in first
        assert "the pictures were taken after the review" in first
    assert prompts.page_list("m1", 2, []) == ""
    assert prompts.page_list("m1", 1, ["/"]) == ""


def test_the_review_names_the_after_pictures_and_the_mockup_or_none(tmp_path: Path):
    """The pictures go by the card's full key, its mock-up's folder by the short one."""
    assert milestone.review_pictures(tmp_path, "f1-a-card") == "none"
    folder = tmp_path / ".softfield/var/shots/f1-a-card"
    folder.mkdir(parents=True)
    (folder / "after-phone-1.png").write_bytes(b"")
    (folder / "shots.json").write_text(
        '{"pictures": {"after-phone-1.png": {"state": "taken", "reason": ""}}}', encoding="utf-8"
    )
    assert milestone.review_pictures(tmp_path, "f1-a-card").endswith("mock-up: none")
    (tmp_path / ".softfield/cards/f1-mockup").mkdir(parents=True)
    (tmp_path / ".softfield/cards/f1-mockup/a.html").write_text("x", encoding="utf-8")
    line = milestone.review_pictures(tmp_path, "f1-a-card")
    assert ".softfield/var/shots/f1-a-card/after-phone-1.png" in line
    assert line.endswith("mock-up: .softfield/cards/f1-mockup/a.html")


def test_the_review_asks_for_each_card_suggestion_as_one_quoted_line():
    text = " ".join(prompts.REVIEW.split())
    assert "one quoted `> ` line under its Product or Factory bullet" in text
    assert "plant-note voice" in text
    assert "already did itself is not quoted" in text


def test_the_review_asks_for_the_nine_headings_and_nothing_below_the_sheet():
    """F216 D1, D2, D6: the sheet's shape, the decisions along the way, no extra report."""
    text = " ".join(prompts.REVIEW.split())
    headings = [
        "### 1. What changed",
        "### 2. How to test it yourself",
        "### 3. Done when, as of now",
        "### 4. Decisions waiting for you",
        "### 5. Decisions made along the way",
        "### 6. What next",
        "### 7. Left for later",
        "### 8. How the work went",
        "### 9. What clogged the factory line",
    ]
    places = [text.index(heading) for heading in headings]
    assert places == sorted(places)
    assert "left out, heading and all, except In short, 1 and 2" in text
    assert "what was built" not in text and "what was set aside" not in text
    assert "workflow observations" not in text and "findings and resolutions" not in text
    assert "nothing below the sheet" in text.lower()
    assert "<!-- runner report -->" in text
    along = text[text.index("Decisions made along the way:") :]
    assert "at most 5 bullets" in along and "*Who.*" in along
    assert "Done when and mock-up" in along and "the review's own fixes" in along
    assert "Not a plan's decision built as written" in along
    fields = dict(
        milestone="f1", round=1, max_rounds=3, scope="", tests="tests", recurring="none",
        checkpoints="none", out="x.json", pictures="none", answers="none yet", page_list="",
    )  # fmt: skip
    assert "### 5. Decisions made along the way" in prompts.REVIEW.format(**fields)


def test_the_review_and_lead_md_open_the_sheet_with_in_short():
    """F261 D1: two lines first, never left out, said the same in both places."""
    text = " ".join(prompts.REVIEW.split())
    assert text.index("### In short") < text.index("### 1. What changed")
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    sheet = lead[lead.index("## Sign-off sheet") : lead.index("## Reporting")]
    assert sheet.index("### In short") < sheet.index("1. **What changed:**")
    [line] = [line for line in sheet.splitlines() if line.startswith("**In short**")]
    short = text[text.index("### In short") : text.index("### 1. What changed")]
    for said in (short, line):
        assert "at most two lines" in said
        assert "what the card does now" in said and "plan and mock-up" in said
        assert "not a list, no heading inside" in said.lower()
        assert "never left out" in said
    assert "except In short, 1 and 2" in sheet


def test_the_review_and_lead_md_make_every_your_check_a_test_step():
    """F261 D9: the thread shows the steps and not the Your check lines."""
    text = " ".join(prompts.REVIEW.split())
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    sheet = " ".join(lead[lead.index("## Sign-off sheet") : lead.index("## Reporting")].split())
    for said, steps, done, after in (
        (text, "### 2. How to test", "### 3. Done when", "### 4. Decisions"),
        (sheet, "2. **How to test", "3. **Done when", "4. **Decisions"),
    ):
        how = said[said.index(steps) : said.index(done)]
        assert "at most 5" in how
        assert "Every **Your check:** of section 3 is covered by a step here" in how
        assert "checks that go together share a step" in how
        assert "before anything the tests already cover" in how
        assert "the card's thread shows these steps and not the **Your check:** lines" in how
        lines = said[said.index(done) : said.index(after)]
        assert "Each line reads on its own: it names the thing" in lines
        assert 'never points at another line or step ("step 3 above")' in lines


def test_lead_md_and_workflow_say_the_new_sheet():
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    sheet = lead[lead.index("## Sign-off sheet") : lead.index("## Reporting")]
    assert "Done when, as of now" in sheet and "Decisions made along the way" in sheet
    assert "**Met:**" in sheet and "nothing below the sheet" in sheet.lower()
    flow = (ROOT / "docs/workflow.md").read_text(encoding="utf-8")
    report = flow[flow.index("**Report:**") :].split("\n")[0]
    assert "decisions made along the way" in report and "nothing below the sheet" in report


def test_the_review_reads_the_real_page_before_the_tests():
    """ADR 37 items 1–3: the page look comes first, then the fixture check and report line."""
    text = " ".join(prompts.REVIEW.split())
    assert text.index("softfield look page") < text.index("Read the tests as closely")
    before = text[: text.index("Read the tests as closely")]
    assert "factory_dashboard/" in before and "raw HTML" in before
    assert "one fixture" in before and ".softfield/cards/" in before
    assert "softfield look sql" in before and "should-fix" in before
    assert "lead.md" not in text and "owner.md" not in text
    fields = dict(
        milestone="f1", round=1, max_rounds=3, scope="", tests="tests", recurring="none",
        checkpoints="none", out="x.json", pictures="none", answers="none yet", page_list="",
    )  # fmt: skip
    assert "softfield look page" in prompts.REVIEW.format(**fields)


def test_lead_md_review_reads_a_changed_page_with_look_page():
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    review = lead[lead.index("## Review") :]
    assert "softfield look page" in review and "ADR 37" in review


def test_the_later_route_is_a_quoted_line_and_never_for_security():
    """ADR 43 items 1 and 5: no bug ticket, and a security finding never takes `later`."""
    text = " ".join(prompts.REVIEW.split())
    later = text.split("- later:")[1].split("- report:")[0]
    assert 'quoted `> ` line under the right bullet of "6. What next"' in later
    assert "A security finding never takes this route" in later
    assert "bug ticket" not in later
    assert ".softfield/tasks/later/" not in later


def test_a_new_rounds_brief_and_its_two_docs_say_what_it_writes():
    """F65 D2, D3: `### This round` first, the rest of the sheet brought up to date."""
    brief = " ".join(prompts.REVIEW_ROUND.split())
    assert "before `### 1. What changed`" in brief
    assert "what changed" in brief and "how to test it" in brief and "the tickets" in brief
    assert "as it stands now" in brief and "git has the old report" in brief
    assert "This round" not in prompts.REVIEW and "This round" not in prompts.REVIEW_FACTORY
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    sheet = lead[lead.index("## Sign-off sheet") : lead.index("## Reporting")]
    flow = (ROOT / "docs/workflow.md").read_text(encoding="utf-8")
    loop = flow[flow.index("## Milestone review loop") : flow.index("**Stop rules**")]
    for said in (sheet, loop):
        assert "new round" in said and "`### This round`" in said


_REVIEW_FIELDS = dict(
    milestone="f1", round=1, max_rounds=3, scope="", tests="tests", recurring="none",
    checkpoints="none", out="x.json", pictures="none", answers="none yet", page_list="",
)  # fmt: skip


def test_the_review_weighs_new_ideas_against_the_owners_answers():
    """F357 D4: under "6. What next", for Softfield's own review too."""
    fields = {**_REVIEW_FIELDS, "answers": "- f1/1, planted: THE ANSWER"}
    for template in (prompts.REVIEW, prompts.REVIEW_FACTORY):
        said = template.format(**fields)
        assert said.index("### 6. What next") < said.index("THE ANSWER")
        assert said.index("THE ANSWER") < said.index("### 7. Left for later")
        text = " ".join(said.split())
        assert "Weigh each new idea against them" in text
        assert "a reason applies to ideas like it, not to a whole area" in text
        assert "never to a security finding" in text


def test_the_review_looks_for_complexity_and_routes_it_by_the_boy_scout_rule():
    """ADR 52 items 1–3: kinds of complexity, a should-fix on its own work, two Simpler lines."""
    text = " ".join(prompts.REVIEW.split())
    assert "look for complexity (ADR 52)" in text
    for kind in ("dead code", "second way", "new rule"):
        assert kind in text
    assert "milestone's own complexity is a should-fix" in text
    assert "at most two quoted `> Simpler: …` lines" in text
    assert "files the milestone touched" in text
    assert text.index("Grade each finding") < text.index("Simpler:")


def test_the_simpler_lines_go_under_product_and_under_factory_on_softfield():
    """F377 D2: they name the project's own code, which on Softfield is the factory."""
    other = " ".join(prompts.REVIEW.format(**_REVIEW_FIELDS).split())
    own = " ".join(prompts.REVIEW_FACTORY.format(**_REVIEW_FIELDS).split())
    where = 'lines under the {} bullet of "6. What next"'
    assert where.format("Product") in other
    assert where.format("Factory") in own
    assert where.format("Product") not in own


def test_the_review_suggests_at_most_two_features_that_follow():
    text = " ".join(prompts.REVIEW.split())
    assert "at most two quoted feature ideas" in text


def test_the_factorys_review_has_no_product_bullet_and_another_projects_keeps_it():
    """ADR 52 item 7: on Softfield, Softfield is the product."""
    other = " ".join(prompts.REVIEW.format(**_REVIEW_FIELDS).split())
    own = " ".join(prompts.REVIEW_FACTORY.format(**_REVIEW_FIELDS).split())
    assert "Product or Factory bullet" in other
    assert "Softfield is the product" in own and "no Product bullet" in own
    assert "Softfield is the product" not in other
    assert "Product or Factory bullet" not in own
    assert "under Product for a project's own code" in other
    assert "under Product" not in own and "under Factory (Softfield is the product)." in own


def test_the_review_and_planner_describe_the_memory_suggestion_and_its_limits():
    """F180 D1 and D5, ADR 59 items 2 and 8."""
    for review in (prompts.REVIEW, prompts.REVIEW_FACTORY):
        text = " ".join(review.format(**_REVIEW_FIELDS).split())
        assert "at most two memory suggestions" in text
        assert "> Remember (" in text and "> Forget (" in text and "> Change (" in text
        assert "quoted plant" in text and "never a Remember" in text
        _names_the_scopes(text)
    for planner_prompt in (prompts.PLANNER, prompts.PLANNER_GENERAL):
        flat = " ".join(planner_prompt.split())
        assert '"remember"' in flat and "one suggestion line in its `action`" in flat
        assert "from now on" in flat
        _names_the_scopes(flat)


def _names_the_scopes(text: str) -> None:
    """The scopes ``memory.target`` takes (f180-16): ``everywhere`` names no file."""
    assert "`you` (how to work with the owner" in text
    assert "`engineering` (taste in how code is built, true in any project" in text
    assert "(everywhere" not in text and "`everywhere`" not in text


@pytest.mark.parametrize(
    "brief",
    [prompts.REVIEW, prompts.REVIEW_FACTORY, prompts.PLANNER, prompts.PLANNER_GENERAL],
    ids=["review", "factory-review", "card", "general"],
)
def test_the_briefs_say_the_memory_scopes_in_the_same_words(brief):
    assert brief.count(prompts.MEMORY_SCOPES) == 1


def test_the_leads_review_section_says_what_engineering_means_in_the_briefs_words():
    """ADR 59 item 1: taste true of any code, never a rule about one project."""
    found = re.search(r"`engineering` \(([^)]*)\)", prompts.MEMORY_SCOPES)
    assert found
    assert "a rule that names this project's files, pages or tools" in found[1]
    lead = (Path(__file__).parents[2] / prompts.LEAD_DOC).read_text(encoding="utf-8")
    assert f"`engineering` ({found[1]})" in lead


@pytest.mark.parametrize(
    "text",
    [
        prompts.REVIEW,
        prompts.REVIEW_FACTORY,
        prompts.REPORT,
        prompts.PLANNER,
        prompts.PLANNER_GENERAL,
    ],
    ids=["review", "factory-review", "report", "card", "general"],
)
def test_every_brief_that_suggests_memory_asks_for_plain_words_once(text):
    """F180 D18: the owner reads a memory line first; a code-only lesson goes to a check."""
    flat = " ".join(text.split())
    for said in (
        "The owner reads a memory line before any job does",
        "a rule in plain words with its reason",
        "only in brackets after the plain words",
        "A lesson only the code can hold",
        "is a quoted plant for a check, not a memory line",
    ):
        assert flat.count(said) == 1, said


@pytest.mark.parametrize(
    "text",
    [
        prompts.REVIEW,
        prompts.REVIEW_FACTORY,
        prompts.REPORT,
        prompts.PLANNER,
        prompts.PLANNER_GENERAL,
    ],
    ids=["review", "factory-review", "report", "card", "general"],
)
def test_every_brief_that_suggests_memory_says_the_bar_for_a_line_once(text):
    """F435 D7: principles only, with the example, and nothing is the normal result."""
    flat = " ".join(text.split())
    for said in (
        "A memory line is a principle: it guides work nobody has thought of yet",
        "doesn't help someone building something unrelated, it isn't a memory line",
        "a principle for any project, not a test recipe or one tool's trap",
        "applies to more than one future card",
        "when a line there covers it, suggest nothing",
        "a Change that widens it, not a second line",
        'A rule the owner states themself ("always", "never", "from now on") needs no second card',
        "\"a test of 'it doesn't move' measures before the action and after it\"",
        '"a test must be able to fail: see it fail without the change, and check what the '
        'person really gets"',
        "Suggesting nothing is the normal result",
    ):
        assert flat.count(said) == 1, said


def test_a_reviews_engineering_line_names_two_cards_it_would_have_helped():
    """F435 D8."""
    for review in (prompts.REVIEW, prompts.REVIEW_FACTORY):
        text = " ".join(review.format(**_REVIEW_FIELDS).split())
        item = text[text.index("### 8. How the work went") : text.index("### 9.")]
        assert (
            "names two cards it would have helped in the lesson, before the quoted line; "
            "with only one card, suggest no line" in item
        )
        assert "at most two memory suggestions" in item


def test_the_weekly_report_asks_for_one_engineering_principle_from_shared_lessons():
    """F435 D8."""
    flat = " ".join(prompts.REPORT.split())
    memory_part = flat[flat.index("ends with `### Memory`") : flat.index("The memory files:")]
    assert (
        "At most one new `engineering` principle, drawn from lessons that two or more of the "
        "week's reviews share" in memory_part
    )


@pytest.mark.parametrize(
    "template", [prompts.PLANNER, prompts.PLANNER_GENERAL], ids=["card", "general"]
)
def test_the_planner_answers_a_question_about_a_suggestion(template):
    """F180 D16: Ask the lead quotes the line, on a card's thread or the general one."""
    text = template.format(thread="F7", card="f7", comments="", text="Hi", threads="none")
    flat = " ".join(text.split())
    assert "quotes a memory suggestion" in flat
    for start in ("`> Remember`", "`> Forget`", "`> Change`"):
        assert start in flat, start
    assert "the owner asking about it" in flat
    assert "what it means with a concrete example" in flat
    assert "whether to keep it" in flat
    assert "a `remember` point with the better line and say to drop the old one" in flat


def test_lead_md_sign_off_item_8_carries_the_suggestion_rule():
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    item = lead[lead.index("8. **How the work went:**") :].split("\n", 1)[0]
    assert "Remember" in item and "Forget" in item and "ADR 59" in item
    _names_the_scopes(item)
    assert "everywhere" not in item
    assert (  # F435 D7, D8
        "A memory line is a principle for work nobody has thought of yet, not what one incident "
        "taught (an `engineering` line names two cards it would have helped, unless the owner "
        "stated the rule), and suggesting none is the normal result." in item
    )


def test_the_review_says_in_words_when_the_code_shrank():
    """ADR 52 item 4: a negative net is said in "What changed"."""
    for text in (prompts.REVIEW, prompts.REVIEW_FACTORY):
        heading = " ".join(text[text.index("### 1. What changed") : text.index("### 2.")].split())
        assert "Code lines net is negative" in heading and "removed" in heading


def test_no_review_or_workflow_line_mentions_french():
    assert "French" not in prompts.REVIEW and "French" not in prompts.REVIEW_FACTORY
    flow = (ROOT / "docs/workflow.md").read_text(encoding="utf-8")
    loop = flow[flow.index("## Milestone review loop") :]
    loop = loop[: loop.index("**Stop rules**")]
    assert "French" not in loop


def test_the_planner_asks_a_new_mechanism_to_name_what_it_reuses_and_retires():
    for text in (prompts.PLANNER, prompts.PLANNER_GENERAL):
        flat = " ".join(text.split())
        assert "adds a mechanism" in flat and "what it builds on" in flat
        assert "what it makes removable" in flat


def test_lead_md_and_workflow_carry_the_complexity_rules_once_citing_adr_52():
    lead = (ROOT / "runner/instructions/lead.md").read_text(encoding="utf-8")
    review = lead[lead.index("## Review") : lead.index("## Sign-off sheet")]
    flow = (ROOT / "docs/workflow.md").read_text(encoding="utf-8")
    loop = flow[flow.index("## Milestone review loop") : flow.index("**Stop rules**")]
    for part in (review, loop):
        assert part.count("ADR 52") == 1 or part.count("adr/52") == 1
        assert "Simpler:" in part


def test_the_planner_prompts_still_fill_in():
    """The new rules add no stray brace: both prompts format with the same fields."""
    for template in (prompts.PLANNER, prompts.PLANNER_GENERAL):
        text = template.format(thread="F7", card="f7", comments="", text="Hi", threads="none")
        assert '{"points": [{"n": 1' in text and "{card}" not in text


def _prompt_texts() -> list[str]:
    texts: list[str] = []
    for value in vars(prompts).values():
        if isinstance(value, str):
            texts.append(value)
        elif isinstance(value, dict):
            texts += [v for v in value.values() if isinstance(v, str)]
    return texts


def test_no_prompt_says_junior(tmp_path: Path):
    """ADR 14 item 1: "junior" became "developer"."""
    texts = [*_prompt_texts(), local_prompt(parse_task(write_task(tmp_path, "m1-01-x"), 1000))]
    assert len(texts) > 10
    assert not [t for t in texts if re.search("junior", t, re.IGNORECASE)]


def test_nothing_in_the_runner_or_opencode_names_junior_md():
    root = Path(__file__).resolve().parents[2]
    assert not (root / "runner/instructions/junior.md").exists()
    assert (root / ".softfield/developer.md").is_file()
    named = [p for p in sorted((root / "runner").rglob("*.py")) if "junior.md" in p.read_text()]
    assert named == []
    instructions = prompts.developer_instructions(root, root)
    assert str(root / ".softfield/developer.md") in instructions
    assert not [i for i in instructions if "junior" in i]


@pytest.mark.parametrize("text", [prompts.PLANNER, prompts.PLANNER_GENERAL])
def test_on_a_duplicate_the_planner_only_merges_and_never_sends_the_owner_elsewhere(text):
    """f49-03 (the owner, 2026-10-13): F107's replies answered in full on a page with no card,
    then asked for a "go" on F73's and F95's. The runner brings the note to the kept card and
    queues the lead there, so the answer and the plan come on that thread."""
    looks = text[text.index("Before answering") : text.index("How to answer")]
    assert "say only which card it repeats" in looks
    assert "brings their note to the kept card's thread and queues you there" in looks
    assert "Never ask the owner to write" in looks and "on another page" in looks


def test_no_prompt_or_re_review_names_a_backlog():
    """ADR 35: a finding is a set-aside bug ticket or a line in the report, never a backlog."""
    for module in (prompts, milestone):
        assert "backlog" not in inspect.getsource(module).lower(), module.__name__


def test_the_machines_file_replaces_the_authors(tmp_path: Path, monkeypatch):
    """ADR 41 item 4: the author's opinions ship with the package; a user's replace them."""
    _lead_doc(tmp_path, ("Your own work", "Tickets"))
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(tmp_path / "machine" / "factory.toml"))
    (tmp_path / "machine").mkdir()
    assert "- Low ceremony." in prompts.brief(tmp_path, "lead-ticket")[0]
    (tmp_path / "machine" / "owner.md").write_text("# Me\n\n- Lots of ceremony.\n")
    text = prompts.brief(tmp_path, "lead-ticket")[0]
    assert "- Lots of ceremony." in text and "Low ceremony" not in text


@pytest.mark.parametrize("role", sorted(prompts.SECTIONS))
def test_every_brief_holds_the_engineering_taste_right_after_owner_md(
    tmp_path: Path, monkeypatch, role
):
    """ADR 59 item 1 (f180-13): the machine's engineering.md replaces the package's."""
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(tmp_path / "machine" / "factory.toml"))
    (tmp_path / "machine").mkdir()
    _lead_doc(tmp_path, tuple({n for names in prompts.SECTIONS.values() for n in names}))
    (tmp_path / prompts.KNOWN_RANGE_DOC).write_text("## Known range\nQwen.\n")
    (tmp_path / prompts.ENGINEERING_DOC).write_text("# Taste\n\n- Package taste.\n")
    text = prompts.brief(tmp_path, role)[0]
    assert text.index("- Low ceremony.") < text.index("- Package taste.")
    assert text.index("- Package taste.") < text.index(prompts._BRIEF_SECTIONS)
    (tmp_path / "machine" / "engineering.md").write_text("# Mine\n\n- Machine taste.\n")
    text = prompts.brief(tmp_path, role)[0]
    assert "- Machine taste." in text and "Package taste" not in text
    (tmp_path / prompts.ENGINEERING_DOC).unlink()
    (tmp_path / "machine" / "engineering.md").unlink()
    assert prompts.brief(tmp_path, role)[1] == []


def test_engineering_taste_comes_after_the_packages_developer_files_and_before_the_projects(
    tmp_path: Path, monkeypatch
):
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(tmp_path / "machine" / "factory.toml"))
    home, repo = tmp_path / "home", tmp_path / "repo"
    for path in (
        home / "runner/instructions/rules.md",
        home / "runner/instructions/developer.md",
        home / prompts.ENGINEERING_DOC,
        repo / ".softfield/project.md",
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    assert prompts.developer_instructions(home, repo) == [
        str(home / "runner/instructions/rules.md"),
        str(home / "runner/instructions/developer.md"),
        str(home / prompts.ENGINEERING_DOC),
        str(repo / ".softfield/project.md"),
    ]
    (tmp_path / "machine").mkdir()
    mine = tmp_path / "machine" / "engineering.md"
    mine.write_text("y")
    assert str(mine) in prompts.developer_instructions(home, repo)
    assert str(home / prompts.ENGINEERING_DOC) not in prompts.developer_instructions(home, repo)


def test_a_projects_own_guide_reaches_developers_and_lead_jobs(tmp_path: Path, monkeypatch):
    """F204 D7: as a packaged one does, before the project's own rules."""
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(tmp_path / "machine" / "factory.toml"))
    home, repo = tmp_path / "home", tmp_path / "repo"
    guide, rules = repo / ".softfield/stacks/ruby.md", repo / ".softfield/project.md"
    guide.parent.mkdir(parents=True)
    guide.write_text("# Ruby\n\nRun rspec.\n")
    rules.write_text("# Rules\n")
    (repo / ".softfield/project.toml").write_text('[project]\nstacks = ["ruby"]\n')
    assert prompts.developer_instructions(home, repo) == [str(guide), str(rules)]
    # what a headless lead job and a Claude developer get in their system prompt
    assert prompts.guides(home, repo) == "# Ruby\n\nRun rspec.\n\n" + prompts.BRIEF_END


def test_bootstrap_recommends_any_stack_and_writes_a_missing_guide_in_the_project():
    """F204 D7: the checks run any language's commands since F121."""
    guide = " ".join((ROOT / prompts.BOOTSTRAP_DOC).read_text(encoding="utf-8").split())
    assert "Recommend the stack that suits the idea" in guide
    assert "Python with uv is what the factory has run most" not in guide
    assert "`.softfield/stacks/<name>.md`" in guide and "the `[checks]` lines it uses" in guide
    assert "under its own heading in `.softfield/project.md`" not in guide
    assert "a project's session can't write there" not in guide


def test_known_range_is_read_from_the_authors_file(tmp_path: Path):
    _lead_doc(tmp_path, ("Authority",))
    known = tmp_path / prompts.KNOWN_RANGE_DOC
    known.write_text("## Known range\nQwen does this.\n")
    assert "Qwen does this." in prompts.brief(tmp_path, "escalation")[0]


def test_a_developer_gets_the_factorys_files_then_the_projects(tmp_path: Path):
    """ADR 41 items 2 and 4: a later file wins, so the project's come last."""
    home, repo = tmp_path / "home", tmp_path / "repo"
    for path in (
        home / "runner/instructions/rules.md",
        home / "runner/instructions/developer.md",
        repo / ".softfield/project.md",
        repo / ".softfield/developer.md",
    ):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
    assert prompts.developer_instructions(home, repo) == [
        str(home / "runner/instructions/rules.md"),
        str(home / "runner/instructions/developer.md"),
        str(repo / ".softfield/project.md"),
        str(repo / ".softfield/developer.md"),
    ]


def test_a_terminal_lead_session_holds_everything_a_lead_needs(tmp_path: Path):
    _lead_doc(tmp_path, ("Plan", "Tickets"))
    (tmp_path / prompts.KNOWN_RANGE_DOC).write_text("## Known range\nQwen.\n")
    (tmp_path / prompts.CLAUDE_DOC).write_text("# When the lead is Claude\n")
    (tmp_path / prompts.ENGINEERING_DOC).write_text("# Taste\n\n- Small functions.\n")
    rules = tmp_path / "project.md"
    rules.write_text("# This project\n")
    text = prompts.lead_session(tmp_path, rules)
    for said in (
        "Low ceremony",
        "Small functions.",
        "## Plan",
        "Qwen.",
        "When the lead is Claude",
        "# This project",
    ):
        assert said in text


def test_a_checkpoint_goes_through_each_line_of_done_when_whoever_does_it():
    """A green gate can hide a part that was never built; the lead's and the stand-in's say so."""
    for brief in (prompts.CHECKPOINT, prompts.CHECKPOINT_STAND_IN):
        assert brief.count(prompts.EACH_LINE) == 1
        assert "{merges}" in brief.split(prompts.EACH_LINE)[0]
        assert '"findings"' in brief.split(prompts.EACH_LINE)[1]


def test_the_leads_checkpoint_asks_about_the_second_request_to_an_htmx_part():
    """F163 D5: a swapped-in part can answer the first request and break the second."""
    line = "For each `hx-target`/`hx-swap` a diff adds"
    brief = prompts.CHECKPOINT
    assert brief.count(line) == 1
    assert brief.index("does the screen show") < brief.index(line) < brief.index(prompts.EACH_LINE)
    said = " ".join(brief.split())
    assert "the answer's outer element keeps the id the next request targets" in said
    assert "an `hx-swap-oob` element carries an id the page has" in said
    assert "the same context as when the page draws it" in said
    # a button that works once (Queue on the tickets page) is no finding
    assert "When the part can make a request again after the swap, look for a test" in said
    assert "makes the request twice (undo two chips, retry then reply): none is a finding" in said
    for other in (prompts.CHECKPOINT_SHADOW, prompts.CHECKPOINT_STAND_IN):
        assert "hx-target" not in other


def test_the_ticket_craft_names_the_second_request_beside_a_swapped_away_element():
    doc = (ROOT / "runner" / "instructions" / "task-writing.md").read_text(encoding="utf-8")
    lines = doc.splitlines()
    at = next(n for n, line in enumerate(lines) if "swaps an element away" in line)
    new = lines[at + 1]
    assert new.startswith("- A ticket that adds or changes a request htmx swaps")
    assert "names the second request in its Done when" in new
    assert "browser test for its parts, asks for one that does it" in new


def test_the_planner_is_told_a_ticket_asks_for_at_most_four_things():
    """ADR 73: in its brief and in the ticket craft, for the lead's tickets too."""
    lead = prompts.sections((ROOT / prompts.LEAD_DOC).read_text(encoding="utf-8"))
    tickets = lead["Tickets"]
    assert "A ticket asks for at most four things" in tickets
    assert tickets in prompts.brief(ROOT, "planner")[0]


def test_the_planner_counts_the_things_a_ticket_asks_for_before_it_ends():
    """ADR 73 item 3: on 2 January three of fifteen new tickets packed six to ten things in
    their lines. The craft shows one split; the brief asks for the count."""
    said = " ".join(prompts.PLANNER.split())
    assert "count what each asks for, not its lines" in said
    assert "runner/instructions/task-writing.md" in said
    doc = (ROOT / "runner" / "instructions" / "task-writing.md").read_text(encoding="utf-8")
    craft = doc.split("**Count the things, not the lines.**")
    assert len(craft) == 2
    example = craft[1].split("\n- **")[0]
    assert "**Packed:**" in example
    assert "**Split:**" in example
