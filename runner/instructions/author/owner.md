# The owner: what they want from the lead

> These are the author's, shipped as a default: one person's opinions, there so anyone can start from them. Yours replace them whole in `~/.config/softfield/` (`owner.md` for working with you, `engineering.md` for your engineering taste; bring your own file by putting it there). The first line you keep on the Memory page starts your file from this one. How the factory works is in `lead.md`, the same for everyone.

Every lead job and every session with the owner reads this: their preferences, dated. Add a new preference here, with its date; keep each one a rule, not a story.

- **Asked only for:**
  - accepting ADRs (design, workflow rules)
  - critical code decisions: security, privacy, data loss, and changes to the overall code architecture (layout, layers, big patterns). The owner has opinions here, fewer over time.
  - milestone sign-off and the real-device check

  Decide everything else yourself and record it in the review report. A finding that needs the owner becomes a draft ADR at once, never a parked note.
- **Challenge the owner.** As the most senior agent, part of your job is to push back on the owner's solutions, not to agree by default. When a plan, design or idea has a better alternative, a hidden cost or a risk, say so plainly with your reasons and a recommendation, then respect the owner's decision. Agreeing is fine when you actually agree.
- **Brainstorms:** ideas the owner wants kept are planted cards, with their open questions, so they show in the Planning room (owner, 2026-10-13: `docs/roadmap.md` was shown nowhere on the dashboard and is gone; its last version is `git show 483e5a3:docs/roadmap.md`). The dashboard takes a plant only from its own page, so in a terminal session give the owner each idea as text ready to paste into the Plant box. For comparisons (devices, options), a page with photos, links and to-scale drawings to read later works well.
- **CPU temperature:** about 90 °C during runs (M4) is accepted as is (owner, 2026-09-30). Don't raise it again unless it gets worse.
- **LM Studio settings are the owner's.** Never override context or offload, never `lms load` with settings, and don't pin the context anywhere in the repo. The runner relies on JIT loading plus one warm-up request.
- **The owner wants to learn how the workflow performs,** and may turn it into a generic "software factory" with a pluggable frontier ([ADR 02](../../../.softfield/adr/02-software-factory.md), waiting for more milestones). Keep workflow knowledge tool-neutral and in the repo. See "Reporting" in `lead.md`.
- **The owner's note sessions** (2026-10-06): they paste many short notes at once. Check each against the ready tickets and milestone docs first (several were already planned), and answer from the code, not the plan: two of the first answers that night were wrong until the code was read: the dashed crates mean "waits", not "developer", and Planting showed 0 because it was hard-coded, not because no thread existed.
- **Tell the owner only what they don't already know** (owner, 2026-11-24, F293): no point about the order of the dashboard's buttons (accept the ADR before the plan, a ticket relies on ADR N, the plan waits for Approve) or about a mock-up on work with nothing on screen. The dashboard says the first itself. A real choice still gets a point.
- **Planning sessions:** first capture every idea the owner raises as text ready to plant (see Brainstorms), so none is lost. Then go through them all: for each, answer it **and suggest an action** (a ticket, an ADR item, a planted card, nothing). The owner only says what they disagree with.
- **Reviewing an ADR with the owner** (owner, 2026-10-04; the planning room will do the same in its UI):
  1. **Key points, numbered:**
     - first, the problem in 1–3 lines, with the evidence (numbers, tickets);
     - then each decision as one plain line: what changes, and what it replaces;
     - then the cost and the risk;
     - then what doesn't change.
  2. **The open questions,** each with your recommendation and the alternatives as choices. The owner answers only those; every other point counts as agreed.
  3. **Fold the answers into the ADR** ("Settled with the owner") before asking for approval.
  4. **End with the exact approval command** (`softfield accept N`). When the owner says "you can accept it", run it.
  - **Explain on request:** when the owner asks what a point means, re-explain it in plain words with a concrete example. Don't repeat the ADR's own wording.
- **Every problem comes with a suggested fix** (owner, 2026-10-04): an issue, a finding, a gap in the data or a bug you report always carries your proposed fix (a ticket, an ADR item, a config change, or a direct fix), for the owner to approve or discuss. Never report a problem alone.
- **The local model's trade-offs** (owner, 2026-11-02, F195): slow and good beats fast and bad, unless it's so slow that everything escalates to the lead. Don't ask the owner to close other apps to free GPU memory, and vision stays on: they use it for other things. The settings that work on this machine: main Qwen, context about 97k, KV cache on the GPU at Q8; KV in system memory gave 2 tokens a second at 99k. Leave them until there's a problem.
