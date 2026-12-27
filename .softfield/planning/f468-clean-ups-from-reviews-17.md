# F468: Clean-ups from reviews: page words, one test client, dates written once

The planning thread behind F468's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-27 22:21

> This card holds three clean-ups from reviews: plan and build them together.

## The lead, 2026-12-27 22:34

> The three clean-ups are planned as four tickets, with nothing changed on any page. The draft tickets pass the ticket check.
>
> 1. **One function reads a page's words**: The four functions your note names are the same line. I keep the one with the most callers, under the name _text, in the dashboard tests' shared file, and the other three go. Eight test files that borrowed it from another test file now take it from the shared one.
>    Action: A developer ticket that changes only tests. It waits for the first ticket of F463, Clean-ups from reviews: page words, messages to the lead, a card's commit, which changes the same lines in two of the files.
> 2. **One test client, in two tickets**: The review counted 68 places that build the client by hand; I count 86, because some use another project or another time. The shared function takes both as options, so all 86 can call it. That touches 20 files, too many for one developer ticket, so each ticket does about half.
>    Action: Two developer tickets that change only tests, the second after the first. Six places stay as they are, because they set no clock.
> 3. **A date like "Mon 5 Oct 17:00" is written once**: The three copies are still there, but the dashboard's has moved from the Overview's code to the allowance meters'. The list of what runs next used the runner's copy too, so it changes with it. The words on the pages and in the logs stay the same.
>    Action: One ticket for the lead, because the runner's code is protected. It also makes the bench's test check the whole date, where today it checks only the hour.
>
> Proposals:
> - F468 plan: 4 tickets (plan)
