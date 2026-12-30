import itertools
import json
import sqlite3
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from runner import local_model
from runner.agents import FAILURE, LIMIT, TRANSIENT, Agent, JobSpec, adapter_for, is_local
from runner.config import load_config
from runner.local_model import (
    STOP_LOST,
    STOP_NO_EDIT,
    STOP_REPEATING,
    OpencodeRun,
    StreamFacts,
    TokenTotals,
    cannot_resume,
    empty_cause,
    opencode_config,
    parse_events,
    repeating,
    session_reasoning,
    session_summaries,
    stop_reason,
    stream_facts,
    whole_reads,
)

REPO = Path(__file__).parents[2]
PROBE = Path(__file__).parent / "fixtures" / "probes" / "opencode-ollama.jsonl"
LOCAL = Agent("local-m", "opencode", "lmstudio/m", 5)
CLOUD = Agent("ollama-gpt-oss-120b", "opencode", "ollama/gpt-oss:120b-cloud", 6)
NOW = datetime(2026, 10, 1, 12, 0, tzinfo=UTC)


def _step(inp: int, out: int, reasoning: int = 0) -> str:
    return json.dumps(
        {
            "type": "step_finish",
            "part": {"tokens": {"input": inp, "output": out, "reasoning": reasoning}},
        }
    )


def test_parse_events_sums_steps_and_ignores_noise():
    lines = [
        json.dumps({"type": "step_start"}),
        _step(6417, 4, 12),
        "not json",
        '{"broken',
        _step(8000, 200),
    ]
    assert parse_events(lines) == TokenTotals(
        input=14417, output=204, reasoning=12, steps=2, peak=8000
    )


def test_the_peak_context_counts_cached_input():
    cached = {"input": 100, "output": 5, "cache": {"read": 9000, "write": 400}}
    step = json.dumps({"type": "step_finish", "part": {"tokens": cached}})
    assert parse_events([_step(8000, 1), step]).peak == 9500


def test_an_ollama_cloud_run_has_the_same_shape_as_lm_studios():
    # f1-18's probe: `opencode run --format json -m ollama/gpt-oss:120b-cloud`
    fixture = Path(__file__).parent / "fixtures" / "probes" / "opencode-ollama.jsonl"
    lines = fixture.read_text(encoding="utf-8").splitlines()
    assert parse_events(lines) == TokenTotals(
        input=6536 + 1259, output=86 + 6, reasoning=0, steps=2, peak=1259 + 6608
    )
    assert stream_facts(lines).session_id == "ses_f07dc81a4ffe9DHBuzY59NV28i"


def test_a_timeout_kills_the_whole_process_group(tmp_path):
    """A hung grandchild (e.g. a pytest OpenCode started) must not outlive the attempt."""
    import os
    import time

    from runner.local_model import run_streaming

    pidfile = tmp_path / "child.pid"
    script = f"sleep 60 & echo $! > {pidfile}; wait"
    started = time.monotonic()
    _, code = run_streaming(["sh", "-c", script], tmp_path, 1, tmp_path / "out.log")
    assert code is None and time.monotonic() - started < 10
    child = int(pidfile.read_text())
    time.sleep(0.2)
    try:
        os.kill(child, 0)
        alive = True
    except ProcessLookupError:
        alive = False
    assert not alive, "the grandchild survived"


def test_a_normal_run_streams_its_output_to_the_log(tmp_path):
    from runner.local_model import run_streaming

    out = tmp_path / "out.log"
    cmd = ["sh", "-c", "echo hi; echo oops >&2; exit 3"]
    assert run_streaming(cmd, tmp_path, 5, out) == ("oops\n", 3)
    assert out.read_text() == "hi\n"


def _fake_opencode(tmp_path, monkeypatch, body: str) -> None:
    """An `opencode` on PATH that prints ``body``'s lines, a short pause between them."""
    import os

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "opencode"
    lines = "".join(f"echo '{line}'\nsleep 0.2\n" for line in body.splitlines())
    script.write_text("#!/bin/sh\n" + lines)
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def test_opencode_reports_progress_as_it_runs(tmp_path, monkeypatch):
    """f1 D3: the stream is read as it comes, and every interval the caller sees the tokens
    so far. The clock is a parameter, so the test doesn't wait 30 s."""
    from runner.local_model import run_opencode

    # The edit first: this clock passes NO_EDIT_AFTER in a few ticks, and stops an attempt with none
    _fake_opencode(tmp_path, monkeypatch, "\n".join([_tool("edit"), _step(100, 1), _step(200, 2)]))
    monkeypatch.setattr(local_model, "session_reasoning", lambda db, session: "")
    ticks = itertools.count(0, 40)  # every read of the clock is 40 s later
    seen: list[TokenTotals] = []
    log = tmp_path / "logs" / "opencode-1.jsonl"
    run = run_opencode(
        tmp_path, "m", "t", "p", 10**9, log, on_progress=seen.append, clock=lambda: next(ticks)
    )
    assert seen and all(t.input <= 300 for t in seen)
    assert seen[-1].steps >= 1
    assert (run.tokens.input, run.tokens.steps, run.facts.edits) == (300, 2, 1)
    assert log.read_text().startswith(_tool("edit") + "\n")
    assert run.exit_code == 0


def test_opencode_gets_a_20_minute_shell_timeout_and_the_rest_of_the_environment(
    tmp_path, monkeypatch
):
    """f4-05: OpenCode killed shell calls at 120 s, check-all included; the runner raises
    its default and keeps the environment it was given."""
    from runner.local_model import run_opencode

    _fake_opencode(tmp_path, monkeypatch, _tool("edit"))
    script = tmp_path / "bin" / "opencode"
    script.write_text(
        '#!/bin/sh\necho "$OPENCODE_EXPERIMENTAL_BASH_DEFAULT_TIMEOUT_MS $COUCOU_KEPT"\n'
    )
    monkeypatch.setenv("COUCOU_KEPT", "kept")
    monkeypatch.setenv("OPENCODE_EXPERIMENTAL_BASH_DEFAULT_TIMEOUT_MS", "120000")
    monkeypatch.setattr(local_model, "session_reasoning", lambda db, session: "")
    log = tmp_path / "logs" / "opencode-1.jsonl"
    run = run_opencode(tmp_path, "m", "t", "p", 60, log)
    assert run.exit_code == 0
    assert log.read_text().startswith("1200000 kept\n")


def _tool(tool: str, status: str = "completed") -> str:
    return json.dumps(
        {
            "type": "tool_use",
            "sessionID": "ses_1",
            "part": {"tool": tool, "state": {"status": status}},
        }
    )


def test_stream_facts_find_the_session_edit_streaks_and_refused_commands():
    lines = [
        _tool("read"),
        _tool("edit"),
        _tool("edit"),
        _tool("bash"),
        _tool("edit"),
        _tool("write"),
        _tool("edit"),
        _tool("bash", "error"),
        _tool("edit"),
    ]
    facts = stream_facts(lines)
    assert facts == StreamFacts(session_id="ses_1", edit_streak=3, refused=1, edits=6)


def test_an_empty_attempt_is_triaged_by_cause():
    assert empty_cause(0, timed_out=True) == "timeout"
    assert empty_cause(2, timed_out=False) == "refused"
    assert empty_cause(0, timed_out=False) == "stopped"


# --- the `opencode` harness's adapter (f1-21) ----------------------------------------------


def _fake_stream(monkeypatch, lines: list[str], stderr: str = "", code: int | None = 0):
    """`run_streaming` faked: the stream is ``lines``; returns the commands it was given."""
    commands: list[list[str]] = []

    def run_streaming(cmd, cwd, timeout, out_path, on_tick=None, **kwargs):
        commands.append(cmd)
        out_path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
        return stderr, code

    monkeypatch.setattr(local_model, "run_streaming", run_streaming)
    return commands


def _spec() -> JobSpec:
    return JobSpec("developer", "Do it.", timeout=60, title="m1-01-thing attempt 1")


def _run(agent: Agent, tmp_path: Path):
    return local_model.ADAPTER.run(agent, _spec(), tmp_path, tmp_path / "logs" / "oc.jsonl", NOW)


def test_the_opencode_harness_names_its_adapter():
    assert adapter_for("opencode") is local_model.ADAPTER


def test_an_ollama_agent_runs_opencode_with_its_model_and_the_probe_gives_its_tokens(
    tmp_path, monkeypatch
):
    commands = _fake_stream(monkeypatch, PROBE.read_text(encoding="utf-8").splitlines())
    result = _run(CLOUD, tmp_path)
    assert commands == [
        [
            "opencode",
            "run",
            "--format",
            "json",
            "-m",
            "ollama/gpt-oss:120b-cloud",
            "--title",
            "m1-01-thing attempt 1",
            "Do it.",
        ]
    ]
    assert result.ok and result.error is None
    # f1-18's probe: OpenCode's `cost` is 0, so the usage is our own token count (ADR 15 item 3)
    assert result.usage == {"input_tokens": 7795, "output_tokens": 92, "reasoning_tokens": 0}
    assert (result.num_turns, result.peak_context) == (2, 7867)
    assert result.session_id == "ses_f07dc81a4ffe9DHBuzY59NV28i"
    assert result.cost_usd is None
    assert result.model == "ollama/gpt-oss:120b-cloud"  # f2-04: the agent's model


def test_a_local_job_records_its_agents_model(tmp_path, monkeypatch):
    _fake_stream(monkeypatch, [_step(100, 1)], stderr="boom", code=1)
    assert _run(LOCAL, tmp_path).model == LOCAL.model


def test_the_stream_facts_come_back_in_the_result(tmp_path, monkeypatch):
    lines = [_tool("edit"), _tool("edit"), _tool("bash", "error"), _step(100, 1)]
    _fake_stream(monkeypatch, lines)
    result = _run(LOCAL, tmp_path)
    assert (result.edit_streak, result.refused_commands, result.edits) == (2, 1, 2)
    assert result.session_id == "ses_1" and not result.timed_out


UNRECOGNISED = "Error: something nobody has seen before"


def test_an_unrecognised_error_from_a_cloud_tag_is_a_possible_limit(tmp_path, monkeypatch):
    """No Ollama refusal has been seen (f1-18): until one is, an unknown error from a cloud
    tag is a limit with no reset, so the allowance's cooldown applies (ADR 15 item 2)."""
    _fake_stream(monkeypatch, [_step(100, 1)], stderr=UNRECOGNISED, code=1)
    result = _run(CLOUD, tmp_path)
    assert result.error == LIMIT
    assert result.refusal is not None
    assert (result.refusal.certain, result.refusal.resets_at, result.refusal.window) == (
        False,
        None,
        None,
    )
    assert result.usage["input_tokens"] == 100  # what it spent still counts


def test_a_harness_that_never_started_is_a_failure_not_a_limit(tmp_path, monkeypatch):
    """No stream at all: OpenCode never ran, so the model refused nothing. The bench's
    sandbox launcher once failed to start, and gemma was recorded as refusing (2026-10-06)."""
    missing = "python3: can't open file '/repo/runner/sandbox.py': [Errno 2] No such file"
    _fake_stream(monkeypatch, [], stderr=missing, code=2)
    result = _run(CLOUD, tmp_path)
    assert (result.error, result.refusal) == (FAILURE, None)


def test_the_same_error_on_the_local_model_is_a_failure(tmp_path, monkeypatch):
    _fake_stream(monkeypatch, [_step(100, 1)], stderr=UNRECOGNISED, code=1)
    result = _run(LOCAL, tmp_path)
    assert result.error == FAILURE and result.refusal is None


def test_an_error_event_in_the_stream_counts_as_an_error(tmp_path, monkeypatch):
    event = json.dumps({"type": "error", "error": {"name": "APIError", "data": {"message": "?"}}})
    _fake_stream(monkeypatch, [event], code=0)
    assert _run(CLOUD, tmp_path).error == LIMIT
    assert _run(LOCAL, tmp_path).error == FAILURE


def test_a_cloud_limit_that_says_when_it_resets_is_certain(tmp_path, monkeypatch):
    _fake_stream(monkeypatch, [], stderr="Error: weekly usage limit reached|1791216000", code=1)
    refusal = _run(CLOUD, tmp_path).refusal
    assert refusal is not None and refusal.certain
    assert refusal.resets_at == datetime.fromtimestamp(1791216000, tz=UTC)


@pytest.mark.parametrize(
    "stderr",
    [
        "Error: connect ECONNREFUSED 127.0.0.1:11434",
        "Error: 503 Service Unavailable",
        "Error: the server is overloaded, try again",
    ],
)
def test_a_passing_error_from_a_cloud_tag_is_transient(tmp_path, monkeypatch, stderr):
    _fake_stream(monkeypatch, [], stderr=stderr, code=1)
    assert _run(CLOUD, tmp_path).error == TRANSIENT


def test_a_timeout_is_a_failure_even_on_a_cloud_tag(tmp_path, monkeypatch):
    _fake_stream(monkeypatch, [_step(100, 1)], code=None)
    result = _run(CLOUD, tmp_path)
    assert result.timed_out and result.error == FAILURE


def test_the_ollama_agents_are_opencode_json_tags_and_none_develops_for_now(machine):
    """D6: `ollama-<tag>` without `-cloud` or `:cloud`, `:` as `-`, model `ollama/<tag>`;
    each tag is in opencode.json's `ollama` provider. None is a developer until a clean bench
    (owner, 2026-10-04: the 2026-10-04 bench leaked into the main checkout, f7-06), and none
    has another role."""
    cfg = load_config(REPO)
    ollama = [a for a in cfg.agents.values() if a.model.startswith("ollama/")]
    config = json.loads(opencode_config(REPO))
    tags = set(config["provider"]["ollama"]["models"])
    assert {a.model.removeprefix("ollama/") for a in ollama} == tags and len(tags) == 6
    for agent in ollama:
        tag = agent.model.removeprefix("ollama/")
        name = tag.removesuffix("-cloud").removesuffix(":cloud").replace(":", "-")
        assert agent.id == f"ollama-{name}"
        assert agent.harness == "opencode" and not is_local(agent)
        assert 1 <= agent.rating <= 10
    ids = {a.id for a in ollama}
    assert not ids & set(cfg.roles["developer"])
    others = {i for role, names in cfg.roles.items() if role != "developer" for i in names}
    assert not ids & others
    assert is_local(cfg.agent_for("developer"))
    assert cfg.agent_for("developer").model.removeprefix("lmstudio/") in set(
        config["provider"]["lmstudio"]["models"]
    )


def test_the_developers_thinking_is_read_from_opencodes_database(tmp_path):
    db = tmp_path / "opencode.db"
    con = sqlite3.connect(db)
    con.execute("create table part (id text, session_id text, time_created int, data text)")
    rows = [
        ("p2", "ses_1", 2, {"type": "reasoning", "text": "Then the CSP blocks it."}),
        ("p1", "ses_1", 1, {"type": "reasoning", "text": "First, read compose.js."}),
        ("p3", "ses_1", 3, {"type": "text", "text": "not thinking"}),
        ("p4", "ses_2", 1, {"type": "reasoning", "text": "another session"}),
    ]
    con.executemany(
        "insert into part values (?, ?, ?, ?)", [(i, s, t, json.dumps(d)) for i, s, t, d in rows]
    )
    con.commit()
    con.close()
    assert session_reasoning(db, "ses_1") == "First, read compose.js.\n\nThen the CSP blocks it."
    assert session_reasoning(tmp_path / "missing.db", "ses_1") == ""


def test_opencodes_summaries_are_found_by_their_message(tmp_path):
    db = tmp_path / "opencode.db"
    con = sqlite3.connect(db)
    con.execute("create table message (id text, session_id text, time_created int, data text)")
    rows: list[tuple[str, str, dict[str, object]]] = [
        ("m1", "s", {}),
        ("m2", "s", {"summary": True}),
        ("m3", "other", {"summary": True}),
    ]
    # a user's message holds a summary of another kind
    rows.append(("m4", "s", {"summary": {"diffs": []}}))
    con.executemany(
        "insert into message values (?, ?, 1, ?)", [(i, s, json.dumps(d)) for i, s, d in rows]
    )
    con.commit()
    con.close()
    assert session_summaries(db, "s") == {"m2"}
    assert session_summaries(tmp_path / "missing.db", "s") == frozenset()


# --- stuck attempts (f2-05) -----------------------------------------------------------------

# f1-13's first attempt ended in thousands of lines of this (thinking-1.md, 205 KB).
LOOPING = "I'll read the views first, then the templates.\n\n" + (
    "Building out the template structure... Building the template structure...\n" * 120
)
VARIED = "\n".join(
    f"Step {i}: read file {i * 7 % 13}, then check gate {i % 5} against test {i * 3}."
    for i in range(80)
)


def test_reasoning_made_of_one_short_phrase_repeated_is_repeating():
    assert repeating(LOOPING)
    assert repeating("OK, let me write the code now. " * 200)


def test_varied_or_short_reasoning_is_not_repeating():
    assert len(VARIED) > 4000 and not repeating(VARIED)
    assert not repeating("Building the template structure... " * 20)  # under ~4,000 characters
    assert not repeating("")


def _ticking(monkeypatch, frames: Sequence[tuple[float, list[str]]]):
    """`run_streaming` faked: at each (minute, new lines) frame the stream grows by its lines
    and a tick comes; it ends after the last frame unless a tick stops it. Returns the clock
    and the minutes of the ticks that came."""
    minute = [0.0]
    ticked: list[float] = []

    def run_streaming(cmd, cwd, timeout, out_path, on_tick=None, **kwargs):
        lines: list[str] = []
        for at, new in frames:
            minute[0] = at
            lines += new
            out_path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
            ticked.append(at)
            if on_tick is not None and on_tick():
                return "", None
        return "", 0

    monkeypatch.setattr(local_model, "run_streaming", run_streaming)
    return (lambda: minute[0] * 60), ticked


def _thinking(monkeypatch, text: str) -> None:
    monkeypatch.setattr(local_model, "session_reasoning", lambda db, session: text)


def _attempt(tmp_path: Path, clock):
    log = tmp_path / "logs" / "opencode-1.jsonl"
    return local_model.run_opencode(tmp_path, "m", "t", "p", 45 * 60, log, clock=clock)


def test_a_stream_with_no_edit_for_20_minutes_is_stopped(tmp_path, monkeypatch):
    """f1: 6 of 24 failed local attempts made no edit in 25-30 minutes; F93: 10 was too soon."""
    frames = [(m / 2, [_tool("read"), _step(100, 1)]) for m in range(1, 61)]
    clock, ticked = _ticking(monkeypatch, frames)
    _thinking(monkeypatch, VARIED)
    run = _attempt(tmp_path, clock)
    assert run.stopped == STOP_NO_EDIT == "stopped: no edit after 20 min"
    assert ticked[-1] == 20 and run.exit_code is None
    assert not run.timed_out  # stopped, not out of time
    assert f"--- {STOP_NO_EDIT} ---" in (tmp_path / "logs" / "opencode-1.jsonl").read_text()


def _quiet_after(minute: float):
    """Frames every half minute to 30: a read and a step each until `minute`, then nothing:
    a step is in hand."""
    return [
        (m / 2, [_tool("read"), _step(100, 1)] if m / 2 <= minute else []) for m in range(1, 61)
    ]


def test_a_step_in_hand_at_minute_20_is_not_waited_for(tmp_path, monkeypatch):
    """F338: none of the 7 attempts F208 let finish their step, until minute 35, made an edit."""
    clock, ticked = _ticking(monkeypatch, _quiet_after(19.5))
    _thinking(monkeypatch, VARIED)
    run = _attempt(tmp_path, clock)
    assert run.stopped == STOP_NO_EDIT and ticked[-1] == 20
    assert f"--- {STOP_NO_EDIT} ---" in (tmp_path / "logs" / "opencode-1.jsonl").read_text()


def test_a_stopped_attempt_leaves_its_thinking_beside_its_log(tmp_path, monkeypatch):
    clock, _ = _ticking(monkeypatch, _quiet_after(19.5))
    _thinking(monkeypatch, VARIED)
    run = local_model.run_opencode(
        tmp_path, "m", "t", "p", 45 * 60, tmp_path / "logs" / "opencode-2-3.jsonl", clock=clock
    )
    assert run.stopped == STOP_NO_EDIT
    assert (tmp_path / "logs" / "thinking-2-3.md").read_text() == VARIED + "\n"


def test_a_repeating_attempt_with_no_reasoning_found_writes_no_file_and_still_stops(
    tmp_path, monkeypatch
):
    clock, _ = _ticking(monkeypatch, [(0.5, [_step(100, 1)])])
    _thinking(monkeypatch, "")
    run = _attempt(tmp_path, clock)
    assert run.stopped == "" and not list((tmp_path / "logs").glob("thinking-*"))
    clock, _ = _ticking(monkeypatch, [(m / 2, [_step(100, 1)]) for m in range(1, 9)])
    _thinking(monkeypatch, LOOPING)
    assert _attempt(tmp_path, clock).stopped == STOP_REPEATING
    assert (tmp_path / "logs" / "thinking-1.md").read_text() == LOOPING + "\n"
    (tmp_path / "logs" / "thinking-1.md").unlink()
    clock, _ = _ticking(monkeypatch, _quiet_after(19.5))
    _thinking(monkeypatch, "")
    assert _attempt(tmp_path, clock).stopped == STOP_NO_EDIT
    assert not list((tmp_path / "logs").glob("thinking-*"))


def test_a_stream_whose_reasoning_repeats_one_phrase_is_stopped_within_one_tick(
    tmp_path, monkeypatch
):
    clock, ticked = _ticking(monkeypatch, [(m / 2, [_step(100, 1)]) for m in range(1, 10)])
    _thinking(monkeypatch, LOOPING)
    run = _attempt(tmp_path, clock)
    assert run.stopped == STOP_REPEATING == "stopped: repeating itself"
    assert ticked == [0.5]


def test_a_stream_that_edits_at_minute_19_runs_on(tmp_path, monkeypatch):
    frames = [(m / 2, [_tool("edit")] if m == 38 else [_step(100, 1)]) for m in range(1, 61)]
    clock, ticked = _ticking(monkeypatch, frames)
    _thinking(monkeypatch, VARIED)
    run = _attempt(tmp_path, clock)
    assert (run.stopped, run.exit_code, ticked[-1]) == ("", 0, 30)


def test_a_stopped_attempt_fails_with_its_reason(tmp_path, monkeypatch):
    _ticking(monkeypatch, [(0.5, [_step(100, 1)])])
    _thinking(monkeypatch, LOOPING)
    result = _run(CLOUD, tmp_path)  # a cloud agent's stop isn't a refusal either
    assert result.error == FAILURE and result.refusal is None and not result.transient
    assert result.text == STOP_REPEATING and not result.timed_out
    assert stop_reason(result) == STOP_REPEATING
    assert stop_reason(_run(LOCAL, tmp_path)) is not None
    _fake_stream(monkeypatch, [_step(100, 1)], code=None)
    assert stop_reason(_run(LOCAL, tmp_path)) is None  # a plain timeout


# --- an attempt that lost what it read (F338 D2) ---------------------------------------------


def _steps(*prompts: int, tool: str = "read") -> list[tuple[float, list[str]]]:
    """One frame a minute: a tool call and the step that sent ``prompts``' next prompt."""
    return [(n + 1, [_tool(tool), _step(p, 100)]) for n, p in enumerate(prompts)]


@pytest.mark.parametrize(
    ("prompts", "stopped_at"),
    [
        # f327-01: 83,751 is still 84% of the largest, so the step after it is the first under 80%
        ((15_334, 100_277, 83_751, 20_529, 60_054), 4),
        ((13_492, 49_726, 130_133, 23_797), 4),  # f194-01
        ((14_375, 104_180, 63_999, 60_000), 3),  # f199-05
    ],
)
def test_an_attempt_that_lost_what_it_read_is_stopped_at_that_step(
    tmp_path, monkeypatch, prompts, stopped_at
):
    clock, ticked = _ticking(monkeypatch, _steps(*prompts))
    _thinking(monkeypatch, VARIED)
    run = _attempt(tmp_path, clock)
    assert run.stopped == STOP_LOST == "stopped: lost what it read"
    assert ticked[-1] == stopped_at and run.exit_code is None and not run.timed_out
    assert f"--- {STOP_LOST} ---" in (tmp_path / "logs" / "opencode-1.jsonl").read_text()
    assert (tmp_path / "logs" / "thinking-1.md").read_text() == VARIED + "\n"


def _said(prompt: int, message: str) -> str:
    step = json.loads(_step(prompt, 1))
    step["part"]["messageID"] = message
    return json.dumps(step)


def test_opencode_summarising_is_no_lost_reading(tmp_path, monkeypatch):
    """The 2026-12-30 bench's own numbers: 105k, its summary's step at 39k, then 38k (ADR 70)."""
    frames = [
        (1, [_tool("read"), _said(105_000, "m1")]),
        (2, [_said(39_000, "m2")]),
        (3, [_said(28_000, "m3")]),
    ]
    _thinking(monkeypatch, VARIED)
    clock, _ = _ticking(monkeypatch, frames)
    assert _attempt(tmp_path, clock).stopped == STOP_LOST
    monkeypatch.setattr(local_model, "session_summaries", lambda db, session: {"m2"})
    clock, _ = _ticking(monkeypatch, frames)
    assert _attempt(tmp_path, clock).stopped == ""


def test_a_drop_long_after_a_summary_is_still_a_lost_reading(tmp_path, monkeypatch):
    monkeypatch.setattr(local_model, "session_summaries", lambda db, session: {"m2"})
    _thinking(monkeypatch, VARIED)
    said = [(105_000, "m1"), (39_000, "m2"), (90_000, "m3"), (30_000, "m4")]
    clock, ticked = _ticking(monkeypatch, [(n, [_said(*s)]) for n, s in enumerate(said, 1)])
    assert _attempt(tmp_path, clock).stopped == STOP_LOST
    assert ticked[-1] == 4


def test_a_lost_reading_stop_is_one_of_the_stop_reasons(tmp_path, monkeypatch):
    _ticking(monkeypatch, _steps(100_000, 20_000))
    _thinking(monkeypatch, VARIED)
    assert stop_reason(_run(LOCAL, tmp_path)) == STOP_LOST


@pytest.mark.parametrize(
    "frames",
    [
        _steps(100_000, 20_000, tool="edit"),
        [(1, [_tool("read"), _step(100_000, 1)]), (2, [_tool("edit")]), (3, [_step(20_000, 1)])],
        _steps(15_000, 50_000, 90_000, 130_000),
        _steps(100_000, 80_000),  # not under 80%
        _steps(100_000, 0),  # a step with no count says nothing
    ],
    ids=["edited", "edited-before-the-cut", "only-grows", "at-80-percent", "no-count"],
)
def test_an_attempt_that_edited_or_kept_its_reading_runs_on(tmp_path, monkeypatch, frames):
    clock, _ = _ticking(monkeypatch, frames)
    _thinking(monkeypatch, VARIED)
    run = _attempt(tmp_path, clock)
    assert (run.stopped, run.exit_code) == ("", 0)


def test_a_cached_prompt_is_not_a_lost_one(tmp_path, monkeypatch):
    """A provider that caches sends a small ``input``: the whole prompt is what counts
    (f1-18's probe: 6,536, then 1,259 with 6,608 read from the cache)."""
    clock, _ = _ticking(monkeypatch, [(1, PROBE.read_text(encoding="utf-8").splitlines())])
    _thinking(monkeypatch, VARIED)
    assert _attempt(tmp_path, clock).stopped == ""


# --- a stopped attempt's conversation carried on (F420 D7) ------------------------------------


def _resumed(tmp_path: Path, clock):
    log = tmp_path / "logs" / "opencode-1-2.jsonl"
    return local_model.run_opencode(
        tmp_path, "m", "t", "go on", 45 * 60, log, clock=clock, resume="ses_1"
    )


def test_a_jobs_session_is_carried_on_with_its_prompt(tmp_path, monkeypatch):
    commands = _fake_stream(monkeypatch, [_tool("edit"), _step(100, 1)])
    _thinking(monkeypatch, "")
    spec = replace(_spec(), resume="ses_1")
    result = local_model.ADAPTER.run(LOCAL, spec, tmp_path, tmp_path / "logs" / "oc.jsonl", NOW)
    assert commands == [
        ["opencode", "run", "--format", "json", "-m", "lmstudio/m", "--session", "ses_1", "Do it."]
    ]
    assert result.ok and result.session_id == "ses_1"


def test_a_resumed_attempt_isnt_judged_by_what_it_thought_before_the_stop(tmp_path, monkeypatch):
    """OpenCode's database gives the whole session's thinking: only the new part counts, for
    the stop and for the file kept beside the log."""
    said = [LOOPING]
    monkeypatch.setattr(local_model, "session_reasoning", lambda db, session: said[0])
    frames = [(m / 2, [_step(100_000, 1)]) for m in range(1, 9)]
    clock, _ = _ticking(monkeypatch, frames)
    assert _resumed(tmp_path, clock).stopped == ""

    def thinks_on(db: Path, session: str) -> str:
        said.append(LOOPING)
        return LOOPING if len(said) == 2 else f"{LOOPING}\n\n{LOOPING}"  # the first: before it runs

    said.clear()
    said.append("")
    monkeypatch.setattr(local_model, "session_reasoning", thinks_on)
    clock, _ = _ticking(monkeypatch, frames)
    assert _resumed(tmp_path, clock).stopped == STOP_REPEATING
    assert (tmp_path / "logs" / "thinking-1-2.md").read_text().strip() == LOOPING.strip()


def test_a_resumed_attempt_whose_prompt_shrinks_goes_on(tmp_path, monkeypatch):
    """It starts with its room nearly full, and its edits before the stop aren't in this stream."""
    _thinking(monkeypatch, VARIED)
    clock, _ = _ticking(monkeypatch, _steps(120_000, 20_000, 40_000))
    assert _resumed(tmp_path, clock).stopped == ""
    clock, _ = _ticking(monkeypatch, _steps(120_000, 20_000, 40_000))
    assert _attempt(tmp_path, clock).stopped == STOP_LOST


def test_a_resumed_attempt_has_the_whole_no_edit_limit_again(tmp_path, monkeypatch):
    """Re-reading its whole context is no stall before minute 20, as for a new attempt."""
    _thinking(monkeypatch, VARIED)
    clock, ticked = _ticking(monkeypatch, [(m / 2, []) for m in range(1, 61)])
    assert _resumed(tmp_path, clock).stopped == STOP_NO_EDIT
    assert ticked[-1] == 20


@pytest.mark.parametrize(
    ("lines", "stderr", "code", "lost"),
    [
        ([], "Error: Session not found", 1, True),  # OpenCode 1.18.32's own words, no stream
        ([_step(100, 1)], "boom", 1, False),  # it had carried on: a failure like any other
        ([], "", None, False),  # out of time
        ([_step(100, 1)], "", 0, False),
    ],
    ids=["no-session", "after-a-step", "timeout", "fine"],
)
def test_a_session_that_ends_in_an_error_before_any_step_cannot_be_resumed(
    tmp_path, monkeypatch, lines, stderr, code, lost
):
    _fake_stream(monkeypatch, lines, stderr=stderr, code=code)
    assert cannot_resume(_run(LOCAL, tmp_path)) is lost


def test_an_attempt_stopped_as_stuck_before_any_step_was_resumed(tmp_path, monkeypatch):
    _ticking(monkeypatch, [(21, [])])
    _thinking(monkeypatch, "")
    monkeypatch.setattr(local_model, "NO_EDIT_AFTER", 0.0)
    result = _run(LOCAL, tmp_path)
    assert result.num_turns == 0 and stop_reason(result) == STOP_NO_EDIT
    assert not cannot_resume(result)


def _read(path: Path | str, total: int | None, status: str = "completed", **window: int) -> str:
    metadata = {} if total is None else {"display": {"type": "file", "totalLines": total}}
    state = {"status": status, "input": {"filePath": str(path), **window}, "metadata": metadata}
    return json.dumps({"type": "tool_use", "part": {"tool": "read", "state": state}})


def test_whole_reads_names_each_long_file_read_whole_once_with_its_length(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "long.py").write_text("x = 1\n" * 1212)
    (repo / "cut.css").write_text("a {}\n" * 1904)  # a capped read says only where it stopped
    outside = tmp_path / "elsewhere.py"
    outside.write_text("x\n")
    lines = [
        _read(repo / "long.py", 1212),
        _read(repo / "cut.css", 692),
        _read(repo / "long.py", 1212),
        _read(repo / "gone.py", 500),
        _read(outside, 900),  # not the repo's: its length is what the read said
        _read(repo / "short.py", 400),
        _read(repo / "from.py", 900, offset=200),
        _read(repo / "first.py", 900, limit=200),
        _read(repo / "failed.py", 900, status="error"),
        _read(repo / "folder", None),
        _tool("read"),
    ]
    assert whole_reads(lines, repo) == [
        ("long.py", 1212),
        ("cut.css", 1904),
        ("gone.py", 500),
        (str(outside), 900),
    ]


def test_the_runs_config_has_the_factorys_context_and_a_projects_additions(tmp_path):
    """ADR 41 item 2: a project needs no opencode.json; what it adds lives in its dot folder."""
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "project.md").write_text("# Ours\n")
    plain = json.loads(opencode_config(tmp_path))
    assert str(tmp_path / ".softfield" / "project.md") in plain["instructions"]
    assert plain["instructions"][0].endswith("runner/instructions/rules.md")
    assert plain["permission"]["bash"]["softfield check-all*"] == "allow"
    assert plain["permission"]["bash"]["*"] == "deny"
    assert "msgfmt *" not in plain["permission"]["bash"]
    (tmp_path / ".softfield" / "opencode.json").write_text(
        json.dumps({"permission": {"bash": {"msgfmt *": "allow"}}})
    )
    added = json.loads(opencode_config(tmp_path))
    assert added["permission"]["bash"]["msgfmt *"] == "allow"
    assert added["permission"]["bash"]["softfield check-all*"] == "allow"
    assert "provider" in added


def _another_machine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A project on a machine that isn't the author's: its own local models and address."""
    machine = tmp_path / "factory.toml"
    machine.write_text(
        """
[local_model]
base_url = "http://192.168.1.20:8080"
model = "mistralai/devstral-small"
[claude]
reserve = 0.3
usage_limit_backoff_min = 900
usage_limit_backoff_max = 18000
[agents.local-devstral]
harness = "opencode"
model = "lmstudio/mistralai/devstral-small"
rating = 5
[agents.ollama-qwen]
harness = "opencode"
model = "ollama/qwen3:8b"
rating = 4
[agents.ollama-gemma4-31b]
harness = "opencode"
model = "ollama/gemma4:31b-cloud"
rating = 5
[agents.elsewhere]
harness = "opencode"
model = "openrouter/some/model"
rating = 5
[agents.claude-sonnet]
harness = "claude"
model = "sonnet"
rating = 7
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(machine))
    repo = tmp_path / "repo"
    (repo / ".softfield").mkdir(parents=True)
    (repo / ".softfield" / "project.toml").write_text(
        """
[caps]
max_attempts = 3
directions_per_task = 1
escalations_per_task = 2
checkpoint_every = 2
review_rounds = 3
default_max_diff = 1000
[timeouts]
warmup = 1
opencode = 1
claude = 1
gate = 1
""",
        encoding="utf-8",
    )
    return repo


def _base_providers() -> dict[str, Any]:
    path = REPO / "runner" / "templates" / "opencode.json"
    providers: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))["provider"]
    return providers


def test_every_opencode_agents_model_is_declared_under_its_provider(tmp_path, monkeypatch):
    """F204 D6: a model the base settings don't list isn't known to OpenCode."""
    repo = _another_machine(tmp_path, monkeypatch)
    providers = json.loads(opencode_config(repo))["provider"]
    base = _base_providers()
    assert providers["lmstudio"]["models"]["mistralai/devstral-small"]["tool_call"] is True
    assert providers["ollama"]["models"]["qwen3:8b"]["tool_call"] is True
    assert providers["openrouter"]["models"]["some/model"]["tool_call"] is True
    listed = "gemma4:31b-cloud"
    assert providers["ollama"]["models"][listed] == base["ollama"]["models"][listed]
    assert "sonnet" not in json.dumps(providers)  # not an `opencode` agent


def test_the_agents_run_tells_opencode_its_context_and_thinking(tmp_path):
    """ADR 70: with its limit OpenCode summarises in time; without one it never does."""

    def model(agent: Agent, context: int | None) -> dict[str, Any]:
        config = json.loads(opencode_config(tmp_path, agent, context))
        found: dict[str, Any] = config["provider"]["lmstudio"]["models"]["m"]
        return found

    assert model(LOCAL, 131_072)["limit"] == {"context": 131_072, "output": 16_384}
    assert "limit" not in model(LOCAL, None) and "options" not in model(LOCAL, None)
    assert model(replace(LOCAL, effort="low"), None)["options"] == {"reasoningEffort": "low"}
    assert model(replace(LOCAL, effort="off"), None)["options"] == {"reasoningEffort": "none"}


def test_a_jobs_context_reaches_opencode(tmp_path, monkeypatch):
    seen: dict[str, Any] = {}

    def fake(*args: Any, config: str, **live: Any) -> OpencodeRun:
        seen.update(json.loads(config))
        return OpencodeRun(exit_code=0, duration_s=1.0, tokens=TokenTotals())

    monkeypatch.setattr(local_model, "run_opencode", fake)
    spec = replace(_spec(), context=50_000)
    adapter_for("opencode").run(LOCAL, spec, tmp_path, tmp_path / "log", NOW)
    assert seen["provider"]["lmstudio"]["models"]["m"]["limit"]["context"] == 50_000


def test_settings_an_attempt_broke_never_stop_the_next(tmp_path):
    """Its own gates say so; the run's config falls back on the machine's (2026-12-30)."""
    folder = tmp_path / ".softfield"
    folder.mkdir()
    (folder / "project.toml").write_text("[checks\n")
    (folder / "opencode.json").write_text("{broken")
    assert json.loads(opencode_config(tmp_path))["provider"]["lmstudio"]["options"]["baseURL"]


def test_lm_studios_address_is_the_machines(tmp_path, monkeypatch):
    repo = _another_machine(tmp_path, monkeypatch)
    providers = json.loads(opencode_config(repo))["provider"]
    assert providers["lmstudio"]["options"]["baseURL"] == "http://192.168.1.20:8080/v1"
    assert providers["ollama"]["options"] == _base_providers()["ollama"]["options"]


def test_a_projects_own_opencode_json_wins_over_the_machines(tmp_path, monkeypatch):
    repo = _another_machine(tmp_path, monkeypatch)
    own = {
        "options": {"baseURL": "http://project:1/v1"},
        "models": {"mistralai/devstral-small": {"tool_call": False}},
    }
    (repo / ".softfield" / "opencode.json").write_text(json.dumps({"provider": {"lmstudio": own}}))
    lmstudio = json.loads(opencode_config(repo))["provider"]["lmstudio"]
    assert lmstudio["options"]["baseURL"] == "http://project:1/v1"
    assert lmstudio["models"]["mistralai/devstral-small"]["tool_call"] is False


def test_a_projects_toml_moves_the_address_as_it_does_for_the_warmup(tmp_path, monkeypatch):
    repo = _another_machine(tmp_path, monkeypatch)
    with (repo / ".softfield" / "project.toml").open("a", encoding="utf-8") as toml:
        toml.write('[local_model]\nbase_url = "http://project:2"\n')
    providers = json.loads(opencode_config(repo))["provider"]
    assert providers["lmstudio"]["options"]["baseURL"] == "http://project:2/v1"
    assert load_config(repo).lm_base_url == "http://project:2"


def test_the_example_machine_leaves_the_providers_as_they_were(machine):
    assert json.loads(opencode_config(REPO))["provider"] == _base_providers()


def test_opencode_runs_with_that_config_in_its_environment(tmp_path, monkeypatch):
    from runner import local_model

    seen = {}

    def fake(cmd, repo, timeout, log_path, tick, clock, env, stdin):
        seen.update(env)
        log_path.write_text("")
        return "", 0

    monkeypatch.setattr(local_model, "run_streaming", fake)
    local_model.run_opencode(tmp_path, "m", "t", "p", 60, tmp_path / "log")
    assert json.loads(seen["OPENCODE_CONFIG_CONTENT"]) == json.loads(opencode_config(tmp_path))
