"""What a lead ticket's job and a developer's share (`runner/ticket_checks.py`): the log folders,
how check-all runs and what a red main holds."""

from pathlib import Path

import pytest

from runner import checks, runs, ticket_checks
from runner.state import State
from runner.tasks import load_dir
from tests.runner.test_loop import _activity, _add_task, _config, _lead_task


def test_a_requeued_task_gets_its_own_log_folder(tmp_path):
    first = ticket_checks._logs_dir(tmp_path, "m1-01-thing")
    (first / "opencode-1.jsonl").write_text("first run")
    second = ticket_checks._logs_dir(tmp_path, "m1-01-thing")
    assert first == tmp_path / "m1-01-thing"
    assert second == tmp_path / "m1-01-thing-run2"
    assert (first / "opencode-1.jsonl").read_text() == "first run"


@pytest.mark.parametrize(
    ("message", "words"),
    [
        ("", ""),
        (" \n\n ", ""),
        ("```\nonly code\n```\n", ""),
        ("Why:\n```python\nx = 1\n```\nBecause.", "Why: Because."),
        ("Why:\n~~~\nx = 1\n~~~\nBecause.", "Why: Because."),
        ("Why:\n```\ncut off in a block", "Why:"),
        ("Why:\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\nBecause.", "Why: Because."),
        ("Why:\n\na | b\n--|--\n1 | 2\n\nBecause.", "Why: Because."),
        ("## Blocked\n\n**It** __can't__ run `x`.", "Blocked It can't run x."),
        ("- one\n* two\n+ three\n1. four\n2) five\n> six", "one two three four five six"),
        ("Title\n===\nBody\n\n---\nEnd", "Title Body End"),
        ("See [the card](cards/f1.md) and [this](https://e.com/a_(b)).", "See the card and this."),
        ("Run `__init__` on `tests/**/*.py`.", "Run __init__ on tests/**/*.py."),
        (
            "Both tests/**/test_*.py and runner/**/x.py.",
            "Both tests/**/test_*.py and runner/**/x.py.",
        ),
        ("A stray ``` fence\ttab\u2028and\x00 nul", "A stray fence tab and nul"),
        (  # f81-13's own of 28 December, shortened
            "I changed nothing: `f81-13` can't be done as written.\n\n**Why:**\n"
            "- **The rule it cites is gone.** `.btn.go:disabled` overrides it. F123"
            " (`f614bfab`, 2026-12-03) removed both `.send-order` rules.\n",
            "I changed nothing: f81-13 can't be done as written. Why: The rule it cites is gone."
            " .btn.go:disabled overrides it. F123 (f614bfab, 2026-12-03) removed both"
            " .send-order rules.",
        ),
    ],
)
def test_the_last_words_are_plain_text_on_one_line(message, words):
    """F457 D1."""
    assert ticket_checks.last_words(message) == words


def test_the_last_words_are_cut_on_a_whole_word():
    assert ticket_checks.LAST_WORDS == 400
    fits = "x" * 400
    assert ticket_checks.last_words(fits) == fits
    cut = ticket_checks.last_words("word " * 100)
    assert cut == " ".join(["word"] * 80) + "…" and len(cut) == 400
    # a word that ends right at the limit goes too: the "…" needs its place
    assert ticket_checks.last_words("a" * 395 + " bbbb c") == "a" * 395 + "…"
    assert ticket_checks.last_words("a" * 394 + " bbbb c") == "a" * 394 + " bbbb…"
    assert ticket_checks.last_words("y" * 500) == "y" * 399 + "…"


def test_the_run_names_check_all_while_it_runs(repo, monkeypatch, tmp_path):
    seen: list[object] = []

    def check_all(repo_, timeout, *, task_id=None, fix=False):
        seen.append(_activity(repo)[0])
        return [checks.Check("tests", True, "")]

    monkeypatch.setattr(checks, "check_all", check_all)
    s = runs.open_session(_config(repo))
    before = _activity(repo)
    assert ticket_checks._check_all(s, "m1-01-lead", tmp_path, "check-all.txt")
    assert ticket_checks._check_all(s, None, tmp_path, "check-all.txt")
    assert seen == ["check-all · m1-01-lead", "check-all on main"]
    assert _activity(repo) == before == ("picking the next ticket", None)


def test_main_failing_tests_holds_every_ready_ticket_but_the_mender(repo: Path):
    """ADR 47 item 1, F202 D1."""
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-mend")
    _lead_task(repo, "m1-03-lead")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 3)
    red = {"checks": ["tests"], "head": "h", "ticket": "m1-01-thing", "mender": "m1-02-mend"}
    held = ticket_checks._held_by_red_main(repo, State(main_red=red), ready)
    assert held == {"m1-01-thing", "m1-03-lead"}
    red["checks"] = ["layout", "tests"]
    assert ticket_checks._held_by_red_main(repo, State(main_red=red), ready) == held


def test_main_failing_only_a_diff_check_holds_the_lead_and_the_waiting_only(repo: Path):
    _add_task(repo, "m1-01-thing")
    _add_task(repo, "m1-02-waits")
    _lead_task(repo, "m1-03-lead")
    ready = load_dir(repo / ".softfield" / "tasks" / "ready", 3)
    red = {"checks": ["layout"], "head": "h", "ticket": "m1-03-lead", "mender": None}
    state = State(main_red=red, waits_on_main={"m1-02-waits": "task/m1-02-waits"})
    held = ticket_checks._held_by_red_main(repo, state, ready)
    assert held == {"m1-02-waits", "m1-03-lead"}


@pytest.mark.parametrize(
    ("names", "mender", "words", "end"),
    [
        (
            ["tests"],
            "m1-02-mend",
            "no other ticket runs until main passes",
            "m1-02-mend would mend it",
        ),
        (
            ["layout"],
            None,
            "no other lead ticket runs until main passes",
            "nothing would mend it yet",
        ),
        (
            ["layout", "tests"],
            None,
            "no other ticket runs until main passes",
            "nothing would mend it yet",
        ),
    ],
)
def test_the_red_main_item_says_what_is_held(names, mender, words, end):
    failing = checks.Check(names[-1], False, "boom")
    text = ticket_checks.red_main_text(failing, "m1-01-thing", "task/m1-01-thing", mender, names)
    assert words in text and text.endswith(end)
