# F303: A size limit for every Python file, with splits planned, not improvised

The planning thread behind F303's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-11-25 20:56

> from a factory suggestion: "Add a check that fails when a module in runner/ passes 1,800 lines, or imports a module above it outside a function, so runner/loop.py can't grow back into one file."
>
> but configurable number of lines (why 1800?) and for any python code. i do like the idea to ensuring code files don't get massive, the work around it should make sense logically and within the architecture rather than dumb workarounds

## The lead, 2026-11-25 21:34

> I've drafted ADR 55, the plan and three lead tickets on plan/f303, plus two split cards to plant. The main change from the suggestion: when a file reaches its limit, the ticket that got it there stops, and the split is planned as its own move-only ticket.
>
> 1. **Why 1,800? No reason**: 1,800 was only the size F290 (Split runner/loop.py into one module per job kind) aimed for when it made the new modules. runner/session.py ended at 1,728 lines and is 1,784 now. For comparison, Pylint's default limit is 1,000. So the limit becomes a setting in each project's .softfield/project.toml, and it counts code lines only: blank lines and lines that hold only a comment don't count. That way deleting comments never gets a file under the limit. For Softfield I suggest 1,600 code lines for code and 3,500 for tests. With those numbers, every module that has a sensible shape today still has room, and only the files we already know are too big are over.
>    Action: ADR 55 items 1 to 3; ticket f303-01
> 2. **Any Python code, with tests held to a separate limit**: The check covers every Python file the project tracks in git, except vendored folders. Test files get their own, higher limit: the 'one test file per module' rule makes them 3 to 5 times the size of their module. With a single limit, half the test files would fail, or modules could grow to test-file size. A project that doesn't set the two numbers has no check. Coucou or any other project turns it on by adding two lines.
>    Action: ADR 55 item 1
> 3. **No dumb workarounds: the ticket that hits the limit never does the split**: If a check failing on a retry tells the local model to fix it, the model will cut the file wherever the count passes. That is exactly why ADR 52 (A review leaves the code simpler) turned a size cap down. So when the size check fails, the runner blocks the ticket straight away, whether a developer or the lead was working on it: no retry, no direction, no escalation. The lead's usual look at a blocked ticket then proposes the split on that card's thread: first a ticket that only moves code and changes no behaviour, then the blocked ticket again. You approve the split like any other plan. AGENTS.md says what a split is: cut along what the code does (one module per job kind, per page, per table, as F290 did), the new module gets its own test file, and never a _helpers, _utils or _2 module.
>    Action: ADR 55 items 4 and 5; tickets f303-02 and f303-03
> 4. **I'd drop the import half of the suggestion**: The suggested check allowed an import of a higher module as long as it sits inside a function. That is itself the workaround you don't want: the circular dependency is still there, just hidden. runner/ already has 14 imports like that. A real layer check would also need the layers declared for every project, for a rule nobody has asked for yet. I recommend no import check for now. A review's 'Simpler:' lines can point at those 14 imports when a milestone touches their files.
>    Action: Recorded in ADR 55's 'What doesn't change'
> 5. **This goes back on part of ADR 52 (A review leaves the code simpler)**: Yesterday ADR 52 turned down a file-length cap 'until the numbers show a trend'. They already do: runner/loop.py was 1,487 lines when F290 finished and is 1,756 today. Point 3 answers ADR 52's actual worry, developers splitting files just to pass. ADR 52's review still judges whether each split makes sense.
>    Action: ADR 55, marked as a deviation
> 6. **Files already over the limit: a list that can only shrink**: Five files are over today: runner/requests.py (2,229 code lines), tests/runner/test_loop.py (6,479), tests/factory_dashboard/test_overview.py (5,289), tests/factory_dashboard/test_app.py (4,511) and tests/runner/test_requests.py (3,658). They go on a list in project.toml that the check skips. Once a listed file is under its limit, the check fails until it is taken off the list, so the list empties as the splits land. I'm proposing a card for each kind of split. Splitting the test files may first need a change to the 'one test file per module' rule, because test_loop.py is that big due to the tests that drive the scheduler. That card would decide it.
>    Action: Two cards to plant; ticket f303-01 sets the list
> 7. **Cost and risk**: Three lead tickets, about $3 in total. The risk: a card stops at a block until you approve its split. To make that rare, the planner plans a split first whenever a card's tickets grow a file to within 10% of its limit. runner/loop.py has 62 code lines of room, so the next card that grows it will start with its split. That's the check doing its job.
>    Action: ADR 55 item 6; ticket f303-03
> 8. **Accept the ADR before the plan**: Checking the tickets reports only one problem: they rely on ADR 55, which is still a draft. Once you accept ADR 55, the plan can be approved as it stands. All three tickets go to the lead, because runner/, AGENTS.md and the instructions are protected.
>    Action: Accept ADR 55, then approve the plan
> 9. **No mock-up**: Nothing on screen changes. A blocked ticket's reason shows where every block's reason already shows.
>    Action: nothing
>
> Proposals:
> - ADR 55: Python files have a size limit; a file that reaches it is split by plan (adr)
> - F303: the size check, blocking at once, and how to split (plan)
> - Split runner/requests.py (2,229 code lines, over the 1,600 limit) by what each request does, as F290 split runner/loop.py: one ticket per module that only moves code, the tests moving with it; then take it off the size check's over_limit list. (seed)
> - Split the four test files over the 3,500-line limit (tests/runner/test_loop.py, tests/factory_dashboard/test_overview.py, tests/factory_dashboard/test_app.py, tests/runner/test_requests.py) along their modules; where one module's tests can't fit in one file, propose how the 'one test file per module' rule should bend. (seed)

## The owner, 2026-11-26 00:19

> I sent back your proposal “ADR 55: Python files have a size limit; a file that reaches it is split by plan” (adr-55).
> - On its key point 2 (Code lines only): Disagree comments should count too
> - On its key point 8 (No import-order check): Does that you're suggesting we don't allow imports in a function? I agree

## The lead, 2026-11-26 00:59

> I've revised ADR 55 to answer your two comments, and the plan now has six lead tickets. All six drafts pass checking except for one expected problem: they rely on ADR 55, which is still a draft.
>
> 1. **Comments count: every line counts**: Agreed. Comments and blank lines now count too, so the number is the length an editor shows. Counting comments makes deleting them a way to get a file under the limit. Two other rules in the ADR close that way: no ticket ever trims a file to pass (it is blocked instead), and a planned split never deletes comments. Counting every line also raises the numbers. I now suggest 2,000 lines for code and 4,000 for tests, which leaves runner/session.py 216 lines of room and runner/loop.py 244. The same five files are over as before: runner/requests.py (2,538) and the four big test files.
>    Action: ADR 55 items 2 and 3; ticket f303-01
> 2. **Imports inside a function: forbidden for the project's own code**: I had suggested no import check at all, but your reading is better, so I've taken it. A new check forbids importing the project's own modules inside a function: those imports belong at the top of the file. About 60 such imports exist today, most of them hiding an import cycle; about 20 import runner.milestone. Two kinds of import stay allowed. Imports of other libraries (FastAPI, Playwright) may stay inside a function, because loading a heavy library only when a command needs it is a real reason. Imports under 'if TYPE_CHECKING:' stay too. Today's 60 can't all be removed first without a big refactor. So each file keeps its current count as an allowance, and the count can only go down: one more import in a function fails, and one fewer fails until the allowance is lowered.
>    Action: ADR 55 items 4 and 5; new ticket f303-04
> 3. **A failed import check is fixed by a planned move, as a split is**: When a ticket adds an own-module import inside a function, it is blocked at once, just as for size. The lead then plans the fix: move the shared code down into a module both can import, as a ticket of its own. Copying the function or hiding the import never counts as a fix. The risk is that the dashboard's pages import each other the most (factory_dashboard/overview.py has 15 such imports), so a page ticket is the likeliest to be blocked. To make blocks rare, the planner plans the move first whenever it can see the cycle coming.
>    Action: ADR 55 items 6 to 8; tickets f303-02 and f303-03
> 4. **A card to remove today's hidden imports**: Starting with runner.milestone, which accounts for about a third of them. Each import that goes lowers its file's allowance, until the list is empty.
>    Action: Plant the proposed card
> 5. **Six tickets now, all for the lead**: The two checks (size, then imports); blocking at once, first for developer tickets and then for lead tickets; then the written rules, first how to split and plan ahead, then how to answer a block. Each is one idea, so a fresh session can do it alone. Accept ADR 55 first, then approve the plan: that's the only problem checking the tickets reports.
>    Action: Accept ADR 55, then approve the plan
>
> Proposals:
> - ADR 55: Python files have a size limit and no hidden imports; a ticket that trips either is blocked and the fix is planned (adr)
> - F303: size and import checks, blocking at once, and how to fix (plan)
> - Split runner/requests.py (2,538 lines, over the 2,000 limit) by what each request does, as F290 split runner/loop.py: one ticket per module that only moves code, the tests moving with it; then take it off the size check's over_limit list. (seed)
> - Split the four test files over the 4,000-line limit (tests/runner/test_loop.py, tests/factory_dashboard/test_overview.py, tests/factory_dashboard/test_app.py, tests/runner/test_requests.py) along their modules; where one module's tests can't fit in one file, propose how the 'one test file per module' rule should bend. (seed)
> - Remove the imports of our own modules that sit inside functions (about 60 in runner/ and factory_dashboard/, about 20 of them runner.milestone): move the shared code down to a module both sides can import, one move-only ticket per cycle, and lower each file's allowance in [checks.imports_in_functions] as its imports go. (seed)

## The owner, 2026-12-01 04:24

> I've tried planting the suggested seeds but it didn't seem to work and the conversation just came back open withy the seeds still suggested

## The lead, 2026-12-01 07:36

> The seeds failed because of a bug: the Plant button and the runner only handle seeds from the general thread, so all three presses were refused, and the refusal showed nowhere. I've added a fix ticket to F303 as a replan; plant the seeds again once it has merged.
>
> 1. **Why planting failed: seeds only worked on the general thread**: You pressed Plant it on all three seeds on 26 November at 08:47. The runner refused each one: 'the general thread has no proposal seed-requests-split' (and the same for the other two). There are two causes. The button on a seed's page always asks for the general thread's seed, whichever thread it is on (factory_dashboard/templates/proposal.html, line 147). And the runner only plants seeds that come from the general thread (_seed in runner/requests.py), on purpose since F6 (Planning room). So a seed the lead proposes on a card's thread could never be planted. My mistake was proposing seeds here without checking that.
>    Action: Fixed by the new ticket in point 2
> 2. **The fix: a card's seed plants like a general one**: One lead ticket, f303-05-plant-a-cards-seed. The button sends the seed's own thread, the runner plants a seed from any thread, and planting it settles it on that thread: once the last open proposal is planted, the thread closes, as approving a plan does. It's off this card's theme, but it unblocks this card's own seeds, and a separate card couldn't be proposed any other way: a seed suggesting the fix couldn't be planted either. Within F303 it runs after f303-01 and f303-04, so about two to three hours after F303 starts. It needs no pause: it only adds a ticket and changes none that are queued.
>    Action: Approve the replan
> 3. **Plant the three seeds again after the fix merges**: I've listed them again below, unchanged. A press before f303-05 has merged would be refused quietly again, so wait until it's done; this thread stays open until then. F311 (Split a merged card back) also says a seed from a card's thread can't be planted. After this fix it can, but F311's split button is still the better way to undo a merge, so nothing changes there.
>    Action: Press Plant it on each seed once f303-05 is done
> 4. **A refused press should say so**: The real gap is that nothing told you. When a request carries no words of yours (Plant it, Approve plan, Accept), a refusal never reaches the desk: by design (F31), only refused notes show there. So a press that fails just turns back into an open proposal. I suggest a card where a refused press shows the runner's reason on the proposal itself ('Didn't go through: …'). It changes what the thread shows, so when it's planned it will get a mock-up. Plant it after the fix as well.
>    Action: Plant the proposed card
>
> Proposals:
> - F303: add the fix that lets a card thread's seeds be planted (replan)
> - Split runner/requests.py (2,538 lines, over the 2,000 limit) by what each request does, as F290 split runner/loop.py: one ticket per module that only moves code, the tests moving with it; then take it off the size check's over_limit list. (seed)
> - Split the four test files over the 4,000-line limit (tests/runner/test_loop.py, tests/factory_dashboard/test_overview.py, tests/factory_dashboard/test_app.py, tests/runner/test_requests.py) along their modules; where one module's tests can't fit in one file, propose how the 'one test file per module' rule should bend. (seed)
> - Remove the imports of our own modules that sit inside functions (about 60 in runner/ and factory_dashboard/, about 20 of them runner.milestone): move the shared code down to a module both sides can import, one move-only ticket per cycle, and lower each file's allowance in [checks.imports_in_functions] as its imports go. (seed)
> - When the runner refuses a press on a proposal (Plant it, Approve plan, Accept), the proposal shows 'Didn't go through' with the runner's reason, instead of quietly turning back into an open proposal: three seeds on F303 were refused on 2026-11-26 and nothing said so. (seed)

## The runner, 2026-12-26 00:00

> f303-01-size-check blocked: the lead ticket changed nothing.
> Its work is on task/f303-01-size-check; its run's logs are in .softfield/var/runs/20261225-235848/f303-01-size-check.
> What went wrong, and what is the fix? Propose it as a replan: the ticket reworked, split or set aside.

## The lead, 2026-12-26 00:03

> `f303-01` stopped because its list of too-big files was a month out of date. I've reworked it on `plan/f303`, along with `f303-04`, which would have failed the same way.
>
> 1. **What went wrong: the ticket's list was a month old**: The ticket was written on 26 November and ran on 25 December. It said five files are over the limit and no others, but nine are now. The new check would have failed on main, so the lead stopped after 41 seconds without changing anything ($0.38). The four new ones are runner/loop.py (2,438 lines, up from 1,756), runner/session.py (2,247), test_planning.py (4,590) and test_board.py (4,124). The mistake was mine: I wrote a fixed list into a ticket that then had to wait.
>    Action: Fixed by the replan
> 2. **The fix: the ticket takes the list on the day it runs**: f303-01-size-check comes back with the same limits, 2,000 lines for code and 4,000 for tests. It now lists whatever files the check finds over them that day, so a longer or shorter list no longer stops it. From then on the list only shrinks, as you accepted. I turned down raising the limits to 2,500 and 5,000: runner/loop.py would have only 62 lines of room and would soon block a ticket.
>    Action: f303-01 reworked; ADR 55 items 3 and 9 amended to say so
> 3. **f303-04 would have hit the same problem, so I fixed it too**: The import check's ticket expected about 60 imports inside functions, and a text search now finds about 80. Its counts will also be taken on the day it runs.
>    Action: f303-04-imports-at-top reworked
> 4. **A change to what you accepted: the import check skips test files**: As written, the check also covered the tests, where a text search finds over 400 of these imports. My count of 60 had left them out. The rule is there to stop two modules hiding that they depend on each other. Nothing imports a test, so an import inside one hides nothing. Checking them would block tickets over a harmless habit in the tests, so I recommend skipping them. The size limit still covers test files.
>    Action: ADR 55 item 4 amended; f303-04 says it
> 5. **The risk: listed files can keep growing until they are split**: A file on the list isn't checked, and runner/loop.py, the file this card started from, is now on it. I considered holding each listed file at its size that day. But nearly every runner ticket touches runner/loop.py or runner/requests.py, so most would be blocked until the splits land. The better answer is to split soon, so I'd put the runner split high on the board once it's planted.
>    Action: Plant the runner split first
> 6. **The seeds are updated, but can't be planted yet**: The runner split now covers three files, and the test split covers six. The other two seeds ask for the same as before. The fix that lets you plant them, f303-05-plant-a-cards-seed, hasn't run yet. Until it has merged, pressing Plant it is still refused without telling you.
>    Action: Press Plant it on each seed once f303-05 is done
>
> Proposals:
> - F303: bring the size check back, with its list taken on the day it runs (replan)
> - Split the three runner modules over the 2,000-line limit (runner/requests.py, runner/loop.py, runner/session.py) by what each part does, as F290 split runner/loop.py: move-only tickets, the tests moving with the code; then take each file off the size check's over_limit list. (seed)
> - Split the six test files over the 4,000-line limit (test_loop.py and test_requests.py in tests/runner; test_overview.py, test_app.py, test_planning.py and test_board.py in tests/factory_dashboard) along their modules; where one module's tests can't fit in one file, propose how the 'one test file per module' rule should bend. (seed)
> - Remove the imports of our own modules that sit inside functions (about 80 in runner/ and factory_dashboard/, many of them runner.milestone): move the shared code down to a module both sides can import, one move-only ticket per cycle, and lower each file's allowance in [checks.imports_in_functions] as its imports go. (seed)
> - When the runner refuses a press on a proposal (Plant it, Approve plan, Accept), the proposal shows 'Didn't go through' with the runner's reason, instead of quietly turning back into an open proposal: three seeds on F303 were refused on 2026-11-26 and nothing said so. (seed)
