# F180: The factory's memory: what it learns, where it keeps it, how you shape it

The planning thread behind F180's plan, oldest first, as it was when the owner approved it.

## The lead, 2026-11-26 01:03

> Merged F307 here: On a regular project using claufe regularly Claude updates…

## The owner, 2026-11-26 01:03

> From F307, merged here:
> On a regular project using claufe regularly Claude updates it's memory as you go and do things that are more to your style. Is something similar happening when using the factory to do projects? Do we have a factory memory or something? Global and local to projects? Should it suggest adding things to it's memory at review time the same way it suggests to plant cards? Could that memory or taste be looked at and changed? From all work I've done with the factory what benefits would something like that do give some good examples. What am I missing out by not using Claude "normally" in terms of workflow improvements. This leads into my idea to manage and influence global engineering taste but should be controlled and memory is not just about that could be product or other stuff?

## The lead, 2026-11-26 01:06

> I've answered each of your memory questions from the code. I also drafted ADR 55, so you can see what a controlled factory memory would look like (only on the plan branch, nothing queued). I left out a mock-up and tickets for now: they come once you've answered the three questions.
>
> 1. **Yes, the factory has a memory, but only you or the lead write to it, by hand**: Every job gets a set of files in its instructions, and those files are its memory. For the whole factory: owner.md holds your taste and lessons, dated, and every Claude job reads it. The developers' notes (15 lines at most) go to the local model. The ticket-writing lessons and the ADRs cover the factory's decisions. For each project: .softfield/project.md (the product, its people, its own rules) and the project's own developer notes. So there is a global layer and a per-project layer, and the per-project one wins. Unlike a normal Claude session, nothing gets written down while you talk.
>    Action: Nothing to build for this: ADR 55 item 1 keeps these files as the only memory.
> 2. **What you miss out on compared with a normal Claude session**: Three things. (1) Speed of capture. F88, Add to lead memory that new features use the theme, was literally a request to remember one rule, and it took a card, a ticket and a review: 11 days. F72 (mock-ups by default) went the same way. (2) Lessons that die. 17 reviews have a 'How the work went' section, and no job ever reads them again. F290's 'keep a replan ticket after a chain of moves' and F286's 'map every ADR item to a ticket' are only written there. (3) Your corrections on a thread are forgotten once the thread closes. What the factory does better than a normal session: its memory is in git, dated, can be reviewed, and the local model shares it.
>    Action: ADR 55 items 2–4 fix all three.
> 3. **A hidden second memory has already started**: Claude Code's own memory for this folder holds one entry from 2026-11-02: the F194 lesson about the blank mock-up (a top-level `const top` broke the script). Every Claude job here reads it. The dashboard doesn't show it, it isn't in git, the local model never sees it, and your other projects don't get it, even though the lesson holds everywhere. That goes against your rule that workflow knowledge stays tool-neutral and in the repo.
>    Action: ADR 55 item 6: turn it off for the factory's jobs and move that one entry into lead.md (Q3).
> 4. **Yes, reviews should suggest memory lines, the same way they suggest plants**: A review lesson that should change future work ends with one quoted 'Remember (everywhere / this project): …' line, and you press to keep it, as you do for a plant. A planner reply proposes a `remember` when you say always, never or 'from now on', or when you correct me the same way twice. The approved line is written into owner.md or project.md at once, dated, with no Claude job. My pushback: memory comes last. A lesson that can become a check should become one. F273's htmx mistake became a test that stops it ever coming back, which beats any note. Every line in owner.md is also paid for by every Claude job, and long instructions get ignored. So I'm proposing a size limit, plus a weekly tidy using F59, Periodic review of the factory.
>    Action: ADR 55 items 2, 3, 4 and 7.
> 5. **You can read all of it and change it, under your control**: f127-02, which is already drafted to list the files each job gets, grows into a Memory view: each file, who reads it, where it comes from, when it last changed, and its text. To change or forget a line, you say so on any card's thread and the planner proposes the edit.
>    Action: ADR 55 item 5 (Q2 asks whether you also want an editor on the page).
> 6. **Engineering taste, product and workflow: the same memory, split by where it holds**: You're right that memory is more than engineering taste. Your engineering taste ('Low ceremony', 'Who builds what'), product taste and workflow preferences that hold everywhere go in owner.md. A project's product, its people and its own look go in its project.md. I'd turn down a separate taste file: your opinions are already in owner.md, and a second file would split them.
>    Action: ADR 55 item 1; F180 is renamed to cover the whole memory question.
> 7. **Q1: who puts an approved line into the file?**: Recommended: (a) the runner adds your approved words under a 'Remembered' heading straight away, and the weekly review folds them into place. It's instant, costs nothing, and keeps your exact words. Alternative: (b) a small lead job puts each line in the right section, which is tidier but costs a Claude job and waits for Claude's limits.
>    Action: Your answer goes into ADR 55.
> 8. **Q2: an editor on the Memory view?**: Recommended: (a) read-only, with changes made through a thread, so every change is a proposal you see and its date and reason stay. Alternative: (b) an editor on the page: faster, but it edits what every job reads, with no review.
>    Action: Your answer goes into ADR 55.
> 9. **Q3: Claude Code's own memory in factory jobs?**: Recommended: (a) off for the factory's jobs, with its one entry moved into lead.md. Your own terminal sessions outside the factory keep it. Alternative: (b) leave it on and show its entries on the Memory view.
>    Action: Your answer goes into ADR 55.
> 10. **No mock-up yet**: Three places on the dashboard would change: the review page's Remember line, the planner's `remember` proposal and the Memory view. How they look depends on your answers to Q1 and Q2, so the mock-up (Today and Proposed, in the factory theme) and the tickets come in my next reply, once the ADR is settled.
>    Action: Mock-up and plan after your answers.
>
> Proposals:
> - ADR 55: The factory remembers what you approve (adr)

## The owner, 2026-11-26 09:10

> the adr is settled enough that you can start planning, i agree with most points
>
> On point 4: I also want a one off backfill from all lessons learned so far for me to review and approve, colud be as many points as relevant take the time you need to go through all
> On point 7: The weekly review could also suggest changes to it for me to review, not just the reviews
> On point 8: Read only is fine, but i need to be able to see it in a dedicated page. It should be clear which part is project specific and which part is factory wide, the project picker will change what project memory is shown.

## The lead, 2026-11-26 12:06

> I've written the plan: ten tickets, ADR 55 updated with your answers, and a mock-up of the Memory page and of the Keep/Drop line on a review. Nothing is queued until you approve, and the tickets can only run once ADR 55 is accepted.
>
> 1. **The backfill: every lesson so far, for you to keep or drop line by line**: I'm making it a ticket rather than doing it in this reply. It runs once the Memory page exists, so every line it suggests becomes a Memory line with its own Keep and Drop, and whatever you haven't got to yet stays there. It's bigger than I said last time: 134 reviews have a lessons section, not 17 (only 17 use the new numbered heading). It also reads ADR 02's learnings log, my session notes and the escalation notes. It checks each lesson against today's instruction files and the checks, and leaves out what's already there. It also reads owner.md line by line and suggests a Change or Forget for each line that's out of date. For example, 'Steering from the planning room comes first … F6 and what it needs go before other factory work': F6 is done, and ADR 54 ended steering during a pause. Some lessons it should find: keep a replan ticket after any chain of moves (F290); a plan that cites an ADR maps each item to a ticket (F286); when copying a button, copy the newest one (F50); a brief that pastes a doc first checks what the agent already loads (F21). Lessons meant for the local developer can't be kept this way (only owner.md and project.md take lines). They're listed separately, for me to place in the developers' notes.
>    Action: Ticket f180-09-the-backfill (lead, difficulty 7), after the Memory page.
> 2. **The weekly report suggests changes to the memory itself**: Agreed, and it needed one more thing: you can now Forget or Change a line, not only Remember a new one. Each week the report gets every memory file with its word count against its budget. It suggests up to eight lines: merging repeats, updating stale lines, dropping lines a check now covers, and cuts when a file is over budget. They show as the same Keep/Drop line, on the Reports page and on the Memory page. One catch: this needs F59, A weekly report page, whose report job and page are still ready tickets. This step waits for them.
>    Action: Ticket f180-08-weekly-report-suggests, after f59-02 and f59-03; ADR 55 item 2.
> 3. **A Memory page of its own, factory-wide and project kept apart**: /memory, last in More. At the top, 'Waiting for you' lists every suggestion you haven't kept or dropped, wherever it came from. Then Factory-wide (labelled 'every project'): owner.md, lead.md, the ticket-writing lessons, the known range, the developers' rules and the package's developer notes. Then This project, for the project the picker names: its project.md, its developer notes and its AGENTS.md. The picker changes only that part. Each file shows who reads it, when it last changed, its word count and its text. The page is read only: you change things with Keep/Drop or by asking on a thread. The mock-up has Today and Proposed with real files and dates.
>    Action: Ticket f180-06-memory-page (lead); mock-up memory.html.
> 4. **One kind of line, one Keep/Drop, wherever it shows**: Every suggestion is one quoted line: Remember, Forget or Change, with where it goes ('everywhere' for owner.md, or a project's name for its project.md). The same Keep/Drop line shows on a review's sheet, on my replies (a point marked remember), on the weekly report and on the Memory page. When you press Keep, the line shows as on its way at once. At the runner's next pick it writes the line, dated and with its source, under a 'Remembered' heading, and commits it. There's no Claude job, so it works even when Claude's limit is hit. A Forget or Change whose words match no line, or more than one, says so and changes nothing. A review's quoted lessons today would show as Plant ideas; memory lines will no longer.
>    Action: Tickets 01, 03, 04 and 07.
> 5. **Claude Code's own memory turned off for factory jobs**: You didn't comment, so I took your answer as (a). Every Claude job the runner starts turns off Claude Code's own memory. The ticket checks the setting's exact name in Claude Code's docs, and changes nothing if no such setting exists. The one entry it holds, the F194 blank mock-up lesson, becomes a line in lead.md's Planning room. That's the first lesson moved out of the hidden memory.
>    Action: Ticket f180-02-claude-memory-off (lead, small, nothing before it).
> 6. **The plan: ten tickets, mostly mine**: Seven are mine, because runner/ is protected and new pages went to the lead in F59. Two go to developers: the Keep/Drop line on a review, and the same line on a thread. Both copy the existing idea plate. The tenth is a small developer stretch: kept lines link back to the card they came from. After the first two runner tickets there's a replan check that fixes the later tickets against what was actually built, as ADR 16 item 7 asks. The Claude-memory ticket and the developers' plate can run beside my chain, so the line doesn't wait on one lead ticket. Lately a ticket takes a median of 24 minutes.
>    Action: Approve the plan; place F180 on the board where you want it.
> 7. **What it replaces**: It adds no table and no setting. The Memory page replaces f127-02, the drafted 'list the files each job gets' ticket from F127, The factory is optional. f180-06 removes that ticket.
>    Action: Removed by f180-06.
> 8. **A new colour for memory lines**: A memory line gets a violet left edge, a new --memory colour token added to the stylesheet first. That keeps it apart from a factory idea's yellow and a product idea's green. It marks the kind of line, never a status. I leaned bold, as you prefer: say if you want it calmer.
>    Action: In f180-04; shown in the mock-up.
> 9. **Pictures at the review**: The card lists the pages it changes: /memory, F290's card page (its review sheet gets the Keep/Drop line) and this thread. The review will take before and after pictures of them.
>    Action: Nothing to do.
> 10. **Accept ADR 55 with the plan**: Your answers are folded into the ADR under 'Settled with the owner'. Developers only build against Accepted ADRs, so a ticket waiting on a Proposed ADR would stop as blocked. Accept ADR 55 when you approve the plan.
>    Action: Accept ADR 55, then approve the plan.
>
> Proposals:
> - ADR 55: The factory remembers what you approve (adr)
> - Mock-up: the Memory page and the memory line (mockup)
> - F180: the factory's memory (plan)

## The owner, 2026-11-28 20:27

> I agree with most things, the only thing is that the owner preferences should be patchable. What i mean is that i want softfield shipped with instructions for leads and devs to work, but the preferences of the person using softfield can be managed separately. I don't want to ship softfield with MY personal preferences, or if i do, they should be swappable with someone else's. I still want to reach a point where the factory improves itself, with control from the owner, and every owner is different. shipping with one set of opinions is fine as long as it's clear

## The lead, 2026-11-30 21:16

> Your preferences now live in your own file, and Softfield ships the author's preferences only as a clearly labelled example. I updated ADR 55, the plan (two new tickets: separating your preferences from the shared instructions, and backing up your file) and the mock-up.
>
> 1. **Swappable preferences are half there; my last draft broke them**: ADR 41 already lets a file of your own, ~/.config/softfield/owner.md, replace the author's. The shipped owner.md opens by saying exactly that. But my last plan wrote your kept lines into the shipped file whenever you had no file of your own, which is your case today. Every Keep would have shipped your taste to everyone. Fixed: an 'everywhere' line always goes into your own file and never into what Softfield ships. Your first Keep starts your file as a copy of the author's example, then adds the line, so nothing changes under you.
>    Action: ADR 55 item 1; ticket f180-01 changed.
> 2. **The real gap: owner.md mixes your preferences with how the factory works**: Many lines in owner.md aren't personal. 'Answer a duplicate where it will live', 'mock-ups before page tickets', 'every problem comes with a suggested fix', 'who builds what': the factory needs these to work for anyone. Someone who swapped in their own preferences today would silently lose them. So one ticket sorts every line with one test: would a different owner want this otherwise? If not, it's how the factory works and moves into lead.md, which ships to everyone. If it's about how Softfield's own dashboard looks and reads (the theme, what's running first, plain words), it moves to Softfield's project.md. Otherwise it's a preference (CPU temperature, LM Studio settings, low ceremony, your priorities, Dropbox) and stays. The shipped file then says plainly that these are one person's opinions, an example you can replace. Nothing is lost: the ticket logs where each line went.
>    Action: Ticket f180-11-preferences-apart-from-craft (lead, can run first); ADR 55 item 8.
> 3. **'Patchable': I recommend replacing the whole file, not patching**: I'm reading 'patchable' as 'mine, managed separately', and recommending one file of your own that replaces the example whole, rather than your changes layered on top of it. With patches, every job would read two sets of prose rules that can contradict each other ('the author says X, you say not X'), leave the model to pick one, and pay for both. With one file, what the factory follows is exactly what you see. Swapping in someone else's preferences means replacing that file. The cost: later edits to the author's example won't reach you. That's fine once point 2 is done, because what every owner needs lives in lead.md, which does update. If you meant real layering, say so and I'll redraw it.
>    Action: Settled in ADR 55 as a whole-file replacement, unless you object.
> 4. **The Memory page shows three layers, each named for whose it is**: Your preferences (this machine, yours; before your first Keep it shows the author's example, labelled as such), Shipped with Softfield (how the factory works, the same for every owner, changed only through Softfield's own cards), and This project (follows the picker). The mock-up is redrawn to match.
>    Action: Mock-up updated; ticket f180-06 changed.
> 5. **How the factory improves itself, under your control**: Two routes, and both wait for your press. A lesson about your own taste becomes a Remember line, which you keep or drop, and it lands in your file only. A lesson that would help any owner becomes a quoted plant line for a Softfield card, which you plant, plan and approve, and which then ships to everyone in an update. Reviews, my replies and the backfill sort lessons with the same test as point 2.
>    Action: Tickets f180-03 and f180-09 changed.
> 6. **Your file leaves git, so it gets backed up**: Moving your preferences out of the repo means losing git's history of them. The daily Dropbox backup will copy your owner.md and known-range.md beside the database, keeping the same number of copies. If you'd rather keep full history, put ~/.config/softfield in a git repo of your own. Softfield doesn't need to know about it.
>    Action: Ticket f180-12-back-up-your-preferences (lead, small, can run first); ADR 55 item 9.
> 7. **Accept ADR 55, then approve the plan**: The plan is now 12 tickets. The split and the backup have nothing before them, so they can run while my chain for the memory lines and the page goes on. The backfill now waits for the split, so it reads your preferences alone. Lately a ticket takes a median of 44 minutes.
>    Action: Accept ADR 55, then approve the plan.
>
> Proposals:
> - ADR 55: The factory remembers what you approve (adr)
> - Mock-up: the Memory page and the memory line (mockup)
> - F180: the factory's memory (plan)

## The owner, 2026-12-01 04:13

> On point 2: This means it would be good to separate owner preferences with aoftfield and owner generic engineering preferences / taste, both with a default. I have a personal generic engineering taste file I would like to import that has nothing to do with aoftfield but want to be a le to have preferences there too
> On point 6: I'll move the config folder into its own git, maybe even managed by aoftfield under a new project at some point

## The lead, 2026-12-01 07:33

> Your preferences are now two files, each with a shipped default: one for how you work with the factory, one for your engineering taste. The plan grows to 13 tickets, and the only problems `check-tickets` still reports are two tickets on F9, Line polish.
>
> 1. **Two preference files, each with a default**: Agreed. Working with you (owner.md) holds how you like the factory and me to work with you: what Needs you shows, how an ADR is reviewed with you, your priorities, your machine's settings. Your engineering taste (engineering.md) holds how you like any software built and says nothing about Softfield. Softfield ships the author's version of each as a labelled default, and each is used only until you have your own. A kept line now names its file: 'you' or 'engineering', or a project's name. The split ticket now sorts the author's owner.md four ways: into lead.md (how the factory works, for everyone), into Softfield's project.md (how its dashboard looks), into engineering.md, or it stays in owner.md.
>    Action: ADR 55 item 1; tickets f180-01 and f180-11 changed.
> 2. **Bringing your own taste file: put it in place, no import step**: Put your file at ~/.config/softfield/engineering.md, or link it there once that folder is its own git repo. It replaces the default whole, and the Memory page shows it as yours. An import button would only copy a file you can already copy.
>    Action: Card D13; nothing to build for the import.
> 3. **Your engineering taste now reaches the developers too**: Today owner.md only reaches Claude, so the local developers never saw 'low ceremony'. engineering.md goes to every job: Claude's jobs, a terminal lead session and the developers. It comes before each project's own rules, so a project can still differ (say your taste file says one thing and a project's AGENTS.md says another: the project wins in that repo).
>    Action: New ticket f180-13-engineering-taste-for-every-job (lead, after the split).
> 4. **Your taste file needs to be short: 1,000 words**: The local model drops instructions from long prompts (ADR 01), and it would now read your engineering file in every attempt. So engineering.md has a budget of 1,000 words. If your own file is longer, it still works, but its word count shows in amber on the Memory page and the weekly report suggests cuts. If it's much longer, I'd suggest keeping your full file elsewhere and putting the rules that matter most here.
>    Action: ADR 55 item 7.
> 5. **The config folder in its own git: kept lines are committed there**: Good. When ~/.config/softfield is a git repo, the runner commits each kept line there, that file alone, so you get history for free. I'd still keep the small daily backup until that repo is pushed somewhere off this machine: a repo on the same disk is lost with the disk. Once you've pushed it, ticket f180-12 can be dropped.
>    Action: f180-01 commits in that repo; f180-12 kept for now.
> 6. **Your config folder as a Softfield project later**: That's its own card, after this one. Text ready to paste into the Plant box: 'Manage my ~/.config/softfield folder (my preferences and engineering taste) as a Softfield project of its own, with its own git remote, so memory changes come with history and can be reviewed like any project's.'
>    Action: Plant it when you want; nothing in this plan.
> 7. **Mock-up updated**: Your preferences now shows both files, each labelled with who reads it and its budget. On F290's review, a lesson about how the factory works now shows as a Plant idea, because it changes what Softfield ships. A lesson about engineering taste shows as a Keep/Drop line for engineering.md.
>    Action: Mock-up memory.html.
> 8. **Accept ADR 55, then approve the plan**: 13 tickets. The split (f180-11) and the backup (f180-12) have nothing before them. The memory-lines ticket (f180-01) and the engineering-taste ticket (f180-13) now wait for the split, because both need the new default file. Lately a ticket takes a median of 48 minutes.
>    Action: Accept ADR 55, then approve the plan.
>
> Proposals:
> - ADR 55: The factory remembers what you approve (adr)
> - Mock-up: the Memory page and the memory line (mockup)
> - F180: the factory's memory (plan)

## The lead, 2026-12-01 16:16

> Approved by the owner on 2026-12-01: approved plan/f180: queued f180-01-memory-lines-and-keep, f180-02-claude-memory-off, f180-03-reviews-and-replies-suggest, f180-04-memory-plate-on-the-review, f180-05-replan, f180-06-memory-page, f180-07-memory-plate-on-the-thread, f180-08-weekly-report-suggests, f180-09-the-backfill, f180-10-remembered-lines-link-back, f180-11-preferences-apart-from-craft, f180-12-back-up-your-preferences, f180-13-engineering-taste-for-every-job; F180 goes last on the board

## The owner, 2026-12-10 10:18

> the button 'keep' for a forget suggestion is a bit confusing, should it be forget instead? same for change. an edit button would be nice if i want the suggestion, but tweak it a bit. i would also like a button to talk about a suggestion, 'ask the lead' or something similar to discuss in planning instead. this may mean having the planning able to suggest updating memory too. my example is that i don't understand this suggestion: 'A new request kind that carries the owner's words joins owners_words and _WORKED when it is made, or its refusals reach no desk.' -- is the 'read it' before or after the suggestion I've picked that the runner will pick? also since this is markdown, i wonder if it could be formatted nicely, like github preview button? it's fin if it shows current state, i can have a read after the suggestions have been taken into account. what's the best way to go about changing it beyond th esuggestions, edit manually and send? chat through planning?

## The lead, 2026-12-10 12:24

> That suggestion is written in code terms, so I explain it below and recommend dropping it. I also planned what you asked for: each suggestion's button names what it does, Edit, Ask the lead, and Read it formatted, as five new tickets added to F180, which only start once you approve.
>
> 1. **What that suggestion means, and my advice: drop it**: Some of your requests carry your own words: a plant, a message, an edit. If the runner refuses one, your words must still show on the desk, so nothing you wrote vanishes unseen. For that, each such kind of request has to be listed in two places in the runner's code (owners_words and _WORKED, as the line names them). F122's review found a kind that was missing, so its refusal reached no desk. The rule is right, but it's for whoever writes Softfield's runner code, not something you hold or a job needs in every prompt. That kind of rule is better as a check: a test that fails when a new request kind is listed in neither place. Drop the line. If you want the check, here's text to paste into Plant: 'Add a test that fails when a new owner request kind is neither among the kinds whose words reach the desk nor in an explicit list of kinds that carry no words, so a refused request with my words never goes unseen.'
>    Action: Drop it on the Memory page; plant the check if you want it.
> 2. **Read it shows the file as it is now**: It's the file before the suggestions you've pressed. They're on their way, and the runner writes them at its next pick, so after that Read it includes them. The summary will say 'Read it · as it is now', so it's clear.
>    Action: Wording in f180-21.
> 3. **The button says what it will do**: Agreed: 'Keep' on a Forget was ambiguous. The main button reads Remember, Forget or Change (and 'Remember again' and so on after a refusal). Drop stays, meaning 'not this one'.
>    Action: f180-18-the-button-is-the-verb (developer, small).
> 4. **Edit before you keep**: Remember and Change get Edit. It opens the line in a box, and the button then says 'Remember this' or 'Change to this', with Cancel. The runner already writes the words sent with the request, not the original line, so only the page changes. A Forget has no Edit: its words are only there to find the line to remove.
>    Action: f180-19-edit-before-you-keep (developer).
> 5. **Ask the lead about a suggestion**: Every waiting plate gets 'Ask the lead'. Your question goes as a normal planning message to that suggestion's thread, quoting the line: a review's goes to that card, the backfill's and the weekly report's to the general thread. The plate then shows 'Asked the lead' with a link to the thread, and keeps its buttons. Planning can already suggest memory changes: my replies can carry a remember point, as this card built. A new brief line tells the planner how to answer a question about a suggestion: explain it with an example, say whether to keep it, and offer a better-worded line to keep instead. You keep the new line and drop the old one.
>    Action: f180-20-ask-the-lead-about-a-suggestion (developer), f180-22 for the brief.
> 6. **Formatted, like a code host's preview**: Read it opens formatted, with headings, quotes, lists, bold, code and links, and a Raw tab shows the Markdown as typed. I'm not adding a Markdown library: the dashboard already formats lists, bold, code and links for the review sheets, so the new view adds only headings and quotes. That covers everything these files use. If you ever want full code-host fidelity (tables, nested quotes), that would mean adding a library, which I'd only do then.
>    Action: f180-21-read-it-formatted (developer).
> 7. **Changing memory beyond the suggestions**: Two ways, depending on whose file it is. Your own owner.md and engineering.md: edit them by hand, in your editor and your config repo. The next job reads them as they are, with no step in between, and the page will say so under each of your files. A project's project.md or what Softfield ships (lead.md and the rest): say it on any card's thread, or use Ask the lead on a line, and you get back a remember point or a plan. I'd keep the page read only: your files already have an editor (yours) and history (your git), so an in-page editor would only duplicate them.
>    Action: D19; the line under your files is in f180-21.
> 8. **Suggestions written in plain words from now on**: The backfill wrote some lines in the code's own words, like the one you asked about. The review, weekly report and planner briefs will ask for a rule you can read without the code, with its reason, and code names only in brackets. A lesson only the code can hold becomes a plant for a check instead. For lines already waiting, use Ask the lead, Edit or Drop.
>    Action: f180-22-suggestions-in-plain-words (lead, small).
> 9. **Mock-up**: Today is the three suggestions that wait for you now, with Keep and Drop, and owner.md as raw text. Proposed shows a plate after Ask the lead, a Change being edited, a Forget with its verb button, and owner.md formatted with Formatted and Raw tabs.
>    Action: suggestion-actions.html.
> 10. **Five tickets added to F180, no pause needed**: F180's 17 tickets are done and its review has run, so these come as a replan adding tickets 18 to 22. Four are for developers, following the existing plate and form examples, and one is mine for the briefs. No waiting ticket changes, so there's no need to pause the factory. F180 is first on the board, so they go next once you approve. Lately a ticket takes a median of 11 minutes.
>    Action: Approve the replan.
>
> Proposals:
> - Mock-up: a suggestion's buttons, and Read it formatted (mockup)
> - F180: clearer suggestion buttons, Edit, Ask the lead, formatted reading (replan)
