"""The pi harness (ADR 70): its settings, its command, its extension's limits and its log."""

import json
import os
import stat
import subprocess
import time
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from playwright._impl._driver import compute_driver_executable

from runner import pi, sandbox
from runner.agents import Agent, JobSpec, adapter_for, is_local, log_suffix
from runner.local_model import STOP_LOST, parse_events, stream_facts, stuck, whole_reads

QWEN = Agent("local-q", "pi", "lmstudio/qwen/q4", 5)
SPEC = JobSpec("developer", "Do it.", 60, edit=("**",), commands=("uv run pytest",), context=99_000)
NOW = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)


@pytest.fixture
def folder(tmp_path, monkeypatch) -> Path:
    """pi's own folder, somewhere else than the machine's."""
    home: Path = tmp_path / "pi-home"
    monkeypatch.setattr(pi, "AGENT_DIR", home)
    return home


def _event(kind: str, **part: Any) -> str:
    return json.dumps({"type": kind, "sessionID": "s1", "part": part})


def _step(prompt: int) -> str:
    return _event("step_finish", tokens={"input": prompt, "output": 1})


def _fake_pi(tmp_path: Path, monkeypatch, body: str) -> None:
    program = tmp_path / "bin" / "pi"
    program.parent.mkdir()
    program.write_text("#!/bin/sh\n" + body)
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("PATH", f"{program.parent}:{os.environ['PATH']}")


# --- its settings and its command -----------------------------------------------------------


def test_the_pi_harness_names_its_adapter_and_logs_events():
    assert adapter_for("pi") is pi.ADAPTER
    assert is_local(QWEN) and log_suffix(QWEN) == ".jsonl"


def test_its_settings_say_the_model_its_address_and_the_context_loaded(tmp_path):
    pi.write_settings(tmp_path, tmp_path, QWEN, 99_000)
    provider = json.loads((tmp_path / "models.json").read_text())["providers"]["lmstudio"]
    [model] = provider["models"]
    assert provider["baseUrl"] == "http://127.0.0.1:1234/v1"
    assert (model["id"], model["contextWindow"]) == ("qwen/q4", 99_000)
    compaction = json.loads((tmp_path / "settings.json").read_text())["compaction"]
    assert compaction == {"enabled": True, "reserveTokens": 16_384}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["models.json", "settings.json"]


def test_an_unknown_context_is_left_to_pi(tmp_path):
    pi.write_settings(tmp_path, tmp_path, QWEN, None)
    [model] = json.loads((tmp_path / "models.json").read_text())["providers"]["lmstudio"]["models"]
    assert "contextWindow" not in model


@pytest.mark.parametrize(("effort", "said"), [("", "high"), ("low", "low"), ("off", "off")])
def test_its_command_thinks_as_hard_as_the_agent_says(tmp_path, effort, said):
    cmd = pi.command(replace(QWEN, effort=effort), SPEC, tmp_path, tmp_path / "home")
    assert cmd[cmd.index("--thinking") + 1] == said
    assert cmd[cmd.index("--model") + 1] == "lmstudio/qwen/q4"
    assert cmd[-2:] == ["--", "Do it."] and "--session" not in cmd


def test_its_command_loads_only_the_factorys_extension_and_guides(tmp_path):
    cmd = pi.command(QWEN, SPEC, tmp_path, tmp_path / "home")
    assert {"--no-extensions", "--no-skills", "--no-mcp", "--no-approve"} <= set(cmd)
    assert cmd[cmd.index("--extension") + 1] == str(pi.EXTENSION) and pi.EXTENSION.is_file()
    guides = [cmd[i + 1] for i, word in enumerate(cmd) if word == "--append-system-prompt"]
    assert any(g.endswith("runner/instructions/rules.md") for g in guides)


def test_a_read_only_job_gets_no_tool_that_writes(tmp_path):
    cmd = pi.command(QWEN, replace(SPEC, edit=()), tmp_path, tmp_path)
    assert cmd[cmd.index("--tools") + 1] == "read,grep,find,ls"


def test_a_projects_opencode_json_allows_the_same_commands_in_pi(tmp_path):
    own = tmp_path / ".softfield" / "opencode.json"
    own.parent.mkdir()
    rules = {"uv run mypy*": "allow", "npx vitest *": "allow", "rm*": "deny", "git log*": "allow"}
    own.write_text(json.dumps({"permission": {"bash": rules}}))
    allowed = pi._allowed(tmp_path, ("uv run pytest", "uv run mypy"))
    assert allowed == ["uv run pytest", "uv run mypy", "npx vitest"]  # never git


# --- its run --------------------------------------------------------------------------------


def test_a_run_gives_its_session_tokens_and_thinking(tmp_path, monkeypatch, folder):
    said = "\n".join(
        [
            _event("reasoning", messageID=1, text="First, re"),
            _event("reasoning", messageID=1, text="ad it."),
            _step(900),
            _event("tool_use", tool="edit", state={"status": "completed"}),
            _event("reasoning", messageID=2, text="Then test."),
            _step(1_200),
        ]
    )
    (tmp_path / "said").write_text(said + "\n")
    keep = f'echo "$SOFTFIELD_COMMANDS" > {tmp_path}/env; echo "$PWD" >> {tmp_path}/env'
    _fake_pi(tmp_path, monkeypatch, f"{keep}\ncat {tmp_path}/said\n")
    log = tmp_path / "logs" / "pi-2-3.jsonl"
    result = pi.ADAPTER.run(QWEN, SPEC, tmp_path, log, NOW)
    assert (result.ok, result.session_id, result.num_turns) == (True, "s1", 2)
    assert (result.edits, result.peak_context, result.model) == (1, 1_200, QWEN.model)
    thought = (tmp_path / "logs" / "thinking-2-3.md").read_text()
    assert thought == "First, read it.\n\nThen test.\n"
    commands, cwd = (tmp_path / "env").read_text().splitlines()
    assert json.loads(commands) == ["uv run pytest"] and cwd == str(tmp_path)
    assert (folder / "models.json").is_file()


def test_an_error_of_pis_fails_the_run_with_its_words(tmp_path, monkeypatch, folder):
    _fake_pi(tmp_path, monkeypatch, "echo 'No session found' >&2; exit 1\n")
    result = pi.ADAPTER.run(
        QWEN, replace(SPEC, resume="gone"), tmp_path, tmp_path / "l" / "pi-1.jsonl", NOW
    )
    assert (result.ok, result.text, result.num_turns) == (False, "No session found", 0)


def test_its_folder_is_one_a_sandboxed_run_may_write(tmp_path):
    assert any(pi.AGENT_DIR.is_relative_to(allowed) for allowed in sandbox.TOOL_DIRS)


def test_old_conversations_go_and_recent_ones_stay(tmp_path):
    now = time.time()
    for name, age in (("old", 31), ("new", 29)):
        path = tmp_path / "repo" / f"{name}.jsonl"
        path.parent.mkdir(exist_ok=True)
        path.write_text("{}")
        os.utime(path, (now - age * 86_400,) * 2)
    pi._forget_old_sessions(tmp_path, now)
    assert [p.name for p in tmp_path.rglob("*.jsonl")] == ["new.jsonl"]
    pi._forget_old_sessions(tmp_path / "none", now)  # nothing there: nothing breaks


def test_a_summary_isnt_a_loss_but_a_drop_after_it_is():
    """pi's stream says when it summarised (ADR 70)."""
    read = [_event("tool_use", tool="read"), _step(100_000)]
    summary = [_event("compaction"), _step(20_000)]
    assert stuck([*read, *summary], "", 60) == ""
    assert stuck([*read, _step(20_000)], "", 60) == STOP_LOST
    assert stuck([*read, *summary, _step(5_000)], "", 60) == STOP_LOST


# --- the extension --------------------------------------------------------------------------


def _extension(expression: str) -> Any:
    """``expression`` in Node (Playwright's own), with the extension's functions as ``x``."""
    code = (
        f"import * as x from {json.dumps(pi.EXTENSION.as_uri())};"
        f"process.stdout.write(JSON.stringify({expression}));"
    )
    node = compute_driver_executable()[0]
    done = subprocess.run(
        [str(node), "--input-type=module", "-e", code], capture_output=True, text=True, check=True
    )
    return json.loads(done.stdout)


def test_only_the_jobs_commands_run_one_at_a_time():
    ok = ["uv run pytest", "uv run pytest -q tests/a.py -k 'x'", " softfield check-all --fix "]
    refused = [
        "",
        "ls",
        "git status",
        "uv run pytester",
        "uv run python -c 1",
        "uv run pytest && rm x",
        "uv run pytest | tail",
        "uv run pytest > out",
        "uv run pytest; ls",
        "uv run pytest $(ls)",
        "uv run pytest `ls`",
        "uv run pytest\nls",
        "uv run pytest & ls",
    ]
    said = _extension(
        f"{json.dumps(ok + refused)}.map((command) =>"
        " x.refusal('bash', {command}, '/', ['uv run pytest', 'softfield check-all']))"
    )
    assert said[: len(ok)] == [""] * len(ok)
    assert all(s.startswith("Refused:") for s in said[len(ok) :])


def test_no_file_outside_the_repository_nor_gits_own(tmp_path):
    root, outside = tmp_path / "repo", tmp_path / "repo-other"
    for path in (root / ".git", root / "src", outside):
        path.mkdir(parents=True)
    (outside / "secret").write_text("x")
    (root / "link").symlink_to(outside)
    ok = [
        ["read", {"path": "src/a.py"}],
        ["write", {"path": f"{root}/src/new/deep.py"}],
        ["ls", {}],
        ["read", {"path": "@src/a.py"}],
        ["read", {"path": ".git/HEAD"}],
        ["edit", {"path": ".gitignore"}],
    ]
    refused = [
        ["read", {"path": "../repo-other/secret"}],
        ["read", {"path": f"{outside}/secret"}],
        ["read", {"path": "link/secret"}],
        ["write", {"path": "link/new"}],
        ["read", {"path": "~/.bashrc"}],
        ["read", {"path": "@~/.bashrc"}],
        ["read", {"path": "file:///etc/passwd"}],
        ["grep", {"path": "..", "pattern": "x"}],
        ["write", {"path": ".git/hooks/pre-commit"}],
        ["edit", {"path": "src/../.git/config"}],
        ["fetch", {"url": "https://example.com"}],
    ]
    said = _extension(
        f"{json.dumps(ok + refused)}.map(([tool, input]) =>"
        f" x.refusal(tool, input, {json.dumps(str(root))}, []))"
    )
    assert said[: len(ok)] == [""] * len(ok)
    assert all(s.startswith("Refused:") for s in said[len(ok) :])


def test_the_extensions_events_read_as_opencodes(tmp_path):
    """A whole conversation, played to the extension: its log says what OpenCode's would."""
    (tmp_path / "long.py").write_text("x = 1\n" * 500)
    play = """
      const on = {}; x.default({on: (name, f) => { on[name] = f; }});
      const usage = {input: 90, output: 30, reasoning: 20, cacheRead: 10};
      const message = {role: "assistant", stopReason: "toolUse", usage,
        content: [{type: "text", text: "Hi"}]};
      const call = (toolName, args, isError, text) => {
        const event = {toolName, toolCallId: "1", input: {...args}};
        on.tool_execution_start({...event, args});
        const blocked = on.tool_call(event);
        const result = {content: [{type: "text", text: blocked?.reason ?? text}]};
        on.tool_execution_end({...event, result, isError: isError || !!blocked});
        return event.input.timeout;
      };
      on.session_start({}, {sessionManager: {getSessionId: () => "s9"}});
      on.message_start({message: {role: "user"}});
      on.message_start({message});
      on.message_update({assistantMessageEvent: {type: "thinking_delta", delta: "Hmm"}});
      on.message_end({message});
      const timeout = call("bash", {command: "uv run pytest", timeout: 5}, true, "1 failed");
      call("bash", {command: "ls"}, false, "");
      call("read", {path: "long.py"}, false, "x = 1");
      call("edit", {path: "long.py", edits: []}, false, "ok");
      on.session_compact({});
      if (timeout !== 1200) throw new Error("timeout " + timeout);
    """
    code = f"import * as x from {json.dumps(pi.EXTENSION.as_uri())};{play}"
    done = subprocess.run(
        [str(compute_driver_executable()[0]), "--input-type=module", "-e", code],
        capture_output=True,
        text=True,
        check=True,
        cwd=tmp_path,
        env={**os.environ, "SOFTFIELD_COMMANDS": '["uv run pytest"]'},
    )
    lines = done.stdout.splitlines()
    facts, tokens = stream_facts(lines), parse_events(lines)
    assert (facts.session_id, facts.refused, facts.edits) == (
        "s9",
        1,
        1,
    )  # a red test isn't refused
    assert (tokens.input, tokens.output, tokens.reasoning, tokens.peak) == (90, 10, 20, 100)
    assert whole_reads(lines, tmp_path) == [("long.py", 500)]
    assert pi.thinking(lines) == "Hmm"
    assert json.loads(lines[-1])["type"] == "compaction"
