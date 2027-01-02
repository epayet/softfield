import tomllib
from dataclasses import replace
from pathlib import Path

import pytest

from runner import config
from runner.agents import Agent, WindowSeed
from runner.config import Checks, ConfigError, is_test_file, load_config, read_protected
from runner.gates import touching_protected

REPO = Path(__file__).resolve().parents[2]


MINIMAL_TOML = """
[caps]
max_attempts = 3
directions_per_task = 1
escalations_per_task = 2
checkpoint_every = 2
review_rounds = 3
default_max_diff = 1000
[timeouts]
warmup = 1
claude = 1
gate = 1
[local_model]
base_url = "http://x"
model = "m"
[claude]
reserve = 0.3
usage_limit_backoff_min = 1
usage_limit_backoff_max = 2
"""


def _repo(tmp_path, extra=""):
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "project.toml").write_text(MINIMAL_TOML + extra, encoding="utf-8")
    return tmp_path


def test_metrics_db_is_read_from_the_toml_with_home_expanded(tmp_path):
    repo = _repo(tmp_path, '[metrics]\ndb = "~/elsewhere/metrics.sqlite"\n')
    assert load_config(repo).metrics_db == Path.home() / "elsewhere" / "metrics.sqlite"


def test_metrics_db_falls_back_to_the_default(tmp_path):
    expected = Path.home() / ".local/share/software-factory/factory-metrics.sqlite"
    assert load_config(_repo(tmp_path)).metrics_db == expected


def test_a_developers_time_limit_is_the_machines_for_every_project(tmp_path, monkeypatch):
    """ADR 70 item 6: two hours unless the machine's file says otherwise; the projects' old
    `opencode` line is no longer read."""
    repo = _repo(tmp_path)
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[timeouts]\n", "[timeouts]\nopencode = 4500\n"))
    assert load_config(repo).developer_timeout == 7200
    machine = tmp_path / "factory.toml"
    machine.write_text("[timeouts]\ndeveloper = 9000\n", encoding="utf-8")
    monkeypatch.setenv(config.MACHINE_ENV, str(machine))
    found = load_config(repo)
    assert (found.developer_timeout, found.gate_timeout) == (9000, 1)


def test_content_paths_are_read_from_checks_or_empty(tmp_path):
    """ADR 61 item 6: none by default, so every project keeps today's rule."""
    repo = _repo(tmp_path, '\n[checks]\ncontent = ["site/**/*.css"]\n')
    assert config.project_checks(repo).content == ("site/**/*.css",)
    other = tmp_path / "other"
    other.mkdir()
    assert config.project_checks(_repo(other)).content == ()


def test_the_e2e_command_is_the_projects_or_the_line_run_before_it(tmp_path):
    """F373 D1, D2: an argv list; without the key, the projects already here run as before."""
    repo = _repo(tmp_path, '\n[checks]\ne2e_command = ["npx", "playwright", "test"]\n')
    assert config.project_checks(repo).e2e_command == ("npx", "playwright", "test")
    other = tmp_path / "other"
    other.mkdir()
    assert config.project_checks(_repo(other)).e2e_command == (
        *("uv", "run", "pytest", "-q", "-m", "e2e"),
        *("--browser", "chromium", "--browser", "webkit"),
    )


def test_the_main_branch_is_the_projects_or_main(tmp_path):
    """F121 D1: `main` under `[project]`; a project that says nothing is on `main`."""
    assert config.project_main(tmp_path) == "main"  # no project.toml
    repo = _repo(tmp_path, '[project]\nmain = "release/v2"\n')
    assert config.project_main(repo) == "release/v2"
    toml = repo / ".softfield" / "project.toml"
    for text in ('[project]\nname = "x"\n', "project = 3\n", "[project\n", ""):
        toml.write_text(text, encoding="utf-8")
        assert config.project_main(repo) == "main"
    toml.write_bytes(b'[project]\nmain = "\xff"\n')  # not UTF-8
    assert config.project_main(repo) == "main"


@pytest.mark.parametrize(
    "value",
    ['""', "3", '["master"]', '"--upload-pack=x"', '"a b"', '"a..b"', '"a:b"', '"a\\nb"', '"HEAD"'],
)
def test_a_main_that_is_no_branch_name_is_never_given_to_git(tmp_path, value):
    """It goes into git's arguments: an option or a range there would be another command."""
    assert config.project_main(_repo(tmp_path, f"[project]\nmain = {value}\n")) == "main"


@pytest.mark.parametrize("value", ['"uv run pytest"', '["uv", 1]', "[]", "{ a = 1 }", "3"])
def test_an_e2e_command_that_is_not_a_list_of_words_is_refused(tmp_path, value):
    """A string is never split or given to a shell; an empty list would run the test folder."""
    repo = _repo(tmp_path, f"\n[checks]\ne2e_command = {value}\n")
    with pytest.raises(ConfigError, match="e2e_command"):
        config.project_checks(repo)


def test_the_check_commands_are_the_projects_or_todays_ruff_and_pytest(tmp_path):
    """F121 D2: argv lists; a project that names none runs what every project ran before."""
    checks = config.project_checks(_repo(tmp_path, "\n[checks]\n"))
    assert checks == config.Checks()
    ruff = ("uv", "run", "ruff")
    assert checks.lint == ((*ruff, "check", "."), (*ruff, "format", "--check", "."))
    assert checks.fix == (
        (*ruff, "check", "--fix", "--force-exclude"),
        (*ruff, "format", "--force-exclude"),
    )
    assert checks.test == ("uv", "run", "pytest", "-q", "-p", "no:cacheprovider")
    assert checks.fix_suffixes == (".py",)
    other = tmp_path / "other"
    other.mkdir()
    checks = config.project_checks(
        _repo(
            other,
            '\n[checks]\nlint = [["npm", "run", "lint"], ["npx", "tsc"]]\n'
            'fix = [["npx", "prettier", "--write"]]\ntest = ["npx", "vitest", "run"]\n'
            'fix_suffixes = [".js", ".css"]\n',
        )
    )
    assert checks.lint == (("npm", "run", "lint"), ("npx", "tsc"))
    assert checks.fix == (("npx", "prettier", "--write"),)
    assert checks.test == ("npx", "vitest", "run")
    assert checks.fix_suffixes == (".js", ".css")


def test_a_project_may_have_no_lint_and_no_fix(tmp_path):
    checks = config.project_checks(_repo(tmp_path, "\n[checks]\nlint = []\nfix = []\n"))
    assert (checks.lint, checks.fix) == ((), ())


@pytest.mark.parametrize(
    ("key", "value"),
    [
        *((key, v) for key in ("lint", "fix") for v in ('"ruff"', '["ruff", "check"]', "[[]]")),
        *((key, v) for key in ("lint", "fix") for v in ('[["ruff", 1]]', "3", "{ a = 1 }")),
        *(("test", v) for v in ('"uv run pytest"', '["uv", 1]', "[]", '[["pytest"]]', "3")),
        *(("fix_suffixes", v) for v in ('".py"', "[1]", '[""]', "3")),
    ],
)
def test_a_check_command_of_the_wrong_shape_is_refused(tmp_path, key, value):
    """A string is never split or given to a shell, and never read letter by letter."""
    repo = _repo(tmp_path, f"\n[checks]\n{key} = {value}\n")
    with pytest.raises(ConfigError, match=rf"\[checks\].*{key} must"):
        config.project_checks(repo)


def test_what_counts_as_a_test_is_the_projects_or_pytests(tmp_path):
    """F121 D4: the test files, the exit codes that mean "these fail", and what silences one."""
    checks = config.project_checks(_repo(tmp_path, "\n[checks]\n"))
    assert checks.test_files == ("tests/**/test_*.py",)
    assert checks.fails_on_main == (1, 2)
    assert checks.skip_patterns == config.Checks().skip_patterns
    other = tmp_path / "other"
    other.mkdir()
    checks = config.project_checks(
        _repo(
            other,
            '\n[checks]\ntest_files = ["src/**/*.test.js"]\nfails_on_main = [1]\n'
            "skip_patterns = ['\\.only\\(']\n",
        )
    )
    assert checks.test_files == ("src/**/*.test.js",)
    assert checks.fails_on_main == (1,)
    assert checks.skip_patterns == (r"\.only\(",)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        *(("test_files", v) for v in ('"tests/*.py"', "[1]", '[""]', "[]")),
        # 0 would pass a test that passes without the change
        *(("fails_on_main", v) for v in ("1", '["1"]', "[true]", "[]", "[0, 1]", "[1.0]")),
        *(("skip_patterns", v) for v in ("'skip'", "[1]", "[]", "['ok', '(']")),
    ],
)
def test_a_wrong_idea_of_a_test_is_refused(tmp_path, key, value):
    """Each would quietly turn off the gate that reads it, or crash it."""
    repo = _repo(tmp_path, f"\n[checks]\n{key} = {value}\n")
    with pytest.raises(ConfigError, match=rf"\[checks\].*{key} must"):
        config.project_checks(repo)


def test_the_factorys_own_project_holds_both_its_files(tmp_path):
    for path in ("runner/loop.py", "factory_dashboard/app.py"):
        assert not config.factorys_own(tmp_path)  # none, then only one of them
        (tmp_path / path).parent.mkdir()
        (tmp_path / path).write_text("")
    assert config.factorys_own(tmp_path)


def test_size_limits_are_the_projects_or_none(tmp_path):
    """ADR 55 item 1: a project without them has no size check."""
    checks = config.project_checks(_repo(tmp_path, "\n[checks]\n"))
    assert (checks.max_lines, checks.max_test_lines, checks.over_limit) == (0, 0, ())
    other = tmp_path / "other"
    other.mkdir()
    checks = config.project_checks(
        _repo(
            other,
            '\n[checks]\nmax_lines = 20\nmax_test_lines = 40\nover_limit = ["a.py", "b/c.py"]\n',
        )
    )
    assert (checks.max_lines, checks.max_test_lines) == (20, 40)
    assert checks.over_limit == ("a.py", "b/c.py")


@pytest.mark.parametrize(
    ("key", "value"),
    [
        *(("max_lines", v) for v in ('"20"', "-1", "1.5", "true", "[1]")),
        *(("max_test_lines", v) for v in ('"20"', "-1")),
        *(("over_limit", v) for v in ('"a.py"', "[1]", '[""]', "3")),
    ],
)
def test_a_wrong_size_setting_is_refused(tmp_path, key, value):
    """Each would quietly turn off the size check, or crash it."""
    repo = _repo(tmp_path, f"\n[checks]\n{key} = {value}\n")
    with pytest.raises(ConfigError, match=rf"\[checks\].*{key} must"):
        config.project_checks(repo)


def test_the_import_settings_are_the_projects_or_off(tmp_path):
    """ADR 55 items 4-5: a project without them has no imports check."""
    checks = config.project_checks(_repo(tmp_path, "\n[checks]\n"))
    assert (checks.imports_at_top, checks.imports_in_functions) == (False, {})
    other = tmp_path / "other"
    other.mkdir()
    toml = '\n[checks]\nimports_at_top = true\n[checks.imports_in_functions]\n"a/b.py" = 3\n'
    checks = config.project_checks(_repo(other, toml))
    assert (checks.imports_at_top, checks.imports_in_functions) == (True, {"a/b.py": 3})


@pytest.mark.parametrize(
    ("key", "value"),
    [
        *(("imports_at_top", v) for v in ('"false"', "1", "[true]")),
        *(("imports_in_functions", v) for v in ('["a.py"]', "3", '{"a.py" = "1"}')),
        *(("imports_in_functions", v) for v in ('{"a.py" = -1}', '{"a.py" = true}')),
    ],
)
def test_a_wrong_import_setting_is_refused(tmp_path, key, value):
    """Each would quietly turn the imports check on or off, or crash it."""
    repo = _repo(tmp_path, f"\n[checks]\n{key} = {value}\n")
    with pytest.raises(ConfigError, match=rf"\[checks\].*{key} must"):
        config.project_checks(repo)


def test_a_test_folder_takes_one_layout_pair_or_a_list_of_them(tmp_path):
    """ADR 68 item 2."""
    toml = (
        '\n[checks.layouts]\n"tests/a" = ["a", ".py"]\n'
        '"tests/b" = [["b", ".py"], ["b/static", ".js"]]\n'
    )
    assert config.project_checks(_repo(tmp_path, toml)).layouts == {
        "tests/a": (("a", ".py"),),
        "tests/b": (("b", ".py"), ("b/static", ".js")),
    }


@pytest.mark.parametrize(
    "value",
    [
        *('"a"', "3", '["a"]', '["a", ".py", "b"]', '["a", 1]', "[]", "{ a = 1 }"),
        *('[["a"]]', '[["a", ".py"], "b"]', '[["a", ".py", "x"]]', '[["a", 1]]'),
        '[[["a", ".py"]]]',
    ],
)
def test_a_wrong_layout_is_refused(tmp_path, value):
    repo = _repo(tmp_path, f'\n[checks.layouts]\n"tests/a" = {value}\n')
    with pytest.raises(ConfigError, match=r"\[checks\].*layouts"):
        config.project_checks(repo)


@pytest.mark.parametrize("value", ['"tests"', "3", '[["a", ".py"]]'])
def test_layouts_that_are_no_table_are_refused(tmp_path, value):
    repo = _repo(tmp_path, f"\n[checks]\nlayouts = {value}\n")
    with pytest.raises(ConfigError, match=r"\[checks\].*layouts"):
        config.project_checks(repo)


def test_a_project_with_a_broken_check_setting_doesnt_load(tmp_path):
    """The runner skips a project that doesn't load; one that loaded and broke at its first
    ticket's pre-flight stopped the run of every project."""
    with pytest.raises(ConfigError, match=r"\[checks\].*test must"):
        load_config(_repo(tmp_path, '\n[checks]\ntest = "npm test"\n'))


def test_the_bench_dir_is_read_from_the_toml_or_defaults_outside_the_repo(tmp_path):
    repo = _repo(tmp_path, '[bench]\ndir = "~/elsewhere/bench"\n')
    assert load_config(repo).bench_copies == Path.home() / "elsewhere" / "bench"
    expected = Path.home() / ".cache/softfield/bench"
    (tmp_path / "default").mkdir()
    assert load_config(_repo(tmp_path / "default")).bench_copies == expected


def test_a_review_has_its_own_timeout_or_claudes(tmp_path, machine):
    """F6's review hit Claude's 30 minutes twice on 2026-10-08: a milestone review gets its
    own limit; without one it keeps Claude's."""
    repo = _repo(tmp_path)
    assert load_config(repo).review_timeout == 1
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(MINIMAL_TOML.replace("gate = 1", "gate = 1\nreview = 7"), encoding="utf-8")
    assert (load_config(repo).claude_timeout, load_config(repo).review_timeout) == (1, 7)
    assert load_config(REPO).review_timeout == 3600


def test_the_repos_toml_loads_with_an_absolute_metrics_db(machine):
    assert load_config(REPO).metrics_db.is_absolute()


def test_claudes_reserve_is_read_from_the_toml(tmp_path, machine):
    """ADR 15 item 4: 30% of Claude's week is kept for the lead's support roles."""
    assert load_config(REPO).claude_reserve == 0.3
    repo = _repo(tmp_path, "")
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("reserve = 0.3", "reserve = 0.4"))
    assert load_config(repo).claude_reserve == 0.4


def test_the_owners_share_of_the_5_hour_window_and_the_developers_cap_are_read(tmp_path, machine):
    """ADR 16 items 1–2 (f2 D1): unattended jobs keep 25% of Claude's 5-hour window for the
    owner, and Claude takes developer tickets only under 50% of it."""
    cfg = load_config(REPO)
    assert (cfg.five_hour_reserve, cfg.developer_five_hour_cap) == (0.25, 0.5)
    extra = "five_hour_reserve = 0.2\ndeveloper_five_hour_cap = 0.4\n"
    repo = _repo(tmp_path, "")
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[claude]\n", "[claude]\n" + extra))
    cfg = load_config(repo)
    assert (cfg.five_hour_reserve, cfg.developer_five_hour_cap) == (0.2, 0.4)


def test_claude_codes_daily_update_is_on_unless_the_toml_turns_it_off(tmp_path, machine):
    """F407 D1: `[claude] update`, true when unset."""
    assert load_config(REPO).claude_update is True
    repo = _repo(tmp_path, "")
    toml = repo / ".softfield" / "project.toml"
    assert load_config(repo).claude_update is True
    toml.write_text(toml.read_text().replace("[claude]\n", "[claude]\nupdate = false\n"))
    assert load_config(repo).claude_update is False


def test_the_first_lead_agents_limit_is_read_and_is_0_unset(tmp_path, machine):
    """ADR 32 item 1 (F153 D1): with no setting, no lead ticket goes to the first agent."""
    assert load_config(REPO).lead_first_up_to == 0
    repo = _repo(tmp_path, "")
    toml = repo / ".softfield" / "project.toml"
    toml.write_text(toml.read_text().replace("[claude]\n", "[claude]\nlead_first_up_to = 4\n"))
    assert load_config(repo).lead_first_up_to == 4
    toml.write_text(toml.read_text().replace("= 4\n", '= "4"\n'))
    with pytest.raises(ConfigError, match="lead_first_up_to"):
        load_config(repo)


def test_the_repos_toml_declares_f1s_agents_and_roles(machine):
    """ADR 14 item 3, D6; f1-25 turns on Sonnet as a developer after local (ADR 15 item 6),
    with Opus to check Sonnet's merges (item 9); f1-26 shadows the checkpoint with Copilot."""
    cfg = load_config(REPO)
    local, opus, sonnet = "local-qwen3.6-35b-a3b", "claude-opus", "claude-sonnet"
    assert cfg.agents[local] == Agent(local, "opencode", "lmstudio/qwen/qwen3.6-35b-a3b", 5)
    assert (cfg.agents[opus].harness, cfg.agents[opus].model) == ("claude", "opus")
    assert (cfg.agents[sonnet].harness, cfg.agents[sonnet].model) == ("claude", "sonnet")
    assert all(1 <= agent.rating <= 10 for agent in cfg.agents.values())
    assert dict(cfg.roles) == {
        # f2-09: from their F2 jobs; Sonnet off first attempts (ADR 17 item 1, until f4-13)
        "developer": (local,),  # cloud developers off until a clean bench (owner, 2026-10-04)
        "last-attempt": (local,),
        "escalation": (opus,),
        "lead-ticket": (opus,),
        "review": (opus,),
        "narrative": (opus,),
        "planner": (opus,),  # the planning room (ADR 20 item 1)
        "checkpoint": (sonnet, opus),
        "checkpoint-shadow": (),  # off: the bench replaces shadowing (ADR 16 item 10)
        "checkpoint-stand-in": ("copilot-auto",),  # when Claude can't (ADR 16 item 9)
    }
    assert cfg.agents["copilot-auto"].harness == "copilot"
    assert cfg.agent_for("checkpoint").id == sonnet
    assert not hasattr(cfg, "checkpoint_model")


def test_the_cloud_developers_ratings_follow_their_f2_results(machine):
    """f2-09: gpt-oss-120b merged f2-13 at its first attempt and lost f2-06, so it stays a
    developer at its results' rating (5.1); nemotron-3-super blocked twice on f2-07 (4.3)."""
    cfg = load_config(REPO)
    assert cfg.agents["ollama-gpt-oss-120b"].rating == 5
    assert cfg.agents["ollama-nemotron-3-super"].rating == 4
    assert "ollama-nemotron-3-super" not in cfg.roles["developer"]


AGENTS_TOML = """
[agents.claude-opus]
harness = "claude"
model = "opus"
rating = 10

[agents.copilot-auto]
harness = "copilot"
model = "auto"
rating = 6
windows = [{ name = "month", capacity = 200 }]
"""


def test_an_agents_windows_are_seeds(tmp_path):
    """ADR 15 item 2: config values only seed a new agent's windows."""
    cfg = load_config(_repo(tmp_path, AGENTS_TOML + '[roles]\nreview = ["claude-opus"]\n'))
    assert cfg.agents["copilot-auto"].windows == (WindowSeed("month", 200.0),)
    assert cfg.agents["claude-opus"].windows == ()


LOCAL_TABLE = '[local_model]\nbase_url = "http://x"\nmodel = "m"\n'
LOCAL_AGENT = """
[agents.local-m]
harness = "opencode"
model = "lmstudio/m"
rating = 5
"""


def _machine_alone(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, text: str) -> Path:
    """A repo whose settings all come from the machine's file, ``text``."""
    machine = tmp_path / "factory.toml"
    machine.write_text(text, encoding="utf-8")
    monkeypatch.setenv(config.MACHINE_ENV, str(machine))
    (tmp_path / ".softfield").mkdir()
    (tmp_path / ".softfield" / "project.toml").write_text('[project]\nname = "x"\n')
    return tmp_path


def test_a_machine_with_no_local_agent_needs_no_local_model_table(tmp_path, monkeypatch):
    """F204 D4: Claude alone."""
    assert LOCAL_TABLE in MINIMAL_TOML
    text = MINIMAL_TOML.replace(LOCAL_TABLE, "") + AGENTS_TOML
    cfg = load_config(_machine_alone(tmp_path, monkeypatch, text))
    assert (cfg.lm_base_url, cfg.lm_model) == ("", "")
    assert cfg.agents["claude-opus"].model == "opus"


@pytest.mark.parametrize("table", ["", '[local_model]\nbase_url = "http://x"\n'])
def test_a_local_agent_without_its_local_model_table_is_a_config_error(
    tmp_path, monkeypatch, table
):
    text = MINIMAL_TOML.replace(LOCAL_TABLE, table) + LOCAL_AGENT
    repo = _machine_alone(tmp_path, monkeypatch, text)
    with pytest.raises(ConfigError, match=r"\[local_model\].*local-m"):
        load_config(repo)


def test_a_role_naming_an_undeclared_agent_is_a_config_error(tmp_path):
    repo = _repo(tmp_path, AGENTS_TOML + '[roles]\nreview = ["claude-opus", "claude-haiku"]\n')
    with pytest.raises(ConfigError, match=r"review.*claude-haiku"):
        load_config(repo)


@pytest.mark.parametrize("rating", ["0", "11", '"high"', "{ coding = 6 }"])
def test_an_agent_has_one_rating_from_1_to_10(tmp_path, rating):
    """ADR 15 item 9: one rating per agent, no longer coding and reviewing."""
    toml = AGENTS_TOML.replace("rating = 10", f"rating = {rating}")
    with pytest.raises(ConfigError, match="claude-opus"):
        load_config(_repo(tmp_path, toml))


def test_a_role_with_no_agent_is_a_config_error_when_asked_for(tmp_path):
    cfg = load_config(_repo(tmp_path, AGENTS_TOML))
    with pytest.raises(ConfigError, match="checkpoint"):
        cfg.agent_for("checkpoint")


def _agent_toml(harness: str, extra: str) -> str:
    return f'[agents.one]\nharness = "{harness}"\nmodel = "m"\nrating = 5\n{extra}\n'


@pytest.mark.parametrize("level", ["low", "medium", "high", "xhigh", "max"])
def test_a_claude_agent_may_say_how_hard_it_thinks(tmp_path, level):
    cfg = load_config(_repo(tmp_path, _agent_toml("claude", f'effort = "{level}"')))
    assert cfg.agents["one"].effort == level


def test_an_agent_without_an_effort_has_none(tmp_path):
    assert load_config(_repo(tmp_path, _agent_toml("claude", ""))).agents["one"].effort == ""


@pytest.mark.parametrize("value", ['"ultracode"', '"High"', '""', "3", '["high"]', "false"])
def test_a_level_that_isnt_one_of_the_five_is_refused(tmp_path, value):
    repo = _repo(tmp_path, _agent_toml("claude", f"effort = {value}"))
    with pytest.raises(ConfigError, match=r"\[agents\.one\].*low, medium, high, xhigh or max"):
        load_config(repo)


def test_the_developers_model_is_the_first_local_ones(tmp_path):
    """Switching developer is one line in `[roles]` (ADR 70)."""
    cfg = load_config(_repo(tmp_path))
    other = Agent("mine", "pi", "lmstudio/other", 5)
    claude = Agent("cloud", "claude", "sonnet", 7)
    agents = {**cfg.agents, "mine": other, "cloud": claude}
    chosen = replace(cfg, agents=agents, roles={**cfg.roles, "developer": ("cloud", "mine")})
    assert chosen.developer_model == "other"
    none = replace(chosen, roles={**cfg.roles, "developer": ("cloud",)})
    assert none.developer_model == cfg.lm_model


def test_copilot_takes_no_effort(tmp_path):
    repo = _repo(tmp_path, _agent_toml("copilot", 'effort = "high"'))
    with pytest.raises(ConfigError, match=r"\[agents\.one\].*copilot takes none"):
        load_config(repo)


@pytest.mark.parametrize("harness", ["opencode", "pi"])
def test_a_model_in_opencode_or_pi_takes_its_own_levels(tmp_path, harness):
    """ADR 70: `off` but not `max`, which is Claude Code's."""
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    cfg = load_config(_repo(tmp_path / "a", _agent_toml(harness, 'effort = "off"')))
    assert cfg.agents["one"].effort == "off"
    repo = _repo(tmp_path / "b", _agent_toml(harness, 'effort = "max"'))
    with pytest.raises(ConfigError, match=r"\[agents\.one\].*off, low, medium, high or xhigh"):
        load_config(repo)


def test_security_tests_and_the_leads_docs_are_protected():
    """ADR 07 items 4 and 14: developers may change tests, but not the ones guarding protected
    code, and not the lead's instructions or their own notes."""
    guarded = [
        "tests/runner/test_report.py",
        "tests/factory_dashboard/test_requests.py",
        "factory_dashboard/requests.py",
        ".softfield/project.toml",
        "runner/instructions/lead.md",
        "runner/instructions/author/owner.md",
        ".softfield/developer.md",
        "AGENTS.md",
    ]
    assert touching_protected(guarded, read_protected(REPO)) == sorted(guarded)


def test_ordinary_tests_are_not_protected():
    free = ["tests/runner/test_tasks.py", "tests/factory_dashboard/test_board.py"]
    assert touching_protected(free, read_protected(REPO)) == []


def test_the_package_ships_what_it_injects():
    """ADR 41 item 8: an install has only the package. A file the runner reads by name is there,
    and the wheel takes the whole of `runner`, so it ships."""
    wheel = tomllib.loads((Path(config.__file__).parents[1] / "pyproject.toml").read_text())
    assert "runner" in wheel["tool"]["hatch"]["build"]["targets"]["wheel"]["packages"]
    for name in ("rules.md", "lead.md", "developer.md", "bootstrap.md", "claude.md"):
        assert (config.INSTRUCTIONS / name).is_file(), name
    for name in ("owner.md", "known-range.md"):
        assert "~/.config/softfield/" in (config.INSTRUCTIONS / "author" / name).read_text(), name


def test_the_package_ships_the_workflow_page():
    """Jobs are given `config.HOME / "docs"`, and the instructions and tickets cite
    `docs/workflow.md`: the wheel carries that page, beside `runner`, and no other of `docs/`."""
    root = Path(config.__file__).parents[1]
    wheel = tomllib.loads((root / "pyproject.toml").read_text())
    shipped = wheel["tool"]["hatch"]["build"]["targets"]["wheel"].get("force-include", {})
    pages = {source: target for source, target in shipped.items() if source.startswith("docs")}
    assert pages == {"docs/workflow.md": "docs/workflow.md"}
    assert (root / "docs" / "workflow.md").is_file()


def _home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A home of the test's own: ``~`` is never the real one."""
    home = tmp_path / "home"
    monkeypatch.setenv("HOME", str(home))
    return home


def _projects(db: Path, *rows: tuple[str, str, str | None]) -> None:
    from runner import metrics

    conn = metrics.open_db(db)
    try:
        for name, repo, paused in rows:
            metrics.upsert_project(conn, name, repo=repo)
            metrics.set_project_paused(conn, name, paused)
    finally:
        conn.close()


def test_the_projects_root_is_the_machine_files_with_home_expanded(tmp_path, monkeypatch):
    """F122 D1: `[projects] root` wins over the projects' own folders."""
    home = _home(tmp_path, monkeypatch)
    machine = tmp_path / "factory.toml"
    machine.write_text('[projects]\nroot = "~/code"\n', encoding="utf-8")
    monkeypatch.setenv(config.MACHINE_ENV, str(machine))
    db = tmp_path / "m.sqlite"
    _projects(db, ("softfield", "/x/epayet/softfield", None))
    assert config.projects_root(db) == home / "code"


def test_without_a_root_it_is_the_folder_the_live_projects_share(tmp_path, monkeypatch):
    """F122 D1: a forgotten project's folder doesn't count, a paused one's does."""
    home = _home(tmp_path, monkeypatch)
    db = tmp_path / "m.sqlite"
    _projects(
        db,
        ("softfield", "/x/epayet/softfield", None),
        ("coucou", "/x/epayet/coucou", "paused by you"),
        ("old", "/elsewhere/old", "forgotten"),
    )
    assert config.projects_root(db) == Path("/x/epayet")
    _projects(db, ("ducks", "/y/ducks", None))
    assert config.projects_root(db) == home / "projects"  # no folder they all share


def test_with_no_project_and_no_root_it_is_projects_in_home(tmp_path, monkeypatch):
    home = _home(tmp_path, monkeypatch)
    db = tmp_path / "m.sqlite"
    assert config.projects_root(db) == home / "projects"
    assert not db.exists()  # reading makes no database


GUIDES = REPO / "runner" / "instructions" / "stacks"


def test_a_project_with_no_stacks_key_reads_the_python_guide(tmp_path):
    """F121 D7."""
    repo = _repo(tmp_path, '[project]\nname = "x"\n')
    load_config(repo)
    assert config.project_stacks(repo) == ("python",)
    assert config.stack_guides(REPO, repo) == [GUIDES / "python.md"]


def test_a_stack_with_no_guide_is_a_config_error_naming_it(tmp_path):
    repo = _repo(tmp_path, '[project]\nstacks = ["python", "javascript"]\n')
    with pytest.raises(ConfigError, match=r"runner/instructions/stacks/javascript\.md"):
        load_config(repo)
    # what only reads the guides goes on with those there: a terminal lead can still fix it
    assert config.stack_guides(REPO, repo) == [GUIDES / "python.md"]


def _project_guide(repo: Path, name: str, text: str = "# A guide\n") -> Path:
    path = repo / ".softfield" / "stacks" / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_a_projects_own_guide_is_looked_up_before_the_packaged_one(tmp_path):
    """F204 D7: a package install can't be written to, so the guide lives in the project."""
    repo = _repo(tmp_path, '[project]\nstacks = ["python", "javascript"]\n')
    javascript = _project_guide(repo, "javascript")
    load_config(repo)
    assert config.stack_guides(REPO, repo) == [GUIDES / "python.md", javascript]
    python = _project_guide(repo, "python")  # the project's wins over the package's
    assert config.stack_guides(REPO, repo) == [python, javascript]


def test_a_name_with_no_guide_anywhere_names_both_places(tmp_path):
    repo = _repo(tmp_path, '[project]\nstacks = ["javascript"]\n')
    with pytest.raises(ConfigError) as raised:
        load_config(repo)
    said = str(raised.value)
    assert ".softfield/stacks/javascript.md" in said
    assert "runner/instructions/stacks/javascript.md" in said


@pytest.mark.parametrize("value", ['"python"', "[1]", '["../lead"]', '[""]', "3"])
def test_stacks_is_a_list_of_guide_names_never_a_path(tmp_path, value):
    """The name makes a path whose file goes into a prompt."""
    repo = _repo(tmp_path, f"[project]\nstacks = {value}\n")
    with pytest.raises(ConfigError, match="stacks"):
        load_config(repo)
    assert config.stack_guides(REPO, repo) == []


def test_the_python_guides_checks_are_the_defaults(tmp_path):
    """D7: the lines a Python project starts from, copied by the setup session."""
    guide = (GUIDES / "python.md").read_text(encoding="utf-8")
    block = guide.split("```toml\n")[-1].split("```")[0]
    assert set(tomllib.loads(block)["checks"]) == {
        *("lint", "fix", "test", "fix_suffixes"),
        *("test_files", "fails_on_main", "skip_patterns"),
    }
    assert config.project_checks(_repo(tmp_path, block)) == config.Checks()


def test_is_test_file():
    checks = Checks()
    assert is_test_file("tests/test_x.py", checks)
    assert is_test_file("tests/unit/test_thing.py", checks)
    assert is_test_file("tests/browser/test_render.py", checks)
    assert not is_test_file("tests/e2e/test_display.py", checks)  # run apart, by run_e2e
    assert not is_test_file("tests/browser/conftest.py", checks)
    assert not is_test_file("coucou/test_utils.py", checks)


def test_is_test_file_reads_the_projects_globs():
    checks = Checks(test_files=("src/**/*.test.js", "tests/**/*.js"))
    assert is_test_file("src/a.test.js", checks)
    assert is_test_file("src/deep/er/a.test.js", checks)
    assert not is_test_file("src/a.js", checks)
    assert not is_test_file("tests/unit/test_thing.py", checks)
    assert not is_test_file("tests/e2e/a.js", checks)  # left out whatever the globs say
