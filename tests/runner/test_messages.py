from pathlib import Path

from runner.messages import (
    done_message,
    escalation_message,
    finish_message,
    merge_message,
    session_message,
    ticket_subject,
)
from runner.report import SessionReport, TaskRecord
from runner.tasks import Task, parse_task
from tests.runner.conftest import write_task


def _record(**fields) -> TaskRecord:
    base = {"id": "m1-01-thing", "milestone": 1, "result": "done", "attempts": 1}
    return TaskRecord(**{**base, **fields})


def _task(tmp_path: Path, task_id: str = "m1-01-thing", goal: str | None = None) -> Task:
    path = write_task(tmp_path, task_id)
    if goal is not None:
        path.write_text(path.read_text().replace("Make the thing work.", goal))
    return parse_task(path, 150)


def test_merge_message_tells_the_story(tmp_path: Path):
    """F312 D2: card key and slug as the subject; the goal, how it went and the spec."""
    task = _task(tmp_path, "f305-02-temp-files-in-memory")
    rec = _record(attempts=2, model_s=121, gates_s=7, tokens_in=62765, tokens_out=2165)
    rec.gate_failures = ["ruff"]
    subject, *paragraphs = merge_message(task, rec).split("\n\n")
    assert subject == "F305: temp files in memory"
    assert paragraphs == [
        "Make the thing work.",
        "2 attempts; earlier gate failures: ruff; model 2.0 min, gates 7 s;\n"
        "62,765 tokens in / 2,165 out.",
        "Spec: .softfield/tasks/done/f305-02-temp-files-in-memory.md",
    ]


def test_a_merge_lists_no_files_and_no_tests(tmp_path: Path):
    message = merge_message(_task(tmp_path), _record())
    assert "Changed:" not in message and "Defined by:" not in message
    assert "Implemented by" not in message  # the Agent and Model trailers say who


def test_the_body_is_wrapped_at_72_and_keeps_the_whole_goal(tmp_path: Path):
    goal = " ".join(f"word{i}" for i in range(60))
    task = _task(tmp_path, goal=goal)
    for message in (merge_message(task, _record()), finish_message(task)):
        lines = message.splitlines()
        assert all(len(line) <= 72 for line in lines)
        body = message.split("\n\n")[1]
        assert len(body.splitlines()) > 1 and " ".join(body.split()) == goal


def test_a_long_slug_is_cut_at_a_word_without_an_ellipsis(tmp_path: Path):
    slug = "-".join(f"word{i}" for i in range(20))
    subject = ticket_subject(f"f305-02-{slug}")
    assert len(subject) <= 72 and "…" not in subject
    assert subject.startswith("F305: word0 word1 ") and slug.replace("-", " ").startswith(
        subject.removeprefix("F305: ")
    )
    assert subject.split()[-1] in slug.split("-")  # whole words only


def test_ticket_subjects():
    assert ticket_subject("m1-01-thing") == "M1: thing"
    assert ticket_subject("bug-03-a-crash") == "BUG 3: a crash"  # a bug's number is its key
    assert ticket_subject("bug-51-no-page-shows-escaped-html") == (
        "BUG 51: no page shows escaped html"
    )
    assert ticket_subject("odd") == "odd"


def test_finish_message(tmp_path: Path):
    subject, *paragraphs = finish_message(_task(tmp_path)).split("\n\n")
    assert subject == "M1: thing"
    assert paragraphs[0] == "Make the thing work."
    assert paragraphs[-1] == "Spec: .softfield/tasks/done/m1-01-thing.md"
    assert "Changed:" not in "\n".join(paragraphs)


def test_long_subjects_are_cut_at_a_word():
    subject = done_message("m1-01-" + "-".join(["word"] * 30), _record(commit="25af31b49"))
    first = subject.splitlines()[0]
    assert len(first) <= 72 and not first.endswith("…") and first.endswith("word")


def test_done_message():
    rec = _record(model_s=100, gates_s=20, commit="25af31b49abcdef")
    subject, _, body = done_message("m1-01-thing", rec).partition("\n\n")
    assert subject == "runner: m1-01-thing done, merged as 25af31b49"
    assert body.startswith("1 attempt, 2.0 min in all;")


def test_escalation_message_keeps_the_tail_of_the_output():
    output = "\n".join(f"line {i}" for i in range(30))
    message = escalation_message("m1-01-thing", "gates failed 3x (last: ruff)", output, "var/x")
    assert message.startswith("runner: escalate m1-01-thing: gates failed 3x (last: ruff)")
    assert "  line 29" in message and "line 17" not in message
    assert message.endswith("Logs: var/x/ (model transcripts, gate output, last.diff)")


def test_session_message_summarises():
    from datetime import datetime

    report = SessionReport(started=datetime(2026, 9, 28, 15, 49))
    report.tasks = [
        _record(tokens_in=1000),
        _record(id="m1-02-x", result="escalated", attempts=3, tokens_in=500),
    ]
    message = session_message(report, ".softfield/sessions/2026-09-28-1549.md")
    assert message.splitlines()[0] == (
        "runner: session report: 1 merged, 1 not, 1,500 local tokens in"
    )
    assert "  m1-02-x: escalated after 3 attempt(s)" in message
    assert message.endswith("Report: .softfield/sessions/2026-09-28-1549.md")
