"""ADR 71: the programs Softfield brings itself. Nothing here reaches the network: nodejs.org is a
dictionary, and the Node it hands out holds an ``npm`` that writes what the real one would."""

import hashlib
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from runner import tools

NPM = """\
#!/bin/sh
[ -f fail ] && { echo "no such version" >&2; exit 1; }
[ -n "$(command -v node)" ] || exit 9
mkdir -p node_modules/.bin node_modules/opencode-ai node_modules/@earendil-works/pi-coding-agent
printf '#!/usr/bin/env node\\n' > node_modules/.bin/pi
printf '#!/bin/sh\\necho ran "$@"\\n' > node_modules/.bin/opencode
chmod +x node_modules/.bin/*
echo '{"version": "1.19.6"}' > node_modules/opencode-ai/package.json
echo '{"version": "1.12.0"}' > node_modules/@earendil-works/pi-coding-agent/package.json
"""


def _node(version: str) -> tuple[str, bytes]:
    """Node's own archive for Linux on x64, with only what an install uses."""
    name = f"node-v{version}-linux-x64"
    packed = io.BytesIO()
    with tarfile.open(fileobj=packed, mode="w:xz") as archive:
        for file, text in (("bin/node", "#!/bin/sh\n"), ("bin/npm", NPM)):
            info = tarfile.TarInfo(f"{name}/{file}")
            info.size, info.mode = len(text.encode()), 0o755
            archive.addfile(info, io.BytesIO(text.encode()))
    return f"{name}.tar.xz", packed.getvalue()


@pytest.fixture
def site(tmp_path, monkeypatch) -> dict[str, bytes]:
    """nodejs.org with one version, a machine on Linux, and a tools folder of the test's own."""
    name, packed = _node("26.15.1")
    pages = {
        "v26.15.1/SHASUMS256.txt": f"{hashlib.sha256(packed).hexdigest()}  {name}\n".encode(),
        f"v26.15.1/{name}": packed,
    }

    def fetch(address: str) -> bytes:
        page = pages.get(address.removeprefix(f"{tools.NODE_SITE}/"))
        if page is None:
            raise tools.ToolsError(f"{address} didn't answer (offline)")
        return page

    monkeypatch.setattr(tools, "fetch", fetch)
    monkeypatch.setattr(tools, "TOOLS", tmp_path / "tools")
    monkeypatch.setattr("platform.system", lambda: "Linux")
    monkeypatch.setattr("platform.machine", lambda: "x86_64")
    return pages


@pytest.fixture
def source(tmp_path: Path) -> Path:
    folder = tmp_path / "node"
    folder.mkdir()
    (folder / "package.json").write_text("{}")
    (folder / "package-lock.json").write_text("{}")
    (folder / ".npmrc").write_text("min-release-age=3\n")
    (folder / ".node-version").write_text("26.15.1\n")
    return folder


def _sets() -> list[str]:
    return sorted(p.name for p in tools.TOOLS.iterdir() if p.name != "current")


def test_with_no_set_the_machines_own_program_runs(site):
    assert tools.command("pi") == ["pi"]


def test_an_installed_set_is_what_runs_and_says_its_versions(site, source):
    assert tools.stale(["opencode"], source)
    tools.follow(source)
    assert not tools.stale(["opencode"], source)
    current = tools.TOOLS / "current"
    # a script is given our Node by its path, so the project's PATH stays as it is
    assert tools.command("pi") == [
        str(current / "node/bin/node"),
        str(current / "node_modules/.bin/pi"),
    ]
    [opencode] = tools.command("opencode")
    ran = subprocess.run([opencode, "run"], capture_output=True, text=True, check=True)
    assert ran.stdout == "ran run\n"
    assert (tools.version("opencode"), tools.version("pi")) == ("1.19.6", "1.12.0")


def test_only_a_machine_whose_agents_use_the_programs_brings_them(site, source):
    assert not tools.stale(["claude"], source)
    assert tools.stale(["claude", "pi"], source)


def test_an_install_that_fails_leaves_the_set_in_use(site, source):
    tools.follow(source)
    [first] = _sets()
    (source / "package.json").write_text('{"name": "new"}')
    (source / ".node-version").write_text("99.0.0\n")  # offline, or never released
    with pytest.raises(tools.ToolsError, match="didn't answer"):
        tools.follow(source)
    assert _sets() == [first]
    assert (tools.TOOLS / "current").resolve().name == first
    assert tools.version("pi") == "1.12.0"


def test_npms_own_words_are_the_reason(site, source, monkeypatch):
    name, packed = _node("26.15.1")
    broken = NPM.replace("[ -f fail ] &&", "true &&")
    monkeypatch.setattr(sys.modules[__name__], "NPM", broken)
    name, packed = _node("26.15.1")
    site[f"v26.15.1/{name}"] = packed
    site["v26.15.1/SHASUMS256.txt"] = f"{hashlib.sha256(packed).hexdigest()}  {name}\n".encode()
    with pytest.raises(tools.ToolsError, match="npm ci failed: no such version"):
        tools.follow(source)
    assert _sets() == []


def test_a_node_that_isnt_the_one_listed_is_refused(site, source):
    site["v26.15.1/SHASUMS256.txt"] = f"{'0' * 64}  node-v26.15.1-linux-x64.tar.xz\n".encode()
    with pytest.raises(tools.ToolsError, match="checksum"):
        tools.follow(source)
    assert _sets() == []


def test_the_set_before_stays_and_older_ones_go(site, source):
    found = []
    for number in range(3):
        (source / "package.json").write_text(json.dumps({"n": number}))
        tools.follow(source)
        found.append((tools.TOOLS / "current").resolve().name)
    (tools.TOOLS / "my-own").mkdir()  # not one of ours
    tools.follow(source)
    assert _sets() == sorted([*found[1:], "my-own"])


def test_a_set_that_is_there_is_not_installed_again(site, source):
    tools.follow(source)
    site.clear()  # offline
    tools.follow(source)
    assert tools.version("pi") == "1.12.0"


def test_the_machines_own_program_is_asked_its_version(site, tmp_path, monkeypatch):
    program = tmp_path / "bin" / "claude"
    program.parent.mkdir()
    monkeypatch.setenv("PATH", f"{program.parent}:/usr/bin:/bin")
    assert tools.version("claude") is None
    program.write_text("#!/bin/sh\necho '2.1.355 (Claude Code)'\n")
    program.chmod(0o755)
    assert tools.version("claude") == "2.1.355"
    program.write_text("#!/bin/sh\necho '2.1.356 (Claude Code) updated'\n")
    assert tools.version("claude") == "2.1.356"


def test_the_repos_own_files_name_the_three_programs_and_wait_three_days():
    wanted = json.loads((tools.SOURCE / "package.json").read_text())["dependencies"]
    locked = json.loads((tools.SOURCE / "package-lock.json").read_text())["packages"]
    assert wanted.keys() == set(tools.PACKAGES.values())
    assert all(f"node_modules/{name}" in locked for name in wanted)
    assert "min-release-age=3" in (tools.SOURCE / ".npmrc").read_text().splitlines()
