# F443: Two waiting tickets write their rules in the file Softfield's jobs read

The planning thread behind F443's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-26 11:33

> Two waiting tickets, f215-02 and f37-01, still change `runner/instructions/author/owner.md`, but the rules they mean are in `.softfield/project.md` since F180: replan both before they run and block as f301-02 did.

## The lead, 2026-12-26 12:19

> Both tickets do point at the wrong file. A plan on this card can't change another card's tickets, so one small lead ticket rewrites them.
>
> 1. **Both tickets get pointed at Softfield's own rules file**: You're right about both. One takes the grid out of the factory theme's rule (F215, A plain floor: the grid comes off the dashboard's background). The other adds a few words beside every number the lead writes (F37, Every number the lead writes says what it is, and links to it). The runner refuses a plan that changes another card's waiting tickets, so a small lead ticket rewrites both and corrects the two cards' docs.
>    Action: One lead ticket, difficulty 2.
> 2. **The F37 ticket would have gone wrong without blocking**: It would have merged normally, but its rule would sit in the shipped default preferences file. Your own preferences file replaces that one on this machine, so no job here would have read the rule. The F215 ticket is the one likely to stop, or to do only half its work.
>    Action: The same ticket fixes both cases.
> 3. **The two tickets come before this one on the board**: A new plan goes last on the board, while F37 is 7th and F215 is 10th, so both will probably run first. The ticket allows for that: if one has already merged, it puts the rule in the right file and takes it out of the wrong one. If one has blocked, its own card's thread brings it back, as happened with F301, The "what it's about" section.
>    Action: Nothing is needed. To avoid the wasted run, drag F443 above F37 on the board.
> 4. **The rule about numbers covers Softfield's jobs only**: In Softfield's rules file, it reaches every Claude job on this project: plans, reviews and escalations. On your other projects only the planner gets it, through its own instructions. I kept it there because that is where you asked for it, and because F-numbers come up mostly here.
>    Action: Nothing now. If you want it in every project, say so here and I'll suggest it as a line for your own preferences.
>
> Proposals:
> - Point the two waiting tickets at Softfield's own rules file (plan)
