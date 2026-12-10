# Softfield: the rules that hold here only

The code rules are in `AGENTS.md`, for anyone working here. Softfield is the factory itself: its `runner/` and `.softfield/` are protected, and merging into main releases the code to `live`.

## What the owner wants of the dashboard and of Softfield's own work
- **Expected against actual, first:** on any milestone view or report, what changed and how to test it come right after the expected outcome and Done when; numbers, tickets and savings come after.
- **Savings are shown in dollars** (API-equivalent), not in token counts.
- **The dashboard (owner, 2026-10-02):** show "Needs you" only when something does, and clear an item as soon as the owner has acted on it. Plain words only: the agents' own names, no invented names, no abbreviations, no unexplained marks (every colour, bar or light says what it means, or goes). The owner likes game-like, factory-style views of the work (D10 in `cards/f1.md`) and checks pages on a phone too.
- **What's running comes first** (owner, 2026-10-03): on any live page, what is being worked on now sits at the top, above the fold on a phone, and anything drawn (a crate, a machine) can be tapped for what it is.
- **The aim** (owner, 2026-10-02): a management system, not a dashboard: lots of work planned ahead, run with little supervision, watched live from a phone on the home Wi-Fi. The board's order decides what runs next (ADR 45).
  1. the runner works on its own and takes any ready ticket;
  2. a backlog of features;
  3. reviewing features from the dashboard;
  4. nice visuals;
  5. more cloud workers;
  6. adding features from the dashboard;
  7. faster, parallel workers.

  The aim is "a management system, not a dashboard": lots of work planned ahead, run with little supervision, watched live from a phone on the home Wi-Fi.
- **Steer from the planning room** (owner, 2026-10-06): the owner plans and redirects work from `/planning` rather than stopping the runner for a terminal chat. Each terminal session with notes should leave the room able to take that kind of session next time.
- **Product work is on hold** (owner, 2026-10-04): don't propose product milestones until the owner asks; the factory comes first for now.
- **Show what the owner asked for at once** (owner, 2026-10-07): a plant, a message, a pause or any request shows the moment it is made, marked as on its way (a dashed orange edge), wherever its result will appear (the desk, the queue, the thread), and stops being editable. Requests reach the runner only at its next pick, which can be most of an hour away.
- **No terminal commands on the dashboard's pages** (owner, 2026-10-13): the owner signs off and steers from the dashboard, so a page says what to press, not `softfield …`.
- **Reordering is drag, then one send** (owner, 2026-10-13): the owner doesn't like the ↑ ↓ arrows and plans to remove them. They move things freely, press send once, and the runner picks the new order up later (F15).
- **Factory theme** (owner, 2026-10-09, [F88](cards/f88-add-to-lead-memory-that-new.md)): every new factory page, element and mock-up is themed from its first draft, never bland. The theme is the dashboard's own look, from the tokens and fonts at the top of `factory_dashboard/static/dashboard.css`: a dark industrial floor with bays and plates (a pale one in the light theme), hazard yellow and stripes, angular display type (Chakra Petch), mono technical labels, thin rules and a faint grid, corner ticks and plate-like panel headers, machines, belts and crates. A new colour or shape joins the tokens first.
  - **Inspired, never copied:** the mood comes from Arknights: Endfield's factory, named here only. Nothing is taken from it (names, logos, characters, icons, screenshots, sounds, game fonts, traced layouts), and the word never appears on a page or in an asset; drawings are our own SVG or CSS, fonts open-licence.
  - **Ornament never looks like a status:** ticks, stripes, grid and plate headers use the ink, the rules and the hazard stripe only, never an agent's colour or fail, warn or good, and never blink or count.
  - **Lean bolder in proposals:** a mock-up's Proposed shows the themed version first (a calmer variant beside it where it's taste); the owner tones down rather than up.
  - **The factory only:** a project's own app keeps its own look.
