---
id: f335-03-doctor-links-the-phone-steps
milestone: f335-improve-what-the-what-makes-softfield
agent: lead
difficulty: 2
depends_on: []
files:
  - runner/setup.py
tests:
  - tests/runner/test_setup.py
---

### Goal
`softfield doctor` sends an owner without phone notifications to a page they can open, on an installed copy too.

### Context
- D12 in `.softfield/cards/f335-improve-what-the-what-makes-softfield.md`.
- `PHONE_STEPS` and `def _phone_finding` in `runner/setup.py`: the finding names `docs/notifications-on-the-phone.md`, which the package doesn't ship.
- The page's address: `https://github.com/epayet/softfield/blob/main/docs/notifications-on-the-phone.md`.
- `test_doctor_says_whether_the_phones_notifications_are_set_up` in `tests/runner/test_setup.py` is the test to extend; another test there reads the page itself.

### Done when
- without notifications set up, `softfield doctor` names `softfield notify setup`, then the page's full `https://` address
- a test checks that the address ends in the path of a page that exists in this repo, so moving the page breaks the suite
- doctor still sends no request
- the listed `tests:` pass, and fail without the change
- all gates pass (see `docs/workflow.md`)

```yaml
# --- runner ---
result: done
agent: lead
attempts: 1
```
