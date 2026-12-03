# Milestone F347: Projects page: its script in projects.js, one afterSwap listener

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-03.

## Notes
Simpler: in factory_dashboard/templates/projects.html, merge the two htmx:afterSwap listeners (pause redraw and archive redraw) into one that picks plate or section from the done line's id, and move the page's inline script into factory_dashboard/static/projects.js, about 10 lines fewer. From F123's review.
