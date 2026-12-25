# F434: Before and after pictures can make a tap first: a switch on, a fold open

The planning thread behind F434's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-25 09:03

> Let a card's before and after pictures include a tap first (this switch on, this fold open), so a review sees the state the mock-up draws and not only the page as it opens. From F380's review.

## The lead, 2026-12-25 09:11

> The plan is three small tickets and a short amendment to ADR 40, with nothing new to set up.
>
> 1. **How it works**: The card's list of pages can name taps after an address: `/planning`, tap "Build", then "Fast lane". The runner makes those taps before each picture, on the phone and wide screens. The review then compares the state the mock-up draws, and the card's page says which taps each picture shows.
>    Action: Tickets f434-01 to f434-03.
> 2. **Taps use the words on the button, not code names**: The planner writes the list before the page is built, so it only knows the words in the mock-up. You can read and check them too. The risk is that the built page words a button differently. The after then counts as failed and names the words it couldn't find. The review either corrects the list or reports the missing button.
>    Action: Built in f434-01, with the review's and planner's instructions in f434-02.
> 3. **A before often has nothing to tap**: A new switch doesn't exist in the old code. The before then shows the page without that tap, with a small line under it saying so. I chose this over an empty plate because the old page is still what you compare with.
>    Action: f434-01 records it and f434-03 shows it.
> 4. **A tap can't change anything**: The pictures already run on a throwaway copy of the data, and the browser refuses to send anything. That stays, so tapping Plant or Approve by mistake does nothing. It also means a state that only appears after sending, such as "On its way", still can't be pictured.
>    Action: f434-01 tests that a tapped button sends nothing.
> 5. **ADR 40 gets a short amendment**: ADR 40 says a card lists addresses. The amendment adds that an address can carry taps, and keeps its safety rules as they are.
>    Action: Drafted in ADR 40. It is part of this plan, so approving the plan covers it.
> 6. **Two other cards change the same files**: F85, Real before and after pictures of the changed pages when you sign a card off, and F260, Before pictures on the data kept from just before the card's first merge, have tickets waiting in the same code. Neither has to go first. F85's f85-07 does help: once it is in, a review that corrects a tap's words gets new pictures straight after its round instead of at the next one.
>    Action: Keep F85 ahead of this card on the board.
> 7. **No mock-up for this one**: On the card's page, only words change: the taps beside the address, and one small line under a before that was taken without its tap. The panel's layout stays as it is.
>    Action: Nothing, unless you want one drawn.
>
> Proposals:
> - Before and after pictures can make a tap first (plan)
