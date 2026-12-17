# Milestone F384: Hidden dashboard tabs stop polling, keeping one slow look for notifications

> **State:** done · **Area:** factory
> **Status: done.** Signed off by the owner on 2026-12-17. Base: git tag `f384-lead-suggestion-background-dashboard-tabs-keep-start`. Report: [`.softfield/reviews/f384-lead-suggestion-background-dashboard-tabs-keep.md`](../reviews/f384-lead-suggestion-background-dashboard-tabs-keep.md).
> Planted by the owner on 2026-12-10.

## Notes
lead suggestion:  Background dashboard tabs keep polling /live every 5 s, so five open tabs cost the dashboard 60–160% CPU while the factory idles (2026-12-10). When a tab is hidden, poll every 60 s instead, but keep notify.js's comparisons working so notifications still arrive, and poll at once when the tab comes back. -- i'm thinking maybe just stop polling if tab is inactive at all

From the code (2026-12-10): a hidden tab polls as much as a visible one. Every page has `#live-poll` (`/live` every 5 s, not gated at all) and the version poller (`/version` every 10 s); on top, `/planning` fetches the whole planning page twice every 5 s (`#live-desk`, `#live-desk-coming`), an open thread fetches itself every 5 s, the Overview `/live` every 5 s, the line `/line/live` every 5 s. These wait on `window.liveIdle()` (scrolling, typing, a selection), which never looks at whether the page is hidden. Only `board.js` and `projects.js` skip a hidden page. A `/live` answer costs the server up to 0.7 s since 316ec66e. Notifications (`notify.js`) are made from these same polls' `#live-facts`, so stopping every poll in a hidden tab stops the notifications too, and those are only useful when the tab is hidden. And `notify.js` treats a look more than 60 s after the last one as a first look (`FRESH`), which says nothing: a hidden tab polled every 60 s would never notify.

Requests a hidden page made in 60 s (2026-12-16, a browser test on the page's clock, notifications not allowed):

| Page | Before | After |
|---|---|---|
| `/` | 29: `/live` 12, `/line/live` 12, `/version` 5 | 6: `/version` |
| `/planning` | 42: `/planning` 24, `/live` 12, `/version` 6 | 6: `/version` |
| a thread | 30: `/planning/<card>` 12, `/live` 12, `/version` 6 | 6: `/version` |
| `/board` | 17: `/live` 12, `/version` 5 | 6: `/version` |

With notifications allowed, a hidden page adds one `/live` every 30 s.

## Expected outcome
A dashboard tab the owner isn't looking at costs almost nothing: it stops every live part, and keeps only one slow look at `/live` for notifications, when they are allowed. Coming back to the tab, it shows the truth at once. Notifications still arrive from a hidden tab.

## Done when
- A hidden tab on any page makes no live request except `/version` (every 10 s) and, when notifications are allowed, one `/live` every 30 s.
- With notifications not allowed, a hidden tab makes no `/live` request at all.
- A new Needs-you item that appears while the tab is hidden gives a notification within about 30 s.
- Coming back to a tab, its live parts and the top bar update at once (F265's `live-resume`), not at their next tick.
- A hidden page still loads a new version by itself unless something would be lost (f38).
- The card doc records, for `/`, `/planning`, a thread and `/board`, the requests a hidden tab made in 60 s before and after.

## How to test
Open `/planning` in a tab, switch to another tab for two minutes, and watch the dashboard's CPU (or its log): it stays near idle. Plant a card from the phone meanwhile: the notification still arrives within about half a minute. Switch back: the desk shows the new card at once.

## Decisions
- **D1 Hidden means not idle.** `window.liveIdle()` in `factory_dashboard/templates/base.html` says no while `document.hidden`. Every live part already waits on it (the Overview, the planning desk, threads, proposals, the line, the board, the queue, an app's row), so they all stop in one place. What it checked before (scroll, typing, selection) becomes `window.nothingToLose()`, which the version reload uses: a hidden page must still reload a new version, so it can't ask liveIdle. One rule, one place.
- **D2 Coming back is F265's catch-up.** f265-02 sends `live-resume` when liveIdle turns from no to yes (a 1 s check) and on `visibilitychange` to visible; with D1, a tab coming back is exactly that. `#live-poll` adds `live-resume from:document` too, so the top bar is current at once.
- **D3 The polls that don't wait on liveIdle stop when hidden too:** `#live-poll` (`every 5s [!document.hidden]`), a request's "Asked: the runner will do it" line (`_partials/request.html`, which can wait up to an hour for the runner's pick), All lines (`app_logs.html`) and an app's Logs box (after f265-08 it no longer asks liveIdle). The version poller keeps polling hidden: it is how a hidden page picks up a new version, and `/version` is a constant.
- **D4 Notifications own the hidden look.** `notify.js` keeps one timer: every 30 s, while the page is hidden and `notifyOn()`, it fetches `/live` with the page's project, reads `#live-facts` and runs the same `compare`. Same on every page, the Overview too (which has no `#live-poll`). Nothing else in a hidden tab swaps anything, so a half-typed note in a hidden tab is never touched.
- **D5 A fresh look lasts 5 minutes.** `FRESH` goes from 60 s to 5 min, so a 30 s look (or Chrome's own one-a-minute throttling of a tab hidden for 5 minutes) is still news, while a dashboard closed for longer still doesn't notify what was already there.
- **D6 No mock-up.** Nothing on screen changes: a hidden page is seen by no one, and a visible one behaves as today.
- Builds on: `liveIdle` and F265's `live-resume`. Makes removable: nothing; `board.js` and `projects.js` keep their own `document.hidden` check, now redundant but harmless.

## Tickets
1. `f384-01-hidden-tabs-stop-polling` (lead, after f265-02 and f265-08): measure, then D1–D5, test-first.
