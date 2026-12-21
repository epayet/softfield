# F404: The order bars' Send gets F98's sending look, 30 s limit and press-again words

The planning thread behind F404's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-19 08:53

> The board's Send and the Projects page's order post with `fetch` and only say "Sending…": give them the same belt, the 30 s limit and the red "press again" words the other buttons got in F98, from the same rule. From F98's review.

## The lead, 2026-12-21 21:12

> I've drafted the plan for F404: two lead tickets and a mock-up (`.softfield/cards/f404-mockup/order-send.html`), and both tickets pass the pre-flight check. The findings and the decisions are in the card's doc.
>
> 1. **What the two Sends do today**: Plant, Remove and the other buttons from F98, A pressed button shows it is sending, share one rule: one pair of listeners in base.html, for htmx only. The board's Send new order and the Projects page's go through Order.send in order.js, a plain fetch with no time limit. They grey the button and write "Sending…". With no answer they wait for ever. Cancel and dragging still work meanwhile. A refusal says "Not sent: the dashboard didn't take it…" in plain text, not red.
>    Action: Nothing: f404-02 fixes this.
> 2. **One function both paths call, not a second copy**: F98's rule becomes one shared function on every page (window.Sending: start, end and the 30 s limit). The htmx listeners call it, and so does Order.send when it is given the button. I ruled out turning the bars into htmx posts: the order is built in the script, and htmx would swap the answer into the page. The rule's code is just moved, so f404-01 is marked as a refactor: F98's tests must pass unchanged before and after.
>    Action: f404-01 moves the rule into the function, f404-02 makes the bars use it.
> 3. **Moves are locked while the order is on its way**: F98 makes a note's box read-only while it sends, so what is sent is what you see. The same goes for moves here: Cancel, dragging and the ⋯ moves do nothing until the answer comes. Otherwise a move made during the send could be lost when the page redraws.
>    Action: In f404-02.
> 4. **The red words say "moves", not "note"**: F98's sentence talks about a note being planted, which is wrong for an order. The bars will say: "Didn't hear back from the factory. Your moves are kept: press again, they won't be sent twice." That promise holds without server work: F98 already takes the same order sent again within 60 s only once. All three failure sentences sit together in the shared function.
>    Action: In f404-01 (the sentences) and f404-02 (the bars use them).
> 5. **The board's Set aside gets the 30 s limit too**: Set aside in a card's ⋯ menu uses the same Order.send. It already shows its own "on its way", so it keeps its own look. Because the limit lives in Order.send, a hung Set aside now comes back as "not sent, try again" after 30 s instead of hanging for ever.
>    Action: In f404-02.
> 6. **The look is F98's, nothing new is drawn**: The mock-up shows the board's and the Projects page's bars at three moments: after a move, pressed on a slow connection, and with no answer. It uses real cards and projects. The proposed version copies F98's belt, dashed edge and red words exactly, so the theme gets no new colour or shape.
>    Action: The review compares /board and /projects to the mock-up.
>
> Proposals:
> - F404: the order bars' Send shows it is sending, from F98's rule (plan)
> - F404 mock-up: the order bars' Send, sending and with no answer (mockup)
