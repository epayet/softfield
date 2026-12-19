# F401: The Memory page could let me edit my own owner.md and…

The planning thread behind F401's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-17 09:42

> The Memory page could let me edit my own owner.md and engineering.md in place, so I can tidy or reorder kept lines without a terminal. From F180's review. -- or any other file. i like that it tells me where the file is if i want to edit it myself. having the ability to edit in place and press save would also be good. it shouldn't be possible if there are other changes coming up though as it will clash in the runner, if i accepted any other change above

## The lead, 2026-12-17 10:40

> I've drafted the plan for editing memory files in place: a decisions doc, a mock-up, and two tickets that pass pre-flight. Points 2 and 3 push back on your idea a little.
>
> 1. **Yes: Edit and Save on the Memory page, keeping the path line**: Each file you may change gets an Edit button beside "Read it". It opens the file's raw text in a box with Save and Cancel. The line that tells you where the file is stays, and now says "press Edit, or change it in any editor (~/.config/softfield/owner.md)". This goes back on your own 26 Nov answer on ADR 59, "The factory remembers what you approve" (Q2: the page stays read only), and on F180 D19.
>    Action: Plan f401, decisions D1–D8 in the card doc
> 2. **Your rule holds Save, but on its own it isn't enough**: As you asked, Edit is greyed out on a file while a Remember, Forget or Change you pressed for it is on its way. It says why: "a Remember for this file is on its way". But that doesn't cover every clash. You could edit the file in a terminal while the box is open, have a second tab open, or a keep you pressed earlier could land while you type. In each case Save would write over the newer file. So Save also sends a fingerprint of the text you opened, and the runner refuses the save if the file changed since. Nothing gets overwritten. Your text waits in the box with "Not saved: owner.md changed after you opened it" and a Save again button.
>    Action: D3–D5, in ticket f401-01
> 3. **"Or any other file": which files get Edit?**: My recommendation is (a): your owner.md, engineering.md and known-range.md, plus the picked project's .softfield/project.md, which is saved on that project's main the way a kept line is. These are the same files a kept line already writes, plus known-range. The files shipped with Softfield (lead.md, rules.md…) can't be saved from here: they belong to the package, and the next release overwrites them. A project's .softfield/developer.md (the lead's notes, with a word budget) and AGENTS.md (code rules that tests and tickets read) are better changed through a ticket. Other choices: (b) only your own three files; (c) also developer.md and AGENTS.md, with the risk that a save turns main red.
>    Action: Built as (a) unless you say otherwise
> 4. **Saving takes effect at the runner's next pick, not instantly**: The dashboard writes no files: every change is a request the runner applies at its next pick, which can be most of an hour away. A save works the same way. The page shows your text right away with the dashed orange 'on its way' edge and "Saving at the runner's next pick". Letting the dashboard write your own files directly would be instant, but then two programs would write the same file, which is the clash you want to avoid. I'd keep one writer.
>    Action: Nothing to do
> 5. **Security: no new way in**: A save rewrites text that every job reads as instructions. Anyone who can reach the dashboard on your home Wi-Fi could already do the same through Edit before keep on a suggestion (F180 D15), which puts any words into these same files. Save adds no new route, and a project's file stays a single commit you can revert.
>    Action: Nothing to do
> 6. **Mock-up: the page before and after**: Today vs Proposed on real data from 17 Dec (owner.md 852 words, engineering.md 374). It shows Edit open on owner.md with one line moved, engineering.md held by a Remember on its way (a made-up example, since nothing is on its way today), known-range.md still the default, a save on its way, a refused save with your text kept, and Edit on project.md but not on developer.md or AGENTS.md. Pages the review photographs: /memory and /memory?project=softfield.
>    Action: .softfield/cards/f401-mockup/edit-in-place.html
> 7. **Two tickets**: f401-01 (lead, difficulty 5; runner code is protected): the save_memory request, the fingerprint and stale check, the hold rule, and refused saves showing on the desk. f401-02 (developer, difficulty 4, after 01): Edit, the box and the four states on the page, following the suggestion plate's Edit. At recent scores that's about $0.78 for the lead's ticket, and the developer's ticket runs on the local model.
>    Action: Queued when you approve
>
> Proposals:
> - F401: edit your memory files in place (plan)
> - F401 mock-up: edit a memory file in place (mockup)
