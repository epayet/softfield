# F340: Pause and resume tests share one route helper

The planning thread behind F340's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-02 08:19

> Simpler: in tests/factory_dashboard/test_app.py the three pause and resume tests (around lines 2676–2880) each write the same route that records `/requests` and swaps a stale and a fresh `/live`; one shared helper would save about 40 lines. From F317's review.

## The lead, 2026-12-03 07:41

> The plan is one developer ticket that only touches tests. It's drafted on the branch and passes pre-flight.
>
> 1. **The repeat is real, and F317 left it on purpose**: In tests/factory_dashboard/test_app.py, the three tests at lines 2672, 2737 and 2797 each contain the same 13-line route function and the same 5-line wait for the post. The only difference between them is /live: the first test cuts it off, and the other two answer with an out-of-date top bar first and an up-to-date one after. F317, Simpler tests: factory_dashboard/test_app.py, kept these copies on purpose because they answer some addresses in their own way. Its shared open_page couldn't take them over. One local helper takes about 40 lines out, as you said.
>    Action: One ticket, f340-01-one-route-for-the-pause-tests: the helper _open_with_bars(page, client, bars) and a small _posted_kinds for the wait loop.
> 2. **The fourth test near them keeps its own route**: test_refused_post_shows_error_and_restores_button (line 2859) answers /requests with an error and answers /live from the app. That's a different shape. Bending the helper to fit it would add options and save only a few lines. _open_on_version_poll counts page loads, so it stays as it is too.
>    Action: Neither changes; this is recorded in the card's Decisions.
> 3. **The helper goes in test_app.py, not the shared conftest**: Only these three tests need it. Putting it in the conftest's open_page would mean adding a parameter to a helper that every test file uses, all for three callers. Playwright also can't override open_page's catch-all route once the page has opened. So the simplest home is next to the tests.
>    Action: Decision D3 in the card doc.
> 4. **Worth one small ticket, no more**: This is a tidy-up that only touches tests, and no assertion changes. It suits a developer: the local model, so it costs no Claude. Claude reviews it only at the end. Test behaviour stays the same, so it can safely go anywhere in the board's order.
>    Action: Queued at the card's place on the board once you approve.
>
> Proposals:
> - F340: one route helper for the pause and resume tests (plan)
