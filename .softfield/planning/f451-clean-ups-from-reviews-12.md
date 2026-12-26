# F451: Clean-ups from reviews: lead tickets' numbers, Claude's week, the wait plate

The planning thread behind F451's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:58

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-26 12:39

> The three clean-ups are planned as one developer ticket each. The third is done differently from the note, because the plate it wanted removed can show.
>
> 1. **The second "lead tickets wait" plate can show, so it is merged, not dropped**: The note says the second copy of the plate can never show. That holds with the default of 30% of Claude's week kept back. With 0% kept back, which the settings allow, a week that is 100% used counts as on its pace for a few hours before its last 10%. Dropping the copy would then leave a full week with no plate at all.
>    Action: One plate, shown whenever the week is at its limit. It saves the same two lines, and a new test covers that case.
> 2. **Lead tickets' numbers read the jobs once**: Today each lead ticket's jobs are read three or four times, and the ticket's review is asked for once more. One reading of the project's lead jobs replaces these, and one query finds the reviewed milestones. The Agents page, the weekly report and a milestone's report keep the same numbers.
>    Action: A developer ticket, with two new tests for the rules that are easiest to lose: which job sets a ticket's date, and Opus's average staying the whole project's.
> 3. **Claude's week is worked out in one function**: The pace and the room to spare will both take Claude's week from one function, which asks the runner's own. A project without settings still needs a pace, so that case stays in the shared function and the saving may be under the 8 lines the note expects. Each of the two still calls the function, so a page reads the data twice, as now; the code is written once.
>    Action: A developer ticket. No page changes.
>
> Proposals:
> - Three clean-ups: lead tickets' numbers, Claude's week, the wait plate (plan)
