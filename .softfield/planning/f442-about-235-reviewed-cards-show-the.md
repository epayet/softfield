# F442: Reviews are stored without the runner's marker lines

The planning thread behind F442's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:33

> About 235 reviewed cards show the lines "<!-- runner report -->" and "<!-- /runner report -->" as text at the end of Lessons or What clogged the line: end a sheet's last section at that marker in `signoff_sections` (`runner/milestone.py`), and clean the sheets already stored.

## The lead, 2026-12-26 12:16

> I've drafted the plan: two small tickets. The stray lines have been hidden on the pages since this morning, but that fix also hides four of the ideas on F301, A reviewed card's page opens on What changed.
>
> 1. **The lines are already gone from the pages, since 11:58 today**: You planted this at 11:25. At 11:58 the review of F261, A short review on the card's thread, made the pages cut every review section at the marker when they show it. The database still holds the lines: 247 of 366 stored reviews have them, nearly all at the end of What clogged the line or Lessons.
>    Action: Fix it where reviews are read and stored, as your note asks, then remove the cut the pages make.
> 2. **This morning's fix hides four of F301's ideas**: F301, A reviewed card's page opens on What changed, is the review that suggested this card, and its first idea quotes the marker in a sentence. The pages take that quote for the real marker, so they stop there: the thread shows one idea of five, and the first one is cut mid-sentence. No other stored review has this problem. The hidden ones include a feature idea you haven't acted on: planting a "Not yet" line from the top of What changed with one press.
>    Action: The first ticket counts a marker only when it is alone on its line, so all five ideas show again.
> 3. **The report command had the same mistake**: The command that fills a review's numbers also takes the first marker it finds, quoted or not. Run on F301, A reviewed card's page opens on What changed, it would overwrite part of the review's text.
>    Action: Fixed in the first ticket, with the same rule.
> 4. **The stored reviews need no separate clean-up**: Each time a project's session starts, the runner reads all its review files again and stores them, finished cards and archived projects included. Once the reading is right, the old lines go by themselves. Only one stays, in duck-ascii-test, a project you've forgotten and no page shows.
>    Action: No clean-up command and no database change.
> 5. **Two steps, so the lines are unlikely to come back in between**: The pages keep a corrected cut until the stored reviews are clean, then the second ticket removes it. If that ticket lands before another project's next session starts, that project's old reviews could show the two lines until it does. Nothing is lost.
>    Action: The second ticket waits for the first.
>
> Proposals:
> - Reviews are stored without the runner's marker lines (plan)
