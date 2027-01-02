# Review: F37, Every number the lead writes says what it is, and links to it

- **Status:** reviewed in one round on 2027-01-02; waits for the owner's sign-off.

## Sign-off sheet

### In short
In conversations and on proposals, card and ticket numbers are links with their names beside them, as the plan and the mock-up show.
One part isn't there yet: outside planning, the lead isn't told to write the names, until you keep the memory line below.

### 1. What changed
- In a conversation, a card number the lead or the runner writes opens that card's conversation, and a ticket number opens its page. A name the lead left out is added in grey, and an ADR gets its title, with no link.
- A proposal's page does the same in its key points.
- This review made it work for cards numbered M, as on travel-companion, where nothing was linked. It also stopped names showing twice, as in "m59-03, photo step buttons, photo step buttons".
- The lead's planning instructions now ask for a few words beside tickets, ADRs and decisions too, not only cards.

Matches the mock-up, except that the numbers keep the text's own type instead of the fixed-width one. The card's pictures are taken after this review.

### 2. How to test it yourself
1. On your phone, open the conversation of F173, The board's order is the order the work runs in, and open "Earlier in this thread". The card numbers are links with their names, and f63-01-desk-order opens its ticket page.
2. On travel-companion, open the conversation of M59, Swipe through an idea card's photos. M57 and M58 are links, and "photo step buttons" shows once after m59-03.
3. Open a proposal whose key points mention another card: its number is a link there too.
4. Look at one of your own messages that has a number in it: it is plain text.

### 3. Done when, as of now
- **Met:** in a conversation, card and ticket numbers in the lead's text, its points and the runner's messages are links, with the name added when it was left out (tests, and the live page of F173).
- **Met:** a proposal's key points do the same, in their title and their text (tests, and a live proposal of F474, Settings page).
- **Met:** a name the lead already wrote isn't repeated, and a number that names nothing stays plain (tests). One case is left: a card called by its older name.
- **Met:** your own messages stay plain text (test).
- **Not yet:** reviews, escalations and desk notes put a few words beside every number. The rule was added to Softfield's default preferences, and your own preferences file replaces those, so your lead jobs don't read it.
- **Your check:** the links and grey names read well on your phone, on Softfield and on travel-companion.

### 4. Decisions waiting for you
- **Keep the memory line under "How the work went"?** I recommend yes: it puts the rule in your own file, which every lead job reads, and completes this card.

### 5. Decisions made along the way
- **A name in brackets or after a colon counts as written.** The plan only recognised one after a comma, and the lead also writes "F22 (Archive at the bottom)". *The review.*
- **Any project's card letter is linked, not only F.** The plan's example was F37, but most other projects number their cards M. A number that matches no card stays plain. *The review.*
- **The options of a "Your choice" point have no links.** They are buttons, and a link inside a button can't be tapped on its own. *The review, leaving it as built.*

### 6. What next
- **Factory:**
  - From how this card went:
    > When a ticket changes the author's default preferences (`runner/instructions/author/owner.md` or `engineering.md`), have pre-flight say that my own file in `~/.config/softfield/` replaces them, so the plan suggests a memory line too and the rule reaches my lead jobs.
    > When the lead calls a card by its older name, don't add the current title after it: a proposal of F474 shows "F204, A friend can install Softfield and use…, Publish Softfield to PyPI with CI"; count the words of the card's key as its name too (`_named` in `factory_dashboard/merges.py`).
  - Older complexity in a file this card touched:
    > Simpler: `_escape` in `factory_dashboard/merges.py` escapes text by hand, which Python's own `html.escape` does; use that, about 5 lines less.
  - An idea that follows from this card:
    > In a milestone's review, on its page and on its card's conversation, link the card, ticket and ADR numbers and add the missing names, as conversations do now.

### 8. How the work went
- The plan was ten weeks old when its last ticket ran. Your preferences had moved to your own file since, so the rule was added exactly where the ticket said and reached none of your lead jobs.
  > Remember (you): When you mention a card, a ticket, an ADR or a decision to me, put a few words beside its number saying what it is (a card's title, for a card), and link it where a link works, because a bare number tells me nothing.
- Every test used F numbers and names after a comma. One look at a travel-companion conversation showed both faults at once.
- The local model was told to reuse the conversation's code for the proposal page. It reused the main function and copied the rest; the review merged the copies.

### 9. What clogged the factory line
- 1 hour: three tries of the local model on the conversation's links, none with an edit; the lead then did it in 16 minutes.
- 1 h 10: two tries of the local model on one test's fix; Sonnet then did it in 4 minutes.

<!-- runner report -->
<!-- /runner report -->
