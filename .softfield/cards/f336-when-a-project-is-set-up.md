# Milestone F336: Projects set up before a step existed get a card for the steps they missed

> **State:** done · **Area:** factory · **Origin:** review · **From:** M19 · **Edited:** yes
> **Status: done.** Signed off by the owner on 2026-12-22. Base: git tag `f336-when-a-project-is-set-up-start`. Report: [`.softfield/reviews/f336-when-a-project-is-set-up.md`](../reviews/f336-when-a-project-is-set-up.md).
> Planted by the owner on 2026-12-01.

## Notes
When a project is set up before a set-up step existed (like `[shots]` here, ADR 40), have the runner list the missing steps on the desk instead of waiting for a review to notice. From M19's review. Or maybe part of doctor, or is that too early?

## Plan (2026-12-02, planning room)
- **Why, from the data:** Stampu (travel-companion) was set up before ADR 40, so it had no `[shots]`; nothing said so until M19's review, and M19, "Pictures for reviews: set up screenshots of Stampu's pages", was a whole milestone to fill it in. `softfield doctor` (`runner/setup.py`) checks neither `[shots]` nor `[run]` today, and it only runs while a project is set up, never again once it is in the factory.
- **The answer to "doctor or the runner":** both, from one list. Doctor is where the checks live (not too early: a new project meets the step there); the runner runs the same checks on the projects already in the factory, because nobody reruns doctor on them.
- **What the owner sees:** not a bare list on the desk, which would leave them a step only a Claude session in that repo can do, but a card on that project's board ("Set up what the factory added since: pictures for reviews"), with the step's own words, which the lead plans at once: its plan waits on the desk for Approve, and the runner builds it. A project with no pages says so on the card's thread and the owner removes the card; it is never planted again.

## Decisions
- **D1: one list, `LATER_STEPS` in `runner/setup.py`.** Each step: a short name (`shots`, `run`), the ADR it came with (40, 48 item 7), what it checks in the folder (`[shots]` loads with `config.project_shots`; `[run]` is in `.softfield/project.toml`), a plain line for the owner ("pictures of its pages for reviews") and the `runner/instructions/bootstrap.md` step that says how ("Both" steps 4 and 5). Adding a later set-up step is one entry there.
- **D2: doctor says them, never waits for them.** `doctor` appends one `Finding(needed=False)` per step ("pictures for reviews ([shots], ADR 40): not set up, bootstrap step 4"), as the phone's finding does: a project without pages still joins.
- **D3: the runner offers each step once per project.** At a session's start, beside `sync_cards` (`runner/session.py`), for the session's project: every step from D1 that fails and isn't recorded in `once_steps` as `setup <project> <step>` goes into one card, planted as a plant request's card is (`requests._plant`'s writing and commit, the note "Planted by the runner: set-up steps this project missed"), then each step is recorded with `metrics.once`. The lead is asked to plan it as `setup.plan_first_card` asks for a first card. Forgotten and archived projects are skipped; a removed or done card is never planted again, because `once_steps` remembers the offer, not the card.
- **Builds on:** doctor's `Finding`, `once_steps` (F55 D3), the plant's card writing and the first card's planning ask. No new table, setting, page or job kind.
- **Makes removable:** nothing yet. Lead.md's "Without `[shots]` … say the project can't take pictures yet" stays for cards drafted before a project's step card is built.

## Tickets
| Ticket | Who | Waits for |
|---|---|---|
| f336-01-doctor-names-later-steps | lead (`runner/**` is protected) | |
| f336-02-the-runner-plants-missed-steps | lead | 01 |
