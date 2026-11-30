"""Commit messages the runner writes, so `git log` alone tells the story (ADR 00 A4).

Plain functions: the loop passes in what happened, these only format it.
"""

import re
import textwrap

from runner.report import SessionReport, TaskRecord
from runner.tasks import Task

SUBJECT_MAX = 72
BODY_WIDTH = 72
DETAIL_LINES = 12

_TICKET_ID_RE = re.compile(r"([a-z]+\d*)-(\d+)-(.+)")


def _duration(seconds: float) -> str:
    return f"{seconds / 60:.1f} min" if seconds >= 60 else f"{seconds:.0f} s"


def _subject(text: str) -> str:
    """At most 72 characters, cut at a word with no "…" (F312 D1)."""
    text = " ".join(text.split())
    if len(text) <= SUBJECT_MAX:
        return text
    word = re.match(r"(.*)[ -]", text[: SUBJECT_MAX + 1])  # a ticket id's words are hyphenated
    cut = word.group(1).rstrip(" ,;:-") if word else ""
    return cut if len(cut) > SUBJECT_MAX // 2 else text[:SUBJECT_MAX]


def _wrap(text: str) -> str:
    return textwrap.fill(" ".join(text.split()), BODY_WIDTH, break_on_hyphens=False)


def ticket_subject(task_id: str) -> str:
    """``F305: temp files in memory`` for ``f305-02-temp-files-in-memory`` (F312 D2): the
    card key upper-case, then the slug as words; the full id is in the ``Task:`` trailer. A bug
    keeps its number, its only key: ``BUG 51: no page shows escaped html``."""
    match = _TICKET_ID_RE.fullmatch(task_id)
    if match is None:
        return _subject(task_id)
    prefix, number, slug = match.groups()
    key = f"BUG {int(number)}" if prefix == "bug" else prefix.upper()
    return _subject(f"{key}: {slug.replace('-', ' ')}")


def _spec(task: Task) -> str:
    return f"Spec: .softfield/tasks/done/{task.path.name}"


def lead_message(task: Task) -> str:
    """The squash-merge of a lead ticket: its subject and its goal."""
    return "\n\n".join([ticket_subject(task.id), _wrap(task.goal)])


def merge_message(task: Task, rec: TaskRecord) -> str:
    """The squash-merge of a task a developer finished; its trailers say who and on what."""
    attempts = f"{rec.attempts} attempt{'s' if rec.attempts != 1 else ''}"
    failures = (
        f"; earlier gate failures: {', '.join(rec.gate_failures)}" if rec.gate_failures else ""
    )
    went = (
        f"{attempts}{failures}; model {_duration(rec.model_s)}, gates {_duration(rec.gates_s)};"
        f" {rec.tokens_in:,} tokens in / {rec.tokens_out:,} out."
    )
    return "\n\n".join([ticket_subject(task.id), _wrap(task.goal), _wrap(went), _spec(task)])


def finish_message(task: Task) -> str:
    """The squash-merge of a developer's branch the lead finished after an escalation."""
    went = "Started by a developer; finished by the lead after an escalation."
    return "\n\n".join([ticket_subject(task.id), _wrap(task.goal), went, _spec(task)])


def done_message(task_id: str, rec: TaskRecord) -> str:
    """Moving the task file to done/, right after its merge commit."""
    attempts = f"{rec.attempts} attempt{'s' if rec.attempts != 1 else ''}"
    return "\n".join(
        [
            _subject(f"runner: {task_id} done, merged as {rec.commit[:9]}"),
            "",
            f"{attempts}, {_duration(rec.model_s + rec.gates_s)} in all;"
            f" moved the spec to .softfield/tasks/done/ with its result footer.",
        ]
    )


def escalation_message(task_id: str, reason: str, detail: str, logs: str) -> str:
    lines = [_subject(f"runner: escalate {task_id}: {reason}"), ""]
    detail_lines = [line for line in detail.strip().splitlines() if line.strip()]
    if detail_lines:
        lines += ["Last output:", *(f"  {line}" for line in detail_lines[-DETAIL_LINES:]), ""]
    lines.append(f"Logs: {logs}/ (model transcripts, gate output, last.diff)")
    return "\n".join(lines)


def session_message(report: SessionReport, report_path: str) -> str:
    merged = sum(t.result == "done" for t in report.tasks)
    other = len(report.tasks) - merged
    tokens = sum(t.tokens_in for t in report.tasks)
    summary = f"{merged} merged, {other} not, {tokens:,} local tokens in"
    lines = [_subject(f"runner: session report: {summary}"), ""]
    lines += [f"  {t.id}: {t.result} after {t.attempts} attempt(s)" for t in report.tasks]
    if report.claude_runs:
        lines.append(f"  headless Claude runs: {len(report.claude_runs)}")
    lines += ["", f"Report: {report_path}"]
    return "\n".join(lines)
