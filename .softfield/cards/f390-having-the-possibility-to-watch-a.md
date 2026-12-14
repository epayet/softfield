# Milestone F390: Watch a job live on its page: thinking, text and tool calls, as in a terminal

> **State:** ready · **Area:** factory
> Planted by the owner on 2026-12-10.

## Notes
having the possibility to watch a ticket being worked on live would be interesting, whether that's opencode or claude, seeing the thinking live and the text the same way that happens in a terminal, but on the web would be interesting. a bit like the project live docker lines

## Expected outcome
A running job's page (`/jobs/<n>`) opens with a **Live** box at the top: what the agent thinks, says and does, one line each, as in a terminal, refreshed every 5 s and kept at the bottom unless the owner scrolls up, like an app's Logs box on `/projects`. A finished job shows its whole transcript in the same box, without polling. The Overview's Now plate says "Watch live ›" for the job that runs.

## Done when
- On a developer (OpenCode) job, the box shows the model's thinking, its text and each tool call (read, edit, bash…) with its target, in order, within 5 s of it being written.
- On a Claude job (lead ticket, planner, review), it shows Claude's text and each tool call; each thinking block is a "thinking…" line, because headless Claude writes it empty (see D4).
- A finished job's page shows the whole transcript; a job with no log says so.
- To test: start the runner, open the Overview on a phone, tap "Watch live ›" on the Now plate, watch lines arrive; scroll up and see they don't pull you down; open an old job and read its transcript.

## Decisions
- **D1 Builds on what's already written: the logs and OpenCode's database.** Both agents already stream to the job's log line by line (f1 D3), and `jobs.log_path` is stored when the job starts. Nothing in the runner changes: no new table, no new setting, no new job kind. The dashboard only reads.
- **D2 One reader, one shape.** `factory_dashboard/transcript.py` owns `Entry(kind, text)` (kind one of `think`, `say`, `tool`, `result`, `note`) and `transcript(log_path: Path, *, opencode_db: Path = OPENCODE_DB) -> list[Entry]`, oldest first.
  - **OpenCode logs** (`opencode-*.jsonl`): the session id comes from the log (`runner.local_model.stream_facts`); the entries come from that session's rows in OpenCode's database, read-only, in order (`reasoning` → think, `text` → say, `tool` → tool with its target: `filePath` relative to the repo, `pattern`, or `command`), as `runner.local_model.session_reasoning` reads them. When the database has no such session (an old job, a cleared database), the entries come from the log's own events, without thinking.
  - **Claude logs** (`claude-*.log`, stream-json): `assistant` messages give `thinking` → think (its text, or "thinking…" when empty), `text` → say, `tool_use` → tool (name and its `file_path`, `pattern` or `command`); `user` tool results → result, cut to their first 3 lines.
  - A line the reader can't parse is skipped; the runner's own markers (`--- timed out ---`, `--- stopped … ---`) → note. A missing file gives an empty list. It never raises: the page must open whatever the log holds.
  - Each entry's text is cut at 600 characters; a tool's output is never shown in full (a read of a 3,000-line file is one line: `read tests/factory_dashboard/test_thread.py 2970–3069`).
- **D3 The box is the Logs box's twin.** The job page's first panel, **Live**, holds a `.tail` box (its CSS from F284 D7) whose `<pre>` asks `GET /jobs/{id}/transcript` (an HTML partial, the last 200 entries) every 5 s while the job's outcome is `running`, as `factory_dashboard/templates/_partials/app_row.html`'s box does, with `[!document.hidden && window.liveIdle()]` (F384 D3). When the job has ended the box is drawn once with every entry and doesn't poll. Each kind has its own look, all in ink and rules, never a status colour: think in muted italics with a `·` gutter, say in plain ink, tool in mono with a hazard `▸`, result in muted mono indented, note in the hazard part style (`pre .part`). The panel's header says what each look means.
- **D4 Claude's thinking stays hidden for now.** Headless Claude writes every thinking block empty (only its signature: 11 of 11 in planner job 3782's log); it's a known Claude Code behaviour, not something a flag of ours turns on. The box says "thinking…" in its place. Revisit if Claude Code changes it; nothing is built for it.
- **D5 Stay at the bottom, one rule in one place.** The "keep the box at the bottom unless the owner scrolled up" handlers move from `factory_dashboard/static/projects.js` to `base.html`'s shared script, so the Logs box and the Live box share them. projects.js keeps its open/close of the Logs box.
- **D6 The way in.** The Now plate (`factory_dashboard/templates/_partials/running.html`) turns "job N ›" into "Watch live ›" pointing at `/jobs/N#live`. The ticket page's job links stay as they are.
- **Removable:** nothing new becomes removable; the job page's Session panel keeps the log path (the box is its reading, not its replacement).
- **Not in this card:** Copilot jobs write their log only at the end (`runner/copilot.py`), so their box fills at the end; token-by-token text (Claude's `--include-partial-messages`) isn't worth its log size at a 5 s refresh.

## Before and after
- `/jobs/3769`
- `/`

## Tickets
1. `f390-01-job-transcript-reader` (lead): D2's reader and its tests.
2. `f390-02-tail-stays-at-bottom-shared` (developer): D5.
3. `f390-03-live-box-on-the-job-page` (developer, after 01 and 02): D3, the picture in `.softfield/cards/f390-mockup/live-box.html`.
4. `f390-04-watch-live-on-now` (developer, after 03): D6.
