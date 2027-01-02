---
id: f474-03-change-settings-on-the-page
milestone: f474-could-i-see-and-change-the
difficulty: 4
depends_on: [f474-02-settings-page]
files:
  - factory_dashboard/settings_page.py
  - factory_dashboard/templates/settings.html
  - factory_dashboard/static/dashboard.css
tests:
  - tests/factory_dashboard/test_settings_page.py
---

### Goal
On the Settings page, this computer's settings have lists and boxes, and one Send posts all the changes as one `save_settings` request.

### Context
The picture to build is Proposed in `.softfield/cards/f474-mockup/settings.html`, with its two states at the foot; its "On this computer / From a phone" switch is the mock-up's only. Read D1, D2, D3, D7 and D9 in `.softfield/cards/f474-could-i-see-and-change-the.md`.
- A row of `settings.rows()` in `runner/settings.py` with choices gets a list, one with a box gets a text box. A row kept to this computer gets neither on another device: the function `factory_dashboard/requests.py` uses for its 403 says which device this is.
- `factory_dashboard/templates/memory.html` is the example: `memorySend` puts the value into the request, `memorySent` shows it on its way, and `editing` in `factory_dashboard/memory.py` reads the latest request and picks the factory's project to post to.
- The request's value is `{"changes": [{"path": [...], "was": ..., "to": ...}]}`. For a role, `was` and `to` are the whole list of agents, in order, so the two rows of `lead-ticket` or `checkpoint` make one change, and a new first agent for `developer` or `last-attempt` keeps those after it (D1). "auto" is `null`.
- **Any text that holds the notification address, the new one on its way too, stays in an element with `data-private`,** as the page already has it: `softfield look page` then hides it from agents.

### Done when
- each setting has a list or a box at least 44 px high showing its value now, and no row has two lists; a row that may be nobody offers "nobody"
- changing a list changes the lines that depend on it, without a reload: choosing Claude for "Writes the code of a ticket" changes that row's line and the next one's, and 80% of the week gives "About 11% a day"
- the second row of a job never offers the agent its first row has; when the first takes the second's agent, the second becomes nobody
- the notification address's box holds the whole address, on a line of its own; it is sent only when it was changed or "off" was chosen, and off is sent as an empty address
- on another device, a row kept to this computer shows its value and "Changes only on this computer", with no box
- a changed row is marked, and a bar says how many changes there are, with Send and Undo; putting the old value back unmarks it, and with no change there is no bar
- Send posts one `save_settings` with only the changed settings
- once sent, without a reload, those rows show the new value with the dashed on-its-way edge and "At the runner's next pick", and every list and box is off; a reload while the request is open shows the same
- when the latest request was refused, its reason shows at the top and the lists and boxes show the file's values
- it looks as in the mock-up at 390 px and on a wide screen, dark and light
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)
