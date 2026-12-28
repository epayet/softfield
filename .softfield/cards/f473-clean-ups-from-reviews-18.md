# Milestone F473: Clean-ups from reviews: Memory buttons, look tests, time zone in tests

> **State:** ready · **Origin:** review · **From:** F81 · **Edited:** no
> Planted by the owner on 2026-12-28.

## Notes
- Simpler: in `factory_dashboard/static/dashboard.css`, the `.mem-file .btn` rules draw a second button set for the Memory page's files; let those buttons use the shared `.btn` rules, about 5 lines less. From F81's review.
- Simpler: in `tests/factory_dashboard/test_dashboard.py`, about a dozen tests of the plates, tags, meters and buttons search the stylesheet's text, so an overridden rule still passes; replace them with a few that measure what the browser draws, about 80 lines less. From F81's review.
- Simpler: three tests in `tests/runner/test_prompts.py` and `tests/runner/test_review_job.py` put the time zone back by hand in a `try`/`finally`, which `utc_zone` in `tests/runner/conftest.py` already does after every test; drop those lines, about 12 lines less. From F469's review.

## Expected outcome
The Memory page's Edit, Save and Cancel look like the buttons of every other page. The tests of the dashboard's look check what the browser draws, so a style that is overridden no longer passes. Three tests of the runner lose lines a shared fixture already covers.

## Done when
- no `.mem-file .btn` rule is left, and Edit, Save and Cancel take the shared button set, measured on the page (f473-01)
- the plates, tags, meters and buttons are tested by what is drawn, and the 17 tests that searched the stylesheet's text for them are gone (f473-02)
- no test in `tests/runner/test_prompts.py` or `tests/runner/test_review_job.py` puts the time zone back by hand (f473-03)
- all gates pass

## What I found (2026-12-28)
- **The Memory buttons are not only a copy:** they differ from the shared set in four ways, so the clean-up changes their look. Edit is outlined in yellow (shared: grey, `--rule`); Save has no cut corner; Cancel's words are dimmer; a switched-off button is the same button faded to 45% (shared: muted words, dashed edge).
- **`quiet` has no shared rule.** Cancel takes `plain`. Five lines go from the stylesheet. The `btn quiet` buttons on the suggestions above the files (`_partials/memory_line.html`) sit outside `.mem-file` and never used these rules.
- **The yellow Edit was not asked for:** F401's decisions ask for 44 px buttons only. F81's D5 (one button set) and F364's D3 (one switched-off look) ask for the shared look.
- **The look tests:** 17 in `tests/factory_dashboard/test_dashboard.py` search the stylesheet for a plate, tag, meter or button rule; three more open a page and check only a header's colour, against typed `rgb` values.
- **Left as they are in that file:** the contrast and raw-colour tests, the status dot, the pause sign, the light theme's scoping, the grid (F215, which f215-02 counts on), the corners (f69-12 fixes that test) and `meter-ticks`. They check a rule about the whole stylesheet, or a part the note doesn't name.
- **The time zone:** `utc_zone` is autouse, shares the test's own `monkeypatch`, undoes it and calls `time.tzset()`. Exactly three tests repeat that. The `paris` fixture in the same conftest does so too; it is a fixture, not one of the three, and stays.

## Decisions
- **D1.** The five `.mem-file .btn` rules go; Cancel becomes `btn plain`. It changes a look, so it isn't a refactor ticket: a new test measures the buttons and fails on main.
- **D2.** One measured test per part (panel in both themes, "Needs you", `#about` and `#aside`, tag, meter), and the "Send new order" test grows by the cut corner and the height. Colours are compared with the tokens. The tests of the tokens' existence go: a tick or stripe drawn in the token's colour covers them.
- **D3.** Only the `try`/`finally` goes; the assertions stay word for word.
- **Builds on** the shared `.btn` rules, `token_colour` and `utc_zone`; nothing new is added. What becomes removable goes in the same tickets.

## Tickets
- f473-01-memory-buttons-from-the-shared-set (developer, difficulty 2): D1
- f473-02-look-tests-measure-the-page (developer, difficulty 4, tests only): D2
- f473-03-the-zone-is-put-back-once (developer, difficulty 1, tests only): D3
