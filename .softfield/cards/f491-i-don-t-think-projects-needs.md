# Milestone F491: The Projects page drops its own Needs you

> **State:** ready · **Origin:** owner
> Planted by the owner on 2027-01-02.

## Notes
I don't think projects needs a need you section overview has one and the project one is also showing archived projects needs you anyway

## Expected outcome
The Projects page has no Needs you: the projects come right after Now. What waits for you is on the Overview; each project's plate still says how many items it has for you.

## Done when
- The Projects page never shows a Needs you panel, whatever waits in a listed or an archived project.
- A crashed app still shows on its own plate, with its reason, its logs and the button that asks the lead to fix it.
- The question Forget asks no longer says the project leaves Needs you.

## How to test
Open Projects: after Now come the projects, with no yellow panel between them, and squash-coach's waiting item is listed nowhere on the page. softfield's plate still says how many items are for you. Open the Archived bay and press Forget on squash-coach: the first line reads "It leaves every page: the Archived bay, its Planning and Board." Press "Keep it".

## Before and after
- `/projects`
- `/projects`, tap "Archived", then "Forget"

## What the code says (2027-01-02)
- **The panel** is `#projects-needs-you` in `factory_dashboard/templates/projects.html`, fed by `projects_page` in `factory_dashboard/projects_page.py` (`for_you`, `needs_you`, `needs_you_count`) from every project, archived ones too.
- **It holds two kinds of line:** a project's count of desk items, which the Overview's Needs you has as a plate for every project that isn't archived; and a crashed app or a failed update, which the Overview doesn't have.
- **A crash is said twice on this page:** the project's own plate has the same reason, Logs and "Plant and ask the lead to fix it" (`factory_dashboard/templates/_partials/app_row.html`).
- **Today it lists** 11 items: travel-companion 1, epayet.github.io 1, video-game-guide 1, softfield 7 and squash-coach 1, the only archived one.
- **Used by the panel alone:** `AppRow.needs_you` and `AppRow.word_lower` in `factory_dashboard/stacks_routes.py`, and `.needs li.app-broken` in `factory_dashboard/static/dashboard.css`. `ProjectCard.for_you` stays: the plates, the setup stations and the Forget question read it.
- **No waiting ticket touches the panel.** F178's backups panel, F349's data row, F404's order bars and F422's app row change other parts of the same files.

## Decisions
- **D1 The whole panel goes,** not only its archived lines: nothing on it is missing from the Overview or from the plates.
- **D2 A crashed app is said on its plate only.** This replaces the "Needs you" line of ADR 46, Run a project's app, item 9. It isn't moved to the Overview, which redraws every 5 s and would have to ask Docker about each project's app every time.
- **D3 An archived project's waiting items are counted only in the question Forget asks.** They stay on its Planning page, linked from the Archived bay, and are back on the Overview once it is unarchived. This replaces D2 of F475, Needs you on the Overview leaves archived projects out, which kept the Projects page as the place that lists them.
- **D4 The Forget question drops "Needs you"** from what the project leaves: archived, it is in no Needs you any more.
- Nothing is added. What only the panel used is removed in the same ticket.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | projects-without-needs-you | L | 2 | – | D1 to D4 |

The lead's because it changes two pages' modules (the Projects page and its app rows) and tests in both of their files.
