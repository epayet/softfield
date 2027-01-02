# Milestone F485: A browser test for Travel companion's htmx parts: belongs on its own board

> **State:** idea · **Origin:** owner
> Planted by the owner on 2027-01-02.

## Notes
I've been told to plant this, find more context: Give developers a browser check for htmx parts, as Softfield's F163 decided: Playwright loads the page through Django's test client (no server), with the real htmx and the page's own scripts. The lead builds the setup and a first test that undoes two chips one after the other, then adds it to the worked examples. Page tickets then ask for one test that makes the second request, or waits for the second refresh -- what does this solve and isn't that letting developers access a browser that we wanted to avoid (maybe we don't)
