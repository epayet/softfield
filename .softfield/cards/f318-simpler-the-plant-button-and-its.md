# Milestone F318: One Jinja macro for the Projects page's plant-and-ask button and its words

> **State:** done · **Area:** factory · **Origin:** review · **From:** F297 · **Edited:** no
> **Status: done.** Signed off by the owner on 2026-12-05. Base: git tag `f318-simpler-the-plant-button-and-its-start`. Report: [`.softfield/reviews/f318-simpler-the-plant-button-and-its.md`](../reviews/f318-simpler-the-plant-button-and-its.md).
> Planted by the owner on 2026-11-28.

## Notes
Simpler: the plant button and its on-its-way line are written out three times (twice in factory_dashboard/templates/projects.html and once in _partials/app_row.html); one small Jinja macro taking the project, the value and the label would save about 8 lines and keep the wording from drifting apart. From F297's review.

## Outcome
The Projects page's "Plant and ask the lead" button and its on-its-way words are written once, so a change of wording lands everywhere at the same time. Nothing on the page changes.

## Done when
- One macro file draws the button, its sent box and the on-its-way words; `projects.html` and `app_row.html` use it.
- The on-its-way sentence is in one template only.
- The two identical "No stack yet" rows in `projects.html` are one.
- The Projects page looks and works as before.

## How to test
1. Open Projects with a project whose app is broken: Needs you and its plate both show "Plant and ask the lead to fix it"; press one and "On its way…" shows in its place.
2. A project without a stack shows "Plant and ask the lead for a stack"; pressed, the same words show, and stay after a reload.

## Decisions
- **D1: one macro file** `factory_dashboard/templates/_partials/plant_ask.html`, after `_partials/allowance_bar.html`: `plant_ask(project, value, label)` renders the button and its `.app-sent` box as today; `plant_way()` renders the static `.way-words` span of a request already sent. It builds on the `/requests` plant that exists and adds nothing to remove: it replaces four copies of the button and two of the words (six copies of the sentence in all, not three).
- **D2: the duplicate "No stack yet" row goes too:** the `stack_asked` branch with no key and the `stack_plant` branch draw the same markup; one condition draws it once.
- **D3: after F284, I find the Docker run buttons:** f284-02 and f284-03 rewrite `app_row.html`; this ticket waits for them so it doesn't fight their merge.

## Tickets
- f318-01-one-plant-button (developer, after f284-03-logs-in-the-plate)
