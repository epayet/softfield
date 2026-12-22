# F336 review: Projects set up before a step existed get a card for the steps they missed

- **Status:** done, signed off by the owner on 2026-12-22.

**Status:** round 1: ready for sign-off.

### 1. What changed
- A project already in the factory that lacks a set-up step (pictures for reviews, Run on the Projects page) gets one card on its board naming what is missing, and the lead is asked to plan it at once.
- Each step is offered once per project: remove the card and it stays gone. A step the factory gains later comes on a card of its own.
- The setup check now names both steps too, without holding a project back for them.
- It has run for real: Softfield got F409, for Run. That card is a wrong one, as Softfield runs itself, and the lead says to remove it. Stampu has both steps and got nothing.

### 2. How to test it yourself
1. On the dashboard, choose softfield, open Planning, then F409: the runner's words are under "Your note", and the lead's answer says why Softfield doesn't need the step.
2. Press Remove seed on F409. It should not come back after the runner's next start.
3. Choose travel-companion and open its Planning: no such card, because Stampu has both steps.

### 3. Done when, as of now
The card has no Done when of its own; these are its decisions D1 to D3 and its tickets' lines.
- **Met:** one list holds the later steps, and both the setup check and the runner read it.
- **Met:** the setup check names a missing or broken step and never waits for it.
- **Met:** a project missing one step or both gets one card, committed, with the lead asked to plan it (tested, and seen on F409).
- **Met:** nothing is planted twice, even once the card is removed; archived and forgotten projects are skipped (tested; the removal is step 2 above).
- **Met:** when planting fails, the session goes on and a later one tries again (tested).

### 5. Decisions made along the way
- **A project still being set up is offered nothing.** Its setup already goes through these steps; the plan named only forgotten and archived projects. *The lead, on f336-02.*
- **A step that is there but broken counts as missing, and the card quotes what is wrong.** The other option was to offer only steps that are absent. *The lead, on f336-01 and f336-02.*
- **The setup guide and the list must name the same steps, or a test fails.** Otherwise a step added to the guide alone would never reach older projects. *The review.*
- **No exception for Softfield in the check.** Its one wrong card is already planted and can't come back, so the exception would change nothing now. *The review, agreeing with the lead on F409.*

### 6. What next
- **Factory:**
  - A card the runner planted reads as if you had written it.
    > When the runner planted a card itself, head its words "The runner's note" instead of "Your note" on the card's planning page and its milestone page (`factory_dashboard/templates/thread.html` and `milestone.html`).
  - One idea that builds on this.
    > On the Projects page, show for each project which set-up steps it has and which it lacks (pictures for reviews, Run), so I can see at a glance what a project can't do yet.

### 8. How the work went
- The plan was checked against Stampu, the project that raised it, but not against Softfield, the only other active one. The first real card was therefore a wrong one, and the lead's answer to it cost $1.00.
  > Remember (engineering): Before building a check that acts on every project or record, list what it would say of each one that exists today, because the wrong cases show up there first.

<!-- runner report -->
<!-- /runner report -->
