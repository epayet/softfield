# Review: F348, look sql --app <project> reads another project's app database by name

- **Status:** reviewed on 2027-01-02, waits for the owner's sign-off.

## Sign-off sheet

### In short
From a Softfield session, you or a planner can now read Stampu's data by naming its project, without starting a job in its repo.
It matches its plan; it had no mock-up.

### 1. What changed
- `softfield look sql --app travel-companion "SELECT …"` reads that project's app database from any project's folder. The name can go before or after the query.
- `--app` without a name still reads the app of the project you are in.
- A name it doesn't know, or a forgotten project, gets one line listing the names it knows. An archived project can still be read.
- Planners and reviews are told about it in their briefs. It only reads, as before.

### 2. How to test it yourself
1. In Softfield's folder, run `softfield look sql --app travel-companion "SELECT name FROM sqlite_master"`: it lists Stampu's tables.
2. Run it again with a wrong name, such as `--app stampu`: one line lists the projects you can name.
3. On a Softfield card's thread, ask the planner something about Stampu's data, such as how many places it holds: it answers without a job in Travel companion.

### 3. Done when, as of now
- **Met:** from Softfield's folder, naming `travel-companion` prints Stampu's tables. The review ran it on the real database, and the tests cover the name before and after the query.
- **Met:** `--app` without a name reads the current project's app, with the query before or after it (tests).
- **Met:** an unknown or forgotten name is refused with one line that lists the known names, and an archived project is read (tests; the review also saw the refusal on the real project list).
- **Met:** the planner's and the review's briefs mention `--app <project>` (tests).
- **Met:** a query that would change another project's data is refused (tests, and a try on Stampu's real database).

### 5. Decisions made along the way
- **A mistake in the other project's settings file is one plain line.** That file is only read once you name the project, so a broken one would have crashed the command. *The lead, in f348-01-look-at-another-app-by-name.*

### 6. What next
- **Factory:**
  > When a ticket changes what a `softfield` command takes, let `softfield check-tickets` ask for `docs/workflow.md` in its `files:` if that page describes the command, because F348's lead saw the page was out of date and had to leave it for the review.

### 7. Left for later
- If you name a project but forget the query, the name is taken as the query, as planned. From Softfield's folder the answer then says Softfield has no app database, which doesn't point at the missing query.

### 8. How the work went
- One ticket, done by Sonnet at the first attempt in under 7 minutes. The review left the code as it was: it added the new form to `docs/workflow.md`, and removed a test that repeated another one with the databases faked.

<!-- runner report -->
<!-- /runner report -->
