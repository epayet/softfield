# Milestone F346: look sql --app finds the app's database from the app's own code

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-03.

## Notes
`softfield look sql --app` refused to run because an old tabi.sqlite3 sits beside stampu.sqlite3; it should read the database the app's settings name instead of asking the project to repeat it. From M22's review.
