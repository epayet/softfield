# Milestone F438: Clean-ups from reviews: home path, theme switch, adding a project

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-25.

## Notes
- Simpler: `_where` in `runner/memory.py` and `home_path` in `runner/requests.py` are the same function; keep one and call it from both, about 6 lines less. From F401's review.
- Simpler: in factory_dashboard/templates/base.html, let the theme button's update() listen to themechange and remove the copy of it in the system-theme listener at the top; it saves about 8 lines. From F38's review.
- Simpler: in runner/cli.py, make `_create` and `setup.join` in runner/setup.py share one function for adding a project (register it, publish its cards, ask for its first plan), about 6 lines less and one place to change. From F236's review.
