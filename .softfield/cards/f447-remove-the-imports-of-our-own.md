# Milestone F447: Remove the imports of our own modules that sit inside functions (about 80 in runner/ and factory_dashboard/, many of…

> **State:** idea · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
Remove the imports of our own modules that sit inside functions (about 80 in runner/ and factory_dashboard/, many of them runner.milestone): move the shared code down to a module both sides can import, one move-only ticket per cycle, and lower each file's allowance in [checks.imports_in_functions] as its imports go.

1. Empties the allowance list: Starts with runner.milestone, the biggest cycle. The 'imports this module' comments go with their imports.
