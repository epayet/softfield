"""A project's app on Docker Compose (ADR 46, F239 D1 to D4): ``[run]``, and `runner/stacks.py`
on recorded ``docker compose`` output. No test runs Docker: ``_docker`` is replaced."""

import contextlib
import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from runner import config, stacks
from runner.config import ConfigError, Run, project_run
from runner.stacks import Result, Stack
from tests.runner.conftest import git

RUN = '[run]\nservice = "web"\n'


def _project(repo: Path, toml: str) -> Path:
    (repo / ".softfield").mkdir(exist_ok=True)
    (repo / ".softfield" / "project.toml").write_text(toml, encoding="utf-8")
    return repo


@pytest.fixture
def share(tmp_path: Path, monkeypatch) -> Path:
    """Where the checkouts, the data and the results live: a folder of the test's own."""
    folder = tmp_path / "share"
    monkeypatch.setattr(stacks, "SHARE", folder)
    return folder


@pytest.fixture
def app(tmp_path: Path) -> Path:
    """A project with a stack, on main, with one commit."""
    repo = tmp_path / "Coaster Ranker"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "t@example.com")
    git(repo, "config", "user.name", "Test")
    _project(repo, '[project]\nname = "coaster-ranker"\n\n' + RUN)
    (repo / "compose.yaml").write_text("services:\n  web:\n    image: app\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "one")
    return repo


class Docker:
    """``_docker`` replaced: records each call and answers from a script, by command."""

    def __init__(self, answers: dict[str, Result] | None = None) -> None:
        self.calls: list[tuple[list[str], Path, dict[str, str]]] = []
        self.answers = answers or {}

    def __call__(self, args, cwd, env, log=None) -> Result:
        self.calls.append((list(args), Path(cwd), dict(env)))
        for word, answer in self.answers.items():
            if word in args:
                return _streamed(answer, log)
        return Result(0, "", "")


def _streamed(answer: Result, log: Path | None) -> Result:
    """What the real ``_docker`` does with a log: both streams end up in it."""
    if log is not None:
        with log.open("a", encoding="utf-8") as out:
            out.write(f"{answer.out}\n{answer.err}\n".lstrip("\n"))
    return answer


@pytest.fixture
def docker(monkeypatch) -> Docker:
    fake = Docker()
    monkeypatch.setattr(stacks, "_docker", fake)
    return fake


def _ps(*containers: dict[str, Any]) -> Result:
    """``ps --format json`` as Compose v2.21 and later print it: one object a line."""
    return Result(0, "\n".join(json.dumps(c) for c in containers) + "\n", "")


def _container(
    service="web", state="running", health="", code=0, port=8123, **more
) -> dict[str, Any]:
    publishers = [
        {"URL": "0.0.0.0", "TargetPort": 8000, "PublishedPort": port, "Protocol": "tcp"},
        {"URL": "::", "TargetPort": 8000, "PublishedPort": port, "Protocol": "tcp"},
    ]
    return {
        "ID": f"id-{service}",
        "Name": f"coaster-ranker-{service}-1",
        "Service": service,
        "State": state,
        "Health": health,
        "ExitCode": code,
        "Status": more.pop("status", state),
        "CreatedAt": "2026-11-12 09:00:00 +0100 CET",
        "Publishers": publishers if port else [],
        **more,
    }


# --- [run] ----------------------------------------------------------------------------


def test_project_run_is_none_without_a_run_table(tmp_path):
    assert project_run(tmp_path) is None  # no project.toml at all
    assert project_run(_project(tmp_path, '[project]\nname = "x"\n')) is None


def test_project_run_defaults_its_path_to_the_root(tmp_path):
    assert project_run(_project(tmp_path, RUN)) == Run(service="web", path="/")
    found = project_run(_project(tmp_path, '[run]\nservice = "app"\npath = "/home"\n'))
    assert found == Run(service="app", path="/home")


@pytest.mark.parametrize(
    "toml", ['[run]\npath = "/"\n', "run = 3\n", '[run]\nservice = ""\n', "[run\n"]
)
def test_project_run_without_a_service_is_a_config_error(tmp_path, toml):
    with pytest.raises(ConfigError):
        project_run(_project(tmp_path, toml))


# --- stack_for ------------------------------------------------------------------------


def test_stack_for_reads_run_and_the_projects_name(app, share):
    stack = stacks.stack_for(app)
    assert stack == Stack(project="coaster-ranker", repo=app, service="web", path="/")
    assert stack.checkout == share / "run" / "coaster-ranker"
    assert stack.data == share / "data" / "coaster-ranker"
    assert stack.result_file == share / "run" / "coaster-ranker.json"


def test_stack_for_is_none_without_run(app):
    _project(app, '[project]\nname = "coaster-ranker"\n')
    assert stacks.stack_for(app) is None


def test_stack_for_is_none_for_softfield_itself(app, monkeypatch, tmp_path):
    """Softfield runs from ``live``, a checkout of its own repo: never a stack, even with
    ``[run]`` (ADR 46 item 8)."""
    live = tmp_path / "live"
    git(app, "worktree", "add", "-q", "--detach", str(live), "main")
    monkeypatch.setattr(config, "HOME", live)
    assert stacks.stack_for(app) is None
    monkeypatch.setattr(config, "HOME", app)
    assert stacks.stack_for(app) is None


def test_a_project_name_never_leaves_the_run_folder(tmp_path, share):
    """The name becomes a folder and Compose's project: nothing in it climbs out (isolation)."""
    repo = _project(tmp_path, '[project]\nname = "../../Etc Passwd"\n\n' + RUN)
    stack = stacks.stack_for(repo)
    assert stack is not None
    assert stack.project == "etc-passwd"
    assert stack.checkout.parent == share / "run"


# --- state ----------------------------------------------------------------------------


@pytest.fixture
def stack(app, share) -> Stack:
    found = stacks.stack_for(app)
    assert found is not None
    return found


@pytest.mark.parametrize(
    ("containers", "word"),
    [
        ((), "stopped"),
        ((_container(),), "running"),
        ((_container(health="healthy"), _container("db", port=0)), "running"),
        ((_container(state="created"),), "starting"),
        ((_container(health="starting"),), "starting"),
        ((_container(state="restarting"),), "starting"),  # inspect: restarted 3 times
        ((_container(state="exited", code=1),), "crashed"),
        ((_container(), _container("db", state="exited", code=2, port=0)), "crashed"),
        ((_container(health="unhealthy"),), "crashed"),
        ((_container(state="exited", code=0), _container("db", "exited", code=143)), "stopped"),
    ],
)
def test_state_words_come_out_of_ps(stack, docker, containers, word):
    docker.answers = {"ps": _ps(*containers), "inspect": Result(0, "3\n", "")}
    assert stacks.state(stack).word == word


def test_state_reads_ps_printed_as_one_array(stack, docker):
    """Compose before 2.21 prints one JSON array."""
    docker.answers = {"ps": Result(0, json.dumps([_container()]), "")}
    assert stacks.state(stack).word == "running"


def test_state_gives_the_main_services_published_port(stack, docker):
    docker.answers = {"ps": _ps(_container("db", port=5432), _container(port=8142))}
    found = stacks.state(stack)
    assert (found.word, found.url_port) == ("running", 8142)


def test_a_crash_says_which_container_and_how(stack, docker):
    status = "Exited (3) 2 minutes ago"
    docker.answers = {"ps": _ps(_container(state="exited", code=3, status=status))}
    found = stacks.state(stack)
    assert found.word == "crashed"
    assert "coaster-ranker-web-1" in found.detail and status in found.detail


def test_restarts_are_counted_by_inspecting_the_container(stack, docker):
    """``ps`` doesn't say how often Docker restarted it; ``inspect`` of its id does."""
    docker.answers = {
        "ps": _ps(_container(state="restarting")),
        "inspect": Result(0, "7\n", ""),
    }
    assert stacks.state(stack).word == "crashed"
    assert docker.calls[-1][0] == ["inspect", "--format", "{{.RestartCount}}", "id-web"]


def _checkout(stack: Stack) -> str:
    stack.checkout.parent.mkdir(parents=True, exist_ok=True)
    git(stack.repo, "worktree", "add", "-q", "--detach", str(stack.checkout), "main")
    return git(stack.checkout, "rev-parse", "HEAD").strip()


def _result(stack: Stack, commit: str, ok: bool) -> None:
    record = {"commit": commit, "ok": ok, "at": "2026-11-12T09:30:00", "tail": "build: no"}
    stack.result_file.write_text(json.dumps(record), encoding="utf-8")


def test_a_failed_update_of_the_checkouts_commit_wins_over_the_containers(stack, docker):
    commit = _checkout(stack)
    _result(stack, commit, ok=False)
    docker.answers = {"ps": _ps(_container())}
    found = stacks.state(stack)
    assert found.word == "update failed"
    assert "build: no" in found.detail
    assert found.since == "2026-11-12T09:30:00"
    assert found.url_port == 8123  # the old containers still serve


def test_a_failed_update_carries_the_commit_it_failed_on(stack, docker):
    commit = _checkout(stack)
    docker.answers = {"ps": _ps(_container())}
    assert stacks.state(stack).commit == ""
    _result(stack, commit, ok=False)
    assert stacks.state(stack).commit == commit


def test_services_are_the_names_compose_prints(stack, docker):
    docker.answers = {"--services": Result(0, "web\ndb\n\n", "")}
    assert stacks.services(stack) == ["web", "db"]
    args = docker.calls[-1][0]
    assert args[:3] == ["compose", "-p", stack.project]
    assert args[3:] == ["config", "--services"]


def test_services_are_empty_when_docker_fails(stack, docker):
    docker.answers = {"--services": Result(1, "", "no such file")}
    assert stacks.services(stack) == []


def test_services_drop_anything_that_is_not_a_service_name(stack, docker):
    docker.answers = {"--services": Result(0, "web\n--since=0\nweb db\n../x\n", "")}
    assert stacks.services(stack) == ["web"]


def test_an_old_or_good_update_result_says_nothing(stack, docker):
    commit = _checkout(stack)
    docker.answers = {"ps": _ps(_container())}
    _result(stack, "0" * 40, ok=False)
    assert stacks.state(stack).word == "running"
    _result(stack, commit, ok=True)
    assert stacks.state(stack).word == "running"


@pytest.mark.parametrize(
    "answer",
    [
        Result(127, "", "docker is not installed on this machine"),
        Result(1, "", "permission denied while trying to connect to the Docker daemon socket"),
    ],
)
def test_docker_missing_or_refused_is_a_state_not_an_exception(stack, docker, answer):
    docker.answers = {"ps": answer}
    found = stacks.state(stack)
    assert found.word == "no docker"
    assert answer.err in found.detail


def test_the_real_docker_missing_is_a_result(monkeypatch, tmp_path):
    """``_docker`` itself turns a missing binary into a result, so `state` can say so."""

    def missing(*args, **kwargs):
        raise FileNotFoundError("docker")

    monkeypatch.setattr(subprocess, "run", missing)
    found = stacks._docker(["compose", "version"], tmp_path, {})
    assert found.code != 0 and "not installed" in found.err


# --- start, stop, logs ----------------------------------------------------------------


def test_start_makes_the_checkout_at_main_then_brings_the_stack_up(stack, docker):
    main = git(stack.repo, "rev-parse", "main").strip()
    stacks.start(stack)
    assert git(stack.checkout, "rev-parse", "HEAD").strip() == main
    assert git(stack.checkout, "branch", "--show-current").strip() == ""  # detached
    assert stack.data.is_dir()
    [(args, cwd, env)] = [call for call in docker.calls if call[0][0] == "compose"]
    assert args == ["compose", "-p", "coaster-ranker", "up", "-d", "--build"]
    assert cwd == stack.checkout
    assert env["APP_DATA"] == str(stack.data)


def test_an_app_on_master_starts_from_it_and_follows_it(stack, docker):
    """F121 D1: the checkout is the project's main branch's."""
    git(stack.repo, "branch", "-m", "master")
    _project(stack.repo, '[project]\nname = "coaster-ranker"\nmain = "master"\n\n' + RUN)
    git(stack.repo, "commit", "-qam", "on master")
    stacks.start(stack)
    first = git(stack.repo, "rev-parse", "master").strip()
    assert git(stack.checkout, "rev-parse", "HEAD").strip() == first
    docker.answers = {"ps": _ps(_container())}
    git(stack.repo, "commit", "-q", "--allow-empty", "-m", "two")
    assert stacks.follow_main(stack) is True
    moved = git(stack.repo, "rev-parse", "master").strip()
    assert git(stack.checkout, "rev-parse", "HEAD").strip() == moved != first


def test_start_keeps_an_existing_checkout(stack, docker):
    _checkout(stack)
    git(stack.repo, "commit", "-q", "--allow-empty", "-m", "two")
    before = git(stack.checkout, "rev-parse", "HEAD")
    stacks.start(stack)
    assert git(stack.checkout, "rev-parse", "HEAD") == before  # following main is f239-02's


def test_every_compose_call_carries_the_project_and_its_data(stack, docker):
    docker.answers = {"ps": _ps(_container())}
    stacks.start(stack)
    stacks.state(stack)
    stacks.logs(stack)
    stacks.logs(stack, service="db", lines=30)
    stacks.stop(stack)
    compose = [call for call in docker.calls if call[0][0] == "compose"]
    assert len(compose) == 5
    for args, cwd, env in compose:
        assert args[:3] == ["compose", "-p", "coaster-ranker"]
        assert cwd == stack.checkout
        assert env["APP_DATA"] == str(stack.data)
    assert [c[0][3:] for c in compose] == [
        ["up", "-d", "--build"],
        ["ps", "--all", "--format", "json"],
        ["logs", "--no-color", "--tail", "200"],
        ["logs", "--no-color", "--tail", "30", "db"],
        ["stop"],
    ]


def test_a_failed_compose_command_is_a_plain_error(stack, docker):
    docker.answers = {"up": Result(1, "", "line one\nservice web: build failed")}
    with pytest.raises(stacks.StackError, match="build failed"):
        stacks.start(stack)


def test_logs_give_the_output_or_the_error(stack, docker):
    docker.answers = {"logs": Result(0, "web-1  | hello\n", "")}
    assert stacks.logs(stack) == "web-1  | hello\n"
    docker.answers = {"logs": Result(1, "", "no such service: nope")}
    assert "no such service" in stacks.logs(stack, service="nope")


@pytest.mark.parametrize("service", ["-f", "--since=0", "web db", "", "../x"])
def test_logs_take_a_service_name_only(stack, docker, service):
    """The logs page passes ``?service=`` on: it never becomes an option (isolation)."""
    with pytest.raises(ValueError, match="not a service name"):
        stacks.logs(stack, service=service)
    assert docker.calls == []


def test_the_lines_asked_for_stay_a_number_in_bounds(stack, docker):
    stacks.logs(stack, lines=10**9)
    stacks.logs(stack, lines=-5)
    assert [c[0][-1] for c in docker.calls] == [str(stacks.MAX_LINES), "1"]


def test_a_held_lock_gives_up_with_a_plain_error(stack, docker, monkeypatch):
    """The runner and the dashboard never run two Compose commands at once on one project."""
    monkeypatch.setattr(stacks, "LOCK_WAIT", 0.2)
    with stacks._locked(stack), pytest.raises(stacks.StackError, match="busy"):
        stacks.stop(stack)
    assert docker.calls == []
    stacks.stop(stack)  # free again
    assert docker.calls[-1][0][-1] == "stop"


# --- follow main ------------------------------------------------------------------------


def _moves_main(stack: Stack, name: str = "two") -> str:
    git(stack.repo, "commit", "-q", "--allow-empty", "-m", name)
    return git(stack.repo, "rev-parse", "main").strip()


def _ups(docker: Docker) -> list[list[str]]:
    return [args for args, _, _ in docker.calls if "up" in args]


def _record(stack: Stack) -> dict[str, Any]:
    record: dict[str, Any] = json.loads(stack.result_file.read_text(encoding="utf-8"))
    return record


def test_main_moving_moves_a_running_checkout_and_rebuilds_once(stack, docker):
    _checkout(stack)
    docker.answers = {"ps": _ps(_container())}
    main = _moves_main(stack)
    assert stacks.follow_main(stack) is True
    assert git(stack.checkout, "rev-parse", "HEAD").strip() == main
    assert _ups(docker) == [["compose", "-p", "coaster-ranker", "up", "-d", "--build"]]
    assert _record(stack)["ok"] is True and _record(stack)["commit"] == main
    assert stacks.follow_main(stack) is False  # already at main: nothing more
    assert len(_ups(docker)) == 1


def test_a_failed_build_says_update_failed_with_the_tail_while_old_containers_answer(stack, docker):
    _checkout(stack)
    lines = "\n".join(f"step {n}" for n in range(60))
    docker.answers = {"--build": Result(1, lines, "boom"), "ps": _ps(_container())}
    main = _moves_main(stack)
    stacks.follow_main(stack)  # never raises
    record = _record(stack)
    assert record["ok"] is False and record["commit"] == main
    assert record["tail"].splitlines()[-1] == "boom"
    assert len(record["tail"].splitlines()) <= 40
    found = stacks.state(stack)
    assert found.word == "update failed" and found.url_port == 8123


def test_a_rebuild_copies_the_data_and_keeps_three_copies(stack, docker):
    _checkout(stack)
    docker.answers = {"ps": _ps(_container())}
    stack.data.mkdir(parents=True)
    (stack.data / "db.sqlite").write_text("rows", encoding="utf-8")
    mains = []
    for name in ("two", "three", "four", "five"):
        mains.append(_moves_main(stack, name))
        stacks.follow_main(stack)
    copies = sorted(p.name for p in stack.data.parent.glob("coaster-ranker.before-*"))
    assert copies == sorted(f"coaster-ranker.before-{m[:12]}" for m in mains[1:])
    newest = stack.data.parent / f"coaster-ranker.before-{mains[-1][:12]}"
    assert (newest / "db.sqlite").read_text(encoding="utf-8") == "rows"


def test_a_failed_copy_never_calls_up(stack, docker, monkeypatch):
    _checkout(stack)
    docker.answers = {"ps": _ps(_container())}

    def broken(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(shutil, "copytree", broken)
    main = _moves_main(stack)
    stacks.follow_main(stack)
    assert _ups(docker) == []
    record = _record(stack)
    assert record["ok"] is False and "disk full" in record["tail"] and record["commit"] == main


def test_a_stopped_apps_checkout_follows_main_and_nothing_starts(stack, docker):
    _checkout(stack)
    docker.answers = {"ps": _ps()}
    main = _moves_main(stack)
    assert stacks.follow_main(stack) is True
    assert git(stack.checkout, "rev-parse", "HEAD").strip() == main
    assert _ups(docker) == []
    assert not stack.result_file.exists()


def test_a_stopped_app_after_a_failed_update_says_stopped(stack, docker):
    """Stop is how the owner clears a failed update: it leaves Needs you (f239-07)."""
    commit = _checkout(stack)
    _result(stack, commit, ok=False)
    docker.answers = {"ps": _ps(_container(state="exited", code=0))}
    assert stacks.state(stack).word == "stopped"


def test_a_start_after_a_failed_update_builds_and_clears_it(stack, docker):
    """Run builds main's image (a stopped app's checkout moved without one), and a start that
    works is main's good result."""
    commit = _checkout(stack)
    _result(stack, commit, ok=False)
    stacks.start(stack)
    assert _ups(docker) == [["compose", "-p", "coaster-ranker", "up", "-d", "--build"]]
    assert _record(stack)["ok"] is True and _record(stack)["commit"] == commit
    docker.answers = {"ps": _ps(_container())}
    assert stacks.state(stack).word == "running"


def test_without_a_checkout_follow_main_leaves_it_to_start(stack, docker):
    _moves_main(stack)
    assert stacks.follow_main(stack) is False
    assert not stack.checkout.exists() and docker.calls == []


def test_the_runner_leaves_projects_without_run_and_softfield_alone(app, share, docker):
    from runner import loop

    (app / ".softfield" / "project.toml").write_text('[project]\nname = "x"\n', encoding="utf-8")
    loop._follow_main(app)
    assert docker.calls == []
    assert stacks.stack_for(app) is None


def test_the_runners_follow_never_raises(app, share, monkeypatch):
    from runner import loop

    def broken(repo):
        raise RuntimeError("bad toml")

    monkeypatch.setattr(stacks, "stack_for", broken)
    loop._follow_main(app)


# --- what the app is doing (F284 D1 to D5) ------------------------------------------------

DEAD_PID = 999_999_999


def _doing_record(stack: Stack, doing: str, pid: int | None = None, commit: str = "") -> None:
    stack.doing_file.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "doing": doing,
        "since": "2026-11-23T10:00:00+01:00",
        "pid": os.getpid() if pid is None else pid,
        "commit": commit,
    }
    stack.doing_file.write_text(json.dumps(record), encoding="utf-8")


class Watching(Docker):
    """Also keeps the record as it is while ``up`` or ``stop`` runs."""

    def __init__(self, stack: Stack, answers: dict[str, Result] | None = None) -> None:
        super().__init__(answers)
        self.stack = stack
        self.seen: list[dict[str, Any]] = []

    def __call__(self, args, cwd, env, log=None) -> Result:
        if "up" in args or "stop" in args:
            self.seen.append(json.loads(self.stack.doing_file.read_text(encoding="utf-8")))
        return super().__call__(args, cwd, env, log)


def test_the_records_paths_sit_beside_the_lock(stack, share):
    assert stack.doing_file == share / "run" / "coaster-ranker.doing.json"
    assert stack.build_log == share / "run" / "coaster-ranker.build.log"


@pytest.mark.parametrize(
    ("doing", "word"), [("start", "starting"), ("stop", "stopping"), ("update", "updating")]
)
def test_a_live_record_wins_over_ps_and_is_busy(stack, docker, doing, word):
    docker.answers = {"ps": _ps(_container(state="exited", code=1))}
    _doing_record(stack, doing, commit="a1b2c3d")
    found = stacks.state(stack)
    assert (found.word, found.busy) == (word, True)
    assert found.since == "2026-11-23T10:00:00+01:00"
    assert found.commit == "a1b2c3d"


def test_a_busy_start_says_the_builds_last_line(stack, docker):
    _doing_record(stack, "start")
    stack.build_log.write_text("#1 one\n#2 two\n\n", encoding="utf-8")
    assert stacks.state(stack).detail == "#2 two"
    _doing_record(stack, "stop")
    assert stacks.state(stack).detail == ""  # a stop builds nothing


def test_an_updating_app_keeps_its_port(stack, docker):
    docker.answers = {"ps": _ps(_container(port=8142))}
    _doing_record(stack, "update")
    assert stacks.state(stack).url_port == 8142


@pytest.mark.parametrize("pid", [DEAD_PID, 0, -1])
def test_a_dead_commands_record_counts_as_absent(stack, docker, pid):
    docker.answers = {"ps": _ps(_container())}
    _doing_record(stack, "start", pid=pid)
    found = stacks.state(stack)
    assert (found.word, found.busy) == ("running", False)


@pytest.mark.parametrize("text", ["", "{", "[]", '{"doing": "dance", "pid": 1}'])
def test_an_unreadable_record_counts_as_absent(stack, docker, text):
    stack.doing_file.parent.mkdir(parents=True)
    stack.doing_file.write_text(text, encoding="utf-8")
    assert stacks.state(stack).word == "stopped"


def test_a_container_in_its_health_check_is_starting_not_busy(stack, docker):
    docker.answers = {"ps": _ps(_container(health="starting"))}
    found = stacks.state(stack)
    assert (found.word, found.busy) == ("starting", False)


@pytest.mark.parametrize("command", ["start", "stop"])
@pytest.mark.parametrize("code", [0, 1])
def test_a_command_writes_what_it_is_doing_and_removes_it(stack, monkeypatch, command, code):
    main = git(stack.repo, "rev-parse", "--short", "main").strip()
    fake = Watching(stack, {"up": Result(code, "", "no"), "stop": Result(code, "", "no")})
    monkeypatch.setattr(stacks, "_docker", fake)
    with contextlib.suppress(stacks.StackError):
        getattr(stacks, command)(stack)
    [seen] = fake.seen
    assert (seen["doing"], seen["pid"], seen["commit"]) == (command, os.getpid(), main)
    assert datetime.fromisoformat(seen["since"]).tzinfo is not None
    assert not stack.doing_file.exists()


@pytest.mark.parametrize("code", [0, 1])
def test_following_main_writes_update_while_it_rebuilds(stack, monkeypatch, code):
    _checkout(stack)
    fake = Watching(stack, {"up": Result(code, "built", ""), "ps": _ps(_container())})
    monkeypatch.setattr(stacks, "_docker", fake)
    _moves_main(stack)
    short = git(stack.repo, "rev-parse", "--short", "main").strip()
    assert stacks.follow_main(stack) is True
    [seen] = fake.seen
    assert (seen["doing"], seen["commit"]) == ("update", short)
    assert not stack.doing_file.exists()
    assert "built" in stacks.build_lines(stack)


def test_a_failed_start_keeps_its_tail_in_the_result_file(stack, docker):
    lines = "\n".join(f"step {n}" for n in range(60))
    docker.answers = {"up": Result(1, lines, "boom")}
    with pytest.raises(stacks.StackError, match="boom"):
        stacks.start(stack)
    record = _record(stack)
    assert record["ok"] is False
    assert record["commit"] == git(stack.checkout, "rev-parse", "HEAD").strip()
    assert record["tail"].splitlines()[-1] == "boom"
    assert len(record["tail"].splitlines()) <= 40


def test_build_lines_are_the_end_of_the_last_starts_output(stack, docker):
    assert stacks.build_lines(stack) == ""
    docker.answers = {"up": Result(0, "old build", "")}
    stacks.start(stack)
    docker.answers = {"up": Result(0, "\n".join(f"step {n}" for n in range(60)), "")}
    stacks.start(stack)
    assert stacks.build_lines(stack).splitlines() == [f"step {n}" for n in range(20, 60)]
    assert stacks.build_lines(stack, lines=2) == "step 58\nstep 59"
    assert "old build" not in stack.build_log.read_text(encoding="utf-8")


def test_build_lines_read_a_long_log_and_odd_bytes(stack):
    stack.build_log.parent.mkdir(parents=True)
    stack.build_log.write_bytes(b"x" * 500_000 + b"\n\xff\nlast\n")
    assert stacks.build_lines(stack, lines=1) == "last"
    assert len(stacks.build_lines(stack)) < 100_000


def test_the_real_docker_streams_both_outputs_into_the_log(monkeypatch, tmp_path):
    asked: dict[str, Any] = {}

    def run(cmd, **kwargs):
        asked.update(kwargs)
        kwargs["stdout"].write(b"#1 building\n")
        return subprocess.CompletedProcess(cmd, 1)

    monkeypatch.setattr(subprocess, "run", run)
    log = tmp_path / "build.log"
    found = stacks._docker(["compose", "up"], tmp_path, {}, log)
    assert asked["stderr"] == subprocess.STDOUT
    assert asked["timeout"] == stacks.DOCKER_TIMEOUT
    assert found == Result(1, "#1 building\n", "")
    assert log.read_text(encoding="utf-8") == "#1 building\n"


def test_a_build_over_its_time_is_a_result(monkeypatch, tmp_path):
    def run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])

    monkeypatch.setattr(subprocess, "run", run)
    found = stacks._docker(["compose", "up"], tmp_path, {}, tmp_path / "build.log")
    assert found.code == 124 and "took over" in found.err


# --- begin and the module's own entry -------------------------------------------------------


class Child:
    def __init__(self, pid: int = DEAD_PID, code: int | None = 0) -> None:
        self.pid = pid
        self.code = code

    def poll(self) -> int | None:
        return self.code


@pytest.fixture
def launched(monkeypatch) -> list[tuple[list[str], Path | None]]:
    """``_launch`` replaced: records each command, starts nothing."""
    calls: list[tuple[list[str], Path | None]] = []

    def fake(args, out):
        calls.append((list(args), out))
        return Child()

    monkeypatch.setattr(stacks, "_launch", fake)
    return calls


@pytest.mark.parametrize("doing", ["start", "stop"])
def test_begin_launches_this_pythons_own_entry(stack, docker, launched, doing):
    stacks.begin(stack, doing)
    [(args, out)] = launched
    assert args == [sys.executable, "-P", "-m", "runner.stacks", doing, str(stack.repo)]
    assert out == (stack.build_log if doing == "start" else None)
    assert docker.calls == []


@pytest.mark.parametrize("doing", ["update", "down", ""])
def test_begin_takes_start_or_stop_only(stack, launched, doing):
    with pytest.raises(ValueError, match="start or stop"):
        stacks.begin(stack, doing)
    assert launched == []


def test_begin_returns_once_the_child_has_written_its_record(stack, monkeypatch):
    monkeypatch.setattr(stacks, "LAUNCH_WAIT", 30.0)

    def fake(args, out):
        _doing_record(stack, "start")
        return Child(pid=os.getpid(), code=None)  # still running

    monkeypatch.setattr(stacks, "_launch", fake)
    began = time.monotonic()
    stacks.begin(stack, "start")
    assert time.monotonic() - began < 5


def test_a_launch_that_fails_is_a_plain_error(stack, monkeypatch):
    def broken(args, out):
        raise OSError("no more processes")

    monkeypatch.setattr(stacks, "_launch", broken)
    with pytest.raises(stacks.StackError, match="no more processes"):
        stacks.begin(stack, "start")


def test_the_child_gets_a_session_of_its_own(monkeypatch, tmp_path):
    """A dashboard reload must not end a start (D1)."""
    asked: dict[str, Any] = {}

    class Fake(Child):
        def __init__(self, args, **kwargs) -> None:
            super().__init__()
            asked.update(kwargs, args=args)

        def wait(self) -> int:
            return 0

    monkeypatch.setattr(subprocess, "Popen", Fake)
    out = tmp_path / "new" / "build.log"
    stacks._launch(["python", "x"], out)
    assert asked["start_new_session"] is True
    assert asked["stdin"] == subprocess.DEVNULL
    assert asked["stdout"].name == str(out)
    assert asked["stderr"] == subprocess.STDOUT
    assert not asked.get("shell")


@pytest.mark.parametrize(("doing", "verb"), [("start", "up"), ("stop", "stop")])
def test_the_entry_runs_the_command_on_the_projects_stack(stack, docker, doing, verb):
    assert stacks.main([doing, str(stack.repo)]) == 0
    assert [c[0][3] for c in docker.calls if c[0][0] == "compose"] == [verb]


@pytest.mark.parametrize("doing", ["start", "stop"])
def test_the_entry_ends_at_once_when_another_command_holds_the_lock(
    stack, docker, monkeypatch, capsys, doing
):
    monkeypatch.setattr(stacks, "PRESS_WAIT", 0.2)
    with stacks._locked(stack):
        _doing_record(stack, "start")
        began = time.monotonic()
        assert stacks.main([doing, str(stack.repo)]) == 0
        assert time.monotonic() - began < 5
        assert stack.doing_file.exists()  # the holder's record is left alone
    assert docker.calls == []
    assert capsys.readouterr().out == ""  # nothing into the holder's build log


@pytest.mark.parametrize("argv", [[], ["start"], ["down", "REPO"], ["start", "REPO", "-v"]])
def test_the_entry_refuses_anything_else(stack, docker, argv):
    """Only the two fixed commands, on one project (isolation)."""
    assert stacks.main([str(stack.repo) if a == "REPO" else a for a in argv]) == 2
    assert docker.calls == []


def test_the_entry_leaves_softfield_alone(stack, docker, monkeypatch):
    monkeypatch.setattr(config, "HOME", stack.repo)
    assert stacks.main(["start", str(stack.repo)]) == 2
    assert docker.calls == []


def test_the_entry_says_why_a_command_failed(stack, docker, capsys):
    docker.answers = {"up": Result(1, "", "port is already allocated")}
    assert stacks.main(["start", str(stack.repo)]) == 1
    assert "port is already allocated" in capsys.readouterr().out


# --- the disk after a build (F344 D1 to D4) -----------------------------------------------

IMAGES = ["image", "prune", "-f", "--filter", "label=com.docker.compose.project=coaster-ranker"]
CACHE = ["builder", "prune", "-f", "--max-used-space", "10GB"]
HELP = ["builder", "prune", "--help"]
NEW_HELP = "  -f, --force\n      --max-used-space bytes   Maximum amount of disk space\n"
OLD_HELP = "  -f, --force\n      --keep-storage bytes     Amount of disk space to keep\n"


def _is_held(stack: Stack) -> bool:
    """Whether someone holds the project's lock: another open of its file can't take it."""
    stack.lock_file.parent.mkdir(parents=True, exist_ok=True)
    with stack.lock_file.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False


class Pruning(Docker):
    """Docker whose ``builder prune --help`` lists ``help``'s flags; also notes, for each call,
    whether the project's lock was held."""

    def __init__(self, stack: Stack, answers: dict[str, Result] | None = None) -> None:
        super().__init__(answers)
        self.stack = stack
        self.help = Result(0, NEW_HELP, "")
        self.broken: dict[str, Result] = {}  # a prune's answer, by "image" or "builder"
        self.held: list[tuple[list[str], bool]] = []

    def __call__(self, args, cwd, env, log=None) -> Result:
        self.held.append((list(args), _is_held(self.stack)))
        found = super().__call__(args, cwd, env, log)
        if list(args) == HELP:
            return self.help
        if "prune" in args:
            return self.broken.get(args[0], found)
        return found

    def after_up(self) -> list[list[str]]:
        """What was asked of Docker after the last ``up``, the help's reading aside."""
        asked = [args for args, _, _ in self.calls]
        last = max(i for i, args in enumerate(asked) if "up" in args)
        return [args for args in asked[last + 1 :] if args != HELP]


@pytest.fixture(autouse=True)
def _flag_read_anew():
    """The builder prune's flag is read once a process: each test reads its own."""
    stacks._cache_flag.cache_clear()
    yield
    stacks._cache_flag.cache_clear()


@pytest.fixture
def pruning(stack, monkeypatch) -> Pruning:
    fake = Pruning(stack)
    monkeypatch.setattr(stacks, "_docker", fake)
    return fake


def _build(stack: Stack, how: str) -> None:
    """One ``up --build``, of a start or of an update, whatever it comes to."""
    if how == "start":
        with contextlib.suppress(stacks.StackError):
            stacks.start(stack)
    else:
        _checkout(stack)
        _moves_main(stack)
        assert stacks.follow_main(stack) is True


@pytest.mark.parametrize("how", ["start", "update"])
@pytest.mark.parametrize("code", [0, 1])
def test_after_a_build_the_old_images_go_then_the_cache_is_trimmed(stack, pruning, how, code):
    pruning.answers = {"up": Result(code, "", "no"), "ps": _ps(_container())}
    _build(stack, how)
    assert pruning.after_up() == [IMAGES, CACHE]
    assert all(held for args, held in pruning.held if "prune" in args)
    assert stacks.BUILD_CACHE_LIMIT == "10GB"


@pytest.mark.parametrize(
    ("said", "flag"), [(NEW_HELP, "--max-used-space"), (OLD_HELP, "--keep-storage")]
)
def test_the_cache_flag_is_the_one_this_docker_lists_read_once(stack, pruning, said, flag):
    pruning.help = Result(0, said, "")
    stacks.start(stack)
    stacks.start(stack)
    asked = [args for args, _, _ in pruning.calls]
    assert asked.count(HELP) == 1
    assert asked.count(["builder", "prune", "-f", flag, "10GB"]) == 2


def test_a_help_that_fails_is_read_again_and_nothing_is_guessed(stack, pruning, capsys):
    pruning.help = Result(1, "", "daemon went away")
    stacks.start(stack)
    assert pruning.after_up() == [IMAGES]
    assert len(capsys.readouterr().out.splitlines()) == 1
    pruning.help = Result(0, NEW_HELP, "")
    stacks.start(stack)
    assert pruning.after_up() == [IMAGES, CACHE]


@pytest.mark.parametrize("how", ["start", "update"])
@pytest.mark.parametrize("what", ["image", "builder"])
def test_a_prune_that_fails_prints_a_line_and_changes_nothing(stack, pruning, capsys, how, what):
    pruning.answers = {"ps": _ps(_container())}
    pruning.broken = {what: Result(1, "", "first\na prune operation is already running")}
    if how == "start":
        stacks.start(stack)  # no error: the app is up
    else:
        _build(stack, how)
    assert _record(stack)["ok"] is True and _record(stack)["tail"] == ""
    [line] = capsys.readouterr().out.splitlines()
    assert "coaster-ranker" in line and line.endswith("a prune operation is already running")
    assert pruning.after_up() == [IMAGES, CACHE]  # one failing doesn't spare the other


def test_a_failed_build_keeps_its_own_error_when_the_prune_fails_too(stack, pruning):
    pruning.answers = {"up": Result(1, "", "service web: build failed")}
    pruning.broken = {"image": Result(1, "", "no"), "builder": Result(1, "", "no")}
    with pytest.raises(stacks.StackError, match="build failed"):
        stacks.start(stack)
    assert _record(stack)["tail"] == "service web: build failed"


def test_a_prune_that_cannot_even_run_is_a_line_too(stack, monkeypatch, capsys):
    def refused(args, cwd, env, log=None) -> Result:
        if "prune" in args:
            raise PermissionError("docker: permission denied")
        return Result(0, "", "")

    monkeypatch.setattr(stacks, "_docker", refused)
    stacks.start(stack)
    assert _record(stack)["ok"] is True
    assert "permission denied" in capsys.readouterr().out


def test_nothing_is_pruned_without_a_build(stack, pruning, monkeypatch):
    stacks.stop(stack)
    stacks.logs(stack)
    _checkout(stack)
    _moves_main(stack)
    pruning.answers = {"ps": _ps()}
    stacks.follow_main(stack)  # stopped: the checkout moves, nothing is built
    pruning.answers = {"ps": _ps(_container())}
    monkeypatch.setattr(shutil, "copytree", lambda *a, **k: (_ for _ in ()).throw(OSError("full")))
    _moves_main(stack, "three")
    stacks.follow_main(stack)
    assert not [args for args, _, _ in pruning.calls if "prune" in args]


def test_a_prune_only_ever_takes_this_projects_dangling_images(stack, pruning):
    """Isolation: another project's images and the owner's own are never touched."""
    stacks.start(stack)
    docker = [args for args, _, _ in pruning.calls if args[0] != "compose"]
    assert [args for args in docker if args[0] == "image"] == [IMAGES]
    assert not [args for args in docker if {"-a", "--all", "system"} & set(args)]


def test_the_runner_never_prunes_more_than_that():
    """Isolation: no ``system prune``, no ``--all`` prune, no forced image removal anywhere."""
    for path in (Path(stacks.__file__).parent).rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert not re.search(r"""system["',\s]+prune""", text), path
        assert not re.search(r"""prune["',\s]+(-a|-af|-fa|--all)\b""", text), path
        assert not re.search(r"""(\brmi|image["',\s]+rm)\b[^\]\n]*(\s|["'])(-f|--force)\b""", text)


def test_docker_space_is_what_system_df_prints(stack, docker):
    table = "TYPE     TOTAL   SIZE\nImages   247     121.4GB\n\nBuild Cache  1067  76.45GB\n"
    docker.answers = {"df": Result(0, table, "")}
    assert stacks.docker_space() == [
        "TYPE     TOTAL   SIZE",
        "Images   247     121.4GB",
        "Build Cache  1067  76.45GB",
    ]
    assert [args for args, _, _ in docker.calls] == [["system", "df"]]


@pytest.mark.parametrize("code", [1, 124, 127])
def test_docker_space_is_empty_when_docker_fails(stack, docker, code):
    docker.answers = {"df": Result(code, "half a table", "no daemon")}
    assert stacks.docker_space() == []


def test_docker_space_is_empty_when_docker_cannot_run(monkeypatch):
    def refused(*args, **kwargs):
        raise PermissionError("denied")

    monkeypatch.setattr(stacks, "_docker", refused)
    assert stacks.docker_space() == []
