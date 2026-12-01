# F317: Shared open_page helper for the dashboard's browser tests

The planning thread behind F317's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-28 20:56

> Simpler: tests/factory_dashboard/test_app.py repeats the same eight-line `route` function in 47 Playwright tests; one shared `serve(page, client)` fixture in its conftest would save about 350 lines. From F291's review.

## The lead, 2026-11-30 21:19

> I've drafted a two-ticket plan for F317. A shared helper already exists in the tests, so the plan moves it to the conftest instead of writing a new fixture, and it can't be called `serve` because a fixture already has that name.
>
> 1. **A shared helper already exists; move it rather than write a new one**: You're right about the repeats: test_app.py has 46 copies of the same `route` function, and test_agents.py has 2 more. But the shared version is already written. It's `_open(page, client, path)` in test_planning.py, and seven test files import it from there, test_app.py included (as `open_planning_page`). It does what the copies do, and it also passes POSTs through. A new fixture would make two helpers doing the same thing. The plan moves `_open` into the conftest as `open_page` and points all seven imports at it.
>    Action: Ticket f317-01: move it to the conftest and point every import at it.
> 2. **Not a fixture called `serve`**: The conftest already has a fixture called `serve`. It builds a test client over the live rows, and dozens of tests use it, so that name is taken. It also doesn't need to be a fixture: it takes the page and the client the test already has, the same way the conftest's `poll` and `watch_requests` do. So it's a plain function: `open_page(page, client, path, origin=…)`. The `origin` setting covers the tests that open the dashboard at the home network address.
>    Action: Card Decision D1.
> 3. **What goes and what stays**: These go: every copy in test_app.py that only serves static files and passes everything else to the client, test_app's `_open_at`, and test_agents' two copies. That's about 400 lines fewer. These stay: the copies that answer some address their own way. Some block the 5-second poll, record what was posted, answer 500 on purpose, or count page loads. test_overview's `open_overview`, which answers 404 to anything but three pages, stays too. Those differences are what those tests check.
>    Action: Ticket f317-02, card Decision D3.
> 4. **One small difference to watch: error codes**: The copies always answer 200, even when the app says otherwise. `open_page` passes on the app's real status code. On an error code the page doesn't swap in the new content, so in theory a test that relied on the copy could turn red. The ticket says: keep that test's copy and add a one-line comment saying why. No test's assertions change.
>    Action: In f317-02's Context and the card's Decision D4.
> 5. **Who builds it: a developer, in two tickets**: Both tickets touch only tests, follow code that already exists, and change nothing a test checks: that's developer work. The first moves the helper; the second removes the copies and waits for the first. Each is about one ticket's length, roughly 45 minutes going by recent tickets. Both pass the ticket check.
>    Action: Queued at your Approve, in the board's order.
> 6. **test_app.py stays over F303's size limit**: Even after this, test_app.py is about 5,200 lines. F303 ("From a factory suggestion: add a size check") sets 4,000 lines as the limit for test files and already lists test_app.py as allowed over it. So nothing blocks, but this card doesn't bring the file under the limit. Splitting it by page is a separate piece of work. Under F303's own rules, that split gets planned before a ticket needs to grow the file.
>    Action: Nothing now. If you want the split sooner, plant: "Split tests/factory_dashboard/test_app.py by page (top bar, notifications, theme, tickets) so it's under the 4,000-line test limit."
>
> Proposals:
> - One shared open_page for the dashboard's browser tests (plan)
