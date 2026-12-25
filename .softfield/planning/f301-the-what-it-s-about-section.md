# F301: A reviewed card's page opens on What changed

The planning thread behind F301's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-25 20:56

> the 'what it's about' section of revviews is not super helpful, i just skip straight to what changed

## The lead, 2026-11-25 21:26

> I've drafted a plan and a mock-up for F301 on its branch; both tickets pass the ticket check. Nothing is queued until you approve.
>
> 1. **You're right: the section repeats the review**: I read F286's page (Reviews look for complexity). "What it will do" says again what What changed says. Four of the six "Done when, as of now" lines are "Your check" lines, which How to test also covers. The section runs to about 230 words, so on a phone What changed starts below the first screen.
>    Action: Plan: once a card has its review, What changed comes straight under the card's head. The old section becomes the first closed fold under Behind it, called "What it was meant to do".
> 2. **One part is worth keeping in view: a Done when line that is "Not yet"**: This is where I push back a little. The section says one thing nothing else on the page says: a Done when line that isn't met yet. No review on main has one so far, but when one comes it is the most important line on the page. If we fold the whole section away, that line gets hidden with it.
>    Action: Any "Not yet" line sits at the top of What changed, with the same yellow edge as "Needs your answer", and only when there is one. The fold's summary line gives the count, e.g. "Done when: 4 met · 2 your check".
> 3. **It builds on F261, A short review on the card's thread**: F261 already counts the Done when lines to show a short count on the card's thread. This card uses the same counting for the fold's summary line, so there aren't two copies to maintain. It also removes the special case in the page that showed your note in two different places.
>    Action: f301-01 waits for f261-02, the F261 ticket that builds the count. Nothing else waits on f301-01.
> 4. **Before the review, the page doesn't change**: Until a card is reviewed, "What it's about" is the only place on its page that says what the card will do, so it stays at the top as it is now.
>    Action: Nothing.
> 5. **This changes one of your saved preferences**: Your rule "Expected against actual, first" says the expected outcome and Done when come first on any milestone page. What you're asking now reverses that once a card is reviewed. If the rule stays as it is, future plans would follow it and put the old order back.
>    Action: f301-02, a one-line lead ticket, rewords the rule: after the review, What changed comes first with any "Not yet" line at its head; before the review, the old order stays.
>
> Proposals:
> - F301: a reviewed card's page opens on What changed (plan)
> - F286's card page, Today and Proposed (mockup)

## The lead, 2026-11-26 00:19

> Approved by the owner on 2026-11-26: approved plan/f301: queued f301-01-review-opens-on-what-changed, f301-02-owner-rule-what-changed-first; F301 goes last on the board

## The runner, 2026-12-24 17:25

> f301-02-owner-rule-what-changed-first blocked: the lead ticket changed nothing.
> Its work is on task/f301-02-owner-rule-what-changed-first; its run's logs are in .softfield/var/runs/20261224-154016/f301-02-owner-rule-what-changed-first.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-24 17:27

> The blocked ticket pointed at a file the rule had already left. I've rewritten it on this branch to point at the right one. The ticket check gives one complaint, that a copy is still in blocked, and approving removes that copy.
>
> 1. **What went wrong: the rule had moved to another file**: The ticket was written on 25 November to change your rule "Expected against actual, first" in the shipped owner file. On 9 December, F180 (How does one mould their taste) moved that rule to Softfield's own project file. The job looked for the rule, didn't find it in the file it was given, and stopped without changing anything. That was the right call: adding the rule there would have left two versions that disagree. It cost $0.16, and its branch holds no work to save.
>    Action: Bring the ticket back, pointed at the project file.
> 2. **The new wording of your rule**: "Expected against actual, first: on a reviewed milestone, what changed comes first, with any Done when line not yet met at its head, then how to test it; the expected outcome and the rest of Done when fold behind them. Before the review, the expected outcome and Done when come first. Numbers, tickets and savings always come after." This is what you agreed to on this thread. I only added where How to test goes, which keeps its place right after What changed. The page itself already works this way since f301-01 (the review opens on what changed) merged, so today the rule contradicts the page.
>    Action: The ticket carries this text word for word, so the job has nothing to interpret.
> 3. **The ticket no longer adds a test**: The old ticket asked for a test that reads the rule. Since F388 (Lead suggestion: keeping backfill lines on), no test may read a file you change from the dashboard, and the project file is one of them. Otherwise, rewording the rule yourself could break main.
>    Action: The test is dropped. The usual checks still run on the change.
> 4. **Two other waiting tickets have the same wrong file: fix them from here?**: f215-02 (take the grid out of the theme rule, on F215, I'm not a fan of the grid background) looks for the theme rule in the old file, so it can't make that change. f37-01 (a few words beside each number, on F37, the lead's use of bare numbers in planning) would do its job, but in the shipped owner file. You have your own owner file, which replaces that one, so no job here would ever read the new rule. This reply can't change another card's tickets.
>    Action: I recommend one small lead ticket on this card that corrects both before they run: F215's points at the project file, and F37's keeps only its change to the planner's instructions, with its rule offered to you as a memory line. Say yes and I'll draft it. The alternative is to leave them and sort each out on its own card when it runs.
>
> Proposals:
> - Bring back f301-02, pointed at the file that holds the rule (replan)
