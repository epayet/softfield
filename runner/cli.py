"""``softfield``: the deterministic build runner. No AI in here; see docs/workflow.md."""

import argparse
import contextlib
import os
import shutil
import subprocess
import sys
import tomllib
from dataclasses import replace
from datetime import date, datetime
from importlib import metadata
from pathlib import Path

from runner import (
    backfill,
    bench,
    checks,
    config,
    copilot,
    factory_plan,
    i18n,
    look,
    loop,
    metrics,
    notify,
    owner,
    procs,
    rating_store,
    report,
    requests,
    runs,
    self_update,
    session,
    settings,
    setup,
)
from runner.approvals import ticket_problems
from runner.card_docs import signed_off
from runner.config import (
    PROJECT_TOML,
    Config,
    ConfigError,
    load_config,
    machine_metrics_db,
    project_name,
)
from runner.due_reviews import RESTART
from runner.gates import layout_problems
from runner.gitops import Git, GitError
from runner.loop import run_session
from runner.milestone import (
    PARKED,
    milestone_metrics,
    milestone_summary,
    review_milestone,
    run_due_review,
    run_milestone,
)
from runner.session import RunnerError, local_agent
from runner.state import load_state, save_state
from runner.tasks import TaskError, milestone_arg


def _here() -> Path | None:
    """The project this folder is in: the nearest with a ``.softfield/project.toml``."""
    here = Path.cwd()
    return next((c for c in (here, *here.parents) if (c / PROJECT_TOML).is_file()), None)


def _repo() -> Path:
    if (repo := _here()) is None:
        raise SystemExit("run this inside a project: no .softfield/project.toml here or above")
    return repo


def _lan_address() -> str:
    """This machine's home-network address, for `runner dashboard --lan` (f5-03), as the
    phone's notifications open it (``notify.lan_ip``)."""
    try:
        return notify.lan_ip()
    except OSError as exc:
        raise RunnerError(f"no home-network address found ({exc}); give --host instead") from exc


def _today() -> date:
    return datetime.now().astimezone().date()


RESTARTED_ENV = "COUCOU_RUNNER_RESTARTED"  # set by `_restart` for the process it starts


def _switch_request(cfg: Config, switch: str, value: str) -> None:
    """`runner reserve` and `runner run --use-reserve`: the request the dashboard's switch
    writes (ADR 22 item 4), so both go by the same code. The command applies it at once
    (`_apply_requests`), unless a run is live: that run applies it at its next pick."""
    _request(cfg, requests.RESERVE, switch, value)


def _request(cfg: Config, kind: str, subject: str | None, value: str | None) -> None:
    """The owner's request as the dashboard writes it, for a console command."""
    conn = metrics.open_db(cfg.metrics_db)
    try:
        project = metrics.upsert_project(conn, cfg.project_name, repo=str(cfg.repo))
        metrics.add_request(conn, project, kind, subject, value, session.now().isoformat())
    finally:
        conn.close()


def _restart() -> None:
    """Carry on in a fresh process: Claude changed runner/, and Python keeps the old modules.
    The switches are in state.json, so nothing else is handed on."""
    print("runner: the runner's code changed; restarting.", flush=True)
    # -P: not from the folder it runs in, or Softfield's own work tree shadows ``live`` and
    # ``live`` never moves again (2026-10-29: 122 commits behind, the runner on task branches)
    argv_again = [sys.executable, "-P", "-m", "runner.cli", *sys.argv[1:]]
    env = dict(os.environ)
    env[RESTARTED_ENV] = "1"  # so `--use-reserve` doesn't start its 24 hours again
    os.execve(sys.executable, argv_again, env)  # noqa: S606 - our own interpreter and args


_UNLOADED: set[str] = set()  # projects whose project.toml didn't load, said once


def _project_configs() -> list[Config]:
    """The registered projects the runner works on, in the owner's order: not paused, being
    set up (ADR 48: the runner gives it its setup jobs alone, `loop.setting_up`) or paused by
    the owner (F124 D2: its planning and its requests still go, `session.project_pause`), with a
    ``.softfield/project.toml`` that loads (ADR 30 item 6). One that doesn't load is said."""
    db = machine_metrics_db()
    if not db.is_file():
        return []
    conn = metrics.open_db(db)
    try:
        rows = metrics.projects_in_order(conn)
    finally:
        conn.close()
    configs = []
    for row in rows:
        repo = Path(row.repo) if row.repo else None
        held = (
            row.paused not in (None, metrics.SETTING_UP)
            and metrics.paused_by_you(row.paused) is None
            and not metrics.is_archived(row)
        )
        if held or repo is None or not (repo / PROJECT_TOML).is_file():
            continue
        try:
            configs.append(load_config(repo))
        except (OSError, ValueError, KeyError, ConfigError) as exc:
            if row.name not in _UNLOADED:  # once, not every round
                _UNLOADED.add(row.name)
                print(f"runner: {row.name}'s {PROJECT_TOML} doesn't load ({exc}): skipped")
            continue
        _UNLOADED.discard(row.name)
    return configs


GUIDE = """
This computer, once
  softfield setup                check what it needs and write its settings
  softfield setup --again        answer its questions again, keeping the old file
  softfield config               show its settings and where each one lives
  softfield config edit          open them in your editor, then check them
Run
  softfield run                  every project, in the Projects page's order (Ctrl-C stops it)
  softfield run --here           only this folder's project
  softfield run --dry-run        what would run next, per project
Dashboard
  softfield dashboard --lan      serve it on the home Wi-Fi; it opens on /projects
Update
  softfield update               move to the newest Softfield
Projects
  softfield init                 set up this folder as a project, then Claude finishes with you
  softfield doctor               what a project still needs before it can be added
  softfield create               add the project to the factory once doctor passes
  softfield accept N | reject N  an ADR, in its project's folder
  softfield forget <name>        take a project off the list (its folder stays)
  softfield signoff <key>        sign a milestone off, in its project's folder
Always on
  softfield service install      services for the runner and dashboard (needs Linux with systemd)
All commands: softfield --help"""


def _paused_words(paused: str) -> str:
    """A project's ``paused`` in the guide: "paused by you since 09:00" for the owner's, else
    as it is ("setting up")."""
    since = metrics.paused_by_you(paused)
    return paused if since is None else loop.paused_by_you_since(since)  # "archived" as it is


def _version() -> str:
    """ "Softfield 0.1.0 on 0123abcde", to report a problem with (F204). The commit is the one
    the package records it was installed from, else its checkout's; with neither, the version
    alone. It never fails."""
    words = "Softfield"
    with contextlib.suppress(metadata.PackageNotFoundError, OSError):
        words += f" {metadata.distribution('softfield').version}"
    commit = self_update.read_record().commit
    # an installed tool's folder may sit inside someone's own repo: only a checkout's own
    if not commit and (config.HOME / ".git").exists():
        with contextlib.suppress(GitError, OSError):
            commit = Git(config.HOME).head()
    return f"{words} on {commit[:9]}" if commit else words


def _guide() -> int:
    """A bare `softfield`: whether a runner runs, the projects in order, and the commands."""
    configs = _project_configs()
    running = [cfg.project_name for cfg in configs if loop.live_run(cfg) is not None]
    print(f"{_version()} ({config.HOME})")
    if self_update.newer():
        print(self_update.NEWER)
    print("Runner: " + (f"running ({', '.join(running)})" if running else "not running"))
    db = machine_metrics_db()
    rows = []
    if db.is_file():
        conn = metrics.open_db(db)
        try:
            rows = metrics.projects_in_order(conn)
        finally:
            conn.close()
    if rows:
        print("Projects, in order:")
        for place, row in enumerate(rows, start=1):
            note = f"  ({_paused_words(row.paused)})" if row.paused else ""
            print(f"  {place}. {row.name}  {row.repo or ''}{note}")
    else:
        print("No project yet: set one up in its folder with `softfield init`.")
    print(GUIDE)
    return 0


def _update() -> int:
    """`softfield update` (F204 D11): an install from GitHub is upgraded by uv; the author's
    checkout moves ``live`` to main; any other install can't tell."""
    before = self_update.read_record()
    if before.followed:
        return _upgrade(str(before.commit))
    source = self_update.softfield_repo()
    if source is None:
        print(
            "softfield: can't tell where to update from: this install is neither from GitHub"
            " nor a checkout of Softfield's repo"
        )
        return 1
    moved = self_update.update_live(source)
    head = Git(config.HOME).head()[:9]
    if moved:
        print(f"The dashboard moves to Softfield's main ({head}) and reloads in a few seconds;")
        print("a running runner restarts on the same code at its next pick.")
    else:
        print(f"The dashboard is on Softfield's main already ({head}).")
    _bring_programs()
    return 0


def _upgrade(left: str) -> int:
    """uv's upgrade of an install on commit ``left``, and what to restart after a move."""
    if (failed := self_update.upgrade()) is not None:
        print(f"softfield: the update failed.\n{failed}")
        return 1
    now = self_update.read_record().commit
    if now == left:
        print(f"Softfield was the newest already ({left[:9]}).")
        _bring_programs()
        return 0
    print(f"Softfield moved from {left[:9]} to {now[:9] if now else 'a newer one'}.")
    _bring_programs()
    print("If they are open, restart `softfield run` and `softfield dashboard`.")
    units = setup.unit_dir()
    services = [name for name in setup.UNITS if (units / f"{name}.service").is_file()]
    if services:
        print(f"The services: systemctl --user restart {' '.join(services)}")
    return 0


def _forget(name: str, db: Path, *, ask: bool) -> int:
    """`softfield forget <name>`: off the Projects page and the runner's list. Its folder stays
    (delete it yourself); its history stays in the database, so past numbers still add up."""
    conn = metrics.open_db(db)
    try:
        row = next((p for p in metrics.projects_in_order(conn) if p.name == name), None)
        if row is None:
            print(f"softfield: no project {name}")
            return 1
        if ask:
            answer = input(f"Forget {name} ({row.repo})? Its folder stays. [y/N] ")
            if answer.strip().lower() not in ("y", "yes"):
                return 1
        metrics.set_project_paused(conn, name, metrics.FORGOTTEN)
    finally:
        conn.close()
    print(f"{name}: forgotten. Its folder stays: {row.repo}")
    print(f"A later `softfield init` under the name {name} will ask what to do with this entry.")
    return 0


def _ask_previous(said: str, choices: list[str]) -> str:
    """`softfield init`'s question about an old entry: the first choice is the default."""
    print(said)
    answer = input(f"What now? {' / '.join(choices)} [{choices[0]}] ").strip().lower()
    return answer or choices[0]


def _notify(action: str) -> int:
    """`softfield notify setup` and `test`: the phone's notifications through ntfy (ADR 31
    item 5), set in the machine's file, not a project's."""
    if action == "setup":
        machine = config.machine_file()
        try:
            topic, written = notify.setup(machine)
        except (OSError, tomllib.TOMLDecodeError) as exc:
            print(f"softfield: {machine} can't be read or written ({exc})")
            return 1
        print(f"{'Wrote' if written else 'Kept'} [notify] in {machine}.")
        print(f"In the ntfy app, subscribe to the topic: {topic}")
        return 0
    try:
        address = config.machine_ntfy()
    except (OSError, tomllib.TOMLDecodeError) as exc:
        print(f"softfield: the machine's settings can't be read ({exc})")
        return 1
    if address is None:
        print("softfield: no [notify] setting yet: run `softfield notify setup` first")
        return 1
    if (failed := notify.send("softfield", notify.TEST, "/projects")) is not None:
        print(f"softfield: ntfy.sh didn't take it. {failed}")
        return 1
    print(f"ntfy.sh took it: “softfield · {notify.TEST}” is on its way to your phone.")
    return 0


def _ask_setup(question: str, default: str) -> str:
    """One of `softfield setup`'s questions: Enter takes the default."""
    print(f"\n{question}")
    return input(f"[{default}] ").strip() or default


def _setup(given: setup.Answers, again: bool = False) -> int:
    """`softfield setup` (F204 D2): what is installed, the questions (D15), the machine's
    settings. A machine file already there is only checked, unless ``again`` asks to answer
    anew (D13)."""
    machine = config.machine_file()
    there = os.path.lexists(machine)
    anew, there = there and again, there and not again
    print("Checking this computer")
    findings, models = setup.machine_needs()
    if there:
        findings.append(setup.settings_finding())
    for title, needed in (("Needed:", True), ("Optional:", False)):
        print(title)
        for finding in findings:
            if finding.needed == needed:
                print(f"  {'ok' if finding.ok else '--'}  {finding.what}")
    if there:
        print(
            f"{machine} was there already: nothing was changed. `softfield config` shows it;"
            " `softfield setup --again` asks the questions again."
        )
    else:
        done = None
        try:
            present = setup.present_answers() if anew else None
            answers = setup.machine_answers(
                given, models, _ask_setup if sys.stdin.isatty() else None, present
            )
            if present is None:
                written = setup.write_machine(answers)
            else:
                done = setup.write_again(answers, present, _today())
                written = done.written
        except EOFError, KeyboardInterrupt:
            print(f"\nsoftfield: stopped: nothing was {'changed' if anew else 'written'}")
            return 1
        except (setup.SetupError, OSError, ValueError) as exc:
            print(f"softfield: {exc}")
            return 1
        print()
        for path in written:
            print(f"Wrote {path}: change it whenever you like.")
        if done is not None:
            _say_again(done)
        print(f"The database's copies go to {answers.backup}.")
        print(f"Projects started from the dashboard go to {answers.projects}.")
        for line in setup.who_does_what(answers):
            print(line)
    _bring_programs()
    ready = setup.passes(findings)
    if not ready:
        print("Before you go on, get what is marked -- under Needed.")
    print(setup.SETUP_NEXT)
    return 0 if ready else 1


def _bring_programs() -> None:
    if (line := setup.bring_programs()) is not None:
        print(line)


def _say_again(done: setup.Again) -> None:
    """What `setup --again` kept of the old file; a table's name only, as one holds a secret."""
    print(f"Your old settings are kept in {done.kept}.")
    if done.carried:
        print(f"Carried over from them: {', '.join(done.carried)}.")
    if done.dropped:
        print(f"Not carried over, the old local model's: {', '.join(done.dropped)}.")
    if done.changed:
        print("Your values not carried over (put one back with `softfield config edit`):")
        for line in done.changed:
            print(f"  {line}")


def _create(repo: Path, db: Path, quick: bool) -> int:
    """`softfield create`: everything `doctor` checks, and only when every needed check passes
    the project is registered, its cards published, its first card's planning asked for and the
    hand-over printed (F236 D1)."""
    name = project_name(repo)
    print(f"Checking {name} ({repo})")
    try:
        already = setup.in_factory(repo, db, name)
    except setup.SetupError as exc:
        print(f"softfield: {exc}")
        return 1
    if already:
        print(f"{name} is in the factory already: nothing changed.")
        return 0
    findings = setup.doctor(repo, db, run_checks=not quick)
    for finding in findings:
        print(f"{'ok' if finding.ok else '--'}  {finding.what}")
    if not setup.passes(findings):
        print(setup.CREATE_NOTHING)
        return 1
    try:
        host = _lan_address()
    except RunnerError:
        host = "127.0.0.1"
    card = setup.first_card(repo)
    setup.register(repo, db, name)
    setup.publish_cards(repo, name, db)  # on its desk at once
    print("The runner takes it from its next round, between two jobs.")
    planning = False
    if card is not None:  # the lead plans it without waiting for a message
        planning = setup.plan_first_card(name, card, db, session.now().isoformat())
    print(setup.hand_over(name, card, host, planning=planning))
    return 0


def _machine_command(args: argparse.Namespace) -> int:
    """The commands that need no project: `init` makes one, `service` serves them all, and
    `dashboard` outside a project opens on the first in the owner's order (ADR 30)."""
    db = machine_metrics_db()
    if args.command == "init":
        folder = Path.cwd()
        ask = _ask_previous if sys.stdin.isatty() else None
        name = setup.project_name(folder) or folder.name
        carry = setup.carrying_on(folder, db)
        carry_on = carry is not None
        if carry is not None:  # set up, not in the factory: nothing written (F236 D6)
            try:
                setup.same_main(args.main, config.project_main(folder))
            except setup.SetupError as exc:
                print(f"softfield: {exc}")
                return 1
            origin = carry
            print(f"{name} is set up but not in the factory yet: nothing written.")
            if args.no_claude:
                findings = setup.doctor(folder, db, run_checks=False)
                for finding in findings:
                    print(f"{'ok' if finding.ok else '--'}  {finding.what}")
                return 0 if setup.passes(findings) else 1
        else:
            try:
                origin, written = setup.init(
                    folder, db, args.previous, ask, args.yes, input if ask else None, args.main
                )
            except EOFError, KeyboardInterrupt:  # Ctrl-D or Ctrl-C at a question
                print("\nsoftfield: stopped before the setup was done")
                return 1
            except (setup.SetupError, GitError) as exc:
                print(f"softfield: {exc}")
                return 1
            name = setup.project_name(folder) or folder.name
            kind = "a new" if origin == "new" else "an existing"
            if written:
                print(f"{name}: set up as {kind} project, committed.")
                print("Wrote " + ", ".join(written) + ".")
            else:  # the files were here already, whatever the answer about the old entry
                carry_on = True
                print(f"{name}: set up here already, nothing written.")
            print(f"The factory works on {config.project_main(folder)}.")
            print(f"`softfield create` adds {name} to the factory when the setup is done.")
            if args.no_claude:
                print(f"Next: open Claude here and follow {setup.bootstrap()}.")
                return 0
        print("\n" + setup.NEXT + "\n")
        command = setup.claude_command(folder, origin, name, carry_on=carry_on)
        print(setup.folder_notice() + "\n")
        # a child, not execvp: what follows runs after the owner leaves Claude (F236 D5)
        subprocess.run(command, check=False, env=setup.claude_environment())
        if not setup.registered(db, name):
            print(f"\n{name} isn't in the factory yet.")
            print(
                "To finish: `softfield init` here again carries on with Claude, or"
                " `softfield create` adds it if it's ready."
            )
        return 0
    if args.command == "lead":
        command = setup.lead_command(Path.cwd(), args.claude_args)
        os.execvp(command[0], command)  # noqa: S606 - the owner's Claude, in their terminal
    if args.command == "forget":
        return _forget(args.name, db, ask=not args.yes)
    if args.command == "notify":
        return _notify(args.action)
    if args.command == "service":
        if shutil.which("systemctl") is None:  # before any file: a Mac has no systemd (F204 D8)
            print(
                "softfield: `softfield service install` needs Linux with systemd, and there is"
                " no systemctl here: nothing was written.\n"
                "`softfield run` and `softfield dashboard` in two terminals do the same work."
            )
            return 1
        for path in setup.install_units(setup.unit_dir(), Path.home(), local=args.local):
            print(f"Wrote {path}")
        if args.local:
            print("Only this computer can open the dashboard.")
        else:
            print(
                "Anyone on the same network can open the dashboard, with no password"
                " (`--local` keeps it on this computer)."
            )
        subprocess.run(["systemctl", "--user", "daemon-reload"], check=False)
        print("Start them, and at every boot:")
        print("  systemctl --user enable --now softfield-runner softfield-dashboard")
        print("A dashboard already running changes only once restarted:")
        print("  systemctl --user restart softfield-dashboard")
        print("Their logs: journalctl --user -u softfield-runner -f")
        print("To keep them up while you're logged out: loginctl enable-linger $USER")
        return 0
    conn = metrics.open_db(db)  # the dashboard, outside any project
    try:
        first = next(iter(metrics.projects_in_order(conn)), None)
    finally:
        conn.close()
    if first is None:
        print("runner: no project yet: set one up in its folder with `softfield init`")
        return 1
    return _serve_dashboard(args, args.db or db, first.name)


def _serve_dashboard(args: argparse.Namespace, db: Path, project: str) -> int:
    if not db.is_file():
        raise RunnerError(f"no metrics database at {db}; `softfield backfill` makes one")
    host = _lan_address() if args.lan else args.host or "127.0.0.1"
    from factory_dashboard import app  # FastAPI loads only for this command

    print(f"The factory dashboard: http://{host}:{args.port}/projects (Ctrl-C stops it)")
    if args.lan:
        print("Open that address on your phone, on the same Wi-Fi.")
    app.serve(db, project, port=args.port, host=host)
    return 0


def _run_projects(args: argparse.Namespace, restarted: bool) -> int:
    """`softfield run`: every project, from any folder (ADR 30 item 6)."""
    configs = _project_configs()
    if not configs:
        print("runner: no project to run: set one up in its folder with `softfield init`")
        return 1
    if getattr(args, "dry_run", False):
        # the factory's one list, as the run stores it (F279 D1)
        factory_plan.dry_run_factory(configs)
        return 0
    running = [cfg.project_name for cfg in configs if loop.live_run(cfg) is not None]
    if running:
        print(f"runner: a run is live already ({', '.join(running)}): one runner at a time")
        return 1
    if getattr(args, "use_reserve", None) is not None and not restarted:
        windows = ("week", "five_hour") if args.use_reserve == "both" else (args.use_reserve,)
        for cfg in configs:
            for switch in windows:
                _switch_request(cfg, switch.replace("-", "_"), "on")
    for cfg in configs:
        _apply_requests(cfg, cfg.metrics_db)
    review = lambda cfg, key, served: _review(cfg, cfg.repo, key, served)  # noqa: E731
    if loop.run_projects(
        _project_configs, review, escalate=not getattr(args, "no_escalate", False)
    ):
        _restart()
    return 0


def _review(cfg: Config, repo: Path, key: str, served: frozenset[int] = frozenset()) -> bool:
    """A review `runner run` found due (f4-20), and its verdict, as `runner milestone` gives
    them; whether to restart: a review that changed runner/ (state.json keeps its rounds).
    The caller restarts, so `softfield run` first closes the other projects' sessions: an
    exec from inside the review left Coucou's run live, and the new process refused to
    start beside it (2026-10-15). One parked for Claude is no stop and has no verdict yet:
    back to the queue (F53 D1). ``served``: the projects whose Run this now stops it (F416)."""
    stop = run_due_review(cfg, key, served)
    if stop == RESTART:
        return True
    if stop == PARKED:
        return False
    if signed_off(repo, key):  # signed off while the review ran: no verdict reopens it (F186 D1)
        return False
    state = load_state(cfg.runs_dir / "state.json")
    _, text = owner.verdict(repo, key, state, stop, db=cfg.metrics_db)
    owner.record_verdict(repo, text)
    print("\n" + text, end="", flush=True)
    return False


# The checks never apply the owner's requests: they run inside jobs, on task branches, and as
# the pre-commit hook, in the middle of someone else's commit. Nor does a look (ADR 28 item
# 3): it runs inside a planner or a review job and writes nothing.
_NO_REQUESTS = ("check-all", "check-layout", "check-i18n", "check-tickets", "look")


def _apply_requests(cfg: Config, db: Path) -> None:
    """The owner's requests from the dashboard made while nothing ran (f5 D2): the next
    command applies them first, and turns off the switches whose 24 hours are over. A live
    run applies its own, at its next pick."""
    state_path = cfg.runs_dir / "state.json"
    try:
        if loop.live_run(replace(cfg, metrics_db=db)) is not None:
            return
        state = load_state(state_path)
        lines = requests.apply_requests(cfg.repo, db, session.now(), state, cfg.backup)
        if lines:
            save_state(state, state_path)
    except Exception as exc:
        print(
            f"runner: the owner's requests weren't read ({type(exc).__name__}: {exc})",
            file=sys.stderr,
        )
        return
    for line in lines:
        print(f"runner: the owner's request: {line}", flush=True)


def main(argv: list[str] | None = None) -> int:
    procs.stop_on_sigterm()
    parser = argparse.ArgumentParser(prog="softfield", description=__doc__)
    parser.add_argument("--version", action="store_true", help="the version and commit it runs")
    sub = parser.add_subparsers(dest="command")
    run = sub.add_parser(
        "run",
        help="every registered project's queue, in the owner's order, reviewing each milestone"
        " it finishes (the default)",
    )
    run.add_argument("--here", action="store_true", help="only this folder's project")
    run.add_argument("--once", action="store_true", help="stop after one task (this project)")
    run.add_argument("--dry-run", action="store_true", help="show what would run next")
    run.add_argument("--no-escalate", action="store_true", help="don't call Claude on escalations")
    run.add_argument(
        "--use-reserve",
        nargs="?",
        const="both",
        choices=("both", "week", "five-hour"),
        help="turn on the reserve switches (both, or one window's) for 24 hours as it starts",
    )
    reserve = sub.add_parser(
        "reserve", help="the owner: let the factory use Claude's reserve, for 24 hours (ADR 22)"
    )
    reserve.add_argument("window", choices=("week", "five-hour"))
    reserve.add_argument("value", choices=("on", "off"))
    lead = sub.add_parser("lead", help="a terminal lead session with the factory's context")
    lead.add_argument("claude_args", nargs="*", help="passed on to claude, after --")
    sub.add_parser(
        "pause",
        help="the owner: stop the job in hand, its work kept, and hold the factory (ADR 64)",
    )
    sub.add_parser("resume", help="the owner: let a paused factory go on")
    milestone = sub.add_parser(
        "milestone", help="run a whole milestone: tickets, review, then a verdict (ADR 12)"
    )
    milestone.add_argument("number", help="4 for M4, or a key like f1")
    milestone.add_argument("--base", help="git ref it started from (default <key>-start)")
    signoff = sub.add_parser("signoff", help="the owner: mark a milestone done and tag it")
    signoff.add_argument("number", help="4 for M4, or a key like f1")
    signoff.add_argument("--force", action="store_true", help="even with tickets left")
    signoff.add_argument(
        "--score", type=int, help="optional, 1-10: how the result felt on the devices"
    )
    queue = sub.add_parser(
        "queue", help="the owner: move a ticket from .softfield/tasks/later to ready"
    )
    queue.add_argument("ticket", help="its id, or a unique prefix like m4-12")
    for name in ("accept", "reject"):
        decide = sub.add_parser(name, help=f"the owner: {name} an ADR")
        decide.add_argument("number", type=int)
    review = sub.add_parser("review", help="run the milestone review loop")
    review.add_argument("--milestone", required=True)
    review.add_argument("--base", help="git ref the milestone started from (default mN-start)")
    status = sub.add_parser("status", help="milestone metrics so far")
    status.add_argument("--milestone", required=True)
    commits = sub.add_parser("commits", help="list the commits the local model made")
    commits.add_argument("--milestone", required=True)
    commits.add_argument("--base", help="git ref to list from (default mN-start)")
    check_all = sub.add_parser("check-all", help="every check; non-zero exit on any failure")
    check_all.add_argument("--fix", action="store_true", help="format and autofix first")
    check_all.add_argument("--task", help="the task being worked on (keeps its own tests in)")
    check_all.add_argument("--hook", action="store_true", help="as the pre-commit hook")
    sub.add_parser("check-layout", help="check unit test file naming")
    sub.add_parser("check-i18n", help="check every user-facing string has a French translation")
    check_tickets = sub.add_parser(
        "check-tickets", help="what Approve would refuse in drafted tickets (read-only)"
    )
    check_tickets.add_argument(
        "tickets", nargs="*", help="ticket files (default: every one in .softfield/tasks/later/)"
    )
    look_cmd = sub.add_parser(
        "look",
        help="read-only: a SELECT on the metrics database, or a dashboard page as text (ADR 28)",
    )
    look_what = look_cmd.add_subparsers(dest="what", required=True)
    look_sql = look_what.add_parser(
        "sql", help="the rows of one SELECT; `PRAGMA table_list` and `table_info(<table>)` too"
    )
    look_sql.add_argument("query", nargs="?", help="one statement, in quotes")
    look_sql.add_argument(
        "--app",
        nargs="?",
        const=True,  # bare: this project's
        metavar="PROJECT",
        help="read the database of this project's app (ADR 56), or of PROJECT's (ADR 60)",
    )
    look_page = look_what.add_parser(
        "page", help="a dashboard page as plain text, or its data as is (/line/live)"
    )
    look_page.add_argument(
        "address", help="its path, e.g. /, /planning or /memory#part-project (start at that id)"
    )
    look_page.add_argument(
        "--from",
        dest="start",
        metavar="WORDS_OR_NUMBER",
        help="start at the line with these words, or after this many characters",
    )
    look_what.add_parser("disk", help="where the factory's disk space went, with sizes")
    copilot_review = sub.add_parser(
        "copilot-review", help="one read-only Copilot prompt (f1's probes; capped per day)"
    )
    copilot_review.add_argument("prompt", nargs="?", default="")
    copilot_review.add_argument("--model", help="a Copilot model name (default: Copilot's)")
    copilot_review.add_argument("--copilot-help", action="store_true", help="copilot --help")
    github_get = sub.add_parser("github-get", help="a GET on GitHub's API, e.g. /user")
    github_get.add_argument("path")
    backfill_cmd = sub.add_parser(
        "backfill", help="load past milestones into the metrics database from their logs"
    )
    backfill_cmd.add_argument("--db", type=Path, help="the database (default: [metrics] db)")
    bench_cmd = sub.add_parser(
        "bench", help="replay finished tickets for chosen agents, off main (ADR 14 item 8)"
    )
    bench_cmd.add_argument(
        "tickets", nargs="+", help="finished tickets, e.g. m4-09-…; with --review, milestones"
    )
    bench_cmd.add_argument(
        "--agents", nargs="+", required=True, help="agent ids from the machine's factory.toml"
    )
    bench_cmd.add_argument(
        "--review",
        action="store_true",
        help="replay the milestones' checkpoints and score the findings (ADR 16 item 10)",
    )
    ratings_cmd = sub.add_parser("ratings", help="each agent's rating now (ADR 15 item 9)")
    ratings_cmd.add_argument(
        "--replay",
        action="store_true",
        help="first recompute every agent's from its estimate under ADR 24",
    )
    ratings_cmd.add_argument(
        "--void-benches-before",
        type=datetime.fromisoformat,
        metavar="ISO_TIME",
        help="first void the OpenCode agents' ticket benches started before then (f7-07)",
    )
    ratings_cmd.add_argument("--db", type=Path, help="the database (default: [metrics] db)")
    report_cmd = sub.add_parser(
        "report", help="write a milestone's numbers into .softfield/reviews/<key>.md"
    )
    report_cmd.add_argument("number", help="4 for M4, or a key like f1")
    report_cmd.add_argument("--db", type=Path, help="the database (default: [metrics] db)")
    dashboard = sub.add_parser(
        "dashboard", help="serve the factory dashboard at 127.0.0.1 until Ctrl-C (ADR 13)"
    )
    dashboard.add_argument("--port", type=int, default=8765)
    dashboard.add_argument(
        "--host", help="the address to listen on (default 127.0.0.1), e.g. this machine's LAN IP"
    )
    dashboard.add_argument(
        "--lan", action="store_true", help="listen on this machine's home-network address"
    )
    dashboard.add_argument("--db", type=Path, help="the database (default: [metrics] db)")
    setup_cmd = sub.add_parser(
        "setup",
        help="make this computer ready: check what is installed, ask six questions, write its"
        " settings (F204)",
    )
    setup_cmd.add_argument(
        "--again",
        action="store_true",
        help="ask again on a computer already set up; the old settings file is kept",
    )
    setup_cmd.add_argument(
        "--lead",
        choices=tuple(setup.CLAUDE_AGENTS),
        help="which Claude model leads, without asking (opus without a terminal)",
    )
    setup_cmd.add_argument(
        "--effort",
        choices=(setup.OWN_EFFORT, *config.EFFORTS),
        help="how hard the lead thinks, without asking; default is Claude Code's own choice",
    )
    setup_cmd.add_argument(
        "--developer",
        choices=("sonnet", "opus", "local", "claude"),
        help="who writes the code, without asking (claude means sonnet)",
    )
    setup_cmd.add_argument("--model", help="with --developer local: the model's name in LM Studio")
    setup_cmd.add_argument(
        "--opinions",
        choices=("mine", "author"),
        help="whose opinions the lead starts from: a short page of your own, or the author's",
    )
    setup_cmd.add_argument(
        "--backup", metavar="FOLDER", help="where the copies of the factory's database go"
    )
    setup_cmd.add_argument(
        "--projects",
        metavar="FOLDER",
        help="which folder gets the projects started from the dashboard, without asking"
        " (`init` uses the folder it is run in)",
    )
    config_cmd = sub.add_parser(
        "config", help="this computer's settings and where each one lives; `config edit` opens them"
    )
    config_cmd.add_argument("action", nargs="?", choices=("edit",))
    init = sub.add_parser(
        "init", help="set this folder up as a project, new or existing, then open Claude (ADR 30)"
    )
    init.add_argument("--no-claude", action="store_true", help="write the files only")
    init.add_argument(
        "--previous",
        choices=("continue", "keep", "fresh"),
        help="what to do with an old entry of the same name, without asking"
        " (fresh deletes it: needs --yes)",
    )
    init.add_argument("--yes", action="store_true", help="confirm `--previous fresh`")
    init.add_argument(
        "--main",
        metavar="BRANCH",
        help="the branch you are on is the project's main, without asking (one not named main"
        " or master needs it without a terminal)",
    )
    doctor = sub.add_parser("doctor", help="whether this project is ready for the web (ADR 30)")
    doctor.add_argument("--quick", action="store_true", help="skip running check-all")
    create = sub.add_parser(
        "create", help="add this project to the factory once `softfield doctor` passes (F236)"
    )
    create.add_argument("--quick", action="store_true", help="skip running check-all")
    forget = sub.add_parser(
        "forget", help="take a project off the Projects page and the runner's list (not its folder)"
    )
    forget.add_argument("name")
    forget.add_argument("--yes", action="store_true", help="don't ask to confirm")
    service = sub.add_parser(
        "service",
        help="the runner and the dashboard as systemd services (needs Linux with systemd)",
    )
    service.add_argument("action", choices=("install",))
    service.add_argument(
        "--local",
        action="store_true",
        help="the dashboard, which has no password, opens on this computer only",
    )
    notify_cmd = sub.add_parser(
        "notify", help="notifications to your phone through ntfy (ADR 31): set up, or test"
    )
    notify_cmd.add_argument("action", choices=("setup", "test"))
    sub.add_parser("update", help="move to the newest Softfield (F204)")
    args = parser.parse_args(argv)
    if getattr(args, "lan", False) and args.host:
        dashboard.error("--lan finds this machine's address itself: give --lan or --host, not both")
    if args.command == "look" and args.what == "sql" and args.query is None:
        if not isinstance(args.app, str):
            look_sql.error("the following arguments are required: query")
        args.query, args.app = args.app, True  # `--app "SELECT …"`: its word is the query
    restarted = os.environ.pop(RESTARTED_ENV, None) == "1"
    if args.version:
        print(_version())
        return 0
    if args.command is None:
        return _guide()
    if args.command == "update":
        return _update()
    if args.command == "setup":
        flags = setup.Answers(
            args.developer,
            args.model,
            args.opinions,
            args.backup,
            args.lead,
            args.effort,
            args.projects,
        )
        return _setup(flags, args.again)
    if args.command == "config":
        return settings.edit() if args.action == "edit" else settings.show(_here())
    every_project = args.command == "run" and not (args.here or args.once)
    no_settings = not config.machine_file().is_file()
    if no_settings and (every_project or args.command in ("init", "doctor")):
        print(f"softfield: {setup.SETTINGS_FIRST}")
        return 1
    if args.command == "run":
        procs.sweep_tmp()  # what runners killed by a reboot or a SIGKILL left (f175 D3)
    if every_project:
        return _run_projects(args, restarted)
    if args.command in ("init", "lead", "service", "forget", "notify") or (
        args.command == "dashboard" and _here() is None
    ):
        return _machine_command(args)

    repo = _repo()
    try:
        cfg = load_config(repo)
    except KeyError:
        if not no_settings:
            raise
        print(f"softfield: {setup.SETTINGS_FIRST}")  # the missing key is the machine's to give
        return 1
    dry_run = getattr(args, "dry_run", False)
    use_reserve = getattr(args, "use_reserve", None)
    if args.command == "reserve":
        _switch_request(cfg, args.window.replace("-", "_"), args.value)
    elif args.command in (requests.PAUSE, requests.RESUME):
        _request(cfg, args.command, None, None)
    elif use_reserve is not None and not restarted and not dry_run:
        # a restart keeps the first 24 hours, or their end
        for switch in ("week", "five_hour") if use_reserve == "both" else (use_reserve,):
            _switch_request(cfg, switch.replace("-", "_"), "on")
    if args.command not in _NO_REQUESTS and not dry_run:
        _apply_requests(cfg, getattr(args, "db", None) or cfg.metrics_db)
    try:
        if args.command in (None, "run"):
            while True:
                ran = run_session(
                    cfg,
                    once=getattr(args, "once", False),
                    dry_run=getattr(args, "dry_run", False),
                    escalate=not getattr(args, "no_escalate", False),
                )
                if ran is not None and ran.restart:
                    _restart()  # `runner run` is the standing command (ADR 17): it carries on
                if ran is None or (ran.review is None and not ran.idle):
                    break
                if ran.review is not None and _review(cfg, repo, ran.review):
                    _restart()  # else back to the queue (f4-20)
        elif args.command == "milestone":
            key = milestone_arg(repo, args.number)
            owner.rerun_started(repo, key, db=cfg.metrics_db)
            stop = run_milestone(cfg, key, args.base or f"{key}-start")
            if stop == RESTART:
                _restart()  # an escalation changed the runner (ADR 12)
            if stop == PARKED:  # no verdict yet, as in `_review` (F219 D3)
                print(f"\n{key}: its review goes on once its fix is done: Claude's week holds it.")
                return 0
            if signed_off(repo, key):  # as in `_review` (F186 D1)
                print(f"\n{key} is signed off: no verdict.")
                return 0
            state = load_state(cfg.runs_dir / "state.json")
            code, text = owner.verdict(repo, key, state, stop, db=cfg.metrics_db)
            owner.record_verdict(repo, text)
            print("\n" + text, end="")
            return code
        elif args.command == "signoff":
            key = milestone_arg(repo, args.number)
            owner.signoff(
                repo, key, _today(), force=args.force, db=cfg.metrics_db, score=args.score
            )
            print(f"{key.upper()} signed off and tagged {key}-done.")
        elif args.command == "queue":
            print(f"{loop.queue_ticket(cfg, args.ticket)}: back in .softfield/tasks/ready/.")
        elif args.command == "reserve":
            if loop.live_run(cfg) is not None:  # `_apply_requests` left it to the run
                print(f"runner: a run is live: the run turns it {args.value} at its next pick.")
        elif args.command in (requests.PAUSE, requests.RESUME):
            if loop.live_run(cfg) is not None:  # `_apply_requests` left it to the run
                stops = "stops the job in hand, its work kept, and pauses"
                then = stops if args.command == "pause" else "resumes"
                print(f"runner: a run is live: it {then}.")
        elif args.command in ("accept", "reject"):
            decision = "Accepted" if args.command == "accept" else "Rejected"
            path = owner.decide_adr(repo, args.number, decision, _today(), db=cfg.metrics_db)
            print(f"{path.relative_to(repo)}: {decision}.")
        elif args.command == "review":
            key = milestone_arg(repo, args.milestone)
            stop = review_milestone(cfg, key, args.base or f"{key}-start")
            print(f"Review loop stopped: {stop}")
        elif args.command == "status":
            key = milestone_arg(repo, args.milestone)
            m = milestone_metrics(repo, key)
            print(f"done {m.done}, escalated {m.escalated}, attempts {m.attempts}")
            print(milestone_summary(repo, key))
        elif args.command == "commits":
            found = Git(repo).local_model_commits(
                args.base or f"{milestone_arg(repo, args.milestone)}-start"
            )
            for c in found:
                print(f"{c.sha[:9]}  {c.task}  attempts {c.attempts}  {c.size} lines  ({c.author})")
            print(f"{len(found)} local-model commit(s)")
        elif args.command == "check-all":
            if args.hook and checks.hook_can_skip(Git(repo).staged_files()):
                return 0
            for name in checks.GIT_HOOK_ENV:  # never let tests' git reach this repo's index
                os.environ.pop(name, None)
            results = checks.check_all(repo, cfg.gate_timeout, task_id=args.task, fix=args.fix)
            print(checks.render(results), end="")
            return 0 if all(r.ok for r in results) else 1
        elif args.command == "check-i18n":
            problems = i18n.regenerated_problems(repo, cfg.gate_timeout)
            problems += i18n.compiled_out_of_date(repo)
            print("\n".join(problems) or "translations OK")
            return 1 if problems else 0
        elif args.command == "copilot-review":
            if args.copilot_help:
                cmd = ["copilot", "--help"]
                proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
                print(proc.stdout + proc.stderr, end="")
                return proc.returncode
            if not args.prompt:
                raise copilot.CopilotError("a prompt is needed")
            print(copilot.probe_review(repo, args.prompt, args.model, _today()))
        elif args.command == "github-get":
            cmd = copilot.github_get_command(args.path)
            proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
            print(proc.stdout + proc.stderr, end="")
            return proc.returncode
        elif args.command == "backfill":
            conn = metrics.open_db(args.db or cfg.metrics_db)
            try:
                summary = backfill.backfill(conn, repo, cfg.runs_dir, local_agent=local_agent(cfg))
            finally:
                conn.close()
            print(backfill.render(summary), end="")
        elif args.command == "bench" and args.review:
            keys = [milestone_arg(repo, m) for m in args.tickets]
            replayed = bench.run_review_bench(cfg, keys, args.agents)
            for replay in replayed.reviews:
                print(
                    f"{replay.milestone} checkpoint {replay.checkpoint}  {replay.agent:<28}"
                    f" {replay.outcome}: {replay.note}"
                )
                for f in replay.score.unscored if replay.score else ():
                    where = f"{f.file}:{f.line}" if f.line else f.file or "?"
                    print(f"    new, for you to judge: [{f.severity}] {where} {f.summary}")
            if replayed.stopped:
                print(f"Stopped: {replayed.stopped}")
                return 1
        elif args.command == "bench":
            benched = bench.run_bench(cfg, args.tickets, args.agents)
            for r in benched.results:
                print(f"{r.ticket}  {r.agent:<28} {r.outcome} (attempt {r.attempts})")
            if benched.stopped:
                print(f"Stopped: {benched.stopped}")
                return 1
        elif args.command == "ratings":
            conn = metrics.open_db(args.db or cfg.metrics_db)
            try:
                start = rating_store.starting_ratings(cfg)
                project = metrics.upsert_project(conn, project_name(repo), repo=str(repo))
                if (cut_off := args.void_benches_before) is not None:
                    if cut_off.tzinfo is None:
                        raise RunnerError(f"--void-benches-before {cut_off}: give its time zone")
                    voided = rating_store.void_benches_before(conn, project, cfg.agents, cut_off)
                    print(f"Voided {sum(voided.values())} bench jobs before {cut_off}:")
                    for agent, count in sorted(voided.items()):
                        print(f"{agent:<28} {count}")
                    print()
                if args.replay:
                    print("Replayed under ADR 24:")
                    for redone in rating_store.replay_ratings(conn, project, start, session.now()):
                        moved = f"→ {redone.after:.2f}" if redone.written else "unchanged"
                        print(
                            f"{redone.agent:<28} {redone.before:.2f} {moved},"
                            f" {redone.games} coding games"
                        )
                    print()
                current, _ = rating_store.standing(conn, start)
            finally:
                conn.close()
            for agent, rating in sorted(current.items(), key=lambda item: -item[1]):
                print(f"{agent:<28} {rating:.2f}")
        elif args.command == "report":
            key = milestone_arg(repo, args.number)
            path = report.write_milestone_report(repo, args.db or cfg.metrics_db, key)
            print(f"{path.relative_to(repo)}: {key.upper()}'s numbers written.")
        elif args.command == "dashboard":
            return _serve_dashboard(args, args.db or cfg.metrics_db, project_name(repo))
        elif args.command == "doctor":
            print(f"Checking {project_name(repo)} ({repo})")
            adr = setup.proposed_adr_00(repo)
            if adr is not None and sys.stdin.isatty():  # its review is the setup's last step
                print(f"ADR 00 waits for you: {adr.relative_to(repo)}")
                if input("Accept ADR 00 now? [y/N] ").strip().lower() in ("y", "yes"):
                    path = owner.decide_adr(repo, 0, "Accepted", _today(), db=cfg.metrics_db)
                    print(f"{path.relative_to(repo)}: Accepted.")
            findings = setup.doctor(repo, cfg.metrics_db, run_checks=not args.quick)
            for finding in findings:
                print(f"{'ok' if finding.ok else '--'}  {finding.what}")
            if not setup.passes(findings):
                return 1
            name = project_name(repo)
            if not setup.registered(cfg.metrics_db, name):
                print(f"Ready: `softfield create` adds {name} to the factory.")
        elif args.command == "create":
            return _create(repo, cfg.metrics_db, args.quick)
        elif args.command == "check-tickets":
            given = args.tickets or sorted(
                p.relative_to(repo).as_posix()
                for p in (repo / ".softfield" / "tasks" / "later").glob("*.md")
            )
            problems = ticket_problems(repo, given)
            print("\n".join(problems) or "tickets OK")
            return 1 if problems else 0
        elif args.command == "look":
            if args.what == "sql":
                if args.app is None:
                    print(look.sql(cfg.metrics_db, args.query))
                elif args.app is True:
                    print(look.app_sql(repo, args.query))
                else:
                    print(look.app_sql_named(machine_metrics_db(), args.app, args.query))
            elif args.what == "disk":
                run_logs = repo / ".softfield" / "var" / "runs"
                print(look.disk(cfg.metrics_db, bench.bench_dir(cfg), run_logs))
            else:
                print(look.page(cfg.metrics_db, project_name(repo), args.address, args.start))
        elif args.command == "check-layout":
            problems = layout_problems(repo)
            print("\n".join(problems) or "layout OK")
            return 1 if problems else 0
    except (
        RunnerError,
        owner.OwnerError,
        TaskError,
        copilot.CopilotError,
        report.ReportError,
        look.LookError,
    ) as exc:
        print(f"runner: {exc}", file=sys.stderr)
        return 1
    finally:
        # A Ctrl-C or a crash leaves no run looking alive or on the reserve (f2-03). A
        # self-restart ended its run before `execve`, and the new run keeps the yes.
        runs.end_open_runs()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
