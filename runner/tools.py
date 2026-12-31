"""The coding programs Softfield brings itself (ADR 71): pi, OpenCode and Copilot, on a Node of
its own, in a folder of the factory's. ``node/`` beside this file names every version. Each set of
versions gets its own folder there, and ``current`` points at the one in use, so an install that
fails changes nothing. The machine's own copies are never touched, and are what runs when there is
no set. `runner.dependencies` updates the versions every week."""

import hashlib
import io
import json
import os
import platform
import re
import shutil
import tarfile
import urllib.request
from collections.abc import Collection
from contextlib import suppress
from functools import cache
from http.client import HTTPException
from pathlib import Path

from runner.procs import run_bounded

SOURCE = Path(__file__).parent / "node"
FILES = ("package.json", "package-lock.json", ".npmrc", ".node-version")
TOOLS = Path.home() / ".local" / "share" / "softfield" / "tools"
PACKAGES = {
    "pi": "@earendil-works/pi-coding-agent",
    "opencode": "opencode-ai",
    "copilot": "@github/copilot",
}
NODE_SITE = "https://nodejs.org/dist"
FETCH_TIMEOUT = 60  # seconds without an answer
NPM_TIMEOUT = 900  # seconds
VERSION_TIMEOUT = 10  # seconds
_SET = re.compile(r"[0-9a-f]{12}")  # a set's folder
_VERSION = re.compile(r"\d+\.\d+\.\d+[\w.+-]*")
_SYSTEMS = {"Linux": "linux", "Darwin": "darwin"}
_CHIPS = {"x86_64": "x64", "amd64": "x64", "aarch64": "arm64", "arm64": "arm64"}


class ToolsError(RuntimeError):
    """An install or an update of the versions that didn't work, in words for the owner."""


def _name(source: Path) -> str:
    """The set's folder: a fingerprint of the files that name its versions."""
    digest = hashlib.sha256()
    for name in FILES:
        digest.update((source / name).read_bytes() + b"\0")
    return digest.hexdigest()[:12]


def _program(name: str) -> Path:
    return TOOLS / "current" / "node_modules" / ".bin" / name


def command(name: str) -> list[str]:
    """How to start a program: ours when it is installed, else the machine's by its name. One
    written in JavaScript is given our Node outright: on PATH, the project's commands would
    find it instead of their own."""
    ours = _program(name)
    if not ours.is_file():
        return [name]
    with ours.open("rb") as file:
        first = file.readline(100)
    node = TOOLS / "current" / "node" / "bin" / "node"
    return [str(node), str(ours)] if first.startswith(b"#!") and b"node" in first else [str(ours)]


def version(name: str) -> str | None:
    """The version a job in ``name`` (an agent's harness) runs on; None when it can't tell."""
    try:
        if _program(name).is_file():
            package = TOOLS / "current" / "node_modules" / PACKAGES[name] / "package.json"
            return str(json.loads(package.read_text(encoding="utf-8"))["version"])
        found = shutil.which(name)
        if found is None:
            return None
        real = Path(found).resolve()
        return _asked(name, str(real), real.stat().st_mtime)
    except OSError, ValueError, KeyError:
        return None


@cache
def _asked(name: str, _path: str, _changed: float) -> str | None:
    """What the machine's own program says, asked once until its file changes."""
    code, out, _ = run_bounded([name, "--version"], Path.home(), VERSION_TIMEOUT)
    found = _VERSION.search(out) if code == 0 else None
    return found[0] if found else None


def wanted() -> str:
    """The set this Softfield names."""
    return _name(SOURCE)


def stale(harnesses: Collection[str], source: Path = SOURCE) -> bool:
    """Whether the agents' programs are ours to bring, and the set in use isn't ``source``'s."""
    if not PACKAGES.keys() & set(harnesses):
        return False
    return (TOOLS / "current").resolve().name != _name(source)


def fetch(address: str) -> bytes:
    """A page or file of nodejs.org."""
    try:
        with urllib.request.urlopen(address, timeout=FETCH_TIMEOUT) as page:  # noqa: S310 - https
            return bytes(page.read())
    except (OSError, HTTPException) as exc:
        raise ToolsError(f"{address} didn't answer ({exc})") from exc


def _bring_node(wanted: str, folder: Path) -> None:
    system, chip = _SYSTEMS.get(platform.system()), _CHIPS.get(platform.machine().lower())
    if system is None or chip is None:
        raise ToolsError(f"no Node for {platform.system()} on {platform.machine()}")
    name = f"node-v{wanted}-{system}-{chip}.tar.xz"
    sums = fetch(f"{NODE_SITE}/v{wanted}/SHASUMS256.txt").decode()
    expected = {file: sha for sha, _, file in (x.partition("  ") for x in sums.splitlines())}
    packed = fetch(f"{NODE_SITE}/v{wanted}/{name}")
    if hashlib.sha256(packed).hexdigest() != expected.get(name):
        raise ToolsError(f"{name} isn't the file nodejs.org's checksum is for")
    unpacked = folder / "unpacked"
    with tarfile.open(fileobj=io.BytesIO(packed)) as archive:
        archive.extractall(unpacked, filter="data")
    next(unpacked.iterdir()).rename(folder / "node")
    unpacked.rmdir()


def npm(args: list[str], cwd: Path, node: Path | None = None) -> None:
    """npm in ``cwd``, whose `.npmrc` it reads: that of the Node in ``node``, by default the set
    in use's, else the machine's."""
    folder = (node or TOOLS / "current" / "node") / "bin"
    env = {**os.environ, "PATH": f"{folder}{os.pathsep}{os.environ.get('PATH', '')}"}
    ours = folder / "npm"
    program = str(ours) if ours.is_file() else "npm"
    code, out, err = run_bounded([program, *args], cwd, NPM_TIMEOUT, env)
    if code != 0:
        why = "it took too long" if code is None else err.strip() or out.strip() or f"exit {code}"
        raise ToolsError(f"npm {args[0]} failed: {why[-400:]}")


def bring(source: Path = SOURCE) -> Path:
    """The folder of ``source``'s set, installed beside the others unless it is there already."""
    try:
        name = _name(source)
        folder = TOOLS / name
        if folder.is_dir():
            return folder
        new = TOOLS / f"{name}.{os.getpid()}"
        shutil.rmtree(new, ignore_errors=True)
        new.mkdir(parents=True)
        try:
            for file in FILES:
                shutil.copy(source / file, new / file)
            _bring_node((new / ".node-version").read_text(encoding="utf-8").strip(), new)
            npm(["ci", "--no-progress"], new, new / "node")
            new.rename(folder)
        finally:
            shutil.rmtree(new, ignore_errors=True)
    except (OSError, tarfile.TarError) as exc:
        raise ToolsError(str(exc)) from exc
    return folder


def follow(source: Path = SOURCE) -> None:
    """Bring ``source``'s set and use it from the next job on. The one before stays, for a job
    still running in it; older ones go."""
    folder = bring(source)
    current = TOOLS / "current"
    before = current.resolve()
    try:
        link = TOOLS / f"current.{os.getpid()}"
        link.unlink(missing_ok=True)
        link.symlink_to(folder.name)
        link.replace(current)
    except OSError as exc:
        raise ToolsError(str(exc)) from exc
    if folder == before:
        return
    with suppress(OSError):  # housekeeping
        for old in TOOLS.iterdir():
            if _SET.fullmatch(old.name) and old not in (folder, before):
                shutil.rmtree(old, ignore_errors=True)
