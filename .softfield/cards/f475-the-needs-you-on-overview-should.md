# Milestone F475: Needs you on the Overview leaves archived projects out

> **State:** done · **Origin:** owner
> **Status: done.** Signed off by the owner on 2026-12-29. Base: git tag `f475-the-needs-you-on-overview-should-start`. Report: [`.softfield/reviews/f475-the-needs-you-on-overview-should.md`](../reviews/f475-the-needs-you-on-overview-should.md).
> Planted by the owner on 2026-12-28.

## Notes
the needs you on overview should not put stuff from archived projects

## Expected outcome
Needs you on the Overview shows nothing from an archived project. Unarchive the project and what waited there shows again.

## Done when
- An archived project has no desk plate and no other line in the Overview's Needs you, whichever project is picked.
- When only archived projects have something waiting, the Overview has no Needs you at all.
- Unarchived, the project's items are back in Needs you, with nothing lost.
- The Projects page's Needs you, the archived project's own Planning page and the notifications are as before.

## How to test
Open the Overview: squash-coach, which is archived and has one answer waiting, isn't in Needs you. Open Projects: it is still listed there, and its link opens its Planning page.

## Before and after
- `/`

## What the code says (2026-12-28)
- **It was a decision, not a bug:** F262, Archive a project, D4 kept an archived project's items in Needs you ("the owner's words are never hidden"). This card reverses that for the Overview.
- **Where:** `_live_context` in `factory_dashboard/overview_page.py` builds `desks` and `needs` from `every_project`, which keeps archived projects. `/` and `/live` both use it.
- **Today's case:** six projects are archived. Only squash-coach has an open item (the lead's reply on M1, 23 December), drawn as "1 squash-coach desk ›".
- **The Projects page** has its own Needs you (`projects_page` in `factory_dashboard/projects_page.py`), pinned by `test_needs_you_still_lists_an_archived_project_s_items`.
- **Notifications** come from `_phone_facts` (the browser) and `runner/notify.py` (the phone), not from the panel's lists.

## Decisions
- **D1 Archived is the only test:** the Overview's `desks` and `needs` leave out every project `metrics.is_archived` names, even while its last job ends and even when it is the project picked.
- **D2 The Projects page keeps listing them** in its Needs you. It is where a project is archived and unarchived, and the one place left that says something waits there.
- **D3 Notifications don't change.** A new one from an archived project mostly follows the owner writing there, so the lead's answer is still announced.
- **D4 Now doesn't change:** an archived project's running job, and what stops the line, still show there.
- Nothing is added but a filter on the existing archived value, so nothing becomes removable.

## Tickets
| # | Ticket | Who | d | Depends on | What |
|---|---|---|---|---|---|
| 01 | needs-you-leaves-archived-out | D | 1 | – | D1 to D4 |
