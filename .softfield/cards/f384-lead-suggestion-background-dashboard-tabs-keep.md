# Milestone F384: Hidden dashboard tabs stop polling, keeping one slow look for notifications

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-10.

## Notes
lead suggestion:  Background dashboard tabs keep polling /live every 5 s, so five open tabs cost the dashboard 60–160% CPU while the factory idles (2026-12-10). When a tab is hidden, poll every 60 s instead, but keep notify.js's comparisons working so notifications still arrive, and poll at once when the tab comes back. -- i'm thinking maybe just stop polling if tab is inactive at all
