# F399: Tests that fail on a busy machine: keep subprocess off the fake clock

The planning thread behind F399's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-17 08:14

> Two review-parking tests in test_milestone.py fail when the machine is busy (12:01 instead of 12:00); make their clock fully fake so check-all never fails for load. -- also how to make that not happen agian?

## The lead, 2026-12-17 08:20

> The two tests fail because of a leftover copy of the shared fake clock, so the ticket below fixes the cause once, for every test. The ticket and the findings are drafted on the plan branch.
>
> 1. **Why 12:01: their clock is already fake, but Python moves it**: Both tests (`test_a_review_parked_between_rounds_…` and `test_a_review_refused_mid_round_…` in tests/runner/test_milestone.py) already use a fake clock, where a sleep moves it forward. The trouble is Python's own subprocess module. When it waits with a time limit for a program that hasn't finished, it calls `time.sleep` in a loop, 1 to 50 ms at a time. The fake sleep returns at once and adds that delay to the clock, so the loop spins: a few real milliseconds of a slow child process, as happens on a busy machine, add a whole minute. I worked this out from the code (runner/procs.py waits with time limits) and haven't seen it fail myself. The ticket's first test shows it either way: it fails before the fix.
>    Action: Ticket f399-01-subprocess-keeps-the-real-sleep.
> 2. **Why it came back: a copy of a fix that had already been made**: F38 fixed this exact bug on 2026-11-05 (f38-03), but only inside the shared `fake_clock` in tests/runner/conftest.py. test_milestone.py has its own `clock` fixture, a copy of `fake_clock` made without that line, so the fix never reached it. tests/runner/test_session.py also fakes `time.sleep` without it. Making 'their clock fully fake' would add one more copy, so I'm not doing that. The fix goes in one place that every test gets: an automatic fixture in tests/conftest.py keeps subprocess on the real sleep. Any fake clock written later is covered without anyone having to remember. test_milestone.py's copy goes and uses the shared clock, and F38's line becomes redundant and goes in the same ticket.
>    Action: In the same ticket (Decisions D2, D3 in the card doc).
> 3. **Not by loosening the checks**: The cheap fix is to assert 'less than a minute passed' instead of 12:00. bug-49 suggested that for a similar test. That hides the cause and leaves every other exact timing check exposed, so the tests stay exact and only the clock is fixed. I also ruled out a sleep hook inside runner/ that tests would patch instead: it touches every sleeping call in the runner for a risk the automatic fixture already removes.
>    Action: Nothing.
> 4. **Overlap with bug-49 (F231, There are many bugs in the…)**: bug-49's third flaky test, `slept == [5.0, 5.0, 0.001]`, had this same cause: 0.001 is subprocess's first delay. F38 fixed it two days after it was seen. Its other test, the heartbeat one, waits on real time and is a different problem, so bug-49 is still needed. This isn't a repeat to merge: different card, different tests. When bug-49 runs, its lead will find that part already fine on main.
>    Action: Nothing. I can't edit another card's ticket from here.
> 5. **Who builds it, and when it runs**: A developer ticket, tests only, difficulty 2: these test files aren't protected, and it follows F38's line, which the local model did on its first attempt. F399 sits last on the board, among the ideas. If these failures keep blocking check-all, drag F399 up after you approve so it runs next.
>    Action: Your call, on the board.
>
> Proposals:
> - F399: one fake clock, out of subprocess's reach (plan)
