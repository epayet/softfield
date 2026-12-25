"""`softfield config` (F204 D12): this computer's settings in plain words and where each one
lives, and ``config edit``, which opens their file and checks it afterwards.

The notifications' address is a secret (whoever has the topic reads them): it is only ever
said to be on or off, and a project's ``[notify]``, which nothing reads, is never listed.
"""

import json
import os
import shlex
import subprocess
import tomllib
from pathlib import Path
from typing import Any

from runner import config, setup

_JOBS = {
    "developer": "writes the code of a ticket",
    "last-attempt": "takes a ticket that failed twice",
    "checkpoint": "reads the latest work in the middle of a milestone",
    "escalation": "rescues a ticket nobody could finish",
    "lead-ticket": "does the tickets kept for the lead",
    "review": "reviews a finished milestone",
    "narrative": "tells the story of a session",
    "planner": "plans with you and answers your messages",
}
_PROGRAMS = {"claude": "Claude Code", "opencode": "OpenCode", "copilot": "Copilot"}
_OPINIONS = {
    "owner.md": "How to work with you",
    "engineering.md": "Your taste in code",
    "known-range.md": "What the developers can manage",
}
# The tables that are this computer's: a project's keys there go over them
_MACHINE_TABLES = ("local_model", "agents", "roles", "claude", "metrics", "backup", "bench")
_NEVER_REPLACED = ("project", "notify", "projects")  # the project's own, or read from here only
_NO_FILE = "softfield: there is no settings file at {} yet: run `softfield setup`"


def _agent(cfg: config.Config, agent_id: str) -> str:
    agent = cfg.agents[agent_id]
    return f"{agent_id} ({_PROGRAMS.get(agent.harness, agent.harness)}, {agent.model})"


def _computer(cfg: config.Config) -> list[str]:
    lines = ["", "Who does each kind of job, in order of preference"]
    for role, ids in cfg.roles.items():
        who = ", then ".join(_agent(cfg, i) for i in ids) or "nobody"
        lines.append(f"  {_JOBS.get(role, role)}: {who}")
    lines.append("")
    if cfg.lm_model:
        lines.append(f"Local model: {cfg.lm_model} at {cfg.lm_base_url}")
    backup = cfg.backup or config.Backup()
    notifications = "on" if config.machine_ntfy() else "off"
    return [
        *lines,
        f"Claude kept back: {cfg.claude_reserve:.0%} of the week for planning, reviews and"
        f" rescues, {cfg.five_hour_reserve:.0%} of the 5-hour allowance for you",
        f"Database: {cfg.metrics_db}",
        f"Its copies: {backup.dir}, {backup.keep} kept, one every {backup.every_hours:g} hours",
        f"Notifications on your phone: {notifications}",
    ]


def _opinions() -> list[str]:
    lines = ["", "Opinions the factory's agents read"]
    for path in sorted((config.INSTRUCTIONS / "author").glob("*.md")):
        mine = config.author_override(path.name)
        said = f"yours, {mine}" if mine.is_file() else f"the author's; write your own in {mine}"
        lines.append(f"  {_OPINIONS.get(path.name, path.name)}: {said}")
    return lines


def _toml(value: Any) -> str:
    """A value as the file writes it, near enough."""
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key} = {_toml(v)}" for key, v in value.items()) + "}"
    return json.dumps(value, ensure_ascii=False, default=str)


def _project(repo: Path, machine: Path) -> tuple[list[str], bool]:
    """The project's two files and what its settings replace; False when they don't load."""
    toml = repo / config.PROJECT_TOML
    lines = [
        "",
        "This project",
        f"  Its settings: {toml}",
        f"  Its own rules: {repo / config.PROJECT_MD}",
    ]
    try:
        theirs = tomllib.loads(toml.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [*lines, f"{toml} doesn't load ({exc}): correct it"], False
    ours = tomllib.loads(machine.read_text(encoding="utf-8"))
    replaced = [
        f"  [{name}] {key} = {_toml(value)}"
        for name, table in theirs.items()
        if name not in _NEVER_REPLACED and isinstance(table, dict)
        for key, value in table.items()
        if name in _MACHINE_TABLES or key in ours.get(name, {})
    ]
    if not replaced:
        return [*lines, "  It replaces none of this computer's settings."], True
    return [*lines, "  Here it replaces this computer's settings with:", *replaced], True


def show(repo: Path | None) -> int:
    """`softfield config`; ``repo``: the project this folder is in, if any."""
    machine = config.machine_file()
    if not machine.is_file():
        print(_NO_FILE.format(machine))
        return 1
    finding = setup.settings_finding()
    if not finding.ok:
        print(f"softfield: {finding.what}")
        return 1
    print(f"This computer's settings: {finding.what}")
    lines = [*_computer(setup.machine_config()), *_opinions()]
    loads = True
    if repo is not None:
        found, loads = _project(repo, machine)
        lines += found
    print("\n".join(lines))
    print("\nTo change this computer's settings: `softfield config edit`.")
    return 0 if loads else 1


def edit() -> int:
    """`softfield config edit`: the machine's file in ``$VISUAL``, else ``$EDITOR``, then
    whether it loads. What was typed stays either way."""
    machine = config.machine_file()
    if not machine.is_file():
        print(_NO_FILE.format(machine))
        return 1
    editor = os.environ.get("VISUAL") or os.environ.get("EDITOR")
    if not editor:
        print(f"Your settings are in {machine}: open it in any editor.")
        return 0
    try:
        # The owner's own editor, as a list of words: never through a shell
        subprocess.run([*shlex.split(editor), str(machine)], check=False)
    except (OSError, ValueError) as exc:
        print(f"softfield: {editor} didn't start ({exc}). Your settings are in {machine}.")
        return 1
    finding = setup.settings_finding()
    if not finding.ok:
        print(f"softfield: {finding.what}")
        return 1
    print(f"{finding.what}: the factory uses it from its next start.")
    return 0
