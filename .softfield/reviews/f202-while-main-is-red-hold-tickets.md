# F202 review: While main fails its tests, only the ticket that mends it runs

- **Status:** done, signed off by the owner on 2026-12-22.

**Status:** round 1 done, two fixes made by the review, nothing waiting for you.

### 1. What changed
- While main fails its own tests, no ticket starts except the one that would mend it. Developer tickets no longer spend an hour of Qwen just to end up waiting on their branch (ADR 47).
- The ticket that mends main never waits for main itself. If its fix doesn't work, it fails like any other attempt, so a red main can no longer stall the line with each side waiting on the other.
- If a repair ticket is queued after main went red, the next pick finds it as the mender. Main's failing checks now add up: fixing the tests alone no longer counts as mending main while `layout` still fails.
- The owner's red-main item says what is held ("no other ticket runs until main passes") and ends "nothing would mend it yet" when no ticket would mend it.

### 2. How to test it yourself
1. Nothing to set up: the next red main shows it. On the desk, the "main fails tests" item should read "no other ticket runs until main passes".
2. While that item is open, the line on the Overview should run only the ticket the item names, or nothing when it says "nothing would mend it yet".
3. Queue a ticket whose `files:` names the failing file. At the runner's next pick it should start, and no other ticket should.
4. Once main passes again, the item should clear and the waiting tickets should run their gates and merge.

### 3. Done when, as of now
- **Met:** while main fails `tests`, every ready ticket waits but the mender. Only the lead's tickets and those already waiting are held while main fails only diff checks. Tested both ways.
- **Met:** a new failure on main adds its checks to the list. The review added one thing: a check main passes again leaves the list, so the developers' tickets resume once the tests pass.
- **Met:** the mender never waits for main, in the lead's path and the developer's path. Its failed attempt counts as an attempt.
- **Met:** the mender is looked for again at each pick from what main's failing checks said, and an older state file without that text loads with its mender kept.
- **Met:** the owner's item wording, with and without a mender.
- **Your check:** the next real red main on the desk and the Overview (steps 1–4). The live database has no red main to look at right now.

### 5. Decisions made along the way
- **A check main passes again leaves the red main's list.** Without this, mending the tests while `layout` still failed kept every ticket held, and with no `layout` mender the whole line stopped. ADR 47 item 1 holds every ticket only while main fails its tests. The other option was to leave the list until every check passes, which is what was built. *The review.*
- **The mender is looked for before the milestone filter at each pick** (`loop.py`), so a run limited to one milestone still saves the mender for the others. *The lead on f202-02.*

### 6. What next
- **Factory:**
  > When the runner finds a mender for a red main later, or main fails one more check, rewrite the open main-red item so it stops saying "nothing would mend it yet" or "no other lead ticket" (runner/developer_job.py: look_for_mender and _main_is_red).
  > Show the red main's mender on the Overview's line as its own crate, tagged "mends main", so I can see at a glance why everything else waits.

### 8. How the work went
- Two Sonnet lead tickets, one attempt each, about three minutes and $0.31–0.37 apiece. The plan's decisions were precise enough to build as written.
- The one real gap came from the plan, not the build: D2 said how checks join the list but not how they leave it, and the ticket's test pinned that gap down as intended behaviour. When a plan adds to a list in the state, it should also say what removes an item.
  > Remember (engineering): when a piece of saved state only ever grows, say in the plan what makes it shrink, or it stays stuck after the cause is gone.

<!-- runner report -->
<!-- /runner report -->
