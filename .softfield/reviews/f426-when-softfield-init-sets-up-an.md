# Review: F426, softfield init asks before taking a branch that isn't main or master

- **Status:** review round 1 done on 2026-12-25; two nits, both fixed by the review; ready for your sign-off.

## Sign-off sheet

### In short
`softfield init` now asks before it makes any branch but `main` or `master` the project's main, and always says which branch it took.
It matches its plan; the card has no mock-up, as everything is in the terminal.

### 1. What changed
- On a branch like `my-feature`, `init` names it, says the factory's commits would land there, and mentions `main` or `master` if the repo has one. Enter means no.
- A No leaves everything as it was: no file, no commit, and no change to an old project's entry in the database.
- `softfield init --main my-feature` answers without the question. Without a terminal it is the only way to take such a branch.
- After a setup, `init` says "The factory works on …", for `main` too. The README says all of this.

### 2. How to test it yourself
1. In a throwaway repo with one commit, run `git checkout -b my-feature`, then `softfield init --no-claude`, and press Enter.
2. `git status` and `git log` show nothing new.
3. Run `softfield init --no-claude` again and answer `y`: it says "The factory works on my-feature.", and `.softfield/project.toml` has `main = "my-feature"`.
4. In another throwaway repo, on `master`, run it: there is no question, and it says "The factory works on master."

### 3. Done when, as of now
- **Met:** on `my-feature`, `init` names the branch and asks; Enter writes nothing; `y` sets the project up on it (tests on real git repos).
- **Met:** on `master` there is no question, and the output says the factory works on `master` (tests).

### 5. Decisions made along the way
- **`--main` naming the wrong branch is also refused in a folder that is already set up.** Otherwise the flag would be ignored without a word. *The lead on f426-01.*
- **Ctrl-C or Ctrl-D at any of `init`'s questions stops it with one line.** It used to end in a Python error. *The review.*

### 6. What next
- **Factory:**
  - Older code in the files it touched:
    > Simpler: in `runner/setup.py`, `project_name`, `carrying_on` and `init` each open and parse project.toml to read one value; one small helper that returns its `[project]` table saves about 8 lines.

### 8. How the work went
- One ticket, passed at its first attempt by Sonnet in 7 minutes for $0.74. The plan had named every case, isolation included, and the tests cover each one.

<!-- runner report -->
<!-- /runner report -->
