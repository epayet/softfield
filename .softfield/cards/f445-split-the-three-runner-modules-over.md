# Milestone F445: Split the three runner modules over the 2,000-line limit (runner/requests.py, runner/loop.py, runner/session.py) by…

> **State:** idea · **Origin:** lead · **Edited:** no
> Planted by the owner on 2026-12-26.

## Notes
Split the three runner modules over the 2,000-line limit (runner/requests.py, runner/loop.py, runner/session.py) by what each part does, as F290 split runner/loop.py: move-only tickets, the tests moving with the code; then take each file off the size check's over_limit list.

1. Now three files, not one: On 26 December: runner/requests.py 3,183 lines, runner/loop.py 2,438, runner/session.py 2,247. The size check doesn't hold them until they are split and off the list.
