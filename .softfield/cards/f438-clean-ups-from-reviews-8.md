# Milestone F438: Clean-ups from reviews: home path, theme switch, adding a project

> **State:** ready · **Area:** factory · **Origin:** review · **From:** F401 · **Edited:** no
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: `_where` in `runner/memory.py` and `home_path` in `runner/requests.py` are the same function; keep one and call it from both, about 6 lines less. From F401's review.
- Simpler: in factory_dashboard/templates/base.html, let the theme button's update() listen to themechange and remove the copy of it in the system-theme listener at the top; it saves about 8 lines. From F38's review.
- Simpler: in runner/cli.py, make `_create` and `setup.join` in runner/setup.py share one function for adding a project (register it, publish its cards, ask for its first plan), about 6 lines less and one place to change. From F236's review.

## Expected outcome
Three rules that were written twice are written once, and nothing you see changes: how a folder in your home is shown (`~/…`), how the theme switch follows the theme, and how a project joins the factory.

## Done when
- one function writes a path as `~/…`, and the Memory and Projects pages' words are as before (f438-01)
- the theme switch's knob and title are set by one function, whether you press it or your device changes its theme (f438-02)
- `softfield create` and a setup from the Projects page add a project through one function, with the same words and the same rows as before (f438-03)
- all gates pass

## What I found (2026-12-25)
- **The path:** `_where` in `runner/memory.py` (three uses) and `home_path` in `runner/requests.py` (one use, and two in `factory_dashboard/projects.py`) have the same body. `runner/requests.py` imports `runner/memory.py`, so memory can't import it from there; both import `runner/config.py`, which imports neither and already holds `projects_root`.
- **Not the same thing:** `_where` in `factory_dashboard/line.py` says where an agent runs. It stays.
- **The theme:** in `factory_dashboard/templates/base.html`, the system-theme listener in the head sets the button itself, then dispatches `themechange`; the button's click dispatches it too, then calls `update()`. `factory_dashboard/static/charts.js` listens to the same event. A change before the button exists is covered by the `update()` run once the page is loaded.
- **Its tests are there:** `test_live_system_theme_changes_sync_button_and_dispatch_themechange` and `test_without_stored_value_follows_the_system` cover the device's change, and the f69 tests the press.
- **Adding a project:** `_create` in `runner/cli.py` and `join` in `runner/setup.py` both register it, publish its cards and ask for its first card's plan. They differ in one thing: `join` asks though the card's thread has begun (`begun=True`), `create` doesn't. No test checks that through `create`.
- **Not a third copy:** `start_project` in `runner/setup.py` registers a project as "setting up" and asks for no plan. It stays.
- **F69's waiting ticket** f69-13 rewrites the same theme listener. It reads the code as it is then, so either order works.

## Decisions
- **D1.** `home_path` moves to `runner/config.py`, name and behaviour kept; `_where` in `runner/memory.py` goes, and every caller uses `config.home_path`. No alias stays in `runner/requests.py`.
- **D2.** The button's `update()` listens to `themechange`; the copy in the head and the click's own call go. `update()` still runs once at load.
- **D3.** `add_project(folder, db, name, at, *, begun=False)` in `runner/setup.py` registers, publishes and asks for the first card's plan, and returns whether it asked. The checks before it, and the words after it, stay with each caller.
- **Builds on** what is there; no new module, setting or page.

## Tickets
- f438-01-home-path-written-once (lead, refactor, as `runner/` is protected): D1
- f438-02-theme-button-listens (developer, refactor): D2
- f438-03-one-way-into-the-factory (lead, refactor, as `runner/` is protected): D3
