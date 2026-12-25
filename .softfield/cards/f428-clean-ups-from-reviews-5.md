# Milestone F428: Clean-ups: archived threads, the Milestones list and a repeated logo test

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-24.

## Notes
- Simpler: in factory_dashboard/planning.py, archived() and set_aside() each read and build the whole archived list to keep their part of it; build it once and split it in two, about 15 lines less and half the work on every Planning refresh. From F324's review.
- Simpler: in factory_dashboard/milestones.py, milestone_rows reads the project's milestones twice (milestone_meta, then no_data) and copies the first into two dictionaries; read them once and use the rows, about 20 lines less. From F228's review.
- Simpler: in tests/factory_dashboard/test_app.py, remove test_the_logo_themes_differ, since test_the_logo_follows_the_theme_tokens already checks each colour in both themes; it saves about 28 lines. From F68's review.
