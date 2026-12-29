"""The factory line (f3 D11): what the map at ``/floor`` (``line_page.py``) shows, and the
worked example for a drawing. ``live_line`` builds one JSON document holding every rule;
``static/factory.js`` only draws it (and lays it out), so its tests are on this document, plus
browser tests of the map.

- **Stations** (ids fixed): the field (seeds, planting, rows), the queue, the lead, the
  reviewers, the developer bay, the checks (the runner's gates, not an agent), merged, ripe and
  the stash. One machine per agent, on the station its roles give it.
- **Trips**, from the jobs (D10, on D11's belts): a job's start brings its crate to its station,
  on the belt from where it waits; its end sends it on (``_after``). A checkpoint is a batch
  crate, ``merged→reviewers``, then off the floor. A move with no belt (a direction, a parked
  lead ticket going back to the queue) simply moves the crate.
- **Today**: each belt counts its trips since local midnight (``now``'s own midnight), and is
  ``carrying`` while a live job's crate came on it.
- **The field**: rows are milestones with ready or running tickets, ripe ones have every
  ticket merged and wait for the owner's sign-off, the stash holds signed-off ones, seeds are
  tickets set aside (``later``, which lists them), planting counts the cards being planned
  with the owner (``field._planting``). Its five stations' counts come from the board's cards
  (``board.py``), one each: seed, sprouting, planted, ripe, harvested; at a past ``at``,
  which the board doesn't know, from ``field``. Live, ``field.planted`` is the board's planted
  cards in its order, the map's tiles (F199 D4); a past moment has none.
- **The queue** (F339 D5): the ready tickets and due reviews in the order of the plan the runner
  stored, with its waits; at a past ``at``, which the plan doesn't know, by ticket number.
- **The strip** (F199 D6): the Overview shows only ``glance``.
- **A wait** (f9-01): while the live run waits instead of working, ``wait`` names the one
  machine or station it waits at and says for what (``_wait``); the floor draws it clogged.
- **Any moment** (f3-06): ``live_line(..., at=t)`` applies the same rules to the jobs whose
  times cover ``t`` (an unfinished one until its run's last heartbeat) and to each ticket's
  state then, rebuilt from its trips.
- **Every project** (F132 D9): one floor, as the factory has one set of machines. Given
  ``projects`` (the factory-wide views pass ``every_project``), the field, the queue, the
  machines' crates, merged and the belts are every project's; a ticket id is unique only inside
  its project, so crates, tickets and states are keyed by (project, ticket), and every crate
  says its project.
"""

import math
import re
import sqlite3
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlencode

from fastapi import Request
from fastapi.responses import Response

from factory_dashboard import board, queries
from factory_dashboard.field import _LONG_AGO, _natural, _project_field, _when
from factory_dashboard.overview import LIVE, live_runs
from factory_dashboard.queries import DEVELOPER_ROLES, _config
from runner import dispatch, loop, metrics, session
from runner.config import Config
from runner.tasks import milestone_order, short_key

STATIONS = {
    "seeds": "Seeds",
    "planting": "Planting",
    "rows": "Planted rows",
    "queue": "Queue",
    "lead": "The lead",
    "reviewers": "Reviewers",
    "developers": "Developer bay",
    "checks": "Checks",
    "merged": "Merged today",
    "ripe": "Ripe",
    "stash": "Harvest stash",
}
BELTS = {  # D11's ids, and the words on them
    "seeds→planting": "sprouting",
    "planting→rows": "planted",
    "rows→queue": "tickets",
    "queue→lead": "lead tickets",
    "queue→developers": "developer",
    "lead→checks": "lead's work: to checks",
    "developers→checks": "to checks",
    "checks→developers": "failed: retry",
    "checks→lead": "failed twice: Sonnet's last try · 3×: escalation",
    "checks→merged": "merged",
    "merged→ripe": "ripened",
    "ripe→stash": "your sign-off",
    "merged→reviewers": "checkpoints",
}
FIELD_BELTS = ("seeds→planting", "planting→rows", "rows→queue")  # not counted until f3-08
REVIEWER_ROLES = ("checkpoint", "checkpoint-stand-in", "checkpoint-shadow")
LEAD_ROLES = ("lead-ticket", "direction", "escalation", "review", "narrative")
TICKET_ROLES = ("developer", "last-attempt", "direction", "escalation", "lead-ticket")
BATCH_ROLES = (*REVIEWER_ROLES, "review")
STAND_IN = "checkpoint-stand-in"
MACHINE_STATIONS = ("lead", "reviewers", "developers")
SEEN = "line_seen"  # the cookie: when the owner last opened the Overview or the map

type Projects = str | Sequence[str]  # one project's name, or several
type Key = tuple[str, str]  # (project, ticket): a ticket id is unique only inside its project


def _listed(projects: Projects) -> list[str]:
    return [projects] if isinstance(projects, str) else list(projects)


def _among(names: Sequence[str]) -> str:
    """The SQL test that ``p.name`` is one of ``names``, for ``names`` as its parameters."""
    return f"p.name IN ({', '.join('?' * len(names))})"


def _station(roles: Iterable[str]) -> str | None:
    """The station a set of roles puts an agent on: the lead's roles first, then reviewing."""
    found = set(roles)
    for station, own in (
        ("lead", LEAD_ROLES),
        ("reviewers", REVIEWER_ROLES),
        ("developers", DEVELOPER_ROLES),
    ):
        if found & set(own):
            return station
    return None


@dataclass(frozen=True)
class Job:
    id: int
    ticket: str | None
    done: bool  # its ticket is merged
    role: str
    agent: str
    started: datetime
    ended: datetime | None
    outcome: str
    note: str | None
    project: str = ""

    @property
    def station(self) -> str:
        return _station([self.role]) or "lead"

    @property
    def crate(self) -> str:
        return self.ticket or f"{self.role}-{self.id}"


@dataclass(frozen=True)
class Trip:
    at: datetime
    crate: str
    belts: tuple[str, ...]
    to: str | None  # a station; None: off the floor
    job: int | None = None  # the job whose start or end moved it
    project: str = ""  # whose crate: with ``crate``, its key


def _on_belts(*belts: str) -> tuple[str, ...]:
    return tuple(b for b in belts if b in BELTS)  # no belt: the crate is simply moved


def _stopped_short(job: Job) -> bool:
    """A job that stopped before its end: parked by a limit, refused, interrupted or stopped by
    the owner."""
    return job.outcome in ("interrupted", "refused") or job.note in metrics.STOPPED_SHORT


def _merge(machine: str) -> tuple[str, tuple[str, ...]]:
    return "merged", _on_belts(f"{machine}→checks", "checks→merged")


def _after(job: Job, following: Job | None) -> tuple[str, tuple[str, ...]]:
    """Where a ticket's crate goes when ``job`` ends, and on which belts. Directions and
    findings are text: they skip the checks."""
    machine, passed = job.station, job.outcome == "passed"
    if machine == "lead" and _stopped_short(job):
        return "queue", ()
    if job.role == "direction":
        return ("developers", ()) if passed else (machine, ())
    if job.role == "escalation":
        if following is not None and following.station != "lead":  # requeued
            return "queue", ()
        if following is None and passed and job.done:  # finished or implemented
            return _merge(machine)
        return machine, ()
    if passed:
        return _merge(machine)
    return "checks", _on_belts(f"{machine}→checks")


def _ticket_trips(jobs: Sequence[Job]) -> list[Trip]:
    trips, here = [], "queue"
    for n, job in enumerate(jobs):
        if job.station != here:  # from wherever it waits to the job's machine
            belts = _on_belts(f"{here}→{job.station}")
            trips.append(Trip(job.started, job.crate, belts, job.station, job.id, job.project))
            here = job.station
        if job.ended is None:
            break
        there, belts = _after(job, jobs[n + 1] if n + 1 < len(jobs) else None)
        if there != here:
            trips.append(Trip(job.ended, job.crate, belts, there, job.id, job.project))
            here = there
    return trips


def _batch_trips(job: Job) -> list[Trip]:
    belts = _on_belts(f"merged→{job.station}")
    trips = [Trip(job.started, job.crate, belts, job.station, job.id, job.project)]
    if job.ended is not None:
        trips.append(Trip(job.ended, job.crate, (), None, job.id, job.project))
    return trips


# --- the data -------------------------------------------------------------------------------


def _jobs(conn: sqlite3.Connection, projects: Projects) -> list[Job]:
    """The projects' jobs that move a crate, in the order they started."""
    names = _listed(projects)
    rows = conn.execute(
        "SELECT j.*, t.ticket, t.state, p.name AS project_name FROM jobs j"  # noqa: S608
        " JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
        f" LEFT JOIN tickets t ON t.id = j.ticket_id WHERE {_among(names)}"
        " AND j.started IS NOT NULL",
        names,
    ).fetchall()
    found = [
        Job(
            id=r["id"],
            ticket=r["ticket"],
            done=r["state"] == "done",
            role=r["role"],
            agent=r["agent"],
            started=_when(r["started"]),
            ended=_when(r["ended"]) if r["ended"] else None,
            outcome=r["outcome"],
            note=r["note"],
            project=r["project_name"],
        )
        for r in rows
        if (r["ticket"] and r["role"] in TICKET_ROLES)
        or (not r["ticket"] and r["role"] in BATCH_ROLES)
    ]
    return sorted(found, key=lambda j: (j.started, j.id))


def trips(conn: sqlite3.Connection, projects: Projects) -> list[Trip]:
    """Every crate's trips in the projects, in time order."""
    jobs = _jobs(conn, projects)
    by_ticket: dict[Key, list[Job]] = {}
    found: list[Trip] = []
    for job in jobs:
        if job.ticket:
            by_ticket.setdefault((job.project, job.ticket), []).append(job)
        else:
            found += _batch_trips(job)
    for own in by_ticket.values():
        found += _ticket_trips(own)
    return sorted(found, key=lambda trip: trip.at)  # stable: a crate's own trips keep their order


@dataclass(frozen=True)
class Work:
    """A job and the stretch it keeps its machine working."""

    job: int
    role: str
    agent: str
    attempt: int
    ticket: str | None
    started: datetime
    until: datetime | None  # its end; unfinished: its run's last heartbeat, plus ``LIVE``
    tokens_in: int | None
    steps: int | None
    project: str = ""

    @property
    def crate(self) -> str:
        return self.ticket or f"{self.role}-{self.job}"

    def covers(self, at: datetime) -> bool:
        return self.until is not None and self.started <= at < self.until


def _work(conn: sqlite3.Connection, projects: Projects) -> list[Work]:
    """Every job of the projects, in the order they started."""
    names = _listed(projects)
    rows = conn.execute(
        "SELECT j.id, j.role, j.agent, j.attempt, j.started, j.ended, j.tokens_in, j.steps,"  # noqa: S608
        " t.ticket, r.heartbeat, p.name AS project_name FROM jobs j"
        " JOIN runs r ON r.id = j.run_id JOIN projects p ON p.id = r.project_id"
        f" LEFT JOIN tickets t ON t.id = j.ticket_id WHERE {_among(names)}"
        " AND j.started IS NOT NULL",
        names,
    ).fetchall()
    found = []
    for r in rows:
        if r["ended"]:
            until: datetime | None = _when(r["ended"])
        else:
            until = _when(r["heartbeat"]) + LIVE if r["heartbeat"] else None
        found.append(
            Work(
                job=r["id"],
                role=r["role"],
                agent=r["agent"],
                attempt=r["attempt"],
                ticket=r["ticket"],
                started=_when(r["started"]),
                until=until,
                tokens_in=r["tokens_in"],
                steps=r["steps"],
                project=r["project_name"],
            )
        )
    return sorted(found, key=lambda w: (w.started, w.job))


def _crates(
    work: Sequence[Work], at: datetime, tickets: dict[Key, sqlite3.Row]
) -> list[tuple[Work, dict[str, Any]]]:
    """The jobs at work at ``at``, each with the crate its machine works on."""
    found = []
    for w in work:
        if not w.covers(at):
            continue
        ticket = tickets.get((w.project, w.ticket)) if w.ticket else None
        crate = {
            "ticket": w.ticket,
            "project": w.project,
            "title": ticket["title"] if ticket else None,
            "kind": _kind(ticket["kind"]) if ticket else "batch",
            "role": w.role,
            "attempt": w.attempt,
            "minutes": int((at - w.started).total_seconds() // 60),
        }
        found.append((w, crate))
    return found


def _working(
    work: Sequence[Work], at: datetime, tickets: dict[Key, sqlite3.Row]
) -> dict[str, dict[str, Any]]:
    """Each working agent's role and crate at ``at`` (its oldest job's)."""
    found: dict[str, dict[str, Any]] = {}
    for w, crate in _crates(work, at, tickets):
        found.setdefault(w.agent, {"role": w.role, "crate": crate})
    return found


def _states(
    conn: sqlite3.Connection, projects: Projects, every: Sequence[Trip], at: datetime
) -> dict[Key, str]:
    """Each ticket's state at ``at``, by (project, ticket). After its last trip, its row's
    (merged: done); before, where its trips left its crate (merged: done, on the floor:
    running, in the queue: ready), and ``planned`` while it waits for a milestone that hasn't
    started."""
    names = _listed(projects)
    rows = conn.execute(
        "SELECT t.ticket, t.state, m.started, p.name AS project_name FROM tickets t"  # noqa: S608
        " JOIN projects p ON p.id = t.project_id"
        f" LEFT JOIN milestones m ON m.id = t.milestone_id WHERE {_among(names)}",
        names,
    ).fetchall()
    moves: dict[Key, list[Trip]] = {}
    for trip in every:
        moves.setdefault((trip.project, trip.crate), []).append(trip)
    states = {}
    for r in rows:
        key = (r["project_name"], r["ticket"])
        own = moves.get(key, [])
        past = [t for t in own if t.at <= at]
        if past and past[-1].to == "merged":
            state = "done"
        elif len(past) == len(own):  # no trips, or after the last one
            state = r["state"]
        elif past and past[-1].to != "queue":
            state = "running"
        else:
            state = "ready"
        if state == "ready" and r["started"] and _when(r["started"]) > at:
            state = "planned"
        states[key] = state
    return states


def _own(states: dict[Key, str], project: str) -> dict[str, str]:
    """One project's ticket states, by ticket."""
    return {ticket: state for (owner, ticket), state in states.items() if owner == project}


def _machines_config(conn: sqlite3.Connection, names: Sequence[str]) -> Config | None:
    """The config the floor's machines come from: each project's own (``_config``), read for
    its own roles, the factory's one set of machines carrying every role any of them names
    (F132 D9); None when no project's repo can be read."""
    found = [config for config in (_config(conn, name) for name in names) if config is not None]
    if len(found) <= 1:
        return found[0] if found else None
    roles: dict[str, tuple[str, ...]] = {}
    agents: dict[str, Any] = {}
    for config in found:
        for role, ids in config.roles.items():
            roles[role] = tuple(dict.fromkeys((*roles.get(role, ()), *ids)))
        for agent, own in config.agents.items():
            agents.setdefault(agent, own)
    return replace(found[0], roles=roles, agents=agents)


def _scale(rating: float | None) -> float:
    """Stronger agents are bigger, with a bigger chimney."""
    return round(0.8 + 0.04 * rating, 2) if rating is not None else 1.0


def _display_rating(rating: float | None) -> str:
    """The rating as it appears on a plate: rounded to one decimal, no trailing zero."""
    if rating is None:
        return ""
    r = round(rating, 1)
    if r == int(r):
        return str(int(r))
    return f"{r:g}"


def _name(agent: str) -> str:
    if agent.startswith(queries.LEAD_PREFIX):
        return agent.removeprefix(queries.LEAD_PREFIX).capitalize()
    if agent.startswith("copilot-"):
        return "Copilot"
    return agent.removeprefix("local-").removeprefix("ollama-")


def _where(agent: str, local: bool) -> str:
    if local:
        return "local GPU"
    for prefix, where in (
        ("ollama-", "Ollama cloud"),
        ("claude-", "Claude"),
        ("copilot-", "Copilot"),
    ):
        if agent.startswith(prefix):
            return where
    return "cloud"


def _limit(conn: sqlite3.Connection, agent: str, now: datetime) -> datetime | None:
    """When the agent's open limit resets: its own refusal's, or any Claude agent's for Claude
    (one account); None when no limit is open at ``now``."""
    like = queries.LEAD_PREFIX + "%" if agent.startswith(queries.LEAD_PREFIX) else agent
    resets = [
        _when(r["resets_at"])
        for r in conn.execute(
            "SELECT at, resets_at FROM usage_events WHERE kind = 'refusal' AND agent LIKE ?"
            " AND resets_at IS NOT NULL",
            (like,),
        )
        if _when(r["at"]) <= now < _when(r["resets_at"])
    ]
    return max(resets) if resets else None


def _machines(
    conn: sqlite3.Connection,
    config: Config | None,
    jobs: Sequence[Job],
    working: dict[str, dict[str, Any]],
    now: datetime,
) -> list[dict[str, Any]]:
    """One machine per agent a role names in the config (or, without one, a job used), on the
    station its roles give it: the lead first, then the reviewers, then the developers."""
    ever: dict[str, set[str]] = {}
    for job in jobs:
        ever.setdefault(job.agent, set()).add(job.role)
    roles: dict[str, set[str]] = {}
    if config is None:
        roles = {agent: set(own) for agent, own in ever.items()}
    else:
        for role, ids in config.roles.items():
            for agent in ids:
                roles.setdefault(agent, set()).add(role)
        for agent in working:  # a job on an agent no role names any more
            roles.setdefault(agent, set())
    agents = config.agents if config else {}
    stand_ins = (
        set(config.roles.get(STAND_IN, ())) - set(config.roles.get("checkpoint", ()))
        if config
        else set()
    )

    found = []
    for agent, own in roles.items():
        station = _station(own) or (
            _station([working[agent]["role"]]) if agent in working else None
        )
        if station is None:
            continue
        model = agents[agent].model if agent in agents else ""
        local = agent.startswith("local-") or model.startswith("lmstudio/")
        rating = queries._rating(conn, agent)
        if rating is None and agent in agents:
            rating = agents[agent].rating
        reset = _limit(conn, agent, now)
        if agent in working:
            state = "working"
        elif reset is not None:
            state = "waiting"
        elif config is not None and not own:
            state = "off"
        else:
            state = "idle"
        lost = ever.get(agent, set()) - own if config is not None else set()
        found.append(
            {
                "id": agent,
                "station": station,
                "name": _name(agent),
                "where": _where(agent, local),
                "local": local,
                "rating": _display_rating(rating),
                "scale": _scale(rating),
                "state": state,
                "crate": working[agent]["crate"] if agent in working else None,
                "reset": reset.astimezone(now.tzinfo).strftime("%H:%M") if reset else None,
                "stand_in": agent in stand_ins,
                "off": sorted(r for r in lost if _station([r])),
            }
        )
    return sorted(found, key=lambda m: MACHINE_STATIONS.index(m["station"]))


def _field(
    conn: sqlite3.Connection, projects: Projects, states: dict[Key, str], at: datetime
) -> dict[str, Any]:
    """Every project's field at ``at`` (``_project_field``) as one: the rows, ripe and the set
    aside in the projects' order, the stash latest first, the counts summed."""
    parts = [_project_field(conn, name, _own(states, name), at) for name in _listed(projects)]
    if len(parts) == 1:
        return parts[0]
    stash = [m for part in parts for m in part["stash"]]
    stash.sort(key=lambda m: _when(m["ended"]) if m["ended"] else _LONG_AGO, reverse=True)
    return {
        "seeds": sum(part["seeds"] for part in parts),
        "later": [t for part in parts for t in part["later"]],
        "planting": sum(part["planting"] for part in parts),
        "rows": [r for part in parts for r in part["rows"]],
        "ripe": [m for part in parts for m in part["ripe"]],
        "stash": stash,
    }


def _kind(kind: str | None) -> str:
    return "lead" if kind == "lead" else "developer"


def _tickets(conn: sqlite3.Connection, projects: Projects) -> dict[Key, sqlite3.Row]:
    names = _listed(projects)
    return {
        (r["project"], r["ticket"]): r
        for r in conn.execute(
            "SELECT t.ticket, t.title, t.kind, m.key AS milestone, p.name AS project"  # noqa: S608
            " FROM tickets t JOIN projects p ON p.id = t.project_id"
            f" LEFT JOIN milestones m ON m.id = t.milestone_id WHERE {_among(names)}",
            names,
        )
    }


WAITING_ON = "waiting on "  # `loop._tickets`'s words for a ticket whose dependencies aren't done
_WAITS_FOR = "waits for "  # how the plan starts its other waits, most of them

# the stored plan's lines, each with its place, by (project, kind, subject)
type Plan = Mapping[tuple[str, str, str], tuple[int, dict[str, Any]]]


def planned(conn: sqlite3.Connection) -> Plan:
    """The runner's stored plan (`metrics.latest_queue_plan`), a review by its card's short key;
    empty before the runner's first."""
    plan = metrics.latest_queue_plan(conn)
    return {
        (
            line["project"],
            line["kind"],
            short_key(line["subject"]) if line["kind"] == dispatch.REVIEW else line["subject"],
        ): (n, line)
        for n, line in enumerate(plan["lines"] if plan else ())
    }


def _waits(words: str | None) -> list[str]:
    """What a line of the plan waits for, as its crate lists it: the tickets, or the reason. A
    lead ticket past Claude's pace or mark can still go (``dispatch.group``): no wait."""
    if words is None or words.startswith(dispatch.GAP):
        return []
    if words.startswith(WAITING_ON):
        return words.removeprefix(WAITING_ON).split(", ")
    return [words.removeprefix(_WAITS_FOR)]


@dataclass(frozen=True)
class Upcoming:
    """A ``ready`` ticket, with its line of the stored plan (F339 D5)."""

    ticket: str
    title: str | None
    kind: str | None
    milestone: str | None
    place: float  # its place in the plan; after them all when the plan doesn't list it yet
    wait: str | None  # why it can't go now, in the plan's words

    @property
    def waits(self) -> list[str]:
        return _waits(self.wait)

    @property
    def wait_words(self) -> str | None:
        """Its wait as a page says it: "waits for f4-04-…", else the plan's own words."""
        if self.wait and self.wait.startswith(WAITING_ON):
            return _WAITS_FOR + ", ".join(self.waits)
        return self.wait


def ready_tickets(
    conn: sqlite3.Connection, project: str, plan: Plan, states: Mapping[str, str] | None = None
) -> list[Upcoming]:
    """The project's ``ready`` tickets in ``plan``'s order, with its waits; one it doesn't list
    (approved since the runner's last round) after those it does, by ticket number, waiting for
    its unfinished dependencies. ``states`` overrides tickets' states (the line at a past
    moment, f3-06)."""
    rows = conn.execute(
        "SELECT t.ticket, t.title, t.kind, t.state, t.depends_on, m.key AS milestone"
        " FROM tickets t JOIN projects p ON p.id = t.project_id"
        " LEFT JOIN milestones m ON m.id = t.milestone_id WHERE p.name = ?",
        (project,),
    ).fetchall()
    state = {r["ticket"]: (states or {}).get(r["ticket"], r["state"]) for r in rows}
    found = []
    for r in rows:
        if state[r["ticket"]] != "ready":
            continue
        listed = plan.get((project, dispatch.TICKET, r["ticket"]))
        if listed is not None:
            place, wait = float(listed[0]), listed[1]["waits"]
        else:
            left = [d for d in queries.depends_on(r) if state.get(d) != "done"]
            place, wait = math.inf, WAITING_ON + ", ".join(left) if left else None
        found.append(Upcoming(r["ticket"], r["title"], r["kind"], r["milestone"], place, wait))
    return sorted(found, key=lambda u: (u.place, _natural(u.ticket)))


def _due_reviews(conn: sqlite3.Connection, project: str, now: datetime) -> list[dict[str, Any]]:
    """The reviews due (f4-20), as batch crates. One the runner parked until Claude's reset
    (F53) says so in `waits`, the hour in local time, unless the plan says it (`_queue`);
    parked between two rounds, its milestone is under `review` and gets its crate all the
    same."""
    parked: dict[str, datetime] = {}
    row = conn.execute("SELECT id FROM projects WHERE name = ?", (project,)).fetchone()
    for job in metrics.open_jobs(conn, row["id"]) if row else []:
        if job["kind"] == "review" and job["not_before"]:
            until = _when(job["not_before"])
            if until > now:
                parked[job["subject"]] = until
    keys = [
        r
        for r in conn.execute(
            "SELECT m.key, m.status FROM milestones m JOIN projects p ON p.id = m.project_id"
            " WHERE p.name = ? AND m.status IN (?, 'review')",
            (project, metrics.REVIEW_DUE),
        )
        if r["status"] == metrics.REVIEW_DUE or r["key"] in parked
    ]
    return [
        {
            "ticket": None,
            "role": "review",
            "title": f"review {short_key(r['key']).upper()}",
            "kind": "batch",
            "milestone": r["key"],
            "project": project,
            "waits": (
                [f"Claude's reset at {parked[r['key']].astimezone():%H:%M}"]
                if r["key"] in parked
                else []
            ),
        }
        for r in sorted(keys, key=lambda x: milestone_order(x["key"]))
    ]


def _queue(
    conn: sqlite3.Connection,
    projects: Sequence[str],
    states: dict[Key, str],
    plan: Plan,
    now: datetime,
) -> list[dict[str, Any]]:
    """The queue's crates, numbered: every project's due reviews and ready tickets, in
    ``plan``'s order and with its waits (F339 D5). Those it doesn't list go last: the reviews
    due, the tickets by number, then the parked reviews."""
    due: list[tuple[float, dict[str, Any]]] = []
    tickets: list[tuple[float, dict[str, Any]]] = []
    parked: list[tuple[float, dict[str, Any]]] = []
    for name in projects:
        for crate in _due_reviews(conn, name, now):
            listed = plan.get((name, dispatch.REVIEW, short_key(crate["milestone"])))
            if listed is not None:
                due.append((listed[0], {**crate, "waits": _waits(listed[1]["waits"])}))
            else:
                (parked if crate["waits"] else due).append((math.inf, crate))
        for u in ready_tickets(conn, name, plan, _own(states, name)):
            crate = {
                "ticket": u.ticket,
                "project": name,
                "title": u.title,
                "kind": _kind(u.kind),
                "milestone": u.milestone,
                "waits": u.waits,
            }
            tickets.append((u.place, crate))
    ordered = sorted([*due, *tickets, *parked], key=lambda placed: placed[0])  # stable
    return [{**crate, "number": n} for n, (_, crate) in enumerate(ordered, start=1)]


def live_line(
    conn: sqlite3.Connection,
    project: str,
    now: datetime,
    at: datetime | None = None,
    *,
    cards: board.Board | Mapping[str, board.Board] | None = None,
    projects: Sequence[str] | None = None,
) -> dict[str, Any]:
    """D11's document at ``at`` (default ``now``): stations, machines with their state and
    crate, belts with that day's count (since ``at``'s midnight) and ``carrying``, Now and the
    queue in the stored plan's order (``_queue``). The jobs working are those whose times cover
    ``at``. ``projects`` (default ``project`` alone) are the projects on the floor, ``project``
    the one picked: ``cards`` are its board, or the boards already built by project's name."""
    live = at is None  # the board knows only the present
    at = at or now
    names = list(projects) if projects is not None else [project]
    midnight = at.replace(hour=0, minute=0, second=0, microsecond=0)
    tickets = _tickets(conn, names)
    jobs = _jobs(conn, names)
    every = trips(conn, names)
    found = [t for t in every if t.at <= at]
    today = [t for t in found if t.at >= midnight]
    states = _states(conn, names, every, at)

    # What works then, and the belt that brought each crate.
    carrying: set[str] = set()
    now_working = []
    work = _work(conn, names)
    for w, on in _crates(work, at, tickets):
        came = [t for t in found if (t.project, t.crate) == (w.project, w.crate)]
        if came:
            carrying.update(came[-1].belts)
        now_working.append({**on, "agent": w.agent, "tokens_in": w.tokens_in, "steps": w.steps})
    working = _working(work, at, tickets)

    field = _field(conn, names, states, at)
    merged = [
        {
            "ticket": t.crate,
            "project": t.project,
            "title": tickets[(t.project, t.crate)]["title"],
            "kind": _kind(tickets[(t.project, t.crate)]["kind"]),
            "milestone": tickets[(t.project, t.crate)]["milestone"],
        }
        for t in today
        if t.to == "merged" and (t.project, t.crate) in tickets
    ]
    # the plan, as the board, knows only the present
    queue = _queue(conn, names, states, planned(conn) if live else {}, now)

    counts: dict[str, int | None] = {belt: sum(belt in t.belts for t in today) for belt in BELTS}
    counts.update(dict.fromkeys(FIELD_BELTS))
    merges: dict[Key, datetime] = {}  # each (project, milestone)'s last merge
    for t in found:
        if t.to == "merged" and (t.project, t.crate) in tickets:
            merges[(t.project, tickets[(t.project, t.crate)]["milestone"])] = t.at
    counts["merged→ripe"] = sum(
        merges.get((m["project"], m["key"]), midnight) > midnight for m in field["ripe"]
    )
    counts["ripe→stash"] = sum(
        bool(m["ended"]) and midnight <= _when(m["ended"]) <= at for m in field["stash"]
    )

    config = _machines_config(conn, names)
    machines = _machines(conn, config, jobs, working, at)
    count = {
        "seeds": field["seeds"],
        "planting": field["planting"],
        "rows": len(field["rows"]),
        "queue": len(queue),
        "checks": None,
        "merged": len(merged),
        "ripe": len(field["ripe"]),
        "stash": len(field["stash"]),
        **{s: sum(m["station"] == s for m in machines) for s in MACHINE_STATIONS},
    }
    if live:
        # every project's cards per stage, summed (D9)
        boards: Mapping[str, board.Board] = (
            cards if isinstance(cards, Mapping) else {project: cards} if cards else {}
        )
        stages: Counter[str] = Counter()  # all 0 with no project on the floor
        more = 0
        planted: list[dict[str, Any]] = []  # the map's tiles (F199 D4): the board's order
        for name in names:
            its = boards.get(name) or board.board(conn, name, now)
            for stage, listed in its.stages.items():
                stages[stage] += len(listed)
            more += its.more_harvested
            planted += [
                {
                    "key": card.key,
                    "project": name,
                    "title": card.title,
                    "done": card.done,
                    "total": card.total,
                    "growing": card.started,
                    "bug": card.bug,
                }
                for card in its.stages["planted"]
            ]
        field = {**field, "planted": planted}
        count.update(
            seeds=stages["seed"],
            planting=stages["sprouting"],
            rows=stages["planted"],
            ripe=stages["ripe"],
            stash=stages["harvested"] + more,
        )
    return {
        "at": at.isoformat(),
        "many_projects": len(names) > 1,  # each crate's label then starts with its project
        "stations": [
            {"id": key, "label": label, "count": count[key]} for key, label in STATIONS.items()
        ],
        "machines": machines,
        "belts": [
            {
                "id": belt,
                "label": label,
                "from": belt.split("→")[0],
                "to": belt.split("→")[1],
                "today": counts[belt],
                "carrying": belt in carrying,
            }
            for belt, label in BELTS.items()
        ],
        "queue": queue,
        "merged": merged,
        "field": field,
        "now": {"working": now_working, "next": queue[:3]},
        "clog": _clog(conn, names, machines, midnight, at),
        "wait": _wait(conn, names, machines, queue, field, now) if live else None,
    }


# What the run says while it waits (``session.set_activity``): `wait_for_claude`'s words, with the
# job it waits for, and the two causes `_idle_line` gives for Claude.
_CLAUDE_WAIT = re.compile(
    re.escape(session.WAITING_FOR_CLAUDE) + r"(?: · (?P<what>.+?))?(?: until \d\d:\d\d)?"
)
_IDLE_CLAUDE = re.compile(
    r"for Claude(?P<reserve>'s reserve · the week resets| until) (?P<when>\S+ \d\d:\d\d)"
)
_FOR_YOU = "waiting for you: "


def _short(ticket: str) -> str:
    return "-".join(ticket.split("-")[:2])


def _nothing_ready(queue: Sequence[dict[str, Any]]) -> str:
    """The queue's own clog: the first milestone whose tickets wait, and on which ticket, or
    for what in the plan's words."""
    stuck = [c for c in queue if c["ticket"] and c["waits"]]
    if not stuck:
        return "nothing ready: " + ("no ticket can run yet" if queue else "the queue is empty")
    first = stuck[0]
    key = first["milestone"]
    many = sum(c["milestone"] == key for c in stuck) > 1
    whose = f"{short_key(key).upper()}'s" if key else "the"
    waits = "next tickets wait" if many else "next ticket waits"
    what = first["waits"][0]
    on = f" on {_short(what)}" if "-" in what and " " not in what else f": {what}"
    return f"nothing ready: {whose} {waits}{on}"


def _wait(
    conn: sqlite3.Connection,
    projects: Projects,
    machines: Sequence[dict[str, Any]],
    queue: Sequence[dict[str, Any]],
    field: dict[str, Any],
    now: datetime,
) -> dict[str, Any] | None:
    """What the runner waits for instead of working (f9-01), from its live run's activity and
    ``waiting_until``; None while it works. One clog at a time, at the machine the wait names:
    Claude's for its reset, a job parked for it or its reserve, the lead's desk for the owner
    (their pause, a sign-off, an open item), else the queue, with what its tickets wait on."""
    claude = next((m for m in machines if m["id"].startswith(queries.LEAD_PREFIX)), None)
    desk = next((m for m in machines if m["station"] == "lead"), None)

    def at(kind: str, machine: dict[str, Any] | None, words: str) -> dict[str, Any]:
        return {
            "kind": kind,
            "station": machine["station"] if machine else "queue",
            "machine": machine["id"] if machine else None,
            "words": words,
        }

    for run in (run for name in _listed(projects) for run in live_runs(conn, name, now)):
        activity = run.activity or ""
        if found := _CLAUDE_WAIT.fullmatch(activity):
            limited = _limit(conn, queries.LEAD_PREFIX, now) is not None
            until = run.waiting_until if limited else None  # a retry's own minute says little
            what = found["what"]
            parts = (
                "waiting for Claude's reset" if limited else "waiting for Claude",
                f"{_when(until).astimezone(now.tzinfo):%H:%M}" if until else None,
                _short(what) if what and " " not in what else what,
            )
            return at("claude", claude, " · ".join(p for p in parts if p))
        if activity == dispatch.PAUSED:
            return at("owner", desk, _FOR_YOU + "the factory is paused")
        if not activity.startswith(loop.IDLE):
            continue
        if found := _IDLE_CLAUDE.search(activity):
            reserve = "reserve" in found["reserve"]
            words = "reserve · the week resets" if reserve else "reset ·"
            return at("claude", claude, f"waiting for Claude's {words} {found['when']}")
        asked = activity.partition(_FOR_YOU)[2]
        if asked or "for a sign-off" in activity:
            ripe = [short_key(m["key"]).upper() for m in field["ripe"]]
            if ripe and "sign-off" in activity:
                asked = "sign off " + ", ".join(ripe[:3])
            return at("owner", desk, _FOR_YOU + (asked or "a sign-off"))
        return at("queue", None, _nothing_ready(queue))
    return None


def _clog(
    conn: sqlite3.Connection,
    projects: Projects,
    machines: Sequence[dict[str, Any]],
    since: datetime,
    at: datetime,
) -> dict[str, Any]:
    """What clogged the line from ``since`` to ``at`` (f3-04), for the floor's developers."""
    names = {m["id"]: m["name"] for m in machines if m["station"] == "developers"}
    found = queries.clog(conn, _listed(projects), since, at, machines=list(names))
    return {
        "limit": found.limit,
        "failed": found.failed,
        "failures": found.failures,
        "idle": [
            {"agent": i.agent, "name": names[i.agent], "minutes": i.minutes, "share": i.share}
            for i in found.idle
        ],
        "owner": found.owner,
        "live": found.live,
    }


def glance(doc: dict[str, Any]) -> dict[str, Any]:
    """The Overview's strip (F199 D6), from ``live_line``'s document alone: one status line,
    the counts at its six stops and each machine's state. No card or ticket title, so a widget
    or a website can show it as it is. ``status.kind``: ``clog`` (a wait), ``dev`` (a developer
    working), ``work`` (another machine working) or ``idle``."""
    count = {s["id"]: s["count"] for s in doc["stations"]}
    machines = [
        {"name": m["name"], "station": m["station"], "state": m["state"]} for m in doc["machines"]
    ]
    working = next((m for m in doc["machines"] if m["state"] == "working"), None)
    wait = doc.get("wait")
    if wait:
        status = {"words": wait["words"], "kind": "clog"}
    elif working is not None:
        crate = working["crate"] or {}
        what = _short(crate["ticket"]) if crate.get("ticket") else f"{crate.get('role')} job"
        words = f"{working['name']} · {what}"
        if crate.get("minutes") is not None:
            words += f" · {crate['minutes']} min"
        kind = "dev" if working["station"] == "developers" else "work"
        status = {"words": words, "kind": kind}
    else:
        status = {"words": "nothing is running", "kind": "idle"}
    return {
        "status": status,
        "planted": count["rows"],
        "queue": count["queue"],
        "machines": machines,
        "working": working["name"] if working else None,
        "merged": count["merged"],
        "ripe": count["ripe"],
        "moving": any(b["carrying"] for b in doc["belts"]),
        # the Checks light: lit while a crate rides a belt into the checks
        "checking": any(b["carrying"] and b["to"] == "checks" for b in doc["belts"]),
    }


def overnight(now: datetime, seen: str | None) -> datetime:
    """Where "overnight" starts: when the owner last opened the line (``seen``, the cookie),
    else 20:00 yesterday."""
    evening = (now - timedelta(days=1)).replace(hour=20, minute=0, second=0, microsecond=0)
    try:
        last = _when(seen) if seen else None
    except ValueError:
        return evening
    return last.astimezone(now.tzinfo) if last is not None and last < now else evening


def chosen_stretch(request: Request, now: datetime) -> tuple[datetime, datetime]:
    """The owner's last look (``overnight``), and where the page starts: ``?since=`` when it is
    a time before now, else that last look."""
    looked = overnight(now, request.cookies.get(SEEN))
    try:
        since = datetime.fromisoformat(request.query_params["since"]).astimezone(now.tzinfo)
    except (KeyError, ValueError):
        return looked, looked
    return looked, since if since < now else looked


def since_url(path: str, project: str, since: datetime) -> str:
    return path + "?" + urlencode({"project": project, "since": since.isoformat()})


def stretches(
    request: Request, project: str, now: datetime, path: str
) -> tuple[datetime, list[dict[str, Any]]]:
    """Where the page ``path`` starts (``chosen_stretch``), and the choices its select offers
    (f3-21): each a label and its address on that page."""
    looked, since = chosen_stretch(request, now)
    spans = [
        (f"since you last looked ({looked:%H:%M})", looked),
        ("the last hour", now - timedelta(hours=1)),
        ("today", now.replace(hour=0, minute=0, second=0, microsecond=0)),
        ("the last 24 h", now - timedelta(days=1)),
    ]
    if since not in [start for _, start in spans]:
        spans.append((f"since {since:%H:%M}", since))  # an option chosen on an earlier load
    return since, [
        {"label": label, "url": since_url(path, project, start), "selected": start == since}
        for label, start in spans
    ]


def remember_look(request: Request, response: Response, now: datetime) -> None:
    """Opening the Overview or the map is looking at the line: the cookie says when. Choosing a
    stretch isn't looking again (f3-F3)."""
    if "since" not in request.query_params:
        response.set_cookie(
            SEEN,
            now.isoformat(timespec="seconds"),
            max_age=400 * 24 * 3600,
            httponly=True,
            samesite="lax",
        )
