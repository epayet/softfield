"""Headless pi runs, the ``pi`` harness's adapter (ADR 70): a developer's other program, beside
OpenCode, for a local or cloud model.

pi has no permissions of its own, so every run loads the factory's extension
(``templates/pi.js``): it refuses what OpenCode's permissions refuse, and streams the events
`runner.local_model` reads, so an attempt is watched, stopped and judged the same way.
The factory's pi keeps its settings and conversations in a folder of its own, never the owner's
``~/.pi``.
"""

import json
import os
import subprocess
import time
from collections.abc import Callable, Iterable
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from shutil import which
from typing import Any

from runner.agents import Agent, JobResult, JobSpec, refused_command
from runner.config import HOME
from runner.local_model import (
    NO_THINKING,
    OUTPUT_ROOM,
    TokenTotals,
    events,
    job_result,
    opencode_config,
    project_config,
    thinking_path,
    watch,
)
from runner.prompts import developer_instructions
from runner.tools import command as program

EXTENSION = Path(__file__).parent / "templates" / "pi.js"
# Under a folder the bench's sandbox lets a run write to (`sandbox.TOOL_DIRS`)
AGENT_DIR = Path.home() / ".local" / "state" / "softfield" / "pi"
SESSIONS_KEPT = 30 * 86_400  # seconds: a conversation is only carried on after a skip
DEFAULT_EFFORT = "high"
READ_TOOLS = ("read", "grep", "find", "ls")
WRITE_TOOLS = ("bash", "edit", "write")
SEARCH_PROGRAMS = (("rg",), ("fd", "fdfind"))  # what its grep and find run, by any of the names


def _provider(repo: Path, agent: Agent, context: int | None) -> dict[str, Any]:
    """pi's `models.json` entry for the agent's model, at the address OpenCode's config gives
    its provider. With no ``context``, pi's own default."""
    provider, _, name = agent.model.partition("/")
    address = json.loads(opencode_config(repo))["provider"][provider]["options"]["baseURL"]
    levels = {"off": NO_THINKING, "low": "low", "medium": "medium", "high": "high"}
    model: dict[str, Any] = {
        "id": name,
        "reasoning": True,
        "thinkingLevelMap": {**levels, "minimal": None, "xhigh": "xhigh"},
        "maxTokens": 2 * OUTPUT_ROOM,
    }
    if context:
        model["contextWindow"] = context
    return {
        "baseUrl": address,
        "api": "openai-completions",
        "apiKey": "none",
        "compat": {
            "supportsDeveloperRole": False,
            "supportsReasoningEffort": True,
            "supportsStore": False,
            "maxTokensField": "max_tokens",
        },
        "models": [model],
    }


def write_settings(folder: Path, repo: Path, agent: Agent, context: int | None) -> None:
    """The run's models and settings, read once as pi starts; each file replaced whole."""
    provider = agent.model.partition("/")[0]
    files = {
        "models.json": {"providers": {provider: _provider(repo, agent, context)}},
        "settings.json": {"compaction": {"enabled": True, "reserveTokens": OUTPUT_ROOM}},
    }
    folder.mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        new = folder / f"{name}.{os.getpid()}"
        new.write_text(json.dumps(content), encoding="utf-8")
        new.replace(folder / name)


def _allowed(repo: Path, commands: Iterable[str]) -> list[str]:
    """The command prefixes a run may use: the job's, and those the project's own
    `.softfield/opencode.json` allows, so one file says it for both programs."""
    found = list(commands)
    permission = project_config(repo).get("permission")
    bash = permission.get("bash") if isinstance(permission, dict) else None
    rules = bash.items() if isinstance(bash, dict) else ()
    found += [p.rstrip("* ") for p, rule in rules if rule == "allow" and p.rstrip("* ")]
    return [c for c in dict.fromkeys(found) if not refused_command(c)]


def _has_search(folder: Path) -> bool:
    return all(
        any((folder / "bin" / name).is_file() or which(name) for name in names)
        for names in SEARCH_PROGRAMS
    )


def _forget_old_sessions(folder: Path, now: float) -> None:
    """Housekeeping: whatever goes wrong here never costs an attempt."""
    for path in folder.rglob("*.jsonl"):
        with suppress(OSError):
            if now - path.stat().st_mtime > SESSIONS_KEPT:
                path.unlink()


def command(agent: Agent, spec: JobSpec, repo: Path, folder: Path) -> list[str]:
    """`pi` in one go: the factory's extension, tools and guides, and nothing of the machine's
    or the project's own (extensions, skills, MCP servers)."""
    tools = READ_TOOLS if spec.read_only else (*READ_TOOLS, *WRITE_TOOLS)
    cmd = [*program("pi"), "--print", "--no-extensions", "--extension", str(EXTENSION)]
    cmd += ["--no-skills", "--no-prompt-templates", "--no-mcp", "--no-approve"]
    cmd += ["--session-dir", str(folder / "sessions"), "--tools", ",".join(tools)]
    cmd += ["--model", agent.model, "--thinking", agent.effort or DEFAULT_EFFORT]
    if spec.resume:
        cmd += ["--session", spec.resume]
    for guide in developer_instructions(HOME, repo):
        cmd += ["--append-system-prompt", guide]
    return [*cmd, "--", spec.whole_prompt]


def thinking(lines: Iterable[str]) -> str:
    """The model's thinking so far, from the extension's events: one step's pieces joined."""
    steps: dict[object, str] = {}
    for event in events(lines):
        if event.get("type") == "reasoning":
            part = event.get("part") or {}
            step = part.get("messageID")
            steps[step] = steps.get(step, "") + str(part.get("text") or "")
    return "\n\n".join(t for text in steps.values() if (t := text.strip()))


class PiAdapter:
    """A `JobSpec` as a `pi` run on the agent's model. ``on_progress`` gets the tokens so far."""

    def run(
        self,
        agent: Agent,
        spec: JobSpec,
        repo: Path,
        log_path: Path,
        now: datetime,
        on_progress: Callable[[TokenTotals], None] | None = None,
    ) -> JobResult:
        write_settings(AGENT_DIR, repo, agent, spec.context)
        _forget_old_sessions(AGENT_DIR / "sessions", time.time())
        env = {
            **os.environ,
            "PI_CODING_AGENT_DIR": str(AGENT_DIR),
            "SOFTFIELD_COMMANDS": json.dumps(_allowed(repo, spec.commands)),
        }
        if _has_search(AGENT_DIR):
            env["PI_OFFLINE"] = "1"
        else:  # its first run here downloads the two programs it searches with
            env.pop("PI_OFFLINE", None)
        run = watch(
            command(agent, spec, repo, AGENT_DIR),
            repo,
            spec.timeout,
            log_path,
            env,
            thinking,
            on_progress=on_progress,
            writable=spec.writable,
            resumed=spec.resume is not None,
            stdin=subprocess.DEVNULL,
        )
        if thought := thinking(log_path.read_text(encoding="utf-8", errors="replace").splitlines()):
            thinking_path(log_path).write_text(thought + "\n", encoding="utf-8")
        return job_result(run, agent, now)


ADAPTER = PiAdapter()
