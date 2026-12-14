---
id: f390-01-job-transcript-reader
milestone: f390-having-the-possibility-to-watch-a
difficulty: 4
depends_on: []
agent: lead
files:
  - factory_dashboard/transcript.py
tests:
  - tests/factory_dashboard/test_transcript.py
---

## Goal
One reader turns a job's log, OpenCode's or Claude's, into the plain lines a terminal would show: what the agent thinks, says, runs and gets back, oldest first (F390 D2).

## Context
- `.softfield/cards/f390-having-the-possibility-to-watch-a.md`: D2 gives the module, `Entry`, `transcript(...)` and how each kind of line is read; D4 why Claude's thinking reads "thinking…".
- OpenCode: `runner/local_model.py`'s `stream_facts` gives the session id from the log, `session_reasoning` shows how to read that session's parts from OpenCode's database read-only, and `OPENCODE_DB` is the default path. A real log: `.softfield/var/runs/20261211-010851/f382-04-fix-since-the-review-data-tests/opencode-1.jsonl` (its `tool_use` events carry `part.tool` and `part.state.input`).
- Claude: `runner/claude.py`'s `_parse_stream` reads the same stream-json. A real log: `.softfield/var/runs/20261214-194739/claude-planner-f389#2420-4.log` (its 11 thinking blocks are all empty, only a signature).
- Tests build small logs and a small OpenCode database in `tmp_path`; nothing reads the real ones.

## Done when
- An OpenCode log whose session is in the database gives its reasoning, text and tool parts in order as `think`, `say` and `tool`; a tool's target is its `filePath` relative to the repo (with offset–end when read with a limit), its `pattern`, or its `command`.
- The same log with no such session in the database (or no database) gives its tools and text from the log's own events, no `think`.
- A Claude log gives `think` ("thinking…" when its text is empty), `say`, `tool` (name and `file_path`, `pattern` or `command`) and `result` (the tool result's first 3 lines).
- The runner's markers (`--- timed out ---`, `--- stderr ---` with text, `--- stopped … ---`) give a `note`; an empty stderr gives none.
- A missing file gives `[]`; a line that isn't JSON is skipped; no input raises.
- Every entry's text is at most 600 characters.
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
