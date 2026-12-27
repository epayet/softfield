"""Which milestones have a review or a new round due, and which recorded stop was wrong."""

import re
from pathlib import Path

from runner.card_docs import _BUILDING, _ticket_milestones, merge_card, signed_off
from runner.config import project_checks
from runner.gitops import Git, parse_trailers
from runner.review import RECURRED, own_findings
from runner.state import State
from runner.tasks import milestone_file, milestone_order, named_keys, short_key

RESTART = "restart"
E2E_STOP = "end-to-end tests fail on staging"

# A round's commit: `review F305 round 1` (F312 D1), `review f305-… round 1 (by Claude)` before
_REVIEW_SUBJECT = re.compile(r"review (\S+) round \d+(?: \(by Claude\))?")
# `_approve_plan`'s commit: `F59 plan approved`, `… by the owner` in October 2026
_PLAN_APPROVED = re.compile(r"(\S+) plan approved\b")


def _reviewed(repo: Path, state: State, key: str) -> bool:
    """Whether ``key`` has its review: the loop recorded its stop (a restart's carries on), or
    a report was written outside the runner, with no rounds of its own in state.json. An
    end-to-end stop in a project that names no end-to-end tests is stale: F28's and F19's
    came from the `tests/e2e` the split removed (F135 D2)."""
    stop = state.review_stop.get(key)
    if stop == E2E_STOP:
        return bool(project_checks(repo).e2e)
    if stop is not None:
        return stop != RESTART
    return key not in state.review_counts and milestone_file(repo, "reviews", key).is_file()


def forget_wrong_stops(repo: Path, state: State) -> list[str]:
    """bug-65: until 2026-11-25 a review stopped as RECURRED when any milestone's finding had
    come back a third time, so M3's m3-F7 stopped 15 reviews at their first round. Such a stop
    whose own findings never reached 3 is forgotten, unless the card is signed off: its review
    is under way again and goes on from its next round once its fixes are done. Returns their
    keys; the caller saves ``state``."""
    wrong = [
        key
        for key, stop in state.review_stop.items()
        if stop == RECURRED
        and not any(n >= 3 for n in own_findings(state.finding_seen, key).values())
        and not signed_off(repo, key)
    ]
    for key in wrong:
        del state.review_stop[key]
    return wrong


def due_reviews(repo: Path, state: State) -> list[str]:
    """The milestones whose review `runner run` starts, in milestone order, by full key: every
    ticket in done/, not signed off, and no review yet or a new round due (F65 D1)."""
    keys = _built(repo)
    rounds = _new_rounds(repo, [key for key in keys if _reviewed(repo, state, key)])
    return [key for key in keys if key in rounds or not _reviewed(repo, state, key)]


def ripe_cards(repo: Path, state: State) -> list[str]:
    """The cards waiting for the owner's sign-off: built, reviewed and not signed off, in
    milestone order, by full key."""
    return [key for key in _built(repo) if _reviewed(repo, state, key)]


def _built(repo: Path) -> list[str]:
    """The milestones with every ticket in done/ and not signed off, in order, by full key."""
    names = named_keys(repo)
    building = set().union(*(_ticket_milestones(repo, folder) for folder in _BUILDING))
    built = sorted(_ticket_milestones(repo, "done") - building, key=milestone_order)
    return [
        key for key in (names.get(short, short) for short in built) if not signed_off(repo, key)
    ]


def _new_rounds(repo: Path, keys: list[str]) -> dict[str, str]:
    """Those of ``keys`` (reviewed, not signed off) with a new round due, each with its last
    review round's commit (F65 D1): main has, after that commit, an approval of the card's plan
    and then a merge of one of its tickets. One reading of the log serves every card. A round
    that was started and stopped with no round's commit (its findings unreadable) counts only
    what came after its stop, or it would be due again at once, for ever."""
    if not keys:
        return {}
    git = Git(repo)
    wanted = "^(review [^ ]+ round [0-9]|[^ ]+ plan approved|Task: )"
    log = _commits(git, git.main, "-E", f"--grep={wanted}")
    done = repo / ".softfield" / "tasks" / "done"
    cards: dict[str, str | None] = {}  # a merged ticket's card, read once

    def card_of(ticket: str) -> str | None:
        if ticket not in cards:
            cards[ticket] = merge_card(done, ticket)
        return cards[ticket]

    def built_since(key: str, commits: list[tuple[str, str, str]]) -> bool:
        approved = False
        for _, subject, body in commits:
            if _names_card(_PLAN_APPROVED.match(subject), key):
                approved = True
            elif approved and (ticket := parse_trailers(body).get("Task")):
                card_key = card_of(ticket)
                if card_key is not None and short_key(card_key) == short_key(key):
                    return True
        return False

    found = {}
    for key in keys:
        rounds = [
            i
            for i, (_, subject, _) in enumerate(log)
            if _names_card(_REVIEW_SUBJECT.fullmatch(subject), key)
        ]
        if not rounds:  # reviewed outside the runner, or stopped before its first round
            continue
        last, since = log[rounds[-1]][0], log[rounds[-1] + 1 :]
        if not built_since(key, since):
            continue
        if _round_tags(git, key, "--points-at", last):  # started from this commit already
            report = f".softfield/reviews/{key}-metrics.md"  # written at every stop
            stop = git.run("log", "-1", "--format=%H", git.main, "--", report).strip()
            if stop:
                after = set(git.run("rev-list", f"{stop}..{git.main}").split())
                if not built_since(key, [entry for entry in since if entry[0] in after]):
                    continue
        found[key] = last
    return found


def _names_card(found: re.Match[str] | None, key: str) -> bool:
    """Whether a commit subject's match names the card ``key``, in either form: F5 isn't F59."""
    return found is not None and found[1].lower() in (key, short_key(key))


def _round_tags(git: Git, key: str, *extra: str) -> list[tuple[int, str]]:
    """The card's ``<key>-round-<n>-start`` tags with their n, in order (F65 D2)."""
    pattern = re.compile(rf"{re.escape(key)}-round-(\d+)-start")
    tags = git.run("tag", *extra, "--list", f"{key}-round-*-start").split()
    return sorted((int(m[1]), tag) for tag in tags if (m := pattern.fullmatch(tag)))


def _commits(git: Git, spec: str, *extra: str) -> list[tuple[str, str, str]]:
    """``(sha, subject, body)`` of the commits in ``spec``, oldest first."""
    log = git.run("log", "--reverse", "--format=%H%x1f%s%x1f%b%x1e", *extra, spec)
    out = []
    for entry in log.split("\x1e"):
        sha, _, rest = entry.strip().partition("\x1f")
        subject, _, body = rest.partition("\x1f")
        if sha:
            out.append((sha, subject, body))
    return out
