# Milestone F318: Simpler: the plant button and its on-its-way line are…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-11-28.

## Notes
Simpler: the plant button and its on-its-way line are written out three times (twice in factory_dashboard/templates/projects.html and once in _partials/app_row.html); one small Jinja macro taking the project, the value and the label would save about 8 lines and keep the wording from drifting apart. From F297's review.
