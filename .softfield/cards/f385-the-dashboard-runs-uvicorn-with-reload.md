# Milestone F385: The dashboard runs uvicorn with reload=True in daily use,…

> **State:** idea · **Area:** factory
> Planted by the owner on 2026-12-10.

## Notes
The dashboard runs uvicorn with reload=True in daily use, which watches runner/ and factory_dashboard/ and adds a second process. Check whether the restart on a new main (ADR 30) makes reload unnecessary, and turn it off outside development if so.
