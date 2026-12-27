---
id: f335-02-pictures-in-the-readme
milestone: f335-improve-what-the-what-makes-softfield
agent: lead
difficulty: 5
depends_on: [f335-01-readme-start-and-difference]
files:
  - README.md
  - docs/pictures/take.py
  - docs/pictures/overview.png
  - docs/pictures/board.png
  - docs/pictures/planning-phone.png
tests:
  - tests/runner/test_cli.py
commands: [uv run --frozen python docs/pictures/take.py]
---

### Goal
Show the dashboard at work in `README.md` with three pictures, taken by a small script that can take them again when the pages change.

### Context
- D5 to D7, "Draft of the README's top" and "What was found" in `.softfield/cards/f335-improve-what-the-what-makes-softfield.md`.
- How a copy of the database is made and served: `[shots]` in `.softfield/project.toml`, and `copy` in `runner/backup.py`. How the browser is limited to GETs on the app's own address: `allowed` in `runner/shots.py`. Its pictures are full pages; these show the first screen only.
- The tables: `runner/metrics.py`. The other projects leave the copy, never the real database.
- **The repo is public, and main can be pushed before the owner looks: a picture shows nothing of any other project.** Open each picture with Read before finishing.

### Done when
- `uv run --frozen python docs/pictures/take.py` writes the three pictures in the dark theme and stops the dashboard it started; it only reads the real database, and its copy is gone afterwards
- `docs/pictures/overview.png` and `docs/pictures/board.png` show Softfield's Overview and Board as a computer's first screen, 1440 px wide
- `docs/pictures/planning-phone.png` shows, at a phone's width, the Planning thread of a signed-off card whose thread is already in `.softfield/planning/`, with the lead's points in view
- no picture names another project in the project picker, "Now", "Needs you" or anywhere else, nor shows an address other than 127.0.0.1
- each picture is under 500 KB
- `README.md` has "What it looks like" between "What makes it different" and "Status": the three pictures, each with alt text and a line saying what it shows, the phone's one no wider than a phone; the "Built with it" lines end that section
- the listed `tests:` pass, before and after the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
