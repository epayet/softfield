"""`softfield config` (F204 D12): this computer's settings in plain words, and editing them."""

import shlex
import sys

import pytest

from runner import cli, config, setup

TOPIC = "https://ntfy.sh/softfield-secret-topic-123"


@pytest.fixture
def machine(tmp_path, monkeypatch):
    """A machine file as `softfield setup` writes it, with a local model, and no project here."""
    path = tmp_path / "home" / "factory.toml"
    path.parent.mkdir()
    path.write_text(setup.machine_settings("qwen/qwen3-8b", str(tmp_path / "copies")))
    monkeypatch.setenv("HOME", str(path.parent))  # never the real database or folders
    monkeypatch.setenv("SOFTFIELD_CONFIG", str(path))
    monkeypatch.delenv("VISUAL", raising=False)
    monkeypatch.delenv("EDITOR", raising=False)
    monkeypatch.chdir(tmp_path)
    return path


def _said(capsys, argv, code=0):
    assert cli.main(argv) == code
    out = capsys.readouterr()
    assert out.err == ""
    return out.out


def _add(path, text):
    path.write_text(path.read_text() + text)


def _project(tmp_path, monkeypatch, extra=""):
    folder = tmp_path / "ducks"
    (folder / ".softfield").mkdir(parents=True)
    text = (setup.TEMPLATES / "project.toml").read_text() + extra
    (folder / ".softfield" / "project.toml").write_text(text)
    (folder / "src").mkdir()
    monkeypatch.chdir(folder / "src")
    return folder


def test_it_shows_the_settings_in_plain_words(machine, tmp_path, capsys):
    out = _said(capsys, ["config"])
    assert f"{machine} loads" in out
    developer = next(line for line in out.splitlines() if "writes the code" in line)
    assert developer.index("local-qwen3-8b") > 0
    assert "OpenCode, lmstudio/qwen/qwen3-8b" in developer
    last = next(line for line in out.splitlines() if "failed twice" in line)
    assert last.index("claude-sonnet (Claude Code, sonnet)") < last.index("local-qwen3-8b")
    assert "qwen/qwen3-8b at http://127.0.0.1:1234" in out
    assert "30% of the week" in out and "25% of the 5-hour allowance" in out
    assert "factory-metrics.sqlite" in out
    assert f"{tmp_path / 'copies'}, 14 kept, one every 24 hours" in out
    assert "Notifications on your phone: off" in out
    assert "project.toml" not in out


@pytest.mark.parametrize(
    ("line", "folder"),
    [('root = "/srv/p"', "/srv/p"), ('root = "~/w"', "w"), (None, "projects")],
)
def test_it_shows_where_the_dashboards_new_projects_go(machine, capsys, line, folder):
    text = machine.read_text().split("\n# Where a project started")[0]
    machine.write_text(text + (f"\n[projects]\n{line}\n" if line else "\n"))
    out = _said(capsys, ["config"])
    shown = next(row for row in out.splitlines() if "started from the dashboard" in row)
    assert shown.endswith(str(machine.parent / folder))  # an absolute one stays as it is


def test_an_agents_effort_shows_beside_its_model(machine, capsys):
    text = machine.read_text().replace('model = "opus"', 'model = "opus"\neffort = "high"')
    machine.write_text(text)
    out = _said(capsys, ["config"])
    assert "claude-opus (Claude Code, opus, high effort)" in out
    assert "claude-sonnet (Claude Code, sonnet)" in out


def test_a_developer_in_pi_shows_its_program_and_effort(machine, capsys):
    text = machine.read_text()
    text += (
        '\n[agents.local-pi]\nharness = "pi"\nmodel = "lmstudio/m"\nrating = 5\neffort = "low"\n'
    )
    text = text.replace('developer = ["', 'developer = ["local-pi", "', 1)
    machine.write_text(text)
    assert "local-pi (pi, lmstudio/m, low effort)" in _said(capsys, ["config"])


@pytest.mark.parametrize("local", ["qwen/qwen3-8b", None])
def test_the_packaged_settings_show_effort_commented_out(machine, tmp_path, local):
    text = setup.machine_settings(local, str(tmp_path / "copies"))
    for agent in ("claude-sonnet", "claude-opus"):
        table = text.split(f"[agents.{agent}]")[1].split("\n[")[0]
        [line] = [line for line in table.splitlines() if line.startswith("# effort = ")]
        assert "think" in line and "low, medium, high, xhigh or max" in line
    machine.write_text(text.replace("# effort = ", "effort = "))
    agents = setup.machine_config().agents
    assert agents["claude-sonnet"].effort == agents["claude-opus"].effort == "high"


def test_claude_alone_shows_no_local_model(machine, tmp_path, capsys):
    machine.write_text(setup.machine_settings(None, str(tmp_path / "copies")))
    assert "Local model" not in _said(capsys, ["config"])


def test_a_setting_left_out_shows_the_factorys_default(machine, capsys):
    text = machine.read_text().split("[metrics]")[0]
    machine.write_text(text.replace("five_hour_reserve = 0.25", ""))
    out = _said(capsys, ["config"])
    assert str(config.Backup().dir) in out and "14 kept, one every 24 hours" in out
    assert str(config.machine_metrics_db()) in out
    assert "25% of the 5-hour allowance" in out


def test_the_notifications_address_never_appears(machine, tmp_path, monkeypatch, capsys):
    _add(machine, f'\n[notify]\nntfy = "{TOPIC}"\n')
    _project(tmp_path, monkeypatch, f'\n[notify]\nntfy = "{TOPIC}"\n')
    out = _said(capsys, ["config"])
    assert "Notifications on your phone: on" in out
    assert "secret-topic" not in out and "ntfy.sh" not in out


@pytest.mark.parametrize(
    "line", [f'ntfy = "{TOPIC}" oops', f'ntfy = "{TOPIC}"\nntfy = "{TOPIC}"', f"ntfy = {TOPIC}"]
)
def test_a_broken_file_never_shows_the_address(machine, capsys, line):
    _add(machine, f"\n[notify]\n{line}\n")
    assert "secret-topic" not in _said(capsys, ["config"], 1)


def test_each_opinions_file_says_whose_applies(machine, capsys):
    (machine.parent / "owner.md").write_text("mine\n")
    lines = _said(capsys, ["config"]).splitlines()
    owner = next(line for line in lines if str(machine.parent / "owner.md") in line)
    assert "yours" in owner
    for name in ("engineering.md", "known-range.md"):
        line = next(line for line in lines if str(machine.parent / name) in line)
        assert "the author's" in line and "write" in line


def test_in_a_project_it_adds_its_files_and_what_it_replaces(
    machine, tmp_path, monkeypatch, capsys
):
    folder = _project(
        tmp_path,
        monkeypatch,
        '\n[claude]\nreserve = 0.5\n\n[roles]\nreview = ["claude-sonnet"]\n\n[backup]\nkeep = 3\n',
    )
    out = _said(capsys, ["config"])
    assert str(folder / ".softfield" / "project.toml") in out
    assert str(folder / ".softfield" / "project.md") in out
    replaced = out.split("replaces", 1)[1]
    assert "[claude] reserve = 0.5" in replaced
    assert '[roles] review = ["claude-sonnet"]' in replaced
    assert "[backup] keep = 3" in replaced
    assert "max_attempts" not in replaced
    assert "30% of the week" in out  # the computer's own stays as it is above


def test_a_replaced_value_is_shown_as_the_file_writes_it(machine, tmp_path, monkeypatch, capsys):
    """An agent's id often holds a dot, and a line copied from here must load."""
    windows = 'windows = { "gpt-5.1" = 200 }'
    _project(tmp_path, monkeypatch, f"\n[bench]\nsince = 2026-01-02\n{windows}\n")
    replaced = _said(capsys, ["config"]).split("replaces", 1)[1]
    assert "[bench] since = 2026-01-02\n" in replaced
    assert '[bench] windows = {"gpt-5.1" = 200}' in replaced


def test_in_a_project_that_replaces_nothing_it_says_so(machine, tmp_path, monkeypatch, capsys):
    _project(tmp_path, monkeypatch)
    assert "replaces none" in _said(capsys, ["config"])


def test_a_projects_file_that_doesnt_load_is_said(machine, tmp_path, monkeypatch, capsys):
    folder = _project(tmp_path, monkeypatch, "\nnot toml\n")
    out = _said(capsys, ["config"], 1)
    assert f"{folder / '.softfield' / 'project.toml'} doesn't load" in out


@pytest.mark.parametrize("text", ["not toml", "[claude]\nreserve = 0.3\n", "roles = 5\n"])
def test_a_file_that_doesnt_load_says_what_is_wrong(machine, capsys, text):
    machine.write_text(text)
    out = _said(capsys, ["config"], 1)
    assert str(machine) in out and "Traceback" not in out


@pytest.mark.parametrize("argv", [["config"], ["config", "edit"]], ids=" ".join)
def test_no_file_yet_is_sent_to_setup(machine, capsys, argv):
    machine.unlink()
    out = _said(capsys, argv, 1)
    assert "softfield setup" in out and str(machine) in out
    assert not machine.exists()


def _editor(tmp_path, body):
    """A stand-in editor that takes an argument of its own before the file."""
    script = tmp_path / "my editor.py"
    script.write_text(f"import sys\nflag, path = sys.argv[1:]\nassert flag == '-w'\n{body}\n")
    return shlex.join([sys.executable, str(script), "-w"])


ADD = "open(path, 'a').write({!r})"


@pytest.mark.parametrize("variable", ["VISUAL", "EDITOR"])
def test_edit_opens_the_file_and_checks_it(machine, tmp_path, monkeypatch, capsys, variable):
    monkeypatch.setenv(variable, _editor(tmp_path, ADD.format("# seen\n")))
    out = _said(capsys, ["config", "edit"])
    assert machine.read_text().endswith("# seen\n")
    assert f"{machine} loads" in out and "next start" in out


def test_edit_takes_visual_before_editor(machine, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("VISUAL", _editor(tmp_path, ADD.format("# visual\n")))
    monkeypatch.setenv("EDITOR", "no-such-editor")
    _said(capsys, ["config", "edit"])
    assert machine.read_text().endswith("# visual\n")


def test_edit_says_what_is_wrong_and_keeps_what_was_typed(machine, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("EDITOR", _editor(tmp_path, ADD.format("oops\n")))
    out = _said(capsys, ["config", "edit"], 1)
    assert str(machine) in out and "doesn't load" in out
    assert machine.read_text().endswith("oops\n")


def test_edit_with_no_editor_prints_the_path(machine, capsys):
    out = _said(capsys, ["config", "edit"])
    assert str(machine) in out and "any editor" in out


@pytest.mark.parametrize("editor", ["no-such-editor-here", 'code "unclosed'])
def test_an_editor_that_cant_start_is_said(machine, monkeypatch, capsys, editor):
    monkeypatch.setenv("EDITOR", editor)
    out = _said(capsys, ["config", "edit"], 1)
    assert str(machine) in out and editor in out
