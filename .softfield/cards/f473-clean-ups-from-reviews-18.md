# Milestone F473: Clean-ups from reviews: Memory buttons, look tests, time zone in tests

> **State:** idea · **Origin:** review · **From:** F81 · **Edited:** no
> Planted by the owner on 2026-12-28.

## Notes
- Simpler: in `factory_dashboard/static/dashboard.css`, the `.mem-file .btn` rules draw a second button set for the Memory page's files; let those buttons use the shared `.btn` rules, about 5 lines less. From F81's review.
- Simpler: in `tests/factory_dashboard/test_dashboard.py`, about a dozen tests of the plates, tags, meters and buttons search the stylesheet's text, so an overridden rule still passes; replace them with a few that measure what the browser draws, about 80 lines less. From F81's review.
- Simpler: three tests in `tests/runner/test_prompts.py` and `tests/runner/test_review_job.py` put the time zone back by hand in a `try`/`finally`, which `utc_zone` in `tests/runner/conftest.py` already does after every test; drop those lines, about 12 lines less. From F469's review.
