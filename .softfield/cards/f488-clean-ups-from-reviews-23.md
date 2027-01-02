# Milestone F488: Clean-ups from reviews

> **State:** idea · **Origin:** review · **From:** F440 · **Edited:** no
> Planted by the owner on 2027-01-02.

## Notes
- Simpler: `factory_dashboard/jobs.py` and `factory_dashboard/runs.py` each work out a job's or a run's minutes from its start and end twice, with the same four lines; make it one function in `factory_dashboard/queries.py`, about 12 lines less. From F440's review.
- Simpler: `factory_dashboard/templates/thread.html` draws "Needs your answer" in two ways, a plate on a re-review and an open fold on a first review; use the plate for both, about 5 lines less. From F449's review.
- Simpler: `_cards` in `factory_dashboard/board.py` asks the database five times for my waiting requests, once per kind; read them all once and sort them by kind, about 20 lines less. From F231's review.
- Simpler: in `tests/factory_dashboard/test_projects.py`, five tests of the Logs box each spell out the same steps to open the page and press Logs; make it one small helper, about 15 lines less. From F422's review.
