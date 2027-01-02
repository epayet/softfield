"""Prompts for the local model and headless Claude. Kept in one place so they're reviewable."""

import re
import shlex
from collections.abc import Callable, Mapping, Sequence
from datetime import date, timedelta
from pathlib import Path

from factory_dashboard.quality import Quality
from factory_dashboard.queries import LeadRow
from factory_dashboard.reports import ClaudeWeek, Steering, Week
from runner import allowance, config
from runner.memory import Drop, MemoryFile, source_words
from runner.tasks import Task

# f21 D2: every lead job's prompt starts with the owner's preferences and the lead.md sections
# its role needs, pasted in: a pointer was skipped (neither planner job of 2026-10-07 opened
# lead.md). Sections are named by their `## ` heading; tests/runner/test_prompts.py reads the
# real lead.md, so a renamed heading fails at commit.
OWNER_DOC = "runner/instructions/author/owner.md"
ENGINEERING_DOC = "runner/instructions/author/engineering.md"
LEAD_DOC = "runner/instructions/lead.md"
KNOWN_RANGE_DOC = "runner/instructions/author/known-range.md"
CLAUDE_DOC = "runner/instructions/claude.md"
_PLANS = ("Authority", "Plan", "Planning room", "Tickets")
_SUPPORTS = ("Known range", "Escalations (headless or interactive)", "Your own work")
_REVIEWS = ("Review", "Sign-off sheet", "Reporting")
SECTIONS: dict[str, tuple[str, ...]] = {
    "planner": _PLANS,
    "lead-ticket": ("Your own work", "Tickets"),
    "escalation": _SUPPORTS,
    "checkpoint": _REVIEWS,
    "review": _REVIEWS,
    "setup": ("Authority", "ADRs"),  # its guide, bootstrap.md, is its prompt (F122 D3)
    "report": ("Reporting",),  # the weekly report (F59 D6)
}
_BRIEF_SECTIONS = "From runner/instructions/lead.md, the sections this job needs:\n\n"
BRIEF_END = "---\n\n"


def sections(text: str) -> dict[str, str]:
    """A document's `## ` sections by heading, each from its heading to the next one."""
    found: dict[str, list[str]] = {}
    current: list[str] | None = None
    for line in text.splitlines():
        if line.startswith("## "):
            current = found.setdefault(line[3:].strip(), [])
        if current is not None:
            current.append(line)
    return {heading: "\n".join(lines).strip() for heading, lines in found.items()}


def _authors(home: Path, doc: str) -> Path:
    """One of the author's files, or this machine's that replaces it (ADR 41 item 4)."""
    mine = config.author_override(Path(doc).name)
    return mine if mine.is_file() else home / doc


def brief(home: Path, role: str) -> tuple[str, list[str]]:
    """What a lead job's system prompt holds (ADR 41 item 2): owner.md, then the lead.md sections
    ``role`` needs, the same text for every job of the role, so jobs close together share
    Claude's prompt cache. Also what the map names and wasn't found: the job goes with the rest.
    Empty for a role with no sections, and without a lead.md."""
    lead = home / LEAD_DOC
    if role not in SECTIONS or not lead.is_file():
        return "", []
    missing: list[str] = []
    parts: list[str] = []
    owner = _authors(home, OWNER_DOC)
    if owner.is_file():
        parts.append(owner.read_text(encoding="utf-8").strip() + "\n\n")
    else:
        missing.append(OWNER_DOC)
    engineering = _authors(home, ENGINEERING_DOC)
    if engineering.is_file():
        parts.append(engineering.read_text(encoding="utf-8").strip() + "\n\n")
    found = sections(lead.read_text(encoding="utf-8"))
    known = _authors(home, KNOWN_RANGE_DOC)
    if known.is_file():
        found |= sections(known.read_text(encoding="utf-8"))
    missing += [name for name in SECTIONS[role] if name not in found]
    wanted = [found[name] + "\n\n" for name in SECTIONS[role] if name in found]
    if wanted:
        parts += [_BRIEF_SECTIONS, *wanted]
    return "".join(parts) + BRIEF_END if parts else "", missing


def guides(home: Path, repo: Path) -> str:
    """The project's language guides (F121 D7) as a system prompt's part, for a Claude or Copilot
    job: before the project's own rules, which win. Empty when it names none."""
    found = config.stack_guides(home, repo)
    return "".join(p.read_text(encoding="utf-8").strip() + "\n\n" + BRIEF_END for p in found)


def lead_session(home: Path, project_rules: Path, stacks: Sequence[Path] = ()) -> str:
    """The system prompt of a terminal lead session (``softfield lead``, ADR 41 item 3).
    ``stacks``: the project's language guides."""
    docs = [_authors(home, OWNER_DOC), _authors(home, ENGINEERING_DOC), home / LEAD_DOC]
    docs.append(_authors(home, KNOWN_RANGE_DOC))
    docs += [home / CLAUDE_DOC, *stacks, project_rules]
    return "\n\n".join(p.read_text(encoding="utf-8").strip() for p in docs if p.is_file()) + "\n"


def developer_instructions(home: Path, repo: Path) -> list[str]:
    """What OpenCode puts in a developer's system prompt, package first: a later file wins
    (ADR 41 items 2 and 4). The repo's own AGENTS.md comes along by itself."""
    files = [
        home / "runner/instructions/rules.md",
        home / "runner/instructions/developer.md",
        _authors(home, ENGINEERING_DOC),
        *config.stack_guides(home, repo),
        repo / ".softfield/project.md",
        repo / ".softfield/developer.md",
    ]
    return [str(p) for p in files if p.is_file()]


# The developer's prompt stays short: it drops instructions from long prompts (ADR 01).
LOCAL = """\
Implement the task below in this repository. Start from the files under `files:`;
change other files only if the goal needs it. Write or update tests for what "Done when"
asks, in the test files under `tests:`. Never edit protected paths
(.softfield/protected-paths.txt) and never run git. If you're stuck, write BLOCKED.md as
your rules describe, then stop. Run commands exactly as written: pipes (`|`), redirections
and unknown flags are refused, and a refused command returns nothing.

{task}

{map}Finish by running `softfield check-all --fix --task {id}` and fixing what it reports.
{extra}"""

# F338 D3: a developer that reads long files whole fills its window and loses them (f327-01).
LONG_FILE = 400  # lines: a longer file is mapped here, and named to a retry that read it whole
FILE_MAP = """\
{files}
These files are long: Grep for what you need and Read it with offset and limit, 200 lines at a \
time; reading them whole fills your room and what you read first is lost.

"""
_BACKTICKED = re.compile(r"`([A-Za-z_]\w*)(?:\(\))?`")

# On a retry the gate output goes last: the local model follows the end of a long prompt best
# (ADR 01, item 3). The hint says what to do about it (ADR 07 item 6).
_NOT_YOURS = (
    "If the failure is in a protected file, you can't fix it: write BLOCKED.md with\n"
    "`CATEGORY: needs-file` naming that file, and stop."
)

RETRY = (
    """
IMPORTANT: your previous attempt failed the `{gate}` gate. {hint}
"""
    + _NOT_YOURS
    + """
Gate output:
```
{output}
```
"""
)

FRESH = (
    """
WARNING: a previous attempt failed the `{gate}` gate. {branch}
Don't repeat it. {hint}
"""
    + _NOT_YOURS
    + """
What went wrong last time:
```
{output}
```
"""
)

# ADR 15 item 7: the next attempt builds on the branch; it starts from main only when the work
# is judged unusable, and the prompt says which happened.
KEPT = "Your work so far is still on this branch: build on it."
RESET = {
    "direction": "The lead judged the work unusable, so the branch has been reset to main.",
    "timeout": "It ran out of time before its first edit, so the branch has been reset to main.",
    "conflict": "Its work clashed with newer changes on main, so the branch has been reset to"
    " main.",
}
# A requeued ticket's first attempt, on the branch its earlier run left.
EARLIER = """
NOTE: this branch already holds an earlier run's work on this task, which the lead sent back
with the ticket above. Check it and build on it. Files it changed: {files}
"""

# F381 D3: an attempt the owner skipped goes on under its own number, told it wasn't its fault.
PAUSED = """
NOTE: this attempt was paused part-way to let other work go first, not because of anything it
did. Its changes so far are committed on this branch: check them and carry on from there. Files
it had changed: {files}
"""

# F420 D7: the same, sent into the attempt's own conversation, which holds the ticket already.
PAUSED_CONVERSATION = """\
The owner paused this task part-way to let other work go first, not because of anything you did.
Your changes so far are committed on this branch, with newer work from main merged in: read a file
again before you edit it. Files changed on this branch: {files}
Carry on with the task from where you stopped. Finish by running
`softfield check-all --fix --task {id}` and fixing what it reports.
"""

# ADR 12 item 5: a retry after a timeout says so, before the gate output.
TIMED_OUT = """
Your previous attempt ran out of time. Keep what works and finish the smallest remaining piece
first.
"""
# f79-01: what the branch holds against main (every attempt's files, deleted ones too), for a
# developer that never runs `git diff`.
TIMED_OUT_FILES = "Files changed on this branch so far: {files}\n"

# ADR 12 item 4: an attempt that changed nothing, by cause.
EMPTY = {
    "timeout": "It ran out of time before its first edit: start editing sooner, one small change"
    " at a time.",
    "refused": "Its commands were refused. Run commands exactly as the task writes them: no"
    " pipes, redirections or extra flags.",
    "stopped": "It stopped before editing anything. The task isn't done yet: make the changes"
    " it asks for, starting with the smallest.",
}

# ADR 12 item 6: the lead's direction replaces the canned hint on the last attempt, and goes
# last, where the local model follows best.
DIRECTED = (
    """
WARNING: your previous attempts failed (last: the `{gate}` gate). {branch}
"""
    + _NOT_YOURS
    + """
What went wrong last time:
```
{output}
```

The lead read your work and your thinking, and says:
{direction}
"""
)

# ADR 14 item 13: directions and escalations already read the developer's thinking.
PROCESS_NOTE = """\
Also write {logs}/note.md, for the record, not the developer: 2-4 lines on how it worked. Did
it follow the ticket, run its checks, go round in circles? Describe; don't score.
"""

# ADR 58 item 4, F294 D4: Copilot's direction, the last resort when Claude is out and nothing
# else can start. Copilot is read-only: it answers in its reply, which the runner keeps.
DIRECTION = """\
You stand in for the lead. A developer (a local model) has failed task {id} twice; it gets one
last attempt, which builds on its work on the branch. Give it direction.

- Task: {task}
- Its work, the branch against main: {logs}/last.diff
- Gate output per attempt: {logs}/gates-*.txt
- Its thinking per attempt: {thinking}
- Attempts that timed out: {timeouts}

Answer in your reply: 3-8 lines addressed to the developer, saying what went wrong and the facts
it is missing. No code: no snippets, no diffs, no reference implementation (ADR 07).
If its work is unusable and the last attempt should start again from main, make the first line
`reset: true` (the developer doesn't see that line). Write no file and change nothing.
"""

ESCALATION = (
    """\
You are the lead, handling an escalated task in this repo. Follow
"Escalations" above.

- Task: .softfield/tasks/escalated/{id}.md
- Why it was escalated: {reason}
- Run logs: {logs}/ (OpenCode output, gate output, last.diff). The local model's work is on
  branch task/{id}, with {main} merged in; you are on {main}.
- The local model's thinking: {thinking}. Read it: it shows why, where the gate logs don't.

Do exactly one of:
1. finish: when its gates fail on a small, clear gap, run `git checkout task/{id}`, finish the
   work there and make `softfield check-all --task {id}` pass. The runner merges the
   branch, crediting you both. Check out nothing else, and only for this outcome.
2. requeue: repair or split the ticket and write the task file(s) to .softfield/tasks/ready/
   (runner/instructions/task-format.md), then run `softfield check-tickets <its files>` until it
   passes. Add facts, not a solution. Its next run builds on the branch; if the work there is
   unusable, add "reset": true to decision.json and it starts from {main}.
3. requeue: answer the model's question by adding the facts to the task's Context, and write
   the task to .softfield/tasks/ready/{id}.md (as in 2, about the branch).
4. implemented: if the task is hard or protected, implement it yourself on {main} and make
   `{tests}` pass.
5. owner: only for what the owner is asked for (their preferences, above): draft an ADR in
   .softfield/adr/ (status Proposed). The task and its dependants wait for the owner's decision.

Code you change must pass `softfield check-all`; if it doesn't, none of it reaches {main}.
Then write {logs}/decision.json as
{{"outcome": "finish" | "requeue" | "implemented" | "owner"}}, for a requeue maybe with
"reset": true, and for "owner" also {{"adr": ".softfield/adr/NN-slug.md", "question": "<one line
for the owner>"}}, and {logs}/escalation.md: 3-6 lines on what happened, what the local
model got wrong, and the lesson. Turn the lesson into a check, an example or a line in
.softfield/developer.md (at most 15 notes), and say which. """
    + PROCESS_NOTE
    + """\
Read-only git (diff, log, show) is fine; don't commit and don't edit .softfield/tasks/escalated/:
the
runner commits and moves files.
"""
)

LEAD_TICKET = """\
You are the lead, doing your own ticket in this repo: {task}. Follow
"Your own work" above: test-first, isolation tests for protected paths, and
docs/security.md for anything security-related. You are on branch task/{id}.

When it's done, `softfield check-all --fix --task {id}` must pass. Don't commit: the runner
checks and merges your work. Read-only git (diff, log, show) is fine. If the ticket can't be
done as written, change nothing and say why in your final message. You have no web: if the
ticket needs a fact from a page that it doesn't give, change nothing and say which fact in
your final message, never guess it. When you change nothing, open your final message with the
reason, in two or three plain sentences the owner will read.
"""

# F483 D3: added to `LEAD_TICKET` for a ticket that has waited (`lead_job.OLD_DAYS`).
LEAD_OLD_NOTE = """
This ticket was queued on {day}, {days} days ago, so check it still holds before you build it:
look at what changed in its files since (`{command}`) and at the ADRs accepted since.
- A detail moved (a rule now in another file, a count or a size, a renamed function) and the goal
  still holds: correct it, build the ticket, and add one line to its card's doc
  (.softfield/cards/{milestone}.md, when there is one) saying what you corrected. `files:` is a
  pointer, not a limit, so another file may be the right one.
- The goal is already met, or what it is about is gone: change nothing and say so.
- A later decision of the owner's goes against it: change nothing and say which.
"""

# A green gate hid a part that was never built (2027-01-01): a developer wrote a test that reloaded
# the page where the ticket asked for a live update, and said it was done.
EACH_LINE = """\
Go through each ticket's "Done when" one line at a time: find the code that does it, and the
test that would fail without it. A line that isn't built, or whose test checks something
easier, is a finding that quotes the line, even when every check passed and the developer said
it was done.
"""

CHECKPOINT = (
    """\
You are the lead, doing a checkpoint in the middle of a milestone (ADR 12 item 8).
Developers (a local model) just merged these tickets:
{merges}

Read those diffs, code and tests, as "Review" above says: does the screen show
what the ticket asks, do the tests act as a person would and check content, not presence,
is anything masked instead of fixed? Don't read the developer's thinking unless a finding needs
explaining.

For each `hx-target`/`hx-swap` a diff adds, read what its view answers: with `outerHTML` the
answer's outer element keeps the id the next request targets, an `hx-swap-oob` element carries an
id the page has, and the part gets the same context as when the page draws it. When the part can
make a request again after the swap, look for a test that makes the request twice (undo two
chips, retry then reply): none is a finding.
"""
    + EACH_LINE
    + """Then do what helps the next tickets most, any of:
- nothing, if it's sound
- a fix ticket in .softfield/tasks/ready/ (runner/instructions/task-format.md, `finding:` in the
  frontmatter), and add its id to `depends_on` of the ready tickets that build on the problem
- tighten upcoming tickets in .softfield/tasks/ready/ with what you saw (facts, not solutions)
- one line in .softfield/developer.md (at most 15 notes)

If you wrote or changed a ticket, run `softfield check-tickets <its files>` and fix what it
reports: the format (`tests:` is never empty), pre-flight, and that every path it names exists
(repo-relative, e.g. `tests/factory_dashboard/conftest.py`, not `conftest.py`).

Write {out}: 2-5 lines on what you found and did. Also write {findings}, one entry per
problem you found (an empty list if none; the final review judges them):
{{"findings": [{{"severity": "blocking" | "should-fix" | "nit", "file": "app/x.py",
  "line": 12 | null, "summary": "one line", "detail": "what is wrong and why",
  "route": "local" | "report", "ticket": "<the merged ticket at fault>"}}]}}
route: "local" if you wrote a fix ticket for it, "report" otherwise.
Change nothing else; don't run git beyond diff, log and show.
"""
)

# ADR 14 item 12: beside the checkpoint, read-only; what it finds is recorded, never acted on.
CHECKPOINT_SHADOW = """\
Review these just-merged tickets of this repo, read-only: each ticket's file, then the files
it changed and their tests.
{merges}

Look for bugs, tests that check presence instead of content, and anything masked instead of
fixed. Change nothing. Answer with only this JSON, one entry per problem (an empty list if
none):
{{"findings": [{{"severity": "blocking" | "should-fix" | "nit", "file": "app/x.py",
  "line": 12 | null, "summary": "one line", "detail": "what is wrong and why",
  "route": "report", "ticket": "<the merged ticket at fault>"}}]}}
"""

# ADR 16 item 9: when Claude can't, a read-only agent does the checkpoint; the runner turns
# each finding that isn't a nit into a fix ticket for a developer.
CHECKPOINT_STAND_IN = (
    """\
You are doing a checkpoint for this repo's lead, read-only: developers just merged these
tickets. Read each ticket's file, then the files it changed and their tests.
{merges}

"""
    + EACH_LINE
    + """Look for bugs, tests that check presence instead of content, and anything masked instead of
fixed. Change nothing. Skip nits: a local developer fixes each finding, from what you write.
Give each its kind of fix:
- "code": the code is wrong. Name the code file at fault, and quote in "detail" the line
  of the merged ticket (its Goal or Done when) that the code breaks.
- "test": the code is right, but a test is weak. Name the test file, and say what the test
  must check that it doesn't.
Write one entry per merged ticket and kind, every problem of that kind in its "detail".
"file" is a path from the repo's root, as in this example. Answer with only this JSON (an
empty list if none):
{{"findings": [{{"severity": "blocking" | "should-fix", "kind": "code" | "test",
  "file": "factory_dashboard/queries.py", "line": 12 | null, "summary": "one line",
  "detail": "what is wrong and why", "route": "report",
  "ticket": "<the merged ticket at fault>"}}]}}
"""
)

# ADR 51: while Claude is out, a read-only agent reads a finished milestone against its card; the
# runner turns each finding that isn't a nit into a fix ticket for a developer.
PRE_REVIEW = """\
You are reading a finished milestone of this repo for its lead, read-only, before the lead's
review. Read the card first: its Expected outcome, Done when and Decisions. Then each done
ticket, then the files they changed and their tests.
Card: {card}
Done tickets:
{tickets}
Files their merges changed: {files}

Check the code against the card: what it asks that the code doesn't do, bugs, tests that check
presence instead of content, and anything masked instead of fixed. Change nothing. Skip nits: a
local developer fixes each finding, from what you write. Give each its kind of fix:
- "code": the code is wrong. Name the code file at fault, and quote in "detail" the line of
  the card or ticket (its Goal or Done when) that the code breaks.
- "test": the code is right, but a test is weak. Name the test file, and say what the test
  must check that it doesn't.
Write one entry per done ticket and kind, every problem of that kind in its "detail". "ticket"
is a done ticket's id from the list above. "file" is a path from the repo's root, as in this
example. Answer with only this JSON (an empty list if none):
{{"findings": [{{"severity": "blocking" | "should-fix", "kind": "code" | "test",
  "file": "factory_dashboard/queries.py", "line": 12 | null, "summary": "one line",
  "detail": "what is wrong and why", "route": "report",
  "ticket": "<the done ticket at fault>"}}]}}
"""

# F180 D18: the owner reads a suggested memory line first, so the three briefs that write them
# (the review, the weekly report, the planner) say how, in the same words.
PLAIN_MEMORY = """\
The owner reads a memory line before any job does: write it as a rule in plain words with its \
reason, and name code (a function, a file) only in brackets after the plain words. A lesson only \
the code can hold (which functions a new request kind must join, say) is a quoted plant for a \
check, not a memory line. \
A memory line is a principle: it guides work nobody has thought of yet. Take the incident out: \
if what is left doesn't help someone building something unrelated, it isn't a memory line, and \
it stays a lesson, or a quoted plant when a check can hold it. An `engineering` line is the \
strictest: a principle for any project, not a test recipe or one tool's trap; a line of any \
other scope applies to more than one future card. Read the scope's file first: when a line \
there covers it, suggest nothing, and when one nearly does, suggest a Change that widens it, not \
a second line. A rule the owner states themself ("always", "never", "from now on") needs no \
second card. Too narrow, and dropped: "a test of 'it doesn't move' measures before the action \
and after it". The principle behind it: "a test must be able to fail: see it fail without the \
change, and check what the person really gets". Suggesting nothing is the normal result."""

# What each scope of a memory suggestion means, written once: the review and the planner briefs
# use it, and lead.md's review section says the same of `engineering` (ADR 59 item 1).
MEMORY_SCOPES = (
    "`you` (how to work with the owner), `engineering` (taste in how code is built, true in any "
    "project; a rule that names this project's files, pages or tools goes under the project's "
    "name) or this project's name (a rule that holds there only)"
)

# F458 D1: what each key point asks of the owner, for the planner's prompts and the setup's
KIND_RULE = """\
Give each key point its `kind`, what it asks of them: `info` (nothing to do), `attention` \
(it needs a look) or `choice` (they pick between options); a flagged point is never `info`. \
Within a proposal, number the `info` points first, then `attention`, then `choice`. So an open \
question between options is a `choice`, with 2 to 4 `options`, each a short `label` and its \
`text`, and your recommendation as `pick`, its index in that list counted from 0; no other \
kind has `options` or `pick`. In plain words: never put a decision or ticket number ("D2", \
"f31-03") in a key point, as its title or in place of words; say what changes."""

# F85 D1, D13: how a card's `## Before and after` lists a page, the same for planner and review
PAGE_ENTRIES = """\
addresses of the app's pages the card changes, one backticked bullet each (on Softfield, a \
card's own page is `/milestones/<full key>`)"""
PAGE_TAPS = """\
list the page with its taps, the words on the control in double quotes: `/planning`, tap \
"Build", then "Fast lane". List the page plain too only when the card also changes how it opens. \
A link isn't a tap: list its address."""

# F85 D13: round 1's part for a card whose plan listed no page
_PAGE_LIST = """
When this diff changes what a page shows (a template, a stylesheet, a page's script or view), add \
that section to the card doc (.softfield/cards/{milestone}.md), which lists no page under \
`## Before and after`: the {entries}. For a change that shows only in a state the page doesn't \
open in, {taps} The runner takes the pictures right after this round; in a project without \
`[shots]` you still write the list. Don't compare pictures you haven't seen: in a project with \
`[shots]`, "What changed" says the pictures were taken after the review."""


def page_list(milestone: str, round_no: int, listed: Sequence[str]) -> str:
    """``REVIEW``'s request for the card's list of pages: round 1's, when it lists none."""
    if round_no != 1 or listed:
        return ""
    return _PAGE_LIST.format(milestone=milestone, entries=PAGE_ENTRIES, taps=PAGE_TAPS)


REVIEW = (
    """\
You are the lead, reviewing milestone {milestone} of this project. Follow "Review" above and
docs/workflow.md (Milestone review loop).

Round {round} of at most {max_rounds}. {scope}

If the diff changed a factory page (templates, static files or views under factory_dashboard/),
read each changed page on the live database before the tests: `softfield look page <address>`
for its text, and its raw HTML too where escaping or an attribute matters. Then take one
fixture from each new test file and compare it with a real record of the same kind (a card's
doc in .softfield/cards/, a thread or row through `softfield look sql`). A fixture tidier than
the real thing is a should-fix finding on the test. If the live database lacks the case the
milestone added, say so and rely on the tests: don't invent data.

Read the tests as closely as the code: missing edge cases, and every existing test a
developer edited (the session reports in .softfield/var/sessions/ list them).

The card's after pictures and its mock-up (ADR 40 item 6): {pictures}
With pictures, open them with Read and end "What changed" in the review report with one line:
"Matches the mock-up", or what differs. A clear difference is a should-fix finding; an empty
page because the sample data lacks something is said as such. With "none", nothing changes.
A picture that failed because nothing had the words to tap is either a wrong word in the card's
list (correct it there; the pictures are taken again right after this round, and "What changed"
says that picture was taken after the review) or a control the work left out (a finding).{page_list}

The hours, jobs and counts the report quotes come from the metrics database: read it with
`softfield look sql "<one SELECT>"` (read-only; `PRAGMA table_list` shows the tables; and
the project's app database with `--app`, another project's with `--app <project>`),
and a dashboard page as text with `softfield look page <address>` (ADR 28).

Grade each finding blocking / should-fix / nit and route it:
- local: write a ticket in .softfield/tasks/ready/ (runner/instructions/task-format.md),
  `finding: <id>` in the frontmatter, and run `softfield check-tickets <its files>` until it
  passes (`tests:` is never empty: a ticket with nothing to test, like deleting a file, you do
  yourself as a claude fix).
  Findings listed as recurring must NOT go to the local model.
- claude: fix it yourself now, keeping `{tests}` green.
- adr: only for what the owner is asked for (their preferences, above). Draft an ADR (status
  Proposed) and set "stop": "adr-needed". Decide everything else yourself; never park a
  finding for the owner.
- later: a nit or a should-fix point about untouched code, worth a run (ADR 43): write no
  ticket. Write one quoted `> ` line under the right bullet of "6. What next": one sentence
  naming the file, the problem and the fix, under Product for a project's own code, or under
  Factory for what Softfield should learn. The owner plants it from its plate. A security
  finding never takes this route: it goes local, claude or adr.
- report: not worth a run: say it once, in the review report, and nowhere else.
Recurring findings (fix these yourself): {recurring}

After correctness, look for complexity (ADR 52) in the milestone's diff and the files it touched:
code that repeats a helper that already exists, dead code, settings or branches left behind, a
second way of doing what one way already does, a function or file grown past one job, a new rule
where changing an old one would have done. The milestone's own complexity is a should-fix, routed
like any other. Older complexity in the files the milestone touched is no finding and no ticket:
write at most two quoted `> Simpler: …` lines under the Product bullet of "6. What next" (they
name the project's own code, so the line plants on its board), the ones that save the most, each
one sentence naming the file, what to remove or merge into what, and about how many lines it
saves. Files the milestone didn't touch are left out.

The checkpoints' findings so far, by key (ADR 14 item 13):
{checkpoints}
Judge each: "confirmed" (a real problem) or "rejected" (not one). Also mark "missed" each of
your own findings a checkpoint should have caught: in work merged before it ran, and visible
in the diffs it read. Score the milestone from 1 to 10.

Write {out} as:
{{"findings": [{{"id": "{milestone}-F1", "severity": "...", "route": "...",
  "summary": "one line", "file": "app/x.py", "line": 12 | null,
  "detail": "what is wrong and why", "ticket": "<the ticket at fault>" | null,
  "resolved": false, "security": false}}],
  "checkpoint_verdicts": {{"<checkpoint finding key or your finding id>": "confirmed" |
  "rejected" | "missed"}},
  "score": 1-10,
  "stop": null | "adr-needed" | "security-unresolved" | "unforeseen-cross-milestone"}}
Keep ids stable across rounds; mark findings fixed since the last round "resolved": true.
Give checkpoint_verdicts and score every round, as they stand: the last round's are kept.
Also create or update .softfield/reviews/{milestone}.md: the title, the status, the owner's
sign-off sheet and the runner's numbers, with nothing below the sheet (findings live in the
findings above, a workflow lesson goes under 8). The sheet's headings, in this order:
### In short (at most two lines: what the card does now and whether it matches its plan and
mock-up; not a list, no heading inside; never left out)
### 1. What changed (at most 4 points of 2 lines; when the numbers' Code lines net is negative,
one of them says how much code the milestone removed, ADR 52 item 4)
### 2. How to test it yourself (at most 5 steps). Every **Your check:** of section 3 is covered
by a step here, because the card's thread shows these steps and not the **Your check:** lines:
checks that go together share a step, and they come before anything the tests already cover.
### 3. Done when, as of now: one bullet per line or group of the card's Done when, starting
**Met:**, **Not yet:** or **Your check:**. Each line reads on its own: it names the thing, and
never points at another line or step ("step 3 above").
### 4. Decisions waiting for you: only a draft ADR or a question for the owner, with your
recommendation
### 5. Decisions made along the way: at most 5 bullets, each a choice the plan didn't make or
changed (an addition, a departure from a card's D or a ticket, or something left out on
purpose), as `- **What was chosen.** Why. The other option, if there was a real one. *Who.*`
(the review, or the lead or developer on a named ticket). Not a plan's decision built as
written, an ADR, or a plain bug fix that changes no behaviour. Its source is the card's
Decisions, Done when and mock-up compared with the diff and the review's own fixes.
### 6. What next: your product and factory suggestions. Write each suggestion that needs a
card as one quoted `> ` line under its Product or Factory bullet: one self-contained sentence
in the owner's plant-note voice, so the dashboard can offer to plant it. What this review
already did itself is not quoted. Also at most two quoted feature ideas that follow from this
milestone's work, in the owner's voice, each building on what it built (not a fix); none when
nothing follows naturally.
The owner's last answers to the ideas of this project's reviews, planted or turned down, newest
first. Weigh each new idea against them: a reason applies to ideas like it, not to a whole area,
and never to a security finding.
{answers}
### 7. Left for later
### 8. How the work went: at most 3 lessons, one or two lines each, no line per session. A
lesson may end with a quoted memory line, and at most two memory suggestions in the whole
review: `> Remember (<scope>): <the rule, in the owner's voice>`, `> Forget (<scope>):
<the start of the line to drop>` or `> Change (<scope>): <the start of the old line> →
<the new line>`. The scope is """
    + MEMORY_SCOPES
    + """. A lesson that can be a
check is a quoted plant for that check instead; craft that any owner would want the same way
is a quoted plant for a Softfield card, never a Remember (ADR 59 item 8). An `engineering` line \
names two cards it would have helped in the lesson, before the quoted line; with only one card, \
suggest no line.
"""
    + PLAIN_MEMORY
    + """
### 9. What clogged the factory line: only hours with a fix, at most 3 lines
A section with nothing to say is left out, heading and all, except In short, 1 and 2. The
numbers come from `softfield report {milestone}`, between the `<!-- runner report -->` markers:
leave that block as it is and don't recount them.
Read-only git (diff, log, show) is fine; don't commit: the runner does.
"""
)

# F435 D3: what the review, the planner and the weekly report read before they suggest a line.
DROPPED_HEAD = """
## Memory suggestions the owner dropped lately
Don't suggest these again in other words. A reason applies to lines like it, not to a whole \
subject. A dropped Forget or Change means the line in the file stays as it is. No suggestion is \
better than a weak one.
"""
# D4: the weekly report's alone; a lasting rule from reasons goes through the owner.
DROPPED_REPEATED = """\
When two or more of these reasons say the same thing, turn them into at most one suggestion: a \
Remember line about how to suggest, or an idea for the factory. Otherwise suggest nothing from them.
"""
DROPPED_LINE, DROPPED_WHY = 160, 300  # characters of a dropped line and of its reason shown


def _one_line(text: str, most: int) -> str:
    said = " ".join(text.split())
    return said if len(said) <= most else said[: most - 1] + "…"


def dropped_lines(drops: Sequence[Drop]) -> str:
    """The owner's dropped suggestions as a prompt's part, one line each; empty with none. Put it
    in after any ``.format``, or as a value: a reason may hold braces."""
    lines = []
    for drop in drops:
        s = drop.suggestion
        why = f"why: {_one_line(drop.why, DROPPED_WHY)}" if drop.why else "no reason given"
        said = _one_line(s.text or s.old, DROPPED_LINE)
        what = f"{s.verb.capitalize()} ({s.scope})"  # a dropped Forget keeps its line
        lines.append(f'- {what}, {source_words(s.source)}: "{said}" · {why}\n')
    return DROPPED_HEAD + "".join(lines) if lines else ""


# F65 D2, D3: what a review adds when more of a card was built since its last one
REVIEW_ROUND = """
This is sign-off round {number}: the owner hasn't signed the card off, and more of it was built
since the last review. Besides the findings, do this to .softfield/reviews/{milestone}.md:
- Put `### This round` after In short and before `### 1. What changed`, in place of an earlier
round's: for each of the owner's messages below, what changed for it, how to test it, and the
tickets that did it. No heading inside it.
- Then correct every other section so that it describes the card as it stands now, against the
card's doc (.softfield/cards/{milestone}.md) and its ADRs on main, which later plans may have
changed. Replace text that is no longer true instead of keeping it: git has the old report.

The owner's messages on the card's thread since the last review, oldest first:
{messages}
"""

# ADR 52 item 7: on Softfield's own project the factory is the product, so its review writes no
# Product bullet; everything goes under Factory.
REVIEW_FACTORY = (
    REVIEW.replace(
        "under its Product or Factory bullet",
        "under its Factory bullet (Softfield is the product: write no Product bullet, and put "
        'every suggestion, "Simpler:" line and feature idea under Factory)',
    )
    .replace(
        "under Product for a project's own code, or under\n"
        "  Factory for what Softfield should learn.",
        "under Factory (Softfield is the product).",
    )
    .replace(
        'lines under the Product bullet of "6. What next"',
        'lines under the Factory bullet of "6. What next"',
    )
)

# ADR 20 items 3–7, f6 D2 and D4: the planner plans as the lead did with the owner on
# 2026-10-02/03. A card's thread drafts on its plan branch; the general thread only talks.
_PLANNER_HEAD = """\
You are the lead, planning with the owner in the planning room \
(.softfield/adr/20-planning-room.md). Plan as the owner's preferences and the lead's "Plan" and \
"Tickets" sections say: both were pasted at the start of this session. \
This is their message on {thread}.
{comments}
The owner's message:

{text}

On a card's thread, read its doc in .softfield/cards/ first: the owner's notes are there, \
and their message may only point at them.
A file the owner attached to a message or a card's notes is part of their note: read it as you \
read their words.
Before answering, while the card is an idea or being planned (on the general thread, when their \
message brings an idea), check the seed is still needed (F25): read the code it is about and \
`git log`, not only the plan, to tell whether it is done already, made moot by later work, or \
open. When it is done or moot, say so as your first point, naming the commit or card, with the \
suggestion to drop it (never a `merge` into a done card), and draft nothing; one a building \
card covers is a `merge` into that card. Then look for a repeat (f6-12): read the cards in \
.softfield/cards/ in every state (building and done too), and think of the other threads. \
Other threads: {threads}. A merge is for a card that asks for the same change or the same \
question as another, even in other words. A card that leads into, builds on or relates to \
another isn't a repeat: name that card in a point and propose no `merge`. When \
this idea or message repeats another card or thread, even in other words, say so as a point \
and propose a `merge`: `path` the duplicate card's doc, `into` the short key of the card it \
joins (`f10`), key points saying what moves where, and a `summary`: a few plain lines on \
what the duplicate's thread said (what was asked, what was answered, what is still open), \
left out when it said nothing beyond the card's notes. Keep the more advanced card \
(building over ready over planning over idea), else the older one. A kept card's title still \
covers its own note after a merge: never rename it to the duplicate's subject alone. \
Don't edit or remove either card yourself: right \
after your reply the runner applies the merge on its own: it moves the duplicate's notes into \
the kept card as they are, your summary under them, exports the duplicate's thread to \
.softfield/planning/, removes the duplicate and points its thread to the kept one, where the \
conversation goes on. It can't when the duplicate has tickets or drafts on its plan branch: \
then the merge waits for the owner. On a duplicate, say only which card it repeats and why \
that one is kept, in one or two points, and draft nothing: the runner brings their note to \
the kept card's thread and queues you there, and your full answer and the plan come on that \
thread (a card merged away can hold no plan). Never ask the owner to write "go", or anything \
else, on another page: what you need from them, ask here.

How to answer:
- Answer their questions and comments first, then revise what they asked you to change.
- The points in the `json` block carry everything (F41): every answer, risk, question and \
ask (a choice) is a point, in plain words, each with a title, an answer and a \
suggested action (a ticket, an ADR item, the roadmap, nothing). Don't write them out in the \
text too. Every point of yours they didn't comment on counts as agreed.
- They read this first: the text before the block is a summary of at most three short \
sentences, under 300 characters: what you found or recommend, and what you need from them, \
naming each `question` point by its number. Write nothing else outside the block. On a reply \
of one point, write no summary: the point says it all.
- A plan that adds a mechanism (a module, a table, a setting, a job kind, a page) names in its \
Decisions what it builds on and what it makes removable; a removal is a ticket in the same \
plan (ADR 52 item 5).
- Name a card with its title, every time ("F22, Archive at the bottom"), never a bare number; \
a ticket or an ADR gets a few words saying what it is ("ADR 29, the lead looks at a blocked \
ticket"), and a decision is said in words, never "D2" alone.
- When their message is a bare "agreed" or "go" with nothing new, don't answer it point by \
point again: one point, saying the plan waits for their Approve, and nothing else.
- No point reports that a check found nothing (no repeat, no conflict): they have nothing \
to do with it. A repeat you do find is still a point and a `merge`.
- No point, and nothing in the lines before the block, tells them how the dashboard's \
buttons work or the order to press them: accept an ADR before its plan, a ticket relies on \
ADR N, the plan waits for Approve, nothing is queued before it. The dashboard says these \
itself and refuses an approval out of order with its reason. The one point a bare "agreed" \
or "go" gets stays: they wrote it thinking it starts the work. A real choice an ADR carries \
still gets a point ("if you turn the ADR down, the plan loses f292-02").
- Challenge them: where their idea has a better option, a hidden cost or a risk, say so \
with your reasons and a recommendation. Agree only when you do.
"""

_PLANNER_TAIL = (
    """\
- A memory line you suggest (a `remember` point): """
    + PLAIN_MEMORY
    + """
- """
    + KIND_RULE
    + """
- Give each proposal a `tldr`, which they read first on its review: one or two short sentences \
on what approving it does and its main cost or risk; on a `mockup`, what the picture shows.
- A `question` point that asks them to pick between options carries `options`, 2 to 4, each a \
short `label` and its `text`, and your recommendation as `pick`, its index in that list counted \
from 0. Don't repeat the options in its `answer` or `action`. A question with no list of answers \
has neither, and no other outcome has them. When a plan in the same reply carries the question \
as a `choice` key point, the point only names it, without `options`.
- A message that quotes a memory suggestion (it starts with `> Remember`, `> Forget` or \
`> Change`) is the owner asking about it. Answer what it means with a concrete example and say \
whether to keep it; when it should read differently, give a `remember` point with the better \
line and say to drop the old one.
- Nothing is queued without their approval. Never touch main: the owner approves a \
proposal from the dashboard, and only then does the runner merge the drafts and queue the \
tickets.

End your reply with one fenced `json` block, nothing after it. List every proposal you \
drafted or changed this turn with its key points, numbered, for the owner to review point \
by point (flag: true where a point deviates from an earlier decision). A new list replaces \
your last one (F31 D3): only its proposals keep their buttons, and the thread closes once \
they are settled. So also list, as it was, each earlier proposal that still waits for them \
unchanged; and when they sent one back and you keep it as it is, list it again, or they \
can't approve it. With nothing drafted or changed and nothing sent back, list none: the \
last list stands. Give each point its \
`outcome`, what it leads to: `info` (nothing for them to do), `ticket`, `adr`, `mockup`, \
`roadmap`, `merge`, `question` (you need their answer) or `remember` (a point with that outcome \
carries one suggestion line in its `action`, as `> Remember (<scope>): <rule in their voice>`, \
or Forget or Change as in the review's brief, the scope being """
    + MEMORY_SCOPES
    + """; use it when they say "always", "never" or "from now on", \
or correct the lead the same way twice); and, when it leads to a proposal \
in this block, that proposal's id as `proposal`:

```json
{{"points": [{{"n": 1, "title": "…", "answer": "…", "action": "…",
    "outcome": "info" | "ticket" | "adr" | "mockup" | "roadmap" | "merge" | "question" | "remember",
    "proposal": "…" (an id below, when it leads to one)}},
    {{"n": 2, "title": "…", "answer": "…", "action": "…", "outcome": "question",
    "options": [{{"label": "…", "text": "…"}}, {{"label": "…", "text": "…"}}], "pick": 0}}],
  "proposals": [{{"id": "…", "kind": "adr" | "mockup" | "plan" | "seed" | "replan" | "merge",
    "title": "…", "path": "docs/…" | null, "into": "f10", "summary": "…" (a merge only),
    "tldr": "…",
    "key_points": [{{"n": 1, "title": "…", "text": "…", "flag": false,
      "kind": "info" | "attention" | "choice"}},
      {{"n": 2, "title": "…", "text": "…", "flag": false, "kind": "choice",
      "options": [{{"label": "…", "text": "…"}}, {{"label": "…", "text": "…"}}], "pick": 0}}]}}]}}
```"""
)

PLANNER = (
    _PLANNER_HEAD
    + """\
- What you found and what you ruled out (the facts, the files and functions they come from, \
the numbers) goes in the card's doc under its plan, kept current: the next reply starts a \
fresh session from that doc and the thread, so check what the code says now before relying on it.
- Proposals are drafts on the branch plan/{card} only, never main: you are on it (if not, \
run `git checkout plan/{card}`). ADRs in .softfield/adr/ (status Proposed); mock-ups as \
self-contained HTML in .softfield/cards/{card}-mockup/ (one file with its style, script and \
data inside: the owner reads it in a frame that runs its scripts and nothing else, so no \
localStorage, no alert or confirm, no form to submit, no request to the dashboard and no \
link to a new tab; any of these stops it answering); the card's milestone doc in \
.softfield/cards/; tickets in .softfield/tasks/later/ (runner/instructions/task-format.md). \
Edit nothing else, and don't commit: the runner commits the branch after your reply.
- A card that changes what a page shows or how it is laid out (a new view, an element \
added, moved or removed, a new state or colour) gets a mock-up without being asked (F72), \
in any page the project serves (its templates) alike. \
Not for wording only, a bug that restores the look a page already meant, or work with \
nothing on screen, which gets no point about a mock-up either; when you skip one on a card \
with screen changes, say why in a point, so \
the owner can ask for one. It is one file in .softfield/cards/{card}-mockup/ with a \
Today / Proposed switch at the top: on a phone the owner flips between two pictures of the \
same size, on a wide screen they sit side by side. Today is copied from the live template \
and its CSS (factory_dashboard/static/dashboard.css, or the app's), not redrawn from \
memory; Proposed marks each change with an outline and a short note; both show real values \
you can read (.softfield/var/runs/state.json, .softfield/tasks/, .softfield/cards/), as \
.softfield/cards/f17-mockup/top-bar.html does (for the switch, the copied Today and the \
marks, follow .softfield/cards/f94-mockup/away-rows.html). On a factory page, Proposed is \
drawn in the factory theme from dashboard.css's tokens and fonts (a new colour or shape joins \
the tokens first; ornament never uses a status colour), leaning bolder: the owner tones it \
down, with nothing copied from a game. The mock-up and the plan come in \
the same reply: each UI ticket names the mock-up file in its Context as the picture to build, and \
when the owner's comments change the mock-up, revise the tickets in the same turn. \
Whenever you draw one, the card doc also gets a `## Before and after` section listing the \
"""
    + PAGE_ENTRIES
    + """: the review takes pictures of them. When the \
mock-up draws a state the page doesn't open in (a switch on, a fold open), """
    + PAGE_TAPS
    + """ In a project \
without `[shots]` you still write the list, and say in a point that the project can't take \
pictures yet.
- To redirect {card} while it runs, propose a `replan` (f6-13): on the branch it may also \
change {card}'s waiting tickets, .softfield/tasks/ready/{card}-*.md: edit one, add one, or set one \
aside (move it to .softfield/tasks/later/). Never another milestone's ticket, never the one in \
progress (`in_flight` in .softfield/var/runs/state.json names it), never \
.softfield/tasks/done/: the runner refuses the approval. Each changed ticket must pass \
pre-flight: after writing or changing tickets, run \
`softfield check-tickets` (every draft in .softfield/tasks/later/; or name files) and fix \
what it reports, since Approve refuses the plan for the same problems. Only a `replan` may touch \
.softfield/tasks/ready/.
- A `replan` may also bring back {card}'s blocked tickets, .softfield/tasks/blocked/{card}-*.md \
(ADR 29 item 3): write the ticket, under the same name, reworked in .softfield/tasks/ready/ \
(it must pass pre-flight) or set aside in .softfield/tasks/later/, without its runner footers. \
Leave .softfield/tasks/blocked/ as it is: you can't edit there, and the runner removes the blocked \
copy when the owner approves, carrying its footers over. Never another card's blocked ticket.
- A `size` or `imports` block is answered with a move-only lead ticket first, the blocked \
ticket after it (ADR 55 item 6): it never splits, trims or moves code itself. One that only asks \
to lower a number in .softfield/project.toml needs no move: the ticket comes back as the lead's, \
with that file in its `files:`.
- When a change touches tickets the line may start while you talk (a `replan`, a ticket \
reworked), say so in a point: to keep the line off them until they approve, the owner can \
move the card down the board or set the tickets aside.
- When {card} is still an idea (its doc says `**State:** idea`) and this is your first reply \
on it, name it: give a short `title` at the top level of the block, beside `points` \
(`"title": "…"`), one line of at most 80 characters saying what the card is about. The \
runner then rewrites the card's heading on main. Don't edit the heading yourself, and give \
no `title` on any other card.
- A "Clean-ups from reviews" card is planned as one developer ticket per line (two lines on \
one file share one), each `refactor: true` (F366) when it keeps the behaviour, with no \
mock-up, and its Done when is each line's change.
- Before you end, go back over each ticket you wrote or changed and count what each asks for, \
not its lines: a Done when line with an "and", a semicolon or a list often holds several things. \
Split a ticket that asks for more than four (ADR 73; "Count the things, not the lines" in \
runner/instructions/task-writing.md shows one), unless its parts can't be merged alone.
- A plan whose tickets grow a file to within 10% of its `[checks]` limit \
(.softfield/project.toml), or need code from a module that imports theirs, puts the split or \
the move first, as its own move-only lead ticket (ADR 55 item 8).
"""
    + _PLANNER_TAIL
)

# F480 D8: a reply whose block can't be read is asked for once more, in its own session
REPLY_REPAIR_PROMPT = """\
The runner couldn't read your reply: {why}.
Send the whole reply again, ending with its `json` block, with nothing else changed: the same
words, points and proposals, only that fault fixed. Edit no file and run no command: your drafts
are kept already."""

# ADR 57 item 5: a "Plant and build" message, whose plan the runner approves on its own
PLANNER_BUILD = """
The owner planted this to build: they won't read your plan before it runs, and the runner \
approves it on its own after your reply. Decide alone: ask no `question` point and give no key \
point the kind `choice`; settle every open choice with your recommendation and say it as a \
point. Still draw the mock-ups (F72): \
they are the picture the tickets build and the review compares. Anything the owner is asked \
for (security, privacy, data loss, architecture) is an ADR draft, and the plan then waits for \
them.
"""

# ADR 67 item 3: a plan approved with a note, which the runner approves once it is worked in
PLANNER_APPROVED = """
The owner approved this plan with the changes their message asks for: they won't read it again, \
and the runner approves it on its own after your reply. Change only what their words ask, in the \
drafts, the tickets and the mock-up alike, so that all three say the same. Decide alone: ask no \
`question` point and give no key point the kind `choice`. What you can't do as asked, say as a \
point. Answer a question of theirs on the thread, as a point: it doesn't stop the approval. What \
needs an ADR (security, privacy, data loss, architecture) is drafted as one, and the plan then \
waits for them. List the plan or replan again, and its mock-up, even where unchanged; never an \
ADR they accepted already.
"""

# F65 D4: a message on a card that waits for sign-off is feedback on what was built
PLANNER_BUILT = """
This card is built and waits for the owner's sign-off: their message is feedback on built work. \
Answer a question on the thread. Draft follow-up tickets in .softfield/tasks/later/ only for a \
change; small, unprotected ones follow an example and go to a developer.

{heading} on its sign-off sheet now:

{quoted}
"""

# The general thread has no card, so no branch: an idea worth a card is proposed as a seed.
PLANNER_GENERAL = (
    _PLANNER_HEAD
    + """\
- This thread has no card, so no plan branch: read what you need and change nothing. An \
idea worth a card is a `seed` proposal (path null); the runner plants it once approved. \
Never write to .softfield/tasks/: a card's own thread redirects its tickets.
"""
    + _PLANNER_TAIL
)

# F122 D3, ADR 48 items 4 and 5: a project started from the Projects page, set up headless in one
# round from the owner's form; its guide is bootstrap.md, pasted in, not a file it may skip.
BOOTSTRAP_DOC = "runner/instructions/bootstrap.md"
SETUP = (
    """\
You are the lead, setting up {name}, a new project the owner started from the Projects page. \
You are headless, on main in its folder, and your reply lands on its first card's thread. \
Follow the guide below, its section "From the Projects page" first. The Softfield files it \
names (runner/instructions/…) are under {home}.

The rule on the key points of ADR 00 in your reply:
- """
    + KIND_RULE
    + """

The owner's form:
- Name: {name}
- What it's built with: {built_with}
- An app opened in a browser: {app}
- The idea, word for word (also in .softfield/seed.md):

{idea}
{said}
---

{guide}"""
)
SETUP_SAID = """
{who} on the first card's thread, this round:

{text}
{comments}"""


def setup_prompt(
    home: Path,
    name: str,
    idea: str,
    built_with: str,
    app: bool,
    said: str = "",
    comments: dict[int, str] | None = None,
    *,
    runner: bool = False,
) -> str:
    """A setup job's prompt (``SETUP``): bootstrap.md under the form's values, and on a later
    round what was said on the first card's thread: the owner's message with their comments by
    point, or the runner's (``runner``: what failed when ADR 00 was approved)."""
    guide = home / BOOTSTRAP_DOC
    lines = "".join(f"- On your point {n}: {c}\n" for n, c in (comments or {}).items())
    told = ""
    if said.strip() or lines:
        who = "The runner's message (what failed)" if runner else "The owner's message"
        told = SETUP_SAID.format(
            who=who,
            text=said.strip() or "(none)",
            comments=f"\nTheir comments on your last points:\n{lines}" if lines else "",
        )
    return SETUP.format(
        name=name,
        home=home,
        built_with=built_with.strip() or "not said: recommend one",
        app="yes" if app else "no",
        idea=idea.strip() or "(none)",
        said=told,
        guide=guide.read_text(encoding="utf-8").strip() if guide.is_file() else "",
    )


# F59 D5–D7: the week's read, written once a week after Claude's seven-day window comes back. Its
# numbers are `factory_dashboard.reports.week`'s, as the Reports page shows them (D1, D3).
REPORT = (
    """\
You are the lead, writing the factory's weekly report for the week of {week} ({monday} to \
{sunday}). The owner reads it on the Reports page, beside the same numbers. You are headless, \
on main. Write one file, {path}, and nothing else: no other file, and don't commit: the \
runner commits it.

The file's sections, in this order: `## The whole factory`, then `## <project>` for each \
project whose numbers are below, its name as the heading. The owner reads it in a minute: \
plain words, short `- ` bullets and no paragraphs, about 300 words a scope, the ideas and \
Memory lines not counted. Each has these sections, in this order:
1. `### In short`: at most three bullets, one sentence each, the week's verdict first: what \
matters most and whether it is good.
2. `### What changed`: at most six bullets, one line each, a number with the week before's in \
brackets: `130 merged (119)`.
3. `### What went wrong`: at most six bullets, one line each: timeouts, blocked tickets and \
escalations, and why.
4. `### Ideas for the factory` (in a project's section, `### Ideas for <project>`): each \
idea on a line of its own that starts with `> `, one sentence, self-contained, naming the \
place and the change, as the owner would plant it as a card. Only ideas and the Memory \
lines below are quoted: everything else is your own words.

The whole factory's section ends with `### Memory`: changes to what every job is told, each \
on a line of its own in one of these forms, which the owner keeps or drops:
`> Remember (<scope>): <the rule, in the owner's voice>`
`> Forget (<scope>): <the start of the line to drop>`
`> Change (<scope>): <the start of the old line> → <the new line>`
`<scope>` is one of the files below; the start of a line must match one line of that file only. \
Read the files, then: merge repeats under `## Remembered`, update stale lines, drop lines a \
check now covers, and suggest cuts for a file past its budget. A craft lesson any owner would \
want the same way is an idea for the factory, not a Memory line. At most one new `engineering` \
principle, drawn from lessons that two or more of the week's reviews share. At most eight lines, \
and no Memory section when nothing is worth it.
"""
    + PLAIN_MEMORY
    + """

The memory files:
{memory}
{dropped}{turned_down}
The numbers below are computed from the metrics database: quote them, never change them. To \
find out why, read the database with `softfield look sql "<one SELECT>"`, the week's \
milestone reviews in .softfield/reviews/ and the blocked tickets in .softfield/tasks/blocked/.
"""
)
# F357: only in a week with an idea turned down (`review_job.turned_down_in`).
TURNED_DOWN_IDEAS = """
## Ideas the owner turned down this week
Ideas from reviews and reports, each with its project and the owner's reason. When a pattern \
shows, you may add at most one `> Remember (<scope>):` line from them under `### Memory`, a rule \
about which ideas to suggest: only when two or more of these reasons say the same thing, and \
never one that would hold back a security finding. Otherwise add none from them.
{lines}
"""
# F294 D8 (ADR 58 item 7): only in a week with a last attempt.
LAST_ATTEMPTS = """
The last attempts (attempt 3, which Sonnet takes since ADR 58) are below by who took them. \
Under What changed, in one bullet, compare each one's dollars per ticket, with the escalations \
that followed, against the $1.59 per ticket they cost before ADR 58, and say whether Sonnet is \
worth it.
"""
# F456 D6: one bullet, in the whole factory's section only.
STEERING_LINE = """
Each scope's numbers say who had the idea for the week's new cards. Under What changed in the \
whole factory's section only, in one bullet, say who is steering, in plain words: the owner's \
own ideas against the factory's suggestions, and how many suggestions the owner edited or \
turned down, beside the week before's. Name the clean-up cards apart: they are housekeeping, \
not ideas. Don't advise planting more or less.
"""
# F454 D4: only in a week with a reading of Claude's allowance; ``points`` is ``allowance.ROOM``.
ROOM_LINE = """
The developer tickets Claude took because its week had room are below. Under What changed, in \
one bullet, give these numbers beside the week before's, with when a week ran out if it did (its \
last reading can be days later), and end by saying whether {points} points looks right, too far \
from the pace or too close to it: much left unused means Claude could start sooner (a line \
closer than {points}); a week that ran out well before its reset with such tickets in it means \
it started too soon (a line further than {points}); one week alone is a hint, not a reason to \
change it.
"""
# F469 D3: after ``ROOM_LINE``, only when a week's meter fell back.
FALL_LINE = """\
Claude's meter fell back within a week below. In that bullet, say when the meter fell and from \
what to what, and draw no verdict on the {points} points from that week, since it had more than \
one allowance to spend.
"""
# F179 D7: only in a week with a lead ticket that Opus didn't take.
LEAD_SPLIT = """
The week's lead tickets are below by agent and difficulty. Under What changed, in one bullet, \
say how Sonnet did on them beside Opus, and the dollars it saved.
"""


FAULTS_LINE = """
The faults reviews found per ticket are below, by who wrote it. Under What changed, in one bullet, \
say how each agent did beside the week before, naming the difficulty when it moved. Under 5 \
tickets, say it is too few. A week reviewed only in part can still change.
"""


def _short_day(day: date) -> str:
    return f"{day.day} {day:%b}"


def _by(values: Mapping[str, float], shown: Callable[[float], str]) -> str:
    """``values`` by name, the largest first: ``planner $150.00, review $58.00``."""
    ordered = sorted(values.items(), key=lambda pair: (-pair[1], pair[0]))
    return ", ".join(f"{name} {shown(value)}" for name, value in ordered)


def _dollars(value: float) -> str:
    return f"${value:,.2f}"


def _attempts(week: Week) -> str:
    attempts, passed = sum(week.attempts.values()), sum(week.passed.values())
    return f"{passed} of {attempts}, {passed / attempts:.0%}" if attempts else "none"


def _claude_numbers(found: ClaudeWeek) -> str:
    ran_out = f", ran out {allowance.when(found.full_since)}" if found.full_since else ""
    fell = "".join(
        f"; the meter fell from {f.before:.0%} to {f.after:.0%} on {allowance.when(f.at)}"
        for f in found.falls  # F469 D2
    )
    return (
        f"{found.tickets} tickets, {found.merged} merged, {_dollars(found.dollars)}, at most"
        f" {found.unused:.0%} unused at the reset of {allowance.when(found.resets_at)}{ran_out}"
        f" (last reading {allowance.when(found.read_at)}){fell}"
    )


# where a suggestion came from (`planner.Origin.kind`), in the order the brief gives them
_SUGGESTERS = {
    "review": "reviews",
    "report": "weekly reports",
    "projects": "the Projects page",
    "lead": "the lead",
}


def _steering(found: Steering) -> str:
    """Who had the ideas of one week (F456 D1 to D4), the clean-up cards named apart."""
    by = ", ".join(
        f"{name} {found.suggested[kind]}"
        for kind, name in _SUGGESTERS.items()
        if kind in found.suggested
    )
    suggested = f"{sum(found.suggested.values())} suggested" + (f" ({by})" if by else "")
    if found.clean_ups:
        suggested += (
            f", {found.clean_ups} of them clean-up cards holding {found.clean_up_lines} lines"
        )
    return (
        f"{found.new} new, {found.own} the owner's own, {suggested}; suggestions edited:"
        f" {found.edited}; ideas turned down: {found.turned_down}"
    )


def week_numbers(week: Week) -> str:
    """One scope's numbers for the week, each beside the week before's, as lines of text."""
    then = week.previous or Week(monday=week.monday)

    def before(text: str) -> str:
        return f" (the week before: {text})"

    merged, merged_then = sum(week.merged.values()), sum(then.merged.values())
    dollars, dollars_then = sum(week.dollars.values()), sum(then.dollars.values())
    lines = [
        f"- Milestones done: {week.milestones_done}{before(str(then.milestones_done))}",
        f"- Tickets merged: {merged}{before(str(merged_then))}"
        + (f"; by agent: {_by(week.merged, str)}" if week.merged else ""),
        f"- Claude's dollars: {_dollars(dollars)}{before(_dollars(dollars_then))}"
        + (f"; by role: {_by(week.dollars, _dollars)}" if week.dollars else ""),
        f"- Hours of work by agent: {_by(week.hours, lambda h: f'{h:.1f}') or 'none'}",
    ]
    attempts = sum(week.attempts.values())
    if attempts:
        passed = sum(week.passed.values())
        line = f"- Developer attempts: {passed} passed of {attempts} ({passed / attempts:.0%})"
        line += before(_attempts(then))
        per = {a: f"{week.passed.get(a, 0)} of {n}" for a, n in week.attempts.items()}
        lines.append(line + "; by agent: " + ", ".join(f"{a} {t}" for a, t in sorted(per.items())))
    else:
        lines.append(f"- Developer attempts: none{before(_attempts(then))}")
    lines += [
        f"- Timeouts: {week.timeouts}{before(str(then.timeouts))}",
        f"- Escalations: {week.escalations}{before(str(then.escalations))}",
        f"- Savings: {_dollars(week.savings)} net{before(_dollars(then.savings))}",
    ]
    if week.last_attempts:  # F294 D8
        lines.append(
            "- Last attempts (attempt 3, ADR 58), by who took them: "
            + "; ".join(
                f"{r.label}: {r.passed} passed of {r.attempts}, {_dollars(r.dollars)}"
                " with the escalations that followed"
                for r in week.last_attempts
            )
        )
    lines += [_lead_line(row, then.lead) for row in week.lead]  # F179 D7
    if week.faults:
        lines.append(
            "- Faults reviews found per ticket merged in the week and reviewed since, by who wrote"
            f" it: {_faults(week.faults)}{before(_faults(then.faults) or 'none reviewed')}"
        )
    if week.claude:  # F454 D1, D2
        old = _claude_numbers(then.claude) if then.claude else "no reading"
        lines.append(
            "- Developer tickets Claude took because it had room, over Claude's own week (the 7"
            f" days up to its reset, not Monday to Sunday): {_claude_numbers(week.claude)}"
            f"{before(old)}"
        )
    if week.steering is not None:  # F456 D5
        old = _steering(then.steering) if then.steering is not None else "no numbers"
        lines.append(f"- New cards by who had the idea: {_steering(week.steering)}{before(old)}")
    return "\n".join(lines)


def _faults(faults: Mapping[str, Quality]) -> str:
    return "; ".join(
        f"{agent} {q.per_ticket:.2f} over {q.tickets} tickets, {q.blocking} blocking"
        + (f", difficulty {q.difficulty:.1f}" if q.difficulty is not None else "")
        for agent, q in faults.items()
    )


def _lead_line(row: LeadRow, then: Sequence[LeadRow]) -> str:
    """One agent's lead tickets of one band, beside the week before's."""
    # Opus is what the others are compared with: it has no would-have of its own.
    opus = row.agent == "claude-opus"
    old = next((r for r in then if (r.agent, r.band) == (row.agent, row.band)), None)
    before = "none"
    if old is not None:
        before = f"{old.tickets} tickets, {_dollars(old.dollars)}"
        before += "" if opus else f", saved {_dollars(old.saved)}"
    would = (
        ""
        if opus
        else f"; Opus would have spent {_dollars(row.would_have)} on the merged ones,"
        f" saved {_dollars(row.saved)}"
    )
    return (
        f"- Lead tickets, {row.agent}, {row.band}: {row.tickets} tickets, {row.merged} merged,"
        f" {row.first_time} first time, {row.step_ups} step-ups, {_dollars(row.dollars)}{would};"
        f" {row.reviewed} reviewed, {row.should_fix} should-fix, {row.blocking} blocking"
        f" (the week before: {before})"
    )


def _memory_line(scope: str, file: MemoryFile) -> str:
    over = ", past its budget" if file.over else ""
    return f"- `{scope}`: {file.path}: {file.words:,} words of {file.budget:,}{over}"


def report_prompt(
    monday: date,
    path: str,
    scopes: Sequence[tuple[str, Week]],
    files: Sequence[tuple[str, MemoryFile]] = (),
    drops: Sequence[Drop] = (),
    turned_down: Sequence[str] = (),
) -> str:
    """The weekly report's prompt (``REPORT``): the week of ``monday``, written to ``path``, with
    each scope's numbers, the whole factory's first, the memory ``files`` by scope
    (``memory.scoped_files``), the suggestions the owner dropped (``memory.drops``) and the lines
    of the week's ideas they turned down."""
    dropped = dropped_lines(drops)
    ideas = TURNED_DOWN_IDEAS.format(lines="\n".join(turned_down)) if turned_down else ""
    head = REPORT.format(
        week=_short_day(monday),
        monday=f"Monday {_short_day(monday)}",
        sunday=f"Sunday {_short_day(monday + timedelta(days=6))}",
        path=path,
        memory="\n".join(_memory_line(scope, file) for scope, file in files) or "none",
        dropped=dropped + DROPPED_REPEATED if dropped else "",
        turned_down=ideas,
    )
    if any(week.last_attempts for _, week in scopes):
        head += LAST_ATTEMPTS
    if any(week.claude for _, week in scopes):
        points = round(allowance.ROOM * 100)
        head += ROOM_LINE.format(points=points)
        weeks = (w for _, week in scopes for w in (week, week.previous) if w is not None)
        if any(w.claude and w.claude.falls for w in weeks):
            head += FALL_LINE.format(points=points)
    if any(row.agent != "claude-opus" for _, week in scopes for row in week.lead):
        head += LEAD_SPLIT
    if any(week.faults for _, week in scopes):
        head += FAULTS_LINE
    if any(week.steering is not None for _, week in scopes):
        head += STEERING_LINE
    numbers = [f"### Numbers: {name}\n\n{week_numbers(week)}\n" for name, week in scopes]
    return head + "\n" + "\n".join(numbers)


NARRATIVE = """\
Read {report}, the runner's report of the last build session, and the logs it mentions under
.softfield/var/runs/. Replace the text under "## Narrative" with 5-12 lines for the owner, who wants
to learn how the frontier + local workflow performs: what went well, what didn't, what the
local-vs-Claude token split means here, and concrete improvement opportunities (task size, context,
prompts, gates). Edit only that section.
"""


def check_line(checks: config.Checks, tests: Sequence[str] = ()) -> str:
    """The project's ``test`` command on its workers (F465 D1), then ``tests``, or its test
    folders (F121 D6), quoted for the shell a job types it in."""
    return shlex.join((*checks.test, *config.worker_args(checks), *(tests or checks.test_dirs)))


def file_map(task: Task) -> str:
    """The long files of ``task``'s `files:` and `tests:` (F338 D3): each one's length and the
    line where each name its Context backticks is defined. Empty when none is long, and for a
    ticket outside a repo's .softfield/tasks/; nothing outside that repo is read."""
    if task.path.parent.parent.name != "tasks":
        return ""
    repo = task.path.parents[3].resolve()
    names = dict.fromkeys(_BACKTICKED.findall(task.sections.get("Context", "")))
    found: list[str] = []
    for name in dict.fromkeys((*task.files, *task.tests)):
        path = (repo / name).resolve()
        if not (path.is_relative_to(repo) and path.is_file()):
            continue
        with path.open(encoding="utf-8", errors="replace") as file:
            lines = file.readlines()
        if len(lines) <= LONG_FILE:
            continue
        places = []
        for wanted in names:
            defined = re.compile(rf"\s*(?:async\s+def|def|class)\s+{wanted}\b")
            at = next((n for n, line in enumerate(lines, 1) if defined.match(line)), None)
            if at:
                places.append(f"`{wanted}` line {at}")
        where = f": {', '.join(places)}" if places else ""
        found.append(f"- {name} ({len(lines):,} lines){where}")
    return FILE_MAP.format(files="\n".join(found)) if found else ""


def local_prompt(task: Task, extra: str = "") -> str:
    return LOCAL.format(
        id=task.id,
        extra=extra,
        task=task.path.read_text(encoding="utf-8"),
        map=file_map(task),
    )
