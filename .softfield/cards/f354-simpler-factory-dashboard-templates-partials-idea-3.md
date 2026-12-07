# Milestone F354: Idea plate: its inline scripts move to one static idea.js

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-05.

## Notes
Simpler: factory_dashboard/templates/_partials/idea.html carries three long inline scripts (the Plant buttons' config-request, Edit first and Put them back); move them into one small static idea.js with named functions, so the template drops about 6 dense lines and the behaviour gets one place to read. From F341's review.
