# F344: Prune each project's old Docker images and cap the build cache after a build

The planning thread behind F344's plan, oldest first, as it was when the owner approved it.

## The owner, 2026-12-03 00:04

> Softfield fills the disk: every up --build in stacks.py leaves the old image untagged and grows Docker's build cache (58 GB of cache and about 67 GB of untagged images since November), so after each build prune that project's untagged images and keep the build cache under a limit.

## The lead, 2026-12-03 07:52

> I've drafted the plan on `plan/f344`. F344 doesn't repeat another card. F175 and F305 dealt with `/tmp` and SSD writes, not with what Docker keeps. The new ticket passes the ticket check. The check's only two problems are in old F9 drafts, not this card.
>
> 1. **Where the space comes from**: Two places in runner/stacks.py run `up -d --build`: `start` (the Run button) and `follow_main` (every time main moves while a project's app is up). Each build leaves the previous image untagged and adds layers to Docker's build cache. Nothing in the factory ever removes either. F305 (Find what writes terabytes to the SSD) named this writer, but it measured how much was written, not how much space is kept, so it missed this.
>    Action: One lead ticket, f344-01-prune-after-each-build.
> 2. **Only this project's images are removed**: Images are pruned by their Compose project label, and only untagged ones. Another project's images and your own are never touched, and an image a container still uses can't be pruned. If this machine's old images turn out not to carry the label, the ticket falls back to removing, without force, the project's own previous image ids.
>    Action: D1 in the card doc.
> 3. **The build cache is shared, so the limit applies machine-wide**: Docker's build cache isn't kept per project, so a 10 GB limit also trims the cache of your own builds outside the factory. It drops the least recently used layers first, so the layers a project's next build needs stay. A tighter limit makes a cold rebuild slower. I picked 10 GB. Say if you'd rather have 20 GB, or a limit only for the factory, which would need a builder of its own (more set-up, not worth it yet).
>    Action: D2: a constant BUILD_CACHE_LIMIT = "10GB" in runner/stacks.py, not a setting.
> 4. **The 125 GB already there goes on its own**: The first build after this lands prunes all of the project's old images and trims the cache down to the limit. Nothing has to be run by hand. A failed build prunes too, and a prune that fails never turns a working start into a failure.
>    Action: D3.
> 5. **You'll see the space come back**: `softfield look disk` gains Docker's lines (images, how much of that is reclaimable, build cache), read through stacks.py, the only module that runs Docker. The ticket writes the figures before the change and after it in the card doc, so the review can show the drop.
>    Action: D4, in the same ticket.
> 6. **Waits for F284, Make the Docker Run and Stop buttons answer at once**: F284's first ticket rewrites `start` and `follow_main` in the same file to run the build in the background. Doing F344 first would mean making the same change twice, so f344-01 depends on f284-01-start-in-the-background and prunes where the build ends in the new code. If you'd like the disk back sooner, drag F344 just after F284 on the board.
>    Action: depends_on in the ticket.
>
> Proposals:
> - F344: prune each project's old Docker images and cap the build cache after every build (plan)
