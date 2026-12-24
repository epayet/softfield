"""A project's app on its Docker Compose stack (ADR 46, F239 D1 to D4): the only module that runs
``docker``. The runner and the dashboard both import it.

The stack runs main, from a checkout of its own (``run/<project>``, a detached worktree, like
Softfield's ``live``), under the project's name as Compose's project, with its lasting data in
``data/<project>``, outside every git tree. Every command is fixed here: what a caller passes in
is a project from the registry, a service name checked as one, and a number.

A press of Run or Stop runs here in a process of its own (`begin`, F284 D1), and what holds the
project's lock writes down what it is doing, for `state` to say."""

import fcntl
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import dataclass
from datetime import datetime
from functools import cache
from pathlib import Path
from typing import Any, NamedTuple, Protocol

from runner import config, procs
from runner.config import ConfigError
from runner.gitops import Git, GitError

SHARE = Path("~/.local/share/softfield").expanduser()  # D3: run/ and data/ live here
LOCK_WAIT = 60.0  # seconds a command waits for another on the same project (D3)
# A press's own process waits only this long: past the moment the runner holds the lock to look
# whether main moved, not for a build under way (F284 D5)
PRESS_WAIT = 2.0
LAUNCH_WAIT = 5.0  # seconds `begin` waits at most for its process to say what it is doing
LOG_READ = 64 * 1024  # bytes read from the end of a build log
DOCKER_TIMEOUT = 900  # an `up` may build the image first
BUILD_CACHE_LIMIT = "10GB"  # Docker's build cache, the whole machine's, after a build (F344 D2)
MAX_LINES = 2000
TAIL_LINES = 40  # of a failed build, kept in the result file
KEEP_COPIES = 3  # of the data folder, before the newest rebuilds (D8)
MAX_RESTARTS = 3  # restarted more than this: crashed, not starting
# Exit codes of a container `docker compose stop` ended: none, SIGTERM's, SIGKILL's after 10 s
STOPPED_CODES = {0, 137, 143}
_SERVICE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")

RUNNING, STARTING, STOPPED, CRASHED, UPDATE_FAILED = (
    "running",
    "starting",
    "stopped",
    "crashed",
    "update failed",
)
NO_DOCKER = "no docker"  # Docker missing, or this user can't use it: `detail` says which
STOPPING, UPDATING = "stopping", "updating"
# What a command writes it is doing (F284 D2), and the state's word for it (D3)
_BUSY_WORDS = {"start": STARTING, "stop": STOPPING, "update": UPDATING}


class StackError(RuntimeError):
    """A Compose command that failed or couldn't run, in plain words."""


class StackBusy(StackError):
    """Another command kept the project's lock for as long as this one would wait."""


class Result(NamedTuple):
    code: int
    out: str
    err: str


@dataclass(frozen=True)
class Stack:
    project: str  # Compose's project name and the run and data folders' name
    repo: Path
    service: str  # the main service: its port is the app's link
    path: str = "/"

    @property
    def checkout(self) -> Path:
        return SHARE / "run" / self.project

    @property
    def data(self) -> Path:
        return SHARE / "data" / self.project

    @property
    def result_file(self) -> Path:
        """The last update's result, ``{"commit", "ok", "at", "tail"}`` (D3)."""
        return SHARE / "run" / f"{self.project}.json"

    @property
    def lock_file(self) -> Path:
        return SHARE / "run" / f"{self.project}.lock"

    @property
    def doing_file(self) -> Path:
        """What the lock's holder is doing, ``{"doing", "since", "pid", "commit"}`` (F284 D2)."""
        return SHARE / "run" / f"{self.project}.doing.json"

    @property
    def build_log(self) -> Path:
        """The output of the last ``up --build``, of a start or an update (F284 D4)."""
        return SHARE / "run" / f"{self.project}.build.log"


@dataclass(frozen=True)
class StackState:
    word: str  # one of the words above, RUNNING to UPDATING
    url_port: int | None = None  # the main service's published host port
    since: str = ""
    detail: str = ""
    commit: str = ""  # of an UPDATE_FAILED: the commit it failed on; busy: main's, short
    busy: bool = False  # a command is at work on it: the word comes from its record


def _end_of(path: Path) -> str:
    """The last ``LOG_READ`` bytes of a file, as text; "" without one."""
    try:
        with path.open("rb") as handle:
            handle.seek(max(handle.seek(0, os.SEEK_END) - LOG_READ, 0))
            return handle.read().decode("utf-8", errors="replace")
    except OSError:
        return ""


def _docker(
    args: Sequence[str], cwd: Path, env: Mapping[str, str], log: Path | None = None
) -> Result:
    """``docker <args>``: every Docker call goes through here, and the tests replace it (D1).
    With ``log``, both outputs are appended to it as they come, and ``out`` is its end. A
    missing binary or a timeout is a failed result, never an exception."""
    command = ["docker", *args]
    try:
        if log is None:
            proc = subprocess.run(
                command,
                cwd=cwd,
                env=dict(env),
                capture_output=True,
                text=True,
                timeout=DOCKER_TIMEOUT,
                check=False,
            )
            return Result(proc.returncode, proc.stdout, proc.stderr)
        with log.open("ab") as out:
            code = subprocess.run(
                command,
                cwd=cwd,
                env=dict(env),
                stdout=out,
                stderr=subprocess.STDOUT,
                timeout=DOCKER_TIMEOUT,
                check=False,
            ).returncode
        return Result(code, _end_of(log), "")
    except FileNotFoundError:
        return Result(127, "", "docker is not installed on this machine")
    except subprocess.TimeoutExpired:
        return Result(124, "", f"docker {' '.join(args[:4])} took over {DOCKER_TIMEOUT} s")


def _compose_name(name: str) -> str:
    """A Compose project name, which is also a folder's: lower case letters, digits, - and _,
    so nothing in a project's name climbs out of ``run/`` or ``data/``."""
    return re.sub(r"[^a-z0-9_-]+", "-", name.lower()).strip("-_") or "app"


def _common_dir(path: Path) -> str:
    return Git(path).run("rev-parse", "--path-format=absolute", "--git-common-dir").strip()


def _is_softfield(repo: Path) -> bool:
    """Whether ``repo`` is the Softfield this code runs from (``live`` is a worktree of it):
    it runs from ``live`` with its own commands, never from a stack (ADR 46 item 8)."""
    home = config.HOME
    if home.resolve() == repo.resolve():
        return True
    try:
        return _common_dir(home) == _common_dir(repo)
    except (GitError, OSError):
        return False


def stack_for(repo: Path) -> Stack | None:
    """The project's stack, from its ``[run]``; None without one, and for Softfield itself."""
    run = config.project_run(repo)
    if run is None or _is_softfield(repo):
        return None
    project = _compose_name(config.project_name(repo))
    return Stack(project=project, repo=repo, service=run.service, path=run.path)


def _env(stack: Stack) -> dict[str, str]:
    return {**os.environ, "APP_DATA": str(stack.data)}


def _cwd(stack: Stack) -> Path:
    return stack.checkout if stack.checkout.is_dir() else stack.repo


def _compose(stack: Stack, *args: str, log: Path | None = None) -> Result:
    return _docker(["compose", "-p", stack.project, *args], _cwd(stack), _env(stack), log)


def _last_lines(text: str, count: int = 5) -> str:
    return "\n".join(text.strip().splitlines()[-count:])


def _check(result: Result, what: str) -> None:
    if result.code != 0:
        said = _last_lines(result.err or result.out) or f"exit code {result.code}"
        raise StackError(f"{what} failed: {said}")


@contextmanager
def _locked(stack: Stack, wait: float | None = None) -> Iterator[None]:
    """One Compose command at a time on a project, across the runner and the dashboard (D3):
    ``wait`` seconds for another, ``LOCK_WAIT`` by default. What the holder noted it is doing
    (`_note`) goes as it lets the lock go."""
    stack.lock_file.parent.mkdir(parents=True, exist_ok=True)
    with stack.lock_file.open("a") as handle:
        deadline = time.monotonic() + (LOCK_WAIT if wait is None else wait)
        while True:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise StackBusy(
                        f"{stack.project}'s app is busy with another command; try again soon"
                    ) from None
                time.sleep(0.1)
        try:
            yield
        finally:
            try:
                stack.doing_file.unlink(missing_ok=True)
            finally:
                fcntl.flock(handle, fcntl.LOCK_UN)


def _note(stack: Stack, doing: str) -> None:
    """Write down what this process, the lock's holder, is doing (F284 D2). Whole or not at all:
    `state` reads it from other processes."""
    commit = ""
    with suppress(GitError, OSError):
        git = Git(stack.repo)
        commit = git.run("rev-parse", "--short", git.main).strip()
    record = {"doing": doing, "since": _stamp(), "pid": os.getpid(), "commit": commit}
    part = stack.doing_file.with_name(f"{stack.doing_file.name}.part")
    part.write_text(json.dumps(record), encoding="utf-8")
    part.replace(stack.doing_file)


def _doing(stack: Stack) -> dict[str, Any] | None:
    """The record of a command still at work; one whose process is gone counts as absent."""
    try:
        record = json.loads(stack.doing_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(record, dict) or record.get("doing") not in _BUSY_WORDS:
        return None
    pid = record.get("pid")
    # 0 and below name process groups, which are always "alive"
    return record if isinstance(pid, int) and pid > 0 and procs._alive(pid) else None


@cache
def _cache_flag() -> str:
    """The option of this machine's ``docker builder prune`` that caps the cache's size: an older
    Docker has only ``--keep-storage``. Read once; a help that fails is asked for again."""
    result = _docker(["builder", "prune", "--help"], config.HOME, os.environ)
    _check(result, "reading docker builder prune --help")
    return "--max-used-space" if "--max-used-space" in result.out else "--keep-storage"


def _prune(stack: Stack, what: str, args: Callable[[], list[str]]) -> None:
    """One prune. A failure is a line, never an error: the app is up, a fuller disk is the
    lesser harm."""
    try:
        _check(_docker(args(), _cwd(stack), _env(stack)), "docker")
    except (StackError, OSError) as exc:
        said = _last_lines(str(exc), 1)
        print(f"[{_stamp()}] {stack.project}'s {what} wasn't pruned: {said}")


def _tidy(stack: Stack) -> None:
    """After an ``up --build``, under the project's lock (F344 D1 to D3): this project's untagged
    images go (Compose labels what it builds with the project; one a container uses stays), then
    the build cache is trimmed to ``BUILD_CACHE_LIMIT``."""
    label = f"label=com.docker.compose.project={stack.project}"
    _prune(stack, "old images", lambda: ["image", "prune", "-f", "--filter", label])
    _prune(
        stack,
        "build cache",
        lambda: ["builder", "prune", "-f", _cache_flag(), BUILD_CACHE_LIMIT],
    )


def docker_space() -> list[str]:
    """Docker's own account of its disk space, ``system df``'s lines (F344 D4); none when Docker
    is missing or fails."""
    try:
        result = _docker(["system", "df"], config.HOME, os.environ)
    except OSError:
        return []
    if result.code != 0:
        return []
    return [line.rstrip() for line in result.out.splitlines() if line.strip()]


def build_lines(stack: Stack, lines: int = 40) -> str:
    """The last ``lines`` lines of the last build's output (F284 D4); "" without one."""
    return _last_lines(_end_of(stack.build_log), max(lines, 1))


def _new_build_log(stack: Stack) -> None:
    stack.build_log.write_bytes(b"")


def start(stack: Stack, wait: float | None = None) -> None:
    """Run the app: the checkout at main if there is none yet, then ``up -d --build``. The build
    is there because `follow_main` moves a stopped app's checkout without building it: a plain
    ``up -d`` would start the image of an older main. A start that works clears a failed update
    of that commit; one that fails keeps the end of its output as that commit's result."""
    with _locked(stack, wait):
        _new_build_log(stack)  # before the record: `state` never shows the last build's line
        _note(stack, "start")
        if not stack.checkout.is_dir():
            try:
                git = Git(stack.repo)
                git.run("worktree", "add", "--detach", str(stack.checkout), git.main)
            except GitError as exc:
                raise StackError(f"the checkout of {stack.project}'s main failed: {exc}") from exc
        stack.data.mkdir(parents=True, exist_ok=True)
        built = _compose(stack, "up", "-d", "--build", log=stack.build_log)
        with suppress(GitError):  # only the record of how it went would be missing
            tail = "" if built.code == 0 else _failure_tail(built)
            _write_result(stack, Git(stack.checkout).head(), built.code == 0, tail)
        _tidy(stack)
        _check(built, f"starting {stack.project}'s app")


def stop(stack: Stack, wait: float | None = None) -> None:
    """Stop the app; its containers stay, so the next start is quick."""
    with _locked(stack, wait):
        _note(stack, "stop")
        _check(_compose(stack, "stop"), f"stopping {stack.project}'s app")


class _Child(Protocol):
    @property
    def pid(self) -> int: ...

    def poll(self) -> int | None: ...


def _launch(args: Sequence[str], out: Path | None) -> _Child:
    """``args`` in a session of its own, so it outlives a dashboard reload (F284 D1), its output
    appended to ``out``, or left where ours goes. The tests replace it."""
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
    handle = None if out is None else out.open("ab")
    try:
        proc = subprocess.Popen(
            list(args),
            cwd=config.HOME,
            stdin=subprocess.DEVNULL,
            stdout=handle,
            stderr=None if handle is None else subprocess.STDOUT,
            start_new_session=True,
        )
    finally:
        if handle is not None:
            handle.close()
    # reaped when it ends: a zombie would still count as a live pid in its record
    threading.Thread(target=proc.wait, daemon=True).start()
    return proc


_PRESSES = {"start": start, "stop": stop}


def begin(stack: Stack, doing: str) -> None:
    """Start or stop the app in a process of its own, this module's `main`, and return without
    waiting for it (F284 D1): only until it has written what it is doing, or has ended."""
    if doing not in _PRESSES:
        raise ValueError(f"begin takes start or stop, not {doing!r}")
    # -P: never the code of the folder it runs in (`cli._restart`)
    args = [sys.executable, "-P", "-m", "runner.stacks", doing, str(stack.repo)]
    try:
        child = _launch(args, stack.build_log if doing == "start" else None)
    except OSError as exc:
        raise StackError(
            f"the {doing} of {stack.project}'s app couldn't be launched: {exc}"
        ) from exc
    deadline = time.monotonic() + LAUNCH_WAIT
    while child.poll() is None and time.monotonic() < deadline:
        record = _doing(stack)
        if record is not None and record["pid"] == child.pid:
            return
        time.sleep(0.05)


def _stamp() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _tail(text: str) -> str:
    return _last_lines(text, TAIL_LINES)


def _failure_tail(result: Result) -> str:
    return _tail(f"{result.out}\n{result.err}") or f"exit code {result.code}"


def _write_result(stack: Stack, commit: str, ok: bool, tail: str = "") -> None:
    record = {"commit": commit, "ok": ok, "at": _stamp(), "tail": tail}
    try:
        stack.result_file.write_text(json.dumps(record), encoding="utf-8")
    except OSError as exc:
        print(f"[{_stamp()}] {stack.project}'s update result couldn't be written: {exc}")


def _is_running(stack: Stack) -> bool:
    """Whether any of the app's containers is up, whatever its health."""
    result = _compose(stack, "ps", "--all", "--format", "json")
    if result.code != 0:
        return False
    try:
        return any(c.get("State") in ("running", "restarting") for c in _containers(result.out))
    except ValueError:
        return False


def _copy_data(stack: Stack, commit: str) -> None:
    """D8: the data folder, copied beside itself before a rebuild; the newest copies stay."""
    stack.data.mkdir(parents=True, exist_ok=True)
    prefix = f"{stack.project}.before-"
    target = stack.data.parent / f"{prefix}{commit[:12]}"
    try:
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(stack.data, target, symlinks=True)
        os.utime(target)  # a copy keeps its source's times: the newest is the one made now
    except OSError as exc:
        shutil.rmtree(target, ignore_errors=True)
        raise StackError(f"copying {stack.project}'s data failed: {exc}") from exc
    copies = sorted(
        (p for p in stack.data.parent.glob(f"{prefix}*") if p.is_dir()),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old in copies[KEEP_COPIES:]:
        shutil.rmtree(old, ignore_errors=True)


def follow_main(stack: Stack) -> bool:
    """ADR 46 items 3 and 4: when main has moved, the app's checkout follows (detached); if the
    app was running it is rebuilt, after a copy of its data. Whether the checkout moved. Never
    raises: a failure goes to the result file, which `state` reads, and to the console, and the
    old containers keep running."""
    try:
        with _locked(stack):
            if not stack.checkout.is_dir():
                return False  # not started yet: `start` makes it at main
            git = Git(stack.repo)
            main = git.run("rev-parse", git.main).strip()
            if Git(stack.checkout).head() == main:
                return False
            running = _is_running(stack)
            Git(stack.checkout).run("checkout", "-q", "--detach", main)
            if not running:
                return True
            _new_build_log(stack)
            _note(stack, "update")
            try:
                _copy_data(stack, main)
            except StackError as exc:
                _write_result(stack, main, False, str(exc))
                print(f"[{_stamp()}] {stack.project}'s app didn't update: {exc}")
                return True
            built = _compose(stack, "up", "-d", "--build", log=stack.build_log)
            if built.code == 0:
                _write_result(stack, main, True)
            else:
                tail = _failure_tail(built)
                _write_result(stack, main, False, tail)
                print(f"[{_stamp()}] {stack.project}'s app didn't update: {_last_lines(tail)}")
            _tidy(stack)
            return True
    except (StackError, GitError, OSError) as exc:
        print(f"[{_stamp()}] {stack.project}'s app couldn't follow main: {exc}")
        return False


def logs(stack: Stack, service: str | None = None, lines: int = 200) -> str:
    """The last ``lines`` lines of the app's logs, of one service or all; the error if Docker
    couldn't give them. ``service`` comes from a page's address: it is a name or nothing."""
    if service is not None and not _SERVICE.fullmatch(service):
        raise ValueError(f"not a service name: {service!r}")
    count = str(min(max(int(lines), 1), MAX_LINES))
    result = _compose(stack, "logs", "--no-color", "--tail", count, *([service] if service else []))
    return result.out if result.code == 0 else result.err or result.out


def services(stack: Stack) -> list[str]:
    """The names of the stack's services; empty when Docker couldn't say."""
    result = _compose(stack, "config", "--services")
    if result.code != 0:
        return []
    names = (line.strip() for line in result.out.splitlines())
    return [n for n in names if _SERVICE.fullmatch(n)]


def _containers(out: str) -> list[dict[str, Any]]:
    """``ps --format json``: one array before Compose 2.21, one object a line since."""
    text = out.strip()
    if not text:
        return []
    if text.startswith("["):
        found = json.loads(text)
    else:
        found = [json.loads(line) for line in text.splitlines() if line.strip()]
    return [c for c in found if isinstance(c, dict)]


def _port(container: dict[str, Any]) -> int | None:
    for publisher in container.get("Publishers") or []:
        port = publisher.get("PublishedPort")
        if isinstance(port, int) and port > 0:
            return port
    return None


def _restarts(stack: Stack, container: dict[str, Any]) -> int:
    """How often Docker restarted it: ``ps`` doesn't say, ``inspect`` of its id does."""
    ident = str(container.get("ID", ""))
    if not _SERVICE.fullmatch(ident):
        return 0
    result = _docker(["inspect", "--format", "{{.RestartCount}}", ident], _cwd(stack), _env(stack))
    try:
        return int(result.out.strip()) if result.code == 0 else 0
    except ValueError:
        return 0


def _failed_update(stack: Stack) -> dict[str, Any] | None:
    """The last update's result when it failed on the commit the checkout is at."""
    try:
        record = json.loads(stack.result_file.read_text(encoding="utf-8"))
        commit = Git(stack.checkout).head() if stack.checkout.is_dir() else ""
    except (OSError, ValueError, GitError):
        return None
    if not isinstance(record, dict) or record.get("ok") is not False:
        return None
    return record if commit and record.get("commit") == commit else None


def build_failed(stack: Stack) -> bool:
    """Whether the last start or update of the commit the checkout is at failed: its build's
    lines are worth showing, even on a stopped app (F284 D7)."""
    return _failed_update(stack) is not None


def _describe(container: dict[str, Any]) -> str:
    return f"{container.get('Name', container.get('Service', '?'))}: {container.get('Status', '')}"


def _crashed(stack: Stack, containers: list[dict[str, Any]]) -> dict[str, Any] | None:
    for container in containers:
        state, code = container.get("State"), container.get("ExitCode", 0)
        if state == "exited" and code not in STOPPED_CODES:
            return container
        if state == "dead" or container.get("Health") == "unhealthy":
            return container
        if state == "restarting" and _restarts(stack, container) > MAX_RESTARTS:
            return container
    return None


def _busy_state(stack: Stack, record: dict[str, Any]) -> StackState:
    """The state of an app a command is at work on (F284 D3): its word from the record, the
    build's last line, and for an update the port the old app still answers on."""
    doing = str(record["doing"])
    port = None
    if doing == "update":
        result = _compose(stack, "ps", "--all", "--format", "json")
        with suppress(ValueError):
            found = _containers(result.out) if result.code == 0 else []
            port = next((_port(c) for c in found if c.get("Service") == stack.service), None)
    return StackState(
        _BUSY_WORDS[doing],
        port,
        str(record.get("since", "")),
        "" if doing == "stop" else build_lines(stack, 1),
        str(record.get("commit", "")),
        busy=True,
    )


def state(stack: Stack) -> StackState:
    """The app's state in one word: what a command at work on it wrote it is doing, else from
    ``ps``. Docker failing is a state, not an exception."""
    if record := _doing(stack):
        return _busy_state(stack, record)
    result = _compose(stack, "ps", "--all", "--format", "json")
    if result.code != 0:
        return StackState(NO_DOCKER, detail=_last_lines(result.err or result.out))
    try:
        containers = _containers(result.out)
    except ValueError:
        return StackState(NO_DOCKER, detail="docker compose ps printed something unreadable")
    main = next((c for c in containers if c.get("Service") == stack.service), None)
    port = _port(main) if main else None
    since = str(main.get("CreatedAt", "")) if main else ""
    up = any(c.get("State") in ("running", "restarting") for c in containers)
    # a failed update matters while the old app still runs; stopped, it is just stopped
    if up and (failed := _failed_update(stack)):
        return StackState(
            UPDATE_FAILED,
            port,
            str(failed.get("at", "")),
            str(failed.get("tail", "")),
            str(failed.get("commit", "")),
        )
    if not containers:
        return StackState(STOPPED)
    if crashed := _crashed(stack, containers):
        return StackState(CRASHED, port, since, _describe(crashed))
    if main is None or main.get("State") == "exited":
        return StackState(STOPPED, port, since)
    if main.get("State") == "running" and main.get("Health", "") in ("", "healthy"):
        return StackState(RUNNING, port, since)
    return StackState(STARTING, port, since, _describe(main))


def main(argv: Sequence[str] | None = None) -> int:
    """``python -m runner.stacks start|stop <repo>``: the process `begin` launches. When another
    command keeps the project's lock it ends, having done and said nothing (F284 D5): what it
    would print goes into that command's build log."""
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2 or args[0] not in _PRESSES:
        print("usage: python -m runner.stacks start|stop <repo>")
        return 2
    try:
        stack = stack_for(Path(args[1]))
        if stack is None:
            print(f"no app to {args[0]} for {args[1]}")
            return 2
        _PRESSES[args[0]](stack, PRESS_WAIT)
    except StackBusy:
        return 0
    except (StackError, ConfigError, GitError, OSError) as exc:
        print(f"[{_stamp()}] {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
