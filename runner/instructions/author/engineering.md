# Engineering taste: how code should be built

> These are the author's, shipped as a default: one person's opinions, there so anyone can start from them. Yours replace them whole in `~/.config/softfield/` (`owner.md` for working with you, `engineering.md` for your engineering taste; bring your own file by putting it there). The first line you keep on the Memory page starts your file from this one. How the factory works is in `lead.md`, the same for everyone.

Every Claude job and every developer reads this, and a project's own rules come after it. Add a new preference here, with its date; keep each one a rule, not a story.

- **Low ceremony.** Propose the simplest structure first, and show a folder layout before building it. Add a gate or tool only when it catches a real risk. The owner has turned down package splits, per-app `logic/` folders, several Django apps and marker-checked "pure" modules.
