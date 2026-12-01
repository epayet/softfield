# Milestone F326: Idea plate: test "still plantable" once, not twice

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-01.

## Notes
Simpler: factory_dashboard/templates/_partials/idea.html repeats its "still plantable" condition as `plantable` and as the if/elif/else below it; draw the tag's "your words" from inside one branch and drop the extra set (about 2 lines, and one condition to keep in step). From F302's review...
