# Softfield: the rules that hold here only

The code rules are in `AGENTS.md`, for anyone working here. Softfield is the factory itself: its `runner/` and `.softfield/` are protected, and merging into main releases the code to `live`.

## What the owner wants of the dashboard and of Softfield's own work
- **Expected against actual, first:** on a reviewed milestone, what changed comes first, with any Done when line not yet met at its head, then how to test it; the expected outcome and the rest of Done when fold behind them. Before the review, the expected outcome and Done when come first. Numbers, tickets and savings always come after. (owner, 2026-11-25, F301)
- **Savings are shown in dollars** (API-equivalent), not in token counts.
- **The dashboard (owner, 2026-10-02):** show "Needs you" only when something does, and clear an item as soon as the owner has acted on it. Plain words only: the agents' own names, no invented names, no abbreviations, no unexplained marks (every colour, bar or light says what it means, or goes). The owner likes game-like, factory-style views of the work (D10 in `cards/f1.md`) and checks pages on a phone too.
- **What's running comes first** (owner, 2026-10-03): on any live page, what is being worked on now sits at the top, above the fold on a phone, and anything drawn (a crate, a machine) can be tapped for what it is.
- **The aim** (owner, 2026-10-02): a management system, not a dashboard: lots of work planned ahead, run with little supervision, watched live from a phone on the home Wi-Fi. The board's order decides what runs next (ADR 45).

- **Steer from the planning room** (owner, 2026-10-06): the owner plans and redirects work from `/planning` rather than stopping the runner for a terminal chat. Each terminal session with notes should leave the room able to take that kind of session next time.
- **Show what the owner asked for at once** (owner, 2026-10-07): a plant, a message, a pause or any request shows the moment it is made, marked as on its way (a dashed orange edge), wherever its result will appear (the desk, the queue, the thread), and stops being editable. Pause, Skip and Run this now reach the runner within seconds; every other request waits for its next pick, which can be most of an hour away.
- **No terminal commands on the dashboard's pages** (owner, 2026-10-13): the owner signs off and steers from the dashboard, so a page says what to press, not `softfield …`.
- **Reordering is drag, then one send** (owner, 2026-10-13): the owner doesn't like the ↑ ↓ arrows and plans to remove them. They move things freely, press send once, and the runner picks the new order up later (F15).
- **Factory theme** (owner, 2026-10-09, [F88](cards/f88-add-to-lead-memory-that-new.md)): every new factory page, element and mock-up is themed from its first draft, never bland. The theme is the dashboard's own look, from the tokens and fonts at the top of `factory_dashboard/static/dashboard.css`: a dark industrial floor with bays and plates (a pale one in the light theme), hazard yellow and stripes, angular display type (Chakra Petch), mono technical labels, thin rules and a faint grid, corner ticks and plate-like panel headers, machines, belts and crates. A new colour or shape joins the tokens first.
  - **Inspired, never copied:** the mood comes from Arknights: Endfield's factory, named here only. Nothing is taken from it (names, logos, characters, icons, screenshots, sounds, game fonts, traced layouts), and the word never appears on a page or in an asset; drawings are our own SVG or CSS, fonts open-licence.
  - **Ornament never looks like a status:** ticks, stripes, grid and plate headers use the ink, the rules and the hazard stripe only, never an agent's colour or fail, warn or good, and never blink or count.
  - **Lean bolder in proposals:** a mock-up's Proposed shows the themed version first (a calmer variant beside it where it's taste); the owner tones down rather than up.
  - **The factory only:** a project's own app keeps its own look.

## Remembered

- **A milestone key is unique per project only:** every lookup by key carries its project, and a card is stored by its short key in lower case (`f304`), never "F1". (owner, 2026-12-10, from the backfill)
- A test never reads a file I change from the dashboard (project.md, the board order, cards, the README); it builds its own copy in a temporary folder. Nothing automatically checks what I write in a README, because its words are mine. (owner, 2026-12-25, from F424's thread)
- A link that leaves Softfield opens in a new tab, and a link inside it stays in the same tab, so I never lose the page I was on. (owner, 2026-12-28, from F464's thread)
